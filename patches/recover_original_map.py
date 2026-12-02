#!/usr/bin/env python3
"""Recover map resources from exact original XML identities, never from screenshots.
Uses original direct PNGs already retained in source_data and optionally the original APK.
No substitution of another map, portrait, or marker if an identity is unresolved.
"""
import hashlib, json, os, re, shutil, struct, sys, tempfile, zipfile
import xml.etree.ElementTree as ET
from pathlib import Path
from PIL import Image

def sha(b):
    return hashlib.sha256(b).hexdigest()

def recover(root):
    root=Path(root)
    assets=root/"assets"
    source_root=root/"source_data/original_ui"
    report=json.loads((root/"analysis/ui_import_report.json").read_text())
    known=report["sprites"]
    extras=json.loads((root/"analysis/ui3_resources.json").read_text())["resources"]
    expected={}
    for line in (root/"analysis/apk_entries.tsv").read_text().splitlines():
        p=line.split("\t",3)
        if len(p)==4:
            try: expected[p[3]]=(int(p[0]),int(p[2],16))
            except ValueError: pass
    wanted=set()
    maps=set()
    for path in ("stages.xml","raid_stages_default.xml"):
        tree=ET.parse(root/"source_data/config"/path)
        for zone in tree.findall("./Zones/Zone"):
            if zone.get("Name") not in {"ZONE_1","ZONE_RAIDDEMONS",*("ZONE_BOSSES_RF2_"+str(i) for i in range(1,7))}: continue
            maps.add(zone.get("FileName"))
            for b in zone.iter("Battle"):
                if b.get("Preview"): wanted.add(b.get("Preview"))
                icon=b.get("Icon")
                if not icon: continue
                for state in ("base","active","pressed"):
                    atlas=b.get("IconAtlas")
                    prefix=(atlas+state.capitalize()) if atlas else ("BattleBtn"+state.capitalize()+("_raid" if icon.endswith("_raid") else ""))
                    wanted.add(prefix+"."+state+"_"+icon)
    wanted.update(maps)
    recovered={}
    failures=[]
    prefix="assets/sfml_data/mod/UI/"
    def save(name,im,source,meta,raw=None):
        safe=re.sub(r"[^A-Za-z0-9_.-]","_",name)
        file="original_ui/map_recovered/"+safe+".png"
        p=assets/file
        p.parent.mkdir(parents=True,exist_ok=True)
        if raw is None: im.save(p)
        else: p.write_bytes(raw)
        recovered[name]={"file":file,"source":source,"sha256":sha(p.read_bytes()),"size":list(im.size),**meta}
    def direct(name,raw,src):
        import io,zlib
        if src not in expected or expected[src]!=(len(raw),zlib.crc32(raw)&0xffffffff):
            raise ValueError("Original APK entry size/CRC mismatch: "+src)
        with Image.open(io.BytesIO(raw)) as im:
            im.load()
            save(name,im,src,{"rank":3,"original_png_sha256":sha(raw)},raw)
    # Direct mod resources are authoritative and preserved byte-for-byte.
    for name in sorted(wanted):
        candidates=[]
        for key in (name,"mod.battles."+name,"mod.zones."+name):
            v=known.get(key)
            if v and v.get("source","").startswith(prefix) and v.get("original_png_sha256"):
                candidates.append(v)
        for v in candidates:
            p=source_root/v["source"][len(prefix):]
            if not p.is_file(): continue
            raw=p.read_bytes()
            if sha(raw)!=v["original_png_sha256"]:
                raise ValueError("Retained original PNG SHA256 mismatch: "+str(p))
            direct(name,raw,v["source"])
            break
    def existing(name):
        for key in (name,"mod.battles."+name,"mod.zones."+name):
            for manifest in (known,extras):
                v=manifest.get(key)
                if v and (assets/v["file"]).is_file():
                    if sha((assets/v["file"]).read_bytes())!=v["sha256"]:
                        raise ValueError("Existing original sprite SHA256 mismatch: "+v["file"])
                    return True
        return False
    missing={n for n in wanted if n not in recovered and not existing(n)}
    apk_arg=os.environ.get("RF_ORIGINAL_APK","")
    if apk_arg and missing:
        sys.path.insert(0,str(root/"tools"))
        from serial import objects
        from probe import unpack
        from import_apk import named
        from import_ui import texture
        # The exact atlas prefix comes from the original Sprite name.
        prefixes={n.split(".",1)[0].lower() for n in missing}
        bundle_catalog=json.loads((root/"analysis/bundle_catalog.json").read_text())
        apk_report=json.loads((root/"analysis/apk_report.json").read_text())
        sources={b["name"] for b in bundle_catalog if any(t.lower().removesuffix("_low") in prefixes for t in b.get("textures",[]))}
        sources.update(t["source"] for t in apk_report["textures"] if t["name"].lower().removesuffix("_low") in prefixes)
        found={}
        def scan(raw,source,resources):
            objs=list(objects(raw))
            tex={pid:d for pid,cls,d in objs if cls==28}
            cache={}
            for pid,cls,d in objs:
                if cls!=213: continue
                n,off=named(d)
                if n not in missing: continue
                try:
                    file_id,tid=struct.unpack_from("<iq",d,off+100)
                    if file_id!=0 or tid not in tex: raise ValueError("External texture PPtr not decoded")
                    tn,_=named(tex[tid])
                    rank=1 if tn.lower().endswith("_low") else 2
                    if tid not in cache: cache[tid]=texture(tex[tid],resources)
                    im,fmt=cache[tid]
                    rect=struct.unpack_from("<4f",d,off)
                    x,y,w,h=map(round,rect)
                    if not all(abs(v-round(v))<0.01 for v in rect) or not (x>=0 and y>=0 and w>0 and h>0 and x+w<=im.width and y+h<=im.height):
                        raise ValueError("Invalid source Sprite rect: "+repr(rect))
                    crop=im.crop((x,im.height-y-h,x+w,im.height-y))
                    m={"rank":rank,"sprite":n,"path_id":pid,"texture_path_id":tid,"texture":tn,"texture_format":fmt,"rect":list(rect),"rgba_sha256":sha(crop.tobytes())}
                    found.setdefault(n,[]).append((rank,crop,source,m))
                except Exception as e: failures.append({"source":source,"name":n,"error":str(e)})
        with tempfile.TemporaryDirectory(prefix="rf-map-apk-") as tmp:
            candidate=Path(apk_arg)
            if candidate.is_dir():
                apks=sorted(candidate.glob("*.apk"))
                parts=sorted(candidate.glob("SF2_mod.zip.[0-9][0-9][0-9]"))
                if len(apks)==1 and not parts:
                    candidate=apks[0]
                elif parts and not apks:
                    assert [int(p.suffix[1:]) for p in parts]==list(range(1,len(parts)+1)), "Incomplete original archive parts"
                    candidate=Path(tmp)/"source.zip"
                    with candidate.open("wb") as out:
                        for part in parts:
                            with part.open("rb") as src: shutil.copyfileobj(src,out,1024*1024)
                else: raise ValueError("Supply exactly one original APK or one contiguous split archive")
            with zipfile.ZipFile(candidate) as outer:
                nested=[n for n in outer.namelist() if n.lower().endswith(".apk")]
                if "AndroidManifest.xml" not in outer.namelist() and len(nested)==1:
                    candidate=Path(tmp)/"source.apk"
                    with outer.open(nested[0]) as src,candidate.open("wb") as out: shutil.copyfileobj(src,out,1024*1024)
            with zipfile.ZipFile(candidate) as apk:
                entries=set(apk.namelist())
                def read(src):
                    info=apk.getinfo(src)
                    if expected.get(src)!=(info.file_size,info.CRC):
                        raise ValueError("Original APK does not match retained entry catalog: "+src)
                    return apk.read(src)
                for name in sorted(missing):
                    for folder in ("zones","battles"):
                        src=prefix+folder+"/"+name+".png"
                        if src in entries:
                            direct(name,read(src),src)
                            break
                missing.difference_update(recovered)
                for src in sorted(sources):
                    try:
                        raw=read(src)
                        if raw.startswith(b"UnityFS\0"):
                            parts=unpack(raw)
                            resources={k.decode().split("/")[-1]:v for k,v in parts if k.endswith((b".resS",b".resource"))}
                            for k,data in parts:
                                if not k.endswith((b".resS",b".resource")): scan(data,src+":"+k.decode(),resources)
                        else: scan(raw,src,{})
                    except Exception as e: failures.append({"source":src,"error":str(e)})
        for name,options in sorted(found.items()):
            best=max(v[0] for v in options)
            winners=[v for v in options if v[0]==best]
            if len({(v[3]["rgba_sha256"],tuple(v[1].size)) for v in winners})!=1:
                failures.append({"name":name,"error":"Ambiguous distinct source Sprites","sources":[v[2] for v in winners]})
                continue
            _,im,src,meta=winners[0]
            save(name,im,src,meta)
    unresolved=sorted(n for n in wanted if n not in recovered and not existing(n))
    result={"recovered":recovered,"requested":sorted(wanted),"unresolved":unresolved,"decode_failures":failures,"original_apk_supplied":bool(apk_arg)}
    (root/"analysis/original_map_recovery.json").write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8")
    print("Original map recovery:",len(recovered),"exact resources;",len(unresolved),"unresolved identities")
    return recovered
