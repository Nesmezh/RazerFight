#!/usr/bin/env python3
"""Overlay original APK sprites and recovered source geometry on Preview 39.
Never paint replacement art; preserve earlier map, fonts, localization and scroll patches.
Dynamic open-panel placement is a native port, not recovered Unity animator bytecode.
"""
import copy
import hashlib
import json
import os
from pathlib import Path
import zipfile

R=Path.cwd()
report={"source":"Original APK retained scene and sprite catalog", "changes":[], "unresolved":[], "source_checks":{}}
def load(path): return json.loads((R/path).read_text(encoding="utf-8"))
def save(path,value): (R/path).write_text(json.dumps(value,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
def replace(text,old,new):
    if text.count(old)!=1:
        raise RuntimeError("Unexpected Preview39 patch anchor: "+old[:160])
    return text.replace(old,new,1)
def source(path): return (R/path).read_text(encoding="utf-8")
def write(path,text): (R/path).write_text(text,encoding="utf-8")
def sha(b): return hashlib.sha256(b).hexdigest()

# These hashes are from the supplied original APK, not from screenshots.
expected={
"07851c4b523724daeac4af964d0b84df":"dd65ab1244ee6bb528f06974a458e3fe6c416054301bb55062140b87cde69dca",
"level4":"bca1ccc5471321efc9dadcef6b435ac51a103fea145e0391ba5737a0f7f7b366",
"level7":"bc72db1e790faed17ea15f03f216ed64a7a9c09fb5759fde052374f81b912b78",
"90663fbf9fbb4ac428a716c16b8364d9":"263957396106604bc3be8d11f9ad12fe9c1776a86425758460c26529004a3000",
"c22211b9cbb2f4a33ac081fe52a48d9a":"0593bc746fcd189e30ddbce3d1ecc17613ae93b9d0a3f505c66b55b517dbf6ed"}
apk=Path(os.environ.get("RF_ORIGINAL_APK",""))
if apk.is_dir():
    candidates=sorted(apk.glob("*.apk"))
    if len(candidates)==1: apk=candidates[0]
if apk.is_file():
    with zipfile.ZipFile(apk) as z:
        for name,digest in expected.items():
            entry="assets/bin/Data/"+name
            try: actual=sha(z.read(entry))
            except KeyError: actual=None
            report["source_checks"][name]={"expected":digest,"release_entry_sha256":actual,"matches":actual==digest}
else: report["unresolved"].append("Original APK release unavailable for entry comparison; using retained source catalog.")
# Use exact retained source sprite identity. No synthetic image generation.
def art_exists(name):
    f=R/"assets/original_ui"/(name+".png")
    if not f.is_file(): return False
    report.setdefault("sprite_sha256",{})[name]=sha(f.read_bytes())
    return True
def require_art(*names):
    for name in names:
        if not art_exists(name): raise RuntimeError("Missing original sprite: "+name)
require_art("CommonButtons.BtnWhite","CommonButtons.BtnGreen","ShopPieces.Info_Panel","MiscSprites.star")
plans=load("assets/data/original_ui3_plans.json")
settings=plans["settings"]
by={x["id"]:x for x in settings}
# Original prefab has dormant service controls. Expose their original sprites
# in the same row/column arrangement visible in the user's original APK.
dy=by[108]["rect"][1]-by[113]["rect"][1]
for i in [118,95]: by[i]["rect"][1]-=dy
settings[:]=[x for x in settings if x["id"]!=84] # original Russian credits alias is empty
def add_icon(i,name,base,rows):
    if not art_exists(name):
        report["unresolved"].append(name)
        return
    e=copy.deepcopy(by[base])
    e["id"]=i
    e["rect"][1]+=rows*dy
    e["image"]["resource_name"]=name
    e["image"]["file"]="original_ui/"+name+".png"
    e.pop("action",None)
    settings.append(e)
add_icon(109,"SettingsButtons.gamecenter",118,1)
add_icon(86,"SettingsButtons.itunes",118,2)
add_icon(116,"SettingsButtons.support",113,3)
# Retain the original back/more buttons, revealing the third original green button.
gap=by[99]["rect"][0]-by[102]["rect"][0]
if art_exists("CommonButtons.BtnGreen"):
    cloud=copy.deepcopy(by[99])
    cloud["id"]=117
    cloud["rect"][0]+=gap/2
    cloud["image"]["resource_name"]="CommonButtons.BtnGreen"
    cloud["image"]["file"]="original_ui/CommonButtons.BtnGreen.png"
    cloud["action"]="local_save"
    for i in [102,98,99,96]: by[i]["rect"][0]-=gap/2
    settings.append(cloud)
save("assets/data/original_ui3_plans.json",plans)

p="src/source_ui.rs";s=source(p)
s=replace(s,'"more"=>Act::SettingsAdvanced(true),','"more"=>Act::SettingsAdvanced(true),"local_save"=>Act::Go(Screen::SaveSettings),')
s=replace(s,'let root=c.spawn((node([0.,0.,1.,1.]),GlobalZIndex(25))).id();add(c,p,root);draw(c,root,s,"settings",profile,None);',
'let overlay=c.spawn((Node{justify_content:JustifyContent::Center,align_items:AlignItems::Center,..node([0.,0.,1.,1.])},BackgroundColor(Color::srgba(0.,0.,0.,0.50)),GlobalZIndex(25))).id();add(c,p,overlay);let root=c.spawn((Node{width:Val::Px(2730.*360./1536.),height:Val::Px(360.),flex_shrink:0.,..default()},bevy::ui::FocusPolicy::Pass)).id();add(c,overlay,root);draw(c,root,s,"settings",profile,None);')
write(p,s)
report["changes"].append("Settings: original sprite controls, original centered reference canvas, original Russian button labels and local save action.")

# Expose the same read-only price and affordability functions used by
# ordinary()/mythic(); never duplicate XML lookup or debit logic in the UI.
economy_path="src/forge_economy.rs"
economy=source(economy_path)
economy=replace(economy,'fn cost(p:&Profile,item:&Item,id:&str)->Result<[i64;3],String>{','pub(crate) fn cost(p:&Profile,item:&Item,id:&str)->Result<[i64;3],String>{')
economy=replace(economy,'fn afford(p:&Profile,c:[i64;3])->Result<(),String>{','pub(crate) fn afford(p:&Profile,c:[i64;3])->Result<(),String>{')
# The authored bounds are additive, as confirmed in native_damage_math.rs.
# Keep the original f32 RNG behavior (including rare upper+1) unchanged.
economy=replace(economy,'fn roll_aspect(level:i64,rng:&mut u64)->i64{', '''pub(crate) fn aspect_range(level:i64)->Option<[i64;2]>{
 let base=aspect_base(level)?;
 let [lo,hi]=aspect_data().relative_range;
 Some([base.checked_add(lo)?,base.checked_add(hi)?])
}
fn roll_aspect(level:i64,rng:&mut u64)->i64{''')
write(economy_path,economy)
require_art("ShopPieces.Stripe")
# Include the actual AspectScale and RNG code, not just lines containing
# "forge", so the next range-display change uses the real implementation.
print("RF_FORGE_ASPECT_SOURCE",json.dumps(economy.splitlines()[:24],ensure_ascii=False))
# Keep recipe selection in the transient Session, not in the saved Profile.
# The existing menu-open field/default and action provide stable anchors.
import re
session_path="src/campaign.rs"
session_source=source(session_path)
session_source,n=re.subn(r"pub\s+menu_open\s*:\s*bool(?=\s*[,}])","pub forge_medium_recipe:bool,pub menu_open:bool",session_source)
if n!=1: raise RuntimeError(f"Expected one Session menu_open field, found {n}")
session_source=replace(session_source,"menu_open:false","forge_medium_recipe:false,menu_open:false")
session_source=replace(session_source,"self.screen=s;self.menu_open=false;","if self.screen!=Screen::Forge&&s==Screen::Forge{self.forge_medium_recipe=false;}self.screen=s;self.menu_open=false;")
write(session_path,session_source)
menu_path="src/menu.rs"
menu_source=source(menu_path)
menu_source,n=re.subn(r"(\bToggleMenu\s*,)",r"\1 ForgeRecipe(bool),",menu_source)
if n!=1: raise RuntimeError(f"Expected one ToggleMenu enum variant, found {n}")
menu_source=replace(menu_source,"Act::ToggleMenu=>{s.menu_open=!s.menu_open;}","Act::ForgeRecipe(medium)=>{if s.screen==Screen::Forge{s.forge_medium_recipe=medium;s.dirty=true;}},Act::ToggleMenu=>{s.menu_open=!s.menu_open;}")
write(menu_path,menu_source)
# Restore retained original shop entry animations, using the same TextAsset
# decoder and point convention as the Preview39 equipment importer.
def import_shop_entries():
    import math, struct, sys
    import xml.etree.ElementTree as ET
    # The original attachment runtime 0x3565e1c reads Vector2 static
    # +0x28, initialized at 0x3b777e4/0x3b777ec from 0xc67050.
    # Read the exact float pair from the version-locked original ELF,
    # rather than assuming a midpoint or endpoint.
    attachment_basis=None
    if apk.is_file():
        with zipfile.ZipFile(apk) as z:
            effect_native=z.read("lib/arm64-v8a/libil2cpp.so")
        assert sha(effect_native)=="989303f321fc6abfc8dc4e7a15fb348b5038adc2a042b93aa7f7d36de98ed4d9"
        def attachment_read(addr,size):
            ph=struct.unpack_from("<Q",effect_native,32)[0]
            es,ct=struct.unpack_from("<HH",effect_native,54)
            for i in range(ct):
                kind,flags,off,va,_,fs,_,_=struct.unpack_from("<IIQQQQQQ",effect_native,ph+i*es)
                if kind==1 and va<=addr and addr+size<=va+fs:
                    return effect_native[off+addr-va:off+addr-va+size]
            raise ValueError(hex(addr))
        basis=list(struct.unpack("<ff",attachment_read(0xc67050,8)))
        factor,=struct.unpack("<f",attachment_read(0xc66ea4,4))
        assert all(math.isfinite(v) for v in basis) and factor==57.295780181884766
        attachment_basis=[*basis,factor]
        del effect_native
    save("assets/data/shop_attachment_basis.json",attachment_basis)
    report["shop_attachment_basis"]=attachment_basis
    print("RF_SHOP_ATTACHMENT_BASIS",json.dumps(attachment_basis))
    # Explicitly selected original XML moves and matching catalog bundles.
    entries={
      "Armor":("ShopArmor","shop_armor"),
      "Helm":("ShopHelm","shop_helm"),
      "LaidoKatana":("LaidoKatanaStartStance-Left","laido_katana_stance_e"),
      "Katana":("KatanaStartStance-Left","katana_stance"),
      "Claws":("ClawsStartStance-Left","claws_stance"),
      "Tonfa":("TonfaStartStance-Left","tonfa_stance"),
      "Kusarigama":("KusarigamaStartStance-Left","kusarigama_stance"),
      "Nunchaku":("NunchakuStartStance-Left","nunchaku_stance"),
      "Sai":("SaiStartStance-Left","sai_stance"),
      "TwoHanded":("TwoHandedStartStance-Left","two_hand_stance"),
    }
    source_moves=ET.parse(R/"source_data/config/animations/moves.xml").getroot()
    # 0x3346a78: leaf Velocity wins; otherwise the first inherited
    # template Velocity wins. Missing attributes default to zero.
    # An unresolved template must not be interpreted as an absent element.
    def source_move_velocity(move, templates):
        node=move.find("Velocity")
        if node is None:
            for name in filter(None,move.get("Template","").split("|")):
                if name not in templates:return None
                node=templates[name].find("Velocity")
                if node is not None:break
        attributes={} if node is None else dict(node.attrib)
        import math
        try:
            values=[float(attributes.get(k,"0")) for k in ("X","Y","Z","Ax","Ay","Az")]
        except ValueError:return None
        if not all(math.isfinite(v) for v in values):return None
        return {"velocity":values[:3],"acceleration":values[3:],"source_attributes":attributes}
    # Audit 11: the actual declarations are direct children of Templates,
    # including empty elements. Require uniqueness rather than confusing
    # a missing declaration with a valid empty template.
    source_templates={}
    for template in source_moves.findall("./Templates/Template"):
        name=template.get("Name")
        if not name or name in source_templates:raise ValueError("ambiguous original template")
        source_templates[name]=template
    # Regression on the actual loader precedence, including an unknown
    # earlier template, a zero default and an explicit leaf override.
    fixture=ET.fromstring('<Move Template="A|B"/>')
    empty=ET.fromstring('<Template/>')
    speed=ET.fromstring('<Template><Velocity X="3" Ay="-2"/></Template>')
    assert source_move_velocity(fixture,{"B":speed}) is None
    assert source_move_velocity(fixture,{"A":empty,"B":speed})["velocity"]==[3.,0.,0.]
    assert source_move_velocity(fixture,{"A":empty,"B":empty})["velocity"]==[0.,0.,0.]
    assert source_move_velocity(ET.fromstring('<Move Template="A"><Velocity Z="5"/></Move>'),{})["velocity"]==[0.,0.,5.]
    assert source_move_velocity(ET.fromstring('<Move><Velocity X="nan"/></Move>'),{}) is None
    catalog=load("analysis/bundle_catalog.json")
    available={obj["name"].lower() for row in catalog for obj in row.get("text_assets",[])}
    candidates={}
    for m in source_moves.iter("Move"):
        name=m.get("Name","");clip=Path(m.get("FileName","")).stem.lower()
        templates=m.get("Template","").split("|")
        if not name.endswith("-Left") or "ShopPeacefulStart" not in templates or clip not in available:continue
        if m.get("Labels") or m.get("Priority") not in ("10","11","12"):continue
        locks=m.find("Locks")
        if locks is None:continue
        weapons=[i for i in locks.iter("Item") if i.get("Type")=="Weapon"]
        if not weapons or any(set(i.attrib)!={"Type","SubType"} for i in weapons):continue
        if not any(x.get("Name")=="ShopWeapon" for x in locks.iter("Screen")):continue
        # Reject any extra item-specific or nonstandard lock rather than guess.
        if any(i.get("Type")!="Weapon" and (i.get("Type")!="Skeleton" or i.get("SubType")!="Skeleton") for i in locks.iter("Item")):continue
        for w in weapons:candidates.setdefault(w.get("SubType"),set()).add((name,clip))
    for subtype,choices in sorted(candidates.items()):
        if subtype and subtype not in entries and len(choices)==1:entries[subtype]=next(iter(choices))
    # Select only explicit shop-weapon TryOn rows with a finite AnimationEnd.
    # Preserve the existing magic/projectile controller and reject ambiguous
    # or item-specific locks rather than substituting a generic super attack.
    trials={}
    for m in source_moves.iter("Move"):
        name=m.get("Name","");clip=Path(m.get("FileName","")).stem.lower()
        if "ShopTryOn" not in m.get("Template","").split("|") or not name.startswith("Shop") or name.startswith("ShopMagic"):continue
        if clip not in available or m.get("Labels") or m.get("Priority")!="130":continue
        locks=m.find("Locks")
        if locks is None:continue
        weapons=[i for i in locks.iter("Item") if i.get("Type")=="Weapon"]
        if not weapons or any(set(i.attrib)!={"Type","SubType"} for i in weapons):continue
        if any(i.get("Type")!="Weapon" and (i.get("Type")!="Skeleton" or i.get("SubType")!="Skeleton") for i in locks.iter("Item")):continue
        if any(x.get("Name")!="ShopWeapon" for x in locks.iter("Screen")):continue
        if not any(x.get("Event")=="AnimationEnd" for x in m.findall("./Actions/TryOnEnd")):continue
        for w in weapons:trials.setdefault(w.get("SubType"),set()).add((name,clip))
    for subtype,choices in sorted(trials.items()):
        if subtype and len(choices)==1:entries["trial:"+subtype]=next(iter(choices))
    mine_asset=load("assets/data/shop_mine_geometry.json")
    mine_items=sorted(k for k,v in load("assets/equipment/items.json").items() if v.get("kind")=="Ranged" and v.get("subtype")=="Mine")
    save("assets/data/shop_mine_items.json",mine_items)
    if mine_asset:
        entries["ranged:Mine"]=("ShopRangedMinePlayer","shop_ranged_mine_player")
        entries["trial:ranged:Mine"]=("ShopRangedTryOnMinePlayer","mine_player")
    # Peaceful Shuriken/Skull and Chakram share the same verified
    # parent Animation alignment as Mine. Kunai has an additional
    # ShiftModelNode rule and must not be silently treated as identical.
    ranged_groups={"Light":{"parent":"ShopRangedLightPlayer","clip":"shop_ranged_light_player","child":"ShopRangedLightWeapon","track":"shop_ranged_light_weapon","subtypes":{"Shuriken","Skull"}},
                   "Chakram":{"parent":"ShopRangedChakramPlayer","clip":"shop_ranged_chakram_player","child":"ShopRangedChakramWeapon","track":"shop_ranged_chakram_weapon","subtypes":{"Chakram"}}}
    # Blaster peaceful preview has the same Animation-to-Animation align
    # as Light/Chakram, but a subtype-specific child effect.
    ranged_groups["Blaster"]={"parent":"ShopBlasterPlayer","clip":"shop_blaster_player",
        "child":"ShopBlasterWeapon","track":"shop_blaster_weapon","subtypes":{"Blaster","BlasterRed"}}
    # Shared peaceful route explicitly includes these four subtypes in XML.
    # This preview projects source poses; native ShiftModelNode seed parity
    # remains unverified, as for the TryOn routes.
    ranged_groups["KunaiShared"]={"parent":"ShopRangedKunaiPlayer","clip":"shop_ranged_kunai_player",
        "child":"ShopRangedKunaiWeapon","track":"shop_ranged_kunai_weapon",
        "subtypes":{"Kunai","KunaiOfWind","Needles","CircularSaw"},"shift_model_node":"Ranged-Node2_1"}
    # Discover additional peaceful missile families from actual source rows.
    # Only the already verified finite parent-Animation alignment is executable.
    # Keep every other route in an exact XML audit (including ShiftModelNode).
    ranged_route_audit={}
    all_moves=list(source_moves.iter("Move"))
    required_items=[{"Type":"Skeleton","Name":"SkeletonMissile"},{"CopyParentType":"Ranged","Type":"Weapon"}]
    reserved=set().union(*(g["subtypes"] for g in ranged_groups.values()),{"Mine"})
    discovered={}
    for m in all_moves:
        name=m.get("Name","");clip=Path(m.get("FileName","")).stem.lower()
        lock=m.find("Locks")
        if lock is None or not any(n.get("Name")=="ShopMissile" for n in lock.iter("Screen")):continue
        types={n.get("SubType") for n in lock.iter("Item") if n.get("Type")=="Ranged" and n.get("SubType")}
        if not types:continue
        templates=m.get("Template","").split("|")
        if not {"ShopPeacefulStart","ShopTryOn"}.intersection(templates):continue
        linked=[c for c in all_moves if any(n.get("Player")=="Parent" and n.get("Name")==name for n in c.findall(".//Conditions//CurrentAnimation"))]
        rec={"parent":ET.tostring(m,encoding="unicode"),"clip":clip,"catalog":clip in available,
             "subtypes":sorted(types),"children":[{"name":c.get("Name"),"clip":Path(c.get("FileName","")).stem.lower(),
             "xml":ET.tostring(c,encoding="unicode")} for c in linked],"status":"unresolved"}
        ranged_route_audit.setdefault(name,[]).append(rec)
        if "ShopPeacefulStart" not in templates or types & reserved:continue
        if clip not in available or m.get("MidFrames")!="2" or m.get("Labels"):continue
        if any(n.get("Type") not in ("Ranged","Skeleton") or set(n.attrib)!={"Type","SubType"} for n in lock.iter("Item")):continue
        if any(n.get("Type")=="Skeleton" and n.get("SubType")!="Skeleton" for n in lock.iter("Item")):continue
        if any(n.get("Name")!="ShopMissile" for n in lock.iter("Screen")):continue
        actions=m.findall("./Actions/CreatePlayer")
        if len(actions)!=1 or actions[0].get("Name") or [n.attrib for n in actions[0].findall("Item")]!=required_items:continue
        choices=[]
        for c in linked:
            track=Path(c.get("FileName","")).stem.lower()
            a=c.find("Align");p=c.find("./Align/Pivot");q=c.find("./Align/Position")
            if track not in available or c.get("MidFrames")!="2" or c.find("./Events/Birth") is None:continue
            if a is None or a.attrib!={"Axis":"X|Z"} or p is None or q is None or p.attrib!={"Object":"Animation"} or q.attrib!={"Player":"Parent","Object":"Animation"}:continue
            if not any(n.attrib=={"Player":"Parent","Name":name} for n in c.findall("./Conditions/CurrentAnimation")):continue
            if not any(n.attrib=={"Type":"Skeleton","SubType":"SkeletonMissile"} for n in c.findall("./Locks/Item")):continue
            if not any(n.attrib=={"Player":"Me","Event":"AnimationEnd"} for n in c.findall("./Actions/Delete")):continue
            # Strike callbacks are dormant in a peaceful preview: there is no
            # collision event. Do not reject an otherwise exact source child
            # merely because its combat lifecycle also has strike audio.
            def peaceful_child_action(n):
                if n.tag=="Delete":
                    return n.attrib in ({"Player":"Me","Event":"AnimationEnd"},{"Player":"Me","Event":"Strike"}) and not len(n)
                if n.tag=="RandomSound":
                    return n.attrib=={"Event":"Strike"} and len(n)>0 and all(
                        sound.tag=="Sound" and set(sound.attrib)=={"Name"} and sound.get("Name") and not len(sound)
                        for sound in n)
                return False
            if not all(peaceful_child_action(n) for n in c.findall("./Actions/*")):continue
            choices.append((c.get("Name"),track))
        if len(choices)!=1:continue
        child,track=choices[0]
        discovered.setdefault(name,[]).append(({"parent":name,"clip":clip,"child":child,"track":track,"subtypes":types},rec))
    # Do not let a new route silently override a known or ambiguous subtype.
    subtype_owners={}
    for name,rows in discovered.items():
        for g,_ in rows:
            for t in g["subtypes"]:subtype_owners.setdefault(t,set()).add(name)
    for name,rows in sorted(discovered.items()):
        if len(rows)!=1:continue
        g,rec=rows[0]
        if any(len(subtype_owners[t])!=1 for t in g["subtypes"]):continue
        ranged_groups[name]=g;rec["status"]="eligible_exact_alignment"
    for group,g in ranged_groups.items():entries["ranged:"+group]=(g["parent"],g["clip"])
    # Preserve the source inventory even when no new route passes validation.
    save("assets/data/shop_ranged_source_audit.json",ranged_route_audit)
    print("RF_SHOP_RANGED_SOURCE",json.dumps(ranged_route_audit,ensure_ascii=True))
    # Import all available source-authored ranged TryOn parent routes,
    # including item-specific locks and incomplete child routes.
    unlocked_items=load("assets/equipment/items.json")
    unlocked_trials={}
    for m in all_moves:
        if "ShopTryOn" not in m.get("Template","").split("|"):continue
        name=m.get("Name","");clip=Path(m.get("FileName","")).stem.lower()
        if not name or clip not in available:continue
        locks=m.find("Locks")
        if locks is None:continue
        screens={x.get("Name") for x in locks.iter("Screen")}
        for item_id,item in unlocked_items.items():
            kind=item.get("kind")
            if kind not in ("Ranged","Weapon"):continue
            if (kind=="Ranged" and "ShopMissile" not in screens) or (kind=="Weapon" and "ShopWeapon" not in screens):continue
            matches=[x for x in locks.iter("Item") if x.get("Type")==kind and
                     (x.get("Name")==item_id or (not x.get("Name") and x.get("SubType")==item.get("subtype") and x.get("SubType")))]
            if not matches:continue
            score=(max(int(x.get("Name")==item_id) for x in matches),int(m.get("Priority","0")) if m.get("Priority","0").isdigit() else 0)
            previous=unlocked_trials.get(item_id)
            if previous is None or score>previous[0]:
                unlocked_trials[item_id]=(score,name,clip,kind)
    def unlocked_ranged_key(name,clip,subtype):
        suffix=":"+subtype if name=="ShopRangedTryOnHeavyPlayer" else ""
        return "trial:ranged:source:"+name+":"+clip+suffix
    for item_id,(score,name,clip,kind) in unlocked_trials.items():
        if kind=="Ranged":entries[unlocked_ranged_key(name,clip,unlocked_items[item_id].get("subtype") or "")]=(name,clip)
        elif not score[0]:
            subtype=unlocked_items[item_id].get("subtype")
            if subtype:entries.setdefault("trial:"+subtype,(name,clip))
    wanted={name for _,name in entries.values()}|{"shogun_wakidzashi","glaivebow_super_slash_arrow_start","glaivebow_super_slash_arrow_middle","kunai_fly","fire_sticks_maigc","shop_ranged_mine_weapon","mine_start"}|{g["track"] for g in ranged_groups.values()}
    # Retain exact parent and child payloads for all targeted shop routes,
    # including named children, ShiftModelNode and mixed-clock successors.
    # This is intentionally separate from the playable spec map.
    pending_parents={"ShopRangedKunaiPlayer","ShopRangedTryOnKunaiPlayer",
                     "ShopRangedTryOnNeedlesPlayer","ShopRangedTryOnCircularSawPlayer","ShopRangedTryOnBlaster",
                     "ShopRangedTryOnShurikenPlayer","ShopRangedTryOnHeavyPlayer"}
    pending_moves={}
    for m in all_moves:
        if m.get("Name") in pending_parents:
            pending_moves.setdefault(m.get("Name"),[]).append(m)
    # Traverse exact CurrentAnimation references; include successor stages
    # without inferring an edge from a similar filename.
    frontier=set(pending_moves)
    while frontier:
        nxt=set()
        for m in all_moves:
            name=m.get("Name","")
            if not name or name in pending_moves:continue
            if any(n.get("Name") in frontier for n in m.findall(".//Conditions//CurrentAnimation")):
                # A child or successor must be an actual missile skeleton.
                if not any(n.get("Type")=="Skeleton" and n.get("SubType")=="SkeletonMissile" for n in m.findall("./Locks//Item")):continue
                nxt.add(name)
        for m in all_moves:
            if m.get("Name") in nxt:pending_moves.setdefault(m.get("Name"),[]).append(m)
        frontier=nxt
    # Ordinary blaster has its own explicit TryOn parent. The red variant
    # is not admitted under a different subtype's lock.
    entries["trial:ranged:Blaster"]=("ShopRangedTryOnBlaster","ranged_blaster_player")
    entries["trial:ranged:Kunai"]=("ShopRangedTryOnKunaiPlayer","ranged_light_player")
    entries["trial:ranged:KunaiOfWind"]=("ShopRangedTryOnKunaiPlayer","ranged_light_player")
    entries["trial:ranged:Needles"]=("ShopRangedTryOnNeedlesPlayer","ranged_light_player")
    entries["trial:ranged:CircularSaw"]=("ShopRangedTryOnCircularSawPlayer","ranged_circular_saw_player")
    pending_clips={Path(m.get("FileName","")).stem.lower() for rows in pending_moves.values() for m in rows}
    wanted|=pending_clips-{""}
    # June's authored idle continuations are shared by combat and fitting.
    wanted|={"june_start","june_start_idle","june_mainidle","june_h"}
    sources={}
    for row in catalog:
        for obj in row.get("text_assets",[]):
            k=obj["name"].lower()
            if k in wanted:sources.setdefault(row["name"],{}).setdefault(k,[]).append(obj)
    payloads={}; rejected=[]; variants={}; conflicts={}
    if apk.is_file():
        sys.path.insert(0,str(R/"tools"))
        try:
            from probe import unpack
            from serial import objects
            from import_apk import text
            with zipfile.ZipFile(apk) as z:
                for bundle,want in sorted(sources.items()):
                    if bundle not in z.namelist():continue
                    try:
                        data=z.read(bundle)
                        for cab,raw in (unpack(data) if data.startswith(b"UnityFS\0") else [(b"",data)]):
                            if len(raw)<48 or struct.unpack_from(">I",raw,8)[0]!=22:continue
                            for pid,cl,obj in objects(raw):
                                if cl!=49:continue
                                name,b=text(obj);k=name.lower()
                                if k not in want:continue
                                if not any(len(b)==spec["bytes"] and b[:12].hex()==spec["magic"] for spec in want[k]):continue
                                # Resolve duplicates per clip, without aborting unrelated imports.
                                digest=sha(b)
                                row=variants.setdefault(k,{}).setdefault(digest,{"payload":b,"bundles":[]})
                                if bundle not in row["bundles"]:row["bundles"].append(bundle)
                    except (ValueError,AssertionError,KeyError,IndexError,struct.error) as e:
                        rejected.append([bundle,str(e)])
        finally:sys.path.pop(0)
    # Run 460 verified this exact shop clip in its 2..74 source frame
    # window. The raid variant is not interchangeable with that clip.
    pinned={"giant_sword_super_slash":(
        "a0e20f8dcac361fb2123aed1f70b3021c129f1a69ad44a31287f437a2fd77c6a",
        "assets/sfml_data/gamedata/bundles/ADDITIONAL/ANIMATIONS_OLD")}
    for k,choices in sorted(variants.items()):
        selected=None
        if k in pinned:
            digest,bundle=pinned[k]
            if digest in choices and bundle in choices[digest]["bundles"]:
                selected=(choices[digest]["payload"],bundle)
        elif len(choices)==1:
            row=next(iter(choices.values()))
            selected=(row["payload"],row["bundles"][-1])
        if selected is not None:payloads[k]=selected
        if len(choices)>1 or selected is None or k in pinned:
            conflicts[k]={"candidates":[{"sha256":digest,"bytes":len(row["payload"]),"bundles":row["bundles"]}
                for digest,row in sorted(choices.items())],
                "selected_sha256":sha(selected[0]) if selected else None,
                "selected_bundle":selected[1] if selected else None}
        if selected is None:rejected.append([k,"ambiguous or unverified source payload"])
    missing_payloads={}
    for family,(move,k) in entries.items():
        if k in payloads:continue
        missing_payloads[family]={"move":move,"clip":k,
            "source_rows":[{"pack":m.get("PackName"),"template":m.get("Template"),
                            "first":m.get("FirstFrame"),"end":m.get("EndFrame")}
                for m in source_moves.iter("Move") if m.get("Name")==move],
            "catalog_bundles":[bundle for bundle,want in sorted(sources.items()) if k in want]}
    payload_audit={"conflicts":conflicts,"missing":missing_payloads}
    save("assets/data/shop_payload_audit.json",payload_audit)
    report["shop_payload_audit"]=payload_audit
    print("RF_SHOP_PAYLOAD_AUDIT",json.dumps(payload_audit,ensure_ascii=True))
    # Missing or structurally invalid originals must never turn into a guessed clip.
    idx=load("assets/equipment/motion_index.json")
    blob=bytearray((R/"assets/equipment/motion.bin").read_bytes())
    specs={}; written={}; depth={}; child_tracks={}; shop_root_tracks={}
    for k in ("shogun_wakidzashi","glaivebow_super_slash_arrow_start","glaivebow_super_slash_arrow_middle","kunai_fly","fire_sticks_maigc","shop_ranged_mine_weapon","mine_start",*(g["track"] for g in ranged_groups.values())):
        if k not in payloads:continue
        b,bundle=payloads[k]
        try:
            count,=struct.unpack_from("<I",b);assert 0<count<5000
            offset=4;track=[]
            for _ in range(count):
                flag,n=struct.unpack_from("<BI",b,offset);offset+=5
                assert flag in range(6) and n==4 and offset+n*12<=len(b)
                pts=list(struct.iter_unpack("<fff",b[offset:offset+n*12]));offset+=n*12
                assert all(math.isfinite(v) and abs(v)<100000 for p in pts for v in p)
                track.append(pts)
            assert offset==len(b) or b[offset:]==b"\x01"
            child_tracks[k]={"points":track,"sha256":sha(b),"source_bundle":bundle}
        except (ValueError,AssertionError,struct.error) as e:
            rejected.append([k,"invalid child payload: "+str(e)])
    # Decode original tracks without flattening Z, discarding flags or
    # forcing a different MidFrames clock. No source track becomes playable
    # until all child names, locks, alignment and lifetime are resolved.
    pending_tracks={};pending_failures={}
    for k in sorted(pending_clips-{""}):
        if k not in payloads:
            pending_failures[k]="ambiguous or missing original payload";continue
        b,bundle=payloads[k]
        try:
            count,=struct.unpack_from("<I",b);assert 0<count<5000
            offset=4;poses=[];flags=[]
            for _ in range(count):
                flag,n=struct.unpack_from("<BI",b,offset);offset+=5
                assert flag in range(6) and 0<n<=256 and offset+n*12<=len(b)
                pts=list(struct.iter_unpack("<fff",b[offset:offset+n*12]));offset+=n*12
                assert all(math.isfinite(v) and abs(v)<100000 for p in pts for v in p)
                poses.append(pts);flags.append(flag)
            assert offset==len(b) or b[offset:]==b"\x01"
            assert len({len(p) for p in poses})==1
            pending_tracks[k]={"points":poses,"flags":flags,"sha256":sha(b),"bundle":bundle,
                               "frames":count,"nodes":len(poses[0])}
        except (ValueError,AssertionError,struct.error) as e:
            pending_failures[k]="invalid original payload: "+str(e)
    pending_routes={}
    for name,rows in sorted(pending_moves.items()):
        records=[]
        for m in rows:
            k=Path(m.get("FileName","")).stem.lower();track=pending_tracks.get(k)
            first=int(m.get("FirstFrame","1"));end=int(m.get("EndFrame","0")) or (track["frames"] if track else 0)
            valid=bool(track and 0<first<=end<=track["frames"])
            records.append({"clip":k,"first":first,"end":end,"mid_frames":int(m.get("MidFrames","0")),
                            "frame_window_valid":valid,"xml":ET.tostring(m,encoding="unicode"),
                            "shift_model_node":m.find("Align").get("ShiftModelNode") if m.find("Align") is not None else None,
                            "creates":[{"attributes":a.attrib,"items":[i.attrib for i in a.findall("Item")]} for a in m.findall("./Actions/CreatePlayer")]})
        pending_routes[name]=records
    # Full source poses remain in the diagnostic output, not the APK.
    save("analysis/shop_ranged_pending_tracks.json",pending_tracks)
    save("assets/data/shop_ranged_pending_routes.json",pending_routes)
    pending_summary={"tracks":{k:{a:v[a] for a in ("sha256","bundle","frames","nodes")} for k,v in pending_tracks.items()},
                     "missing":pending_failures,"routes":pending_routes}
    report["shop_ranged_pending_sources"]={"tracks":len(pending_tracks),"missing":pending_failures,"routes":len(pending_routes)}
    print("RF_SHOP_RANGED_PENDING",json.dumps(pending_summary,ensure_ascii=True))
    # Geometry is imported from the original child XML, not a held weapon.
    child_models={};missile_nodes={};ranged_items={};ranged_rejected={};pending_model_items={};pending_model_rejected={}
    pending_model_types={"Kunai","KunaiOfWind","Needles","CircularSaw","Blaster","BlasterRed","Shuriken","Chakram","Skull"}
    axe_geometry_audit={}
    beast_preview_input={}
    beast_candidate_key="ShopRangedBeastAxesDeformable"
    def recover_axe_geometry(root,base,g,target,audit):
        # Resolve named original LCC graphs without assuming XML declaration
        # order. Only complete original triangle/edge sets are accepted.
        import copy
        rig=list(base.find("Nodes"));nodes=list(root.find("Nodes"))
        names=[n.tag for n in rig];by_name={n.tag:n for n in nodes}
        audit["rig"]=names;audit["nodes"]=[{"name":n.tag,"attributes":dict(n.attrib)} for n in nodes]
        audit["figures"]=[dict(f.attrib) for f in root.find("Figures")]
        audit["edges"]=[{"name":e.tag,"attributes":dict(e.attrib)} for e in root.find("Edges")]
        # Preserve the physical cloth graph separately from the rigid mesh.
        cloth={n.tag:dict(n.attrib) for n in nodes if n.get("Type")=="Node" and n.get("Cloth")=="1"}
        if cloth:
            cloth_figures=[dict(f.attrib) for f in root.find("Figures") if any(f.get("Node"+str(i)) in cloth for i in (1,2,3))]
            cloth_edges=[{"name":e.tag,"attributes":dict(e.attrib)} for e in root.find("Edges") if e.get("Node1") in cloth or e.get("Node2") in cloth]
            anchors=sorted({e["attributes"][k] for e in cloth_edges for k in ("Node1","Node2") if e["attributes"][k] not in cloth})
            if any(name not in by_name or by_name[name].get("Type")!="MacroNode" for name in anchors):raise ValueError("unresolved cloth attachment")
            if any(not all(math.isfinite(float(n[k])) for k in ("X","Y","Z","Mass")) for n in cloth.values()):raise ValueError("invalid cloth node")
            if any(not all(math.isfinite(float(e["attributes"][k])) for k in ("Length","Force")) for e in cloth_edges):raise ValueError("invalid cloth constraint")
            # Stable local slots follow XML declaration order; this is not
            # evidence of the original combined native node list ordering.
            local_order=[n.tag for n in nodes if n.tag in cloth or n.tag in anchors]
            if len(local_order)!=len(cloth)+len(anchors):raise ValueError("ambiguous cloth graph slots")
            slots={name:i for i,name in enumerate(local_order)}
            attachment_terms={}
            for name in anchors:
                n=by_name[name];count=int(n.attrib["NodesCount"])
                if not 0<count<=256:raise ValueError("invalid cloth attachment terms")
                terms=[]
                for i in range(1,count+1):
                    child=n.attrib["ChildNode"+str(i)];weight=float(n.attrib["LCC"+str(i)])
                    if child not in names or not math.isfinite(weight):raise ValueError("unresolved missile attachment channel")
                    terms.append([names.index(child),weight])
                attachment_terms[name]=terms
            indexed_edges=[]
            for e in cloth_edges:
                a=e["attributes"]
                if a["Node1"] not in slots or a["Node2"] not in slots:raise ValueError("unresolved cloth edge endpoint")
                length=float(a["Length"])
                if length<=0 or a["Node1"]==a["Node2"]:raise ValueError("invalid cloth edge topology")
                indexed_edges.append([slots[a["Node1"]],slots[a["Node2"]]])
            indexed_figures=[]
            for f in cloth_figures:
                if f.get("Type")!="Triangle" or any(f.get("Node"+str(i)) not in slots for i in (1,2,3)):raise ValueError("unresolved cloth triangle")
                indexed_figures.append([slots[f["Node"+str(i)]] for i in (1,2,3)])
            audit["cloth_graph"]={"nodes":cloth,"figures":cloth_figures,"edges":cloth_edges,"anchors":{n:dict(by_name[n].attrib) for n in anchors},"runtime_bound":False,
                "binding":{"rig_order":names,"local_order":local_order,"anchor_terms":attachment_terms,
                           "edge_slots":indexed_edges,"figure_slots":indexed_figures,"native_order_verified":False}}
        if len(set(names))!=4 or len(by_name)!=len(nodes) or set(names)&set(by_name):raise ValueError("ambiguous axe source nodes")
        memo={name:{i:1.} for i,name in enumerate(names)}
        visiting=set()
        def resolve(name):
            if name in memo:return memo[name]
            if name in visiting:raise ValueError("cyclic axe LCC "+name)
            n=by_name.get(name)
            if n is None or n.get("Type")!="MacroNode":raise ValueError("unresolved axe source node "+str(name))
            visiting.add(name)
            try:
                count=int(n.get("NodesCount","0"))
                if not 0<count<=256:raise ValueError("invalid axe LCC count")
                weights={}
                for i in range(1,count+1):
                    w=float(n.attrib["LCC"+str(i)])
                    for j,v in resolve(n.attrib["ChildNode"+str(i)]).items():weights[j]=weights.get(j,0.)+w*v
                weights={j:w for j,w in weights.items() if w!=0.}
                if not weights or not all(math.isfinite(w) for w in weights.values()):raise ValueError("invalid axe weights")
                memo[name]=weights
                return weights
            finally:visiting.remove(name)
        if not isinstance(g,dict):raise ValueError("original geometry metadata unavailable")
        out=copy.deepcopy(g);out.update(vertices=[],triangles=[],capsules=[],edges={})
        indices={}
        def index(name):
            weights=resolve(name)
            if name not in indices:
                indices[name]=len(out["vertices"]);out["vertices"].append(sorted(weights.items()))
            return indices[name]
        # Keep the original rigid converter and validate the source figure
        # order independently. Beast Axes has an additional local cloth graph;
        # its indices are renderer adapter slots, not native frame indices.
        if cloth and root.find("Nodes") is not None and audit.get("model")=="mdl_ranged_beast_axes":
            source_figures=list(root.find("Figures"))
            cloth_indices=[i for i,f in enumerate(source_figures) if any(f.get("Node"+str(k)) in cloth for k in (1,2,3))]
            if target!=214 or cloth_indices!=list(range(206,214)) or len(g["triangles"])!=206 or g["capsules"]:
                raise ValueError("unexpected Beast Axes rigid/cloth split")
            # Verify the original rigid triangle sequence before appending.
            for figure in source_figures[:206]:
                if figure.get("Type")!="Triangle":raise ValueError("unexpected rigid figure")
                out["triangles"].append([index(figure.attrib["Node"+str(i)]) for i in (1,2,3)])
            def canonical(model,tri):
                return tuple(tuple(sorted((j,round(w,8)) for j,w in model["vertices"][i] if w!=0)) for i in tri)
            if [canonical(g,t) for t in g["triangles"]]!=[canonical(out,t) for t in out["triangles"]]:
                raise ValueError("Beast Axes rigid source sequence differs")
            # The legacy converter's edge map is not the complete source
            # constraint inventory. Rebuild the two rigid edges from XML
            # before appending the 99 ordered cloth constraints.
            cloth_names={e["name"] for e in cloth_edges}
            rigid_constraints=[]
            for edge in root.find("Edges"):
                if edge.get("Type")!="Edge":raise ValueError("invalid Beast Axes source edge")
                if edge.tag in cloth_names:continue
                endpoints=[index(edge.attrib["Node1"]),index(edge.attrib["Node2"])]
                # The original contains two RANGED-Edge1 records with the
                # same endpoints and different Force. Preserve both records
                # in the physical inventory, but one named render edge.
                if edge.tag in out["edges"] and out["edges"][edge.tag]!=endpoints:
                    raise ValueError("conflicting Beast Axes named render edge")
                out["edges"][edge.tag]=endpoints
                rigid_constraints.append({"name":edge.tag,"attributes":dict(edge.attrib)})
            if len(rigid_constraints)!=2 or len(out["edges"])!=1 or len(cloth_edges)!=99:
                raise ValueError("unexpected Beast Axes edge split")
            if [r["name"] for r in rigid_constraints]!=["RANGED-Edge1"]*2 or rigid_constraints[0]["attributes"]["Force"]==rigid_constraints[1]["attributes"]["Force"]:
                raise ValueError("unexpected Beast Axes duplicate source constraint")
            audit["rigid_constraints"]=rigid_constraints
            candidate=out
            offset=len(candidate["vertices"])
            candidate["vertices"].extend([[[4+i,1.]] for i in range(len(local_order))])
            candidate["triangles"].extend([[offset+i for i in slots3] for slots3 in indexed_figures])
            for edge,slots2 in zip(cloth_edges,indexed_edges):
                candidate["edges"][edge["name"]]=[offset+i for i in slots2]
            candidate["total"]=len(candidate["triangles"])
            if candidate["total"]!=target or set(candidate["edges"])!={e.tag for e in root.find("Edges")}:
                raise ValueError("incomplete Beast Axes candidate geometry: figures="+str(candidate["total"])+", edges="+str(len(candidate["edges"])))
            audit["edge_split"]={"rigid":2,"cloth":99,"total":101,"unique_render_edges":len(candidate["edges"])}
            if len(candidate["edges"])!=100:raise ValueError("unexpected Beast Axes named render edge count")
            child_models[beast_candidate_key]=candidate
            rest=[[float(n.attrib[k]) for k in ("X","Y","Z")] for n in rig]+[[float(by_name[n].attrib[k]) for k in ("X","Y","Z")] for n in local_order]
            if not all(math.isfinite(v) for p in rest for v in p):raise ValueError("invalid Beast Axes rest pose")
            # Native XML constructor 0x31fde38/0x31fe06c negates Y;
            # 0x3320af0 copies the same local XYZ into fields 38 and 40.
            # These are local constructor seeds, not post-alignment poses.
            seeds={n:{"field38":[float(cloth[n]["X"]),-float(cloth[n]["Y"]),float(cloth[n]["Z"])],
                      "field40":[float(cloth[n]["X"]),-float(cloth[n]["Y"]),float(cloth[n]["Z"])]} for n in cloth}
            beast_preview_input.update({"rest_xyz":rest,"constructor_local_seeds":seeds,"rig_order":names,"local_order":local_order,"model_key":beast_candidate_key,
                "source_sha256":audit["source_sha256"],"runtime_seed_verified":False})
            audit["deformable_candidate"]={"figures":target,"rigid_figures":206,"cloth_figures":8,"channels":14,"runtime_bound":False}
            raise ValueError("full named Beast Axes mesh recovered; native seed and runtime state not verified")
        for figure in root.find("Figures"):
            if figure.get("Type")!="Triangle":raise ValueError("unsupported axe figure "+figure.tag)
            out["triangles"].append([index(figure.attrib["Node"+str(i)]) for i in (1,2,3)])
        for edge in root.find("Edges"):
            if edge.get("Type")!="Edge" or edge.tag in out["edges"]:raise ValueError("unsupported axe edge")
            out["edges"][edge.tag]=[index(edge.attrib["Node1"]),index(edge.attrib["Node2"])]
        out["total"]=len(out["triangles"])
        if out["total"]!=target or not target:raise ValueError("axe figure count mismatch")
        # Require all prior successfully decoded figures and edges to agree.
        from collections import Counter
        def v(model,i):return tuple(sorted((j,round(w,8)) for j,w in model["vertices"][i] if w!=0))
        def tris(model):return Counter(tuple(v(model,i) for i in t) for t in model["triangles"])
        if g["capsules"] or tris(g)-tris(out) or any(tuple(v(g,i) for i in edge)!=tuple(v(out,i) for i in out["edges"].get(key,[])) for key,edge in g["edges"].items()):
            raise ValueError("axe recovery differs from existing decoded figures")
        return out
    sys.path.insert(0,str(R/"tools"))
    try:
        from import_equipment import geometry as convert_geometry
        for key,model,skel in (
            ("ShogunWakidzashi","mdl_skeleton_shogun_wakidzashi","mdl_skeleton_shogun_wakidzashi"),
            ("GlaivebowArrow","mdl_weapon_glaivebow_arrow","mdl_skeleton_missile")):
            p=R/"source_data/equipment"/(model+".xml")
            q=R/"source_data/equipment"/(skel+".xml")
            if not p.is_file() or not q.is_file():continue
            base=ET.parse(q).getroot()
            for node in list(base.find("Nodes")):
                if node.get("Type")!="Node":base.find("Nodes").remove(node)
            if len(base.find("Nodes"))!=4:continue
            if key=="GlaivebowArrow":missile_nodes={n.tag:i for i,n in enumerate(base.find("Nodes"))}
            g=convert_geometry(p.read_bytes(),base)
            if len(g["triangles"])+len(g["capsules"])!=g["total"] or not g["total"]:continue
            if any(j>=4 for vertex in g["vertices"] for j,w in vertex):continue
            child_models[key]=g
        # Resolve CopyParentType=Ranged using the selected item's actual
        # model and its original four-node missile rig, not a held sprite.
        for item_id,item in sorted(load("assets/equipment/items.json").items()):
            if item.get("kind")!="Ranged":continue
            group=next((k for k,g in ranged_groups.items() if item.get("subtype") in g["subtypes"]),None)
            pending=item.get("subtype") in pending_model_types
            if group is None and not pending:continue
            name=item.get("model","")
            model_key="ShopRanged:"+name
            try:
                if not name or not item.get("renderable"):raise ValueError("no source visual model")
                if model_key not in child_models:
                    p=R/"source_data/equipment"/(name+".xml")
                    base=ET.parse(R/"source_data/equipment/mdl_skeleton_missile.xml").getroot()
                    for node in list(base.find("Nodes")):
                        if node.get("Type")!="Node":base.find("Nodes").remove(node)
                    if len(base.find("Nodes"))!=4:raise ValueError("invalid missile rig")
                    g=convert_geometry(p.read_bytes(),base)
                    if item_id in ("RANGED_BEAST_AXES","RANGED_SUPER_AXES"):
                        audit=axe_geometry_audit.setdefault(item_id,{"model":name,"source_sha256":sha(p.read_bytes()),"expected":item["total_figures"]})
                        audit["converter"]={"total":g.get("total"),"triangles":len(g.get("triangles",[])),"capsules":len(g.get("capsules",[]))} if isinstance(g,dict) else None
                        if not g or g["total"]!=item["total_figures"] or len(g["triangles"])+len(g["capsules"])!=g["total"]:
                            g=recover_axe_geometry(ET.parse(p).getroot(),base,g,item["total_figures"],audit)
                            audit["method"]="original_named_lcc"
                        else:audit["method"]="original_converter"
                    if not g or g["total"]!=item["total_figures"] or len(g["triangles"])+len(g["capsules"])!=g["total"] or not g["total"]:raise ValueError("incomplete original missile geometry")
                    if any(j>=4 for vertex in g["vertices"] for j,w in vertex):raise ValueError("non-missile vertex channel")
                    child_models[model_key]=g
                if item_id in axe_geometry_audit:axe_geometry_audit[item_id]["accepted"]=True
                if group is not None:ranged_items[item_id]={"group":group,"model":model_key,"subtype":item.get("subtype")}
                if pending:pending_model_items[item_id]={"model":model_key,"subtype":item.get("subtype"),"source":name,"figures":child_models[model_key]["total"]}
            except (OSError,ValueError,TypeError,KeyError,IndexError,AttributeError,AssertionError) as e:
                if item_id in ("RANGED_BEAST_AXES","RANGED_SUPER_AXES"):
                    axe_geometry_audit.setdefault(item_id,{"model":name}).update(accepted=False,reason=str(e))
                if group is not None:ranged_rejected[item_id]=str(e)
                if pending:pending_model_rejected[item_id]=str(e)
    finally:sys.path.pop(0)
    # Retain exact selected-item meshes for the pending named child routes.
    # A model import alone is not evidence that ShiftModelNode is solved.
    save("assets/data/shop_ranged_axe_geometry_audit.json",axe_geometry_audit)
    save("assets/data/shop_ranged_cloth_graphs.json",{key:row["cloth_graph"] for key,row in axe_geometry_audit.items() if "cloth_graph" in row})
    print("RF_SHOP_RANGED_AXE_GEOMETRY",json.dumps(axe_geometry_audit,ensure_ascii=True))
    save("assets/data/shop_ranged_pending_models.json",pending_model_items)
    report["shop_ranged_pending_models"]={"bound_geometry":pending_model_items,"rejected":pending_model_rejected}
    print("RF_SHOP_RANGED_PENDING_MODELS",json.dumps(report["shop_ranged_pending_models"],ensure_ascii=True))
    if mine_asset:child_models["ShopRangedMineWeapon"]=mine_asset["geometry"]
    save("assets/data/shop_child_geometry.json",child_models)
    save("assets/data/shop_child_tracks.json",child_tracks)
    report["shop_child_assets"]={"models":{k:v["total"] for k,v in child_models.items()},"tracks":{k:{"frames":len(v["points"]),"sha256":v["sha256"]} for k,v in child_tracks.items()}}

    # Compile source flight stages into a typed, independently timed bank.
    # Start alignment is deliberately external: no inferred ShiftModelNode
    # displacement is baked into the decoded flight pose.
    flight_bank={};flight_rejected={}
    flight_pairs={"KunaiFly":"RangedKunaiWeapon","NeedlesFlyUp":"RangedNeedlesWeaponUp",
        "NeedlesFlyMiddle":"RangedNeedlesWeaponMiddle","NeedlesFlyDown":"RangedNeedlesWeaponDown",
        "CircularSawFly":"RangedCircularSawWeapon","KunaiOfWindFly":"RangedKunaiOfWindWeapon"}
    # Discover exact successor names from the original conditions; never
    # infer a flight by its filename or reuse the kunai velocity.
    extra_flights={}
    for previous,subtype in (("RangedShurikenWeapon","Shuriken"),("RangedHeavyWeapon","Chakram"),("RangedHeavyWeapon","Skull")):
        choices=[]
        for fly,rows in pending_moves.items():
            if len(rows)!=1:continue
            m=rows[0]
            names={n.get("Name") for n in m.findall(".//Conditions//CurrentAnimation") if n.get("Player","Me")=="Me"}
            if names=={fly,previous} and fly!=previous and m.find("./Events/AnimationEnd") is not None and m.find("Velocity") is not None:
                locks=[n for n in m.findall("./Locks//Item") if n.get("Type")=="Weapon"]
                if previous=="RangedHeavyWeapon" and [n.attrib for n in locks]!=[{"Type":"Weapon","SubType":subtype}]:continue
                if previous=="RangedShurikenWeapon" and locks and [n.attrib for n in locks]!=[{"Type":"Weapon","SubType":subtype}]:continue
                choices.append(fly)
        if len(choices)==1:
            extra_flights[subtype]=choices[0];flight_pairs[choices[0]]=previous
    for fly,previous in flight_pairs.items():
        try:
            rows=pending_moves.get(fly,[])
            if len(rows)!=1:raise ValueError("ambiguous flight row")
            m=rows[0];track=Path(m.get("FileName","")).stem.lower()
            raw=pending_tracks[track]
            if raw["nodes"]!=4:raise ValueError("non-four-node source rig")
            names={n.get("Name") for n in m.findall(".//Conditions//CurrentAnimation") if n.get("Player","Me")=="Me"}
            if names!={fly,previous} or m.find("./Events/AnimationEnd") is None:raise ValueError("wrong transition")
            a=m.find("Align");p=m.find("./Align/Pivot");q=m.find("./Align/Position")
            if a is None or a.get("Axis")!="X|Y|Z" or p is None or q is None or p.attrib!={"Object":"Nodes","Part":"Ranged-Node2_1"} or q.get("Player")!="Me" or q.get("Object")!="Nodes" or q.get("Part")!="Ranged-Node2_1":raise ValueError("unsupported flight alignment")
            if set(a.attrib)-{"Axis","ShiftModelNode"} or set(q.attrib)-{"Player","Object","Part","ShiftY"}:raise ValueError("unsupported alignment attribute")
            v=m.find("Velocity")
            if v is None or set(v.attrib)-{"X","Y","Z"}:raise ValueError("unsupported velocity")
            vel=[float(v.get(axis,"0")) for axis in "XYZ"]
            rot=m.find("Rotation");angle=0.
            if rot is not None:
                rp=rot.find("Position")
                if rp is None or rp.attrib!={"Player":"Me","Object":"Nodes","Part":"Ranged-Node2_1"}:raise ValueError("unsupported rotation pivot")
                angle=float(rot.get("Angle"))
            first=int(m.get("FirstFrame","1"));end=int(m.get("EndFrame","0")) or raw["frames"];mid=int(m.get("MidFrames","0"))
            anchor=missile_nodes["Ranged-Node2_1"];shift_y=float(q.get("ShiftY","0"))
            if not (0<first<=end<=raw["frames"] and mid>0 and all(math.isfinite(x) for x in vel+[angle,shift_y])):raise ValueError("invalid flight window")
            flight_bank[fly]={"previous":previous,"clip":track,"first":first,"end":end,"mid_frames":mid,
                "anchor":anchor,"velocity":vel,"angle":angle,"shift_y":shift_y,
                "shift_model_node":a.get("ShiftModelNode"),"points":raw["points"][first-1:end],"sha256":raw["sha256"]}
        except (ValueError,TypeError,KeyError,IndexError) as e:
            flight_rejected[fly]=str(e)
    # Preserve all 69 channels of the two wind-kunai stages. Never slice the
    # data to the ordinary missile's four channels without a source node map.
    wind_tracks={}
    for move_name in ("RangedKunaiOfWindWeapon","KunaiOfWindFly"):
        options=pending_moves.get(move_name,[])
        if len(options)!=1:continue
        m=options[0];track=Path(m.get("FileName","")).stem.lower();raw=pending_tracks.get(track)
        if not raw or raw["nodes"]!=69:continue
        first=int(m.get("FirstFrame","1"));end=int(m.get("EndFrame","0")) or raw["frames"]
        mid=int(m.get("MidFrames","0"))
        if not 0<first<=end<=raw["frames"] or mid<=0:continue
        wind_tracks[move_name]={"clip":track,"first":first,"end":end,"mid_frames":mid,
            "nodes":raw["nodes"],"points":raw["points"][first-1:end],"flags":raw["flags"][first-1:end],
            "sha256":raw["sha256"]}
    save("assets/data/shop_wind_kunai_tracks.json",wind_tracks)
    # Locate named model channels in the actual equipment XML, including
    # macro-node children and every candidate skeleton with 69 entries.
    wind_model_path=R/"source_data/equipment/mdl_ranged_kunai_of_wind.xml"
    wind_model_nodes=[]
    if wind_model_path.is_file():
        model=ET.parse(wind_model_path).getroot()
        wind_model_nodes=[{"name":n.tag,"attributes":dict(n.attrib)} for n in model.findall("./Nodes/*")
                          if n.get("Type") in ("Node","MacroNode") or n.tag.startswith("Ranged-Node")]
    wind_rigs={}
    for path in sorted((R/"source_data/equipment").glob("mdl_skeleton*.xml")):
        tree=ET.parse(path).getroot()
        named=[n.tag for n in tree.findall("./Nodes/*") if n.get("Type") in ("Node","MacroNode")]
        if len(named) in (4,67,69) or "wind" in path.stem.lower():
            wind_rigs[path.stem]={"count":len(named),"names":named}
    # The source model contributes 65 MacroNodes to the four physical
    # missile nodes. Verify candidate serialization orders numerically, not
    # just by matching the total count. LCC predicts the rest affine
    # relationship; animated deformation may violate it, so a failed check
    # is diagnostic only and never authorizes a fallback channel order.
    from itertools import permutations
    wind_map={"physical_nodes":[],"macro_nodes":[],"candidates":[],
              "validated_candidate":None,"runtime_mapping_verified":False}
    physical=wind_rigs.get("mdl_skeleton_missile",{}).get("names",[])
    macros=wind_model_nodes
    wind_map["physical_nodes"]=physical
    wind_map["macro_nodes"]=[n["name"] for n in macros]
    # Native 0x31fde38 appends a macro to a separate list and to the
    # general node list. The serialized name permutation is not proved.
    wind_map["native_order_candidate"]={
        "general_names":physical+wind_map["macro_nodes"],
        "macro_names":wind_map["macro_nodes"],
        "general_index_by_name":{name:i for i,name in enumerate(physical+wind_map["macro_nodes"])},
        "macro_index_by_name":{name:i for i,name in enumerate(wind_map["macro_nodes"])},
        "source":"XML append-order candidate, not native runtime observation",
        "native_verified":False}
    try:
        if len(physical)!=4 or len(macros)!=65 or len(set(physical+wind_map["macro_nodes"]))!=69:
            raise ValueError("unexpected combined wind rig")
        coefficients=[]
        # Audit 274: 0x31ff4f0 lazily extends both indexed XML key lists
        # from their current length through the requested index inclusive.
        # 0x31fc7a8 consumes keys 1..NodesCount, not the unused index 0.
        child_keys=[]
        coefficient_keys=[]
        def wind_macro_keys(index):
            for i in range(len(child_keys),index+1):
                child_keys.append(f"ChildNode{i}")
                coefficient_keys.append(f"LCC{i}")
            return child_keys[index],coefficient_keys[index]
        ordered_children=[]
        for node in macros:
            a=node["attributes"]
            if a.get("Type")!="MacroNode" or a.get("NodesCount")!="4":
                raise ValueError("unexpected wind macro node")
            keys=[wind_macro_keys(i) for i in range(1,int(a["NodesCount"])+1)]
            names=[a[name_key] for name_key,_ in keys]
            weights=[float(a[weight_key]) for _,weight_key in keys]
            if set(names)!=set(physical) or not all(math.isfinite(w) for w in weights):
                raise ValueError("invalid wind macro coefficients")
            if abs(sum(weights)-1.)>0.001:
                raise ValueError("non-affine wind macro coefficients")
            ordered_children.append({"macro":node["name"],"children":names,"weights":weights})
            coefficients.append([weights[names.index(name)] for name in physical])
        wind_map["indexed_macro_key_cache"]={"child_keys":child_keys,"coefficient_keys":coefficient_keys,"ordered_children":ordered_children,"source":"0x31ff4f0 / 0x31fc7a8; XML child order only"}
        wind_map["coefficients"]=coefficients
        if set(wind_tracks)!={"RangedKunaiOfWindWeapon","KunaiOfWindFly"}:
            raise ValueError("missing wind animation stage")
        # Check both possible contiguous placements of the physical nodes,
        # all permutations of those four channels and the XML macro order.
        # This is deliberately not a proof of arbitrary serialization order.
        for start_index in (0,65):
            macro_indices=list(range(4,69)) if start_index==0 else list(range(65))
            for indices in permutations(range(start_index,start_index+4)):
                total=0.;peak=0.;count=0;stage_errors={}
                for move,track in wind_tracks.items():
                    stage_total=0.;stage_count=0;stage_peak=0.
                    for frame in track["points"]:
                        basis=[frame[i] for i in indices]
                        span=max(math.dist(a,b) for a in basis for b in basis)
                        if span<=1e-6:
                            raise ValueError("degenerate wind physical basis")
                        for channel,weights in zip(macro_indices,coefficients):
                            predicted=[sum(w*p[axis] for w,p in zip(weights,basis)) for axis in range(3)]
                            error=math.dist(predicted,frame[channel])/span
                            stage_total+=error*error;stage_count+=1;stage_peak=max(stage_peak,error)
                    stage_errors[move]={"rms":math.sqrt(stage_total/stage_count),"max":stage_peak}
                    total+=stage_total;count+=stage_count;peak=max(peak,stage_peak)
                wind_map["candidates"].append({"physical_indices":list(indices),"macro_indices":macro_indices,
                    "rms":math.sqrt(total/count),"max":peak,"stages":stage_errors})
        wind_map["candidates"].sort(key=lambda row:row["rms"])
        # The throw deliberately deforms the macro mesh; do not make a
        # rigid-rest residual on that stage a channel identity test.
        # Rank physical layouts independently on the flight stage, then
        # solve a one-to-one assignment for the 65 macro channels.
        def min_cost_assignment(cost):
            n=len(cost)
            if not n or any(len(row)!=n for row in cost):
                raise ValueError("non-square wind assignment")
            u=[0.]*(n+1);v=[0.]*(n+1);p=[0]*(n+1);way=[0]*(n+1)
            for i in range(1,n+1):
                p[0]=i;j0=0;best_cost=[math.inf]*(n+1);used=[False]*(n+1)
                while True:
                    used[j0]=True;i0=p[j0];delta=math.inf;j1=0
                    for j in range(1,n+1):
                        if used[j]:continue
                        cur=cost[i0-1][j-1]-u[i0]-v[j]
                        if cur<best_cost[j]:best_cost[j]=cur;way[j]=j0
                        if best_cost[j]<delta:delta=best_cost[j];j1=j
                    if not math.isfinite(delta):raise ValueError("invalid wind assignment")
                    for j in range(n+1):
                        if used[j]:u[p[j]]+=delta;v[j]-=delta
                        else:best_cost[j]-=delta
                    j0=j1
                    if p[j0]==0:break
                while j0:
                    j1=way[j0];p[j0]=p[j1];j0=j1
            assignment=[-1]*n
            for j in range(1,n+1):assignment[p[j]-1]=j-1
            return assignment
        assert min_cost_assignment([[9.,1.,9.],[9.,9.,1.],[1.,9.,9.]])==[1,2,0]
        frames=wind_tracks["KunaiOfWindFly"]["points"]
        def wind_assignment_cost(samples,indices,channels):
            matrix=[[0.]*65 for _ in range(65)]
            for frame in samples:
                basis=[frame[i] for i in indices]
                span=max(math.dist(a,b) for a in basis for b in basis)
                if span<=1e-6:raise ValueError("degenerate wind flight basis")
                for i,weights in enumerate(coefficients):
                    predicted=[sum(w*p[axis] for w,p in zip(weights,basis)) for axis in range(3)]
                    for j,channel in enumerate(channels):
                        matrix[i][j]+=(math.dist(predicted,frame[channel])/span)**2/len(samples)
            return matrix
        def rms_cost(cost,order):
            return math.sqrt(sum(cost[i][j] for i,j in enumerate(order))/len(order))
        def rank_split(samples):
            ranked=[]
            for layout in wind_map["candidates"]:
                indices=layout["physical_indices"];channels=layout["macro_indices"]
                cost=wind_assignment_cost(samples,indices,channels)
                order=min_cost_assignment(cost)
                ranked.append((rms_cost(cost,order),indices,channels,order,cost))
            ranked.sort(key=lambda row:row[0])
            return ranked
        if len(frames)>=4:
            # Select layout and permutation independently, without using
            # holdout frames to select the training physical layout.
            train=rank_split(frames[::2]);holdout=rank_split(frames[1::2])
            score,indices,channels,a,train_cost=train[0]
            hold_score,h_indices,h_channels,b,h_cost=holdout[0]
            cross=wind_assignment_cost(frames[1::2],indices,channels)
            selected=[channels[j] for j in a]
            other=[h_channels[j] for j in b]
            agreement=sum(i==j for i,j in zip(selected,other))
            # Conservative sufficient uniqueness test: reject ambiguous rows.
            margin=min(min(row[k] for k in range(65) if k!=j)-row[j]
                       for matrix in (train_cost,cross) for row,j in zip(matrix,a))
            cross_rms=rms_cost(cross,a)
            wind_map["flight_ranked"]=[{"train_rms":r[0],"physical_indices":r[1]} for r in train[:2]]
            wind_map["flight_assignment"]={
                "physical_indices":indices,"macro_indices":selected,
                "holdout_physical_indices":h_indices,"holdout_macro_indices":other,"train_rms":score,
                "holdout_rms":cross_rms,"holdout_best_rms":hold_score,
                "xml_holdout_rms":rms_cost(cross,list(range(65))),
                "agreement_with_xml":sum(i==j for i,j in enumerate(a)),
                "agreement_between_splits":agreement,
                "train_layout_gap":train[1][0]-score,
                "holdout_layout_gap":holdout[1][0]-hold_score,
                "minimum_row_cost_margin":margin,
                "training_frames":len(frames[::2]),"holdout_frames":len(frames[1::2]),
                "runtime_verified":False}
            if (indices==h_indices and agreement==65 and margin>1e-8
                and max(score,cross_rms)<=0.001
                and min(train[1][0]-score,holdout[1][0]-hold_score)>0.001):
                order=indices+selected
                wind_map["source_channel_mapping"]={"names":physical+wind_map["macro_nodes"],"indices":order}
                normalized={name:{**track,"points":[[frame[i] for i in order] for frame in track["points"]]}
                            for name,track in wind_tracks.items()}
                save("assets/data/shop_wind_kunai_named_tracks.json",normalized)
            else:
                wind_map["source_channel_mapping_rejected"]="independent residual, layout or uniqueness gate"
        best=wind_map["candidates"][0]
        if best["max"]<=0.001 and wind_map["candidates"][1]["rms"]>0.01:
            wind_map["validated_candidate"]={
                "channels":dict(zip(physical+wind_map["macro_nodes"],best["physical_indices"]+best["macro_indices"])),
                "rms":best["rms"],"max":best["max"]}
    except (ValueError,TypeError,KeyError,IndexError,ZeroDivisionError) as e:
        wind_map["rejected"]=str(e)
    # Resolve ambiguous strip channels using the actual source mesh
    # connectivity, independently of affine-rest predictions. Compare
    # lengths normalized by the physical rig span (not raw world position).
    # This is an additional preview hypothesis, not proof of serialization.
    assignment=wind_map.get("flight_assignment")
    if assignment and wind_model_path.is_file():
        try:
            from itertools import permutations
            a=assignment["macro_indices"];b=assignment["holdout_macro_indices"]
            uncertain=[i for i in range(65) if a[i]!=b[i] or a[i]!=i+4 or b[i]!=i+4]
            names=physical+wind_map["macro_nodes"]
            strip={i for i,n in enumerate(wind_map["macro_nodes"]) if n.startswith("MacroKunaiOfWindStrip-")}
            if not (0<len(uncertain)<=8 and set(uncertain)<=strip
                    and assignment["physical_indices"]==assignment["holdout_physical_indices"]==list(range(4))):
                raise ValueError("ambiguous channels exceed bounded strip topology search")
            pool=[i+4 for i in uncertain]
            if set(a[i] for i in uncertain)!=set(pool) or set(b[i] for i in uncertain)!=set(pool):
                raise ValueError("non-local strip permutation")
            model=ET.parse(wind_model_path).getroot()
            by_name={n.tag:n for n in model.find("Nodes")}
            rest={i:tuple(float(by_name[n].attrib[k]) for k in "XYZ")
                  for i,n in enumerate(names) if n in by_name}
            edges=set()
            for figure in model.find("Figures"):
                if figure.get("Type")!="Triangle":continue
                triangle_indices=[names.index(figure.attrib["Node"+str(i)]) for i in (1,2,3)]
                for u,v in ((triangle_indices[0],triangle_indices[1]),(triangle_indices[1],triangle_indices[2]),(triangle_indices[2],triangle_indices[0])):
                    if u in rest and v in rest and (u-4 in uncertain or v-4 in uncertain):
                        if math.dist(rest[u],rest[v])>1e-5:edges.add(tuple(sorted((u,v))))
            if not edges:raise ValueError("no original topology links for ambiguous nodes")
            edges=sorted(edges)
            frames=wind_tracks["KunaiOfWindFly"]["points"]
            # Relative lengths within one connected mesh avoid unknown
            # coordinate scale. Fit one scale per frame, then compare errors.
            reference=[math.dist(rest[u],rest[v]) for u,v in edges]
            denom=sum(x*x for x in reference)
            def topology_score(order,samples):
                err=0.
                for row in samples:
                    lengths=[math.dist(row[order[u]],row[order[v]]) for u,v in edges]
                    scale=sum(x*y for x,y in zip(reference,lengths))/denom
                    if scale<=1e-8:return math.inf
                    err+=sum((y-scale*x)**2 for x,y in zip(reference,lengths))/(scale*scale*denom)
                return math.sqrt(err/len(samples))
            def topology_rank(samples):
                scores=[]
                for p in permutations(pool):
                    order=list(range(69))
                    for i,j in zip(uncertain,p):order[i+4]=j
                    scores.append((topology_score(order,samples),order))
                scores.sort(key=lambda t:t[0])
                return scores[:2]
            left=topology_rank(frames[::2]);right=topology_rank(frames[1::2])
            # Independent birth/start observations of the same serialized
            # channels. Keep the two clip rankings separate because the strip
            # deforms and must not be forced to rest.
            start_frames=wind_tracks["RangedKunaiOfWindWeapon"]["points"]
            start_left=topology_rank(start_frames[::2]);start_right=topology_rank(start_frames[1::2])
            rankings=[left,right,start_left,start_right]
            consensus=all(r[0][1]==left[0][1] for r in rankings)
            leave_one_out=[topology_rank(frames[:i]+frames[i+1:]) for i in range(len(frames))]
            stable=all(r[0][1]==left[0][1] for r in leave_one_out)
            # Distinguish stability of the leave-one-out family itself
            # from agreement with the even-frame winner. The latter is
            # intentionally still required by the existing preview gate.
            full_flight=topology_rank(frames)
            full_start=topology_rank(start_frames)
            loo_consensus=all(r[0][1]==full_flight[0][1] for r in leave_one_out)
            # Compare the same two plausible permutations on each frame,
            # without changing the deformation mapping at runtime.
            alternative=left[0][1]
            baseline=full_flight[0][1]
            def comparison(samples):
                return [{"frame":i,"baseline":topology_score(baseline,[row]),
                         "alternative":topology_score(alternative,[row])}
                        for i,row in enumerate(samples)]
            # Independent temporal metric: compare normalized lengths of
            # actual adjacent source vertices between successive samples.
            # Unlike the rest-fit score it does not assume the deforming
            # ribbon is close to its rest shape. The flight loop includes
            # its closing edge; the non-looped Birth clip does not.
            def temporal_score(order,samples,loop):
                lengths=[]
                for row in samples:
                    basis=[row[i] for i in range(4)]
                    span=max(math.dist(a,b) for a in basis for b in basis)
                    if span<=1e-8:raise ValueError("degenerate temporal physical span")
                    lengths.append([math.dist(row[order[u]],row[order[v]])/span for u,v in edges])
                pairs=list(zip(lengths,lengths[1:]))
                if loop:pairs.append((lengths[-1],lengths[0]))
                if not pairs:raise ValueError("insufficient temporal samples")
                return math.sqrt(sum((a-b)**2 for p,q in pairs for a,b in zip(p,q))/(len(pairs)*len(edges)))
            def temporal_rank(samples,loop):
                scores=[]
                for p in permutations(pool):
                    order=list(range(69))
                    for i,j in zip(uncertain,p):order[i+4]=j
                    scores.append((temporal_score(order,samples,loop),order))
                scores.sort(key=lambda t:t[0])
                return scores[:2]
            temporal_start=temporal_rank(start_frames,False)
            temporal_flight=temporal_rank(frames,True)
            candidates=[{"name":names[i+4],"xml_channel":i+4,
                         "flight_even":left[0][1][i+4],"flight_odd":right[0][1][i+4],
                         "start_even":start_left[0][1][i+4],"start_odd":start_right[0][1][i+4]}
                        for i in uncertain]
            wind_map["strip_topology"]={"uncertain":[names[i+4] for i in uncertain],
                "edges":len(edges),"train":left,"holdout":right,
                "xml_train":topology_score(list(range(69)),frames[::2]),
                "xml_holdout":topology_score(list(range(69)),frames[1::2]),
                "same_order":left[0][1]==right[0][1],"native_verified":False,
                "start_train":start_left,"start_holdout":start_right,
                "all_split_consensus":consensus,"flight_leave_one_out_stable":stable,
                "named_candidates":candidates,
                "channel_evidence":[{"name":row["name"],"candidate":baseline[row["xml_channel"]],
                    "split_agreement":len({row["flight_even"],row["flight_odd"],row["start_even"],row["start_odd"]})==1,
                    "full_clip_agreement":full_flight[0][1][row["xml_channel"]]==full_start[0][1][row["xml_channel"]]==baseline[row["xml_channel"]],
                    "leave_one_out_agreement":all(r[0][1][row["xml_channel"]]==baseline[row["xml_channel"]] for r in leave_one_out),
                    "native_verified":False} for row in candidates],
                "full_clip_rankings":{"flight":full_flight,"start":full_start},
                "temporal_rankings":{"flight":temporal_flight,"start":temporal_start,
                    "same_order":temporal_flight[0][1]==temporal_start[0][1],
                    "agrees_with_full_clip":temporal_flight[0][1]==temporal_start[0][1]==baseline,
                    "baseline_flight":temporal_score(baseline,frames,True),
                    "alternative_flight":temporal_score(alternative,frames,True),
                    "baseline_start":temporal_score(baseline,start_frames,False),
                    "alternative_start":temporal_score(alternative,start_frames,False)},
                "flight_leave_one_out_consensus_with_full_clip":loo_consensus,
                "full_clip_consensus":full_flight[0][1]==full_start[0][1],
                "competing_orders":{"baseline":baseline,"alternative":alternative,
                    "flight_frames":comparison(frames),"start_frames":comparison(start_frames)},
                "flight_leave_one_out":[{"omitted_frame":i,"score":r[0][0],
                    "gap":r[1][0]-r[0][0],"indices":r[0][1]} for i,r in enumerate(leave_one_out)]}
        except (ValueError,TypeError,KeyError,IndexError,ZeroDivisionError) as e:
            wind_map["strip_topology"]={"rejected":str(e),"native_verified":False}
    # Separate preview hypothesis from the strict source mapping. These
    # conservative topology thresholds are not recovered native constants.
    topology=wind_map.get("strip_topology",{})
    preview_mapping=wind_map.get("source_channel_mapping")
    if preview_mapping:
        preview_mapping={**preview_mapping,"method":"independent_affine"}
    elif topology.get("same_order") and topology.get("all_split_consensus") and topology.get("flight_leave_one_out_stable"):
        train=topology["train"];holdout=topology["holdout"]
        if (len(train)==len(holdout)==2 and topology["edges"]>=len(topology["uncertain"])
            and max(train[0][0],holdout[0][0])<=0.15
            and min(train[1][0]-train[0][0],holdout[1][0]-holdout[0][0])>=0.02
            and sorted(train[0][1])==list(range(69))):
            preview_mapping={"names":physical+wind_map["macro_nodes"],
                "indices":train[0][1],"method":"independent_strip_topology"}
    # Unlocked experimental preview; native mapping remains unverified.
    if not preview_mapping and assignment and len(physical)==4 and len(macros)==65:
        names=physical+wind_map["macro_nodes"]
        ranking=topology.get("full_clip_rankings",{}).get("flight",[])
        order=ranking[0][1] if ranking else assignment["physical_indices"]+assignment["macro_indices"]
        if len(set(names))==69 and sorted(order)==list(range(69)):
            preview_mapping={"names":names,"indices":order,"method":"unlocked_source_candidate"}
    # Original runtime run 30 established the raw +0x54 index of every
    # named node. Prefer this captured mapping over geometric hypotheses.
    # This proves name/index associations, not the combined traversal order
    # or the state at the first animation pose.
    runtime_index_capture=json.loads(
        Path(__file__).with_name("fitting_index_map_run30.json").read_text(encoding="utf-8"))
    names=physical+wind_map["macro_nodes"]
    rows=runtime_index_capture["rows"]
    if (runtime_index_capture.get("kind")!="original_runtime_index_map_candidate"
        or runtime_index_capture.get("source_run")!=48313412566
        or len(names)!=69 or len(set(names))!=69 or len(rows)!=69
        or any(not isinstance(row.get("name"),str) or type(row.get("index")) is not int for row in rows)
        or {row["name"] for row in rows}!=set(names)
        or sorted(row["index"] for row in rows)!=list(range(69))):
        raise ValueError("Invalid original wind-kunai runtime index evidence")
    by_name={row["name"]:row["index"] for row in rows}
    observed_indices=[by_name[name] for name in names]
    wind_map["runtime_index_evidence"]={
        "source_run":runtime_index_capture["source_run"],
        "name_index_verified":True,"owner_verified":False,
        "merged_order_verified":False,"timing_verified":False,
        "prior_preview_mapping":preview_mapping,
        "changed_channels":sum(a!=b for a,b in zip(preview_mapping["indices"],observed_indices)) if preview_mapping else None}
    save("assets/data/shop_wind_kunai_runtime_index_map.json",runtime_index_capture)
    preview_mapping={"names":names,"indices":observed_indices,
                     "method":"original_runtime_index_map_run30"}
    wind_map["preview_channel_mapping"]=preview_mapping
    if preview_mapping:
        order=preview_mapping["indices"]
        normalized={name:{**track,"points":[[frame[i] for i in order] for frame in track["points"]]}
                    for name,track in wind_tracks.items()}
        save("assets/data/shop_wind_kunai_named_tracks.json",normalized)
    # Candidate mesh only: preserve the animated macro weights. Never
    # substitute the ordinary four-node mesh for the deforming flight.
    wind_map["deformable_geometry"]={"status":"source_unavailable"}
    save("assets/data/shop_wind_kunai_rest_pose.json",[])
    wind_geometry=None
    if wind_model_path.is_file() and len(physical)==4 and len(macros)==65:
        sys.path.insert(0,str(R/"tools"))
        try:
            from import_equipment import geometry as convert_geometry
            base=ET.parse(R/"source_data/equipment/mdl_skeleton_missile.xml").getroot()
            node_list=base.find("Nodes")
            for node in list(node_list):
                if node.get("Type")!="Node":node_list.remove(node)
            if [n.tag for n in node_list]!=physical:raise ValueError("physical geometry order mismatch")
            source_model=ET.parse(wind_model_path).getroot()
            for node in source_model.findall("./Nodes/*"):
                if node.get("Type")=="MacroNode":node_list.append(node)
            if [n.tag for n in node_list]!=physical+wind_map["macro_nodes"]:
                raise ValueError("combined geometry order mismatch")
            # The normal converter can flatten MacroNode LCC weights onto
            # four physical nodes. Import triangles by their original named
            # vertices instead, so animation channels 4..68 remain intact.
            from copy import deepcopy
            old=child_models.get("ShopRanged:mdl_ranged_kunai_of_wind")
            figures=list(source_model.find("Figures"))
            edges=list(source_model.find("Edges"))
            if old is not None and all(f.get("Type")=="Triangle" for f in figures):
                g=deepcopy(old)
                named={n.tag:i for i,n in enumerate(node_list)}
                g["vertices"]=[];g["triangles"]=[];g["capsules"]=[];g["edges"]={}
                vertices={}
                def vertex(name):
                    if name not in named:raise ValueError("unresolved wind vertex "+str(name))
                    if name not in vertices:
                        vertices[name]=len(g["vertices"])
                        g["vertices"].append([[named[name],1.]])
                    return vertices[name]
                for figure in figures:
                    g["triangles"].append([vertex(figure.attrib["Node"+str(i)]) for i in (1,2,3)])
                for edge in edges:
                    if edge.get("Type")!="Edge" or edge.tag in g["edges"]:raise ValueError("unsupported wind edge")
                    g["edges"][edge.tag]=[vertex(edge.attrib["Node1"]),vertex(edge.attrib["Node2"])]
                g["total"]=len(figures)
                geometry_method="named_source_triangles"
            else:
                g=convert_geometry(wind_model_path.read_bytes(),base)
                geometry_method="source_converter"
            if not g or not g["total"] or len(g["triangles"])+len(g["capsules"])!=g["total"]:
                raise ValueError("incomplete deformable geometry")
            weights=[(j,w) for vertex in g["vertices"] for j,w in vertex]
            if not weights or not all(0<=j<69 and math.isfinite(w) for j,w in weights):
                raise ValueError("invalid deformable geometry channel")
            if not any(j>=4 and abs(w)>1e-8 for j,w in weights):
                raise ValueError("converter discarded animated macro channels")
            if g["total"]!=79:raise ValueError("unexpected wind source figure count")
            # Rest mesh is independent of animation serialization. Export
            # it to exercise the actual renderer even when TryOn is gated.
            rest=[[float(n.attrib[k]) for k in ("X","Y")] for n in node_list]
            save("assets/data/shop_wind_kunai_rest_pose.json",rest)
            wind_geometry=g
            save("assets/data/shop_wind_kunai_deformable_geometry.json",g)
            wind_map["deformable_geometry"]={"status":"source_candidate","figures":g["total"],
                "weighted_macro_channels":len({j for j,w in weights if j>=4 and abs(w)>1e-8}),"method":geometry_method}
        except (OSError,ValueError,TypeError,KeyError,IndexError,AttributeError,AssertionError) as e:
            wind_map["deformable_geometry"]={"status":"rejected","reason":str(e)}
        finally:sys.path.pop(0)
    # Keep the ordinary idle geometry separate from the animated mesh.
    wind_mesh_key="ShopRangedWindDeformable"
    if wind_geometry is not None:
        child_models[wind_mesh_key]=wind_geometry
        save("assets/data/shop_child_geometry.json",child_models)
    # Full XYZ flight playback is independent of the unresolved start
    # seed. Align each cycle on the named anchor and use the 60 Hz clock.
    def wind_flight_samples(rows,mid,anchor,origin,velocity,ticks):
        if not rows or mid<=0 or not 0<=anchor<len(rows[0]):raise ValueError("invalid flight layout")
        if any(len(row)!=len(rows[0]) for row in rows):raise ValueError("inconsistent flight channels")
        period=len(rows)*mid;base=rows[0][anchor];last=rows[-1][anchor]
        out=[]
        for tick in range(ticks):
            loops,local=divmod(tick,period);i=local//mid;j=min(i+1,len(rows)-1);alpha=(local%mid)/mid
            out.append([[origin[k]+a[k]+(b[k]-a[k])*alpha-base[k]+(last[k]-base[k])*loops+velocity[k]*.5*tick
                         for k in range(3)] for a,b in zip(rows[i],rows[j])])
        if not all(math.isfinite(x) for row in out for p in row for x in p):raise ValueError("nonfinite flight")
        return out
    wind_map["flight_playback"]={"status":"unavailable"}
    save("assets/data/shop_wind_kunai_flight_probe.json",{})
    if assignment and assignment["physical_indices"]==assignment["holdout_physical_indices"] and "Ranged-Node2_1" in physical:
        try:
            track=wind_tracks["KunaiOfWindFly"]
            anchor=assignment["physical_indices"][physical.index("Ranged-Node2_1")]
            rows=track["points"];mid=track["mid_frames"];period=len(rows)*mid
            fly=pending_moves["KunaiOfWindFly"][0]
            align=fly.find("Align");v=fly.find("Velocity")
            if align is None or align.attrib!={"Axis":"X|Y|Z"} or v is None or set(v.attrib)!={"X"}:raise ValueError("unexpected source flight")
            if align.find("Pivot").attrib!={"Object":"Nodes","Part":"Ranged-Node2_1"} or align.find("Position").attrib!={"Player":"Me","Object":"Nodes","Part":"Ranged-Node2_1"}:raise ValueError("unexpected source anchor")
            speed=float(v.get("X"));origin=rows[0][anchor]
            samples=wind_flight_samples(rows,mid,anchor,origin,[speed,0.,0.],period*2+1)
            save("assets/data/shop_wind_kunai_flight_probe.json",{"anchor":anchor,"period":period,"velocity":speed,"points":samples})
            wind_map["flight_playback"]={"status":"source_candidate","anchor":anchor,"period_ticks":period,"samples":len(samples),"channels":len(rows[0])}
        except (ValueError,TypeError,KeyError,IndexError,AttributeError) as e:
            wind_map["flight_playback"]={"status":"rejected","reason":str(e)}
    # Preserve the exact source XML for the named-node seed evaluator.
    wind_map["flight_source"]={}
    for name in ("RangedKunaiOfWindWeapon","KunaiOfWindFly"):
        rows=pending_moves.get(name,[])
        if len(rows)==1:
            m=rows[0]
            wind_map["flight_source"][name]={tag:[ET.tostring(e,encoding="unicode") for e in m.findall(tag)]
                for tag in ("Align","Velocity","Rotation","Events","Conditions","Locks","Actions")}
    save("assets/data/shop_wind_kunai_node_audit.json",wind_map)
    report["shop_wind_kunai"]={"tracks":{k:{a:v[a] for a in ("clip","first","end","mid_frames","nodes","sha256")} for k,v in wind_tracks.items()},
        "model_nodes":wind_model_nodes,"candidate_rigs":wind_rigs,"runtime_mapping_verified":False,
        "channel_audit":{"physical":len(physical),"macro":len(macros),
            "candidate_count":len(wind_map["candidates"]),"best":wind_map["candidates"][:2],
            "validated_candidate":wind_map["validated_candidate"],"flight_ranked":wind_map.get("flight_ranked"),
            "flight_assignment":wind_map.get("flight_assignment"),"source_channel_mapping":wind_map.get("source_channel_mapping"),
            "source_channel_mapping_rejected":wind_map.get("source_channel_mapping_rejected"),
            "deformable_geometry":wind_map["deformable_geometry"],"flight_playback":wind_map["flight_playback"],"preview_channel_mapping":wind_map["preview_channel_mapping"],"strip_topology":wind_map.get("strip_topology"),"flight_source":wind_map["flight_source"],"rejected":wind_map.get("rejected")}}
    print("RF_SHOP_WIND_KUNAI",json.dumps(report["shop_wind_kunai"],ensure_ascii=True))
    # Enumerate explicit red-blaster shop locks, including any item-specific
    # row. Do not equate the ordinary Blaster lock with BlasterRed.
    red_routes=[]
    for m in all_moves:
        locks=m.find("Locks")
        if locks is None:continue
        if not any(n.get("SubType")=="BlasterRed" or n.get("Name")=="RANGED_BLASTER_ROGUESFORTUNE_25" for n in locks.iter("Item")):continue
        if "ShopTryOn" not in m.get("Template","").split("|") and not m.get("Name","").startswith("Shop"):continue
        red_routes.append({"move":m.get("Name"),"template":m.get("Template"),"xml":ET.tostring(m,encoding="unicode")})
    save("assets/data/shop_red_blaster_routes.json",red_routes)
    report["shop_red_blaster_routes"]={"rows":red_routes,"explicit_try_on":any("ShopTryOn" in (r["template"] or "").split("|") for r in red_routes)}
    print("RF_SHOP_RED_BLASTER",json.dumps(report["shop_red_blaster_routes"],ensure_ascii=True))
    save("assets/data/shop_ranged_flights.json",flight_bank)
    report["shop_ranged_flights"]={"compiled":{k:{a:v[a] for a in ("previous","clip","first","end","mid_frames","velocity","angle","shift_y","shift_model_node")} for k,v in flight_bank.items()},"rejected":flight_rejected}
    print("RF_SHOP_RANGED_FLIGHTS",json.dumps(report["shop_ranged_flights"],ensure_ascii=True))
    atlas=load("assets/data/vfx18.json")["sequences"]
    skeleton=ET.parse(R/"source_data/equipment/mdl_skeleton.xml").getroot()
    nodes={n.tag:i for i,n in enumerate(skeleton.find("Nodes"))}
    assert len(nodes)==67 and nodes["NPivot"]==18
    # Same source-locked pair construction as apply_native_orientation_loop.
    # This map is independent of the facing sign used for local OffsetVector.Y.
    assert sha((R/"source_data/equipment/mdl_skeleton.xml").read_bytes())=="c8e77fd9b5d3808b1c730d2f9d65e49c40470e5bbcf1af8f745d6c30a88e78fc"
    mirror_pairs={}
    for name,i in nodes.items():
        if name.endswith("_1") and name[:-2]+"_2" in nodes:
            j=nodes[name[:-2]+"_2"]
            mirror_pairs[i]=j;mirror_pairs[j]=i
    def flight_stage(key,stage,points,track_name):
        # Original named AnimationEnd transition, default Me scope.
        # Existing combat port: source Velocity * 0.5 per 60 Hz tick,
        # therefore one source Velocity unit per imported 30 Hz sample.
        choices=[]
        for m in source_moves.iter("Move"):
            if m.get("Name")!=key+"Middle" or Path(m.get("FileName","")).stem.lower()!=track_name:continue
            if m.find("./Events/AnimationEnd") is None or m.get("MidFrames")!="2":continue
            c=m.find("Conditions")
            if c is None or not any(n.get("Value")==key for n in c.findall("Name")):continue
            names={n.get("Name") for n in c.iter("CurrentAnimation") if n.get("Player","Me")=="Me" and n.get("Not","0")=="0"}
            if stage not in names or m.get("Name") not in names:continue
            a=m.find("Align");v=m.find("Velocity")
            if a is None or a.attrib!={"Axis":"X|Y|Z"} or v is None or set(v.attrib)!={"X"}:continue
            p=a.find("Pivot");q=a.find("Position")
            if p is None or q is None or p.attrib!={"Object":"Nodes","Part":"Ranged-Node2_1"} or q.attrib!={"Player":"Me","Object":"Nodes","Part":"Ranged-Node2_1"}:continue
            choices.append(m)
        anchor=missile_nodes.get("Ranged-Node2_1")
        if len(choices)!=1 or anchor is None or track_name not in child_tracks or not points:return None
        m=choices[0];raw=child_tracks[track_name]["points"]
        first=int(m.get("FirstFrame","1"));last=int(m.get("EndFrame","0")) or len(raw)
        speed=float(m.find("Velocity").get("X"))
        if not (0<first<=last<=len(raw) and math.isfinite(speed) and speed>0):return None
        cycle=raw[first-1:last];origin=list(points[-1][anchor]);start=len(points)
        # Safety bound only; render lifetime is clipped to the actual preview.
        for i in range(60):
            j=i%len(cycle)
            if j==0 and i:origin=list(points[-1][anchor])
            local=cycle[j];ref=cycle[0][anchor]
            points.append([[origin[0]+p[0]-ref[0]+speed*(j+1),origin[1]+p[1]-ref[1]] for p in local])
        return {"move":m.get("Name"),"clip":track_name,"first":first,"end":last,"velocity_x":speed,"flight_start":start},m
    # A fitting preview can evaluate only the exact, positive item predicate
    # already established by its selected source weapon. Other conditions
    # (Hit, Name, combat state, compound predicates) remain unresolved.
    def effect_item_condition(action,expected):
        condition=action.find("Conditions")
        if condition is None:return True
        if expected is None or condition.attrib or len(condition)!=1:return False
        item=condition[0]
        return item.tag=="Item" and not list(item) and item.attrib==expected
    def child_visuals(m,base_frame,stop_frame,subtype=None,weapon_name=None,stage_bounds=None):
        out=[]
        expected=({"Type":"Weapon","SubType":subtype} if subtype is not None else
                  {"Type":"Weapon","Name":weapon_name} if weapon_name is not None else None)
        for e in m.findall("./Actions/Effect"):
            seq=e.get("Sequence","");p=e.find("Position")
            condition=e.find("Conditions")
            if len(e)!=(1 if condition is None else 2) or not effect_item_condition(e,expected):continue
            if seq not in atlas or p is None:continue
            if p.get("Player")!="Me" or p.get("Object")!="Nodes" or p.get("Part") not in missile_nodes:continue
            event=e.get("Event","")
            if stage_bounds is not None:
                stage_start,stage_end,source_first=stage_bounds
                if event=="AnimationStart":birth=stage_start
                elif event=="AnimationEnd" and stage_end is not None:birth=stage_end
                elif not event and e.get("Frame","").isdigit():birth=stage_start+int(e.get("Frame"))-source_first
                else:continue
                if birth<stage_start or (stage_end is not None and birth>stage_end):continue
            elif event in ("AnimationStart","AnimationEnd"):birth=base_frame
            elif not event and e.get("Frame","").isdigit():birth=base_frame+int(e.get("Frame"))-1
            else:continue
            if not 0<=birth<stop_frame:continue
            scale=[float(e.get("ScaleX",e.get("Scale","1"))),float(e.get("ScaleY",e.get("Scale","1")))]
            shift=[float(p.get("ShiftX","0")),float(p.get("ShiftY","0"))]
            rate=float(e.get("TimeScale","1"))
            if rate<=0 or not all(math.isfinite(v) for v in scale+shift+[rate]):continue
            # Use explicit authored frame stops on the same named child
            # effect. Do not equate AnimationEnd with a child stage boundary
            # here: the caller may supply a transition-relative base_frame.
            stops=[]
            if e.get("Name"):
                for action in m.findall("./Actions/StopEffect"):
                    if action.get("Name")!=e.get("Name") or not effect_item_condition(action,expected):continue
                    event=action.get("Event","")
                    if stage_bounds is not None:
                        if event=="AnimationStart":frame=stage_start
                        elif event=="AnimationEnd" and stage_end is not None:frame=stage_end
                        elif not event and action.get("Frame","").isdigit():frame=stage_start+int(action.get("Frame"))-source_first
                        else:continue
                        if frame<stage_start or (stage_end is not None and frame>stage_end):continue
                    else:
                        if event or not action.get("Frame","").isdigit():continue
                        frame=base_frame+int(action.get("Frame"))-1
                    if birth<=frame<=stop_frame:stops.append(frame)
            out.append({"sequence":seq,"birth":birth,"stop":min(stops,default=None),"root":missile_nodes[p.get("Part")],"shift":shift,"scale":scale,"rate":rate,
                        "looped":e.get("Looped","0")=="1","follow":p.get("Follow","0")=="1","background":e.get("OnBackground","0")=="1"})
        return out
    # SkeletonMagic is a four-node source attack rig; its flame sprites are
    # already authored on the parent. Never substitute visible weapon art.
    magic_path=R/"source_data/equipment/mdl_skeleton_magic.xml"
    magic_nodes=[]
    magic_edge=None
    if magic_path.is_file():
        magic=ET.parse(magic_path).getroot()
        magic_nodes=[n.tag for n in magic.find("Nodes") if n.get("Type")=="Node"]
        magic_edge=next((n for n in magic.iter("Magic-Edge6_1") if n.get("Type")=="Edge"),None)
    magic_verified=(magic_nodes==["Magic-Node1_1","Magic-Node2_1","Magic-Node3_1","Magic-Node4_1"] and magic_edge is not None
        and magic_edge.get("Node1")=="Magic-Node2_1" and magic_edge.get("Node2")=="Magic-Node1_1")
    for family,(move,k) in entries.items():
        rows=[m for m in source_moves.iter("Move") if m.get("Name")==move
              and Path(m.get("FileName","")).stem.lower()==k
              and ("ShopTryOn" if family.startswith("trial:") else "ShopPeacefulStart") in m.get("Template","").split("|")]
        if not rows or k not in payloads:
            rejected.append([family,"source move or payload unavailable"]);continue
        ranges={(int(m.get("FirstFrame","1")),int(m.get("EndFrame","0")),int(m.get("MidFrames","0"))) for m in rows}
        if len(ranges)!=1:
            rejected.append([family,"ambiguous XML frame range"]);continue
        first,end,mid=ranges.pop();b,bundle=payloads[k]
        try:
            count,=struct.unpack_from("<I",b);assert 0<count<5000
            offset=4;frames=[];zframes=[];root_x=[];root_xyz=[]
            for _ in range(count):
                flag,n=struct.unpack_from("<BI",b,offset);offset+=5
                assert flag in range(6) and 67<=n<=256 and offset+n*12<=len(b)
                pts=list(struct.iter_unpack("<fff",b[offset:offset+n*12]));offset+=n*12
                assert all(math.isfinite(v) and abs(v)<100000 for p in pts for v in p)
                frames.append([(p[0]-pts[18][0],p[1]) for p in pts])
                # Preserve every authored depth channel, including extended weapon rigs.
                zframes.append([p[2]-pts[18][2] for p in pts])
                root_x.append(pts[18][0]);root_xyz.append(list(pts[18]))
            assert offset==len(b) or b[offset:]==b"\x01"
            end=end or count
            assert 0<first<=end<=count
            assert len({len(f) for f in frames})==1
            assert all(len(f)==len(z) for f,z in zip(frames,zframes))
            if family=="LaidoKatana":
                assert sha(b)=="35c16baca11fdc91a9d92a70d7d2da04d8abdebcd5e13cdab98a8cf63db04a49"
                assert len(frames[0])==75
        except (ValueError,AssertionError,struct.error) as e:
            rejected.append([family,"invalid original clip: "+str(e)]);continue
        trial=family.startswith("trial:")
        actions=rows[0].find("Actions")
        # Save authored cue identity and timing; conditional/looped effects
        # are retained in the audit but must not be blindly executed.
        sounds=[];deferred=[];effects=[]
        action_rows=list(actions) if actions is not None else []
        # Preserve simple source effects only, with exact atlas identity and
        # named skeleton anchors. Never dispatch Hit without a target.
        expected_item={"Type":"Weapon","SubType":family.removeprefix("trial:")}
        locks=rows[0].find("Locks")
        if locks is None or not any(i.attrib==expected_item for i in locks.iter("Item")):
            expected_item=None
        named_effect_stops=[]
        for action in action_rows:
            if action.tag not in ("StopEffect","StopFollowEffect") or not effect_item_condition(action,expected_item):continue
            if action.get("Event")=="AnimationEnd":frame=end-first+1
            elif action.get("Event")=="AnimationStart":frame=0
            elif not action.get("Event") and action.get("Frame","").isdigit():frame=int(action.get("Frame"))-first
            else:continue
            if (0 if trial else 1-first)<=frame<=end-first+1:
                named_effect_stops.append({"name":action.get("Name",""),"frame":frame,"detach":action.tag=="StopFollowEffect"})
        named_effect_stops.sort(key=lambda stop:stop["frame"])
        for effect in action_rows:
            if effect.tag!="Effect":continue
            if not effect_item_condition(effect,expected_item):continue
            effect_parts=[x for x in effect if x.tag!="Conditions"]
            sequence=effect.get("Sequence","");event=effect.get("Event","")
            if event not in ("","AnimationStart","AnimationEnd"):continue
            if sequence not in atlas:
                rejected.append([family,"missing source VFX atlas sequence "+sequence]);continue
            if event=="AnimationStart":birth=0
            elif event=="AnimationEnd":birth=end-first+1
            elif effect.get("Frame","").isdigit():birth=int(effect.get("Frame"))-first
            else:continue
            # Entry aliases retain their entire original clip, including
            # authored frames preceding FirstFrame. Preserve the effect's
            # age and anchor at the actual source frame. Trial aliases are
            # trimmed, so leave their pre-window events unresolved.
            if not ((0 if trial else 1-first)<=birth<=end-first+1):continue
            anchor=effect.find("Position");attach=effect.find("Attach")
            is_mirrored=False;mirror_nodes=None
            if anchor is not None and attach is None and len(effect_parts)==1 and anchor.get("Player")=="Me" and anchor.get("Object")=="Nodes" and anchor.get("Part") in nodes:
                root=nodes[anchor.get("Part")];tip=None;follow=anchor.get("Follow","0")=="1"
                shift=[float(anchor.get("ShiftX","0")),float(anchor.get("ShiftY","0"))]
                angle=0.
            elif attach is not None and anchor is None and len(effect_parts)==1 and attach.get("Player")=="Me" and attach.get("RootPoint") in nodes and attach.get("AttachPoint") in nodes:
                # 0x35663a4 stores IsMirrored separately from facing.
                # 0x3565d00 resolves the two counterparts in the source map.
                mirror_attr=attach.get("IsMirrored","0")
                if mirror_attr not in ("0","1"):continue
                is_mirrored=mirror_attr=="1"
                try:shift=list(map(float,attach.get("OffsetVector","0;0").split(";")))
                except ValueError:continue
                if len(shift)!=2 or (attachment_basis is None and shift!=[0.,0.]):continue
                root=nodes[attach.get("RootPoint")];tip=nodes[attach.get("AttachPoint")];follow=True
                if is_mirrored and root in mirror_pairs and tip in mirror_pairs:
                    mirror_nodes=[mirror_pairs[root],mirror_pairs[tip]]
                angle=float(attach.get("StartRotAngle","0"))
            else:continue
            scale=[float(effect.get("ScaleX",effect.get("Scale","1"))),float(effect.get("ScaleY",effect.get("Scale","1")))]
            rate=float(effect.get("TimeScale","1"));loop=effect.get("Looped","0")=="1"
            if not all(math.isfinite(v) for v in [*scale,*shift,angle,rate]) or rate<=0 or min(map(abs,scale))<=0:continue
            # Native 0x3533cb4 checks playback activity before owner/follow
            # state; detachment does not terminate a loop. The preview
            # session boundary is separate from the authored effect lifetime.
            stop=None
            effects.append({"name":effect.get("Name",""),"sequence":sequence,"birth":birth,"stop":stop,
                            "root":root,"tip":tip,"follow":follow,"shift":shift,"angle":angle,"scale":scale,
                            "is_mirrored":is_mirrored,"mirror_nodes":mirror_nodes,
                            "rate":rate,"looped":loop,"background":effect.get("OnBackground","0")=="1"})

        for action in list(actions) if actions is not None else []:
            if action.tag=="Sound" and not list(action) and action.get("Looped","0")=="0" and action.get("Frame","").isdigit():
                fr=int(action.get("Frame"))
                if first<=fr<=end:
                    sounds.append({"frame":fr-first,"name":action.get("Name",""),"voice":action.get("Voice",""),"volume":float(action.get("Volume","1"))})
            elif action.tag!="TryOnEnd":
                deferred.append(ET.tostring(action,encoding="unicode"))
        children=[];shakes=[]
        for action in action_rows:
            if not action.get("Frame","").isdigit():continue
            birth=int(action.get("Frame"))-first
            if not 0<=birth<=end-first:continue
            if action.tag=="ShakeScreen" and action.get("PauseTime","0")=="0" and action.find("Conditions") is None:
                duration=int(action.get("EffectTime","0"))
                amplitude=[float(action.get("AmplitudeX","0")),float(action.get("AmplitudeY","0"))]
                frequency=[float(action.get("FrequencyX","0")),float(action.get("FrequencyY","0"))]
                if duration>0 and all(math.isfinite(v) for v in amplitude+frequency):
                    shakes.append({"birth":birth,"duration":duration,"amplitude":amplitude,"frequency":frequency})
            if action.tag!="CreatePlayer":continue
            # Explicit, finite child start stages with authored parent Animation
            # alignment. No guessed projectile velocity or combat damage.
            key=action.get("Name","")
            if family=="trial:ranged:CircularSaw" and key in ("CircularSawModel","CircularSawEffect"):
                effect=key=="CircularSawEffect"
                child_name="RangedCircularSawWeapon" if effect else "RangedCircularSawModel"
                required=[{"Type":"Skeleton","Name":"SkeletonMissile"},
                    {"Type":"Weapon","Name":"SkeletonCircularSaw"} if effect else {"CopyParentType":"Ranged","Type":"Weapon"}]
                options=pending_moves.get(child_name,[])
                if len(options)!=1 or [i.attrib for i in action.findall("Item")]!=required:continue
                m=options[0];track=Path(m.get("FileName","")).stem.lower();raw=pending_tracks.get(track)
                if not raw or raw["nodes"]!=4 or m.get("MidFrames")!="3" or m.find("./Events/Birth") is None:continue
                if [n.get("Value") for n in m.findall(".//Conditions//Name")]!=[key] or not any(n.get("Player")=="Parent" and n.get("Name")==move for n in m.findall(".//Conditions//CurrentAnimation")):continue
                if not any(n.attrib=={"Type":"Skeleton","SubType":"SkeletonMissile"} for n in m.findall("./Locks//Item")):continue
                a=m.find("Align");p=m.find("./Align/Pivot");q=m.find("./Align/Position")
                if a is None or a.attrib!={"Axis":"X|Z","ShiftModelNode":"Ranged-Node2_1"} or p is None or p.attrib!={"Object":"Animation"} or q is None or q.attrib!={"Player":"Parent","Object":"Animation"}:continue
                if not effect and not any(d.attrib=={"Player":"Me","Event":"AnimationEnd"} for d in m.findall("./Actions/Delete")):continue
                start=int(m.get("FirstFrame","1"));last=int(m.get("EndFrame","0")) or raw["frames"]
                if not 0<start<=last<=raw["frames"]:continue
                # Project the source 20 Hz start onto the independent 60 Hz
                # preview clock. Parent root retains its own 30 Hz clock.
                start_poses=raw["points"][start-1:last];points=[]
                for tick in range(len(start_poses)*3):
                    i=tick//3;j=min(i+1,len(start_poses)-1);alpha=(tick%3)/3
                    pi=min(first-1+birth+tick//2,len(root_x)-1);pj=min(pi+1,len(root_x)-1)
                    root=root_x[pi]+(root_x[pj]-root_x[pi])*(tick%2)/2
                    points.append([[p[0]+(q[0]-p[0])*alpha-root,p[1]+(q[1]-p[1])*alpha] for p,q in zip(start_poses[i],start_poses[j])])
                stages=[{"move":child_name,"clip":track,"first":start,"end":last,"mid_frames":3}]
                flight_start=None;visuals=[]
                if effect:
                    flight=flight_bank.get("CircularSawFly");fly_rows=pending_moves.get("CircularSawFly",[])
                    if not flight or len(fly_rows)!=1 or flight["previous"]!=child_name or flight["shift_model_node"]!="Ranged-Node2_1":continue
                    anchor=flight["anchor"];origin=points[-1][anchor];cycle=flight["points"];base=cycle[0][anchor];mid=flight["mid_frames"]
                    rad=math.radians(flight["angle"]);cos=math.cos(rad);sin=math.sin(rad)
                    flight_start=len(points)
                    for tick in range(min(120,len(cycle)*mid)):
                        i=tick//mid;j=min(i+1,len(cycle)-1);alpha=(tick%mid)/mid
                        pose=[[a+(b-a)*alpha for a,b in zip(p,q)] for p,q in zip(cycle[i],cycle[j])]
                        points.append([[origin[0]+(p[0]-base[0])*cos-(p[1]-base[1])*sin+flight["velocity"][0]*.5*tick,
                                        origin[1]+(p[0]-base[0])*sin+(p[1]-base[1])*cos+flight["velocity"][1]*.5*tick+flight["shift_y"]] for p in pose])
                    visuals=child_visuals(fly_rows[0],flight_start,len(points))
                    if len(visuals)!=1 or visuals[0]["sequence"]!="mgc_effect_round_knife" or not visuals[0]["follow"] or not visuals[0]["looped"]:continue
                    stages.append({"move":"CircularSawFly","clip":flight["clip"],"first":flight["first"],"end":flight["end"],"mid_frames":mid})
                    # Source audio is scheduled on the 20/30 Hz child clocks.
                    # Only parent-aligned events are imported by this preview.
                    for cue in fly_rows[0].findall("./Actions/Sound"):
                        if cue.get("Frame","").isdigit() and not list(cue) and not cue.get("Event"):
                            tick=flight_start+int(cue.get("Frame"))*mid
                            if tick%2==0:
                                frame=birth+tick//2
                                if 0<=frame<=end-first:sounds.append({"frame":frame,"name":cue.get("Name",""),"voice":cue.get("Voice",""),"volume":float(cue.get("Volume","1"))})
                children.append({"model":"" if effect else "CopyParentRanged","birth":birth,"points":points,
                    "source_move":child_name,"source_clip":track,"sample_mid_frames":1,
                    "stages":stages,"flight_start":flight_start,"visuals":visuals})
                continue
            if family=="trial:ranged:KunaiOfWind":
                if key or [i.attrib for i in action.findall("Item")]!=[{"Type":"Skeleton","Name":"SkeletonMissile"},{"CopyParentType":"Ranged","Type":"Weapon"}]:continue
                mapping=wind_map.get("preview_channel_mapping")
                if not mapping or wind_mesh_key not in child_models:continue
                start_name="RangedKunaiOfWindWeapon";fly_name="KunaiOfWindFly"
                start_rows=pending_moves.get(start_name,[]);fly_rows=pending_moves.get(fly_name,[])
                if len(start_rows)!=1 or len(fly_rows)!=1:continue
                sm=start_rows[0];fm=fly_rows[0]
                if not any(n.attrib=={"Type":"Weapon","SubType":"KunaiOfWind"} for n in sm.findall("./Locks//Item")):continue
                if not any(n.get("Player")=="Parent" and n.get("Name")==move for n in sm.findall(".//Conditions//CurrentAnimation")):continue
                if sm.find("./Events/Birth") is None or fm.find("./Events/AnimationEnd") is None:continue
                a=sm.find("Align");p=sm.find("./Align/Pivot");q=sm.find("./Align/Position")
                if a is None or a.attrib!={"Axis":"X|Z","ShiftModelNode":"Ranged-Node2_1"} or p is None or p.attrib!={"Object":"Animation"} or q is None or q.attrib!={"Player":"Parent","Object":"Animation"}:continue
                a=fm.find("Align");p=fm.find("./Align/Pivot");q=fm.find("./Align/Position");v=fm.find("Velocity")
                if a is None or a.attrib!={"Axis":"X|Y|Z"} or p is None or p.attrib!={"Object":"Nodes","Part":"Ranged-Node2_1"} or q is None or q.attrib!={"Player":"Me","Object":"Nodes","Part":"Ranged-Node2_1"} or v is None or set(v.attrib)!={"X"}:continue
                if {n.get("Name") for n in fm.findall(".//Conditions//CurrentAnimation") if n.get("Player","Me")=="Me"}!={start_name,fly_name}:continue
                velocity=float(v.get("X"))
                if not math.isfinite(velocity) or velocity<=0:continue
                start_track=normalized[start_name];flight_track=normalized[fly_name]
                if start_track["mid_frames"]!=2 or flight_track["mid_frames"]!=2:continue
                anchor=mapping["names"].index("Ranged-Node2_1")
                def wind_sample(track,tick):
                    mid=track["mid_frames"];rows=track["points"]
                    i=tick//mid;j=min(i+1,len(rows)-1);alpha=(tick%mid)/mid
                    return [[a+(b-a)*alpha for a,b in zip(p,q)] for p,q in zip(rows[i],rows[j])]
                points=[]
                # Existing parent-animation preview projection, not a
                # verified native ShiftModelNode seed.
                for tick in range(len(start_track["points"])*2):
                    pose=wind_sample(start_track,tick)
                    i=min(first-1+birth+tick//2,len(root_x)-1);j=min(i+1,len(root_x)-1)
                    root=root_x[i]+(root_x[j]-root_x[i])*(tick%2)/2
                    points.append([[p[0]-root,p[1]] for p in pose])
                flight_start=len(points)
                origin=[*points[-1][anchor],start_track["points"][-1][anchor][2]]
                flight_points=wind_flight_samples(flight_track["points"],flight_track["mid_frames"],anchor,origin,[velocity,0.,0.],120)
                points.extend([[p[:2] for p in row] for row in flight_points])
                if any(len(row)!=69 or not all(math.isfinite(x) for p in row for x in p) for row in points):continue
                children.append({"model":wind_mesh_key,"birth":birth,"points":points,
                    "source_move":start_name,"source_clip":start_track["clip"],"sample_mid_frames":1,
                    "stages":[{"move":start_name,"clip":start_track["clip"],"first":start_track["first"],"end":start_track["end"],"mid_frames":2},
                              {"move":fly_name,"clip":flight_track["clip"],"first":flight_track["first"],"end":flight_track["end"],"mid_frames":2}],
                    "flight_start":flight_start,"visuals":[],
                    "wind_flight":{"anchor":anchor,"origin":origin,"velocity":[velocity,0.,0.],
                                   "mid_frames":flight_track["mid_frames"],"rows":flight_track["points"],
                                   "previous":start_track["points"][-1]}})
                continue
            extra_child={"ShopRangedTryOnShurikenPlayer":"RangedShurikenWeapon",
                         "ShopRangedTryOnHeavyPlayer":"RangedHeavyWeapon"}.get(move) if family.startswith("trial:ranged:source:") else None
            if family in ("trial:ranged:Kunai","trial:ranged:Needles") or extra_child:
                routes={"":("RangedKunaiWeapon","KunaiFly"),
                        "NeedleUp":("RangedNeedlesWeaponUp","NeedlesFlyUp"),
                        "NeedleMiddle":("RangedNeedlesWeaponMiddle","NeedlesFlyMiddle"),
                        "NeedleDown":("RangedNeedlesWeaponDown","NeedlesFlyDown")}
                if extra_child:
                    subtype=family.rsplit(":",1)[1] if extra_child=="RangedHeavyWeapon" else "Shuriken"
                    if key or subtype not in extra_flights:continue
                    child_name,fly_name=extra_child,extra_flights[subtype]
                else:
                    if key not in routes or (family.endswith(":Kunai")!=(key=="")):continue
                    child_name,fly_name=routes[key]
                required=[{"Type":"Skeleton","Name":"SkeletonMissile"},{"CopyParentType":"Ranged","Type":"Weapon"}]
                options=pending_moves.get(child_name,[]);flight=flight_bank.get(fly_name)
                if len(options)!=1 or not flight or flight["previous"]!=child_name or [i.attrib for i in action.findall("Item")]!=required:continue
                m=options[0];track=Path(m.get("FileName","")).stem.lower();raw=pending_tracks.get(track)
                if not raw or raw["nodes"]!=4 or m.get("MidFrames")!="2" or m.find("./Events/Birth") is None:continue
                if not any(n.get("Player")=="Parent" and n.get("Name")==move for n in m.findall(".//Conditions//CurrentAnimation")):continue
                names=[n.get("Value") for n in m.findall(".//Conditions//Name")]
                if names!=([key] if key else []):continue
                if not any(n.attrib=={"Type":"Skeleton","SubType":"SkeletonMissile"} for n in m.findall("./Locks//Item")):continue
                a=m.find("Align");p=m.find("./Align/Pivot");q=m.find("./Align/Position")
                if a is None or a.attrib!={"Axis":"X|Z","ShiftModelNode":"Ranged-Node2_1"} or p is None or q is None or p.attrib!={"Object":"Animation"} or q.attrib!={"Player":"Parent","Object":"Animation"}:continue
                start=int(m.get("FirstFrame","1"));last=int(m.get("EndFrame","0")) or raw["frames"]
                if not 0<start<=last<=raw["frames"] or flight["shift_model_node"] is not None:continue
                anchor=flight["anchor"];rot=m.find("Rotation");angle=0.
                if rot is not None:
                    rp=rot.find("Position")
                    if rp is None or rp.attrib!={"Player":"Me","Object":"Nodes","Part":"Ranged-Node2_1"}:continue
                    angle=float(rot.get("Angle"))
                def rotated_xy(p,origin,degrees):
                    rad=math.radians(degrees);c=math.cos(rad);s=math.sin(rad)
                    x=p[0]-origin[0];y=p[1]-origin[1]
                    return [origin[0]+x*c-y*s,origin[1]+x*s+y*c]
                # Project the original start clip on the preview clock at 60 Hz.
                # This is a visual approximation of the native named-node seed,
                # not a replacement for the live combat ShiftModelNode evaluator.
                points=[]
                # Keep the original depth and parent projection separate for
                # the Beast Axes solver; the ordinary missile route is unchanged.
                beast_trial_xyz=[];beast_trial_roots=[]
                is_beast_route=extra_child=="RangedShurikenWeapon" and fly_name=="ShurikenFly"
                start_poses=raw["points"][start-1:last]
                for tick in range(len(start_poses)*2):
                    i=tick//2;j=min(i+1,len(start_poses)-1);alpha=(tick%2)/2
                    pose=[[a+(b-a)*alpha for a,b in zip(p,q)] for p,q in zip(start_poses[i],start_poses[j])]
                    parent_i=min(first-1+birth+i,len(root_x)-1)
                    next_i=min(parent_i+1,len(root_x)-1)
                    root=root_x[parent_i]+(root_x[next_i]-root_x[parent_i])*alpha
                    points.append([[x-root,y] for x,y in (rotated_xy(p,pose[anchor],angle) for p in pose)])
                    if is_beast_route:
                        beast_trial_xyz.append([[*rotated_xy(p,pose[anchor],angle),p[2]] for p in pose])
                        beast_trial_roots.append(root)
                flight_start=len(points);origin=points[-1][anchor]
                cycle=flight["points"];mid=flight["mid_frames"];base=cycle[0][anchor]
                # The preview is finite and stops drawing at the actual viewport
                # edge; the 120-tick cap is a safety bound, not a source hit.
                period=len(cycle)*mid
                for tick in range(120 if extra_child else min(120,period)):
                    local=tick%period;i=local//mid;j=min(i+1,len(cycle)-1);alpha=(local%mid)/mid
                    pose=[[a+(b-a)*alpha for a,b in zip(p,q)] for p,q in zip(cycle[i],cycle[j])]
                    row=[]
                    for p in pose:
                        x,y=rotated_xy(p,base,flight["angle"])
                        drift=rotated_xy(cycle[-1][anchor],base,flight["angle"])
                        loops=tick//period
                        row.append([origin[0]+x-base[0]+(drift[0]-base[0])*loops+flight["velocity"][0]*.5*tick,
                                    origin[1]+y-base[1]+(drift[1]-base[1])*loops+flight["velocity"][1]*.5*tick+flight["shift_y"]])
                    points.append(row)
                    if is_beast_route:
                        root=beast_trial_roots[flight_start-1]
                        origin_z=beast_trial_xyz[flight_start-1][anchor][2]
                        beast_trial_xyz.append([[xy[0]+root,xy[1],
                            origin_z+p[2]-base[2]+(cycle[-1][anchor][2]-base[2])*loops+flight["velocity"][2]*.5*tick]
                            for xy,p in zip(row,pose)])
                        beast_trial_roots.append(root)
                if is_beast_route:
                    beast_preview_input["trial"]={"rig_track_xyz":beast_trial_xyz,
                        "parent_root_x":beast_trial_roots,"mid_frames":1,
                        "birth":birth,"flight_start":flight_start,
                        "source_move":child_name,"flight_move":fly_name,
                        "source_start_sha256":raw["sha256"],"source_flight_sha256":flight["sha256"]}
                children.append({"model":"CopyParentRanged","birth":birth,"points":points,
                    "source_move":child_name,"source_clip":track,"sample_mid_frames":1,
                    "stages":[{"move":child_name,"clip":track,"first":start,"end":last},
                              {"move":fly_name,"clip":flight["clip"],"first":flight["first"],"end":flight["end"],"mid_frames":mid}],
                    "flight_start":flight_start,"visuals":[]})
                continue
            if family=="trial:ranged:Blaster" and key in ("Blaster","BlasterEffect"):
                # The fitting room is a pose renderer, not a physical child
                # actor. Its named model node is taken from the authored
                # pose on every sample; native seed-state parity is not
                # established by this visual path.
                bullet=key=="BlasterEffect"
                child_name="RangedBlasterBullet" if bullet else "RangedBlasterModel"
                required=[{"Type":"Skeleton","Name":"SkeletonMissile"},
                    {"Name":"BlasterBullet","Type":"Weapon"} if bullet else {"CopyParentType":"Ranged","Type":"Weapon"}]
                options=pending_moves.get(child_name,[])
                if len(options)!=1 or [i.attrib for i in action.findall("Item")]!=required:
                    rejected.append([family,"wrong named blaster child"]);continue
                m=options[0];track=Path(m.get("FileName","")).stem.lower();raw=pending_tracks.get(track)
                if not raw or raw["nodes"]!=4 or m.get("MidFrames")!="2" or m.find("./Events/Birth") is None:continue
                if not any(n.get("Value")==key for n in m.findall(".//Conditions//Name")) or not any(n.get("Player")=="Parent" and n.get("Name")==move for n in m.findall(".//Conditions//CurrentAnimation")):continue
                lock_type={"Type":"Weapon","Name":"BlasterBullet"} if bullet else {"Type":"Weapon","SubType":"Blaster"}
                if not any(n.attrib==lock_type for n in m.findall("./Locks//Item")):continue
                a=m.find("Align");p=m.find("./Align/Pivot");q=m.find("./Align/Position")
                expected_align={"Axis":"X|Z"} if bullet else {"Axis":"X|Z","ShiftModelNode":"Ranged-Node2_1"}
                if a is None or a.attrib!=expected_align or p is None or q is None or p.attrib!={"Object":"Animation"} or q.attrib!={"Player":"Parent","Object":"Animation"}:continue
                if not any(d.attrib=={"Player":"Me","Event":"AnimationEnd"} for d in m.findall("./Actions/Delete")):continue
                start=int(m.get("FirstFrame","1"));last=int(m.get("EndFrame","0")) or raw["frames"]
                if not 0<start<=last<=raw["frames"]:continue
                points=[]
                for i,pose in enumerate(raw["points"][start-1:last]):
                    parent_i=min(first-1+birth+i,len(root_x)-1)
                    points.append([[p[0]-root_x[parent_i],p[1]] for p in pose])
                visuals=child_visuals(m,1-start,len(points),subtype=None if bullet else "Blaster",weapon_name="BlasterBullet" if bullet else None)
                seq="mgc_tonfa_guns_middle" if bullet else "mgc_tonfa_guns_start"
                if len(visuals)!=1 or visuals[0]["sequence"]!=seq or visuals[0]["birth"]!=(23 if bullet else 21)-start:
                    rejected.append([family,"original blaster atlas or event unavailable"]);continue
                for cue in m.findall("./Actions/Sound"):
                    if cue.get("Frame","").isdigit() and not list(cue) and not cue.get("Event"):
                        frame=birth+int(cue.get("Frame"))-start
                        if 0<=frame<=end-first:sounds.append({"frame":frame,"name":cue.get("Name",""),"voice":cue.get("Voice",""),"volume":float(cue.get("Volume","1"))})
                children.append({"model":"" if bullet else "CopyParentRanged","birth":birth,"points":points,
                    "source_move":child_name,"source_clip":track,"sample_mid_frames":2,
                    "stages":[{"move":child_name,"clip":track,"first":start,"end":last}],
                    "flight_start":0 if bullet else None,"visuals":visuals})
                continue
            if family=="trial:ranged:Mine" and key=="Mine":
                track="mine_start"
                required=[{"Type":"Skeleton","Name":"SkeletonMissile"},{"CopyParentType":"Ranged","Type":"Weapon"}]
                start_rows=[m for m in source_moves.iter("Move") if m.get("Name")=="MineStart"
                    and Path(m.get("FileName","")).stem.lower()==track
                    and m.get("MidFrames")=="2" and m.find("./Events/Birth") is not None
                    and any(n.attrib=={"Value":"Mine"} for n in m.findall("./Conditions/Name"))
                    and any(n.attrib=={"Type":"Weapon","SubType":"Mine"} for n in m.findall("./Locks/Item"))]
                idle_rows=[m for m in source_moves.iter("Move") if m.get("Name")=="MineIdle"
                    and Path(m.get("FileName","")).stem.lower()==track
                    and any(n.attrib=={"Player":"Me","Name":"MineStart"} for n in m.findall("./Events/AnimationEnd"))
                    and any(n.attrib=={"Type":"Weapon","SubType":"Mine"} for n in m.findall("./Locks/Item"))]
                if ([i.attrib for i in action.findall("Item")]!=required or len(start_rows)!=1 or len(idle_rows)!=1
                    or track not in child_tracks or "ShopRangedMineWeapon" not in child_models
                    or not any(n.attrib=={"Type":"Ranged","SubType":"Mine"} for n in rows[0].findall("./Locks/Item"))):
                    rejected.append([family,"mine trial source locks or clips unavailable"]);continue
                m=start_rows[0];idle=idle_rows[0]
                a=m.find("Align");p=m.find("./Align/Pivot");q=m.find("./Align/Position")
                ia=idle.find("Align");ip=idle.find("./Align/Pivot");iq=idle.find("./Align/Position")
                if (a is None or a.attrib!={"Axis":"X|Z"} or p is None or p.attrib!={"Object":"Animation"}
                    or q is None or q.attrib!={"Player":"Parent","Object":"Animation"}
                    or ia is None or ia.attrib!={"Axis":"X|Z"} or ip is None or ip.attrib!={"Object":"Nodes","Part":"Ranged-Node2_1"}
                    or iq is None or iq.attrib!={"Player":"Me","Object":"Pivot"}
                    or idle.get("MidFrames")!="20" or idle.find("Velocity") is not None
                    or not any(d.attrib=={"Player":"Me","Event":"Strike"} for d in m.findall("./Actions/Delete"))):
                    rejected.append([family,"mine trial source alignment or lifetime not verified"]);continue
                raw=child_tracks[track]["points"];start=int(m.get("FirstFrame","1"));last=int(m.get("EndFrame","0")) or len(raw)
                idle_first=int(idle.get("FirstFrame","1"));idle_last=int(idle.get("EndFrame","0")) or len(raw)
                if not (0<start<=last<=len(raw) and 0<idle_first<=idle_last<=len(raw) and "Ranged-Node2_1" in missile_nodes):
                    rejected.append([family,"mine trial source frame window or anchor unavailable"]);continue
                # Preserve the finite source throw and its aligned idle pose.
                # Shop has no strike target: the preview owns the child's lifetime.
                world=[list(map(list,pose)) for pose in raw[start-1:last]]
                anchor=missile_nodes["Ranged-Node2_1"]
                origin=world[-1][anchor][0];ref=raw[idle_first-1][anchor][0]
                # MidFrames=20 versus the parent/throw's MidFrames=2.
                # Sample the original idle window at the same preview clock.
                remaining=max(0,end-first+1-birth-len(world))
                for i in range(remaining):
                    pos=min(i*2/20,idle_last-idle_first)
                    lo=idle_first-1+int(pos);hi=min(lo+1,idle_last-1);t=pos-int(pos)
                    world.append([[raw[lo][j][0]*(1-t)+raw[hi][j][0]*t+origin-ref,
                                   raw[lo][j][1]*(1-t)+raw[hi][j][1]*t] for j in range(4)])
                points=[]
                for i,pose in enumerate(world[:end-first+1-birth]):
                    parent_i=min(first-1+birth+i,len(root_x)-1)
                    points.append([[p[0]-root_x[parent_i],p[1]] for p in pose])
                children.append({"model":"ShopRangedMineWeapon","birth":birth,"points":points,
                    "source_move":m.get("Name"),"source_clip":track,
                    "stages":[{"move":m.get("Name"),"clip":track,"first":start,"end":last},
                              {"move":idle.get("Name"),"clip":track,"first":idle_first,"end":idle_last}],
                    "flight_start":None,"visuals":[]})
                continue
            if family.startswith("ranged:") and family.split(":",1)[1] in ranged_groups and not key:
                group=ranged_groups[family.split(":")[1]];track=group["track"]
                required=[{"Type":"Skeleton","Name":"SkeletonMissile"},{"CopyParentType":"Ranged","Type":"Weapon"}]
                candidates=[m for m in source_moves.iter("Move") if m.get("Name")==group["child"]
                    and Path(m.get("FileName","")).stem.lower()==track and m.get("MidFrames")=="2"
                    and m.find("./Events/Birth") is not None
                    and any(n.attrib=={"Player":"Parent","Name":move} for n in m.findall("./Conditions/CurrentAnimation"))
                    and any(n.attrib=={"Type":"Skeleton","SubType":"SkeletonMissile"} for n in m.findall("./Locks/Item"))]
                lock=rows[0].find("Locks")
                subtypes={i.get("SubType") for i in lock.iter("Item") if i.get("Type")=="Ranged" and i.get("SubType")}
                if [i.attrib for i in action.findall("Item")]!=required or len(candidates)!=1 or track not in child_tracks or subtypes!=group["subtypes"]:
                    rejected.append([family,"ranged source child lock or track unavailable"]);continue
                m=candidates[0];a=m.find("Align");p=m.find("./Align/Pivot");q=m.find("./Align/Position")
                expected_align={"Axis":"X|Z"}
                if group.get("shift_model_node"):expected_align["ShiftModelNode"]=group["shift_model_node"]
                if a is None or a.attrib!=expected_align or p is None or q is None or p.attrib!={"Object":"Animation"} or q.attrib!={"Player":"Parent","Object":"Animation"} or not any(d.attrib=={"Player":"Me","Event":"AnimationEnd"} for d in m.findall("./Actions/Delete")):
                    rejected.append([family,"ranged source alignment or lifetime not verified"]);continue
                raw=child_tracks[track]["points"];start=int(m.get("FirstFrame","1"));last=int(m.get("EndFrame","0")) or len(raw)
                if not 0<start<=last<=len(raw):continue
                points=[]
                for i,pose in enumerate(raw[start-1:last]):
                    parent_i=min(first-1+birth+i,len(root_x)-1)
                    points.append([[p[0]-root_x[parent_i],p[1]] for p in pose])
                if family=="ranged:Light" and beast_preview_input:
                    # Preserve all four authored XYZ channels and the exact
                    # parent-root projection used by the shop child renderer.
                    authored_channels=len(raw[start-1])
                    rig_names=beast_preview_input["rig_order"]
                    physical_names=beast_preview_input["constructor_local_seeds"]
                    if (authored_channels!=len(rig_names) or len(physical_names)!=8
                            or set(rig_names)&set(physical_names)):
                        raise ValueError("Beast Axes authored rig and physical node declarations disagree")
                    beast_preview_input.update({"source_move":m.get("Name"),"source_clip":track,
                        "source_clip_sha256":child_tracks[track]["sha256"],"birth":birth,"mid_frames":2,
                        "authored_channels":authored_channels,
                        "rig_track_xyz":[[list(p) for p in pose] for pose in raw[start-1:last]],
                        "parent_root_x":[root_x[min(first-1+birth+i,len(root_x)-1)] for i in range(last-start+1)],
                        "source_first":start,"source_end":last,
                        "source_align":dict(a.attrib),"source_pivot":dict(p.attrib),"source_position":dict(q.attrib),
                        "source_create_frame":int(action.attrib["Frame"]),
                        "source_create_items":[dict(item.attrib) for item in action.findall("Item")],
                        "source_parent_first":first,"source_parent_mid_frames":mid,
                        "source_parent_clip_sha256":sha(b),
                        "source_parent_birth_root_xyz":root_xyz[first-1+birth],
                        "source_parent_root_xyz":[root_xyz[min(first-1+birth+i,len(root_xyz)-1)] for i in range(last-start+1)],
                        # Audit 11 verifies the empty direct declarations.
                        "velocity_source":{"leaf":None if m.find("Velocity") is None else dict(m.find("Velocity").attrib),
                                           "templates":list(filter(None,m.get("Template","").split("|"))),
                                           "effective":source_move_velocity(m,source_templates),
                                           "parent_effective":source_move_velocity(rows[0],source_templates)}})
                    for key in ("effective","parent_effective"):
                        value=beast_preview_input["velocity_source"][key]
                        if value is None or value["velocity"]!=[0.,0.,0.] or value["acceleration"]!=[0.,0.,0.]:
                            raise ValueError("Beast Axes source Velocity contract changed")
                    # Enqueue zero is verified, independently of alignment.
                    beast_preview_input["enqueue_shift_verified"]=True
                children.append({"model":"CopyParentRanged","birth":birth,"points":points,"source_move":m.get("Name"),"source_clip":track,
                    "stages":[{"move":m.get("Name"),"clip":track,"first":start,"end":last}],"flight_start":None,"visuals":[]})
                continue
            if family=="ranged:Mine" and not key:
                track="shop_ranged_mine_weapon"
                candidates=[m for m in source_moves.iter("Move") if m.get("Name")=="ShopRangedMineWeapon"
                    and Path(m.get("FileName","")).stem.lower()==track
                    and m.find("./Events/Birth") is not None
                    and any(n.attrib=={"Player":"Parent","Name":"ShopRangedMinePlayer"} for n in m.findall("./Conditions/CurrentAnimation"))]
                required=[{"Type":"Skeleton","Name":"SkeletonMissile"},{"CopyParentType":"Ranged","Type":"Weapon"}]
                if [i.attrib for i in action.findall("Item")]!=required or len(candidates)!=1 or track not in child_tracks or "ShopRangedMineWeapon" not in child_models:
                    rejected.append([family,"mine source child lock or track unavailable"]);continue
                m=candidates[0];a=m.find("Align");p=m.find("./Align/Pivot");q=m.find("./Align/Position")
                if a is None or a.attrib!={"Axis":"X|Z"} or p is None or q is None or p.attrib!={"Object":"Animation"} or q.attrib!={"Player":"Parent","Object":"Animation"} or not any(d.attrib=={"Player":"Me","Event":"AnimationEnd"} for d in m.findall("./Actions/Delete")):
                    rejected.append([family,"mine source alignment or lifetime not verified"]);continue
                raw=child_tracks[track]["points"];start=int(m.get("FirstFrame","1"));last=int(m.get("EndFrame","0")) or len(raw)
                if not 0<start<=last<=len(raw):continue
                points=[]
                for i,pose in enumerate(raw[start-1:last]):
                    parent_i=min(first-1+birth+i,len(root_x)-1)
                    points.append([[p[0]-root_x[parent_i],p[1]] for p in pose])
                children.append({"model":"ShopRangedMineWeapon","birth":birth,"points":points,"source_move":m.get("Name"),"source_clip":track,
                    "stages":[{"move":m.get("Name"),"clip":track,"first":start,"end":last}],"flight_start":None,"visuals":[]})
                continue
            if not key and any(i.get("Name")=="SkeletonShogunWakidzashi" for i in action.findall("Item")):key="ShogunWakidzashi"
            if key=="FireBatonsFlame" and family=="trial:FireBatons":
                candidates=[m for m in source_moves.iter("Move") if m.get("Name")=="FireBatonsSuperSlashFlame"
                    and m.find("./Events/Birth") is not None and m.get("MidFrames")=="2"
                    and any(n.get("Value")==key for n in m.findall("./Conditions/Name"))
                    and any(n.get("Player")=="Parent" and n.get("Name")==move for n in m.findall(".//CurrentAnimation"))]
                track="fire_sticks_maigc"
                if len(candidates)!=1 or track not in child_tracks or not magic_verified:
                    rejected.append([family,"FireBatonsFlame source track, rig or birth condition unavailable"]);continue
                m=candidates[0];a=m.find("Align");p=m.find("./Align/Pivot");q=m.find("./Align/Position")
                # Original host run 601: the child owns only an attack interval
                # and Delete on AnimationEnd. Both visible effects are on
                # ShopFireBatonsSuperSlash; never duplicate them on the child.
                c=m.find("Conditions");op=c.find("Operator")
                if (c.attrib or len(c)!=2 or c[0].tag!="Name" or c[0].attrib!={"Value":key}
                    or op is None or op.attrib!={"Type":"Or"} or len(op)!=2
                    or any(n.tag!="CurrentAnimation" or list(n) for n in op)
                    or {tuple(sorted(n.attrib.items())) for n in op}!={tuple(sorted({"Player":"Parent","Name":v}.items())) for v in ("FireBatonsSuperSlash","ShopFireBatonsSuperSlash")}
                    or m.find("Actions") is None or len(m.find("Actions"))!=1
                    or m.find("./Actions/Delete") is None):
                    rejected.append([family,"FireBatonsFlame child condition or action differs from verified source"]);continue
                if a is None or a.attrib!={"Axis":"X|Y|Z"} or p is None or q is None or p.attrib!={"Object":"Animation"} or q.attrib!={"Player":"Parent","Object":"Animation"}:
                    rejected.append([family,"FireBatonsFlame alignment unsupported"]);continue
                if Path(m.get("FileName","")).stem.lower()!=track or not any(d.attrib=={"Player":"Me","Event":"AnimationEnd"} for d in m.findall("./Actions/Delete")) or not any(e.get("Name")=="Magic-Edge6_1" for e in m.findall(".//AttackingParts/Edge")) or [i.get("Name") for i in action.findall("Item")]!=["SkeletonMagic"]:
                    rejected.append([family,"FireBatonsFlame source deletion or attack rig mismatch"]);continue
                raw=child_tracks[track]["points"];start=int(m.get("FirstFrame","1"));last=int(m.get("EndFrame","0"))
                if not 0<start<=last<=len(raw):continue
                points=[]
                for i,row in enumerate(raw[start-1:last]):
                    parent_i=min(first-1+birth+i,len(root_x)-1)
                    points.append([[p[0]-root_x[parent_i],p[1]] for p in row])
                children.append({"model":"","birth":birth,"points":points,"source_move":m.get("Name"),"source_clip":track,
                    "stages":[{"move":m.get("Name"),"clip":track,"first":start,"end":last}],
                    "flight_start":None,"visuals":[],"collision_only":True,"sample_mid_frames":int(m.get("MidFrames"))})
                continue
            if key=="RifleShot" and family=="trial:Rifle":
                candidates=[m for m in source_moves.iter("Move") if m.get("Name")=="RifleShotStart"
                    and m.find("./Events/Birth") is not None and m.get("MidFrames")=="2"
                    and any(n.get("Value")==key for n in m.findall("./Conditions/Name"))]
                if len(candidates)!=1 or "kunai_fly" not in child_tracks:continue
                m=candidates[0];a=m.find("Align");p=m.find("./Align/Pivot");q=m.find("./Align/Position")
                if a is None or a.attrib!={"Axis":"X|Y|Z"} or p is None or q is None:continue
                if p.attrib!={"Object":"Nodes","Part":"Ranged-Node2_1"} or q.attrib!={"Player":"Parent","Object":"Nodes","Part":"Weapon-Node2_1","ShiftY":"-5"}:continue
                anchor=missile_nodes.get("Ranged-Node2_1");parent=nodes.get("Weapon-Node2_1")
                if anchor is None or parent is None:
                    rejected.append([family,"RifleShot named alignment node unavailable"]);continue
                raw=child_tracks["kunai_fly"]["points"];start=int(m.get("FirstFrame","1"));last=int(m.get("EndFrame","0"))
                if not 0<start<=last<=len(raw):continue
                target=frames[first-1+birth][parent];origin=raw[start-1][anchor]
                points=[[[target[0]+p[0]-origin[0],target[1]-5+p[1]-origin[1]] for p in row] for row in raw[start-1:last]]
                flight=flight_stage(key,m.get("Name"),points,"kunai_fly")
                if flight is None:
                    rejected.append([family,"RifleShot middle transition not verified"]);continue
                stage_meta,middle=flight
                # Start has a finite authored window; Middle is a repeating
                # flight stage, so do not invent its terminal AnimationEnd.
                boundary=stage_meta["flight_start"]
                visual=child_visuals(m,0,len(points),stage_bounds=(0,boundary,start))
                visual+=child_visuals(middle,boundary,len(points),stage_bounds=(boundary,None,stage_meta["first"]))
                if not visual:
                    rejected.append([family,"RifleShot atlas effects unavailable"]);continue
                for cue in m.findall("./Actions/Sound"):
                    if cue.get("Frame","").isdigit() and not list(cue) and not cue.get("Event"):
                        frame=birth+int(cue.get("Frame"))-start
                        if 0<=frame<=end-first:sounds.append({"frame":frame,"name":cue.get("Name",""),"voice":cue.get("Voice",""),"volume":float(cue.get("Volume","1"))})
                children.append({"model":"","birth":birth,"points":points,"source_move":m.get("Name"),"source_clip":"kunai_fly",
                    "stages":[{"move":m.get("Name"),"clip":"kunai_fly","first":start,"end":last},stage_meta],
                    "flight_start":stage_meta["flight_start"],"visuals":visual})
                continue
            stage={"ShogunWakidzashi":"ShogunWakidzashi","GlaivebowArrow":"GlaivebowArrowStart"}.get(key)
            if stage is None or key not in child_models:continue
            choices=[m for m in source_moves.iter("Move") if m.get("Name")==stage
                and any(c.get("Player")=="Parent" and c.get("Name")==move for c in m.findall(".//CurrentAnimation"))]
            if len(choices)!=1:continue
            m=choices[0];track=Path(m.get("FileName","")).stem.lower()
            if track not in child_tracks:continue
            pos=m.find("./Align/Position");pivot=m.find("./Align/Pivot")
            if pos is None or pivot is None or pos.get("Player")!="Parent" or pos.get("Object")!="Animation" or pivot.get("Object")!="Animation":continue
            start=int(m.get("FirstFrame","1"));last=int(m.get("EndFrame",str(len(child_tracks[track]["points"]))))
            if not 0<start<=last<=len(child_tracks[track]["points"]):continue
            # Keep raw authored child points, project into the parent's
            # root-relative preview convention for each corresponding frame.
            points=[]
            for i,raw in enumerate(child_tracks[track]["points"][start-1:last]):
                parent_i=min(first-1+birth+i,len(root_x)-1)
                points.append([[p[0]-root_x[parent_i]+float(pos.get("ShiftX","0")),p[1]+float(pos.get("ShiftY","0"))] for p in raw])
            stages=[{"move":stage,"clip":track,"first":start,"end":last}]
            flight_start=None;visuals=[]
            if key=="GlaivebowArrow":
                flight=flight_stage(key,stage,points,"glaivebow_super_slash_arrow_middle")
                if flight is not None:
                    stage_meta,middle=flight;stages.append(stage_meta);flight_start=stage_meta["flight_start"]
                    visuals=child_visuals(middle,flight_start,len(points))
                else:rejected.append([family,"Glaivebow middle transition not verified"])
            children.append({"model":key,"birth":birth,"points":points,"source_move":stage,
                             "first":start,"end":last,"source_clip":track,"stages":stages,"flight_start":flight_start,"visuals":visuals})
        source_first,source_end=first,end
        if trial:
            # Trim a private alias, not the shared combat clip.
            frames=frames[first-1:end];zframes=zframes[first-1:end];root_x=root_x[first-1:end]
            count=len(frames);first,end=1,count
        name=("rf_shop_trial_"+k+"_"+str(source_first)+"_"+str(source_end)) if trial else "rf_shop_"+k
        if name not in written:
            assert isinstance(idx,dict),"shop animation index overwritten before clip import"
            assert name not in idx
            idx[name]=len(blob);blob+=struct.pack("<I",count)
            for f in frames:
                blob+=struct.pack("<H",len(f))
                for x,y in f:blob+=struct.pack("<ff",x,y)
            written[name]=sha(b);depth[name]=zframes;shop_root_tracks[name]=root_x
        else:assert written[name]==sha(b)
        specs[family]={"clip":name,"first_frame":first,"end_frame":end,"mid_frames":mid,
                       "source_move":move,"source_bundle":bundle,"sha256":sha(b),"nodes":len(frames[0]),
                       "source_first":source_first,"source_end":source_end,"try_on_end":trial,
                       "sounds":sounds,"effects":effects,"named_effect_stops":named_effect_stops,"children":children,"shakes":shakes,"deferred_actions":deferred}
    # Audit 19 verifies the factory and parent vector handoff, but not
    # the conversion from that actor vector to physical node world fields.
    if beast_preview_input and apk.is_file():
        with zipfile.ZipFile(apk) as native_apk:
            native_blob=native_apk.read("lib/arm64-v8a/libil2cpp.so")
        assert sha(native_blob)=="989303f321fc6abfc8dc4e7a15fb348b5038adc2a042b93aa7f7d36de98ed4d9"
        def birth_native_read(addr,n):
            ph=struct.unpack_from("<Q",native_blob,32)[0]
            es,ct=struct.unpack_from("<HH",native_blob,54)
            for i in range(ct):
                k,fl,o,v,_,fs,_,_=struct.unpack_from("<IIQQQQQQ",native_blob,ph+i*es)
                if k==1 and fl&1 and v<=addr and addr+n<=v+fs:
                    return native_blob[o+addr-v:o+addr-v+n]
            raise ValueError(hex(addr))
        assert sha(birth_native_read(0x33a111c,0x1ec))=="a41936d5986336284404f1f60c425379b12c9f27ed5a98007be6a419b397dad4"
        edges=[(0x34ea930,0x33a111c,0x25),(0x33a5cbc,0x33a111c,0x25),
               (0x33a11d0,0x33a1308,0x25),(0x33a1214,0x3135c4c,0x25),
               (0x3135c50,0x33987c0,0x05),(0x33a12b4,0x33a1a44,0x25),
               (0x33a1a64,0x2fa6690,0x05),(0x33a12e8,0x33a1a6c,0x25)]
        for site,target,opcode in edges:
            word,=struct.unpack("<I",birth_native_read(site,4))
            imm=word&0x3ffffff
            if imm&0x2000000:imm-=0x4000000
            assert word>>26==opcode and site+4*imm==target,hex(site)
        beast_preview_input["native_factory_evidence"]={
            "native_sha256":sha(native_blob),
            "edges":[[site,target] for site,target,_ in edges],
            "parent_vector_field":0x408,"vector_component_offsets":[0x10,0x14,0x18],
            "vector_semantics_verified":False,"world_birth_verified":False}
        # A factory match reuses the actor's model. The reset drops its old
        # controllers while retaining +0x250, then passes that model to both
        # constructors. A new controller is not a new set of physical nodes.
        reuse_regions={
            "existing_child_lookup":(0x33a1180,0x48,"60887ceb74c4c6ed12a28fa750fca9eaf19dab712fe699ac146b627fdb6fda07"),
            "existing_model_dispatch":(0x33a126c,0x34,"cd95b09d0cb049aeaa2843b91e675eb222d8dbe291f944251f9ededef4a3ded1"),
            "slot_six_rebind":(0x33a7cb0,0x10,"470f9f0271866124421092a1e6ff00f4b22a9240c9659e64d4fb593c92fb0060"),
            "retain_or_release_model":(0x339878c,0x10,"7827d4cbbd1c9e62458a3471db8db113e48cd649bdfbb27a9afd706ab3e91a2b"),
            "rebind_model_controllers":(0x33a3bf0,0x98,"8a75a9f12a6bbeedf69de76a4a9411a148bd66fa40bec1f590b0839df07e5928"),
            "solver_keeps_model_reference":(0x354b274,0x18,"64f70b472db4423e00a2f243ae1c9024fa73da279caf2e64d2566b7ae3d4231b"),
        }
        for label,(addr,size,digest) in reuse_regions.items():
            assert sha(birth_native_read(addr,size))==digest,label
        beast_preview_input["native_factory_reuse"]={
            "actor_model_field":0x250,"factory_virtual_slot_offset":0x198,
            "solver_field":0x280,"animation_controller_field":0x290,
            "rebind_cleanup_releases_model":False,"world_pose_at_rebind_verified":False,
            "verified_regions":{label:[addr,size,digest] for label,(addr,size,digest) in reuse_regions.items()}}
        # Controller recreation tail-calls the model initializer. The
        # initializer can modify the retained nodes before the animation writer.
        rebind_pose_regions={
            "read_config_target_and_tail_call":(0x33a4018,0x28,"e7197b64d1df6e1135a95ab3eb283ae0c2b707c820a8063ff8e51e86d6b6a4f2"),
            "shift_then_run_solver_and_copy_previous":(0x33a0070,0x64,"5c2374ddb2fc9436fe7e8fa363e7b46a5e323d5827f6c64bcda83df3b0e1972a"),
            "resolve_pivot_and_subtract_both_fields":(0x32b852c,0x7c,"31312a163bd3b34f5dd147e4b8230b35b52123ab07718caa29587920ac87274a"),
            "apply_separate_deltas":(0x32b861c,0x34,"730a47e56887187672fa9c000365cbfd74f8af43a688b5143d1fb022521ad874"),
        }
        for label,(addr,size,digest) in rebind_pose_regions.items():
            assert sha(birth_native_read(addr,size))==digest,label
        beast_preview_input["native_rebind_pose"]={
            "config_field":0x148,"target_field":0x88,"default_pivot_name_field":0x48,
            "shift_site":0x33a0088,"solver_site":0x33a0098,"copy_previous_site":0x33a00cc,
            "live_target_and_pivot_verified":False,
            "verified_regions":{label:[addr,size,digest] for label,(addr,size,digest) in rebind_pose_regions.items()}}
        frame_edges=[(0x347e79c,0x2fa6964,0x25),(0x347fe8c,0x2fa67ec,0x25),
                     (0x347feac,0x2fa6c98,0x05),(0x3480758,0x347fe1c,0x25),
                     (0x34807dc,0x332115c,0x25),(0x3480818,0x2fa6f44,0x25),
                     (0x348082c,0x2fa6c98,0x25),(0x348083c,0x3321460,0x25),
                     (0x348084c,0x332143c,0x25)]
        for site,target,opcode in frame_edges:
            word,=struct.unpack("<I",birth_native_read(site,4))
            imm=word&0x3ffffff
            if imm&0x2000000:imm-=0x4000000
            assert word>>26==opcode and site+4*imm==target,hex(site)
        beast_preview_input["native_frame_writer_evidence"]={
            "edges":[[site,target] for site,target,_ in frame_edges],
            "offset_field":0xf8,"movement_field":0x100,"factor_field":0x110,
            "skip_model_field":0x3c,"skip_node_field":0xa9,
            "world_birth_verified":False}
        # Normal entry disables the sampled-frame writer until the working
        # interval is built. Its initial offset is independent of Align.
        entry_regions={
            "align_position_from_parent":(0x347d9c8,0x10,"8d4e8a95af89bd3332b31346a682c4033ad305f6daccb1ea02eeb78864b7252d"),
            "align_named_shift_guard":(0x347db78,0x10,"21ba7923602928f87e8a4bf8a7c88eacbda6c3cf4f2a9a8bbe8bca2cf9fc571a"),
            "is_null_or_empty":(0x2d0e424,0x1c,"fbf9e22841ddaf4ceb0bfd4b5244e5927687a67e5240719de77d2325aab6e8d1"),
            "reset_frame_state":(0x347e778,0x28,"85f39c6aef576b200b8499e005bbea3b71eb5a265e55fadb22b7026bbd3dbb5f"),
            "zero_vector":(0x2fa6964,0xc,"8b1efbdfb7f6d7330323c090ea01b13aaab45584a1d0ae7ad685038d1d03e91e"),
            "frame_writer_gate":(0x347d1a8,0x50,"bd7eace8a7e9b501a16ba65dfc4cd8bc1cfa2c1a573cb804d66f303b36aa33a9"),
            "reset_cursor_after_sampling":(0x347d120,0x20,"6bfb90b70343b82cbb3c6b323f95c60989c4352b2cd13e73807ad4c501f71666"),
            "build_interval_before_write":(0x3481b10,0x2c,"b709980f6325589e41ad644892bc4143fdaf00ea375ad4f1c7e0f10da337a7b7"),
        }
        for label,(addr,size,digest) in entry_regions.items():
            assert sha(birth_native_read(addr,size))==digest,label
        assert beast_preview_input["source_align"]=={"Axis":"X|Z"}
        assert beast_preview_input["source_position"]=={"Player":"Parent","Object":"Animation"}
        beast_preview_input["native_frame_entry"]={
            "named_model_shift":False,"parent_alignment_field":0xf0,
            "initial_offset":[0.,0.,0.],"initial_sample_cursor":0x7fffffff,
            "rebuilt_sample_cursor":0,
            "verified_regions":{label:[addr,size,digest] for label,(addr,size,digest) in entry_regions.items()}}
        # The writer uses the same ordinal for the model list and the sample
        # row. The frame cursor is used only within the row. The authored track
        # and renderer orders above do not establish this combined list's order.
        sample_regions={
            "resize_rows_from_move":(0x347e748,0x28,"0d29e8f05d2f0569602c9c34d1936f3051f6cc81c68da6285753177d2c79e980"),
            "move_row_count_getter":(0x33ed0e0,0x10,"af151af1dd423f3b2144fad5b6a9d7d33e62920c0464c8a0ce3db3426d1d9958"),
            "resize_count_comparison":(0x1e9d61c,0x18,"87c0c93ba9c23aa157f0c78c4be8e7c567c7bf57f732dc4186d09567663c18d0"),
            "ordered_model_list":(0x32b6434,0x1c,"39dbaa7a2463c3b0f1edd00dd3a1df26d3e0676707ed5727f29d04815c27d414"),
            "model_node_by_row":(0x3480780,0x2c,"4d78ff467cf50131946f0558517d4beed63919bb7ac01a7a2172f61dece62663"),
            "sample_by_row_and_cursor":(0x34807e0,0x28,"b53197b4cfc7ecb7bee9bf8d8814050a4eda3b45a4a83a6cc466d52534180d0e"),
        }
        for label,(addr,size,digest) in sample_regions.items():
            assert sha(birth_native_read(addr,size))==digest,label
        beast_preview_input["native_sample_binding"]={
            "row_count_source_field":0xb8,"row_list_field":0x138,
            "frame_cursor_field":0x140,"combined_order_verified":False,
            "verified_regions":{label:[addr,size,digest] for label,(addr,size,digest) in sample_regions.items()}}
        with zipfile.ZipFile(apk) as native_apk:
            metadata=[n for n in native_apk.namelist() if n.endswith("/global-metadata.dat")]
            assert len(metadata)==1
            md_blob=native_apk.read(metadata[0])
        def birth_data_read(addr,n):
            ph=struct.unpack_from("<Q",native_blob,32)[0]
            es,ct=struct.unpack_from("<HH",native_blob,54)
            for i in range(ct):
                k,fl,o,v,_,fs,_,_=struct.unpack_from("<IIQQQQQQ",native_blob,ph+i*es)
                if k==1 and not fl&1 and v<=addr and addr+n<=v+fs:
                    return native_blob[o+addr-v:o+addr-v+n]
            raise ValueError(hex(addr))
        header=struct.unpack_from("<64I",md_blob)
        assert header[:2]==(0xfab11baf,31)
        lit_off,lit_size,data_off,data_size=header[2:6]
        def birth_literal(slot):
            ptr,=struct.unpack("<Q",birth_data_read(slot,8))
            token,=struct.unpack("<Q",birth_data_read(ptr,8))
            assert not token>>32 and token&0xe0000001==0xa0000001,hex(slot)
            literal_index=(token&0x1fffffff)>>1
            assert literal_index<lit_size//8,hex(slot)
            length,offset=struct.unpack_from("<II",md_blob,lit_off+literal_index*8)
            assert offset+length<=data_size,hex(slot)
            return md_blob[data_off+offset:data_off+offset+length].decode("utf-8")

        # The equipment receiver registers the target type. The document
        # builder emits Skeleton before Weapon, and the XML parser assigns
        # +0x54 from Count before appending each concrete node. MacroNode
        # uses its own list. Retain the expected order at this boundary.
        composition_regions={
            "first_authored_row_count":(0x33f2d3c,0x30,"9667d074ab4c898946c7dc6bbff114edd7fd3a401ae66d9187e489d89b8488dc"),
            "equipment_slots":(0x316f864,0x40,"a819b764f8d5f1590dbfba2cbd738e5e7f663e5c7c36db581f3d0ac0e1200996"),
            "document_append_order":(0x316fffc,0x144,"8ea4c62b0975a891a1dd72a9aa4d2990b0cc72a8a513165a68e0bd8b647f8a54"),
            "document_loader":(0x31feeec,0xc8,"9eecd3afe1995f03a78f339d5baef74a93f7c534e9ad5b8679bd2eb0c667a293"),
            "enumerate_nodes":(0x31fdb98,0x110,"deb74c73073f4db5ce53b19a343c311548b6e33cfcfc7acd8910f2a48492a09d"),
            "concrete_node_types":(0x31fe0ec,0x4c,"364a84f582d91cae392f6f976fa62e5c5ad2993beec010053d9affb4356281a3"),
            "index_from_count":(0x31fe39c,0x1c,"c9b7736b241c09e17e40ce90e9c51f3ed348e7d2b41e5ea53f80233d45da5d3b"),
            "append_concrete_node":(0x31fe590,0x70,"b17259af0da5f9b2acd4fda19148358219b1ffdbc91de9e2e7e249b37ba09e35"),
        }
        for label,(addr,size,digest) in composition_regions.items():
            assert sha(birth_native_read(addr,size))==digest,label
        document_types=[birth_literal(0x40b9d40),birth_literal(0x40b8480)]
        assert document_types==["Skeleton","Weapon"]
        assert [item["Type"] for item in beast_preview_input["source_create_items"]]==document_types
        concrete_types={birth_literal(0x40ca3a0),birth_literal(0x40ca368)}
        assert concrete_types=={"CenterOfMass","Node"}
        assert birth_literal(0x40ca388)=="MacroNode"
        model_name=axe_geometry_audit["RANGED_BEAST_AXES"]["model"]
        document_nodes={};model_headers={}
        for name in ("mdl_skeleton_missile",model_name):
            root=ET.parse(R/"source_data/equipment"/(name+".xml")).getroot()
            document_nodes[name]=[node.tag for node in root.find("Nodes") if node.get("Type") in concrete_types]
            # The actual XML is extracted from Unity bundles by the existing
            # importer. Audit 25's loose APK-file inventory was empty.
            model_headers[name]={"sha256":sha((R/"source_data/equipment"/(name+".xml")).read_bytes()),
                "root":root.tag,"attributes":dict(root.attrib),
                "header":[{"tag":e.tag,"attributes":dict(e.attrib),"text":(e.text or "").strip()}
                          for e in root if e.tag not in ("Nodes","Edges","Figures") and len(e)==0],
                "concrete_nodes":document_nodes[name]}
        appended=[node for nodes in document_nodes.values() for node in nodes]
        assert len(appended)==len(set(appended)),"ambiguous Beast Axes parser node names"
        physical=beast_preview_input["constructor_local_seeds"]
        assert set(physical)<=set(document_nodes[model_name])
        beast_preview_input["native_model_composition"]={
            "document_types":document_types,"xml_append_order":appended,
            "physical_xml_indices":{name:i for i,name in enumerate(appended) if name in physical},
            "animated_xml_prefix":appended[:beast_preview_input["authored_channels"]],
            "post_load_order_verified":False}
        # Audit 25: the factory configuration construction precedes model
        # initialization, and the parent +0x408 copy follows it.
        config_regions={"child_configuration":(0x33a1308,0x33c,"4c45b1207a74ed4cb22cff1fd5080bc6ec2f1d27ecb4fb7cfe099768be1fe2f3"),
            "configuration_constructor_window":(0x35432cc,0x400,"43253acf55962387df851392b2846c5ec9deb6051ef1d781a3ac3893e3874dc3"),
            "configuration_assignment_window":(0x3399ed0,0x140,"eec8024300ddc5f3861542f07fbcfa86b5d711e9ab9e1c1da3fcea24f05f973d"),
            "model_recenter":(0x32b84a8,0x1dc,"e36dffa2e0b16357f42f198dfda79bedb87e2913ea9eab6b5a91cfa7d9ffc49d"),
            "post_solver_copy":(0x32b8354,0x154,"bf73b7730d3936ecfb93ae61d67f5dcb7a5c41401b6de7e5c736d9bae9c5ac49")}
        for label,(addr,size,digest) in config_regions.items():
            assert sha(birth_native_read(addr,size))==digest,label
        # Audit 27 recovered the complete constructor. The immediate
        # 0xc2c80000 is passed in all three float registers to 0x2fa625c
        # and the result is stored at configuration +0x88.
        assert sha(birth_native_read(0x316f958,0x650))=="a213b6203f08da949e8bf2e56730d2a0d5f9321ac6e1c325babc04005a747026"
        default_target_bits=0xc2c80000
        default_target=struct.unpack("<f",struct.pack("<I",default_target_bits))[0]
        assert default_target==-100.
        # Audit 29: the actual original settings name is NPivot.
        # Audit 24's lookup has a separate default-pivot pointer in
        # model+0x10 -> +0x10. XML-name absence alone does not prove null.
        with zipfile.ZipFile(apk) as native_apk:
            pivot_settings_raw=native_apk.read("assets/sfml_data/mod/gamedata/internalSettings.xml")
        assert sha(pivot_settings_raw)=="c69865a003630d71feae3959c6bf741361c0e943abe43602a41a5bddd4d65148"
        pivot_settings=[e for e in ET.fromstring(pivot_settings_raw).iter() if e.tag=="PivotNode"]
        assert len(pivot_settings)==1 and pivot_settings[0].attrib=={"Name":"NPivot"}
        effective_pivot_name=pivot_settings[0].attrib["Name"]
        # Audit 31: the loader invokes cached pivot initialization after
        # document enumeration, before model finalization helpers.
        assert sha(birth_native_read(0x32b8718,0xc8))=="ef6724c2ebac266f17950abbd064554e6a3f4a84bbdd11be05d1a24694718007"
        pivot_load_edges=[(0x31ff138,0x32b8718),(0x31ff144,0x32b6940),
                          (0x31ff154,0x32b5df8),(0x31ff160,0x32b640c),(0x31ff16c,0x32b70e8)]
        for site,target in pivot_load_edges:
            word,=struct.unpack("<I",birth_native_read(site,4))
            assert word>>26==0x25
            delta=word&0x3ffffff
            if delta&0x2000000:delta-=0x4000000
            assert site+delta*4==target
        # Export the actual instruction words in the decisive birth path.
        # Hashes and call-edge assertions alone cannot resolve the runtime
        # target override or special/cached pivot branch. Keep addresses
        # and bytes together so the next pass can decode dataflow directly.
        birth_path_regions={
            "create_child_factory":(0x33a111c,0x1ec),
            "child_configuration":(0x33a1308,0x33c),
            "base_configuration_constructor":(0x316f958,0x650),
            "derived_configuration_tail":(0x3542ca8,0x624),
            "configuration_constructor_window":(0x35432cc,0x400),
            "configuration_assignment":(0x3399ed0,0x140),
            "cached_pivot_initializer":(0x32b8718,0xc8),
            "special_pivot_lookup":(0x32b6354,0xb4),
            "configuration_item_dispatch":(0x3397218,0x400),
            "configuration_finalize":(0x316ffa8,0x240),
            "child_post_model_config":(0x33a17a8,0x29c),
            "child_config_pre_model":(0x33a16bc,0xec),
            "configuration_model_item_apply":(0x2ff8680,0x180),
            "factory_pre_configuration":(0x339785c,0x140),
            "child_post_config_finalize":(0x339cc70,0x240),
            "child_parent_vector_setter":(0x33a1a44,0x28),
            "parent_vector_component_writer":(0x2fa6690,0x30),
            "post_config_tail_target":(0x3031b00,0x100),
            "solver_initial_update":(0x354ac04,0x180),
            "model_after_recenter":(0x32b5e74,0x100),
            "model_after_solver":(0x32b8228,0x12c),
            "factory_post_vector_finalize":(0x339a390,0x200),
            "factory_child_registration":(0x33a1a6c,0x180),
            "loader_finalize_calls":(0x31ff138,0x38),
            "model_recenter":(0x32b84a8,0x1dc),
            "read_target_then_initialize":(0x33a4018,0x28),
            "initialize_solver_copy":(0x33a0070,0x64),
        }
        birth_path_words={}
        for label,(addr,size) in birth_path_regions.items():
            raw=birth_native_read(addr,size)
            assert len(raw)==size and size%4==0
            birth_path_words[label]={"va":hex(addr),"sha256":sha(raw),
                "words":[f"{word:08x}" for word in struct.unpack("<"+"I"*(size//4),raw)]}
        print("RF_BEAST_BIRTH_PATH_WORDS",json.dumps(birth_path_words,separators=(",",":")))
        # Audit 32: the named lookup runs BEFORE consulting the cached
        # pointer. A non-null result replaces it; only a null result can
        # retain the old cache or select index zero.
        pivot_branch_words={0x32b8758:0x97fff6ff,0x32b875c:0xb40000c0,
            0x32b876c:0xf8010c01,0x32b8780:0xf8410e69,
            0x32b8784:0xb4000089,0x32b87b8:0x97ceaba6,0x32b87c8:0xf9000261}
        for site,word in pivot_branch_words.items():
            assert struct.unpack("<I",birth_native_read(site,4))[0]==word,hex(site)
        # The derived constructor explicitly calls the base constructor.
        # The lookup alias is the model's configured name (+0x48), not
        # a hard-coded NPivot string. The initializer passes that same name.
        birth_contract_words={
            0x33a13b8:0x940687c5,0x3543318:0x97f0b190,
            0x3543328:0x17fffe60,0x316feac:0x52b85908,
            0x316fecc:0x97f8d8e4,0x316fed8:0xf8088c01,
            0x33a4018:0xf940a668,0x33a4020:0xf9404501,
            0x32b8750:0xf9402661,0x32b6390:0xf9400909,
            0x32b6398:0xf9402681,0x32b63a4:0x97e95de6,
            0x32b63ac:0x360000c0,0x32b63b4:0xf9400900,
            0x32b63cc:0xf9401900}
        for site,word in birth_contract_words.items():
            assert struct.unpack("<I",birth_native_read(site,4))[0]==word,hex(site)
        # Trace the post-constructor path from the completed overlay log.
        # These edges establish call order, not the live value of +0x88.
        target_path_edges=[(0x33a11d0,0x33a1308),(0x33a11dc,0x339785c),
            (0x33a15ec,0x3397218),(0x33a1610,0x316ffa8),
            (0x3397394,0x2ff8680),(0x33a1234,0x33a16bc),
            (0x33a1250,0x33a16f8),(0x33a12a8,0x33a17a8),
            (0x33a19a8,0x339cc70),(0x33a12b4,0x33a1a44),
            (0x33a12dc,0x339a390),(0x33a12e8,0x33a1a6c),
            (0x33a403c,0x33a0070)]
        for site,target in target_path_edges:
            word,=struct.unpack("<I",birth_native_read(site,4))
            assert word>>26==(5 if site==0x33a403c else 0x25),hex(site)
            delta=word&0x3ffffff
            if delta&0x2000000:delta-=0x4000000
            assert site+delta*4==target,hex(site)
        # The item apply routine writes fields +0x30/+0x38/+0x40 of
        # its destination. The factory copies a different parent field
        # (+0x408) through a setter after model dispatch; do not identify
        # it with configuration+0x88 without tracing the setter body.
        target_path_words={0x3397354:0xf940a6a0,0x339736c:0xd63f0120,
            0x339737c:0xd63f0120,0x33973ac:0xd63f0120,
            0x2ff86ac:0xf8030c01,0x2ff86cc:0xf8038c01,0x2ff86f4:0xf8040e61,
            0x33a12ac:0xf9420661,0x33a12b0:0xaa1403e0}
        for site,word in target_path_words.items():
            assert struct.unpack("<I",birth_native_read(site,4))[0]==word,hex(site)
        # Audit 35: distinguish the receiver of the parent vector handoff
        # from actor+0x148 (configuration) and its target +0x88.
        post_birth_words={0x33a1a4c:0xf9420400,0x33a1a54:0x2d428821,
            0x33a1a58:0xbd401020,0x33a1a64:0x17f0130b,
            0x339a3ec:0x910de269,0x339a3f8:0xb9001128,0x339a3fc:0x3d800120,
            0x339ccfc:0xf9009a61,0x339cd14:0xd63f0120,
            0x339cd74:0x17f25363,0x33a0088:0x97fc6108,
            0x33a0098:0x9406aadb,0x33a00a8:0x97fc5773,
            0x33a00b8:0x97fc605c,0x33a00cc:0x17fc60a2}
        for site,word in post_birth_words.items():
            assert struct.unpack("<I",birth_native_read(site,4))[0]==word,hex(site)
        beast_preview_input["native_config_origin"]={
            "config_construct_site":0x33a11d0,"config_assign_site":0x3399f78,
            "model_reuse_dispatch_site":0x33a1280,"new_model_dispatch_site":0x33a129c,
            "parent_vector_copy_site":0x33a12b4,"parent_vector_is_initial_target_verified":False,
            "base_constructor":0x316f958,"derived_constructor_tail":0x3542ca8,
            "constructor_call_chain":[0x33a13b8,0x35432cc,0x3543318,0x316f958],
            "rebind_target_load_site":0x33a4020,"constructor_invocation_verified":True,
            "post_constructor_target_path":{"call_edges":target_path_edges,
                "item_apply_destination_offsets":[0x30,0x38,0x40],
                "parent_copy_source_field":0x408,"parent_copy_setter":0x33a1a44,
                "post_config_finalize":0x339cc70,"virtual_dispatch_sites":[0x339736c,0x339737c,0x33973ac],
                "live_override_verified":False,
                "parent_copy_receiver_field":0x408,"parent_copy_component_writer":0x2fa6690,
                "recursive_scalar_state_field":0x378,"post_config_tail_target":0x3031b00,
                "rebind_call_sequence":[0x32b84a8,0x354ac04,0x32b5e74,0x32b8228,0x32b8354]},
            "constructor_default_target":{"bits":default_target_bits,"xyz":[default_target]*3,
                "vector_constructor":0x2fa625c,"store_site":0x316fed8,"runtime_override_verified":False},
            "pivot_name_origin":{"model_store_site":0x32b7680,"static_type_slot":0x40b4e58,
                "static_field":0x2f0,"literal_verified":False,
                "settings_store_candidate":0x338c6fc,
                "settings_key":birth_literal(0x40d6350),"default_name":birth_literal(0x40ba470),
                "default_present_in_concrete_nodes":birth_literal(0x40ba470) in appended,
                "settings_override_verified":True,"effective_name":effective_pivot_name,
                "settings_sha256":sha(pivot_settings_raw),
                "special_lookup_site":0x32b63b4,"model_container_field":0x10,
                "special_pivot_field":0x10,"special_pivot_presence_verified":False,
                "fallback_entry":0x32b8718,"named_lookup_site":0x32b8758,
                "first_node_index":0,"first_node_get_site":0x32b87b8,
                "fallback_store_site":0x32b87c8,
                "xml_first_node_candidate":appended[0],"fallback_call_order_verified":True,
                "named_lookup_entry":0x32b6354,"named_result_overwrites_cache":True,
                "special_alias_field":0x48,"initializer_queries_alias":True,
                "loader_finalization_calls":pivot_load_edges,"loader_selects_cached_pivot":True},

            "post_solver_copy_site":0x32b8400,"model_headers":model_headers,
            "live_target_and_pivot_verified":False,
            "verified_regions":{label:[addr,size,digest] for label,(addr,size,digest) in config_regions.items()}}

        # A9 is read from the exact IL2CPP literal and node XML.
        a9_attribute=birth_literal(0x40b4e88)
        assert a9_attribute=="Shock",a9_attribute
        source_nodes=axe_geometry_audit["RANGED_BEAST_AXES"]["cloth_graph"]["nodes"]
        assert len(source_nodes)==8
        # The parser passes false for a missing XML attribute. Retain the
        # exact lexical values; do not silently coerce unfamiliar encodings.
        a9_values={}
        for name,attrs in source_nodes.items():
            raw=attrs.get(a9_attribute)
            parsed=None if raw not in (None,"0","1") else raw=="1"
            a9_values[name]={"raw":raw,"initial_a9":parsed}
        beast_preview_input["native_skip_source"]={
            "metadata_sha256":sha(md_blob),"a9_attribute":a9_attribute,
            "a9_literal_slot":0x40b4e88,"a9_parser_write":0x31fe504,
            "model_3c_reset_site":0x32b6fe8,"model_3c_reset":False,
            "nodes":a9_values,"live_flags_verified":False}
        del md_blob
        del native_blob
    assert isinstance(idx,dict),"shop animation index must survive native metadata extraction"
    save("assets/data/shop_beast_axes_preview_input.json",beast_preview_input)
    print("RF_SHOP_BEAST_AXES_PREVIEW",json.dumps({k:v for k,v in beast_preview_input.items() if k not in ("rig_track_xyz","parent_root_x","trial")},ensure_ascii=True))
    # The source trajectory is shared; bind each alias to the exact selected
    # model. No generic/fallback geometry is admitted to these entries.
    import copy
    ranged_aliases={}
    for item_id,row in sorted(ranged_items.items()):
        template=specs.get("ranged:"+row["group"])
        if not template or not any(c["model"]=="CopyParentRanged" for c in template["children"]):
            ranged_rejected[item_id]="original peaceful child path unavailable";continue
        spec=copy.deepcopy(template)
        if row["group"]=="Blaster":
            # Never render an ordinary blaster's flash on the red variant.
            child_rows=[m for m in all_moves if m.get("Name")=="ShopBlasterWeapon"
                and Path(m.get("FileName","")).stem.lower()=="shop_blaster_weapon"]
            if len(child_rows)!=1 or len(spec["children"])!=1:
                ranged_rejected[item_id]="ambiguous blaster child";continue
            c=spec["children"][0]
            start=c["stages"][0]["first"]
            visuals=child_visuals(child_rows[0],1-start,len(c["points"]),row["subtype"])
            expected={"Blaster":"mgc_tonfa_guns_start","BlasterRed":"mgc_blaster_start"}[row["subtype"]]
            if len(visuals)!=1 or visuals[0]["sequence"]!=expected or visuals[0]["birth"]!=31-start:
                ranged_rejected[item_id]="original subtype-specific blaster flash unavailable";continue
            c["visuals"]=visuals
        for child in spec["children"]:
            if child["model"]=="CopyParentRanged":child["model"]=row["model"]
        key="ranged:item:"+item_id
        specs[key]=spec;ranged_aliases[item_id]=key
    # Enable the actual peaceful shop demonstration with the complete original
    # mesh. Its fixed-tick preview birth uses the authored rigid frame and
    # original rest geometry; native runtime seed parity remains unverified.
    beast_template=specs.get("ranged:Light")
    if (beast_template and beast_preview_input.get("rig_track_xyz")
            and beast_candidate_key in child_models
            and len(beast_template["children"])==1
            and beast_template["children"][0]["model"]=="CopyParentRanged"):
        spec=copy.deepcopy(beast_template)
        child=spec["children"][0]
        child["model"]=beast_candidate_key
        child["sample_mid_frames"]=beast_preview_input["mid_frames"]
        key="ranged:item:RANGED_BEAST_AXES"
        specs[key]=spec;ranged_aliases["RANGED_BEAST_AXES"]=key
        ranged_rejected.pop("RANGED_BEAST_AXES",None)
        report["shop_beast_axes_runtime"]={"mode":"fixed_tick_preview","figures":214,
            "native_seed_verified":False}
    # Only an entire two-child route can replace the existing trial.
    trial_aliases={}
    blaster_trial=specs.pop("trial:ranged:Blaster",None)
    if blaster_trial and [c["source_move"] for c in blaster_trial["children"]]==["RangedBlasterModel","RangedBlasterBullet"]:
        for item_id,row in sorted(pending_model_items.items()):
            if row["subtype"]!="Blaster":continue
            spec=copy.deepcopy(blaster_trial)
            spec["children"][0]["model"]=row["model"]
            key="trial:ranged:item:"+item_id
            specs[key]=spec;trial_aliases[item_id]=key
    for subtype,expected_children in (
            ("Kunai",["RangedKunaiWeapon"]),
            ("Needles",["RangedNeedlesWeaponUp","RangedNeedlesWeaponMiddle","RangedNeedlesWeaponDown"])):
        template=specs.pop("trial:ranged:"+subtype,None)
        if not template or [c["source_move"] for c in template["children"]]!=expected_children:continue
        for item_id,row in sorted(pending_model_items.items()):
            if row["subtype"]!=subtype:continue
            spec=copy.deepcopy(template)
            for c in spec["children"]:c["model"]=row["model"]
            key="trial:ranged:item:"+item_id
            specs[key]=spec;trial_aliases[item_id]=key
    wind_trial=specs.pop("trial:ranged:KunaiOfWind",None)
    if wind_trial and [c["source_move"] for c in wind_trial["children"]]==["RangedKunaiOfWindWeapon"]:
        for item_id,row in sorted(pending_model_items.items()):
            if row["subtype"]!="KunaiOfWind" or row["source"]!="mdl_ranged_kunai_of_wind":continue
            key="trial:ranged:item:"+item_id
            specs[key]=copy.deepcopy(wind_trial);trial_aliases[item_id]=key
    saw_trial=specs.pop("trial:ranged:CircularSaw",None)
    if saw_trial and [c["source_move"] for c in saw_trial["children"]]==["RangedCircularSawModel","RangedCircularSawWeapon"]:
        for item_id,row in sorted(pending_model_items.items()):
            if row["subtype"]!="CircularSaw":continue
            spec=copy.deepcopy(saw_trial);spec["children"][0]["model"]=row["model"]
            key="trial:ranged:item:"+item_id
            specs[key]=spec;trial_aliases[item_id]=key
    # Complete authored child aliases win. Otherwise allow the original
    # parent animation even if a projectile/effect is not available yet.
    parent_only=[];restored_children=[];trial_child_status={}
    for item_id,(_,name,clip,kind) in unlocked_trials.items():
        if kind!="Ranged" or item_id in trial_aliases:continue
        if unlocked_items[item_id].get("subtype")=="Mine":continue
        subtype=unlocked_items[item_id].get("subtype") or ""
        spec=specs.get(unlocked_ranged_key(name,clip,subtype))
        if spec is None:
            trial_child_status[item_id]={"status":"missing_parent","parent":name,"clip":clip};continue
        spec=copy.deepcopy(spec)
        model=pending_model_items.get(item_id)
        beast_trial=beast_preview_input.get("trial")
        if (item_id=="RANGED_BEAST_AXES" and beast_trial
                and beast_candidate_key in child_models and len(spec["children"])==1
                and spec["children"][0]["model"]=="CopyParentRanged"
                and spec["children"][0]["source_move"]==beast_trial["source_move"]
                and spec["children"][0]["flight_start"]==beast_trial["flight_start"]
                and len(spec["children"][0]["points"])==len(beast_trial["rig_track_xyz"])):
            c=spec["children"][0]
            c["model"]=beast_candidate_key;restored_children.append(item_id)
            trial_child_status[item_id]={"status":"source_flight","parent":name,"model":c["model"],
                "source_move":c["source_move"],"flight_move":beast_trial["flight_move"],"subtype":subtype,
                "birth":c["birth"],"flight_start":c["flight_start"],"samples":len(c["points"]),
                "native_seed_verified":False}
        elif (model and len(spec["children"])==1 and spec["children"][0]["model"]=="CopyParentRanged"
                and subtype in extra_flights
                and len(spec["children"][0]["stages"])==2
                and spec["children"][0]["stages"][1]["move"]==extra_flights[subtype]
                and spec["children"][0]["flight_start"] is not None):
            c=spec["children"][0];c["model"]=model["model"];restored_children.append(item_id)
            trial_child_status[item_id]={"status":"source_flight","parent":name,"model":c["model"],
                "source_move":c["source_move"],"flight_move":extra_flights[subtype],"subtype":subtype,
                "birth":c["birth"],"flight_start":c["flight_start"],"samples":len(c["points"])}
        else:
            expected={"ShopRangedTryOnShurikenPlayer":"RangedShurikenWeapon",
                      "ShopRangedTryOnHeavyPlayer":"RangedHeavyWeapon"}.get(name)
            successor=extra_flights.get(subtype)
            reason=("missing selected source geometry" if not model else
                    "unsupported source child route" if not expected else
                    "no unique source successor" if not successor else
                    flight_rejected.get(successor,"child source validation rejected") if successor not in flight_bank else
                    "child start alignment or frame window rejected")
            trial_child_status[item_id]={"status":"parent_only","parent":name,"clip":clip,"reason":reason,
                                        "expected_child":expected,"successor":successor}
            spec["children"]=[];parent_only.append(item_id)
        key="trial:ranged:item:"+item_id
        specs[key]=spec;trial_aliases[item_id]=key
    for key in list(specs):
        if key.startswith("trial:ranged:source:"):specs.pop(key)
    save("assets/data/shop_ranged_trial_items.json",trial_aliases)
    save("assets/data/shop_ranged_trial_child_status.json",trial_child_status)
    print("RF_SHOP_RANGED_TRIAL_CHILD_STATUS",json.dumps(trial_child_status,ensure_ascii=True))
    report["shop_ranged_trials"]={"bound":trial_aliases,"parent_only":parent_only,"restored_children":restored_children,"extra_flights":extra_flights,"preview_unlocked":True,"native_shift_seed_verified":False}
    print("RF_SHOP_RANGED_TRIALS",json.dumps(report["shop_ranged_trials"],ensure_ascii=True))
    for group in ranged_groups:specs.pop("ranged:"+group,None)
    save("assets/data/shop_ranged_entry_items.json",ranged_aliases)
    ranged_inventory={item_id:{"subtype":item.get("subtype"),"model":item.get("model"),"renderable":item.get("renderable"),
                      "bound":item_id in ranged_aliases} for item_id,item in sorted(load("assets/equipment/items.json").items()) if item.get("kind")=="Ranged"}
    save("assets/data/shop_ranged_inventory.json",ranged_inventory)
    print("RF_SHOP_RANGED_INVENTORY",json.dumps(ranged_inventory,ensure_ascii=True))
    report["shop_ranged_peaceful"]={"bound":ranged_aliases,"rejected":ranged_rejected,
        "eligible_groups":{k:{"parent":g["parent"],"child":g["child"],"subtypes":sorted(g["subtypes"])} for k,g in ranged_groups.items()},
        "deferred":["unverified source alignment (including ShiftModelNode)","non-mine ranged TryOn child routes","unbound ranged items"]}
    print("RF_SHOP_RANGED_PEACEFUL",json.dumps(report["shop_ranged_peaceful"],ensure_ascii=True))
    # Import the original June stance continuations, including absolute
    # source root/depth tracks, into the shared animation database.
    june_stances={}
    june_moves={
        "june_start_idle":("RuinBringerStartStanceIdle",2,2),
        "june_mainidle":("RuinBringerIdle2",1,2),
    }
    rag=load("assets/equipment/ragdoll.json")
    ragreport=load("analysis/ragdoll_report.json")
    physics=load("assets/equipment/physics.json")
    depth_path=R/"assets/equipment/ragdoll_depth.bin"
    depth_blob=bytearray(depth_path.read_bytes())
    for key,(move,first,mid) in june_moves.items():
        rows=[m for m in source_moves.iter("Move") if m.get("Name")==move
            and Path(m.get("FileName","")).stem.lower()==key
            and any(n.get("Type")=="Weapon" and n.get("SubType")=="RuinBringer"
                    for n in m.findall("./Locks//Item"))]
        if len(rows)!=1 or key not in payloads:
            rejected.append([key,"original June continuation unavailable or ambiguous"]);continue
        row=rows[0]
        if int(row.get("FirstFrame","1"))!=first or int(row.get("MidFrames","0"))!=mid:
            rejected.append([key,"June source timing differs"]);continue
        b,bundle=payloads[key]
        try:
            count,=struct.unpack_from("<I",b)
            assert first<=count<5000
            offset=4;poses=[];roots=[];raw_depth=bytearray();relative_depth=[]
            for _ in range(count):
                marker,n=struct.unpack_from("<BI",b,offset);offset+=5
                assert marker in range(6) and n==67 and offset+n*12<=len(b)
                pts=list(struct.iter_unpack("<fff",b[offset:offset+n*12]))
                assert all(math.isfinite(v) and abs(v)<100000 for p in pts for v in p)
                poses.append([(p[0]-pts[18][0],p[1]) for p in pts])
                roots.append(pts[18][0])
                relative_depth.append([p[2]-pts[18][2] for p in pts])
                for i in range(n):raw_depth+=b[offset+i*12+8:offset+i*12+12]
                offset+=n*12
            assert offset==len(b) or b[offset:]==b"\x01"
            end=int(row.get("EndFrame",str(count)))
            assert first<=end<=count
            assert key not in idx and key not in rag["depth"]
        except (ValueError,AssertionError,struct.error) as e:
            rejected.append([key,"invalid June continuation: "+str(e)]);continue
        idx[key]=len(blob);blob+=struct.pack("<I",count)
        for points in poses:
            blob+=struct.pack("<H",len(points))
            for x,y in points:blob+=struct.pack("<ff",x,y)
        rel="source_data/equipment/"+key+".bytes"
        (R/rel).write_bytes(b)
        rag["depth"][key]={"offset":len(depth_blob),"frames":count}
        depth_blob+=raw_depth
        ragreport["source_hashes"][key]={"source":rel,"sha256":sha(b)}
        physics["tracks"][key]=roots
        physics["by_clip"][key]=move
        depth[key]=relative_depth
        june_stances[key]={"source_move":move,"clip":key,"first_frame":first,"end_frame":end,
            "mid_frames":mid,"source_bundle":bundle,"sha256":sha(b),
            "first_pose":poses[first-1][:19],"last_pose":poses[end-1][:19]}
    if june_stances:
        depth_path.write_bytes(depth_blob)
        save("assets/equipment/ragdoll.json",rag)
        ragreport["depth_tracks"]=len(rag["depth"])
        ragreport["depth_frames"]=sum(d["frames"] for d in rag["depth"].values())
        ragreport["depth_sha256"]=sha(depth_blob)
        ragreport["data_sha256"]=sha((R/"assets/equipment/ragdoll.json").read_bytes())
        save("analysis/ragdoll_report.json",ragreport)
        save("assets/equipment/physics.json",physics)
        moves=load("assets/equipment/moves.json")
        june=moves["RuinBringer"]
        def add_june_idle(key,name,clip,priority):
            june[key]={"name":name,"clip":clip,"types":["RuinBringer"],"action":"Idle",
                       "intervals":[],"priority":priority}
        if "june_start_idle" in june_stances:
            add_june_idle("IdleStart","RuinBringerStartStanceIdle","june_start_idle",11)
            st=june_stances["june_start_idle"]
            idle=load("assets/data/weapon_preview_idle_ranges.json")
            idle["RuinBringer"]={"clip":st["clip"],"first_frame":st["first_frame"],
                "end_frame":st["end_frame"],"source_move":st["source_move"],
                "source_template":"StartIdleStance|Stance"}
            save("assets/data/weapon_preview_idle_ranges.json",idle)
            timing=load("assets/data/combat_timing.json")
            timing["idle"]["RuinBringer"]={"clip":st["clip"],"first_frame":st["first_frame"],
                "end_frame":st["end_frame"],"midframes":st["mid_frames"]}
            save("assets/data/combat_timing.json",timing)
        if "june_mainidle" in june_stances:
            add_june_idle("Idle2","RuinBringerIdle2","june_mainidle",1000)
            add_june_idle("Idle2Middle","RuinBringerIdle2Middle","june_mainidle",1100)
        add_june_idle("Idle3","RuinBringerIdle3","june_h",1000)
        add_june_idle("Idle3Middle","RuinBringerIdle3Middle","june_h",1100)
        add_june_idle("IdleOrdinary","RuinBringerIdle","june_h",1)
        save("assets/equipment/moves.json",moves)
    # Compare source-authored boundary poses, not the presentation blend.
    # The reference is the last source frame of june_start; visual comparison
    # to the user's screenshot remains a separate device-side observation.
    june_names={"june_start","june_start_idle","june_mainidle","june_h"}
    june_audit={"moves":[],"boundaries":[],"unresolved":[],"screenshot_verified":False}
    june_rows=[]
    for m in source_moves.iter("Move"):
        k=Path(m.get("FileName","")).stem.lower()
        if k not in june_names and m.get("Name")!=specs.get("trial:RuinBringer",{}).get("source_move"):continue
        if not any(n.get("Type")=="Weapon" and n.get("SubType")=="RuinBringer"
                   for n in m.findall("./Locks//Item")):continue
        june_rows.append((m,k))
    june_tracks={}
    def june_track(k):
        if k in june_tracks:return june_tracks[k]
        retained=R/"source_data/equipment"/(k+".bytes")
        if k in payloads:b,bundle=payloads[k]
        elif retained.is_file():b,bundle=retained.read_bytes(),str(retained.relative_to(R))
        else:return None
        try:
            count,=struct.unpack_from("<I",b);assert 0<count<5000
            offset=4;poses=[]
            for _ in range(count):
                marker,n=struct.unpack_from("<BI",b,offset);offset+=5
                assert marker in range(6) and n==67 and offset+n*12<=len(b)
                pts=list(struct.iter_unpack("<fff",b[offset:offset+n*12]));offset+=n*12
                assert all(math.isfinite(v) and abs(v)<100000 for p in pts for v in p)
                poses.append([(p[0]-pts[18][0],p[1],p[2]-pts[18][2]) for p in pts])
            assert offset==len(b) or b[offset:]==b"\x01"
        except (ValueError,AssertionError,struct.error):return None
        june_tracks[k]=(poses,sha(b),bundle)
        return june_tracks[k]
    june_edges=[]
    for m,k in june_rows:
        name=m.get("Name")
        rec={"move":name,"clip":k,"xml":ET.tostring(m,encoding="unicode")}
        june_audit["moves"].append(rec)
        track=june_track(k)
        if track is None:
            june_audit["unresolved"].append([name,"missing or invalid 67-node source clip"]);continue
        poses,digest,bundle=track
        try:
            first=int(m.get("FirstFrame","1"));end=int(m.get("EndFrame",str(len(poses))))
            assert 1<=first<=end<=len(poses)
        except (ValueError,AssertionError):
            june_audit["unresolved"].append([name,"invalid source frame range"]);continue
        rec.update({"first_frame":first,"end_frame":end,"sha256":digest,"source":bundle})
        june_edges.append((rec,poses[first-1],poses[end-1]))
    def june_delta(a,b):
        d=[math.sqrt(sum((x-y)**2 for x,y in zip(p,q))) for p,q in zip(a,b)]
        return {"nodes":len(d),"max_xyz":max(d),"rms_xyz":math.sqrt(sum(x*x for x in d)/len(d)),
                "body_max_xyz":max(d[:19]),"body_rms_xyz":math.sqrt(sum(x*x for x in d[:19])/19)}
    # Report every source start/hold/recovery boundary without assuming
    # that the smallest geometric distance is an authorized XML transition.
    for left,lf,ll in june_edges:
        for right,rf,rl in june_edges:
            june_audit["boundaries"].append({"from":left["move"],"to":right["move"],
                "from_frame":left["end_frame"],"to_frame":right["first_frame"],
                "delta":june_delta(ll,rf)})
    june_audit["reference_matches"]=[
        {"reference":left["move"],"candidate":right["move"],"first":june_delta(ll,rf),"last":june_delta(ll,rl)}
        for left,lf,ll in june_edges if left["clip"]=="june_start"
        for right,rf,rl in june_edges if right["clip"] in june_names]
    june_audit["shop_trial"]=specs.get("trial:RuinBringer")
    june_audit["shop_idle"]=load("assets/data/weapon_preview_idle_ranges.json").get("RuinBringer")
    save("assets/data/june_stance_boundary_audit.json",june_audit)
    report["june_stance_boundary_audit"]={"moves":len(june_audit["moves"]),
        "boundaries":len(june_audit["boundaries"]),"unresolved":june_audit["unresolved"],
        "reference_matches":june_audit["reference_matches"],"screenshot_verified":False}
    print("RF_JUNE_STANCE_BOUNDARIES",json.dumps(report["june_stance_boundary_audit"],ensure_ascii=True))
    report["june_original_stances"]=june_stances
    print("RF_JUNE_ORIGINAL_STANCES",json.dumps(june_stances,ensure_ascii=True))
    (R/"assets/equipment/motion.bin").write_bytes(blob)
    save("assets/equipment/motion_index.json",idx)
    # Resolve a malformed Lynx cue only when the packaged move index
    # confirms the same absolute frame, voice and single named source file.
    audio_index=load("assets/data/audio_index.json")
    audio_names=audio_index["names"]
    def packaged_sound(file):
        if not file:return False
        path=R/"assets"/file
        return path.is_file() and path.stat().st_size>0
    aliases=[]
    lynx=specs.get("trial:Lynx")
    if lynx and lynx["source_move"]=="ShopLynxSuperSlash":
        canonical="snd_low_pl_attack1"
        file=audio_names.get(canonical)
        indexed=[cue for cue in audio_index["moves"].get(lynx["source_move"],[])
                 if cue["frame"]==5 and cue["voice"]=="Low" and not cue["event"]
                 and not cue["looped"] and not cue["enemy_only"]]
        if packaged_sound(file) and len(indexed)==1 and indexed[0]["paths"]==[file]:
            for cue in lynx["sounds"]:
                if (cue["name"]=="snd_snd_low_pl_attack1" and lynx["source_first"]+cue["frame"]==5
                    and cue["voice"]=="Low" and cue["volume"]==indexed[0]["volume"]):
                    aliases.append({"route":"trial:Lynx","source_frame":5,"voice":"Low","from":cue["name"],"to":canonical})
                    cue["name"]=canonical
    ascii_lower=str.maketrans("ABCDEFGHIJKLMNOPQRSTUVWXYZ","abcdefghijklmnopqrstuvwxyz")
    routes={key:spec for key,spec in specs.items() if key.removeprefix("trial:")!="Kusarigama"}
    missing={}
    events=0
    seen=set()
    for key,spec in sorted(routes.items()):
        for cue in spec["sounds"]:
            name=cue["name"]
            normalized=name.translate(ascii_lower)
            seen.add(normalized)
            events+=1
            file=audio_names.get(normalized)
            if packaged_sound(file):continue
            row=missing.setdefault(name,{"reason":"file_missing_or_empty" if file else "name_unindexed",
                                         "events":0,"routes":set()})
            row["events"]+=1
            row["routes"].add(key)
    for row in missing.values():row["routes"]=sorted(row["routes"])
    audio_coverage={"routes":len(routes),"routes_with_cues":sum(bool(spec["sounds"]) for spec in routes.values()),
                    "events":events,"unique_names":len(seen),"resolved":events-sum(row["events"] for row in missing.values()),
                    "missing":missing,"verified_aliases":aliases}
    report["shop_audio_coverage"]=audio_coverage
    audio_summary=json.dumps(audio_coverage,ensure_ascii=True)
    print("RF_SHOP_AUDIO_COVERAGE",audio_summary)
    if os.environ.get("GITHUB_ACTIONS")=="true":
        print("::notice title=Shop audio coverage::"+audio_summary)
    save("assets/data/shop_entry_ranges.json",specs)
    save("assets/data/shop_entry_depth.json",depth)
    save("assets/data/shop_root_tracks.json",shop_root_tracks)
    # Retain exact XML of the remaining child paths from the original
    # source package for the next source-bound integration. This is audit
    # output only: no synthetic child motion or hit dispatch.
    child_audit={}
    for name in ("FireBatonsFlame","RifleShot","GlaivebowArrow"):
        candidates=[]
        for m in source_moves.iter("Move"):
            locks=m.find("Locks")
            related=name in m.get("Name","") or any(n.get("Value")==name for n in m.findall(".//Conditions//Name")) or (locks is not None and any(i.get("Name")==name for i in locks.iter("Item")))
            if not related:continue
            clip_name=Path(m.get("FileName","")).stem.lower()
            candidates.append({"name":m.get("Name"),"clip":clip_name,"catalog":clip_name in available,
                               "xml":ET.tostring(m,encoding="unicode")})
        child_audit[name]=candidates
    save("assets/data/shop_child_source_audit.json",child_audit)
    report["shop_child_source_audit"]={k:len(v) for k,v in child_audit.items()}
    print("RF_SHOP_CHILD_SOURCE",json.dumps(child_audit,ensure_ascii=True))
    report["shop_entry_clips"]={"imported":specs,"unique_clips":len(written),"unresolved":rejected}
    print("RF_SHOP_ENTRIES",json.dumps(report["shop_entry_clips"],ensure_ascii=True))
# Reuse the separately verified Itu topology conversion for the independent
# preview only. Do not patch live fighter collision or generic equipment.
def import_shop_weapon_rigs():
    import sys
    import xml.etree.ElementTree as ET
    sys.path.insert(0,str(Path(__file__).resolve().parent))
    try:
        from apply_original_itu_pack import EXPECTED, build_itu_rig, bundle_assets
    finally:sys.path.pop(0)
    names=("laido_katana_idle","laido_katana_basic_slash_1")
    found={}
    for name in names:
        p=R/"source_data/equipment"/(name+".bytes")
        if p.is_file():
            b=p.read_bytes()
            if sha(b)==EXPECTED[name][2]:found[name]=b
    if len(found)!=len(names) and apk.is_file():
        with zipfile.ZipFile(apk) as z:
            bundle="assets/sfml_data/gamedata/bundles/ITU PACK/ITU_ANIMS"
            if bundle in z.namelist():
                rows=bundle_assets(z.read(bundle))
                for name in names:
                    if name in rows:found[name]=rows[name]
    result={"itu":None,"flexible_models":{}}
    geo=None;weights=None
    if len(found)==len(names):
        # The existing converter validates model/skeleton hashes, rest anchor
        # correspondence, independently animated anchors, and all 1577 triangles.
        result["itu"]=build_itu_rig(R,found)
        geo=load("assets/data/itu_extended_geometry.json")
        weights=load("assets/data/itu_entry_weights.json")
    else:
        report["unresolved"].append("Itu preview: exact idle and slash payloads unavailable; retaining 67-node model.")
    save("assets/data/shop_itu_geometry.json",geo)
    save("assets/data/shop_itu_entry_weights.json",weights)
    # Inventory all flexible model node names; counts alone are not a proof of
    # their animation-channel order, so do not bind them by XML order here.
    families={"Kusarigama","Nunchaku","CompositeSword","CompositeScythe","CompositeGlaive","CompositeStaff","CompositeSpear"}
    items=load("assets/equipment/items.json")
    for item in items.values():
        family=item.get("subtype");model=item.get("model")
        if item.get("kind")!="Weapon" or family not in families or not model or model in result["flexible_models"]:continue
        p=R/"source_data/equipment"/(model+".xml")
        if not p.is_file():
            result["flexible_models"][model]={"family":family,"missing_xml":True};continue
        root=ET.parse(p).getroot()
        nodes=list(root.find("Nodes"))
        free=[n.tag for n in nodes if n.get("Type")=="Node" and n.get("Cloth")=="1"]
        result["flexible_models"][model]={"family":family,"free_nodes":free,"model_sha256":sha(p.read_bytes()),
             "entry_channels":report["shop_entry_clips"]["imported"].get(family,{}).get("nodes"),
             "channel_order_verified":False}
    # Candidate channel names and actual authored 3D edge motion. The source
    # list is not a native index proof: do not activate any mapping here.
    import math, statistics, struct
    skeleton_path=R/"source_data/equipment/mdl_skeleton.xml"
    base=[n.tag for n in ET.parse(skeleton_path).getroot().find("Nodes")]
    assert len(base)==67 and len(set(base))==67
    depth=load("assets/data/shop_entry_depth.json")
    motion_index=load("assets/equipment/motion_index.json")
    motion=(R/"assets/equipment/motion.bin").read_bytes()
    source_clips=report["shop_entry_clips"]["imported"]
    candidates={}
    canonical_frames={}
    for model,row in result["flexible_models"].items():
        family=row["family"]
        if family not in ("Nunchaku","Kusarigama") or row.get("missing_xml"):continue
        names=base+row["free_nodes"]
        expected={"Nunchaku":75,"Kusarigama":78}[family]
        if len(names)!=expected or len(set(names))!=expected or row["entry_channels"]!=expected:
            candidates[model]={"rejected":"source names or channel count mismatch"};continue
        indices=dict(zip(names,range(expected)))
        root=ET.parse(R/"source_data/equipment"/(model+".xml")).getroot()
        extra=set(row["free_nodes"])
        edges=[]
        for edge in root.find("Edges"):
            a,b=edge.get("Node1"),edge.get("Node2")
            if a in indices and b in indices and (a in extra or b in extra):
                edges.append({"name":edge.tag,"nodes":[a,b],"attributes":dict(edge.attrib),
                              "candidate_indices":[indices[a],indices[b]]})
        entry={"native_order_candidate":{"general_names":names},
               "preview_channel_mapping":{"names":names,"indices":list(range(expected))},
               "model_sha256":row["model_sha256"],"channel_order_verified":False,
               "source_edges":edges,"clips":{}}
        # Only the canonical source models need the full frame-by-frame
        # diagnostic; variants retain their own named graph and source hash.
        if model in ("mdl_weapon_nunchaku","mdl_weapon_kusarigama"):
            for key in (family,"trial:"+family):
                spec=source_clips.get(key)
                if spec is None:continue
                clip=spec["clip"];zs=depth[clip];offset=motion_index[clip]
                count,=struct.unpack_from("<I",motion,offset);offset+=4
                assert count==len(zs)
                frames=[]
                for z in zs:
                    n,=struct.unpack_from("<H",motion,offset);offset+=2
                    assert n==expected and len(z)==n
                    xy=list(struct.iter_unpack("<ff",motion[offset:offset+n*8]));offset+=n*8
                    assert len(xy)==n
                    frames.append([(x,y,z[i]) for i,(x,y) in enumerate(xy)])
                canonical_frames.setdefault(model,{})[key]=frames
                edge_motion=[]
                for edge in edges:
                    a,b=edge["candidate_indices"]
                    distances=[math.dist(f[a],f[b]) for f in frames]
                    edge_motion.append({"name":edge["name"],"min":min(distances),
                        "median":statistics.median(distances),"max":max(distances)})
                # Match independently of XML order. In the authored stance the
                # nunchaku handles and the four-node kusarigama weight are rigid.
                # Never require the seven flexible chain segments to stay rigid.
                if key==family:
                    rigid_edges=[e for e in edges if family=="Nunchaku" or
                                 e["name"] in {"KusarigamaChain-Edge"+str(i) for i in range(1,7)}]
                    rigid_names=sorted({n for e in rigid_edges for n in e["nodes"]})
                    channel_range=range(67,expected)
                    # All observed frames must satisfy every matched rigid length.
                    spans={}
                    for i in channel_range:
                        for j in range(i+1,expected):
                            ds=[math.dist(f[i],f[j]) for f in frames]
                            spans[i,j]=(min(ds),max(ds))
                    neighbors={n:[] for n in rigid_names}
                    for e in rigid_edges:
                        a,b=e["nodes"];length=float(e["attributes"]["Length"])
                        assert math.isfinite(length) and length>0
                        neighbors[a].append((b,length));neighbors[b].append((a,length))
                    order=sorted(rigid_names,key=lambda n:(-len(neighbors[n]),n))
                    matches=[]
                    def search(assigned,used):
                        if len(assigned)==len(order):
                            matches.append(dict(assigned));return
                        name=order[len(assigned)]
                        for i in channel_range:
                            if i in used:continue
                            for other,length in neighbors[name]:
                                if other not in assigned:continue
                                lo,hi=spans[tuple(sorted((i,assigned[other])))]
                                if max(abs(lo-length),abs(hi-length))>0.001:break
                            else:
                                assigned[name]=i;used.add(i)
                                search(assigned,used)
                                used.remove(i);del assigned[name]
                    search({},set())
                    # Preserve every possible mapping, including mirrored handles.
                    # Consensus is evidence for only those names that do not vary.
                    consensus={name:matches[0][name] for name in order
                               if matches and len({m[name] for m in matches})==1}
                    entry["rigid_stance_match"]={"edge_count":len(rigid_edges),
                        "frame_count":count,"max_absolute_tolerance":0.001,
                        "matches":matches,"consensus":consensus,
                        "ambiguous_names":[n for n in order if n not in consensus],
                        "unconstrained_names":sorted(extra-set(order)),
                        "native_runtime_verified":False}
                    # Preserve exact source relationships that might distinguish
                    # the two handles or connect the chain to the base rig.
                    refs=[]
                    for section in root:
                        if section.tag in ("Figures","Nodes","Edges"):continue
                        for element in section.iter():
                            hits={k:v for k,v in element.attrib.items() if v in extra}
                            if hits:refs.append({"section":section.tag,"name":element.tag,
                                                "attributes":dict(element.attrib)})
                    entry["extra_node_attributes"]={n.tag:dict(n.attrib) for n in root.find("Nodes") if n.tag in extra}
                    entry["source_anchor_references"]=refs
                entry["clips"][clip]={"frames":count,"source_sha256":spec["sha256"],
                    "edge_motion":edge_motion,
                    "extra_displacement":{name:max(math.dist(f[i],frames[0][i]) for f in frames)
                        for name,i in indices.items() if name in extra}}
        candidates[model]=entry
    # Match the source-proven rigid cluster to solver particles using named
    # edge incidence. Never assume that the particle vector is in XML order.
    flex_models=load("assets/equipment/flex.json")
    verified_seeds={}
    ranked_seeds={}
    for model,entry in candidates.items():
        consensus=entry.get("rigid_stance_match",{}).get("consensus",{})
        if model not in canonical_frames or model not in flex_models:continue
        model_data=flex_models[model]
        particles=model_data["particles"]
        links={}
        for link in model_data["links"]:
            links.setdefault(link["name"],[]).append(link)
        all_names=entry["native_order_candidate"]["general_names"][67:]
        incident={name:[] for name in all_names}
        for edge in entry["source_edges"]:
            a,b=edge["nodes"]
            if a not in incident and b not in incident:continue
            found=links.get(edge["name"],[])
            if len(found)!=1:continue
            weights=found[0]["weights"]
            if len(weights)!=2 or not all(67<=i<67+len(particles) and abs(abs(w)-1)<1e-5 for i,w in weights):continue
            if abs(sum(w for _,w in weights))>1e-5:continue
            pair={i for i,_ in weights}
            if len(pair)!=2:continue
            for name in (a,b):
                if name in incident:incident[name].append(pair)
        resolved={}
        for name,sets in incident.items():
            possible=set.intersection(*sets) if len(sets)>=2 else set()
            if len(possible)==1:resolved[name]=next(iter(possible))
        # Propagate the known endpoint along a named edge, including the
        # first chain particle which has only one direct free-free edge.
        for _ in all_names:
            changed=False
            for name,sets in incident.items():
                if name in resolved or not sets:continue
                possible=set.intersection(*sets)-set(resolved.values())
                if len(possible)==1:
                    resolved[name]=next(iter(possible));changed=True
            if not changed:break
        entry["solver_particle_names"]=resolved
        entry["solver_links"]=[l for l in model_data["links"] if any(i>=67 for i,_ in l["weights"])]
        if set(resolved)!=set(all_names) or len(set(resolved.values()))!=len(resolved):
            entry["solver_seed_rejected"]={"consensus":consensus,"resolved":resolved}
        else:
            # Rank remaining permutations separately on stance and attack.
            # Distances in animated chain segments may vary; rankings are
            # diagnostic only, never certify the native serialized order.
            from itertools import permutations
            inverse={i:name for name,i in resolved.items()}
            family="Nunchaku" if model=="mdl_weapon_nunchaku" else "Kusarigama"
            options=[]
            for fixed in entry["rigid_stance_match"]["matches"]:
                remaining=sorted(set(all_names)-set(fixed))
                unused=sorted(set(range(67,67+len(all_names)))-set(fixed.values()))
                for order in permutations(unused):
                    options.append({**fixed,**dict(zip(remaining,order))})
            # Compute per-link cost tables once for the possible assigned
            # channels. Use named source solver constraints including base
            # anchors, not only the isolated rigid weapon geometry.
            ranked={}
            for clip_key,frames in canonical_frames[model].items():
                tables=[]
                for l in entry["solver_links"]:
                    w=l["weights"]
                    if any(i>=67 and i not in inverse for i,_ in w):continue
                    free=sorted({i for i,_ in w if i>=67})
                    if not free or len(free)>2:continue
                    target=float(l["length"])
                    if not math.isfinite(target) or target<=0:continue
                    names_for_link=[inverse[i] for i in free]
                    from itertools import product
                    costs={}
                    for values in product(range(67,67+len(all_names)),repeat=len(free)):
                        if len(set(values))!=len(values):continue
                        mapping=dict(zip(free,values))
                        errors=[]
                        for f in frames:
                            delta=[sum(c*f[mapping.get(i,i)][axis] for i,c in w) for axis in range(3)]
                            d=math.sqrt(sum(v*v for v in delta))
                            errors.append(abs(d-target)/max(target,1.))
                        costs[values]=sum(errors)/len(errors)
                    tables.append((names_for_link,costs,l["name"]))
                def score(mapping):
                    return sum(costs[tuple(mapping[n] for n in names)] for names,costs,_ in tables)/max(1,len(tables))
                scores=sorted((score(m),i) for i,m in enumerate(options))
                ranked[clip_key]={"links":[name for _,_,name in tables],"candidate_count":len(options),
                    "top":[{"score":v,"mapping":options[i]} for v,i in scores[:3]],
                    "xml_score":score(dict(zip(all_names,range(67,67+len(all_names))))),
                    "native_runtime_verified":False}
            entry["full_channel_ranking"]=ranked
            # A guarded preview candidate requires a unique winner in both
            # authored clips and agreement with the source XML order.
            # This does not certify the native runtime indices.
            xml_mapping=dict(zip(all_names,range(67,67+len(all_names))))
            if len(ranked)==2 and all(len(row["links"])>0 and len(row["top"])>=2
                and math.isfinite(row["top"][0]["score"])
                and row["top"][1]["score"]>row["top"][0]["score"]+1e-9
                and row["top"][0]["mapping"]==xml_mapping for row in ranked.values()):
                ranked_seeds[model]=[[resolved[name],xml_mapping[name]] for name in all_names]
                entry["guarded_full_seed_candidate"]=ranked_seeds[model]
            print("RF_SHOP_FLEX_FULL_RANKING",model,json.dumps(ranked,ensure_ascii=True))
        # Retain only the previously source-proven subset. The full ranking
        # alone is not evidence that the serialized channel order is exact.
        if consensus and set(consensus)<=set(resolved) and len(set(resolved[n] for n in consensus))==len(consensus):
            entry["solver_seed_indices"]={name:resolved[name] for name in consensus}
            verified_seeds[model]=[[resolved[name],channel] for name,channel in sorted(consensus.items())]
    save("assets/data/shop_flex_ranked_seeds.json",ranked_seeds)
    print("RF_SHOP_FLEX_RANKED_SEEDS",json.dumps(ranked_seeds,ensure_ascii=True))
    save("assets/data/shop_flex_verified_seeds.json",verified_seeds)
    print("RF_SHOP_FLEX_VERIFIED_SEEDS",json.dumps(verified_seeds,ensure_ascii=True))
    save("assets/data/shop_flex_channel_candidates.json",candidates)
    print("RF_SHOP_FLEX_CHANNEL_CANDIDATES",json.dumps(candidates,ensure_ascii=True))
    report["shop_weapon_rigs"]=result
    print("RF_SHOP_RIGS",json.dumps(result,ensure_ascii=True))

# Try an exact, preview-only recovery of partial source models. A reordered
# macro graph is accepted only if it preserves every previously decoded
# figure and edge and restores the entire authored figure count.
def recover_shop_partial_geometry():
    import math,sys
    from collections import Counter
    import xml.etree.ElementTree as ET
    items=load("assets/equipment/items.json")
    original=load("assets/equipment/geometry.json")
    directory=R/"source_data/equipment"
    skeleton=ET.parse(directory/"mdl_skeleton.xml").getroot()
    base_nodes=list(skeleton.find("Nodes"))
    assert len(base_nodes)==67
    overrides={};audit={};native_triangle_plans={}
    def vertex(g,i):
        return tuple(sorted((int(j),round(float(w),9)) for j,w in g["vertices"][i] if w!=0))
    def signatures(g):
        return (Counter(tuple(vertex(g,i) for i in t) for t in g["triangles"]),
                Counter((vertex(g,c[0]),vertex(g,c[1]),tuple(c[2:])) for c in g["capsules"]),
                {name:tuple(vertex(g,i) for i in e) for name,e in g["edges"].items()})
    def compatible(g,old,target):
        if not isinstance(g,dict) or g.get("total")!=target:return False
        if len(g["triangles"])+len(g["capsules"])!=target:return False
        if any(not (0<=j<67 and math.isfinite(w)) for v in g["vertices"] for j,w in v):return False
        a,b,c=signatures(old);x,y,z=signatures(g)
        return not (a-x or b-y) and all(z.get(k)==v for k,v in c.items())
    # Resolve original named LCC vertices independently of the importer's
    # ordering/filtering. No inferred coordinates or renumbered source names.
    def direct_triangles(root,base,old,row,allow_null=False):
        names=[n.tag for n in base]
        nodes=list(root.find("Nodes"))
        by_name={n.tag:n for n in nodes}
        if len(set(names))!=len(names) or len(by_name)!=len(nodes) or set(names)&set(by_name):
            raise ValueError("ambiguous source node names")
        memo={name:{i:1.} for i,name in enumerate(names)}
        visiting=set()
        def resolve(name):
            if name in memo:return memo[name]
            if name in visiting:raise ValueError("cyclic LCC: "+name)
            n=by_name.get(name)
            if n is None:raise ValueError("missing source node: "+str(name))
            if n.get("Type")!="MacroNode":raise ValueError("unsupported source node: "+name)
            visiting.add(name)
            try:
                weights={}
                count=int(n.get("NodesCount","0"))
                if not 0<count<=67:raise ValueError("invalid LCC count: "+name)
                for i in range(1,count+1):
                    w=float(n.attrib["LCC"+str(i)])
                    if not math.isfinite(w):raise ValueError("nonfinite LCC: "+name)
                    for j,v in resolve(n.attrib["ChildNode"+str(i)]).items():
                        weights[j]=weights.get(j,0.)+w*v
                weights={j:w for j,w in weights.items() if w!=0.}
                if not weights or not all(math.isfinite(w) for w in weights.values()):
                    raise ValueError("invalid resolved LCC: "+name)
                memo[name]=weights
                return weights
            finally:visiting.remove(name)
        g=copy.deepcopy(old)
        g["vertices"]=[];g["triangles"]=[];g["capsules"]=[];g["edges"]={}
        indices={};missing=[];triangle_rows=[];null_figures=[];other_errors=[]
        def index(name):
            resolve(name)
            if name not in indices:
                indices[name]=len(g["vertices"])
                g["vertices"].append(sorted(memo[name].items()))
            return indices[name]
        for f in root.find("Figures"):
            if f.get("Type")!="Triangle":raise ValueError("unexpected figure: "+f.tag)
            # Native 0x31fced8: ordered lookup, null returns at 0x31fd0e8.
            # Missing attributes and invalid macro definitions are not null lookups.
            slots=[None,None,None]
            try:
                for i in range(3):
                    name=f.attrib["Node"+str(i+1)]
                    if allow_null and name not in memo and name not in by_name:
                        null_figures.append([f.tag,i+1,name])
                        missing.append([f.tag,"missing source node: "+name])
                        break
                    slots[i]=index(name)
                triangle_rows.append(slots)
                if None not in slots:g["triangles"].append(slots)
            except (ValueError,KeyError) as e:
                missing.append([f.tag,str(e)])
                other_errors.append([f.tag,str(e)])
        for e in root.find("Edges"):
            try:
                if e.get("Type")!="Edge" or e.tag in g["edges"]:
                    raise ValueError("unsupported or duplicate edge")
                g["edges"][e.tag]=[index(e.attrib["Node1"]),index(e.attrib["Node2"])]
            except (ValueError,KeyError) as err:
                missing.append([e.tag,str(err)])
                other_errors.append([e.tag,str(err)])
        row["direct_figures"]=len(g["triangles"])
        row["direct_edges"]=list(g["edges"])
        row["direct_missing"]=missing
        row["source_node_names"]=list(by_name)
        if allow_null and not other_errors and null_figures:
            row["native_null_figures"]=null_figures
            row["native_triangle_rows"]=triangle_rows
            g["total"]=len(g["triangles"])
            return g
        if missing:return None
        g["total"]=len(root.find("Figures"))
        return g
    # Retired cross-model searches; use the exact bound XML only.
    mine_asset={}
    sys.path.insert(0,str(R/"tools"))
    try:
        from import_equipment import geometry as convert
        for key in ("WEAPON_KNUCKLES","MAGIC_MINE"):
            item=items.get(key,{})
            model=item.get("model")
            row={"item":item,"model":model,"recovered":False}
            audit[key]=row
            if not model or not (directory/(model+".xml")).is_file():
                row["reason"]="no exact bound model XML in equipment source; separate rig requires verification"
                continue
            p=directory/(model+".xml")
            root=ET.parse(p).getroot()
            row["sha256"]=sha(p.read_bytes())
            container=root.find("Nodes")
            nodes=list(container) if container is not None else []
            row["node_types"]=dict(Counter(n.get("Type","") for n in nodes))
            row["sections"]=[{"tag":n.tag,"children":len(n),"types":dict(Counter(c.get("Type",c.tag) for c in n))} for n in root]
            row["macro_nodes"]=[{"name":n.tag,"attrs":n.attrib} for n in nodes if n.get("Type")=="MacroNode"][:32]
            row["figure_examples"]=[ET.tostring(n,encoding="unicode")[:800] for n in list(root.find("Figures") or [])[:6]]
            old=original.get(model)
            if key=="MAGIC_MINE":
                # Mine XML explicitly references the Ranged-Node rig, not the
                # 67-node humanoid. Reuse the same source skeleton as arrows.
                q=directory/"mdl_skeleton_missile.xml"
                try:
                    base=ET.parse(q).getroot()
                    for n in list(base.find("Nodes")):
                        if n.get("Type")!="Node":base.find("Nodes").remove(n)
                    rig=list(base.find("Nodes"));names=[n.tag for n in rig]
                    refs={v for n in nodes for k,v in n.attrib.items() if k.startswith("ChildNode")}
                    row["rig_names"]=names;row["rig_sha256"]=sha(q.read_bytes())
                    if len(rig)!=4 or set(names)!=refs:raise ValueError("mine references differ from missile rig")
                    legacy=convert(p.read_bytes(),base)
                    target=int(item["total_figures"])
                    g=direct_triangles(root,rig,legacy if isinstance(legacy,dict) else {},row)
                    if g is None or g.get("total")!=target or len(g["triangles"])!=target:
                        raise ValueError("incomplete named mine source geometry")
                    # Run 455 validated all 100 figures and the original rest
                    # pose with the packaged converter. Keep that verified
                    # representation when winding/edge conventions differ.
                    if isinstance(legacy,dict):
                        a,b,c=signatures(legacy);x,y,z=signatures(g)
                        row["direct_matches_legacy"]=not (a-x or b-y or any(z.get(k)!=v for k,v in c.items()))
                        if not row["direct_matches_legacy"]:
                            if legacy.get("total")!=target or len(legacy["triangles"])+len(legacy["capsules"])!=target:
                                raise ValueError("incomplete legacy mine geometry")
                            g=legacy
                    row["method"]="validated original source converter and independent named topology"
                    if any(not (0<=j<4 and math.isfinite(w)) for v in g["vertices"] for j,w in v):
                        raise ValueError("invalid mine source weights")
                    pose=[[float(n.attrib[a]) for a in ("X","Y","Z")] for n in rig]
                    errors=[]
                    for n in nodes:
                        count=int(n.attrib["NodesCount"])
                        pos=[sum(pose[names.index(n.attrib["ChildNode"+str(i)])][axis]*float(n.attrib["LCC"+str(i)]) for i in range(1,count+1)) for axis in range(3)]
                        errors.append(math.dist(pos,[float(n.attrib[a]) for a in ("X","Y","Z")]))
                    row["rig_rest_max_error"]=max(errors)
                    if not all(math.isfinite(e) for e in errors) or max(errors)>1.:
                        raise ValueError("mine LCC does not match missile rest pose")
                    mine_asset={"geometry":g,"points":[v[:2] for v in pose]}
                    row["recovered"]=True;row["figures"]=target
                    row["reason"]="source geometry verified; standalone asset, runtime move binding pending"
                except (OSError,ValueError,TypeError,KeyError,IndexError,AttributeError,AssertionError) as e:
                    row["reason"]="mine rig rejected: "+str(e)
                continue
            if old is None:
                row["reason"]="packaged geometry unavailable"
                continue
            target=int(item.get("total_figures",0))
            try:
                baseline=convert(p.read_bytes(),copy.deepcopy(skeleton))
                if not isinstance(baseline,dict) or signatures(baseline)!=signatures(old):
                    row["reason"]="converter does not reproduce packaged source geometry"
                    continue
                direct=direct_triangles(root,base_nodes,old,row,allow_null=True)
                if direct is not None and compatible(direct,old,target):
                    overrides[key]=direct;row["recovered"]=True;row["figures"]=target
                    row["method"]="original named LCC graph";continue
                rows=row.pop("native_triangle_rows",None)
                skipped=row.get("native_null_figures",[])
                row["missing_named_nodes"]=sorted({name for _,_,name in skipped})
                if (direct is not None and rows is not None
                    and len(rows)==target and len(skipped)==target-len(direct["triangles"])
                    and signatures(direct)==signatures(old)):
                    template=copy.deepcopy(direct)
                    template["triangles"]=[]
                    native_triangle_plans[key]={"geometry":template,"rows":rows}
                    row["figures"]=len(direct["triangles"])
                    row["native_null_policy_verified"]=True
                    row["native_skipped_figures"]=len(skipped)
                    row["geometry_status"]="source_null_skip"
                    row["reason"]="original null lookup skips unresolved triangles; no replacement vertices"
                    row["method"]="native ordered null-skip"
                else:
                    row["reason"]="native null policy known; exact source geometry comparison rejected, packaged mesh retained"
            except (ValueError,TypeError,KeyError,IndexError,AssertionError,AttributeError) as e:
                row["reason"]="source conversion rejected: "+str(e)
    finally:sys.path.pop(0)
    # Use exact config bindings only; do not repeat retired model scans.
    missing_ids=("WEAPON_SHADOW_SF3","BlasterBullet","BlasterRedBullet",
                 "SkeletonCircularSaw","SkeletonTonfa","Fists","MAGIC_MINE")
    lookup={key:{"item":items.get(key),"source_refs":[]} for key in missing_ids}
    extra_nodes=[]
    catalog_candidates=[]
    for node in ET.parse(R/"source_data/config/list.xml").getroot().iter("Item"):
        key=node.get("Name")
        if key in lookup:
            lookup[key]["source_refs"].append({"source":"source_data/config/list.xml",
                "tag":node.tag,"attrs":dict(node.attrib),"children":[]})
    # A missing mesh on a source-hidden entry is not a missing shop demonstration.
    # Do not infer visibility from the imported item's renderable flag.
    for key,row in lookup.items():
        definitions=[ref["attrs"] for ref in row["source_refs"]
                     if ref["source"]=="source_data/config/list.xml" and ref["tag"]=="Item"
                     and ref["attrs"].get("Name")==key]
        if len(definitions)==1:
            definition=definitions[0]
            row["source_shop_hidden"]=definition.get("ShopHide")=="1"
            row["source_model"]=definition.get("Model")
            row["shop_model_classification"]=("source_hidden" if row["source_shop_hidden"] else
                "explicit_model" if row["source_model"] else "no_explicit_model")
        else:
            row["shop_model_classification"]="source_definition_unresolved"
    missing_model_audit={"items":lookup,"additional_knuckle_node_definitions":extra_nodes,
                         "catalog_candidates":catalog_candidates,
                         "mine_standalone_figures":audit.get("MAGIC_MINE",{}).get("figures")}
    save("assets/data/shop_missing_model_bindings.json",missing_model_audit)
    print("RF_SHOP_MISSING_MODEL_BINDINGS",json.dumps(missing_model_audit,ensure_ascii=True))
    save("assets/data/shop_recovered_geometry.json",overrides)
    save("assets/data/shop_native_triangle_plans.json",native_triangle_plans)
    save("assets/data/shop_mine_geometry.json",mine_asset)
    # Inspect the actual magic shop controller database and source move
    # references. Do not select a clip from a name alone: its item lock,
    # creation stage, skeleton and delete semantics must all be established.
    moves=ET.parse(R/"source_data/config/animations/moves.xml").getroot()
    graph=load("assets/data/magic_shop_preview36_fix.json").get("shop",{})
    catalog=load("analysis/bundle_catalog.json")
    rows=[];clips=set();linked_names=set()
    for m in moves.iter("Move"):
        name=m.get("Name","")
        refs=[(n.tag,k,v) for n in m.iter() for k,v in n.attrib.items()
              if v.casefold() in ("magic_mine","mdl_mine","mine") or "magicmine" in v.casefold()]
        if not refs and "mine" not in name.casefold():continue
        for n in m.findall("./Actions/CreatePlayer"):
            if n.get("Name"):linked_names.add(n.get("Name"))
        clip=Path(m.get("FileName","")).stem.lower()
        if clip:clips.add(clip)
        rows.append({"name":name,"clip":clip,"refs":refs,"xml":ET.tostring(m,encoding="unicode")})
    included={r["name"] for r in rows}
    for m in moves.iter("Move"):
        if m.get("Name") in included:continue
        if not any(n.get("Value") in linked_names for n in m.findall("./Conditions/Name")):continue
        clip=Path(m.get("FileName","")).stem.lower()
        if clip:clips.add(clip)
        rows.append({"name":m.get("Name"),"clip":clip,"refs":[],"xml":ET.tostring(m,encoding="unicode")})
    payloads={k:[{"bundle":r["name"],"asset":obj} for r in catalog for obj in r.get("text_assets",[]) if obj["name"].lower()==k] for k in sorted(clips)}
    graph_rows={k:v for k,v in graph.items() if "mine" in k.casefold() or "mine" in str(v.get("weapon_subtype","")).casefold()}
    mine_binding={"geometry_ready":bool(mine_asset),"shop_graph_keys":sorted(graph),"matching_graphs":graph_rows,"moves":rows,"catalog":payloads}
    save("assets/data/shop_mine_binding_audit.json",mine_binding)
    print("RF_SHOP_MINE_BINDING",json.dumps(mine_binding,ensure_ascii=True))
    save("assets/data/shop_geometry_recovery_audit.json",audit)
    report["shop_geometry_recovery"]={k:{"recovered":v["recovered"],"reason":v.get("reason"),"figures":v.get("figures"),"geometry_status":v.get("geometry_status"),"native_null_policy_verified":v.get("native_null_policy_verified",False),"native_skipped_figures":v.get("native_skipped_figures",0)} for k,v in audit.items()}
    print("RF_SHOP_GEOMETRY_RECOVERY",json.dumps(audit,ensure_ascii=True))
    if os.environ.get("GITHUB_ACTIONS")=="true":
        for key,row in lookup.items():
            item=row["item"] or {}
            refs=row["source_refs"]
            source_types=sorted({ref["tag"] for ref in refs})
            bindings=sorted({value for ref in refs for attr,value in ref["attrs"].items()
                             if value and attr.casefold() in ("model","modelname","mesh")})
            fields=("kind","subtype","model","renderable","figures","total_figures")
            summary={"item":{field:item[field] for field in fields if field in item},
                     "source_references_logged":len(refs),"source_tags":source_types,"model_bindings":bindings,
                     "shop_model_classification":row["shop_model_classification"]}
            print(f"::notice title=Shop model lookup {key}::{json.dumps(summary,ensure_ascii=True)}")
        knuckles=audit.get("WEAPON_KNUCKLES",{})
        summary={"knuckles_rendered_figures":knuckles.get("item",{}).get("figures"),
                 "knuckles_total_figures":knuckles.get("item",{}).get("total_figures"),
                 "knuckles_recovered":knuckles.get("recovered",False),
                 "knuckles_missing_nodes":len(knuckles.get("missing_named_nodes",[])),
                 "knuckles_exact_node_matches":len({node["name"] for node in extra_nodes}|
                                                   {node["name"] for match in knuckles.get("exact_cross_model_definitions",[])
                                                    for node in match["definitions"]}),
                 "catalog_model_candidates":sorted({candidate["name"] for candidate in catalog_candidates}),
                 "mine_standalone_figures":missing_model_audit["mine_standalone_figures"],
                 "mine_shop_graph_matches":sorted(graph_rows)}
        print("::notice title=Shop standalone geometry and model candidates::"+json.dumps(summary,ensure_ascii=True))
recover_shop_partial_geometry()
import_shop_entries()
import_shop_weapon_rigs()

# Use the original June stance family in the common actor/preview path.
# Only the authored predecessor animations select Idle2/Idle3; ordinary
# attack recovery and all other weapon families keep their own rules.
p="src/physics.rs";s=source(p)
s=replace(s,"pub struct MotionState{","pub struct MotionState{\n pub(crate) june_idle_variant:u8,")
write(p,s)
p="src/equipment.rs";s=source(p)
s=replace(s,"motions().get(family(a))?.get(action_key(m)?)}",'''let family=family(a);let moves=motions().get(family)?;
 if family=="RuinBringer"&&m==Move::Idle{
  let key=match a.motion.june_idle_variant{
   1=>"Idle2",2=>"Idle2Middle",3=>"Idle3",4=>"Idle3Middle",5=>"IdleOrdinary",_=>"IdleStart",
  };
  if let Some(stance)=moves.get(key){return Some(stance);}
 }
 moves.get(action_key(m)?)}''')
s+=r'''
/// Original RuinBringerIdle2/Idle3 predecessor predicates.
pub(crate) fn june_idle_predecessor(a:&mut Actor){
 if family(a)!="RuinBringer"||a.anim.action==Move::Idle{return;}
 a.motion.june_idle_variant=match crate::physics::source_move(a){
  Some("RuinBringerStepForward"|"RuinBringerStepBack"|"JuneDoubleStepForward"|
       "RuinBringerSuperSlash"|"AstralEmbracePlayer"|"AstralSubversionPlayer")=>1,
  Some("JuneJumpKick"|"JuneBackKick"|"RuinBringerSpinningSlash")=>3,
  _=>5,
 };
}
pub(crate) fn june_idle_completed(a:&mut Actor){
 if family(a)!="RuinBringer"||a.anim.action!=Move::Idle{return;}
 a.motion.june_idle_variant=match a.motion.june_idle_variant{1=>2,3=>4,n=>n};
}
'''
write(p,s)
p="src/core.rs";s=source(p)
s=replace(s,"let desired=crate::equipment::resolve(a,desired);","crate::equipment::june_idle_predecessor(a);\n let desired=crate::equipment::resolve(a,desired);")
s=replace(s," if finished {"," if finished {\n  crate::equipment::june_idle_predecessor(a);\n  crate::equipment::june_idle_completed(a);")
write(p,s)

# Shop-only framing. The independent preview camera and original animation
# sampler already exist in the source package; do not modify Home/Fight.
magic_vfx_path="src/magic_vfx_controller.rs"
magic_vfx=source(magic_vfx_path)
magic_vfx=replace(magic_vfx,'  match c.kind.as_str(){',r'''
  match c.kind.as_str(){
   "StopEffect" | "StopFollowEffect" if self.shop_subtype.is_some() => {
    let first = self.instances.iter().position(|instance| {
     let name_matches = if c.kind == "StopEffect" && c.name.is_empty() {
      c.scope.is_empty() || instance.command.scope == c.scope
     } else {
      instance.command.name == c.name
     };
     instance.alive(now) && name_matches
    });
    if let Some(index) = first {
     if c.kind == "StopEffect" {
      self.instances.remove(index);
     } else {
      let instance = &mut self.instances[index];
      if instance.follow {
       instance.at = ctx.position_at(instance.command, instance.anchor_x);
       instance.follow = false;
      }
     }
    }
    false
   },''')
magic_vfx=replace(magic_vfx,'    self.instances.retain(|i|i.command.name!=c.name);if self.instances.len()>=MAX_ACTIVE{self.instances.remove(0);}',r'''
    if self.shop_subtype.is_none() {
     self.instances.retain(|i| i.command.name != c.name);
    }
    if self.instances.len() >= MAX_ACTIVE {
     self.instances.remove(0);
    }''')
write(magic_vfx_path,magic_vfx)

preview_path="src/menu_preview.rs"
preview_source=source(preview_path)
preview_source=replace(preview_source,'fn fitting(lib:&Library,selection:Selection)->Option<Fitting>{',r'''// Use the same world-unit-to-screen-height ratio as the standard battle
// camera. The square preview occupies a fixed fraction of the UI canvas.
// Do not independently scale weapons, armor or the character rig.
pub(crate) const SHOP_PREVIEW_FRACTION:f32=1.0;
fn shop_stance_fit(lo:Vec2,hi:Vec2)->Option<Transform>{
 if !lo.is_finite()||!hi.is_finite()||hi.y-lo.y<=0.{return None;}
 let scale=512./(crate::cinematic::Rig::default().height*SHOP_PREVIEW_FRACTION);
 let center=(lo.x+hi.x)*0.5;
 Some(Transform::from_xyz(-center*scale,-248.-lo.y*scale,0.).with_scale(Vec3::splat(scale)))
}
fn fitting(lib:&Library,selection:Selection)->Option<Fitting>{''')
preview_source=replace(preview_source,' Some(Fitting{selection,actor,idle,idle_window,loop_idle,attack,fit})',r''' let fit=if selection.screen==Screen::Shop{
  let mut lo=Vec2::splat(f32::INFINITY);let mut hi=Vec2::splat(f32::NEG_INFINITY);
  let mut body=Vec::new();
  for f in &idle_clip.frames[idle_window.first..idle_window.end]{
   body.clear();
   if equipment::body_visible(&actor){equipment::body_model(&actor).append(f,&mut body);}
   if equipment::head_visible(&actor){equipment::head_model(&actor).append(f,&mut body);}
   for p in &body{let p=Vec2::new(p[0],p[1]);lo=lo.min(p);hi=hi.max(p);}
  }
  shop_stance_fit(lo,hi).unwrap_or(fit)
 }else{fit};
 Some(Fitting{selection,actor,idle,idle_window,loop_idle,attack,fit})''')
preview_source+=r'''
#[cfg(test)]mod shop_stance_fit_tests{
 use super::*;
 #[test]fn shop_fit_anchors_feet_and_centers_body(){
  for (lo,hi) in [(Vec2::new(-100.,-200.),Vec2::new(100.,200.)),(Vec2::new(40.,-100.),Vec2::new(240.,300.))]{
   let t=shop_stance_fit(lo,hi).unwrap();
   let foot=t.transform_point(Vec3::new(lo.x,lo.y,0.));
   let head=t.transform_point(Vec3::new(hi.x,hi.y,0.));
   assert!((foot.y+248.).abs()<0.001);
   assert!(((head.y-foot.y)*SHOP_PREVIEW_FRACTION-(hi.y-lo.y)*512./crate::cinematic::Rig::default().height).abs()<0.001);
   assert!((foot.x+head.x).abs()<0.001);
  }
  assert!(shop_stance_fit(Vec2::ZERO,Vec2::ZERO).is_none());
  assert!(shop_stance_fit(Vec2::splat(f32::NAN),Vec2::ONE).is_none());
 }
}
'''
# Shop-only transitions between the retained original rig samples. The blend
# interval is a port-side presentation choice, not a decoded Unity curve.
preview_source=replace(preview_source,'elapsed:f32,try_attack:bool,visual:', 'elapsed:f32,try_attack:bool,last_pose:Option<(Frame,Transform)>,transition:Option<(Frame,Transform,f32)>,visual:')
preview_source=replace(preview_source,'elapsed:0.,try_attack:false,visual:', 'elapsed:0.,try_attack:false,last_pose:None,transition:None,visual:')
preview_source=replace(preview_source,'pub fn try_attack(preview:&mut Preview){',r'''
const SHOP_BLEND_SECONDS:f32=0.12;
fn shop_blend_alpha(elapsed:f32)->f32{
 let x=(elapsed/SHOP_BLEND_SECONDS).clamp(0.,1.);x*x*(3.-2.*x)
}
fn blend_shop_pose(from:&Frame,target:&mut Frame,alpha:f32){
 // The imported clips share the original rig. Never interpolate different
 // point layouts or introduce invalid coordinates into a mesh.
 if from.points.len()!=target.points.len(){return;}
 if from.points.iter().chain(target.points.iter()).any(|p|!p[0].is_finite()||!p[1].is_finite()){return;}
 for (p,q) in target.points.iter_mut().zip(&from.points){for axis in 0..2{p[axis]=q[axis]+(p[axis]-q[axis])*alpha;}}
}
fn blend_shop_fit(from:&Transform,to:&Transform,alpha:f32)->Transform{
 let mut t=to.clone();t.translation=from.translation.lerp(to.translation,alpha);t.scale=from.scale.lerp(to.scale,alpha);t
}
fn begin_shop_transition(preview:&mut Preview){
 preview.transition=preview.last_pose.as_ref().map(|(f,t)|(f.clone(),t.clone(),0.));
}
pub fn try_attack(preview:&mut Preview){''')
preview_source=replace(preview_source,'preview.elapsed=0.;preview.try_attack=true;', 'preview.transition=None;preview.elapsed=0.;preview.try_attack=true;')
preview_source=replace(preview_source,'if !active{preview.fitting=None;preview.elapsed=0.;', 'if !active{preview.fitting=None;preview.last_pose=None;preview.transition=None;preview.elapsed=0.;')
preview_source=replace(preview_source,'if preview.fitting.as_ref().map(|f|&f.selection)!=Some(&selected){preview.elapsed=0.;',r'''if preview.fitting.as_ref().map(|f|&f.selection)!=Some(&selected){
 if selected.screen==Screen::Shop&&preview.fitting.as_ref().is_some_and(|f|f.selection.screen==Screen::Shop){begin_shop_transition(&mut preview);}
 else{preview.last_pose=None;preview.transition=None;}
 preview.elapsed=0.;''')
preview_source=replace(preview_source,'if preview.try_attack{if advance_trial(&mut preview.elapsed,delta,trial_duration){preview.try_attack=false;',r'''if preview.try_attack{if advance_trial(&mut preview.elapsed,delta,trial_duration){
 if fit.selection.screen==Screen::Shop{begin_shop_transition(&mut preview);}
 preview.try_attack=false;''')
preview_source=replace(preview_source,'let frame=if is_try{','let mut frame=if is_try{')
preview_source=replace(preview_source,' let Some(fit)=preview.fitting.as_ref()else{return};',' let preview=&mut *preview;\n let Some(fit)=preview.fitting.as_ref()else{return};')
preview_source=replace(preview_source,' let mut verts=Vec::new();geometry(&fit.actor,&frame,&mut verts);',r''' let mut display_fit=fit.fit.clone();
 if let Some((from,old_fit,elapsed_blend))=preview.transition.as_mut(){
  // First render starts at the last displayed pose; subsequent renders
  // advance in real time independently of simulation and rendering FPS.
  let a=shop_blend_alpha(*elapsed_blend);
  blend_shop_pose(from,&mut frame,a);
  display_fit=blend_shop_fit(old_fit,&fit.fit,a);
  *elapsed_blend+=if delta.is_finite(){delta.max(0.)}else{0.};
  if a>=1.{preview.transition=None;}
 }
 preview.last_pose=if fit.selection.screen==Screen::Shop{Some((frame.clone(),display_fit.clone()))}else{None};
 let mut verts=Vec::new();geometry(&fit.actor,&frame,&mut verts);''')
preview_source=replace(preview_source,'*t=fit.fit;if let Some(mesh)', '*t=display_fit;if let Some(mesh)')
preview_source+=r'''
#[cfg(test)]mod shop_transition_tests{
 use super::*;
 fn frame(x:f32)->Frame{Frame{page:0,rect:[0.;4],offset:[0.;2],size:[0.;2],points:vec![[x,0.]]}}
 #[test]fn shop_blend_preserves_endpoints_and_midpoint(){
  let from=frame(0.);for (t,expected) in [(0.,0.),(SHOP_BLEND_SECONDS/2.,5.),(SHOP_BLEND_SECONDS,10.)]{
   let mut target=frame(10.);blend_shop_pose(&from,&mut target,shop_blend_alpha(t));assert!((target.points[0][0]-expected).abs()<0.001);
  }
  let mut target=frame(10.);target.points.push([20.,0.]);blend_shop_pose(&from,&mut target,0.);assert_eq!(target.points[0][0],10.);
 }
 #[test]fn shop_blend_is_bounded_at_30_60_120_hz(){
  for hz in [30.,60.,120.]{let mut elapsed=0.;let mut prev=0.;while elapsed<SHOP_BLEND_SECONDS+0.1{let a=shop_blend_alpha(elapsed);assert!(a>=prev&&a<=1.);prev=a;elapsed+=1./hz;}assert_eq!(prev,1.);}
  let from=Transform::from_xyz(0.,0.,0.).with_scale(Vec3::splat(1.));
  let to=Transform::from_xyz(10.,20.,0.).with_scale(Vec3::splat(2.));
  let middle=blend_shop_fit(&from,&to,0.5);assert_eq!(middle.translation,Vec3::new(5.,10.,0.));assert_eq!(middle.scale,Vec3::splat(1.5));
 }
 #[test]fn shop_weapon_catalog_geometry_audit(){
  let items:BTreeMap<String,equipment::Item>=serde_json::from_str(include_str!("../assets/equipment/items.json")).unwrap();
  let mut db:crate::assets::ClipDb=serde_json::from_str(include_str!("../assets/fight/clips.json")).unwrap();equipment::add_clips(&mut db);
  let (mut full,mut partial,mut missing,mut native_null_skip)=(0,0,0,0);
  let mut empty=Vec::new();let mut missing_ids=Vec::new();let mut partial_ids=Vec::new();
  let mut native_null_ids=Vec::new();
  let recovery:serde_json::Value=serde_json::from_str(include_str!("../assets/data/shop_geometry_recovery_audit.json")).expect("shop source geometry report");
  let mut no_held_mesh=BTreeMap::new();
  for (id,item) in items{if item.kind!="Weapon"{continue;}
   let mut actor=Actor::new(0.,1.,Weapon::Fists);
   equipment::equip(&mut actor,id.clone(),String::new(),String::new(),String::new());
   let name=actor.clip();let clip=&db.clips[name];let(w,looping)=idle_window(equipment::family(&actor),name,clip);
   let frame=sample_window(clip,0.,w,looping);
   let mut vertices=Vec::new();
   if !item.renderable&&shop_source_geometry(&id).is_none(){
    missing+=1;
    shop_geometry(&actor,&frame,&mut vertices);
    let mut body_and_head=Vec::new();
    if equipment::body_visible(&actor){equipment::body_model(&actor).append(&frame,&mut body_and_head);}
    if equipment::head_visible(&actor){equipment::head_model(&actor).append(&frame,&mut body_and_head);}
    assert_eq!(vertices,body_and_head,"unexpected held mesh for {id}");
    no_held_mesh.insert(id.clone(),equipment::visual_status(&id));
    missing_ids.push(id);
    continue;
   }
   if let Some(model)=shop_source_geometry(&id).or_else(||preview_weapon_model(&actor,&frame)){
    model.append(&frame,&mut vertices);
   }
   let triangles=vertices.len()/3;
   if triangles<item.total_figures as usize{
    let source=&recovery[id.as_str()];
    let skipped=source["native_skipped_figures"].as_u64().unwrap_or(0);
    if shop_native_triangle_geometry().contains_key(&id)
      &&source["native_null_policy_verified"].as_bool()==Some(true)
      &&source["figures"].as_u64()==Some(triangles as u64)
      &&triangles as u64+skipped==item.total_figures as u64{
     native_null_skip+=1;native_null_ids.push((id.clone(),triangles,item.total_figures,skipped));
    }else{partial+=1;partial_ids.push((id.clone(),triangles,item.total_figures));}
   }else{full+=1;}
   if vertices.is_empty()||vertices.iter().flatten().any(|v|!v.is_finite()){empty.push(id);}
  }
  eprintln!("RF_SHOP_CATALOG_RUNTIME {}",serde_json::json!({
   "full":full,"partial":partial,"native_null_skip":native_null_skip,"native_null_models":native_null_ids,"no_held_mesh":no_held_mesh,"partial_models":partial_ids,"invalid_meshes":empty
  }));
  eprintln!("RF_SHOP_WEAPONS full={full} partial={partial} native_null_skip={native_null_skip} missing={missing} empty_or_invalid={empty:?}");
  eprintln!("RF_SHOP_MISSING_MODELS {missing_ids:?} RF_SHOP_PARTIAL_MODELS {partial_ids:?}");
  for id in &missing_ids{eprintln!("RF_SHOP_MISSING_REASON {id} {}",equipment::visual_status(id));}
  assert!(missing_ids.iter().all(|id|equipment::visual_status(id)!="unresolved"));
  assert_eq!(full+partial+native_null_skip+missing,236);
  assert!(empty.is_empty(),"renderable weapons with invalid idle geometry: {empty:?}");
 }
}
'''
# Run the authored entry once, then return to the existing verified idle.
preview_source=replace(preview_source,'selected_item:Option<usize>}', 'selected_item:Option<usize>,shop_kind:Option<String>}')
preview_source=replace(preview_source,' Selection{gear,action,home:s.screen==Screen::Home,screen:s.screen,selected_item}', ' let shop_kind=selected_item.map(|i|if shop_mine_items().contains(&c.items[i].id){String::from("RangedMine")}else{c.items[i].kind.clone()});\n Selection{gear,action,home:s.screen==Screen::Home,screen:s.screen,selected_item,shop_kind}')
preview_source=replace(preview_source,'attack:Option<&\'static str>,fit:Transform}', 'attack:Option<&\'static str>,fit:Transform,intro:Option<(&\'static str,FrameWindow)>}')
preview_source=replace(preview_source,'last_pose:Option<(Frame,Transform)>,transition:', 'intro_elapsed:Option<f32>,last_pose:Option<(Frame,Transform)>,transition:')
preview_source=replace(preview_source,'last_pose:None,transition:None,visual:', 'intro_elapsed:None,last_pose:None,transition:None,visual:')
preview_source=replace(preview_source,'fn fitting(lib:&Library,selection:Selection)->Option<Fitting>{',r'''
#[derive(Deserialize)]struct ShopEntrySpec{clip:String,first_frame:usize,end_frame:usize}
fn shop_entry_specs()->&'static BTreeMap<String,ShopEntrySpec>{
 static DB:OnceLock<BTreeMap<String,ShopEntrySpec>>=OnceLock::new();
 DB.get_or_init(||{
  let mut entries:BTreeMap<String,ShopEntrySpec>=serde_json::from_str(include_str!("../assets/data/shop_entry_ranges.json")).expect("original shop entry ranges");
  // Child cues may have been appended after later cues on the parent track.
  for spec in entries.values_mut(){spec.sounds.sort_by_key(|cue|cue.frame);}
  entries
 })
}
fn shop_mine_items()->&'static Vec<String>{
 static ITEMS:OnceLock<Vec<String>>=OnceLock::new();
 ITEMS.get_or_init(||serde_json::from_str(include_str!("../assets/data/shop_mine_items.json")).expect("original mine item ids"))
}
fn shop_entry_key(kind:Option<&str>,family:&str)->Option<&str>{
 match kind{Some("Armor")=>Some("Armor"),Some("Helm")=>Some("Helm"),Some("Weapon")=>Some(family),Some("RangedMine")=>Some("ranged:Mine"),_=>None}
}
fn shop_ranged_entry_items()->&'static BTreeMap<String,String>{
 static ITEMS:OnceLock<BTreeMap<String,String>>=OnceLock::new();
 ITEMS.get_or_init(||serde_json::from_str(include_str!("../assets/data/shop_ranged_entry_items.json")).expect("original ranged peaceful entry ids"))
}
fn shop_ranged_trial_items()->&'static BTreeMap<String,String>{
 static ITEMS:OnceLock<BTreeMap<String,String>>=OnceLock::new();
 ITEMS.get_or_init(||serde_json::from_str(include_str!("../assets/data/shop_ranged_trial_items.json")).expect("original ranged trial ids"))
}
fn shop_selected_entry_key<'a>(kind:Option<&str>,actor:&'a Actor)->Option<&'a str>{
 if kind==Some("Ranged"){return shop_ranged_entry_items().get(&actor.ranged_id).map(String::as_str);}
 shop_entry_key(kind,equipment::family(actor))
}
fn shop_entry(lib:&Library,selection:&Selection,actor:&Actor)->Option<(&'static str,FrameWindow)>{
 if selection.screen!=Screen::Shop{return None;}
 let key=shop_selected_entry_key(selection.shop_kind.as_deref(),actor)?;
 let spec=shop_entry_specs().get(key)?;
 let clip=lib.db.clips.get(&spec.clip)?;
 let window=FrameWindow{first:spec.first_frame.checked_sub(1)?,end:spec.end_frame};
 window.valid(clip).then_some((spec.clip.as_str(),window))
}
fn fitting(lib:&Library,selection:Selection)->Option<Fitting>{'''.replace('fn shop_entry_key(kind:Option<&str>,family:&str)->Option<&str>','fn shop_entry_key<\'a>(kind:Option<&str>,family:&\'a str)->Option<&\'a str>'))
preview_source=replace(preview_source,' Some(Fitting{selection,actor,idle,idle_window,loop_idle,attack,fit})',' let intro=shop_entry(lib,&selection,&actor);\n Some(Fitting{selection,actor,idle,idle_window,loop_idle,attack,fit,intro})')
preview_source=replace(preview_source,'preview.transition=None;preview.elapsed=0.;preview.try_attack=true;', 'preview.intro_elapsed=None;preview.transition=None;preview.elapsed=0.;preview.try_attack=true;')
preview_source=replace(preview_source,'if !active{preview.fitting=None;preview.last_pose=None;', 'if !active{preview.fitting=None;preview.intro_elapsed=None;preview.last_pose=None;')
preview_source=replace(preview_source,'preview.fitting=fitting(&lib,selected);','preview.fitting=fitting(&lib,selected);preview.intro_elapsed=preview.fitting.as_ref().and_then(|f|f.intro).map(|_|0.);')
# Avoid borrowing the whole ResMut through a retained fitting reference.
preview_source=replace(preview_source,' let delta=if fit.selection.action==Move::Cast{time.delta_secs().min(0.1)}else{time.delta_secs()};',' let is_shop=fit.selection.screen==Screen::Shop;\n let is_home=fit.selection.home;\n let intro_duration=fit.intro.and_then(|(name,w)|lib.db.clips.get(name).map(|c|w.duration(c))).unwrap_or(0.);\n let delta=if fit.selection.action==Move::Cast{time.delta_secs().min(0.1)}else{time.delta_secs()};')
preview_source=replace(preview_source,'if fit.selection.screen==Screen::Shop{begin_shop_transition(&mut preview);}','if is_shop{begin_shop_transition(preview);}')
preview_source=replace(preview_source,' else if idle_duration>0.{preview.elapsed=(preview.elapsed+delta).rem_euclid(idle_duration);}',r''' else if let Some(mut elapsed)=preview.intro_elapsed{
  if advance_trial(&mut elapsed,delta,intro_duration){preview.intro_elapsed=None;preview.elapsed=0.;begin_shop_transition(preview);}
  else{preview.intro_elapsed=Some(elapsed);}
 }else if idle_duration>0.{preview.elapsed=(preview.elapsed+delta).rem_euclid(idle_duration);}''')
preview_source=replace(preview_source,'sample(clip,elapsed+pose_offset,false)}else{let Some(clip)=lib.db.clips.get(fit.idle)else{return};',r'''sample(clip,elapsed+pose_offset,false)}
 else if let (Some(t),Some((name,window)))=(preview.intro_elapsed,fit.intro){
  let Some(clip)=lib.db.clips.get(name)else{return};sample_window(clip,t,window,false)
 }else{let Some(clip)=lib.db.clips.get(fit.idle)else{return};''')
preview_source+=r'''
#[cfg(test)]mod source_shop_entry_tests{
 use super::*;
 #[test]fn shop_entry_categories_do_not_fall_back_to_weapon_for_armor_or_magic(){
  assert_eq!(shop_entry_key(Some("Armor"),"Katana"),Some("Armor"));
  assert_eq!(shop_entry_key(Some("Helm"),"Katana"),Some("Helm"));
  assert_eq!(shop_entry_key(Some("Weapon"),"Kusarigama"),Some("Kusarigama"));
  assert_eq!(shop_entry_key(Some("Magic"),"Katana"),None);
 }
 #[test]fn imported_shop_entries_have_valid_original_ranges_and_rigs(){
  let mut db:crate::assets::ClipDb=serde_json::from_str(include_str!("../assets/fight/clips.json")).unwrap();
  equipment::add_clips(&mut db);
  for (family,spec) in shop_entry_specs(){
   let clip=&db.clips[&spec.clip];let w=FrameWindow{first:spec.first_frame-1,end:spec.end_frame};assert!(w.valid(clip));
   for f in &clip.frames[w.first..w.end]{
    assert!(f.points.len()>=67&&f.points.iter().flatten().all(|v|v.is_finite()),"{family}");
   }
   if family=="LaidoKatana"{assert!(clip.frames.iter().all(|f|f.points.len()==75));}
   assert_eq!(sample_window(clip,10000.,w,false).points,clip.frames[w.end-1].points);
  }
  eprintln!("RF_SHOP_ENTRY_COUNT {}",shop_entry_specs().len());
 }
}
'''
# Prefer the 75-node Itu geometry for authored extended preview poses.
preview_source=replace(preview_source,'if let Some(w)=equipment::weapon_model(a){w.append(f,out);}',r'''if a.weapon_id=="WPN_ITU_IPRAXHIM_MADE"&&f.points.len()==75&&shop_itu_geometry().is_some(){if let Some(w)=preview_weapon_model(a,f){w.append(f,out);}}else{if let Some(w)=equipment::weapon_model(a){w.append(f,out);}}''')
preview_source=replace(preview_source,'fn geometry(a:&Actor,f:&Frame,out:&mut Vec<[f32;3]>){',r'''
fn shop_itu_geometry()->Option<&'static equipment::Geometry>{
 static DB:OnceLock<Option<equipment::Geometry>>=OnceLock::new();
 DB.get_or_init(||serde_json::from_str(include_str!("../assets/data/shop_itu_geometry.json")).expect("verified Itu preview geometry")).as_ref()
}
fn shop_itu_weights()->Option<&'static Vec<Vec<(usize,f32)>>>{
 static DB:OnceLock<Option<Vec<Vec<(usize,f32)>>>>=OnceLock::new();
 DB.get_or_init(||serde_json::from_str(include_str!("../assets/data/shop_itu_entry_weights.json")).expect("original Itu macro weights")).as_ref()
}
fn preview_weapon_model(a:&Actor,f:&Frame)->Option<&'static equipment::Geometry>{
 if a.weapon_id=="WPN_ITU_IPRAXHIM_MADE"&&f.points.len()==75{
  if let Some(model)=shop_itu_geometry(){return Some(model);}
 }
 equipment::weapon_model(a)
}
fn geometry(a:&Actor,f:&Frame,out:&mut Vec<[f32;3]>){''')
# Preserve base skeleton continuity for mixed-layout clips. For Itu only,
# calculate absent initial extended nodes from the exact authored macro LCC.
preview_source=replace(preview_source,'if from.points.len()!=target.points.len(){return;}',
r'''if from.points.len()!=target.points.len()&&
   (from.points.len()<67||target.points.len()<67){return;}''')
preview_source=replace(preview_source,'for (p,q) in target.points.iter_mut().zip(&from.points){for axis in 0..2{p[axis]=q[axis]+(p[axis]-q[axis])*alpha;}}',
r'''let shared=if from.points.len()==target.points.len(){target.points.len()}else{67};
 for (p,q) in target.points.iter_mut().zip(&from.points).take(shared){for axis in 0..2{p[axis]=q[axis]+(p[axis]-q[axis])*alpha;}}''')
preview_source=replace(preview_source,'blend_shop_pose(from,&mut frame,a);',r'''
  if fit.actor.weapon_id=="WPN_ITU_IPRAXHIM_MADE"&&frame.points.len()==75&&from.points.len()==67{
   let mut expanded=from.clone();
   if let Some(weights)=shop_itu_weights(){
    for weights in weights{
     let mut p=[0.;2];
     for &(j,w) in weights{if let Some(q)=from.points.get(j){p[0]+=q[0]*w;p[1]+=q[1]*w;}}
     expanded.points.push(p);
    }
   }
   blend_shop_pose(&expanded,&mut frame,a);
  }else{blend_shop_pose(from,&mut frame,a);}''')
preview_source+=r'''
#[cfg(test)]mod extended_shop_rig_tests{
 use super::*;
 #[test]fn mixed_rig_transition_blends_base_without_guessing_extra_channels(){
  let mk=|n,x|Frame{page:0,rect:[0.;4],offset:[0.;2],size:[0.;2],points:vec![[x,0.];n]};
  let from=mk(67,0.);let mut target=mk(78,10.);
  blend_shop_pose(&from,&mut target,0.5);
  assert_eq!(target.points[0],[5.,0.]);assert_eq!(target.points[66],[5.,0.]);assert_eq!(target.points[67],[10.,0.]);
 }
 #[test]fn itu_extended_preview_uses_source_macro_anchors(){
  let Some(model)=shop_itu_geometry()else{return;};
  let weights=shop_itu_weights().unwrap();assert_eq!(weights.len(),8);
  assert!(weights.iter().flatten().all(|(j,w)|*j<67&&w.is_finite()));
  let mut db:crate::assets::ClipDb=serde_json::from_str(include_str!("../assets/fight/clips.json")).unwrap();
  equipment::add_clips(&mut db);
  let clip=&db.clips["laido_katana_basic_slash_1"];
  let mut actor=Actor::new(0.,1.,Weapon::Fists);equipment::equip(&mut actor,"WPN_ITU_IPRAXHIM_MADE".into(),String::new(),String::new(),String::new());
  let frame=&clip.frames[10];assert_eq!(frame.points.len(),75);
  assert!(std::ptr::eq(preview_weapon_model(&actor,frame).unwrap(),model));
  let mut old=Vec::new();let mut new=Vec::new();
  equipment::weapon_model(&actor).unwrap().append(frame,&mut old);
  model.append(frame,&mut new);
  assert!(!new.is_empty()&&new.iter().flatten().all(|v|v.is_finite()));
  assert_eq!(old.len(),new.len());assert_ne!(old,new);
  let mut short=frame.clone();short.points.truncate(67);
  assert!(std::ptr::eq(preview_weapon_model(&actor,&short).unwrap(),equipment::weapon_model(&actor).unwrap()));
 }
}
'''
# Reuse the existing source-derived solver in a private preview state.
# No reaction is applied to an Actor and no Profile/Fight resource is written.
flex_path="src/flex.rs"
flex_source=source(flex_path)
# Emit the actual version-locked solver contract once, so a subsequent
# authored-pose adapter can seed positions and history without guessing fields.
import re
flex_lines=flex_source.splitlines()
flex_contract=[]
for i,line in enumerate(flex_lines):
    if re.search(r"\bstruct\s+(?:State|Model)\b|\bfn\s+(?:new|step|matches_key|models)\s*\(",line):
        flex_contract.append({"line":i+1,"source":"\n".join(flex_lines[max(0,i-1):min(len(flex_lines),i+22)])})
print("RF_SHOP_FLEX_SOLVER_CONTRACT",json.dumps(flex_contract,ensure_ascii=True))
# Keep combat constructor unchanged; seed only the independent shop state.
flex_source=replace(flex_source,'fn new(key:&\'static str,model:&\'static Model,pose:&Pose)->Self{',
r'''fn new(key:&'static str,model:&'static Model,pose:&Pose)->Self{
  Self::new_seeded(key,model,pose,&[])
 }
 fn new_seeded(key:&'static str,model:&'static Model,pose:&Pose,seeds:&[(usize,Vec3)])->Self{''')
flex_source=replace(flex_source,'let initial=model.links.iter().map(|l|eval(&p,&l.weights).length()).collect();',
r'''// Apply the proven rigid cluster only if it does not worsen the
  // surrounding flexible links. Reject the entire seed on a bad seam.
  if !seeds.is_empty(){
   let mut seeded=p.clone();
   let mut ids=std::collections::BTreeSet::new();
   let valid=seeds.iter().all(|&(i,v)|i>=N&&i<seeded.len()&&v.is_finite()&&ids.insert(i));
   if valid{
    for &(i,v) in seeds{seeded[i]=v;}
    let compatible=model.links.iter().all(|l|{
     let touches=l.weights.iter().any(|(i,_)|ids.contains(i));
     let outside=l.weights.iter().any(|(i,_)|!ids.contains(i));
     if !touches||!outside{return true;}
     let before=eval(&p,&l.weights).length();
     let after=eval(&seeded,&l.weights).length();
     after.is_finite()&&after<=before.max(l.max).max(l.length)+0.001
      &&after+0.001>=before.min(l.min).min(l.length)
    });
    if compatible{p=seeded;}
   }
  }
  let initial=model.links.iter().map(|l|eval(&p,&l.weights).length()).collect();''')
flex_source+=r'''
/// Independent 60 Hz preview state using the imported model constraints.
/// The fixed-step accumulator never participates in the combat simulation.
#[derive(Default)]
pub(crate) struct ShopWeaponFlex{
 state:Option<State>,previous:Option<Pose>,accumulator:f32,
}
impl ShopWeaponFlex{
 pub(crate) fn advance(&mut self,key:Option<&'static str>,pose:&Pose,delta:f32){
  self.advance_seeded(key,pose,&[],delta);
 }
 pub(crate) fn advance_seeded(&mut self,key:Option<&'static str>,pose:&Pose,seeds:&[(usize,Vec3)],delta:f32){
  let Some(key)=key else{*self=Self::default();return;};
  let Some(model)=models().get(key)else{*self=Self::default();return;};
  if !pose.iter().all(|p|p.is_finite()){*self=Self::default();return;}
  if self.state.as_ref().is_none_or(|s|!s.matches_key(key)){
   self.state=Some(State::new_seeded(key,model,pose,seeds));self.previous=Some(*pose);self.accumulator=0.;return;
  }
  let dt=if delta.is_finite(){delta.clamp(0.,0.1)}else{0.};
  let old=self.previous.unwrap_or(*pose);
  let before=self.accumulator;
  self.accumulator+=dt;
  let mut consumed=DT-before;
  while self.accumulator+1e-7>=DT{
   let t=if dt>0.{(consumed/dt).clamp(0.,1.)}else{1.};
   let anchors=crate::transition::interpolate(&old,pose,t);
   // Deliberately discard the reciprocal impulse: the mannequin is kinematic.
   if let Some(state)=self.state.as_mut(){let _=state.step(&anchors);}
   self.accumulator=(self.accumulator-DT).max(0.);consumed+=DT;
  }
  self.previous=Some(*pose);
 }
 pub(crate) fn current(&self)->Option<(&State,f32)>{
  self.state.as_ref().map(|s|(s,(self.accumulator/DT).clamp(0.,1.)))
 }
}
#[cfg(test)]mod shop_flex_tests{
 use super::*;
 #[test]fn shop_flex_authored_motion_matches_at_30_60_120_fps(){
  let mut db:crate::assets::ClipDb=serde_json::from_str(include_str!("../assets/fight/clips.json")).unwrap();
  crate::equipment::add_clips(&mut db);
  let depth:std::collections::BTreeMap<String,Vec<Vec<f32>>>=serde_json::from_str(
   include_str!("../assets/data/shop_entry_depth.json")).unwrap();
  let maps:std::collections::BTreeMap<String,Vec<(usize,usize)>>=serde_json::from_str(include_str!("../assets/data/shop_flex_ranked_seeds.json")).unwrap();
  for (key,clip_name) in [
   ("mdl_weapon_nunchaku","rf_shop_nunchaku_stance"),
   ("mdl_weapon_nunchaku","rf_shop_trial_nunchaku_heavy_slash_2_45"),
   ("mdl_weapon_kusarigama","rf_shop_kusarigama_stance"),
   ("mdl_weapon_kusarigama","rf_shop_trial_kusarigama_super_slash_2_59"),
  ]{
   let clip=&db.clips[clip_name];let zs=&depth[clip_name];
   assert_eq!(clip.fps,30.);assert_eq!(zs.len(),clip.frames.len());
   let channels=clip.frames[0].points.len();
   assert!(channels>=crate::transition::N);
   for (f,z) in clip.frames.iter().zip(zs){
    assert_eq!(f.points.len(),channels,"{clip_name}: inconsistent source channels");
    assert_eq!(z.len(),channels,"{clip_name}: lost authored depth channels");
    assert!(z.iter().all(|v|v.is_finite()));
   }
   println!("RF_SHOP_FLEX_CHANNELS {}",serde_json::json!({
    "clip":clip_name,"channels_xyz":channels,"extra_channels":channels-crate::transition::N,
    "frames":zs.len(),"channel_order_verified":false
   }));
   let poses:Vec<Pose>=clip.frames.iter().zip(zs).map(|(f,z)|{
    assert!(f.points.len()>=crate::transition::N&&z.len()>=crate::transition::N);
    std::array::from_fn(|i|Vec3::new(f.points[i][0],f.points[i][1],z[i]))
   }).collect();
   assert!(poses.len()>1);
   let mut reference:Vec<Vec<Vec3>>=Vec::new();
   let mut reference_vertices:Vec<Vec<Vec3>>=Vec::new();
   let vertex_ids:Vec<usize>=models()[key].vertices.iter()
    .filter(|(_,w)|w.iter().any(|&(i,c)|i>=N&&c.abs()>1e-6))
    .map(|(&i,_)|i).collect();
   assert!(!vertex_ids.is_empty(),"{clip_name}: no flexible vertices");
   let mut max_error=0f32;
   let mut max_motion=0f32;
   let mut max_free_motion=0f32;
   let mut max_vertex_motion=0f32;
   let mut max_vertex_rate_error=0f32;
   let mapping=&maps[key];
   assert_eq!(mapping.len(),channels-N);
   assert_eq!(mapping.iter().map(|x|x.0).collect::<std::collections::BTreeSet<_>>(),(N..channels).collect());
   assert_eq!(mapping.iter().map(|x|x.1).collect::<std::collections::BTreeSet<_>>(),(N..channels).collect());
   let seeds:Vec<_>=mapping.iter().map(|&(i,k)|(i,Vec3::new(clip.frames[0].points[k][0],clip.frames[0].points[k][1],zs[0][k]))).collect();
   let base=State::new(key,&models()[key],&poses[0]);
   let mut accepted_rates=Vec::new();
   for hz in [30usize,60,120]{
    let mut preview=ShopWeaponFlex::default();
    preview.advance_seeded(Some(key),&poses[0],&seeds,0.);
    let seeded=preview.current().unwrap().0;
    let accepted=seeds.iter().all(|&(i,v)|seeded.p[i]==v);
    assert!(accepted||seeded.p==base.p,"partial full-chain initialization");
    assert_eq!(seeded.p,seeded.old);assert_eq!(seeded.p,seeded.last);
    accepted_rates.push(accepted);
    let start=preview.current().unwrap().0.p.to_vec();
    let start_vertices:Vec<Vec3>=vertex_ids.iter().map(|&i|preview.current().unwrap().0.vertex(i,0.).unwrap()).collect();
    let per_frame=hz/30;
    for frame in 1..poses.len(){
     for sub in 1..=per_frame{
      let pose=crate::transition::interpolate(&poses[frame-1],&poses[frame],sub as f32/per_frame as f32);
      preview.advance(Some(key),&pose,1./hz as f32);
     }
     let (state,alpha)=preview.current().unwrap();
     assert_eq!(state.age as usize,frame*2,"{clip_name} at {hz} FPS");
     assert!((0. ..=1.).contains(&alpha));
     assert!(!state.p.is_empty()&&state.p.iter().all(|p|p.is_finite()));
     assert_eq!(state.p.len(),start.len());
     for (p,q) in state.p.iter().zip(&start){max_motion=max_motion.max((*p-*q).length());}
     for (p,q) in state.p[N..].iter().zip(&start[N..]){max_free_motion=max_free_motion.max((*p-*q).length());}
     // Sample the same weighted, interpolated vertices used by append_flex,
     // rather than mistaking movement of the 67 body anchors for chain motion.
     let vertices:Vec<Vec3>=vertex_ids.iter().map(|&i|state.vertex(i,alpha).unwrap()).collect();
     assert!(vertices.iter().all(|v|v.is_finite()));
     for (p,q) in vertices.iter().zip(&start_vertices){max_vertex_motion=max_vertex_motion.max((*p-*q).length());}
     if hz==30{reference.push(state.p.to_vec());reference_vertices.push(vertices);}
     else{
      for (i,(p,q)) in vertices.iter().zip(&reference_vertices[frame-1]).enumerate(){
       let error=(*p-*q).length();max_vertex_rate_error=max_vertex_rate_error.max(error);
       assert!(error<0.05,"{clip_name} {hz} FPS frame {frame} flex vertex {}: {error}",vertex_ids[i]);
      }
      assert_eq!(state.p.len(),reference[frame-1].len());
      for (node,(p,q)) in state.p.iter().zip(&reference[frame-1]).enumerate(){
       let error=(*p-*q).length();max_error=max_error.max(error);
       assert!(error<0.05,"{clip_name} {hz} FPS frame {frame} node {node}: {error}");
      }
     }
    }
   }
   assert!(max_motion>0.01,"{clip_name} must move the flexible model");
   assert!(max_free_motion>0.01,"{clip_name}: free particles did not move");
   assert!(max_vertex_motion>0.01,"{clip_name}: weighted geometry did not move");
   assert!(accepted_rates.iter().all(|&a|a==accepted_rates[0]));
   println!("RF_SHOP_FLEX_FULL_SEED {}",serde_json::json!({"model":key,"clip":clip_name,"mapping":mapping,"accepted":accepted_rates[0],"fps":[30,60,120]}));
   println!("RF_SHOP_FLEX_GEOMETRY {}",serde_json::json!({
    "model":key,"clip":clip_name,"free_particles":reference[0].len()-N,
    "weighted_vertices":vertex_ids.len(),"max_free_motion":max_free_motion,
    "max_vertex_motion":max_vertex_motion,"max_vertex_rate_error":max_vertex_rate_error
   }));
   println!("RF_SHOP_FLEX_MOTION {}",serde_json::json!({
    "model":key,"clip":clip_name,"frames":poses.len(),"ticks":(poses.len()-1)*2,
    "nodes":reference[0].len(),"max_rate_error":max_error,"max_motion":max_motion
   }));
  }
 }
 #[test]fn shop_flex_named_candidate_graphs_preserve_source_channels(){
  let audit:serde_json::Value=serde_json::from_str(include_str!("../assets/data/shop_flex_channel_candidates.json")).unwrap();
  for (model,n) in [("mdl_weapon_nunchaku",75usize),("mdl_weapon_kusarigama",78usize)]{
   let row=&audit[model];
   let names=row["native_order_candidate"]["general_names"].as_array().unwrap();
   let indices=row["preview_channel_mapping"]["indices"].as_array().unwrap();
   assert_eq!(names.len(),n);assert_eq!(indices.len(),n);
   assert_eq!(names.iter().map(|v|v.as_str().unwrap()).collect::<std::collections::BTreeSet<_>>().len(),n);
   for (i,index) in indices.iter().enumerate(){assert_eq!(index.as_u64(),Some(i as u64));}
   assert_eq!(row["channel_order_verified"].as_bool(),Some(false));
   let rigid=&row["rigid_stance_match"];
   assert_eq!(rigid["edge_count"].as_u64(),Some(if n==75{12}else{6}));
   let matches=rigid["matches"].as_array().unwrap();assert!(!matches.is_empty());
   let expected=if n==75{8}else{4};
   for m in matches{
    let m=m.as_object().unwrap();assert_eq!(m.len(),expected);
    let used=m.values().map(|v|v.as_u64().unwrap() as usize).collect::<std::collections::BTreeSet<_>>();
    assert_eq!(used.len(),expected);assert!(used.iter().all(|i|*i>=67&&*i<n));
   }
   assert_eq!(rigid["native_runtime_verified"].as_bool(),Some(false));
   println!("RF_SHOP_FLEX_RIGID_MATCH {} {}",model,rigid);
   let clips=row["clips"].as_object().unwrap();assert_eq!(clips.len(),2);
   for (_,clip) in clips{
    let motion=clip["extra_displacement"].as_object().unwrap();
    assert_eq!(motion.len(),n-67);
    assert!(motion.values().all(|v|v.as_f64().is_some_and(|x|x.is_finite()&&x>=0.)));
    assert!(motion.values().any(|v|v.as_f64().unwrap()>0.01));
   }
  }
 }
 #[test]fn shop_flex_verified_seed_cluster_is_atomic_and_finite(){
  let maps:std::collections::BTreeMap<String,Vec<(usize,usize)>>=serde_json::from_str(
   include_str!("../assets/data/shop_flex_verified_seeds.json")).unwrap();
  let key="mdl_weapon_kusarigama";
  let mut db:crate::assets::ClipDb=serde_json::from_str(include_str!("../assets/fight/clips.json")).unwrap();
  crate::equipment::add_clips(&mut db);
  let clip=&db.clips["rf_shop_kusarigama_stance"];
  let depth:std::collections::BTreeMap<String,Vec<Vec<f32>>>=serde_json::from_str(
   include_str!("../assets/data/shop_entry_depth.json")).unwrap();
  let row=&depth["rf_shop_kusarigama_stance"][0];
  let f=&clip.frames[0];let pose:Pose=std::array::from_fn(|i|Vec3::new(f.points[i][0],f.points[i][1],row[i]));
  let base=State::new(key,&models()[key],&pose);
  if let Some(mapping)=maps.get(key){
   assert_eq!(mapping.len(),4);
   assert_eq!(mapping.iter().map(|x|x.1).collect::<std::collections::BTreeSet<_>>(),(74usize..78).collect());
   let seeds:Vec<_>=mapping.iter().map(|&(i,k)|(i,Vec3::new(f.points[k][0],f.points[k][1],row[k]))).collect();
   let mut preview=ShopWeaponFlex::default();preview.advance_seeded(Some(key),&pose,&seeds,0.);
   let (state,_)=preview.current().unwrap();
   let accepted=seeds.iter().all(|&(i,v)|state.p[i]==v);
   let rejected=state.p==base.p;
   assert!(accepted||rejected,"partial cluster application");
   assert_eq!(state.p,state.old);assert_eq!(state.p,state.last);
   let mut proposed=base.p.clone();
   let ids:std::collections::BTreeSet<usize>=seeds.iter().map(|&(i,_)|i).collect();
   for &(i,v) in &seeds{proposed[i]=v;}
   let rejected_links:Vec<_>=base.model.links.iter().filter_map(|l|{
    if !l.weights.iter().any(|(i,_)|ids.contains(i))||!l.weights.iter().any(|(i,_)|!ids.contains(i)){return None;}
    let before=eval(&base.p,&l.weights).length();let after=eval(&proposed,&l.weights).length();
    let lo=before.min(l.min).min(l.length);let hi=before.max(l.max).max(l.length);
    if after.is_finite()&&after<=hi+0.001&&after+0.001>=lo{return None;}
    Some(serde_json::json!({"name":l.name,"before":before,"after":after,"lo":lo,"hi":hi}))
   }).collect();
   println!("RF_SHOP_FLEX_SEED_APPLIED {}",serde_json::json!({"model":key,"mapping":mapping,"accepted":accepted,"rejected_links":rejected_links}));
   for _ in 0..60{preview.advance(Some(key),&pose,1./60.);}
   assert!(preview.current().unwrap().0.p.iter().all(|p|p.is_finite()));
  }else{
   println!("RF_SHOP_FLEX_SEED_APPLIED {}",serde_json::json!({"model":key,"accepted":false,"reason":"solver graph mapping not established"}));
  }
  let invalid=State::new_seeded(key,&models()[key],&pose,&[(N,Vec3::splat(f32::NAN))]);
  assert_eq!(invalid.p,base.p);
 }
 #[test]fn shop_flex_fixed_clock_and_model_switch(){
  let db:crate::assets::ClipDb=serde_json::from_str(include_str!("../assets/fight/clips.json")).unwrap();
  let pose=crate::ragdoll::world_points(&db.clips["stance_idle"].frames[0],"stance_idle",0,0.,1.,0.);
  for hz in [30.,60.,120.]{
   let mut state=ShopWeaponFlex::default();
   state.advance(Some("mdl_weapon_kusarigama"),&pose,0.);
   for _ in 0..hz as usize{state.advance(Some("mdl_weapon_kusarigama"),&pose,1./hz);}
   let (s,a)=state.current().unwrap();assert_eq!(s.age,60);assert!((0. ..=1.).contains(&a));
   assert!(s.p.iter().all(|p|p.is_finite()));
   state.advance(Some("mdl_weapon_nunchaku"),&pose,0.);
   let (s,_)=state.current().unwrap();assert!(s.matches_key("mdl_weapon_nunchaku"));assert_eq!(s.age,0);
   state.advance(None,&pose,0.);assert!(state.current().is_none());
  }
 }
}
'''
write(flex_path,flex_source)
preview_source=replace(preview_source,'intro_elapsed:Option<f32>,last_pose:', 'weapon_flex:crate::flex::ShopWeaponFlex,intro_elapsed:Option<f32>,last_pose:')
preview_source=replace(preview_source,'intro_elapsed:None,last_pose:None,', 'weapon_flex:Default::default(),intro_elapsed:None,last_pose:None,')
preview_source=replace(preview_source,'if !active{preview.fitting=None;preview.intro_elapsed=None;', 'if !active{preview.fitting=None;preview.weapon_flex=Default::default();preview.intro_elapsed=None;')
# The source preview keeps a 2D rig. Recover the matching Z samples for
# authored entry clips, or use the base package's original depth sampler.
preview_source=replace(preview_source,'fn fitting(lib:&Library,selection:Selection)->Option<Fitting>{',r'''
fn shop_depth()->&'static BTreeMap<String,Vec<Vec<f32>>>{
 static DB:OnceLock<BTreeMap<String,Vec<Vec<f32>>>>=OnceLock::new();
 DB.get_or_init(||serde_json::from_str(include_str!("../assets/data/shop_entry_depth.json")).expect("original shop entry depth"))
}
fn preview_flex_pose(lib:&Library,frame:&Frame,fit:&Fitting,is_try:bool,elapsed:f32,intro:Option<f32>,pose_offset:f32)->Option<(crate::transition::Pose,Vec<(usize,Vec3)>)>{
 if frame.points.len()<crate::transition::N{return None;}
 let (name,window,seconds,looping)=if is_try{
  let name=fit.attack?;let clip=lib.db.clips.get(name)?;(name,FrameWindow::full(clip),elapsed+pose_offset,false)
 }else if let (Some(t),Some((name,w)))=(intro,fit.intro){(name,w,t,false)}
 else{(fit.idle,fit.idle_window,elapsed,fit.loop_idle)};
 let clip=lib.db.clips.get(name)?;if !window.valid(clip){return None;}
 let count=window.end-window.first;
 let t=if seconds.is_finite(){seconds.max(0.)*clip.fps}else{0.};
 let t=if looping{t.rem_euclid(count as f32)}else{t.min((count-1) as f32)};
 let i=window.first+t.floor() as usize;
 let j=if i+1<window.end{i+1}else if looping{window.first}else{i};
 let (z0,z1)=if let Some(rows)=shop_depth().get(name){
  let a=rows.get(i)?;let b=rows.get(j)?;
  if a.len()<crate::transition::N||b.len()<crate::transition::N{return None;}
  (std::array::from_fn::<_,{crate::transition::N},_>(|k|a[k]),std::array::from_fn::<_,{crate::transition::N},_>(|k|b[k]))
 }else{
  let a=crate::ragdoll::world_points_at(frame,name,i as f32*60./clip.fps,0.,1.,0.);
  let b=crate::ragdoll::world_points_at(frame,name,j as f32*60./clip.fps,0.,1.,0.);
  (std::array::from_fn(|k|a[k].z),std::array::from_fn(|k|b[k].z))
 };
 let pose=std::array::from_fn(|k|Vec3::new(frame.points[k][0],frame.points[k][1],z0[k]+(z1[k]-z0[k])*t.fract()));
 // Full, source-ranked initialization is preview-only and remains
 // subject to the existing atomic seam guard. No native-order claim.
 let mut seeds=Vec::new();
 let key=equipment::model_keys(&fit.actor)[2];
 let canonical=matches!((key,name),
  (Some("mdl_weapon_kusarigama"),"rf_shop_kusarigama_stance"|"rf_shop_trial_kusarigama_super_slash_2_59")|
  (Some("mdl_weapon_nunchaku"),"rf_shop_nunchaku_stance"|"rf_shop_trial_nunchaku_heavy_slash_2_45"));
 if canonical{
  static SEEDS:OnceLock<BTreeMap<String,Vec<(usize,usize)>>>=OnceLock::new();
  let db=SEEDS.get_or_init(||serde_json::from_str(include_str!("../assets/data/shop_flex_ranked_seeds.json")).expect("source ranked shop flex seed mapping"));
  if let (Some(mapping),Some(rows))=(key.and_then(|k|db.get(k)),shop_depth().get(name)){
   for &(particle,channel) in mapping{
    let a=clip.frames[i].points.get(channel)?;let b=clip.frames[j].points.get(channel)?;
    let a=Vec3::new(a[0],a[1],*rows.get(i)?.get(channel)?);
    let b=Vec3::new(b[0],b[1],*rows.get(j)?.get(channel)?);
    seeds.push((particle,a.lerp(b,t.fract())));
   }
  }
 }
 Some((pose,seeds))
}
fn fitting(lib:&Library,selection:Selection)->Option<Fitting>{''')
# Keep the existing geometry anchor for the downstream Home camera overlay.
preview_source=replace(preview_source,'if verts.is_empty(){verts=vec![[0.,0.,0.];3];}',r'''
 if fit.selection.screen==Screen::Shop{
  let family=equipment::family(&fit.actor);
  // Only weapon models that already have a source flex graph participate.
  // The Itu extended geometry is handled independently by its authored rig.
  let key=if matches!(family,"Nunchaku"|"Kusarigama"|"CompositeSword"|"CompositeScythe"|"CompositeGlaive"|"CompositeStaff"|"CompositeSpear"){equipment::model_keys(&fit.actor)[2]}else{None};
  if let Some((pose,seeds))=preview_flex_pose(&lib,&frame,fit,is_try,elapsed,preview.intro_elapsed,pose_offset){
   preview.weapon_flex.advance_seeded(key,&pose,&seeds,delta);
  }else{preview.weapon_flex=Default::default();}
  if let Some((state,alpha))=preview.weapon_flex.current(){
   if let Some(w)=preview_weapon_model(&fit.actor,&frame){
    verts.clear();
    if equipment::body_visible(&fit.actor){equipment::body_model(&fit.actor).append(&frame,&mut verts);}
    if equipment::head_visible(&fit.actor){equipment::head_model(&fit.actor).append(&frame,&mut verts);}
    w.append_flex(&frame,&mut verts,Some(state),0.,1.,alpha);
   }
  }
 }else{preview.weapon_flex=Default::default();}
 if verts.is_empty(){verts=vec![[0.,0.,0.];3];}''')
# Shop-only demonstration clips and one-shot source sound dispatch.
audio_path="src/audio.rs"
audio_source=source(audio_path)
audio_source+=r'''
/// One-shot shop cues belong to the current demonstration's audio scope.
pub(crate) fn shop_sound(commands:&mut Commands,server:&AssetServer,scope:&mut Option<Entity>,name:&str,volume:f32){
 let Some(file)=path(name)else{return;};
 let owner=*scope.get_or_insert_with(||commands.spawn_empty().id());
 commands.spawn((ChildOf(owner),AudioPlayer::new(server.load(file)),PlaybackSettings::DESPAWN.with_volume(Volume::Linear(volume.clamp(0.,1.)))));
}
pub(crate) fn stop_shop_sounds(commands:&mut Commands,scope:&mut Option<Entity>){
 if let Some(owner)=scope.take(){commands.entity(owner).try_despawn();}
}
'''
# Preserve the source movement selected at the contact and the item carried by a projectile.
audio_source=replace(audio_source,'fn source_move(a:&Actor)', 'pub(crate) fn source_move(a:&Actor)')
audio_source=replace(audio_source,'const MAX_QUEUE:usize=128;',r'''const MAX_QUEUE:usize=128;
const HIT_SOUNDS:&[&str]=&["snd_hit1","snd_hit2","snd_hit3","snd_hit4","snd_hit5","snd_hit6"];
const BLOCK_SOUNDS:&[&str]=&["block1","block2","block3","block4","block5"];

fn ranged_subtype(id:&str)->&'static str{
 crate::equipment::item(id).map(|item|item.subtype.as_str()).unwrap_or("")
}
fn ranged_contact_move(id:&str)->Option<&'static str>{
 Some(match ranged_subtype(id){
  "Shuriken"=>"ShurikenFly",
  "Kunai"=>"KunaiFly",
  "KunaiOfWind"=>"KunaiOfWindFly",
  // The three source needle flight routes have the same Strike cue bank.
  "Needles"=>"NeedlesFlyMiddle",
  "Chakram"=>"ChakramFly",
  "Skull"=>"SkullFly",
  "CircularSaw"=>"CircularSawFly",
  "Blaster"|"BlasterRed"=>"RangedBlasterBullet",
  "Crossbow"=>"RangedCrossbowBolt",
  "Mine"=>"MineStart",
  "TitansHarpoon"=>"TitansHarpoonFly",
  "RootPotion"=>"RootPotionFly",
  "GlaivebowArrow"=>"GlaivebowArrowMiddle",
  "SaturnBlaster"=>"SaturnBlasterModelStrike",
  _=>return None,
 })
}
fn ranged_launch_sound(id:&str)->Option<&'static str>{
 Some(match ranged_subtype(id){
  // These release cues are already played by the selected fighter's animation.
  "Chakram"|"Skull"|"Kunai"|"KunaiOfWind"|"Needles"=>return None,
  "Mine"|"GlaivebowArrow"|"SaturnBlaster"=>return None,
  "Crossbow"=>"snd_bow_fast",
  "Blaster"|"BlasterRed"=>"snd_musket_shot_1",
  "TitansHarpoon"=>"snd_harpoon_shoot",
  _=>"snd_shuriken_fly",
 })
}
fn projectile_strike_cue(cue:&Cue)->bool{
 cue.event=="Strike"&&!cue.enemy_only&&cue.voice.is_empty()&&!cue.paths.is_empty()
}
fn itu_blade_sound(actor:&Actor,movement:&str,cue:&Cue)->bool{
 // These two packaged sounds are blade scrapes, with their own authored frames.
 // The hero's voice cues continue to use the actor's voice selection.
 if actor.weapon_id!="WPN_ITU_IPRAXHIM_MADE"||!actor.weapon.armed()||!movement.starts_with("LaidoKatana")
    ||cue.voice!="Itu"||!cue.event.is_empty()||cue.frame.is_none()||cue.looped{
  return false;
 }
 let [file]=cue.paths.as_slice()else{return false;};
 ["itu_katana_scrape_short_1","itu_katana_scrape_short_2"].iter().any(|name|path(name)==Some(file.as_str()))
}''')
audio_source=replace(audio_source,
 '   if !cue.voice.is_empty()&&(a.dummy||cue.voice!=a.voice){continue;}',
 '   if !cue.voice.is_empty()&&(a.dummy||(cue.voice!=a.voice&&!itu_blade_sound(a,movement,cue))){continue;}')
audio_source=replace(audio_source,' fn cues(&mut self,movement:&str',r''' fn play_cue(&mut self,cue:&Cue,key:Option<(usize,u64)>){
  self.serial=self.serial.wrapping_add(1);
  let file=&cue.paths[(self.serial as usize)%cue.paths.len()];
  self.play(file,cue.volume,key);
 }
 fn cues(&mut self,movement:&str''')
audio_source=replace(audio_source,r'''   self.serial=self.serial.wrapping_add(1);let file=&cue.paths[(self.serial as usize)%cue.paths.len()];
   // Only frame/start cues may loop; one-shot contacts must never spawn an endless sound.
   let key=(cue.looped&&event!="Strike"&&event!="AnimationEnd").then_some((owner,generation));
   self.play(file,cue.volume,key);played=true;''',r'''   // Only frame/start cues may loop.
   let key=(cue.looped&&event!="Strike"&&event!="AnimationEnd").then_some((owner,generation));
   self.play_cue(cue,key);played=true;''')
audio_source=replace(audio_source,'   self.serial=self.serial.wrapping_add(1);let file=&cue.paths[(self.serial as usize)%cue.paths.len()];self.play(file,cue.volume,None);','   self.play_cue(cue,None);')
audio_source=replace(audio_source,r''' pub fn strike(&mut self,a:&Actor,owner:usize,blocked:bool,critical:bool){
  if blocked{self.random_named(&["block1","block2","block3","block4","block5"],0.85);}
  else{let movement=source_move(a);if !self.cues(movement,a,owner,"Strike",None,self.track[owner].generation){self.random_named(&["snd_hit1","snd_hit2","snd_hit3","snd_hit4","snd_hit5","snd_hit6"],0.85);}if critical{self.random_named(&["snd_critical_sfx","snd_crit"],0.9);}}
 }
 pub fn shot_hit(&mut self,magic:bool,subtype:&str,blocked:bool,head:bool){
  if blocked{self.random_named(&["block1","block2","block3"],0.85);return;}
  let effect=match subtype{"RifleShot"=>"snd_musket_shot_1","FireBall"|"Fireball"=>"snd_magic_fireball_end","FireSplash"=>"snd_magic_fire_splash_end","IceBall"=>"snd_magic_ice_ball_end","EnergyBall"=>"snd_magic_energyball_end","WaterBall"=>"snd_magic_water_ball_end","MagicWave"|"Wave"=>"snd_magic_wave_end","MagicBomb"|"Bomb"=>"snd_magic_bomb_end","MindThrow"=>"snd_magic_mind_throw_hit","LightningArrow"=>"snd_magic_lightningarrow_end",_=>""};
  if !magic||!self.named(effect,0.9){self.random_named(&["snd_hit1","snd_hit2","snd_hit3","snd_hit4"],0.85);}if head{self.named("snd_critical_sfx",0.8);}
 }''',r''' pub fn strike(&mut self,a:&Actor,owner:usize,blocked:bool,critical:bool){
  self.strike_from_move(a,owner,source_move(a),blocked,critical);
 }
 pub(crate) fn strike_from_move(&mut self,a:&Actor,owner:usize,movement:&str,blocked:bool,critical:bool){
  if blocked{self.random_named(BLOCK_SOUNDS,0.85);return;}
  if !self.cues(movement,a,owner,"Strike",None,self.track[owner].generation){
   self.random_named(HIT_SOUNDS,0.85);
  }
  if critical{self.random_named(&["snd_critical_sfx","snd_crit"],0.9);}
 }
 fn projectile_strike(&mut self,movement:&str)->bool{
  let mut played=false;
  if let Some(cues)=index().moves.get(movement){
   for cue in cues.iter().filter(|cue|projectile_strike_cue(cue)){
    self.play_cue(cue,None);
    played=true;
   }
  }
  // Direct original RangedCrossbowBolt Actions/RandomSound[Event=Strike].
  // Do not invent a replacement asset when the original name is unavailable.
  if !played&&movement=="RangedCrossbowBolt"{played=self.named("snd_multibow_hit",1.0);}
  played
 }
 pub fn shot_hit(&mut self,magic:bool,subtype:&str,ranged_id:&str,blocked:bool,critical:bool){
  if blocked{self.random_named(&BLOCK_SOUNDS[..3],0.85);return;}
  if subtype=="RifleShot"{
   if !self.projectile_strike("RifleShotMiddle"){self.random_named(HIT_SOUNDS,0.85);}
  }else if !magic{
   if !ranged_contact_move(ranged_id).is_some_and(|movement|self.projectile_strike(movement)){
    self.random_named(HIT_SOUNDS,0.85);
   }
  }else{
   let effect=match subtype{"FireBall"|"Fireball"=>"snd_magic_fireball_end","FireSplash"=>"snd_magic_fire_splash_end","IceBall"=>"snd_magic_ice_ball_end","EnergyBall"=>"snd_magic_energyball_end","WaterBall"=>"snd_magic_water_ball_end","MagicWave"|"Wave"=>"snd_magic_wave_end","MagicBomb"|"Bomb"=>"snd_magic_bomb_end","MindThrow"=>"snd_magic_mind_throw_hit","LightningArrow"=>"snd_magic_lightningarrow_end",_=>""};
   if !self.named(effect,0.9){self.random_named(&HIT_SOUNDS[..4],0.85);}
  }
  if critical{self.named("snd_critical_sfx",0.8);}
 }''')
audio_source=replace(audio_source,r'''  let effect=if magic{match subtype{"RifleShot"=>"snd_musket_shot_1","FireBall"|"Fireball"=>"snd_magic_fireball_middle","FireSplash"=>"snd_magic_fire_splash_middle1","EnergyBall"=>"snd_magic_energyball_middle","LightningArrow"=>"snd_magic_lightningarrow_middle","IceBall"=>"snd_magic_ice_ball_start","MagicAcidCloud"=>"snd_magic_acid_cloud",_=>""}}else{match crate::equipment::item(ranged).map(|i|i.subtype.as_str()).unwrap_or(""){"Crossbow"=>"snd_bow_fast","Blaster"=>"energy_shot_1",_=>"snd_shuriken_fly"}};
  self.named(effect,0.8);''',r'''  if !magic{
   if let Some(name)=ranged_launch_sound(ranged){self.named(name,0.8);}
   return;
  }
  let effect=match subtype{"RifleShot"=>"snd_musket_shot_1","FireBall"|"Fireball"=>"snd_magic_fireball_middle","FireSplash"=>"snd_magic_fire_splash_middle1","EnergyBall"=>"snd_magic_energyball_middle","LightningArrow"=>"snd_magic_lightningarrow_middle","IceBall"=>"snd_magic_ice_ball_start","MagicAcidCloud"=>"snd_magic_acid_cloud",_=>""};
  self.named(effect,0.8);''')
audio_source+=r'''
#[cfg(test)]
mod weapon_hit_audio_tests{
 use super::*;
 use std::{collections::BTreeSet,path::Path};
 use crate::inventory::Weapon;

 fn files(audio:&AudioState)->Vec<&str>{
  audio.queue.iter().map(|play|play.file.as_str()).collect()
 }

 #[test]
 fn authored_impact_survives_attacker_reaction_and_uses_the_projectile_bank(){
  let mut audio=AudioState::default();
  let attacker=Actor::new(0.,1.,Weapon::Fists);
  // A trade can replace the source actor's active move before the second hit commits.
  audio.strike_from_move(&attacker,0,"TwoHandedAxeSlash",false,false);
  let axe=path("sfx_wpn_axe_hit_02").unwrap();
  assert_eq!(files(&audio),[axe]);

  audio.queue.clear();
  audio.strike_from_move(&attacker,0,"TwoHandedAxeSlash",true,false);
  assert_eq!(audio.queue.len(),1);
  assert!(BLOCK_SOUNDS.iter().any(|name|path(name)==Some(audio.queue[0].file.as_str())));

  audio.queue.clear();
  audio.shot_launch(true,"RifleShot","");
  assert_eq!(files(&audio),[path("snd_musket_shot_1").unwrap()]);
  audio.queue.clear();
  audio.shot_hit(true,"RifleShot","",false,false);
  assert!(files(&audio).contains(&path("snd_musket_shot_2").unwrap()));
  assert!(!files(&audio).contains(&path("snd_musket_shot_1").unwrap()));
  audio.queue.clear();
  audio.shot_hit(false,"","RANGED_SUPER_MINE",false,false);
  assert!(files(&audio).contains(&path("snd_magic_bomb_end").unwrap()));
  audio.queue.clear();
  audio.shot_hit(false,"","RANGED_HW15_SKULL",false,false);
  assert!(files(&audio).contains(&path("snd_magic_wave_end").unwrap()));
  audio.queue.clear();
  audio.shot_hit(false,"","RANGED_BLASTER_ROGUESFORTUNE_25",true,false);
  assert_eq!(audio.queue.len(),1);
  assert!(BLOCK_SOUNDS.iter().any(|name|path(name)==Some(audio.queue[0].file.as_str())));

  for id in ["RANGED_BLASTER","RANGED_BLASTER_ROGUESFORTUNE_25"]{
   audio.queue.clear();
   audio.shot_launch(false,"",id);
   assert_eq!(files(&audio),[path("snd_musket_shot_1").unwrap()]);
  }
  audio.queue.clear();
  audio.shot_launch(false,"","RANGED_BP_S4_PIRATE");
  assert_eq!(files(&audio),[path("snd_bow_fast").unwrap()]);
 }

 #[test]
 fn itu_scrapes_follow_the_equipped_blade_without_playing_the_hero_voice(){
  let mut actor=Actor::new(0.,1.,Weapon::Fists);
  crate::equipment::equip(&mut actor,"WPN_ITU_IPRAXHIM_MADE".into(),String::new(),String::new(),String::new());
  let trials:[(Move,&str,&[&str]);3]=[
   (Move::Punch,"LaidoKatanaSlash",&["itu_katana_scrape_short_2"]),
   (Move::Low,"LaidoKatanaLowSlash",&["itu_katana_scrape_short_1","itu_katana_scrape_short_2"]),
   (Move::Double,"LaidoKatanaDoubleSlash",&["itu_katana_scrape_short_2","itu_katana_scrape_short_1","itu_katana_scrape_short_2"]),
  ];
  for (action,movement,scrapes) in trials{
   actor.anim.set(action);
   actor.voice="Male".into();
   let expected=scrapes.iter().map(|name|path(name).unwrap()).collect::<Vec<_>>();
   let mut audio=AudioState::default();
   audio.cues(movement,&actor,0,"",Some((0,u32::MAX)),1);
   assert_eq!(files(&audio),expected,"{movement}");
   audio.queue.clear();
   actor.voice="Itu".into();
   audio.cues(movement,&actor,0,"",Some((0,u32::MAX)),1);
   let heard=files(&audio);
   assert!(heard.iter().any(|file|!expected.contains(file)),"missing hero voice for {movement}");
   assert_eq!(heard.into_iter().filter(|file|expected.contains(file)).collect::<Vec<_>>(),expected,"{movement}");
  }
  let mut unarmed=actor;
  unarmed.weapon=Weapon::Fists;
  unarmed.voice="Male".into();
  let mut audio=AudioState::default();
  assert!(!audio.cues("LaidoKatanaSlash",&unarmed,0,"",Some((0,u32::MAX)),1));
 }
 #[test]
 fn crossbow_and_last_untimed_melee_source_audio(){
  let mut audio=AudioState::default();
  let original=path("snd_multibow_hit");
  let movement=ranged_contact_move("RANGED_BP_S4_PIRATE");
  assert_eq!(movement,Some("RangedCrossbowBolt"));
  audio.shot_hit(false,"","RANGED_BP_S4_PIRATE",false,false);
  assert!(!audio.queue.is_empty());
  if let Some(file)=original{
   assert!(Path::new(env!("CARGO_MANIFEST_DIR")).join("assets").join(file).is_file());
   assert!(files(&audio).contains(&file),"crossbow must use its packaged original impact");
  }
  let details=|name:&str|index().moves.get(name).into_iter().flatten().map(|cue|
   serde_json::json!({"event":cue.event,"voice":cue.voice,"frame":cue.frame,"paths":cue.paths})).collect::<Vec<_>>();
  let summary=serde_json::json!({"crossbow_original_path":original,"crossbow_played":files(&audio),"crossbow_index":details("RangedCrossbowBolt"),"shadow_index":details("tttttc")});
  println!("RF_REMAINING_WEAPON_AUDIO {}",summary);
 }
 #[test]
 fn equipped_weapon_audio_resolves_to_packaged_files(){
  let items:BTreeMap<String,crate::equipment::Item>=serde_json::from_str(include_str!("../assets/equipment/items.json")).unwrap();
  let shared:BTreeSet<_>=HIT_SOUNDS.iter().map(|name|path(name).expect("shared hit sound")).collect();
  let mut assets=BTreeSet::<String>::new();
  let mut melee_count=0;
  let mut authored_melee=0;
  let mut melee_actions=0;
  let mut melee_with_timed_audio=0;
  let mut melee_without_timed_effect=Vec::new();
  let mut melee_with_distinct_hit=BTreeSet::new();
  let mut ranged_count=0;
  let mut ranged_with_distinct_hit=BTreeSet::new();
  let mut ranged_fallback=Vec::new();
  for (id,item) in &items{
   if item.kind=="Weapon"&&!matches!(id.as_str(),"BlasterBullet"|"BlasterRedBullet"|"SkeletonCircularSaw"|"SkeletonTonfa"|"MAGIC_MINE"){
    melee_count+=1;
    let mut actor=Actor::new(0.,1.,Weapon::Fists);
    crate::equipment::equip(&mut actor,id.clone(),String::new(),String::new(),String::new());
    for action in [Move::Punch,Move::Heavy,Move::Upper,Move::Low,Move::Spin,Move::Double,Move::Super]{
     melee_actions+=1;
     actor.anim.set(crate::equipment::resolve(&actor,action));
     let movement=source_move(&actor);
     let cues=index().moves.get(movement).map(Vec::as_slice).unwrap_or_default();
     if cues.iter().any(projectile_strike_cue){authored_melee+=1;}
     if cues.iter().any(|cue|cue.event.is_empty()&&!cue.paths.is_empty()&&cue.voice.is_empty()){
      melee_with_timed_audio+=1;
     }else if !cues.iter().any(|cue|itu_blade_sound(&actor,movement,cue)){
      melee_without_timed_effect.push((id.clone(),format!("{action:?}"),movement));
     }
     assets.extend(cues.iter().flat_map(|cue|cue.paths.iter().cloned()));
     let mut audio=AudioState::default();
     audio.strike(&actor,0,false,false);
     assert!(!audio.queue.is_empty(),"{id} {action:?} {movement}");
     if audio.queue.iter().any(|play|!shared.contains(play.file.as_str())){
      melee_with_distinct_hit.insert(id.clone());
     }
     assets.extend(audio.queue.into_iter().map(|play|play.file));
    }
   }else if item.kind=="Ranged"&&id!="NoRanged"{
    ranged_count+=1;
    match ranged_contact_move(id).and_then(|movement|index().moves.get(movement)){
     Some(cues) if cues.iter().any(projectile_strike_cue)=>{
      assets.extend(cues.iter().filter(|cue|projectile_strike_cue(cue)).flat_map(|cue|cue.paths.iter().cloned()));
     }
     _ if ranged_subtype(id)=="Crossbow"&&path("snd_multibow_hit").is_some()=>{},
     _=>ranged_fallback.push(id.clone()),
    }
    let mut audio=AudioState::default();
    audio.shot_hit(false,"",id,false,false);
    assert!(!audio.queue.is_empty(),"{id}");
    if audio.queue.iter().any(|play|!shared.contains(play.file.as_str())){
     ranged_with_distinct_hit.insert(id.clone());
    }
    audio.shot_launch(false,"",id);
    assets.extend(audio.queue.into_iter().map(|play|play.file));
    assert!(ranged_launch_sound(id).is_none_or(|name|path(name).is_some()),"{id}");
   }
  }
  let root=Path::new(env!("CARGO_MANIFEST_DIR")).join("assets");
  for asset in &assets{assert!(root.join(asset).is_file(),"missing weapon audio file {asset}");}
  assert!(melee_with_distinct_hit.contains("WEAPON_NONNA"));
  assert!(ranged_with_distinct_hit.contains("RANGED_SUPER_MINE"));
  let summary=serde_json::json!({
   "melee_items":melee_count,"melee_attack_paths":melee_actions,"melee_with_authored_contact":authored_melee,
   "melee_with_timed_unvoiced_cues":melee_with_timed_audio,
   "melee_with_confirmed_timed_effect":melee_actions-melee_without_timed_effect.len(),"melee_without_timed_effect":melee_without_timed_effect,
   "melee_with_distinct_hit":melee_with_distinct_hit,
   "ranged_items":ranged_count,"ranged_shared_fallback":ranged_fallback,"ranged_with_distinct_hit":ranged_with_distinct_hit,
   "packaged_paths_checked":assets.len()
  });
  if std::env::var("GITHUB_ACTIONS").as_deref()==Ok("true"){
   println!("::notice title=Weapon audio coverage::{summary}");
  }else{
   println!("RF_WEAPON_AUDIO_COVERAGE {summary}");
  }
 }
}
'''
write(audio_path,audio_source)
# Report the exact retained source, not a guessed sound inferred from weapon type.
import xml.etree.ElementTree as audio_et
audio_moves=audio_et.parse(R/"source_data/config/animations/moves.xml").getroot()
audio_rows={}
for audio_move in audio_moves.iter("Move"):
    if audio_move.get("Name") in {"tttttc","RangedCrossbowBolt","LaidoKatanaSlash","LaidoKatanaLowSlash","LaidoKatanaDoubleSlash"}:
        audio_rows.setdefault(audio_move.get("Name"),[]).append({
            "template":audio_move.get("Template"),
            "attributes":dict(audio_move.attrib),
            "locks":audio_et.tostring(audio_move.find("Locks"),encoding="unicode") if audio_move.find("Locks") is not None else None,
            "conditions":audio_et.tostring(audio_move.find("Conditions"),encoding="unicode") if audio_move.find("Conditions") is not None else None,
            "intervals":audio_et.tostring(audio_move.find("Intervals"),encoding="unicode") if audio_move.find("Intervals") is not None else None,
            "actions":audio_et.tostring(audio_move.find("Actions"),encoding="unicode") if audio_move.find("Actions") is not None else None
        })
assert any('snd_multibow_hit' in (row["actions"] or "") for row in audio_rows.get("RangedCrossbowBolt",[])), "original crossbow impact binding missing"
print("RF_REMAINING_WEAPON_AUDIO_XML",json.dumps(audio_rows,ensure_ascii=False))
# Identify the actual ShadowLegacy attack candidates by original item locks.
# No fabricated move or sound assignment is made from the item name.
shadow_candidates=[]
for audio_move in audio_moves.iter("Move"):
    if not any(n.get("SubType")=="ShadowLegacy" or n.get("Name")=="WEAPON_SHADOW_SF3" for n in audio_move.iter("Item")):
        continue
    shadow_candidates.append({"name":audio_move.get("Name"),"template":audio_move.get("Template"),
                              "type":audio_move.get("Type"),"xml":audio_et.tostring(audio_move,encoding="unicode")})
print("RF_SHADOW_LEGACY_SOURCE",json.dumps(shadow_candidates,ensure_ascii=False))
report["shadow_legacy_source_candidates"]=[{"name":row["name"],"template":row["template"],"type":row["type"]} for row in shadow_candidates]
p="src/core.rs";s=source(p)
s=replace(s," // Resolve the independent critical roll at commit time, never in the CCD sweep.",
 " let attack_audio_moves=f.actors.each_ref().map(crate::audio::source_move);\n // Resolve the independent critical roll at commit time, never in the CCD sweep.")
s=replace(s,"ff.audio.strike(attacker,owner,h.blocked,h.critical);",
 "ff.audio.strike_from_move(attacker,owner,attack_audio_moves[owner],h.blocked,h.critical);")
s=replace(s,"let (magic,subtype,point,direction)=(h.magic,h.subtype.clone(),h.point,h.direction);",
 "let ranged_id=h.ranged_id.clone();let (magic,subtype,point,direction)=(h.magic,h.subtype.clone(),h.point,h.direction);")
s=replace(s,"ff.audio.shot_hit(magic,&subtype,blocked,critical);",
 "ff.audio.shot_hit(magic,&subtype,&ranged_id,blocked,critical);")
write(p,s)
p="src/special.rs";s=source(p)
s=replace(s,"pub(crate) subtype:String,pub(crate) point:Vec2,",
 "pub(crate) subtype:String,pub(crate) ranged_id:String,pub(crate) point:Vec2,")
s=replace(s,"subtype:s.subtype.clone(),point:contact.point,",
 "subtype:s.subtype.clone(),ranged_id:s.ranged_id.clone(),point:contact.point,")
write(p,s)

preview_source=replace(preview_source,'#[derive(Deserialize)]struct ShopEntrySpec{clip:String,first_frame:usize,end_frame:usize}',r'''
#[derive(Deserialize)]struct ShopCue{frame:usize,name:String,voice:String,volume:f32}
#[derive(Deserialize)]struct ShopEntrySpec{clip:String,first_frame:usize,end_frame:usize,try_on_end:bool,sounds:Vec<ShopCue>}
fn shop_trial(lib:&Library,selection:&Selection,actor:&Actor)->Option<&'static ShopEntrySpec>{
 if selection.screen!=Screen::Shop{return None;}
 let spec=if selection.shop_kind.as_deref()==Some("Ranged"){
  shop_ranged_trial_items().get(&actor.ranged_id).and_then(|key|shop_entry_specs().get(key))?
 }else{
  let key=shop_entry_key(selection.shop_kind.as_deref(),equipment::family(actor))?;
  shop_entry_specs().get(&format!("trial:{key}")).or_else(||{
   matches!(key,"Armor"|"Helm").then(||shop_entry_specs().get(key)).flatten()
  })?
 };
 let clip=lib.db.clips.get(&spec.clip)?;
 let window=FrameWindow{first:spec.first_frame.checked_sub(1)?,end:spec.end_frame};
 // Armor/helm share their entry animation. It is trimmed for trial playback
 // through the window, while weapon aliases are already private and bounded.
 window.valid(clip).then_some(spec)
}
fn shop_trial_window(fit:&Fitting,clip:&Clip)->FrameWindow{
 fit.trial.map(|s|FrameWindow{first:s.first_frame-1,end:s.end_frame}).unwrap_or_else(||FrameWindow::full(clip))
}
fn shop_due_cues<'a>(spec:&'a ShopEntrySpec,cursor:&mut Option<usize>,elapsed:f32,fps:f32,enabled:bool)->impl Iterator<Item=&'a ShopCue>+'a{
 let last=(spec.end_frame-spec.first_frame) as f32;
 let current=(elapsed.max(0.)*fps).min(last).floor() as usize;
 let previous=*cursor;
 // Muting consumes cues. A repeated or earlier sample cannot replay them.
 *cursor=Some(previous.map_or(current,|old|old.max(current)));
 spec.sounds.iter().filter(move |cue|enabled&&previous.is_none_or(|old|cue.frame>old)&&cue.frame<=current)
}
fn shop_play_cues(commands:&mut Commands,server:&AssetServer,actor:&Actor,spec:&ShopEntrySpec,cursor:&mut Option<usize>,scope:&mut Option<Entity>,elapsed:f32,fps:f32,enabled:bool){
 for cue in shop_due_cues(spec,cursor,elapsed,fps,enabled){
  if cue.voice.is_empty()||cue.voice==actor.voice{
   crate::audio::shop_sound(commands,server,scope,&cue.name,cue.volume);
  }
 }
}
''')
preview_source=replace(preview_source,'intro:Option<(&\'static str,FrameWindow)>}', 'intro:Option<(&\'static str,FrameWindow)>,trial:Option<&\'static ShopEntrySpec>}')
preview_source=replace(preview_source,' let intro=shop_entry(lib,&selection,&actor);',r'''
 let intro=shop_entry(lib,&selection,&actor);
 let trial=shop_trial(lib,&selection,&actor);
 let attack=trial.map(|s|s.clip.as_str()).or(attack).or_else(||(selection.screen==Screen::Shop).then_some(idle));''')
preview_source=replace(preview_source,'Some(Fitting{selection,actor,idle,idle_window,loop_idle,attack,fit,intro})','Some(Fitting{selection,actor,idle,idle_window,loop_idle,attack,fit,intro,trial})')
preview_source=replace(preview_source,'weapon_flex:crate::flex::ShopWeaponFlex,intro_elapsed:', 'trial_cursor:Option<usize>,weapon_flex:crate::flex::ShopWeaponFlex,intro_elapsed:')
preview_source=replace(preview_source,'weapon_flex:Default::default(),intro_elapsed:None,', 'trial_cursor:None,weapon_flex:Default::default(),intro_elapsed:None,')
preview_source=replace(preview_source,'preview.intro_elapsed=None;preview.transition=None;preview.elapsed=0.;preview.try_attack=true;', 'preview.trial_cursor=None;preview.intro_elapsed=None;preview.transition=None;preview.elapsed=0.;preview.try_attack=true;')
preview_source=replace(preview_source,'mut meshes:ResMut<Assets<Mesh>>){\n let active=', 'mut meshes:ResMut<Assets<Mesh>>,mut commands:Commands){\n let active=')
preview_source=replace(preview_source,'let duration=fit.attack.and_then(|name|lib.db.clips.get(name)).map(|clip|FrameWindow::full(clip).duration(clip)).unwrap_or(0.);', 'let duration=fit.attack.and_then(|name|lib.db.clips.get(name)).map(|clip|shop_trial_window(fit,clip).duration(clip)).unwrap_or(0.);')
# Keep the downstream Home-clock boundary intact.
preview_source=replace(preview_source,' if preview.try_attack{if advance_trial(&mut preview.elapsed,delta,trial_duration){',r'''
 if preview.try_attack{if is_shop{
  if let Some(spec)=fit.trial{
   if let Some(clip)=lib.db.clips.get(&spec.clip){
    shop_play_cues(&mut commands,&server,&fit.actor,spec,&mut preview.trial_cursor,&mut preview.shop_audio_scope,preview.elapsed+delta,clip.fps,p.sound);
   }
  }
 }
 if advance_trial(&mut preview.elapsed,delta,trial_duration){''')
preview_source=replace(preview_source,'sample(clip,elapsed+pose_offset,false)}','sample_window(clip,elapsed+pose_offset,shop_trial_window(fit,clip),false)}')
preview_source=replace(preview_source,'(name,FrameWindow::full(clip),elapsed+pose_offset,false)', '(name,shop_trial_window(fit,clip),elapsed+pose_offset,false)')
preview_source+=r'''
#[cfg(test)]mod shop_trial_event_tests{
 use super::*;
 #[test]fn cue_dispatch_crosses_skipped_frames_without_duplicates(){
  let sounds=[(0,"start"),(1,"ready"),(3,"swing"),(3,"voice"),(5,"muted"),(8,"hit"),(10,"end")]
   .into_iter().map(|(frame,name)|ShopCue{frame,name:name.into(),voice:String::new(),volume:1.}).collect();
  let spec=ShopEntrySpec{clip:String::new(),first_frame:1,end_frame:11,try_on_end:true,sounds,effects:vec![],named_effect_stops:vec![],children:vec![],shakes:vec![]};
  let mut cursor=None;
  let mut played=Vec::new();
  for (frame,enabled) in [(0,true),(0,true),(3,true),(1,true),(3,true),(5,false),(4,true),(8,true),(8,true),(30,true)]{
   played.extend(shop_due_cues(&spec,&mut cursor,frame as f32/30.,30.,enabled).map(|cue|cue.name.as_str()));
  }
  assert_eq!(played,vec!["start","ready","swing","voice","hit","end"]);
  // A new selection or TryOn uses a fresh cursor and plays frame zero again.
  cursor=None;
  assert_eq!(shop_due_cues(&spec,&mut cursor,0.,30.,true).map(|cue|cue.name.as_str()).collect::<Vec<_>>(),vec!["start"]);
 }
 #[test]fn original_weapon_trial_aliases_are_finite(){
  let mut db:crate::assets::ClipDb=serde_json::from_str(include_str!("../assets/fight/clips.json")).unwrap();
  equipment::add_clips(&mut db);
  for (key,spec) in shop_entry_specs().iter().filter(|(k,_)|k.starts_with("trial:")){
   assert!(spec.try_on_end);
   let clip=&db.clips[&spec.clip];assert_eq!(spec.first_frame,1);assert_eq!(spec.end_frame,clip.frames.len(),"{key}");
   assert!(spec.sounds.iter().all(|s|s.frame<clip.frames.len()&&s.volume.is_finite()));
  }
 }
}
'''
# Source-driven, preview-only effect sampling. Atlas rendering is shared with
# the existing game VFX path; no synthetic gameplay actor or hit is spawned.
vfx_path="src/vfx.rs"
vfx_source=source(vfx_path)
vfx_source+=r'''
pub(crate) fn shop_effect_seconds(sequence:&str,rate:f32)->f32{
 if rate.is_finite()&&rate>0.{length(sequence) as f32/(120.*rate)}else{0.}
}
pub(crate) fn shop_effect_draw(server:&AssetServer,sequence:&str,elapsed:f32,at:Vec2,fit:&Transform,scale:[f32;2],rate:f32,looped:bool,background:bool,rotation:f32)->Vec<(Sprite,Transform)>{
 if !elapsed.is_finite()||elapsed<0.||!rate.is_finite()||rate<=0.{return Vec::new();}
 if !looped&&elapsed>=shop_effect_seconds(sequence,rate){return Vec::new();}
 // Original CocosAnimation 0x34b28e8/0x34b293c advances an integer
 // frame and carries the sub-frame remainder. 0x34b26f0 assigns a
 // single sprite; it does not cross-fade consecutive atlas frames.
 // The existing authored-frame cadence stays unchanged until the
 // caller's frame-interval initialization is independently resolved.
 let frame_ticks=crate::vfx_clock::SOURCE_FRAME_TICKS as f32;
 let ticks=((elapsed*120.*rate)/frame_ticks).floor()*frame_ticks;
 let profile=MagicVisualProfile{sequence:sequence.into(),scale,clock_rate:1.,looped};
 let mut draws=Vec::new();
 add_profiled(&mut draws,server,sequence,ticks,ticks,looped,at,150.,1.,if background{0.8}else{4.},1.,Some(&profile));
 // Keep only the selected source frame for this preview path.
 for draw in &mut draws{draw.blend=None;}
 finish_draws(&mut draws,server);
 let size=fit.scale.x;let origin=fit.translation.truncate();
 draws.into_iter().map(|d|{
  let mut sp=d.sprite;let mut t=d.transform;
  let p=Vec2::new(t.translation.x,t.translation.y+174.);
  let local=p-at;
  let rotated=Vec2::new(local.x*rotation.cos()-local.y*rotation.sin(),local.x*rotation.sin()+local.y*rotation.cos());
  let pos=(at+rotated)*size+origin;t.translation.x=pos.x;t.translation.y=pos.y;
  t.rotation=Quat::from_rotation_z(rotation);
  if let Some(wh)=sp.custom_size.as_mut(){*wh*=size;}
  (sp,t)
 }).collect()
}
'''
write(vfx_path,vfx_source)
preview_source=replace(preview_source,'try_on_end:bool,sounds:Vec<ShopCue>}', 'try_on_end:bool,sounds:Vec<ShopCue>,effects:Vec<ShopEffect>,#[serde(default)]named_effect_stops:Vec<ShopEffectStop>}')
preview_source=replace(preview_source,'fn shop_trial(lib:&Library,selection:&Selection,actor:&Actor)->Option<&\'static ShopEntrySpec>{',r'''
#[derive(Deserialize)]struct ShopEffectStop{name:String,frame:i32,#[serde(default)]detach:bool}
#[derive(Deserialize)]struct ShopEffect{
 name:String,sequence:String,birth:i32,stop:Option<i32>,root:usize,tip:Option<usize>,follow:bool,
 shift:[f32;2],angle:f32,scale:[f32;2],rate:f32,looped:bool,background:bool,
 #[serde(default)]is_mirrored:bool,#[serde(default)]mirror_nodes:Option<[usize;2]>,
}
fn shop_effect_nodes(e:&ShopEffect,mirrored:bool)->(usize,Option<usize>){
 // 0x3566090: restore the original named nodes when mirror state clears.
 // A sprite flip is not a substitute for remapping the attachment nodes.
 if e.is_mirrored&&mirrored{
  if let Some([a,b])=e.mirror_nodes{return (a,Some(b));}
 }
 (e.root,e.tip)
}
fn shop_effect_interval(e:&ShopEffect,fps:f32)->(f32,f32){
 let begin=e.birth as f32/fps;
 let natural=if e.looped{f32::INFINITY}else{begin+crate::vfx::shop_effect_seconds(&e.sequence,e.rate)};
 let stop=e.stop.map(|f|f as f32/fps).unwrap_or(f32::INFINITY);
 (begin,natural.min(stop))
}
fn shop_effect_intervals(spec:&ShopEntrySpec,fps:f32)->Vec<(f32,f32,Option<i32>)>{
 let mut intervals:Vec<_>=spec.effects.iter().map(|effect|{
  let (begin,end)=shop_effect_interval(effect,fps);(begin,end,None)
 }).collect();
 // 0x3533ae0: StopFollowEffect marks the first matching entry +0x30.
 // It neither removes the entry nor stops its atlas clock.
 // 0x3533e14: StopEffect uses the first running name match.
 for stop in &spec.named_effect_stops{
  let time=stop.frame as f32/fps;
  let first=spec.effects.iter().zip(&intervals).enumerate()
   .filter(|(_, (effect,(begin,end,_)))|*begin<=time&&time<*end&&
    (effect.name==stop.name||(!stop.detach&&stop.name.is_empty())))
   .min_by_key(|(index,(effect,_))|(effect.birth,*index));
  if let Some((index,_))=first{
   if stop.detach{
    if intervals[index].2.is_none(){intervals[index].2=Some(stop.frame);}
   }else{intervals[index].1=time;}
  }
 }
 intervals
}
fn shop_effect_end(spec:&ShopEntrySpec,clip:&Clip,duration:f32,fit:Option<&Transform>)->f32{
 // An unbounded loop is not a finite completion dependency. The
 // preview session owns its final teardown, not the atlas clock.
 let effect_end=shop_effect_intervals(spec,clip.fps).into_iter().map(|(_,end,_)|end).filter(|end|end.is_finite()).fold(duration,f32::max);
 // Keep the visual tail, geometry lifetime and shake duration in one
 // completion calculation. Detached finite sprites can outlive the child.
 let child_end=spec.children.iter().map(|c|{
  let visible=fit.map(|f|shop_child_visible_frames(c,f)).unwrap_or(c.points.len());
  let child_fps=shop_child_fps(c,clip.fps);
  let end=c.birth as f32/clip.fps+visible as f32/child_fps;
  c.visuals.iter().filter_map(|v|shop_child_visual_interval(v,visible,child_fps))
   .map(|(_,stop)|c.birth as f32/clip.fps+stop)
   .filter(|t|t.is_finite()).fold(end,f32::max)
 }).fold(effect_end,f32::max);
 spec.shakes.iter().map(|s|s.birth as f32/clip.fps+s.duration as f32/60.).fold(child_end,f32::max)
}
fn shop_effect_anchor(clip:&Clip,window:FrameWindow,birth:i32)->Frame{
 if birth<0{
  // Entry clip is not trimmed: sample the original pre-window anchor.
  let index=(window.first as i64+birth as i64).max(0) as usize;
  return clip.frames[index.min(clip.frames.len()-1)].clone();
 }
 sample_window(clip,birth as f32/clip.fps,window,false)
}
// Original 0x3565e1c uses the planar difference of the two source
// node positions, a static basis scaled by its length, and the local
// XML offset (Y multiplied by the facing direction). The shop uses
// the authored, unflipped pose (+1), not the live combat mirror state.
fn shop_attachment_pose(root:Vec2,tip:Vec2,shift:Vec2,angle:f32,facing:f32)->(Vec2,f32){
 static BASIS:OnceLock<Option<[f32;3]>>=OnceLock::new();
 let d=tip-root;
 let theta=d.y.atan2(d.x);
 let Some([bx,by,factor])=*BASIS.get_or_init(||serde_json::from_str(include_str!("../assets/data/shop_attachment_basis.json")).expect("original attachment basis"))else{
  return (root,theta+angle.to_radians());
 };
 let length=(d.x*d.x+d.y*d.y).sqrt();
 let x=shift.x+length*bx;
 let y=shift.y*facing+length*by;
 let (sin,cos)=theta.sin_cos();
 let position=root+Vec2::new(x*cos-y*sin,x*sin+y*cos);
 (position,(theta*factor+angle).to_radians())
}
fn shop_effect_draws(server:&AssetServer,spec:&ShopEntrySpec,clip:&Clip,window:FrameWindow,elapsed:f32,frame:&Frame,fit:&Transform)->Vec<(Sprite,Transform)>{
 let mut out=Vec::new();
 for (e,(birth,end,detach)) in spec.effects.iter().zip(shop_effect_intervals(spec,clip.fps)){
  if elapsed<birth||elapsed>=end{continue;}
  let detached=detach.filter(|frame|elapsed>=*frame as f32/clip.fps);
  let sampled=if !e.follow{Some(shop_effect_anchor(clip,window,e.birth))}
   else if let Some(frame)=detached{Some(shop_effect_anchor(clip,window,frame))}
   else{None};
  let f=sampled.as_ref().unwrap_or(frame);
  // Shop clips currently sample the original unreflected pose directly.
  // Keep the native mirror-state parameter distinct from direction.
  let (root_index,tip_index)=shop_effect_nodes(e,false);
  let Some(root)=f.points.get(root_index).copied().map(Vec2::from_array)else{continue;};
  // Original 0x3565e4c..0x3565e58 returns without updating
  // an attachment if either node is absent. Never substitute a
  // zero-angle one-node attachment for an unresolved two-node one.
  let (at,rotation)=if let Some(i)=tip_index{
   let Some(p)=f.points.get(i)else{continue;};
   shop_attachment_pose(root,Vec2::from_array(*p),Vec2::from_array(e.shift),e.angle,1.)
  }else{(root+Vec2::from_array(e.shift),e.angle.to_radians())};
  out.extend(crate::vfx::shop_effect_draw(server,&e.sequence,elapsed-birth,at,fit,e.scale,e.rate,e.looped,e.background,rotation));
 }
 out
}
fn shop_trial(lib:&Library,selection:&Selection,actor:&Actor)->Option<&'static ShopEntrySpec>{''')
preview_source=replace(preview_source,'let trial_duration=shop_sub.and_then(crate::magic_vfx_controller::shop_duration).map(|t|t.max(duration)).unwrap_or(duration);let pose_offset=',r'''
 let trial_duration=shop_sub.and_then(crate::magic_vfx_controller::shop_duration).map(|t|t.max(duration)).unwrap_or(duration);
 let trial_duration=fit.trial.and_then(|spec|lib.db.clips.get(&spec.clip).map(|clip|shop_effect_end(spec,clip,trial_duration,Some(&fit.fit)))).unwrap_or(trial_duration);
 let pose_offset=''')
preview_source=replace(preview_source,'let draws=match fit.selection.action{','let mut draws=match fit.selection.action{')
preview_source=replace(preview_source,' for (i,mut sprite,mut t,mut visible) in &mut fx{if let Some((sp,tr))=draws.get(i.0){',r'''
 if let Some(spec)=fit.trial{
  draws.extend(shop_effect_draws(&server,spec,clip,shop_trial_window(fit,clip),elapsed,&frame,&display_fit));
 }
 for (i,mut sprite,mut t,mut visible) in &mut fx{if let Some((sp,tr))=draws.get(i.0){''')
preview_source+=r'''
#[cfg(test)]mod shop_vfx_tests{
 use super::*;
 #[test]fn authored_effects_are_bounded_and_have_source_atlas(){
  let mut total=0;
  let mut db:crate::assets::ClipDb=serde_json::from_str(include_str!("../assets/fight/clips.json")).unwrap();
  equipment::add_clips(&mut db);
  for spec in shop_entry_specs().values(){
   let clip=&db.clips[&spec.clip];
   for e in &spec.effects{
    total+=1;assert!(!e.name.is_empty());assert!(e.root<67&&e.tip.is_none_or(|i|i<67));
    assert!(crate::vfx::shop_effect_seconds(&e.sequence,e.rate)>0.);
    let (a,b)=shop_effect_interval(e,clip.fps);
    assert!(a.is_finite()&&b>=a&&(b.is_finite()||e.looped));
   }
  }
  eprintln!("RF_SHOP_VFX_COUNT {total}");
 }
}
'''
# Child-model playback in the same preview mesh, with no Fight actors.
preview_source=replace(preview_source,'sounds:Vec<ShopCue>,effects:Vec<ShopEffect>,#[serde(default)]named_effect_stops:Vec<ShopEffectStop>}', 'sounds:Vec<ShopCue>,effects:Vec<ShopEffect>,#[serde(default)]named_effect_stops:Vec<ShopEffectStop>,children:Vec<ShopChild>,shakes:Vec<ShopShake>}')
preview_source=replace(preview_source,'fn shop_effect_interval(e:&ShopEffect,fps:f32)->(f32,f32){',r'''
#[derive(Deserialize)]struct ShopChild{model:String,birth:usize,points:Vec<Vec<[f32;2]>>,flight_start:Option<usize>,visuals:Vec<ShopChildVisual>,#[serde(default)]collision_only:bool,#[serde(default)]sample_mid_frames:Option<u32>,#[serde(default)]wind_flight:Option<ShopWindFlight>}
// Source XYZ samples for the experimental preview. Native field seeding
// and the six ambiguous channel names are not established by this route.
#[derive(Deserialize)]struct ShopWindFlight{
 anchor:usize,origin:[f32;3],velocity:[f32;3],mid_frames:usize,
 rows:Vec<Vec<[f32;3]>>,previous:Vec<[f32;3]>,
}
#[derive(Deserialize)]struct ShopChildVisual{sequence:String,birth:usize,#[serde(default)]stop:Option<usize>,root:usize,shift:[f32;2],scale:[f32;2],rate:f32,looped:bool,follow:bool,background:bool}
#[derive(Deserialize)]struct ShopShake{birth:usize,duration:u32,amplitude:[f32;2],frequency:[f32;2]}
fn shop_child_models()->&'static BTreeMap<String,equipment::Geometry>{
 static DB:OnceLock<BTreeMap<String,equipment::Geometry>>=OnceLock::new();
 DB.get_or_init(||serde_json::from_str(include_str!("../assets/data/shop_child_geometry.json")).expect("original child geometry"))
}
// Birth is on the parent's authored clock; poses and child VFX use
// their own source MidFrames at the fixed 60 Hz simulation rate.
// Source flight stage; the caller must provide a resolved native anchor.
#[derive(Deserialize)]struct ShopRangedFlight{
 previous:String,clip:String,first:usize,end:usize,mid_frames:u32,anchor:usize,
 velocity:[f32;3],angle:f32,shift_y:f32,shift_model_node:Option<String>,points:Vec<[[f32;3];4]>,sha256:String,
}
fn shop_ranged_flights()->&'static BTreeMap<String,ShopRangedFlight>{
 static DB:OnceLock<BTreeMap<String,ShopRangedFlight>>=OnceLock::new();
 DB.get_or_init(||serde_json::from_str(include_str!("../assets/data/shop_ranged_flights.json")).expect("original ranged flight stages"))
}
// Sample the authored loop clock separately from 60 Hz translational velocity.
// The input anchor is the final resolved start-stage node in native space.
// Return None for unresolved model-node shifts or rotations; those must be
// applied by the native alignment/rotation evaluator before activation.
fn shop_straight_flight_pose(f:&ShopRangedFlight,tick:u32,origin:[f32;3])->Option<[[f32;3];4]>{
 if f.shift_model_node.is_some()||f.angle!=0.||f.mid_frames==0||f.anchor>=4||f.points.is_empty(){return None;}
 let cycle=(f.points.len() as u64)*(f.mid_frames as u64);
 let local=(tick as u64%cycle) as f32/f.mid_frames as f32;
 let i=local.floor() as usize;let j=(i+1).min(f.points.len()-1);
 let a=f.points[0][f.anchor];
 let last=f.points.last()?[f.anchor];let repeats=(tick as u64/cycle) as f32;
 let pose=std::array::from_fn(|n|std::array::from_fn(|k|{
  let p=f.points[i][n][k]+(f.points[j][n][k]-f.points[i][n][k])*local.fract();
  origin[k]+p-a[k]+(last[k]-a[k])*repeats+f.velocity[k]*0.5*tick as f32+if k==1{f.shift_y}else{0.}
 }));
 pose.iter().flatten().all(|v|v.is_finite()).then_some(pose)
}
fn shop_child_fps(child:&ShopChild,parent_fps:f32)->f32{
 child.sample_mid_frames.filter(|n|*n>0).map(|n|60./n as f32).unwrap_or(parent_fps)
}
fn shop_child_time(child:&ShopChild,seconds:f32,parent_fps:f32)->f32{
 (seconds*parent_fps-child.birth as f32)*(shop_child_fps(child,parent_fps)/parent_fps)
}
// Reconstruct both coordinate fields on the preview's fixed tick clock.
// The prior world pose seeds field40 through the recovered reset helper;
// field38 is then overwritten independently with the next authored sample.
// This is the preview lifecycle, not verified native combat field seeding.
fn shop_wind_flight_state(f:&ShopWindFlight,tick:usize)->Option<Vec<([f32;3],[f32;3])>>{
 let first=f.rows.first()?;let last=f.rows.last()?;
 if first.len()!=69||f.anchor>=4||f.mid_frames==0||f.previous.len()!=69||
    f.rows.iter().any(|r|r.len()!=69){return None;}
 let period=f.rows.len().checked_mul(f.mid_frames)?;
 let raw=|t:usize|->Vec<[f32;3]>{
  let local=t%period;let i=local/f.mid_frames;let j=(i+1).min(f.rows.len()-1);
  let alpha=(local%f.mid_frames) as f32/f.mid_frames as f32;
  f.rows[i].iter().zip(&f.rows[j]).map(|(a,b)|std::array::from_fn(|k|a[k]+(b[k]-a[k])*alpha)).collect()
 };
 let target_at=|t:usize,pose:&[[f32;3]]|-> [f32;3]{
  std::array::from_fn(|k|f.origin[k]+pose[f.anchor][k]-first[f.anchor][k]
    +(last[f.anchor][k]-first[f.anchor][k])*(t/period) as f32+f.velocity[k]*0.5*t as f32)
 };
 // Seed once from the terminal start-stage pose, then carry both
 // fields through every fixed tick. Seek/re-render replays this finite
 // preview state rather than mutating it on the render clock.
 let prev_anchor=f.previous[f.anchor];
 let mut nodes:Vec<_>=f.previous.iter().map(|old|{
  let world=std::array::from_fn(|k|old[k]+(f.origin[k]-prev_anchor[k]));
  (world,world)
 }).collect();
 for t in 0..=tick{
  let pose=raw(t);
  let target=target_at(t,&pose);
  shop_wind_advance_preview_tick(&mut nodes,&pose,f.anchor,target)?;
 }
 Some(nodes)
}
fn shop_wind_advance_preview_tick(nodes:&mut [([f32;3],[f32;3])],pose:&[[f32;3]],anchor:usize,target:[f32;3])->Option<()>{
 if nodes.len()!=pose.len()||anchor>=nodes.len()||!target.iter().all(|v|v.is_finite())||
    !pose.iter().flatten().all(|v|v.is_finite())||!nodes.iter().all(|(a,b)|a.iter().chain(b).all(|v|v.is_finite())){return None;}
 for (node,sample) in nodes.iter_mut().zip(pose){
  shop_wind_reset_position(node);
  shop_wind_set_absolute_pose(node,*sample);
 }
 shop_wind_shift_model_node(nodes,anchor,target)?;
 nodes.iter().all(|(a,b)|a.iter().chain(b).all(|v|v.is_finite())).then_some(())
}
fn shop_child_frame(child:&ShopChild,seconds:f32,fps:f32)->Option<Frame>{
 let t=shop_child_time(child,seconds,fps);
 if !t.is_finite()||t<0.||t>=child.points.len() as f32{return None;}
 if child.model=="ShopRangedBeastAxesDeformable"{
  let points=crate::special::shop_beast_axes_preview_points(t,child.flight_start.is_some())?;
  return Some(Frame{page:0,rect:[0.;4],offset:[0.;2],size:[0.;2],points});
 }
 let i=t.floor() as usize;let j=(i+1).min(child.points.len()-1);
 let a=&child.points[i];let b=&child.points[j];
 // Preserve every source channel, including model-specific macro nodes.
 // Reject inconsistent or non-finite frames instead of truncating the rig.
 if a.is_empty()||a.len()>256||a.len()!=b.len()||a.len()!=child.points[0].len(){return None;}
 let points:Vec<[f32;2]>=if let Some((flight,start))=child.wind_flight.as_ref().zip(child.flight_start).filter(|(_,start)|i>=*start){
  let current=shop_wind_flight_state(flight,i-start)?;
  let next=shop_wind_flight_state(flight,j-start)?;
  // Only the rendering projection drops Z; both XYZ fields remain
  // available in the tick state and are validated before projection.
  current.iter().zip(&next).map(|(p,q)|std::array::from_fn(|k|p.0[k]+(q.0[k]-p.0[k])*t.fract())).collect()
 }else{a.iter().zip(b).map(|(p,q)|Vec2::from_array(*p).lerp(Vec2::from_array(*q),t.fract()).to_array()).collect()};
 if !points.iter().flatten().all(|v|v.is_finite()){return None;}
 Some(Frame{page:0,rect:[0.;4],offset:[0.;2],size:[0.;2],points})
}
fn shop_child_visible_frames(child:&ShopChild,fit:&Transform)->usize{
 let Some(start)=child.flight_start else{return child.points.len();};
 // Preview camera: 512x512, fixed vertical 512 units. No imaginary target hit.
 child.points.iter().enumerate().skip(start).find(|(_,p)|!p.is_empty()&&p.iter().all(|q|q[0]*fit.scale.x+fit.translation.x>256.))
  .map(|(i,_)|i).unwrap_or(child.points.len())
}
fn shop_child_visual_interval(v:&ShopChildVisual,visible:usize,fps:f32)->Option<(f32,f32)>{
 if !fps.is_finite()||fps<=0.||v.birth>=visible{return None;}
 let begin=v.birth as f32/fps;
 let natural=if v.looped{f32::INFINITY}else{begin+crate::vfx::shop_effect_seconds(&v.sequence,v.rate)};
 let end=if v.follow||v.looped{natural.min(visible as f32/fps)}else{natural};
 let end=end.min(v.stop.map(|frame|frame as f32/fps).unwrap_or(f32::INFINITY));
 if !end.is_finite()||end<=begin{return None;}
 Some((begin,end))
}
fn shop_child_draws(server:&AssetServer,spec:&ShopEntrySpec,elapsed:f32,fps:f32,fit:&Transform,visibility_fit:&Transform)->Vec<(Sprite,Transform)>{
 let mut out=Vec::new();
 for child in &spec.children{
  let child_fps=shop_child_fps(child,fps);
  let t=shop_child_time(child,elapsed,fps);
  if !t.is_finite()||t<0.{continue;}
  let visible_frames=shop_child_visible_frames(child,visibility_fit);
  let frame=if t<visible_frames as f32{shop_child_frame(child,elapsed,fps)}else{None};
  let seconds=t/child_fps;
  for v in &child.visuals{
   let Some((begin,end))=shop_child_visual_interval(v,visible_frames,child_fps)else{continue;};
   if seconds<begin||seconds>=end{continue;}
   let age=seconds-begin;
   let root=if v.follow{frame.as_ref().and_then(|f|f.points.get(v.root)).copied()}else{child.points.get(v.birth).and_then(|p|p.get(v.root)).copied()};
   let Some(root)=root else{continue;};
   out.extend(crate::vfx::shop_effect_draw(server,&v.sequence,age,Vec2::from_array(root)+Vec2::from_array(v.shift),fit,v.scale,v.rate,v.looped,v.background,0.));
  }
 }
 out
}
// Authored mine geometry owns its complete trial lifetime, including
// the pre-birth and post-delete frames. Do not draw the old held sprite
// in addition to it. Other ranged items retain their existing path.
fn shop_has_authored_mine(spec:Option<&ShopEntrySpec>)->bool{
 spec.is_some_and(|s|s.children.iter().any(|c|c.model=="ShopRangedMineWeapon"&&!c.points.is_empty()&&shop_child_models().contains_key(&c.model)))
}
// Renderer adapter for the complete original Beast Axes geometry. Inputs
// must be in the same world coordinate convention; a missing physical
// field never becomes a rigid fallback or an invented cloth position.
// Install only caller-resolved world offsets. Both fields receive the
// native dual-delta operation; constructor coordinates never masquerade
// as post-spawn coordinates. The actual birth transform is still required.
fn shop_beast_axes_world_seeds(local:&[([f32;3],[f32;3])],delta38:[f32;3],delta40:[f32;3])->Option<Vec<([f32;3],[f32;3])>>{
 if local.len()!=8||!delta38.iter().chain(&delta40).all(|v|v.is_finite())||
  !local.iter().all(|(a,b)|a.iter().chain(b).all(|v|v.is_finite())){return None;}
 let mut world=local.to_vec();
 shop_wind_apply_dual_delta(&mut world,delta38,delta40);
 world.iter().all(|(a,b)|a.iter().chain(b).all(|v|v.is_finite())).then_some(world)
}
// Audit 24: 0x33a0088 -> 0x32b84a8 resolves the default pivot.
// 0x2fa5f90 subtracts each pivot field from the same target;
// 0x2fa6c98 then adds the independent deltas to each node.
// This is the pre-solver step only; target and pivot must be supplied
// by the caller from the actual model, not an animation alignment.
#[allow(dead_code)]
pub(crate) fn shop_beast_axes_recenter_fields(nodes:&[([f32;3],[f32;3])],pivot:([f32;3],[f32;3]),target:[f32;3])->Option<Vec<([f32;3],[f32;3])>>{
 if !pivot.0.iter().chain(&pivot.1).chain(&target).all(|v|v.is_finite()){return None;}
 let d38=std::array::from_fn(|i|target[i]-pivot.0[i]);
 let d40=std::array::from_fn(|i|target[i]-pivot.1[i]);
 shop_beast_axes_world_seeds(nodes,d38,d40)
}
// The native recenter pass iterates the general node list, not only
// the eight deformable nodes. Keep the four rigid channels and eight
// physical channels in the same world convention. Macro nodes are
// evaluated separately; the caller must supply the actual pivot fields.
#[allow(dead_code)]
pub(crate) fn beast_axes_recenter_complete_model(nodes:&BTreeMap<String,([f32;3],[f32;3])>,pivot:([f32;3],[f32;3]),target:[f32;3])->Option<BTreeMap<String,([f32;3],[f32;3])>>{
 let src:serde_json::Value=serde_json::from_str(include_str!("../assets/data/shop_beast_axes_preview_input.json")).ok()?;
 let rigid=src["rig_order"].as_array()?;
 let physical=src["constructor_local_seeds"].as_object()?;
 if rigid.len()!=4||physical.len()!=8||nodes.len()!=12{return None;}
 let names:Vec<&str>=rigid.iter().map(|n|n.as_str()).collect::<Option<Vec<_>>>()?;
 if !names.iter().all(|n|nodes.contains_key(*n))||!physical.keys().all(|n|nodes.contains_key(n)){return None;}
 if !pivot.0.iter().chain(&pivot.1).chain(&target).all(|v|v.is_finite()){return None;}
 let d38:[f32;3]=std::array::from_fn(|i|target[i]-pivot.0[i]);
 let d40:[f32;3]=std::array::from_fn(|i|target[i]-pivot.1[i]);
 let mut values:Vec<_>=nodes.values().copied().collect();
 shop_wind_apply_dual_delta(&mut values,d38,d40);
 if !values.iter().all(|(a,b)|a.iter().chain(b).all(|v|v.is_finite())){return None;}
 Some(nodes.keys().cloned().zip(values).collect())
}
// 0x32b8540: if default pivot lookup returns null, native exits
// without shifting. A missing named pivot is not a zero vector.
// Keep this separate from constructor target resolution.
#[allow(dead_code)]
pub(crate) fn beast_axes_recenter_by_pivot_lookup(
 nodes:&BTreeMap<String,([f32;3],[f32;3])>,pivot:Option<([f32;3],[f32;3])>,target:[f32;3]
)->Option<BTreeMap<String,([f32;3],[f32;3])>>{
 if let Some(pivot)=pivot{return beast_axes_recenter_complete_model(nodes,pivot,target);}
 let src:serde_json::Value=serde_json::from_str(include_str!("../assets/data/shop_beast_axes_preview_input.json")).ok()?;
 let rigid=src["rig_order"].as_array()?;
 let physical=src["constructor_local_seeds"].as_object()?;
 if rigid.len()!=4||physical.len()!=8||nodes.len()!=12||
  !rigid.iter().all(|n|n.as_str().is_some_and(|n|nodes.contains_key(n)))||
  !physical.keys().all(|n|nodes.contains_key(n))||
  !nodes.values().all(|(a,b)|a.iter().chain(b).all(|v|v.is_finite())){return None;}
 Some(nodes.clone())
}
// 0x32b8718 initializes the cached pivot: resolve the configured
// name (including the existing special pointer), otherwise preserve
// the cached pointer, otherwise take general node list index zero.
// Require caller-supplied native order: BTreeMap order is not native order.
#[allow(dead_code)]
pub(crate) fn beast_axes_select_native_pivot<'a>(
 nodes:&BTreeMap<String,([f32;3],[f32;3])>,native_order:&'a [String],
 configured_name:&'a str,cached:Option<&'a str>
)->Option<Option<&'a str>>{
 if nodes.len()!=native_order.len()||
  native_order.iter().collect::<std::collections::BTreeSet<_>>().len()!=native_order.len()||
  !native_order.iter().all(|n|nodes.contains_key(n)){return None;}
 // The initializer queries model+0x48 itself. The native lookup
 // first returns the cached special pointer when the requested name
 // equals this alias; with no cache it searches the ordinary name map.
 if let Some(name)=cached{
  if !nodes.contains_key(name){return None;}
  return Some(Some(name));
 }
 if nodes.contains_key(configured_name){return Some(Some(configured_name));}
 Some(native_order.first().map(String::as_str))
}
// Compose the native pivot lookup and dual-field model translation.
// This accepts explicit live inputs; never substitute XML list order or
// the constructor default target for a missing runtime snapshot.
#[allow(dead_code)]
pub(crate) fn beast_axes_recenter_from_native_inputs(
 nodes:&BTreeMap<String,([f32;3],[f32;3])>,native_order:&[String],
 configured_name:&str,cached:Option<&str>,target:[f32;3]
)->Option<BTreeMap<String,([f32;3],[f32;3])>>{
 if !target.iter().all(|v|v.is_finite()){return None;}
 let pivot=beast_axes_select_native_pivot(nodes,native_order,configured_name,cached)?;
 beast_axes_recenter_by_pivot_lookup(nodes,pivot.and_then(|n|nodes.get(n).copied()),target)
}
// Audit 21: 0x347fe1c copies the movement vector, scales it by
// +0x110 (unless exactly 1), then adds to the +0xf8 accumulator.
// This is separate from the entry alignment (+0xf0).
#[allow(dead_code)]
fn beast_axes_frame_offset_tick(offset:[f32;3],movement:[f32;3],factor:f32)->Option<[f32;3]>{
 if !factor.is_finite()||!offset.iter().chain(&movement).all(|v|v.is_finite()){return None;}
 let delta=if factor==1.{movement}else{movement.map(|v|v*factor)};
 let next=std::array::from_fn(|i|offset[i]+delta[i]);
 next.iter().all(|v|v.is_finite()).then_some(next)
}
// 0x34806ec: skip when both model+0x3c and node+0xa9 are set;
// otherwise reset field40 from field38, then write sample+offset to
// field38. The caller must supply the actual per-node frame sample and
// native flags. This does not resolve birth pose or the flag producer.
#[allow(dead_code)]
fn beast_axes_native_frame_write(fields:([f32;3],[f32;3]),sample:[f32;3],offset:[f32;3],model_3c:bool,node_a9:bool)->Option<(([f32;3],[f32;3]),bool)>{
 if !fields.0.iter().chain(&fields.1).all(|v|v.is_finite()){return None;}
 if model_3c&&node_a9{return Some((fields,false));}
 if !sample.iter().chain(&offset).all(|v|v.is_finite()){return None;}
 let current=std::array::from_fn(|i|sample[i]+offset[i]);
 if !current.iter().all(|v|v.is_finite()){return None;}
 // true denotes the native 0x332143c call, not the physical A9 flag.
 Some(((current,fields.0),true))
}
// 0x33a2f08 copies the move's 0x33ee1cc vector, tests its L1
// distance from zero at 0x2fa71b8, and scales X by the signed argument
// only after the comparison. 0x347cda0 resets field40 before adding
// that vector to field38 for every general node. APK audit #4 read
// literal at VA 0xc66e30: little-endian ff e6 db 2e. The effective
// move vector is now resolved from original XML (audit 11).
// Runtime birth transform is a separate unresolved input.
#[allow(dead_code)]
const SHOP_BEAST_AXES_ENQUEUE_EPSILON:f32=f32::from_bits(0x2edbe6ff);
#[allow(dead_code)]
fn shop_beast_axes_enqueue_shift(local:&[([f32;3],[f32;3])],move_vector:[f32;3],direction:i32)->Option<Vec<([f32;3],[f32;3])>>{
 if local.len()!=8||
    !move_vector.iter().all(|v|v.is_finite())||
    !local.iter().all(|(a,b)|a.iter().chain(b).all(|v|v.is_finite())){return None;}
 let magnitude=(move_vector[0].abs()+move_vector[1].abs())+move_vector[2].abs();
 if !magnitude.is_finite(){return None;}
 let mut result=local.to_vec();
 if magnitude<=SHOP_BEAST_AXES_ENQUEUE_EPSILON{return Some(result);}
 let shift=[move_vector[0]*direction as f32,move_vector[1],move_vector[2]];
 if !shift.iter().all(|v|v.is_finite()){return None;}
 for node in &mut result{
  shop_wind_reset_position(node);
  for k in 0..3{node.0[k]+=shift[k];}
 }
 result.iter().all(|(a,b)|a.iter().chain(b).all(|v|v.is_finite())).then_some(result)
}
// Shop XML: Pivot Animation => zero; Position Parent/Animation => parent's
// +0xf0. X and Z only. Reuse the hash-locked common alignment primitive
// rather than the named-node shift used by battle throws.
#[allow(dead_code)]
fn shop_beast_axes_animation_alignment(frames:&mut [Vec<Vec3>],parent_offset:Vec3,flag18:bool)->Option<Vec3>{
 if !parent_offset.is_finite()||frames.iter().any(|f|f.len()!=4||f.iter().any(|p|!p.is_finite())){return None;}
 let a=crate::original_entry_alignment::alignment(Vec3::ZERO,parent_offset,1,None,None,[true,false,true]);
 let mut next=frames.to_vec();
 crate::original_entry_alignment::translate_frames(&mut next,flag18,a.translation);
 if next.iter().flatten().any(|p|!p.is_finite()){return None;}
 frames.clone_from_slice(&next);
 Some(a.difference)
}
// Reuse the verified 0x347eb98 kernel for arbitrary named model
// channels. The two transition frames are not solver field38/field40.
#[allow(dead_code)]
pub(crate) fn shop_beast_axes_transition_seeds(fields:&[([f32;3],[f32;3])],mid:u32)->Option<(Vec<[f32;3]>,Vec<[f32;3]>)>{
 if fields.len()!=14||!fields.iter().all(|(a,b)|a.iter().chain(b).all(|v|v.is_finite())){return None;}
 let current:[Vec3;14]=std::array::from_fn(|i|Vec3::from_array(fields[i].0));
 let previous:[Vec3;14]=std::array::from_fn(|i|Vec3::from_array(fields[i].1));
 let (a,b)=crate::original_regular_transition::entry_seeds(&current,&previous,mid)?;
 if !a.iter().chain(&b).all(|v|v.is_finite()){return None;}
 Some((a.into_iter().map(|v|v.to_array()).collect(),b.into_iter().map(|v|v.to_array()).collect()))
}
// Compose the verified source-local constructor, explicit birth transform
// and verified enqueue operation. The caller must supply the actual world
// deltas; no implicit zero or rest-pose world fallback.
#[allow(dead_code)]
pub(crate) fn shop_beast_axes_physical_fields(delta38:[f32;3],delta40:[f32;3],direction:i32)->Option<BTreeMap<String,([f32;3],[f32;3])>>{
 if direction!=1&&direction != -1{return None;}
 let src:serde_json::Value=serde_json::from_str(include_str!("../assets/data/shop_beast_axes_preview_input.json")).ok()?;
 if src["enqueue_shift_verified"].as_bool()!=Some(true){return None;}
 let velocity:[f32;3]=serde_json::from_value(src["velocity_source"]["effective"]["velocity"].clone()).ok()?;
 let seeds=src["constructor_local_seeds"].as_object()?;
 if seeds.len()!=8{return None;}
 let mut names=Vec::new();let mut local=Vec::new();
 for name in src["local_order"].as_array()?{
  let name=name.as_str()?;
  if let Some(seed)=seeds.get(name){
   if names.iter().any(|n|n==name){return None;}
   names.push(name.to_owned());
   local.push((serde_json::from_value(seed["field38"].clone()).ok()?,serde_json::from_value(seed["field40"].clone()).ok()?));
  }
 }
 let world=shop_beast_axes_world_seeds(&local,delta38,delta40)?;
 let fields=shop_beast_axes_enqueue_shift(&world,velocity,direction)?;
 Some(names.into_iter().zip(fields).collect())
}
fn shop_beast_axes_mesh_frame(rigid:&[[f32;3];4],local:&[[f32;3]])->Option<Frame>{
 if local.len()!=10||!rigid.iter().chain(local.iter()).flatten().all(|v|v.is_finite()){return None;}
 let points=rigid.iter().chain(local.iter()).map(|p|[p[0],p[1]]).collect();
 Some(Frame{page:0,rect:[0.;4],offset:[0.;2],size:[0.;2],points})
}
// Rendering adapter for solved native coordinates. Use the same
// parent-root projection as the original authored shop child tracks.
// The caller supplies the matching root sample, never a guessed offset.
#[allow(dead_code)]
pub(crate) fn beast_axes_render_vertices(rigid:&[[f32;3];4],local:&[[f32;3]],parent_root_x:f32)->Option<Vec<[f32;3]>>{
 if !parent_root_x.is_finite(){return None;}
 let mut frame=shop_beast_axes_mesh_frame(rigid,local)?;
 for p in &mut frame.points{p[0]-=parent_root_x;}
 if !frame.points.iter().flatten().all(|v|v.is_finite()){return None;}
 let mut verts=Vec::new();
 shop_child_models().get("ShopRangedBeastAxesDeformable")?.append(&frame,&mut verts);
 (verts.len()==214*3&&verts.iter().flatten().all(|v|v.is_finite())).then_some(verts)
}
#[cfg(test)]
pub(crate) fn beast_axes_probe_vertices(rigid:&[[f32;3];4],local:&[[f32;3]])->Option<Vec<[f32;3]>>{
 beast_axes_render_vertices(rigid,local,0.)
}
fn shop_child_geometry(spec:&ShopEntrySpec,elapsed:f32,fps:f32,fit:&Transform,verts:&mut Vec<[f32;3]>){
 for child in &spec.children{
  if shop_child_time(child,elapsed,fps)>=shop_child_visible_frames(child,fit) as f32{continue;}
  if let (Some(model),Some(frame))=(shop_child_models().get(&child.model),shop_child_frame(child,elapsed,fps)){
   model.append(&frame,verts);
  }
 }
}
// Original decay kernel in preview-local coordinates. The renderer uses
// the independent fitting transform; the native Unity display factors are
// still unverified. Never write shake offsets back into the idle pose.
fn shop_shake_source(shake:&ShopShake,elapsed_ticks:f32,amplitude_factor:f32,frequency_factor:f32,world_factor:f32)->Vec2{
 let duration=shake.duration as f32;
 if elapsed_ticks<0.||elapsed_ticks>=duration||duration<=0.{return Vec2::ZERO;}
 Vec2::from_array(std::array::from_fn(|i|{
  ((duration-elapsed_ticks)*(amplitude_factor*shake.amplitude[i])*(elapsed_ticks*frequency_factor*shake.frequency[i]).sin()/duration)*world_factor
 }))
}
fn shop_preview_shake(spec:&ShopEntrySpec,seconds:f32,fps:f32,scale:f32)->Vec2{
 if !seconds.is_finite()||!fps.is_finite()||fps<=0.||!scale.is_finite(){return Vec2::ZERO;}
 // 60 Hz port-side clock; unit native factors until original shop metrics are recovered.
 spec.shakes.iter().map(|s|shop_shake_source(s,(seconds-s.birth as f32/fps)*60.,1.,1.,scale))
  .filter(|v|v.is_finite()).fold(Vec2::ZERO,|a,b|a+b)
}
fn shop_effect_interval(e:&ShopEffect,fps:f32)->(f32,f32){''')
preview_source=replace(preview_source,' if verts.is_empty(){verts=vec![[0.,0.,0.];3];}',r'''
 if is_try{
  if let Some(spec)=fit.trial{
   if let Some(clip)=lib.db.clips.get(&spec.clip){shop_child_geometry(spec,elapsed,clip.fps,&display_fit,&mut verts);}
  }
 }
 if verts.is_empty(){verts=vec![[0.,0.,0.];3];}''')
preview_source+=r'''
#[cfg(test)]mod shop_child_tests{
 use super::*;
 #[test]fn preview_flight_exits_at_actual_viewport_edge(){
  let c=ShopChild{model:String::new(),birth:2,points:vec![vec![[0.,0.];4],vec![[200.,0.];4],vec![[300.,0.];4]],flight_start:Some(1),visuals:vec![],collision_only:false,sample_mid_frames:None,wind_flight:None};
  assert_eq!(shop_child_visible_frames(&c,&Transform::default()),2);
  assert_eq!(shop_child_visible_frames(&c,&Transform::from_scale(Vec3::splat(2.))),1);
 }
 #[test]fn four_channel_child_interpolation_and_lifetime(){
  let c=ShopChild{model:String::new(),birth:2,points:vec![vec![[0.,0.];4],vec![[4.,0.];4]],flight_start:None,visuals:vec![],collision_only:false,sample_mid_frames:None,wind_flight:None};
  assert!(shop_child_frame(&c,0.,30.).is_none());
  let p=shop_child_frame(&c,2.5/30.,30.).unwrap().points;
  assert!(p.iter().all(|v|(v[0]-2.).abs()<1e-6&&v[1].abs()<1e-6));
  assert!(shop_child_frame(&c,4.1/30.,30.).is_none());
 }
 #[test]fn extended_child_rig_keeps_all_69_channels_and_rejects_bad_frames(){
  let mut c=ShopChild{model:String::new(),birth:0,points:vec![
   (0..69).map(|i|[i as f32,-(i as f32)]).collect(),
   (0..69).map(|i|[i as f32+2.,-(i as f32)+4.]).collect()
  ],flight_start:None,visuals:vec![],collision_only:false,sample_mid_frames:Some(2),wind_flight:None};
  let p=shop_child_frame(&c,0.5/30.,30.).unwrap().points;
  assert_eq!(p.len(),69);
  for (i,v) in p.iter().enumerate(){assert_eq!(*v,[i as f32+1.,-(i as f32)+2.]);}
  c.points[1].pop();assert!(shop_child_frame(&c,0.5/30.,30.).is_none());
  c.points[1].push([f32::NAN,0.]);assert!(shop_child_frame(&c,0.5/30.,30.).is_none());
 }
 #[test]fn child_midframes_uses_independent_source_clock(){
  let c=ShopChild{model:String::new(),birth:3,points:vec![vec![[0.,0.];4],vec![[4.,0.];4]],flight_start:None,visuals:vec![],collision_only:false,sample_mid_frames:Some(3),wind_flight:None};
  assert_eq!(shop_child_fps(&c,30.),20.);
  assert!(shop_child_frame(&c,0.09,30.).is_none());
  let x=shop_child_frame(&c,0.125,30.).unwrap().points[0][0];
  assert!((x-2.).abs()<0.0001);
  assert!(shop_child_frame(&c,0.199,30.).is_some());
  assert!(shop_child_frame(&c,0.201,30.).is_none());
 }
 #[test]fn original_ranged_flight_stages_keep_mixed_clocks_and_velocity(){
  let bank=shop_ranged_flights();
  for (name,prev,mid,velocity,angle,shift) in [
   ("KunaiFly","RangedKunaiWeapon",20,[30.,0.,0.],0.,false),
   ("NeedlesFlyMiddle","RangedNeedlesWeaponMiddle",20,[30.,0.,0.],0.,false),
   ("NeedlesFlyUp","RangedNeedlesWeaponUp",2,[25.,-1.66,0.],-5.,false),
   ("NeedlesFlyDown","RangedNeedlesWeaponDown",2,[25.,1.66,0.],5.,false),
   ("CircularSawFly","RangedCircularSawWeapon",2,[25.,0.,0.],-90.,true)
  ]{
   let f=&bank[name];
   assert_eq!(f.previous,prev);assert_eq!(f.mid_frames,mid);assert_eq!(f.velocity,velocity);
   assert_eq!(f.angle,angle);assert_eq!(f.shift_model_node.is_some(),shift);
   assert_eq!(f.points.len(),f.end-f.first+1);assert_eq!(f.clip,"kunai_fly");
   assert_eq!(f.sha256.len(),64);
   let origin=[100.,20.,5.];
   if angle==0.{
    let p=shop_straight_flight_pose(f,0,origin).unwrap();
    assert!(p[f.anchor].iter().zip(origin).all(|(a,b)|(*a-b).abs()<0.001));
    let p=shop_straight_flight_pose(f,mid,origin).unwrap();
    let expected=origin[0]+f.points[1][f.anchor][0]-f.points[0][f.anchor][0]+velocity[0]*0.5*mid as f32;
    assert!((p[f.anchor][0]-expected).abs()<0.001);
   }else{assert!(shop_straight_flight_pose(f,0,origin).is_none());}
  }
  assert!(!bank.contains_key("KunaiOfWindFly"),"69-node wind rig must not be reduced to four nodes");
 }
 #[test]fn pending_ranged_models_use_real_selected_geometry(){
  let rows:serde_json::Value=serde_json::from_str(include_str!("../assets/data/shop_ranged_pending_models.json")).unwrap();
  let items:serde_json::Value=serde_json::from_str(include_str!("../assets/equipment/items.json")).unwrap();
  for (id,row) in rows.as_object().unwrap(){
   let name=row["model"].as_str().unwrap();
   assert_eq!(name,format!("ShopRanged:{}",items[id]["model"].as_str().unwrap()));
   assert_eq!(row["figures"],items[id]["total_figures"]);
   let model=&shop_child_models()[name];
   let f=Frame{page:0,rect:[0.;4],offset:[0.;2],size:[0.;2],points:vec![[0.,0.],[10.,0.],[10.,10.],[0.,10.]]};
   let mut verts=Vec::new();model.append(&f,&mut verts);
   assert!(!verts.is_empty()&&verts.iter().flatten().all(|v|v.is_finite()),"{id}");
  }
 }
 #[test]fn child_mesh_and_shake_source_are_finite(){
  let mut count=0;
  for spec in shop_entry_specs().values(){
   for child in &spec.children{
    count+=1;let model=shop_child_models().get(&child.model);
    assert!(model.is_some()||!child.visuals.is_empty()||child.collision_only);
    if child.collision_only{assert!(model.is_none()&&child.visuals.is_empty()&&child.flight_start.is_none());}
    let channels=child.points.first().expect("nonempty child track").len();
    assert!(channels>0&&channels<=256);
    for v in &child.visuals{assert!(v.root<channels&&v.birth<child.points.len()&&crate::vfx::shop_effect_seconds(&v.sequence,v.rate)>0.);}
    for points in &child.points{
     assert_eq!(points.len(),channels);
     let frame=Frame{page:0,rect:[0.;4],offset:[0.;2],size:[0.;2],points:points.to_vec()};
     assert!(points.iter().flatten().all(|v|v.is_finite()));
     if let Some(model)=model{let mut out=Vec::new();model.append(&frame,&mut out);assert!(!out.is_empty()&&out.iter().flatten().all(|v|v.is_finite()));}
    }
   }
   for shake in &spec.shakes{
    assert!(shake.duration>0);
    assert_eq!(shop_shake_source(shake,0.,1.,1.,1.),Vec2::ZERO);
    assert_eq!(shop_shake_source(shake,shake.duration as f32,1.,1.,1.),Vec2::ZERO);
    assert!(shop_shake_source(shake,1.,1.,1.,1.).is_finite());
    assert!(shake.birth<spec.end_frame);
   }
  }
  eprintln!("RF_SHOP_CHILD_COUNT {count}");
 }
 #[test]fn detached_projectile_effect_outlives_child_but_following_effect_does_not(){
  let entries=shop_entry_specs();
  let rifle=&entries["trial:Rifle"].children[0];
  let start=rifle.visuals.iter().find(|v|!v.follow&&!v.looped).expect("rifle muzzle effect");
  let looped=rifle.visuals.iter().find(|v|v.follow&&v.looped).expect("rifle flight effect");
  let visible=start.birth.max(looped.birth)+1;
  let (a,b)=shop_child_visual_interval(start,visible,30.).unwrap();
  assert!(b>a);
  assert!((b-a-crate::vfx::shop_effect_seconds(&start.sequence,start.rate)).abs()<0.0001);
  let (_,end)=shop_child_visual_interval(looped,visible,30.).unwrap();
  assert_eq!(end,visible as f32/30.);
  assert!(shop_child_visual_interval(start,start.birth,30.).is_none());
  assert!(shop_child_visual_interval(looped,visible,0.).is_none());
 }
 #[test]fn source_projectile_birth_flight_and_delete(){
  let entries=shop_entry_specs();
  let fire=&entries["trial:FireBatons"];
  let flame=fire.children.iter().find(|c|c.collision_only).expect("source FireBatonsFlame");
  assert_eq!(flame.birth,32);
  assert_eq!(flame.points.len(),5);
  assert!(shop_child_frame(flame,(flame.birth as f32-0.5)/30.,30.).is_none());
  assert!(shop_child_frame(flame,(flame.birth as f32+0.5)/30.,30.).is_some());
  assert!(shop_child_frame(flame,(flame.birth+flame.points.len()) as f32/30.+0.001,30.).is_none());
  for (key,n) in [("trial:Rifle",3),("trial:Glaivebow",1)]{
   let spec=&entries[key];assert_eq!(spec.children.len(),n);
   for child in &spec.children{
    let start=child.flight_start.expect("source flight transition");
    assert!(start>0&&start+1<child.points.len());
    assert!(child.points[start][1][0]>child.points[start-1][1][0]);
    assert!(child.points[start+1][1][0]>child.points[start][1][0]);
    let speed=if key=="trial:Rifle"{30.}else{40.};
    for frame in child.points[start-1..].windows(2){
     assert!((frame[1][1][0]-frame[0][1][0]-speed).abs()<0.01,"{key} source velocity");
    }
    assert!(shop_child_visible_frames(child,&Transform::default())>=start);
    assert!(!child.visuals.is_empty());
   }
  }
 }
}
'''
# Keep shake out of persistent fitting state and apply one identical offset
# to every rendered layer in the private preview, including sprite effects.
preview_source=replace(preview_source,' let mut verts=Vec::new();geometry(&fit.actor,&frame,&mut verts);',r'''
 let preview_shake=if is_try&&fit.selection.screen==Screen::Shop{
  fit.trial.and_then(|spec|lib.db.clips.get(&spec.clip).map(|clip|shop_preview_shake(spec,elapsed,clip.fps,display_fit.scale.x))).unwrap_or(Vec2::ZERO)
 }else{Vec2::ZERO};
 let mut verts=Vec::new();geometry(&fit.actor,&frame,&mut verts);''')
preview_source=replace(preview_source,'*t=display_fit;if let Some(mesh)', '*t=display_fit;t.translation+=preview_shake.extend(0.);if let Some(mesh)')
preview_source=replace(preview_source,' for (i,mut sprite,mut t,mut visible) in &mut fx{if let Some((sp,tr))=draws.get(i.0){',r'''
 for (_,tr) in &mut draws{tr.translation+=preview_shake.extend(0.);}
 for (i,mut sprite,mut t,mut visible) in &mut fx{if let Some((sp,tr))=draws.get(i.0){''')
# Preserve the complete fitting assignment anchor used by the downstream
# autumn Home camera overlay. Reset only after that assignment.
preview_source=replace(preview_source,'preview.intro_elapsed=preview.fitting.as_ref().and_then(|f|f.intro).map(|_|0.);', 'preview.intro_elapsed=preview.fitting.as_ref().and_then(|f|f.intro).map(|_|0.);preview.trial_cursor=None;preview.weapon_flex=Default::default();')
preview_source+=r'''
#[cfg(test)]mod shop_demo_lifecycle_tests{
 use super::*;
 #[test]fn shake_is_local_finite_and_returns_to_rest(){
  let s=ShopShake{birth:3,duration:12,amplitude:[4.,2.],frequency:[0.5,0.25]};
  let spec=ShopEntrySpec{clip:String::new(),first_frame:1,end_frame:10,try_on_end:true,sounds:vec![],effects:vec![],named_effect_stops:vec![],children:vec![],shakes:vec![s]};
  assert_eq!(shop_preview_shake(&spec,0.,30.,1.),Vec2::ZERO);
  let at=4./30.;
  let a=shop_preview_shake(&spec,at,30.,1.);
  assert!(a.is_finite()&&a.length()>0.);
  assert!((shop_preview_shake(&spec,at,30.,2.)-a*2.).length()<0.001);
  assert_eq!(shop_preview_shake(&spec,1.,30.,1.),Vec2::ZERO);
  assert_eq!(shop_preview_shake(&spec,f32::NAN,30.,1.),Vec2::ZERO);
 }
 #[test]fn imported_demonstrations_sample_all_frames_and_visual_tails(){
  let mut db:crate::assets::ClipDb=serde_json::from_str(include_str!("../assets/fight/clips.json")).unwrap();
  equipment::add_clips(&mut db);
  let mut checked=0;
  for (key,spec) in shop_entry_specs(){
   let clip=&db.clips[&spec.clip];
   let window=FrameWindow{first:spec.first_frame-1,end:spec.end_frame};
   assert!(window.valid(clip)&&clip.fps.is_finite()&&clip.fps>0.,"{key}");
   let duration=window.duration(clip);
   let end=shop_effect_end(spec,clip,duration,None);
   assert!(end.is_finite()&&end>=duration,"{key}");
   let last_frame=window.end-window.first-1;
   assert!(spec.sounds.iter().all(|cue|cue.frame<=last_frame),"{key}");
   assert!(spec.sounds.windows(2).all(|cues|cues[0].frame<=cues[1].frame),"{key}");
   if key=="trial:Lynx"{
    let low=spec.sounds.iter().find(|cue|cue.frame==4&&cue.voice=="Low").expect("Lynx low voice at source frame five");
    assert_eq!(low.name,"snd_low_pl_attack1");
   }
   for render_fps in [30.,60.,120.]{
    let mut cursor=None;
    let last_tick=(duration*render_fps).ceil() as usize;
    let mut played=Vec::new();
    for tick in 0..=last_tick{
     played.extend(shop_due_cues(spec,&mut cursor,tick as f32/render_fps,clip.fps,true));
    }
    assert_eq!(played.len(),spec.sounds.len(),"{key} at {render_fps} FPS");
    assert!(played.iter().zip(&spec.sounds).all(|(&played,cue)|std::ptr::eq(played,cue)),"{key} at {render_fps} FPS");
   }
   for i in 0..(window.end-window.first){
    let frame=sample_window(clip,i as f32/clip.fps,window,false);
    assert!(frame.points.iter().flatten().all(|v|v.is_finite()),"{key} frame {i}");
   }
   for child in &spec.children{
    assert!(!child.points.is_empty(),"{key}");
    for i in 0..child.points.len(){
     let t=child.birth as f32/clip.fps+(i as f32+0.5)/shop_child_fps(child,clip.fps);
     assert!(shop_child_frame(child,t,clip.fps).is_some(),"{key} child {i}");
    }
   }
   assert_eq!(shop_preview_shake(spec,end+1.,clip.fps,1.),Vec2::ZERO);
   checked+=1;
  }
  assert!(checked>0,"no original shop demonstrations imported");
  eprintln!("RF_SHOP_DEMOS_CHECKED {checked}");
 }
}
'''
# Use the same authored event pipeline for equipment entry and TryOn.
# The independent Home/fight controllers are not touched.
preview_source=replace(preview_source,'fn shop_preview_shake(spec:&ShopEntrySpec,',r'''
fn shop_intro_spec(fit:&Fitting)->Option<&'static ShopEntrySpec>{
 let (name,_)=fit.intro?;
 let key=shop_selected_entry_key(fit.selection.shop_kind.as_deref(),&fit.actor)?;
 shop_entry_specs().get(key).filter(|s|s.clip.as_str()==name)
}
fn shop_preview_shake(spec:&ShopEntrySpec,''')
preview_source=replace(preview_source,'let intro_duration=fit.intro.and_then(|(name,w)|lib.db.clips.get(name).map(|c|w.duration(c))).unwrap_or(0.);',r'''
 let intro_duration=fit.intro.and_then(|(name,w)|lib.db.clips.get(name).map(|c|{
  let duration=w.duration(c);
  shop_intro_spec(fit).map(|spec|shop_effect_end(spec,c,duration,Some(&fit.fit))).unwrap_or(duration)
 })).unwrap_or(0.);''')
preview_source=replace(preview_source,' else if let Some(mut elapsed)=preview.intro_elapsed{',r'''
 else if let Some(mut elapsed)=preview.intro_elapsed{
  if let Some(spec)=shop_intro_spec(fit){
   if let Some(clip)=lib.db.clips.get(&spec.clip){
    shop_play_cues(&mut commands,&server,&fit.actor,spec,&mut preview.trial_cursor,&mut preview.shop_audio_scope,elapsed+delta,clip.fps,p.sound);
   }
  }''')
preview_source=replace(preview_source,r''' let preview_shake=if is_try&&fit.selection.screen==Screen::Shop{
  fit.trial.and_then(|spec|lib.db.clips.get(&spec.clip).map(|clip|shop_preview_shake(spec,elapsed,clip.fps,display_fit.scale.x))).unwrap_or(Vec2::ZERO)
 }else{Vec2::ZERO};''',r''' let authored=if fit.selection.screen!=Screen::Shop{None}else if is_try{
  fit.trial.and_then(|spec|lib.db.clips.get(&spec.clip).map(|clip|(spec,clip,shop_trial_window(fit,clip),elapsed)))
 }else{
  preview.intro_elapsed.and_then(|t|fit.intro.and_then(|(name,w)|shop_intro_spec(fit).and_then(|spec|lib.db.clips.get(name).map(|clip|(spec,clip,w,t)))))
 };
 let preview_shake=authored.map(|(spec,clip,_,t)|shop_preview_shake(spec,t,clip.fps,display_fit.scale.x)).unwrap_or(Vec2::ZERO);''')
preview_source=replace(preview_source,r''' if is_try{
  if let Some(spec)=fit.trial{
   if let Some(clip)=lib.db.clips.get(&spec.clip){shop_child_geometry(spec,elapsed,clip.fps,&display_fit,&mut verts);}
  }
 }''',r''' if let Some((spec,clip,_,t))=authored{
  shop_child_geometry(spec,t,clip.fps,&fit.fit,&mut verts);
 }''')
preview_source=replace(preview_source,' if is_try{let Some(clip)=fit.attack.and_then(|name|lib.db.clips.get(name))else{return};let at=frame.points.get(9)', ' let mut draws=if is_try{let Some(clip)=fit.attack.and_then(|name|lib.db.clips.get(name))else{return};let at=frame.points.get(9)')
preview_source=replace(preview_source,'let mut draws=match fit.selection.action{','match fit.selection.action{')
preview_source=replace(preview_source,' Move::Ranged=>equipment::ranged(&fit.actor.ranged_id)',r''' Move::Ranged if fit.selection.screen==Screen::Shop&&fit.trial.is_some_and(|s|shop_has_authored_mine(Some(s))||s.children.iter().any(|c|(c.model.starts_with("ShopRanged:")||c.model=="ShopRangedWindDeformable"||c.model=="ShopRangedBeastAxesDeformable")&&shop_child_models().contains_key(&c.model)))=>vec![],
 Move::Ranged=>equipment::ranged(&fit.actor.ranged_id)''')
preview_source=replace(preview_source,'visual,shop_visual,clip)).unwrap_or_default(),_=>vec![]};','visual,shop_visual,clip)).unwrap_or_default(),_=>vec![]}}else{Vec::new()};')
preview_source=replace(preview_source,r''' if let Some(spec)=fit.trial{
  draws.extend(shop_effect_draws(&server,spec,clip,shop_trial_window(fit,clip),elapsed,&frame,&display_fit));
 }''',r''' if let Some((spec,clip,w,t))=authored{
  draws.extend(shop_effect_draws(&server,spec,clip,w,t,&frame,&display_fit));
  draws.extend(shop_child_draws(&server,spec,t,clip.fps,&display_fit,&fit.fit));
 }''')
preview_source=replace(preview_source,'*sprite=sp.clone();*t=*tr;*visible=Visibility::Visible;}}}', '*sprite=sp.clone();*t=*tr;*visible=Visibility::Visible;}}')
preview_source+=r'''
#[cfg(test)]mod shop_entry_event_regressions{
 use super::*;
 #[test]fn pre_window_effect_uses_authored_anchor_not_first_displayed_pose(){
  let mk=|x:f32|Frame{page:0,rect:[0.;4],offset:[0.;2],size:[0.;2],points:vec![[x,0.]]};
  let clip=Clip{fps:30.,frames:vec![mk(1.),mk(2.),mk(3.),mk(4.)]};
  let w=FrameWindow{first:2,end:4};
  assert_eq!(shop_effect_anchor(&clip,w,-2).points,vec![[1.,0.]]);
  assert_eq!(shop_effect_anchor(&clip,w,-1).points,vec![[2.,0.]]);
  assert_eq!(shop_effect_anchor(&clip,w,0).points,vec![[3.,0.]]);
  let e=ShopEffect{name:String::new(),sequence:String::new(),birth:-2,stop:Some(1),root:0,tip:None,follow:false,shift:[0.;2],angle:0.,scale:[1.;2],rate:1.,looped:true,background:false,is_mirrored:false,mirror_nodes:None};
  let (a,b)=shop_effect_interval(&e,30.);
  assert!((a+2./30.).abs()<0.0001&&(b-1./30.).abs()<0.0001);
 }
 #[test]fn entry_and_trial_events_are_separate_and_finite(){
  let mut db:crate::assets::ClipDb=serde_json::from_str(include_str!("../assets/fight/clips.json")).unwrap();
  equipment::add_clips(&mut db);
  let entries=shop_entry_specs();
  let armor=&entries["Armor"];
  assert!(armor.sounds.iter().any(|cue|cue.frame==0&&cue.name=="snd_armor"));
  let lynx=&entries["Lynx"];
  assert!(!lynx.shakes.is_empty()&&!lynx.effects.is_empty());
  let clip=&db.clips[&lynx.clip];
  let w=FrameWindow{first:lynx.first_frame-1,end:lynx.end_frame};
  let end=shop_effect_end(lynx,clip,w.duration(clip),None);
  assert!(end.is_finite()&&end>=w.duration(clip));
  assert_eq!(shop_preview_shake(lynx,end+1.,clip.fps,1.),Vec2::ZERO);
  assert!(entries["trial:FireBatons"].effects.iter().any(|e|e.sequence=="mgc_effect_fire_tonfa_flamethrower"));
 }
}
'''
# Use a recovered mesh only on the independent shop preview. The combat
# equipment database and Home/Inventory renderer remain unchanged.
preview_source=replace(preview_source,'fn shop_itu_geometry()->Option<&\'static equipment::Geometry>{',r'''
fn shop_recovered_geometry()->&'static BTreeMap<String,equipment::Geometry>{
 static DB:OnceLock<BTreeMap<String,equipment::Geometry>>=OnceLock::new();
 DB.get_or_init(||serde_json::from_str(include_str!("../assets/data/shop_recovered_geometry.json")).expect("verified shop geometry"))
}
// 0x31fcf94 / 0x31fcfe8 / 0x31fd03c -> 0x31fd0e8 (ret).
// Null aborts this figure, not the enclosing figure loop.
fn shop_native_triangle(row:[Option<usize>;3])->Option<[usize;3]>{
 Some([row[0]?,row[1]?,row[2]?])
}
fn shop_native_triangle_geometry()->&'static BTreeMap<String,equipment::Geometry>{
 static DB:OnceLock<BTreeMap<String,equipment::Geometry>>=OnceLock::new();
 DB.get_or_init(||{
  #[derive(serde::Deserialize)]
  struct Plan{geometry:serde_json::Value,rows:Vec<[Option<usize>;3]>}
  let plans:BTreeMap<String,Plan>=serde_json::from_str(include_str!("../assets/data/shop_native_triangle_plans.json")).expect("original triangle lookup plans");
  plans.into_iter().map(|(id,mut plan)|{
   let triangles:Vec<[usize;3]>=plan.rows.into_iter().filter_map(shop_native_triangle).collect();
   plan.geometry["triangles"]=serde_json::json!(triangles);
   let geometry:equipment::Geometry=serde_json::from_value(plan.geometry).expect("native triangle geometry");
   (id,geometry)
  }).collect()
 })
}
fn shop_source_geometry(id:&str)->Option<&'static equipment::Geometry>{
 shop_recovered_geometry().get(id).or_else(||shop_native_triangle_geometry().get(id))
}
fn shop_geometry(a:&Actor,f:&Frame,out:&mut Vec<[f32;3]>){
 if f.points.len()>=67{
  if let Some(model)=shop_source_geometry(&a.weapon_id){
   if equipment::body_visible(a){equipment::body_model(a).append(f,out);}
   if equipment::head_visible(a){equipment::head_model(a).append(f,out);}
   model.append(f,out);
   return;
  }
 }
 geometry(a,f,out);
}
fn shop_itu_geometry()->Option<&'static equipment::Geometry>{''')
preview_source=replace(preview_source,' let mut verts=Vec::new();geometry(&fit.actor,&frame,&mut verts);',r'''
 let mut verts=Vec::new();geometry(&fit.actor,&frame,&mut verts);
 if fit.selection.screen==Screen::Shop&&frame.points.len()>=67&&shop_source_geometry(&fit.actor.weapon_id).is_some(){
  verts.clear();shop_geometry(&fit.actor,&frame,&mut verts);
 }''')
preview_source+=r'''
// Native 0x347d720 enumerates the general node list; for each entry
// 0x347dca4 adds delta38 and 0x347dcb8 adds delta40 independently.
// 0x2fa6c98: fadd XY at +0x10 and fadd Z at +0x18.
// Audit 267: 0x2fa5f90 subtracts first operand minus second in XYZ;
// 0x2fa72a4 copies the result. Live field/name mapping remains unverified.
#[allow(dead_code)]
fn shop_wind_apply_dual_delta(nodes:&mut [([f32;3],[f32;3])],delta38:[f32;3],delta40:[f32;3]){
 for (field38,field40) in nodes{
  for k in 0..3{field38[k]+=delta38[k];}
  for k in 0..3{field40[k]+=delta40[k];}
 }
}
// Audit 273: 0x2fa6f44 copies the XYZ bits into the existing object.
// 0x3321460 writes field38 only; 0x332115c copies field38 into field40.
// Neither touches the protected initial position. These helpers implement
// the coordinate lifecycle independently of the unverified live pose map.
#[allow(dead_code)]
fn shop_wind_set_absolute_pose(node:&mut ([f32;3],[f32;3]),sample:[f32;3]){
 node.0=sample;
}
#[allow(dead_code)]
fn shop_wind_reset_position(node:&mut ([f32;3],[f32;3])){
 node.1=node.0;
}
// 0x347db98 resolves ShiftModelNode by name, +0x54 indexes the
// sampled frame (0x347dbd8), and that same sample is the left operand
// for both differences. Snapshot both reference fields before mutating
// the ordered list; never derive the second delta from the first.
#[allow(dead_code)]
fn shop_wind_shift_model_node(nodes:&mut [([f32;3],[f32;3])],reference_index:usize,sample:[f32;3])->Option<([f32;3],[f32;3])>{
 let (field38,field40)=*nodes.get(reference_index)?;
 let delta38=std::array::from_fn(|k|sample[k]-field38[k]);
 let delta40=std::array::from_fn(|k|sample[k]-field40[k]);
 shop_wind_apply_dual_delta(nodes,delta38,delta40);
 Some((delta38,delta40))
}
#[cfg(test)]mod shop_geometry_recovery_tests{
 use super::*;
 #[test]fn peaceful_mine_uses_source_child_frames(){
  assert_eq!(shop_entry_key(Some("RangedMine"),"Katana"),Some("ranged:Mine"));
  let audit:serde_json::Value=serde_json::from_str(include_str!("../assets/data/shop_mine_binding_audit.json")).unwrap();
  if audit["geometry_ready"].as_bool()!=Some(true){return;}
  let spec=shop_entry_specs().get("ranged:Mine").expect("original peaceful mine entry");
  let child=spec.children.iter().find(|c|c.model=="ShopRangedMineWeapon").expect("original peaceful mine child");
  assert_eq!(child.birth,3);
  assert_eq!(child.points.len(),116);
  let model=&shop_child_models()[&child.model];
  for (i,_) in child.points.iter().enumerate(){
   let f=shop_child_frame(child,(child.birth+i) as f32/30.+0.0001,30.).unwrap();
   let mut verts=Vec::new();model.append(&f,&mut verts);
   assert!(!verts.is_empty()&&verts.iter().flatten().all(|v|v.is_finite()));
  }
  eprintln!("RF_SHOP_MINE_PEACEFUL_FRAMES {}",child.points.len());
 }
 #[test]fn peaceful_blaster_uses_authored_model_and_subtype_flash(){
  let inventory:serde_json::Value=serde_json::from_str(include_str!("../assets/data/shop_ranged_inventory.json")).unwrap();
  for (id,seq,shift,scale,rate) in [
    ("RANGED_BLASTER","mgc_tonfa_guns_start",[10.,5.],[1.5,1.5],1.),
    ("RANGED_KALI","mgc_tonfa_guns_start",[10.,5.],[1.5,1.5],1.),
    ("RANGED_BLASTER_ROGUESFORTUNE_25","mgc_blaster_start",[30.,10.],[1.,1.],0.5)
  ]{
   let key=shop_ranged_entry_items().get(id).expect("exact peaceful blaster alias");
   let spec=&shop_entry_specs()[key];
   assert_eq!(spec.clip,"rf_shop_shop_blaster_player");
   assert_eq!(spec.children.len(),1);
   let c=&spec.children[0];assert_eq!(c.birth,1);
   assert_eq!(c.model,format!("ShopRanged:{}",inventory[id]["model"].as_str().unwrap()));
   assert_eq!(c.visuals.len(),1);
   let v=&c.visuals[0];assert_eq!(v.sequence,seq);assert_eq!(v.birth,28);
   assert_eq!(v.shift,shift);assert_eq!(v.scale,scale);assert_eq!(v.rate,rate);
   assert!(!v.follow&&!v.looped);
  }
 }
 #[test]fn wind_kunai_retains_full_source_channels(){
  let data:serde_json::Value=serde_json::from_str(include_str!("../assets/data/shop_wind_kunai_tracks.json")).unwrap();
  for (name,frames,first,end) in [("RangedKunaiOfWindWeapon",14,5,18),("KunaiOfWindFly",6,1,6)]{
   let row=&data[name];
   assert_eq!(row["nodes"].as_u64(),Some(69));
   assert_eq!(row["first"].as_u64(),Some(first));assert_eq!(row["end"].as_u64(),Some(end));
   assert_eq!(row["mid_frames"].as_u64(),Some(2));
   let points=row["points"].as_array().unwrap();assert_eq!(points.len(),frames);
   assert_eq!(row["flags"].as_array().unwrap().len(),frames);
   for frame in points{assert_eq!(frame.as_array().unwrap().len(),69);}
  }
 }
 #[test]fn wind_kunai_source_rig_has_69_named_nodes(){
  let audit:serde_json::Value=serde_json::from_str(include_str!("../assets/data/shop_wind_kunai_node_audit.json")).unwrap();
  let physical=audit["physical_nodes"].as_array().unwrap();
  let macros=audit["macro_nodes"].as_array().unwrap();
  assert_eq!(physical.len(),4);assert_eq!(macros.len(),65);
  let names:std::collections::BTreeSet<_>=physical.iter().chain(macros.iter()).map(|n|n.as_str().unwrap()).collect();
  assert_eq!(names.len(),69);assert!(names.contains("Ranged-Node2_1"));
  assert_eq!(audit["runtime_mapping_verified"].as_bool(),Some(false));
  if let Some(indices)=audit["flight_assignment"]["macro_indices"].as_array(){
   assert_eq!(indices.len(),65);
   let physical_indices=audit["flight_assignment"]["physical_indices"].as_array().unwrap();
   let all:std::collections::BTreeSet<_>=indices.iter().chain(physical_indices.iter()).map(|n|n.as_u64().unwrap()).collect();
   assert_eq!(all,(0u64..69).collect());
   assert_eq!(audit["flight_assignment"]["runtime_verified"].as_bool(),Some(false));
  }
  if let Some(mapping)=audit["source_channel_mapping"].as_object(){
   let indices=mapping["indices"].as_array().unwrap();
   let names=mapping["names"].as_array().unwrap();
   assert_eq!(names.len(),69);assert_eq!(indices.len(),69);
   let all:std::collections::BTreeSet<_>=indices.iter().map(|n|n.as_u64().unwrap()).collect();
   assert_eq!(all,(0u64..69).collect());
   let a=&audit["flight_assignment"];
   assert_eq!(a["physical_indices"],a["holdout_physical_indices"]);
   assert_eq!(a["agreement_between_splits"].as_u64(),Some(65));
   assert!(a["train_rms"].as_f64().unwrap()<=0.001);
   assert!(a["holdout_rms"].as_f64().unwrap()<=0.001);
   assert!(a["minimum_row_cost_margin"].as_f64().unwrap()>1e-8);
  }
  assert!(audit["flight_source"]["KunaiOfWindFly"]["Align"].is_array());
  assert!(audit["flight_source"]["KunaiOfWindFly"]["Velocity"].is_array());
  if let Some(channels)=audit["validated_candidate"]["channels"].as_object(){
   assert_eq!(channels.len(),69);
   let indices:std::collections::BTreeSet<_>=channels.values().map(|n|n.as_u64().unwrap()).collect();
   assert_eq!(indices,(0u64..69).collect());
  }
 }
 #[test]fn wind_source_flight_keeps_xyz_and_continuous_anchor(){
   let probe:serde_json::Value=serde_json::from_str(include_str!("../assets/data/shop_wind_kunai_flight_probe.json")).unwrap();
   let source:serde_json::Value=serde_json::from_str(include_str!("../assets/data/shop_wind_kunai_tracks.json")).unwrap();
   let audit:serde_json::Value=serde_json::from_str(include_str!("../assets/data/shop_wind_kunai_node_audit.json")).unwrap();
   if audit["flight_assignment"]["physical_indices"].is_array()&&audit["flight_assignment"]["physical_indices"]==audit["flight_assignment"]["holdout_physical_indices"]{
    let anchor=probe["anchor"].as_u64().unwrap() as usize;
    let period=probe["period"].as_u64().unwrap() as usize;
    assert!(anchor<4);assert_eq!(period,12);assert_eq!(probe["velocity"].as_f64(),Some(30.));
    let samples:Vec<Vec<[f32;3]>>=serde_json::from_value(probe["points"].clone()).unwrap();
    let raw:Vec<Vec<[f32;3]>>=serde_json::from_value(source["KunaiOfWindFly"]["points"].clone()).unwrap();
    assert_eq!(samples.len(),25);assert!(samples.iter().all(|p|p.len()==69&&p.iter().flatten().all(|x|x.is_finite())));
    for (a,b) in samples[0].iter().zip(&raw[0]){for k in 0..3{assert!((a[k]-b[k]).abs()<0.001);}}
    for tick in [period,period*2]{let a=samples[tick-1][anchor];let b=samples[tick][anchor];assert!((b[0]-a[0]-15.).abs()<0.001);assert!((b[1]-a[1]).abs()<0.001);assert!((b[2]-a[2]).abs()<0.001);}
   }
  }
 #[test]fn wind_native_dual_delta_keeps_xyz_and_fields_independent(){
  let mut nodes=vec![([1.,2.,3.],[10.,20.,30.]);69];
  nodes[68]=([-1.,-2.,-3.],[0.,0.,0.]);
  shop_wind_apply_dual_delta(&mut nodes,[4.,-5.,6.],[-7.,8.,-9.]);
  assert_eq!(nodes[0],([5.,-3.,9.],[3.,28.,21.]));
  assert!(nodes[..68].iter().all(|n|*n==nodes[0]));
  assert_eq!(nodes[68],([3.,-7.,3.],[-7.,8.,-9.]));
  let before=nodes.clone();
  shop_wind_apply_dual_delta(&mut nodes,[0.;3],[0.;3]);
  assert_eq!(nodes,before);
 }
 #[test]fn wind_native_coordinate_assignment_preserves_independent_fields(){
  let mut node=([1.,2.,3.],[4.,5.,6.]);
  let sample=[-0.0,12.5,-7.25];
  shop_wind_set_absolute_pose(&mut node,sample);
  assert_eq!(node.0.map(f32::to_bits),sample.map(f32::to_bits));
  assert_eq!(node.1,[4.,5.,6.]);
  shop_wind_reset_position(&mut node);
  assert_eq!(node.1.map(f32::to_bits),sample.map(f32::to_bits));
  let mut nodes=vec![node;69];
  shop_wind_apply_dual_delta(&mut nodes,[1.,2.,3.],[-4.,5.,6.]);
  assert_eq!(nodes[0],([1.,14.5,-4.25],[-4.,17.5,-1.25]));
  assert!(nodes.iter().all(|n|*n==nodes[0]));
  shop_wind_set_absolute_pose(&mut nodes[0],[8.,9.,10.]);
  assert_eq!(nodes[0].1,[-4.,17.5,-1.25]);
  shop_wind_reset_position(&mut nodes[0]);
  assert_eq!(nodes[0],([8.,9.,10.],[8.,9.,10.]));
  assert_eq!(nodes[1],([1.,14.5,-4.25],[-4.,17.5,-1.25]));
 }
 #[test]fn wind_preview_tick_carries_prior_world_pose_across_samples(){
  let mut nodes=vec![([10.,20.,30.],[0.;3]),([13.,24.,35.],[0.;3])];
  shop_wind_advance_preview_tick(&mut nodes,&[[1.,2.,3.],[7.,9.,11.]],0,[100.,200.,300.]).unwrap();
  assert_eq!(nodes[1],([106.,207.,308.],[103.,204.,305.]));
  shop_wind_advance_preview_tick(&mut nodes,&[[2.,4.,6.],[3.,5.,7.]],0,[110.,210.,310.]).unwrap();
  assert_eq!(nodes[1],([111.,211.,311.],[116.,217.,318.]));
  assert!(shop_wind_advance_preview_tick(&mut nodes,&[],0,[0.;3]).is_none());
 }
 #[test]fn wind_native_shift_model_node_uses_sample_minus_each_reference_field(){
  let mut nodes=vec![([1.,2.,3.],[10.,20.,30.]);69];
  nodes[17]=([-2.,4.,8.],[9.,-3.,1.]);
  let sample=[5.,-6.,7.];
  let original=nodes.clone();
  assert_eq!(shop_wind_shift_model_node(&mut nodes,17,sample),Some(([7.,-10.,-1.],[-4.,-3.,6.])));
  assert_eq!(nodes[17],(sample,sample));
  for (old,new) in original.iter().zip(&nodes){
   for k in 0..3{
    assert_eq!(new.0[k]-sample[k],old.0[k]-original[17].0[k]);
    assert_eq!(new.1[k]-sample[k],old.1[k]-original[17].1[k]);
   }
  }
  let shifted=nodes.clone();
  assert_eq!(shop_wind_shift_model_node(&mut nodes,17,sample),Some(([0.;3],[0.;3])));
  assert_eq!(nodes,shifted);
  assert_eq!(shop_wind_shift_model_node(&mut nodes,69,sample),None);
  assert_eq!(nodes,shifted);
 }
 #[test]fn wind_dual_delta_preserves_source_flight_geometry_per_field(){
  // Exercise the arithmetic on actual 69-channel flight samples, without
  // claiming a verified channel-name mapping or enabling the live demo.
  let probe:serde_json::Value=serde_json::from_str(include_str!("../assets/data/shop_wind_kunai_flight_probe.json")).unwrap();
  let frames:Vec<Vec<[f32;3]>>=serde_json::from_value(probe["points"].clone()).expect("original wind flight probe");
  let anchor=probe["anchor"].as_u64().unwrap() as usize;
  assert_eq!(frames.len(),25);assert!(anchor<4);
  for pair in frames.windows(2){
   assert_eq!(pair[0].len(),69);assert_eq!(pair[1].len(),69);
   let mut nodes:Vec<_>=pair[0].iter().copied().zip(pair[1].iter().copied()).collect();
   let original=nodes.clone();
   let sample=pair[1][anchor];
   let (d38,d40)=shop_wind_shift_model_node(&mut nodes,anchor,sample).unwrap();
   for k in 0..3{
    assert!((d38[k]-(sample[k]-original[anchor].0[k])).abs()<0.001);
    assert_eq!(d40[k],0.);
    assert!((nodes[anchor].0[k]-sample[k]).abs()<0.001);
    assert_eq!(nodes[anchor].1[k],sample[k]);
   }
   for (old,new) in original.iter().zip(&nodes){
    assert_eq!(new.1,old.1);
    for k in 0..3{
     assert!(new.0[k].is_finite());
     assert!(((new.0[k]-nodes[anchor].0[k])-(old.0[k]-original[anchor].0[k])).abs()<0.001);
    }
   }
  }
 }
 #[test]fn wind_indexed_macro_key_cache_preserves_source_child_order(){
  let audit:serde_json::Value=serde_json::from_str(include_str!("../assets/data/shop_wind_kunai_node_audit.json")).unwrap();
  let cache=&audit["indexed_macro_key_cache"];
  let child_keys=cache["child_keys"].as_array().unwrap();
  let coefficient_keys=cache["coefficient_keys"].as_array().unwrap();
  assert_eq!(child_keys.len(),5);assert_eq!(coefficient_keys.len(),5);
  for i in 0..5{
   assert_eq!(child_keys[i].as_str().unwrap(),format!("ChildNode{}",i));
   assert_eq!(coefficient_keys[i].as_str().unwrap(),format!("LCC{}",i));
  }
  let macros=audit["macro_nodes"].as_array().unwrap();
  let physical=audit["physical_nodes"].as_array().unwrap();
  let ordered=cache["ordered_children"].as_array().unwrap();
  let canonical=audit["coefficients"].as_array().unwrap();
  assert_eq!(ordered.len(),65);assert_eq!(canonical.len(),65);
  for (i,row) in ordered.iter().enumerate(){
   assert_eq!(row["macro"],macros[i]);
   let children=row["children"].as_array().unwrap();
   let weights=row["weights"].as_array().unwrap();
   assert_eq!(children.len(),4);assert_eq!(weights.len(),4);
   for (j,name) in physical.iter().enumerate(){
    let source_index=children.iter().position(|v|v==name).unwrap();
    assert_eq!(weights[source_index],canonical[i][j]);
   }
  }
  assert_eq!(audit["runtime_mapping_verified"].as_bool(),Some(false));
 }
 #[test]fn wind_preview_channels_match_original_runtime_indices(){
  let audit:serde_json::Value=serde_json::from_str(include_str!("../assets/data/shop_wind_kunai_node_audit.json")).unwrap();
  let original:serde_json::Value=serde_json::from_str(include_str!("../assets/data/shop_wind_kunai_runtime_index_map.json")).unwrap();
  assert_eq!(original["source_run"].as_u64(),Some(48313412566));
  let rows=original["rows"].as_array().unwrap();
  let expected:std::collections::BTreeMap<_,_>=rows.iter().map(|r|
   (r["name"].as_str().unwrap(),r["index"].as_u64().unwrap())).collect();
  assert_eq!(expected.len(),69);
  let mapping=&audit["preview_channel_mapping"];
  assert_eq!(mapping["method"].as_str(),Some("original_runtime_index_map_run30"));
  let names=mapping["names"].as_array().unwrap();
  let indices=mapping["indices"].as_array().unwrap();
  assert_eq!(names.len(),69);assert_eq!(indices.len(),69);
  for (name,index) in names.iter().zip(indices){
   assert_eq!(expected.get(name.as_str().unwrap()).copied(),index.as_u64(),"node {name}");
  }
  assert_eq!(audit["runtime_index_evidence"]["name_index_verified"].as_bool(),Some(true));
  assert_eq!(audit["runtime_index_evidence"]["merged_order_verified"].as_bool(),Some(false));
  assert_eq!(audit["runtime_index_evidence"]["timing_verified"].as_bool(),Some(false));
  assert_eq!(audit["runtime_mapping_verified"].as_bool(),Some(false));
 }
 #[test]fn wind_xml_append_candidate_preserves_distinct_index_spaces(){
  let audit:serde_json::Value=serde_json::from_str(include_str!("../assets/data/shop_wind_kunai_node_audit.json")).unwrap();
  let order=&audit["native_order_candidate"];
  let general=order["general_names"].as_array().unwrap();
  let macros=order["macro_names"].as_array().unwrap();
  assert_eq!(general.len(),69);assert_eq!(macros.len(),65);
  assert_eq!(&general[4..],macros.as_slice());
  assert_eq!(order["native_verified"].as_bool(),Some(false));
  for (i,name) in general.iter().enumerate(){
   assert_eq!(order["general_index_by_name"][name.as_str().unwrap()].as_u64(),Some(i as u64));
  }
  for (i,name) in macros.iter().enumerate(){
   assert_eq!(order["macro_index_by_name"][name.as_str().unwrap()].as_u64(),Some(i as u64));
  }
 }
  #[test]fn wind_named_rest_mesh_renders_without_animation_mapping(){
  let audit:serde_json::Value=serde_json::from_str(include_str!("../assets/data/shop_wind_kunai_node_audit.json")).unwrap();
  let rest:Vec<[f32;2]>=serde_json::from_str(include_str!("../assets/data/shop_wind_kunai_rest_pose.json")).unwrap();
  if let Some(model)=shop_child_models().get("ShopRangedWindDeformable"){
   assert_eq!(audit["deformable_geometry"]["status"].as_str(),Some("source_candidate"));
   assert_eq!(rest.len(),69);
   let frame=Frame{page:0,rect:[0.;4],offset:[0.;2],size:[0.;2],points:rest};
   let mut out=Vec::new();model.append(&frame,&mut out);
   assert!(!out.is_empty()&&out.iter().flatten().all(|v|v.is_finite()));
   let mut deformed=frame;
   for p in deformed.points.iter_mut().skip(4){p[1]+=5.;}
   let mut changed=Vec::new();model.append(&deformed,&mut changed);
   assert_ne!(out,changed,"original macro vertices must affect rendered mesh");
   // Exercise the real renderer with both native field buffers. This is
   // a geometry probe, not evidence that either buffer is the live pose.
   let mut nodes:Vec<_>=deformed.points.iter().map(|p|([p[0],p[1],0.],[p[0],p[1],0.])).collect();
   shop_wind_apply_dual_delta(&mut nodes,[2.,3.,5.],[-4.,7.,-9.]);
   for (field,delta) in [(0,[2.,3.]),(1,[-4.,7.])]{
    let mut shifted=deformed.clone();
    shifted.points=nodes.iter().map(|n|{let p=if field==0{n.0}else{n.1};[p[0],p[1]]}).collect();
    for (p,q) in shifted.points.iter().zip(&deformed.points){
     for k in 0..2{assert!((p[k]-q[k]-delta[k]).abs()<0.001);}
    }
    let mut rendered=Vec::new();model.append(&shifted,&mut rendered);
    assert_eq!(rendered.len(),changed.len());
    assert!(rendered.iter().flatten().all(|v|v.is_finite()));
    assert_ne!(rendered,changed);
   }
  }else{
   assert_ne!(audit["deformable_geometry"]["status"].as_str(),Some("source_candidate"));
  }
 }
 #[test]fn shared_kunai_peaceful_route_keeps_selected_model(){
  let aliases=shop_ranged_entry_items();
  for id in ["RANGED_KUNAI","RANGED_KUNAI_OF_WIND","RANGED_NEEDLE","RANGED_CIRCULAR_SAW"]{
   let spec=&shop_entry_specs()[&aliases[id]];
   assert!(!spec.try_on_end);
   assert_eq!(spec.clip,"rf_shop_shop_ranged_kunai_player");
   assert_eq!(spec.children.len(),1);
   let child=&spec.children[0];
   assert_eq!(child.birth,3);assert_eq!(child.points.len(),77);
   assert!(shop_child_models().contains_key(&child.model));
  }
 }
 #[test]fn circular_saw_try_on_keeps_model_and_effect_separate(){
  let aliases=shop_ranged_trial_items();
  let spec=&shop_entry_specs()[&aliases["RANGED_CIRCULAR_SAW"]];
  assert!(spec.try_on_end);
  assert_eq!(spec.children.len(),2);
  let model=&spec.children[0];let effect=&spec.children[1];
  assert_eq!((model.birth,effect.birth),(3,3));
  assert_eq!(model.points.len(),30);
  assert_eq!(model.sample_mid_frames,Some(1));
  assert!(model.flight_start.is_none()&&shop_child_models().contains_key(&model.model));
  assert_eq!(effect.flight_start,Some(30));
  assert!(effect.model.is_empty());
  assert_eq!(effect.visuals.len(),1);
  let v=&effect.visuals[0];
  assert_eq!(v.sequence,"mgc_effect_round_knife");
  assert_eq!(v.birth,30);
  assert!(v.follow&&v.looped);
  assert_eq!(v.shift,[0.,20.]);assert_eq!(v.scale,[0.8,0.8]);assert_eq!(v.rate,0.8);
  assert!(shop_child_frame(model,0.599,30.).is_some());
  assert!(shop_child_frame(model,0.601,30.).is_none());
 }
 #[test]fn kunai_and_needles_try_on_keep_all_named_children_and_flight(){
  let aliases=shop_ranged_trial_items();
  let audit:serde_json::Value=serde_json::from_str(include_str!("../assets/data/shop_wind_kunai_node_audit.json")).unwrap();
  if let Some(key)=aliases.get("RANGED_KUNAI_OF_WIND").filter(|k|!shop_entry_specs()[*k].children.is_empty()){
   assert!(audit["preview_channel_mapping"].is_object());
   if audit["preview_channel_mapping"]["method"].as_str()==Some("independent_strip_topology"){
    assert_eq!(audit["strip_topology"]["all_split_consensus"].as_bool(),Some(true));
    assert_eq!(audit["strip_topology"]["flight_leave_one_out_stable"].as_bool(),Some(true));
   }
   assert_eq!(audit["deformable_geometry"]["status"].as_str(),Some("source_candidate"));
   if let Some(rows)=audit["strip_topology"]["channel_evidence"].as_array(){
    let candidates=audit["strip_topology"]["named_candidates"].as_array().unwrap();
    assert_eq!(rows.len(),candidates.len());
    for (row,source) in rows.iter().zip(candidates){
     assert_eq!(row["name"],source["name"]);
     let index=source["xml_channel"].as_u64().unwrap() as usize;
     let baseline=&audit["strip_topology"]["competing_orders"]["baseline"];
     assert_eq!(row["candidate"],baseline[index]);
     assert_eq!(row["native_verified"].as_bool(),Some(false));
     let agrees=["flight_even","flight_odd","start_even","start_odd"].iter().all(|key|source[*key]==source["flight_even"]);
     assert_eq!(row["split_agreement"].as_bool(),Some(agrees));
    }
   }
   let spec=&shop_entry_specs()[key];assert!(spec.try_on_end);
   assert_eq!(spec.children.len(),1);
   let child=&spec.children[0];
   assert_eq!(child.model,"ShopRangedWindDeformable");
   assert_eq!(child.birth,3);assert_eq!(child.flight_start,Some(28));
   assert_eq!(child.sample_mid_frames,Some(1));assert_eq!(child.points.len(),148);
   assert!(child.points.iter().all(|p|p.len()==69));
   assert!(shop_child_models().contains_key(&child.model));
   assert_ne!(child.points[28],child.points[40]);
   // Exercise the real preview renderer at every imported 60 Hz tick.
   let model=&shop_child_models()[&child.model];
   let flight=child.wind_flight.as_ref().expect("wind XYZ flight state");
   let raw_tracks:serde_json::Value=serde_json::from_str(include_str!("../assets/data/shop_wind_kunai_tracks.json")).unwrap();
   let source_flight:Vec<Vec<[f32;3]>>=serde_json::from_value(raw_tracks["KunaiOfWindFly"]["points"].clone()).unwrap();
   let source_start:Vec<Vec<[f32;3]>>=serde_json::from_value(raw_tracks["RangedKunaiOfWindWeapon"]["points"].clone()).unwrap();
   let mapping=&audit["preview_channel_mapping"];
   let names=mapping["names"].as_array().unwrap();
   let xml_names=audit["native_order_candidate"]["general_names"].as_array().unwrap();
   assert_eq!(names,xml_names);
   let channels:Vec<usize>=serde_json::from_value(mapping["indices"].clone()).unwrap();
   let mut sorted_channels=channels.clone();
   sorted_channels.sort_unstable();
   assert_eq!(sorted_channels,(0..names.len()).collect::<Vec<_>>());
   assert_eq!(flight.rows.len(),source_flight.len());
   assert_eq!(flight.previous.len(),names.len());
   assert!(flight.rows.iter().all(|row|row.len()==names.len()));
   assert_eq!(names[flight.anchor].as_str(),Some("Ranged-Node2_1"));
   let last_start=source_start.last().unwrap();
   for (node,&channel) in channels.iter().enumerate(){
    assert_eq!(flight.previous[node],last_start[channel],"start node {}",names[node]);
    for (frame,(actual,raw)) in flight.rows.iter().zip(&source_flight).enumerate(){
     assert_eq!(actual[node],raw[channel],"flight frame {frame}, node {}",names[node]);
    }
   }
   let moved=channels.iter().enumerate().filter(|&(node,channel)|node!=*channel).count();
   println!("RF_FITTING_INPUT_CHANNELS {}",serde_json::json!({
    "nodes":names.len(),"flight_frames":flight.rows.len(),
    "preview_method":mapping["method"],"channels_changed_from_xml":moved
   }));
   let start=child.flight_start.unwrap();
   let mut previous_state:Option<Vec<([f32;3],[f32;3])>>=None;
   for tick in start..child.points.len(){
    let state=shop_wind_flight_state(flight,tick-start).expect("wind dual state");
    assert_eq!(state.len(),69);
    let anchor=state[flight.anchor];
    for k in 0..3{assert!((anchor.0[k]-anchor.1[k]).abs()<0.002);}
    for (node,expected) in state.iter().zip(&child.points[tick]){
     for k in 0..2{assert!((node.0[k]-expected[k]).abs()<0.002,"wind projection tick {tick}");}
    }
    if let Some(old)=previous_state.as_ref(){
     let old_anchor=old[flight.anchor].0;
     for (prior,current) in old.iter().zip(&state){
      for k in 0..3{
       assert!(((current.1[k]-anchor.1[k])-(prior.0[k]-old_anchor[k])).abs()<0.004,
        "field40 must retain prior world-pose shape at tick {tick}");
      }
     }
    }
    previous_state=Some(state);
   }
   // Independently check the source trajectory and the shape of the named
   // strip mesh in body-relative coordinates. Translation alone must not
   // satisfy the deformation regression.
   let strip:Vec<usize>=names.iter().enumerate().filter_map(|(i,n)|
    n.as_str().unwrap().starts_with("MacroKunaiOfWindStrip-").then_some(i)).collect();
   assert_eq!(strip.len(),16);
   let geometry:serde_json::Value=serde_json::from_str(include_str!("../assets/data/shop_wind_kunai_deformable_geometry.json")).unwrap();
   let vertices=geometry["vertices"].as_array().unwrap();
   let mut strip_edges=std::collections::BTreeSet::new();
   for tri in geometry["triangles"].as_array().unwrap(){
    let tri=tri.as_array().unwrap();
    let node=|i:usize|{
     let weights=vertices[tri[i].as_u64().unwrap() as usize].as_array().unwrap();
     assert_eq!(weights.len(),1,"named source triangle must retain its node");
     let w=&weights[0];assert_eq!(w[1].as_f64(),Some(1.));
     w[0].as_u64().unwrap() as usize
    };
    for (a,b) in [(0,1),(1,2),(2,0)]{
     let (a,b)=(node(a),node(b));
     if a!=b&&strip.contains(&a)&&strip.contains(&b){strip_edges.insert((a.min(b),a.max(b)));}
    }
   }
   assert!(!strip_edges.is_empty(),"source mesh must retain internal strip edges");
   let period=source_flight.len()*flight.mid_frames;
   let anchor_channel=channels[flight.anchor];
   let first=source_flight[0][anchor_channel];
   let last=source_flight.last().unwrap()[anchor_channel];
   let mut base_lengths=std::collections::BTreeMap::new();
   let mut maximum_edge_change=std::collections::BTreeMap::<(usize,usize),f32>::new();
   let mut maximum_local_move=vec![0f32;strip.len()];
   let mut base_local=vec![[0f32;3];strip.len()];
   for tick in 0..child.points.len()-start{
    let state=shop_wind_flight_state(flight,tick).expect("wind fixed tick");
    let local=tick%period;let i=local/flight.mid_frames;
    let j=(i+1).min(source_flight.len()-1);
    let alpha=(local%flight.mid_frames) as f32/flight.mid_frames as f32;
    let sample=|n:usize|-> [f32;3]{
     let a=source_flight[i][channels[n]];let b=source_flight[j][channels[n]];
     std::array::from_fn(|k|a[k]+(b[k]-a[k])*alpha)
    };
    let raw_anchor=sample(flight.anchor);
    let body=state[flight.anchor].0;
    for k in 0..3{
     let expected=flight.origin[k]+raw_anchor[k]-first[k]
      +(last[k]-first[k])*(tick/period) as f32+flight.velocity[k]*0.5*tick as f32;
     assert!((body[k]-expected).abs()<0.004,"wind trajectory tick {tick}, axis {k}");
    }
    for (slot,&n) in strip.iter().enumerate(){
     let raw=sample(n);
     let relative:[f32;3]=std::array::from_fn(|k|state[n].0[k]-body[k]);
     for k in 0..3{
      assert!((relative[k]-(raw[k]-raw_anchor[k])).abs()<0.004,
       "strip {} tick {tick} axis {k}",names[n]);
      if tick==0{base_local[slot][k]=relative[k];}
      maximum_local_move[slot]=maximum_local_move[slot].max((relative[k]-base_local[slot][k]).abs());
     }
    }
    for &(a,b) in &strip_edges{
     let distance=|x:[f32;3],y:[f32;3]|->f32{
      (0..3).map(|k|(x[k]-y[k]).powi(2)).sum::<f32>().sqrt()
     };
     let expected=distance(sample(a),sample(b));
     let actual=distance(state[a].0,state[b].0);
     assert!((actual-expected).abs()<0.008,"strip edge {a}-{b} tick {tick}");
     let baseline=*base_lengths.entry((a,b)).or_insert(actual);
     let change=maximum_edge_change.entry((a,b)).or_insert(0.);
     *change=(*change).max((actual-baseline).abs());
    }
   }
   assert!(maximum_local_move.iter().any(|&v|v>0.008),"strip must move relative to body");
   assert!(maximum_edge_change.values().any(|&v|v>0.008),"strip shape must change independently of rigid motion");
   println!("RF_WIND_STRIP_TICKS {}",serde_json::json!({
    "flight_ticks":child.points.len()-start,"strip_nodes":strip.len(),
    "strip_edges":strip_edges.len(),"node_relative_max":strip.iter().zip(&maximum_local_move)
      .map(|(&n,&v)|(names[n].as_str().unwrap(),v)).collect::<std::collections::BTreeMap<_,_>>(),
    "deforming_edges":maximum_edge_change.values().filter(|&&v|v>0.008).count(),
    "max_edge_length_change":maximum_edge_change.values().copied().fold(0f32,f32::max)
   }));
   let mut previous:Option<Vec<[f32;3]>>=None;
   let mut changed=false;
   for tick in 0..child.points.len(){
    let seconds=child.birth as f32/30.+(tick as f32+0.001)/60.;
    let frame=shop_child_frame(child,seconds,30.).expect("wind sample");
    assert_eq!(frame.points.len(),69);
    let mut out=Vec::new();model.append(&frame,&mut out);
    assert!(!out.is_empty()&&out.iter().flatten().all(|v|v.is_finite()),"wind tick {tick}");
    if let Some(old)=previous.as_ref(){
     assert_eq!(out.len(),old.len(),"wind topology at {tick}");
     if tick>=28&&old!=&out{changed=true;}
    }
    previous=Some(out);
   }
   assert!(changed,"deforming mesh must move during flight");
  }else{
   assert!(audit["preview_channel_mapping"].is_null()||audit["deformable_geometry"]["status"].as_str()!=Some("source_candidate"));
  }
  for (id,count,birth) in [("RANGED_KUNAI",1,3),("RANGED_NEEDLE",3,5)]{
   let spec=&shop_entry_specs()[&aliases[id]];
   assert!(spec.try_on_end);
   assert_eq!(spec.children.len(),count);
   for c in &spec.children{
    assert_eq!(c.birth,birth);assert_eq!(c.sample_mid_frames,Some(1));
    assert!(shop_child_models().contains_key(&c.model));
    let start=c.flight_start.unwrap();
    assert!(start>0&&start+1<c.points.len());
    assert!(c.points[start+1][1][0]>c.points[start][1][0]);
    assert!(shop_child_frame(c,(birth as f32-0.1)/30.,30.).is_none());
    assert!(shop_child_frame(c,birth as f32/30.+0.001,30.).is_some());
   }
  }
 }
 #[test]fn unlocked_ranged_aliases_have_valid_source_parent(){
   let mut db:crate::assets::ClipDb=serde_json::from_str(include_str!("../assets/fight/clips.json")).unwrap();
   equipment::add_clips(&mut db);
   for (id,key) in shop_ranged_trial_items(){
    let spec=&shop_entry_specs()[key];
    assert!(spec.try_on_end,"{id}");
    let clip=&db.clips[&spec.clip];
    assert!(FrameWindow{first:spec.first_frame-1,end:spec.end_frame}.valid(clip),"{id}");
   }
  }
  #[test]fn recovered_light_and_heavy_trials_render_selected_source_geometry(){
    let status:serde_json::Value=serde_json::from_str(include_str!("../assets/data/shop_ranged_trial_child_status.json")).unwrap();
    let inventory:serde_json::Value=serde_json::from_str(include_str!("../assets/data/shop_ranged_inventory.json")).unwrap();
    let raw_specs:serde_json::Value=serde_json::from_str(include_str!("../assets/data/shop_entry_ranges.json")).unwrap();
    let aliases=shop_ranged_trial_items();
    let mut rendered=0usize;let mut pending=0usize;
    for (id,row) in status.as_object().unwrap(){
     match row["status"].as_str().unwrap(){
      "source_flight"=>{
       let key=&aliases[id];let spec=&shop_entry_specs()[key];assert!(spec.try_on_end);
       assert_eq!(spec.children.len(),1,"{id}");
       let c=&spec.children[0];let source=&raw_specs[key.as_str()]["children"][0];
       if id=="RANGED_BEAST_AXES"{assert_eq!(c.model,"ShopRangedBeastAxesDeformable");}
       else{assert_eq!(c.model,format!("ShopRanged:{}",inventory[id.as_str()]["model"].as_str().unwrap()));}
       assert_eq!(source["source_move"],row["source_move"]);
       assert_eq!(source["stages"][1]["move"],row["flight_move"]);
       let subtype=inventory[id.as_str()]["subtype"].as_str().unwrap();
       assert_eq!(row["subtype"].as_str(),Some(subtype));
       let expected=match subtype{"Shuriken"=>"ShurikenFly","Chakram"=>"ChakramFly","Skull"=>"SkullFly",_=>panic!("unsupported recovered subtype {subtype}")};
       assert_eq!(row["flight_move"].as_str(),Some(expected),"{id} original subtype lock");
       assert_eq!(c.sample_mid_frames,Some(1));
       let start=c.flight_start.unwrap();
       assert_eq!(Some(start as u64),row["flight_start"].as_u64());
       assert!(start>0&&c.points.len()-start==120,"{id}");
       assert_eq!(c.points.len() as u64,row["samples"].as_u64().unwrap());
       assert!(shop_child_frame(c,(c.birth as f32-0.01)/30.,30.).is_none());
       let model=&shop_child_models()[&c.model];let mut count=None;
       for i in 0..c.points.len(){
        let t=c.birth as f32/30.+(i as f32+0.001)/60.;
        let frame=shop_child_frame(c,t,30.).expect("source projectile sample");
        assert_eq!(frame.points.len(),if id=="RANGED_BEAST_AXES"{14}else{4},"{id}");
        let mut out=Vec::new();model.append(&frame,&mut out);
        assert!(!out.is_empty()&&out.iter().flatten().all(|v|v.is_finite()),"{id} tick {i}");
        if let Some(n)=count{assert_eq!(out.len(),n,"{id} topology");}else{count=Some(out.len());}
       }
       rendered+=1;
      },
      "parent_only"=>{assert!(row["reason"].is_string());assert!(shop_entry_specs()[&aliases[id]].children.is_empty());pending+=1;},
      "missing_parent"=>{assert!(!aliases.contains_key(id));pending+=1;},
      other=>panic!("unknown ranged coverage state {other}"),
     }
    }
    eprintln!("RF_SHOP_RANGED_TRIAL_RENDERED {rendered} pending {pending}");
   }
   #[test]fn ordinary_blaster_try_on_uses_two_distinct_authored_children(){
  let aliases=shop_ranged_trial_items();
  if let Some(key)=aliases.get("RANGED_BLASTER_ROGUESFORTUNE_25"){assert!(shop_entry_specs()[key].children.is_empty());}
  for id in ["RANGED_BLASTER","RANGED_KALI"]{
   let spec=&shop_entry_specs()[&aliases[id]];
   assert!(spec.try_on_end);
   assert_eq!(spec.children.len(),2);
   let gun=&spec.children[0];let shot=&spec.children[1];
   assert_eq!((gun.birth,shot.birth),(1,18));
   assert_eq!(gun.points.len(),43);assert_eq!(shot.points.len(),26);
   assert!(shop_child_models().contains_key(&gun.model));
   assert_eq!(gun.visuals[0].sequence,"mgc_tonfa_guns_start");
   assert_eq!(gun.visuals[0].birth,15);
   assert_eq!(shot.visuals[0].sequence,"mgc_tonfa_guns_middle");
   assert_eq!(shot.visuals[0].birth,1);
   assert!(shot.visuals[0].looped&&shot.visuals[0].follow);
  }
 }
 #[test]fn ranged_pending_routes_preserve_exact_original_creation_frames(){
  let rows:serde_json::Value=serde_json::from_str(include_str!("../assets/data/shop_ranged_pending_routes.json")).unwrap();
  for (name,expected) in [
   ("ShopRangedKunaiPlayer",vec![(6,"")]),
   ("ShopRangedTryOnKunaiPlayer",vec![(4,"")]),
   ("ShopRangedTryOnNeedlesPlayer",vec![(6,"NeedleUp"),(6,"NeedleMiddle"),(6,"NeedleDown")]),
   ("ShopRangedTryOnCircularSawPlayer",vec![(4,"CircularSawModel"),(4,"CircularSawEffect")]),
   ("ShopRangedTryOnBlaster",vec![(4,"Blaster"),(21,"BlasterEffect")])
  ]{
   let variants=rows[name].as_array().expect("original shop ranged parent");
   assert!(variants.iter().any(|r|{
    let Some(creates)=r["creates"].as_array() else{return false};
    creates.iter().map(|a|(a["attributes"]["Frame"].as_str().and_then(|v|v.parse::<u32>().ok()).unwrap_or(0),a["attributes"]["Name"].as_str().unwrap_or(""))).collect::<Vec<_>>()==expected
   }),"{name}: source CreatePlayer mismatch");
  }
  for (id,key) in shop_ranged_entry_items(){
   assert!(!key.starts_with("trial:"),"unverified trial must not activate: {id}");
  }
 }
 #[test]fn beast_axes_enqueue_and_animation_alignment_remain_separate(){
  let local=vec![([1.,2.,3.],[9.,8.,7.]);8];
  let epsilon=SHOP_BEAST_AXES_ENQUEUE_EPSILON;
  assert_eq!(epsilon.to_bits(),0x2edbe6ff);
  let below=f32::from_bits(epsilon.to_bits()-1);
  let above=f32::from_bits(epsilon.to_bits()+1);
  let shifted=shop_beast_axes_enqueue_shift(&local,[4.,5.,6.],-1).unwrap();
  assert_eq!(shifted,vec![([-3.,7.,9.],[1.,2.,3.]);8]);
  for x in [0.,below,epsilon,-epsilon]{
   assert_eq!(shop_beast_axes_enqueue_shift(&local,[x,0.,0.],-1).unwrap(),local);
  }
  // At tiny nonzero shifts the position may round back to its original
  // value, but field40 reset must distinguish the taken branch.
  for x in [above,-above]{
   let moved=shop_beast_axes_enqueue_shift(&local,[x,0.,0.],1).unwrap();
   assert!(moved.iter().all(|n|n.1==[1.,2.,3.]));
  }
  assert_eq!(shop_beast_axes_enqueue_shift(&local,[epsilon*0.5,-epsilon*0.5,0.],1).unwrap(),local);
  assert!(shop_beast_axes_enqueue_shift(&local,[epsilon*0.5,-epsilon*0.5,epsilon*0.5],1).unwrap().iter().all(|n|n.1==[1.,2.,3.]));
  assert!(shop_beast_axes_enqueue_shift(&local,[f32::NAN,0.,0.],1).is_none());
  assert!(shop_beast_axes_enqueue_shift(&local[..7],[1.,0.,0.],1).is_none());
  let mut frames=vec![vec![Vec3::new(1.,2.,3.);4];5];
  let difference=shop_beast_axes_animation_alignment(&mut frames,Vec3::new(11.,22.,33.),true).unwrap();
  assert_eq!(difference,Vec3::new(11.,22.,33.));
  assert_eq!(frames[0],vec![Vec3::new(1.,2.,3.);4]);
  assert_eq!(frames[1],frames[0]);
  assert_eq!(frames[2],vec![Vec3::new(12.,2.,36.);4]);
  assert_eq!(frames[4],frames[2]);
  let mut unseeded=vec![vec![Vec3::ZERO;4];3];
  shop_beast_axes_animation_alignment(&mut unseeded,Vec3::ONE,false).unwrap();
  assert_eq!(unseeded,vec![vec![Vec3::new(1.,0.,1.);4];3]);
  let original=frames.clone();
  assert!(shop_beast_axes_animation_alignment(&mut frames,Vec3::splat(f32::NAN),false).is_none());
  assert_eq!(frames,original);
 }
 #[test]fn beast_axes_recenter_preserves_independent_pivot_fields(){
  let pivot=([2.,-3.,5.],[-7.,11.,13.]);
  let target=[20.,30.,-40.];
  let mut fields=vec![([4.,1.,-2.],[8.,-6.,15.]);8];
  fields[0]=pivot;
  let next=shop_beast_axes_recenter_fields(&fields,pivot,target).unwrap();
  assert_eq!(next[0],(target,target));
  assert_eq!(next[1],([22.,34.,-47.],[35.,13.,-38.]));
  // The target may be zero: it is not an implicit missing-value sentinel.
  assert_eq!(shop_beast_axes_recenter_fields(&fields,pivot,[0.;3]).unwrap()[0],([0.;3],[0.;3]));
  assert!(shop_beast_axes_recenter_fields(&fields[..7],pivot,target).is_none());
  assert!(shop_beast_axes_recenter_fields(&fields,pivot,[f32::NAN,0.,0.]).is_none());
  assert!(shop_beast_axes_recenter_fields(&fields,([f32::INFINITY,0.,0.],pivot.1),target).is_none());
  assert!(shop_beast_axes_recenter_fields(&fields,([-f32::MAX,0.,0.],pivot.1),[f32::MAX,0.,0.]).is_none());
  assert_eq!(fields[0],pivot);
 }
 #[test]fn beast_axes_recenter_full_model_keeps_rigid_and_physical_channels_together(){
  let src:serde_json::Value=serde_json::from_str(include_str!("../assets/data/shop_beast_axes_preview_input.json")).unwrap();
  let mut fields=BTreeMap::new();
  for name in src["rig_order"].as_array().unwrap().iter().map(|n|n.as_str().unwrap()).chain(src["constructor_local_seeds"].as_object().unwrap().keys().map(String::as_str)){
   fields.insert(name.to_owned(),([4.,1.,-2.],[8.,-6.,15.]));
  }
  assert_eq!(fields.len(),12);
  let pivot=([2.,-3.,5.],[-7.,11.,13.]);
  let target=[20.,30.,-40.];
  fields.insert("Ranged-Node2_1".into(),pivot);
  let next=beast_axes_recenter_complete_model(&fields,pivot,target).unwrap();
  assert_eq!(next["Ranged-Node2_1"],(target,target));
  assert_eq!(next["Ranged-Node1_1"],next["BEAST_AXES-Node8"]);
  assert_eq!(next["BEAST_AXES-Node8"],([22.,34.,-47.],[35.,13.,-38.]));
  assert_eq!(fields["Ranged-Node2_1"],pivot);
  assert!(beast_axes_recenter_complete_model(&fields,pivot,[f32::NAN,0.,0.]).is_none());
  fields.remove("BEAST_AXES-Node8");
  assert!(beast_axes_recenter_complete_model(&fields,pivot,target).is_none());
  fields.insert("unknown".into(),pivot);
  assert!(beast_axes_recenter_complete_model(&fields,pivot,target).is_none());
 }
 #[test]fn beast_axes_missing_native_pivot_does_not_translate_model(){
  let src:serde_json::Value=serde_json::from_str(include_str!("../assets/data/shop_beast_axes_preview_input.json")).unwrap();
  let mut fields=shop_beast_axes_physical_fields([0.;3],[0.;3],1).unwrap();
  for name in src["rig_order"].as_array().unwrap(){
   fields.insert(name.as_str().unwrap().to_owned(),([1.,2.,3.],[4.,5.,6.]));
  }
  assert!(!fields.contains_key("NPivot"));
  assert_eq!(beast_axes_recenter_by_pivot_lookup(&fields,None,[-100.;3]).unwrap(),fields);
  let pivot=fields["Ranged-Node1_1"];
  assert_eq!(beast_axes_recenter_by_pivot_lookup(&fields,Some(pivot),[-100.;3]).unwrap()["Ranged-Node1_1"],([-100.;3],[-100.;3]));
  fields.remove("BEAST_AXES-Node8");
  assert!(beast_axes_recenter_by_pivot_lookup(&fields,None,[-100.;3]).is_none());
 }
 #[test]fn beast_axes_native_pivot_fallback_uses_list_order_not_sorted_names(){
  let src:serde_json::Value=serde_json::from_str(include_str!("../assets/data/shop_beast_axes_preview_input.json")).unwrap();
  let order:Vec<String>=serde_json::from_value(src["native_model_composition"]["xml_append_order"].clone()).unwrap();
  let mut fields=shop_beast_axes_physical_fields([0.;3],[0.;3],1).unwrap();
  for name in src["rig_order"].as_array().unwrap(){
   fields.insert(name.as_str().unwrap().to_owned(),([1.,2.,3.],[4.,5.,6.]));
  }
  assert_eq!(order.len(),12);
  assert_ne!(fields.keys().next().unwrap(),&order[0]);
  assert_eq!(beast_axes_select_native_pivot(&fields,&order,"NPivot",None),Some(Some("Ranged-Node1_1")));
  assert_eq!(beast_axes_select_native_pivot(&fields,&order,"NPivot",Some("BEAST_AXES-Node8")),Some(Some("BEAST_AXES-Node8")));
  assert_eq!(beast_axes_select_native_pivot(&fields,&order,"Ranged-Node2_1",None),Some(Some("Ranged-Node2_1")));
  assert_eq!(beast_axes_select_native_pivot(&fields,&order,"Ranged-Node2_1",Some("BEAST_AXES-Node8")),Some(Some("BEAST_AXES-Node8")));
  assert!(beast_axes_select_native_pivot(&fields,&order[..11],"NPivot",None).is_none());
  let mut duplicate=order.clone();duplicate[0]=duplicate[1].clone();
  assert!(beast_axes_select_native_pivot(&fields,&duplicate,"NPivot",None).is_none());
  assert_eq!(beast_axes_select_native_pivot(&BTreeMap::new(),&[],"NPivot",None),Some(None));
  let name=beast_axes_select_native_pivot(&fields,&order,"NPivot",None).unwrap().unwrap();
  let centered=beast_axes_recenter_by_pivot_lookup(&fields,fields.get(name).copied(),[-100.;3]).unwrap();
  assert_eq!(centered[name],([-100.;3],[-100.;3]));
  assert_eq!(beast_axes_recenter_from_native_inputs(&fields,&order,"NPivot",None,[-100.;3]).unwrap(),centered);
  let cached="BEAST_AXES-Node8";
  let centered_cached=beast_axes_recenter_from_native_inputs(&fields,&order,"NPivot",Some(cached),[10.,20.,30.]).unwrap();
  assert_eq!(centered_cached[cached],([10.,20.,30.],[10.,20.,30.]));
  assert!(beast_axes_recenter_from_native_inputs(&fields,&order,"NPivot",Some("absent"),[0.;3]).is_none());
  assert!(beast_axes_recenter_from_native_inputs(&fields,&order,"NPivot",None,[f32::NAN;3]).is_none());
  assert!(beast_axes_recenter_from_native_inputs(&fields,&order[..11],"NPivot",None,[0.;3]).is_none());
 }
 #[test]fn beast_axes_native_offset_and_frame_writer_preserve_distinct_fields(){
  let mut offset=[0.;3];
  for _ in 0..60{offset=beast_axes_frame_offset_tick(offset,[2.,-4.,6.],0.5).unwrap();}
  assert_eq!(offset,[60.,-120.,180.]);
  assert_eq!(beast_axes_frame_offset_tick(offset,[1.,2.,3.],1.).unwrap(),[61.,-118.,183.]);
  assert!(beast_axes_frame_offset_tick(offset,[1.,2.,3.],f32::NAN).is_none());
  assert!(beast_axes_frame_offset_tick([f32::MAX;3],[f32::MAX;3],1.).is_none());
  let fields=([1.,2.,3.],[4.,5.,6.]);
  for m in [false,true]{for a in [false,true]{
   let (next,written)=beast_axes_native_frame_write(fields,[10.,20.,30.],[3.,-4.,5.],m,a).unwrap();
   if m&&a{assert_eq!(next,fields);assert!(!written);}
   else{assert_eq!(next,([13.,16.,35.],fields.0));assert!(written);}
  }}
  assert!(beast_axes_native_frame_write(fields,[f32::NAN;3],offset,false,false).is_none());
  let src:serde_json::Value=serde_json::from_str(include_str!("../assets/data/shop_beast_axes_preview_input.json")).unwrap();
  let velocity:[f32;3]=serde_json::from_value(src["velocity_source"]["effective"]["velocity"].clone()).unwrap();
  let acceleration:[f32;3]=serde_json::from_value(src["velocity_source"]["effective"]["acceleration"].clone()).unwrap();
  assert_eq!(velocity,[0.;3]);assert_eq!(acceleration,[0.;3]);
  let mut initial_offset=[0.;3];
  if let Some(entry)=src.get("native_frame_entry"){
   assert_eq!(entry["named_model_shift"].as_bool(),Some(false));
   assert_eq!(entry["parent_alignment_field"].as_u64(),Some(0xf0));
   initial_offset=serde_json::from_value(entry["initial_offset"].clone()).unwrap();
   assert_eq!(initial_offset,[0.;3]);
   assert_eq!(entry["initial_sample_cursor"].as_i64(),Some(i64::from(i32::MAX)));
   assert_eq!(entry["rebuilt_sample_cursor"].as_i64(),Some(0));
  }
  // Use the verified source's zero motion with all three frame schedules.
  // This is a fixed-clock accumulator test, not a live birth pose proof.
  for fps in [30usize,60,120]{
   let mut offset=initial_offset;let mut tick=0;
   for frame in 1..=fps{
    while tick<frame*60/fps{offset=beast_axes_frame_offset_tick(offset,velocity,0.5).unwrap();tick+=1;}
   }
   assert_eq!(tick,60);assert_eq!(offset,[0.;3]);
  }
 }
 #[test]fn beast_axes_complete_source_mesh_uses_all_fourteen_channels(){
  let audit:serde_json::Value=serde_json::from_str(include_str!("../assets/data/shop_ranged_axe_geometry_audit.json")).unwrap();
  let src:serde_json::Value=serde_json::from_str(include_str!("../assets/data/shop_beast_axes_preview_input.json")).unwrap();
  assert_eq!(audit["RANGED_BEAST_AXES"]["deformable_candidate"]["figures"].as_u64(),Some(214));
  assert_eq!(src["runtime_seed_verified"].as_bool(),Some(false));
  assert_eq!(src["velocity_source"]["leaf"],serde_json::Value::Null);
  assert_eq!(src["velocity_source"]["templates"],serde_json::json!(["RangedMissile","SoundStrike"]));
  assert_eq!(src["enqueue_shift_verified"].as_bool(),Some(true));
  for key in ["effective","parent_effective"]{
   let v=&src["velocity_source"][key];
   let velocity:[f32;3]=serde_json::from_value(v["velocity"].clone()).unwrap();
   let acceleration:[f32;3]=serde_json::from_value(v["acceleration"].clone()).unwrap();
   assert_eq!(velocity,[0.;3]);assert_eq!(acceleration,[0.;3]);
   let distinct=vec![([1.,2.,3.],[4.,5.,6.]);8];
   assert_eq!(shop_beast_axes_enqueue_shift(&distinct,velocity,1).unwrap(),distinct);
   assert_eq!(shop_beast_axes_enqueue_shift(&distinct,velocity,-1).unwrap(),distinct);
  }
  let split=&audit["RANGED_BEAST_AXES"]["edge_split"];
  assert_eq!((split["rigid"].as_u64(),split["cloth"].as_u64(),split["total"].as_u64()),(Some(2),Some(99),Some(101)));
  assert_eq!(split["unique_render_edges"].as_u64(),Some(100));
  let constraints=audit["RANGED_BEAST_AXES"]["rigid_constraints"].as_array().unwrap();
  assert_eq!(constraints.len(),2);
  assert_eq!(constraints[0]["name"],constraints[1]["name"]);
  for key in ["Node1","Node2","Length"]{assert_eq!(constraints[0]["attributes"][key],constraints[1]["attributes"][key]);}
  assert_ne!(constraints[0]["attributes"]["Force"],constraints[1]["attributes"]["Force"]);
  let seeds=src["constructor_local_seeds"].as_object().unwrap();
  assert_eq!(seeds.len(),8);
  let graph=&audit["RANGED_BEAST_AXES"]["cloth_graph"]["nodes"];
  if let Some(flags)=src.get("native_skip_source"){
   assert_eq!(flags["model_3c_reset"].as_bool(),Some(false));
   assert_eq!(flags["live_flags_verified"].as_bool(),Some(false));
   assert_eq!(flags["a9_literal_slot"].as_u64(),Some(0x40b4e88));
   let attr=flags["a9_attribute"].as_str().unwrap();
   assert!(!attr.is_empty());
   let rows=flags["nodes"].as_object().unwrap();
   assert_eq!(rows.len(),8);
   for (name,row) in rows{
    assert!(seeds.contains_key(name));
    let raw=graph[name.as_str()].get(attr).and_then(|v|v.as_str());
    assert_eq!(row["raw"].as_str(),raw);
    let expected=match raw{None|Some("0")=>Some(false),Some("1")=>Some(true),_=>None};
    assert_eq!(row["initial_a9"].as_bool(),expected);
   }
  }
  for (name,seed) in seeds{
   let field: [f32;3]=serde_json::from_value(seed["field38"].clone()).unwrap();
   let prev: [f32;3]=serde_json::from_value(seed["field40"].clone()).unwrap();
   let n=&graph[name.as_str()];
   let parse=|k:&str|n[k].as_str().unwrap().parse::<f32>().unwrap();
   assert_eq!(field,[parse("X"),-parse("Y"),parse("Z")]);assert_eq!(field,prev);
  }
  let local:Vec<([f32;3],[f32;3])>=src["local_order"].as_array().unwrap().iter().filter_map(|name|{
   let seed=seeds.get(name.as_str()?)?;
   Some((serde_json::from_value(seed["field38"].clone()).unwrap(),serde_json::from_value(seed["field40"].clone()).unwrap()))
  }).collect();
  // Explicit fixture offsets exercise the recovered dual-field operation,
  // not the still-unresolved native birth transform.
  let d38=[10.,-5.,2.];let d40=[-2.,7.,3.];
  let world=shop_beast_axes_world_seeds(&local,d38,d40).unwrap();
  for ((a,b),(x,y)) in local.iter().zip(&world){
   for k in 0..3{assert_eq!(x[k],a[k]+d38[k]);assert_eq!(y[k],b[k]+d40[k]);}
  }
  let named=shop_beast_axes_physical_fields(d38,d40,1).unwrap();
  assert_eq!(named.len(),8);
  assert_eq!(named,shop_beast_axes_physical_fields(d38,d40,-1).unwrap());
  for (name,(a,b)) in &named{
   let seed=&seeds[name];
   let x:[f32;3]=serde_json::from_value(seed["field38"].clone()).unwrap();
   let y:[f32;3]=serde_json::from_value(seed["field40"].clone()).unwrap();
   for k in 0..3{assert_eq!(a[k],x[k]+d38[k]);assert_eq!(b[k],y[k]+d40[k]);}
  }
  assert!(shop_beast_axes_physical_fields(d38,d40,0).is_none());
  assert!(shop_beast_axes_physical_fields([f32::NAN,0.,0.],d40,1).is_none());
  assert!(shop_beast_axes_world_seeds(&local[..7],d38,d40).is_none());
  assert!(shop_beast_axes_world_seeds(&local,[f32::NAN,0.,0.],d40).is_none());
  // Native entry buffer reads both position fields; with identical
  // constructor fields it produces identical transition samples.
  let mesh=&shop_child_models()["ShopRangedBeastAxesDeformable"];
  let rest:Vec<[f32;3]>=serde_json::from_value(src["rest_xyz"].clone()).unwrap();
  let mut fields:Vec<_>=rest.iter().map(|p|(*p,*p)).collect();
  let (a,b)=shop_beast_axes_transition_seeds(&fields,2).unwrap();
  assert_eq!(a,rest);assert_eq!(b,rest);
  fields[13].1[0]-=2.;
  let (a,b)=shop_beast_axes_transition_seeds(&fields,2).unwrap();
  assert_eq!(a[13],fields[13].1);assert_eq!(b[13][0],fields[13].0[0]+(fields[13].0[0]-fields[13].1[0]));
  assert_eq!(&a[..13],&rest[..13]);assert_eq!(&b[..13],&rest[..13]);
  assert!(shop_beast_axes_transition_seeds(&fields[..13],2).is_none());
  assert!(shop_beast_axes_transition_seeds(&fields,u32::MAX).is_none());
  assert_eq!(rest.len(),14);
  let rigid:[[f32;3];4]=rest[..4].try_into().unwrap();
  let frame=shop_beast_axes_mesh_frame(&rigid,&rest[4..]).unwrap();
  let mut original=Vec::new();mesh.append(&frame,&mut original);
  assert!(!original.is_empty()&&original.iter().flatten().all(|v|v.is_finite()));
  let mut deformed=rest[4..].to_vec();
  for p in &mut deformed[2..]{p[1]+=5.;}
  let changed_frame=shop_beast_axes_mesh_frame(&rigid,&deformed).unwrap();
  let mut changed=Vec::new();mesh.append(&changed_frame,&mut changed);
  assert_eq!(original.len(),changed.len());assert_ne!(original,changed);
  assert!(shop_beast_axes_mesh_frame(&rigid,&rest[4..13]).is_none());
  let raw:Vec<[[f32;3];4]>=serde_json::from_value(src["rig_track_xyz"].clone()).unwrap();
  let root:Vec<f32>=serde_json::from_value(src["parent_root_x"].clone()).unwrap();
  assert!(!raw.is_empty());assert_eq!(raw.len(),root.len());
  assert!(raw.iter().flatten().flatten().chain(root.iter()).all(|v|v.is_finite()));
  assert_eq!(src["authored_channels"].as_u64(),Some(raw[0].len() as u64));
  // Render-adapter regression with explicit rest-position fixtures, NOT
  // the live solver. Compare every shared 60 Hz tick across render rates.
  let reference:Vec<_>=(0..60).map(|tick|{
   let i=(tick/2).min(raw.len()-1);
   beast_axes_render_vertices(&raw[i],&rest[4..],root[i]).unwrap()
  }).collect();
  for fps in [30usize,60,120]{
   let mut tick=0;
   for frame in 1..=fps{
    while tick<frame*60/fps{
     let i=(tick/2).min(raw.len()-1);
     let vertices=beast_axes_render_vertices(&raw[i],&rest[4..],root[i]).unwrap();
     assert_eq!(vertices.len(),214*3);
     assert_eq!(vertices,reference[tick]);
     tick+=1;
    }
   }
   assert_eq!(tick,60);
  }
  let rig_names=src["rig_order"].as_array().unwrap();
  assert_eq!(rig_names.len(),raw[0].len());
  assert!(rig_names.iter().all(|n|!seeds.contains_key(n.as_str().unwrap())));
  // The shuriken alias uses the same light child trajectory. Verify the
  // four authored channels at birth through the ordinary preview sampler.
  let light_key=&shop_ranged_entry_items()["RANGED_SHURIKENS"];
  let child=&shop_entry_specs()[light_key].children[0];
  assert_eq!(child.birth,src["birth"].as_u64().unwrap() as usize);
  let frame=shop_child_frame(child,child.birth as f32/30.,30.).unwrap();
  let expected=raw[0].map(|p|[p[0]-root[0],p[1]]);
  assert_eq!(frame.points.as_slice(),expected.as_slice());
  if let Some(binding)=src.get("native_sample_binding"){
   assert_eq!(binding["row_count_source_field"].as_u64(),Some(0xb8));
   assert_eq!(binding["row_list_field"].as_u64(),Some(0x138));
   assert_eq!(binding["frame_cursor_field"].as_u64(),Some(0x140));
   assert_eq!(binding["combined_order_verified"].as_bool(),Some(false));
  }
  if let Some(composition)=src.get("native_model_composition"){
   let order=composition["xml_append_order"].as_array().unwrap();
   let physical_indices=composition["physical_xml_indices"].as_object().unwrap();
   assert_eq!(composition["animated_xml_prefix"],src["rig_order"]);
   assert_eq!(order.len(),rig_names.len()+seeds.len());
   assert_eq!(physical_indices.len(),seeds.len());
   for (index,node) in order.iter().enumerate().skip(rig_names.len()){
    let name=node.as_str().unwrap();
    assert!(seeds.contains_key(name));
    assert_eq!(physical_indices[name].as_u64(),Some(index as u64));
   }
  }
  assert_eq!(src["source_move"].as_str(),Some("ShopRangedLightWeapon"));
  assert_eq!(src["mid_frames"].as_u64(),Some(2));
  assert_eq!(src["source_align"],serde_json::json!({"Axis":"X|Z"}));
  assert_eq!(src["source_pivot"],serde_json::json!({"Object":"Animation"}));
  assert_eq!(src["source_position"],serde_json::json!({"Player":"Parent","Object":"Animation"}));
  assert_eq!(src["source_create_frame"].as_u64(),Some(6));
  // APK-backed source builds retain verified factory call provenance.
  // Never confuse the copied actor vector with initialized physics.
  if let Some(evidence)=src.get("native_factory_evidence"){
   assert_eq!(evidence["parent_vector_field"].as_u64(),Some(0x408));
   assert_eq!(evidence["vector_component_offsets"],serde_json::json!([16,20,24]));
   assert_eq!(evidence["edges"].as_array().unwrap().len(),8);
   assert_eq!(evidence["edges"][5],serde_json::json!([0x33a12b4_u32,0x33a1a44_u32]));
   assert_eq!(evidence["edges"][6],serde_json::json!([0x33a1a64_u32,0x2fa6690_u32]));
   assert_eq!(evidence["world_birth_verified"].as_bool(),Some(false));
   assert_eq!(evidence["vector_semantics_verified"].as_bool(),Some(false));
  }
  if let Some(reuse)=src.get("native_factory_reuse"){
   assert_eq!(reuse["actor_model_field"].as_u64(),Some(0x250));
   assert_eq!(reuse["solver_field"].as_u64(),Some(0x280));
   assert_eq!(reuse["animation_controller_field"].as_u64(),Some(0x290));
   assert_eq!(reuse["rebind_cleanup_releases_model"].as_bool(),Some(false));
   assert_eq!(reuse["world_pose_at_rebind_verified"].as_bool(),Some(false));
  }
  if let Some(config)=src.get("native_config_origin"){
   assert_eq!(config["config_construct_site"].as_u64(),Some(0x33a11d0));
   assert_eq!(config["config_assign_site"].as_u64(),Some(0x3399f78));
   let default=&config["constructor_default_target"];
   assert_eq!(default["bits"].as_u64(),Some(0xc2c80000));
   assert_eq!(serde_json::from_value::<[f32;3]>(default["xyz"].clone()).unwrap(),[-100.;3]);
   assert_eq!(default["store_site"].as_u64(),Some(0x316fed8));
   assert_eq!(default["runtime_override_verified"].as_bool(),Some(false));
   assert_eq!(config["pivot_name_origin"]["static_field"].as_u64(),Some(0x2f0));
   assert_eq!(config["pivot_name_origin"]["literal_verified"].as_bool(),Some(false));
   assert_eq!(config["pivot_name_origin"]["settings_key"].as_str(),Some("PivotNode"));
   assert_eq!(config["pivot_name_origin"]["default_name"].as_str(),Some("NPivot"));
   assert_eq!(config["pivot_name_origin"]["default_present_in_concrete_nodes"].as_bool(),Some(false));
   assert_eq!(config["pivot_name_origin"]["settings_override_verified"].as_bool(),Some(true));
   assert_eq!(config["pivot_name_origin"]["effective_name"].as_str(),Some("NPivot"));
   assert_eq!(config["pivot_name_origin"]["special_lookup_site"].as_u64(),Some(0x32b63b4));
   assert_eq!(config["pivot_name_origin"]["special_pivot_presence_verified"].as_bool(),Some(false));
   assert_eq!(config["pivot_name_origin"]["fallback_entry"].as_u64(),Some(0x32b8718));
   assert_eq!(config["pivot_name_origin"]["first_node_index"].as_u64(),Some(0));
   assert_eq!(config["pivot_name_origin"]["xml_first_node_candidate"].as_str(),Some("Ranged-Node1_1"));
   assert_eq!(config["pivot_name_origin"]["fallback_call_order_verified"].as_bool(),Some(true));
   assert_eq!(config["pivot_name_origin"]["named_lookup_entry"].as_u64(),Some(0x32b6354));
   assert_eq!(config["pivot_name_origin"]["named_result_overwrites_cache"].as_bool(),Some(true));
   assert_eq!(config["pivot_name_origin"]["special_alias_field"].as_u64(),Some(0x48));
   assert_eq!(config["pivot_name_origin"]["initializer_queries_alias"].as_bool(),Some(true));
   assert_eq!(config["constructor_invocation_verified"].as_bool(),Some(true));
   assert_eq!(config["rebind_target_load_site"].as_u64(),Some(0x33a4020));
   let target_path=&config["post_constructor_target_path"];
   assert_eq!(target_path["parent_copy_source_field"].as_u64(),Some(0x408));
   assert_eq!(target_path["parent_copy_setter"].as_u64(),Some(0x33a1a44));
   assert_eq!(target_path["item_apply_destination_offsets"],serde_json::json!([0x30,0x38,0x40]));
   assert_eq!(target_path["call_edges"].as_array().unwrap().len(),13);
   assert_eq!(target_path["live_override_verified"].as_bool(),Some(false));
   assert_eq!(target_path["parent_copy_receiver_field"].as_u64(),Some(0x408));
   assert_eq!(target_path["parent_copy_component_writer"].as_u64(),Some(0x2fa6690));
   assert_eq!(target_path["recursive_scalar_state_field"].as_u64(),Some(0x378));
   assert_eq!(target_path["rebind_call_sequence"],serde_json::json!([0x32b84a8,0x354ac04,0x32b5e74,0x32b8228,0x32b8354]));
   assert_eq!(config["pivot_name_origin"]["loader_selects_cached_pivot"].as_bool(),Some(true));
   let calls=config["pivot_name_origin"]["loader_finalization_calls"].as_array().unwrap();
   assert_eq!(calls[0],serde_json::json!([0x31ff138,0x32b8718]));
   assert_eq!(calls[4],serde_json::json!([0x31ff16c,0x32b70e8]));
   assert!(config["model_reuse_dispatch_site"].as_u64().unwrap()<config["parent_vector_copy_site"].as_u64().unwrap());
   assert!(config["new_model_dispatch_site"].as_u64().unwrap()<config["parent_vector_copy_site"].as_u64().unwrap());
   assert_eq!(config["parent_vector_is_initial_target_verified"].as_bool(),Some(false));
   assert_eq!(config["post_solver_copy_site"].as_u64(),Some(0x32b8400));
   assert_eq!(config["live_target_and_pivot_verified"].as_bool(),Some(false));
   let headers=config["model_headers"].as_object().unwrap();
   assert_eq!(headers.len(),2);
   assert_eq!(headers["mdl_skeleton_missile"]["concrete_nodes"],src["rig_order"]);
   for header in headers.values(){
    assert_eq!(header["sha256"].as_str().unwrap().len(),64);
    assert!(!header["root"].as_str().unwrap().is_empty());
   }
  }
  if let Some(rebind)=src.get("native_rebind_pose"){
   assert_eq!(rebind["config_field"].as_u64(),Some(0x148));
   assert_eq!(rebind["target_field"].as_u64(),Some(0x88));
   assert_eq!(rebind["default_pivot_name_field"].as_u64(),Some(0x48));
   assert_eq!(rebind["shift_site"].as_u64(),Some(0x33a0088));
   assert_eq!(rebind["solver_site"].as_u64(),Some(0x33a0098));
   assert_eq!(rebind["copy_previous_site"].as_u64(),Some(0x33a00cc));
   assert_eq!(rebind["live_target_and_pivot_verified"].as_bool(),Some(false));
  }
  assert_eq!(src["source_create_items"],serde_json::json!([{"Type":"Skeleton","Name":"SkeletonMissile"},{"CopyParentType":"Ranged","Type":"Weapon"}]));
  assert_eq!(src["source_parent_first"].as_u64(),Some(3));
  assert_eq!(src["source_parent_mid_frames"].as_u64(),Some(2));
  assert_eq!(src["birth"].as_u64(),Some(3));
  let root_xyz:Vec<[f32;3]>=serde_json::from_value(src["source_parent_root_xyz"].clone()).unwrap();
  let birth:[f32;3]=serde_json::from_value(src["source_parent_birth_root_xyz"].clone()).unwrap();
  assert_eq!(root_xyz.len(),raw.len());assert_eq!(birth,root_xyz[0]);
  assert!(root_xyz.iter().flatten().all(|v|v.is_finite()));
  assert!(root_xyz.iter().zip(&root).all(|(p,x)|p[0]==*x));
 }
 #[test]fn ranged_peaceful_uses_selected_model_and_original_child_track(){
  let items:BTreeMap<String,equipment::Item>=serde_json::from_str(include_str!("../assets/equipment/items.json")).unwrap();
  let aliases=shop_ranged_entry_items();
  for id in ["RANGED_SHURIKENS","RANGED_CHAKRAM","RANGED_HW15_SKULL"]{
   assert!(aliases.contains_key(id),"missing exact ranged entry {id}");
  }
  let audit:serde_json::Value=serde_json::from_str(include_str!("../assets/data/shop_ranged_axe_geometry_audit.json")).unwrap();
  for id in ["RANGED_BEAST_AXES","RANGED_SUPER_AXES"]{
   if id=="RANGED_BEAST_AXES"{
    assert!(aliases.contains_key(id),"complete mesh preview must be bound");
    assert_eq!(audit[id]["deformable_candidate"]["figures"].as_u64(),Some(214));
   }else{
    assert_eq!(aliases.contains_key(id),audit[id]["accepted"].as_bool().unwrap_or(false),"{id} geometry audit");
   }
  }
  let cloth:serde_json::Value=serde_json::from_str(include_str!("../assets/data/shop_ranged_cloth_graphs.json")).unwrap();
  let beast=&cloth["RANGED_BEAST_AXES"];
  assert_eq!(beast["nodes"].as_object().unwrap().len(),8);
  assert_eq!(beast["figures"].as_array().unwrap().len(),8);
  assert_eq!(beast["edges"].as_array().unwrap().len(),99);
  assert_eq!(beast["anchors"].as_object().unwrap().len(),2);
  assert_eq!(beast["runtime_bound"].as_bool(),Some(false));
  let binding=&beast["binding"];
  let order=binding["local_order"].as_array().unwrap();
  let rig=binding["rig_order"].as_array().unwrap();
  assert_eq!(order.len(),10);assert_eq!(rig.len(),4);
  assert_eq!(order.iter().map(|n|n.as_str().unwrap()).collect::<std::collections::BTreeSet<_>>().len(),10);
  assert_eq!(binding["native_order_verified"].as_bool(),Some(false));
  for (edge,index) in beast["edges"].as_array().unwrap().iter().zip(binding["edge_slots"].as_array().unwrap()){
   for (i,key) in ["Node1","Node2"].iter().enumerate(){
    let slot=index[i].as_u64().unwrap() as usize;
    assert_eq!(order[slot],edge["attributes"][*key]);
   }
  }
  assert_eq!(binding["edge_slots"].as_array().unwrap().len(),99);
  for (figure,index) in beast["figures"].as_array().unwrap().iter().zip(binding["figure_slots"].as_array().unwrap()){
   for (i,key) in ["Node1","Node2","Node3"].iter().enumerate(){
    assert_eq!(order[index[i].as_u64().unwrap() as usize],figure[*key]);
   }
  }
  assert_eq!(binding["figure_slots"].as_array().unwrap().len(),8);
  assert_eq!(binding["anchor_terms"].as_object().unwrap().len(),2);
  for (name,terms) in binding["anchor_terms"].as_object().unwrap(){
   let source=&beast["anchors"][name.as_str()];
   let terms=terms.as_array().unwrap();
   assert_eq!(terms.len(),source["NodesCount"].as_str().unwrap().parse::<usize>().unwrap());
   for (i,term) in terms.iter().enumerate(){
    assert_eq!(rig[term[0].as_u64().unwrap() as usize],source[format!("ChildNode{}",i+1).as_str()]);
    let weight=source[format!("LCC{}",i+1).as_str()].as_str().unwrap().parse::<f64>().unwrap();
    assert!((term[1].as_f64().unwrap()-weight).abs()<1e-12);
   }
  }
  // Other families are admitted only through the exact source route validator.
  for (id,key) in aliases{
   let item=&items[id];let spec=&shop_entry_specs()[key];
   assert!(!spec.try_on_end);
   assert_eq!(spec.children.len(),1);
   let child=&spec.children[0];
   if matches!(spec.clip.as_str(),"rf_shop_shop_ranged_light_player"|"rf_shop_shop_ranged_chakram_player"){assert_eq!(child.birth,3);}
   assert!(child.birth<spec.end_frame-spec.first_frame+1);
   let model=&shop_child_models()[&child.model];
   let inventory:serde_json::Value=serde_json::from_str(include_str!("../assets/data/shop_ranged_inventory.json")).unwrap();
   if id=="RANGED_BEAST_AXES"{assert_eq!(child.model,"ShopRangedBeastAxesDeformable");}
   else{assert_eq!(child.model,format!("ShopRanged:{}",inventory[id]["model"].as_str().unwrap()));}
   assert!(!child.points.is_empty());
   let mut actor=Actor::new(0.,1.,Weapon::Fists);actor.ranged_id=id.clone();
   assert_eq!(shop_selected_entry_key(Some("Ranged"),&actor),Some(key.as_str()));
   for i in 0..child.points.len(){
    let frame=shop_child_frame(child,(child.birth+i) as f32/30.+0.0001,30.).unwrap();
    let mut out=Vec::new();model.append(&frame,&mut out);
    assert!(!out.is_empty()&&out.iter().flatten().all(|v|v.is_finite()),"{id}");
   }
   assert!(item.renderable);
  }
  eprintln!("RF_SHOP_RANGED_ITEMS {}",aliases.len());
 }
 #[test]fn original_mine_replaces_legacy_held_sprite_for_entire_trial(){
  assert!(!shop_has_authored_mine(None));
  let audit:serde_json::Value=serde_json::from_str(include_str!("../assets/data/shop_mine_binding_audit.json")).unwrap();
  if audit["geometry_ready"].as_bool()!=Some(true){return;}
  assert!(shop_has_authored_mine(shop_entry_specs().get("trial:ranged:Mine")));
  assert!(shop_has_authored_mine(shop_entry_specs().get("ranged:Mine")));
  assert!(!shop_has_authored_mine(shop_entry_specs().get("trial:GiantSword")));
  let mut checked=0;
  for (key,spec) in shop_entry_specs(){
   if key!="trial:ranged:Mine"&&key!="ranged:Mine"{
    assert!(!shop_has_authored_mine(Some(spec)),"unexpected mine renderer for {key}");
    checked+=1;
   }
  }
  assert!(checked>0);
 }
 #[test]fn mine_trial_has_authored_throw_and_finite_child_lifetime(){
  let audit:serde_json::Value=serde_json::from_str(include_str!("../assets/data/shop_mine_binding_audit.json")).unwrap();
  if audit["geometry_ready"].as_bool()!=Some(true){return;}
  let spec=shop_entry_specs().get("trial:ranged:Mine").expect("original mine TryOn");
  assert!(spec.try_on_end);
  assert_eq!(spec.first_frame,1);
  assert_eq!(spec.end_frame,34);
  let child=spec.children.iter().find(|c|c.model=="ShopRangedMineWeapon").expect("original mine throw child");
  assert_eq!(child.birth,2);
  assert_eq!(child.points.len(),32);
  assert!(shop_child_frame(child,1./30.,30.).is_none());
  for i in 0..child.points.len(){
   let f=shop_child_frame(child,(child.birth+i) as f32/30.+0.0001,30.).unwrap();
   let mut verts=Vec::new();shop_child_models()[&child.model].append(&f,&mut verts);
   assert!(!verts.is_empty()&&verts.iter().flatten().all(|v|v.is_finite()));
  }
  assert!(shop_child_frame(child,34./30.+0.0001,30.).is_none());
  eprintln!("RF_SHOP_MINE_TRIAL_FRAMES {}",child.points.len());
 }
 #[test]fn himmelstein_final_uses_authored_reverse_jump_and_sound(){
  let audit:serde_json::Value=serde_json::from_str(include_str!("../assets/data/shop_payload_audit.json")).unwrap();
  assert!(audit["missing"].get("HimmelsteinFinal").is_none(),"original reverse_jump_away missing: {:?}",audit["missing"]["HimmelsteinFinal"]);
  let spec=shop_entry_specs().get("HimmelsteinFinal").expect("original HimmelsteinFinal stance");
  assert_eq!(spec.clip,"rf_shop_reverse_jump_away");
  assert_eq!((spec.first_frame,spec.end_frame),(1,25));
  assert!(spec.sounds.iter().any(|s|s.name=="snd_swish3"&&s.frame==7));
  assert!(!spec.try_on_end);
 }
 #[test]fn original_mine_selection_and_peaceful_effect_are_bound(){
  assert!(shop_mine_items().iter().any(|id|id=="RANGED_SUPER_MINE"));
  assert!(shop_mine_items().iter().any(|id|id=="RANGED_CYPHER"));
  assert!(!shop_mine_items().iter().any(|id|id=="MAGIC_MINE"));
  let audit:serde_json::Value=serde_json::from_str(include_str!("../assets/data/shop_mine_binding_audit.json")).unwrap();
  if audit["geometry_ready"].as_bool()!=Some(true){return;}
  let spec=shop_entry_specs().get("ranged:Mine").expect("peaceful mine entry");
  let effect=spec.effects.iter().find(|e|e.name=="EffectTimeBomb").expect("original mine peaceful effect");
  assert_eq!(effect.sequence,"mgc_effect_mine_player");
  assert_eq!((effect.birth,effect.root),(53,37));
  assert!(spec.named_effect_stops.iter().any(|stop|stop.name==effect.name&&stop.frame==68));
  assert_eq!(effect.scale,[0.2,0.2]);
  assert!(!effect.follow&&!effect.looped);
  let trial=shop_entry_specs().get("trial:ranged:Mine").expect("original mine throw");
  assert!(trial.children.iter().all(|c|c.visuals.iter().all(|v|v.sequence!="mgc_effect_time_bomb")));
 }
 #[test]fn giant_sword_shop_payload_is_not_replaced_by_raid_variant(){
  let audit:serde_json::Value=serde_json::from_str(include_str!("../assets/data/shop_payload_audit.json")).unwrap();
  let selected=&audit["conflicts"]["giant_sword_super_slash"];
  if selected.is_null(){return;}
  assert_eq!(selected["selected_sha256"].as_str(),Some("a0e20f8dcac361fb2123aed1f70b3021c129f1a69ad44a31287f437a2fd77c6a"));
  assert_eq!(selected["selected_bundle"].as_str(),Some("assets/sfml_data/gamedata/bundles/ADDITIONAL/ANIMATIONS_OLD"));
  let spec=shop_entry_specs().get("trial:GiantSword").expect("verified giant sword shop animation");
  assert!(spec.try_on_end);
 }
 #[test]fn mine_binding_inventory_agrees_with_geometry_and_controller(){
  let audit:serde_json::Value=serde_json::from_str(include_str!("../assets/data/shop_mine_binding_audit.json")).unwrap();
  let geometry:serde_json::Value=serde_json::from_str(include_str!("../assets/data/shop_mine_geometry.json")).unwrap();
  let db:serde_json::Value=serde_json::from_str(include_str!("../assets/data/magic_shop_preview36_fix.json")).unwrap();
  assert_eq!(audit["geometry_ready"].as_bool(),Some(!geometry.as_object().unwrap().is_empty()));
  let keys=audit["shop_graph_keys"].as_array().unwrap();
  let shop=db["shop"].as_object().unwrap();
  assert_eq!(keys.len(),shop.len());
  assert!(keys.iter().all(|k|shop.contains_key(k.as_str().unwrap())));
  for (key,value) in audit["matching_graphs"].as_object().unwrap(){
   assert_eq!(&shop[key],value);
  }
  for m in audit["moves"].as_array().unwrap(){
   let clip=m["clip"].as_str().unwrap();
   if !clip.is_empty(){assert!(audit["catalog"].get(clip).is_some());}
  }
 }
 #[test]fn standalone_mine_geometry_matches_recovery_audit(){
  let audit:serde_json::Value=serde_json::from_str(include_str!("../assets/data/shop_geometry_recovery_audit.json")).unwrap();
  let asset:serde_json::Value=serde_json::from_str(include_str!("../assets/data/shop_mine_geometry.json")).unwrap();
  let row=&audit["MAGIC_MINE"];
  assert_eq!(row["item"]["total_figures"].as_u64(),Some(100));
  if row["recovered"].as_bool()==Some(true){
   let model:equipment::Geometry=serde_json::from_value(asset["geometry"].clone()).unwrap();
   let points:Vec<[f32;2]>=serde_json::from_value(asset["points"].clone()).unwrap();
   assert_eq!(points.len(),4);
   let frame=Frame{page:0,rect:[0.;4],offset:[0.;2],size:[0.;2],points};
   let mut verts=Vec::new();model.append(&frame,&mut verts);
   assert!(!verts.is_empty()&&verts.iter().flatten().all(|v|v.is_finite()));
   assert_eq!(row["figures"].as_u64(),Some(100));
  }else{
   assert_eq!(row["recovered"].as_bool(),Some(false));
   assert_eq!(asset.as_object().unwrap().len(),0);
   assert!(row["reason"].as_str().is_some());
  }
 }
 #[test]fn recovered_mesh_uses_original_pose_and_is_finite(){
  let recovered=shop_recovered_geometry();
  assert!(recovered.keys().all(|id|id=="WEAPON_KNUCKLES"));
  let audit:serde_json::Value=serde_json::from_str(include_str!("../assets/data/shop_geometry_recovery_audit.json")).unwrap();
  let row=&audit["WEAPON_KNUCKLES"];
  assert_eq!(row["recovered"].as_bool(),Some(recovered.contains_key("WEAPON_KNUCKLES")));
  let mut db:crate::assets::ClipDb=serde_json::from_str(include_str!("../assets/fight/clips.json")).unwrap();
  equipment::add_clips(&mut db);
  let mut a=Actor::new(0.,1.,Weapon::Fists);equipment::equip(&mut a,"WEAPON_KNUCKLES".into(),String::new(),String::new(),String::new());
  let base=equipment::weapon_model(&a).unwrap();
  let mut count=0;
  for key in ["Knuckles","trial:Knuckles"]{
   let spec=&shop_entry_specs()[key];
   let clip=&db.clips[&spec.clip];
   assert!(spec.first_frame>0&&spec.end_frame<=clip.frames.len());
   let frames=&clip.frames[spec.first_frame-1..spec.end_frame];
   let mut min_triangles=usize::MAX;
   let mut max_triangles=0;
   for frame in frames{
    assert_eq!(frame.points.len(),67);
    let mut before=Vec::new();let mut after=Vec::new();
    geometry(&a,frame,&mut before);
    shop_geometry(&a,frame,&mut after);
    assert!(!after.is_empty()&&after.iter().flatten().all(|v|v.is_finite()));
    let mut base_mesh=Vec::new();
    base.append(frame,&mut base_mesh);
    let weapon_vertices=if let Some(model)=recovered.get("WEAPON_KNUCKLES"){
     let mut recovered_mesh=Vec::new();
     model.append(frame,&mut recovered_mesh);
     assert!(recovered_mesh.len()>base_mesh.len(),"missing recovered triangles in {key}");
     assert_eq!(after.len(),before.len()-base_mesh.len()+recovered_mesh.len(),"shop draw path {key}");
     recovered_mesh.len()
    }else if let Some(model)=shop_native_triangle_geometry().get("WEAPON_KNUCKLES"){
      let mut native_mesh=Vec::new();model.append(frame,&mut native_mesh);
      assert_eq!(native_mesh.len(),base_mesh.len(),"native null skip changes visible count in {key}");
      assert_eq!(after.len(),before.len(),"native shop draw path {key}");
      native_mesh.len()
     }else{
      assert_eq!(before,after);
      base_mesh.len()
    };
    assert!(weapon_vertices>0&&weapon_vertices%3==0,"invalid held mesh in {key}");
    let triangles=weapon_vertices/3;
    min_triangles=min_triangles.min(triangles);
    max_triangles=max_triangles.max(triangles);
    count+=1;
   }
   assert!(!frames.is_empty(),"no preview frames in {key}");
   eprintln!("RF_SHOP_KNUCKLES_RUNTIME {}",serde_json::json!({
    "route":key,"frames":frames.len(),"min_triangles":min_triangles,"max_triangles":max_triangles
   }));
  }
  assert!(count>0);
  eprintln!("RF_SHOP_KNUCKLES_RENDERED_FRAMES {count} recovered={}",recovered.contains_key("WEAPON_KNUCKLES"));
  if recovered.contains_key("WEAPON_KNUCKLES"){
   assert_eq!(row["figures"].as_u64(),Some(276));
  }else{
   eprintln!("RF_SHOP_KNUCKLES_UNRESOLVED {}",row["reason"]);
  }
 }
}
'''
# A preview mesh is visible only after a frame from the current fitting is published.
preview_source=replace(preview_source,'RenderLayers::layer(1),PreviewMesh));',
 'RenderLayers::layer(1),PreviewMesh,Visibility::Hidden));')
preview_source=replace(preview_source,'mut q:Query<(&Mesh2d,&mut Transform),With<PreviewMesh>>',
 'mut q:Query<(&Mesh2d,&mut Transform,&mut Visibility),With<PreviewMesh>>')
preview_source=replace(preview_source,'/// A selected shop item is a temporary fitting; it never mutates the saved profile.',r'''
fn hide_preview_mesh(q:&mut Query<(&Mesh2d,&mut Transform,&mut Visibility),With<PreviewMesh>>){
 for (_,_,mut visible) in q{
  visible.set_if_neq(Visibility::Hidden);
 }
}
/// A selected shop item is a temporary fitting; it never mutates the saved profile.''')
preview_source=replace(preview_source,
 ' if !active{preview.fitting=None;preview.weapon_flex=Default::default();preview.intro_elapsed=None;preview.last_pose=None;preview.transition=None;preview.elapsed=0.;preview.try_attack=false;preview.visual=Default::default();preview.shop_visual=Default::default();return;}',r'''
 // A visible viewport still needs its camera to clear the old image while loading.
 let active=active&&lib.is_some();
 if !active{preview.fitting=None;
  preview.weapon_flex=Default::default();
  preview.intro_elapsed=None;
  preview.last_pose=None;
  preview.transition=None;
  preview.elapsed=0.;
  preview.try_attack=false;
  preview.trial_cursor=None;
  preview.visual=Default::default();
  preview.shop_visual=Default::default();
  hide_preview_mesh(&mut q);
  return;
 }''')
preview_source=replace(preview_source,' let Some(fit)=preview.fitting.as_ref()else{return};',
 ' let Some(fit)=preview.fitting.as_ref()else{hide_preview_mesh(&mut q);return;};')
preview_source=replace(preview_source,r''' let mut frame=if is_try{let Some(clip)=fit.attack.and_then(|name|lib.db.clips.get(name))else{return};sample_window(clip,elapsed+pose_offset,shop_trial_window(fit,clip),false)}
 else if let (Some(t),Some((name,window)))=(preview.intro_elapsed,fit.intro){
  let Some(clip)=lib.db.clips.get(name)else{return};sample_window(clip,t,window,false)
 }else{let Some(clip)=lib.db.clips.get(fit.idle)else{return};sample_window(clip,elapsed,fit.idle_window,fit.loop_idle)};''',r'''
 let frame=if is_try{
  fit.attack.and_then(|name|lib.db.clips.get(name))
   .map(|clip|sample_window(clip,elapsed+pose_offset,shop_trial_window(fit,clip),false))
 }else if let (Some(t),Some((name,window)))=(preview.intro_elapsed,fit.intro){
  lib.db.clips.get(name).map(|clip|sample_window(clip,t,window,false))
 }else{
  lib.db.clips.get(fit.idle).map(|clip|sample_window(clip,elapsed,fit.idle_window,fit.loop_idle))
 };
 let Some(mut frame)=frame else{hide_preview_mesh(&mut q);return;};''')
preview_source=replace(preview_source,r''' if let Ok((h,mut t))=q.single_mut(){*t=display_fit;t.translation+=preview_shake.extend(0.);if let Some(mesh)=meshes.get_mut(&h.0){if mesh.count_vertices()==verts.len(){mesh.insert_attribute(Mesh::ATTRIBUTE_POSITION,verts);}else{*mesh=crate::rendering::mesh(verts);}}}''',r'''
 if let Ok((h,mut t,mut visible))=q.single_mut(){
  if let Some(mesh)=meshes.get_mut(&h.0){
   *t=display_fit;
   t.translation+=preview_shake.extend(0.);
   if mesh.count_vertices()==verts.len(){
    mesh.insert_attribute(Mesh::ATTRIBUTE_POSITION,verts);
   }else{
    *mesh=crate::rendering::mesh(verts);
   }
   visible.set_if_neq(Visibility::Visible);
  }else{
   visible.set_if_neq(Visibility::Hidden);
  }
 }''')
preview_source=replace(preview_source,''' use super::*;
 #[test]fn shake_is_local_finite_and_returns_to_rest(){''',r''' use super::*;
 #[test]fn interrupted_mine_trial_clears_old_draws_and_audio_on_switch_close_and_restart(){
  use bevy::ecs::system::RunSystemOnce;
  let mut session=Session::default();
  session.go(Screen::Shop);
  session.filter=4;
  let content=Content::load();
  let mut profile=Profile::default();
  profile.sound=true;
  profile.equipped=content.profile.equipped.clone();
  profile.equipped.insert("Weapon".into(),"Fists".into());
  let mine=crate::menu::list_items(&content,&profile,&session).into_iter()
   .find(|(_,item)|shop_mine_items().contains(&item.id)).expect("visible mine offer").0;
  session.selected=mine;
  let mut db:crate::assets::ClipDb=serde_json::from_str(include_str!("../assets/fight/clips.json")).unwrap();
  equipment::add_clips(&mut db);
  let mut app=App::new();
  app.add_plugins((MinimalPlugins,bevy::asset::AssetPlugin::default()))
   .init_asset::<Image>()
   .init_asset::<bevy::audio::AudioSource>()
   .init_asset::<Mesh>()
   .init_asset::<crate::silhouette_material::SilhouetteMaterial>()
   .init_resource::<crate::core::Fight>()
   .insert_resource(bevy::time::TimeUpdateStrategy::ManualDuration(std::time::Duration::from_secs_f32(1./60.)))
   .insert_resource(Library{db,pages:vec![],bg:Handle::default(),front:Handle::default()})
   .insert_resource(session)
   .insert_resource(content)
   .insert_resource(profile)
   .add_systems(Startup,setup)
   .add_systems(Update,render);
  let view=app.world_mut().spawn(PreviewView).id();
  app.update();
  let world=app.world_mut();
  let mesh=world.query_filtered::<Entity,With<PreviewMesh>>().single(world).unwrap();
  let camera=world.query_filtered::<(Entity,&Camera),With<PreviewCamera>>().iter(world)
   .find(|(_,camera)|camera.order==-1).expect("equipment preview camera").0;
  let fx=world.query::<(Entity,&PreviewFx)>().iter(world).max_by_key(|(_,slot)|slot.0).unwrap().0;
  let other_sound=world.spawn(AudioPlayer::new(Handle::<bevy::audio::AudioSource>::default())).id();
  let start_cue=|app:&mut App|{
   let world=app.world_mut();
   let owner=world.run_system_once(|mut commands:Commands,server:Res<AssetServer>,mut preview:ResMut<Preview>|{
    crate::audio::shop_sound(&mut commands,&server,&mut preview.shop_audio_scope,"snd_hit1",1.);
    preview.shop_audio_scope.expect("shop cue owner")
   }).unwrap();
   let player=*world.get::<Children>(owner).unwrap().last().unwrap();
   assert!(world.get::<AudioPlayer>(player).is_some());
   (owner,player)
  };
  let assert_stopped=|app:&App,(owner,player):(Entity,Entity)|{
   assert!(app.world().get_entity(owner).is_err(),"interrupted audio scope remains");
   assert!(app.world().get_entity(player).is_err(),"interrupted audio player remains");
   assert!(app.world().get_entity(other_sound).is_ok(),"unrelated audio was stopped");
  };
  let start_flight=|app:&mut App|{
   let spec=shop_entry_specs().get("trial:ranged:Mine").expect("mine trial");
   let fps=app.world().resource::<Library>().db.clips[&spec.clip].fps;
   let child=spec.children.iter().find(|child|child.model=="ShopRangedMineWeapon").unwrap();
   {
    let mut preview=app.world_mut().resource_mut::<Preview>();
    try_attack(&mut preview);
    preview.elapsed=(child.birth+1) as f32/fps;
   }
   app.update();
   let preview=app.world().resource::<Preview>();
   assert!(preview.try_attack);
   let fit=preview.fitting.as_ref().unwrap();
   let clip=&app.world().resource::<Library>().db.clips[&spec.clip];
   let frame=sample_window(clip,preview.elapsed,shop_trial_window(fit,clip),false);
   let mut vertices=Vec::new();
   geometry(&fit.actor,&frame,&mut vertices);
   let body_vertices=vertices.len();
   shop_child_geometry(spec,preview.elapsed,fps,&fit.fit,&mut vertices);
   assert!(vertices.len()>body_vertices,"mine must be present before interrupting");
   let mesh_handle=&app.world().get::<Mesh2d>(mesh).unwrap().0;
   assert_eq!(app.world().resource::<Assets<Mesh>>().get(mesh_handle).unwrap().count_vertices(),vertices.len());
   assert_eq!(app.world().get::<Visibility>(mesh),Some(&Visibility::Visible));
   app.world_mut().entity_mut(fx).insert(Visibility::Visible);
  };
  let intro_cue=start_cue(&mut app);
  start_flight(&mut app);
  assert_stopped(&app,intro_cue);
  let finishing_cue=start_cue(&mut app);
  app.world_mut().resource_mut::<Preview>().elapsed=60.;
  app.update();
  assert!(!app.world().resource::<Preview>().try_attack);
  assert!(app.world().get_entity(finishing_cue.1).is_ok(),"natural completion should allow the tail");
  start_flight(&mut app);
  assert_stopped(&app,finishing_cue);
  let switched_cue=start_cue(&mut app);
  app.world_mut().resource_mut::<Session>().filter=2;
  app.update();
  assert_stopped(&app,switched_cue);
  let preview=app.world().resource::<Preview>();
  assert_ne!(preview.fitting.as_ref().unwrap().selection.selected_item,Some(mine));
  assert!(!preview.try_attack);
  assert_eq!(app.world().get::<Visibility>(mesh),Some(&Visibility::Visible));
  assert_eq!(app.world().get::<Visibility>(fx),Some(&Visibility::Hidden));
  app.world_mut().resource_mut::<Session>().filter=4;
  app.update();
  start_flight(&mut app);
  let clips=std::mem::take(&mut app.world_mut().resource_mut::<Library>().db.clips);
  app.world_mut().resource_mut::<Session>().filter=2;
  app.update();
  assert!(app.world().get::<Camera>(camera).unwrap().is_active);
  assert!(app.world().resource::<Preview>().fitting.is_none());
  assert_eq!(app.world().get::<Visibility>(mesh),Some(&Visibility::Hidden));
  assert_eq!(app.world().get::<Visibility>(fx),Some(&Visibility::Hidden));
  app.world_mut().resource_mut::<Library>().db.clips=clips;
  app.update();
  let preview=app.world().resource::<Preview>();
  assert_ne!(preview.fitting.as_ref().unwrap().selection.selected_item,Some(mine));
  assert!(!preview.try_attack);
  assert_eq!(app.world().get::<Visibility>(mesh),Some(&Visibility::Visible));
  app.world_mut().resource_mut::<Session>().filter=4;
  app.update();
  start_flight(&mut app);
  let closing_cue=start_cue(&mut app);
  app.world_mut().resource_mut::<Session>().go(Screen::Map);
  app.world_mut().despawn(view);
  app.update();
  assert_stopped(&app,closing_cue);
  let preview=app.world().resource::<Preview>();
  assert!(preview.fitting.is_none()&&!preview.try_attack&&preview.trial_cursor.is_none());
  assert_eq!(preview.elapsed,0.);
  assert!(!app.world().get::<Camera>(camera).unwrap().is_active);
  assert_eq!(app.world().get::<Visibility>(mesh),Some(&Visibility::Hidden));
  assert_eq!(app.world().get::<Visibility>(fx),Some(&Visibility::Hidden));
  app.world_mut().spawn(PreviewView);
  {
   let mut session=app.world_mut().resource_mut::<Session>();
   session.go(Screen::Shop);
   session.filter=4;
   session.selected=mine;
  }
  app.update();
  assert!(!app.world().resource::<Preview>().try_attack);
  assert_eq!(app.world().get::<Visibility>(mesh),Some(&Visibility::Visible));
  let muted_cue=start_cue(&mut app);
  app.world_mut().resource_mut::<Profile>().sound=false;
  app.update();
  assert_stopped(&app,muted_cue);
 }
 #[test]fn shake_is_local_finite_and_returns_to_rest(){''')
# Interrupt the old audio scope before scheduling any cues for a new selection or TryOn.
preview_source=replace(preview_source,'trial_cursor:Option<usize>,weapon_flex:', 'trial_cursor:Option<usize>,shop_audio_scope:Option<Entity>,weapon_flex:')
preview_source=replace(preview_source,'trial_cursor:None,weapon_flex:', 'trial_cursor:None,shop_audio_scope:None,weapon_flex:')
preview_source=replace(preview_source,' let active=active&&lib.is_some();',r''' let active=active&&lib.is_some();
 if !active||s.screen!=Screen::Shop||!p.sound{
  crate::audio::stop_shop_sounds(&mut commands,&mut preview.shop_audio_scope);
 }''')
preview_source=replace(preview_source,' if selected.screen==Screen::Shop&&preview.fitting.as_ref().is_some_and(|f|f.selection.screen==Screen::Shop){begin_shop_transition(&mut preview);}',r'''
 crate::audio::stop_shop_sounds(&mut commands,&mut preview.shop_audio_scope);
 if selected.screen==Screen::Shop&&preview.fitting.as_ref().is_some_and(|f|f.selection.screen==Screen::Shop){begin_shop_transition(&mut preview);}''')
preview_source=replace(preview_source,r''' if preview.try_attack{if is_shop{
  if let Some(spec)=fit.trial{''',r''' if preview.try_attack{if is_shop{
  if preview.trial_cursor.is_none(){
   crate::audio::stop_shop_sounds(&mut commands,&mut preview.shop_audio_scope);
  }
  if let Some(spec)=fit.trial{''')
# The previous fixture deliberately used june_h and its old 48..51 idle
# window. The imported source now selects june_start_idle (2..42).
# Exercise the packaged clip, window, loop and the obsolete clip fallback;
# do not suppress a failed test or relax the current source expectation.
if "june_start_idle" in load("assets/equipment/motion_index.json"):
    import re
    old_test=re.compile(r"\bfn\s+reused_ruinbringer_clip_loops_only_source_idle\s*\(\s*\)\s*\{")
    matches=list(old_test.finditer(preview_source))
    if len(matches)!=1:raise RuntimeError("Unexpected RuinBringer idle test anchor")
    start=matches[0].start();end=matches[0].end();level=1
    while end<len(preview_source) and level:
        level+=(preview_source[end]=="{")-(preview_source[end]=="}")
        end+=1
    if level:raise RuntimeError("Unclosed RuinBringer idle test")
    preview_source=preview_source[:start]+r'''fn reused_ruinbringer_clip_loops_only_source_idle(){
  let mut db:crate::assets::ClipDb=serde_json::from_str(include_str!("../assets/fight/clips.json")).unwrap();
  equipment::add_clips(&mut db);
  let clip=&db.clips["june_start_idle"];
  let (w,looping)=idle_window("RuinBringer","june_start_idle",clip);
  assert_eq!(w,FrameWindow{first:1,end:42});
  assert!(w.valid(clip)&&looping);
  assert_eq!(sample_window(clip,0.,w,false).points,clip.frames[1].points);
  assert_eq!(sample_window(clip,10000.,w,false).points,clip.frames[41].points);
  let old=&db.clips["june_h"];
  let (old_w,old_loop)=idle_window("RuinBringer","june_h",old);
  assert!(!old_loop);
  assert_eq!(old_w,FrameWindow{first:old.frames.len()-1,end:old.frames.len()});
 }'''+preview_source[end:]

# Weapon fitting is a one-shot authored demonstration followed by a held
# terminal pose. Keep the existing trial/intro identity for sampling; the
# held flag separates completed playback from active event dispatch.
preview_source=replace(preview_source,'trial_cursor:Option<usize>,shop_audio_scope:', 'shop_demo_held:bool,shop_demo_hold_age:f32,trial_cursor:Option<usize>,shop_audio_scope:')
preview_source=replace(preview_source,'trial_cursor:None,shop_audio_scope:', 'shop_demo_held:false,shop_demo_hold_age:0.,trial_cursor:None,shop_audio_scope:')
preview_source=replace(preview_source,'preview.elapsed=0.;preview.try_attack=true;', 'preview.elapsed=0.;preview.try_attack=true;preview.shop_demo_held=false;preview.shop_demo_hold_age=0.;')
preview_source=replace(preview_source,'preview.intro_elapsed=preview.fitting.as_ref().and_then(|f|f.intro).map(|_|0.);preview.trial_cursor=None;preview.weapon_flex=Default::default();', 'preview.intro_elapsed=preview.fitting.as_ref().and_then(|f|f.intro).map(|_|0.);preview.trial_cursor=None;preview.weapon_flex=Default::default();preview.shop_demo_held=false;preview.shop_demo_hold_age=0.;')
preview_source=replace(preview_source,'  preview.try_attack=false;\n  preview.trial_cursor=None;', '  preview.try_attack=false;\n  preview.shop_demo_held=false;preview.shop_demo_hold_age=0.;\n  preview.trial_cursor=None;')
preview_source=replace(preview_source,' let is_shop=fit.selection.screen==Screen::Shop;',r'''
 let is_shop=fit.selection.screen==Screen::Shop;
 let hold_weapon=is_shop&&matches!(fit.selection.shop_kind.as_deref(),Some("Weapon"|"Ranged"));
 let was_held=preview.shop_demo_held;''')
# Keep the downstream Home-clock boundary and the original nonweapon
# completion branch. The terminal elapsed is never reset to zero.
preview_source=replace(preview_source,' if preview.try_attack{if is_shop{\n  if preview.trial_cursor.is_none(){', ' if preview.try_attack{if is_shop{\n  if !preview.shop_demo_held&&preview.trial_cursor.is_none(){')
preview_source=replace(preview_source,'  if let Some(spec)=fit.trial{\n   if let Some(clip)=lib.db.clips.get(&spec.clip){\n    shop_play_cues', '  if let Some(spec)=fit.trial.filter(|_|!preview.shop_demo_held){\n   if let Some(clip)=lib.db.clips.get(&spec.clip){\n    shop_play_cues')
preview_source=replace(preview_source,' if advance_trial(&mut preview.elapsed,delta,trial_duration){',r'''
 if if hold_weapon{
  advance_shop_weapon_demo(&mut preview.elapsed,delta,trial_duration,&mut preview.shop_demo_held,&mut preview.shop_demo_hold_age);
  if preview.shop_demo_held{preview.transition=None;}
  false
 }else{advance_trial(&mut preview.elapsed,delta,trial_duration)}{''')
preview_source=replace(preview_source,'  if let Some(spec)=shop_intro_spec(fit){\n   if let Some(clip)=lib.db.clips.get(&spec.clip){\n    shop_play_cues', '  if let Some(spec)=shop_intro_spec(fit).filter(|_|!preview.shop_demo_held){\n   if let Some(clip)=lib.db.clips.get(&spec.clip){\n    shop_play_cues')
preview_source=replace(preview_source,'  if advance_trial(&mut elapsed,delta,intro_duration){preview.intro_elapsed=None;preview.elapsed=0.;begin_shop_transition(preview);}',r'''
  if hold_weapon{
   advance_shop_weapon_demo(&mut elapsed,delta,intro_duration,&mut preview.shop_demo_held,&mut preview.shop_demo_hold_age);
   preview.intro_elapsed=Some(elapsed);
   if preview.shop_demo_held{preview.transition=None;}
  }else if advance_trial(&mut elapsed,delta,intro_duration){preview.intro_elapsed=None;preview.elapsed=0.;begin_shop_transition(preview);}''')
# The normal renderer samples the clamped source window (including Itu's
# extended nodes). Keep the last flex solver state and interpolation alpha.
preview_source=replace(preview_source,'   preview.weapon_flex.advance_seeded(key,&pose,&seeds,delta);', '   if !was_held{preview.weapon_flex.advance_seeded(key,&pose,&seeds,delta);}')
preview_source=replace(preview_source,' if let Some((spec,clip,_,t))=authored{\n  shop_child_geometry(spec,t,clip.fps,&fit.fit,&mut verts);', ' if let Some((spec,clip,_,t))=authored.filter(|_|!preview.shop_demo_held){\n  shop_child_geometry(spec,t,clip.fps,&fit.fit,&mut verts);')
preview_source=replace(preview_source,' let mut draws=if is_try{let Some(clip)=fit.attack.and_then(|name|lib.db.clips.get(name))else{return};', ' let mut draws=if is_try&&!preview.shop_demo_held{let Some(clip)=fit.attack.and_then(|name|lib.db.clips.get(name))else{return};')
# June's original persistent entry effects continue to animate on the
# held pose, not on the old idle pose. Finite attack effects and detached
# children still expire; other weapons do not retain demonstration VFX.
preview_source=replace(preview_source,'fn shop_effect_draws(server:&AssetServer,spec:&ShopEntrySpec,clip:&Clip,window:FrameWindow,elapsed:f32,frame:&Frame,fit:&Transform)->Vec<(Sprite,Transform)>{',r'''
fn shop_effect_draws(server:&AssetServer,spec:&ShopEntrySpec,clip:&Clip,window:FrameWindow,elapsed:f32,frame:&Frame,fit:&Transform,hold_age:Option<f32>)->Vec<(Sprite,Transform)>{''')
preview_source=replace(preview_source,'  if elapsed<birth||elapsed>=end{continue;}\n  let detached=detach.filter', '  if elapsed<birth||elapsed>=end||hold_age.is_some()&&(!e.looped||end.is_finite()){continue;}\n  let detached=detach.filter')
preview_source=replace(preview_source,'crate::vfx::shop_effect_draw(server,&e.sequence,elapsed-birth,at,fit,e.scale,e.rate,e.looped,e.background,rotation)', 'crate::vfx::shop_effect_draw(server,&e.sequence,elapsed-birth+hold_age.unwrap_or(0.),at,fit,e.scale,e.rate,e.looped,e.background,rotation)')
preview_source=replace(preview_source,r''' if let Some((spec,clip,w,t))=authored{
  draws.extend(shop_effect_draws(&server,spec,clip,w,t,&frame,&display_fit));
  draws.extend(shop_child_draws(&server,spec,t,clip.fps,&display_fit,&fit.fit));
 }''',r'''
 if !preview.shop_demo_held{
  if let Some((spec,clip,w,t))=authored{
   draws.extend(shop_effect_draws(&server,spec,clip,w,t,&frame,&display_fit,None));
   draws.extend(shop_child_draws(&server,spec,t,clip.fps,&display_fit,&fit.fit));
  }
 }else if equipment::family(&fit.actor)=="RuinBringer"{
  // The original peaceful entry owns June's persistent glow/acid.
  // Reuse its source attachment definitions after a TryOn as well.
  let persistent=fit.intro.and_then(|(name,w)|shop_intro_spec(fit).and_then(|spec|
   lib.db.clips.get(name).map(|clip|(spec,clip,w,w.duration(clip))))).or(authored);
  if let Some((spec,clip,w,t))=persistent{
   draws.extend(shop_effect_draws(&server,spec,clip,w,t,&frame,&display_fit,Some(preview.shop_demo_hold_age)));
  }
 }''')
preview_source+=r'''
fn advance_shop_weapon_demo(elapsed:&mut f32,delta:f32,duration:f32,held:&mut bool,hold_age:&mut f32){
 let dt=if delta.is_finite(){delta.max(0.)}else{0.};
 if *held{*hold_age+=dt;return;}
 let end=if duration.is_finite(){duration.max(0.)}else{0.};
 *elapsed=(*elapsed+dt).min(end);
 if *elapsed>=end{*held=true;*hold_age=0.;}
}
#[cfg(test)]mod shop_weapon_terminal_pose_tests{
 use super::*;
 #[test]fn every_imported_demo_holds_exact_source_end_at_all_render_rates(){
  let mut db:crate::assets::ClipDb=serde_json::from_str(include_str!("../assets/fight/clips.json")).unwrap();
  equipment::add_clips(&mut db);
  let mut checked=0;
  for (key,spec) in shop_entry_specs(){
   let clip=&db.clips[&spec.clip];
   let w=FrameWindow{first:spec.first_frame-1,end:spec.end_frame};
   let duration=shop_effect_end(spec,clip,w.duration(clip),None);
   for fps in [30.,60.,120.]{
    let (mut t,mut held,mut age)=(0.,false,0.);
    for _ in 0..((duration*fps).ceil() as usize+3){
     advance_shop_weapon_demo(&mut t,1./fps,duration,&mut held,&mut age);
    }
    assert!(held,"{key} at {fps}");
    assert_eq!(t,duration);
    assert_eq!(sample_window(clip,t,w,false).points,clip.frames[w.end-1].points,"{key}");
    advance_shop_weapon_demo(&mut t,5.,duration,&mut held,&mut age);
    assert_eq!(t,duration);
    assert!(age>=5.);
    assert_eq!(sample_window(clip,t,w,false).points,clip.frames[w.end-1].points);
   }
   checked+=1;
  }
  assert!(checked>0);
 }
 #[test]fn june_entry_contains_persistent_original_effects(){
  let spec=&shop_entry_specs()["RuinBringer"];
  let intervals=shop_effect_intervals(spec,30.);
  assert!(spec.effects.iter().zip(intervals).any(|(e,(_,end,_))|
   e.looped&&end.is_infinite()&&matches!(e.sequence.as_str(),"mgc_glow"|"mgc_effect_purple_acid")));
 }
}
'''

write(preview_path,preview_source)
p="src/menu_equipment.rs";s=source(p)
s=replace(s,'let [_,cat_h]=dimensions("category_bar");',
'''let screen_root=root;
 let root=c.spawn((Node{position_type:PositionType::Absolute,width:Val::Percent(100.),height:Val::Percent(100.),justify_content:JustifyContent::Center,align_items:AlignItems::Center,..default()},bevy::ui::FocusPolicy::Pass)).id();attach(c,screen_root,root);
 let [_,cat_h]=dimensions("category_bar");
 // The shop band spans the usable viewport, while its source-sized
 // category icons and scrolls retain the centered 2730:1536 canvas.
 // Insert the original fader BEFORE the canvas to keep icons interactive.
 let canvas_parent=if matches!(s.screen,Screen::Shop|Screen::Forge){
  let band=c.spawn((Node{width:Val::Percent(100.),height:Val::Px(360.),flex_shrink:0.,justify_content:JustifyContent::Center,align_items:AlignItems::Center,..default()},bevy::ui::FocusPolicy::Pass)).id();attach(c,root,band);
  let bg=c.spawn((rect(0.,100.-cat_h,100.,cat_h),crate::original_ui_material::ShopFader,bevy::ui::FocusPolicy::Pass)).id();attach(c,band,bg);
  band
 }else{root};
 let canvas=c.spawn((Node{width:Val::Px(2730.*360./1536.),height:Val::Px(360.),flex_shrink:0.,..default()},bevy::ui::FocusPolicy::Pass)).id();attach(c,canvas_parent,canvas);let root=canvas;''')
s=replace(s,'let list_y=list_y.max(13.);let list_h=list_h.min(100.-cat_h-list_y-1.);',
'''let (list_x,list_y,list_w,list_h)=if matches!(s.screen,Screen::Shop|Screen::Forge){
  shop_items_source_rect()
 }else{(list_x,list_y,list_w,list_h)};
 let normal_x=list_x;let list_x=if is_forge{list_x+dimensions("info")[0]}else{list_x};''')
s=replace(s,'let chosen=selected==Some(i);','let _chosen=selected==Some(i);')
s=replace(s,'BackgroundColor(if chosen{Color::srgba(1.,0.82,0.39,0.42)}else{Color::srgba(0.,0.,0.,0.)})','BackgroundColor(Color::NONE)')
s=replace(s,'let heading=c.spawn((rect(1.,0.,98.,23.),bevy::ui::FocusPolicy::Pass)).id();attach(c,e,heading);text(c,heading,content.tr(&it.id),12.,ink());','// Item names belong to the separate original info panel, not the table cell.')
s=replace(s,'text(c,lvl,format!("Lv {}",val(&it.attrs,"Level")),12.,ink());',
'c.entity(lvl).insert(Node{flex_direction:FlexDirection::Row,align_items:AlignItems::Center,column_gap:Val::Px(2.),..crate::control_layout::node(lr)});let star=c.spawn((ImageNode::new(server.load("original_ui/MiscSprites.star.png")),Node{height:Val::Percent(85.),aspect_ratio:Some(1.),..default()},bevy::ui::FocusPolicy::Pass)).id();attach(c,lvl,star);text(c,lvl,val(&it.attrs,"Level").to_string(),15.,ink());')
a=s.index(' let left=8.;let pw=')
b=s.index(' if let Some(i)=selected',a)
s=s[:a]+''' let left=7.;let pw=normal_x-left-1.;
 // The preview target is square (512 x 512). On the source 2730:1536
 // canvas the left-column width determines its physical height, not
 // an unrelated 38-percent vertical cap. Keep the existing floor
 // baseline and use one rectangle for presentation and tap-to-trial.
 // Match the actual selected item, including the All category.
 // A ranged selection keeps the original pre-enlargement rectangle.
 let enlarge_preview=s.screen==Screen::Shop&&
  selected.and_then(|i|content.items.get(i)).is_some_and(|it|
   matches!(it.kind.as_str(),"Weapon"|"Armor"|"Helm"|"Magic"));
 let (preview_y,preview_h)=if enlarge_preview{
  let h=pw*2730./1536.;(84.-h,h)
 }else{(46.,38.)};
 if s.screen==Screen::Shop{
  // A larger transparent square allows the full-size fighter to move
  // without clipping into the previous small image. It stays behind
  // scrolls and controls and does not receive pointer input.
  shop_battle_size_preview(c,root,pv,left+pw*0.5);
 }else if !is_forge{preview(c,root,pv,left,preview_y,pw,preview_h);}
 // Keep the source silhouette visible; allow the existing finite trial
 // by tapping it instead of adding a non-reference text button.
 if s.screen==Screen::Shop&&selected.is_some(){
  let trial=c.spawn((Button,OriginalIcon,Act::TryItem,rect(left,preview_y,pw,preview_h),BackgroundColor(Color::NONE))).id();attach(c,root,trial);
 }
 let [detail_w,detail_h]=dimensions("info");
 let detail_x=if is_forge{list_x-detail_w}else{list_x+list_w};
 let detail_y=(100.-cat_h-detail_h)/2.+5.;
 let (detail_x,detail_y,detail_w,detail_h)=if s.screen==Screen::Forge{
  let [x,y,w,h]=forge_reference_panels(list_x).1;(x,y,w,h)
 }else{(detail_x,detail_y,detail_w,detail_h)};
 let detail=panel(c,root,server,"ShopPieces.Info_Panel",detail_x,detail_y,detail_w,detail_h);
 let [bw,bh]=dimensions("try");
 let (button_top,button_gap)=if s.screen==Screen::Shop{(20.7,7.)}else{(20.2,5.)};
 let controls=if is_forge{detail}else{let controls=c.spawn(Node{flex_direction:FlexDirection::Column,row_gap:Val::Px(button_gap),..rect(normal_x-bw-1.5,button_top,bw,2.*bh+4.)}).id();attach(c,root,controls);controls};
 let recipes=if is_forge{let [fw,fh]=dimensions("forge");let [fx,fy,fw,fh]=if s.screen==Screen::Forge{forge_reference_panels(list_x).0}else{[detail_x-fw,detail_y-(fh-detail_h)/2.,fw,fh]};let frame=c.spawn((rect(fx,fy,fw,fh),bevy::ui::FocusPolicy::Pass)).id();attach(c,root,frame);crate::menu_fidelity::shop_paper(c,frame,server);let content=c.spawn(Node{flex_direction:FlexDirection::Column,row_gap:Val::Px(5.),padding:UiRect::all(Val::Px(4.)),..rect(8.,12.,84.,76.)}).id();attach(c,frame,content);content}else{detail};
'''+s[b:]
s=replace(s,'visual(c,detail,server,it);info_stat(c,detail,"Level",val(&it.attrs,"Level"));','// The selected item is shown on the central original scroll only.')
# Both owned and equipped indicators are present on the original equipped
# cell. The retained UI previously treated them as mutually exclusive.
require_art("MiscSprites.wear","MiscSprites.jackdaw_green")
s=replace(s,'if eq||own{let mut r=crate::menu_fidelity::source_rect(if eq{"cell_equipped"}else{"cell_owned"});r[1]-=0.15;let a=if eq{"MiscSprites.wear"}else{"MiscSprites.jackdaw_green"};let flag=c.spawn((crate::control_layout::node(r),ImageNode::new(server.load(format!("original_ui/{a}.png"))),bevy::ui::FocusPolicy::Pass)).id();attach(c,e,flag);}',
'''if eq||own{
  for (visible,key,art) in [(own,"cell_owned","MiscSprites.jackdaw_green"),(eq,"cell_equipped","MiscSprites.wear")]{
   if !visible{continue}
   let mut r=crate::menu_fidelity::source_rect(key);r[1]-=0.15;
   let flag=c.spawn((crate::control_layout::node(r),ImageNode::new(server.load(format!("original_ui/{art}.png"))),bevy::ui::FocusPolicy::Pass)).id();attach(c,e,flag);
  }
 }''')
# The selected weapon stays in the item list; the central forge panel
# describes its properties. Keep the existing mythical recipe action.
s=replace(s,'text(c,detail,content.tr(&it.id),16.,ink());if is_forge&&own{action(c,detail,"Mythical recipes",Act::MythicPicker(true),false,server);}',
'''if s.screen==Screen::Forge{text(c,detail,"Свойства",16.,ink());}else{text(c,detail,content.tr(&it.id),16.,ink());}
 if is_forge{
  let switch=c.spawn(Node{width:Val::Percent(100.),flex_direction:FlexDirection::Column,row_gap:Val::Px(2.),flex_shrink:0.,..default()}).id();attach(c,recipes,switch);
  action(c,switch,if s.forge_medium_recipe{"Простой"}else{"Простой ✓"},Act::ForgeRecipe(false),!s.forge_medium_recipe,server);
  action(c,switch,if s.forge_medium_recipe{"Средний ✓"}else{"Средний"},Act::ForgeRecipe(true),s.forge_medium_recipe,server);
  if own{action(c,recipes,"Мифический рецепт",Act::MythicPicker(true),false,server);}
 }''')
# Keep actual forge economy and tier actions; route the recipe choices to their own scroll.
# Keep the existing profile fields and format arguments verbatim.
# Move their presentation out of the recipe scroll and into a shared
# top strip, using an already imported original wood sprite.
forge_strip_art="TopPanel.plank" if art_exists("TopPanel.plank") else "TopPanel.Top_Panel"
require_art(forge_strip_art,"MiscSprites.forge_green","MiscSprites.forge_red","MiscSprites.forge_purple","Enchantments.EnchantmentBleeding")
s=replace(s,' if let Some(i)=selected',''' if s.screen==Screen::Forge{
  let strip=c.spawn((rect(27.5,0.,28.8,10.6),GlobalZIndex(23),bevy::ui::FocusPolicy::Pass)).id();attach(c,root,strip);
  let bg=c.spawn((rect(0.,0.,100.,100.),ImageNode::new(server.load("original_ui/'''+forge_strip_art+'''.png")),bevy::ui::FocusPolicy::Pass)).id();attach(c,strip,bg);
  forge_resource_values(c,strip,server,p.forge_materials);
  let back=c.spawn((Button,OriginalIcon,Act::Go(Screen::Shop),Node{align_items:AlignItems::Center,justify_content:JustifyContent::Center,..rect(4.,82.,92.,13.)},crate::menu_source::skin(server,"CommonButtons.BtnDark"))).id();attach(c,detail,back);text(c,back,"НАЗАД",13.,ink());
 }
 if let Some(i)=selected''')
s=replace(s,'if is_forge{text(c,detail,format!("Materials: {} / {} / {}",p.forge_materials[0],p.forge_materials[1],p.forge_materials[2]),10.,ink());','if is_forge{')
# The fixed return button replaces the old flow-layout duplicate.
s=replace(s,'action(c,detail,"Back",Act::Go(Screen::Shop),false,server);','')
# Use the confirmed original saved effect ID and numeric Aspect.
old='if let Some(e)=p.enchantments.get(&it.id).filter(|e|!crate::mythic_forge::is_mythic(e)){text(c,detail,format!("{} · {}",content.tr(e),p.enchantment_aspects.get(&it.id).copied().unwrap_or(1000)),11.,ink());}if let Some(id)=crate::mythic_forge::item_effect(p,&it.id){text(c,detail,format!("{} · {}/5",crate::mythic_forge::name(content,id),crate::mythic_forge::count(p,id)),11.,Color::srgb(0.35,0.12,0.5));}'
s=replace(s,old,'if is_forge{forge_properties(c,detail,server,p,content,it);}else{'+old+'}')
s=replace(s,'filter(|(_,r)|matches!(r.id.as_str(),"Simple"|"Medium"))','filter(|(_,r)|r.id.as_str()==forge_selected_recipe(s.forge_medium_recipe))')
s=replace(s,'if own&&!opts.is_empty(){action(c,body,format!("{name} · {}",crate::forge_economy::label(p,it,name)),Act::EnchantTier(i,tier),true,server);}else{text(c,body,format!("{name} — недоступно"),10.,ink());}', '''let title=if name=="Simple"{"Простой рецепт"}else{"Средний рецепт"};
 text(c,body,title,11.,ink());
 if let Some([lo,hi])=crate::forge_economy::aspect_range(p.level){
  text(c,body,format!("{lo}–{hi}"),13.,ink());
  forge_aspect_stripe(c,body,server,hi,p.level);
 }
 text(c,body,"Требования:",10.,ink());
 match crate::forge_economy::cost(p,it,name){
  Ok(cost)=>{
   forge_recipe_requirements(c,body,server,p.forge_materials,cost);
   if own&&!opts.is_empty()&&crate::forge_economy::afford(p,cost).is_ok(){
    let apply=c.spawn((Button,OriginalIcon,Act::EnchantTier(i,tier),Node{align_items:AlignItems::Center,justify_content:JustifyContent::Center,..rect(4.,68.,92.,13.)},crate::menu_source::skin(server,"CommonButtons.BtnWhite"))).id();attach(c,detail,apply);text(c,apply,"ПРИМЕНИТЬ",13.,ink());
   }else if own&&!opts.is_empty(){text(c,body,"Недостаточно ресурсов",10.,ink());}
   else{text(c,body,"Недоступно",10.,ink());}
  }
  Err(err)=>{text(c,body,crate::localization::display(&err),10.,ink());}
 }''')
s=replace(s,'attach(c,detail,row);let img=c.spawn','attach(c,recipes,row);let img=c.spawn')
# Only the equipment actions move; existing economics and profile state remain intact.
s=replace(s,'action(c,detail,"Equip",Act::Equip(i),true,server);','action(c,controls,"Equip",Act::Equip(i),false,server);')
s=replace(s,'action(c,detail,"Forge",Act::ForgeItem(i),false,server);','action(c,controls,"Forge",Act::ForgeItem(i),true,server);')
s=replace(s,'else{text(c,detail,"EQUIPPED",12.,ink());}','else{text(c,controls,"EQUIPPED",12.,ink());}')
s=replace(s,'action(c,detail,format!("Upgrade {}",','action(c,controls,format!("Upgrade {}",')
s=replace(s,'action(c,detail,format!("Buy {}",','action(c,controls,format!("Buy {}",')
# The source white and green button sprites, not a drawn substitute.
s=replace(s,'let skin=if green{"CommonButtons.BtnGreen"}else{"CommonButtons.BtnDark"};','let skin=if green{"CommonButtons.BtnGreen"}else{"CommonButtons.BtnWhite"};')
s=replace(s,'if green{ink()}else{Color::WHITE}','ink()')
s=replace(s,'if s.screen==Screen::Shop{let bg=c.spawn((rect(0.,100.-cat_h,100.,cat_h),crate::original_ui_material::ShopFader,bevy::ui::FocusPolicy::Pass)).id();attach(c,root,bg);}','if !matches!(s.screen,Screen::Shop|Screen::Forge){let bg=c.spawn((rect(0.,100.-cat_h,100.,cat_h),crate::original_ui_material::ShopFader,bevy::ui::FocusPolicy::Pass)).id();attach(c,root,bg);}')
# Sixth source category is displayed only; no fabricated payment service.
if art_exists("ShopButtons2.Payment"):
    anchor='attach(c,tabs,e);}\n}'
    s=replace(s,anchor,'attach(c,tabs,e);}\n let payment=c.spawn((ImageNode::new(server.load("original_ui/ShopButtons2.Payment.png")),Node{height:Val::Percent(100.*crate::menu_fidelity::shop_tab_ratio().min(1.)),aspect_ratio:Some(1.),max_width:Val::Percent(16.),..default()},bevy::ui::FocusPolicy::Pass)).id();attach(c,tabs,payment);\n}')
    s=s.replace('max_width:Val::Percent(19.)','max_width:Val::Percent(16.)')
assert 'attach(c,band,bg)' in s and 'attach(c,canvas_parent,canvas)' in s
assert s.index('attach(c,band,bg)') < s.index('attach(c,canvas_parent,canvas)')
assert 'if !matches!(s.screen,Screen::Shop|Screen::Forge){let bg=' in s
assert 'shop_items_source_rect()' in s
assert s.count('forge_resource_values(c,strip,server,p.forge_materials);')==1
assert s.index('forge_resource_values(c,strip,server,p.forge_materials);') < s.index('if let Some(i)=selected')
assert 'shop_battle_size_preview(c,root,pv,left+pw*0.5);' in s
assert 'else if !is_forge{preview(c,root,pv,left,preview_y,pw,preview_h);}' in s
assert 'let controls=if is_forge{detail}else{' in s
# Retain the exact source panel extent, not the current screen aspect.
# The port uses a centered anchor and converts Unity's upward Y into UI Y.
s += r'''
fn shop_battle_size_preview(c:&mut Commands,p:Entity,pv:&Preview,center_x:f32){
 let h=100.*crate::menu_preview::SHOP_PREVIEW_FRACTION;
 let w=h*1536./2730.;
 let root=c.spawn((rect(center_x-w*0.5,84.-h,w,h),ZIndex(-1),bevy::ui::FocusPolicy::Pass)).id();attach(c,p,root);
 let image=c.spawn((PreviewView,ImageNode::new(pv.image.clone()),Node{width:Val::Percent(100.),height:Val::Percent(100.),..default()},bevy::ui::FocusPolicy::Pass)).id();attach(c,root,image);
}
fn shop_items_source_rect()->(f32,f32,f32,f32){
 let (cw,ch)=(2730.0,1536.0);
 let (w,h)=(850.0,1100.0);
 let (x,y)=(-2.0,41.4);
 (100.0*(cw*0.5+x-w*0.5)/cw,
  100.0*(ch*0.5-y-h*0.5)/ch,
  100.0*w/cw,100.0*h/ch)
}
// Screenshot-derived open forge panel placement, on the same centered
// reference canvas as the normal shop. Keep the properties panel adjacent
// to the right scroll and do not change the underlying recipe state.
// Preserve the original material balances verbatim; this is a
// presentation adapter, not an economy or recipe calculation.
const FORGE_RESOURCE_ICONS:[&str;3]=["MiscSprites.forge_green","MiscSprites.forge_red","MiscSprites.forge_purple"];
fn forge_resource_font(value:i64)->f32{
 (58./value.to_string().chars().count().max(1) as f32).clamp(4.5,11.)
}
fn forge_resource_values(c:&mut Commands,p:Entity,server:&AssetServer,balances:[i64;3]){
 for (i,(value,art)) in balances.into_iter().zip(FORGE_RESOURCE_ICONS).enumerate(){
  let slot=c.spawn((Node{flex_direction:FlexDirection::Row,align_items:AlignItems::Center,justify_content:JustifyContent::Center,column_gap:Val::Px(2.),..rect(i as f32*100./3.,0.,100./3.,100.)},bevy::ui::FocusPolicy::Pass)).id();attach(c,p,slot);
  let icon=c.spawn((Node{width:Val::Px(16.),height:Val::Px(16.),flex_shrink:0.,..default()},ImageNode::new(server.load(format!("original_ui/{art}.png"))),bevy::ui::FocusPolicy::Pass)).id();attach(c,slot,icon);
  text(c,slot,value.to_string(),forge_resource_font(value),Color::WHITE);
 }
}
fn forge_selected_recipe(medium:bool)->&'static str{if medium{"Medium"}else{"Simple"}}
fn forge_requirement_slots(balance:[i64;3],cost:[i64;3])->Vec<(usize,i64,bool)>{
 cost.into_iter().enumerate().filter(|(_,v)|*v!=0).map(|(i,v)|(i,v,v>=0&&balance[i]>=v)).collect()
}
fn forge_recipe_requirements(c:&mut Commands,p:Entity,server:&AssetServer,balance:[i64;3],cost:[i64;3]){
 let slots=forge_requirement_slots(balance,cost);
 if slots.is_empty(){text(c,p,"0",10.,ink());return}
 for (i,value,available) in slots{
  let row=c.spawn((Node{width:Val::Percent(100.),flex_direction:FlexDirection::Column,align_items:AlignItems::Center,justify_content:JustifyContent::Center,row_gap:Val::Px(2.),..default()},bevy::ui::FocusPolicy::Pass)).id();attach(c,p,row);
  let icon=c.spawn((Node{width:Val::Px(18.5),height:Val::Px(18.5),flex_shrink:0.,..default()},ImageNode::new(server.load(format!("original_ui/{}.png",FORGE_RESOURCE_ICONS[i]))),bevy::ui::FocusPolicy::Pass)).id();attach(c,row,icon);
  text(c,row,value.to_string(),forge_resource_font(value),if available{ink()}else{Color::srgb(0.65,0.12,0.08)});
 }
}
// Use the original stripe and the maximum authored level scale as a
// provisional common UI denominator; the Unity bar normalization is unknown.
fn forge_aspect_fraction(value:i64,maximum:i64)->f32{
 if maximum<=0{return 0.}
 (value as f64/maximum as f64).clamp(0.,1.) as f32
}
fn forge_aspect_stripe(c:&mut Commands,p:Entity,server:&AssetServer,value:i64,level:i64){
 let Some([_,max])=crate::forge_economy::aspect_range(level.max(52))else{return};
 let bar=c.spawn((Node{width:Val::Percent(95.),height:Val::Px(4.),overflow:Overflow::clip(),flex_shrink:0.,..default()},bevy::ui::FocusPolicy::Pass)).id();attach(c,p,bar);
 let fill=c.spawn((Node{width:Val::Percent(100.*forge_aspect_fraction(value,max)),height:Val::Percent(100.),..default()},ImageNode::new(server.load("original_ui/ShopPieces.Stripe.png")),bevy::ui::FocusPolicy::Pass)).id();attach(c,bar,fill);
}
fn forge_effect_icon(id:&str)->Option<&'static str>{
 id.starts_with("PERK_ITEM_SPECIAL_BLEEDING_").then_some("Enchantments.EnchantmentBleeding")
}
fn forge_effect_row(c:&mut Commands,p:Entity,server:&AssetServer,content:&Content,id:&str,aspect:Option<i64>,level:i64){
 let row=c.spawn((Node{width:Val::Percent(100.),flex_direction:FlexDirection::Row,align_items:AlignItems::Center,column_gap:Val::Px(3.),..default()},bevy::ui::FocusPolicy::Pass)).id();attach(c,p,row);
 if let Some(art)=forge_effect_icon(id){let icon=c.spawn((Node{width:Val::Px(21.),height:Val::Px(21.),flex_shrink:0.,..default()},ImageNode::new(server.load(format!("original_ui/{art}.png"))),bevy::ui::FocusPolicy::Pass)).id();attach(c,row,icon);}
 let body=c.spawn((Node{flex_direction:FlexDirection::Column,flex_grow:1.,min_width:Val::Px(0.),..default()},bevy::ui::FocusPolicy::Pass)).id();attach(c,row,body);
 text(c,body,content.tr(id),11.,ink());
 if let Some(value)=aspect{text(c,body,value.to_string(),13.,ink());forge_aspect_stripe(c,body,server,value,level);}
}
// Ordinary recipes overwrite the saved ordinary effect; mythic effects
// live in a separate map. Do not claim a recipe-specific effect before RNG.
fn forge_saved_ordinary<'a>(p:&'a Profile,id:&str)->Option<&'a str>{
 p.enchantments.get(id).filter(|e|!crate::mythic_forge::is_mythic(e)).map(String::as_str)
}
fn forge_properties(c:&mut Commands,panel:Entity,server:&AssetServer,p:&Profile,content:&Content,it:&Item){
 let stored=forge_saved_ordinary(p,&it.id);
 let mythic=crate::mythic_forge::item_effect(p,&it.id);
 let mut shown=false;
 if let Some(id)=stored{
  // Match the existing runtime default for migrated saves without Aspect.
  forge_effect_row(c,panel,server,content,id,Some(p.enchantment_aspects.get(&it.id).copied().unwrap_or(1000).max(1)),p.level);
  let warning=c.spawn((Node{width:Val::Percent(100.),flex_shrink:0.,flex_direction:FlexDirection::Column,..default()},bevy::ui::FocusPolicy::Pass)).id();attach(c,panel,warning);
  text(c,warning,"При новом обычном зачаровании текущий эффект будет заменён.",10.,Color::srgb(0.55,0.12,0.06));
  shown=true;
 }else{
  // A native item can have built-in effects without a saved override.
  // Show their real IDs, without inventing a numeric power.
  let mut seen=std::collections::BTreeSet::new();
  for e in crate::enchant::for_item_with_aspect(&it.id,None,None,true){
   if crate::mythic_forge::is_mythic(&e.id)||!seen.insert(e.id.clone()){continue}
   forge_effect_row(c,panel,server,content,&e.id,None,p.level);shown=true;
  }
 }
 if let Some(id)=mythic{
  text(c,panel,format!("{} · {}/5",crate::mythic_forge::name(content,id),crate::mythic_forge::count(p,id)),11.,Color::srgb(0.35,0.12,0.5));shown=true;
 }
 if !shown{let empty=c.spawn((Node{align_items:AlignItems::Center,justify_content:JustifyContent::Center,..rect(2.,33.,96.,16.)},bevy::ui::FocusPolicy::Pass)).id();attach(c,panel,empty);text(c,empty,"Отсутствуют",16.,ink());}
}
fn forge_reference_panels(list_x:f32)->([f32;4],[f32;4]){
 let detail_w=19.2;
 let detail_x=list_x-detail_w;
 let recipe_w=24.0;
 ([detail_x-recipe_w+0.5,17.9,recipe_w,58.9],
  [detail_x,19.1,detail_w,56.3])
}
#[cfg(test)]
mod shop_source_panel_tests{
 use super::*;
 #[test]fn centered_shop_items_panel_keeps_source_extent_and_offset(){
  let (x,y,w,h)=shop_items_source_rect();
  assert!((w*27.3-850.).abs()<0.001);
  assert!((h*15.36-1100.).abs()<0.001);
  assert!(((x+w/2.)*27.3-1363.).abs()<0.001);
  assert!(((y+h/2.)*15.36-726.6).abs()<0.001);
  assert!(x>=0.&&y>=0.&&x+w<=100.&&y+h<=100.-235./1536.*100.);
 }
 #[test]fn forge_resource_icons_and_numeric_font(){
  assert_eq!(FORGE_RESOURCE_ICONS,["MiscSprites.forge_green","MiscSprites.forge_red","MiscSprites.forge_purple"]);
  assert_eq!(forge_resource_font(0),11.);
  assert!(forge_resource_font(1000004103)<forge_resource_font(10));
  assert!(forge_resource_font(i64::MAX)>=4.5);
 }
 #[test]fn authored_aspect_range_and_stripe_follow_source_scale(){
  assert_eq!(crate::forge_economy::aspect_range(1),Some([25,85]));
  assert_eq!(crate::forge_economy::aspect_range(52),Some([1837,1897]));
  assert_eq!(forge_aspect_fraction(-1,1897),0.);
  assert_eq!(forge_aspect_fraction(1900,1897),1.);
  assert_eq!(forge_aspect_fraction(50,100),0.5);
 }
 #[test]fn recipe_selection_is_transient_and_uses_original_ids(){
  assert_eq!(forge_selected_recipe(false),"Simple");
  assert_eq!(forge_selected_recipe(true),"Medium");
  let mut session=Session::default();
  assert!(!session.forge_medium_recipe);
  session.go(Screen::Forge);
  session.forge_medium_recipe=true;
  session.go(Screen::Shop);
  session.go(Screen::Forge);
  assert!(!session.forge_medium_recipe);
 }
 #[test]fn recipe_requirements_follow_material_index_and_balance(){
  assert_eq!(forge_requirement_slots([10,20,30],[10,0,31]),vec![(0,10,true),(2,31,false)]);
  assert_eq!(forge_requirement_slots([0;3],[0;3]),vec![]);
  assert_eq!(forge_requirement_slots([10;3],[-1,11,10]),vec![(0,-1,false),(1,11,false),(2,10,true)]);
 }
 #[test]fn recipe_ui_cost_matches_actual_debit_and_checks_balance(){
  let content=crate::content::Content::load();
  let item=content.items.iter().find(|it|it.kind=="Weapon").unwrap();
  let mut p=Profile::default();
  p.owned.insert(item.id.clone(),0);
  p.forge_materials=[i64::MAX;3];
  let charge=crate::forge_economy::cost(&p,item,"Simple").unwrap();
  assert!(crate::forge_economy::afford(&p,charge).is_ok());
  let before=p.forge_materials;
  crate::forge_economy::ordinary(&mut p,item,"Simple").unwrap();
  assert_eq!(p.forge_materials,std::array::from_fn(|i|before[i]-charge[i]));
  assert!(crate::forge_economy::afford(&p,[-1,0,0]).is_err());
 }
 #[test]fn ordinary_reapplication_keeps_mythic_and_is_atomic_on_failure(){
  let content=crate::content::Content::load();
  let item=content.items.iter().find(|it|it.kind=="Weapon").unwrap();
  let mut p=Profile::default();
  p.owned.insert(item.id.clone(),0);
  p.forge_materials=[i64::MAX;3];
  assert!(forge_saved_ordinary(&p,&item.id).is_none());
  crate::forge_economy::ordinary(&mut p,item,"Simple").unwrap();
  assert!(forge_saved_ordinary(&p,&item.id).is_some());
  crate::forge_economy::mythic(&mut p,item,0).unwrap();
  let mythic=p.mythic_enchantments.clone();
  let old=p.enchantments.clone();
  let aspects=p.enchantment_aspects.clone();
  let rng=p.forge_rng;
  p.forge_materials=[-1;3];
  assert!(crate::forge_economy::ordinary(&mut p,item,"Medium").is_err());
  assert_eq!(p.enchantments,old);
  assert_eq!(p.enchantment_aspects,aspects);
  assert_eq!(p.mythic_enchantments,mythic);
  assert_eq!(p.forge_rng,rng);
  assert_eq!(p.forge_materials,[-1;3]);
  p.forge_materials=[i64::MAX;3];
  // A deliberately old value must not survive the next ordinary recipe.
  p.enchantment_aspects.insert(item.id.clone(),i64::MIN);
  let charge=crate::forge_economy::cost(&p,item,"Medium").unwrap();
  let before=p.forge_materials;
  crate::forge_economy::ordinary(&mut p,item,"Medium").unwrap();
  assert_ne!(p.enchantment_aspects[&item.id],i64::MIN);
  let [lo,hi]=crate::forge_economy::aspect_range(p.level).unwrap();
  assert!((lo..=hi+1).contains(&p.enchantment_aspects[&item.id]));
  assert_eq!(p.mythic_enchantments,mythic);
  assert_eq!(p.forge_materials,std::array::from_fn(|i|before[i]-charge[i]));
 }
 #[test]fn confirmed_bleeding_icon_does_not_replace_other_effects(){
  assert_eq!(forge_effect_icon("PERK_ITEM_SPECIAL_BLEEDING_WEAPON"),Some("Enchantments.EnchantmentBleeding"));
  assert_eq!(forge_effect_icon("PERK_ITEM_SPECIAL_TIME_BOMB_WEAPON"),None);
 }
 #[test]fn forge_reference_panels_stay_next_to_right_scroll(){
  let (x,_,w,_)=shop_items_source_rect();
  let right=x+608./2730.*100.;
  let (recipe,properties)=forge_reference_panels(right);
  assert!(recipe[0]>0.&&right+w<100.);
  assert!((properties[0]+properties[2]-right).abs()<0.001);
  assert!((recipe[0]+recipe[2]-properties[0]-0.5).abs()<0.001);
  for [_,y,_,h] in [recipe,properties]{assert!(y>=0.&&y+h<100.-235./1536.*100.);}
 }
}
'''
# Expose the retained implementation, not a guessed sprite assignment.
# This compact diagnostic includes actual list navigation/state/icon bindings.
list_markers=("scroll","arrow","owned","equipped","item_icon","let lr","let list_","Act::Select","enchant","recipe","forge","Act::Go","properties")
list_lines=[{"line":i,"source":line.strip()[:1200]} for i,line in enumerate(s.splitlines(),1)
            if any(marker.lower() in line.lower() for marker in list_markers)]
report["shop_list_source_excerpt"]=list_lines[:60]
# Expose the exact retained forge/controller lines required to bind
# recipe ranges and stored effects without guessing at profile fields.
forge_lines=[{"line":i,"source":line.strip()} for i,line in enumerate(s.splitlines(),1)
             if any(k in line.lower() for k in ("recipe","enchant","forge","mythic"))]
print("RF_FORGE_SOURCE",json.dumps(forge_lines[:65],ensure_ascii=False))
for rel in ("src/enchant.rs","src/profile.rs","src/forge_economy.rs"):
    relevant=[{"line":i,"source":line.strip()[:1800]} for i,line in enumerate(source(rel).splitlines(),1)
              if any(k in line.lower() for k in ("recipe","enchant","forge","material"))]
    print("RF_FORGE_BINDINGS",rel,json.dumps(relevant[:80],ensure_ascii=False))
report["changes"].append("Equipment list: independently display original ownership and equipped marks. Forge: properties title and recipe picker in its own scroll.")
print("RF_SHOP_LIST_SOURCE",json.dumps(list_lines[:60],ensure_ascii=False))
report["shop_items_source_geometry"]={"canvas":[2730,1536],"size":[850,1100],
 "anchored_position":[-2,41.4],"anchor_policy":"centered native port; Unity dynamic panel animation not recovered"}
write(p,s)
report["shop_reference"]={"screenshot_pixels":[1536,691],"category_band_top_px":585,"category_band_width":"full usable viewport","action_button_top_px":143,"action_button_height_px":50,"action_button_gap_px":14,"source_canvas":[2730,1536],"limitations":"Approximate screenshot measurements; source sprites unchanged; device comparison pending."}
report["changes"].append("Shop: original bottom fader spans the usable viewport behind the centered source canvas; action spacing follows the user reference.")
report["changes"].append("Shop item scroll: explicit source panel extent and anchored offset on the uniform reference canvas; other equipment screens retain their previous layout.")
report["changes"].append("Shop preview: standard battle world-unit scale on a larger transparent square, fixed feet anchor, unchanged item list and category-dependent tap rectangles. No per-equipment geometry multiplier; Home, Inventory and Fight unchanged.")
report["changes"].append("Shop child playback: import source four-node tracks and child geometry; render finite Shogun and Glaivebow start stages with reconstructed parent Animation alignment; retain ShakeScreen parameters and kernel tests.")
report["changes"].append("Shop demo: preview-local ShakeScreen decay applied to mesh and sprite layers, finite shake tails and reset of cue/flex state on selection. Glaivebow middle phase is imported only for an explicitly verified finite source successor in the same parent space; all other paths remain unresolved.")
report["unresolved"].append("Native shop shake display factors/clock, exact child parent alignment, unsupported projectile graph and FireBatonsFlame still require original/device verification. See shop_entry_clips.unresolved for rejected arrow continuation. No guessed ballistic velocity or gameplay damage.")
report["changes"].append("Shop VFX: source atlas sequences at authored frame/start/end, named node anchors, scale, rate, bounded loops and StopEffect; finite visual tails before returning to idle.")
report["changes"].append("Shop entry: shared original effect, sound, child and shake playback with isolated entry/trial lifetimes; simple exact matching weapon subtype conditions accepted. Preserved downstream Home overlay anchor. Source XML audit for remaining projectile producers.")
report["changes"].append("Shop entry effects: preserve authored pre-window frame age and position from full original entry clips; conditional StopEffect is not applied unconditionally. Report exact missing atlas sequences and IDs of missing/partial weapon geometry. Trimmed trial pre-window events remain unresolved.")
report["changes"].append("Glaivebow and RifleShot: exact named child transitions, self-node alignment, authored velocity, atlas visuals and preview viewport exit, when matching source assets and nodes exist. Rifle collision-only geometry is not substituted with a fake visible weapon. FireBatonsFlame audit includes Name conditions.")
report["unresolved"].append("The preview uses viewport exit and a safety-bounded flight rather than native arena wall/Strike deletion; velocity follows the existing port's 60 Hz conversion. Exact source payload/atlas coverage and device timing require verification.")
report["changes"].append("FireBatonsFlame: source SkeletonMagic four-node track, parent Animation alignment, exact Birth and AnimationEnd lifetime; collision-only preview child with original parent flame atlas, no simulated damage. Add regression tests for all three projectile families and classify missing equipment by source visual status.")
report["unresolved"].append("Native attachment rotation/size, shaders, conditional Hit effects and device playback require further verification. No replacement geometry is fabricated.")
report["changes"].append("Shop triangle loader: original ordered Node1/Node2/Node3 null return; unresolved figures skipped without replacement geometry or cross-model scans.")
knuckles_status=report["shop_geometry_recovery"]["WEAPON_KNUCKLES"]
if knuckles_status["native_null_policy_verified"]:
    report["changes"].append("WEAPON_KNUCKLES: source null-skip topology accepted; rendered and skipped counts tracked separately; live device parity pending.")
elif not knuckles_status["recovered"]:
    report["unresolved"].append("WEAPON_KNUCKLES: "+str(knuckles_status["reason"]))
report["changes"].append("Ranged Mine: authored peaceful and TryOn child geometry replaces the legacy held sprite in Shop trials; geometry and item-specific clips remain separately audited.")
report["unresolved"].append("Mine preview has no combat strike target; strike-only explosion and native shop stage timing remain unverified. Device rendering still requires validation.")
report["changes"].append("Shop TryOn: original weapon demo aliases bounded by authored frame ranges and finite AnimationEnd; dispatch named source sounds once across skipped render frames.")
report["unresolved"].append("Shop TryOn conditional/random/looped sound, unsupported effects and child-player actions, and exact original event dispatcher remain deferred; supported source events are imported. No damage or gameplay side effects are simulated.")
report["changes"].append("Shop flexible weapons: independent source-model constraint solver at 60 Hz, interpolated output and original depth samples; no combat reactions.")
report["unresolved"].append("Preview chain solver is the existing port, not verified native Unity dynamics. Additional authored chain channel identities and missing composite flex graphs remain unresolved.")
report["changes"].append("Shop weapon rig: select exact extended Itu geometry for 75-node poses; source LCC for entry from 67-node layout; audit flexible model node names without assuming channel order.")
report["unresolved"].append("Flexible weapon channel ordering, independent chain dynamics and unused Itu sheath anchors are not yet bound. No claim of on-device sheath parity.")
report["changes"].append("Shop entry: import named original XML PeacefulStart clips with exact catalog identity and bounded original frame ranges; play once before returning to idle. Missing clips remain explicitly unresolved.")
report["unresolved"].append("Original shop event sequencing, MidFrames timing, model attachments, portal/audio and exact clip coverage on device remain unverified; preview uses the existing 30 fps importer.")
report["changes"].append("Shop fitting: real-time 120 ms smoothstep between retained rig samples and framing transforms, including return from trial; no modification of combat animation or saved equipment.")
report["unresolved"].append("Shop blend curve is a native presentation approximation, not recovered Unity timing; actual model switching is immediate and original device parity remains unverified.")
report["unresolved"].append("Shop preview framing and tap-to-trial are compatibility choices; original shop camera, exact trial trigger and clipping of very long weapon animations require device verification.")
report["changes"].append("Equipment: original reference canvas and panel dimensions, no invented yellow cell background or duplicate name, original star and scroll sprites, separate actions and detail panel, six category graphics if retained.")
report["forge_reference"]={"screenshot_pixels":[1850,832],"recipe_visible_bounds":[389,149,360,490],"properties_visible_bounds":[748,159,286,469],"item_scroll_visible_bounds":[1023,95,458,598],"placement":"estimated from screenshot, centered 2730:1536 canvas; not recovered Animator curves","top_panel":True,"menu_wheel":True}
report["forge_resource_strip"]={"art":forge_strip_art,"rect_percent":[27.5,0,28.8,10.6],"balances":"existing profile values, unchanged","icons":["MiscSprites.forge_green","MiscSprites.forge_red","MiscSprites.forge_purple"],"back":"existing Shop navigation action and original dark button skin"}
report["changes"].append("Forge: restored top material balance strip with original icons and actual profile values; retain saved effect name and Aspect, confirmed bleeding icon, explicit empty state, one return button and separate real recipe requirements and apply labels. The shop-only preview and equipment action container are excluded from the three-panel forge view.")
report["changes"].append("Forge recipe requirements: typed original XML prices with original material icons and affordability gating using the same economy methods as purchase. No price or RNG formula is modified.")
report["changes"].append("Forge properties: saved ordinary effect replacement warning; regression covers successful replacement, preservation of mythic effects and unchanged state/RNG on rejected purchase.")
report["changes"].append("Forge recipe selection is a transient Session field; only one ordinary recipe is shown, selecting its tier does not debit materials, and the apply action is located in the properties panel.")
report["changes"].append("Recipe range uses the same authored level scale and relative range as roll_aspect; stored Aspect is rendered with the imported stripe. Native RNG arithmetic is unchanged.")
report["unresolved"].append("Other effect icons and original animated recipe switching remain pending. The port source scale gives level 52 base 1867, range 1837–1897; exact parity with reference APK variant still requires verification. Stripe normalization is provisional; inherited effects currently show names without numeric Aspect. Replacement warning is presentation-only.")
report["changes"].append("Forge: same full-width source fader and original item scroll extent as Shop, with screenshot-derived recipe and properties panel placement; existing recipe costs and effects unchanged.")
report["unresolved"] += ["Original Unity runtime animator and dynamic open state not fully recovered; native placement uses original panel sizes and reference screenshots.","Native service controllers, payment, and exact forge recipe selector/stat bar are not ported in this overlay.","No on-device pixel comparison yet."]
save("analysis/original_equipment_ui_report.json",report)
print("Original equipment UI overlay applied:",json.dumps(report,ensure_ascii=False))
