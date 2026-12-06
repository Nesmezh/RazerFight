#!/usr/bin/env python3
"""Read-only native clock audit. No automatic timing changes from candidates."""
import bisect, collections, hashlib, json, os, re, struct, subprocess, sys
from pathlib import Path

ANCHORS = {
    "IODKDCCAOLG": "reference pose-index inverse",
    "AAMBDNLPFFF": "reference interval-end",
    "HJICJHBJLHO": "reference pivot order",
    "OOHOKIEBOBL": "reference shift sample",
}
REF = {
    "IODKDCCAOLG": (0x33f19a4, 0x5c, "324ddeb2fd8fdd22f2ce213b9ca6f6d808f2d7cb991891be3dcfaaa41b17d50e"),
    "AAMBDNLPFFF": (0x33ee428, 0x5c, "999ff0985fc38086012bc47861c7ca5c08dec54d3044ab4536df51717bcce77e"),
}
def parse_methods(src):
    methods=collections.defaultdict(list)
    owner=""
    pending=None
    for line in src.splitlines():
        c=re.search(r"\b(?:class|struct|interface)\s+([\w.$<>]+)", line)
        if c and not line.lstrip().startswith("//"):
            owner=c.group(1)
        m=re.search(r"//\s*RVA:\s*(0x[0-9a-fA-F]+|-1)\s+Offset:\s*\S+\s+VA:\s*(0x[0-9a-fA-F]+|-1)",line)
        if m:
            pending=int(m.group(2),16) if m.group(2)!="-1" else None
            continue
        if pending is None or not line.strip() or line.lstrip().startswith("//"):
            continue
        sig=line.strip()
        n=re.search(r"([.\w]+)(?:<[^()]*>)?\s*\(",sig)
        if n and pending>0:
            methods[pending].append({"class":owner,"name":n.group(1),"signature":sig})
        pending=None
    return dict(methods)

def executable_segments(data):
    if data[:6]!=b"\x7fELF\x02\x01" or struct.unpack_from("<H",data,18)[0]!=183:
        raise ValueError("Expected little-endian AArch64 ELF64")
    off=struct.unpack_from("<Q",data,32)[0]
    entsize,num=struct.unpack_from("<HH",data,54)
    for i in range(num):
        kind,flags,fo,va,_,fs,_,_=struct.unpack_from("<IIQQQQQQ",data,off+i*entsize)
        if kind==1 and flags&1:
            if fo+fs>len(data) or va%4 or fo%4: raise ValueError("Invalid executable segment")
            yield fo,va,fs

def direct_target(word, pc):
    # A64 BL immediate only; tail calls and virtual/indirect calls are not proven by this scan.
    if word>>26 != 0b100101: return None
    imm=word&0x03ffffff
    if imm&0x02000000: imm-=0x04000000
    return pc+imm*4

def scan_calls(data, segments, targets):
    result=collections.defaultdict(list)
    for off,va,size in segments:
        view=memoryview(data)[off:off+size-size%4]
        for i,(word,) in enumerate(struct.iter_unpack("<I",view)):
            pc=va+i*4
            target=direct_target(word,pc)
            if target in targets: result[target].append(pc)
    return dict(result)

def self_test():
    assert direct_target(0x94000002,0x1000)==0x1008
    assert direct_target(0x97ffffff,0x1000)==0xffc
    assert direct_target(0x14000002,0x1000) is None
    fixture="// Namespace: X\npublic class Clock {\n// RVA: 0x100 Offset: 0x100 VA: 0x200\npublic int IODKDCCAOLG(int a) { }\n// RVA: -1 Offset: -1 VA: -1\npublic void Missing() { }\n}"
    assert parse_methods(fixture)=={0x200:[{"class":"Clock","name":"IODKDCCAOLG","signature":"public int IODKDCCAOLG(int a) { }"}]}
    assert scan_calls(struct.pack("<III",0x94000002,0xd503201f,0x97fffffe),[(0,0x1000,12)],{0x1008,0x1000})=={0x1008:[0x1000],0x1000:[0x1008]}
    print("Native audit parser and branch decoding self-tests passed")

def main():
    native,dump,out=map(Path,sys.argv[1:4])
    objdump=sys.argv[4]
    out.mkdir(parents=True,exist_ok=True)
    data=native.read_bytes()
    segments=list(executable_segments(data))
    methods=parse_methods(dump.read_text(encoding="utf-8-sig"))
    methods={a:v for a,v in methods.items() if any(va<=a<va+sz for _,va,sz in segments)}
    starts=sorted(methods)
    if not starts: raise ValueError("No executable metadata method addresses")
    def owner_at(pc):
        i=bisect.bisect_right(starts,pc)-1
        if i<0:return None
        a=starts[i]
        # Nearest metadata method start is a candidate, not a proven function boundary.
        return a if pc-a<0x10000 and any(va<=a<=pc<va+sz for _,va,sz in segments) else None
    def region(addr,size):
        for off,va,sz in segments:
            if va<=addr and addr+size<=va+sz:
                return data[off+addr-va:off+addr-va+size]
        return b""
    anchors={k:[a for a,items in methods.items() if any(x["name"]==k for x in items)] for k in ANCHORS}
    reference={}
    for name,(old,size,digest) in REF.items():
        candidates=[{"va":hex(a),"sha256":hashlib.sha256(region(a,size)).hexdigest(),"exact_bytes":hashlib.sha256(region(a,size)).hexdigest()==digest} for a in anchors[name]]
        reference[name]={"old_va":hex(old),"reference_sha256":digest,"candidates":candidates}
    seed=set(a for aa in anchors.values() for a in aa)
    # Also retain same-class update/advance candidates, but do not label them recovered.
    classes={m["class"] for a in seed for m in methods[a]}
    related=[a for a,items in methods.items() if any(m["class"] in classes and re.search(r"update|advance|tick|frame|play|step",m["name"],re.I) for m in items)]
    calls=scan_calls(data,segments,seed) if seed else {}
    first={a for pcs in calls.values() for pc in pcs if (a:=owner_at(pc)) is not None}
    # Scan up to a second caller level, with explicit limit on disassembly selection.
    second_calls=scan_calls(data,segments,first) if first else {}
    second={a for pcs in second_calls.values() for pc in pcs if (a:=owner_at(pc)) is not None}
    def edges(table):
        return [{"target":hex(target),"callsite":hex(pc),"caller_candidate":hex(a) if (a:=owner_at(pc)) is not None else None,"caller_methods":methods.get(a,[])} for target,pcs in sorted(table.items()) for pc in pcs]
    chosen=list(dict.fromkeys(sorted(seed)+sorted(first)+sorted(related)+sorted(second)))[:120]
    with (out/"disassembly.txt").open("w") as f:
        for a in chosen:
            i=bisect.bisect_right(starts,a)
            seg_end=next(va+sz for _,va,sz in segments if va<=a<va+sz)
            end=min(starts[i] if i<len(starts) else seg_end,seg_end,a+0x3000)
            f.write("\n=== "+hex(a)+" "+json.dumps(methods[a],ensure_ascii=False)+" ===\n")
            proc=subprocess.run([objdump,"-d","--start-address="+hex(a),"--stop-address="+hex(end),str(native)],capture_output=True,text=True,check=True)
            f.write(proc.stdout)
    # Full clock evidence: exact source, verified machine-code regions, and
    # candidate multiplier producers. No automatic gameplay changes.
    from xml.etree import ElementTree as ET
    import zipfile
    expected="989303f321fc6abfc8dc4e7a15fb348b5038adc2a042b93aa7f7d36de98ed4d9"
    assert hashlib.sha256(data).hexdigest()==expected, "Wrong original APK native revision"
    clock_regions=[
        (0x347cf30,0x210,"94c402af71ea2649098d80c304cd4fa134ae7695010ffaac38c188c34c8495a8"),
        (0x2fd6428,0x30,"cc58e3f065857aa9bc2ae315ee5bc083c92c41ec3920629515f330e162564fad"),
        (0x2fd63bc,0x6c,"766f943fe6e351921cdf27dbcc94d6d88ccebadc082ab0d20f843df62a16e729"),
        (0x2fd6198,0x224,"3bb3925ca2f8e785a70648c4fb855ad98a9313773aa663ce10c21f854942323e"),
        (0x348199c,0x244,"cd2b108831605419cec27596c155e27a58fb352258437282eb285f2a4a9b635d"),
        (0x33a1e38,0x2c0,"1111c20a51719d1e5b18c8df3b01e3239a847649c4e1c201d250ad1f1ad04f1e"),
        (0x3260c6c,0x60,"509ba4110d588efe7a6fae74977bf2eb29cbdfe46159821803f50bc866035a51"),
        (0x33edb38,0x78,"d3c738de8536d07f54b215c5fa685e0cbb8ebedc625ce9ee1a6ffec488908f68"),
    ]
    verified=[]
    for a,n,h in clock_regions:
        raw=region(a,n)
        assert len(raw)==n and hashlib.sha256(raw).hexdigest()==h,hex(a)
        outgoing=[]
        for i,(word,) in enumerate(struct.iter_unpack("<I",raw)):
            pc=a+i*4
            if word>>26 not in (0b100101,0b000101):continue
            imm=word&0x03ffffff
            if imm&0x02000000:imm-=0x04000000
            target=pc+imm*4
            outgoing.append({"pc":hex(pc),"target":hex(target),"op":"BL" if word>>26==0b100101 else "B","metadata":methods.get(target,[])})
        verified.append({"address":hex(a),"length":n,"sha256":h,"methods":methods.get(a,[]),"branches":outgoing})
    clock_seeds={a for a,_,_ in clock_regions}|{0x33a1c38,0x325e1a8}
    incoming=scan_calls(data,segments,clock_seeds)
    direct_callees={int(e["target"],16) for item in verified for e in item["branches"] if e["op"]=="BL" and e["metadata"]}
    caller_candidates={a for pcs in incoming.values() for pc in pcs if (a:=owner_at(pc)) is not None}
    xml_path="assets/sfml_data/mod/gamedata/animations/moves.xml"
    with zipfile.ZipFile(native.parent/"SF2_mod.apk") as z:
        xml=z.read(xml_path)
        settings=z.read("assets/sfml_data/mod/gamedata/internalSettings.xml")
    root=ET.fromstring(xml)
    rows=[dict(e.attrib) for e in root.iter() if "MidFrames" in e.attrib]
    assert rows,"No MidFrames in original source XML"
    mid_counts=collections.Counter(row["MidFrames"] for row in rows)
    selectors=[]
    for e in root.iter():
        for k,v in e.attrib.items():
            if re.search(r"FromRules|FromPerk",k+" "+v,re.I):
                selectors.append({"tag":e.tag,"attribute":k,"value":v,"xml":ET.tostring(e,encoding="unicode")})
    dump_text=dump.read_text(encoding="utf-8-sig")
    selector_fields=[line.strip() for line in dump_text.splitlines() if re.search(r"FromRules|FromPerk|MidFrames|TimeScale|AnimationSpeed|FrameMultiplier",line,re.I)][:500]
    selected=list(dict.fromkeys(sorted(clock_seeds)+sorted(caller_candidates)+sorted(direct_callees)))[:100]
    with (out/"full_clock_disassembly.txt").open("w") as f:
        for a in selected:
            seg_end=next((va+sz for _,va,sz in segments if va<=a<va+sz),None)
            if seg_end is None:continue
            i=bisect.bisect_right(starts,a)
            end=min(starts[i] if i<len(starts) else seg_end,seg_end,a+0x2000)
            f.write("\n=== "+hex(a)+" "+json.dumps(methods.get(a,[]))+" ===\n")
            f.write(subprocess.run([objdump,"-d","--start-address="+hex(a),"--stop-address="+hex(end),str(native)],capture_output=True,text=True,check=True).stdout)
    full={"native_sha256":expected,"xml_sha256":hashlib.sha256(xml).hexdigest(),"settings_sha256":hashlib.sha256(settings).hexdigest(),"verified_regions":verified,"direct_incoming":edges(incoming),"midframes_records":rows,"midframes_values":dict(mid_counts),"selector_xml":selectors,"metadata_field_candidates":selector_fields,"disassembly_candidates":[hex(a) for a in selected],"limits":["Direct branches and metadata candidates do not prove multiplier selection semantics.","No gameplay clock or speed changed."]}
    (out/"full_clock_evidence.json").write_text(json.dumps(full,indent=2,ensure_ascii=False))
    print("FULL CLOCK EVIDENCE:",json.dumps({"verified_regions":len(verified),"midframes_records":len(rows),"midframes_values":dict(mid_counts),"selector_count":len(selectors),"selector_values":dict(collections.Counter(x["attribute"]+"="+x["value"] for x in selectors)),"caller_candidates":len(caller_candidates),"direct_callees":len(direct_callees),"metadata_fields":selector_fields[:30]},ensure_ascii=False))

    # Direction is an actor/movement event, not merely the mirrored pose.
    # Record exact declarations and inherited template/event producers.
    turn_rows=[]
    for parent in root.iter():
        for element in parent:
            name=element.get("Name",element.get("name",""))
            template=element.get("Template","").split("|")
            if (name in ("ChangeDirection","SetDirection","SetDirectionIdleStance","IdleStance") or
                name.startswith("SetDirection") or
                "ChangeDirection" in template or "SetDirectionIdleStance" in template or
                element.tag in ("ChangeDirection","SetDirection")):
                turn_rows.append({"parent":parent.tag,"name":name,"xml":ET.tostring(element,encoding="unicode")})
    turn_regions=[
        (0x34804d4,0x168,"44e52a2c1053eed2f347727387c67a50c8d6959b527fdf8abfccee654ec6b7e5"),
        (0x347eb98,0x2b8,"2ed5853e1b1141ce628dbe32fb62bdbe43a41dfb92ea15afc29a882e75778dec"),
        (0x347e334,0x5e8,"01315adb7901943f79075a82f92a936c02d936e330492f659541b5e26439cba4"),
    ]
    turn_regions.append(next(row for row in clock_regions if row[0]==0x348199c))
    for a,n,h in turn_regions:
        assert hashlib.sha256(region(a,n)).hexdigest()==h,hex(a)
    direction_methods=[a for a,items in methods.items() if any(
        re.search(r"ChangeDirection|SetDirection|Facing|DirectionChanged",m["name"],re.I) for m in items)]
    turn_targets={a for a,_,_ in turn_regions}
    incoming_turn=scan_calls(data,segments,turn_targets)
    turn_callers={a for pcs in incoming_turn.values() for pc in pcs if (a:=owner_at(pc)) is not None}
    turn_candidates=list(dict.fromkeys(sorted(turn_targets)+sorted(turn_callers)+sorted(direction_methods)))[:100]
    with (out/"native_turn_disassembly.txt").open("w") as f:
        for a in turn_candidates:
            seg_end=next(va+sz for _,va,sz in segments if va<=a<va+sz)
            i=bisect.bisect_right(starts,a)
            end=min(starts[i] if i<len(starts) else seg_end,seg_end,a+0x2000)
            f.write("\n=== "+hex(a)+" "+json.dumps(methods.get(a,[]))+" ===\n")
            f.write(subprocess.run([objdump,"-d","--start-address="+hex(a),"--stop-address="+hex(end),str(native)],capture_output=True,text=True,check=True).stdout)
    turn_report={"native_sha256":expected,"xml_sha256":hashlib.sha256(xml).hexdigest(),
                 "rows":turn_rows,"direct_incoming":edges(incoming_turn),
                 "named_direction_methods":[{"address":hex(a),"methods":methods[a]} for a in direction_methods],
                 "scope":"verified original entry and reflection functions; candidate callers do not prove actor turn-event ordering"}
    (out/"native_turn_dispatch.json").write_text(json.dumps(turn_report,indent=2,ensure_ascii=False))
    for row in turn_rows:
        if row["name"] in ("ChangeDirection","SetDirection","SetDirectionIdleStance","IdleStance") or row["name"].startswith("SetDirection"):
            print("RF_TURN_DISPATCH_XML",json.dumps(row,ensure_ascii=False))
    print("RF_TURN_DISPATCH_CALLERS",json.dumps(edges(incoming_turn),ensure_ascii=False))
    fields=[line.strip() for line in dump.read_text(encoding="utf-8-sig").splitlines() if re.search(r"MidFrames|FirstFrame|EndFrame",line,re.I)][:300]
    report={"native_sha256":hashlib.sha256(data).hexdigest(),"executable_methods":len(methods),
      "anchors":{k:[{"va":hex(a),"methods":methods[a]} for a in aa] for k,aa in anchors.items()},
      "reference_byte_comparisons":reference,"direct_call_edges":edges(calls),"second_level_edges":edges(second_calls),
      "named_field_evidence":fields,"disassembly_method_count":len(chosen),
      "limitations":["Metadata names and closest method starts are candidate identities, not semantic proof.",
        "BL scan excludes indirect calls and tail calls; functions may be shared or stripped.",
        "No tick cadence or MidFrames + 1 playback semantics established automatically.",
        "No Rust gameplay changes applied."]}
    (out/"native_animation_report.json").write_text(json.dumps(report,indent=2,ensure_ascii=False))
    summary={"native_sha256":report["native_sha256"],"executable_methods":len(methods),
             "anchors":{k:[hex(a) for a in aa] for k,aa in anchors.items()},
             "reference_byte_comparisons":reference,"direct_edges":sum(map(len,calls.values())),
             "second_level_edges":sum(map(len,second_calls.values())),"disassembly_methods":len(chosen)}
    print(json.dumps(summary,indent=2))
    if os.getenv("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"],"a") as f:
            f.write("## Actual native animation clock audit\n\n")
            for k,aa in anchors.items(): f.write("- "+k+": "+(", ".join(hex(a) for a in aa) or "not found")+"\n")
            f.write("\nPlayback semantics still require examination of the emitted disassembly.\n")
if __name__=="__main__":
    if sys.argv[1:]==["--self-test"]: self_test()
    else: main()
