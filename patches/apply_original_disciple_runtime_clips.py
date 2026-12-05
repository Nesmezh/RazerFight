#!/usr/bin/env python3
"""Populate the runtime point catalogue from APK-derived original frame buffers.

The existing tools/bake.py stores [x - NPivot.x, y]; tools/build_physics.py
stores the unmodified NPivot.x track. Reuse those mappings. The dynamic
geometry renderer does not upload or sample baked atlas sprites, so the
same unused atlas metadata as the existing ragdoll/reaction clips is used.
No animation key is aliased to an unrelated clip.
"""
import hashlib,json,math,struct
from pathlib import Path
R=Path.cwd()
NAMES={"DoubleSweep":"double_sweep","DoubleJumpKick":"double_jump_kick",
       "TwoFootJumpKick":"two_foot_jump_kick","ElbowStrike":"elbow_strike",
       "BackFlipKick":"back_flip_kick","FrontFlip":"front_flip","BackFlip":"back_flip",
       "DoubleStepForward":"double_step_forward","BackHandflip":"back_handflip","DashBackwards":"dash_backwards"}
MOVEMENT={"FrontFlip","BackFlip","DoubleStepForward","BackHandflip","DashBackwards"}
def read(p):return json.loads((R/p).read_text())
def save(p,v):(R/p).write_text(json.dumps(v,separators=(",",":"),allow_nan=False),encoding="utf-8")
raw=read("analysis/native_transition_raw_frames.json")
clips=read("assets/fight/clips.json")
phys=read("assets/equipment/physics.json")
timing=read("assets/data/combat_timing.json")
depth=read("assets/equipment/ragdoll.json")["depth"]
def parse(name):
    info=raw[name]
    b=(R/info["source"]).read_bytes()
    assert hashlib.sha256(b).hexdigest()==info["sha256"],name
    n,=struct.unpack_from("<I",b)
    off=4;frames=[];roots=[]
    for i in range(n):
        marker,count=struct.unpack_from("<BI",b,off);off+=5
        assert count>=67 and off+count*12<=len(b),(name,i)
        pts=list(struct.iter_unpack("<fff",b[off:off+count*12]))
        assert all(math.isfinite(x) for p in pts for x in p),(name,i)
        x=pts[18][0];roots.append(x)
        assert info["frames"][i]==[marker,count,*struct.unpack_from("<III",b,off+18*12)]
        frames.append([[p[0]-x,p[1]] for p in pts]);off+=count*12
    assert off==len(b) or (off+1==len(b) and b[off:]==b"\1"),name
    assert n==len(info["frames"])==depth[name]["frames"],name
    return frames,roots
# Validate coordinate conversion against existing authored point animation,
# not a guessed sign, scale, or floor adjustment.
references=[]
for name in ("front_kick","low_kick","high_punch","front_jump_kick","stance_idle"):
    if name not in raw or name not in clips["clips"] or name not in depth:continue
    frames,roots=parse(name)
    existing=clips["clips"][name]["frames"]
    assert len(existing)==len(frames),name
    for actual,expected in zip(existing,frames):
        assert len(actual["points"])==len(expected),name
        assert all(math.isclose(a,b,abs_tol=1e-5,rel_tol=0.) for u,v in zip(actual["points"],expected) for a,b in zip(u,v)),(name,"point conversion")
    if name in phys["tracks"]:assert phys["tracks"][name]==roots,(name,"root track")
    references.append(name)
assert references,"No existing original clips available to verify conversion"
assert clips["pages"]>0
report=[]
for name,key in NAMES.items():
    frames,roots=parse(key)
    assert name in phys["moves"],(name,"source move")
    attack=phys["moves"][name]["attacks"]
    assert len(attack)==(0 if name in MOVEMENT else 2 if name in {"DoubleSweep","DoubleJumpKick"} else 1),name
    assert name+"|"+key in timing["moves"],(name,"source timing")
    # Keep any existing original rows only if all actual coordinates match.
    row={"fps":30.0,"frames":[{"page":0,"rect":[0.]*4,"offset":[0.]*2,"size":[0.]*2,"points":p} for p in frames],
         "source":key+".bytes","armed":False}
    if key in clips["clips"]:
        existing=clips["clips"][key]
        if name in MOVEMENT:
            # Keep source metadata on existing clips; validate all authored points.
            assert existing["fps"]==row["fps"] and len(existing["frames"])==len(frames),key
            for a,b in zip(existing["frames"],frames):
                assert len(a["points"])==len(b) and all(math.isclose(x,y,abs_tol=1e-5,rel_tol=0.) for u,v in zip(a["points"],b) for x,y in zip(u,v)),key
            row=existing
        else: assert existing==row,(key,"unexpected existing runtime clip")
    if key in phys["tracks"]:assert phys["tracks"][key]==roots,key
    clips["clips"][key]=row
    phys["tracks"][key]=roots
    if name in {"DoubleStepForward","BackHandflip","DashBackwards"}:
        # WallDash variants can share double_step_forward.bytes. Keep a
        # preexisting mapping only if it is an actual source Move for
        # this very clip. Explicit action selection must use the exact
        # Move name, not this generic by-clip alias.
        import xml.etree.ElementTree as ET
        xml=ET.parse(R/"source_data/config/animations/moves.xml").getroot().find("Moves")
        rows=[m for m in xml if m.get("Name")==name and Path(m.get("FileName","")).stem.lower()==key]
        assert len(rows)==1 and rows[0].get("Type")=="MOVE"
        move=rows[0];direction="Forward" if name=="DoubleStepForward" else "Back"
        assert [(k.get("Type"),k.get("PressType")) for k in move.findall("./Conditions//Key")]==[(direction,"Tap"),(direction,"Tap")]
        assert int(move.get("FirstFrame"))==(5 if direction=="Forward" else 3)
        assert move.get("MidFrames")=="2" and move.get("Priority")=="20"
        assert all(len(p)==67 for p in frames)
        assert move.get("MirrorNode")=="NHeel_1"
        align=move.find("Align")
        assert align is not None and align.attrib=={"Axis":"X|Z"}
        assert align.find("Pivot").attrib=={"Object":"Nodes","Part":"NHeel_2"}
        assert align.find("Position").attrib=={"Player":"Me","Object":"Pivot"}
        if direction=="Back":
            distance=move.find("./Conditions/Distance")
            assert distance.attrib=={"Min":"51","Axis":"X"}
            assert distance.find("From").attrib=={"Player":"Me","Object":"Wall","Part":"Back"}
            assert distance.find("To").attrib=={"Player":"Me","Object":"Nodes","Part":"NHeel_2"}
            armors=move.findall("./Locks//Item[@Type='Armor']")
            assert len(armors)==1 and armors[0].get("Name")=="BODY_GATEKEEPER"
            assert armors[0].get("Not","0")==("1" if name=="BackHandflip" else "0")
        valid={m.get("Name") for m in xml if Path(m.get("FileName","")).stem.lower()==key}
        if key in phys["by_clip"]:assert phys["by_clip"][key] in valid,(key,phys["by_clip"][key])
        else:phys["by_clip"][key]=name
        assert all(len(p)==67 for p in frames)
        assert not attack
    else:
        if key in phys["by_clip"]:assert phys["by_clip"][key]==name,key
        phys["by_clip"][key]=name
    report.append({"move":name,"clip":key,"frames":len(frames),"attacks":len(attack),"sha256":raw[key]["sha256"]})
save("assets/fight/clips.json",clips)
save("assets/equipment/physics.json",phys)
save("analysis/native_disciple_runtime_clips.json",{"reference_clips":references,"clips":report})
print("RF_DISCIPLE_RUNTIME_CLIPS",json.dumps(report))

# Import byte-verified Itu frames before the shared native absolute catalogue.
from apply_original_itu_pack import import_itu
import_itu(R)
