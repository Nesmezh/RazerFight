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
