#!/usr/bin/env python3
"""Add source-authored paired-throw pose buffers to the native raw-frame catalog.

The native transition pipeline must never silently omit a Move clip needed by
paired throws. Existing catalog entries are preserved; missing clips are
accepted only when an on-disk source buffer passes the exact native frame
layout checks used by apply_native_absolute_pose.py.
"""
import hashlib, json, os, struct, zipfile, xml.etree.ElementTree as ET
from pathlib import Path

R=Path(os.environ.get("PROJECT_DIR",".")).resolve()
moves_path=R/"source_data/config/animations/moves.xml"
raw_path=R/"analysis/native_transition_raw_frames.json"
assert moves_path.is_file(),moves_path
assert raw_path.is_file(),raw_path
moves_root=ET.parse(moves_path).getroot()
moves=moves_root.find("Moves")
assert moves is not None
raw=json.loads(raw_path.read_text(encoding="utf-8"))
clips={}
for move in moves.iter("Move"):
    name=move.get("Name","")
    filename=move.get("FileName","")
    clip=Path(filename).stem.lower()
    if not name or not clip:
        continue
    if any(token in clip for token in ("throw","suplex")) or name.lower().startswith(("throw","titanthrow")):
        clips.setdefault(clip,[]).append(name)

def parse_native_bytes(data,source):
    try:
        if len(data)<9:
            return None
        count=struct.unpack_from("<I",data,0)[0]
        if count<1 or count>10000:
            return None
        offset=4
        frames=[]
        for _ in range(count):
            if offset+5>len(data):
                return None
            marker,nodes=struct.unpack_from("<BI",data,offset)
            offset+=5
            if nodes<67 or nodes>256 or offset+nodes*12>len(data):
                return None
            root=struct.unpack_from("<III",data,offset+18*12)
            frames.append([marker,nodes,*root])
            offset+=nodes*12
        if offset!=len(data) and not (offset+1==len(data) and data[offset:]==b"\1"):
            return None
        return {"source":source,
                "sha256":hashlib.sha256(data).hexdigest(),
                "frames":frames}
    except (OSError,ValueError,struct.error):
        return None

def parse_native_buffer(path):
    try:
        return parse_native_bytes(path.read_bytes(),path.relative_to(R).as_posix())
    except OSError:
        return None

missing=sorted(set(clips)-set(raw))
if not missing:
    print("Paired-throw raw pose buffers already present:",len(clips),"clips.")
    report={"required_throw_clips":len(clips),"added":[],"already_present":len(clips),"missing":[]}
else:
    skip={".git","target","node_modules","__pycache__",".venv"}
    candidates={}
    for root,dirs,files in os.walk(R):
        dirs[:]=[d for d in dirs if d not in skip]
        for filename in files:
            p=Path(root)/filename
            stem=p.stem.lower()
            if stem in missing:
                candidates.setdefault(stem,[]).append(p)
    added=[];unresolved={}
    apk_root=Path(os.environ.get("RF_ORIGINAL_APK",""))
    apks=[apk_root] if apk_root.is_file() else list(apk_root.glob("*.apk")) if apk_root.is_dir() else []
    apk_entries={clip:[] for clip in missing}
    for apk in apks:
        try:
            with zipfile.ZipFile(apk) as z:
                for info in z.infolist():
                    stem=Path(info.filename).stem.lower()
                    if stem in apk_entries and not info.is_dir():
                        try:
                            data=z.read(info)
                            entry=parse_native_bytes(data,"")
                            if entry is not None:apk_entries[stem].append((apk,info.filename,entry))
                        except (OSError,RuntimeError,zipfile.BadZipFile):
                            pass
        except (OSError,zipfile.BadZipFile):
            pass
    for clip in missing:
        valid=[]
        for p in candidates.get(clip,[]):
            entry=parse_native_buffer(p)
            if entry is not None:
                valid.append((entry["sha256"],entry))
        for apk,member,entry in apk_entries.get(clip,[]):
            folder=R/"analysis/native_throw_raw";folder.mkdir(parents=True,exist_ok=True)
            out=folder/(clip+".bin")
            with zipfile.ZipFile(apk) as z:out.write_bytes(z.read(member))
            entry["source"]=out.relative_to(R).as_posix()
            valid.append((entry["sha256"],entry))
        unique={sha:entry for sha,entry in valid}
        if len(unique)==1:
            entry=next(iter(unique.values()))
            raw[clip]=entry
            added.append({"clip":clip,"source":entry["source"],"sha256":entry["sha256"],"frames":len(entry["frames"])})
        elif len(unique)>1:
            unresolved[clip]={"reason":"multiple distinct native buffers match this clip","candidates":[e["source"] for _,e in valid]}
        else:
            unresolved[clip]={"reason":"no file with the exact native frame-buffer layout was found","candidates":[p.relative_to(R).as_posix() for p in candidates.get(clip,[])[:12]]}
    if added:
        raw_path.write_text(json.dumps(raw,ensure_ascii=False,separators=(",",":")),encoding="utf-8")
    report={"required_throw_clips":len(clips),"added":added,"already_present":len(clips)-len(missing),"missing":unresolved}
    (R/"analysis/native_throw_raw_frame_report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
    if unresolved:
        raise SystemExit("Cannot reconstruct all original throw pose buffers without guessing: "+json.dumps(unresolved,ensure_ascii=False))
print("Verified original paired-throw raw pose buffers:",len(clips),"clips; added",len(report.get("added",[])),".")
(R/"analysis/native_throw_raw_frame_report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
