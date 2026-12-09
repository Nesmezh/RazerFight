#!/usr/bin/env python3
"""Read-only DojoScene audit: verify original model bytes and native method candidates."""
import argparse, bisect, collections, hashlib, json, math, re, struct, sys, zipfile
import xml.etree.ElementTree as ET
from itertools import combinations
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

def wind_flight_shape(clip):
    """Measure authored shape changes independently of world position and rotation."""
    import base64

    frames=clip["frame_index"]
    if len(frames)<2 or any(frame["node_count"]!=69 for frame in frames):
        raise ValueError("unexpected wind flight frame dimensions")
    payload=base64.b64decode(clip["raw_base64"],validate=True)
    pairs=list(combinations(range(4,69),2))
    distances=[]
    for frame in frames:
        values=struct.unpack_from("<207f",payload,frame["offset"])
        points=list(zip(values[::3],values[1::3],values[2::3]))
        distances.append([math.dist(points[a],points[b]) for a,b in pairs])
    spans=[max(lengths)-min(lengths) for lengths in zip(*distances)]
    epsilon=0.001 # Authored coordinate units; allow float roundoff.
    return {"clip_sha256":clip["payload_sha256"],"authored_frames":len(frames),
        "macro_channel_pairs":len(pairs),"shape_change_threshold":epsilon,
        "changing_pairs":sum(span>epsilon for span in spans),
        "max_pair_distance_change":max(spans)}


def projectile_geometry(z,md,out):
    """Extract named geometry/clip assets directly from the pinned APK.
    Edge matches are candidates until CreatePlayer/template/model binding
    and the native runtime node order have been resolved."""
    import math,base64
    from original_training_models import text_asset
    from original_training_descriptors import read,record,ITEMS,ITEMS_SHA
    moves=read(z,"assets/sfml_data/mod/gamedata/animations/moves.xml",
               "9fdcce0387db79376ca8506663f1f6de76cd07568e142ff3a9c2596b8c645d14")
    items=read(z,ITEMS,ITEMS_SHA)
    selected=[]
    for move in moves.findall("./Moves/Move"):
        templates=move.get("Template","").split("|")
        if not any(t.startswith(("MagicMissile","RangedMissile","RaidMissile","MissileStart","MissileFly")) for t in templates):
            continue
        if move.findall("./Intervals/Interval[@Type='Attack']/AttackingParts/Edge"):
            selected.append(move)
    # Explain every attack interval that the Rust catalogue generator
    # currently drops (missing required fields or ambiguous move|ID keys).
    candidate_rows=[]
    for move in selected:
        for interval in move.findall("./Intervals/Interval[@Type='Attack']"):
            edges=[e.get("Name","") for e in interval.findall("./AttackingParts/Edge") if e.get("Name")]
            if not edges:
                continue
            reasons=[]
            if not interval.get("ID"): reasons.append("missing interval ID")
            if not move.get("Name"): reasons.append("missing move name")
            if not move.get("FileName"): reasons.append("missing FileName")
            impulse=interval.find("Impulse")
            force=None
            if impulse is None:
                reasons.append("missing Impulse")
            else:
                try:
                    force=[float(impulse.get(axis,"0")) for axis in ("X","Y","Z")]
                except (TypeError,ValueError):
                    reasons.append("non-numeric Impulse")
                else:
                    if not all(math.isfinite(v) for v in force):
                        reasons.append("non-finite Impulse")
            candidate_rows.append({
                "move":move.get("Name",""),"id":interval.get("ID",""),
                "clip":Path(move.get("FileName","")).stem.casefold(),
                "edges":edges,"force":force,"reasons":reasons,
                "interval":record(interval),
            })
    candidate_groups={}
    for row in candidate_rows:
        if not row["reasons"]:
            candidate_groups.setdefault((row["move"],row["id"]),[]).append(row)
    duplicate_groups={f"{name}|{ident}":rows for (name,ident),rows in candidate_groups.items() if len(rows)>1}
    incomplete=[row for row in candidate_rows if row["reasons"]]
    print("DOJO_PROJECTILE_CATALOG_GAPS",json.dumps({
        "candidate_intervals":len(candidate_rows),
        "valid_unique_keys":sum(1 for rows in candidate_groups.values() if len(rows)==1),
        "duplicate_key_count":len(duplicate_groups),
        "duplicate_keys":duplicate_groups,
        "incomplete_count":len(incomplete),
        "incomplete":incomplete,
    },ensure_ascii=True),flush=True)
    clips={Path(m.get("FileName","")).stem.casefold() for m in selected if m.get("FileName")}
    # Keep complete child move and CreatePlayer records, including locks,
    # aliases, named child, copy-parent types, alignment and frame range.
    creators=[]
    for m in moves.findall("./Moves/Move"):
        children=m.findall("./Actions/CreatePlayer")
        if children and any(c.findall("./Item[@Type='Skeleton']") for c in children):
            creators.append(record(m))
    referenced={i.get("Name") for m in moves.findall("./Moves/Move")
        for i in m.findall("./Actions/CreatePlayer/Item") if i.get("Name")}
    source_items=[record(i) for i in items.iter("Item") if i.get("Name") and
        (i.get("Type") in {"Ranged","Magic"} or i.get("Name") in referenced)]
    model_names={Path(i["attributes"]["Model"].replace("\\","/")).stem.casefold()
                 for i in source_items if i["attributes"].get("Model")}
    model_names.update(("mdl_skeleton_missile","mdl_skeleton_magic","mdl_skelet_magic_with_mirror_nodes"))
    # Raw serialized TextAsset names are length-prefixed. The prefilter
    # only locates candidate names; UnityPy + exact object name + XML
    # AES round-trip establishes the actual asset identity.
    needles=sorted(model_names|clips,key=lambda x:(-len(x),x))
    pattern=re.compile(b"|".join(re.escape(v.encode()) for v in needles),re.I)
    family=re.compile(rb"mdl_(?:magic|ranged|skeleton_missile|skeleton_magic|skelet_magic)[a-z0-9_]*",re.I)
    key=parameters(md)
    found_models={};found_clips={};failures=[]
    scanned=0;bundle_count=0;bundle_inventory=[]
    def animation(payload):
        if len(payload)<4:return None
        count=struct.unpack_from("<I",payload)[0]
        if not 0<count<=100000:return None
        pos=4;index=[]
        for _ in range(count):
            if pos+5>len(payload):return None
            marker,nodes=struct.unpack_from("<BI",payload,pos)
            pos+=5
            if not 0<nodes<=10000 or pos+nodes*12>len(payload):return None
            values=struct.unpack_from("<"+"f"*(nodes*3),payload,pos)
            if not all(math.isfinite(v) for v in values):return None
            index.append({"marker":marker,"node_count":nodes,"offset":pos})
            pos+=nodes*12
        if pos!=len(payload) and payload[pos:]!=b"\x01":return None
        return index
    for entry in z.infolist():
        path=entry.filename
        if entry.is_dir() or not path.startswith("assets/"):continue
        serialized=re.fullmatch(r"assets/bin/Data/[0-9a-fA-F]{32}",path) is not None
        # The original animation and zone bundles are under sfml_data/
        # gamedata/bundles. Names inside a compressed UnityFS container
        # cannot be found by a raw substring prefilter.
        with z.open(entry) as stream:
            header=stream.read(32)
        bundle=header.startswith((b"UnityFS\0",b"UnityRaw\0",b"UnityWeb\0",b"UnityArchive\0"))
        if not serialized and not bundle:continue
        raw=z.read(entry)
        if bundle:bundle_count+=1
        else:
            scanned+=1
            low=raw.lower()
            if not pattern.search(low) and not family.search(low):continue
        try: env=UnityPy.load(raw)
        except Exception as exc:
            failures.append({"entry":path,"stage":"UnityPy","error":str(exc)[:240]})
            continue
        text_count=0;matched_count=0
        container_sha=sha(raw)
        for obj in env.objects:
            if obj.type.name!="TextAsset":continue
            text_count+=1
            try:name,payload=text_asset(obj.get_raw_data())
            except (ValueError,UnicodeError,struct.error):continue
            stem=Path(name).stem.casefold()
            is_model=stem in model_names or family.fullmatch(stem.encode()) is not None
            is_clip=stem in clips
            if not (is_model or is_clip):continue
            matched_count+=1
            provenance={"name":name,"entry":entry.filename,"cab":str(obj.assets_file.name),"path_id":obj.path_id,
                "asset_sha256":container_sha,"payload_sha256":sha(payload)}
            if is_model:
                try:
                    xml=decode(payload,key)
                    root=ET.fromstring(xml)
                except (ValueError,ET.ParseError,UnicodeError) as exc:
                    failures.append({**provenance,"stage":"model","error":str(exc)[:240]})
                    continue
                row={**provenance,"xml_sha256":sha(xml),
                    "nodes":[record(n) for n in root.findall("./Nodes/*")],
                    "edges":[record(e) for e in root.findall("./Edges/*")]}
                found_models.setdefault(stem,[]).append(row)
            if is_clip:
                frames=animation(payload)
                if frames is None:
                    failures.append({**provenance,"stage":"clip","error":"unresolved frame encoding"})
                    continue
                row={**provenance,"frame_index":frames,"raw_base64":base64.b64encode(payload).decode("ascii")}
                found_clips.setdefault(stem,[]).append(row)
        if bundle:
            bundle_inventory.append({"entry":path,"sha256":container_sha,"text_assets":text_count,"matched":matched_count})
    edge_index=collections.defaultdict(list)
    for model,variants in found_models.items():
        for variant in variants:
            for e in variant["edges"]:
                edge_index[e["tag"]].append({"model":model,"entry":variant["entry"],
                    "cab":variant["cab"],"path_id":variant["path_id"],"xml_sha256":variant["xml_sha256"],
                    "attributes":e["attributes"]})
    attacks=[]
    for m in selected:
        for i in m.findall("./Intervals/Interval[@Type='Attack']"):
            edges=[e.get("Name") for e in i.findall("./AttackingParts/Edge") if e.get("Name")]
            if not edges:continue
            clip=Path(m.get("FileName","")).stem.casefold()
            attacks.append({"move":m.get("Name"),"clip":clip,"move_attributes":dict(m.attrib),
                "interval":record(i),"ordered_edges":edges,
                "edge_candidates":{e:edge_index[e] for e in edges},
                "clip_candidates":[{"entry":c["entry"],"cab":c["cab"],"path_id":c["path_id"],"payload_sha256":c["payload_sha256"],
                    "frame_count":len(c["frame_index"])} for c in found_clips.get(clip,[])]})
    summary={"scanned_serialized_files":scanned,"scanned_unity_bundles":bundle_count,"attack_intervals":len(attacks),
        "model_names":len(found_models),"clip_names":len(found_clips),
        "attacks_with_all_edges_and_clip":sum(bool(a["clip_candidates"]) and all(a["edge_candidates"].values()) for a in attacks),
        "missing_edges":sorted({e for a in attacks for e in a["ordered_edges"] if not edge_index[e]}),
        "missing_clips":sorted(clips-found_clips.keys()),
        "failed_decodes":len(failures)}
    report={"summary":summary,"bundle_inventory":bundle_inventory,"source_items":source_items,"creators":creators,
        "attacks":attacks,"models":found_models,"clips":found_clips,"failures":failures,
        "limitations":["Exact bytes and names only; candidates sharing an edge name are not a proven model selection.",
          "Raw frame positions retain authored XYZ; native loader flips Y. Node order, transforms, template inheritance and child lifetime require runtime binding."]}
    (out/"original_training_projectile_geometry.json").write_text(json.dumps(report,separators=(",",":"),ensure_ascii=True),encoding="utf-8")
    print("DOJO_PROJECTILE_GEOMETRY",json.dumps(summary,ensure_ascii=True),flush=True)
    print("DOJO_PROJECTILE_BUNDLES",json.dumps([r for r in bundle_inventory if r["matched"]],ensure_ascii=True),flush=True)
    print("DOJO_PROJECTILE_HASHES",json.dumps({"models":{k:sorted({v["xml_sha256"] for v in rows}) for k,rows in found_models.items()},"clips":{k:sorted({v["payload_sha256"] for v in rows}) for k,rows in found_clips.items()}},ensure_ascii=True),flush=True)
    # Exact document order is source evidence, not runtime proof.
    # Audit 268: pin source XML identities and every name in document order.
    wind_expected={
        "mdl_skeleton_missile":("0c1ee6674b041a2ad3ab1a9e12dda16e17cf12af4ee4c5491639fcb2ea624f06",[(f"Ranged-Node{i}_1","Node") for i in range(1,5)]),
        "mdl_ranged_kunai_of_wind":("2c7430a4976a3683ec22e13c0faff08a40f0dc2230c5dfb19dc8087f8e9b6b9e",[(f"MacroKunaiOfWind-Node{i}","MacroNode") for i in range(1,48)]+[(f"MacroKunaiOfWind-RANGED-Node{i:02d}","MacroNode") for i in range(1,3)]+[(f"MacroKunaiOfWindStrip-Node{i}","MacroNode") for i in range(1,17)])}
    for model_name,(digest,expected) in wind_expected.items():
        variants=[v for v in found_models.get(model_name,[]) if v["xml_sha256"]==digest]
        if not variants or any([(n["tag"],n["attributes"].get("Type")) for n in v["nodes"]]!=expected for v in variants):
            raise ValueError(f"wind source XML order mismatch: {model_name}")
    # Source positions are the authored seed, not proof of the world-space
    # field38/field40 state after CreatePlayer and ShiftModelNode.
    seed_digest=wind_expected["mdl_skeleton_missile"][0]
    seed_variant=next(v for v in found_models["mdl_skeleton_missile"] if v["xml_sha256"]==seed_digest)
    seed_nodes=[]
    for node in seed_variant["nodes"]:
        a=node["attributes"]
        xyz=[float(a[k]) for k in ("X","Y","Z")]
        if not all(math.isfinite(x) for x in xyz):
            raise ValueError("nonfinite original wind seed")
        seed_nodes.append({"name":node["tag"],"authored_xyz":xyz,"attributes":a})
    # Audit 289: the source of physical-node A9 is the XML Shock attribute.
    # Preserve exact raw attributes from both models, including absence and
    # node type. MacroNode attributes alone do not prove a live physical node.
    flag_rows=[]
    for model_name,(digest,_) in wind_expected.items():
        variant=next(v for v in found_models[model_name] if v["xml_sha256"]==digest)
        for node in variant["nodes"]:
            a=node["attributes"]
            flag_rows.append({"model":model_name,"xml_sha256":digest,
                "name":node["tag"],"type":a.get("Type"),
                "attributes":a,
                "shock_attribute":a.get("Shock"),"cloth_attribute":a.get("Cloth")})
    (out/"original_wind_a9_xml_flags.json").write_text(json.dumps(flag_rows,indent=2),encoding="utf-8")
    print("DOJO_WIND_A9_XML_FLAGS",json.dumps(flag_rows,ensure_ascii=True),flush=True)
    # Audit 290: distinguish physical nodes from macro references. A missing
    # Shock attribute on a MacroNode is not evidence that it is a physical node.
    physical=[r for r in flag_rows if r["type"]=="Node"]
    macros=[r for r in flag_rows if r["type"]=="MacroNode"]
    physical_names={r["name"] for r in physical}
    macro_children=[]
    for row in macros:
        a=row["attributes"]
        children=[a.get(f"ChildNode{i}") for i in range(1,int(a["NodesCount"])+1)]
        if len(children)!=4 or set(children)!=physical_names:
            raise ValueError(f"wind macro child references changed: {row['name']}")
        macro_children.append({"name":row["name"],"children":children})
    if (len(physical)!=4 or len(macros)!=65 or
            any(r["shock_attribute"] is not None or r["cloth_attribute"]!="0" or
                r["attributes"].get("Fixed")!="0" for r in physical) or
            any(r["shock_attribute"] is not None or r["cloth_attribute"] is not None for r in macros)):
        raise ValueError("wind XML flag contract changed")
    composition_flags={"physical_nodes":len(physical),"macro_nodes":len(macros),
        "physical_xml_cloth_enabled":0,"physical_xml_fixed_enabled":0,"physical_xml_shock_enabled":0,
        "macro_children_resolved":len(macro_children),"macro_children":macro_children,
        "runtime_producer_verified":False,"live_solver_activation_verified":False}
    (out/"original_wind_composition_flags.json").write_text(json.dumps(composition_flags,indent=2),encoding="utf-8")
    print("DOJO_WIND_COMPOSITION_FLAGS",json.dumps(composition_flags),flush=True)
    flight_digest="a152f7c37c0e60e4f07cdde93332fb7907a027e973db1c28817b6f49b3f6b4a1"
    flight=next((v for v in found_clips.get("kunai_of_wind_fly",[]) if v["payload_sha256"]==flight_digest),None)
    if flight is None:
        raise ValueError("original wind flight clip missing")
    shape=wind_flight_shape(flight)
    if shape["changing_pairs"]==0:
        raise ValueError("wind flight clip contains only rigid motion within tolerance")
    (out/"original_wind_flight_shape.json").write_text(json.dumps(shape,indent=2),encoding="utf-8")
    print("DOJO_WIND_FLIGHT_SHAPE",json.dumps(shape),flush=True)
    seed_report={"source_sha256":seed_digest,"nodes":seed_nodes,
                 "cloth_nodes":[n["name"] for n in seed_nodes if n["attributes"].get("Cloth")=="1"],
                 "world_seed_verified":False}
    (out/"original_wind_physical_seeds.json").write_text(json.dumps(seed_report,indent=2),encoding="utf-8")
    print("DOJO_WIND_PHYSICAL_SEEDS",json.dumps(seed_report,ensure_ascii=True),flush=True)
    print("RF_WIND_XML_ORDER_CONTRACT",json.dumps({"physical_count":4,"macro_count":65,"source_xml_order_verified":True,"runtime_order_verified":False}),flush=True)
    for model_name in ("mdl_skeleton_missile","mdl_ranged_kunai_of_wind"):
        for variant in found_models.get(model_name,[]):
            names=[{"name":node["tag"],"type":node["attributes"].get("Type")}
                   for node in variant["nodes"]]
            print("RF_WIND_XML_ORDER",json.dumps({"model":model_name,
                "xml_sha256":variant["xml_sha256"],"entry":variant["entry"],
                "path_id":variant["path_id"],"nodes":names,
                "runtime_order_verified":False},separators=(",",":")),flush=True)
    for a in attacks:
        if a["move"] in {"FireballStart","MagicWaveStart","MassBombMiddle","RangedShurikenWeapon","RangedHeavyWeapon"}:
            print("DOJO_PROJECTILE_EDGE",json.dumps(a,ensure_ascii=True),flush=True)
    return summary


def audit_cloth_settings_values(z, n, out):
    """Trace MFKDCGMACCD's XML-backed static fields without assuming defaults."""
    # 0x3209760 reads the Value attributes, then stores +0/+4/+8.
    # The floats below are the fallback operands of 0x30349a0, not
    # unconditional runtime values. IterativeProcess has immediate fallback 2.
    defaults = {}
    for name, addr in (("FrictionForce", 0xc66e24), ("Gravitation", 0xc66df8)):
        raw = n.read(addr, 4)
        defaults[name] = {"address": hex(addr), "bits": hex(struct.unpack("<I", raw)[0]),
                          "value": struct.unpack("<f", raw)[0]}
    defaults["IterativeProcess"] = {"instruction": "0x32098d8", "value": 2}
    tags = {"FrictionForce", "Gravitation", "IterativeProcess"}
    files = []
    errors = []
    scene_friction_attributes = []
    for path in z.namelist():
        if not path.lower().endswith(".xml"):
            continue
        raw = z.read(path)
        # Handle ordinary UTF-8 and UTF-16 sources; retain every matching
        # occurrence because scene-specific overrides may differ.
        if not any(t.encode() in raw or t.encode("utf-16-le") in raw or
                   t.encode("utf-16-be") in raw for t in tags):
            continue
        try:
            root = ET.fromstring(raw)
        except ET.ParseError as exc:
            errors.append({"path": path, "error": str(exc)})
            continue
        parents = {child: parent for parent in root.iter() for child in parent}
        matches = []
        for element in root.iter():
            # Native 0x31309a8 resolves the literal FrictionForce and
            # 0x31309b8 calls XmlAttributeCollection.get_ItemOf.
            if "FrictionForce" in element.attrib:
                ancestry=[]
                node=element
                while node is not None:
                    ancestry.append({"tag":node.tag,"attributes":dict(node.attrib)})
                    node=parents.get(node)
                scene_friction_attributes.append({"path":path,"sha256":hashlib.sha256(raw).hexdigest(),
                    "value":element.attrib["FrictionForce"],"ancestry":list(reversed(ancestry))})
            if element.tag not in tags:
                continue
            ancestry = []
            node = element
            while node is not None:
                ancestry.append({"tag": node.tag, "attributes": dict(node.attrib)})
                node = parents.get(node)
            matches.append({"tag": element.tag, "attributes": dict(element.attrib),
                            "text": (element.text or "").strip(),
                            "ancestry": list(reversed(ancestry))})
        if matches:
            files.append({"path": path, "sha256": hashlib.sha256(raw).hexdigest(),
                          "matches": matches})
    report = {"class": "MFKDCGMACCD", "loader": "0x3209760",
              "scene_override_writer": "0x3130a30",
              "field_offsets": {"FrictionForce": 0, "Gravitation": 4,
                                "IterativeProcess": 8, "scene_friction": 12},
              "fallbacks": defaults, "xml_candidates": files, "parse_errors": errors,
              "scene_friction_attribute": "FrictionForce", "scene_friction_candidates": scene_friction_attributes,
              "runtime_values_verified": False}
    (out/"original_cloth_settings_values.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print("DOJO_CLOTH_SETTINGS_VALUES", json.dumps(report, ensure_ascii=True), flush=True)
    return report


def audit_cloth_static_settings(n, dump, out):
    """Resolve the exact IL2CPP type-info slot and preserve static-field writers."""
    import numpy as np
    slot = 0x40c3728
    pointer = struct.unpack("<Q", n.read(slot, 8))[0]
    token = struct.unpack("<Q", n.read(pointer, 8))[0]
    script = json.loads(dump.with_name("script.json").read_text(encoding="utf-8-sig"))
    def address(row):
        value = row.get("Address", -1)
        return int(value, 0) if isinstance(value, str) else int(value)
    matches = [row for key in ("ScriptMetadata", "ScriptMetadataMethod")
               for row in script.get(key, []) if address(row) in (slot, pointer)]
    rows = methods_from_dump(dump)
    index = collections.defaultdict(list)
    for a, cls, sig in rows:
        index[a].append({"class": cls, "signature": sig})
    starts = sorted(index)
    names = {str(r.get("Name", "")).removesuffix("_TypeInfo") for r in matches}
    owners = sorted({cls for _, cls, _ in rows if any(
        name == cls or name.endswith("." + cls) or name.endswith("::" + cls)
        for name in names)})
    # Keep dump fields with their exact offsets, rather than identifying a
    # class solely from similar float/int field layouts.
    declarations = []
    active = None
    for line in dump.read_text(encoding="utf-8").splitlines():
        c = re.search(r"\b(?:class|struct|interface|enum)\s+([\w.$<>]+)", line)
        if c and not line.lstrip().startswith("//") and not line.rstrip().endswith(";"):
            active = c.group(1)
        if active in owners and (" static " in line or "// TypeDefIndex:" in line):
            declarations.append({"class": active, "line": line.strip()})
    constructors = sorted({a for a, cls, sig in rows if cls in owners and ".cctor(" in sig})
    # Scan only executable PT_LOAD data for ADRP/LDR references to the exact
    # GOT slot. Check register identity and address, not just immediate 0x728.
    refs = []
    for off, va, size, flags in n.segments:
        if not flags & 1:
            continue
        words = np.frombuffer(n.elf, dtype="<u4", count=size//4, offset=off)
        for i in np.flatnonzero((words & 0x9f000000) == 0x90000000):
            op = int(words[i])
            imm = (((op >> 5) & 0x7ffff) << 2) | ((op >> 29) & 3)
            if imm & 0x100000:
                imm -= 0x200000
            pc = va + int(i)*4
            if (pc & ~0xfff) + (imm << 12) != slot & ~0xfff:
                continue
            reg = op & 31
            for j in range(int(i)+1, min(int(i)+5, len(words))):
                load = int(words[j])
                if (load & 0xffc00000) == 0xf9400000 and ((load >> 5)&31) == reg and ((load >> 10)&0xfff)*8 == slot & 0xfff:
                    refs.append((pc, va+j*4))
                    break
    regions = []
    ref_owners = {}
    for pc, load in refs:
        i = bisect.bisect_right(starts, pc)-1
        if i >= 0 and pc-starts[i] < 65536:
            ref_owners.setdefault(starts[i], []).append({"adrp": hex(pc), "load": hex(load)})
    for a in sorted(set(constructors) | set(ref_owners)):
        i = bisect.bisect_right(starts, a)
        if i == len(starts):
            continue
        size = min(starts[i]-a, 16384) & ~3
        if size < 4:
            continue
        try:
            region = n.region(a, "cloth settings class initializer or exact slot reference", size)
        except ValueError:
            continue
        region["metadata"] = index[a]
        region["slot_refs"] = ref_owners.get(a, [])
        region["window_capped"] = size < starts[i]-a
        regions.append(region)
        print("DOJO_CLOTH_STATIC_REGION", json.dumps(region, ensure_ascii=True), flush=True)
    report = {"slot": hex(slot), "pointer": hex(pointer), "token": hex(token),
              "metadata_matches": matches, "candidate_classes": owners,
              "static_declarations": declarations, "cctor_addresses": [hex(a) for a in constructors],
              "slot_reference_count": len(refs), "regions": regions,
              "gravity_static_offset": 4, "iterations_static_offset": 8,
              "solver_float_static_offset": 12,
              "numeric_values_verified": False}
    (out/"original_cloth_static_settings.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print("DOJO_CLOTH_STATIC_SETTINGS", json.dumps({k:v for k,v in report.items() if k != "regions"}, ensure_ascii=True), flush=True)
    return report


def audit_projectile_node_flag_producers(n, dump, out):
    """Trace physical-node flag writers and their direct native call sites.

    Offsets alone are not proof of receiver identity outside the node class.
    Metadata windows and direct branches are candidates, not a runtime trace.
    """
    index=collections.defaultdict(list)
    for address,owner,signature in methods_from_dump(dump):
        index[address].append({"class":owner,"signature":signature})
    starts=sorted(index)
    node_owner="ILLIPBFOIJK"
    owners=[a for a in starts if any(m["class"]==node_owner for m in index[a])]
    if not owners:
        raise ValueError("physical-node class missing from original metadata")
    # Inspect the entire physical-node class, not only previously known
    # constructors. Include both byte and paired/wider stores for review.
    flag_access=re.compile(r"\b(?:strb|sturb|strh|sturh|str|stur|stp)\s+.*\[[^\]]+, #0x(?:a[0-9]|50|80|84|88|90|94|9c)\b")
    regions=[]
    missing=[]
    for a in owners:
        i=bisect.bisect_right(starts,a)
        if i==len(starts):
            missing.append(hex(a));continue
        size=starts[i]-a
        if not 4<=size<=16384 or size%4:
            missing.append(hex(a));continue
        try:
            region=n.region(a,"physical-node flag writer candidate",size)
        except ValueError:
            missing.append(hex(a));continue
        stores=[line for line in region["assembly"] if flag_access.search(line)]
        if not stores and a not in {0x3320724,0x33210e8,0x3321194,0x3320af0,0x332082c}:
            continue
        region["metadata"]=index[a]
        region["flag_store_candidates"]=stores
        for edge in region["calls"]:
            edge["metadata"]=index.get(int(edge["target"],16),[])
        regions.append(region)
        print("DOJO_PROJECTILE_NODE_FLAG_WRITER",json.dumps(region,ensure_ascii=True),flush=True)
    targets={int(r["address"],16) for r in regions}
    if not {0x3320724,0x33210e8,0x3321194}.issubset(targets):
        raise ValueError("required physical-node flag methods were not inspected")
    callers=[]
    for hit in n.callers(targets):
        pc=int(hit["pc"],16)
        i=bisect.bisect_right(starts,pc)-1
        owner=starts[i] if i>=0 else None
        row=dict(hit)
        row["caller_candidate"]=hex(owner) if owner is not None else None
        row["metadata"]=index.get(owner,[])
        # Bound local call-site context by adjacent metadata starts.
        if owner is not None and i+1<len(starts):
            begin=max(owner,pc-96)
            end=min(starts[i+1],pc+40)
            if end>begin and end-begin<=136:
                try:
                    raw=n.read(begin,end-begin,True)
                    row["context"]=[f"{ins.address:#x}: {ins.mnemonic} {ins.op_str}" for ins in n.cs.disasm(raw,begin)]
                except ValueError:
                    row["context"]=[]
        callers.append(row)
        print("DOJO_PROJECTILE_NODE_FLAG_CALLSITE",json.dumps(row,ensure_ascii=True),flush=True)
    report={"owner":node_owner,"owner_method_count":len(owners),"uninspected":missing,
            "writers":regions,"direct_call_sites":callers,
            "limitations":["Static candidate windows only; virtual dispatch and live argument values not proven.",
                           "Base missile skeleton flags do not establish the attached equipment cloth state."]}
    (out/"original_projectile_node_flag_producers.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
    print("DOJO_PROJECTILE_NODE_FLAG_SUMMARY",json.dumps({"owner_methods":len(owners),
          "writers":len(regions),"direct_call_sites":len(callers),"uninspected":missing},ensure_ascii=True),flush=True)

def decode_relr_entries(entries):
    """ELF64 RELR direct addresses and 63-bit bitmap runs."""
    cursor=None
    for entry in entries:
        if not entry&1:
            if entry%8:
                raise ValueError("unaligned RELR address")
            yield entry
            cursor=entry+8
        else:
            if cursor is None:
                raise ValueError("RELR bitmap before base")
            for bit in range(1,64):
                if entry&(1<<bit):
                    yield cursor+(bit-1)*8
            cursor+=63*8


def a9_dispatch_table_evidence(n, index, slots, cs):
    from audit_original_rendering import engine_depth_indirect_refs
    # Cover direct entries, consecutive bitmap runs and the high bitmap bit.
    assert list(decode_relr_entries([0x1000, 3|(1<<63), 3, 0x3000])) == [
        0x1000, 0x1008, 0x11f8, 0x1200, 0x3000]
    blob=n.elf
    shoff=struct.unpack_from("<Q",blob,40)[0]
    shentsize,shnum=struct.unpack_from("<HH",blob,58)
    relocated=set()
    for i in range(shnum):
        _,typ,_,_,off,size,_,_,_,entsize=struct.unpack_from("<IIQQQQIIQQ",blob,shoff+i*shentsize)
        if typ!=19:continue
        if entsize!=8 or size%8 or off+size>len(blob):
            raise ValueError("invalid ELF64 RELR section")
        relocated.update(decode_relr_entries(v[0] for v in struct.iter_unpack("<Q",blob[off:off+size])))
    def read_pointer(va):
        for off,start,size,flags in n.segments:
            if not flags&1 and start<=va and va+8<=start+size:
                return struct.unpack_from("<Q",blob,off+va-start)[0]
        return None
    target=0x3320508
    slot_addresses={int(s["address"],16) for s in slots}
    slot_addresses.update(va for va in relocated if read_pointer(va)==target)
    # IL2CPP CodeGenModule begins with moduleName, methodPointerCount,
    # and methodPointers on ELF64. Search relocated references to whole
    # arrays, not only nearby table elements; validate the DLL name and
    # bounds before assigning a candidate method index.
    def module_name(va):
        if va is None:return None
        for off,start,size,flags in n.segments:
            if not flags&1 and start<=va<start+size:
                raw=blob[off+va-start:off+va-start+min(256,start+size-va)]
                name,sep,_=raw.partition(b"\x00")
                if sep and re.fullmatch(rb"[A-Za-z0-9_.-]+\.dll",name):
                    return name.decode("ascii")
        return None
    modules=[]
    for field in sorted(relocated):
        base=read_pointer(field)
        if base is None or base%8:continue
        for slot in sorted(slot_addresses):
            if not 0<=slot-base<8*1000000:continue
            count_word=read_pointer(field-8)
            if count_word is None:continue
            count=count_word&0xffffffff
            method_index=(slot-base)//8
            if count_word>>32 or not method_index<count<=1000000:continue
            if field-16 not in relocated:continue
            name=module_name(read_pointer(field-16))
            if name is None or read_pointer(base+8*(count-1)) is None:continue
            if read_pointer(base+8*method_index)!=target:continue
            module=field-16
            modules.append({"module":hex(module),"name":name,
                            "method_pointers":hex(base),"count":count,
                            "index":method_index,"slot":hex(slot),
                            "module_references":[hex(va) for va in sorted(relocated)
                                                 if read_pointer(va)==module]})
    print("DOJO_A9_CODEGEN_MODULES",json.dumps(modules,ensure_ascii=True),flush=True)
    tables=[]
    bases=set()
    for slot in sorted(slot_addresses):
        rows=[]
        for va in range(slot-0x200,slot+0x108,8):
            value=read_pointer(va)
            if value is None:continue
            rows.append({"slot":hex(va),"value":hex(value),"relative_to_a9":va-slot,
                         "relr":va in relocated,"metadata":index.get(value,[])})
            # A reference to an earlier table element can reach the A9 slot
            # by indexing. These are hypotheses, not confirmed table starts.
            if va<=slot and value in index:
                bases.add(va)
        tables.append({"a9_slot":hex(slot),"relr_confirmed":slot in relocated,
                       "file_value":hex(read_pointer(slot)) if read_pointer(slot) is not None else None,
                       "nearby_slots":rows})
    refs=engine_depth_indirect_refs(n,[{"va":hex(v)} for v in sorted(bases)],cs) if bases else {}
    for ref in refs.get("references",[]):
        address=int(ref["address"],16)
        ref["candidate_a9_offsets"]=[{"slot":hex(slot),"byte_offset":slot-address}
            for slot in sorted(slot_addresses) if 0<=slot-address<=0x200]
    return {"decoded_relr_count":len(relocated),"tables":tables,"codegen_module_candidates":modules,
            "candidate_base_count":len(bases),"base_pointer_scan":refs,
            "limitations":["RELR membership proves relocation, not live dispatch.",
                           "Nearby method pointers do not prove a table boundary or A9 invocation.",
                           "Runtime class/vtable and bool argument still require independent evidence."]}


def verify_xml_node_flags(parser, reload_node, setters):
    """Record the checked flag source paths shared by load and reload."""
    report={}
    for attribute, setter, source_field, effective_field, paths, stores in (
        ("Cloth", "0x33210e8", "A3", "A4", (
            (parser, 0x31fe234, 0x31fe248, 0x31fe250, 0x31fe264),
            (reload_node, 0x3549d00, 0x3549d14, 0x3549d1c, 0x3549d2c)), (
            "0x33210f4: strb w8, [x0, #0xa3]",
            "0x3321118: strb w8, [x19, #0xa4]")),
        ("Fixed", "0x33212b4", "A0", "A5", (
            (parser, 0x31fe440, 0x31fe454, 0x31fe45c, 0x31fe46c),
            (reload_node, 0x3549dc8, 0x3549ddc, 0x3549de4, 0x3549df4)), (
            "0x33212c0: strb w8, [x0, #0xa0]",
            "0x33212e8: strb w8, [x19, #0xa5]")),
    ):
        if not set(stores).issubset(setters[setter]["assembly"]):
            raise ValueError(f"{attribute} flag stores changed")
        sites=[]
        for region, literal_pc, default_pc, parse_pc, setter_pc in paths:
            receiver="x21" if region is parser else "x19"
            instructions={f"{default_pc:#x}: mov w1, wzr",
                f"{parse_pc:#x}: bl #0x3035420",
                f"{setter_pc-12:#x}: and w1, w0, #1",
                f"{setter_pc-8:#x}: mov x0, {receiver}",
                f"{setter_pc:#x}: bl #{setter}"}
            if not instructions.issubset(region["assembly"]) or not any(
                    row["pc"]==hex(literal_pc) and row["literal"]==attribute
                    for row in region["literals"]):
                raise ValueError(f"{attribute} source path changed in {region['address']}")
            sites.append({"loader":region["address"],"setter_call":hex(setter_pc)})
        report[attribute]={"default":False,"setter":setter,"source_field":source_field,
            "effective_field":effective_field,"load_sites":sites}
    return report


def audit_a9_indirect_dispatch(n, dump, out):
    """Trace address materialization, pointer tables, and metadata slot candidates."""
    from audit_original_rendering import engine_depth_indirect_refs
    from capstone import Cs, CS_ARCH_ARM64, CS_MODE_LITTLE_ENDIAN
    target=0x3320508
    index=collections.defaultdict(list)
    for address,owner,signature in methods_from_dump(dump):
        index[address].append({"class":owner,"signature":signature})
    if not any(m["class"]=="ILLIPBFOIJK" and "NIDCEFHMGJE" in m["signature"] for m in index[target]):
        raise ValueError("A9 setter metadata changed")
    starts=sorted(index)
    cs=Cs(CS_ARCH_ARM64, CS_MODE_LITTLE_ENDIAN)
    cs.detail=True
    report=engine_depth_indirect_refs(n,[{"va":hex(target)}],cs)
    report["dispatch_tables"]=a9_dispatch_table_evidence(n,index,report["pointer_slots"],cs)
    print("DOJO_A9_TABLE_SUMMARY",json.dumps({
        "decoded_relr_count":report["dispatch_tables"]["decoded_relr_count"],
        "tables":[{"a9_slot":t["a9_slot"],"relr_confirmed":t["relr_confirmed"],
                   "file_value":t["file_value"],
                   "nearby_methods":[r for r in t["nearby_slots"] if r["metadata"]]}
                  for t in report["dispatch_tables"]["tables"]],
        "candidate_base_count":report["dispatch_tables"]["candidate_base_count"],
        "base_references":len(report["dispatch_tables"]["base_pointer_scan"].get("references",[]))},
        ensure_ascii=True),flush=True)
    for ref in report["dispatch_tables"]["base_pointer_scan"].get("references",[]):
        print("DOJO_A9_TABLE_REF",json.dumps(ref,ensure_ascii=True),flush=True)
    # Audit 288 resolved Root.dll's method array, not the live dispatch.
    # An optimized caller can inline the setter and never reference its RVA.
    # Scan executable segments for exact immediate byte writes at +0xa9,
    # including signed unscaled addressing. Receiver type remains a candidate.
    store_patterns={0x39000000|(0xa9<<10),0x38000000|(0xa9<<12)}
    inline=[]
    for off,start,size,flags in n.segments:
        if not flags&1:continue
        aligned=(-start)%4
        raw=memoryview(n.elf)[off+aligned:off+size]
        raw=raw[:len(raw)//4*4]
        for j,(word,) in enumerate(struct.iter_unpack("<I",raw)):
            if word&0xfffffc00 not in store_patterns:continue
            pc=start+aligned+4*j
            if pc==target+4:continue
            ins=next(cs.disasm(struct.pack("<I",word),pc),None)
            if ins is None or ins.mnemonic not in {"strb","sturb"}:continue
            i=bisect.bisect_right(starts,pc)-1
            if i<0 or i+1>=len(starts):continue
            owner=starts[i]
            begin=max(owner,pc-96)
            end=min(starts[i+1],pc+40)
            try:
                context=[f"{op.address:#x}: {op.mnemonic} {op.op_str}"
                         for op in cs.disasm(n.read(begin,end-begin,True),begin)]
            except ValueError:
                context=[]
            row={"pc":hex(pc),"instruction":f"{ins.mnemonic} {ins.op_str}",
                 "owner_candidate":hex(owner),"metadata":index[owner],"context":context}
            inline.append(row)
            print("DOJO_A9_INLINE_STORE",json.dumps(row,ensure_ascii=True),flush=True)
    report["inline_byte_store_candidates"]=inline
    # Metadata usage references can reach the method through reflection or
    # delegates even without a raw code-address reference. Do not equate the
    # metadata name alone with an actual invocation.
    script=json.loads(dump.with_name("script.json").read_text(encoding="utf-8-sig"))
    metadata_matches=[]
    for section in ("ScriptMethod","ScriptMetadata","ScriptMetadataMethod"):
        for row in script.get(section,[]) or []:
            if "NIDCEFHMGJE" not in str(row.get("Name","")):continue
            metadata_matches.append({"section":section,"entry":row})
    report["named_metadata_candidates"]=metadata_matches
    print("DOJO_A9_INLINE_SUMMARY",json.dumps({
        "byte_store_candidates":len(inline),
        "named_metadata_candidates":metadata_matches,
        "limitations":["Receiver identity and argument provenance must be verified.",
                       "This scan does not cover computed offsets or wider stores."]},
        ensure_ascii=True),flush=True)
    # Audit 289 identified the XML write, not a dynamic setter invocation.
    # Require the original instructions and literal to agree before recording
    # the source mapping. Inspect the separate attached-model loader as well.
    parser=n.region(0x31fde38,"physical node XML parser",2108)
    expected={
        "0x31fe214: mov x21, x0",
        "0x31fe218: bl #0x3320af0",
        "0x31fe4f0: bl #0x38b7e4c",
        "0x31fe4f4: mov w1, wzr",
        "0x31fe4fc: bl #0x3035420",
        "0x31fe500: and w8, w0, #1",
        "0x31fe504: strb w8, [x21, #0xa9]",
    }
    if not expected.issubset(set(parser["assembly"])) or not any(
        x["pc"]=="0x31fe4e0" and x["literal"]=="Shock" for x in parser["literals"]):
        raise ValueError("A9 XML source instructions or Shock literal changed")
    report["xml_a9_source"]={"attribute":"Shock","default":False,
        "parser":"0x31fde38","store":"0x31fe504","receiver":"ILLIPBFOIJK",
        "source_verified":True,"live_attached_model_verified":False}
    print("DOJO_A9_XML_SOURCE",json.dumps(report["xml_a9_source"]),flush=True)
    # Follow the separate Cloth -> A3 -> A4 and Fixed -> A0 -> A5 paths,
    # including initialization/reset and the composed-model reload caller.
    relevant={0x35499c0,0x354a07c,0x3035420,0x3320508,0x33210e8,
              0x33212b4,0x3320724,0x3321194,0x3320af0,0x332082c}
    # 0x354a07c is a callsite inside DKOBGPECKLP, not a method entry.
    reload_callsite=0x354a07c
    reload_owner=starts[bisect.bisect_right(starts,reload_callsite)-1]
    relevant.discard(reload_callsite)
    relevant.add(reload_owner)

    # Include physical-node getters that read A9, and their callers. A
    # consumer's condition is not established by a byte-offset match alone.
    for a in starts:
        if not any(m["class"]=="ILLIPBFOIJK" for m in index[a]):continue
        i=bisect.bisect_right(starts,a)
        if i==len(starts) or not 4<=starts[i]-a<=16384:continue
        try:
            region=n.region(a,"physical node A9 consumer",starts[i]-a)
        except ValueError:
            continue
        if any(re.search(r"\\b(?:ldrb|ldurb)\\s+.*\\[[^\\]]+, #0xa9\\]",line) for line in region["assembly"]):
            relevant.add(a)
    model_paths={}
    for a in sorted(relevant):
        i=bisect.bisect_right(starts,a)
        if i==len(starts) or a not in index:continue
        size=min(starts[i]-a,16384)
        if size<4:continue
        region=n.region(a,"A9 producer or consumer",size)
        region["metadata"]=index[a]
        model_paths[hex(a)]=region
        print("DOJO_A9_MODEL_PATH",json.dumps(region,ensure_ascii=True),flush=True)
    report["xml_cloth_fixed_source"]=verify_xml_node_flags(parser,model_paths["0x35499c0"],model_paths)
    print("DOJO_XML_CLOTH_FIXED_SOURCE",json.dumps(report["xml_cloth_fixed_source"]),flush=True)
    for hit in n.callers(relevant):
        pc=int(hit["pc"],16)
        i=bisect.bisect_right(starts,pc)-1
        if i<0 or i+1>=len(starts):continue
        begin=max(starts[i],pc-64)
        end=min(starts[i+1],pc+40)
        try:
            context=[f"{op.address:#x}: {op.mnemonic} {op.op_str}"
                     for op in cs.disasm(n.read(begin,end-begin,True),begin)]
        except ValueError:
            context=[]
        print("DOJO_A9_MODEL_CALLER",json.dumps({**hit,"metadata":index[starts[i]],
            "context":context},ensure_ascii=True),flush=True)
    report["setter"]=n.region(target,"exact A9 setter",12)
    report["setter_metadata"]=index[target]
    report["direct_calls"]=n.callers({target})
    for ref in report["references"]:
        pc=int(ref["pc"],16)
        i=bisect.bisect_right(starts,pc)-1
        if i<0 or i+1>=len(starts):continue
        owner=starts[i]
        ref["owner_candidate"]=hex(owner)
        ref["metadata"]=index[owner]
        begin=max(owner,pc-64)
        end=min(starts[i+1],pc+128)
        try:
            ref["context"]=[f"{ins.address:#x}: {ins.mnemonic} {ins.op_str}"
                            for ins in cs.disasm(n.read(begin,end-begin,True),begin)]
        except ValueError:
            ref["context"]=[]
    dump_lines=dump.read_text(encoding="utf-8").splitlines()
    report["dump_annotations"]=[dump_lines[max(0,i-2):i+2]
        for i,line in enumerate(dump_lines)
        if "NIDCEFHMGJE(" in line or re.search(r"\\bVA:\\s*0x3320508\\b",line,re.I)]
    report["limitations"]=[
        "Raw pointer and relative relocation hits are static candidates only.",
        "ELF64 RELR is decoded separately; Android APS2 and runtime virtual/delegate tables remain unresolved.",
        "Address references and dump slot annotations do not prove live projectile A9 or its argument."
    ]
    (out/"original_projectile_a9_indirect.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
    print("DOJO_A9_INDIRECT_SUMMARY",json.dumps({
        "setter":hex(target),"direct_calls":len(report["direct_calls"]),
        "pointer_slots":len(report["pointer_slots"]),"references":len(report["references"]),
        "relocation_sections":report["relocation_sections"],
        "dump_annotations":report["dump_annotations"]},ensure_ascii=True),flush=True)
    for ref in report["references"]:
        print("DOJO_A9_INDIRECT_REF",json.dumps(ref,ensure_ascii=True),flush=True)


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
        audit_cloth_static_settings(n,a.dump,a.out)
        audit_cloth_settings_values(z,n,a.out)
        audit_projectile_node_flag_producers(n,a.dump,a.out)
        audit_a9_indirect_dispatch(n,a.dump,a.out)
        m=models(z,md,a.out)
        projectile_geometry(z,md,a.out)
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
        audit_wind_controller_order(n,a.dump,a.out)
        result={"models":m,"native_sha256":sha(elf),"metadata_sha256":sha(md),"unity_sha256":sha(z.read("lib/arm64-v8a/libunity.so")),"scene":{"path":"assets/bin/Data/level3","sha256":sha(level),"objects":scene},"configs":config,"native":native_report(n,a.dump),"limitations":["Candidate method windows and string references do not establish gameplay semantics.","Model selection, button placement, weapon selection and damage rules require native control-flow verification. No gameplay changes."]}
    (a.out/"original_training.json").write_text(json.dumps(result,ensure_ascii=True,indent=2),encoding="utf-8")
    print("DOJO_MODEL_EVIDENCE",json.dumps(m,ensure_ascii=True))
    print("DOJO_NATIVE_EVIDENCE",json.dumps({k:v for k,v in result["native"].items() if k!="regions"},ensure_ascii=True))
    print("DOJO_CONFIG_PATHS",json.dumps([r["path"] for r in config],ensure_ascii=True))

def audit_wind_model_list_fields(n, dump, index, starts, controller):
    """Tie the observed load to metadata and locate direct field stores."""
    expected = {
        "0x33a4388: ldr x8, [x19, #0x148]",
        "0x33a4394: ldr x1, [x8, #0x28]",
        "0x33a439c: bl #0x3398108",
    }
    if not expected.issubset(controller["assembly"]):
        raise ValueError("model list controller load changed")

    fields = collections.defaultdict(list)
    declarations = collections.defaultdict(list)
    bases = collections.defaultdict(set)
    owner = ""
    for line in dump.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        declaration = re.match(
            r"(?:\w+\s+)*(class|struct|interface|enum)\s+([\w.$]+)\b"
            r"(?:\s*:\s*([\w.$]+))?", stripped)
        if declaration:
            kind, owner, base = declaration.groups()
            declarations[owner].append(stripped)
            if kind == "class" and base and base not in {"Object", "object", "System.Object"}:
                bases[owner].add(base.split(".")[-1])
        field = re.fullmatch(r".+;\s*//\s*0x([\da-fA-F]+)", stripped)
        if field and not re.search(r"\b(?:static|const)\b", stripped.split(";", 1)[0]):
            fields[owner].append((int(field[1], 16), stripped))

    controller_fields = [line for offset, line in fields["HPDIKFPFIEI"] if offset == 0x148]
    receiver_fields = {}
    for declaration in controller_fields:
        field_type = declaration.split(";", 1)[0].split()[-2]
        for name in (field_type, field_type.split(".")[-1]):
            matches = [line for offset, line in fields[name] if offset == 0x28]
            if matches:
                receiver_fields[name] = matches

    # ARM64 instance ABI: x0 is this (EFPINIIBPLJ), x1 is the argument.
    # The base method saves x0 in x20 and x1 in x19. Do not look for
    # the source +0xd0 on the argument or equate its +0x28 with this+0x28.
    source_owner = "EFPINIIBPLJ"
    argument_owner = "CCBAMLLHLPK"
    ancestors = {source_owner}
    frontier = {source_owner}
    while frontier:
        frontier = {base for name in frontier for base in bases[name]} - ancestors
        ancestors.update(frontier)
    descendants = {source_owner}
    frontier = {source_owner}
    while frontier:
        frontier = {name for name, parents in bases.items() if parents & frontier} - descendants
        descendants.update(frontier)
    source_types = ancestors | descendants
    source_fields = [f"{name}: {line}" for name in sorted(source_types)
                     for offset, line in fields[name] if offset == 0xd0]
    source_declarations = {name: declarations[name] for name in sorted(source_types)}
    copy_method = 0x316bed4
    copy_end = starts[bisect.bisect_right(starts, copy_method)]
    copy = n.region(copy_method, "model list reference transfer", copy_end - copy_method)
    expected_copy = {
        "0x316bee8: mov x19, x1",
        "0x316beec: mov x20, x0",
        "0x316bf38: ldr x1, [x20, #0xd0]",
        "0x316bf3c: mov x0, x19",
        "0x316bf40: str x1, [x0, #0x28]!",
        "0x316bf9c: ldr x20, [x20, #0x30]",
        "0x316bfb0: bl #0x2663214",
        "0x316bfb4: str x21, [x19, #0x58]!",
    }
    if not expected_copy.issubset(copy["assembly"]):
        raise ValueError("model list reference transfer changed")

    source_reads = []
    stores = []
    targets = [("HPDIKFPFIEI", 0x148), *((name, 0x28) for name in receiver_fields),
               (source_owner, 0x30), (argument_owner, 0x58),
               *((name, 0xd0) for name in sorted(source_types))]
    source_load = re.compile(r"\bldr\s+x\d+, \[x\d+, #0xd0\]")
    for owner, offset in targets:
        pattern = re.compile(rf"\bstr\s+x\d+, \[x\d+, #{offset:#x}\]")
        for i, address in enumerate(starts[:-1]):
            if not any(row["class"] == owner for row in index[address]):
                continue
            size = starts[i + 1] - address
            if not 4 <= size <= 16384 or size % 4:
                continue
            region = n.region(address, "model list direct store candidate", size)
            for position, line in enumerate(region["assembly"]):
                if owner in source_types and offset == 0xd0 and source_load.search(line):
                    source_reads.append({"method": hex(address), "metadata": index[address],
                        "context": region["assembly"][max(0, position - 4):position + 14]})
                if pattern.search(line):
                    stores.append({"owner": owner, "offset": hex(offset),
                        "method": hex(address), "metadata": index[address],
                        "context": region["assembly"][max(0, position - 8):position + 5]})
    direct_callers = []
    for edge in n.callers({copy_method}):
        pc = int(edge["pc"], 16)
        i = bisect.bisect_right(starts, pc) - 1
        if i >= 0:
            direct_callers.append({**edge, "metadata": index[starts[i]]})
    # Audit 302 proves the register roles and separates the list transfer
    # from the individual GAIOKEPOMOD reference copies. Preserve metadata
    # for the actual source and argument, and inspect list producers.
    raw_lines = dump.read_text(encoding="utf-8").splitlines()
    raw_source_blocks = []
    for pos, line in enumerate(raw_lines):
        if re.search(r"\b(?:class|struct)\s+(?:CCBAMLLHLPK|EFPINIIBPLJ|KEOOAFHAEHO|GAIOKEPOMOD)\b", line):
            end = min(len(raw_lines), pos + 180)
            for k in range(pos + 1, end):
                if re.match(r"\s*//\s*Namespace:", raw_lines[k]):
                    end = k
                    break
            raw_source_blocks.append({"line": pos + 1, "lines": raw_lines[pos:end],
                                      "window_capped": end == pos + 180})
    typed_field_candidates = {
        name: [line for offset, line in members
               if offset in (0x28, 0x30, 0x58, 0xd0) and name in (source_owner, argument_owner, "KEOOAFHAEHO")
               and re.search(r"\bList\s*<\s*(?:System\.)?(?:string|String|GAIOKEPOMOD)\s*>", line)]
        for name, members in fields.items()
    }
    typed_field_candidates = {name: members for name, members in typed_field_candidates.items() if members}
    override_starts = set()
    for edge in direct_callers:
        pc = int(edge["pc"], 16)
        i = bisect.bisect_right(starts, pc) - 1
        if i >= 0:
            override_starts.add(starts[i])
    upstream = []
    if override_starts:
        for edge in n.callers(override_starts):
            pc = int(edge["pc"], 16)
            i = bisect.bisect_right(starts, pc) - 1
            if i >= 0:
                upstream.append({**edge, "owner_address": hex(starts[i]), "metadata": index[starts[i]]})
    relevant_types = source_types | set(typed_field_candidates) | {argument_owner, "KEOOAFHAEHO", "GAIOKEPOMOD"}
    typed_methods = [
        address for address in starts if any(
            row["class"] in relevant_types or
            re.search(r"\bCCBAMLLHLPK\b", row["signature"])
            for row in index[address])
    ]
    priority = sorted(override_starts | {copy_method, 0x316d990, 0x3398108, 0x3169dc4, 0x316f958, 0x2663214} |
                      {int(edge["owner_address"], 16) for edge in upstream})
    def method_window(address):
        i = bisect.bisect_right(starts, address)
        if i >= len(starts):
            return None
        size = min(starts[i] - address, 16384) & ~3
        if size < 4:
            return None
        try:
            region = n.region(address, "model list producer candidate", size)
        except ValueError:
            return None
        region["metadata"] = index.get(address, [])
        region["window_capped"] = starts[i] - address > size
        for edge in region["calls"]:
            edge["metadata"] = index.get(int(edge["target"], 16), [])
        return region
    # Resolve callers of actual field stores, keeping the controller receiver
    # and its string list separate from GAIOKEPOMOD document objects.
    receiver_store_sites = [row for row in stores
                            if row["owner"] in receiver_fields and row["offset"] == "0x28"]
    controller_store_sites = [row for row in stores
                              if row["owner"] == "HPDIKFPFIEI" and row["offset"] == "0x148"]
    document_builder = 0x316ffa8
    writer_addresses = {document_builder, *(int(row["method"], 16)
                                           for row in receiver_store_sites + controller_store_sites)}
    writer_edges = []
    if writer_addresses:
        for edge in n.callers(writer_addresses):
            pc = int(edge["pc"], 16)
            i = bisect.bisect_right(starts, pc) - 1
            if i < 0:
                continue
            region = method_window(starts[i])
            if region is None:
                continue
            assembly = region["assembly"]
            position = next((p for p, line in enumerate(assembly)
                             if line.startswith(f"{pc:#x}:")), None)
            writer_edges.append({
                **edge, "caller": region["address"], "metadata": region["metadata"],
                "context": [] if position is None else assembly[max(0, position-9):position+6],
            })
    document_input = {
        "loader_site": "0x33a439c", "controller_fields": controller_fields,
        "receiver_fields": receiver_fields,
        "controller_slot_stores": controller_store_sites,
        "receiver_list_stores": receiver_store_sites,
        "writer_callers": writer_edges,
        "document_builder": hex(document_builder),
        "builder_fields": [line for offset, line in fields[source_owner]
                           if offset == 0x28 or 0xb8 <= offset <= 0xe8],
    }
    boundary_regions = [region for address in priority[:32]
                        if (region := method_window(address)) is not None]
    access_pattern = re.compile(r"\b(?:ldr|str|ldur|stur|add|ldp|stp)\s+[^;]*(?:#0x28\b|#0x30\b|#0xd0\b|#0x54\b|#0x58\b)")
    list_operation = re.compile(r"\b(?:Add|AddRange|Insert|Clear|Remove|RemoveAt|set_Item|Sort|Reverse|GetEnumerator|get_Count)\s*\(")
    mutations = []
    scanned = 0
    for address in typed_methods[:512]:
        region = method_window(address)
        if region is None:
            continue
        scanned += 1
        assembly = region["assembly"]
        accesses = [{"instruction": line, "context": assembly[max(0, i-6):i+10]}
                    for i, line in enumerate(assembly) if access_pattern.search(line)]
        calls = [edge for edge in region["calls"]
                 if any(list_operation.search(row["signature"]) for row in edge["metadata"])]
        if accesses or calls:
            mutations.append({"address": hex(address), "metadata": region["metadata"],
                              "accesses": accesses, "list_calls": calls,
                              "window_capped": region["window_capped"]})
    # Audit 303: distinguish the actual equipment list EDHALFIAMLE from
    # the virtual list of equipped models and from the composed node list.
    # Shared generic List<T> methods do not necessarily have dump signatures;
    # preserve the complete bounded producer bodies, including inline Add.
    fitting_roots = {
        0x316a594: "base equipment model getter",
        0x3542b20: "derived equipment model getter",
        0x316b2cc: "equipment model list mutation candidate",
        0x316c4b0: "equipment model application candidate",
        0x316ffa8: "equipment model name list construction",
        0x316d990: "restore equipment references",
        0x31fed4c: "compose named model nodes",
        0x32b6434: "composed node list getter",
        0x32b607c: "composed node list finalizer",
        0x347cda0: "ordered node consumer",
        0x34806ec: "absolute pose consumer",
    }
    fitting_regions = {}
    for address, label in fitting_roots.items():
        region = method_window(address)
        if region is not None:
            region["label"] = label
            fitting_regions[hex(address)] = region
            print("RF_FITTING_MODEL_ORDER_REGION", json.dumps(region, separators=(",", ":")), flush=True)
    # Audit 304: the virtual getter appends six nullable base fields,
    # and its override appends two more. This is not EDHALFIAMLE or
    # the composed ILLIPBFOIJK node list; keep their proofs separate.
    model_order = {}
    for address, expected in (
        (0x316a594, [0xb8, 0xc0, 0xd8, 0xe0, 0xc8, 0xd0]),
        (0x3542b20, [0x260, 0x268]),
    ):
        assembly = fitting_regions[hex(address)]["assembly"]
        actual = []
        for pos, line in enumerate(assembly[:-1]):
            match = re.search(r"\bldr x1, \[x20, #(0x[0-9a-f]+)\]", line)
            if match and re.search(r"\bcbz x1,", " ".join(assembly[pos+1:pos+3])):
                actual.append(int(match[1], 16))
        if actual != expected:
            raise ValueError(f"equipment getter order changed at {address:#x}: {actual}")
        model_order[hex(address)] = [hex(offset) for offset in actual]
    if not any(edge["target"] == "0x316a594" for edge in fitting_regions["0x3542b20"]["calls"]):
        raise ValueError("derived equipment getter does not call base")
    print("RF_FITTING_EQUIPPED_MODEL_ORDER", json.dumps({
        "base": model_order["0x316a594"], "derived_append": model_order["0x3542b20"],
        "skips_null": True, "distinct_from_composed_nodes": True,
    }), flush=True)

    # The previous raw regex escaped the backslashes twice, so it
    # could never match normal Capstone instructions. Include typed
    # node consumers as candidates, without claiming their register roles.
    node_owner = "ILLIPBFOIJK"
    node_index_regions = []
    node_index_pattern = re.compile(r"\b(?:ldr|ldrsw|str|ldur|stur)\s+(?:w|x)\d+, \[x\d+, #0x54\]")
    if not node_index_pattern.search("0x1234: ldr w8, [x19, #0x54]"):
        raise ValueError("node index scanner regex does not match ARM64")
    if node_index_pattern.search("0x1234: ldr s8, [x19, #0x54]") or node_index_pattern.search("0x1234: ldr w8, [sp, #0x54]"):
        raise ValueError("node index scanner accepts float or stack access")
    node_related = {"ILLIPBFOIJK", "MKOAKJBABIJ", "KMGJMADMHKN", "FOEDLNHCMNF"}
    for address in starts:
        if address not in fitting_roots and not any(
            row["class"] in node_related or re.search(r"\bILLIPBFOIJK\b", row["signature"])
            for row in index[address]
        ):
            continue
        region = method_window(address)
        if region is None:
            continue
        accesses = [{"instruction": line, "context": region["assembly"][max(0, pos-8):pos+10]}
                    for pos, line in enumerate(region["assembly"]) if node_index_pattern.search(line)]
        if accesses:
            candidate = {"address": region["address"], "metadata": region["metadata"],
                         "accesses": accesses, "window_capped": region["window_capped"],
                         "register_owner_verified": False}
            node_index_regions.append(candidate)
            print("RF_FITTING_NODE_INDEX_REGION", json.dumps(candidate, separators=(",", ":")), flush=True)
    # Audit 305: prove the trivial accessor bodies separately from
    # the candidate scan. Follow both direct references and the composition
    # finalizers; the equipment getter order is NOT a frame/node index map.
    index_setter, index_getter, index_copy = 0x33205d8, 0x3321130, 0x332095c
    index_accessors = {}
    for address, expected in (
        (index_setter, "str w1, [x0, #0x54]"),
        (index_getter, "ldr w0, [x0, #0x54]"),
    ):
        region = method_window(address)
        if (region is None or not any(row["class"] == node_owner for row in region["metadata"])
                or len(region["assembly"]) < 2
                or region["assembly"][0].split(": ", 1)[-1].strip() != expected
                or region["assembly"][1].split(": ", 1)[-1].strip() != "ret"):
            raise ValueError(f"node index accessor changed at {address:#x}")
        index_accessors[hex(address)] = region
    index_callers = []
    for edge in n.callers({index_setter, index_getter, index_copy}):
        pc = int(edge["pc"], 16)
        i = bisect.bisect_right(starts, pc) - 1
        if i < 0:
            continue
        owner = starts[i]
        region = method_window(owner)
        if region is None:
            continue
        assembly = region["assembly"]
        position = next((p for p, line in enumerate(assembly)
                         if line.startswith(f"{pc:#x}:")), None)
        index_callers.append({**edge, "owner_address": hex(owner),
            "metadata": region["metadata"], "window_capped": region["window_capped"],
            "context": [] if position is None else assembly[max(0, position-32):position+20]})
    # The clone/copy method stores a value loaded from +0x9c. Its base
    # register may point to a different object, so retain its full body.
    # Include the functions reached at the end of the XML composition path.
    index_flow_roots = (0x332095c, 0x31fde38, 0x31fe674, 0x32b5df8,
        0x32b640c, 0x32b6940, 0x32b70e8, 0x32b8718, 0x32b6450,
        0x32b87e0, 0x32b5fe0, 0x347e108, 0x34804d4, 0x347d720, 0x3481030)
    index_flow_regions = {}
    for address in index_flow_roots:
        region = method_window(address)
        if region is not None:
            index_flow_regions[hex(address)] = region
    # A direct caller may be a small wrapper, or the setter may be
    # inlined. Keep list storage (+0x10 -> +0x28) and all typed node
    # constructors/mutators as separate evidence, not inferred ordering.
    node_list_writers = []
    node_store = re.compile(r"\b(?:str|stur|stp)\s+[^;]*\[x\d+,\s*#0x(?:28|54)\]")
    for address in starts:
        if not any(row["class"] == node_owner or
                   row["class"] == "MKOAKJBABIJ" or
                   re.search(r"\bILLIPBFOIJK\b", row["signature"])
                   for row in index[address]):
            continue
        region = method_window(address)
        if region is None:
            continue
        assembly = region["assembly"]
        stores = [{"instruction": line, "context": assembly[max(0, pos-12):pos+8]}
                  for pos, line in enumerate(assembly) if node_store.search(line)]
        if stores:
            node_list_writers.append({"address": hex(address), "metadata": region["metadata"],
                "stores": stores, "window_capped": region["window_capped"]})
    # The source of the copy is an ILLIPBFOIJK argument. Retain stores
    # whose byte ranges overlap +0x9c, including wide and paired stores.
    # An immediate displacement alone does not identify the base object.
    source_classes = {node_owner}
    frontier = {node_owner}
    while frontier:
        frontier = {name for name, parents in bases.items() if parents & frontier} - source_classes
        source_classes.update(frontier)
    source_store = re.compile(
        r": (st(?:r|ur|tr)[bh]?|stp|stnp)\s+([bhsdqxw](?:\d+|zr))"
        r"(?:,\s*([bhsdqxw](?:\d+|zr)))?,\s*\[(x\d+),\s*#(-?(?:0x[\da-f]+|\d+))\]"
    )
    register_width = {"b": 1, "h": 2, "s": 4, "w": 4, "d": 8, "x": 8, "q": 16}
    copy_store_candidates = []
    for address in starts:
        if address not in index_flow_roots and address not in fitting_roots and not any(
            row["class"] in source_classes or re.search(r"\bILLIPBFOIJK\b", row["signature"])
            for row in index[address]
        ):
            continue
        region = method_window(address)
        if region is None:
            continue
        assembly = region["assembly"]
        for pos, line in enumerate(assembly):
            match = source_store.search(line)
            if match is None:
                continue
            opcode, first, second, base, displacement = match.groups()
            offset = int(displacement, 0)
            width = ({"b": 1, "h": 2}[opcode[-1]] if opcode.endswith(("b", "h"))
                     else register_width[first[0]] + (register_width[second[0]] if second else 0))
            if offset < 0xa0 and offset + width > 0x9c:
                copy_store_candidates.append({
                    "method": hex(address), "metadata": region["metadata"],
                    "instruction": line, "base_register": base, "width": width,
                    "entry": assembly[:12], "context": assembly[max(0, pos-8):pos+5],
                })
    copy_store_candidates.sort(key=lambda row: not any(
        item["class"] in source_classes for item in row["metadata"]))
    copy_source_audit = {
        "field_declarations": {
            name: [line for offset, line in fields[name] if 0x90 <= offset <= 0xa0]
            for name in sorted(source_classes)
        },
        "callers": [row for row in index_callers if row["target"] == hex(index_copy)],
        "store_candidates": copy_store_candidates,
    }
    index_flow_audit = {
        "field": "ILLIPBFOIJK.KAOMJBPBPDK",
        "setter": hex(index_setter), "getter": hex(index_getter),
        "accessors_verified": True, "accessors": index_accessors,
        "direct_callers": index_callers, "flow_regions": index_flow_regions,
        "node_list_writer_candidates": node_list_writers,
        "copy_source_audit": copy_source_audit,
        "source_index_assignment_verified": False,
        "composed_node_order_verified": False,
    }
    print("RF_FITTING_INDEX_FLOW", json.dumps(index_flow_audit, separators=(",", ":")), flush=True)
    fitting_order_audit = {
        "regions": fitting_regions,
        "equipped_model_order": model_order,
        "equipped_model_order_verified": True,
        "index_flow_audit": index_flow_audit,
        "node_index_declarations": [line for offset, line in fields[node_owner] if offset == 0x54],
        "node_index_regions": node_index_regions,
        "model_list_declarations": {name: [line for offset, line in fields[name]
            if "GAIOKEPOMOD" in line] for name in (source_owner, argument_owner, "KEOOAFHAEHO")},
        "scope": "equipment demonstration; no combat solver changes",
        "composed_node_order_verified": False,
    }
    print("RF_FITTING_NODE_INDEX_FIELDS", json.dumps({
        "declarations": fitting_order_audit["node_index_declarations"],
        "region_addresses": [r["address"] for r in node_index_regions],
    }), flush=True)
    producer_audit = {
        "fitting_order_audit": fitting_order_audit,
        "raw_source_blocks": raw_source_blocks,
        "typed_field_candidates": typed_field_candidates,
        "override_callers": upstream,
        "boundary_regions": boundary_regions,
        "boundary_truncated": len(priority) > 32,
        "typed_method_count": len(typed_methods),
        "typed_methods_scanned": scanned,
        "typed_scan_truncated": len(typed_methods) > 512,
        "field_and_list_candidates": mutations,
        "source_and_argument_register_roles_verified": True,
        "source_field_declarations": {name: [line for offset, line in fields[name]
            if offset in (0x28, 0x30, 0x54, 0x58, 0xd0)]
            for name in (source_owner, argument_owner, "GAIOKEPOMOD", "KEOOAFHAEHO")},
        "argument_list_copy": {"source_owner": source_owner, "source_offset": "0x30",
            "destination_owner": argument_owner, "destination_offset": "0x58",
            "constructor_candidate": "0x2663214"},
        "concrete_argument_type_verified": False,
        "composed_node_order_verified": False,
    }
    print("RF_WIND_MODEL_LIST_PRODUCER", json.dumps(producer_audit, separators=(",", ":")), flush=True)
    report = {"controller_fields": controller_fields, "receiver_fields": receiver_fields,
        "document_input": document_input,
        "source_declarations": source_declarations, "copy_direct_callers": direct_callers,
        "producer_audit": producer_audit,
        "direct_store_candidates": stores,
        "source_fields": source_fields, "source_read_candidates": source_reads,
        "reference_transfer": {"source_owner": source_owner, "source_offset": "0xd0",
            "method": hex(copy_method), "receiver_owner": argument_owner, "receiver_offset": "0x28",
            "is_controller_string_list": False}}
    print("RF_WIND_MODEL_LIST_FIELDS", json.dumps(report, separators=(",", ":")), flush=True)
    return report


def audit_wind_controller_order(n, dump, out):
    """Trace the original parser and pose-list consumer, not mesh-fit permutations."""
    methods=methods_from_dump(dump)
    index=collections.defaultdict(list)
    for address,owner,signature in methods:
        index[address].append({"class":owner,"signature":signature})
    starts=sorted(index)
    roots={
        0x31fb7f8:("original edge attribute parser",0x86c,"990391255849da104cf71d8a94cefed3828e7ebd4f3b03a10648ccddd395f9ba"),
        0x33efdc0:("original absolute frame reader",0x2a8,"1006480830c734d3e8ea6341d8caa80458d387c91cb76082865892ddd8c5237e"),
        0x349b0bc:("original animation frame path A",0xf8,"d0eb52867a1a14d0e448cb577d0e90709bcb12afe737c63d0924cc11d4187628"),
        0x349b230:("original animation frame path B",0x160,"71d53c1f9e959f3d6ad53ef4d75a067ac0d62f404b69378f79993ac638236d65"),
        0x34806ec:("original absolute pose consumer",0x238,"118eca9869d722da77f2c12989af655f1243a442f246e6232023a30fc19e4615"),
        0x32b8228:("original macro update pass",0xac,"8fcfd62e05af7419e278a28603e9309d2c558bc80dfb03e5810c0f4530c0af6b"),
    }
    # Pin the named alignment and macro-list entry points independently of
    # the breadth-first traversal cap. Hashes originate in the original APK
    # audit, not the XML ordering or the mesh fit.
    roots.update({
        0x347d720:("Align and named-node delta producer",0x668,"fb3e50bed30b36a1132c74576cd8c4af7f90cce4ab17c163f9105265b3d42e6a"),
        0x347dd88:("named alignment adjacent follow-up A",0x140,"ba7a14afd3377c15d8c5bccdbf70526b192d4962b8668e1d7c00220ebb22f913"),
        0x347dec8:("named alignment adjacent follow-up B",0x64,"75b624a413279b7b4b7d20ee56599818ce9e650efc8f89f74e523d7fe7bb5b7a"),
        0x3320724:("macro candidate A",0x7c,"246b45c6ec1beda295e906e5e0a8b5288bd8fc9c531f6245a991356f04f6e983"),
        0x3326234:("macro candidate B",0x108,"168df31833684c8e6b633bd48989c57a4607ac483c8f2e8ff9df14fd90402e51"),
        0x33264a0:("macro candidate C",0x120,"7d2f486a2cac7c3593484834f78c6f446540438a7078d7e2293f2cd9bb49b6a6"),
        0x349b1bc:("working frame index getter",0x74,"95b74afdaa03b61962db966f9fd7122411633d693502f1091d09e79e204672da"),
        0x32b6434:("ordered node list getter",0x1c,"39dbaa7a2463c3b0f1edd00dd3a1df26d3e0676707ed5727f29d04815c27d414"),
        0x31fd150:("model finalization candidate",0x1fc,"7ec265a861910c27f101ed22d374ca6ace7965d9bb825df434f2a1fcf8d0b567"),
        0x31fda78:("XML Nodes enumeration and finalization",0x3c0,"03aa20391ea8e99629ad02c44d161d3271baa9e19992e3f1ef7d1f0dd26d9dc0"),
        0x31fde38:("model list construction candidate",0x83c,"d8d05cfdb45f528c98796c94181288da750ed0899e05b0ff0bda8156541d271a"),
        0x347cda0:("controller ordered model assignment",0x174,"24ad565a09e416f0389d9446afc3fc37a26c57c96d82df8922b0395b596e3dc6"),
        0x2fa5f90:("XYZ subtraction",0xa0,"646404a30cec631e37c099e06b2585301d63d21ca22a44a2c2e9e3e4073733fc"),
        0x2fa72a4:("XYZ copy constructor",0x44,"9b794c9d3cc9fd9954a6b7ff35c0d77fa0c0293d7d942d3ad98d2a8f16697c88"),
        0x2fa6c98:("XYZ in-place addition",0x34,"d70e02beb0ce80a332d318de75adc99e5b423c8f56bea495f0b591b579ed7228"),
    })
    # Emit bounded hash-locked disassembly directly in logs, independently
    # of the generic report cap. Do not equate call sites with proven order.
    focused=(0x347d720,0x347dd88,0x347dec8,0x3320724,0x3326234,0x33264a0,
             0x32b6434,0x31fd150,0x31fde38,0x347cda0,0x34806ec,0x32b8228,
             0x2fa5f90,0x2fa72a4,0x2fa6c98,0x31fda78,0x349b1bc)
    focused_regions={}
    for address in focused:
        label,size,digest=roots[address]
        region=n.region(address,label,size,digest)
        for edge in region["calls"]:
            edge["metadata"]=index.get(int(edge["target"],16),[])
        print("RF_WIND_FOCUSED_REGION",json.dumps(region,ensure_ascii=True,separators=(",",":")),flush=True)
        focused_regions[address]=region
    # Audit 270 captured the finalizer and the suffix-pair helper.
    # Pin those windows and inspect the separate name lookup, macro-list
    # getter and macro parser without assuming a composed model permutation.
    finalizer_regions={}
    finalizer_hashes={
        0x32b607c:(728,"e78c7fafae9ff6a60cf0c85163b94edd854d734449434651447c80c73a4aceaf"),
        0x32b6450:(1076,"b033bffe0cd2f81b9887d683c5a25ca59402807a555d968eff8d090a73ea2c92"),
        0x32b6354:(184,"2fabc94504851d0f2762cc668cf77d5eada18e1cb93a02305a09e897ae9bb9f4"),
        0x32b6884:(28,"a9a5978f96b72ea14fcbb385769ac4998cf001e2e306c327d6330cd8b9fd6850"),
        0x31fc724:(132,"34b11981b088ededc62982917c8ed9f5396b73be2e2bd9e7734d67ee64aa84dc"),
        0x32b820c:(28,"40bb24b8da35d9fcc2a296f67b7bb3458073d32521be412e45e3e51ae144f968"),
        0x31fc7a8:(672,"38893966a774da35048fbd353d2674a9f947a6101e34b765ac9f66df1cd5f7cf"),
        0x32b8338:(28,"c6c87ab9add1962a66275eb614bff8be302762a1878bf342aeb142a48dfa968a"),
        0x3320fd8:(180,"79dc9814baee8260440d92465733c7a1fb4eab961189520012c194c76c1c08ef"),
        0x332115c:(36,"c5548098653e68a9b4b85d8eb07fad6de417b5ff71d87da4d0edda104bd4a7c5"),
        0x3321460:(28,"ea13b51c9d489a9d57372de601b31f050c42f80ca4caf03f5fab63a84fdb1c2c"),
        0x2fa6f44:(36,"6988dc6b0b9378a153909091c125914bba4391a6c0c7f0705b7facf60db3c869"),
        0x2fa66b4:(28,"1d137bb9ff616680c238d7f950f55c5e4fe83f95f3c1ed823d204d883c87a667"),
        0x31fd970:(132,"1fe90824e9666028545ac01e27cc50d1e9a5f2643dd26fd69008929a0b238abe"),
        0x31fd9f4:(132,"4ce5e895bccc8a7bdc2f65e5c3e59f333d3b15d4e5a9a0be6725aa0fb10d242b"),
        0x31ff4f0:(544,"01a329c32a3299788b0c446848c409328bc7cbb38f2002ad4803761095996c59"),
    }
    for address,label in ((0x32b607c,"center-of-mass node list finalizer"),
                          (0x32b6450,"suffix index-pair helper"),
                          (0x32b6354,"named node lookup"),
                          (0x32b6884,"macro list getter"),
                          (0x31fc724,"macro XML parser"),
                          (0x32b820c,"node name dictionary getter"),
                          (0x31fc7a8,"macro child name and coefficient parser"),
                          (0x32b8338,"physical node list getter"),
                          (0x3320fd8,"initial node position setter"),
                          (0x332115c,"node position reset"),
                          (0x3321460,"absolute pose setter"),
                          (0x2fa6f44,"coordinate assignment helper"),
                          (0x2fa66b4,"native coordinate to Vector3 conversion"),
                          (0x31fd970,"indexed macro child name key"),
                          (0x31fd9f4,"indexed macro coefficient key"),
                          (0x31ff4f0,"indexed macro key cache expansion")):
        i=bisect.bisect_right(starts,address)
        if address not in index or i>=len(starts):
            raise ValueError(f"missing wind finalizer metadata at {address:#x}")
        size=starts[i]-address
        if not 4<=size<=16384 or size%4:
            raise ValueError(f"invalid wind finalizer window at {address:#x}: {size}")
        pinned=finalizer_hashes.get(address)
        if pinned and size!=pinned[0]:
            raise ValueError(f"wind finalizer window length changed at {address:#x}: {size}")
        region=n.region(address,label,size,pinned[1] if pinned else None)
        region["metadata"]=index[address]
        region["next_metadata_start"]=hex(starts[i])
        for edge in region["calls"]:
            edge["metadata"]=index.get(int(edge["target"],16),[])
        finalizer_regions[address]=region
        print("RF_WIND_FINALIZER_REGION",json.dumps(region,ensure_ascii=True,separators=(",",":")),flush=True)
    # Instruction-level contract from successful audit run 48020128964.
    # This proves the static consumer and append mechanism, not the
    # runtime name permutation or the correctness of the rendered mesh.
    required={
        # Audit 274: cache extends both lists from current count through
        # requested index inclusive; parser consumes indices 1..NodesCount.
        0x31ff4f0:{
            0x31ff56c:"ldr x21, [x20, #0x10]",
            0x31ff574:"ldr w22, [x21, #0x18]",
            0x31ff578:"cmp w22, w19",
            0x31ff57c:"b.le #0x31ff59c",
            0x31ff5d8:"bl #0x2d0e850",
            0x31ff624:"str x1, [x0, #0x20]!",
            0x31ff640:"bl #0x2663920",
            0x31ff648:"ldr x21, [x20, #0x18]",
            0x31ff66c:"bl #0x2d0e850",
            0x31ff6ac:"str x1, [x0, #0x20]!",
            0x31ff6c8:"bl #0x2663920",
            0x31ff6cc:"add w22, w22, #1",
            0x31ff6d0:"cmp w22, w19",
            0x31ff6d4:"b.gt #0x31ff580",
            0x31ff708:"cbnz x21, #0x31ff5f0",
        },
        # Audit 273: exact assignment and Vector3 extraction, no arithmetic.
        0x2fa6f44:{
            0x2fa6f48:"cbz x1, #0x2fa6f64",
            0x2fa6f4c:"ldr d0, [x1, #0x10]",
            0x2fa6f50:"str d0, [x0, #0x10]",
            0x2fa6f54:"ldr s0, [x1, #0x18]",
            0x2fa6f58:"str s0, [x0, #0x18]",
        },
        0x2fa66b4:{
            0x2fa66b8:"cbz x0, #0x2fa66cc",
            0x2fa66bc:"ldp s0, s1, [x0, #0x10]",
            0x2fa66c0:"ldr s2, [x0, #0x18]",
        },
        0x31fd970:{
            0x31fd9ac:"ldr x0, [x20, #0x10]",
            0x31fd9b4:"ldr w8, [x0, #0x18]",
            0x31fd9c8:"bl #0x31ff4f0",
            0x31fd9ec:"b #0x2663650",
        },
        0x31fd9f4:{
            0x31fda30:"ldr x0, [x20, #0x18]",
            0x31fda38:"ldr w8, [x0, #0x18]",
            0x31fda4c:"bl #0x31ff4f0",
            0x31fda70:"b #0x2663650",
        },
        # Audit 272: separate protected initial position and two coordinate objects.
        0x3320fd8:{
            0x3321028:"bl #0x2fa66b4",
            0x332105c:"bl #0x1b8d96c",
            0x3321074:"stur q0, [x19, #0x28]",
            0x3321078:"stur q1, [x19, #0x18]",
        },
        0x332115c:{
            0x3321164:"ldr x0, [x0, #0x40]",
            0x332116c:"ldr x1, [x8, #0x38]",
            0x3321178:"b #0x2fa6f44",
        },
        0x3321460:{
            0x3321464:"ldr x0, [x0, #0x38]",
            0x3321474:"b #0x2fa6f44",
        },
        0x32b8338:{0x32b8344:"ldr x0, [x8, #0x18]"},
        0x31fc7a8:{
            0x31fc870:"bl #0x3036500",
            0x31fc8bc:"mov w23, wzr",
            0x31fc8fc:"add w23, w23, #1",
            0x31fc900:"mov w1, w23",
            0x31fca1c:"cmp w22, w23",
            0x31fc904:"bl #0x31fd970",
            0x31fc92c:"bl #0x3036388",
            0x31fc934:"fmov s8, wzr",
            0x31fc938:"tbz w19, #0, #0x31fc9a4",
            0x31fc97c:"bl #0x31fd9f4",
            0x31fc99c:"bl #0x30349a0",
            0x31fc9bc:"bl #0x280de78",
            0x31fc9f4:"str x25, [x0, #0x20]!",
            0x31fca20:"b.ne #0x31fc8c0",
        },
        # Audit 271: distinct macro/general/dictionary storage, including
        # both constructor branches converging before index assignment.
        0x32b6354:{
            0x32b6390:"ldr x9, [x8, #0x10]",
            0x32b63a4:"bl #0x2d0db3c",
            0x32b63cc:"ldr x0, [x8, #0x30]",
            0x32b63e8:"bl #0x22c6c28",
            0x32b63f4:"csel x0, x8, xzr, ne",
        },
        0x32b6884:{0x32b6890:"ldr x0, [x8, #0x20]"},
        0x32b820c:{0x32b8218:"ldr x0, [x8, #0x30]"},
        0x31fc724:{
            0x31fc758:"ldr w8, [x20, #0x50]",
            0x31fc75c:"cmp w8, #1",
            0x31fc76c:"ldr x20, [x20, #0xc8]",
            0x31fc78c:"mov w2, #1",
            0x31fc794:"b #0x31fc7a8",
        },
        0x32b607c:{
            0x32b6164:"bl #0x2664418",
            0x32b6180:"bl #0x23893b8",
            0x32b6190:"ldr x1, [x22, #0x10]",
            0x32b6198:"bl #0x32b6354",
            0x32b619c:"mov x20, x0",
            0x32b6208:"bl #0x3b5bf34",
            0x32b620c:"ldr x8, [x19, #0x10]",
            0x32b6214:"ldr x0, [x8, #0x38]",
            0x32b6234:"ldrsw x10, [x0, #0x18]",
            0x32b624c:"str w9, [x0, #0x18]",
            0x32b6250:"str x20, [x8, #0x20]!",
            0x32b6260:"b #0x32b6178",
            0x32b6274:"bl #0x2663920",
            0x32b6278:"b #0x32b6178",
        },
        0x32b6450:{
            0x32b6520:"stp wzr, w8, [x19, #0x18]",
            0x32b6534:"bl #0x2ea8194",
            0x32b659c:"ldr x23, [x21, #0x48]",
            0x32b65b8:"bl #0x2d0fc70",
            0x32b65d4:"bl #0x2d0fc70",
            0x32b65e0:"bl #0x2d0db3c",
            0x32b65f4:"bl #0x2d04b30",
            0x32b6640:"bl #0x2d0db3c",
            0x32b664c:"ldr w24, [x21, #0x54]",
            0x32b6650:"ldr w25, [x22, #0x54]",
            0x32b6670:"mov w1, w24",
            0x32b6674:"mov w2, w25",
            0x32b66b8:"str x23, [x0, #0x20]!",
            0x32b66e4:"str x22, [x0, #0x10]!",
            0x32b66f0:"str x21, [x22, #0x10]!",
        },
        0x349b1bc:{
            0x349b1cc:"mov w19, w1",
            0x349b1ec:"ldr w8, [x20, #0x1c]",
            0x349b1f0:"cmp w8, w19",
            0x349b1f4:"b.le #0x349b21c",
            0x349b1f8:"ldr x0, [x20, #0x10]",
            0x349b208:"mov w1, w19",
            0x349b218:"b #0x2663650",
            0x349b220:"mov x0, xzr",
        },
        0x31fda78:{
            0x31fdb1c:"blr x9",
            0x31fdb5c:"blr x9",
            0x31fdb74:"blr x9",
            0x31fdbf0:"tbz w0, #0, #0x31fdca8",
            0x31fdc4c:"blr x8",
            0x31fdca0:"bl #0x31fde38",
            0x31fdca4:"b #0x31fdb98",
            0x31fdd3c:"bl #0x32b607c",
        },
        0x2fa5f90:{
            0x2fa5fa8:"mov x19, x1",
            0x2fa5fac:"mov x20, x0",
            0x2fa5fd8:"ldr d8, [x20, #0x10]",
            0x2fa5fdc:"ldr d9, [x19, #0x10]",
            0x2fa5fe0:"ldr s10, [x20, #0x18]",
            0x2fa5fe8:"ldr s11, [x19, #0x18]",
            0x2fa6000:"fsub v8.2s, v8.2s, v9.2s",
            0x2fa6004:"fsub s9, s10, s11",
            0x2fa600c:"str d8, [x19, #0x10]",
            0x2fa6010:"str s9, [x19, #0x18]",
        },
        0x2fa72a4:{
            0x2fa72c8:"ldr d0, [x20, #0x10]",
            0x2fa72cc:"str d0, [x19, #0x10]",
            0x2fa72d0:"ldr s0, [x20, #0x18]",
            0x2fa72d4:"str s0, [x19, #0x18]",
        },
        0x2fa6c98:{
            0x2fa6ca8:"fadd v0.2s, v0.2s, v1.2s",
            0x2fa6cb8:"fadd s0, s0, s1",
        },
        0x347d720:{
            0x347db98:"bl #0x32b6354",
            0x347dbac:"ldr w20, [x21, #0x54]",
            0x347dbb0:"mov w1, #2",
            0x347dbb8:"bl #0x349b1bc",
            0x347dbd0:"mov w1, w20",
            0x347dbd8:"bl #0x2663650",
            0x347dbe4:"mov x22, x0",
            0x347dc10:"mov x0, x22",
            0x347dbdc:"ldr x1, [x21, #0x38]",
            0x347dbe8:"bl #0x2fa5f90",
            0x347dc04:"mov x20, x0",
            0x347dc08:"bl #0x2fa72a4",
            0x347dc0c:"ldr x1, [x21, #0x40]",
            0x347dc18:"bl #0x2fa5f90",
            0x347dc34:"mov x21, x0",
            0x347dc38:"bl #0x2fa72a4",
            0x347dc48:"bl #0x32b6434",
            0x347dc84:"bl #0x23893b8",
            0x347dc94:"ldr x0, [x22, #0x38]",
            0x347dc9c:"mov x1, x20",
            0x347dca4:"bl #0x2fa6c98",
            0x347dca8:"ldr x0, [x22, #0x40]",
            0x347dcb0:"mov x1, x21",
            0x347dcb8:"bl #0x2fa6c98",
            0x347dcbc:"b #0x347dc7c",
        },
        0x32b6434:{
            0x32b6438:"ldr x8, [x0, #0x10]",
            0x32b6440:"ldr x0, [x8, #0x28]",
        },
        0x31fde38:{
            0x31fe114:"tbnz w24, #0, #0x31fe1f8",
            0x31fe118:"tbnz w0, #0, #0x31fe1f8",
            0x31fe168:"bl #0x33264a0",
            0x31fe18c:"bl #0x31fc724",
            0x31fe1f0:"cbnz x21, #0x31fe38c",
            0x31fe218:"bl #0x3320af0",
            0x31fe30c:"bl #0x32b8338",
            0x31fe358:"b #0x31fe38c",
            0x31fe398:"bl #0x3320fd8",
            0x31fe19c:"bl #0x32b6884",
            0x31fe1c4:"ldrsw x10, [x0, #0x18]",
            0x31fe1e0:"str x21, [x8, #0x20]!",
            0x31fe3a4:"bl #0x32b6434",
            0x31fe3ac:"ldr w8, [x0, #0x18]",
            0x31fe3b4:"str w8, [x21, #0x54]",
            0x31fe598:"bl #0x32b6434",
            0x31fe5d4:"str x21, [x8, #0x20]!",
            0x31fe604:"bl #0x32b820c",
            0x31fe614:"ldr x1, [x21, #0x48]",
            0x31fe620:"tbnz w0, #0, #0x31fe64c",
            0x31fe62c:"bl #0x32b820c",
            0x31fe648:"bl #0x22c541c",
        },
        # The outer index selects both a model node and a working channel.
        # The inner index selects the current time sample from that channel.
        0x34806ec:{
            0x348077c:"mov w20, wzr",
            0x3480784:"cmp w20, w8",
            0x3480788:"b.ge #0x3480860",
            0x3480798:"bl #0x32b6434",
            0x34807a4:"mov w1, w20",
            0x34807a8:"bl #0x2663650",
            0x34807b8:"mov x21, x0",
            0x34807e0:"ldr x0, [x19, #0x138]",
            0x34807f0:"mov w1, w20",
            0x34807f4:"bl #0x2663650",
            0x34807fc:"ldr w1, [x19, #0x140]",
            0x3480804:"bl #0x2663650",
            0x3480834:"mov x0, x21",
            0x348083c:"bl #0x3321460",
            0x3480854:"add w20, w20, #1",
            0x3480858:"cbnz x8, #0x3480780",
        },
        0x32b8228:{
            0x32b826c:"ldr x9, [x8, #0x20]",
            0x32b829c:"bl #0x2663650",
            0x32b82a8:"bl #0x3326234",
        },
    }
    checked_regions={**focused_regions,**finalizer_regions}
    for address,checks in required.items():
        actual={int(line.split(":",1)[0],16):line.split(":",1)[1].strip()
                for line in checked_regions[address]["assembly"]}
        for pc,expected in checks.items():
            if actual.get(pc)!=expected:
                raise ValueError(f"wind controller contract mismatch at {pc:#x}: {actual.get(pc)!r}")
    key_literals={x["literal"] for x in finalizer_regions[0x31ff4f0]["literals"]}
    if not {"{0}{1}","ChildNode","LCC"} <= key_literals:
        raise ValueError("wind indexed macro cache literal mismatch")
    static_contract={
        "instruction_count":sum(len(checks) for checks in required.values()),
        "delta_consumer_static_verified":True,
        "delta_producer_static_verified":True,
        "delta_formula":"sample_xyz - reference_field_xyz, independently for +0x38 and +0x40",
        "sample_lookup":"named node +0x54 in working animation frame at index 2 via 0x349b1bc",
        "working_frame_index":2,
        "working_frame_selector_static_verified":True,
        "absolute_pose_channel_lookup":"model.nodes[i] receives working_channels[i][cursor_140] when unmasked",
        "finalizer_semantics_verified":True,
        "finalizer_list_offset":0x38,
        "finalizer_behavior":"resolve each input name and append reference to separate +0x38 list; log missing name",
        "suffix_pair_helper_static_verified":True,
        "suffix_pair_behavior":"clear pair list, match _1 to _2, append pair of +0x54 indices and set mutual +0x10 references",
        "named_lookup_static_verified":True,
        "name_dictionary_offset":0x30,
        "macro_child_parser_wrapper_static_verified":True,
        "constructor_common_index_assignment_static_verified":True,
        "constructor_index_behavior":"both physical and macro branches assign +0x54 from current general list count before append; name dictionary keeps first entry",
        "coordinate_handlers_static_verified":True,
        "initial_position_storage":"converted Vector3 encoded at node +0x18..+0x37; distinct from +0x38/+0x40",
        "coordinate_reset_route":"0x332115c passes destination +0x40 and source +0x38 to 0x2fa6f44",
        "absolute_pose_route":"0x3321460 passes destination +0x38 and input to 0x2fa6f44",
        "macro_child_parser_static_verified":True,
        "macro_child_parser_behavior":"NodesCount iterations, indexed name and optional coefficient (default zero), append each pair in enumeration order",
        "coordinate_assignment_helper_verified":True,
        "coordinate_assignment_behavior":"copy XYZ float bits at +0x10,+0x14,+0x18 into existing destination; no arithmetic",
        "coordinate_vector_conversion_static_verified":True,
        "macro_indexed_key_cache_access_static_verified":True,
        "macro_indexed_key_cache_expansion_static_verified":True,
        "macro_indexed_key_cache_behavior":"extend ChildNode and LCC lists from current count through requested index inclusive; retain existing entries",
        "macro_child_key_indices":"1..NodesCount inclusive; cache itself begins at index 0",
        "composed_model_order_verified":False,
        "delta_pairs":[{"field":0x38,"delta_register":"x20","call":"0x347dca4"},
                       {"field":0x40,"delta_register":"x21","call":"0x347dcb8"}],
        "apply_method":"0x2fa6c98",
        "ordered_list_getter":"0x32b6434",
        "general_list_offset":0x28,
        "macro_list_offset":0x20,
        "node_index_offset":0x54,
        "append_mechanism_static_verified":True,
        "xml_node_enumeration_loop_static_verified":True,
        "xml_node_enumeration":"0x31fda78 -> 0x31fde38; finalization 0x32b607c",
        "native_order_verified":False,
        "runtime_integration_verified":False,
    }
    print("RF_WIND_STATIC_CONTRACT",json.dumps(static_contract,separators=(",",":")),flush=True)
    # Keep direct caller locations with metadata, but never treat a caller
    # or a literal alone as proof of the serialized node order.
    calls=n.callers(set(roots))
    caller_starts=set()
    for call in calls:
        pc=int(call["pc"],16)
        i=bisect.bisect_right(starts,pc)-1
        if i>=0:
            addr=starts[i]
            call["candidate_owner_address"]=hex(addr)
            call["metadata"]=index[addr]
            if pc-addr<8192:caller_starts.add(addr)
    # Resolve the caller of the actual node constructor, rather than the
    # edge parser at 0x31fb7f8.
    order_callers={}
    for call in calls:
        if int(call["target"],16)!=0x31fde38 or "candidate_owner_address" not in call:
            continue
        address=int(call["candidate_owner_address"],16)
        if address in order_callers:continue
        i=bisect.bisect_right(starts,address)
        if i>=len(starts):continue
        size=starts[i]-address
        if not 4<=size<=16384 or size%4:continue
        region=n.region(address,"native node-constructor caller",size)
        region["metadata"]=index[address]
        for edge in region["calls"]:
            edge["metadata"]=index.get(int(edge["target"],16),[])
        order_callers[address]=region
        print("RF_WIND_ORDER_CALLER",json.dumps(region,separators=(",",":")),flush=True)
    # Audit 275: the individual XML parser is verified, but the
    # caller which combines equipment and missile skeletons is not.
    # Trace the reverse call graph independently of the generic BFS cap.
    composition_regions={}
    composition_edges=[]
    composition_frontier={0x31fda78}
    composition_seen=set(composition_frontier)
    composition_truncated=False
    # Depth 3 reaches the model controller; inspect the callers that supply its document list.
    for depth in range(1,6):
        if not composition_frontier:break
        next_frontier=set()
        for edge in n.callers(composition_frontier):
            pc=int(edge["pc"],16)
            i=bisect.bisect_right(starts,pc)-1
            if i<0 or i+1>=len(starts):continue
            address=starts[i]
            size=starts[i+1]-address
            if not 4<=size<=16384 or size%4 or pc>=address+size:continue
            composition_edges.append({"depth":depth,"pc":edge["pc"],
                "target":edge["target"],"owner":hex(address),"metadata":index[address]})
            if address in composition_seen:continue
            if len(composition_regions)>=48:
                composition_truncated=True
                continue
            composition_seen.add(address)
            try:
                region=n.region(address,"composed skeleton reverse caller",size)
            except ValueError:
                composition_truncated=True
                continue
            region["depth"]=depth
            region["metadata"]=index[address]
            for call in region["calls"]:
                call["metadata"]=index.get(int(call["target"],16),[])
            composition_regions[address]=region
            next_frontier.add(address)
            print("RF_WIND_COMPOSITION_CALLER",json.dumps(region,separators=(",",":")),flush=True)
        composition_frontier=next_frontier
    if composition_frontier:composition_truncated=True
    print("RF_WIND_COMPOSITION_TRACE",json.dumps({"edges":composition_edges,
        "regions":len(composition_regions),"truncated":composition_truncated,
        "runtime_order_verified":False},separators=(",",":")),flush=True)
    # Follow the post-load passes before treating XML order as animation order.
    loader=composition_regions[0x31fed4c]
    post_load=[]
    for site,target in ((0x31ff138,0x32b8718),(0x31ff144,0x32b6940),
                        (0x31ff154,0x32b5df8),(0x31ff160,0x32b640c)):
        if not any(call["pc"]==hex(site) and call["target"]==hex(target)
                   for call in loader["calls"]):
            raise ValueError(f"model post-load call changed at {site:#x}")
        end=starts[bisect.bisect_right(starts,target)]
        region=n.region(target,"model post-load pass",end-target)
        region["metadata"]=index[target]
        for call in region["calls"]:
            call["metadata"]=index.get(int(call["target"],16),[])
        post_load.append(region)
        print("RF_WIND_POST_LOAD_PASS",json.dumps(region,separators=(",",":")),flush=True)
    # Track the string list through the controller, XML lookup and post-load pass.
    # Its elements identify documents; they cannot resolve channels within one XML.
    list_route={
        0x3398108: ("0x339812c: mov x20, x1","0x33982a8: mov x1, x20",
                    "0x33982b0: bl #0x31fed4c"),
        0x31fed4c: ("0x31fed70: mov x20, x1","0x31fef14: ldr x22, [sp, #0x30]",
                    "0x31fef64: mov x1, x22","0x31fef6c: bl #0x349a1cc",
                    "0x31fef70: mov x1, x0","0x31fef7c: bl #0x31ff278",
                    "0x31fef80: mov x23, x0","0x31fefa8: mov x1, x23",
                    "0x31fefac: mov x2, x22","0x31fefb0: bl #0x31fe674",
                    "0x31ff14c: mov x1, x20","0x31ff154: bl #0x32b5df8"),
    }
    for owner, instructions in list_route.items():
        if not set(instructions).issubset(composition_regions[owner]["assembly"]):
            raise ValueError(f"model document list route changed at {owner:#x}")
    print("RF_WIND_DOCUMENT_LIST_ROUTE",json.dumps({
        "controller":"0x3398108","document_lookup":"0x31ff278",
        "document_parser":"0x31fe674","post_load":"0x32b5df8",
        "within_document_channel_order_verified":False}),flush=True)
    model_list_fields = audit_wind_model_list_fields(
        n, dump, index, starts, composition_regions[0x33a4314])
    pending=collections.deque((a,0) for a in roots)
    pending.extend((a,1) for a in sorted(caller_starts)[:48])
    seen=set()
    regions=[]
    while pending and len(regions)<96:
        address,depth=pending.popleft()
        if address in seen:continue
        seen.add(address)
        label,size,digest=roots.get(address,("direct controller candidate",None,None))
        if size is None:
            i=bisect.bisect_right(starts,address)
            if i>=len(starts):continue
            size=min(starts[i]-address,8192)&~3
        if size<4:continue
        try:
            region=n.region(address,label,size,digest)
        except ValueError:
            if address in roots:raise
            continue
        region["metadata"]=index.get(address,[])
        region["depth"]=depth
        for call in region["calls"]:
            target=int(call["target"],16)
            call["metadata"]=index.get(target,[])
            if depth<2 and target in index and target not in seen:
                pending.append((target,depth+1))
        regions.append(region)
    if not set(roots).issubset({int(r["address"],16) for r in regions}):
        raise ValueError("missing original wind controller evidence")
    report={"native_sha256":sha(n.elf),"roots":{hex(a):v[0] for a,v in roots.items()},
        "direct_callers":calls,"regions":regions,"truncated":bool(pending),
        "native_order_verified":False,"delta_consumer_verified":False,
        "static_contract":static_contract,
        "node_constructor_callers":list(order_callers.values()),
        "composition_callers":list(composition_regions.values()),
        "composition_edges":composition_edges,"post_load_passes":post_load,
        "model_list_fields":model_list_fields,
        "composition_trace_truncated":composition_truncated,
        "finalizer_regions":list(finalizer_regions.values()),
        "limitations":["Finalizer and suffix-pair helper verified statically; composed model node permutation and runtime frame mapping still unverified."]}
    dest=out/"original_wind_controller_order.json"
    dest.write_text(json.dumps(report,ensure_ascii=True,indent=2),encoding="utf-8")
    print("RF_WIND_CONTROLLER_AUDIT",json.dumps({"report":dest.name,"sha256":sha(dest.read_bytes()),
        "roots":report["roots"],"regions":len(regions),"callers":len(calls),
        "native_order_verified":False,"delta_consumer_static_verified":True,"truncated":report["truncated"]}),flush=True)

if __name__=="__main__":
    main()
