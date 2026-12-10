#!/usr/bin/env python3
"""Read-only fight-entry evidence from the original APK, not timing guesses."""
import argparse, bisect, collections, hashlib, json, re, struct, zipfile
import xml.etree.ElementTree as ET
from pathlib import Path, PurePosixPath

ENTRY = re.compile(r"versus|vs.?screen|pre.?fight|fight.?start|start.?fight|battle.?start|start.?battle|round.?start|start.?round|round.?intro|fight.?intro|battle.?intro|peaceful.?start|fight.?begin|begin.?fight|round.?begin|begin.?round|intro|entrance|fight.?banner|round.?banner|viewerfight|gamecontroller|battlecontroller|fightcontroller|roundcontroller|round.?announce|fight.?announce|^vs$|^fight!?$|^round[ _]?[0-9]*$", re.I)
MODE = re.compile(r"fight|battle|tournament|challenge|survival|duel|boss|raid|story|quest|event|chapter|act|stage|warrior|opponent", re.I)
UI = re.compile(r"vs.?screen|versus|vs.?fon|^vs$|^stripe[._ ]|^round|^fight!?$|fightui|viewerfight|gamecontroller|battlecontroller|fightcontroller|roundcontroller|^fader|^fade.?screen|fight.?intro|battle.?intro|round.?intro", re.I)
def sha(raw): return hashlib.sha256(raw).hexdigest()
def save(out, name, obj):
    (out/name).write_text(json.dumps(obj, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
def emit(label, value):
    print("RF_ENTRY_"+label, json.dumps(value, ensure_ascii=True, separators=(",",":"), default=str), flush=True)
def tag(e): return e.tag.rsplit("}",1)[-1]
def attrs_text(e): return " ".join([tag(e), *e.attrib.keys(), *e.attrib.values()])
def parse_xml(raw):
    # The mod APK uses this malformed declaration in some XML files.
    # Normalize only the declaration in memory; retain the raw source hash
    # and explicitly record the decoding assumption. Never replace bytes
    # or silently ignore invalid characters.
    declaration=re.match(br"^(?:\xef\xbb\xbf)?\s*<\?xml\b[^?]*\?>",raw,re.I)
    if declaration:
        m=re.search(br"\bencoding\s*=\s*(['\"])(WiHM_1-ows-1251)\1",declaration.group(),re.I)
        if m:
            start=declaration.start()+m.start(2); end=declaration.start()+m.end(2)
            return ET.fromstring(raw[:start]+b"windows-1251"+raw[end:]), "WiHM_1-ows-1251 -> windows-1251 (in-memory declaration only)"
    return ET.fromstring(raw),None
def xml_evidence(z, out):
    catalog=[]; matches=[]; modes=[]; errors=[]; normalized=[]
    for path in z.namelist():
        if not path.startswith("assets/sfml_data/") or not path.lower().endswith(".xml"): continue
        raw=z.read(path)
        try: root,normalization=parse_xml(raw)
        except (ET.ParseError,LookupError,UnicodeError,ValueError) as exc:
            errors.append({"path":path,"sha256":sha(raw),"error":str(exc)}); continue
        if normalization: normalized.append({"path":path,"sha256":sha(raw),"normalization":normalization})
        parents={child:parent for parent in root.iter() for child in parent}
        def ancestry(e):
            chain=[]
            while e in parents:
                e=parents[e]; chain.append({"tag":tag(e),"attributes":e.attrib})
            return chain[::-1]
        entry_count=0; mode_count=0
        for e in root.iter():
            if ENTRY.search(attrs_text(e)):
                # Preserve the entire authored Move or matching entry subtree,
                # not just its name. Do not copy entire unrelated catalogs.
                node=e
                while node in parents and tag(node)!="Move" and tag(parents[node])!="Move":
                    if len(node)>0: break
                    node=parents[node]
                if node in parents and tag(parents[node])=="Move": node=parents[node]
                data=ET.tostring(node,encoding="unicode")
                if len(data)>60000:
                    node=e; data=ET.tostring(e,encoding="unicode")
                if len(data)>60000: data=None
                matches.append({"path":path,"sha256":sha(raw) if entry_count==0 else None,"ancestry":ancestry(node),"tag":tag(node),"attributes":node.attrib,"xml":data})
                entry_count+=1
            if MODE.fullmatch(tag(e)) or (MODE.search(PurePosixPath(path).stem) and tag(e).lower() in {"fight","battle","warrior","opponent","stage","mode","level","event","round"}):
                # Exact source attributes, with parent identifiers for mode/boss
                # mapping. No assumption that every entry uses one intro.
                if e.attrib:
                    modes.append({"path":path,"ancestry":ancestry(e),"tag":tag(e),"attributes":e.attrib})
                    mode_count+=1
        if entry_count or mode_count or MODE.search(PurePosixPath(path).stem):
            catalog.append({"path":path,"sha256":sha(raw),"root":tag(root),"entry_matches":entry_count,"mode_records":mode_count})
    unique={}
    for row in matches:
        key=json.dumps([row["path"],row["ancestry"],row["tag"],row["attributes"],row["xml"]],sort_keys=True)
        unique.setdefault(key,row)
    save(out,"xml_entry.json",list(unique.values()))
    save(out,"mode_catalog.json",modes)
    save(out,"xml_inventory.json",{"files":catalog,"errors":errors,"normalized_declarations":normalized})
    emit("XML",{"files":len(catalog),"entry_records":len(unique),"mode_records":len(modes),"parse_errors":len(errors),"normalized_declarations":len(normalized)})
    for row in errors[:20]: emit("XML_ERROR",row)
    for row in normalized[:20]: emit("XML_ENCODING",row)
    for row in catalog:
        if row["entry_matches"] or row["mode_records"]: emit("XML_FILE",row)
    # Keep a compact, readable index in the logs even when artifact
    # download is unavailable. The full XML remains in the JSON report.
    for row in unique.values():
        if PurePosixPath(row["path"]).name.lower() in {"moves.xml","templates.xml","internalsettings.xml"}:
            emit("ENTRY_RECORD",{"path":row["path"],"tag":row["tag"],"attributes":row["attributes"],"ancestry":row["ancestry"][-2:]})
def unity_evidence(z,out):
    import UnityPy
    rows=[]; errors=[]; scripts=set(); inventory=[]
    for path in z.namelist():
        if PurePosixPath(path).parent.as_posix()!="assets/bin/Data": continue
        name=PurePosixPath(path).name
        if not (re.fullmatch(r"level\d+",name) or name.endswith(".assets")): continue
        try: env=UnityPy.load(z.read(path))
        except Exception as exc:
            errors.append({"path":path,"error":str(exc)}); continue
        objects=list(env.objects); counts=collections.Counter(o.type.name for o in objects)
        inventory.append({"path":path,"counts":dict(counts)})
        def resolve(ptr):
            try: return ptr.read()
            except Exception: return None
        def add(o, name, kind, extra=None):
            row={"path":path,"cab":o.assets_file.name,"id":o.path_id,"type":kind,"name":name,"sha256":sha(o.get_raw_data())}
            if extra: row.update(extra)
            try: row["tree"]=o.read_typetree()
            except Exception as exc: row["tree_error"]=str(exc)
            rows.append(row)
        for o in objects:
            kind=o.type.name
            if kind not in {"GameObject","MonoBehaviour","AnimationClip","AnimatorController","MonoScript","Sprite","Texture2D","AudioClip"}: continue
            try:
                data=o.read()
                name=getattr(data,"m_Name","") or ""
                if kind=="MonoBehaviour":
                    go=resolve(getattr(data,"m_GameObject",None)); script=resolve(getattr(data,"m_Script",None))
                    go_name=getattr(go,"m_Name","") or ""
                    class_name=getattr(script,"m_ClassName","") or ""
                    if not (UI.search(go_name) or ENTRY.search(class_name) or UI.search(name)): continue
                    if class_name: scripts.add(class_name)
                    add(o,go_name or name,kind,{"script":class_name,"namespace":getattr(script,"m_Namespace","")})
                elif kind=="MonoScript":
                    class_name=getattr(data,"m_ClassName","") or ""
                    if ENTRY.search(class_name):
                        scripts.add(class_name); add(o,class_name,kind,{"namespace":getattr(data,"m_Namespace","")})
                elif (ENTRY if kind in {"AnimationClip","AnimatorController","AudioClip"} else UI).search(name):
                    # Texture and sprite trees can contain huge pixel buffers.
                    if kind in {"Texture2D","Sprite","AudioClip"}:
                        rows.append({"path":path,"cab":o.assets_file.name,"id":o.path_id,"type":kind,"name":name,"sha256":sha(o.get_raw_data())})
                    else: add(o,name,kind)
            except Exception as exc:
                if len(errors)<500: errors.append({"path":path,"id":o.path_id,"type":kind,"error":str(exc)})
    save(out,"unity_entry.json",rows)
    save(out,"unity_inventory.json",{"files":inventory,"errors":errors})
    emit("UNITY",{"containers":len(inventory),"objects":len(rows),"scripts":sorted(scripts),"errors":len(errors)})
    for row in rows:
        if row["type"] in {"AnimationClip","AnimatorController","MonoBehaviour"}:
            emit("UNITY_OBJECT",{k:v for k,v in row.items() if k not in {"tree","tree_error"}})
            if row["type"]=="MonoBehaviour":
                tree=row.get("tree",{})
                if isinstance(tree,dict):
                    scalar={k:v for k,v in tree.items() if isinstance(v,(str,int,float,bool)) and re.search(r"time|delay|duration|speed|fade|round|intro|start|end|fight|versus",k,re.I)}
                    if scalar:emit("UNITY_TIMING",{"name":row["name"],"script":row.get("script"),"id":row["id"],"fields":scalar})
            elif row["type"]=="AnimationClip":
                tree=row.get("tree",{})
                if isinstance(tree,dict):
                    emit("CLIP_TIMING",{"name":row["name"],"id":row["id"],"sample_rate":tree.get("m_SampleRate"),"settings":tree.get("m_AnimationClipSettings")})
    return scripts
def native_evidence(elf_path,dump_path,scripts,out):
    from capstone import Cs,CS_ARCH_ARM64,CS_MODE_LITTLE_ENDIAN
    elf=elf_path.read_bytes()
    assert elf[:6]==b"\x7fELF\x02\x01" and struct.unpack_from("<H",elf,18)[0]==183
    ph=struct.unpack_from("<Q",elf,32)[0]; es,ct=struct.unpack_from("<HH",elf,54)
    seg=[]
    for i in range(ct):
        kind,flags,off,va,_,size,_,_=struct.unpack_from("<IIQQQQQQ",elf,ph+i*es)
        if kind==1 and flags&1: seg.append((off,va,size))
    def region(addr,size):
        for off,va,fs in seg:
            if va<=addr and addr+size<=va+fs:return elf[off+addr-va:off+addr-va+size]
        return None
    methods=collections.defaultdict(list); owner=""; pending=None
    for line in dump_path.read_text(encoding="utf-8").splitlines():
        c=re.search(r"\b(?:class|struct|interface|enum)\s+([\w.$<>]+)",line)
        if c and not line.lstrip().startswith("//") and not line.rstrip().endswith(";"): owner=c.group(1)
        m=re.search(r"//\s*RVA:\s*(0x[0-9a-fA-F]+|-1)\s+Offset:\s*\S+\s+VA:\s*(0x[0-9a-fA-F]+|-1)",line)
        if m:
            pending=int(m.group(2),16) if m.group(2)!="-1" else None; continue
        if pending is None or not line.strip() or line.lstrip().startswith(("//","[")):continue
        if "(" in line and pending>0 and region(pending,4):methods[pending].append((owner,line.strip()))
        pending=None
    starts=sorted(methods)
    # Select named original scene script classes and exact entry-related
    # method signatures; retain obfuscated one-hop callees as candidates.
    seeds=[a for a in starts if any(c in scripts or ENTRY.search(c) or ENTRY.search(sig.split("(",1)[0]) for c,sig in methods[a])]
    cs=Cs(CS_ARCH_ARM64,CS_MODE_LITTLE_ENDIAN)
    def decode(a):
        i=bisect.bisect_right(starts,a)
        if i>=len(starts):return None
        bound=starts[i]-a; size=min(bound,8192); size-=size%4
        if size<=0:return None
        raw=region(a,size)
        if raw is None:return None
        ins=list(cs.disasm(raw,a)); calls=[]
        for op in ins:
            if op.mnemonic in ("b","bl") and op.op_str.startswith("#0x"):
                target=int(op.op_str[1:],16)
                calls.append({"pc":hex(op.address),"target":hex(target),"metadata":methods.get(target,[])})
        return {"address":hex(a),"metadata":methods[a],"size":size,"next_method_distance":bound,"truncated":size<bound,"sha256":sha(raw),"calls":calls,"instructions":[f"{x.address:#x} {x.mnemonic} {x.op_str}" for x in ins]}
    primary=[r for a in seeds if (r:=decode(a))]
    seedset=set(seeds)
    targets=collections.Counter(int(c["target"],16) for row in primary for c in row["calls"] if c["metadata"] and int(c["target"],16) not in seedset)
    # Bound the first pass; remaining addresses stay in the exact call graph.
    selected=[a for a,_ in targets.most_common(160)]
    secondary=[r for a in selected if (r:=decode(a))]
    save(out,"native_entry.json",{"elf_sha256":sha(elf),"dump_sha256":sha(dump_path.read_bytes()),"primary":primary,"one_hop":secondary,"unexpanded_targets":len(targets)-len(selected)})
    emit("NATIVE",{"primary":len(primary),"one_hop":len(secondary),"unexpanded_targets":len(targets)-len(selected),"elf_sha256":sha(elf)})
    for row in primary:
        emit("METHOD",{"address":row["address"],"metadata":row["metadata"],"size":row["size"],"calls":len(row["calls"])})
def main():
    p=argparse.ArgumentParser()
    p.add_argument("--apk",type=Path,required=True);p.add_argument("--elf",type=Path,required=True)
    p.add_argument("--dump",type=Path,required=True);p.add_argument("--out",type=Path,required=True)
    a=p.parse_args();a.out.mkdir(parents=True,exist_ok=True)
    sample='<?xml version="1.0" encoding="WiHM_1-ows-1251"?><Root Name="Тень"/>'.encode("cp1251")
    root,normalized=parse_xml(sample)
    assert root.get("Name")=="Тень" and normalized
    assert parse_xml(b"<Root/>")[1] is None
    with zipfile.ZipFile(a.apk) as z:
        xml_evidence(z,a.out)
        scripts=unity_evidence(z,a.out)
    native_evidence(a.elf,a.dump,scripts,a.out)
    emit("COMPLETE",{"reports":sorted(p.name for p in a.out.glob("*.json")),"runtime_verified":False})
if __name__=="__main__":main()
