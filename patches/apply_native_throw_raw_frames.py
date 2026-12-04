#!/usr/bin/env python3
"""Recover exact native pose buffers for source-defined throw animations.

The source raw-frame catalog is intentionally not populated with synthetic
poses. Missing clips are read from the original APK's own archive entries,
validated against the native 67-node frame layout, and their Z tracks are
appended byte-for-byte to the source depth catalog.
"""
import hashlib, json, os, struct, zipfile, xml.etree.ElementTree as ET
from pathlib import Path

R=Path(os.environ.get("PROJECT_DIR",".")).resolve()
moves_path=R/"source_data/config/animations/moves.xml"
raw_path=R/"analysis/native_transition_raw_frames.json"
depth_path=R/"assets/equipment/ragdoll.json"
depth_bin_path=R/"assets/equipment/ragdoll_depth.bin"
EXPECTED_MOVES_SHA="9fdcce0387db79376ca8506663f1f6de76cd07568e142ff3a9c2596b8c645d14"
assert moves_path.is_file(),moves_path
assert raw_path.is_file(),raw_path
assert depth_path.is_file(),depth_path
assert depth_bin_path.is_file(),depth_bin_path

moves_bytes=moves_path.read_bytes()
moves_sha=hashlib.sha256(moves_bytes).hexdigest()
assert moves_sha==EXPECTED_MOVES_SHA, moves_sha
moves_root=ET.fromstring(moves_bytes).find("Moves")
assert moves_root is not None

move_rows=[m for m in moves_root.iter("Move") if m.get("Name")]
by_name={}
for move in move_rows:
    by_name.setdefault(move.get("Name"),[]).append(move)
required_names=("ThrowForward","ThrowThroughTheBack","ThrowSuplex","TitanThrowForward")
clips={}
for name in required_names:
    rows=by_name.get(name,[])
    assert len(rows)==1,("source throw Move identity",name,len(rows))
    move=rows[0]
    clip=Path(move.get("FileName","")).stem.lower()
    assert clip,("source throw Move has no FileName",name)
    clips.setdefault(clip,[]).append(name)
    for action in move.findall("Actions/PlayAnimation"):
        if action.get("Player")!="Enemy":
            continue
        victim_name=action.get("Animation","")
        victims=by_name.get(victim_name,[])
        assert len(victims)==1,("source throw victim identity",name,victim_name,len(victims))
        victim_clip=Path(victims[0].get("FileName","")).stem.lower()
        assert victim_clip,("source throw victim has no FileName",victim_name)
        clips.setdefault(victim_clip,[]).append(victim_name)

raw=json.loads(raw_path.read_text(encoding="utf-8"))
depth_doc=json.loads(depth_path.read_text(encoding="utf-8"))
depth=depth_doc.get("depth")
assert isinstance(depth,dict),"ragdoll.json depth catalog is not a mapping"
depth_bytes=bytearray(depth_bin_path.read_bytes())

def parse_native_bytes(data,source):
    try:
        if len(data)<9:
            return None
        count=struct.unpack_from("<I",data,0)[0]
        if count<1 or count>10000:
            return None
        offset=4
        frames=[]
        z_track=bytearray()
        for _ in range(count):
            if offset+5>len(data):
                return None
            marker,nodes=struct.unpack_from("<BI",data,offset)
            offset+=5
            if nodes<67 or nodes>256 or offset+nodes*12>len(data):
                return None
            root=struct.unpack_from("<III",data,offset+18*12)
            frames.append([marker,nodes,*root])
            for node in range(67):
                z_track.extend(data[offset+node*12+8:offset+node*12+12])
            offset+=nodes*12
        if offset!=len(data) and not (offset+1==len(data) and data[offset:]==b"\1"):
            return None
        return {"source":source,
                "sha256":hashlib.sha256(data).hexdigest(),
                "frames":frames,
                "_depth_bytes":bytes(z_track)}
    except (OSError,ValueError,struct.error):
        return None

def parse_native_buffer(path):
    try:
        return parse_native_bytes(path.read_bytes(),path.relative_to(R).as_posix())
    except (OSError,ValueError):
        return None

missing=sorted(set(clips)-set(raw))
skip={".git","target","node_modules","__pycache__",".venv"}
candidates={}
if missing:
    for root,dirs,files in os.walk(R):
        dirs[:]=[d for d in dirs if d not in skip]
        for filename in files:
            p=Path(root)/filename
            if p.stem.lower() in missing:
                candidates.setdefault(p.stem.lower(),[]).append(p)

apk_root=Path(os.environ.get("RF_ORIGINAL_APK",""))
apks=[apk_root] if apk_root.is_file() else list(apk_root.glob("*.apk")) if apk_root.is_dir() else []
assert len(apks)==1,("expected exactly one original APK", [str(p) for p in apks])
apk=apks[0]
apk_entries={clip:[] for clip in missing}
with zipfile.ZipFile(apk) as z:
    source_moves=z.read("assets/sfml_data/mod/gamedata/animations/moves.xml")
    assert hashlib.sha256(source_moves).hexdigest()==EXPECTED_MOVES_SHA
    for info in z.infolist():
        stem=Path(info.filename).stem.lower()
        if stem in apk_entries and not info.is_dir():
            try:
                entry=parse_native_bytes(z.read(info),"")
                if entry is not None:
                    apk_entries[stem].append((info.filename,entry))
            except (OSError,RuntimeError,zipfile.BadZipFile):
                pass

added=[]
unresolved={}
pending_depth={}
for clip in missing:
    valid=[]
    for p in candidates.get(clip,[]):
        entry=parse_native_buffer(p)
        if entry is not None:
            valid.append((entry["sha256"],entry))
    for member,entry in apk_entries.get(clip,[]):
        entry["source"]=f"analysis/native_throw_raw/{clip}.bin"
        entry["_apk_member"]=member
        valid.append((entry["sha256"],entry))
    unique={}
    for digest,entry in valid:
        unique.setdefault(digest,entry)
    if len(unique)==1:
        entry=next(iter(unique.values()))
        if "_apk_member" in entry:
            folder=R/"analysis/native_throw_raw"
            folder.mkdir(parents=True,exist_ok=True)
            with zipfile.ZipFile(apk) as z:
                (folder/(clip+".bin")).write_bytes(z.read(entry.pop("_apk_member")))
        pending_depth[clip]=entry.pop("_depth_bytes")
        raw[clip]={k:v for k,v in entry.items() if not k.startswith("_")}
        added.append({"clip":clip,"source":raw[clip]["source"],
                      "sha256":raw[clip]["sha256"],"frames":len(raw[clip]["frames"])})
    elif len(unique)>1:
        unresolved[clip]={"reason":"multiple distinct native buffers match this clip",
                          "candidates":[e.get("source","") for _,e in valid]}
    else:
        unresolved[clip]={"reason":"no exact native frame buffer found in source files or original APK",
                          "source_files":[p.relative_to(R).as_posix() for p in candidates.get(clip,[])[:12]],
                          "apk_members":[name for name,_ in apk_entries.get(clip,[])[:12]]}

# Existing raw entries can also need a depth track when they are later selected
# by the paired-throw clock. Re-read only their source bytes; never synthesize.
for clip in sorted(set(clips).intersection(raw)):
    if clip in depth or clip in pending_depth:
        continue
    info=raw[clip]
    source=R/info.get("source","")
    entry=parse_native_buffer(source) if source.is_file() else None
    if entry is None or entry["sha256"]!=info.get("sha256"):
        unresolved[clip]={"reason":"raw source exists but its exact depth bytes cannot be verified",
                          "source":info.get("source")}
    else:
        pending_depth[clip]=entry["_depth_bytes"]

# Validate every pending track against an existing source depth entry or append
# the exact Z components from the native frame bytes.
new_depth={}
for clip,z_bytes in sorted(pending_depth.items()):
    frames=len(z_bytes)//(67*4)
    if len(z_bytes)!=(frames*67*4) or frames<1:
        unresolved[clip]={"reason":"invalid native depth byte count","bytes":len(z_bytes)}
        continue
    if clip in depth:
        record=depth[clip]
        offset=int(record["offset"]);count=int(record["frames"])
        actual=bytes(depth_bytes[offset:offset+count*67*4])
        if count!=frames or actual!=z_bytes:
            unresolved[clip]={"reason":"existing depth track differs from exact native Z bytes",
                              "existing_frames":count,"source_frames":frames}
    else:
        new_depth[clip]={"offset":len(depth_bytes),"frames":frames}
        depth_bytes.extend(z_bytes)

report={"moves_sha256":moves_sha,"required_throw_clips":len(clips),
        "already_present":len(clips)-len(missing),"added":added,
        "depth_tracks_added":len(new_depth),"depth_tracks_verified":len(pending_depth)-len(new_depth),
        "missing":unresolved}
report_path=R/"analysis/native_throw_raw_frame_report.json"
report_path.parent.mkdir(parents=True,exist_ok=True)
report_path.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
if unresolved:
    raise SystemExit("Cannot recover all required original throw buffers without guessing: "+
                     json.dumps(unresolved,ensure_ascii=False))

if added:
    raw_path.write_text(json.dumps(raw,ensure_ascii=False,separators=(",",":")),encoding="utf-8")
if new_depth:
    depth.update(new_depth)
    depth_path.write_text(json.dumps(depth_doc,ensure_ascii=False,separators=(",",":")),encoding="utf-8")
    depth_bin_path.write_bytes(depth_bytes)

print("Verified original throw buffers:",len(clips),"clips; added",len(added),
      "raw tracks and",len(new_depth),"exact Z tracks.")
