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
NAMES={"Sweep":"sweep","DoubleSweep":"double_sweep","TitanLowKick":"titan_low_kick","SuckerKick":"sucker_kick","DoubleJumpKick":"double_jump_kick",
       "TwoFootJumpKick":"two_foot_jump_kick","ElbowStrike":"elbow_strike",
       "BackFlipKick":"back_flip_kick","Duck":"duck","FrontFlip":"front_flip","BackFlip":"back_flip",
       "DoubleStepForward":"double_step_forward","BackHandflip":"back_handflip","DashBackwards":"dash_backwards",
       "WallJump_50":"wall_jump_4","WallJump_100":"wall_jump_2",
       "WallJump_200":"wall_jump","WallJump_250":"wall_jump_3"}
ORDINARY_KICKS={"HighKneeUp":"high_knee_up","BackKick":"back_kick",
                "ReverseJumpKick":"reverse_jump_kick","ShortJumpKick":"short_jump_kick",
                "AxeKick":"air_axe_kick","DodgeReverseKick":"dodge_reverse_kick","DodgeKick":"dodge_kick"}
NAMES.update(ORDINARY_KICKS)
WALL_JUMPS={"WallJump_50","WallJump_100","WallJump_200","WallJump_250"}
MOVEMENT={"Duck","FrontFlip","BackFlip","DoubleStepForward","BackHandflip","DashBackwards"}|WALL_JUMPS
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
    if name in ORDINARY_KICKS:
        import xml.etree.ElementTree as ET
        tree=ET.parse(R/"source_data/config/animations/moves.xml").getroot()
        rows=[m for m in tree.findall("./Moves/Move") if m.get("Name")==name]
        assert len(rows)==1 and rows[0].get("FileName")==key+".bytes",(name,key)
        assert len(rows[0].findall("./Intervals/Interval[@Type='Attack']"))==len(attack),(name,"source hit windows")
    if name=="Duck":
        import xml.etree.ElementTree as ET
        tree=ET.parse(R/"source_data/config/animations/moves.xml").getroot()
        rows=[m for m in tree.findall("./Moves/Move") if m.get("Name")=="Duck"]
        assert len(rows)==1 and rows[0].get("FileName")=="duck.bytes"
        assert [(k.get("Type"),k.get("PressType")) for k in rows[0].findall("./Conditions//Key")]==[("Down","Tap")]
        assert not attack and all(len(p)==67 for p in frames)
        print("RF_DUCK_CLIP_IMPORTED",len(frames),raw[key]["sha256"],flush=True)
    if name=="Sweep":
        import xml.etree.ElementTree as ET
        tree=ET.parse(R/"source_data/config/animations/moves.xml").getroot()
        rows=[m for m in tree.findall("./Moves/Move") if m.get("Name")=="Sweep"]
        assert len(rows)==1
        move=rows[0]
        assert move.get("FileName")=="sweep.bytes" and move.get("FirstFrame")=="2"
        assert move.get("MidFrames")=="2" and move.get("Priority")=="120"
        assert [(k.get("Type"),k.get("PressType")) for k in move.findall("./Conditions//Key")]==[("Kick","Tap"),("Down","Hold")]
        hits=move.findall("./Intervals/Interval[@Type='Attack']")
        assert len(hits)==1 and (hits[0].get("ID"),hits[0].get("Start"),hits[0].get("End"))==("11","9","11")
        assert all(len(p)==67 for p in frames)
    if name=="TitanLowKick":
        import xml.etree.ElementTree as ET
        tree=ET.parse(R/"source_data/config/animations/moves.xml").getroot()
        rows=[m for m in tree.findall("./Moves/Move") if m.get("Name")==name]
        assert len(rows)==1,name
        move=rows[0]
        assert move.get("FileName")=="titan_low_kick.bytes"
        assert move.get("FirstFrame")=="1" and move.get("MidFrames")=="2"
        assert move.get("Priority")=="160" and move.get("PackName")=="ZONE_7_3"
        assert move.get("MirrorNode")=="NHeel_1"
        assert [i.attrib for i in move.findall("./Locks/Item")]==[
            {"Type":"Weapon","SubType":"TitanGiantSword"},{"Type":"Skeleton","SubType":"Skeleton"}]
        assert [(k.get("Type"),k.get("PressType")) for k in move.findall("./Conditions//Key")]==[("Kick","Tap"),("Down","Hold")]
        assert move.find("./Conditions/Distance") is None
        assert move.find("./Tactics/Conditions/Distance").attrib=={"Max":"200","Axis":"X"}
        assert move.find("./Intervals/Interval[@Name='Uninterrupt']").get("End")=="22"
        assert move.find("./Intervals/Interval[@Type='Block']").get("Start")=="23"
        hits=move.findall("./Intervals/Interval[@Type='Attack']")
        assert len(hits)==1 and (hits[0].get("ID"),hits[0].get("Start"),hits[0].get("End"))==("15","11","13")
        hit=hits[0]
        assert [e.get("Name") for e in hit.findall("./AttackingParts/Edge")]==["ECalf_1","EInstep_1","EToe_1","EFoot_1"]
        assert hit.find("Damage").attrib=={"Value":"0.08"}
        assert hit.find("Damage/Damage").attrib=={"Type":"UnarmedDamage"}
        assert hit.find("Impulse").attrib=={"X":"345","Y":"0","Z":"245"}
        assert hit.find("Hit").attrib=={"Name":"LowHeavy"}
        assert [(e.get("Name"),e.get("Frame")) for e in move.findall("./Actions/Sound")]==[("snd_titan_attack1","3"),("snd_super_hit2","13")]
        assert len(frames)>23 and all(len(p)>=67 for p in frames)
        print("RF_TITAN_LOW_KICK_SOURCE",json.dumps({"frames":len(frames),"sha256":raw[key]["sha256"],"move":dict(move.attrib),"attack":dict(hit.attrib),"sounds":[dict(e.attrib) for e in move.findall("./Actions/Sound")]}),flush=True)
    if name=="SuckerKick":
        import xml.etree.ElementTree as ET
        tree=ET.parse(R/"source_data/config/animations/moves.xml").getroot()
        rows=[m for m in tree.findall("./Moves/Move") if m.get("Name")==name]
        assert len(rows)==1,name
        move=rows[0]
        assert move.get("FileName")=="sucker_kick.bytes"
        assert move.get("FirstFrame")=="2" and move.get("MidFrames")=="2"
        assert move.get("Priority")=="165" and move.get("MirrorNode")=="NHeel_1"
        assert [(k.get("Type"),k.get("PressType")) for k in move.findall("./Conditions//Key")]==[("Kick","Tap"),("Down","Hold")]
        groups=move.findall("./Conditions/Operator")
        distances=groups[0].findall("Distance")
        assert groups[0].attrib=={"Type":"Or"} and len(distances)==6
        assert [d.find("To").get("Part") for d in distances]==["NPivot","NTop","NKnee_1","NKnee_2","NHeel_1","NHeel_2"]
        for d in distances:
            assert d.attrib=={"Max":"110","Axis":"X"}
            assert d.find("From").attrib=={"Player":"Me","Object":"Pivot"}
            assert d.find("To").get("Player")=="Enemy" and d.find("To").get("Object")=="Nodes"
        assert groups[1].attrib=={"Type":"Or"}
        assert [e.attrib for e in groups[1].findall("CurrentAnimation")]==[{"Name":"Fall","Player":"Enemy"},{"Name":"Physical","Player":"Enemy"}]
        assert move.find("./Intervals/Interval[@Name='Uninterrupt']").get("End")=="18"
        assert move.find("./Intervals/Interval[@Type='Block']").get("Start")=="19"
        assert move.find("./Intervals/Interval[@Name='Throwable']").get("Start")=="19"
        hits=move.findall("./Intervals/Interval[@Type='Attack']")
        assert len(hits)==1 and (hits[0].get("ID"),hits[0].get("Start"),hits[0].get("End"))==("17","8","9")
        hit=hits[0]
        assert [e.get("Name") for e in hit.findall("./AttackingParts/Edge")]==["EThigh_1","ECalf_1","EInstep_1","EToe_1","EFoot_1"]
        assert hit.find("Damage").attrib=={"Value":"0.08"}
        assert hit.find("Damage/Damage").attrib=={"Type":"UnarmedDamage"}
        assert hit.find("Impulse").attrib=={"X":"245","Y":"0","Z":"245"}
        assert hit.find("Hit").attrib=={"Name":"LowHeavy"}
        assert [(e.get("Name"),e.get("Frame"),e.get("Voice")) for e in move.findall("./Actions/Sound")]==[("snd_m_pl_attack4","8","Male"),("snd_low_pl_attack4","8","MaleLow"),("snd_f_pl_attack4","8","Female"),("snd_swish5","9",None)]
        assert len(frames)>19 and all(len(p)>=67 for p in frames)
        print("RF_SUCKER_KICK_SOURCE",json.dumps({"frames":len(frames),"sha256":raw[key]["sha256"],"move":dict(move.attrib),"attack":dict(hit.attrib),"sounds":[dict(e.attrib) for e in move.findall("./Actions/Sound")]}),flush=True)
    # Keep any existing original rows only if all actual coordinates match.
    row={"fps":30.0,"frames":[{"page":0,"rect":[0.]*4,"offset":[0.]*2,"size":[0.]*2,"points":p} for p in frames],
         "source":key+".bytes","armed":False}
    if key in clips["clips"]:
        existing=clips["clips"][key]
        if name in MOVEMENT or name in ORDINARY_KICKS:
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
    elif name in WALL_JUMPS:
        # PvP variants share the same source frame buffers. Do not
        # substitute their Move identity in the future controller.
        import xml.etree.ElementTree as ET
        xml=ET.parse(R/"source_data/config/animations/moves.xml").getroot().find("Moves")
        valid={m.get("Name") for m in xml if Path(m.get("FileName","")).stem.lower()==key}
        assert name in valid and name+"_PVP" in valid and all(len(p)==67 for p in frames)
        if key in phys["by_clip"]:assert phys["by_clip"][key] in valid,(key,phys["by_clip"][key])
        else:phys["by_clip"][key]=name
    elif name in ORDINARY_KICKS:
        # Keep a valid shared-clip mapping; explicit Move identity is
        # resolved independently by the ordinary-kick runtime bridge.
        valid={m.get("Name") for m in tree.findall("./Moves/Move") if Path(m.get("FileName","")).stem.lower()==key}
        assert name in valid
        if key in phys["by_clip"]:assert phys["by_clip"][key] in valid,(key,phys["by_clip"][key])
        else:phys["by_clip"][key]=name
    else:
        if key in phys["by_clip"]:assert phys["by_clip"][key]==name,key
        phys["by_clip"][key]=name
    report.append({"move":name,"clip":key,"frames":len(frames),"attacks":len(attack),"sha256":raw[key]["sha256"]})
# Preserve exact Move rows, including shared-clips, PVP exclusions,
# source wall intervals and NoWallRepulsion. The Rust candidate catalogue
# is validated against this APK-derived XML before it is compiled.
import xml.etree.ElementTree as ET
xml=ET.parse(R/"source_data/config/animations/moves.xml").getroot().find("Moves")
# Validate the actual advanced Keys groups separately from their imported
# frame buffers; the perk/other predicates remain authoritative.
advanced_keys={
 "DoubleSweep":[("Kick","Tap"),("Kick","Tap"),("Down","Hold")],
 "DoubleJumpKick":[("Kick","Tap"),("Kick","Tap"),("Up","Hold")],
 "TwoFootJumpKick":[("Kick","Tap"),("Kick","Tap"),("Down-Forward","Hold")],
 "ElbowStrike":[("Punch","Tap"),("Down-Back","Hold")],
 "BackFlipKick":[("Kick","Tap"),("Kick","Tap"),("Up-Back","Hold")],
}
for name,expected in advanced_keys.items():
    rows=[m for m in xml if m.get("Name")==name]
    assert len(rows)==1,name
    groups=[[(k.get("Type"),k.get("PressType")) for k in g.findall("Key")]
            for g in rows[0].findall("./Conditions//Keys")]
    assert groups==[expected],(name,groups)
wall_specs=[
 ("WallJump_50","wall_jump_4",None,100,-50,17),
 ("WallJump_100","wall_jump_2",100,150,-125,17),
 ("WallJump_200","wall_jump",150,230,-200,18),
 ("WallJump_250","wall_jump_3",230,300,-250,19),
 ("WallDashForward_50","double_step_forward",None,100,-50,13),
 ("WallDashForward_100","double_step_forward",100,150,-125,13),
]
wall_rows=[]
for base,key,lo,hi,shift,evade in wall_specs:
    is_dash=base.startswith("WallDash")
    for pvp in ([False] if is_dash else [False,True]):
        name=base+("_PVP" if pvp else "")
        rows=[m for m in xml if m.get("Name")==name]
        assert len(rows)==1,name
        m=rows[0]
        assert Path(m.get("FileName")).stem.lower()==key
        assert m.get("Type")=="MOVE" and m.get("Priority")=="50"
        assert m.get("FirstFrame")==("5" if is_dash else "3") and m.get("MidFrames")=="2"
        assert m.get("NoWallRepulsion")=="1" and m.get("MirrorNode")=="NHeel_1"
        assert m.get("TacticWalNode")=="NHeel_1" and int(m.get("TacticWallShift"))==shift
        cond=m.find("Conditions")
        key_groups=[[(k.get("Type"),k.get("PressType")) for k in g.findall("Key")] for g in cond.findall(".//Keys")]
        assert key_groups==[[("Up-Back","Tap")],[("Back","Tap"),("Back","Tap")]],name
        d=cond.find("Distance")
        expected={"Axis":"X","Max":str(hi)}
        if lo is not None:expected["Min"]=str(lo)
        assert d.attrib==expected,name
        assert d.find("From").attrib=={"Player":"Me","Object":"Wall","Part":"Back"}
        assert d.find("To").attrib=={"Player":"Me","Object":"Nodes","Part":"NHeel_1"}
        battle=cond.find("BattleType")
        assert battle.get("Value")=="FightPVP" and battle.get("Not","0")==("0" if pvp else "1")
        armor=m.findall("./Locks//Item[@Type='Armor']")
        if pvp:assert not armor
        else:
            assert len(armor)==1 and armor[0].get("Name")=="BODY_GATEKEEPER"
            assert armor[0].get("Not","0")==("0" if is_dash else "1")
        align=m.find("Align")
        assert align.attrib=={"Axis":"X|Z"}
        assert align.find("Pivot").attrib==({"Object":"Nodes","Part":"NHeel_2"} if is_dash else {"Object":"Animation"})
        assert align.find("Position").attrib==({"Player":"Me","Object":"Pivot"} if is_dash else {"Player":"Me","Object":"Wall","Part":"Back"})
        intervals={i.get("Name",i.get("Type")):i.attrib for i in m.findall("./Intervals/Interval")}
        assert intervals["Evade"]["Type"]=="Invulnerable" and int(intervals["Evade"]["End"])==evade
        assert intervals["Uninterrupt"]["Start"]=="5" and intervals["Uninterrupt"]["End"]==("13" if is_dash else "33")
        assert intervals["SemiUninterrupt"]["End"]=="4"
        assert intervals["Block"]["Start"]==intervals["Throwable"]["Start"]==("14" if is_dash else "34")
        assert m.find("./Events/KeyPressed") is not None and m.find("./Events/AnimationEnd") is not None
        assert m.find("./Events/IntervalEnd[@Name='Uninterrupt']") is not None
        assert name in phys["moves"] and not phys["moves"][name]["attacks"],name
        assert name+"|"+key in timing["moves"],name
        assert key in clips["clips"] and key in phys["tracks"],key
        wall_rows.append({"name":name,"clip":key,"min":lo,"max":hi,"pvp":pvp,
            "gatekeeper":None if pvp else is_dash,"priority":50,"first":int(m.get("FirstFrame")),
            "midframes":2,"tactic_wall_shift":shift,"evade_end":evade,
            "no_wall_repulsion":m.get("NoWallRepulsion")=="1",
            "intervals":[dict(i.attrib) for i in m.findall("./Intervals/Interval")],
            "xml":ET.tostring(m,encoding="unicode")})
assert len(wall_rows)==10
save("assets/data/original_wall_moves.json",wall_rows)
print("RF_WALL_MOVES",json.dumps([{k:v for k,v in row.items() if k!="xml"} for row in wall_rows]),flush=True)
# This typed candidate selector is compiled with the game. It deliberately
# returns both boundary candidates until original tie selection is recovered.
(R/"src/original_wall_moves.rs").write_text((Path(__file__).parent/"original_wall_moves.rs").read_text(encoding="utf-8"),encoding="utf-8")
lib=R/"src/lib.rs"
lib_source=lib.read_text(encoding="utf-8")
assert "mod original_wall_moves;" not in lib_source
lib.write_text(lib_source+"\n#[allow(dead_code)] mod original_wall_moves;\n",encoding="utf-8")
# Import the original direction-change point tracks, including their
# physical root motion. These are not aliases to the idle animation.
direction_rows=[]
for m in xml:
    if "SetDirectionTransition" not in m.get("Template","").split("|"):continue
    name=m.get("Name");key=Path(m.get("FileName","")).stem.lower()
    assert m.get("Priority")=="2" and m.get("MirrorNode")=="NHeel_1"
    assert m.find("./Conditions/RoundStage").get("Name")=="Fight"
    assert m.find("./Conditions/CurrentAnimation").get("Name")=="ChangeDirection"
    assert m.find("./SetDirection/From").attrib=={"Player":"Me","Object":"Nodes","Part":"NPivot"}
    assert m.find("./SetDirection/To").attrib=={"Player":"Enemy","Object":"Nodes","Part":"NPivot"}
    frames,roots=parse(key)
    # Composite equipment uses additional authored attachment nodes. Keep them intact.
    assert all(len(p)>=67 for p in frames),key
    row={"fps":30.0,"frames":[{"page":0,"rect":[0.]*4,"offset":[0.]*2,"size":[0.]*2,"points":p} for p in frames],"source":key+".bytes","armed":True}
    if key in clips["clips"]:
        existing=clips["clips"][key]
        assert existing["fps"]==30. and len(existing["frames"])==len(frames),key
        for a,b in zip(existing["frames"],frames):
            assert len(a["points"])==len(b) and all(math.isclose(x,y,abs_tol=1e-5,rel_tol=0.) for u,v in zip(a["points"],b) for x,y in zip(u,v)),key
        row=existing
    if key in phys["tracks"]:assert phys["tracks"][key]==roots,key
    clips["clips"][key]=row;phys["tracks"][key]=roots
    direction_rows.append({"name":name,"clip":key,"frames":len(frames),"node_counts":sorted(set(map(len,frames))),"sha256":raw[key]["sha256"],"timing_available":name+"|"+key in timing["moves"],"physics_available":name in phys["moves"]})
assert len(direction_rows)==10
save("analysis/native_direction_runtime_clips.json",direction_rows)
print("RF_DIRECTION_RUNTIME_CLIPS",json.dumps(direction_rows),flush=True)

# The Lynx SF3 entrance and follow-up are source clips, not ordinary
# attack aliases. Retain all authored nodes and the original pivot track.
lynx_keys=("lynx_st","lynx_st_id")
lynx_frames={}
lynx_roots={}
lynx_report={"clips":{},"runtime_transition_enabled":False}
def same_points(a,b):
    return len(a)==len(b) and all(len(u)==len(v) and all(
        math.isclose(x,y,abs_tol=1e-5,rel_tol=0.) for x,y in zip(u,v))
        for u,v in zip(a,b))
for key in lynx_keys:
    frames,roots=parse(key)
    assert all(len(p)>=67 for p in frames),key
    assert len(frames)==99 if key=="lynx_st" else len(frames)>=41,(key,len(frames))
    lynx_frames[key]=frames
    lynx_roots[key]=roots
    if key in clips["clips"]:
        old=clips["clips"][key]["frames"]
        assert len(old)==len(frames) and all(
            same_points(f["points"],p) for f,p in zip(old,frames)),(key,"point conflict")
    else:
        clips["clips"][key]={"fps":30.0,"frames":[{"page":0,"rect":[0.]*4,
            "offset":[0.]*2,"size":[0.]*2,"points":p} for p in frames],
            "source":key+".bytes","armed":True}
    if key in phys["tracks"]:assert phys["tracks"][key]==roots,(key,"root conflict")
    phys["tracks"][key]=roots
    lynx_report["clips"][key]={"frames":len(frames),
        "node_counts":sorted(set(map(len,frames))),"sha256":raw[key]["sha256"],
        "source":raw[key]["source"],"depth_frames":depth[key]["frames"]}
# Prove the cinematic coordinate convention against its already imported
# opening clip. If it differs, keep the exact combat/raw assets but do not
# overwrite the cinematic cache or silently guess a conversion.
cinematic=read("assets/data/cinematic.json")
opening=cinematic["clips"].get("lynx_st",[])
opening_roots=cinematic["root_tracks"].get("lynx_st",[])
ref_ok=(len(opening)==len(lynx_frames["lynx_st"]) and all(
    len(p)>=67 and len(p)<=len(q) and same_points(p,q[:len(p)])
    for p,q in zip(opening,lynx_frames["lynx_st"])) and
    len(opening_roots)==len(lynx_roots["lynx_st"]) and all(
    isinstance(x,(int,float)) and math.isclose(x,y,abs_tol=1e-5,rel_tol=0.)
    for x,y in zip(opening_roots,lynx_roots["lynx_st"])))
lynx_report["cinematic_reference_verified"]=ref_ok
if ref_ok:
    node_counts=set(map(len,opening))
    assert len(node_counts)==1,node_counts
    node_count=next(iter(node_counts))
    if all(len(p)>=node_count for p in lynx_frames["lynx_st_id"]):
        idle_points=[p[:node_count] for p in lynx_frames["lynx_st_id"]]
        idle_roots=lynx_roots["lynx_st_id"]
        old=cinematic["clips"].get("lynx_st_id")
        old_roots=cinematic["root_tracks"].get("lynx_st_id")
        assert old is None or (len(old)==len(idle_points) and all(
            same_points(p,q) for p,q in zip(old,idle_points))),"Lynx cinematic point conflict"
        assert old_roots is None or old_roots==idle_roots,"Lynx cinematic root conflict"
        cinematic["clips"]["lynx_st_id"]=idle_points
        cinematic["root_tracks"]["lynx_st_id"]=idle_roots
        save("assets/data/cinematic.json",cinematic)
lynx_report["cinematic_idle_frames"]=len(cinematic["clips"].get("lynx_st_id",[]))
# Measure the raw seam at the declared indices. These are diagnostic
# offsets, not a claim that the native Align/MirrorNode executor is restored.
import xml.etree.ElementTree as ET
skeleton=ET.parse(R/"source_data/equipment/mdl_skeleton.xml").getroot()
standard=[n.tag for n in skeleton.find("Nodes")]
assert len(standard)==67 and standard[18]=="NPivot",standard
def absolute_nodes(key,index):
    data=(R/raw[key]["source"]).read_bytes()
    off=4
    for i in range(index+1):
        marker,count=struct.unpack_from("<BI",data,off);off+=5
        if i==index:return list(struct.iter_unpack("<fff",data[off:off+count*12]))
        off+=count*12
    raise AssertionError((key,index))
last=absolute_nodes("lynx_st",98)
first=absolute_nodes("lynx_st_id",1)
lynx_report["seam"]={"opening_raw_index":98,"idle_raw_index":1,
    "candidate_heel_offsets":{}}
for name in ("NHeel_1","NHeel_2"):
    i=standard.index(name)
    old=[last[i][0]-last[18][0],last[i][1],last[i][2]-last[18][2]]
    new=[first[i][0]-first[18][0],first[i][1],first[i][2]-first[18][2]]
    lynx_report["seam"]["candidate_heel_offsets"][name]=[x-y for x,y in zip(old,new)]

# The earlier cinematic binder runs before these clips are extracted.
# Resolve its pending descriptor only after raw import, verifying the
# authored follow-up alignment rather than inferring it from MirrorNode.
binding=read("analysis/fight_intro_source.json")
idle=binding["lynx_replay"]["start_idle"]
candidate=idle.get("candidate")
align_node=None
if idle.get("declaration_verified") and len(idle["source"])==1:
    groups=[ET.fromstring(e) for e in idle["source"][0]["selectors"]]
    align=[g for g in groups if g.tag=="Align"]
    if len(align)==1 and align[0].attrib=={"Axis":"X|Z"}:
        children=list(align[0])
        if len(children)==2 and children[0].tag=="Pivot" and children[1].tag=="Position":
            pivot=children[0].attrib
            if (pivot.get("Part") in ("NHeel_1","NHeel_2") and
                pivot=={"Object":"Nodes","Part":pivot["Part"]} and
                children[1].attrib=={"Player":"Me","Object":"Pivot"}):
                align_node=pivot["Part"]
ready=bool(candidate and align_node and binding["lynx_replay"]["bound"] and
    lynx_report["cinematic_reference_verified"] and lynx_report["cinematic_idle_frames"]>=41 and
    all(lynx_report["clips"][key]["node_counts"]==[67] for key in lynx_keys))
cinematic["lynx_start_idle"]=candidate if ready else None
cinematic["lynx_idle_align_node"]=align_node if ready else None
save("assets/data/cinematic.json",cinematic)
lynx_report["source_alignment_node"]=align_node
lynx_report["runtime_transition_enabled"]=ready
idle.update({"cinematic_frames":lynx_report["cinematic_idle_frames"],
    "root_frames":len(cinematic["root_tracks"].get("lynx_st_id",[])),
    "battle_frames":len(lynx_frames["lynx_st_id"]),"runtime_enabled":ready,
    "has_cinematic_range":lynx_report["cinematic_idle_frames"]>=41,
    "status":"port_stage_chain_bound" if ready else "source_alignment_or_coordinate_gate_unresolved"})
save("analysis/fight_intro_source.json",binding)
save("analysis/lynx_sf3_entry_import.json",lynx_report)
print("RF_LYNX_SF3_ENTRY_IMPORT",json.dumps(lynx_report),flush=True)

# Import HermitSwords' actual shared Sai entry assets without changing the
# runtime stage selector yet. Verify the existing cinematic opening against
# the recovered native buffer, and record the precise authored seam.
hermit_keys=("sai_stance","sai_stance_idle")
hermit_report={"clips":{},"runtime_transition_enabled":False}
hermit_frames={}
hermit_roots={}
for key in hermit_keys:
    frames,roots=parse(key)
    assert all(len(p)==67 for p in frames),(key,"expected standard skeleton")
    assert len(frames)==40 if key=="sai_stance" else len(frames)>3,(key,len(frames))
    hermit_frames[key]=frames
    hermit_roots[key]=roots
    if key in clips["clips"]:
        old=clips["clips"][key]["frames"]
        assert len(old)==len(frames) and all(same_points(f["points"],p) for f,p in zip(old,frames)),(key,"point conflict")
    else:
        clips["clips"][key]={"fps":30.0,"frames":[{"page":0,"rect":[0.]*4,
            "offset":[0.]*2,"size":[0.]*2,"points":p} for p in frames],
            "source":key+".bytes","armed":True}
    if key in phys["tracks"]:assert phys["tracks"][key]==roots,(key,"root conflict")
    phys["tracks"][key]=roots
    hermit_report["clips"][key]={"frames":len(frames),"nodes":67,
        "sha256":raw[key]["sha256"],"source":raw[key]["source"],"depth_frames":depth[key]["frames"]}
opening=cinematic["clips"].get("sai_stance",[])
opening_roots=cinematic["root_tracks"].get("sai_stance",[])
hermit_report["cinematic_reference_verified"]=(len(opening)==40 and
    all(same_points(p,q[:len(p)]) for p,q in zip(opening,hermit_frames["sai_stance"])) and
    len(opening_roots)==40 and all(math.isclose(x,y,abs_tol=1e-5,rel_tol=0.)
    for x,y in zip(opening_roots,hermit_roots["sai_stance"])))
last=absolute_nodes("sai_stance",39)
first=absolute_nodes("sai_stance_idle",3)
hermit_report["seam"]={"opening_raw_index":39,"idle_raw_index":3,"alignment_node":"NHeel_2","axis":"X|Z",
    "candidate_heel_offsets":{}}
for name in ("NHeel_1","NHeel_2"):
    i=standard.index(name)
    old=[last[i][0]-last[18][0],last[i][1],last[i][2]-last[18][2]]
    new=[first[i][0]-first[18][0],first[i][1],first[i][2]-first[18][2]]
    hermit_report["seam"]["candidate_heel_offsets"][name]=[x-y for x,y in zip(old,new)]
for row in binding.get("hermit_candidates",[]):
    if row["clip"] in hermit_frames:
        row["battle_frames"]=len(hermit_frames[row["clip"]])
        row["raw_imported"]=True
# Gate playback on the exact right-side and follow-up declarations.
def hermit_verified(row, name, key, first, phase, priority):
    a=row["attributes"]
    if (a.get("Name")!=name or row["clip"]!=key or phase not in a.get("Template","").split("|") or
        any(a.get(k)!=v for k,v in {"FirstFrame":str(first),"MidFrames":"2","Priority":str(priority),
            "EndsStage":"1","MirrorNode":"NHeel_1"}.items()) or a.get("EndFrame","0")!="0"):
        return False
    groups={e.tag:e for e in map(ET.fromstring,row["selectors"])}
    align=groups.get("Align")
    locks=groups.get("Locks")
    cond=groups.get("Conditions")
    events=groups.get("Events")
    if align is None or align.attrib!={"Axis":"X|Z"} or [(e.tag,e.attrib) for e in align]!=[
        ("Pivot",{"Object":"Nodes","Part":"NHeel_2"}),("Position",{"Player":"Me","Object":"Pivot"})]:
        return False
    if locks is None or len(locks)!=2 or not any(e.tag=="Item" and e.attrib=={"Type":"Skeleton","SubType":"Skeleton"} for e in locks):
        return False
    op=next((e for e in locks if e.tag=="Operator" and e.attrib=={"Type":"Or"}),None)
    if op is None or len(op)!=2 or {tuple(sorted(e.attrib.items())) for e in op if e.tag=="Item"}!={
        (("SubType","Sai"),("Type","Weapon")),(("SubType","HermitSwords"),("Type","Weapon"))}:
        return False
    if cond is None or events is None or len(cond)!=1 or len(events)!=1:return False
    if phase=="StanceRight":
        return (a.get("NoInterpolationFrames")=="1" and a.get("CameraCOMAlignStage")=="StartStance" and
            cond[0].tag=="Player" and cond[0].attrib=={"Number":"2"} and
            events[0].tag=="RoundStageStart" and events[0].attrib=={"Name":"StartStance"})
    return (events[0].tag=="AnimationEnd" and not events[0].attrib and
        cond[0].tag=="Operator" and cond[0].attrib=={"Type":"Or"} and len(cond[0])==4 and
        {e.get("Name") for e in cond[0] if e.tag=="CurrentAnimation" and set(e.attrib)=={"Name"}}==
        {"StanceLeft","StanceRight","Win","$Move"})
rows=binding.get("hermit_candidates",[])
right=[r for r in rows if hermit_verified(r,"SaiStartStance-Right","sai_stance",4,"StanceRight",12)]
idle_rows=[r for r in rows if hermit_verified(r,"SaiStartStanceIdle","sai_stance_idle",3,"StartIdleStance",11)]
hermit_ready=(hermit_report["cinematic_reference_verified"] and len(right)==len(idle_rows)==1 and
    len(hermit_frames["sai_stance"])==40 and len(hermit_frames["sai_stance_idle"])==44)
cinematic["hermit_intro_right"]={"name":"SaiStartStance-Right","clip":"sai_stance","first":5,"end":40,"mid":2,
    "native_intro":True,"native_no_interp":True,"ends_stage":True} if hermit_ready else None
cinematic["hermit_start_idle"]={"name":"SaiStartStanceIdle","clip":"sai_stance_idle","first":4,"end":44,"mid":2,
    "native_intro":True,"native_no_interp":False,"ends_stage":True} if hermit_ready else None
save("assets/data/cinematic.json",cinematic)
hermit_report["runtime_transition_enabled"]=hermit_ready
hermit_report["source_declarations_verified"]=len(right)==len(idle_rows)==1
binding["hermit_import"]=hermit_report
save("analysis/fight_intro_source.json",binding)
save("analysis/hermit_entry_import.json",hermit_report)
print("RF_HERMIT_ENTRY_IMPORT",json.dumps(hermit_report),flush=True)

# June is an actual boss in the mod's replay map. Recover both original
# buffers, preserving their full rig even if it is larger than 67 nodes.
june_keys=("june_start","june_start_idle")
june_frames={}
june_roots={}
june_report={"clips":{},"runtime_transition_enabled":False}
for key in june_keys:
    frames,roots=parse(key)
    assert len(frames)==118 if key=="june_start" else len(frames)>2,(key,len(frames))
    june_frames[key]=frames
    june_roots[key]=roots
    if key in clips["clips"]:
        old=clips["clips"][key]["frames"]
        assert len(old)==len(frames) and all(same_points(f["points"],p) for f,p in zip(old,frames)),(key,"point conflict")
    else:
        clips["clips"][key]={"fps":30.0,"frames":[{"page":0,"rect":[0.]*4,
            "offset":[0.]*2,"size":[0.]*2,"points":p} for p in frames],
            "source":key+".bytes","armed":True}
    if key in phys["tracks"]:assert phys["tracks"][key]==roots,(key,"root conflict")
    phys["tracks"][key]=roots
    june_report["clips"][key]={"frames":len(frames),"node_counts":sorted(set(map(len,frames))),
        "sha256":raw[key]["sha256"],"source":raw[key]["source"],"depth_frames":depth[key]["frames"]}
opening=cinematic["clips"].get("june_start",[])
opening_roots=cinematic["root_tracks"].get("june_start",[])
june_report["cinematic_reference_verified"]=(len(opening)==118 and
    all(same_points(p,q[:len(p)]) for p,q in zip(opening,june_frames["june_start"])) and
    len(opening_roots)==118 and all(math.isclose(x,y,abs_tol=1e-5,rel_tol=0.)
    for x,y in zip(opening_roots,june_roots["june_start"])))
moves=ET.parse(R/"source_data/config/animations/moves.xml").getroot()
june_rows=[]
for m in moves.iter("Move"):
    if m.get("Name") not in {"RuinBringerStartStance-Left","RuinBringerStartStance-Right","RuinBringerStartStanceIdle"}:continue
    if not any(e.get("Type")=="Weapon" and e.get("SubType")=="RuinBringer" and e.get("Not")!="1"
               for e in m.findall("./Locks//Item")):continue
    june_rows.append({"attributes":dict(m.attrib),"selectors":[ET.tostring(e,encoding="unicode")
        for e in m if e.tag in {"Locks","Conditions","Events","Align","Actions"}]})
june_report["source_declarations"]=june_rows
last=absolute_nodes("june_start",117)
first=absolute_nodes("june_start_idle",2)
june_report["seam"]={"opening_raw_index":117,"idle_raw_index":2,"candidate_heel_offsets":{}}
for name in ("NHeel_1","NHeel_2"):
    i=standard.index(name)
    old=[last[i][0]-last[18][0],last[i][1],last[i][2]-last[18][2]]
    new=[first[i][0]-first[18][0],first[i][1],first[i][2]-first[18][2]]
    june_report["seam"]["candidate_heel_offsets"][name]=[x-y for x,y in zip(old,new)]
# Source-verified June right entry: its authored opening Align differs from
# the unshifted idle Align. Do not copy the Sai/Hermit root origin.
def june_verified(row, name, key, first, phase, priority, shift, weapon="RuinBringer", end="0"):
    a=row["attributes"]
    if (a.get("Name")!=name or Path(a.get("FileName","")).stem.casefold()!=key or
        phase not in a.get("Template","").split("|") or
        any(a.get(k)!=v for k,v in {"FirstFrame":str(first),"MidFrames":"2","Priority":str(priority),
            "EndsStage":"1","MirrorNode":"NHeel_1"}.items()) or a.get("EndFrame","0")!=end):
        return False
    groups={e.tag:e for e in map(ET.fromstring,row["selectors"])}
    align=groups.get("Align")
    target={"Player":"Me","Object":"Pivot"}
    if shift:target["ShiftX"]=str(shift)
    if align is None or align.attrib!={"Axis":"X|Z"} or [(e.tag,e.attrib) for e in align]!=[
        ("Pivot",{"Object":"Nodes","Part":"NHeel_2"}),("Position",target)]:
        return False
    locks=groups.get("Locks")
    if locks is None or len(locks)!=2 or {tuple(sorted(e.attrib.items())) for e in locks if e.tag=="Item"}!={
        (("SubType",weapon),("Type","Weapon")),(("SubType","Skeleton"),("Type","Skeleton"))}:
        return False
    cond=groups.get("Conditions"); events=groups.get("Events")
    if cond is None or events is None or len(cond)!=1 or len(events)!=1:return False
    if phase=="StanceRight":
        return (a.get("NoInterpolationFrames")=="1" and a.get("CameraCOMAlignStage")=="StartStance" and
            cond[0].tag=="Player" and cond[0].attrib=={"Number":"2"} and
            events[0].tag=="RoundStageStart" and events[0].attrib=={"Name":"StartStance"})
    return (events[0].tag=="AnimationEnd" and not events[0].attrib and
        cond[0].tag=="Operator" and cond[0].attrib=={"Type":"Or"} and len(cond[0])==4 and
        {e.get("Name") for e in cond[0] if e.tag=="CurrentAnimation" and set(e.attrib)=={"Name"}}==
        {"StanceLeft","StanceRight","Win","$Move"})
june_right=[r for r in june_rows if june_verified(r,"RuinBringerStartStance-Right","june_start",4,"StanceRight",12,-180)]
june_idle=[r for r in june_rows if june_verified(r,"RuinBringerStartStanceIdle","june_start_idle",2,"StartIdleStance",11,0)]
june_ready=(june_report["cinematic_reference_verified"] and len(june_right)==len(june_idle)==1 and
    all(june_report["clips"][key]["node_counts"]==[67] for key in june_keys))
cinematic["june_intro_right"]={"name":"RuinBringerStartStance-Right","clip":"june_start","first":5,"end":118,"mid":2,
    "native_intro":True,"native_no_interp":True,"ends_stage":True} if june_ready else None
cinematic["june_start_idle"]={"name":"RuinBringerStartStanceIdle","clip":"june_start_idle","first":3,
    "end":len(june_frames["june_start_idle"]),"mid":2,"native_intro":True,"native_no_interp":False,"ends_stage":True} if june_ready else None
cinematic["june_open_shift_x"]=-180.0 if june_ready else None
save("assets/data/cinematic.json",cinematic)
june_report.update({"source_declarations_verified":len(june_right)==len(june_idle)==1,
    "runtime_transition_enabled":june_ready,"opening_align":{"node":"NHeel_2","axis":"X|Z","shift_x":-180},
    "idle_align":{"node":"NHeel_2","axis":"X|Z","shift_x":0},
    "scope":"body physics plus scoped entry VFX; see right_entry_actions for unresolved native semantics"})
# Next playable replay: preserve Kibo's exact selectors and identify native
# buffers already available; never alias its idle window to June's.
kibo_rows=[]
for m in moves.iter("Move"):
    if m.get("Name") not in {"LightKatanaStartStance-Right","LightKatanaStartStanceIdle"}:continue
    if not any(e.get("Type")=="Weapon" and e.get("SubType")=="LightKatana" and e.get("Not")!="1"
               for e in m.findall("./Locks//Item")):continue
    key=Path(m.get("FileName","")).stem.casefold()
    kibo_rows.append({"attributes":dict(m.attrib),"selectors":[ET.tostring(e,encoding="unicode")
        for e in m if e.tag in {"Locks","Conditions","Events","Align","Actions","SetDirection"}],
        "clip":key,"raw_frames":len(raw.get(key,{}).get("frames",[])),
        "battle_frames":len(clips["clips"].get(key,{}).get("frames",[]))})
# Import the raw opening and idle even when a legacy 2D clip is already
# present. An explicit native EndFrame=39 is inclusive, hence ClipRef.end=40.
kibo_keys=("katana_stance","katana_stance_idle")
kibo_frames={};kibo_roots={}
kibo_report={"source_declarations":kibo_rows,"clips":{},"runtime_transition_enabled":False}
for key in kibo_keys:
    frames,roots=parse(key)
    kibo_frames[key]=frames;kibo_roots[key]=roots
    if key in clips["clips"]:
        old=clips["clips"][key]["frames"]
        assert len(old)==len(frames) and all(same_points(f["points"],p) for f,p in zip(old,frames)),(key,"point conflict")
    else:
        clips["clips"][key]={"fps":30.0,"frames":[{"page":0,"rect":[0.]*4,
            "offset":[0.]*2,"size":[0.]*2,"points":p} for p in frames],
            "source":key+".bytes","armed":True}
    if key in phys["tracks"]:assert phys["tracks"][key]==roots,(key,"root conflict")
    phys["tracks"][key]=roots
    kibo_report["clips"][key]={"frames":len(frames),"node_counts":sorted(set(map(len,frames))),
        "sha256":raw[key]["sha256"],"source":raw[key]["source"],"depth_frames":depth[key]["frames"]}
opening=cinematic["clips"].get("katana_stance",[])
opening_roots=cinematic["root_tracks"].get("katana_stance",[])
kibo_open_count=len(kibo_frames["katana_stance"])
kibo_report["cinematic_reference_verified"]=(kibo_open_count>4 and len(opening)==kibo_open_count and
    all(len(p)>=67 and len(p)<=len(q) and same_points(p,q[:len(p)]) for p,q in zip(opening,kibo_frames["katana_stance"])) and
    len(opening_roots)==kibo_open_count and all(math.isclose(x,y,abs_tol=1e-5,rel_tol=0.)
    for x,y in zip(opening_roots,kibo_roots["katana_stance"])))
right=[row for row in kibo_rows if june_verified(row,"LightKatanaStartStance-Right","katana_stance",4,"StanceRight",12,0,"LightKatana")]
idle=[row for row in kibo_rows if june_verified(row,"LightKatanaStartStanceIdle","katana_stance_idle",2,"StartIdleStance",11,0,"LightKatana","39")]
kibo_ready=(kibo_report["cinematic_reference_verified"] and len(right)==len(idle)==1 and
    len(kibo_frames["katana_stance_idle"])>=40 and
    all(kibo_report["clips"][key]["node_counts"]==[67] for key in kibo_keys))
cinematic["kibo_intro_right"]={"name":"LightKatanaStartStance-Right","clip":"katana_stance","first":5,"end":kibo_open_count,
    "mid":2,"native_intro":True,"native_no_interp":True,"ends_stage":True} if kibo_ready else None
cinematic["kibo_start_idle"]={"name":"LightKatanaStartStanceIdle","clip":"katana_stance_idle","first":3,
    "end":40,"mid":2,"native_intro":True,"native_no_interp":False,"ends_stage":True} if kibo_ready else None
save("assets/data/cinematic.json",cinematic)
kibo_report.update({"source_declarations_verified":len(right)==len(idle)==1,
    "runtime_transition_enabled":kibo_ready,"idle_raw_range":[2,39],
    "opening_align":{"node":"NHeel_2","axis":"X|Z","shift_x":0},
    "idle_align":{"node":"NHeel_2","axis":"X|Z","shift_x":0}})
binding["kibo_candidates"]=kibo_rows
binding["kibo_import"]=kibo_report
save("analysis/kibo_entry_source.json",kibo_report)
print("RF_KIBO_ENTRY_SOURCE",json.dumps(kibo_report),flush=True)
# Next target is Nonna, but only collect the actual source declarations
# here; no unverified axe animation is registered for the encounter.
nonna_rows=[]
for m in moves.iter("Move"):
    if not any(t in m.get("Template","").split("|") for t in ("StanceRight","StartIdleStance")):continue
    if not any(e.get("Type")=="Weapon" and e.get("SubType")=="TwoHandedAxe" and e.get("Not")!="1"
               for e in m.findall("./Locks//Item")):continue
    nonna_rows.append({"attributes":dict(m.attrib),"selectors":[ET.tostring(e,encoding="unicode")
        for e in m if e.tag in {"Locks","Conditions","Events","Align","Actions","SetDirection"}]})
# Nonna's opening aligns NHeel_1 while its idle aligns NHeel_2.
# The opening also has a nested Screen gate and three stage events.
def nonna_verified(row, opening):
    a=row["attributes"]
    name="TwoHandedAxeStartStance-Right" if opening else "TwoHandedAxeStartStanceIdle"
    key="nonna_start" if opening else "nonna_idle"
    phase="StanceRight" if opening else "StartIdleStance"
    if (a.get("Name")!=name or Path(a.get("FileName","")).stem.casefold()!=key or
        phase not in a.get("Template","").split("|") or
        any(a.get(k)!=v for k,v in {"FirstFrame":"1","MidFrames":"1","Priority":"12" if opening else "11",
            "EndsStage":"1","MirrorNode":"NHeel_1"}.items()) or a.get("EndFrame","0")!="0"):
        return False
    groups={e.tag:e for e in map(ET.fromstring,row["selectors"])}
    align=groups.get("Align")
    target={"Player":"Me","Object":"Pivot"}
    if opening:target["ShiftX"]="-50"
    if align is None or align.attrib!={"Axis":"X|Z"} or [(e.tag,e.attrib) for e in align]!=[
        ("Pivot",{"Object":"Nodes","Part":"NHeel_1" if opening else "NHeel_2"}),("Position",target)]:
        return False
    locks=groups.get("Locks")
    expected=[("Operator",{"Type":"Or"},[("Item",{"Type":"Weapon","SubType":"TwoHandedAxe"})])]
    if opening:expected.append(("Operator",{"Type":"Or"},[("Screen",{"Name":n}) for n in ("ShopWeapon","Profile","Fight")]))
    expected.append(("Item",{"Type":"Skeleton","SubType":"Skeleton"},[]))
    if locks is None or [(e.tag,e.attrib,[(c.tag,c.attrib) for c in e]) for e in locks]!=expected:return False
    cond=groups.get("Conditions");events=groups.get("Events")
    if cond is None or events is None or len(cond)!=1:return False
    if opening:
        return (a.get("NoInterpolationFrames")=="1" and a.get("CameraCOMAlignStage")=="StartStance" and
            cond[0].tag=="Player" and cond[0].attrib=={"Number":"2"} and
            [(e.tag,e.attrib) for e in events]==[("RoundStageStart",{"Name":n}) for n in
                ("StartStance","PeacefulStart","PeacefulRestore")])
    return (len(events)==1 and events[0].tag=="AnimationEnd" and not events[0].attrib and
        cond[0].tag=="Operator" and cond[0].attrib=={"Type":"Or"} and len(cond[0])==4 and
        {e.get("Name") for e in cond[0] if e.tag=="CurrentAnimation" and set(e.attrib)=={"Name"}}==
        {"StanceLeft","StanceRight","Win","$Move"})
nonna_frames={};nonna_roots={}
nonna_report={"source_declarations":nonna_rows,"clips":{},"runtime_transition_enabled":False}
for key in ("nonna_start","nonna_idle"):
    frames,roots=parse(key)
    nonna_frames[key]=frames;nonna_roots[key]=roots
    if key in clips["clips"]:
        old=clips["clips"][key]["frames"]
        assert len(old)==len(frames) and all(same_points(f["points"],p) for f,p in zip(old,frames)),(key,"point conflict")
    else:
        clips["clips"][key]={"fps":30.0,"frames":[{"page":0,"rect":[0.]*4,
            "offset":[0.]*2,"size":[0.]*2,"points":p} for p in frames],
            "source":key+".bytes","armed":True}
    if key in phys["tracks"]:assert phys["tracks"][key]==roots,(key,"root conflict")
    phys["tracks"][key]=roots
    nonna_report["clips"][key]={"frames":len(frames),"node_counts":sorted(set(map(len,frames))),
        "sha256":raw[key]["sha256"],"source":raw[key]["source"],"depth_frames":depth[key]["frames"]}
opening=cinematic["clips"].get("nonna_start",[])
opening_roots=cinematic["root_tracks"].get("nonna_start",[])
nonna_open_count=len(nonna_frames["nonna_start"]);nonna_idle_count=len(nonna_frames["nonna_idle"])
nonna_report["cinematic_reference_verified"]=(nonna_open_count>1 and len(opening)==nonna_open_count and
    all(len(p)>=67 and len(p)<=len(q) and same_points(p,q[:len(p)]) for p,q in zip(opening,nonna_frames["nonna_start"])) and
    len(opening_roots)==nonna_open_count and all(math.isclose(x,y,abs_tol=1e-5,rel_tol=0.)
    for x,y in zip(opening_roots,nonna_roots["nonna_start"])))
right=[row for row in nonna_rows if nonna_verified(row,True)]
idle=[row for row in nonna_rows if nonna_verified(row,False)]
nonna_ready=(nonna_report["cinematic_reference_verified"] and len(right)==len(idle)==1 and nonna_idle_count>1 and
    all(v["node_counts"]==[67] for v in nonna_report["clips"].values()))
cinematic["nonna_intro_right"]={"name":"TwoHandedAxeStartStance-Right","clip":"nonna_start","first":2,"end":nonna_open_count,
    "mid":1,"native_intro":True,"native_no_interp":True,"ends_stage":True} if nonna_ready else None
cinematic["nonna_start_idle"]={"name":"TwoHandedAxeStartStanceIdle","clip":"nonna_idle","first":2,
    "end":nonna_idle_count,"mid":1,"native_intro":True,"native_no_interp":False,"ends_stage":True} if nonna_ready else None
save("assets/data/cinematic.json",cinematic)
nonna_report.update({"source_declarations_verified":len(right)==len(idle)==1,
    "runtime_transition_enabled":nonna_ready,"opening_align":{"node":"NHeel_1","axis":"X|Z","shift_x":-50},
    "idle_align":{"node":"NHeel_2","axis":"X|Z","shift_x":0}})
binding["nonna_candidates"]=nonna_rows
binding["nonna_import"]=nonna_report
save("analysis/nonna_entry_source.json",nonna_report)
print("RF_NONNA_ENTRY_SOURCE",json.dumps(nonna_report),flush=True)
# Shadow SF3 has its own weapon, not the knuckles Shadow replay.
shadow_rows=[]
for m in moves.iter("Move"):
    if m.get("Name") not in {"shadStartStance-Right","shadStartStanceIdle"}:continue
    if not any(e.get("Type")=="Weapon" and e.get("SubType")=="ShadowLegacy" and e.get("Not")!="1"
               for e in m.findall("./Locks//Item")):continue
    key=Path(m.get("FileName","")).stem.casefold()
    shadow_rows.append({"attributes":dict(m.attrib),"selectors":[ET.tostring(e,encoding="unicode")
        for e in m if e.tag in {"Locks","Conditions","Events","Align","Actions","SetDirection"}],
        "clip":key,"raw_frames":len(raw.get(key,{}).get("frames",[])),
        "battle_frames":len(clips["clips"].get(key,{}).get("frames",[]))})
# ShadowLegacy declares no Skeleton lock; do not silently add one.
# Check the actual rig size separately before using the 67-node handoff.
def shadow_verified(row, opening):
    a=row["attributes"]
    name="shadStartStance-Right" if opening else "shadStartStanceIdle"
    key="shadow_real_start" if opening else "real_startid"
    phase="StanceRight" if opening else "StartIdleStance"
    if (a.get("Name")!=name or Path(a.get("FileName","")).stem.casefold()!=key or
        phase not in a.get("Template","").split("|") or
        any(a.get(k)!=v for k,v in {"FirstFrame":"2","MidFrames":"1" if opening else "6",
            "Priority":"12" if opening else "11","EndsStage":"1","MirrorNode":"NHeel_1"}.items()) or
        a.get("EndFrame","0")!="0"):
        return False
    groups={e.tag:e for e in map(ET.fromstring,row["selectors"])}
    align=groups.get("Align")
    target={"Player":"Me","Object":"Pivot"}
    if opening:target["ShiftX"]="-30"
    if align is None or align.attrib!={"Axis":"X|Z"} or [(e.tag,e.attrib) for e in align]!=[
        ("Pivot",{"Object":"Nodes","Part":"NHeel_2"}),("Position",target)]:
        return False
    locks=groups.get("Locks")
    if locks is None or [(e.tag,e.attrib) for e in locks]!=[("Item",{"Type":"Weapon","SubType":"ShadowLegacy"})]:return False
    cond=groups.get("Conditions");events=groups.get("Events")
    if cond is None or events is None or len(cond)!=1 or len(events)!=1:return False
    if opening:
        return (a.get("NoInterpolationFrames")=="1" and a.get("CameraCOMAlignStage")=="StartStance" and
            cond[0].tag=="Player" and cond[0].attrib=={"Number":"2"} and
            events[0].tag=="RoundStageStart" and events[0].attrib=={"Name":"StartStance"})
    return (events[0].tag=="AnimationEnd" and not events[0].attrib and
        cond[0].tag=="Operator" and cond[0].attrib=={"Type":"Or"} and len(cond[0])==4 and
        {e.get("Name") for e in cond[0] if e.tag=="CurrentAnimation" and set(e.attrib)=={"Name"}}==
        {"StanceLeft","StanceRight","Win","$Move"})
shadow_frames={};shadow_roots={}
shadow_report={"source_declarations":shadow_rows,"clips":{},"runtime_transition_enabled":False}
for key in ("shadow_real_start","real_startid"):
    frames,roots=parse(key)
    shadow_frames[key]=frames;shadow_roots[key]=roots
    if key in clips["clips"]:
        old=clips["clips"][key]["frames"]
        assert len(old)==len(frames) and all(same_points(f["points"],p) for f,p in zip(old,frames)),(key,"point conflict")
    else:
        clips["clips"][key]={"fps":30.0,"frames":[{"page":0,"rect":[0.]*4,
            "offset":[0.]*2,"size":[0.]*2,"points":p} for p in frames],
            "source":key+".bytes","armed":True}
    if key in phys["tracks"]:assert phys["tracks"][key]==roots,(key,"root conflict")
    phys["tracks"][key]=roots
    shadow_report["clips"][key]={"frames":len(frames),"node_counts":sorted(set(map(len,frames))),
        "sha256":raw[key]["sha256"],"source":raw[key]["source"],"depth_frames":depth[key]["frames"]}
opening=cinematic["clips"].get("shadow_real_start",[])
opening_roots=cinematic["root_tracks"].get("shadow_real_start",[])
shadow_open_count=len(shadow_frames["shadow_real_start"]);shadow_idle_count=len(shadow_frames["real_startid"])
shadow_report["cinematic_reference_verified"]=(shadow_open_count>2 and len(opening)==shadow_open_count and
    all(len(p)>=67 and len(p)<=len(q) and same_points(p,q[:len(p)]) for p,q in zip(opening,shadow_frames["shadow_real_start"])) and
    len(opening_roots)==shadow_open_count and all(math.isclose(x,y,abs_tol=1e-5,rel_tol=0.)
    for x,y in zip(opening_roots,shadow_roots["shadow_real_start"])))
right=[row for row in shadow_rows if shadow_verified(row,True)]
idle=[row for row in shadow_rows if shadow_verified(row,False)]
shadow_ready=(shadow_report["cinematic_reference_verified"] and len(right)==len(idle)==1 and shadow_idle_count>2 and
    all(v["node_counts"]==[67] for v in shadow_report["clips"].values()))
cinematic["shadow_sf3_intro_right"]={"name":"shadStartStance-Right","clip":"shadow_real_start","first":3,"end":shadow_open_count,
    "mid":1,"native_intro":True,"native_no_interp":True,"ends_stage":True} if shadow_ready else None
cinematic["shadow_sf3_start_idle"]={"name":"shadStartStanceIdle","clip":"real_startid","first":3,
    "end":shadow_idle_count,"mid":6,"native_intro":True,"native_no_interp":False,"ends_stage":True} if shadow_ready else None
save("assets/data/cinematic.json",cinematic)
shadow_report.update({"source_declarations_verified":len(right)==len(idle)==1,
    "runtime_transition_enabled":shadow_ready,"opening_align":{"node":"NHeel_2","axis":"X|Z","shift_x":-30},
    "idle_align":{"node":"NHeel_2","axis":"X|Z","shift_x":0}})
binding["shadow_sf3_candidates"]=shadow_rows
binding["shadow_sf3_import"]=shadow_report
save("analysis/shadow_sf3_entry_source.json",shadow_report)
print("RF_SHADOW_SF3_ENTRY_SOURCE",json.dumps(shadow_report),flush=True)
# Preserve the exact right-entry cue list for the battle effect dispatcher.
# The opening starts at raw index 4; frame-2 cues are deliberately retained,
# not moved to frame 4 or silently discarded. Native pre-window dispatch
# semantics must be established before activating the battle renderer.
def entry_action_tree(e):
    return {"tag":e.tag,"attributes":dict(e.attrib),
            "children":[entry_action_tree(c) for c in e]}
june_actions=[]
if june_ready:
    for xml in june_right[0]["selectors"]:
        group=ET.fromstring(xml)
        if group.tag!="Actions":continue
        for ordinal,e in enumerate(group):
            frame=int(e.get("Frame","0"))
            june_actions.append({"ordinal":ordinal,"source_frame":frame,
                "before_declared_first":frame<int(june_right[0]["attributes"]["FirstFrame"]),
                "action":entry_action_tree(e)})
june_report["right_entry_actions"]={"move":"RuinBringerStartStance-Right",
    "clip":"june_start","source_first":4,"source_last":117,"mid_frames":2,
    "actions":june_actions,"dispatch_enabled":False}
# Dispatch only the verified in-window, two-standard-node Attach cues.
# The two earlier weapon-node Position cues are retained verbatim, but
# require the original pre-window dispatcher and active weapon-node map.
june_effects=[]
june_atlas=read("assets/data/vfx18.json").get("sequences",{})
for cue in june_actions:
    e=cue["action"];a=e["attributes"];frame=cue["source_frame"]
    if cue["before_declared_first"] or e["tag"]!="Effect":continue
    if a!={"Name":"SaturnBlasterHold","Sequence":"mgc_effect_purple_acid",
            "ScaleY":"0.5","ScaleX":"0.5","TimeScale":"2","Looped":"1","Frame":str(frame)}:continue
    if frame not in (30,40,50,60) or len(e["children"])!=1:continue
    attach=e["children"][0];p=attach["attributes"]
    if attach["tag"]!="Attach" or attach["children"]:continue
    for side in (1,2):
        root=f"NElbow_{side}";tip=f"NFingertipsS_{side}"
        if p!={"Player":"Me","RootPoint":root,"AttachPoint":tip,
               "OffsetVector":"0;0","StartRotAngle":"90"}:continue
        if standard.count(root)!=1 or standard.count(tip)!=1 or a["Sequence"] not in june_atlas:continue
        june_effects.append({"ordinal":cue["ordinal"],"raw_frame":frame,
            "root":standard.index(root),"tip":standard.index(tip),"sequence":a["Sequence"],
            "scale":[float(a["ScaleX"]),float(a["ScaleY"])],"rate":float(a["TimeScale"]),
            "angle":float(p["StartRotAngle"]),"looped":True,"background":False})
june_effects_ready=(june_ready and len(june_effects)==8 and
    sorted(e["raw_frame"] for e in june_effects)==[30,30,40,40,50,50,60,60]
    and all(len({(e["root"],e["tip"]) for e in june_effects if e["raw_frame"]==f})==2
        for f in (30,40,50,60)))
# Resolve weapon macro nodes from the actual equipped model, not an
# assumed mirrored body index. Keep exact LCC coefficients and source names.
june_macro_report={}
june_glow=[]
model_path=R/"source_data/equipment/june_wpn.xml"
model_nodes=ET.parse(model_path).getroot().find("Nodes") if model_path.is_file() else None
# The equipped XML has gNode17 but may be a reduced model export.
# Recover the missing exact name only from an original TextAsset of the
# same model identity and with the same already verified anchor declaration.
# Never infer the missing anchor by mirroring a weapon node or its weights.
def june_original_macro(part):
    import os,sys,zipfile
    if model_nodes is None:return None,{"status":"missing_equipped_model"}
    anchors=[n for n in model_nodes if n.tag=="gNode17"]
    if len(anchors)!=1:return None,{"status":"missing_equipped_anchor"}
    anchor=anchors[0]
    def signature(n):
        return (n.get("Type"),n.get("NodesCount"),tuple(
            (n.get(f"ChildNode{i}"),n.get(f"LCC{i}")) for i in range(1,5)))
    model_names={model_path.stem.casefold()}
    members=set()
    apk_report=R/"analysis/apk_report.json"
    if apk_report.is_file():
        for row in json.loads(apk_report.read_text(encoding="utf-8")).get("text_assets",[]):
            if Path(str(row.get("name","")).replace("\\","/")).stem.casefold() in model_names:
                members.add(str(row.get("source","")).split(":")[0])
    bundle_report=R/"analysis/bundle_catalog.json"
    if bundle_report.is_file():
        for bundle in json.loads(bundle_report.read_text(encoding="utf-8")):
            if any(Path(str(a.get("name","")).replace("\\","/")).stem.casefold() in model_names
                   for a in bundle.get("text_assets",[])):
                members.add(bundle.get("name",""))
    apk_root=Path(os.environ.get("RF_ORIGINAL_APK",""))
    apks=[apk_root] if apk_root.is_file() else list(apk_root.glob("*.apk")) if apk_root.is_dir() else []
    if len(apks)!=1:return None,{"status":"original_apk_unavailable"}
    sys.path.insert(0,str(R/"tools"))
    from probe import unpack
    from serial import objects
    from import_apk import text as text_asset
    found={}; inspected=[]; errors=[]
    def inspect(payload,source):
        try: nodes=ET.fromstring(payload).find("Nodes")
        except (ET.ParseError,ValueError):return
        if nodes is None:return
        known=[n for n in nodes if n.tag=="gNode17"]
        if len(known)!=1 or signature(known[0])!=signature(anchor):return
        hits=[n for n in nodes if n.tag==part]
        if len(hits)!=1:return
        n=hits[0];sig=signature(n)
        found.setdefault(sig,(n,source,hashlib.sha256(payload).hexdigest()))
    with zipfile.ZipFile(apks[0]) as z:
        names=set(z.namelist())
        assert hashlib.sha256(z.read("assets/sfml_data/mod/gamedata/animations/moves.xml")).hexdigest()==hashlib.sha256((R/"source_data/config/animations/moves.xml").read_bytes()).hexdigest()
        for member in sorted(names):
            if Path(member).stem.casefold() in model_names and not member.endswith("/"):
                inspect(z.read(member),member)
        for member in sorted(members & names):
            try:
                blob=z.read(member);inspected.append(member)
                containers=unpack(blob) if blob.startswith(b"UnityFS\0") else [(b"",blob)]
                for cab,data in containers:
                    if len(data)<48 or struct.unpack_from(">I",data,8)[0]!=22:continue
                    for pid,kind,payload in objects(data):
                        if kind!=49:continue
                        try:name,native=text_asset(payload)
                        except (ValueError,AssertionError,struct.error,UnicodeError):continue
                        if Path(str(name).replace("\\","/")).stem.casefold() in model_names:
                            inspect(native,f"{member}:{cab!r}:{pid}")
            except (OSError,ValueError,AssertionError,RuntimeError,struct.error,zipfile.BadZipFile) as exc:
                errors.append({"member":member,"reason":str(exc)[:300]})
    if len(found)!=1:
        return None,{"status":"missing_or_ambiguous_original_macro","candidates":len(found),
                     "inspected_members":inspected,"errors":errors}
    node,source,digest=next(iter(found.values()))
    return node,{"source":source,"source_sha256":digest,"matching_equipped_anchor":"gNode17"}
for cue in june_actions:
    e=cue["action"];a=e["attributes"];frame=cue["source_frame"]
    if not cue["before_declared_first"] or e["tag"]!="Effect":continue
    if a!={"Name":"FireBatonsSuper","Sequence":"mgc_glow","Scale":"0.55",
            "TimeScale":"3","Looped":"1","OnBackground":"1","Frame":"2"}:continue
    if len(e["children"])!=1:continue
    position=e["children"][0];p=position["attributes"];part=p.get("Part","")
    if position["tag"]!="Position" or position["children"] or p!={"Player":"Me","Object":"Nodes",
            "Part":part,"Follow":"1","ShiftX":"0","ShiftY":"0"}:continue
    hits=[n for n in model_nodes if n.tag==part] if model_nodes is not None else []
    provenance={"source":model_path.relative_to(R).as_posix(),"source_sha256":hashlib.sha256(model_path.read_bytes()).hexdigest()} if model_path.is_file() else {}
    if not hits and part=="JuneDagger-MacroNode141_1":
        n,provenance=june_original_macro(part)
        if n is None:
            june_macro_report[part]=provenance
            continue
    elif len(hits)!=1:
        june_macro_report[part]={"status":"missing_or_ambiguous_model_node","matches":len(hits)}
        continue
    else:n=hits[0]
    if n.get("Type")!="MacroNode" or n.get("NodesCount")!="4":
        june_macro_report[part]={"status":"unsupported_macro_layout"}
        continue
    names=[n.get(f"ChildNode{i}","") for i in range(1,5)]
    weights=[float(n.get(f"LCC{i}","nan")) for i in range(1,5)]
    if not all(standard.count(name)==1 for name in names) or not all(map(math.isfinite,weights)) or not math.isclose(sum(weights),1.,abs_tol=1e-6,rel_tol=0.):
        june_macro_report[part]={"status":"unresolved_child_or_weights"}
        continue
    macro_binding=[[standard.index(name),weight] for name,weight in zip(names,weights)]
    june_macro_report[part]={"status":"verified_macro_binding","children":names,"weights":weights,
        **provenance}
    if "mgc_glow" not in june_atlas:continue
    # Match the existing shop pre-window convention: preserve negative
    # birth age rather than relocating the cue to FirstFrame. This is a
    # port-side timing choice pending native stage dispatcher verification.
    june_glow.append({"ordinal":cue["ordinal"],"raw_frame":frame,"root":0,"tip":0,
        "macro_weights":macro_binding,"sequence":a["Sequence"],"scale":[0.55,0.55],
        "rate":3.,"angle":0.,"looped":True,"background":True})
cinematic["june_entry_effects"]=(june_effects+june_glow) if june_effects_ready else []
june_report["right_entry_actions"]["macro_bindings"]=june_macro_report
june_report["right_entry_actions"]["pre_window_bound_count"]=len(june_glow) if june_effects_ready else 0
june_report["right_entry_actions"]["pre_window_timing"]="shop-compatible negative birth age; native stage behavior not yet verified"
# None of the RuinBringer-locked moves contains a stop for these two
# names. Persist the entry-owned instances on the actor through FIGHT
# and combat; the round reset/owner-weapon removal ends their ownership.
june_lifetime_stops=[]
for move in moves.iter("Move"):
    if not any(item.get("Type")=="Weapon" and item.get("SubType")=="RuinBringer" and item.get("Not")!="1" for item in move.findall("./Locks//Item")):continue
    for action in move.findall("./Actions/*"):
        if action.tag in ("StopEffect","StopFollowEffect") and action.get("Name") in ("FireBatonsSuper","SaturnBlasterHold"):
            june_lifetime_stops.append({"move":move.get("Name"),"action":entry_action_tree(action)})
cinematic["june_entry_persistent"]=june_effects_ready and not june_lifetime_stops
june_report["right_entry_actions"]["matching_weapon_stop_actions"]=june_lifetime_stops
june_report["right_entry_actions"]["post_handoff_enabled"]=cinematic["june_entry_persistent"]
june_report["right_entry_actions"]["in_window_dispatch_enabled"]=june_effects_ready
june_report["right_entry_actions"]["bound_effect_count"]=len(june_effects)+len(june_glow) if june_effects_ready else 0
june_report["right_entry_actions"]["deferred_pre_window_count"]=sum(
    e["before_declared_first"] and e["action"]["tag"]=="Effect" for e in june_actions)-len(june_glow)
# Full dispatch remains false until the missing macro and native
# pre-window behavior are independently established.
cinematic["june_right_entry_actions"]=june_report["right_entry_actions"]
print("RF_JUNE_RIGHT_ENTRY_ACTIONS",json.dumps(june_report["right_entry_actions"]),flush=True)

# Claws is a shared source family on the actual mod map. Import each
# distinct candidate buffer once, rather than copying the SF3 Lynx clip
# or duplicating the same pose data for every encounter. Retain all
# selectors, including negative/nested conditions, for runtime resolution.
claws_rows=[]
for m in moves.iter("Move"):
    if not set(m.get("Template","").split("|")).intersection({"StanceRight","StartIdleStance"}):continue
    if not any(e.get("Type")=="Weapon" and e.get("Not")!="1" and
            "Claws" in e.get("SubType","").split("|") for e in m.findall("./Locks//Item")):continue
    key=Path(m.get("FileName","")).stem.casefold()
    if not key:continue
    claws_rows.append({"attributes":dict(m.attrib),"clip":key,
        "selectors":[entry_action_tree(e) for e in m if e.tag in
            {"Locks","Conditions","Events","Align","Actions","SetDirection"}]})
claws_rows=list({json.dumps(row,sort_keys=True):row for row in claws_rows}.values())
claws_report={"subtype":"Claws","source_declarations":claws_rows,"clips":{},
    "runtime_transition_enabled":False}
for key in sorted({row["clip"] for row in claws_rows}):
    info=raw.get(key)
    if info is None or key not in depth or not (R/info["source"]).is_file():
        claws_report["clips"][key]={"status":"original_buffer_required"}
        continue
    frames,roots=parse(key)
    counts=sorted(set(map(len,frames)))
    record={"frames":len(frames),"node_counts":counts,"sha256":info["sha256"],
        "source":info["source"],"depth_frames":depth[key]["frames"]}
    old=clips["clips"].get(key)
    if old is not None and (len(old["frames"])!=len(frames) or
            not all(same_points(f["points"],p) for f,p in zip(old["frames"],frames))):
        claws_report["clips"][key]={**record,"status":"existing_point_conflict"}
        continue
    if key in phys["tracks"] and phys["tracks"][key]!=roots:
        claws_report["clips"][key]={**record,"status":"existing_root_conflict"}
        continue
    if not frames or counts!=[67]:
        claws_report["clips"][key]={**record,"status":"unsupported_rig"}
        continue
    if old is None:
        clips["clips"][key]={"fps":30.0,"frames":[{"page":0,"rect":[0.]*4,
            "offset":[0.]*2,"size":[0.]*2,"points":p} for p in frames],
            "source":key+".bytes","armed":True}
    phys["tracks"][key]=roots
    claws_report["clips"][key]={**record,"status":"verified_runtime_buffer"}
# The exact source declaration is pinned by the moves.xml digest. Activate
# only the two verified 67-node buffers, with the explicit idle endpoint.
def claws_verified(row, opening):
    a=row["attributes"]
    name="ClawsStartStance-Right" if opening else "ClawsStartStanceIdle"
    key="claws_stance" if opening else "claws_stance_idle"
    phase="StanceRight" if opening else "StartIdleStance"
    if a.get("Name")!=name or row["clip"]!=key or phase not in a.get("Template","").split("|"):return False
    expected={"FirstFrame":"4" if opening else "3","MidFrames":"2",
        "Priority":"12" if opening else "11","EndsStage":"1","MirrorNode":"NHeel_1"}
    if any(a.get(k)!=v for k,v in expected.items()) or a.get("EndFrame","0")!=("0" if opening else "47"):return False
    groups={e["tag"]:e for e in row["selectors"]}
    def node(tag,attributes=None,children=None):
        return {"tag":tag,"attributes":attributes or {},"children":children or []}
    target={"Player":"Me","Object":"Pivot"}
    if opening:target["ShiftX"]="-20"
    if groups.get("Align")!=node("Align",{"Axis":"X|Z"},[
        node("Pivot",{"Object":"Nodes","Part":"NHeel_2"}),node("Position",target)]):return False
    if groups.get("Locks")!=node("Locks",{},[
        node("Operator",{"Type":"Or"},[node("Item",{"Type":"Weapon","SubType":k})
            for k in ("Claws","SteelClaws","ShockerClaws")]),
        node("Item",{"Type":"Skeleton","SubType":"Skeleton"})]):return False
    if opening:
        return (a.get("NoInterpolationFrames")=="1" and a.get("CameraCOMAlignStage")=="StartStance"
            and groups.get("Conditions")==node("Conditions",{},[node("Player",{"Number":"2"})])
            and groups.get("Events")==node("Events",{},[node("RoundStageStart",{"Name":"StartStance"})])
            and groups.get("SetDirection")==node("SetDirection",{},[
                node("From",{"Player":"Me","Object":"Nodes","Part":"NPivot"}),
                node("To",{"Player":"Enemy","Object":"Nodes","Part":"NPivot"})]))
    return (groups.get("Events")==node("Events",{},[node("AnimationEnd")])
        and groups.get("Conditions")==node("Conditions",{},[node("Operator",{"Type":"Or"},
            [node("CurrentAnimation",{"Name":k}) for k in ("StanceLeft","StanceRight","Win","$Move")])]))
claws_right=[row for row in claws_rows if claws_verified(row,True)]
claws_idle=[row for row in claws_rows if claws_verified(row,False)]
claws_open=claws_report["clips"].get("claws_stance",{})
claws_follow=claws_report["clips"].get("claws_stance_idle",{})
claws_ready=(len(claws_right)==len(claws_idle)==1
    and claws_open.get("status")==claws_follow.get("status")=="verified_runtime_buffer"
    and claws_open.get("frames",0)>4 and claws_follow.get("frames",0)>=48)
cinematic["claws_intro_right"]={"name":"ClawsStartStance-Right","clip":"claws_stance",
    "first":5,"end":claws_open["frames"],"mid":2,"native_intro":True,"native_no_interp":True,
    "ends_stage":True} if claws_ready else None
cinematic["claws_start_idle"]={"name":"ClawsStartStanceIdle","clip":"claws_stance_idle",
    "first":4,"end":48,"mid":2,"native_intro":True,"native_no_interp":False,
    "ends_stage":True} if claws_ready else None
claws_report["runtime_transition_enabled"]=claws_ready
claws_report["source_declarations_verified"]=len(claws_right)==len(claws_idle)==1
binding["shared_claws_import"]=claws_report
save("analysis/shared_claws_entry_source.json",claws_report)
print("RF_SHARED_CLAWS_ENTRY_SOURCE",json.dumps(claws_report),flush=True)
axes_rows=[]
for m in moves.iter("Move"):
    if not set(m.get("Template","").split("|")).intersection({"StanceRight","StartIdleStance"}):continue
    if not any(e.get("Type")=="Weapon" and e.get("Not")!="1" and
            "Axes" in e.get("SubType","").split("|") for e in m.findall("./Locks//Item")):continue
    key=Path(m.get("FileName","")).stem.casefold()
    if not key:continue
    axes_rows.append({"attributes":dict(m.attrib),"clip":key,
        "selectors":[entry_action_tree(e) for e in m if e.tag in
            {"Locks","Conditions","Events","Align","Actions","SetDirection"}]})
axes_rows=list({json.dumps(row,sort_keys=True):row for row in axes_rows}.values())
axes_report={"subtype":"Axes","source_declarations":axes_rows,"clips":{},
    "runtime_transition_enabled":False}
for key in sorted({row["clip"] for row in axes_rows}):
    info=raw.get(key)
    if info is None or key not in depth or not (R/info["source"]).is_file():
        axes_report["clips"][key]={"status":"original_buffer_required"}
        continue
    frames,roots=parse(key)
    counts=sorted(set(map(len,frames)))
    record={"frames":len(frames),"node_counts":counts,"sha256":info["sha256"],
        "source":info["source"],"depth_frames":depth[key]["frames"]}
    old=clips["clips"].get(key)
    if old is not None and (len(old["frames"])!=len(frames) or
            not all(same_points(f["points"],p) for f,p in zip(old["frames"],frames))):
        axes_report["clips"][key]={**record,"status":"existing_point_conflict"}
        continue
    if key in phys["tracks"] and phys["tracks"][key]!=roots:
        axes_report["clips"][key]={**record,"status":"existing_root_conflict"}
        continue
    if not frames or counts!=[67]:
        axes_report["clips"][key]={**record,"status":"unsupported_rig"}
        continue
    if old is None:
        clips["clips"][key]={"fps":30.0,"frames":[{"page":0,"rect":[0.]*4,
            "offset":[0.]*2,"size":[0.]*2,"points":p} for p in frames],
            "source":key+".bytes","armed":True}
    phys["tracks"][key]=roots
    axes_report["clips"][key]={**record,"status":"verified_runtime_buffer"}
# Use the actual original declaration, including its opening shift and heel.
def axes_verified(row, opening):
    a=row["attributes"]
    name="AxesStartStance-Right" if opening else "AxesStartStanceIdle"
    key="axe_stance" if opening else "axe_stance_idle"
    phase="StanceRight" if opening else "StartIdleStance"
    if a.get("Name")!=name or row["clip"]!=key or phase not in a.get("Template","").split("|"):return None
    expected={"FirstFrame":"4" if opening else "2","MidFrames":"2",
        "Priority":"12" if opening else "11","EndsStage":"1","MirrorNode":"NHeel_1"}
    if any(a.get(k)!=v for k,v in expected.items()) or a.get("EndFrame","0")!=("0" if opening else "41"):return None
    groups={e["tag"]:e for e in row["selectors"]}
    def node(tag,attributes=None,children=None):
        return {"tag":tag,"attributes":attributes or {},"children":children or []}
    align=groups.get("Align",{})
    children=align.get("children",[])
    if align.get("attributes")!={"Axis":"X|Z"} or len(children)!=2:return None
    heel=children[0].get("attributes",{}).get("Part")
    if heel not in ("NHeel_1","NHeel_2") or children[0]!=node("Pivot",{"Object":"Nodes","Part":heel}):return None
    target=children[1].get("attributes",{})
    if children[1]!=node("Position",target) or set(target)-{"Player","Object","ShiftX"} or target.get("Player")!="Me" or target.get("Object")!="Pivot":return None
    try:shift=float(target.get("ShiftX","0"))
    except ValueError:return None
    if not math.isfinite(shift) or (not opening and shift!=0):return None
    if groups.get("Locks")!=node("Locks",{},[
        node("Operator",{"Type":"Or"},[node("Item",{"Type":"Weapon","SubType":k})
            for k in ("Axes","ButcherKnives","DoubleScythe","ElectroHammers")]),
        node("Item",{"Type":"Skeleton","SubType":"Skeleton"})]):return None
    if opening:
        if not (a.get("NoInterpolationFrames")=="1" and a.get("CameraCOMAlignStage")=="StartStance"
            and groups.get("Conditions")==node("Conditions",{},[node("Player",{"Number":"2"})])
            and groups.get("Events")==node("Events",{},[node("RoundStageStart",{"Name":"StartStance"})])
            and groups.get("SetDirection")==node("SetDirection",{},[
                node("From",{"Player":"Me","Object":"Nodes","Part":"NPivot"}),
                node("To",{"Player":"Enemy","Object":"Nodes","Part":"NPivot"})])):return None
    elif not (groups.get("Events")==node("Events",{},[node("AnimationEnd")])
        and groups.get("Conditions")==node("Conditions",{},[node("Operator",{"Type":"Or"},
            [node("CurrentAnimation",{"Name":k}) for k in ("StanceLeft","StanceRight","Win","$Move")])])):return None
    return {"heel":heel,"shift_x":shift}
axes_right=[v for row in axes_rows if (v:=axes_verified(row,True)) is not None]
axes_idle=[v for row in axes_rows if (v:=axes_verified(row,False)) is not None]
axes_open=axes_report["clips"].get("axe_stance",{})
axes_follow=axes_report["clips"].get("axe_stance_idle",{})
axes_ready=(len(axes_right)==len(axes_idle)==1
    and axes_open.get("status")==axes_follow.get("status")=="verified_runtime_buffer"
    and axes_open.get("frames",0)>4 and axes_follow.get("frames",0)>=42)
cinematic["axes_intro_right"]={"name":"AxesStartStance-Right","clip":"axe_stance",
    "first":5,"end":axes_open["frames"],"mid":2,"native_intro":True,"native_no_interp":True,
    "ends_stage":True} if axes_ready else None
cinematic["axes_start_idle"]={"name":"AxesStartStanceIdle","clip":"axe_stance_idle",
    "first":3,"end":42,"mid":2,"native_intro":True,"native_no_interp":False,
    "ends_stage":True} if axes_ready else None
cinematic["axes_open_heel"]=axes_right[0]["heel"] if axes_ready else None
cinematic["axes_idle_heel"]=axes_idle[0]["heel"] if axes_ready else None
cinematic["axes_open_shift_x"]=axes_right[0]["shift_x"] if axes_ready else None
axes_report.update({"runtime_transition_enabled":axes_ready,"opening_align":axes_right,
                    "idle_align":axes_idle,"scope":"physical entrance and idle handoff only; source actions retained for audit"})
binding["shared_axes_import"]=axes_report
save("analysis/shared_axes_entry_source.json",axes_report)
print("RF_SHARED_AXES_ENTRY_SOURCE",json.dumps(axes_report),flush=True)
spear_rows=[]
for m in moves.iter("Move"):
    if not set(m.get("Template","").split("|")).intersection({"StanceRight","StartIdleStance"}):continue
    if not any(e.get("Type")=="Weapon" and e.get("Not")!="1" and
            "Spear" in e.get("SubType","").split("|") for e in m.findall("./Locks//Item")):continue
    key=Path(m.get("FileName","")).stem.casefold()
    if not key:continue
    spear_rows.append({"attributes":dict(m.attrib),"clip":key,
        "selectors":[entry_action_tree(e) for e in m if e.tag in
            {"Locks","Conditions","Events","Align","Actions","SetDirection"}]})
spear_rows=list({json.dumps(row,sort_keys=True):row for row in spear_rows}.values())
spear_report={"subtype":"Spear","source_declarations":spear_rows,"clips":{},
    "runtime_transition_enabled":False}
for key in sorted({row["clip"] for row in spear_rows}):
    info=raw.get(key)
    if info is None or key not in depth or not (R/info["source"]).is_file():
        spear_report["clips"][key]={"status":"original_buffer_required"}
        continue
    frames,roots=parse(key)
    counts=sorted(set(map(len,frames)))
    record={"frames":len(frames),"node_counts":counts,"sha256":info["sha256"],
        "source":info["source"],"depth_frames":depth[key]["frames"]}
    old=clips["clips"].get(key)
    if old is not None and (len(old["frames"])!=len(frames) or
            not all(same_points(f["points"],p) for f,p in zip(old["frames"],frames))):
        spear_report["clips"][key]={**record,"status":"existing_point_conflict"}
        continue
    if key in phys["tracks"] and phys["tracks"][key]!=roots:
        spear_report["clips"][key]={**record,"status":"existing_root_conflict"}
        continue
    if not frames or counts!=[67]:
        spear_report["clips"][key]={**record,"status":"unsupported_rig"}
        continue
    if old is None:
        clips["clips"][key]={"fps":30.0,"frames":[{"page":0,"rect":[0.]*4,
            "offset":[0.]*2,"size":[0.]*2,"points":p} for p in frames],
            "source":key+".bytes","armed":True}
    phys["tracks"][key]=roots
    spear_report["clips"][key]={**record,"status":"verified_runtime_buffer"}
# Use the actual original declaration, including its opening shift and heel.
def spear_verified(row, opening):
    a=row["attributes"]
    name="SpearStartStance-Right" if opening else "SpearStartStanceIdle"
    key="spear_stance" if opening else "spear_stance_idle"
    phase="StanceRight" if opening else "StartIdleStance"
    if a.get("Name")!=name or row["clip"]!=key or phase not in a.get("Template","").split("|"):return None
    expected={"FirstFrame":"4" if opening else "2","MidFrames":"2",
        "Priority":"12" if opening else "11","EndsStage":"1","MirrorNode":"NHeel_1"}
    if any(a.get(k)!=v for k,v in expected.items()) or a.get("EndFrame","0")!=("0" if opening else "41"):return None
    groups={e["tag"]:e for e in row["selectors"]}
    def node(tag,attributes=None,children=None):
        return {"tag":tag,"attributes":attributes or {},"children":children or []}
    align=groups.get("Align",{})
    children=align.get("children",[])
    if align.get("attributes")!={"Axis":"X|Z"} or len(children)!=2:return None
    heel=children[0].get("attributes",{}).get("Part")
    if heel not in ("NHeel_1","NHeel_2") or children[0]!=node("Pivot",{"Object":"Nodes","Part":heel}):return None
    target=children[1].get("attributes",{})
    if children[1]!=node("Position",target) or set(target)-{"Player","Object","ShiftX"} or target.get("Player")!="Me" or target.get("Object")!="Pivot":return None
    try:shift=float(target.get("ShiftX","0"))
    except ValueError:return None
    if not math.isfinite(shift) or (not opening and shift!=0):return None
    locks=groups.get("Locks",{})
    lock_children=locks.get("children",[])
    if locks.get("attributes")!={} or len(lock_children)!=2:return None
    alternatives=next((x for x in lock_children if x.get("tag")=="Operator"),{})
    if alternatives.get("attributes")!={"Type":"Or"} or node("Item",{"Type":"Skeleton","SubType":"Skeleton"}) not in lock_children:return None
    expected=[node("Item",{"Type":"Weapon","SubType":k}) for k in ("Spear","Naginata","Trident","MagariYari","GuanDao")]
    if sorted(map(lambda v:json.dumps(v,sort_keys=True),alternatives.get("children",[])))!=sorted(map(lambda v:json.dumps(v,sort_keys=True),expected)):return None
    if opening:
        if not (a.get("NoInterpolationFrames")=="1" and a.get("CameraCOMAlignStage")=="StartStance"
            and groups.get("Conditions")==node("Conditions",{},[node("Player",{"Number":"2"})])
            and groups.get("Events")==node("Events",{},[node("RoundStageStart",{"Name":"StartStance"})])
            and ("SetDirection" not in groups or groups.get("SetDirection")==node("SetDirection",{},[
                node("From",{"Player":"Me","Object":"Nodes","Part":"NPivot"}),
                node("To",{"Player":"Enemy","Object":"Nodes","Part":"NPivot"})]))):return None
    elif not (groups.get("Events")==node("Events",{},[node("AnimationEnd")])
        and groups.get("Conditions")==node("Conditions",{},[node("Operator",{"Type":"Or"},
            [node("CurrentAnimation",{"Name":k}) for k in ("StanceLeft","StanceRight","Win","$Move")])])):return None
    return {"heel":heel,"shift_x":shift}
spear_right=[v for row in spear_rows if (v:=spear_verified(row,True)) is not None]
spear_idle=[v for row in spear_rows if (v:=spear_verified(row,False)) is not None]
spear_open=spear_report["clips"].get("spear_stance",{})
spear_follow=spear_report["clips"].get("spear_stance_idle",{})
spear_ready=(len(spear_right)==len(spear_idle)==1
    and spear_open.get("status")==spear_follow.get("status")=="verified_runtime_buffer"
    and spear_open.get("frames",0)>4 and spear_follow.get("frames",0)>=42)
cinematic["spear_intro_right"]={"name":"SpearStartStance-Right","clip":"spear_stance",
    "first":5,"end":spear_open["frames"],"mid":2,"native_intro":True,"native_no_interp":True,
    "ends_stage":True} if spear_ready else None
cinematic["spear_start_idle"]={"name":"SpearStartStanceIdle","clip":"spear_stance_idle",
    "first":3,"end":42,"mid":2,"native_intro":True,"native_no_interp":False,
    "ends_stage":True} if spear_ready else None
cinematic["spear_open_heel"]=spear_right[0]["heel"] if spear_ready else None
cinematic["spear_idle_heel"]=spear_idle[0]["heel"] if spear_ready else None
cinematic["spear_open_shift_x"]=spear_right[0]["shift_x"] if spear_ready else None
spear_report.update({"runtime_transition_enabled":spear_ready,"opening_align":spear_right,
                    "idle_align":spear_idle,"scope":"physical entrance and idle handoff only; source actions retained for audit"})
binding["shared_spear_import"]=spear_report
save("analysis/shared_spear_entry_source.json",spear_report)
print("RF_SHARED_SPEAR_ENTRY_SOURCE",json.dumps(spear_report),flush=True)
two_handed_rows=[]
for m in moves.iter("Move"):
    if not set(m.get("Template","").split("|")).intersection({"StanceRight","StartIdleStance"}):continue
    if not any(e.get("Type")=="Weapon" and e.get("Not")!="1" and
            bool({"TwoHanded","TwoHandedBlunt","Cudgel"}.intersection(e.get("SubType","").split("|"))) for e in m.findall("./Locks//Item")):continue
    key=Path(m.get("FileName","")).stem.casefold()
    if not key:continue
    two_handed_rows.append({"attributes":dict(m.attrib),"clip":key,
        "selectors":[entry_action_tree(e) for e in m if e.tag in
            {"Locks","Conditions","Events","Align","Actions","SetDirection"}]})
two_handed_rows=list({json.dumps(row,sort_keys=True):row for row in two_handed_rows}.values())
two_handed_report={"subtype":"TwoHanded","source_declarations":two_handed_rows,"clips":{},
    "runtime_transition_enabled":False}
for key in sorted({row["clip"] for row in two_handed_rows}):
    info=raw.get(key)
    if info is None or key not in depth or not (R/info["source"]).is_file():
        two_handed_report["clips"][key]={"status":"original_buffer_required"}
        continue
    frames,roots=parse(key)
    counts=sorted(set(map(len,frames)))
    record={"frames":len(frames),"node_counts":counts,"sha256":info["sha256"],
        "source":info["source"],"depth_frames":depth[key]["frames"]}
    old=clips["clips"].get(key)
    if old is not None and (len(old["frames"])!=len(frames) or
            not all(same_points(f["points"],p) for f,p in zip(old["frames"],frames))):
        two_handed_report["clips"][key]={**record,"status":"existing_point_conflict"}
        continue
    if key in phys["tracks"] and phys["tracks"][key]!=roots:
        two_handed_report["clips"][key]={**record,"status":"existing_root_conflict"}
        continue
    if not frames or counts!=[67]:
        two_handed_report["clips"][key]={**record,"status":"unsupported_rig"}
        continue
    if old is None:
        clips["clips"][key]={"fps":30.0,"frames":[{"page":0,"rect":[0.]*4,
            "offset":[0.]*2,"size":[0.]*2,"points":p} for p in frames],
            "source":key+".bytes","armed":True}
    phys["tracks"][key]=roots
    two_handed_report["clips"][key]={**record,"status":"verified_runtime_buffer"}
# Use the actual original declaration, including its opening shift and heel.
def two_handed_verified(row, opening):
    a=row["attributes"]
    name="TwoHandedStartStance-Right" if opening else "TwoHandedStartStanceIdle"
    key="two_hand_stance" if opening else "two_hand_stance_idle"
    phase="StanceRight" if opening else "StartIdleStance"
    if a.get("Name")!=name or row["clip"]!=key or phase not in a.get("Template","").split("|"):return None
    expected={"FirstFrame":"4" if opening else "2","MidFrames":"2",
        "Priority":"12" if opening else "11","EndsStage":"1","MirrorNode":"NHeel_1"}
    if any(a.get(k)!=v for k,v in expected.items()) or a.get("EndFrame","0")!=("0" if opening else "49"):return None
    groups={e["tag"]:e for e in row["selectors"]}
    def node(tag,attributes=None,children=None):
        return {"tag":tag,"attributes":attributes or {},"children":children or []}
    align=groups.get("Align",{})
    children=align.get("children",[])
    if align.get("attributes")!={"Axis":"X|Z"} or len(children)!=2:return None
    heel=children[0].get("attributes",{}).get("Part")
    if heel not in ("NHeel_1","NHeel_2") or children[0]!=node("Pivot",{"Object":"Nodes","Part":heel}):return None
    target=children[1].get("attributes",{})
    if children[1]!=node("Position",target) or set(target)-{"Player","Object","ShiftX"} or target.get("Player")!="Me" or target.get("Object")!="Pivot":return None
    try:shift=float(target.get("ShiftX","0"))
    except ValueError:return None
    if not math.isfinite(shift) or (not opening and shift!=0):return None
    locks=groups.get("Locks",{})
    lock_children=locks.get("children",[])
    if locks.get("attributes")!={} or len(lock_children)!=2:return None
    alternatives=next((x for x in lock_children if x.get("tag")=="Operator"),{})
    if alternatives.get("attributes")!={"Type":"Or"} or node("Item",{"Type":"Skeleton","SubType":"Skeleton"}) not in lock_children:return None
    expected=[node("Item",{"Type":"Weapon","SubType":k}) for k in ("TwoHanded","TwoHandedBlunt","Cudgel")]
    if sorted(map(lambda v:json.dumps(v,sort_keys=True),alternatives.get("children",[])))!=sorted(map(lambda v:json.dumps(v,sort_keys=True),expected)):return None
    if opening:
        if not (a.get("NoInterpolationFrames")=="1" and a.get("CameraCOMAlignStage")=="StartStance"
            and groups.get("Conditions")==node("Conditions",{},[node("Player",{"Number":"2"})])
            and groups.get("Events")==node("Events",{},[node("RoundStageStart",{"Name":"StartStance"})])
            and ("SetDirection" not in groups or groups.get("SetDirection")==node("SetDirection",{},[
                node("From",{"Player":"Me","Object":"Nodes","Part":"NPivot"}),
                node("To",{"Player":"Enemy","Object":"Nodes","Part":"NPivot"})]))):return None
    elif not (groups.get("Events")==node("Events",{},[node("AnimationEnd")])
        and groups.get("Conditions")==node("Conditions",{},[node("Operator",{"Type":"Or"},
            [node("CurrentAnimation",{"Name":k}) for k in ("StanceLeft","StanceRight","Win","$Move")])])):return None
    return {"heel":heel,"shift_x":shift}
two_handed_right=[v for row in two_handed_rows if (v:=two_handed_verified(row,True)) is not None]
two_handed_idle=[v for row in two_handed_rows if (v:=two_handed_verified(row,False)) is not None]
two_handed_open=two_handed_report["clips"].get("two_hand_stance",{})
two_handed_follow=two_handed_report["clips"].get("two_hand_stance_idle",{})
two_handed_ready=(len(two_handed_right)==len(two_handed_idle)==1
    and two_handed_open.get("status")==two_handed_follow.get("status")=="verified_runtime_buffer"
    and two_handed_open.get("frames",0)>4 and two_handed_follow.get("frames",0)>=50)
cinematic["two_handed_intro_right"]={"name":"TwoHandedStartStance-Right","clip":"two_hand_stance",
    "first":5,"end":two_handed_open["frames"],"mid":2,"native_intro":True,"native_no_interp":True,
    "ends_stage":True} if two_handed_ready else None
cinematic["two_handed_start_idle"]={"name":"TwoHandedStartStanceIdle","clip":"two_hand_stance_idle",
    "first":3,"end":50,"mid":2,"native_intro":True,"native_no_interp":False,
    "ends_stage":True} if two_handed_ready else None
cinematic["two_handed_open_heel"]=two_handed_right[0]["heel"] if two_handed_ready else None
cinematic["two_handed_idle_heel"]=two_handed_idle[0]["heel"] if two_handed_ready else None
cinematic["two_handed_open_shift_x"]=two_handed_right[0]["shift_x"] if two_handed_ready else None
two_handed_report.update({"runtime_transition_enabled":two_handed_ready,"opening_align":two_handed_right,
                    "idle_align":two_handed_idle,"scope":"physical entrance and idle handoff only; source actions retained for audit"})
binding["shared_two_handed_import"]=two_handed_report
save("analysis/shared_two_handed_entry_source.json",two_handed_report)
print("RF_SHARED_TWO_HANDED_ENTRY_SOURCE",json.dumps(two_handed_report),flush=True)
katana_rows=[]
for m in moves.iter("Move"):
    if not set(m.get("Template","").split("|")).intersection({"StanceRight","StartIdleStance"}):continue
    if not any(e.get("Type")=="Weapon" and e.get("Not")!="1" and
            "Katana" in e.get("SubType","").split("|") for e in m.findall("./Locks//Item")):continue
    key=Path(m.get("FileName","")).stem.casefold()
    if not key:continue
    katana_rows.append({"attributes":dict(m.attrib),"clip":key,
        "selectors":[entry_action_tree(e) for e in m if e.tag in
            {"Locks","Conditions","Events","Align","Actions","SetDirection"}]})
katana_rows=list({json.dumps(row,sort_keys=True):row for row in katana_rows}.values())
katana_report={"subtype":"Katana","source_declarations":katana_rows,"clips":{},
    "runtime_transition_enabled":False}
for key in sorted({row["clip"] for row in katana_rows}):
    info=raw.get(key)
    if info is None or key not in depth or not (R/info["source"]).is_file():
        katana_report["clips"][key]={"status":"original_buffer_required"}
        continue
    frames,roots=parse(key)
    counts=sorted(set(map(len,frames)))
    record={"frames":len(frames),"node_counts":counts,"sha256":info["sha256"],
        "source":info["source"],"depth_frames":depth[key]["frames"]}
    old=clips["clips"].get(key)
    if old is not None and (len(old["frames"])!=len(frames) or
            not all(same_points(f["points"],p) for f,p in zip(old["frames"],frames))):
        katana_report["clips"][key]={**record,"status":"existing_point_conflict"}
        continue
    if key in phys["tracks"] and phys["tracks"][key]!=roots:
        katana_report["clips"][key]={**record,"status":"existing_root_conflict"}
        continue
    if not frames or counts!=[67]:
        katana_report["clips"][key]={**record,"status":"unsupported_rig"}
        continue
    if old is None:
        clips["clips"][key]={"fps":30.0,"frames":[{"page":0,"rect":[0.]*4,
            "offset":[0.]*2,"size":[0.]*2,"points":p} for p in frames],
            "source":key+".bytes","armed":True}
    phys["tracks"][key]=roots
    katana_report["clips"][key]={**record,"status":"verified_runtime_buffer"}
# Use the actual original declaration, including its opening shift and heel.
def katana_verified(row, opening):
    a=row["attributes"]
    name="KatanaStartStance-Right" if opening else "KatanaStartStanceIdle"
    key="katana_stance" if opening else "katana_stance_idle"
    phase="StanceRight" if opening else "StartIdleStance"
    if a.get("Name")!=name or row["clip"]!=key or phase not in a.get("Template","").split("|"):return None
    expected={"FirstFrame":"4" if opening else "2","MidFrames":"2",
        "Priority":"12" if opening else "11","EndsStage":"1","MirrorNode":"NHeel_1"}
    if any(a.get(k)!=v for k,v in expected.items()) or a.get("EndFrame","0")!=("0" if opening else "39"):return None
    groups={e["tag"]:e for e in row["selectors"]}
    def node(tag,attributes=None,children=None):
        return {"tag":tag,"attributes":attributes or {},"children":children or []}
    align=groups.get("Align",{})
    children=align.get("children",[])
    if align.get("attributes")!={"Axis":"X|Z"} or len(children)!=2:return None
    heel=children[0].get("attributes",{}).get("Part")
    if heel not in ("NHeel_1","NHeel_2") or children[0]!=node("Pivot",{"Object":"Nodes","Part":heel}):return None
    target=children[1].get("attributes",{})
    if children[1]!=node("Position",target) or set(target)-{"Player","Object","ShiftX"} or target.get("Player")!="Me" or target.get("Object")!="Pivot":return None
    try:shift=float(target.get("ShiftX","0"))
    except ValueError:return None
    if not math.isfinite(shift) or (not opening and shift!=0):return None
    if groups.get("Locks")!=node("Locks",{},[
        node("Operator",{"Type":"Or"},[node("Item",{"Type":"Weapon","SubType":k})
            for k in ("Katana","NinjaSword","ShogunKatana")]),
        node("Item",{"Type":"Skeleton","SubType":"Skeleton"})]):return None
    if opening:
        if not (a.get("NoInterpolationFrames")=="1" and a.get("CameraCOMAlignStage")=="StartStance"
            and groups.get("Conditions")==node("Conditions",{},[node("Player",{"Number":"2"})])
            and groups.get("Events")==node("Events",{},[node("RoundStageStart",{"Name":"StartStance"})])
            and ("SetDirection" not in groups or groups.get("SetDirection")==node("SetDirection",{},[
                node("From",{"Player":"Me","Object":"Nodes","Part":"NPivot"}),
                node("To",{"Player":"Enemy","Object":"Nodes","Part":"NPivot"})]))):return None
    elif not (groups.get("Events")==node("Events",{},[node("AnimationEnd")])
        and groups.get("Conditions")==node("Conditions",{},[node("Operator",{"Type":"Or"},
            [node("CurrentAnimation",{"Name":k}) for k in ("StanceLeft","StanceRight","Win","$Move")])])):return None
    return {"heel":heel,"shift_x":shift}
katana_right=[v for row in katana_rows if (v:=katana_verified(row,True)) is not None]
katana_idle=[v for row in katana_rows if (v:=katana_verified(row,False)) is not None]
katana_open=katana_report["clips"].get("katana_stance",{})
katana_follow=katana_report["clips"].get("katana_stance_idle",{})
katana_ready=(len(katana_right)==len(katana_idle)==1
    and katana_open.get("status")==katana_follow.get("status")=="verified_runtime_buffer"
    and katana_open.get("frames",0)>4 and katana_follow.get("frames",0)>=40)
cinematic["katana_intro_right"]={"name":"KatanaStartStance-Right","clip":"katana_stance",
    "first":5,"end":katana_open["frames"],"mid":2,"native_intro":True,"native_no_interp":True,
    "ends_stage":True} if katana_ready else None
cinematic["katana_start_idle"]={"name":"KatanaStartStanceIdle","clip":"katana_stance_idle",
    "first":3,"end":40,"mid":2,"native_intro":True,"native_no_interp":False,
    "ends_stage":True} if katana_ready else None
cinematic["katana_open_heel"]=katana_right[0]["heel"] if katana_ready else None
cinematic["katana_idle_heel"]=katana_idle[0]["heel"] if katana_ready else None
cinematic["katana_open_shift_x"]=katana_right[0]["shift_x"] if katana_ready else None
katana_report.update({"runtime_transition_enabled":katana_ready,"opening_align":katana_right,
                    "idle_align":katana_idle,"scope":"physical entrance and idle handoff only; source actions retained for audit"})
binding["shared_katana_import"]=katana_report
save("analysis/shared_katana_entry_source.json",katana_report)
print("RF_SHARED_KATANA_ENTRY_SOURCE",json.dumps(katana_report),flush=True)
hunter_claws_rows=[]
for m in moves.iter("Move"):
    if not set(m.get("Template","").split("|")).intersection({"StanceRight","StartIdleStance"}):continue
    if not any(e.get("Type")=="Weapon" and e.get("Not")!="1" and
            "HunterClaws" in e.get("SubType","").split("|") for e in m.findall("./Locks//Item")):continue
    key=Path(m.get("FileName","")).stem.casefold()
    if not key:continue
    hunter_claws_rows.append({"attributes":dict(m.attrib),"clip":key,
        "selectors":[entry_action_tree(e) for e in m if e.tag in
            {"Locks","Conditions","Events","Align","Actions","SetDirection"}]})
hunter_claws_rows=list({json.dumps(row,sort_keys=True):row for row in hunter_claws_rows}.values())
hunter_claws_report={"subtype":"HunterClaws","source_declarations":hunter_claws_rows,"clips":{},
    "runtime_transition_enabled":False}
for key in sorted({row["clip"] for row in hunter_claws_rows}):
    info=raw.get(key)
    if info is None or key not in depth or not (R/info["source"]).is_file():
        hunter_claws_report["clips"][key]={"status":"original_buffer_required"}
        continue
    frames,roots=parse(key)
    counts=sorted(set(map(len,frames)))
    record={"frames":len(frames),"node_counts":counts,"sha256":info["sha256"],
        "source":info["source"],"depth_frames":depth[key]["frames"]}
    old=clips["clips"].get(key)
    if old is not None and (len(old["frames"])!=len(frames) or
            not all(same_points(f["points"],p) for f,p in zip(old["frames"],frames))):
        hunter_claws_report["clips"][key]={**record,"status":"existing_point_conflict"}
        continue
    if key in phys["tracks"] and phys["tracks"][key]!=roots:
        hunter_claws_report["clips"][key]={**record,"status":"existing_root_conflict"}
        continue
    if not frames or counts!=[67]:
        hunter_claws_report["clips"][key]={**record,"status":"unsupported_rig"}
        continue
    if old is None:
        clips["clips"][key]={"fps":30.0,"frames":[{"page":0,"rect":[0.]*4,
            "offset":[0.]*2,"size":[0.]*2,"points":p} for p in frames],
            "source":key+".bytes","armed":True}
    phys["tracks"][key]=roots
    hunter_claws_report["clips"][key]={**record,"status":"verified_runtime_buffer"}
# Use the actual original declaration, including its opening shift and heel.
def hunter_claws_verified(row, opening):
    a=row["attributes"]
    name="HunterClawsStartStance-Right" if opening else "HunterClawsStartStanceIdle"
    key="claws_stance" if opening else "claws_stance_idle"
    phase="StanceRight" if opening else "StartIdleStance"
    if a.get("Name")!=name or row["clip"]!=key or phase not in a.get("Template","").split("|"):return None
    expected={"FirstFrame":"4" if opening else "3","MidFrames":"2",
        "Priority":"12" if opening else "11","EndsStage":"1","MirrorNode":"NHeel_1"}
    if any(a.get(k)!=v for k,v in expected.items()) or a.get("EndFrame","0")!=("0" if opening else "47"):return None
    groups={e["tag"]:e for e in row["selectors"]}
    def node(tag,attributes=None,children=None):
        return {"tag":tag,"attributes":attributes or {},"children":children or []}
    align=groups.get("Align",{})
    children=align.get("children",[])
    if align.get("attributes")!={"Axis":"X|Z"} or len(children)!=2:return None
    heel=children[0].get("attributes",{}).get("Part")
    if heel not in ("NHeel_1","NHeel_2") or children[0]!=node("Pivot",{"Object":"Nodes","Part":heel}):return None
    target=children[1].get("attributes",{})
    if children[1]!=node("Position",target) or set(target)-{"Player","Object","ShiftX"} or target.get("Player")!="Me" or target.get("Object")!="Pivot":return None
    try:shift=float(target.get("ShiftX","0"))
    except ValueError:return None
    if not math.isfinite(shift) or (not opening and shift!=0):return None
    if groups.get("Locks")!=node("Locks",{},[
        node("Item",{"Type":"Weapon","SubType":"HunterClaws"}),
        node("Item",{"Type":"Skeleton","SubType":"Skeleton"})]):return None
    if opening:
        if not (a.get("NoInterpolationFrames")=="1" and a.get("CameraCOMAlignStage")=="StartStance"
            and groups.get("Conditions")==node("Conditions",{},[node("Player",{"Number":"2"})])
            and groups.get("Events")==node("Events",{},[node("RoundStageStart",{"Name":"StartStance"})])
            and groups.get("SetDirection")==node("SetDirection",{},[
                node("From",{"Player":"Me","Object":"Nodes","Part":"NPivot"}),
                node("To",{"Player":"Enemy","Object":"Nodes","Part":"NPivot"})])):return None
    elif not (groups.get("Events")==node("Events",{},[node("AnimationEnd")])
        and groups.get("Conditions")==node("Conditions",{},[node("Operator",{"Type":"Or"},
            [node("CurrentAnimation",{"Name":k}) for k in ("StanceLeft","StanceRight","Win","$Move")])])):return None
    return {"heel":heel,"shift_x":shift}
hunter_claws_right=[v for row in hunter_claws_rows if (v:=hunter_claws_verified(row,True)) is not None]
hunter_claws_idle=[v for row in hunter_claws_rows if (v:=hunter_claws_verified(row,False)) is not None]
hunter_claws_open=hunter_claws_report["clips"].get("claws_stance",{})
hunter_claws_follow=hunter_claws_report["clips"].get("claws_stance_idle",{})
hunter_claws_ready=(len(hunter_claws_right)==len(hunter_claws_idle)==1
    and hunter_claws_open.get("status")==hunter_claws_follow.get("status")=="verified_runtime_buffer"
    and hunter_claws_open.get("frames",0)>4 and hunter_claws_follow.get("frames",0)>=48)
cinematic["hunter_claws_intro_right"]={"name":"HunterClawsStartStance-Right","clip":"claws_stance",
    "first":5,"end":hunter_claws_open["frames"],"mid":2,"native_intro":True,"native_no_interp":True,
    "ends_stage":True} if hunter_claws_ready else None
cinematic["hunter_claws_start_idle"]={"name":"HunterClawsStartStanceIdle","clip":"claws_stance_idle",
    "first":4,"end":48,"mid":2,"native_intro":True,"native_no_interp":False,
    "ends_stage":True} if hunter_claws_ready else None
cinematic["hunter_claws_open_heel"]=hunter_claws_right[0]["heel"] if hunter_claws_ready else None
cinematic["hunter_claws_idle_heel"]=hunter_claws_idle[0]["heel"] if hunter_claws_ready else None
cinematic["hunter_claws_open_shift_x"]=hunter_claws_right[0]["shift_x"] if hunter_claws_ready else None
hunter_claws_report.update({"runtime_transition_enabled":hunter_claws_ready,"opening_align":hunter_claws_right,
                    "idle_align":hunter_claws_idle,"scope":"physical entrance and idle handoff only; source actions retained for audit"})
binding["shared_hunter_claws_import"]=hunter_claws_report
save("analysis/shared_hunter_claws_entry_source.json",hunter_claws_report)
print("RF_SHARED_HUNTER_CLAWS_ENTRY_SOURCE",json.dumps(hunter_claws_report),flush=True)
swords_rows=[]
for m in moves.iter("Move"):
    if not set(m.get("Template","").split("|")).intersection({"StanceRight","StartIdleStance"}):continue
    if not any(e.get("Type")=="Weapon" and e.get("Not")!="1" and
            "Swords" in e.get("SubType","").split("|") for e in m.findall("./Locks//Item")):continue
    key=Path(m.get("FileName","")).stem.casefold()
    if not key:continue
    swords_rows.append({"attributes":dict(m.attrib),"clip":key,
        "selectors":[entry_action_tree(e) for e in m if e.tag in
            {"Locks","Conditions","Events","Align","Actions","SetDirection"}]})
swords_rows=list({json.dumps(row,sort_keys=True):row for row in swords_rows}.values())
swords_report={"subtype":"Swords","source_declarations":swords_rows,"clips":{},
    "runtime_transition_enabled":False}
for key in sorted({row["clip"] for row in swords_rows}):
    info=raw.get(key)
    if info is None or key not in depth or not (R/info["source"]).is_file():
        swords_report["clips"][key]={"status":"original_buffer_required"}
        continue
    frames,roots=parse(key)
    counts=sorted(set(map(len,frames)))
    record={"frames":len(frames),"node_counts":counts,"sha256":info["sha256"],
        "source":info["source"],"depth_frames":depth[key]["frames"]}
    old=clips["clips"].get(key)
    if old is not None and (len(old["frames"])!=len(frames) or
            not all(same_points(f["points"],p) for f,p in zip(old["frames"],frames))):
        swords_report["clips"][key]={**record,"status":"existing_point_conflict"}
        continue
    if key in phys["tracks"] and phys["tracks"][key]!=roots:
        swords_report["clips"][key]={**record,"status":"existing_root_conflict"}
        continue
    if not frames or counts!=[67]:
        swords_report["clips"][key]={**record,"status":"unsupported_rig"}
        continue
    if old is None:
        clips["clips"][key]={"fps":30.0,"frames":[{"page":0,"rect":[0.]*4,
            "offset":[0.]*2,"size":[0.]*2,"points":p} for p in frames],
            "source":key+".bytes","armed":True}
    phys["tracks"][key]=roots
    swords_report["clips"][key]={**record,"status":"verified_runtime_buffer"}
# Use the actual original declaration, including its opening shift and heel.
def swords_verified(row, opening):
    a=row["attributes"]
    name="SwordsStartStance-Right" if opening else "SwordsStartStanceIdle"
    key="stance_weapon_1" if opening else "swords_stance_idle"
    phase="StanceRight" if opening else "StartIdleStance"
    if a.get("Name")!=name or row["clip"]!=key or phase not in a.get("Template","").split("|"):return None
    expected={"FirstFrame":"4" if opening else "2","MidFrames":"2",
        "Priority":"12" if opening else "11","EndsStage":"1","MirrorNode":"NHeel_1"}
    if any(a.get(k)!=v for k,v in expected.items()) or a.get("EndFrame","0")!=("0"):return None
    groups={e["tag"]:e for e in row["selectors"]}
    def node(tag,attributes=None,children=None):
        return {"tag":tag,"attributes":attributes or {},"children":children or []}
    align=groups.get("Align",{})
    children=align.get("children",[])
    if align.get("attributes")!={"Axis":"X|Z"} or len(children)!=2:return None
    heel=children[0].get("attributes",{}).get("Part")
    if heel not in ("NHeel_1","NHeel_2") or children[0]!=node("Pivot",{"Object":"Nodes","Part":heel}):return None
    target=children[1].get("attributes",{})
    if children[1]!=node("Position",target) or set(target)-{"Player","Object","ShiftX"} or target.get("Player")!="Me" or target.get("Object")!="Pivot":return None
    try:shift=float(target.get("ShiftX","0"))
    except ValueError:return None
    if not math.isfinite(shift) or (not opening and shift!=0):return None
    locks=groups.get("Locks",{})
    lock_children=locks.get("children",[])
    if locks.get("attributes")!={} or len(lock_children)!=2:return None
    alternatives=next((x for x in lock_children if x.get("tag")=="Operator"),{})
    if alternatives.get("attributes")!={"Type":"Or"} or node("Item",{"Type":"Skeleton","SubType":"Skeleton"}) not in lock_children:return None
    expected=[node("Item",{"Type":"Weapon","SubType":k})
            for k in ("Swords","ShuangGou","ChineseSabers","BigSwords","Sickles","Machete","Wakidzashi")]
    if sorted(map(lambda v:json.dumps(v,sort_keys=True),alternatives.get("children",[])))!=sorted(map(lambda v:json.dumps(v,sort_keys=True),expected)):return None
    if opening:
        if not (a.get("NoInterpolationFrames")=="1" and a.get("CameraCOMAlignStage")=="StartStance"
            and groups.get("Conditions")==node("Conditions",{},[node("Player",{"Number":"2"})])
            and groups.get("Events")==node("Events",{},[node("RoundStageStart",{"Name":"StartStance"})])
            and groups.get("SetDirection")==node("SetDirection",{},[
                node("From",{"Player":"Me","Object":"Nodes","Part":"NPivot"}),
                node("To",{"Player":"Enemy","Object":"Nodes","Part":"NPivot"})])):return None
    elif not (groups.get("Events")==node("Events",{},[node("AnimationEnd")])
        and groups.get("Conditions")==node("Conditions",{},[node("Operator",{"Type":"Or"},
            [node("CurrentAnimation",{"Name":k}) for k in ("StanceLeft","StanceRight","Win","$Move")])])):return None
    return {"heel":heel,"shift_x":shift}
swords_right=[v for row in swords_rows if (v:=swords_verified(row,True)) is not None]
swords_idle=[v for row in swords_rows if (v:=swords_verified(row,False)) is not None]
swords_open=swords_report["clips"].get("stance_weapon_1",{})
swords_follow=swords_report["clips"].get("swords_stance_idle",{})
swords_ready=(len(swords_right)==len(swords_idle)==1
    and swords_open.get("status")==swords_follow.get("status")=="verified_runtime_buffer"
    and swords_open.get("frames",0)>4 and swords_follow.get("frames",0)>2)
cinematic["swords_intro_right"]={"name":"SwordsStartStance-Right","clip":"stance_weapon_1",
    "first":5,"end":swords_open["frames"],"mid":2,"native_intro":True,"native_no_interp":True,
    "ends_stage":True} if swords_ready else None
cinematic["swords_start_idle"]={"name":"SwordsStartStanceIdle","clip":"swords_stance_idle",
    "first":3,"end":swords_follow["frames"],"mid":2,"native_intro":True,"native_no_interp":False,
    "ends_stage":True} if swords_ready else None
cinematic["swords_open_heel"]=swords_right[0]["heel"] if swords_ready else None
cinematic["swords_idle_heel"]=swords_idle[0]["heel"] if swords_ready else None
cinematic["swords_open_shift_x"]=swords_right[0]["shift_x"] if swords_ready else None
swords_report.update({"runtime_transition_enabled":swords_ready,"opening_align":swords_right,
                    "idle_align":swords_idle,"scope":"physical entrance and idle handoff only; source actions retained for audit"})
binding["shared_swords_import"]=swords_report
save("analysis/shared_swords_entry_source.json",swords_report)
print("RF_SHARED_SWORDS_ENTRY_SOURCE",json.dumps(swords_report),flush=True)
batons_rows=[]
for m in moves.iter("Move"):
    if not set(m.get("Template","").split("|")).intersection({"StanceRight","StartIdleStance"}):continue
    if not any(e.get("Type")=="Weapon" and e.get("Not")!="1" and
            "Batons" in e.get("SubType","").split("|") for e in m.findall("./Locks//Item")):continue
    key=Path(m.get("FileName","")).stem.casefold()
    if not key:continue
    batons_rows.append({"attributes":dict(m.attrib),"clip":key,
        "selectors":[entry_action_tree(e) for e in m if e.tag in
            {"Locks","Conditions","Events","Align","Actions","SetDirection"}]})
batons_rows=list({json.dumps(row,sort_keys=True):row for row in batons_rows}.values())
batons_report={"subtype":"Batons","source_declarations":batons_rows,"clips":{},
    "runtime_transition_enabled":False}
for key in sorted({row["clip"] for row in batons_rows}):
    info=raw.get(key)
    if info is None or key not in depth or not (R/info["source"]).is_file():
        batons_report["clips"][key]={"status":"original_buffer_required"}
        continue
    frames,roots=parse(key)
    counts=sorted(set(map(len,frames)))
    record={"frames":len(frames),"node_counts":counts,"sha256":info["sha256"],
        "source":info["source"],"depth_frames":depth[key]["frames"]}
    old=clips["clips"].get(key)
    if old is not None and (len(old["frames"])!=len(frames) or
            not all(same_points(f["points"],p) for f,p in zip(old["frames"],frames))):
        batons_report["clips"][key]={**record,"status":"existing_point_conflict"}
        continue
    if key in phys["tracks"] and phys["tracks"][key]!=roots:
        batons_report["clips"][key]={**record,"status":"existing_root_conflict"}
        continue
    if not frames or counts!=[67]:
        batons_report["clips"][key]={**record,"status":"unsupported_rig"}
        continue
    if old is None:
        clips["clips"][key]={"fps":30.0,"frames":[{"page":0,"rect":[0.]*4,
            "offset":[0.]*2,"size":[0.]*2,"points":p} for p in frames],
            "source":key+".bytes","armed":True}
    phys["tracks"][key]=roots
    batons_report["clips"][key]={**record,"status":"verified_runtime_buffer"}
# Use the actual original declaration, including its opening shift and heel.
def batons_verified(row, opening):
    a=row["attributes"]
    name="BatonsStartStance-Right" if opening else "BatonsStartStanceIdle"
    key="stance_weapon_1" if opening else "sticks_stance_idle"
    phase="StanceRight" if opening else "StartIdleStance"
    if a.get("Name")!=name or row["clip"]!=key or phase not in a.get("Template","").split("|"):return None
    expected={"FirstFrame":"4" if opening else "2","MidFrames":"2",
        "Priority":"12" if opening else "11","EndsStage":"1","MirrorNode":"NHeel_1"}
    if any(a.get(k)!=v for k,v in expected.items()) or a.get("EndFrame","0")!=("0"):return None
    groups={e["tag"]:e for e in row["selectors"]}
    def node(tag,attributes=None,children=None):
        return {"tag":tag,"attributes":attributes or {},"children":children or []}
    align=groups.get("Align",{})
    children=align.get("children",[])
    if align.get("attributes")!={"Axis":"X|Z"} or len(children)!=2:return None
    heel=children[0].get("attributes",{}).get("Part")
    if heel not in ("NHeel_1","NHeel_2") or children[0]!=node("Pivot",{"Object":"Nodes","Part":heel}):return None
    target=children[1].get("attributes",{})
    if children[1]!=node("Position",target) or set(target)-{"Player","Object","ShiftX"} or target.get("Player")!="Me" or target.get("Object")!="Pivot":return None
    try:shift=float(target.get("ShiftX","0"))
    except ValueError:return None
    if not math.isfinite(shift) or (not opening and shift!=0):return None
    locks=groups.get("Locks",{})
    lock_children=locks.get("children",[])
    if locks.get("attributes")!={} or len(lock_children)!=2:return None
    alternatives=next((x for x in lock_children if x.get("tag")=="Operator"),{})
    if alternatives.get("attributes")!={"Type":"Or"} or node("Item",{"Type":"Skeleton","SubType":"Skeleton"}) not in lock_children:return None
    expected=[node("Item",{"Type":"Weapon","SubType":k})
            for k in ("Batons","BattleHammers","FireBatons")]
    if sorted(map(lambda v:json.dumps(v,sort_keys=True),alternatives.get("children",[])))!=sorted(map(lambda v:json.dumps(v,sort_keys=True),expected)):return None
    if opening:
        if not (a.get("NoInterpolationFrames")=="1" and a.get("CameraCOMAlignStage")=="StartStance"
            and groups.get("Conditions")==node("Conditions",{},[node("Player",{"Number":"2"})])
            and groups.get("Events")==node("Events",{},[node("RoundStageStart",{"Name":"StartStance"})])
            and ("SetDirection" not in groups or groups.get("SetDirection")==node("SetDirection",{},[
                node("From",{"Player":"Me","Object":"Nodes","Part":"NPivot"}),
                node("To",{"Player":"Enemy","Object":"Nodes","Part":"NPivot"})]))):return None
    elif not (groups.get("Events")==node("Events",{},[node("AnimationEnd")])
        and groups.get("Conditions")==node("Conditions",{},[node("Operator",{"Type":"Or"},
            [node("CurrentAnimation",{"Name":k}) for k in ("StanceLeft","StanceRight","Win","$Move")])])):return None
    return {"heel":heel,"shift_x":shift}
batons_right=[v for row in batons_rows if (v:=batons_verified(row,True)) is not None]
batons_idle=[v for row in batons_rows if (v:=batons_verified(row,False)) is not None]
batons_open=batons_report["clips"].get("stance_weapon_1",{})
batons_follow=batons_report["clips"].get("sticks_stance_idle",{})
batons_ready=(len(batons_right)==len(batons_idle)==1
    and batons_open.get("status")==batons_follow.get("status")=="verified_runtime_buffer"
    and batons_open.get("frames",0)>4 and batons_follow.get("frames",0)>2)
cinematic["batons_intro_right"]={"name":"BatonsStartStance-Right","clip":"stance_weapon_1",
    "first":5,"end":batons_open["frames"],"mid":2,"native_intro":True,"native_no_interp":True,
    "ends_stage":True} if batons_ready else None
cinematic["batons_start_idle"]={"name":"BatonsStartStanceIdle","clip":"sticks_stance_idle",
    "first":3,"end":batons_follow["frames"],"mid":2,"native_intro":True,"native_no_interp":False,
    "ends_stage":True} if batons_ready else None
cinematic["batons_open_heel"]=batons_right[0]["heel"] if batons_ready else None
cinematic["batons_idle_heel"]=batons_idle[0]["heel"] if batons_ready else None
cinematic["batons_open_shift_x"]=batons_right[0]["shift_x"] if batons_ready else None
batons_report.update({"runtime_transition_enabled":batons_ready,"opening_align":batons_right,
                    "idle_align":batons_idle,"scope":"physical entrance and idle handoff only; source actions retained for audit"})
binding["shared_batons_import"]=batons_report
save("analysis/shared_batons_entry_source.json",batons_report)
print("RF_SHARED_BATONS_ENTRY_SOURCE",json.dumps(batons_report),flush=True)
tonfa_rows=[]
for m in moves.iter("Move"):
    if not set(m.get("Template","").split("|")).intersection({"StanceRight","StartIdleStance"}):continue
    if not any(e.get("Type")=="Weapon" and e.get("Not")!="1" and
            "Tonfa" in e.get("SubType","").split("|") for e in m.findall("./Locks//Item")):continue
    key=Path(m.get("FileName","")).stem.casefold()
    if not key:continue
    tonfa_rows.append({"attributes":dict(m.attrib),"clip":key,
        "selectors":[entry_action_tree(e) for e in m if e.tag in
            {"Locks","Conditions","Events","Align","Actions","SetDirection"}]})
tonfa_rows=list({json.dumps(row,sort_keys=True):row for row in tonfa_rows}.values())
tonfa_report={"subtype":"Tonfa","source_declarations":tonfa_rows,"clips":{},
    "runtime_transition_enabled":False}
for key in sorted({row["clip"] for row in tonfa_rows}):
    info=raw.get(key)
    if info is None or key not in depth or not (R/info["source"]).is_file():
        tonfa_report["clips"][key]={"status":"original_buffer_required"}
        continue
    frames,roots=parse(key)
    counts=sorted(set(map(len,frames)))
    record={"frames":len(frames),"node_counts":counts,"sha256":info["sha256"],
        "source":info["source"],"depth_frames":depth[key]["frames"]}
    old=clips["clips"].get(key)
    if old is not None and (len(old["frames"])!=len(frames) or
            not all(same_points(f["points"],p) for f,p in zip(old["frames"],frames))):
        tonfa_report["clips"][key]={**record,"status":"existing_point_conflict"}
        continue
    if key in phys["tracks"] and phys["tracks"][key]!=roots:
        tonfa_report["clips"][key]={**record,"status":"existing_root_conflict"}
        continue
    if not frames or counts!=[67]:
        tonfa_report["clips"][key]={**record,"status":"unsupported_rig"}
        continue
    if old is None:
        clips["clips"][key]={"fps":30.0,"frames":[{"page":0,"rect":[0.]*4,
            "offset":[0.]*2,"size":[0.]*2,"points":p} for p in frames],
            "source":key+".bytes","armed":True}
    phys["tracks"][key]=roots
    tonfa_report["clips"][key]={**record,"status":"verified_runtime_buffer"}
# Use the actual original declaration, including its opening shift and heel.
def tonfa_verified(row, opening):
    a=row["attributes"]
    name="TonfaStartStance-Right" if opening else "TonfaStartStanceIdle"
    key="tonfa_stance" if opening else "tonfa_stance_idle"
    phase="StanceRight" if opening else "StartIdleStance"
    if a.get("Name")!=name or row["clip"]!=key or phase not in a.get("Template","").split("|"):return None
    expected={"FirstFrame":"4" if opening else "2","MidFrames":"2",
        "Priority":"12" if opening else "11","EndsStage":"1","MirrorNode":"NHeel_1"}
    if any(a.get(k)!=v for k,v in expected.items()) or a.get("EndFrame","0")!=("0"):return None
    groups={e["tag"]:e for e in row["selectors"]}
    def node(tag,attributes=None,children=None):
        return {"tag":tag,"attributes":attributes or {},"children":children or []}
    align=groups.get("Align",{})
    children=align.get("children",[])
    if align.get("attributes")!={"Axis":"X|Z"} or len(children)!=2:return None
    heel=children[0].get("attributes",{}).get("Part")
    if heel not in ("NHeel_1","NHeel_2") or children[0]!=node("Pivot",{"Object":"Nodes","Part":heel}):return None
    target=children[1].get("attributes",{})
    if children[1]!=node("Position",target) or set(target)-{"Player","Object","ShiftX"} or target.get("Player")!="Me" or target.get("Object")!="Pivot":return None
    try:shift=float(target.get("ShiftX","0"))
    except ValueError:return None
    if not math.isfinite(shift) or (not opening and shift!=0):return None
    locks=groups.get("Locks",{})
    lock_children=locks.get("children",[])
    if locks.get("attributes")!={} or len(lock_children)!=2:return None
    alternatives=next((x for x in lock_children if x.get("tag")=="Operator"),{})
    if alternatives.get("attributes")!={"Type":"Or"} or node("Item",{"Type":"Skeleton","SubType":"Skeleton"}) not in lock_children:return None
    expected=[node("Item",{"Type":"Weapon","SubType":k})
            for k in ("Tonfa","TonfaGuns")]
    if sorted(map(lambda v:json.dumps(v,sort_keys=True),alternatives.get("children",[])))!=sorted(map(lambda v:json.dumps(v,sort_keys=True),expected)):return None
    if opening:
        if not (a.get("NoInterpolationFrames")=="1" and a.get("CameraCOMAlignStage")=="StartStance"
            and groups.get("Conditions")==node("Conditions",{},[node("Player",{"Number":"2"})])
            and groups.get("Events")==node("Events",{},[node("RoundStageStart",{"Name":"StartStance"})])
            and ("SetDirection" not in groups or groups.get("SetDirection")==node("SetDirection",{},[
                node("From",{"Player":"Me","Object":"Nodes","Part":"NPivot"}),
                node("To",{"Player":"Enemy","Object":"Nodes","Part":"NPivot"})]))):return None
    elif not (groups.get("Events")==node("Events",{},[node("AnimationEnd")])
        and groups.get("Conditions")==node("Conditions",{},[node("Operator",{"Type":"Or"},
            [node("CurrentAnimation",{"Name":k}) for k in ("StanceLeft","StanceRight","Win","$Move")])])):return None
    return {"heel":heel,"shift_x":shift}
tonfa_right=[v for row in tonfa_rows if (v:=tonfa_verified(row,True)) is not None]
tonfa_idle=[v for row in tonfa_rows if (v:=tonfa_verified(row,False)) is not None]
tonfa_open=tonfa_report["clips"].get("tonfa_stance",{})
tonfa_follow=tonfa_report["clips"].get("tonfa_stance_idle",{})
tonfa_ready=(len(tonfa_right)==len(tonfa_idle)==1
    and tonfa_open.get("status")==tonfa_follow.get("status")=="verified_runtime_buffer"
    and tonfa_open.get("frames",0)>4 and tonfa_follow.get("frames",0)>2)
cinematic["tonfa_intro_right"]={"name":"TonfaStartStance-Right","clip":"tonfa_stance",
    "first":5,"end":tonfa_open["frames"],"mid":2,"native_intro":True,"native_no_interp":True,
    "ends_stage":True} if tonfa_ready else None
cinematic["tonfa_start_idle"]={"name":"TonfaStartStanceIdle","clip":"tonfa_stance_idle",
    "first":3,"end":tonfa_follow["frames"],"mid":2,"native_intro":True,"native_no_interp":False,
    "ends_stage":True} if tonfa_ready else None
cinematic["tonfa_open_heel"]=tonfa_right[0]["heel"] if tonfa_ready else None
cinematic["tonfa_idle_heel"]=tonfa_idle[0]["heel"] if tonfa_ready else None
cinematic["tonfa_open_shift_x"]=tonfa_right[0]["shift_x"] if tonfa_ready else None
tonfa_report.update({"runtime_transition_enabled":tonfa_ready,"opening_align":tonfa_right,
                    "idle_align":tonfa_idle,"scope":"physical entrance and idle handoff only; source actions retained for audit"})
binding["shared_tonfa_import"]=tonfa_report
save("analysis/shared_tonfa_entry_source.json",tonfa_report)
print("RF_SHARED_TONFA_ENTRY_SOURCE",json.dumps(tonfa_report),flush=True)
power_fists_rows=[]
for m in moves.iter("Move"):
    if not set(m.get("Template","").split("|")).intersection({"StanceRight","StartIdleStance"}):continue
    if not any(e.get("Type")=="Weapon" and e.get("Not")!="1" and
            "PowerFists" in e.get("SubType","").split("|") for e in m.findall("./Locks//Item")):continue
    key=Path(m.get("FileName","")).stem.casefold()
    if not key:continue
    power_fists_rows.append({"attributes":dict(m.attrib),"clip":key,
        "selectors":[entry_action_tree(e) for e in m if e.tag in
            {"Locks","Conditions","Events","Align","Actions","SetDirection"}]})
power_fists_rows=list({json.dumps(row,sort_keys=True):row for row in power_fists_rows}.values())
power_fists_report={"subtype":"PowerFists","source_declarations":power_fists_rows,"clips":{},
    "runtime_transition_enabled":False}
for key in sorted({row["clip"] for row in power_fists_rows}):
    info=raw.get(key)
    if info is None or key not in depth or not (R/info["source"]).is_file():
        power_fists_report["clips"][key]={"status":"original_buffer_required"}
        continue
    frames,roots=parse(key)
    counts=sorted(set(map(len,frames)))
    record={"frames":len(frames),"node_counts":counts,"sha256":info["sha256"],
        "source":info["source"],"depth_frames":depth[key]["frames"]}
    old=clips["clips"].get(key)
    if old is not None and (len(old["frames"])!=len(frames) or
            not all(same_points(f["points"],p) for f,p in zip(old["frames"],frames))):
        power_fists_report["clips"][key]={**record,"status":"existing_point_conflict"}
        continue
    if key in phys["tracks"] and phys["tracks"][key]!=roots:
        power_fists_report["clips"][key]={**record,"status":"existing_root_conflict"}
        continue
    if not frames or counts!=[209]:
        power_fists_report["clips"][key]={**record,"status":"unsupported_rig"}
        continue
    if old is None:
        clips["clips"][key]={"fps":30.0,"frames":[{"page":0,"rect":[0.]*4,
            "offset":[0.]*2,"size":[0.]*2,"points":p} for p in frames],
            "source":key+".bytes","armed":True}
    phys["tracks"][key]=roots
    power_fists_report["clips"][key]={**record,"status":"verified_runtime_buffer"}
# Use the actual original declaration, including its opening shift and heel.
def power_fists_verified(row, opening):
    a=row["attributes"]
    name="PowerFistsStartStance-Right" if opening else "PowerFistsStartStanceIdle"
    key="power_fists_stance" if opening else "power_fists_stance_idle"
    phase="StanceRight" if opening else "StartIdleStance"
    if a.get("Name")!=name or row["clip"]!=key or phase not in a.get("Template","").split("|"):return None
    expected={"FirstFrame":"4" if opening else "2","MidFrames":"2",
        "Priority":"12" if opening else "11","EndsStage":"1","MirrorNode":"NHeel_1"}
    if any(a.get(k)!=v for k,v in expected.items()) or a.get("EndFrame","0")!=("0"):return None
    groups={e["tag"]:e for e in row["selectors"]}
    def node(tag,attributes=None,children=None):
        return {"tag":tag,"attributes":attributes or {},"children":children or []}
    align=groups.get("Align",{})
    children=align.get("children",[])
    if align.get("attributes")!={"Axis":"X|Z"} or len(children)!=2:return None
    heel=children[0].get("attributes",{}).get("Part")
    if heel not in ("NHeel_1","NHeel_2") or children[0]!=node("Pivot",{"Object":"Nodes","Part":heel}):return None
    target=children[1].get("attributes",{})
    if children[1]!=node("Position",target) or set(target)-{"Player","Object","ShiftX"} or target.get("Player")!="Me" or target.get("Object")!="Pivot":return None
    try:shift=float(target.get("ShiftX","0"))
    except ValueError:return None
    if not math.isfinite(shift) or (not opening and shift!=0):return None
    locks=groups.get("Locks",{})
    lock_children=locks.get("children",[])
    if locks.get("attributes")!={} or len(lock_children)!=2:return None
    alternatives=next((x for x in lock_children if x.get("tag")=="Operator"),{})
    if alternatives.get("attributes")!={"Type":"Or"} or node("Item",{"Type":"Skeleton","SubType":"Skeleton"}) not in lock_children:return None
    expected=[node("Item",{"Type":"Weapon","SubType":k})
            for k in ("PowerFists","PowerFistsPrometheus")]
    if sorted(map(lambda v:json.dumps(v,sort_keys=True),alternatives.get("children",[])))!=sorted(map(lambda v:json.dumps(v,sort_keys=True),expected)):return None
    if opening:
        if not (a.get("NoInterpolationFrames")=="1" and a.get("CameraCOMAlignStage")=="StartStance"
            and groups.get("Conditions")==node("Conditions",{},[node("Player",{"Number":"2"})])
            and groups.get("Events")==node("Events",{},[node("RoundStageStart",{"Name":"StartStance"})])
            and ("SetDirection" not in groups or groups.get("SetDirection")==node("SetDirection",{},[
                node("From",{"Player":"Me","Object":"Nodes","Part":"NPivot"}),
                node("To",{"Player":"Enemy","Object":"Nodes","Part":"NPivot"})]))):return None
    elif not (groups.get("Events")==node("Events",{},[node("AnimationEnd")])
        and groups.get("Conditions")==node("Conditions",{},[node("Operator",{"Type":"Or"},
            [node("CurrentAnimation",{"Name":k}) for k in ("StanceLeft","StanceRight","Win","$Move")])])):return None
    return {"heel":heel,"shift_x":shift}
power_fists_right=[v for row in power_fists_rows if (v:=power_fists_verified(row,True)) is not None]
power_fists_idle=[v for row in power_fists_rows if (v:=power_fists_verified(row,False)) is not None]
power_fists_open=power_fists_report["clips"].get("power_fists_stance",{})
power_fists_follow=power_fists_report["clips"].get("power_fists_stance_idle",{})
power_fists_ready=(len(power_fists_right)==len(power_fists_idle)==1
    and power_fists_open.get("status")==power_fists_follow.get("status")=="verified_runtime_buffer"
    and power_fists_open.get("frames",0)>4 and power_fists_follow.get("frames",0)>2)
cinematic["power_fists_intro_right"]={"name":"PowerFistsStartStance-Right","clip":"power_fists_stance",
    "first":5,"end":power_fists_open["frames"],"mid":2,"native_intro":True,"native_no_interp":True,
    "ends_stage":True} if power_fists_ready else None
cinematic["power_fists_start_idle"]={"name":"PowerFistsStartStanceIdle","clip":"power_fists_stance_idle",
    "first":3,"end":power_fists_follow["frames"],"mid":2,"native_intro":True,"native_no_interp":False,
    "ends_stage":True} if power_fists_ready else None
cinematic["power_fists_open_heel"]=power_fists_right[0]["heel"] if power_fists_ready else None
cinematic["power_fists_idle_heel"]=power_fists_idle[0]["heel"] if power_fists_ready else None
cinematic["power_fists_open_shift_x"]=power_fists_right[0]["shift_x"] if power_fists_ready else None
power_fists_report.update({"runtime_transition_enabled":power_fists_ready,"full_extended_handoff":False,"authored_nodes":209,"live_body_nodes":67,"opening_align":power_fists_right,
                    "idle_align":power_fists_idle,"scope":"209 authored nodes retained; standard 67-node body handoff only; extended weapon state and source actions pending"})
# Resolve model references from the actual equipped item declarations.
# Do not assume that XML order equals a native animation point index.
power_fists_model_refs=set()
power_fists_items=[]
for config_dir in (R/"source_data/config",R/"source_data/base_config"):
    for list_path in sorted(config_dir.glob("list*.xml")):
        try: catalog=ET.parse(list_path).getroot()
        except ET.ParseError: continue
        for item in catalog.findall("./Items/Item"):
            if item.get("Name")!="WEAPON_POWER_FISTS" or item.get("Type")!="Weapon":continue
            power_fists_items.append({"source":list_path.relative_to(R).as_posix(),"item":entry_action_tree(item)})
            for e in item.iter():
                for v in e.attrib.values():
                    for token in v.split("|"):
                        key=Path(token.replace(chr(92),"/")).stem.casefold()
                        if key:power_fists_model_refs.add(key)
power_fists_models=[]
for model_path in sorted((R/"source_data/equipment").glob("*.xml")):
    if model_path.stem.casefold() not in power_fists_model_refs:continue
    try:model=ET.parse(model_path).getroot()
    except ET.ParseError:continue
    nodes=model.find("Nodes")
    if nodes is None:continue
    names=[n.tag for n in nodes]
    power_fists_models.append({"source":model_path.relative_to(R).as_posix(),
        "sha256":hashlib.sha256(model_path.read_bytes()).hexdigest(),"node_count":len(names),
        "unique_names":len(set(names)),"standard_prefix":names[:67]==standard,
        "nodes":[entry_action_tree(n) for n in nodes]})
power_fists_report["model_binding"]={"item_declarations":power_fists_items,
    "model_candidates":power_fists_models,"native_order_verified":False}
# Compare named source LCCs against all serialized extended channels.
# This is a geometric correspondence diagnostic, not native-order proof.
def audit_entry_macro_channels(model_rows, keys, expected_count):
    result=[]
    for row in model_rows:
        names=[n["tag"] for n in row["nodes"]]
        index={name:i for i,name in enumerate(standard)}
        if len(names)!=expected_count or len(set(names))!=len(names) or set(names)&set(index):continue
        weights={}
        unresolved=[]
        for n in row["nodes"]:
            a=n["attributes"]
            try:
                count=int(a["NodesCount"])
                if a.get("Type")!="MacroNode" or count<=0:raise ValueError("not a direct macro")
                w=[(index[a["ChildNode"+str(i)]],float(a["LCC"+str(i)])) for i in range(1,count+1)]
                if not all(math.isfinite(v) for _,v in w):raise ValueError("nonfinite LCC")
                weights[n["tag"]]=w
            except (KeyError,ValueError,TypeError):
                unresolved.append(n["tag"])
        per_clip={}
        for key in keys:
            if key not in raw or not (R/raw[key]["source"]).is_file():continue
            # Validate the original payload and its manifest before evaluating raw XYZ.
            parse(key)
            b=(R/raw[key]["source"]).read_bytes()
            n,=struct.unpack_from("<I",b)
            off=4;frames=[]
            for _ in range(n):
                marker,count=struct.unpack_from("<BI",b,off);off+=5
                if count!=67+expected_count:break
                frames.append(list(struct.iter_unpack("<fff",b[off:off+count*12])))
                off+=count*12
            if len(frames)!=n:continue
            # Whole-clip RMS ranks, plus peak residual for the best channel.
            # A one-unit diagnostic tolerance is shared with the Itu rig audit.
            matches={}
            for name,w in weights.items():
                predicted=[tuple(sum(f[j][axis]*v for j,v in w) for axis in range(3)) for f in frames]
                costs=[]
                for channel in range(67,67+expected_count):
                    residuals=[math.dist(p,f[channel]) for p,f in zip(predicted,frames)]
                    costs.append((math.sqrt(sum(v*v for v in residuals)/n),channel,max(residuals)))
                costs.sort()
                best=costs[0]
                matches[name]={"channel":best[1],"rms":best[0],"max":best[2],
                    "second_rms":costs[1][0] if len(costs)>1 else None,
                    "within_tolerance":[c for rms,c,peak in costs if peak<1.0]}
            per_clip[key]=matches
        consensus={}
        if len(per_clip)==len(keys):
            for name in weights:
                sets=[set(rows[name]["within_tolerance"]) for rows in per_clip.values()]
                common=set.intersection(*sets)
                if len(common)==1:consensus[name]=next(iter(common))
        # Exclude collisions even when individual matches are unique.
        unique={name:i for name,i in consensus.items() if list(consensus.values()).count(i)==1}
        result.append({"source":row["source"],"direct_lcc_nodes":len(weights),"unresolved_nodes":unresolved,
            "per_clip":per_clip,"unique_geometric_candidates":unique,
            "candidate_count":len(unique),"native_order_verified":False,
            "xml_order_agreement":sum(unique.get(name)==67+i for i,name in enumerate(names))})
    return result
# Resolve nested LCC relations using actual serialized parent positions, not
# flattened base-body coefficients: an authored parent may move independently.
# Separate idle-only evidence from cross-clip validation and reject collisions.
def audit_layered_entry_channels(model_rows, keys, expected_count):
    result=[]
    samples={}
    for key in keys:
        if key not in raw or not (R/raw[key]["source"]).is_file():continue
        parse(key)
        b=(R/raw[key]["source"]).read_bytes()
        n,=struct.unpack_from("<I",b)
        off=4;frames=[]
        for _ in range(n):
            marker,count=struct.unpack_from("<BI",b,off);off+=5
            if count!=67+expected_count:break
            frames.append(list(struct.iter_unpack("<fff",b[off:off+count*12])))
            off+=count*12
        if n and len(frames)==n:samples[key]=frames
    if len(samples)!=len(keys):return result
    for row in model_rows:
        names=[n["tag"] for n in row["nodes"]]
        base={name:i for i,name in enumerate(standard)}
        if len(set(names))!=len(names) or set(names)&set(base):continue
        graph={}
        for node in row["nodes"]:
            a=node["attributes"]
            try:
                n=int(a["NodesCount"])
                if a.get("Type")!="MacroNode" or n<=0:continue
                pairs=[(a["ChildNode"+str(i)],float(a["LCC"+str(i)])) for i in range(1,n+1)]
                if all(math.isfinite(v) for _,v in pairs):graph[node["tag"]]=pairs
            except (KeyError,ValueError,TypeError):continue
        resolved=dict(base);evidence={};rejected={};layers=[]
        # Idle provides a reference even for independently animated opening
        # anchors. Such anchors remain labelled idle-only until verified.
        idle=keys[-1]
        def scores(frames,w,channels):
            predicted=[tuple(sum(f[j][axis]*v for j,v in w) for axis in range(3)) for f in frames]
            values=[]
            for channel in channels:
                errs=[math.dist(p,f[channel]) for p,f in zip(predicted,frames)]
                values.append((math.sqrt(sum(v*v for v in errs)/len(errs)),channel,max(errs)))
            return sorted(values)
        channels=list(range(67,67+expected_count))
        for _ in range(len(graph)):
            ready={name:[(resolved[c],v) for c,v in w] for name,w in graph.items()
                if name not in resolved and all(c in resolved for c,_ in w)}
            proposals={}
            occupied=set(resolved.values())-set(base.values())
            for name,w in ready.items():
                ranks={key:scores(frames,w,channels) for key,frames in samples.items()}
                matches={key:{i for rms,i,peak in values if peak<1.0} for key,values in ranks.items()}
                common=set.intersection(*matches.values())
                # Do not let an occupied channel turn an ambiguous match into a unique one.
                candidates=common if len(common)==1 else matches[idle] if not common and len(matches[idle])==1 else set()
                if len(candidates)!=1:
                    rejected[name]={"reason":"ambiguous_or_no_match","matches":{k:sorted(v) for k,v in matches.items()}}
                    continue
                i=next(iter(candidates))
                if i in occupied:
                    rejected[name]={"reason":"occupied_channel","channel":i}
                    continue
                proposals[name]={"channel":i,"support":"both_clips" if common=={i} else "idle_only",
                    "parent_channels":[j for j,_ in w],
                    "residuals":{key:{"rms":rms,"max":peak} for key,values in ranks.items() for rms,j,peak in values if j==i}}
            # Two named nodes competing for one serialized position remain unresolved.
            accepted={name:p for name,p in proposals.items()
                if sum(q["channel"]==p["channel"] for q in proposals.values())==1}
            for name,p in proposals.items():
                if name not in accepted:rejected[name]={"reason":"competing_name","channel":p["channel"]}
            if not accepted:break
            layers.append(sorted(accepted))
            for name,p in accepted.items():
                resolved[name]=p["channel"];evidence[name]=p;rejected.pop(name,None)
        for name,w in graph.items():
            if name not in resolved and name not in rejected:
                rejected[name]={"reason":"unresolved_parent","parents":[c for c,_ in w if c not in resolved]}
        result.append({"source":row["source"],"model_nodes":len(names),"animated_channels":expected_count,
            "graph_nodes":len(graph),"layers":layers,"evidence":evidence,
            "cross_clip_count":sum(p["support"]=="both_clips" for p in evidence.values()),
            "idle_only_count":sum(p["support"]=="idle_only" for p in evidence.values()),
            "unassigned_channels":sorted(set(channels)-{p["channel"] for p in evidence.values()}),
            "rejected":rejected,"native_order_verified":False,
            "xml_order_agreement":sum(evidence.get(name,{}).get("channel")==67+i for i,name in enumerate(names))})
    return result
power_fists_report["model_binding"]["macro_channel_diagnostic"]=audit_entry_macro_channels(
    power_fists_models,("power_fists_stance","power_fists_stance_idle"),142)
power_fists_report["model_binding"]["layered_channel_diagnostic"]=audit_layered_entry_channels(
    power_fists_models,("power_fists_stance","power_fists_stance_idle"),142)
power_fists_report["extended_history_seeded"]=power_fists_ready
power_fists_report["scope"]="209 authored nodes retained; both 142-node weapon samples seeded in MotionState; live extended solver and model mapping pending"
binding["shared_power_fists_import"]=power_fists_report
save("analysis/shared_power_fists_entry_source.json",power_fists_report)
print("RF_SHARED_POWER_FISTS_ENTRY_SOURCE",json.dumps(power_fists_report),flush=True)
glaive_rows=[]
for m in moves.iter("Move"):
    if not set(m.get("Template","").split("|")).intersection({"StanceRight","StartIdleStance"}):continue
    if not any(e.get("Type")=="Weapon" and e.get("Not")!="1" and
            "Glaive" in e.get("SubType","").split("|") for e in m.findall("./Locks//Item")):continue
    key=Path(m.get("FileName","")).stem.casefold()
    if not key:continue
    glaive_rows.append({"attributes":dict(m.attrib),"clip":key,
        "selectors":[entry_action_tree(e) for e in m if e.tag in
            {"Locks","Conditions","Events","Align","Actions","SetDirection"}]})
glaive_rows=list({json.dumps(row,sort_keys=True):row for row in glaive_rows}.values())
glaive_report={"subtype":"Glaive","source_declarations":glaive_rows,"clips":{},
    "runtime_transition_enabled":False}
for key in sorted({row["clip"] for row in glaive_rows}):
    info=raw.get(key)
    if info is None or key not in depth or not (R/info["source"]).is_file():
        glaive_report["clips"][key]={"status":"original_buffer_required"}
        continue
    frames,roots=parse(key)
    counts=sorted(set(map(len,frames)))
    record={"frames":len(frames),"node_counts":counts,"sha256":info["sha256"],
        "source":info["source"],"depth_frames":depth[key]["frames"]}
    old=clips["clips"].get(key)
    if old is not None and (len(old["frames"])!=len(frames) or
            not all(same_points(f["points"],p) for f,p in zip(old["frames"],frames))):
        glaive_report["clips"][key]={**record,"status":"existing_point_conflict"}
        continue
    if key in phys["tracks"] and phys["tracks"][key]!=roots:
        glaive_report["clips"][key]={**record,"status":"existing_root_conflict"}
        continue
    if not frames or counts!=[67]:
        glaive_report["clips"][key]={**record,"status":"unsupported_rig"}
        continue
    if old is None:
        clips["clips"][key]={"fps":30.0,"frames":[{"page":0,"rect":[0.]*4,
            "offset":[0.]*2,"size":[0.]*2,"points":p} for p in frames],
            "source":key+".bytes","armed":True}
    phys["tracks"][key]=roots
    glaive_report["clips"][key]={**record,"status":"verified_runtime_buffer"}
# Use the actual original declaration, including its opening shift and heel.
def glaive_verified(row, opening):
    a=row["attributes"]
    name="GlaiveStartStance-Right" if opening else "GlaiveStartStanceIdle"
    key="glaive_stance" if opening else "glaive_stance_idle"
    phase="StanceRight" if opening else "StartIdleStance"
    if a.get("Name")!=name or row["clip"]!=key or phase not in a.get("Template","").split("|"):return None
    expected={"FirstFrame":"4" if opening else "2","MidFrames":"2",
        "Priority":"12" if opening else "11","EndsStage":"1","MirrorNode":"NHeel_1"}
    if any(a.get(k)!=v for k,v in expected.items()) or a.get("EndFrame","0")!=("0"):return None
    groups={e["tag"]:e for e in row["selectors"]}
    def node(tag,attributes=None,children=None):
        return {"tag":tag,"attributes":attributes or {},"children":children or []}
    align=groups.get("Align",{})
    children=align.get("children",[])
    if align.get("attributes")!={"Axis":"X|Z"} or len(children)!=2:return None
    heel=children[0].get("attributes",{}).get("Part")
    if heel not in ("NHeel_1","NHeel_2") or children[0]!=node("Pivot",{"Object":"Nodes","Part":heel}):return None
    target=children[1].get("attributes",{})
    if children[1]!=node("Position",target) or set(target)-{"Player","Object","ShiftX"} or target.get("Player")!="Me" or target.get("Object")!="Pivot":return None
    try:shift=float(target.get("ShiftX","0"))
    except ValueError:return None
    if not math.isfinite(shift) or (not opening and shift!=0):return None
    locks=groups.get("Locks",{})
    lock_children=locks.get("children",[])
    if locks.get("attributes")!={} or len(lock_children)!=2:return None
    alternatives=next((x for x in lock_children if x.get("tag")=="Operator"),{})
    if alternatives.get("attributes")!={"Type":"Or"} or node("Item",{"Type":"Skeleton","SubType":"Skeleton"}) not in lock_children:return None
    expected=[node("Item",{"Type":"Weapon","SubType":k})
            for k in ("Glaive","SilverGlaive")]
    if sorted(map(lambda v:json.dumps(v,sort_keys=True),alternatives.get("children",[])))!=sorted(map(lambda v:json.dumps(v,sort_keys=True),expected)):return None
    if opening:
        if not (a.get("NoInterpolationFrames")=="1" and a.get("CameraCOMAlignStage")=="StartStance"
            and groups.get("Conditions")==node("Conditions",{},[node("Player",{"Number":"2"})])
            and groups.get("Events")==node("Events",{},[node("RoundStageStart",{"Name":"StartStance"})])
            and ("SetDirection" not in groups or groups.get("SetDirection")==node("SetDirection",{},[
                node("From",{"Player":"Me","Object":"Nodes","Part":"NPivot"}),
                node("To",{"Player":"Enemy","Object":"Nodes","Part":"NPivot"})]))):return None
    elif not (groups.get("Events")==node("Events",{},[node("AnimationEnd")])
        and groups.get("Conditions")==node("Conditions",{},[node("Operator",{"Type":"Or"},
            [node("CurrentAnimation",{"Name":k}) for k in ("StanceLeft","StanceRight","Win","$Move")])])):return None
    return {"heel":heel,"shift_x":shift}
glaive_right=[v for row in glaive_rows if (v:=glaive_verified(row,True)) is not None]
glaive_idle=[v for row in glaive_rows if (v:=glaive_verified(row,False)) is not None]
glaive_open=glaive_report["clips"].get("glaive_stance",{})
glaive_follow=glaive_report["clips"].get("glaive_stance_idle",{})
glaive_ready=(len(glaive_right)==len(glaive_idle)==1
    and glaive_open.get("status")==glaive_follow.get("status")=="verified_runtime_buffer"
    and glaive_open.get("frames",0)>4 and glaive_follow.get("frames",0)>2)
cinematic["glaive_intro_right"]={"name":"GlaiveStartStance-Right","clip":"glaive_stance",
    "first":5,"end":glaive_open["frames"],"mid":2,"native_intro":True,"native_no_interp":True,
    "ends_stage":True} if glaive_ready else None
cinematic["glaive_start_idle"]={"name":"GlaiveStartStanceIdle","clip":"glaive_stance_idle",
    "first":3,"end":glaive_follow["frames"],"mid":2,"native_intro":True,"native_no_interp":False,
    "ends_stage":True} if glaive_ready else None
cinematic["glaive_open_heel"]=glaive_right[0]["heel"] if glaive_ready else None
cinematic["glaive_idle_heel"]=glaive_idle[0]["heel"] if glaive_ready else None
cinematic["glaive_open_shift_x"]=glaive_right[0]["shift_x"] if glaive_ready else None
glaive_report.update({"runtime_transition_enabled":glaive_ready,"opening_align":glaive_right,
                    "idle_align":glaive_idle,"scope":"physical entrance and idle handoff only; source actions retained for audit"})
binding["shared_glaive_import"]=glaive_report
save("analysis/shared_glaive_entry_source.json",glaive_report)
print("RF_SHARED_GLAIVE_ENTRY_SOURCE",json.dumps(glaive_report),flush=True)
staff_rows=[]
for m in moves.iter("Move"):
    if not set(m.get("Template","").split("|")).intersection({"StanceRight","StartIdleStance"}):continue
    if not any(e.get("Type")=="Weapon" and e.get("Not")!="1" and
            "Staff" in e.get("SubType","").split("|") for e in m.findall("./Locks//Item")):continue
    key=Path(m.get("FileName","")).stem.casefold()
    if not key:continue
    staff_rows.append({"attributes":dict(m.attrib),"clip":key,
        "selectors":[entry_action_tree(e) for e in m if e.tag in
            {"Locks","Conditions","Events","Align","Actions","SetDirection"}]})
staff_rows=list({json.dumps(row,sort_keys=True):row for row in staff_rows}.values())
staff_report={"subtype":"Staff","source_declarations":staff_rows,"clips":{},
    "runtime_transition_enabled":False}
for key in sorted({row["clip"] for row in staff_rows}):
    info=raw.get(key)
    if info is None or key not in depth or not (R/info["source"]).is_file():
        staff_report["clips"][key]={"status":"original_buffer_required"}
        continue
    frames,roots=parse(key)
    counts=sorted(set(map(len,frames)))
    record={"frames":len(frames),"node_counts":counts,"sha256":info["sha256"],
        "source":info["source"],"depth_frames":depth[key]["frames"]}
    old=clips["clips"].get(key)
    if old is not None and (len(old["frames"])!=len(frames) or
            not all(same_points(f["points"],p) for f,p in zip(old["frames"],frames))):
        staff_report["clips"][key]={**record,"status":"existing_point_conflict"}
        continue
    if key in phys["tracks"] and phys["tracks"][key]!=roots:
        staff_report["clips"][key]={**record,"status":"existing_root_conflict"}
        continue
    if not frames or counts!=[67]:
        staff_report["clips"][key]={**record,"status":"unsupported_rig"}
        continue
    if old is None:
        clips["clips"][key]={"fps":30.0,"frames":[{"page":0,"rect":[0.]*4,
            "offset":[0.]*2,"size":[0.]*2,"points":p} for p in frames],
            "source":key+".bytes","armed":True}
    phys["tracks"][key]=roots
    staff_report["clips"][key]={**record,"status":"verified_runtime_buffer"}
# Use the actual original declaration, including its opening shift and heel.
def staff_verified(row, opening):
    a=row["attributes"]
    name="StaffStartStance-Right" if opening else "StaffStartStanceIdle"
    key="staff_stance" if opening else "staff_stance_idle"
    phase="StanceRight" if opening else "StartIdleStance"
    if a.get("Name")!=name or row["clip"]!=key or phase not in a.get("Template","").split("|"):return None
    expected={"FirstFrame":"4" if opening else "2","MidFrames":"2",
        "Priority":"12" if opening else "11","EndsStage":"1","MirrorNode":"NHeel_1"}
    if any(a.get(k)!=v for k,v in expected.items()) or a.get("EndFrame","0")!=("0"):return None
    groups={e["tag"]:e for e in row["selectors"]}
    def node(tag,attributes=None,children=None):
        return {"tag":tag,"attributes":attributes or {},"children":children or []}
    align=groups.get("Align",{})
    children=align.get("children",[])
    if align.get("attributes")!={"Axis":"X|Z"} or len(children)!=2:return None
    heel=children[0].get("attributes",{}).get("Part")
    if heel not in ("NHeel_1","NHeel_2") or children[0]!=node("Pivot",{"Object":"Nodes","Part":heel}):return None
    target=children[1].get("attributes",{})
    if children[1]!=node("Position",target) or set(target)-{"Player","Object","ShiftX"} or target.get("Player")!="Me" or target.get("Object")!="Pivot":return None
    try:shift=float(target.get("ShiftX","0"))
    except ValueError:return None
    if not math.isfinite(shift) or (not opening and shift!=0):return None
    locks=groups.get("Locks",{})
    lock_children=locks.get("children",[])
    if locks.get("attributes")!={} or len(lock_children)!=2:return None
    alternatives=next((x for x in lock_children if x.get("tag")=="Operator"),{})
    if alternatives.get("attributes")!={"Type":"Or"} or node("Item",{"Type":"Skeleton","SubType":"Skeleton"}) not in lock_children:return None
    expected=[node("Item",{"Type":"Weapon","SubType":k})
            for k in ("Staff","WandererStaff")]
    if sorted(map(lambda v:json.dumps(v,sort_keys=True),alternatives.get("children",[])))!=sorted(map(lambda v:json.dumps(v,sort_keys=True),expected)):return None
    if opening:
        if not (a.get("NoInterpolationFrames")=="1" and a.get("CameraCOMAlignStage")=="StartStance"
            and groups.get("Conditions")==node("Conditions",{},[node("Player",{"Number":"2"})])
            and groups.get("Events")==node("Events",{},[node("RoundStageStart",{"Name":"StartStance"})])
            and ("SetDirection" not in groups or groups.get("SetDirection")==node("SetDirection",{},[
                node("From",{"Player":"Me","Object":"Nodes","Part":"NPivot"}),
                node("To",{"Player":"Enemy","Object":"Nodes","Part":"NPivot"})]))):return None
    elif not (groups.get("Events")==node("Events",{},[node("AnimationEnd")])
        and groups.get("Conditions")==node("Conditions",{},[node("Operator",{"Type":"Or"},
            [node("CurrentAnimation",{"Name":k}) for k in ("StanceLeft","StanceRight","Win","$Move")])])):return None
    return {"heel":heel,"shift_x":shift}
staff_right=[v for row in staff_rows if (v:=staff_verified(row,True)) is not None]
staff_idle=[v for row in staff_rows if (v:=staff_verified(row,False)) is not None]
staff_open=staff_report["clips"].get("staff_stance",{})
staff_follow=staff_report["clips"].get("staff_stance_idle",{})
staff_ready=(len(staff_right)==len(staff_idle)==1
    and staff_open.get("status")==staff_follow.get("status")=="verified_runtime_buffer"
    and staff_open.get("frames",0)>4 and staff_follow.get("frames",0)>2)
cinematic["staff_intro_right"]={"name":"StaffStartStance-Right","clip":"staff_stance",
    "first":5,"end":staff_open["frames"],"mid":2,"native_intro":True,"native_no_interp":True,
    "ends_stage":True} if staff_ready else None
cinematic["staff_start_idle"]={"name":"StaffStartStanceIdle","clip":"staff_stance_idle",
    "first":3,"end":staff_follow["frames"],"mid":2,"native_intro":True,"native_no_interp":False,
    "ends_stage":True} if staff_ready else None
cinematic["staff_open_heel"]=staff_right[0]["heel"] if staff_ready else None
cinematic["staff_idle_heel"]=staff_idle[0]["heel"] if staff_ready else None
cinematic["staff_open_shift_x"]=staff_right[0]["shift_x"] if staff_ready else None
staff_report.update({"runtime_transition_enabled":staff_ready,"opening_align":staff_right,
                    "idle_align":staff_idle,"scope":"physical entrance and idle handoff only; source actions retained for audit"})
binding["shared_staff_import"]=staff_report
save("analysis/shared_staff_entry_source.json",staff_report)
print("RF_SHARED_STAFF_ENTRY_SOURCE",json.dumps(staff_report),flush=True)
knives_rows=[]
for m in moves.iter("Move"):
    if not set(m.get("Template","").split("|")).intersection({"StanceRight","StartIdleStance"}):continue
    if not any(e.get("Type")=="Weapon" and e.get("Not")!="1" and
            "Knives" in e.get("SubType","").split("|") for e in m.findall("./Locks//Item")):continue
    key=Path(m.get("FileName","")).stem.casefold()
    if not key:continue
    knives_rows.append({"attributes":dict(m.attrib),"clip":key,
        "selectors":[entry_action_tree(e) for e in m if e.tag in
            {"Locks","Conditions","Events","Align","Actions","SetDirection"}]})
knives_rows=list({json.dumps(row,sort_keys=True):row for row in knives_rows}.values())
knives_report={"subtype":"Knives","source_declarations":knives_rows,"clips":{},
    "runtime_transition_enabled":False}
for key in sorted({row["clip"] for row in knives_rows}):
    info=raw.get(key)
    if info is None or key not in depth or not (R/info["source"]).is_file():
        knives_report["clips"][key]={"status":"original_buffer_required"}
        continue
    frames,roots=parse(key)
    counts=sorted(set(map(len,frames)))
    record={"frames":len(frames),"node_counts":counts,"sha256":info["sha256"],
        "source":info["source"],"depth_frames":depth[key]["frames"]}
    old=clips["clips"].get(key)
    if old is not None and (len(old["frames"])!=len(frames) or
            not all(same_points(f["points"],p) for f,p in zip(old["frames"],frames))):
        knives_report["clips"][key]={**record,"status":"existing_point_conflict"}
        continue
    if key in phys["tracks"] and phys["tracks"][key]!=roots:
        knives_report["clips"][key]={**record,"status":"existing_root_conflict"}
        continue
    if not frames or counts!=[67]:
        knives_report["clips"][key]={**record,"status":"unsupported_rig"}
        continue
    if old is None:
        clips["clips"][key]={"fps":30.0,"frames":[{"page":0,"rect":[0.]*4,
            "offset":[0.]*2,"size":[0.]*2,"points":p} for p in frames],
            "source":key+".bytes","armed":True}
    phys["tracks"][key]=roots
    knives_report["clips"][key]={**record,"status":"verified_runtime_buffer"}
# Use the actual original declaration, including its opening shift and heel.
def knives_verified(row, opening):
    a=row["attributes"]
    name="KnivesStartStance-Right" if opening else "KnivesStartStanceIdle"
    key="knives_stance" if opening else "knives_stance_idle"
    phase="StanceRight" if opening else "StartIdleStance"
    if a.get("Name")!=name or row["clip"]!=key or phase not in a.get("Template","").split("|"):return None
    expected={"FirstFrame":"4" if opening else "2","MidFrames":"2",
        "Priority":"12" if opening else "11","EndsStage":"1","MirrorNode":"NHeel_1"}
    if any(a.get(k)!=v for k,v in expected.items()) or a.get("EndFrame","0")!=("0" if opening else "53"):return None
    groups={e["tag"]:e for e in row["selectors"]}
    def node(tag,attributes=None,children=None):
        return {"tag":tag,"attributes":attributes or {},"children":children or []}
    align=groups.get("Align",{})
    children=align.get("children",[])
    expected_align={"Axis":"X|Z"} if opening else {"Axis":"X|Z","ShiftModelNode":"NPivot"}
    if align.get("attributes")!=expected_align or len(children)!=2:return None
    heel=children[0].get("attributes",{}).get("Part")
    if heel not in ("NHeel_1","NHeel_2") or children[0]!=node("Pivot",{"Object":"Nodes","Part":heel}):return None
    target=children[1].get("attributes",{})
    if children[1]!=node("Position",target) or set(target)-{"Player","Object","ShiftX"} or target.get("Player")!="Me" or target.get("Object")!="Pivot":return None
    try:shift=float(target.get("ShiftX","0"))
    except ValueError:return None
    if not math.isfinite(shift) or (not opening and shift!=0):return None
    locks=groups.get("Locks",{})
    lock_children=locks.get("children",[])
    if locks.get("attributes")!={} or len(lock_children)!=2:return None
    alternatives=next((x for x in lock_children if x.get("tag")=="Operator"),{})
    if alternatives.get("attributes")!={"Type":"Or"} or node("Item",{"Type":"Skeleton","SubType":"Skeleton"}) not in lock_children:return None
    expected=[node("Item",{"Type":"Weapon","SubType":k})
            for k in ("Knives","Keris")]
    if sorted(map(lambda v:json.dumps(v,sort_keys=True),alternatives.get("children",[])))!=sorted(map(lambda v:json.dumps(v,sort_keys=True),expected)):return None
    if opening:
        if not (a.get("NoInterpolationFrames")=="1" and a.get("CameraCOMAlignStage")=="StartStance"
            and groups.get("Conditions")==node("Conditions",{},[node("Player",{"Number":"2"})])
            and groups.get("Events")==node("Events",{},[node("RoundStageStart",{"Name":"StartStance"})])
            and ("SetDirection" not in groups or groups.get("SetDirection")==node("SetDirection",{},[
                node("From",{"Player":"Me","Object":"Nodes","Part":"NPivot"}),
                node("To",{"Player":"Enemy","Object":"Nodes","Part":"NPivot"})]))):return None
    elif not (groups.get("Events")==node("Events",{},[node("AnimationEnd")])
        and groups.get("Conditions")==node("Conditions",{},[node("Operator",{"Type":"Or"},
            [node("CurrentAnimation",{"Name":k}) for k in ("StanceLeft","StanceRight","Win","$Move")])])):return None
    return {"heel":heel,"shift_x":shift}
knives_right=[v for row in knives_rows if (v:=knives_verified(row,True)) is not None]
knives_idle=[v for row in knives_rows if (v:=knives_verified(row,False)) is not None]
knives_open=knives_report["clips"].get("knives_stance",{})
knives_follow=knives_report["clips"].get("knives_stance_idle",{})
knives_ready=(len(knives_right)==len(knives_idle)==1
    and knives_open.get("status")==knives_follow.get("status")=="verified_runtime_buffer"
    and knives_open.get("frames",0)>4 and knives_follow.get("frames",0)>=54)
cinematic["knives_intro_right"]={"name":"KnivesStartStance-Right","clip":"knives_stance",
    "first":5,"end":knives_open["frames"],"mid":2,"native_intro":True,"native_no_interp":True,
    "ends_stage":True} if knives_ready else None
cinematic["knives_start_idle"]={"name":"KnivesStartStanceIdle","clip":"knives_stance_idle",
    "first":3,"end":54,"mid":2,"native_intro":True,"native_no_interp":False,
    "ends_stage":True} if knives_ready else None
cinematic["knives_open_heel"]=knives_right[0]["heel"] if knives_ready else None
cinematic["knives_idle_heel"]=knives_idle[0]["heel"] if knives_ready else None
cinematic["knives_open_shift_x"]=knives_right[0]["shift_x"] if knives_ready else None
knives_report.update({"runtime_transition_enabled":knives_ready,"opening_align":knives_right,
                    "idle_align":knives_idle,"scope":"physical entrance and idle handoff only; source actions retained for audit"})
binding["shared_knives_import"]=knives_report
save("analysis/shared_knives_entry_source.json",knives_report)
print("RF_SHARED_KNIVES_ENTRY_SOURCE",json.dumps(knives_report),flush=True)
one_handed_sword_rows=[]
for m in moves.iter("Move"):
    if not set(m.get("Template","").split("|")).intersection({"StanceRight","StartIdleStance"}):continue
    if not any(e.get("Type")=="Weapon" and e.get("Not")!="1" and
            "OneHandedSword" in e.get("SubType","").split("|") for e in m.findall("./Locks//Item")):continue
    key=Path(m.get("FileName","")).stem.casefold()
    if not key:continue
    one_handed_sword_rows.append({"attributes":dict(m.attrib),"clip":key,
        "selectors":[entry_action_tree(e) for e in m if e.tag in
            {"Locks","Conditions","Events","Align","Actions","SetDirection"}]})
one_handed_sword_rows=list({json.dumps(row,sort_keys=True):row for row in one_handed_sword_rows}.values())
one_handed_sword_report={"subtype":"OneHandedSword","source_declarations":one_handed_sword_rows,"clips":{},
    "runtime_transition_enabled":False}
for key in sorted({row["clip"] for row in one_handed_sword_rows}):
    info=raw.get(key)
    if info is None or key not in depth or not (R/info["source"]).is_file():
        one_handed_sword_report["clips"][key]={"status":"original_buffer_required"}
        continue
    frames,roots=parse(key)
    counts=sorted(set(map(len,frames)))
    record={"frames":len(frames),"node_counts":counts,"sha256":info["sha256"],
        "source":info["source"],"depth_frames":depth[key]["frames"]}
    old=clips["clips"].get(key)
    if old is not None and (len(old["frames"])!=len(frames) or
            not all(same_points(f["points"],p) for f,p in zip(old["frames"],frames))):
        one_handed_sword_report["clips"][key]={**record,"status":"existing_point_conflict"}
        continue
    if key in phys["tracks"] and phys["tracks"][key]!=roots:
        one_handed_sword_report["clips"][key]={**record,"status":"existing_root_conflict"}
        continue
    if not frames or counts!=[67]:
        one_handed_sword_report["clips"][key]={**record,"status":"unsupported_rig"}
        continue
    if old is None:
        clips["clips"][key]={"fps":30.0,"frames":[{"page":0,"rect":[0.]*4,
            "offset":[0.]*2,"size":[0.]*2,"points":p} for p in frames],
            "source":key+".bytes","armed":True}
    phys["tracks"][key]=roots
    one_handed_sword_report["clips"][key]={**record,"status":"verified_runtime_buffer"}
# Use the actual original declaration, including its opening shift and heel.
def one_handed_sword_verified(row, opening):
    a=row["attributes"]
    name="OneHandedSwordStartStance-Right" if opening else "OnehandedSwordStartStanceIdle"
    key="one_handed_sword_stance" if opening else "one_handed_sword_stance_idle"
    phase="StanceRight" if opening else "StartIdleStance"
    if a.get("Name")!=name or row["clip"]!=key or phase not in a.get("Template","").split("|"):return None
    expected={"FirstFrame":"2","MidFrames":"2",
        "Priority":"12" if opening else "11","EndsStage":"1","MirrorNode":"NHeel_1"}
    if any(a.get(k)!=v for k,v in expected.items()) or a.get("EndFrame","0")!=("0" if opening else "41"):return None
    groups={e["tag"]:e for e in row["selectors"]}
    def node(tag,attributes=None,children=None):
        return {"tag":tag,"attributes":attributes or {},"children":children or []}
    align=groups.get("Align",{})
    children=align.get("children",[])
    if align.get("attributes")!={"Axis":"X|Z"} or len(children)!=2:return None
    heel=children[0].get("attributes",{}).get("Part")
    if heel not in ("NHeel_1","NHeel_2") or children[0]!=node("Pivot",{"Object":"Nodes","Part":heel}):return None
    target=children[1].get("attributes",{})
    if children[1]!=node("Position",target) or set(target)-{"Player","Object","ShiftX"} or target.get("Player")!="Me" or target.get("Object")!="Pivot":return None
    try:shift=float(target.get("ShiftX","0"))
    except ValueError:return None
    if not math.isfinite(shift) or (not opening and shift!=0):return None
    locks=groups.get("Locks",{})
    lock_children=locks.get("children",[])
    if locks.get("attributes")!={} or len(lock_children)!=2:return None
    alternatives=next((x for x in lock_children if x.get("tag")=="Operator"),{})
    if alternatives.get("attributes")!={"Type":"Or"} or node("Item",{"Type":"Skeleton","SubType":"Skeleton"}) not in lock_children:return None
    expected=[node("Item",{"Type":"Weapon","SubType":k})
            for k in (("OneHandedSword",) if opening else ("OneHandedSword","OneHandedSawblade"))]
    if sorted(map(lambda v:json.dumps(v,sort_keys=True),alternatives.get("children",[])))!=sorted(map(lambda v:json.dumps(v,sort_keys=True),expected)):return None
    if opening:
        if not (a.get("NoInterpolationFrames")=="1" and a.get("CameraCOMAlignStage")=="StartStance"
            and groups.get("Conditions")==node("Conditions",{},[node("Player",{"Number":"2"})])
            and groups.get("Events")==node("Events",{},[node("RoundStageStart",{"Name":"StartStance"})])
            and ("SetDirection" not in groups or groups.get("SetDirection")==node("SetDirection",{},[
                node("From",{"Player":"Me","Object":"Nodes","Part":"NPivot"}),
                node("To",{"Player":"Enemy","Object":"Nodes","Part":"NPivot"})]))):return None
    elif not (groups.get("Events")==node("Events",{},[node("AnimationEnd")])
        and groups.get("Conditions")==node("Conditions",{},[node("Operator",{"Type":"Or"},
            [node("CurrentAnimation",{"Name":k}) for k in ("StanceLeft","StanceRight","Win","$Move")])])):return None
    return {"heel":heel,"shift_x":shift}
one_handed_sword_right=[v for row in one_handed_sword_rows if (v:=one_handed_sword_verified(row,True)) is not None]
one_handed_sword_idle=[v for row in one_handed_sword_rows if (v:=one_handed_sword_verified(row,False)) is not None]
one_handed_sword_open=one_handed_sword_report["clips"].get("one_handed_sword_stance",{})
one_handed_sword_follow=one_handed_sword_report["clips"].get("one_handed_sword_stance_idle",{})
one_handed_sword_ready=(len(one_handed_sword_right)==len(one_handed_sword_idle)==1
    and one_handed_sword_open.get("status")==one_handed_sword_follow.get("status")=="verified_runtime_buffer"
    and one_handed_sword_open.get("frames",0)>2 and one_handed_sword_follow.get("frames",0)>=42)
cinematic["one_handed_sword_intro_right"]={"name":"OneHandedSwordStartStance-Right","clip":"one_handed_sword_stance",
    "first":3,"end":one_handed_sword_open["frames"],"mid":2,"native_intro":True,"native_no_interp":True,
    "ends_stage":True} if one_handed_sword_ready else None
cinematic["one_handed_sword_start_idle"]={"name":"OnehandedSwordStartStanceIdle","clip":"one_handed_sword_stance_idle",
    "first":3,"end":42,"mid":2,"native_intro":True,"native_no_interp":False,
    "ends_stage":True} if one_handed_sword_ready else None
cinematic["one_handed_sword_open_heel"]=one_handed_sword_right[0]["heel"] if one_handed_sword_ready else None
cinematic["one_handed_sword_idle_heel"]=one_handed_sword_idle[0]["heel"] if one_handed_sword_ready else None
cinematic["one_handed_sword_open_shift_x"]=one_handed_sword_right[0]["shift_x"] if one_handed_sword_ready else None
one_handed_sword_report.update({"runtime_transition_enabled":one_handed_sword_ready,"opening_align":one_handed_sword_right,
                    "idle_align":one_handed_sword_idle,"scope":"physical entrance and idle handoff only; source actions retained for audit"})
binding["shared_one_handed_sword_import"]=one_handed_sword_report
save("analysis/shared_one_handed_sword_entry_source.json",one_handed_sword_report)
print("RF_SHARED_ONE_HANDED_SWORD_ENTRY_SOURCE",json.dumps(one_handed_sword_report),flush=True)
scythe_rows=[]
for m in moves.iter("Move"):
    if not set(m.get("Template","").split("|")).intersection({"StanceRight","StartIdleStance"}):continue
    if not any(e.get("Type")=="Weapon" and e.get("Not")!="1" and
            "Scythe" in e.get("SubType","").split("|") for e in m.findall("./Locks//Item")):continue
    key=Path(m.get("FileName","")).stem.casefold()
    if not key:continue
    scythe_rows.append({"attributes":dict(m.attrib),"clip":key,
        "selectors":[entry_action_tree(e) for e in m if e.tag in
            {"Locks","Conditions","Events","Align","Actions","SetDirection"}]})
scythe_rows=list({json.dumps(row,sort_keys=True):row for row in scythe_rows}.values())
scythe_report={"subtype":"Scythe","source_declarations":scythe_rows,"clips":{},
    "runtime_transition_enabled":False}
for key in sorted({row["clip"] for row in scythe_rows}):
    info=raw.get(key)
    if info is None or key not in depth or not (R/info["source"]).is_file():
        scythe_report["clips"][key]={"status":"original_buffer_required"}
        continue
    frames,roots=parse(key)
    counts=sorted(set(map(len,frames)))
    record={"frames":len(frames),"node_counts":counts,"sha256":info["sha256"],
        "source":info["source"],"depth_frames":depth[key]["frames"]}
    old=clips["clips"].get(key)
    if old is not None and (len(old["frames"])!=len(frames) or
            not all(same_points(f["points"],p) for f,p in zip(old["frames"],frames))):
        scythe_report["clips"][key]={**record,"status":"existing_point_conflict"}
        continue
    if key in phys["tracks"] and phys["tracks"][key]!=roots:
        scythe_report["clips"][key]={**record,"status":"existing_root_conflict"}
        continue
    if not frames or counts!=[67]:
        scythe_report["clips"][key]={**record,"status":"unsupported_rig"}
        continue
    if old is None:
        clips["clips"][key]={"fps":30.0,"frames":[{"page":0,"rect":[0.]*4,
            "offset":[0.]*2,"size":[0.]*2,"points":p} for p in frames],
            "source":key+".bytes","armed":True}
    phys["tracks"][key]=roots
    scythe_report["clips"][key]={**record,"status":"verified_runtime_buffer"}
# Use the actual original declaration, including its opening shift and heel.
def scythe_verified(row, opening):
    a=row["attributes"]
    name="ScytheStartStance-Right" if opening else "ScytheStartStanceIdle"
    key="scythe_stance" if opening else "scythe_stance_idle"
    phase="StanceRight" if opening else "StartIdleStance"
    if a.get("Name")!=name or row["clip"]!=key or phase not in a.get("Template","").split("|"):return None
    expected={"FirstFrame":"4" if opening else "2","MidFrames":"2",
        "Priority":"12" if opening else "11","EndsStage":"1","MirrorNode":"NHeel_1"}
    if any(a.get(k)!=v for k,v in expected.items()) or a.get("EndFrame","0")!=("0"):return None
    groups={e["tag"]:e for e in row["selectors"]}
    def node(tag,attributes=None,children=None):
        return {"tag":tag,"attributes":attributes or {},"children":children or []}
    align=groups.get("Align",{})
    children=align.get("children",[])
    if align.get("attributes")!={"Axis":"X|Z"} or len(children)!=2:return None
    heel=children[0].get("attributes",{}).get("Part")
    if heel not in ("NHeel_1","NHeel_2") or children[0]!=node("Pivot",{"Object":"Nodes","Part":heel}):return None
    target=children[1].get("attributes",{})
    if children[1]!=node("Position",target) or set(target)-{"Player","Object","ShiftX"} or target.get("Player")!="Me" or target.get("Object")!="Pivot":return None
    try:shift=float(target.get("ShiftX","0"))
    except ValueError:return None
    if not math.isfinite(shift) or (not opening and shift!=0):return None
    locks=groups.get("Locks",{})
    lock_children=locks.get("children",[])
    if locks.get("attributes")!={} or len(lock_children)!=2:return None
    if node("Item",{"Type":"Weapon","SubType":"Scythe"}) not in lock_children or node("Item",{"Type":"Skeleton","SubType":"Skeleton"}) not in lock_children:return None
    if opening:
        if not (a.get("NoInterpolationFrames")=="1" and a.get("CameraCOMAlignStage")=="StartStance"
            and groups.get("Conditions")==node("Conditions",{},[node("Player",{"Number":"2"})])
            and groups.get("Events")==node("Events",{},[node("RoundStageStart",{"Name":"StartStance"})])
            and ("SetDirection" not in groups or groups.get("SetDirection")==node("SetDirection",{},[
                node("From",{"Player":"Me","Object":"Nodes","Part":"NPivot"}),
                node("To",{"Player":"Enemy","Object":"Nodes","Part":"NPivot"})]))):return None
    elif not (groups.get("Events")==node("Events",{},[node("AnimationEnd")])
        and groups.get("Conditions")==node("Conditions",{},[node("Operator",{"Type":"Or"},
            [node("CurrentAnimation",{"Name":k}) for k in ("StanceLeft","StanceRight","Win","$Move")])])):return None
    return {"heel":heel,"shift_x":shift}
scythe_right=[v for row in scythe_rows if (v:=scythe_verified(row,True)) is not None]
scythe_idle=[v for row in scythe_rows if (v:=scythe_verified(row,False)) is not None]
scythe_open=scythe_report["clips"].get("scythe_stance",{})
scythe_follow=scythe_report["clips"].get("scythe_stance_idle",{})
scythe_ready=(len(scythe_right)==len(scythe_idle)==1
    and scythe_open.get("status")==scythe_follow.get("status")=="verified_runtime_buffer"
    and scythe_open.get("frames",0)>4 and scythe_follow.get("frames",0)>2)
cinematic["scythe_intro_right"]={"name":"ScytheStartStance-Right","clip":"scythe_stance",
    "first":5,"end":scythe_open["frames"],"mid":2,"native_intro":True,"native_no_interp":True,
    "ends_stage":True} if scythe_ready else None
cinematic["scythe_start_idle"]={"name":"ScytheStartStanceIdle","clip":"scythe_stance_idle",
    "first":3,"end":scythe_follow["frames"],"mid":2,"native_intro":True,"native_no_interp":False,
    "ends_stage":True} if scythe_ready else None
cinematic["scythe_open_heel"]=scythe_right[0]["heel"] if scythe_ready else None
cinematic["scythe_idle_heel"]=scythe_idle[0]["heel"] if scythe_ready else None
cinematic["scythe_open_shift_x"]=scythe_right[0]["shift_x"] if scythe_ready else None
scythe_report.update({"runtime_transition_enabled":scythe_ready,"opening_align":scythe_right,
                    "idle_align":scythe_idle,"scope":"physical entrance and idle handoff only; source actions retained for audit"})
binding["shared_scythe_import"]=scythe_report
save("analysis/shared_scythe_entry_source.json",scythe_report)
print("RF_SHARED_SCYTHE_ENTRY_SOURCE",json.dumps(scythe_report),flush=True)
composite_staff_rows=[]
for m in moves.iter("Move"):
    if not set(m.get("Template","").split("|")).intersection({"StanceRight","StartIdleStance"}):continue
    if not any(e.get("Type")=="Weapon" and e.get("Not")!="1" and
            "CompositeStaff" in e.get("SubType","").split("|") for e in m.findall("./Locks//Item")):continue
    key=Path(m.get("FileName","")).stem.casefold()
    if not key:continue
    composite_staff_rows.append({"attributes":dict(m.attrib),"clip":key,
        "selectors":[entry_action_tree(e) for e in m if e.tag in
            {"Locks","Conditions","Events","Align","Actions","SetDirection"}]})
composite_staff_rows=list({json.dumps(row,sort_keys=True):row for row in composite_staff_rows}.values())
composite_staff_report={"subtype":"CompositeStaff","source_declarations":composite_staff_rows,"clips":{},
    "runtime_transition_enabled":False}
for key in sorted({row["clip"] for row in composite_staff_rows}):
    info=raw.get(key)
    if info is None or key not in depth or not (R/info["source"]).is_file():
        composite_staff_report["clips"][key]={"status":"original_buffer_required"}
        continue
    frames,roots=parse(key)
    counts=sorted(set(map(len,frames)))
    record={"frames":len(frames),"node_counts":counts,"sha256":info["sha256"],
        "source":info["source"],"depth_frames":depth[key]["frames"]}
    old=clips["clips"].get(key)
    if old is not None and (len(old["frames"])!=len(frames) or
            not all(same_points(f["points"],p) for f,p in zip(old["frames"],frames))):
        composite_staff_report["clips"][key]={**record,"status":"existing_point_conflict"}
        continue
    if key in phys["tracks"] and phys["tracks"][key]!=roots:
        composite_staff_report["clips"][key]={**record,"status":"existing_root_conflict"}
        continue
    if not frames or counts!=[75]:
        composite_staff_report["clips"][key]={**record,"status":"unsupported_rig"}
        continue
    if old is None:
        clips["clips"][key]={"fps":30.0,"frames":[{"page":0,"rect":[0.]*4,
            "offset":[0.]*2,"size":[0.]*2,"points":p} for p in frames],
            "source":key+".bytes","armed":True}
    phys["tracks"][key]=roots
    composite_staff_report["clips"][key]={**record,"status":"verified_runtime_buffer"}
# Use the actual original declaration, including its opening shift and heel.
def composite_staff_verified(row, opening):
    a=row["attributes"]
    name="CompositeStaffStartStance-Right" if opening else "CompositeStaffStartStanceIdle"
    key="composite_staff_stance" if opening else "composite_staff_stance_idle"
    phase="StanceRight" if opening else "StartIdleStance"
    if a.get("Name")!=name or row["clip"]!=key or phase not in a.get("Template","").split("|"):return None
    expected={"FirstFrame":"2" if opening else "1","MidFrames":"2",
        "Priority":"12" if opening else "11","EndsStage":"1","MirrorNode":"NHeel_1"}
    if any(a.get(k)!=v for k,v in expected.items()) or a.get("EndFrame","0")!=("0"):return None
    groups={e["tag"]:e for e in row["selectors"]}
    def node(tag,attributes=None,children=None):
        return {"tag":tag,"attributes":attributes or {},"children":children or []}
    align=groups.get("Align",{})
    children=align.get("children",[])
    if align.get("attributes")!={"Axis":"X|Z"} or len(children)!=2:return None
    heel=children[0].get("attributes",{}).get("Part")
    if heel not in ("NHeel_1","NHeel_2") or children[0]!=node("Pivot",{"Object":"Nodes","Part":heel}):return None
    target=children[1].get("attributes",{})
    if children[1]!=node("Position",target) or set(target)-{"Player","Object","ShiftX"} or target.get("Player")!="Me" or target.get("Object")!="Pivot":return None
    try:shift=float(target.get("ShiftX","0"))
    except ValueError:return None
    if not math.isfinite(shift) or (not opening and shift!=0):return None
    locks=groups.get("Locks",{})
    lock_children=locks.get("children",[])
    if locks.get("attributes")!={} or len(lock_children)!=2:return None
    if node("Item",{"Type":"Weapon","SubType":"CompositeStaff"}) not in lock_children or node("Item",{"Type":"Skeleton","SubType":"Skeleton"}) not in lock_children:return None
    if opening:
        if not (a.get("NoInterpolationFrames")=="1" and a.get("CameraCOMAlignStage")=="StartStance"
            and groups.get("Conditions")==node("Conditions",{},[node("Player",{"Number":"2"})])
            and groups.get("Events")==node("Events",{},[node("RoundStageStart",{"Name":"StartStance"})])
            and ("SetDirection" not in groups or groups.get("SetDirection")==node("SetDirection",{},[
                node("From",{"Player":"Me","Object":"Nodes","Part":"NPivot"}),
                node("To",{"Player":"Enemy","Object":"Nodes","Part":"NPivot"})]))):return None
    elif not (groups.get("Events")==node("Events",{},[node("AnimationEnd")])
        and groups.get("Conditions")==node("Conditions",{},[node("Operator",{"Type":"Or"},
            [node("CurrentAnimation",{"Name":k}) for k in ("StanceLeft","StanceRight","Win","$Move")])])):return None
    return {"heel":heel,"shift_x":shift}
composite_staff_right=[v for row in composite_staff_rows if (v:=composite_staff_verified(row,True)) is not None]
composite_staff_idle=[v for row in composite_staff_rows if (v:=composite_staff_verified(row,False)) is not None]
composite_staff_open=composite_staff_report["clips"].get("composite_staff_stance",{})
composite_staff_follow=composite_staff_report["clips"].get("composite_staff_stance_idle",{})
composite_staff_ready=(len(composite_staff_right)==len(composite_staff_idle)==1
    and composite_staff_open.get("status")==composite_staff_follow.get("status")=="verified_runtime_buffer"
    and composite_staff_open.get("frames",0)>2 and composite_staff_follow.get("frames",0)>1)
cinematic["composite_staff_intro_right"]={"name":"CompositeStaffStartStance-Right","clip":"composite_staff_stance",
    "first":3,"end":composite_staff_open["frames"],"mid":2,"native_intro":True,"native_no_interp":True,
    "ends_stage":True} if composite_staff_ready else None
cinematic["composite_staff_start_idle"]={"name":"CompositeStaffStartStanceIdle","clip":"composite_staff_stance_idle",
    "first":2,"end":composite_staff_follow["frames"],"mid":2,"native_intro":True,"native_no_interp":False,
    "ends_stage":True} if composite_staff_ready else None
cinematic["composite_staff_open_heel"]=composite_staff_right[0]["heel"] if composite_staff_ready else None
cinematic["composite_staff_idle_heel"]=composite_staff_idle[0]["heel"] if composite_staff_ready else None
cinematic["composite_staff_open_shift_x"]=composite_staff_right[0]["shift_x"] if composite_staff_ready else None
composite_staff_report.update({"runtime_transition_enabled":composite_staff_ready,"opening_align":composite_staff_right,
                    "idle_align":composite_staff_idle,"authored_nodes":75,"live_body_nodes":67,"extended_history_seeded":composite_staff_ready,"full_extended_handoff":False,"scope":"75 authored nodes retained; both 8-node weapon samples seeded in MotionState; live extended solver and model mapping pending"})
# Resolve Cypher's actual source model via the selected item, not the family name.
composite_staff_models=[]
composite_staff_refs=set()
for config_dir in (R/"source_data/config",R/"source_data/base_config"):
    for list_path in sorted(config_dir.glob("list*.xml")):
        try:catalog=ET.parse(list_path).getroot()
        except ET.ParseError:continue
        for item in catalog.findall("./Items/Item"):
            if item.get("Name")=="WEAPON_CYPHER" and item.get("Type")=="Weapon" and item.get("Model"):
                composite_staff_refs.add(Path(item.get("Model")).stem.casefold())
for model_path in sorted((R/"source_data/equipment").glob("*.xml")):
    if model_path.stem.casefold() not in composite_staff_refs:continue
    nodes=ET.parse(model_path).getroot().find("Nodes")
    if nodes is None:continue
    composite_staff_models.append({"source":model_path.relative_to(R).as_posix(),
        "sha256":hashlib.sha256(model_path.read_bytes()).hexdigest(),"nodes":[entry_action_tree(n) for n in nodes]})
composite_staff_report["model_binding"]={"models":composite_staff_models,
    "macro_channel_diagnostic":audit_entry_macro_channels(composite_staff_models,
        ("composite_staff_stance","composite_staff_stance_idle"),8),"native_order_verified":False}
composite_staff_report["model_binding"]["layered_channel_diagnostic"]=audit_layered_entry_channels(
    composite_staff_models,("composite_staff_stance","composite_staff_stance_idle"),8)
binding["shared_composite_staff_import"]=composite_staff_report
save("analysis/shared_composite_staff_entry_source.json",composite_staff_report)
print("RF_SHARED_COMPOSITE_STAFF_ENTRY_SOURCE",json.dumps(composite_staff_report),flush=True)
fans_rows=[]
for m in moves.iter("Move"):
    if not set(m.get("Template","").split("|")).intersection({"StanceRight","StartIdleStance"}):continue
    if not any(e.get("Type")=="Weapon" and e.get("Not")!="1" and
            "Fans" in e.get("SubType","").split("|") for e in m.findall("./Locks//Item")):continue
    key=Path(m.get("FileName","")).stem.casefold()
    if not key:continue
    fans_rows.append({"attributes":dict(m.attrib),"clip":key,
        "selectors":[entry_action_tree(e) for e in m if e.tag in
            {"Locks","Conditions","Events","Align","Actions","SetDirection"}]})
fans_rows=list({json.dumps(row,sort_keys=True):row for row in fans_rows}.values())
fans_report={"subtype":"Fans","source_declarations":fans_rows,"clips":{},
    "runtime_transition_enabled":False}
for key in sorted({row["clip"] for row in fans_rows}):
    info=raw.get(key)
    if info is None or key not in depth or not (R/info["source"]).is_file():
        fans_report["clips"][key]={"status":"original_buffer_required"}
        continue
    frames,roots=parse(key)
    counts=sorted(set(map(len,frames)))
    record={"frames":len(frames),"node_counts":counts,"sha256":info["sha256"],
        "source":info["source"],"depth_frames":depth[key]["frames"]}
    old=clips["clips"].get(key)
    if old is not None and (len(old["frames"])!=len(frames) or
            not all(same_points(f["points"],p) for f,p in zip(old["frames"],frames))):
        fans_report["clips"][key]={**record,"status":"existing_point_conflict"}
        continue
    if key in phys["tracks"] and phys["tracks"][key]!=roots:
        fans_report["clips"][key]={**record,"status":"existing_root_conflict"}
        continue
    if not frames or counts!=[67]:
        fans_report["clips"][key]={**record,"status":"unsupported_rig"}
        continue
    if old is None:
        clips["clips"][key]={"fps":30.0,"frames":[{"page":0,"rect":[0.]*4,
            "offset":[0.]*2,"size":[0.]*2,"points":p} for p in frames],
            "source":key+".bytes","armed":True}
    phys["tracks"][key]=roots
    fans_report["clips"][key]={**record,"status":"verified_runtime_buffer"}
# Use the actual original declaration, including its opening shift and heel.
def fans_verified(row, opening):
    a=row["attributes"]
    name="FansStartStance-Right" if opening else "FansStartStanceIdle"
    key="fans_stance" if opening else "fans_stance_idle"
    phase="StanceRight" if opening else "StartIdleStance"
    if a.get("Name")!=name or row["clip"]!=key or phase not in a.get("Template","").split("|"):return None
    expected={"FirstFrame":"4" if opening else "3","MidFrames":"2",
        "Priority":"12" if opening else "11","EndsStage":"1","MirrorNode":"NHeel_1"}
    if any(a.get(k)!=v for k,v in expected.items()) or a.get("EndFrame","0")!=("0"):return None
    groups={e["tag"]:e for e in row["selectors"]}
    def node(tag,attributes=None,children=None):
        return {"tag":tag,"attributes":attributes or {},"children":children or []}
    align=groups.get("Align",{})
    children=align.get("children",[])
    if align.get("attributes")!={"Axis":"X|Z"} or len(children)!=2:return None
    heel=children[0].get("attributes",{}).get("Part")
    if heel not in ("NHeel_1","NHeel_2") or children[0]!=node("Pivot",{"Object":"Nodes","Part":heel}):return None
    target=children[1].get("attributes",{})
    if children[1]!=node("Position",target) or set(target)-{"Player","Object","ShiftX"} or target.get("Player")!="Me" or target.get("Object")!="Pivot":return None
    try:shift=float(target.get("ShiftX","0"))
    except ValueError:return None
    if not math.isfinite(shift) or (not opening and shift!=0):return None
    locks=groups.get("Locks",{})
    lock_children=locks.get("children",[])
    if locks.get("attributes")!={} or len(lock_children)!=2:return None
    if node("Item",{"Type":"Weapon","SubType":"Fans"}) not in lock_children or node("Item",{"Type":"Skeleton","SubType":"Skeleton"}) not in lock_children:return None
    if opening:
        if not (a.get("NoInterpolationFrames")=="1" and a.get("CameraCOMAlignStage")=="StartStance"
            and groups.get("Conditions")==node("Conditions",{},[node("Player",{"Number":"2"})])
            and groups.get("Events")==node("Events",{},[node("RoundStageStart",{"Name":"StartStance"})])
            and ("SetDirection" not in groups or groups.get("SetDirection")==node("SetDirection",{},[
                node("From",{"Player":"Me","Object":"Nodes","Part":"NPivot"}),
                node("To",{"Player":"Enemy","Object":"Nodes","Part":"NPivot"})]))):return None
    elif not (groups.get("Events")==node("Events",{},[node("AnimationEnd")])
        and groups.get("Conditions")==node("Conditions",{},[node("Operator",{"Type":"Or"},
            [node("CurrentAnimation",{"Name":k}) for k in ("StanceLeft","StanceRight","Win","$Move")])])):return None
    return {"heel":heel,"shift_x":shift}
fans_right=[v for row in fans_rows if (v:=fans_verified(row,True)) is not None]
fans_idle=[v for row in fans_rows if (v:=fans_verified(row,False)) is not None]
fans_open=fans_report["clips"].get("fans_stance",{})
fans_follow=fans_report["clips"].get("fans_stance_idle",{})
fans_ready=(len(fans_right)==len(fans_idle)==1
    and fans_open.get("status")==fans_follow.get("status")=="verified_runtime_buffer"
    and fans_open.get("frames",0)>4 and fans_follow.get("frames",0)>3)
cinematic["fans_intro_right"]={"name":"FansStartStance-Right","clip":"fans_stance",
    "first":5,"end":fans_open["frames"],"mid":2,"native_intro":True,"native_no_interp":True,
    "ends_stage":True} if fans_ready else None
cinematic["fans_start_idle"]={"name":"FansStartStanceIdle","clip":"fans_stance_idle",
    "first":4,"end":fans_follow["frames"],"mid":2,"native_intro":True,"native_no_interp":False,
    "ends_stage":True} if fans_ready else None
cinematic["fans_open_heel"]=fans_right[0]["heel"] if fans_ready else None
cinematic["fans_idle_heel"]=fans_idle[0]["heel"] if fans_ready else None
cinematic["fans_open_shift_x"]=fans_right[0]["shift_x"] if fans_ready else None
fans_report.update({"runtime_transition_enabled":fans_ready,"opening_align":fans_right,
                    "idle_align":fans_idle,"scope":"physical entrance and idle handoff only; source actions retained for audit"})
binding["shared_fans_import"]=fans_report
save("analysis/shared_fans_entry_source.json",fans_report)
print("RF_SHARED_FANS_ENTRY_SOURCE",json.dumps(fans_report),flush=True)
titan_giant_sword_rows=[]
for m in moves.iter("Move"):
    if not set(m.get("Template","").split("|")).intersection({"StanceRight","TitanStartIdleStance"}):continue
    if not any(e.get("Type")=="Weapon" and e.get("Not")!="1" and
            "TitanGiantSword" in e.get("SubType","").split("|") for e in m.findall("./Locks//Item")):continue
    key=Path(m.get("FileName","")).stem.casefold()
    if not key:continue
    titan_giant_sword_rows.append({"attributes":dict(m.attrib),"clip":key,
        "selectors":[entry_action_tree(e) for e in m if e.tag in
            {"Locks","Conditions","Events","Align","Actions","SetDirection"}]})
titan_giant_sword_rows=list({json.dumps(row,sort_keys=True):row for row in titan_giant_sword_rows}.values())
titan_giant_sword_report={"subtype":"TitanGiantSword","source_declarations":titan_giant_sword_rows,"clips":{},
    "runtime_transition_enabled":False}
for key in sorted({row["clip"] for row in titan_giant_sword_rows}):
    info=raw.get(key)
    if info is None or key not in depth or not (R/info["source"]).is_file():
        titan_giant_sword_report["clips"][key]={"status":"original_buffer_required"}
        continue
    frames,roots=parse(key)
    counts=sorted(set(map(len,frames)))
    record={"frames":len(frames),"node_counts":counts,"sha256":info["sha256"],
        "source":info["source"],"depth_frames":depth[key]["frames"]}
    old=clips["clips"].get(key)
    if old is not None and (len(old["frames"])!=len(frames) or
            not all(same_points(f["points"],p) for f,p in zip(old["frames"],frames))):
        titan_giant_sword_report["clips"][key]={**record,"status":"existing_point_conflict"}
        continue
    if key in phys["tracks"] and phys["tracks"][key]!=roots:
        titan_giant_sword_report["clips"][key]={**record,"status":"existing_root_conflict"}
        continue
    if not frames or counts!=[67]:
        titan_giant_sword_report["clips"][key]={**record,"status":"unsupported_rig"}
        continue
    if old is None:
        clips["clips"][key]={"fps":30.0,"frames":[{"page":0,"rect":[0.]*4,
            "offset":[0.]*2,"size":[0.]*2,"points":p} for p in frames],
            "source":key+".bytes","armed":True}
    phys["tracks"][key]=roots
    titan_giant_sword_report["clips"][key]={**record,"status":"verified_runtime_buffer"}
# Use the actual original declaration, including its opening shift and heel.
def titan_giant_sword_verified(row, opening):
    a=row["attributes"]
    name="TitanGiantSwordStartStance-Right" if opening else "TitanGiantSwordStartStanceIdle"
    key="titan_giant_sword_stance" if opening else "titan_giant_sword_idle"
    phase="StanceRight" if opening else "TitanStartIdleStance"
    if a.get("Name")!=name or row["clip"]!=key or phase not in a.get("Template","").split("|"):return None
    expected={"FirstFrame":"4" if opening else "2","MidFrames":"2",
        "Priority":"12" if opening else "11","EndsStage":"1","MirrorNode":"NHeel_1"}
    if any(a.get(k)!=v for k,v in expected.items()) or a.get("EndFrame","0")!=("0"):return None
    groups={e["tag"]:e for e in row["selectors"]}
    def node(tag,attributes=None,children=None):
        return {"tag":tag,"attributes":attributes or {},"children":children or []}
    align=groups.get("Align",{})
    children=align.get("children",[])
    if align.get("attributes")!={"Axis":"X|Z"} or len(children)!=2:return None
    heel=children[0].get("attributes",{}).get("Part")
    if heel not in ("NHeel_1","NHeel_2") or children[0]!=node("Pivot",{"Object":"Nodes","Part":heel}):return None
    target=children[1].get("attributes",{})
    if children[1]!=node("Position",target) or set(target)-{"Player","Object","ShiftX"} or target.get("Player")!="Me" or target.get("Object")!="Pivot":return None
    try:shift=float(target.get("ShiftX","0"))
    except ValueError:return None
    if not math.isfinite(shift) or (not opening and shift!=0):return None
    locks=groups.get("Locks",{})
    lock_children=locks.get("children",[])
    if locks.get("attributes")!={} or len(lock_children)!=2:return None
    if node("Item",{"Type":"Weapon","SubType":"TitanGiantSword"}) not in lock_children or node("Item",{"Type":"Skeleton","SubType":"Skeleton"}) not in lock_children:return None
    if opening:
        if not (a.get("NoInterpolationFrames")=="1" and a.get("CameraCOMAlignStage")=="StartStance"
            and groups.get("Conditions")==node("Conditions",{},[node("Player",{"Number":"2"})])
            and groups.get("Events")==node("Events",{},[node("RoundStageStart",{"Name":"StartStance"})])
            and ("SetDirection" not in groups or groups.get("SetDirection")==node("SetDirection",{},[
                node("From",{"Player":"Me","Object":"Nodes","Part":"NPivot"}),
                node("To",{"Player":"Enemy","Object":"Nodes","Part":"NPivot"})]))):return None
    elif not (groups.get("Events")==node("Events",{},[node("AnimationEnd")])
        and groups.get("Conditions")==node("Conditions",{},[node("Operator",{"Type":"Or"},
            [node("CurrentAnimation",{"Name":k}) for k in ("StanceLeft","StanceRight","$Move")])])):return None
    return {"heel":heel,"shift_x":shift}
titan_giant_sword_right=[v for row in titan_giant_sword_rows if (v:=titan_giant_sword_verified(row,True)) is not None]
titan_giant_sword_idle=[v for row in titan_giant_sword_rows if (v:=titan_giant_sword_verified(row,False)) is not None]
titan_giant_sword_open=titan_giant_sword_report["clips"].get("titan_giant_sword_stance",{})
titan_giant_sword_follow=titan_giant_sword_report["clips"].get("titan_giant_sword_idle",{})
titan_giant_sword_ready=(len(titan_giant_sword_right)==len(titan_giant_sword_idle)==1
    and titan_giant_sword_open.get("status")==titan_giant_sword_follow.get("status")=="verified_runtime_buffer"
    and titan_giant_sword_open.get("frames",0)>4 and titan_giant_sword_follow.get("frames",0)>2)
cinematic["titan_giant_sword_intro_right"]={"name":"TitanGiantSwordStartStance-Right","clip":"titan_giant_sword_stance",
    "first":5,"end":titan_giant_sword_open["frames"],"mid":2,"native_intro":True,"native_no_interp":True,
    "ends_stage":True} if titan_giant_sword_ready else None
cinematic["titan_giant_sword_start_idle"]={"name":"TitanGiantSwordStartStanceIdle","clip":"titan_giant_sword_idle",
    "first":3,"end":titan_giant_sword_follow["frames"],"mid":2,"native_intro":True,"native_no_interp":False,
    "ends_stage":True} if titan_giant_sword_ready else None
cinematic["titan_giant_sword_open_heel"]=titan_giant_sword_right[0]["heel"] if titan_giant_sword_ready else None
cinematic["titan_giant_sword_idle_heel"]=titan_giant_sword_idle[0]["heel"] if titan_giant_sword_ready else None
cinematic["titan_giant_sword_open_shift_x"]=titan_giant_sword_right[0]["shift_x"] if titan_giant_sword_ready else None
titan_giant_sword_report.update({"runtime_transition_enabled":titan_giant_sword_ready,"opening_align":titan_giant_sword_right,
                    "idle_align":titan_giant_sword_idle,"scope":"physical entrance and idle handoff only; source actions retained for audit"})
binding["shared_titan_giant_sword_import"]=titan_giant_sword_report
save("analysis/shared_titan_giant_sword_entry_source.json",titan_giant_sword_report)
print("RF_SHARED_TITAN_GIANT_SWORD_ENTRY_SOURCE",json.dumps(titan_giant_sword_report),flush=True)
knuckles_rows=[]
for m in moves.iter("Move"):
    if not set(m.get("Template","").split("|")).intersection({"StanceRight","StartIdleStance"}):continue
    if not any(e.get("Type")=="Weapon" and e.get("Not")!="1" and
            "Knuckles" in e.get("SubType","").split("|") for e in m.findall("./Locks//Item")):continue
    key=Path(m.get("FileName","")).stem.casefold()
    if not key:continue
    knuckles_rows.append({"attributes":dict(m.attrib),"clip":key,
        "selectors":[entry_action_tree(e) for e in m if e.tag in
            {"Locks","Conditions","Events","Align","Actions","SetDirection"}]})
knuckles_rows=list({json.dumps(row,sort_keys=True):row for row in knuckles_rows}.values())
knuckles_report={"subtype":"Knuckles","source_declarations":knuckles_rows,"clips":{},
    "runtime_transition_enabled":False}
for key in sorted({row["clip"] for row in knuckles_rows}):
    info=raw.get(key)
    if info is None or key not in depth or not (R/info["source"]).is_file():
        knuckles_report["clips"][key]={"status":"original_buffer_required"}
        continue
    frames,roots=parse(key)
    counts=sorted(set(map(len,frames)))
    record={"frames":len(frames),"node_counts":counts,"sha256":info["sha256"],
        "source":info["source"],"depth_frames":depth[key]["frames"]}
    old=clips["clips"].get(key)
    if old is not None and (len(old["frames"])!=len(frames) or
            not all(same_points(f["points"],p) for f,p in zip(old["frames"],frames))):
        knuckles_report["clips"][key]={**record,"status":"existing_point_conflict"}
        continue
    if key in phys["tracks"] and phys["tracks"][key]!=roots:
        knuckles_report["clips"][key]={**record,"status":"existing_root_conflict"}
        continue
    if not frames or counts!=[67]:
        knuckles_report["clips"][key]={**record,"status":"unsupported_rig"}
        continue
    if old is None:
        clips["clips"][key]={"fps":30.0,"frames":[{"page":0,"rect":[0.]*4,
            "offset":[0.]*2,"size":[0.]*2,"points":p} for p in frames],
            "source":key+".bytes","armed":True}
    phys["tracks"][key]=roots
    knuckles_report["clips"][key]={**record,"status":"verified_runtime_buffer"}
# Use the actual original declaration, including its opening shift and heel.
def knuckles_verified(row, opening):
    a=row["attributes"]
    name="KnucklesStartStance-Right" if opening else "KnucklesStartStanceIdle"
    key="knuckles_stance" if opening else "knuckles_stance_idle"
    phase="StanceRight" if opening else "StartIdleStance"
    if a.get("Name")!=name or row["clip"]!=key or phase not in a.get("Template","").split("|"):return None
    expected={"FirstFrame":"4" if opening else "2","MidFrames":"2",
        "Priority":"12" if opening else "11","EndsStage":"1","MirrorNode":"NHeel_1"}
    if any(a.get(k)!=v for k,v in expected.items()) or a.get("EndFrame","0")!=("0"):return None
    groups={e["tag"]:e for e in row["selectors"]}
    def node(tag,attributes=None,children=None):
        return {"tag":tag,"attributes":attributes or {},"children":children or []}
    align=groups.get("Align",{})
    children=align.get("children",[])
    if align.get("attributes")!={"Axis":"X|Z"} or len(children)!=2:return None
    heel=children[0].get("attributes",{}).get("Part")
    if heel not in ("NHeel_1","NHeel_2") or children[0]!=node("Pivot",{"Object":"Nodes","Part":heel}):return None
    target=children[1].get("attributes",{})
    if children[1]!=node("Position",target) or set(target)-{"Player","Object","ShiftX"} or target.get("Player")!="Me" or target.get("Object")!="Pivot":return None
    try:shift=float(target.get("ShiftX","0"))
    except ValueError:return None
    if not math.isfinite(shift) or (not opening and shift!=0):return None
    locks=groups.get("Locks",{})
    lock_children=locks.get("children",[])
    if locks.get("attributes")!={} or len(lock_children)!=2:return None
    alternatives=next((x for x in lock_children if x.get("tag")=="Operator"),{})
    if alternatives.get("attributes")!={"Type":"Or"} or node("Item",{"Type":"Skeleton","SubType":"Skeleton"}) not in lock_children:return None
    expected=[node("Item",{"Type":"Weapon","SubType":k})
            for k in ("Knuckles","CrescentKnives","Katars","MonkKatars")]
    if sorted(map(lambda v:json.dumps(v,sort_keys=True),alternatives.get("children",[])))!=sorted(map(lambda v:json.dumps(v,sort_keys=True),expected)):return None
    if opening:
        if not (a.get("NoInterpolationFrames")=="1" and a.get("CameraCOMAlignStage")=="StartStance"
            and groups.get("Conditions")==node("Conditions",{},[node("Player",{"Number":"2"})])
            and groups.get("Events")==node("Events",{},[node("RoundStageStart",{"Name":"StartStance"})])
            and groups.get("SetDirection")==node("SetDirection",{},[
                node("From",{"Player":"Me","Object":"Nodes","Part":"NPivot"}),
                node("To",{"Player":"Enemy","Object":"Nodes","Part":"NPivot"})])):return None
    elif not (groups.get("Events")==node("Events",{},[node("AnimationEnd")])
        and groups.get("Conditions")==node("Conditions",{},[node("Operator",{"Type":"Or"},
            [node("CurrentAnimation",{"Name":k}) for k in ("StanceLeft","StanceRight","Win","$Move")])])):return None
    return {"heel":heel,"shift_x":shift}
knuckles_right=[v for row in knuckles_rows if (v:=knuckles_verified(row,True)) is not None]
knuckles_idle=[v for row in knuckles_rows if (v:=knuckles_verified(row,False)) is not None]
knuckles_open=knuckles_report["clips"].get("knuckles_stance",{})
knuckles_follow=knuckles_report["clips"].get("knuckles_stance_idle",{})
knuckles_ready=(len(knuckles_right)==len(knuckles_idle)==1
    and knuckles_open.get("status")==knuckles_follow.get("status")=="verified_runtime_buffer"
    and knuckles_open.get("frames",0)>4 and knuckles_follow.get("frames",0)>2)
cinematic["knuckles_intro_right"]={"name":"KnucklesStartStance-Right","clip":"knuckles_stance",
    "first":5,"end":knuckles_open["frames"],"mid":2,"native_intro":True,"native_no_interp":True,
    "ends_stage":True} if knuckles_ready else None
cinematic["knuckles_start_idle"]={"name":"KnucklesStartStanceIdle","clip":"knuckles_stance_idle",
    "first":3,"end":knuckles_follow["frames"],"mid":2,"native_intro":True,"native_no_interp":False,
    "ends_stage":True} if knuckles_ready else None
cinematic["knuckles_open_heel"]=knuckles_right[0]["heel"] if knuckles_ready else None
cinematic["knuckles_idle_heel"]=knuckles_idle[0]["heel"] if knuckles_ready else None
cinematic["knuckles_open_shift_x"]=knuckles_right[0]["shift_x"] if knuckles_ready else None
knuckles_report.update({"runtime_transition_enabled":knuckles_ready,"opening_align":knuckles_right,
                    "idle_align":knuckles_idle,"scope":"physical entrance and idle handoff only; source actions retained for audit"})
binding["shared_knuckles_import"]=knuckles_report
save("analysis/shared_knuckles_entry_source.json",knuckles_report)
print("RF_SHARED_KNUCKLES_ENTRY_SOURCE",json.dumps(knuckles_report),flush=True)
# Export named endpoint seeds from the actual source-model evidence, rather
# than making the solver assume that the extra buffer follows XML order.
# These names are supported in the idle clip only; do not use this table to
# infer native indices for other animations or models.
def entry_seed_table(report, expected_source, count):
    if not report.get("extended_history_seeded"):return []
    models=[m for m in report["model_binding"]["layered_channel_diagnostic"]
            if m["source"]==expected_source and m["animated_channels"]==count]
    if len(models)!=1:return []
    evidence=models[0]["evidence"]
    rows=[(name,p["channel"]-67) for name,p in evidence.items()
          if p["support"] in ("both_clips","idle_only") and 67<=p["channel"]<67+count]
    if len({i for _,i in rows})!=len(rows):return []
    return sorted(rows)
entry_seed_specs=(
    ("POWER_FISTS",power_fists_report,"source_data/equipment/mdl_weapon_power_fists.xml",142),
    ("COMPOSITE_STAFF",composite_staff_report,"source_data/equipment/mdl_weapon_composite_staff.xml",8),
)
entry_seed_rs=["// Generated from original model and idle clip evidence. Do not edit."]
for symbol,report,source,count in entry_seed_specs:
    rows=entry_seed_table(report,source,count)
    entry_seed_rs.append("pub(super) const "+symbol+"_MODEL: &str = "+json.dumps(source)+";")
    entry_seed_rs.append("pub(super) const "+symbol+": &[(&str, usize)] = &[")
    entry_seed_rs.extend("    ("+json.dumps(name)+", "+str(i)+")," for name,i in rows)
    entry_seed_rs.append("];")
    report["model_binding"]["named_idle_seed_count"]=len(rows)
    print("RF_ENTRY_NAMED_IDLE_SEED",json.dumps({"model":source,"mapped":len(rows),"channels":count}),flush=True)
(R/"src/entry_weapon_channels_generated.rs").write_text("\n".join(entry_seed_rs)+"\n",encoding="utf-8")
# Build original geometry with only the eight independently animated direct
# anchors promoted into the skeleton. All other macro nodes still use their
# authored model relations, so coincident serialized channels need not be guessed.
def build_entry_weapon_geometry(report, model_path, count):
    import ast, copy, sys
    candidates=[m for m in report["model_binding"]["layered_channel_diagnostic"]
                if m["source"]==model_path and m["animated_channels"]==count]
    if len(candidates)!=1 or not report.get("extended_history_seeded"):return None
    evidence=candidates[0]["evidence"]
    anchors=sorted((p["channel"],name) for name,p in evidence.items()
                   if p["support"]=="idle_only" and p["parent_channels"]
                   and all(j<67 for j in p["parent_channels"]))
    if len(anchors)!=8 or len({i for i,_ in anchors})!=8:return None
    skeleton=ET.parse(R/"source_data/equipment/mdl_skeleton.xml").getroot()
    model_bytes=(R/model_path).read_bytes()
    model=ET.fromstring(model_bytes)
    assert [n.tag for n in skeleton.find("Nodes")]==standard
    nodes={n.tag:n for n in model.find("Nodes")}
    weights=[]
    for _,name in anchors:
        n=nodes[name]
        weights.append([(standard.index(n.get("ChildNode"+str(i))),float(n.get("LCC"+str(i))))
                        for i in range(1,int(n.get("NodesCount"))+1)])
    converter=R/"tools/import_equipment.py"
    source=ast.parse(converter.read_text(encoding="utf-8"),filename=str(converter))
    allowed=[]
    for node in source.body:
        if isinstance(node,(ast.Import,ast.ImportFrom,ast.FunctionDef,ast.ClassDef)):
            allowed.append(node)
        elif isinstance(node,(ast.Assign,ast.AnnAssign)):
            try:ast.literal_eval(node.value)
            except (ValueError,TypeError,SyntaxError):continue
            allowed.append(node)
    scope={"__file__":str(converter),"__name__":"entry_source_geometry"}
    sys.path.insert(0,str(converter.parent))
    try:exec(compile(ast.Module(body=allowed,type_ignores=[]),str(converter),"exec"),scope)
    finally:sys.path.pop(0)
    def geometry(value):
        if isinstance(value,dict) and {"vertices","triangles","edges","capsules"}<=set(value):
            return {k:value[k] for k in ("vertices","triangles","edges","capsules")}
        if isinstance(value,(tuple,list)):
            for v in value:
                found=geometry(v)
                if found is not None:return found
        return None
    convert=scope["geometry"]
    old=geometry(convert(model_bytes,skeleton))
    packaged=read("assets/equipment/geometry.json").get(Path(model_path).stem)
    if old is None or packaged is None or json.loads(json.dumps(old))!={k:packaged.get(k) for k in old}:return None
    extended_skeleton=copy.deepcopy(skeleton)
    extended_model=copy.deepcopy(model)
    sknodes=extended_skeleton.find("Nodes");mnodes=extended_model.find("Nodes")
    for _,name in anchors:
        n=mnodes.find(name)
        sknodes.append(copy.deepcopy(n));mnodes.remove(n)
    extended=geometry(convert(ET.tostring(extended_model,encoding="utf-8"),extended_skeleton))
    if extended is None:return None
    if (len(old["triangles"])!=len(extended["triangles"]) or len(old["capsules"])!=len(extended["capsules"])
        or set(old["edges"])!=set(extended["edges"])):return None
    def flatten(vertex,extra):
        out=[0.0]*67
        for j,w in vertex:
            if j<67:out[j]+=w
            elif extra and j<75:
                for i,k in weights[j-67]:out[i]+=w*k
            else:raise ValueError("invalid geometry anchor")
        return out
    before=[flatten(v,False) for v in old["vertices"]]
    after=[flatten(v,True) for v in extended["vertices"]]
    def match(a,b):return max(abs(x-y) for x,y in zip(before[a],after[b]))<0.0002
    if not all(match(i,j) for a,b in zip(old["triangles"],extended["triangles"]) for i,j in zip(a,b)):return None
    if not all(len(e)==len(extended["edges"][name]) and all(match(i,j) for i,j in zip(e,extended["edges"][name])) for name,e in old["edges"].items()):return None
    if not all(match(a[0],b[0]) and match(a[1],b[1]) and a[2:]==b[2:] for a,b in zip(old["capsules"],extended["capsules"])):return None
    used={j for v in extended["vertices"] for j,w in v if w!=0 and j>=67}
    if not used:return None
    extended["vertices"]=[[[anchors[j-67][0] if j>=67 else j,w] for j,w in v] for v in extended["vertices"]]
    report["model_binding"]["entry_geometry"]={"triangles":len(extended["triangles"]),"capsules":len(extended["capsules"]),
        "anchors":anchors,"used_channels":sorted(anchors[j-67][0] for j in used),"scope":"original idle phase only"}
    return extended
for symbol,report,source,count in entry_seed_specs:
    try:geo=build_entry_weapon_geometry(report,source,count)
    except (ValueError,KeyError,IndexError,TypeError,AttributeError,AssertionError) as exc:
        geo=None
        report["model_binding"]["entry_geometry_error"]=str(exc)
    save("assets/data/entry_"+symbol.lower()+"_geometry.json",geo)
    print("RF_ENTRY_WEAPON_GEOMETRY",json.dumps({"model":source,"accepted":geo is not None,
        "details":report["model_binding"].get("entry_geometry"),"error":report["model_binding"].get("entry_geometry_error")}),flush=True)
save("assets/data/cinematic.json",cinematic)
binding["june_import"]=june_report
save("analysis/fight_intro_source.json",binding)
save("analysis/june_entry_import.json",june_report)
print("RF_JUNE_ENTRY_IMPORT",json.dumps(june_report),flush=True)

save("assets/fight/clips.json",clips)
save("assets/equipment/physics.json",phys)
save("analysis/native_disciple_runtime_clips.json",{"reference_clips":references,"clips":report})
print("RF_DISCIPLE_RUNTIME_CLIPS",json.dumps(report))

# Import byte-verified Itu frames before the shared native absolute catalogue.
from apply_original_itu_pack import import_itu
import_itu(R)
