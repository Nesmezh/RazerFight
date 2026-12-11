#!/usr/bin/env python3
"""Recover exact native pose buffers for source-defined throw animations.

The source raw-frame catalog is intentionally not populated with synthetic
poses. Missing clips are read from the original APK's own archive entries,
validated against the native 67-node frame layout, and their Z tracks are
appended byte-for-byte to the source depth catalog.
"""
import hashlib, json, math, os, struct, sys, zipfile, xml.etree.ElementTree as ET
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
# Reuse the exact same original native binary parser for disciple clips.
# The default throw invocation is unchanged.
disciple="--disciple" in sys.argv
# The joystick uses distinct source movements, not accelerated ordinary steps.
required_names=("Sweep","DoubleSweep","TitanLowKick","SuckerKick","DoubleJumpKick","TwoFootJumpKick","ElbowStrike","BackFlipKick","FrontFlip","BackFlip","DoubleStepForward","BackHandflip","DashBackwards","WallJump_50","WallJump_100","WallJump_200","WallJump_250","WallDashForward_50","WallDashForward_100","HighKneeUp","BackKick","ReverseJumpKick","ShortJumpKick","AxeKick","DodgeReverseKick","DodgeKick","Duck") if disciple else ("ThrowForward","ThrowThroughTheBack","ThrowSuplex","TitanThrowForward")
# Original fight-only SetDirectionTransition records have separate clips.
# Recover the actual bytes and depth using the existing APK-verified loader.
if disciple:
    direction_rows=[m for m in move_rows if "SetDirectionTransition" in m.get("Template","").split("|")]
    assert len(direction_rows)==10,[(m.get("Name"),m.get("FileName")) for m in direction_rows]
    required_names+=tuple(m.get("Name") for m in direction_rows)
    # Recover both sides of the Lynx SF3 entrance-to-idle seam. These
    # names may have duplicate declarations with the same original file.
    required_names+=("LynxStartStance-Right","LynxStartStanceIdle")
    # HermitSwords explicitly shares the original Sai entry family.
    required_names+=("SaiStartStance-Right","SaiStartStanceIdle")
    # The playable mod map includes BOSS_JUNE in ZONE_BOSSES_RF2_3.
    required_names+=("RuinBringerStartStance-Right","RuinBringerStartStanceIdle")
    # Kibo uses the source LightKatana family, with a distinct idle window.
    required_names+=("LightKatanaStartStance-Right","LightKatanaStartStanceIdle")
    required_names+=("TwoHandedAxeStartStance-Right","TwoHandedAxeStartStanceIdle")
    required_names+=("shadStartStance-Right","shadStartStanceIdle")
    # Shared Claws entry is not in the prepacked native catalogue (host run 712).
    # Recover both exact source buffers through the original APK loader.
    required_names+=("ClawsStartStance-Right","ClawsStartStanceIdle")
    # Actual playable Axes-family encounters share these original clips.
    required_names+=("AxesStartStance-Right","AxesStartStanceIdle")
    required_names+=("SpearStartStance-Right","SpearStartStanceIdle")
    required_names+=("TwoHandedStartStance-Right","TwoHandedStartStanceIdle")
    required_names+=("SwordsStartStance-Right","SwordsStartStanceIdle")
    required_names+=("BatonsStartStance-Right","BatonsStartStanceIdle")
    required_names+=("TonfaStartStance-Right","TonfaStartStanceIdle")
    required_names+=("PowerFistsStartStance-Right","PowerFistsStartStanceIdle")
    required_names+=("GlaiveStartStance-Right","GlaiveStartStanceIdle")
    required_names+=("StaffStartStance-Right","StaffStartStanceIdle")
    required_names+=("KnivesStartStance-Right","KnivesStartStanceIdle")
    required_names+=("OneHandedSwordStartStance-Right","OnehandedSwordStartStanceIdle")
    required_names+=("ScytheStartStance-Right","ScytheStartStanceIdle")
    required_names+=("CompositeStaffStartStance-Right","CompositeStaffStartStanceIdle")
    required_names+=("FansStartStance-Right","FansStartStanceIdle")
    required_names+=("TitanGiantSwordStartStance-Right","TitanGiantSwordStartStanceIdle")
    required_names+=("KnucklesStartStance-Right","KnucklesStartStanceIdle")
raw_folder="native_disciple_raw" if disciple else "native_throw_raw"
report_name="native_disciple_raw_frame_report.json" if disciple else "native_throw_raw_frame_report.json"
clips={}
for name in required_names:
    rows=by_name.get(name,[])
    lynx_names={"LynxStartStance-Right":("lynx_st","StanceRight"),
                "LynxStartStanceIdle":("lynx_st_id","StartIdleStance")}
    hermit_names={"SaiStartStance-Right":("sai_stance","StanceRight"),
                  "SaiStartStanceIdle":("sai_stance_idle","StartIdleStance")}
    june_names={"RuinBringerStartStance-Right":("june_start","StanceRight"),
                "RuinBringerStartStanceIdle":("june_start_idle","StartIdleStance")}
    kibo_names={"LightKatanaStartStance-Right":("katana_stance","StanceRight"),
                "LightKatanaStartStanceIdle":("katana_stance_idle","StartIdleStance")}
    nonna_names={"TwoHandedAxeStartStance-Right":("nonna_start","StanceRight"),
                 "TwoHandedAxeStartStanceIdle":("nonna_idle","StartIdleStance")}
    shadow_names={"shadStartStance-Right":("shadow_real_start","StanceRight"),
                  "shadStartStanceIdle":("real_startid","StartIdleStance")}
    claws_names={"ClawsStartStance-Right":("claws_stance","StanceRight"),
                 "ClawsStartStanceIdle":("claws_stance_idle","StartIdleStance")}
    axes_names={"AxesStartStance-Right":("axe_stance","StanceRight"),
                "AxesStartStanceIdle":("axe_stance_idle","StartIdleStance")}
    spear_names={"SpearStartStance-Right":("spear_stance","StanceRight"),
                "SpearStartStanceIdle":("spear_stance_idle","StartIdleStance")}
    two_handed_names={"TwoHandedStartStance-Right":("two_hand_stance","StanceRight"),
                "TwoHandedStartStanceIdle":("two_hand_stance_idle","StartIdleStance")}
    swords_names={"SwordsStartStance-Right":("stance_weapon_1","StanceRight"),
                  "SwordsStartStanceIdle":("swords_stance_idle","StartIdleStance")}
    batons_names={"BatonsStartStance-Right":("stance_weapon_1","StanceRight"),
                  "BatonsStartStanceIdle":("sticks_stance_idle","StartIdleStance")}
    tonfa_names={"TonfaStartStance-Right":("tonfa_stance","StanceRight"),
                  "TonfaStartStanceIdle":("tonfa_stance_idle","StartIdleStance")}
    power_fists_names={"PowerFistsStartStance-Right":("power_fists_stance","StanceRight"),
                  "PowerFistsStartStanceIdle":("power_fists_stance_idle","StartIdleStance")}
    glaive_names={"GlaiveStartStance-Right":("glaive_stance","StanceRight"),
                  "GlaiveStartStanceIdle":("glaive_stance_idle","StartIdleStance")}
    staff_names={"StaffStartStance-Right":("staff_stance","StanceRight"),
                  "StaffStartStanceIdle":("staff_stance_idle","StartIdleStance")}
    knives_names={"KnivesStartStance-Right":("knives_stance","StanceRight"),
                  "KnivesStartStanceIdle":("knives_stance_idle","StartIdleStance")}
    one_handed_sword_names={"OneHandedSwordStartStance-Right":("one_handed_sword_stance","StanceRight"),
                  "OnehandedSwordStartStanceIdle":("one_handed_sword_stance_idle","StartIdleStance")}
    scythe_names={"ScytheStartStance-Right":("scythe_stance","StanceRight"),
                  "ScytheStartStanceIdle":("scythe_stance_idle","StartIdleStance")}
    composite_staff_names={"CompositeStaffStartStance-Right":("composite_staff_stance","StanceRight"),
                  "CompositeStaffStartStanceIdle":("composite_staff_stance_idle","StartIdleStance")}
    fans_names={"FansStartStance-Right":("fans_stance","StanceRight"),
                  "FansStartStanceIdle":("fans_stance_idle","StartIdleStance")}
    titan_giant_sword_names={"TitanGiantSwordStartStance-Right":("titan_giant_sword_stance","StanceRight"),
                  "TitanGiantSwordStartStanceIdle":("titan_giant_sword_idle","TitanStartIdleStance")}
    knuckles_names={"KnucklesStartStance-Right":("knuckles_stance","StanceRight"),
                  "KnucklesStartStanceIdle":("knuckles_stance_idle","StartIdleStance")}
    if disciple and name in knuckles_names:
        key,phase=knuckles_names[name]
        assert rows and all(Path(m.get("FileName","")).stem.casefold()==key
                            and phase in m.get("Template","").split("|") for m in rows),(
                                "shared Knuckles source Move identity",name,len(rows))
        expected={"Knuckles","CrescentKnives","Katars","MonkKatars"}
        assert any({e.get("SubType") for e in m.findall("./Locks//Item")
                    if e.get("Type")=="Weapon" and e.get("Not")!="1"}==expected for m in rows),name
    elif disciple and name in titan_giant_sword_names:
        key,phase=titan_giant_sword_names[name]
        assert rows and all(Path(m.get("FileName","")).stem.casefold()==key
                            and phase in m.get("Template","").split("|") for m in rows),(
                                "shared TitanGiantSword source Move identity",name,len(rows))
        expected={"TitanGiantSword"}
        assert any({e.get("SubType") for e in m.findall("./Locks//Item")
                    if e.get("Type")=="Weapon" and e.get("Not")!="1"}==expected for m in rows),name
    elif disciple and name in fans_names:
        key,phase=fans_names[name]
        assert rows and all(Path(m.get("FileName","")).stem.casefold()==key
                            and phase in m.get("Template","").split("|") for m in rows),(
                                "shared Fans source Move identity",name,len(rows))
        expected={"Fans"}
        assert any({e.get("SubType") for e in m.findall("./Locks//Item")
                    if e.get("Type")=="Weapon" and e.get("Not")!="1"}==expected for m in rows),name
    elif disciple and name in composite_staff_names:
        key,phase=composite_staff_names[name]
        assert rows and all(Path(m.get("FileName","")).stem.casefold()==key
                            and phase in m.get("Template","").split("|") for m in rows),(
                                "shared CompositeStaff source Move identity",name,len(rows))
        expected={"CompositeStaff"}
        assert any({e.get("SubType") for e in m.findall("./Locks//Item")
                    if e.get("Type")=="Weapon" and e.get("Not")!="1"}==expected for m in rows),name
    elif disciple and name in scythe_names:
        key,phase=scythe_names[name]
        assert rows and all(Path(m.get("FileName","")).stem.casefold()==key
                            and phase in m.get("Template","").split("|") for m in rows),(
                                "shared Scythe source Move identity",name,len(rows))
        expected={"Scythe"}
        assert any({e.get("SubType") for e in m.findall("./Locks//Item")
                    if e.get("Type")=="Weapon" and e.get("Not")!="1"}==expected for m in rows),name
    elif disciple and name in one_handed_sword_names:
        key,phase=one_handed_sword_names[name]
        assert rows and all(Path(m.get("FileName","")).stem.casefold()==key
                            and phase in m.get("Template","").split("|") for m in rows),(
                                "shared OneHandedSword source Move identity",name,len(rows))
        expected={"OneHandedSword"} if phase=="StanceRight" else {"OneHandedSword","OneHandedSawblade"}
        assert any({e.get("SubType") for e in m.findall("./Locks//Item")
                    if e.get("Type")=="Weapon" and e.get("Not")!="1"}==expected for m in rows),name
    elif disciple and name in knives_names:
        key,phase=knives_names[name]
        assert rows and all(Path(m.get("FileName","")).stem.casefold()==key
                            and phase in m.get("Template","").split("|") for m in rows),(
                                "shared Knives source Move identity",name,len(rows))
        expected={"Knives","Keris"}
        assert any({e.get("SubType") for e in m.findall("./Locks//Item")
                    if e.get("Type")=="Weapon" and e.get("Not")!="1"}==expected for m in rows),name
    elif disciple and name in staff_names:
        key,phase=staff_names[name]
        assert rows and all(Path(m.get("FileName","")).stem.casefold()==key
                            and phase in m.get("Template","").split("|") for m in rows),(
                                "shared Staff source Move identity",name,len(rows))
        expected={"Staff","WandererStaff"}
        assert any({e.get("SubType") for e in m.findall("./Locks//Item")
                    if e.get("Type")=="Weapon" and e.get("Not")!="1"}==expected for m in rows),name
    elif disciple and name in glaive_names:
        key,phase=glaive_names[name]
        assert rows and all(Path(m.get("FileName","")).stem.casefold()==key
                            and phase in m.get("Template","").split("|") for m in rows),(
                                "shared Glaive source Move identity",name,len(rows))
        expected={"Glaive","SilverGlaive"}
        assert any({e.get("SubType") for e in m.findall("./Locks//Item")
                    if e.get("Type")=="Weapon" and e.get("Not")!="1"}==expected for m in rows),name
    elif disciple and name in power_fists_names:
        key,phase=power_fists_names[name]
        assert rows and all(Path(m.get("FileName","")).stem.casefold()==key
                            and phase in m.get("Template","").split("|") for m in rows),(
                                "shared PowerFists source Move identity",name,len(rows))
        expected={"PowerFists","PowerFistsPrometheus"}
        assert any({e.get("SubType") for e in m.findall("./Locks//Item")
                    if e.get("Type")=="Weapon" and e.get("Not")!="1"}==expected for m in rows),name
    elif disciple and name in tonfa_names:
        key,phase=tonfa_names[name]
        assert rows and all(Path(m.get("FileName","")).stem.casefold()==key
                            and phase in m.get("Template","").split("|") for m in rows),(
                                "shared Tonfa source Move identity",name,len(rows))
        expected={"Tonfa","TonfaGuns"}
        assert any({e.get("SubType") for e in m.findall("./Locks//Item")
                    if e.get("Type")=="Weapon" and e.get("Not")!="1"}==expected for m in rows),name
    elif disciple and name in batons_names:
        key,phase=batons_names[name]
        assert rows and all(Path(m.get("FileName","")).stem.casefold()==key
                            and phase in m.get("Template","").split("|") for m in rows),(
                                "shared Batons source Move identity",name,len(rows))
        expected={"Batons","BattleHammers","FireBatons"}
        assert any({e.get("SubType") for e in m.findall("./Locks//Item")
                    if e.get("Type")=="Weapon" and e.get("Not")!="1"}==expected for m in rows),name
    elif disciple and name in swords_names:
        key,phase=swords_names[name]
        assert rows and all(Path(m.get("FileName","")).stem.casefold()==key
                            and phase in m.get("Template","").split("|") for m in rows),(
                                "shared Swords source Move identity",name,len(rows))
        expected={"Swords","ShuangGou","ChineseSabers","BigSwords","Sickles","Machete","Wakidzashi"}
        assert any({e.get("SubType") for e in m.findall("./Locks//Item")
                    if e.get("Type")=="Weapon" and e.get("Not")!="1"}==expected for m in rows),name
    elif disciple and name in two_handed_names:
        key,phase=two_handed_names[name]
        assert rows and all(Path(m.get("FileName","")).stem.casefold()==key
                            and phase in m.get("Template","").split("|") for m in rows),(
                                "shared TwoHanded source Move identity",name,len(rows))
        expected={"TwoHanded","TwoHandedBlunt","Cudgel"}
        assert any({e.get("SubType") for e in m.findall("./Locks//Item")
                    if e.get("Type")=="Weapon" and e.get("Not")!="1"}==expected for m in rows),name
    elif disciple and name in spear_names:
        key,phase=spear_names[name]
        assert rows and all(Path(m.get("FileName","")).stem.casefold()==key
                            and phase in m.get("Template","").split("|") for m in rows),(
                                "shared Spear source Move identity",name,len(rows))
        expected={"Spear","Naginata","Trident","MagariYari","GuanDao"}
        assert any({e.get("SubType") for e in m.findall("./Locks//Item")
                    if e.get("Type")=="Weapon" and e.get("Not")!="1"}==expected for m in rows),name
    elif disciple and name in axes_names:
        key,phase=axes_names[name]
        assert rows and all(Path(m.get("FileName","")).stem.casefold()==key
                            and phase in m.get("Template","").split("|") for m in rows),(
                                "shared Axes source Move identity",name,len(rows))
        expected={"Axes","ButcherKnives","DoubleScythe","ElectroHammers"}
        assert any({e.get("SubType") for e in m.findall("./Locks//Item")
                    if e.get("Type")=="Weapon" and e.get("Not")!="1"}==expected for m in rows),name
    elif disciple and name in claws_names:
        key,phase=claws_names[name]
        assert rows and all(Path(m.get("FileName","")).stem.casefold()==key
                            and phase in m.get("Template","").split("|") for m in rows),(
                                "shared Claws source Move identity",name,len(rows))
        assert any(e.get("Type")=="Weapon" and e.get("SubType")=="Claws" and e.get("Not")!="1"
                   for m in rows for e in m.findall("./Locks//Item")),name
    elif disciple and name in shadow_names:
        key,phase=shadow_names[name]
        assert rows and all(Path(m.get("FileName","")).stem.casefold()==key
                            and phase in m.get("Template","").split("|") for m in rows),(
                                "Shadow SF3 source Move identity",name,len(rows))
        assert any(e.get("Type")=="Weapon" and e.get("SubType")=="ShadowLegacy" and e.get("Not")!="1"
                   for m in rows for e in m.findall("./Locks//Item")),name
    elif disciple and name in nonna_names:
        key,phase=nonna_names[name]
        assert rows and all(Path(m.get("FileName","")).stem.casefold()==key
                            and phase in m.get("Template","").split("|") for m in rows),(
                                "Nonna source Move identity",name,len(rows))
        assert any(e.get("Type")=="Weapon" and e.get("SubType")=="TwoHandedAxe" and e.get("Not")!="1"
                   for m in rows for e in m.findall("./Locks//Item")),name
    elif disciple and name in kibo_names:
        key,phase=kibo_names[name]
        assert rows and all(Path(m.get("FileName","")).stem.casefold()==key
                            and phase in m.get("Template","").split("|") for m in rows),(
                                "Kibo source Move identity",name,len(rows))
        assert any(e.get("Type")=="Weapon" and e.get("SubType")=="LightKatana" and e.get("Not")!="1"
                   for m in rows for e in m.findall("./Locks//Item")),name
    elif disciple and name in june_names:
        key,phase=june_names[name]
        assert rows and all(Path(m.get("FileName","")).stem.casefold()==key
                            and phase in m.get("Template","").split("|") for m in rows),(
                                "June source Move identity",name,len(rows))
        assert any(e.get("Type")=="Weapon" and e.get("SubType")=="RuinBringer" and e.get("Not")!="1"
                   for m in rows for e in m.findall("./Locks//Item")),name
    elif disciple and name in hermit_names:
        key,phase=hermit_names[name]
        assert rows and all(Path(m.get("FileName","")).stem.casefold()==key
                            and phase in m.get("Template","").split("|") for m in rows),(
                                "Hermit source Move identity",name,len(rows))
        assert any(e.get("Type")=="Weapon" and e.get("SubType")=="HermitSwords" and e.get("Not")!="1"
                   for m in rows for e in m.findall("./Locks//Item")),name
    elif disciple and name in lynx_names:
        key,phase=lynx_names[name]
        assert rows and all(Path(m.get("FileName","")).stem.casefold()==key
                            and phase in m.get("Template","").split("|") for m in rows),(
                                "Lynx source Move identity",name,len(rows))
    else:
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
            if marker not in range(6) or nodes<67 or nodes>256 or offset+nodes*12>len(data):
                return None
            if not all(math.isfinite(v[0]) for v in struct.iter_unpack('<f',data[offset:offset+nodes*12])):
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
apk_search_errors=[]
with zipfile.ZipFile(apk) as z:
    source_moves=z.read("assets/sfml_data/mod/gamedata/animations/moves.xml")
    assert hashlib.sha256(source_moves).hexdigest()==EXPECTED_MOVES_SHA
    for info in z.infolist():
        stem=Path(info.filename).stem.lower()
        if stem in apk_entries and not info.is_dir():
            try:
                entry=parse_native_bytes(z.read(info),"")
                if entry is not None:
                    entry['_native_bytes']=z.read(info)
                    apk_entries[stem].append((info.filename,entry))
            except (OSError,RuntimeError,zipfile.BadZipFile):
                pass

    # Native animations are commonly Unity TextAssets, not ZIP members named
    # after their clip. Reuse the project's original importer's exact parser.
    if missing:
        sys.path.insert(0,str(R/"tools"))
        from probe import unpack
        from serial import objects
        from import_apk import text as text_asset

        def asset_stem(value):
            return Path(str(value).replace("\\","/")).stem.lower()

        indexed={}
        def register(source,name):
            clip=asset_stem(name)
            if clip in apk_entries and source:
                indexed.setdefault(source,set()).add(clip)

        report_file=R/"analysis/apk_report.json"
        if report_file.is_file():
            for row in json.loads(report_file.read_text(encoding="utf-8")).get("text_assets",[]):
                register(str(row.get("source","")).split(":")[0],row.get("name",""))
        report_file=R/"analysis/bundle_catalog.json"
        if report_file.is_file():
            for bundle in json.loads(report_file.read_text(encoding="utf-8")):
                for asset in bundle.get("text_assets",[]):
                    register(bundle.get("name",""),asset.get("name",""))

        searched=set()
        members={info.filename:info for info in z.infolist() if not info.is_dir()}
        def scan_member(member,wanted):
            if member in searched or not wanted:
                return
            searched.add(member)
            try:
                with z.open(members[member]) as stream:
                    head=stream.read(48)
                    if not (head.startswith(b"UnityFS\0") or
                            (len(head)>=48 and struct.unpack_from(">I",head,8)[0]==22)):
                        return
                    blob=head+stream.read()
                containers=unpack(blob) if blob.startswith(b"UnityFS\0") else [(b"",blob)]
                for cab,data in containers:
                    if len(data)<48 or struct.unpack_from(">I",data,8)[0]!=22:
                        continue
                    for pid,kind,payload in objects(data):
                        if kind!=49:
                            continue
                        try:
                            name,native=text_asset(payload)
                        except (ValueError,AssertionError,struct.error,UnicodeError):
                            continue
                        clip=asset_stem(name)
                        if clip not in wanted:
                            continue
                        entry=parse_native_bytes(native,"")
                        if entry is not None:
                            entry["_native_bytes"]=native
                            apk_entries[clip].append((f"{member}:{cab!r}:{pid}",entry))
            except (OSError,ValueError,AssertionError,RuntimeError,struct.error,zipfile.BadZipFile) as exc:
                apk_search_errors.append({"member":member,"reason":str(exc)[:300]})

        for member in sorted(indexed):
            if member in members:
                scan_member(member,set(missing))
            else:
                apk_search_errors.append({"member":member,"reason":"indexed member absent from original APK"})

        # Catalogs are from the prepacked import and may omit the exact clips
        # that caused this failure. If unresolved, examine original Unity
        # containers directly instead of generating replacement animations.
        remaining={clip for clip in missing if not apk_entries[clip]}
        if remaining:
            for member in sorted(members):
                if member.startswith("assets/"):
                    scan_member(member,remaining)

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
        entry["source"]=f"analysis/{raw_folder}/{clip}.bin"
        entry["_apk_member"]=member
        valid.append((entry["sha256"],entry))
    unique={}
    for digest,entry in valid:
        unique.setdefault(digest,entry)
    if len(unique)==1:
        entry=next(iter(unique.values()))
        if "_apk_member" in entry:
            folder=R/"analysis"/raw_folder
            folder.mkdir(parents=True,exist_ok=True)
            native=entry.pop("_native_bytes")
            assert hashlib.sha256(native).hexdigest()==entry["sha256"]
            (folder/(clip+".bin")).write_bytes(native)
        pending_depth[clip]=entry.pop("_depth_bytes")
        raw[clip]={k:v for k,v in entry.items() if not k.startswith("_")}
        added.append({"clip":clip,"source":raw[clip]["source"],
                      "sha256":raw[clip]["sha256"],"frames":len(raw[clip]["frames"]),
                      "apk_member":entry.get("_apk_member")})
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

if disciple:
    for clip in sorted(set(clips).intersection(raw)):
        info=raw[clip]
        path=R/info["source"]
        entry=parse_native_buffer(path)
        if entry is None or entry["sha256"]!=info.get("sha256") or entry["frames"]!=info.get("frames"):
            unresolved[clip]={"reason":"source raw buffer differs from indexed frame identity","source":info.get("source")}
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

report={"moves_sha256":moves_sha,"required_throw_clips":len(clips) if not disciple else 0,"required_disciple_clips":len(clips) if disciple else 0,
        "already_present":len(clips)-len(missing),"added":added,
        "depth_tracks_added":len(new_depth),"depth_tracks_verified":len(pending_depth)-len(new_depth),
        "missing":unresolved,"apk_search_errors":apk_search_errors}
report_path=R/"analysis"/report_name
report_path.parent.mkdir(parents=True,exist_ok=True)
report_path.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
if unresolved:
    raise SystemExit("Cannot recover all required original pose buffers without guessing: "+
                     json.dumps(unresolved,ensure_ascii=False))

if added:
    raw_path.write_text(json.dumps(raw,ensure_ascii=False,separators=(",",":")),encoding="utf-8")
if new_depth:
    depth.update(new_depth)
    depth_path.write_text(json.dumps(depth_doc,ensure_ascii=False,separators=(",",":")),encoding="utf-8")
    depth_bin_path.write_bytes(depth_bytes)

print("Verified original disciple buffers:" if disciple else "Verified original throw buffers:",len(clips),"clips; added",len(added),
      "raw tracks and",len(new_depth),"exact Z tracks.")
