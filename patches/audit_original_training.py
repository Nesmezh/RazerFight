#!/usr/bin/env python3
"""Read-only DojoScene audit: verify original model bytes and native method candidates."""
import argparse, bisect, collections, hashlib, json, re, struct, sys, zipfile
import xml.etree.ElementTree as ET
from pathlib import Path
import UnityPy
from audit_original_rendering import Native, sha
from dojo_model_decode import parameters, decode

from original_training_models import models
from original_training_native_trace import trace
from original_training_special_trace import special_trace
from original_training_initialization import trace_initialization
from original_training_descriptors import write as write_descriptors

INTEREST = re.compile(r"dojo|punch.?bag|punching.?bag|training|practice|sparring|immortal|invincib|btn_enemy|btn_fighter", re.I)
def methods_from_dump(path):
    owner=""
    pending=None
    rows=[]
    for line in path.read_text(encoding="utf-8").splitlines():
        c=re.search(r"\b(?:class|struct|interface|enum)\s+([\w.$<>]+)",line)
        if c and not line.lstrip().startswith("//") and not line.rstrip().endswith(";"):
            owner=c.group(1)
        m=re.search(r"//\s*RVA:\s*(0x[0-9a-fA-F]+|-1)\s+Offset:\s*\S+\s+VA:\s*(0x[0-9a-fA-F]+|-1)",line)
        if m:
            pending=int(m.group(2),16) if m.group(2)!="-1" else None
            continue
        if pending is None or not line.strip() or line.lstrip().startswith("//") or line.lstrip().startswith("["): continue
        if "(" in line and pending>0: rows.append((pending,owner,line.strip()))
        pending=None
    return rows

def native_report(n, dump):
    rows=methods_from_dump(dump)
    index=collections.defaultdict(list)
    for a,c,s in rows:
        try: n.read(a,4,True)
        except ValueError: continue
        index[a].append({"class":c,"signature":s})
    starts=sorted(index)
    chosen=[a for a in starts if any(INTEREST.search(x["class"]+" "+x["signature"]) for x in index[a])]
    dojo=[a for a in starts if any(x["class"]=="DojoScene" for x in index[a])]
    if not dojo: raise ValueError("DojoScene methods not resolved")
    regions=[]
    # Adjacent metadata starts bound a candidate window, not proven function sizes.
    for a in sorted(set(dojo)|set(chosen)):
        i=bisect.bisect_right(starts,a)
        if i==len(starts): continue
        size=min(starts[i]-a,16384)
        if size<4: continue
        try: r=n.region(a,"dojo_method_candidate",size-size%4)
        except ValueError: continue
        r["metadata"]=index[a]
        r["next_metadata_start"]=hex(starts[i])
        r["window_capped"]=starts[i]-a>size
        for edge in r["calls"]:
            edge["metadata"]=index.get(int(edge["target"],16),[])
        # Retain exact disassembly for DojoScene, and source string references
        # and call edges for other candidates to keep evidence compact.
        if a not in dojo: r.pop("assembly",None)
        regions.append(r)
    literals=[]
    for i in range(n.sections[0][1]//8):
        try: s=n.literal(i)
        except (ValueError,UnicodeError,struct.error): continue
        if INTEREST.search(s): literals.append({"index":i,"value":s})
    return {"dojo_method_count":len(dojo),"candidate_count":len(chosen),"regions":regions,"literal_candidates":literals}

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--apk",type=Path,required=True)
    p.add_argument("--dump",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    a=p.parse_args()
    a.out.mkdir(parents=True,exist_ok=True)
    with zipfile.ZipFile(a.apk) as z:
        md=z.read(next(x for x in z.namelist() if x.endswith("/global-metadata.dat")))
        elf=z.read("lib/arm64-v8a/libil2cpp.so")
        n=Native(elf,md)
        m=models(z,md,a.out)
        controller=trace(n,methods_from_dump(a.dump))
        (a.out/"original_training_controller.json").write_text(json.dumps(controller,indent=2),encoding="utf-8")
        print("DOJO_CONTROLLER_ROOTS",json.dumps([{k:r[k] for k in ('address','label','metadata','sha256','direct_branches')} for r in controller['regions'] if r['depth']==0],ensure_ascii=True))
        # Print the exact two downstream stage wrappers for targeted review.
        for region in controller["regions"]:
            if region["address"] in {"0x34ec2e4","0x34f0d30","0x34eee70","0x34eeeac","0x34e92e8","0x33a849c","0x318b078"}:
                print("DOJO_STAGE_EVIDENCE",json.dumps({k:region[k] for k in ("address","metadata","sha256","assembly","direct_branches","literals")},ensure_ascii=True))
        print("DOJO_SHARED_PHYSICS",json.dumps([{k:r[k] for k in ("address","length","sha256","metadata")} for r in controller["shared_physical_kernels"]]))
        for region in controller["regions"]:
            if region["address"] in {"0x33a1e38","0x3470624","0x3470ba0","0x347f9f8","0x33a8c4c","0x345710c","0x3456db4"}:
                print("DOJO_PHYSICS_CHAIN",json.dumps({k:region[k] for k in ("address","metadata","sha256","assembly","direct_branches","literals")},ensure_ascii=True))
        for region in controller["shared_physical_kernels"]:
            if region["address"] in {"0x354aae0","0x354ac04","0x3321304","0x3320724","0x3320688","0x32b5e74","0x32b8228","0x3326234","0x33264a0","0x354ab10","0x354ada4","0x354b308","0x354ae5c"}:
                print("DOJO_SUSPENSION_EVIDENCE",json.dumps(region,ensure_ascii=True))
        for region in controller["shared_physical_kernels"]:
            if region["address"] in {"0x3124d28","0x31b59dc","0x306d380","0x339becc","0x339c008"}:
                print("DOJO_CONTACT_EVIDENCE",json.dumps({k:region[k] for k in ("address","metadata","sha256","calls")},ensure_ascii=True))
        special=special_trace(n,methods_from_dump(a.dump))
        (a.out/"original_training_special.json").write_text(json.dumps(special,indent=2),encoding="utf-8")
        for layer in special["levels"]:
            print("DOJO_SPECIAL_CALLERS",json.dumps({"depth":layer["depth"],"count":len(layer["callers"]),
                "truncated":layer["next_frontier_truncated"],"candidates":[{k:v for k,v in row.items() if k!="region"}
                for row in layer["callers"] if row["name_match"] or row["interesting_literals"]][:60]},ensure_ascii=True))
        initialization=trace_initialization(n,methods_from_dump(a.dump))
        (a.out/"original_training_initialization.json").write_text(json.dumps(initialization,indent=2),encoding="utf-8")
        print("DOJO_INIT_LITERAL_REFS",json.dumps(initialization["literal_references"],ensure_ascii=True))
        print("DOJO_INIT_MASS_WRITERS",json.dumps(initialization["mass_candidates"],ensure_ascii=True))
        print("DOJO_INIT_REVERSE_CALLERS",json.dumps(initialization["reverse_callers"],ensure_ascii=True))
        post=initialization["post_reset_and_disciple"]
        for row in post:
            if row["depth"]==0 or row["address"] in {"0x32b70e8","0x3326128"}:
                print("DOJO_MODEL_POST_RESET",json.dumps(row,ensure_ascii=True))
        reset_proof=[]
        for address,size,digest in [
            (0x32b70e8,0x354,"1eedd0cecd483e1c1005510a2b911d80a1bff4ad7145c8b46b2a65f06b2442c0"),
            (0x3326128,0x10c,"c1bd18256aa255391f8443bd3551d7b411581c2e03f2a730410edfa4b4d5f0d6"),
            (0x32b46b4,0x7c,"62613e8cf2a9283c2d24a5748358fc08e89a147a7917a7043e24dd05a0f83dd4"),
            (0x349a874,0xa4,"be139ed4ae8143526b88df0dd7a68080cea8a383b933182075fb2d502d10433d"),
            (0x32b6f88,0x160,"f75bea75074136db151f8bd99adf6a0a3147d2241265839f94eb145ec2060460"),
            (0x31db134,0x184,"47d61049676d1f49c69fd4089bd0b631d3dec03468d9474e5e1a98efccbc9c4d"),
            (0x33cb788,0xfc,"1bd2eb516731cca2c9adeee6556e194f46503d0f17c209f0912c132dee560107"),
            (0x332051c,0x3c,"039bab19086073157d6d5b431b3c6fd42234421da96fda4a029f38eb21e7fa26"),
            (0x3321194,0x120,"90b21ddacac27d51f15f92cb130f629c39653f7a6647802f0162c8b1dd5cac85"),
            (0x31d8d04,0x1d8,"c68e3502d852cc6a8dd13df74f9a41440dc9dcd626f1ff2b78e7fa2c7f0c6cd1"),
            (0x3083dc0,0x9c,"0b43e49c86f4b743e0c40dbd436a8a299b091dae1ced447fe853d53b52f6f130")]:
            reset_proof.append(n.region(address,"native reset or icon selection",size,digest))
        (a.out/"original_training_reset_proof.json").write_text(json.dumps(reset_proof,indent=2),encoding="utf-8")
        for row in initialization["regions"]:
            if row["address"] in {"0x349a874","0x3321194","0x30349a0","0x33c1af0","0x33c1dc0","0x33c1524","0x1d0f680","0x1d1068c"}:
                print("DOJO_INIT_TARGET",json.dumps(row,ensure_ascii=True))
        cloth_regions=[]
        for address,size,digest in [
            (0x3320af0,0x210,"e6b49fc11baef41d4de896a0a47ad6f9de8506400d2d7c6f94ec1b7df364c496"),
            (0x31fe218,0x98,"39c31d648a35a41653254c9bd684a553aa33b8b05acba0500252fd8b025cfffa"),
            (0x3549d0c,0x60,"08eb986cee5ef8454378e969e317c813966d62b6b11a10b7018fed5a85a5c7aa")]:
            cloth_regions.append(n.region(address,"source cloth initialization",size,digest))
        (a.out/"original_training_cloth_init.json").write_text(json.dumps(cloth_regions,indent=2),encoding="utf-8")
        for r in cloth_regions:
            print("DOJO_CLOTH_INIT_EVIDENCE",json.dumps(r,ensure_ascii=True))
        camera=[]
        for address,size,digest in [
            (0x33a10f0,0x24,"6dd88e3cbc1fd2665dd1ed16f9307729cbbf55a6c805ec26fa59b50f4c7f4056"),
            (0x30bced4,0x94,"d5111b0a3737698815502a2d217a9a725d080a7ac593663cce6e56b9d7fab82c"),
            (0x318a060,0x5a4,"760c675144cdebf8a4ba3816a6d76d917588cb4aec567ee707cc19e4e5f18de4")]:
            camera.append(n.region(address,"source camera pair binding",size,digest))
        (a.out/"original_training_camera_pair.json").write_text(json.dumps(camera,indent=2),encoding="utf-8")
        for r in camera:
            print("DOJO_PAIR_CAMERA_EVIDENCE",json.dumps({k:r[k] for k in ("address","sha256","assembly","calls")},ensure_ascii=True))
        level=z.read("assets/bin/Data/level3")
        scene=[]
        for o in UnityPy.load(level).objects:
            if o.type.name in {"GameObject","RectTransform","MonoBehaviour","Canvas"}:
                scene.append({"path_id":o.path_id,"type":o.type.name,"sha256":sha(o.get_raw_data()),"raw_hex":o.get_raw_data().hex()})
        # Resolve serialized GameObject names and original transform IDs
        # rather than inferring the switch placement from screenshot proportions.
        switch_objects=[]
        for o in UnityPy.load(level).objects:
            if o.type.name!="GameObject": continue
            try:
                obj=o.read()
                name=obj.m_Name
                if not re.search(r"dojo|punch|bag|disciple|enemy|spar|switch|train|button",name,re.I): continue
                switch_objects.append({"path_id":o.path_id,"name":name,"components":str(obj.m_Component)})
            except (AttributeError,ValueError,TypeError):
                continue
        (a.out/"original_training_switch_objects.json").write_text(json.dumps(switch_objects,indent=2,ensure_ascii=True),encoding="utf-8")
        print("DOJO_SWITCH_OBJECTS",json.dumps(switch_objects[:100],ensure_ascii=True))
        # Only names actually present in source metadata or serialized files.
        # UI prefabs may be outside level3; do not mistake the scene root for the switch.
        ui_names=[]
        for i in range(n.sections[0][1]//8):
            try: value=n.literal(i)
            except (ValueError,UnicodeError,struct.error): continue
            if re.search(r"disciple|punch.?bag|dojo.?pack|dojo.?buttons|btn_(enemy|fighter|opponent|dummy|training|switch|rival)",value,re.I):
                ui_names.append({"index":i,"value":value})
        (a.out/"original_training_ui_literals.json").write_text(json.dumps(ui_names,indent=2,ensure_ascii=True),encoding="utf-8")
        print("DOJO_UI_LITERAL_EVIDENCE",json.dumps(ui_names,ensure_ascii=True))
        template_records=[]
        for path in z.namelist():
            if not path.lower().endswith((".xml",".zml")):continue
            raw=z.read(path)
            if b"Dojo_Disciple" not in raw and b"RandomAquiredItem" not in raw:continue
            try:tree=ET.fromstring(raw)
            except ET.ParseError:continue
            for node in tree.iter():
                if any(v=="Dojo_Disciple" for v in node.attrib.values()):
                    template_records.append({"path":path,"sha256":sha(raw),"tag":node.tag,"xml":ET.tostring(node,encoding="unicode")})
        (a.out/"original_training_disciple_template.json").write_text(json.dumps(template_records,ensure_ascii=True,indent=2),encoding="utf-8")
        print("DOJO_DISCIPLE_TEMPLATE",json.dumps(template_records,ensure_ascii=True))
        descriptors=write_descriptors(z,a.out)
        perk_ids={p["attributes"]["Name"] for t in descriptors["disciple_templates"] for c in t["children"] if c["tag"]=="Perks" for p in c["children"] if p["tag"]=="Perk"}
        perk_records=[]
        for path in z.namelist():
            if not path.lower().endswith((".xml",".zml")):continue
            raw=z.read(path)
            if not any(id.encode() in raw for id in perk_ids):continue
            try:tree=ET.fromstring(raw)
            except ET.ParseError:continue
            for node in tree.iter():
                if node.get("Name") in perk_ids:
                    perk_records.append({"path":path,"sha256":sha(raw),"tag":node.tag,"xml":ET.tostring(node,encoding="unicode")})
        (a.out/"original_training_disciple_perks.json").write_text(json.dumps(perk_records,ensure_ascii=True,indent=2),encoding="utf-8")
        print("DOJO_DISCIPLE_PERK_DEFINITIONS",json.dumps(perk_records,ensure_ascii=True))
        print("DOJO_DISCIPLE_MOVE_DEFINITIONS",json.dumps(descriptors["disciple_move_definitions"],ensure_ascii=True))
        print("DOJO_DISCIPLE_MOVE_REQUIREMENTS",json.dumps(descriptors["disciple_move_requirements"],ensure_ascii=True))
        print("DOJO_DISCIPLE_VISUAL_ITEMS",json.dumps(descriptors["disciple_source_items"],ensure_ascii=True))
        print("DOJO_DISCIPLE_INHERITANCE",json.dumps(descriptors["disciple_templates"],ensure_ascii=True))
        print("DOJO_TRAINING_FIGHTS",json.dumps(descriptors["fights"],ensure_ascii=True))
        print("DOJO_DISCIPLE_WEAPON_REFS",json.dumps(descriptors["explicit_weapon_references"],ensure_ascii=True))
        print("DOJO_CLICK_ASSET_PATHS",json.dumps([name for name in z.namelist() if "snd_click_1" in name.lower()],ensure_ascii=True))
        config=[]
        for path in z.namelist():
            if not path.lower().endswith((".xml",".zml")): continue
            raw=z.read(path)
            if not INTEREST.search(path) and not re.search(rb"punch.?bag|punching.?bag|DojoScene|btn_punching_bag",raw,re.I): continue
            config.append({"path":path,"sha256":sha(raw),"matches":[{"offset":x.start(),"context":raw[max(0,x.start()-100):x.end()+100].decode("utf-8","replace")} for x in re.finditer(rb"punch.?bag|punching.?bag|DojoScene|btn_punching_bag",raw,re.I)][:50]})
        result={"models":m,"native_sha256":sha(elf),"metadata_sha256":sha(md),"unity_sha256":sha(z.read("lib/arm64-v8a/libunity.so")),"scene":{"path":"assets/bin/Data/level3","sha256":sha(level),"objects":scene},"configs":config,"native":native_report(n,a.dump),"limitations":["Candidate method windows and string references do not establish gameplay semantics.","Model selection, button placement, weapon selection and damage rules require native control-flow verification. No gameplay changes."]}
    (a.out/"original_training.json").write_text(json.dumps(result,ensure_ascii=True,indent=2),encoding="utf-8")
    print("DOJO_MODEL_EVIDENCE",json.dumps(m,ensure_ascii=True))
    print("DOJO_NATIVE_EVIDENCE",json.dumps({k:v for k,v in result["native"].items() if k!="regions"},ensure_ascii=True))
    print("DOJO_CONFIG_PATHS",json.dumps([r["path"] for r in config],ensure_ascii=True))

if __name__=="__main__":
    main()
