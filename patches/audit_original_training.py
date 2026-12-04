#!/usr/bin/env python3
"""Read-only DojoScene audit: verify original model bytes and native method candidates."""
import argparse, bisect, collections, hashlib, json, re, struct, sys, zipfile
import xml.etree.ElementTree as ET
from pathlib import Path
import UnityPy
from audit_original_rendering import Native, sha
from dojo_model_decode import parameters, decode

MODELS = {
    "mdl_skeleton_punching_bag": ("1cd6877acdddd2547848afbecbe68350","20ba7c20a952212c82b1b48b8fd06b5fcc3fe3bc2d6b6b2416cc2f7e6542667d"),
    "mdl_punch_bag_anniversity_skelet": ("4a3865d000f34ec4e854908fbf134f77","868348311223e46aad1b696652492f87543d6985dee1cc058a8ec4adf8cfcb32"),
    "mdl_punching_bag": ("c0bd058065b659b4f930c0a1f4f06a96","75e3ff726145b9b7ef7a10e1488e3fe49a8cb537271b63076ee0845c6d4a1049"),
    "mdl_punch_bag_anniversity": ("e64443703b9428842b79b0a32d21e992","068837dc72918c68c1b9a31c78eb72412c98c06eada19328273264c73e10889e"),
}
INTEREST = re.compile(r"dojo|punch.?bag|punching.?bag|training|practice|sparring|immortal|invincib|btn_enemy|btn_fighter", re.I)
def text_asset(raw):
    n, = struct.unpack_from("<I",raw)
    if not 0<n<10000: raise ValueError("invalid TextAsset name")
    p=(4+n+3)&~3
    l,=struct.unpack_from("<I",raw,p)
    if p+4+l>len(raw): raise ValueError("truncated TextAsset")
    return raw[4:4+n].decode(),raw[p+4:p+4+l]

def models(z, metadata, out):
    result=[]
    for name,(entry,digest) in MODELS.items():
        path="assets/bin/Data/"+entry
        raw=z.read(path)
        matches=[o for o in UnityPy.load(raw).objects if o.type.name=="TextAsset" and o.path_id==1]
        if len(matches)!=1: raise ValueError("Unexpected TextAsset identity: "+path)
        actual,payload=text_asset(matches[0].get_raw_data())
        if actual!=name: raise ValueError("Unexpected model name: "+actual)
        xml=decode(payload,parameters(metadata))
        if sha(xml)!=digest: raise ValueError("Model hash changed: "+name)
        (out/(name+".xml")).write_bytes(xml)
        root=ET.fromstring(xml)
        sections={el.tag:collections.Counter(child.get("Type",child.tag) for child in el) for el in root}
        fixed=[{"name":n.tag,"attributes":dict(n.attrib)} for n in root.findall("./Nodes/*") if n.get("Fixed")=="1"]
        result.append({"name":name,"entry":path,"path_id":1,"asset_sha256":sha(raw),"encoded_sha256":sha(payload),"xml_sha256":sha(xml),"sections":sections,"fixed_nodes":fixed})
    return result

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
        level=z.read("assets/bin/Data/level3")
        scene=[]
        for o in UnityPy.load(level).objects:
            if o.type.name in {"GameObject","RectTransform","MonoBehaviour","Canvas"}:
                scene.append({"path_id":o.path_id,"type":o.type.name,"sha256":sha(o.get_raw_data()),"raw_hex":o.get_raw_data().hex()})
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
