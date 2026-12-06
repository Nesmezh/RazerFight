#!/usr/bin/env python3
"""Read only the original wall move XML and bounded native selection call edges.

No game build or reconstructed tie-break is produced. Previous controller
audit pinned the actual player dispatch and snapshot-consumption functions.
"""
import bisect
import hashlib
import json
import re
import struct
import sys
import zipfile
import xml.etree.ElementTree as ET
from collections import defaultdict
from pathlib import Path
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_LITTLE_ENDIAN

p = Path(sys.argv[1])

def sha(data):
    return hashlib.sha256(data).hexdigest()

def emit(tag, data):
    print("RF_WALL_SELECTOR_" + tag, json.dumps(data, ensure_ascii=True, separators=(",", ":")), flush=True)

with zipfile.ZipFile(p / "SF2_mod.apk") as z:
    raw = z.read("assets/sfml_data/mod/gamedata/animations/moves.xml")
assert sha(raw) == "9fdcce0387db79376ca8506663f1f6de76cd07568e142ff3a9c2596b8c645d14"
root = ET.fromstring(raw)
# Enumerate the actual release-triggered XML rows and the declarations
# they inherit. A KeyReleased event is not itself a Keys predicate and
# a released key in Conditions does not prove a KeyReleased trigger.
# Preserve source order, duplicate declarations and complete conditions.
release_moves=list(root.findall("./Moves/Move"))
release_templates=list(root.iter("Template"))
release_template_index=defaultdict(list)
for index,node in enumerate(release_templates):
    release_template_index[node.get("Name","")].append((index,node))
def release_template_closure(node):
    pending=[t for t in node.get("Template","").split("|") if t]
    seen=set()
    while pending:
        name=pending.pop(0)
        if name in seen:continue
        seen.add(name)
        for _,decl in release_template_index.get(name,[]):
            pending.extend(t for t in decl.get("Template","").split("|") if t)
    return seen
def release_events(node):
    events=node.find("Events")
    return [] if events is None else list(events.findall("KeyReleased"))
release_direct=0
release_inherited=0
release_rows=0
release_reachable=set()
release_unresolved=set()
for order,move in enumerate(release_moves):
    direct=release_events(move)
    closure=release_template_closure(move)
    inherited=[(index,decl) for name in sorted(closure)
               for index,decl in release_template_index.get(name,[])
               if release_events(decl)]
    if not direct and not inherited:continue
    release_rows+=1
    release_direct+=bool(direct)
    release_inherited+=bool(inherited)
    release_reachable.update(closure)
    release_unresolved.update(name for name in closure if name not in release_template_index)
    emit("KEY_RELEASED_MOVE_XML",{"order":order,"name":move.get("Name"),
         "priority":move.get("Priority"),"template":move.get("Template"),
         "direct_events":[ET.tostring(event,encoding="unicode") for event in direct],
         "inherited_candidates":[{"index":index,"name":decl.get("Name")} for index,decl in inherited],
         "conditions":ET.tostring(move.find("Conditions"),encoding="unicode") if move.find("Conditions") is not None else None,
         "locks":ET.tostring(move.find("Locks"),encoding="unicode") if move.find("Locks") is not None else None,
         "events":ET.tostring(move.find("Events"),encoding="unicode") if move.find("Events") is not None else None})
# Include all release-declaring templates even if no move references them.
# Their XML event presence is not proof of effective inheritance semantics.
for index,decl in enumerate(release_templates):
    if decl.get("Name") in release_reachable or release_events(decl):
        emit("KEY_RELEASED_TEMPLATE_XML",{"index":index,"name":decl.get("Name"),
             "xml":ET.tostring(decl,encoding="unicode")})
emit("KEY_RELEASED_XML_SCOPE",{"source_sha256":sha(raw),"moves_examined":len(release_moves),
     "template_declarations_examined":len(release_templates),"candidate_rows":release_rows,
     "direct_rows":release_direct,"inherited_candidate_rows":release_inherited,
     "unresolved_template_names":sorted(release_unresolved),
     "inheritance_merge_verified":False,"runtime_selection_verified":False})
# Read only the original acquisition definitions for the five moves.
# A progression definition is not proof that the current player owns it.
with zipfile.ZipFile(p / "SF2_mod.apk") as z:
    progress_bytes=z.read("assets/sfml_data/mod/gamedata/CharacterProgress.xml")
    items_bytes=z.read("assets/sfml_data/mod/gamedata/list.xml")
assert sha(progress_bytes)=="224d92b8a8429ef611436e37047cca936915dc9522926cafba7e73f148925c9c"
assert sha(items_bytes)=="eb33d512189061b396068b286b33479b6dc1b30200cec235746cad31e92342b4"
progress=ET.fromstring(progress_bytes)
items=ET.fromstring(items_bytes)
wanted={"PERK_DOUBLE_SWEEP","PERK_DOUBLE_JUMP_KICK","PERK_TWO_FOOT_JUMP_KICK","PERK_ELBOW_STRIKE","PERK_BACK_FLIP_KICK"}
parents={child:parent for parent in progress.iter() for child in parent}
found=set()
for node in progress.iter():
    if node.get("Name") not in wanted:continue
    found.add(node.get("Name"))
    ancestry=[]; parent=parents.get(node)
    while parent is not None:
        ancestry.append({"tag":parent.tag,"attrs":dict(parent.attrib)})
        parent=parents.get(parent)
    emit("PLAYER_ADVANCED_PERK_SOURCE",{"node":ET.tostring(node,encoding="unicode"),
         "ancestors":list(reversed(ancestry))})
assert found==wanted,(found,wanted)
# Inspect the actual level-two choice group, not only the perk's name.
# The definition alone does not establish a grant or purchase event.
for level in progress.findall("./PerkTree/Level"):
    if any(n.get("Name") in wanted for n in level.iter("Perk")):
        emit("PLAYER_ADVANCED_PERK_LEVEL",{"attrs":dict(level.attrib),
            "xml":ET.tostring(level,encoding="unicode")})
skeleton_rows=[dict(n.attrib) for n in items.iter("Item") if n.get("Type")=="Skeleton"]
emit("PLAYER_SKELETON_SOURCE",{"count":len(skeleton_rows),"rows":skeleton_rows[:40]})
# Audit actual animation-template declarations in this source, preserving
# duplicate names and parent declarations instead of inferring inheritance.
template_names={"1key","2key","3key","Up","Down","DownBack","DownForward","UpBack","Physical","Arms","Unarmed","NoMove","NotTitan","Controlled","Kick","Punch","Jump"}
for node in root.iter("Template"):
    if node.get("Name") in template_names:
        emit("ADVANCED_TEMPLATE_SOURCE",{"attrs":dict(node.attrib),
          "conditions":ET.tostring(node.find("Conditions"),encoding="unicode") if node.find("Conditions") is not None else None,
          "locks":ET.tostring(node.find("Locks"),encoding="unicode") if node.find("Locks") is not None else None})
rows = [(i, m) for i, m in enumerate(root.findall("./Moves/Move"))
        if m.get("Name", "").startswith(("WallJump_", "WallDashForward_"))]
assert len(rows) == 10
for order, move in rows:
    assert move.get("Priority") == "50"
    events = move.find("Events")
    assert events is not None
    assert [x.tag for x in events] == ["KeyPressed", "IntervalEnd", "AnimationEnd"]
    assert events[1].get("Name") == "Uninterrupt"
    emit("XML", {"order": order, "name": move.get("Name"), "template": move.get("Template"),
         "conditions": ET.tostring(move.find("Conditions"), encoding="unicode"),
         "locks": ET.tostring(move.find("Locks"), encoding="unicode"),
         "events": ET.tostring(events, encoding="unicode")})
elf = (p / "libil2cpp.so").read_bytes()
assert sha(elf) == "989303f321fc6abfc8dc4e7a15fb348b5038adc2a042b93aa7f7d36de98ed4d9"
assert sha((p / "global-metadata.dat").read_bytes()) == "2bd627b8e4170f7a30ff596ca2fda7c75a4e1edb2a5d4774c1b105ccc0ffcad2"
assert elf[:6] == b"\x7fELF\x02\x01" and struct.unpack_from("<H", elf, 18)[0] == 183
ph = struct.unpack_from("<Q", elf, 32)[0]
es, ct = struct.unpack_from("<HH", elf, 54)
segments = []
for i in range(ct):
    kind, flags, off, va, _, size, _, _ = struct.unpack_from("<IIQQQQQQ", elf, ph+i*es)
    if kind == 1 and flags & 1:
        segments.append((off, va, size))

def region(addr, size):
    for off, va, length in segments:
        if va <= addr and addr + size <= va + length:
            return elf[off + addr - va:off + addr - va + size]
    return None

dump = (p / "dump/dump.cs").read_text(encoding="utf-8")
methods = defaultdict(list)
owner = ""
pending = None
for line in dump.splitlines():
    c = re.search(r"\b(?:class|struct|interface|enum)\s+([\w.$<>]+)", line)
    if c and not line.lstrip().startswith("//") and not line.rstrip().endswith(";"):
        owner = c.group(1)
    m = re.search(r"//\s*RVA:\s*(0x[0-9a-fA-F]+|-1)\s+Offset:\s*\S+\s+VA:\s*(0x[0-9a-fA-F]+|-1)", line)
    if m:
        pending = int(m.group(2),16) if m.group(2)!="-1" else None
        continue
    if pending is None or not line.strip() or line.lstrip().startswith(("//", "[")):
        continue
    if "(" in line and pending > 0 and region(pending,4):
        methods[pending].append((owner,line.strip()))
    pending = None
starts = sorted(methods)
cs = Cs(CS_ARCH_ARM64, CS_MODE_LITTLE_ENDIAN)

def body(addr):
    if addr not in methods:
        return None
    i = bisect.bisect_right(starts,addr)
    if i == len(starts):
        return None
    size = starts[i]-addr
    if not 0 < size <= 16384 or size%4:
        emit("BODY_LIMIT", {"address":hex(addr),"size":size,"metadata":methods[addr]})
        return None
    raw = region(addr,size)
    if raw is None:
        return None
    ops = list(cs.disasm(raw,addr))
    calls = []
    for op in ops:
        if op.mnemonic in ("b","bl") and op.op_str.startswith("#0x"):
            try:
                target=int(op.op_str[1:],16)
            except ValueError:
                continue
            if target in methods:
                calls.append({"pc":hex(op.address),"target":hex(target),"metadata":methods[target]})
    return {"address":hex(addr),"metadata":methods[addr],"size":size,"sha256":sha(raw),
            "calls":calls,"instructions":[f"{op.address:#x}: {op.mnemonic} {op.op_str}" for op in ops]}

# Reuse two byte-pinned dispatcher functions from run 47554251127.
pinned = {
    0x339da88:"3467f0ab11b23f5ee8e40c7f0caec9fb5404a0556fff004ebc98713da362f3f4",
    0x339dc40:"b8656a84ecfad457bb063542d2c5e256c99699611e40d256027f540652c279c8",
}
for addr, expected in pinned.items():
    record = body(addr)
    assert record and record["sha256"] == expected, hex(addr)
    emit("BODY",record)
assert any(int(c["target"],16)==0x302c034 for c in body(0x339da88)["calls"])
# Run 47557602349 exposed this exact selection tail:
# 0x302c6a8 DJGFEFCGJEM -> 0x302c6b0 GJCIBBCBAIM ->
# 0x302c6bc HEJPAKCNFIF -> get candidate by returned index.
# It is not yet established that the player input uses this same list.
selector=body(0x302c034)
assert selector and selector["sha256"]=="2f927185549a92f88e45bc15369c1486111bfd6fb3be1221dde74a2ecba5d8cf"
calls={int(c["target"],16) for c in selector["calls"]}
required=[0x302add0,0x302ec90,0x302b188,0x302d3a4,0x302e704,0x302e81c]
assert set(required)<=calls
seen=set(pinned)
for addr in required:
    record=body(addr)
    assert record, hex(addr)
    emit("SELECTION_BODY",record)
    seen.add(addr)

# The interval membership predicate 0x33ee914 is an interior address,
# not a metadata method start. Read the actual byte-pinned native regions
# already used by the event-dispatch overlay instead of looking it up
# through the method index and silently skipping it.
regions=[
    (0x3480b34,0x44,"a7532abe0179138c3b3db8e83b0de0451038926fa8d2eeb5b4ec9ad46b826e3e"),
    (0x34815e0,0x2c0,"2a063ef4752babb3a62e7d6f6ad2dab8853f9b0f873b506770cb7d291c142c74"),
    (0x33ee7c4,0x34c,"1566f2a7ecaf3b0087717b54a24fa23f6484ed974289a569ffa9e3dac2c7eeb9"),
    (0x348011c,0x2d8,"0836a724ee2dd764514f241ce9455892a801cbdca80f46c54f52ded4a5c192c1"),
    (0x30bb948,0x28,"4e036dfe30d8c109927ed5d201d194d232ae802ec7e0374df60d7f608527b5cc"),
]
event_targets=set()
for addr,size,expected in regions:
    raw=region(addr,size)
    assert raw and sha(raw)==expected,hex(addr)
    ops=list(cs.disasm(raw,addr))
    calls=[]
    for op in ops:
        if op.mnemonic in ("b","bl") and op.op_str.startswith("#0x"):
            target=int(op.op_str[1:],16)
            if target in methods:
                calls.append({"pc":hex(op.address),"target":hex(target),"metadata":methods[target]})
                event_targets.add(target)
    emit("EVENT_REGION",{"address":hex(addr),"sha256":expected,"size":size,
         "calls":calls,"instructions":[f"{op.address:#x}: {op.mnemonic} {op.op_str}" for op in ops]})
    seen.add(addr)
# Distinguish the automated selector from the actual event-driven move
# selection. Retain the direct caller sites of these exact functions.
targets={0x302b188,0x3480b34,0x34815e0,0x348011c,0x33ee7c4,0x30bb948}
inbound=defaultdict(list)
for off,va,fs in segments:
    for i,(word,) in enumerate(struct.iter_unpack("<I",memoryview(elf)[off:off+fs-fs%4])):
        if word&0x7c000000!=0x14000000:
            continue
        imm=word&0x03ffffff
        if imm&0x02000000:
            imm-=0x04000000
        pc=va+i*4
        target=pc+imm*4
        if target in targets:
            j=bisect.bisect_right(starts,pc)-1
            if j>=0:
                inbound[target].append({"pc":hex(pc),"owner":hex(starts[j]),"metadata":methods[starts[j]]})
for addr in sorted(targets):
    emit("INBOUND",{"target":hex(addr),"count":len(inbound[addr]),"sites":inbound[addr][:40]})
allowed={"NDABNAKKEFE","IADCIOMJMEI","HPDIKFPFIEI","FOEDLNHCMNF","LKGHJMAEKCL"}
# Exact direct callees of the candidate-selection and event functions,
# capped separately so a large selector cannot starve the event analysis.
selection_targets=set()
for addr in required:
    for c in body(addr)["calls"]:
        selection_targets.add(int(c["target"],16))
for tag,edges in [("SELECTION_CALLEE",selection_targets),("EVENT_CALLEE",event_targets)]:
    emitted=0
    for addr in sorted(edges):
        if addr in seen or emitted>=8:
            continue
        if not any(cls in allowed or cls.startswith(("NDABNAKKEFE.","IADCIOMJMEI.","FOEDLNHCMNF.")) for cls,_ in methods[addr]):
            continue
        record=body(addr)
        if record:
            emit(tag,record)
            seen.add(addr)
            emitted+=1

# Exact next layer discovered in run 47557866177. Do not equate the
# AI-scoring route with the player's event-driven candidate selection.
additional=[
    (0x302b188,"9e738d632ff5b00034f3815dda017c4ccf2e33acb2df242a08bdafdd5b1c3712"),
    (0x3579c2c,None),
    (0x346fab4,None),
    (0x30bb970,None),
    (0x33eebc8,None),
    (0x33a6224,"2a9dca7e996e010183763694b6d960e9fcf17201f6eb59457cadee96a9bbea7b"),
    (0x31d07c4,"bc8c7fcd12b6b1877aa8be40f17866b229d11fcd032bfcb58e6feca733d7d873"),
    (0x328e430,"2f91da796cf5e374ddc18851233efdfc58b2ddb957dc6f1d0eafd98d50170714"),
    (0x31d0e58,"c52341d7cc7f8ca5a7f8b0f36b32906e3312f087136ce228c35c3690ff486ede"),
    (0x328dc38,"088e40cda4037800dbbcb575c2a0b5fb2112d6e0b018d3cd6b2aee6d552e6b80"),
]
assert any(int(c["target"],16)==0x3579c2c for c in body(0x302b188)["calls"])
for addr,expected in additional:
    record=body(addr)
    assert record, hex(addr)
    if expected is not None:
        assert record["sha256"]==expected,hex(addr)
    emit("NEXT_LAYER",record)
    seen.add(addr)
# Direct calls from the actual scoring/condition methods, not an
# arbitrary recursive traversal. Preserve metadata for later comparison.
specific={0x3579c2c,0x346fab4,0x30bb970,0x33eebc8}
edge_targets={int(c["target"],16) for addr in specific for c in body(addr)["calls"]}
next_owners={"PFIODMAFNPM","GDLFKAADEPJ","EIGLKFAJGKC","IADCIOMJMEI","PHIBLBGGKJO","FOEDLNHCMNF","HPDIKFPFIEI"}
for addr in sorted(edge_targets):
    if addr in seen or len(seen)>=55:
        continue
    if not any(cls.split(".")[0] in next_owners for cls,_ in methods[addr]):
        continue
    record=body(addr)
    if record:
        emit("NEXT_EDGE",record)
        seen.add(addr)
# The generic list call identities in the release handler are not all
# represented as dump.cs RVA declarations. Retrieve only exact address
# matches from the dumper's script table to resolve +0x20 semantics.
generic_targets={0x2648e14,0x2649718,0x2649f98,0x2648ca8,0x2210fd4}
script=json.loads((p/"dump/script.json").read_text(encoding="utf-8"))
for category in ("ScriptMethod","ScriptMetadataMethod"):
    for row in script.get(category,[]):
        address=row.get("Address")
        if isinstance(address,str):
            try: address=int(address,0)
            except ValueError: continue
        if address in generic_targets:
            emit("GENERIC_CALL",{"category":category,"record":row})

# Find the real snapshot-consuming condition methods rather than guessing
# that the AI scorer is the player Keys matcher. Only explicit type
# references in method signatures and verified dispatch targets are used.
key_pins={
    0x31d0448:"3fdf193b7b2a9d3ac01f76bbd65e19934c2ec3d4d99b0f1e53810c2afe552367",
    0x31d0774:"82246f89b0b6986380b61290dc15756c15a95ea9c3e0110108e4ecea78a08e80",
    0x31d0498:"d846ef81f53b9338e13c62aab45ca7a44371494831bf35ec5faa9d168aa7407a",
    0x31d0cf8:"128d1831874c0ad4653f3c40cf1ce707b0bdf517ca0ef83a8e88ea333bdb2b31",
    0x328e354:"c311a119f3db365af74c5a5bb96a4df7777ec484e587daa98dd16ca45ecbbd8e",
}
for addr,expected in key_pins.items():
    record=body(addr)
    assert record and record["sha256"]==expected,hex(addr)
    emit("KEY_DISPATCH",record)
    seen.add(addr)
snapshot_consumers=[a for a in starts if any("CMOEHGCMIHD" in sig and cls not in ("CMOEHGCMIHD","GFPBHHBHBMA") for cls,sig in methods[a])]
emit("SNAPSHOT_CONSUMERS",[{"address":hex(a),"metadata":methods[a]} for a in snapshot_consumers[:80]])
# Include both condition dispatch variants and their explicitly identified
# condition class; only a bounded set of relevant bodies is emitted.
condition_seeds=list(dict.fromkeys([0x303c500,0x33ee010,0x3397434,0x33a6804]+snapshot_consumers))
for addr in condition_seeds[:24]:
    record=body(addr)
    if record:
        emit("KEY_CONDITION_BODY",record)
        seen.add(addr)
# Read the exact native direction replacement table of DCDACBJIFGB;
# it is independent from the earlier eight-entry conditional rotation.
addr=0xd0d76c
for i in range(ct):
    kind,flags,off,va,_,size,_,_=struct.unpack_from("<IIQQQQQQ",elf,ph+i*es)
    if kind==1 and va<=addr and addr+28<=va+size:
        table=elf[off+addr-va:off+addr-va+28]
        assert sha(table)=="ef81efe63901d49b9b880d467f6991e6d6fd3a845a035518102442b886317311"
        assert struct.unpack("<7i",table)==(8,7,6,8,4,3,2)
        emit("KEY_SNAPSHOT_DIRECTION_TABLE",{"address":hex(addr),"mask":0x77,"values":list(struct.unpack("<7i",table)),"sha256":sha(table)})
        break
else:
    raise AssertionError("snapshot direction table not found")
# Run 47559027704 identified LKGHJMAEKCL.HGMAFEPKKGB as a
# snapshot comparison condition. Recover its actual generic comparator
# and native callers; equality of Rust vectors is NOT assumed here.
match_pins={
    0x330c0f4:"e771c1afc93f43422c3b3d4c6ff7d83a7f820a30d5bb35641763aab7f83a27eb",
    0x328ec08:"f81de5ed14b4f6730693914d5b009f7da0c167acd4c46795dae9c9244f9dadb7",
    0x328ead0:"2bcb3538a4da2e7ea797f143a7374ffb0d1ec65f2bd9437c2e566bb4dbbf4fd0",
    0x328dca0:"d6f2e10292fdf8faed9a7f0688af87da33b0d744955a396aebb183ef4b03fffd",
    0x328e328:"4d76d43477cebe2e36ba5471908bb35f5617f2518ac2496d477e0cc31aa28b79",
}
for addr,expected in match_pins.items():
    record=body(addr)
    assert record and record["sha256"]==expected,hex(addr)
    emit("MATCH_BODY",record)
    seen.add(addr)
# Generic implementations appear in dump.cs comments, not in the
# ordinary declaration map. Resolve size from the complete ScriptMethod
# address table and verify an executable segment contains the bytes.
method_rows=[m for m in script.get("ScriptMethod",[]) if isinstance(m.get("Address"),int)]
script_starts=sorted({m["Address"] for m in method_rows if m["Address"]>0})
addr=0x1e2fa50
i=bisect.bisect_right(script_starts,addr)
assert i<len(script_starts)
size=script_starts[i]-addr
assert 0<size<=8192 and size%4==0,hex(size)
raw=region(addr,size)
assert raw is not None
assert sha(raw)=="ffe3d37e52a6e551c1aa5697b92bb12c42bc801d71e7047ebfb3af31ab2a5102"
emit("MATCH_GENERIC",{"address":hex(addr),"size":size,"sha256":sha(raw),
    "metadata":[m["Name"] for m in method_rows if m["Address"]==addr],
    "instructions":[f"{op.address:#x}: {op.mnemonic} {op.op_str}" for op in cs.disasm(raw,addr)]})
# Capture only the caller sites of these exact native methods.
targets={0x330c0f4,0x328e328,0x328dca0,0x328ec08,0x1e2fa50}
inbound=defaultdict(list)
for off,va,fs in segments:
    for i,(word,) in enumerate(struct.iter_unpack("<I",memoryview(elf)[off:off+fs-fs%4])):
        if word&0x7c000000!=0x14000000:
            continue
        imm=word&0x03ffffff
        if imm&0x02000000: imm-=0x04000000
        pc=va+i*4
        target=pc+imm*4
        if target in targets:
            j=bisect.bisect_right(starts,pc)-1
            if j>=0: inbound[target].append({"pc":hex(pc),"owner":hex(starts[j]),"metadata":methods[starts[j]]})
for addr in sorted(targets):
    emit("MATCH_INBOUND",{"target":hex(addr),"count":len(inbound[addr]),"sites":inbound[addr][:40]})
# Run 47559269526 identifies the exact XML constructor and second
# condition overload, plus a native candidate-filter caller. Inspect
# these instead of assigning Tap/Hold to the snapshot lists by guess.
xml_seeds=[0x330c138,0x330c7e8,0x346f4a0,0x333de9c,0x33385d4]
xml_edges=set()
for addr in xml_seeds:
    record=body(addr)
    assert record,hex(addr)
    pins={0x330c138:"c8f6248aba7f41677e644c73c6ffc9d7f6d9ba22eb02ca747bfe3305299439dd",
          0x330c7e8:"f8dc8ef7d6b813dd126f022270965c794d2052320b1e570e91fdae28e1030c6d"}
    if addr in pins: assert record["sha256"]==pins[addr],hex(addr)
    emit("KEY_XML_BODY",record)
    seen.add(addr)
    xml_edges.update(int(c["target"],16) for c in record["calls"])
owners={"LKGHJMAEKCL","CMOEHGCMIHD","PHIBLBGGKJO","HPDIKFPFIEI","GDLFKAADEPJ","ABANGAIPMIH","IADCIOMJMEI"}
for addr in sorted(xml_edges):
    if addr in seen or not any(cls.split(".")[0] in owners for cls,_ in methods[addr]):
        continue
    record=body(addr)
    if record:
        emit("KEY_XML_EDGE",record)
        seen.add(addr)
        if len(seen)>=85:
            break
# Resolve the literal metadata-usage slots read by the XML constructor.
# Do not infer PressType names from the branch ordering.
literal_slots={
    0x408da18:"key_type_attribute",
    0x408b3c0:"attribute_default",
    0x40d2990:"press_type_attribute",
    0x40d2978:"destination_held_0x18",
    0x40d2980:"destination_recent_0x10",
    0x40d2988:"destination_released_0x20",
}
# ADRP/LDR loads a GOT entry, not necessarily the metadata usage itself.
# Resolve one pointer level through file-backed PT_LOAD segments and RELA
# relative addends. Keep unresolved records explicit; never guess strings.
load_segments=[]
for i in range(ct):
    kind, flags, off, va, _, size, _, _ = struct.unpack_from("<IIQQQQQQ", elf, ph+i*es)
    if kind == 1:
        load_segments.append((off,va,size))

def file_region(addr,size):
    for off,va,length in load_segments:
        if va <= addr and addr+size <= va+length:
            return elf[off+addr-va:off+addr-va+size]
    return None

def read_qword(addr):
    data=file_region(addr,8)
    return struct.unpack("<Q",data)[0] if data is not None else None

# Only the selected GOT slots (including the converter's initialization
# routine) are relevant. Standard AArch64 R_AARCH64_RELATIVE is 1027.
relative_addends={}
shoff=struct.unpack_from("<Q",elf,40)[0]
shentsize,shnum=struct.unpack_from("<HH",elf,58)
for i in range(shnum):
    _,kind,_,_,off,size,_,_,_,entsize=struct.unpack_from("<IIQQQQIIQQ",elf,shoff+i*shentsize)
    if kind != 4 or entsize != 24:
        continue
    for target,info,addend in struct.iter_unpack("<QQq",elf[off:off+size]):
        if info & 0xffffffff == 1027 and addend >= 0:
            relative_addends[target]=addend

script_strings={}
for row in script.get("ScriptString",[]):
    addr=row.get("Address")
    if isinstance(addr,str):
        try: addr=int(addr,0)
        except ValueError: continue
    if isinstance(addr,int) and isinstance(row.get("Value"),str):
        script_strings[addr]=row["Value"]

metadata=(p/"global-metadata.dat").read_bytes()
magic,version,literal_off,literal_size,data_off,data_size=struct.unpack_from("<6I",metadata)
assert magic==0xfab11baf and version==31
assert literal_size%8==0 and literal_off+literal_size<=len(metadata)
assert data_off+data_size<=len(metadata)

def decode_literal_token(word):
    # IL2CPP metadata usage kind 5 = string literal. Modern encoded
    # indices are shifted left one bit and marked with low bit 1.
    if word is None or word>>32 or word>>29!=5 or not word&1:
        return None
    index=(word&0x1ffffffe)>>1
    if index>=literal_size//8:
        return None
    length,offset=struct.unpack_from("<II",metadata,literal_off+index*8)
    if offset+length>data_size or length>512:
        return None
    try:
        return metadata[data_off+offset:data_off+offset+length].decode("utf-8")
    except UnicodeDecodeError:
        return None

def resolve_literal(slot):
    raw=read_qword(slot)
    relocated=relative_addends.get(slot)
    candidates=[slot]+[v for v in (relocated,raw) if v is not None and v!=slot and file_region(v,8) is not None]
    matches=[]
    for addr in dict.fromkeys(candidates):
        if addr in script_strings:
            matches.append((addr,"Il2CppDumper",script_strings[addr]))
        value=decode_literal_token(read_qword(addr))
        if value is not None:
            matches.append((addr,"metadata-v31-token",value))
    values={m[2] for m in matches}
    return {"slot":hex(slot),"raw":hex(raw) if raw is not None else None,
            "rela":hex(relocated) if relocated is not None else None,
            "targets":[{"address":hex(a),"word":hex(read_qword(a)) if read_qword(a) is not None else None} for a in dict.fromkeys(candidates)],
            "matches":[{"address":hex(a),"source":s,"value":v} for a,s,v in matches],
            "value":next(iter(values)) if len(values)==1 else None}

literal_results={}
for slot,role in literal_slots.items():
    record=resolve_literal(slot)
    emit("KEY_XML_LITERAL",dict(record,role=role))
    if record["value"] is not None:
        literal_results[role]=record["value"]
emit("KEY_XML_LITERAL_SCOPE",{"resolved":literal_results,"missing":[v for v in literal_slots.values() if v not in literal_results]})

# Target the acquisition producer rather than the move's Perk lock.
# IL2CPP names can be obfuscated; the original progress XML literals and
# exact event-like names are a more useful first cross-reference than names
# of guessed classes. A literal reference is evidence of a candidate only.
def audit_player_perk_acquisition(transition=False):
    exact={"perktree","characterprogress","characterprogress.xml","perks",
           "perk_double_sweep","perk_double_jump_kick","perk_two_foot_jump_kick",
           "perk_elbow_strike","perk_back_flip_kick"}
    event_pattern=re.compile(r"(?i)(?:perk|talent).{0,24}(?:acquir|unlock|learn|select|grant|add|purchase|choose|obtain)|(?:acquir|unlock|learn|select|grant|add|purchase|choose|obtain).{0,24}(?:perk|talent)")
    if transition:
        exact={"frameshift","transitions","transition"}
    prefix="TRANSITION_FRAME" if transition else "PERK_ACQUISITION"
    def relevant(value):
        return value.lower() in exact or (not transition and bool(event_pattern.search(value)))
    usage={address:value for address,value in script_strings.items()
           if len(value)<=128 and relevant(value)}
    emit(prefix+"_LITERAL_TARGETS",{"count":len(usage),
         "rows":[{"address":hex(a),"value":v} for a,v in sorted(usage.items())][:100]})
    # Recover direct GOT indirections, both RELA and raw file-backed values.
    slots=defaultdict(set)
    for address,value in usage.items():
        slots[address].add(value)
    for slot,target in relative_addends.items():
        if target in usage:
            slots[slot].add(usage[target])
    for off,va,length in load_segments:
        if (off,va,length) in segments:continue
        for i,(word,) in enumerate(struct.iter_unpack("<Q",memoryview(elf)[off:off+length-length%8])):
            if word in usage:
                slots[va+8*i].add(usage[word])
    pages={address&~0xfff for address in slots}
    hits=defaultdict(list)
    counts=defaultdict(int)
    # A bounded ADRP + unsigned 64-bit LDR / ADD window. The subsequent
    # instruction body is required to establish actual register use;
    # candidate references are not treated as an acquisition event.
    for off,va,length in segments:
        data=memoryview(elf)[off:off+length-length%4]
        for i,(word,) in enumerate(struct.iter_unpack("<I",data)):
            if word&0x9f000000!=0x90000000:continue
            pc=va+i*4
            imm=((word>>5)&0x7ffff)<<2 | ((word>>29)&3)
            if imm&0x100000:imm-=0x200000
            page=(pc&~0xfff)+(imm<<12)
            if page not in pages:continue
            register=word&31
            for j in range(i+1,min(i+13,len(data)//4)):
                op=struct.unpack_from("<I",data,j*4)[0]
                if (op>>5)&31!=register:continue
                if op&0xffc00000==0xf9400000:
                    address=page+((op>>10)&0xfff)*8
                elif op&0xffc00000==0x91000000:
                    address=page+((op>>10)&0xfff)
                else:continue
                if address not in slots:continue
                site=va+j*4
                k=bisect.bisect_right(starts,site)-1
                if k<0:continue
                owner=starts[k]
                for value in sorted(slots[address]):
                    counts[value]+=1
                    if len(hits[value])<24:
                        hits[value].append({"pc":hex(site),"adrp":hex(pc),
                             "slot":hex(address),"owner":hex(owner),"metadata":methods[owner]})
    for value in sorted(set(usage.values())):
        emit(prefix+"_XREF",{"value":value,"count":counts[value],
             "sites":hits[value]})
    # Prefer the rare and specific progress/event literals, not generic
    # Perks references in the combat enchantment and lock interpreters.
    candidates=defaultdict(set)
    for value,sites in hits.items():
        if value.lower()==("transition" if transition else "perks"):continue
        for site in sites:
            candidates[int(site["owner"],16)].add(value)
    ranked=sorted(candidates,key=lambda a:(-len(candidates[a]),
                  min(counts[v] for v in candidates[a]),a))
    for address in ranked[:12]:
        record=body(address)
        if record:
            emit(prefix+"_CANDIDATE_BODY",dict(record,literals=sorted(candidates[address])))
    emit(prefix+"_SCOPE",{"candidate_methods":len(ranked),"body_limit":12,
         "producer_verified":False})

audit_player_perk_acquisition()

# Trace the native XML FrameShift parser and transition-list producers.
# The literal xrefs identify candidate methods, not the meaning of zero.
audit_player_perk_acquisition(transition=True)

# FrameShift parser provenance: the second attribute branch sets +0x18
# to true and stores ObscuredInt at +0x1c. Trace the actual record type
# and typed consumers, not the unrelated event-list generic metadata.
shift_parser=body(0x334b714)
assert shift_parser and shift_parser["sha256"]=="677e25cb066180d9b21728f6f7609506548b167ef0242cd0b1938960fe9ca564"
assert {"0x334ba58: strb w8, [x21, #0x18]",
        "0x334ba94: stur x0, [x21, #0x1c]",
        "0x334ba98: stur x1, [x21, #0x24]"}<=set(shift_parser["instructions"])
for slot in (0x40d4178,0x40d4298):
    emit("FRAME_SHIFT_ATTRIBUTE",resolve_literal(slot))
shift_owners={"NLMJICGKDMM","IADCIOMJMEI.AGKMAEOHMHG"}
for name in sorted(shift_owners):
    m=re.search(r"(?m)^[^\n;]*\b(?:class|struct)\s+"+re.escape(name)+r"(?=\s|:)[^\n]*\n\{",dump)
    if m:
        end=dump.find("\n}",m.end())
        if end>=0:emit("FRAME_SHIFT_TYPE",{"name":name,"declaration":dump[m.start():end+2][:10000]})
typed_shift_methods={addr for addr,entries in methods.items() if any(
    owner=="NLMJICGKDMM" or ("NLMJICGKDMM" in sig and owner!="EJHLFCLCMAI")
    for owner,sig in entries)}
emit("FRAME_SHIFT_TYPED_SCOPE",{"count":len(typed_shift_methods),"rows":[
    {"address":hex(addr),"metadata":methods[addr]} for addr in sorted(typed_shift_methods)[:48]]})
for addr in sorted(typed_shift_methods)[:24]:
    record=body(addr)
    if record:emit("FRAME_SHIFT_TYPED_BODY",record)
# Find actual call sites to the record's own methods, then bound output
# to owner names and directly relevant call edges. Metadata generic
# specializations may alias an address; retain all signatures.
shift_record_targets={addr for addr in typed_shift_methods if any(
    owner=="NLMJICGKDMM" for owner,_ in methods[addr])}
shift_inbound=defaultdict(list)
for off,va,length in segments:
    for i,(word,) in enumerate(struct.iter_unpack("<I",memoryview(elf)[off:off+length-length%4])):
        if word&0x7c000000!=0x14000000:continue
        imm=word&0x03ffffff
        if imm&0x02000000:imm-=0x04000000
        pc=va+i*4
        target=pc+imm*4
        if target not in shift_record_targets:continue
        k=bisect.bisect_right(starts,pc)-1
        if k>=0:shift_inbound[target].append((pc,starts[k]))
shift_callers=set()
for target,sites in sorted(shift_inbound.items()):
    emit("FRAME_SHIFT_RECORD_INBOUND",{"target":hex(target),"count":len(sites),
        "sites":[{"pc":hex(pc),"owner":hex(owner),"metadata":methods[owner]}
                 for pc,owner in sites[:24]]})
    shift_callers.update(owner for _,owner in sites if owner!=0x334b714)
for addr in sorted(shift_callers)[:16]:
    record=body(addr)
    if record:emit("FRAME_SHIFT_RECORD_CALLER",record)
# Run 47570081815 proved the first matching transition is passed to the
# animation entry method, preserving a separate shift flag and signed value.
shift_dispatch=body(0x34707f4)
assert shift_dispatch and shift_dispatch["sha256"]=="99563141659002d4f191be9b547786e3b77e4c6ec1cacf36b9bb9f722c4c8c10"
assert {"0x34708c0: bl #0x31c8b58","0x34708c4: tbz w0, #0, #0x347089c",
        "0x34708c8: ldrb w8, [x23, #0x18]","0x34708ec: mov w22, wzr",
        "0x34708f0: mov w23, #-1","0x3470910: mov w3, w22",
        "0x3470914: mov w4, w23","0x347091c: bl #0x33a2f08"}<=set(shift_dispatch["instructions"])
entry=body(0x33a2f08)
assert entry, "missing native transition entry body"
emit("FRAME_SHIFT_ENTRY_BODY",entry)
# Preserve the actual callees and bounded instructions around uses of
# the incoming w3/w4 arguments; do not identify a cursor by its offset alone.
entry_edges={int(c["target"],16) for c in entry["calls"]}
for addr in sorted(entry_edges):
    if any(owner in {"HPDIKFPFIEI","FOEDLNHCMNF","IADCIOMJMEI","NLMJICGKDMM"} for owner,_ in methods[addr]):
        record=body(addr)
        if record:emit("FRAME_SHIFT_ENTRY_CALLEE",record)
# Run 47570344231: entry 0x33a2f08 queues the request, rather than
# calculating the frame in that function. Follow only the declared owner
# of the +0x108 request, and the known nested request class.
assert entry["sha256"]=="04e1dc87fb22f9b5b8e2556970567d4bfd88c812b279a0f3361107fb7c08b9a2"
assert {"0x33a2f54: str x21, [x0, #0x10]!",
        "0x33a2f6c: str w19, [x8, #0x18]",
        "0x33a2f70: strb w9, [x8, #0x20]",
        "0x33a2f74: str w22, [x8, #0x24]"}<=set(entry["instructions"])
pending_name="HPDIKFPFIEI.FDEBDHGEOPM"
pending_decl=re.search(r"(?m)^[^\n;]*\b(?:class|struct)\s+"+re.escape(pending_name)+r"(?=\s|:)[^\n]*\n\{",dump)
if pending_decl:
    end=dump.find("\n}",pending_decl.end())
    if end>=0:emit("FRAME_SHIFT_PENDING_TYPE",{"declaration":dump[pending_decl.start():end+2][:12000]})
pending_candidates=[]
for addr in sorted(methods):
    if not any(owner in {"HPDIKFPFIEI",pending_name} for owner,_ in methods[addr]):continue
    index=bisect.bisect_right(starts,addr)
    if index==len(starts):continue
    size=starts[index]-addr
    if not 0<size<=65536 or size%4:continue
    raw_body=region(addr,size)
    if raw_body is None:continue
    # ARM64 LDR Xt,[Xn,#0x108]. Ignore Rt/Rn only; the fixed
    # immediate and opcode must match. Only disassemble relevant bodies.
    offset_hits=[i for i,(word,) in enumerate(struct.iter_unpack("<I",raw_body))
                 if word&0xfffffc00==0xf9408400]
    nested=any(owner==pending_name for owner,_ in methods[addr])
    if not offset_hits and not nested:continue
    ops=list(cs.disasm(raw_body,addr))
    excerpts=[]
    for i,op in enumerate(ops):
        if not (op.mnemonic=="ldr" and re.fullmatch(r"x\d+, \[x\d+, #0x108\]",op.op_str)):continue
        register=op.op_str.split(",")[0]
        window=ops[i+1:i+41]
        reads=[x for x in window if x.mnemonic in ("ldr","ldrb","ldur","ldurb","ldp") and
               re.search(r"\["+register+r", #0x(?:10|18|20|24)\]",x.op_str)]
        if reads:
            excerpts.append({"load":hex(op.address),"reads":[f"{x.address:#x}: {x.mnemonic} {x.op_str}" for x in reads],
                "instructions":[f"{x.address:#x}: {x.mnemonic} {x.op_str}" for x in ops[max(0,i-3):i+41]]})
    pending_candidates.append((addr,len(excerpts),nested))
    emit("FRAME_SHIFT_PENDING_ACCESS",{"address":hex(addr),"metadata":methods[addr],
        "size":size,"sha256":sha(raw_body),"offset_hits":len(offset_hits),"read_windows":excerpts[:8]})
    if nested or excerpts:
        record=body(addr)
        if record:emit("FRAME_SHIFT_PENDING_BODY",record)
# PGFEEDOCJNF reads the queued fields and invokes a virtual method.
# Resolve candidates from the exact four-argument signature and metadata slot,
# rather than treating a BLR as a resolved direct call.
consumer=body(0x339cbc8)
assert consumer and consumer["sha256"]=="4decd9ab35409f9a669f0f7cd51ab6246425f92f9bc43f88f138c6fa04b7654b"
assert {"0x339cc14: ldp x8, x5, [x9, #0x1c8]","0x339cc1c: blr x8"}<=set(consumer["instructions"])
signature=re.compile(r"\bbool\s+\w+\(IADCIOMJMEI\s+\w+(?:\s*=\s*[^,]+)?,\s*int\s+\w+(?:\s*=\s*[^,]+)?,\s*bool\s+\w+(?:\s*=\s*[^,]+)?,\s*int\s+\w+(?:\s*=\s*[^,)]+)?\)")
# Regression checks for dump.cs syntax and optional default arguments.
assert signature.search("public virtual bool Example(IADCIOMJMEI a, int b, bool c, int d) { }")
assert signature.search("public override bool Example(IADCIOMJMEI a, int b = 0, bool c = False, int d = -1) { }")
assert not signature.search("public void Example(IADCIOMJMEI a, int b, bool c, int d) { }")
assert isinstance(metadata,bytes), "original metadata bytes must remain intact"
candidate_rows=[]
current_owner=""
current_rva=None
current_slot=None
for line in dump.splitlines():
    declaration=re.search(r"\b(?:class|struct|interface|enum)\s+([\w.$<>]+)",line)
    if declaration and not line.lstrip().startswith("//") and not line.rstrip().endswith(";"):
        current_owner=declaration.group(1)
    rva_match=re.search(r"//\s*RVA:\s*(0x[0-9a-fA-F]+|-1)\s+Offset:\s*\S+\s+VA:\s*(0x[0-9a-fA-F]+|-1)",line)
    if rva_match:
        current_rva=int(rva_match.group(2),16) if rva_match.group(2)!="-1" else None
        slot=re.search(r"Slot:\s*(\d+)",line)
        current_slot=int(slot.group(1)) if slot else None
        continue
    if current_rva is None or not line.strip() or line.lstrip().startswith(("//","[")):
        continue
    if signature.search(line):
        candidate_rows.append({"owner":current_owner,"address":hex(current_rva),"slot":current_slot,"signature":line.strip()})
    current_rva=None
    current_slot=None
emit("FRAME_SHIFT_VIRTUAL_CANDIDATES",{"dispatch_pc":"0x339cc1c","class_offset":"0x1c8","rows":candidate_rows})
header=p/"dump/il2cpp.h"
if header.is_file():
    header_text=header.read_text(encoding="utf-8",errors="replace")
    vtable=re.search(r"struct\s+HPDIKFPFIEI_VTable\s*\{(.*?)\};",header_text,re.S)
    if vtable:
        emit("FRAME_SHIFT_ACTOR_VTABLE",{"entries":vtable.group(1).strip().splitlines()[:60]})
    for class_name in ("Il2CppClass_1","Il2CppClass_2","HPDIKFPFIEI_c"):
        layout=re.search(r"struct\s+"+class_name+r"\s*\{(.*?)\};",header_text,re.S)
        if layout:emit("FRAME_SHIFT_CLASS_LAYOUT",{"name":class_name,"fields":layout.group(1).strip().splitlines()[:80]})
# Only inspect the actor's exact-signature methods and same-slot overrides.
# Candidate status is not proof of dispatch or frame arithmetic.
actor_slots={row["slot"] for row in candidate_rows if row["owner"]=="HPDIKFPFIEI" and row["slot"] is not None}
virtual_targets={int(row["address"],16) for row in candidate_rows if row["owner"]=="HPDIKFPFIEI" or (row["slot"] is not None and row["slot"] in actor_slots)}
for target in sorted(virtual_targets)[:12]:
    record=body(target)
    if not record:continue
    emit("FRAME_SHIFT_VIRTUAL_BODY",record)
    # Follow the actor, move definition and animation-clock calls only.
    children={int(edge["target"],16) for edge in record["calls"] if any(owner in {"HPDIKFPFIEI","IADCIOMJMEI","FOEDLNHCMNF"} for owner,_ in edge["metadata"])}
    for child in sorted(children)[:12]:
        child_body=body(child)
        if child_body:emit("FRAME_SHIFT_VIRTUAL_CALLEE",child_body)
assert isinstance(metadata,bytes), "virtual scan must not overwrite metadata bytes"
emit("FRAME_SHIFT_VIRTUAL_SCOPE",{"actor_slots":sorted(actor_slots),"candidate_count":len(virtual_targets),"cursor_arithmetic_verified":False})
emit("FRAME_SHIFT_PENDING_SCOPE",{"methods":len(pending_candidates),
    "read_candidates":sum(n>0 for _,n,_ in pending_candidates),
    "cursor_arithmetic_verified":False})
emit("FRAME_SHIFT_ENTRY_SCOPE",{"entry":entry["address"],"direct_callees":len(entry_edges),
    "first_matching_row_verified":True,"cursor_arithmetic_verified":False})
emit("FRAME_SHIFT_RECORD_SCOPE",{"typed_methods":len(typed_shift_methods),
    "record_targets":len(shift_record_targets),"callers":len(shift_callers),
    "cursor_arithmetic_verified":False})

# Follow the direct data calls from the byte-pinned ProfileScene coroutine.
perk_pins={
    0x30502a4:"ef3d68b38c85957cab177fb82c4238db40a3bcb28a1d4257e476f806871b876d",
    0x3258198:"1fe6c55f8e9fb92c47cca8eeac9f0505839d7ea89a0a86548cf8ebc360bcd1f3",
    0x338e708:"fca3918eea912a704ffae9758394b21b6ab7d041cff976e14c728b01ce374ea1",
}
for address,digest in perk_pins.items():
    record=body(address)
    assert record and record["sha256"]==digest,hex(address)
profile_calls={int(c["target"],16) for c in body(0x30502a4)["calls"]}
perk_targets={0x353e714,0x332de50,0x33081e4,0x3517fd0,0x2fb2694,0x3308f44,0x307a4b0}
assert perk_targets<=profile_calls
perk_targets.update((0x3196b2c,0x33094f4,0x345fcac))
for address in sorted(perk_targets):
    record=body(address)
    if record:
        emit("PERK_COMMIT_BODY",record)
perk_mutators={0x332de50,0x33081e4,0x353e714}
perk_inbound=defaultdict(list)
for off,va,length in segments:
    for i,(word,) in enumerate(struct.iter_unpack("<I",memoryview(elf)[off:off+length-length%4])):
        if word&0x7c000000!=0x14000000:continue
        imm=word&0x03ffffff
        if imm&0x02000000:imm-=0x04000000
        pc=va+i*4
        target=pc+imm*4
        if target not in perk_mutators:continue
        k=bisect.bisect_right(starts,pc)-1
        if k>=0:
            owner=starts[k]
            perk_inbound[target].append({"pc":hex(pc),"owner":hex(owner),"metadata":methods[owner]})
for address in sorted(perk_mutators):
    emit("PERK_COMMIT_INBOUND",{"target":hex(address),"count":len(perk_inbound[address]),
        "sites":perk_inbound[address][:48]})
ui_callers=set()
for sites in perk_inbound.values():
    for site in sites:
        if any(c.startswith(("ProfileScene","PerkCell","PerksController","InfoPanel","UserPerksPanel")) for c,_ in site["metadata"]):
            ui_callers.add(int(site["owner"],16))
for address in sorted(ui_callers-{0x30502a4})[:8]:
    record=body(address)
    if record:emit("PERK_COMMIT_UI_CALLER",record)
for cls in ("ONIBDJPEFIG","ONIBDJPEFIG.IMJDGLJIHOF","PPIDMIFCGHM","DFHBMNPLGGG","GHJKACJEBLP","DIDNFOBDEPF","JCOBHBPIHCP"):
    match=re.search(r"(?m)^[^\n;]*\b(?:class|struct|enum)\s+"+re.escape(cls)+r"(?=\s|:)[^\n]*\n\{",dump)
    if match:
        end=dump.find("\n}",match.end())
        if end>=0:
            declaration=dump[match.start():end+2]
            fields=[line.strip() for line in declaration.splitlines() if re.search(r"// 0x[0-9A-Fa-f]+$",line)]
            emit("PERK_COMMIT_FIELDS",{"class":cls,"fields":fields[:80]})
# Follow the exact admission guard, list lookup and profile persistence
# call after the previously pinned acquisition routine.
for address,digest in {0x332de50:"31ade898d8d408c7d52714e0208d5d06c111d3e96fa7c19354799381bb0affb2",
                       0x33081e4:"fe47198eeb42a051125e7cf29c89716477e6b87d6ee56ac10d2f80c74cd27b6b"}.items():
    assert body(address)["sha256"]==digest,hex(address)
for address in (0x332dcf8,0x353ce78,0x2faee5c,0x3307640,0x3308234,0x3307e8c,0x33082d4,0x353d090,0x30b6448,0x30b680c,0x30b6740):
    record=body(address)
    if record:emit("PERK_RECORD_CALLEE",record)
# Resolve exact persistence element/attribute names and source group
# constructors. The observed dirty flag does not establish UI eligibility.
for slot in (0x40e3ab8,0x40b47d8,0x4094bf0,0x40b6e68):
    emit("PERK_PERSIST_LITERAL",resolve_literal(slot))
for address in (0x3307914,0x3308bbc,0x330774c,0x3307fb0,0x33084bc,0x3308fe4,0x34c4298):
    record=body(address)
    if record:emit("PERK_GROUP_CALLEE",record)
# Find actual UI methods with named perk/learn/choose/improve hooks.
# Include only the three known source UI owner types and bounded bodies.
ui_hooks=[]
for address in starts:
    for cls,sig in methods[address]:
        if cls in ("ProfileScene","PerkCell","InfoPanel","PerksController") and re.search(r"(?i)perk|learn|choose|improve",sig):
            ui_hooks.append(address)
            break
emit("PERK_UI_HOOKS",{"count":len(ui_hooks),"rows":[{"address":hex(a),"metadata":methods[a]} for a in ui_hooks[:64]]})
for address in ui_hooks[:24]:
    record=body(address)
    if record:emit("PERK_UI_HOOK_BODY",record)
# Availability was proven to use DFHBMNPLGGG +0x18/+0x1c
# and 0x307abdc. Resolve the real threshold getter before binding it
# to the Rust profile's level. Inspect the group-kind parser as well.
for address,digest in {
    0x304e928:"a41439399edb29d810dbe6cf7ab8caf745765ff1e1a0de14509a000ef4e0c71a",
    0x304ea28:"468e4b5a82c7affbbe478214a006a41787f991c73d6f640f8da4a48331f4e01b",
    0x31e5d8c:"053db7e644c465e838f4e5c58c77822dbb88a25bbd3a8f699abb3b3e32562993",
    0x3307914:"ec8a49a698605eee21a89551710e833ada202caa473faf0fa5a5992b3416fdaf",
    0x3308bbc:"6a728c689c701b58665f64b8188594fad4eea4ea65b2535c672bac712221c900",
}.items():
    assert body(address)["sha256"]==digest,hex(address)
for slot in (0x4094bf0,0x4091f28,0x408b3c0):
    emit("PERK_TREE_LITERAL",resolve_literal(slot))
for address in (0x307abdc,0x3308ae4,0x3308dd8,0x3308a50,0x3307874,0x304ea38,0x337423c):
    record=body(address)
    if record:emit("PERK_AVAILABILITY_CALLEE",record)
# Find actual callers of ImprovePerk (not every method in ProfileScene).
improve_sites=[]
for off,va,length in segments:
    for i,(word,) in enumerate(struct.iter_unpack("<I",memoryview(elf)[off:off+length-length%4])):
        if word&0x7c000000!=0x14000000:continue
        imm=word&0x03ffffff
        if imm&0x02000000:imm-=0x04000000
        pc=va+i*4
        if pc+imm*4!=0x304e928:continue
        k=bisect.bisect_right(starts,pc)-1
        if k>=0:improve_sites.append({"pc":hex(pc),"owner":hex(starts[k]),"metadata":methods[starts[k]]})
emit("PERK_IMPROVE_INBOUND",{"count":len(improve_sites),"sites":improve_sites[:40]})
for address in sorted({int(site["owner"],16) for site in improve_sites})[:12]:
    record=body(address)
    if record:emit("PERK_IMPROVE_CALLER_BODY",record)
# Identify the actual object behind ENOAFJPMDNB +0x290, not a
# guessed Rust field. Follow the declared owner type and getter/setter
# methods touching its +0x1f8 field and the temporary override.
assert body(0x307abdc)["sha256"]=="f591f21f70fb9cb8572704976082d7111cc169ee361bcd30909c4eabd2b5c193"
assert body(0x3373adc)["sha256"]=="442f5146b814942d44cef92fa37411bf0c700783f441927b6e8ef0d0a6332f5e"
def perk_class_declaration(cls):
    match=re.search(r"(?m)^[^\n;]*\b(?:class|struct|enum)\s+"+re.escape(cls)+r"(?=\s|:)[^\n]*\n\{",dump)
    if not match:return None
    end=dump.find("\n}",match.end())
    return dump[match.start():end+2] if end>=0 else None
owner_decl=perk_class_declaration("ENOAFJPMDNB")
assert owner_decl
owner_fields=[line.strip() for line in owner_decl.splitlines() if re.search(r"// 0x[0-9A-Fa-f]+$",line)]
emit("PERK_THRESHOLD_OWNER_FIELDS",{"class":"ENOAFJPMDNB","fields":owner_fields})
owner_type=None
for line in owner_fields:
    m=re.search(r"(\w+)\s+\w+;\s*// 0x290$",line)
    if m:owner_type=m[1];break
assert owner_type
owner_data=perk_class_declaration(owner_type)
assert owner_data
emit("PERK_THRESHOLD_DATA_FIELDS",{"class":owner_type,"fields":[line.strip() for line in owner_data.splitlines() if re.search(r"// 0x[0-9A-Fa-f]+$",line)]})
# A bounded scan of only methods belonging to these two exact classes.
for cls,offsets in (("ENOAFJPMDNB",("#0x288]","#0x28c]","#0x290]")),(owner_type,("#0x1f8]","#0x1f8"))):
    hits=[]
    for address in starts:
        if not any(c==cls for c,_ in methods[address]):continue
        record=body(address)
        if not record:continue
        ins=[v for v in record["instructions"] if any(offset in v for offset in offsets)]
        if ins:hits.append((record,ins))
    emit("PERK_THRESHOLD_FIELD_ACCESS",{"class":cls,"count":len(hits),"rows":[{"address":row["address"],"metadata":row["metadata"],"hits":ins[:12]} for row,ins in hits[:48]]})
    for row,_ in hits[:12]:emit("PERK_THRESHOLD_FIELD_BODY",row)
emit("PERK_TREE_SECOND_KIND",resolve_literal(0x40c32f8))
for address in (0x33098f0,0x3373a00,0x337405c):
    record=body(address)
    if record:emit("PERK_BUTTON_STATE_BODY",record)
emit("PERK_COMMIT_SCOPE",{"mutation_targets":sorted(hex(a) for a in perk_mutators),
     "verified_persistence":False,"verified_ui_callers":False})

# Recover the dictionary producer, not just its consumer at 0x33385d4.
# Resolve literal references from ADRP/LDR pairs, retaining instruction
# positions and exact call/argument evidence for the numeric key IDs.
key_init=body(0x3337a58)
assert key_init is not None
emit("KEY_DICTIONARY_INIT",key_init)
pages={}
key_strings={}
for op in cs.disasm(region(0x3337a58,key_init["size"]),0x3337a58):
    if op.mnemonic=="adrp":
        m=re.fullmatch(r"(x\d+), #0x([0-9a-f]+)",op.op_str)
        if m:
            pages[m[1]]=int(m[2],16)
    elif op.mnemonic=="ldr":
        m=re.fullmatch(r"(x\d+), \[(x\d+)(?:, #(0x[0-9a-f]+|\d+))?\]",op.op_str)
        if m:
            page=pages.get(m[2])
            pages.pop(m[1],None)
            if page is not None:
                slot=page+int(m[3] or "0",0)
                if slot not in key_strings:
                    key_strings[slot]=resolve_literal(slot)
                record=key_strings[slot]
                if record["value"] is not None:
                    emit("KEY_DICTIONARY_LITERAL",dict(record,pc=hex(op.address)))
        else:
            pages.pop(op.op_str.split(",")[0],None)
    elif op.mnemonic not in ("str","stp","cmp","tst","b","bl","blr","ret","cbz","cbnz","tbz","tbnz"):
        pages.pop(op.op_str.split(",")[0],None)
# Bounded source XML vocabulary for independent comparison of recovered
# identifiers. Preserve multiplicity and original spelling.
key_counts=defaultdict(int)
press_counts=defaultdict(int)
for node in root.iter("Key"):
    key_counts[node.get("Type","")]+=1
    press_counts[node.get("PressType","")]+=1
emit("KEY_XML_VOCABULARY",{"types":dict(sorted(key_counts.items())),"press_types":dict(sorted(press_counts.items()))})
# Preserve the exact source grouping, negations, templates and priorities
# for a bounded set of combat rules. Do not flatten And/Or into one list
# or equate matching Keys with full move eligibility.
attack_signatures=defaultdict(list)
for order,move in enumerate(root.findall("./Moves/Move")):
    conditions=move.find("Conditions")
    if conditions is None: continue
    groups=conditions.findall(".//Keys")
    if not any(k.get("Type") in ("Punch","Kick","Ranged","Magic") for g in groups for k in g.findall("Key")):
        continue
    def keys_tree(node):
        if node.tag=="Keys":
            return {"tag":"Keys","attrs":dict(node.attrib),
                    "children":[dict(k.attrib) for k in node.findall("Key")]}
        children=[keys_tree(x) for x in node]
        children=[x for x in children if x is not None]
        if not children: return None
        return {"tag":node.tag,"attrs":dict(node.attrib),"children":children}
    projection=keys_tree(conditions)
    signature=json.dumps(projection,sort_keys=True,separators=(",",":"))
    attack_signatures[signature].append({"order":order,"name":move.get("Name"),
        "template":move.get("Template"),"priority":move.get("Priority")})
    if move.get("Name") in ("DoubleSweep","DoubleJumpKick","TwoFootJumpKick","ElbowStrike","BackFlipKick"):
        emit("ADVANCED_ATTACK_XML",{"name":move.get("Name"),"attrs":dict(move.attrib),
            "conditions":ET.tostring(conditions,encoding="unicode"),
            "locks":ET.tostring(move.find("Locks"),encoding="unicode") if move.find("Locks") is not None else None,
            "templates":move.get("Template","").split("|")})
    if move.get("Name") in ("ThrowForward","ThrowThroughTheBack","ThrowSuplex"):
        emit("COMBAT_THROW_XML",{"order":order,"name":move.get("Name"),
             "template":move.get("Template"),"priority":move.get("Priority"),
             "conditions":ET.tostring(conditions,encoding="unicode"),
             "locks":ET.tostring(move.find("Locks"),encoding="unicode") if move.find("Locks") is not None else None})
# The DoubleSweep snapshot can also contain the ordinary Kick+Down
# requirements: list containment does not require equal lengths. Capture
# complete original rows and their exact referenced templates before
# extending the live selector to these competing move families.
down_kick_names={"Sweep","DoubleSweep","LowKick","TitanLowKick","SuckerKick"}
down_kick_rows=[(i,m) for i,m in enumerate(root.findall("./Moves/Move"))
                if m.get("Name") in down_kick_names]
assert {m.get("Name") for _,m in down_kick_rows}==down_kick_names
down_kick_templates={t for _,m in down_kick_rows for t in m.get("Template","").split("|") if t}
for order,move in down_kick_rows:
    emit("DOWN_KICK_COMPETING_ROW",{"order":order,"name":move.get("Name"),
         "priority":move.get("Priority"),"xml":ET.tostring(move,encoding="unicode")})
# Follow only named template declarations reachable from the five rows.
# Preserve each declaration (including duplicates) rather than invent
# a merge order or infer that a template name is a runtime predicate.
template_nodes=list(root.iter("Template"))
for _ in range(len(template_nodes)+1):
    previous=set(down_kick_templates)
    for node in template_nodes:
        if node.get("Name") in previous:
            down_kick_templates.update(t for t in node.get("Template","").split("|") if t)
    if down_kick_templates==previous:break
for node in template_nodes:
    if node.get("Name") in down_kick_templates:
        emit("DOWN_KICK_COMPETING_TEMPLATE",{"name":node.get("Name"),
             "xml":ET.tostring(node,encoding="unicode")})
emit("DOWN_KICK_COMPETING_SCOPE",{"rows":len(down_kick_rows),
    "template_names":sorted(down_kick_templates),
    "unresolved_templates":sorted(down_kick_templates-{n.get("Name") for n in template_nodes}),
    "priority_resolution_verified":False})
# Bounded representatives, with counts and actual priority values. The
# projection intentionally omits non-Keys predicates and is not executable.
for signature,items in list(attack_signatures.items())[:48]:
    emit("COMBAT_KEY_GROUP",{"keys_projection":json.loads(signature),"count":len(items),
        "representatives":items[:4],"priorities":sorted({str(x["priority"]) for x in items})})
emit("COMBAT_KEY_SCOPE",{"groups":len(attack_signatures),"emitted":min(48,len(attack_signatures)),
    "moves":sum(map(len,attack_signatures.values())),"full_eligibility_verified":False})
# The key name conversion is selected by enum/category 0 in the constructor.
# Capture only the exact converter owner declaration and nested enums.
for m in re.finditer(r"(?m)^[^\n;]*\b(?:class|struct|enum)\s+BLDKGFDPPIJ(?:\.[\w]+)?(?=\s|:)[^\n]*\n\{",dump):
    end=dump.find("\n}",m.end())
    if end<0: continue
    emit("KEY_TYPE_DECLARATION",{"declaration":dump[m.start():end+2][:16000]})
# Output only field layouts and signatures of the exact selection classes.
for name in sorted(allowed):
    m=re.search(r"(?m)^[^\n;]*\b(?:class|struct|enum)\s+"+re.escape(name)+r"(?=\s|:)[^\n]*\n\{",dump)
    if m:
        end=dump.find("\n}",m.end())
        if end>=0:
            declaration=dump[m.start():end+2]
            fields=[line.strip() for line in declaration.splitlines() if re.search(r"// 0x[0-9A-Fa-f]+$",line)]
            emit("FIELDS",{"name":name,"fields":fields[:100]})
# Equal-priority investigation: separate dependency registration from the
# actual player winner. The previous native audit proved the following
# strict comparison of two ObscuredInt fields, but not their XML meaning
# or the final equal-priority winner.
registration = body(0x333de9c)
assert registration and registration["sha256"] == "13adda67e6c360fee6ea62ec8727aab35300a8fd84c7e0a6c9f6e0e6b5908653"
for instruction in ("0x333dfe8: ldur x0, [x19, #0x34]",
                    "0x333e000: ldur x0, [x21, #0x34]",
                    "0x333e010: cmp w22, w0",
                    "0x333e014: b.ge #0x333dfd4",
                    "0x333e0c0: bl #0x328ec08",
                    "0x333e1c4: str x21, [x8, #0x20]!"):
    assert instruction in registration["instructions"], instruction
emit("PRIORITY_REGISTRATION_EVIDENCE", {
    "address":registration["address"],"sha256":registration["sha256"],
    "field_offset":"0x34","equal_field_skips_dependency":True,
    "field_is_xml_priority_verified":False,"player_winner_verified":False})
# Map the exact Priority literal in only the move definition class.
# A literal reference is not sufficient: emit the corresponding method
# so the conversion and field store can be traced in the next audit.
def priority_literal_refs(addr, raw):
    ops=list(cs.disasm(raw,addr))
    refs=[]
    for i,op in enumerate(ops):
        if op.mnemonic!="adrp":continue
        parts=op.op_str.split(", ")
        if len(parts)!=2 or not parts[1].startswith("#0x"):continue
        register,page=parts[0],int(parts[1][1:],16)
        for follow in ops[i+1:i+13]:
            match=re.fullmatch(r"x[0-9]+, \["+re.escape(register)+r"(?:, #(0x[0-9a-f]+|[0-9]+))?\]",follow.op_str)
            if follow.mnemonic!="ldr" or not match:continue
            slot=page+int(match.group(1) or "0",0)
            literal=resolve_literal(slot)
            if literal["value"]=="Priority":
                refs.append({"pc":hex(follow.address),"slot":hex(slot)})
    return refs
priority_methods=[]
for addr in starts:
    if not any(cls=="IADCIOMJMEI" for cls,_ in methods[addr]):continue
    index=bisect.bisect_right(starts,addr)
    if index==len(starts):continue
    size=starts[index]-addr
    if not 0<size<=16384 or size%4:continue
    raw=region(addr,size)
    if raw is None:continue
    refs=priority_literal_refs(addr,raw)
    if refs:
        priority_methods.append(addr)
        if len(priority_methods)<=6:
            record=body(addr)
            if record:emit("PRIORITY_XML_FIELD_BODY",dict(record,literal_refs=refs))
# Exact inbound edges to dependency registration, key-condition extraction
# and queue insertion. No recursive repository or native call graph traversal.
priority_targets={0x333de9c,0x33f1ebc,0x33a2f08}
priority_inbound=defaultdict(list)
priority_counts=defaultdict(int)
for off,va,length in segments:
    for i,(word,) in enumerate(struct.iter_unpack("<I",memoryview(elf)[off:off+length-length%4])):
        if word&0x7c000000!=0x14000000:continue
        imm=word&0x03ffffff
        if imm&0x02000000:imm-=0x04000000
        pc=va+i*4
        target=pc+imm*4
        if target not in priority_targets:continue
        k=bisect.bisect_right(starts,pc)-1
        if k<0:continue
        owner=starts[k]
        priority_counts[target]+=1
        if len(priority_inbound[target])<30:
            priority_inbound[target].append({"pc":hex(pc),"owner":hex(owner),"metadata":methods[owner]})
for target in sorted(priority_targets):
    emit("PRIORITY_INBOUND",{"target":hex(target),"count":priority_counts[target],"sites":priority_inbound[target]})
# Inspect only direct registration callers and common actor/controller
# callers of the condition extraction and queue functions.
priority_owners=defaultdict(set)
for target,sites in priority_inbound.items():
    for site in sites:
        priority_owners[int(site["owner"],16)].add(target)
ranked=sorted((a for a,t in priority_owners.items()
               if 0x333de9c in t or (0x33a2f08 in t and 0x33f1ebc in t)),
              key=lambda a:(0x333de9c not in priority_owners[a],a))
for addr in ranked[:8]:
    record=body(addr)
    if record:
        emit("PRIORITY_CALLER_BODY",dict(record,targets=[hex(t) for t in sorted(priority_owners[addr])]))
emit("PRIORITY_INVESTIGATION_SCOPE",{"xml_literal_methods":len(priority_methods),
     "caller_candidates":len(ranked),"caller_body_limit":8,
     "equal_priority_verified":False,"player_selection_verified":False})
# Trace the exact candidate-list insertion helper invoked at 0x346ebe4.
# Random.Range is observed in the caller, but this alone cannot prove
# that the player's equal-priority moves reach either randomized list.
route=body(0x346ea3c)
assert route
route_calls={(int(c["pc"],16),int(c["target"],16)) for c in route["calls"]}
assert {(0x346ebe4,0x34709d0),(0x346ec10,0x3b7a28c),
        (0x346ec4c,0x3b7a28c),(0x346ed34,0x346f4a0),
        (0x346ed64,0x34707f4)}<=route_calls
emit("PRIORITY_GROUP_ROUTE",route)
# The NoAnimation winner is executed before the animated continuation.
# Pin its real handler and immediate callees, not a guessed Move::Idle.
side_handler=body(0x33971fc)
assert side_handler
emit("NO_ANIMATION_HANDLER_BODY",side_handler)
assert "0x3397200: ldr x0, [x0, #0x110]" in side_handler["instructions"]
assert "0x3397208: str x1, [x0, #0x10]!" in side_handler["instructions"]
# Identify the controller type of the side-action slot and methods
# accessing the same actor field; the store is not effect execution.
actor_side_fields=re.search(r"(?m)^[^\n;]*\bclass\s+HPDIKFPFIEI(?=\s|:)[^\n]*\n\{",dump)
if actor_side_fields:
    end=dump.find("\n}",actor_side_fields.end())
    fields=[line.strip() for line in dump[actor_side_fields.start():end+2].splitlines()
        if re.search(r"// 0x110$",line,re.I)]
    emit("NO_ANIMATION_SLOT_FIELDS",{"fields":fields})
slot_count=0
for addr,entries in methods.items():
    if not any(cls.split(".")[0]=="HPDIKFPFIEI" for cls,_ in entries):continue
    rec=body(addr)
    if rec and any(re.search(r"\bldr x\d+, \[x\d+, #0x110\]",v) for v in rec["instructions"]):
        slot_count+=1
        if slot_count<=20:emit("NO_ANIMATION_SLOT_ACCESS",rec)
emit("NO_ANIMATION_SLOT_ACCESS_SCOPE",{"count":slot_count})
for target in sorted({int(call["target"],16) for call in side_handler["calls"]})[:12]:
    record=body(target)
    if record:emit("NO_ANIMATION_HANDLER_CALLEE",record)
# Follow the managed integer overload rather than inferring the engine
# algorithm from the selector or from a different Unity version.
rng_wrapper=body(0x3b7a28c)
assert rng_wrapper, "missing original integer Random.Range wrapper"
emit("UNITY_RANDOM_RANGE_WRAPPER",rng_wrapper)
rng_targets=sorted({int(call["target"],16) for call in rng_wrapper["calls"]})
for target in rng_targets[:12]:
    record=body(target)
    if record:
        emit("UNITY_RANDOM_RANGE_CALLEE",record)
# Unity internal calls may resolve outside libil2cpp. Record engine
# identity and exact matching strings from the original APK; a string
# occurrence alone is not proof of executable RNG semantics.
with zipfile.ZipFile(p / "SF2_mod.apk") as z:
    engine_paths=[name for name in z.namelist()
                  if name=="lib/arm64-v8a/libunity.so"]
    for engine_path in engine_paths:
        engine=z.read(engine_path)
        markers={}
        for marker in (b"UnityEngine.Random::Range",b"UnityEngine.Random::RandomRangeInt",
                       b"UnityEngine.Random::InitState",b"UnityEngine.Random::get_state",
                       b"UnityEngine.Random::set_state",b"RandomRangeInt"):
            offsets=[]
            pos=engine.find(marker)
            while pos>=0 and len(offsets)<32:
                offsets.append(hex(pos))
                pos=engine.find(marker,pos+len(marker))
            markers[marker.decode("ascii")]=offsets
        emit("UNITY_RANDOM_ENGINE_EVIDENCE",{"path":engine_path,"sha256":sha(engine),
             "size":len(engine),"literal_file_offsets":markers})
        # Resolve the original managed wrapper's literal from its actual
        # load segment. Then inspect executable references and possible
        # relocation-backed registration table entries in this exact
        # engine; do not assume an icall signature from a different build.
        wrapper_literal_va=0xc718b2
        wrapper_literal=None
        for off,va,length in load_segments:
            if va<=wrapper_literal_va<va+length:
                start=off+wrapper_literal_va-va
                end=elf.find(bytes([0]),start,min(start+256,off+length))
                if end>=0:wrapper_literal=elf[start:end]
                break
        if wrapper_literal:
            emit("UNITY_RANDOM_ICALL_NAME",{"va":hex(wrapper_literal_va),
                 "name":wrapper_literal.decode("ascii",errors="replace")})
        assert engine[:6]==bytes([127,69,76,70,2,1])
        eph=struct.unpack_from("<Q",engine,32)[0]
        ees,ect=struct.unpack_from("<HH",engine,54)
        engine_load=[]
        for k in range(ect):
            kind,flags,off,va,_,size,_,_=struct.unpack_from("<IIQQQQQQ",engine,eph+k*ees)
            if kind==1:engine_load.append((off,va,size,flags))
        target_vas=set()
        names=set([wrapper_literal] if wrapper_literal else [])
        names.update([b"UnityEngine.Random::Range",b"UnityEngine.Random::RandomRangeInt"])
        for name in names:
            pos=engine.find(name)
            while pos>=0:
                for off,va,size,flags in engine_load:
                    if off<=pos<off+size:target_vas.add(va+pos-off)
                pos=engine.find(name,pos+1)
        # ARM64 ADRP + ADD references, allowing intervening instructions.
        # Report bounded windows; an xref is not a proven RNG implementation.
        target_pages={va&~0xfff for va in target_vas}
        xrefs=[]
        for off,va,size,flags in engine_load:
            if not flags&1:continue
            for k,(word,) in enumerate(struct.iter_unpack("<I",memoryview(engine)[off:off+size-size%4])):
                if word&0x9f000000!=0x90000000:continue
                pc=va+k*4
                imm=((word>>29)&3)|(((word>>5)&0x7ffff)<<2)
                if imm&(1<<20):imm-=1<<21
                page=(pc&~0xfff)+(imm<<12)
                if page not in target_pages:continue
                reg=word&31
                for d in range(1,9):
                    if k*4+d*4+4>size:break
                    following=struct.unpack_from("<I",engine,off+k*4+d*4)[0]
                    if following&0xffc00000!=0x91000000 or (following>>5)&31!=reg:continue
                    target=page+((following>>10)&0xfff)
                    if target not in target_vas:continue
                    low=max(0,k*4-32);high=min(size,k*4+128)
                    xrefs.append({"pc":hex(pc),"target":hex(target),
                       "instructions":[f"{op.address:#x}: {op.mnemonic} {op.op_str}"
                         for op in cs.disasm(engine[off+low:off+high],va+low)]})
                    if len(xrefs)>=32:break
                if len(xrefs)>=32:break
            if len(xrefs)>=32:break
        # ELF RELA records can encode registration pointers even when
        # the file's actual slot contents are zero. Inspect matching
        # addends with neighboring records to identify candidate tables.
        esh=struct.unpack_from("<Q",engine,40)[0]
        shsize,shcount=struct.unpack_from("<HH",engine,58)
        relocations=[]
        if esh and shsize>=64:
            for k in range(shcount):
                _,kind,_,_,off,size,_,_,_,entsize=struct.unpack_from("<IIQQQQIIQQ",engine,esh+k*shsize)
                if kind!=4 or entsize!=24 or off+size>len(engine):continue
                for ix,(slot,info,addend) in enumerate(struct.iter_unpack("<QQq",engine[off:off+size])):
                    if addend not in target_vas:continue
                    nearby=[]
                    for n in range(max(0,ix-3),min(size//24,ix+4)):
                        ss,ii,aa=struct.unpack_from("<QQq",engine,off+n*24)
                        nearby.append({"slot":hex(ss),"type":ii&0xffffffff,"addend":hex(aa)})
                    relocations.append({"slot":hex(slot),"target":hex(addend),"nearby":nearby})
                    if len(relocations)>=32:break
                if len(relocations)>=32:break
        emit("UNITY_RANDOM_ENGINE_XREFS",{"target_vas":[hex(v) for v in sorted(target_vas)],
             "code":xrefs,"relocations":relocations,"implementation_verified":False})
        # The previous successful audit proved the exact name/function
        # registration pair at 0x3a94e8..0x3a94f8. Verify it anew before
        # reading the engine's integer Range routine and direct callees.
        def engine_region(addr,length):
            for off,va,size,flags in engine_load:
                if flags&1 and va<=addr and addr+length<=va+size:
                    return engine[off+addr-va:off+addr-va+length]
            return None
        registration=engine_region(0x3a94e8,20)
        assert registration is not None
        registered=[f"{op.address:#x}: {op.mnemonic} {op.op_str}" for op in cs.disasm(registration,0x3a94e8)]
        assert registered==["0x3a94e8: adrp x0, #0xd8000",
             "0x3a94ec: adrp x1, #0x399000","0x3a94f0: add x0, x0, #0x910",
             "0x3a94f4: add x1, x1, #0xf70","0x3a94f8: b #0x5ad45c"]
        assert 0xd8910 in target_vas
        emit("UNITY_RANDOM_NATIVE_REGISTRATION",{"instructions":registered,
             "function":"0x399f70","engine_sha256":sha(engine)})
        # Bounded disassembly; do not identify branch targets as RNG
        # until their state loads/stores and arithmetic are inspected.
        pending=[(0x399f70,0)]
        seen_engine=set()
        while pending and len(seen_engine)<16:
            address,depth=pending.pop(0)
            if address in seen_engine:continue
            raw=engine_region(address,512)
            if raw is None:continue
            seen_engine.add(address)
            instructions=[];edges=[]
            for op in cs.disasm(raw,address):
                instructions.append(f"{op.address:#x}: {op.mnemonic} {op.op_str}")
                if op.mnemonic in ("b","bl") and op.op_str.startswith("#0x"):
                    target=int(op.op_str[1:],16)
                    edges.append({"site":hex(op.address),"target":hex(target),"kind":op.mnemonic})
                    if depth<2 and engine_region(target,4) and not address<=target<address+512:
                        pending.append((target,depth+1))
                if op.mnemonic in ("ret","br") or (op.mnemonic=="b" and op.op_str.startswith("#0x")
                    and not address<=int(op.op_str[1:],16)<address+512):
                    break
            emit("UNITY_RANDOM_NATIVE_BODY",{"address":hex(address),"depth":depth,
                "instructions":instructions,"direct_edges":edges,"window_sha256":sha(raw)})
        # Confirm the complete arithmetic region and global pointer
        # getter from the successful engine audit before looking for
        # initialization/other consumers of the 16-byte RNG state.
        state_body=engine_region(0x3abb94,0x84)
        assert state_body is not None
        state_ops=[f"{op.address:#x}: {op.mnemonic} {op.op_str}" for op in cs.disasm(state_body,0x3abb94)]
        assert "0x3abbac: eor w8, w8, w8, lsl #11" in state_ops
        assert "0x3abbb0: eor w8, w8, w8, lsr #8" in state_ops
        assert "0x3abbb8: eor w8, w8, w10, lsr #19" in state_ops
        assert "0x3abbc0: udiv w10, w8, w9" in state_ops
        assert "0x3abbc8: str d0, [x0]" in state_ops
        emit("UNITY_RANDOM_STATE_ARITHMETIC",{"address":"0x3abb94","global_pointer":"0x11c2820",
            "instructions":state_ops,"sha256":sha(state_body),"range_arithmetic_verified":True})
        # Search executable words for direct calls to the global getter
        # and references to its pointer page. Bound output; distinguish
        # a read, a write, and a call rather than assuming a seed function.
        state_refs=[];getter_calls=[]
        for off,va,size,flags in engine_load:
            if not flags&1:continue
            for k,(word,) in enumerate(struct.iter_unpack("<I",memoryview(engine)[off:off+size-size%4])):
                pc=va+k*4
                if word&0x7c000000==0x14000000:
                    imm=word&0x03ffffff
                    if imm&(1<<25):imm-=1<<26
                    if pc+(imm<<2)==0x4c1590 and len(getter_calls)<80:
                        low=max(0,k*4-24);high=min(size,k*4+100)
                        getter_calls.append({"pc":hex(pc),"instructions":[f"{op.address:#x}: {op.mnemonic} {op.op_str}"
                           for op in cs.disasm(engine[off+low:off+high],va+low)]})
                if word&0x9f000000!=0x90000000 or len(state_refs)>=40:continue
                imm=((word>>29)&3)|(((word>>5)&0x7ffff)<<2)
                if imm&(1<<20):imm-=1<<21
                if (pc&~0xfff)+(imm<<12)!=0x11c2000:continue
                reg=word&31
                for d in range(1,9):
                    if k*4+d*4+4>size:break
                    following=struct.unpack_from("<I",engine,off+k*4+d*4)[0]
                    if following&0xffc00000 not in (0xf9400000,0xf9000000) or (following>>5)&31!=reg:continue
                    if ((following>>10)&0xfff)*8!=0x820:continue
                    low=max(0,k*4-48);high=min(size,k*4+160)
                    state_refs.append({"pc":hex(pc),"instructions":[f"{op.address:#x}: {op.mnemonic} {op.op_str}"
                       for op in cs.disasm(engine[off+low:off+high],va+low)]})
                    break
        emit("UNITY_RANDOM_GLOBAL_POINTER_REFS",{"pointer":"0x11c2820","references":state_refs,
            "getter_calls":getter_calls,"seed_verified":False})
        # Audit 47658742367 established the write at 0x4c1550 and
        # the 16-byte seed builder called at 0x4c1540. Read its full
        # branch range, not only the earlier pointer-reference window.
        def engine_data(addr,length):
            for off,va,size,flags in engine_load:
                if va<=addr and addr+length<=va+size:
                    return engine[off+addr-va:off+addr-va+length]
            return None
        # Resolve the original entropy device literals used at 0x557718
        # and 0x557730. Keep them separate from the fallback hash audit.
        entropy_paths=[]
        for addr in (0xe82c1,0x14abfa):
            raw=engine_data(addr,64)
            assert raw is not None
            entropy_paths.append(raw.split(b"\x00",1)[0].decode("ascii"))
        emit("UNITY_RANDOM_ENTROPY_PATHS",{"paths":entropy_paths,"open_flags":[0,0x800],
            "read_bytes":16,"single_read":True})
        assert entropy_paths==["/dev/urandom","/dev/random"], entropy_paths
        seed_default=engine_data(0x1505d0,16)
        float_scale=engine_data(0x156cd0,4)
        assert seed_default is not None and float_scale is not None
        emit("UNITY_RANDOM_CONSTANTS",{"initial_block_va":"0x1505d0",
             "initial_block_words":list(struct.unpack("<4I",seed_default)),
             "float_scale_va":"0x156cd0","float_scale_bits":hex(struct.unpack("<I",float_scale)[0]),
             "float_scale":struct.unpack("<f",float_scale)[0]})
        seed_window=engine_region(0x4c14f0,0x1d0)
        assert seed_window is not None
        seed_ops=list(cs.disasm(seed_window,0x4c14f0))
        seed_lines=[f"{op.address:#x}: {op.mnemonic} {op.op_str}" for op in seed_ops]
        assert "0x4c1540: bl #0x4c159c" in seed_lines
        assert "0x4c1550: str x19, [x10, #0x820]" in seed_lines
        emit("UNITY_RANDOM_INITIALIZER_BODY",{"address":"0x4c14f0","instructions":seed_lines,
             "sha256":sha(seed_window)})
        # Dump calls made by the seed builder. Some point to PLT
        # stubs, some to the engine's hash/entropy helpers. Follow only
        # bounded direct targets; do not infer an OS API from a stub.
        seed_targets=sorted({int(op.op_str[1:],16) for op in seed_ops
             if 0x4c159c<=op.address<0x4c16c0 and op.mnemonic=="bl" and op.op_str.startswith("#0x")})
        for address in seed_targets[:24]:
            raw=engine_region(address,256)
            if raw is None:continue
            ins=[]
            for op in cs.disasm(raw,address):
                ins.append(f"{op.address:#x}: {op.mnemonic} {op.op_str}")
                if op.mnemonic in ("ret","br"):break
                if op.mnemonic=="b" and op.op_str.startswith("#0x") and not address<=int(op.op_str[1:],16)<address+256:break
            emit("UNITY_RANDOM_INITIALIZER_CALLEE",{"address":hex(address),"instructions":ins,"sha256":sha(raw)})
        # Resolve the actual imports of the fallback initializer, rather
        # than guessing from PLT calls or timing arithmetic. ELF64 RELA
        # links to its symbol table, which in turn links to its strings.
        seed_slots={0x1143430,0x1143520}
        for plt in (0x10f8270,0x10f8340,0x10f8350,0x10f8360,0x10f8370):
            raw=engine_region(plt,16)
            if raw is None:continue
            ops=list(cs.disasm(raw,plt))
            if len(ops)>=2 and ops[0].mnemonic=="adrp" and ops[1].mnemonic=="ldr":
                page=int(ops[0].op_str.split("#")[-1],16)
                offset=int(ops[1].op_str.split("#")[-1].rstrip("]"),16) if "#" in ops[1].op_str else 0
                seed_slots.add(page+offset)
        sections=[struct.unpack_from("<IIQQQQIIQQ",engine,esh+k*shsize) for k in range(shcount)]
        imports=[]
        for sec in sections:
            if sec[1]!=4 or sec[9]!=24 or sec[6]>=len(sections):continue
            sym=sections[sec[6]]
            if sym[9]!=24 or sym[6]>=len(sections):continue
            strings=sections[sym[6]]
            for slot,info,addend in struct.iter_unpack("<QQq",engine[sec[4]:sec[4]+sec[5]]):
                if slot not in seed_slots:continue
                symidx=info>>32
                if symidx*24>=sym[5]:continue
                nameoff=struct.unpack_from("<I",engine,sym[4]+symidx*24)[0]
                start=strings[4]+nameoff
                end=engine.find(b"\x00",start,strings[4]+strings[5])
                if end>=0:imports.append({"slot":hex(slot),"symbol":engine[start:end].decode("ascii",errors="replace")})
        emit("UNITY_RANDOM_FALLBACK_IMPORTS",{"imports":imports})
        # The 48-byte fallback message and 0-byte seed hash both enter
        # the <=191-byte branch. Dump that complete bounded branch and
        # the device/identifier source, including internal branch targets.
        for address,length in ((0xa9981c,32),(0xa994d0,0x34c),(0x64c2dc,0x180)):
            raw=engine_region(address,length)
            assert raw is not None
            emit("UNITY_RANDOM_FALLBACK_BODY",{"address":hex(address),
                "instructions":[f"{op.address:#x}: {op.mnemonic} {op.op_str}" for op in cs.disasm(raw,address)],
                "sha256":sha(raw)})
        # Identify the first fallback string indirection and exact
        # identifier source literals before binding either to runtime.
        string_slots={0x11411d0}
        string_relocs=[]
        for sec in sections:
            if sec[1]!=4 or sec[9]!=24:continue
            for slot,info,addend in struct.iter_unpack("<QQq",engine[sec[4]:sec[4]+sec[5]]):
                if slot in string_slots:
                    string_relocs.append({"slot":hex(slot),"type":info&0xffffffff,
                        "symbol_index":info>>32,"addend":hex(addend)})
        literals={}
        for address in (0x13776e,0x10041e,0x10d6e1):
            raw=engine_data(address,128)
            if raw is not None:literals[hex(address)]=raw.split(b"\x00",1)[0].decode("utf-8",errors="replace")
        emit("UNITY_RANDOM_FALLBACK_STRING_SOURCES",{"slot_relocations":string_relocs,"literals":literals})
        for address,length in ((0xd73f14,0x100),(0xd56cbc,0x100),(0xd65500,0x100),(0xd65684,0x100),
                               (0x76e244,0x100),(0x771ce8,0x100)):
            raw=engine_region(address,length)
            if raw is not None:
                emit("UNITY_RANDOM_FALLBACK_STRING_CALLEE",{"address":hex(address),
                    "instructions":[f"{op.address:#x}: {op.mnemonic} {op.op_str}" for op in cs.disasm(raw,address)],
                    "sha256":sha(raw)})
        # Resolve the JNI field/method names and the first global
        # pointer's initial value and writes. The UUID log alone does
        # not establish which Android field supplied the source bytes.
        source_names={}
        for address in (0xc5130,0xe119a,0x11a369,0x131b0b,0x11a2d0,0xeaf5b,0xdc858,0x14d6e6):
            raw=engine_data(address,160)
            if raw is not None:source_names[hex(address)]=raw.split(b"\x00",1)[0].decode("utf-8",errors="replace")
        initial_ptr=engine_data(0x110c9b0,8)
        source_relocs=[]
        for sec in sections:
            if sec[1]!=4 or sec[9]!=24:continue
            for slot,info,addend in struct.iter_unpack("<QQq",engine[sec[4]:sec[4]+sec[5]]):
                if slot==0x110c9b0:
                    raw=engine_data(addend,128)
                    source_relocs.append({"slot":hex(slot),"type":info&0xffffffff,"addend":hex(addend),
                        "literal":raw.split(b"\x00",1)[0].decode("utf-8",errors="replace") if raw else None})
        emit("UNITY_RANDOM_FALLBACK_PLATFORM_NAMES",{"jni_literals":source_names,
            "initial_pointer_bytes":initial_ptr.hex() if initial_ptr else None,"relocations":source_relocs})
        # Audit 240 confirmed the engine version relocation and JNI
        # names. Resolve the 16-byte digest algorithm separately from
        # the source Android ID and hex encoder.
        assert source_names.get("0x11a369")=="ANDROID_ID"
        assert source_names.get("0x11a2d0")=="getString"
        assert any(r["literal"]=="2022.3.62f2_7670c08855a9" for r in source_relocs)
        for address,length in ((0x76fe54,0x158),(0x76ffac,0x130),(0x7700dc,0x158),(0x770234,0x100),
                               (0xc226f8,0x90),(0xc22728,0x90),(0xc23174,0xd4),(0xc23248,0x110)):
            raw=engine_region(address,length)
            if raw is not None:
                emit("UNITY_RANDOM_UUID_DIGEST_CALLEE",{"address":hex(address),
                    "instructions":[f"{op.address:#x}: {op.mnemonic} {op.op_str}" for op in cs.disasm(raw,address)],
                    "sha256":sha(raw)})
        # The selector draws from two lists in a strict order, including
        # lists of size one. Preserve these source call-site facts for
        # the remaining separate-list integration.
        emit("UNITY_RANDOM_SELECTOR_ORDER",{"first":"0x346ec10","second":"0x346ec4c",
            "classification":"movement byte +0x9d","empty_draw":False,"singleton_draw":True})
        # The float overload uses the very same pointer and advances
        # the same four words. Pin its full function before porting it.
        float_raw=engine_region(0x399f04,0x6c)
        assert float_raw is not None
        float_ops=[f"{op.address:#x}: {op.mnemonic} {op.op_str}" for op in cs.disasm(float_raw,0x399f04)]
        assert "0x399f14: bl #0x4c1590" in float_ops
        assert "0x399f3c: and w10, w8, #0x7fffff" in float_ops
        assert "0x399f64: stp w9, w8, [x0, #8]" in float_ops
        emit("UNITY_RANDOM_FLOAT_RANGE_BODY",{"address":"0x399f04","instructions":float_ops,
             "sha256":sha(float_raw),"shared_state":True,"float_scale_bits":hex(struct.unpack("<I",float_scale)[0])})


emit("UNITY_RANDOM_SCOPE",{"wrapper_address":"0x3b7a28c",
     "selector_call_sites":["0x346ec10","0x346ec4c"],
     "direct_targets":[hex(target) for target in rng_targets],
     "engine_present":bool(engine_paths),"state_algorithm_verified":bool(engine_paths),
     "seed_and_global_call_order_verified":False})
group_insert=body(0x34709d0)
if group_insert:
    emit("PRIORITY_GROUP_INSERT",group_insert)
# The earlier exact-class search yielded no XML literal methods. Locate
# the actual metadata string and its GOT slots, then check only move
# loading/definition classes (including nested owners and large parsers).
priority_literals={addr:value for addr,value in script_strings.items()
                   if value=="Priority"}
priority_slots=set(priority_literals)
priority_slots.update(slot for slot,target in relative_addends.items()
                      if target in priority_literals)
for off,va,length in load_segments:
    if (off,va,length) in segments:continue
    for i,(word,) in enumerate(struct.iter_unpack("<Q",memoryview(elf)[off:off+length-length%8])):
        if word in priority_literals:
            priority_slots.add(va+i*8)
emit("PRIORITY_LITERAL_LOCATIONS",{
    "literal_addresses":[hex(a) for a in sorted(priority_literals)],
    "slot_count":len(priority_slots),"slots":[hex(a) for a in sorted(priority_slots)[:32]]})
# Match raw ADRP plus LDR/ADD for the known slots. Restrict disassembly to
# the methods with exact references, not all methods in a class.
priority_pages={a&~0xfff for a in priority_slots}
loader_owners={"ABANGAIPMIH","IADCIOMJMEI","GDLFKAADEPJ"}
priority_loader_hits=[]
for j,addr in enumerate(starts[:-1]):
    if not any(cls.split(".")[0] in loader_owners for cls,_ in methods[addr]):continue
    size=starts[j+1]-addr
    if not 0<size<=131072 or size%4:continue
    raw=region(addr,size)
    if raw is None:continue
    refs=[]
    for i,(word,) in enumerate(struct.iter_unpack("<I",raw)):
        if word&0x9f000000!=0x90000000:continue
        pc=addr+i*4
        imm=((word>>5)&0x7ffff)<<2 | ((word>>29)&3)
        if imm&0x100000:imm-=0x200000
        page=(pc&~0xfff)+(imm<<12)
        if page not in priority_pages:continue
        register=word&31
        for k in range(i+1,min(i+13,size//4)):
            op=struct.unpack_from("<I",raw,k*4)[0]
            if (op>>5)&31!=register:continue
            if op&0xffc00000==0xf9400000:
                slot=page+((op>>10)&0xfff)*8
            elif op&0xffc00000==0x91000000:
                slot=page+((op>>10)&0xfff)
            else:continue
            if slot in priority_slots:
                refs.append({"pc":hex(addr+k*4),"slot":hex(slot)})
    if refs:
        priority_loader_hits.append(addr)
        if len(priority_loader_hits)<=8:
            excerpts=[]
            for ref in refs[:8]:
                pc=int(ref["pc"],16)
                lo=max(addr,pc-32);hi=min(addr+size,pc+160)
                excerpts.append({"ref":ref,"instructions":[f"{op.address:#x}: {op.mnemonic} {op.op_str}"
                    for op in cs.disasm(raw[lo-addr:hi-addr],lo)]})
            emit("PRIORITY_LOADER_REFERENCES",{"address":hex(addr),"metadata":methods[addr],
                 "size":size,"sha256":sha(raw),"refs":refs[:16],"excerpts":excerpts})
# Exact caller edges for candidate-group insertion and selection. Keep the
# search bounded to the controller/actor classes and these three functions.
group_targets={0x346ea3c,0x34709d0,0x346f4a0}
group_inbound=defaultdict(list)
for j,addr in enumerate(starts[:-1]):
    if not any(cls.split(".")[0] in {"GDLFKAADEPJ","HPDIKFPFIEI"} for cls,_ in methods[addr]):continue
    size=starts[j+1]-addr
    if not 0<size<=131072 or size%4:continue
    raw=region(addr,size)
    if raw is None:continue
    for i,(word,) in enumerate(struct.iter_unpack("<I",raw)):
        if word&0x7c000000!=0x14000000:continue
        imm=word&0x03ffffff
        if imm&0x02000000:imm-=0x04000000
        pc=addr+i*4
        target=pc+imm*4
        if target in group_targets:
            group_inbound[target].append({"pc":hex(pc),"owner":hex(addr),"metadata":methods[addr]})
for target in sorted(group_targets):
    emit("PRIORITY_GROUP_INBOUND",{"target":hex(target),"count":len(group_inbound[target]),
         "sites":group_inbound[target][:24]})
group_callers=sorted({int(site["owner"],16) for site in group_inbound[0x346ea3c]})
for addr in group_callers[:6]:
    record=body(addr)
    if record:emit("PRIORITY_GROUP_CALLER",record)
emit("PRIORITY_GROUP_SCOPE",{"insert_body_found":group_insert is not None,
     "loader_reference_methods":len(priority_loader_hits),"selection_callers":len(group_callers),
     "equal_priority_verified":False,"player_selection_verified":False})
# Audit 47579080106 confirmed group insertion and the per-actor dispatcher.
# Pin both bodies and the exact literal slots before tracing their callers.
assert group_insert and group_insert["sha256"]=="aab032a8603d8c4deeac94ff6f3658838c70cd8d8ac0579a367699292e6519f7"
for instruction in ("0x3470a90: cmp w21, w0","0x3470a94: b.ge #0x3470aa4",
                    "0x3470aa4: b.le #0x3470acc","0x3470ab4: stp wzr, w8, [x20, #0x18]",
                    "0x3470b08: str x19, [x0, #0x20]!"):
    assert instruction in group_insert["instructions"],instruction
actor_route=body(0x346e754)
assert actor_route and actor_route["sha256"]=="c697d50ca5efcff0b5f351df39deb29925df1fec7c3be69196bf456c39426702"
assert any(c["pc"]=="0x346e850" and c["target"]=="0x346ea3c" for c in actor_route["calls"])
assert priority_literals=={0x4213638:"Priority"}
assert 0x40b82b8 in priority_slots
emit("PRIORITY_GROUP_VERIFIED",{"offset":"0x34","lower":"reject",
     "higher":"clear_and_append","equal":"append","player_winner_verified":False})
# Previous class-restricted literal search returned zero hits. Scan the
# executable instructions for only the two exact slots, together with the
# incoming branches to the known per-actor dispatcher. No general traversal.
route_targets={0x346e754,0x333d1bc}
route_inbound=defaultdict(list)
literal_sites=defaultdict(set)
for off,va,length in segments:
    data=memoryview(elf)[off:off+length-length%4]
    for i,(word,) in enumerate(struct.iter_unpack("<I",data)):
        pc=va+i*4
        if word&0x7c000000==0x14000000:
            imm=word&0x03ffffff
            if imm&0x02000000:imm-=0x04000000
            target=pc+imm*4
            if target in route_targets:
                k=bisect.bisect_right(starts,pc)-1
                if k>=0:route_inbound[target].append({"pc":hex(pc),"owner":hex(starts[k]),"metadata":methods[starts[k]]})
        if word&0x9f000000!=0x90000000:continue
        imm=((word>>5)&0x7ffff)<<2 | ((word>>29)&3)
        if imm&0x100000:imm-=0x200000
        page=(pc&~0xfff)+(imm<<12)
        if page not in priority_pages:continue
        reg=word&31
        for j in range(i+1,min(i+33,len(data)//4)):
            op=struct.unpack_from("<I",data,j*4)[0]
            if (op>>5)&31!=reg:continue
            if op&0xffc00000==0xf9400000:
                slot=page+((op>>10)&0xfff)*8
            elif op&0xffc00000==0x91000000:
                slot=page+((op>>10)&0xfff)
            else:continue
            if slot not in priority_slots:continue
            site=va+j*4
            k=bisect.bisect_right(starts,site)-1
            if k>=0:literal_sites[starts[k]].add((site,slot))
for target in sorted(route_targets):
    emit("PRIORITY_ACTOR_ROUTE_INBOUND",{"target":hex(target),"count":len(route_inbound[target]),
         "sites":route_inbound[target][:24]})
route_callers=sorted({int(site["owner"],16) for sites in route_inbound.values() for site in sites})
for addr in route_callers[:6]:
    record=body(addr)
    if record:
        emit("PRIORITY_ACTOR_ROUTE_CALLER",record)
# Only methods with literal references are candidates. Keep all names
# within the output cap, and emit the bounded windows nearest those references.
ranked_literal=sorted(literal_sites,key=lambda a:(
    not any(cls.split(".")[0] in loader_owners for cls,_ in methods[a]),a))
emit("PRIORITY_GLOBAL_LITERAL_XREF",{"method_count":len(ranked_literal),
     "rows":[{"address":hex(a),"metadata":methods[a],
          "sites":[{"pc":hex(pc),"slot":hex(slot)} for pc,slot in sorted(literal_sites[a])[:12]]}
          for a in ranked_literal[:48]]})
for addr in ranked_literal[:12]:
    k=bisect.bisect_right(starts,addr)
    if k==len(starts):continue
    stop=starts[k]
    windows=[]
    for pc,slot in sorted(literal_sites[addr])[:4]:
        lo=max(addr,pc-32);hi=min(stop,pc+224)
        raw=region(lo,hi-lo)
        if raw:
            windows.append({"pc":hex(pc),"slot":hex(slot),
                 "instructions":[f"{op.address:#x}: {op.mnemonic} {op.op_str}" for op in cs.disasm(raw,lo)]})
    emit("PRIORITY_GLOBAL_LITERAL_BODY",{"address":hex(addr),"metadata":methods[addr],"windows":windows})
emit("PRIORITY_ACTOR_ROUTE_SCOPE",{"caller_count":len(route_callers),
     "literal_method_count":len(ranked_literal),"field_is_xml_priority_verified":False,
     "player_selection_verified":False})
# Audit 47579459399 identified the move XML loader (not the move class)
# and two paths storing its Priority attribute into ObscuredInt +0x34.
assert resolve_literal(0x40b82b8)["value"]=="Priority"
for address,expected in [(0x33475a8,[
    "adrp x8, #0x40b8000","ldr x8, [x8, #0x2b8]","ldr x1, [x8]",
    "mov x2, xzr","bl #0x38b7e4c","mov w1, wzr","mov x2, xzr",
    "bl #0x3036500","mov x1, xzr","bl #0x1b73d0c",
    "stur x0, [x27, #0x34]","stur x1, [x27, #0x3c]"]),
    (0x3347b1c,["adrp x8, #0x40b8000","ldr x8, [x8, #0x2b8]","ldr x1, [x8]",
    "mov x2, xzr","bl #0x38b7e4c","ldr x29, [sp, #0x18]","mov w1, wzr","mov x2, xzr",
    "bl #0x3036500","mov x1, xzr","bl #0x1b73d0c",
    "stur x0, [x27, #0x34]","stur x1, [x27, #0x3c]"])]:
    raw=region(address,4*len(expected))
    actual=[f"{op.mnemonic} {op.op_str}" for op in cs.disasm(raw,address)]
    assert actual==expected,(hex(address),actual)
    emit("PRIORITY_XML_STORE",{"address":hex(address),"sha256":sha(raw),
         "instructions":actual,"offset":"0x34"})
emit("PRIORITY_FIELD_VERIFIED",{"loader":"0x3346df8","literal":"Priority",
     "offset":"0x34","group_insert":"0x34709d0","field_is_xml_priority_verified":True,
     "player_selection_verified":False})
# The actor dispatcher has a list producer at 0x346e20c. Examine that
# method and its direct controller/actor callees, not the full call graph.
dispatch=body(0x346dde0)
assert dispatch and dispatch["sha256"]=="e882cf663762fea281f87b4552d438d395f0647853d7296e17f407193ec8f3fc"
producer=body(0x346e20c)
if producer:
    emit("PRIORITY_LIST_PRODUCER",producer)
    producer_targets=sorted({int(c["target"],16) for c in producer["calls"]
        if any(cls.split(".")[0] in {"GDLFKAADEPJ","HPDIKFPFIEI","IADCIOMJMEI"} for cls,_ in c["metadata"])})
    for addr in producer_targets[:8]:
        record=body(addr)
        if record:emit("PRIORITY_LIST_PRODUCER_EDGE",record)
# Resolve candidate fields including the flags used at 0x346eb54/0x346eb64.
# Capture the exact nested declaration and relevant controller fields.
for name in ("GDLFKAADEPJ.HDCCPDEPJFP","GDLFKAADEPJ"):
    match=re.search(r"(?m)^[^\n;]*\b(?:class|struct)\s+"+re.escape(name)+r"(?=\s|:)[^\n]*\n\{",dump)
    if match:
        end=dump.find("\n}",match.end())
        if end>=0:
            declaration=dump[match.start():end+2]
            fields=[line.strip() for line in declaration.splitlines() if re.search(r"// 0x[0-9A-Fa-f]+$",line)]
            emit("PRIORITY_CANDIDATE_FIELDS",{"name":name,"fields":fields[:100]})
emit("PRIORITY_PRODUCER_SCOPE",{"producer_found":producer is not None,
     "field_is_xml_priority_verified":True,"player_selection_verified":False})
# Verified candidate construction at 0x346c978, audit 47579651869.
# Preserve the numeric enum/flag evidence without giving the obfuscated
# fields invented gameplay meanings.
admission=body(0x346c978)
assert admission and admission["sha256"]=="f86c8d9e40ac9a3ecada54c6c3d94d93b802a3bf30bcffb80878c480f62b2c14"
for instruction in ("0x346cd74: str w8, [x29, #0x18]",
                    "0x346cd78: ldr w8, [x23, #0x2c]",
                    "0x346cd7c: cmp w8, #6",
                    "0x346cd80: str w8, [x29, #0x24]",
                    "0x346cd84: cset w8, eq",
                    "0x346cd88: strb w8, [x29, #0x1c]",
                    "0x346cd8c: ldrb w8, [x23, #0x28]",
                    "0x346cd90: str x28, [x0, #0x28]!",
                    "0x346cd98: sturb w8, [x0, #-0xb]"):
    assert instruction in admission["instructions"],instruction
for instruction in ("0x346eb54: ldrb w8, [x27, #0x1d]",
                    "0x346eb64: ldrb w8, [x8, #0x9d]",
                    "0x346ebd4: ldrb w8, [x8, #0x9d]",
                    "0x346ebe0: csel x2, x25, x24, eq",
                    "0x346ebe4: bl #0x34709d0",
                    "0x346ece4: ldrb w2, [x22, #0x1c]"):
    assert instruction in route["instructions"],instruction
emit("PRIORITY_CANDIDATE_FLAG_EVIDENCE",{
    "candidate_0x1c":"event_0x2c == 6","candidate_0x1d":"event_0x28",
    "candidate_0x24":"event_0x2c","movement_0x9d":"partitions maximum priority groups",
    "player_selection_verified":False})
# Resolve the exact event enum, descriptor classes and candidate gate
# helpers. Output field declarations and selected constructors only.
for name in ("BILJGPLODGO.JKIPNAFFIHH","BILJGPLODGO","JOEGNGPGMGD","HEJIMFJIGDE",
             "IADCIOMJMEI"):
    match=re.search(r"(?m)^[^\n;]*\b(?:class|struct|enum)\s+"+re.escape(name)+r"(?=\s|:)[^\n]*\n\{",dump)
    if not match:continue
    end=dump.find("\n}",match.end())
    if end<0:continue
    declaration=dump[match.start():end+2]
    fields=[line.strip() for line in declaration.splitlines() if
            re.search(r"// 0x[0-9A-Fa-f]+$",line) or " const " in line]
    emit("PRIORITY_EVENT_FIELDS",{"name":name,"fields":fields[:100]})
for addr in (0x346cea4,0x346d00c,0x346d0b8,0x346d0fc,0x33eebc8,0x339d32c):
    record=body(addr)
    if record:emit("PRIORITY_ADMISSION_HELPER",record)
# Identify accesses to the movement flag +0x9d in the exact XML loader.
# Map nearby metadata literal slots to their real attribute names.
loader_start=0x3346df8
loader_end=starts[bisect.bisect_right(starts,loader_start)]
loader_raw=region(loader_start,loader_end-loader_start)
assert loader_raw is not None
loader_ops=list(cs.disasm(loader_raw,loader_start))
flag_sites=[]
for i,op in enumerate(loader_ops):
    if op.mnemonic not in {"strb","sturb"} or not re.search(r", \[x[0-9]+, #0x9d\]",op.op_str):continue
    excerpt=loader_ops[max(0,i-26):min(len(loader_ops),i+5)]
    literals=[]
    for j,item in enumerate(excerpt):
        if item.mnemonic!="adrp":continue
        parts=item.op_str.split(", ")
        if len(parts)!=2 or not parts[1].startswith("#0x"):continue
        reg,page=parts[0],int(parts[1][1:],16)
        for follow in excerpt[j+1:j+9]:
            match=re.fullmatch(r"x[0-9]+, \["+re.escape(reg)+r"(?:, #(0x[0-9a-f]+|[0-9]+))?\]",follow.op_str)
            if follow.mnemonic!="ldr" or not match:continue
            slot=page+int(match.group(1) or "0",0)
            value=resolve_literal(slot)["value"]
            if value is not None:
                literals.append({"pc":hex(follow.address),"slot":hex(slot),"value":value})
    flag_sites.append(hex(op.address))
    if len(flag_sites)<=8:
        emit("PRIORITY_MOVEMENT_FLAG_XML_STORE",{"pc":hex(op.address),"literals":literals[:20],
             "instructions":[f"{x.address:#x}: {x.mnemonic} {x.op_str}" for x in excerpt]})
emit("PRIORITY_FLAG_SCOPE",{"movement_flag_store_count":len(flag_sites),
     "event_enum_6_verified":False,"event_boolean_meaning_verified":False,
     "player_selection_verified":False})
# Trace the event flag from the candidate's actual consumer back to
# event producers. Offsets alone do not identify the receiver's type.
# Limit scans to the event class and methods explicitly mentioning it.
for instruction in ("0x346eb44: tbz w22, #0, #0x346eb50",
                    "0x346eb58: cbz w8, #0x346ebcc",
                    "0x346eb68: cbnz w8, #0x346ebcc",
                    "0x346eba4: str x27, [x0, #0x20]!",
                    "0x346ebb0: b #0x346ebcc",
                    "0x346ec80: cmp w8, #1",
                    "0x346ec84: b.lt #0x346eccc",
                    "0x346ecbc: str x22, [x0, #0x20]!",
                    "0x346ed34: b #0x346f4a0"):
    assert instruction in route["instructions"],instruction
emit("PRIORITY_ADDITIONAL_LIST_EVIDENCE",{
    "initial_pass":"event flag true and NoAnimation false",
    "also_enters_maximum_group":True,
    "additional_list_has_no_priority_filter":True,
    "append_selected_animated_if_present":True,
    "next_handler":"0x346f4a0",
    "flag_meaning_verified":False,"player_selection_verified":False})
event_methods={addr for addr,entries in methods.items() if any(
    cls.split(".")[0]=="JOEGNGPGMGD" or
    re.search(r"\bJOEGNGPGMGD\b",signature) for cls,signature in entries)}
event_roots={addr for addr in event_methods if any(
    cls.split(".")[0]=="JOEGNGPGMGD" for cls,_ in methods[addr])}
event_callers=defaultdict(list)
event_scan_count=0
event_write_count=0
# Scan direct constructor callers across the actor/controller family.
# Report offset writes as candidates, never as proven typed stores.
for j,addr in enumerate(starts[:-1]):
    if addr not in event_methods and not any(
        cls.split(".")[0] in {"GDLFKAADEPJ","HPDIKFPFIEI"} for cls,_ in methods[addr]):continue
    size=starts[j+1]-addr
    if not 0<size<=16384 or size%4:continue
    raw=region(addr,size)
    if raw is None:continue
    event_scan_count+=1
    ops=list(cs.disasm(raw,addr))
    refs=[]
    for i,op in enumerate(ops):
        if op.mnemonic in ("b","bl") and op.op_str.startswith("#0x"):
            target=int(op.op_str[1:],16)
            if target in event_roots:
                event_callers[target].append((addr,op.address))
                refs.append(i)
    if addr not in event_methods and not refs:continue
    stores=[]
    for i,op in enumerate(ops):
        if op.mnemonic in ("strb","sturb","strh","sturh","str","stur","stp") and re.search(
            r"\[x[0-9]+, #0x(?:28|2c)\](?:!|$)",op.op_str):
            stores.append(i)
    if stores:
        event_write_count+=len(stores)
    if addr in event_roots or stores or refs:
        windows=[]
        for i in sorted(set(stores+refs))[:12]:
            windows.append({"pc":hex(ops[i].address),"instructions":[
                f"{o.address:#x}: {o.mnemonic} {o.op_str}" for o in ops[max(0,i-8):i+6]]})
        emit("PRIORITY_EVENT_FLAG_TRACE",{"address":hex(addr),"metadata":methods[addr],
             "event_class_method":addr in event_roots,"store_count":len(stores),
             "direct_event_calls":len(refs),"windows":windows})
for target in sorted(event_roots):
    sites=event_callers[target]
    emit("PRIORITY_EVENT_CONSTRUCTOR_INBOUND",{"target":hex(target),"metadata":methods[target],
         "count":len(sites),"sites":[{"owner":hex(a),"pc":hex(pc),"metadata":methods[a]}
                                      for a,pc in sites[:20]]})
emit("PRIORITY_EVENT_TRACE_SCOPE",{"methods_scanned":event_scan_count,
     "event_signature_methods":len(event_methods),"event_class_methods":len(event_roots),
     "offset_store_candidates":event_write_count,"receiver_type_verified":False,
     "event_lifecycle_verified":False,"player_selection_verified":False})
# The previous audit found the event producer by its direct constructor
# call. Read its entire body, including negative-offset stores through
# adjusted pointers that a literal +0x28 search cannot detect.
for addr in (0x346d1bc,0x3498200):
    record=body(addr)
    assert record,hex(addr)
    emit("PRIORITY_EVENT_PRODUCER_BODY",record)
# Find exact direct calls to the event producer, including tail calls.
# Restrict the search to this single target; do not infer indirect edges.
event_producer_target=0x346d1bc
event_producer_sites=[]
for j,addr in enumerate(starts[:-1]):
    size=starts[j+1]-addr
    if not 0<size<=131072 or size%4:continue
    raw=region(addr,size)
    if raw is None:continue
    for i,(word,) in enumerate(struct.iter_unpack("<I",raw)):
        if word&0x7c000000!=0x14000000:continue
        imm=word&0x03ffffff
        if imm&0x02000000:imm-=0x04000000
        pc=addr+i*4
        if pc+imm*4!=event_producer_target:continue
        event_producer_sites.append((addr,pc))
        if len(event_producer_sites)<=40:
            lo=max(addr,pc-64)
            hi=min(addr+size,pc+12)
            emit("PRIORITY_EVENT_PRODUCER_CALLER",{"owner":hex(addr),"pc":hex(pc),
                 "metadata":methods[addr],"instructions":[
                     f"{op.address:#x}: {op.mnemonic} {op.op_str}"
                     for op in cs.disasm(raw[lo-addr:hi-addr],lo)]})
emit("PRIORITY_EVENT_PRODUCER_SCOPE",{"direct_sites":len(event_producer_sites),
     "indirect_sites_resolved":False,"event_lifecycle_verified":False})
# Pin the additional-handler compaction and selector index semantics.
extra_handler=body(0x346f4a0)
dependency_test=body(0x33f3068)
extra_index=body(0x346fab4)
assert extra_handler and extra_handler["sha256"]=="e13f775f3aaa78dd33885ad778f4bd09715e282e65ea50272149aa6b7e7100f1"
assert dependency_test and dependency_test["sha256"]=="da78c88cfe9b189467107873add58b50666c9c49c1bc0cb92f3b53a8244b3ac9"
assert extra_index and extra_index["sha256"]=="ba93d88352a1c33ea45d09c67640e79660ac0cd5713038412d8bca65ce12174d"
for instruction in ("0x346f5d0: ldr x25, [x8, #0x160]",
                    "0x346f618: bl #0x33f3068",
                    "0x346f61c: tbnz w0, #0, #0x346f5f0",
                    "0x346f65c: bl #0x26636a4",
                    "0x346f660: add w22, w22, #1",
                    "0x346f6e4: bl #0x1e9d26c",
                    "0x346f7b8: bl #0x33ee010",
                    "0x346f818: bl #0x346fab4",
                    "0x346f81c: cbz x0, #0x346f9b8",
                    "0x346f8c0: bl #0x330c0f4",
                    "0x346f9a8: mov w3, #1",
                    "0x346f9b4: bl #0x346ea3c"):
    assert instruction in extra_handler["instructions"],instruction
for instruction in ("0x33f30d4: cmp x0, x19",
                    "0x33f30d8: b.eq #0x33f30ec",
                    "0x33f30f8: cset w0, ge"):
    assert instruction in dependency_test["instructions"],instruction
for instruction in ("0x346fc68: bl #0x302b188",
                    "0x346fc74: tbnz w1, #0x1f, #0x346fc9c",
                    "0x346fc7c: b.ge #0x346fc9c",
                    "0x346fc90: bl #0x2663650"):
    assert instruction in extra_index["instructions"],instruction
emit("PRIORITY_ADDITIONAL_HANDLER_VERIFIED",{
    "dependency_field":"0x160","dependency_membership":"pointer identity",
    "dependency_compaction":"in-place stable prefix, then truncate",
    "conditions_rechecked":True,"selector_index":"signed, bounds checked",
    "selector":"0x302b188","second_pass":True,
    "player_selection_verified":False})
# Event producer: the adjusted receiver x22 is event +0x18,
# so strb [x22,+0x10] writes event +0x28.
event_producer=body(0x346d1bc)
assert event_producer and event_producer["sha256"]=="bfca5a71d8a88e2276bc6783d2f077080f42e33cd1813e307eded535a5a6f6f5"
for instruction in ("0x346d1dc: mov w22, w3",
                    "0x346d288: and w23, w22, #1",
                    "0x346d28c: mov x22, x19",
                    "0x346d290: str x1, [x22, #0x18]!",
                    "0x346d29c: cmp w21, #0xd",
                    "0x346d2a0: strb w23, [x22, #0x10]",
                    "0x346d2a8: ldr x0, [x20, #0x38]",
                    "0x346d2b4: ldr x0, [x20, #0x30]"):
    assert instruction in event_producer["instructions"],instruction
event_paths=((0x346d1ac,2,False),(0x346d340,2,True),
             (0x346ea0c,14,False),(0x346ea1c,12,False),
             (0x346ea2c,13,False),(0x3470578,11,False),
             (0x34707e4,10,False),(0x3470b90,3,False),
             (0x3470bb8,9,False))
for addr,code,flag in event_paths:
    record=body(addr)
    assert record,hex(addr)
    assert any(op.endswith(f"mov w1, #{code:#x}") or op.endswith(f"mov w1, #{code}") for op in record["instructions"]),hex(addr)
    assert any(op.endswith("mov w3, #1" if flag else "mov w3, wzr") for op in record["instructions"]),hex(addr)
    assert any(c["target"]=="0x346d1bc" for c in record["calls"]),hex(addr)
emit("PRIORITY_EVENT_FLAG_SOURCE_VERIFIED",{
    "event_0x28":"producer boolean argument w3 & 1",
    "key_pressed_false":"0x346d1ac","key_pressed_true":"0x346d340",
    "interval_end_queue":"controller +0x38","other_event_queue":"controller +0x30",
    "direct_paths":[{"address":hex(a),"code":c,"flag":f} for a,c,f in event_paths],
    "player_path_verified":False,"event_lifecycle_verified":False})
# Weight selection structure, without assuming the RNG implementation
# or the source of the individual scoring rules.
weighted=body(0x3579c2c)
score=body(0x3578910)
assert weighted and weighted["sha256"]=="38e1eb30a86737516c16a7c14c0043935242fc190f026bd596c41087ef5a9d38"
assert score and score["sha256"]=="1cbd087025c8a567bd7ec4b3936a4487635765a07704d6bb09d0891a7d52df71"
for instruction in ("0x3579cd4: fadd s8, s8, s0",
                    "0x3579cec: b.le #0x3579d78",
                    "0x3579d10: bl #0x1d0f8d8",
                    "0x3579d54: bl #0x3578910",
                    "0x3579d58: fsub s8, s8, s0",
                    "0x3579d60: b.mi #0x3579d7c",
                    "0x3579d78: mov w23, #-1"):
    assert instruction in weighted["instructions"],instruction
for addr in (0x1d0f8d8,0x2ffb6d8,0x346d340):
    record=body(addr)
    if record:emit("PRIORITY_SCORE_OR_EVENT_CALLEE",record)
emit("PRIORITY_SCORE_DEFAULT_LITERAL",resolve_literal(0x408b3c0))
emit("PRIORITY_WEIGHTED_SELECTION_VERIFIED",{
    "weight_function":"0x3578910","draw_function":"0x1d0f8d8",
    "accumulator":"f32","selection":"strictly negative remainder",
    "no_selection":-1,"rng_semantics_verified":False,
    "player_selection_verified":False})
# Verify the first matching score rule and the actual empty-string
# default literal (audit 47581526360). Do not combine rule weights.
assert resolve_literal(0x408b3c0)["value"]==""
for instruction in ("0x35789e8: ldr x21, [x25, #0x10]",
                    "0x35789f8: bl #0x2d0db3c",
                    "0x35789fc: tbnz w0, #0, #0x3578a24",
                    "0x3578a10: bl #0x33f2be0",
                    "0x3578a14: tbz w0, #0, #0x35789d0",
                    "0x3578a1c: fmov s8, wzr",
                    "0x3578a28: ldr x0, [x25, #0x18]",
                    "0x3578a30: ldr x2, [x20, #0x68]",
                    "0x3578a3c: bl #0x2ffb6d8"):
    assert instruction in score["instructions"],instruction
emit("PRIORITY_SCORE_RULE_ORDER",{"default_literal":"",
     "rule_selection":"first empty or matching tag","no_match":0.0,
     "evaluation":"0x2ffb6d8","player_selection_verified":False})
# Follow the direct RNG forwarding edge. Keep state/seed provenance
# separate from the already proven weighted index traversal.
rng_wrapper=body(0x1d0f8d8)
assert rng_wrapper and rng_wrapper["sha256"]=="834d7af83c808993f93d84b80e1eebf3bf3016da62f845db83924dd0ee919890"
assert any(c["target"]=="0x1d27044" for c in rng_wrapper["calls"])
for addr in (0x1d27044,0x33f2be0,0x2ffbc18,0x2ffbd9c,0x2ffb12c,0x2ffb23c,0x346d340,0x346e49c):
    record=body(addr)
    if record:emit("PRIORITY_SCORE_RNG_NEXT",record)
# Exact alternate KeyPressed registration sites, including the
# method-pointer slots in metadata used to create delegates.
alternate=body(0x346d340)
assert alternate and alternate["sha256"]=="f51b9abffb5ea075d579f4a7075a337a0599aef51a569d95efc0b9af25ece3eb"
for instruction in ("0x346d3b4: bl #0x346d1bc",
                    "0x346d3b8: ldr x0, [x19, #0x18]",
                    "0x346d3f8: ldr w0, [x19, #0x10]",
                    "0x346d400: bl #0x1b73d0c",
                    "0x346d408: add x8, x22, #0x1a4",
                    "0x346d40c: stp x0, x1, [x8]"):
    assert instruction in alternate["instructions"],instruction
emit("PRIORITY_ALTERNATE_KEY_SIDE_EFFECT",{
    "actor_list":"controller +0x18","source":"controller +0x10",
    "destination":"actor +0x1a4","type":"ObscuredInt",
    "player_path_verified":False})
# Queue phase sequence, not a claim that events are sorted by enum.
for instruction in ("0x346deec: bl #0x346e20c",
                    "0x346def0: ldr x0, [x19, #0x30]",
                    "0x346df70: bl #0x346e49c",
                    "0x346dfc4: ldr x8, [x19, #0x30]",
                    "0x346dfd8: stp wzr, w9, [x8, #0x18]",
                    "0x346e09c: bl #0x346e20c",
                    "0x346e0ac: bl #0x346e754",
                    "0x346e0cc: bl #0x346e754",
                    "0x346e0d0: ldr x1, [x19, #0x38]",
                    "0x346e0e4: ldr x0, [x19, #0x30]",
                    "0x346e0f0: bl #0x2663b2c",
                    "0x346e108: stp wzr, w9, [x8, #0x18]"):
    assert instruction in dispatch["instructions"],instruction
emit("PRIORITY_EVENT_QUEUE_PHASES",{"initial_candidate_list":"0x40",
     "notify_main_queue":True,"clear_main_before_dispatch":True,
     "conditional_secondary_list":"0x48","dispatch_order":["0x40","0x48"],
     "final_transfer":"0x38 -> 0x30","transfer_call":"0x2663b2c",
     "event_enum_sort_verified":False,"player_path_verified":False})
# Pin decoded score arithmetic and the RNG scaling operation.
for addr,expected,instructions in (
    (0x1d27044,"f4e2d90327f79eb442e06fe9ae3299429badc902532f093cdf3a9122b47efe05",
     ("0x1d27050: bl #0x1d26f34","0x1d27058: fmul s0, s0, s8")),
    (0x2ffb6d8,"42648546347c72227c40c2122c71140f5c99708edc3db6a8e67271a1531c6bff",
     ("0x2ffb94c: fmul s1, s1, s2","0x2ffb968: fsub s7, s3, s7",
      "0x2ffb974: fadd s1, s1, s2","0x2ffb978: fsub s3, s3, s16",
      "0x2ffb984: fadd s1, s1, s3","0x2ffb9bc: fadd s10, s1, s0",
      "0x2ffbaa8: fadd s10, s10, s0","0x2ffbad8: fadd s8, s8, s0",
      "0x2ffbb18: fadd s8, s8, s0","0x2ffbb1c: ldr w8, [x19, #0x13c]",
      "0x2ffbb38: bl #0x2ffb12c","0x2ffbb48: bl #0x2ffb23c")),
    (0x2ffb23c,"bbd34233e993eb1099406b57046bb64f5582d94adec5aa3746529f465d6cf618",
     ("0x2ffb2c0: fneg s1, s8","0x2ffb2c8: fmin s1, s1, s2",
      "0x2ffb330: fmin s1, s8, s1","0x2ffb334: fsub s0, s10, s0",
      "0x2ffb338: fmul s0, s1, s0","0x2ffb33c: fadd s0, s9, s0")),
    (0x2ffb12c,"e4bc5fa8f2d7881c28869fcc1bc5082d466cb7df961077c94b0135858da9fd87",
     ("0x2ffb214: fneg s0, s8","0x2ffb218: bl #0x3e1f1b0",
      "0x2ffb21c: fsub s1, s10, s11","0x2ffb220: fmul s0, s0, s1",
      "0x2ffb224: fadd s0, s9, s0"))):
    record=body(addr)
    assert record and record["sha256"]==expected,hex(addr)
    for instruction in instructions:
        assert instruction in record["instructions"],instruction
emit("PRIORITY_SCORE_ARITHMETIC",{
    "base_features":["0x10","0x14","1-0x18","1-0x1c","0x20","0x28","0x24","0x30","0x34","0x38"],
    "coefficient_offsets":["0x24","0x38","0x4c","0x60","0x74","0x88","0x9c","0xb0","0xc4","0xd8"],
    "bias":"0x114","mode":"0x13c","mode1":"bounded piecewise linear",
    "mode0_unresolved_call":"0x3e1f1b0","rng_scale":"0x1d27044",
    "player_selection_verified":False})
for addr in (0x1d26f34,0x33f23d4,0x3e1f1b0):
    record=body(addr)
    if record:emit("PRIORITY_SCORE_RNG_DEEP",record)
# Identify original field names for the score coefficients and RNG state.
for name in ("AANMPJMFOJN","KNCKHFCIABM","GCIIPDNLCOL","EAGDEBBPMII"):
    match=re.search(r"(?m)^[^\n;]*\b(?:class|struct)\s+"+re.escape(name)+r"(?=\s|:)[^\n]*\n\{",dump)
    if not match:continue
    end=dump.find("\n}",match.end())
    if end<0:continue
    fields=[line.strip() for line in dump[match.start():end+2].splitlines()
            if re.search(r"// 0x[0-9A-Fa-f]+$",line)]
    emit("PRIORITY_SCORE_RNG_FIELDS",{"name":name,"fields":fields[:100]})
# Pin the two-word random fraction and the original name/alias
# predicate and pointer-identity score correction.
for addr,expected,instructions in (
    (0x1d26f34,"537be98f35c43926ae4b41fa1c6c68cd4cf5acf01146322fc51a6d0a80e295a1",
     ("0x1d26f50: bl #0x1cc2744","0x1d26f5c: bl #0x1cc2714",
      "0x1d26f74: bl #0x1cc2744","0x1d26f80: bl #0x1cc2714",
      "0x1d26f8c: bl #0x1cc2714","0x1d26fa8: fdiv s0, s0, s1",
      "0x1d26fac: fdiv s1, s2, s3","0x1d26fb4: fdiv s1, s1, s2",
      "0x1d26fb8: fadd s0, s0, s1")),
    (0x33f2be0,"18c3e3ea2a239fea80dc82eadb36f87aae53908c183364dc9876274521979453",
     ("0x33f2bec: ldr x0, [x0, #0x68]","0x33f2bf8: bl #0x2d0db3c",
      "0x33f2c20: b #0x33f23d4")),
    (0x33f23d4,"1717bdf009950bc475018bb6076e1b15dabf391fa64d887de3b0abc7692c05a0",
     ("0x33f2414: ldr x0, [x20, #0x168]","0x33f2448: bl #0x2d0db3c",
      "0x33f246c: cset w0, lt")),
    (0x2ffbd9c,"23c7a1c499603ceaf040e0dd89151658d38f1ef74601522b7a21209cefd0a35a",
     ("0x2ffbe4c: cmp x19, x9","0x2ffbe50: b.ne #0x2ffbe30",
      "0x2ffbe54: ldr s8, [x8, #0x18]","0x2ffbe5c: fmov s8, wzr"))):
    record=body(addr)
    assert record and record["sha256"]==expected,hex(addr)
    for instruction in instructions:
        assert instruction in record["instructions"],instruction
emit("PRIORITY_SCORE_RNG_FRACTION",{
    "word_source":"0x1cc2744","denominator_source":"0x1cc2714",
    "formula":"f32(a)/f32(d1)+(f32(b)/f32(d2))/f32(d3)",
    "state_algorithm_verified":False})
emit("PRIORITY_SCORE_MATCH_CORRECTION",{
    "name_offset":"0x68","alias_list":"0x168","match":"exact string equality",
    "correction":"first matching movement pointer, otherwise zero"})
for addr in (0x1cc2744,0x1cc2714,0x3010d5c,0x333e794):
    record=body(addr)
    if record:emit("PRIORITY_RNG_STATE_OR_SCORE_CALLEE",record)
# Resolve the exact imported unary function through its PLT GOT slot.
# AArch64 PLT uses ADRP x16 followed by LDR x17,[x16,#offset].
plt_addr=0x3e1f1b0
plt_raw=region(plt_addr,16)
if plt_raw:
    ops=list(cs.disasm(plt_raw,plt_addr))
    slot=None
    page=None
    for op in ops:
        if op.mnemonic=="adrp" and op.op_str.startswith("x16, #0x"):
            page=int(op.op_str.split("#")[1],16)
        m=re.fullmatch(r"x17, \[x16(?:, #(0x[0-9a-f]+|[0-9]+))?\]",op.op_str)
        if op.mnemonic=="ldr" and m and page is not None:
            slot=page+int(m.group(1) or "0",0)
    symbols=[]
    sections=[struct.unpack_from("<IIQQQQIIQQ",elf,shoff+i*shentsize) for i in range(shnum)]
    if slot is not None:
        for section in sections:
            _,kind,_,_,off,size,link,_,_,entsize=section
            if kind!=4 or entsize!=24 or link>=len(sections):continue
            for target,info,addend in struct.iter_unpack("<QQq",elf[off:off+size]):
                if target!=slot:continue
                symtab=sections[link]
                index=info>>32
                if symtab[9]!=24 or index>=symtab[5]//24 or symtab[6]>=len(sections):continue
                name_off=struct.unpack_from("<I",elf,symtab[4]+24*index)[0]
                strings=sections[symtab[6]]
                if name_off>=strings[5]:continue
                start=strings[4]+name_off
                end=elf.find(b"\0",start,strings[4]+strings[5])
                if end>=0:symbols.append({"name":elf[start:end].decode("utf-8","replace"),
                    "relocation_type":info&0xffffffff})
    emit("PRIORITY_MODE_ZERO_IMPORT",{"address":hex(plt_addr),
         "slot":hex(slot) if slot is not None else None,"symbols":symbols,
         "instructions":[f"{op.address:#x}: {op.mnemonic} {op.op_str}" for op in ops]})
# Audit 47582198992 resolved the actual integer recurrence and exp2f.
lcg=body(0x1cc2744)
denom=body(0x1cc2714)
assert lcg and lcg["sha256"]=="0e7677cabf5125d69e8080ab82f014c50dacc1b8e0ede71d04c453170727518b"
assert denom and denom["sha256"]=="3944a7010775be24d66d05742ee2ab34d58c8724c68dc74168d7e22a13d106c4"
for instruction in ("0x1cc2744: ldr w8, [x0, #0x10]",
                    "0x1cc2748: mov w9, #0x4e6d",
                    "0x1cc274c: movk w9, #0x41c6, lsl #16",
                    "0x1cc2750: mov w10, #0x3039",
                    "0x1cc2754: madd w8, w8, w9, w10",
                    "0x1cc2758: and w8, w8, #0x7fffffff",
                    "0x1cc275c: str w8, [x0, #0x10]"):
    assert instruction in lcg["instructions"],instruction
assert "0x1cc2714: mov w0, #-0x80000000" in denom["instructions"]
assert any(symbol["name"]=="exp2f" for symbol in symbols)
emit("PRIORITY_RNG_LCG_VERIFIED",{"multiplier":1103515245,
    "increment":12345,"mask":2147483647,"denominator":2147483648,
    "state_offset":"0x10","mode_zero_import":"exp2f",
    "seed_verified":False,"player_selection_verified":False})
# Bounded constructor/seed search: only the actual RNG classes.
rng_classes={"GBKACKOEGLB","GCIIPDNLCOL","EAGDEBBPMII"}
rng_seed_targets=set()
for addr,meta in methods.items():
    if not any(owner in rng_classes for owner,signature in meta):continue
    record=body(addr)
    if not record:continue
    if len(record["instructions"])<=240:
        emit("PRIORITY_RNG_CLASS_BODY",record)
    if any(owner in rng_classes and
           (".ctor(" in signature or ".cctor(" in signature or
            re.search(r"\((?:u?int|long)\s",signature))
           for owner,signature in meta):
        rng_seed_targets.add(addr)
# Exact direct inbound branches for constructors/state setters and the
# alternate KeyPressed route. No indirect delegate target is inferred.
targets=rng_seed_targets|{0x346d340}
inbound_counts=defaultdict(int)
for j,addr in enumerate(starts[:-1]):
    size=starts[j+1]-addr
    if not 0<size<=131072 or size%4:continue
    raw=region(addr,size)
    if raw is None:continue
    for i,(word,) in enumerate(struct.iter_unpack("<I",raw)):
        if word&0x7c000000!=0x14000000:continue
        imm=word&0x03ffffff
        if imm&0x02000000:imm-=0x04000000
        pc=addr+i*4
        target=pc+imm*4
        if target not in targets:continue
        inbound_counts[target]+=1
        if inbound_counts[target]>12:continue
        lo=max(addr,pc-48)
        hi=min(addr+size,pc+12)
        emit("PRIORITY_RNG_SEED_OR_KEY_CALLER",{"owner":hex(addr),
             "target":hex(target),"pc":hex(pc),"metadata":methods[addr],
             "instructions":[f"{op.address:#x}: {op.mnemonic} {op.op_str}"
                            for op in cs.disasm(raw[lo-addr:hi-addr],lo)]})
emit("PRIORITY_RNG_SEED_SCOPE",{"targets":[hex(a) for a in sorted(targets)],
     "direct_counts":{hex(a):inbound_counts[a] for a in sorted(targets)},
     "indirect_sites_resolved":False,"seed_verified":False})
# Seed lifecycle evidence from audit 47582494125.
for addr,expected,instructions in (
    (0x1cc2704,"e5a5a8e826ac6ea384adecd27063ac602a87edf9762c758256c8e97271f4b199",
     ("0x1cc2704: stp w1, w1, [x0, #0x10]",)),
    (0x1cc270c,"ca9be5891608b757b7bc8d84905b452237de4af4115e73ad7cd6348b92859bf1",
     ("0x1cc270c: ldr w0, [x0, #0x14]",)),
    (0x1d26e60,"b0b895a84757cde127c0567633f0d26e849d3727f7795999bab3091e3badf96b",
     ("0x1d26ec0: mov w1, wzr","0x1d26ecc: bl #0x1cc271c",
      "0x1d26ef4: bl #0x2e6693c","0x1d26f04: bl #0x2e64a20",
      "0x1d26f10: mov x1, x0","0x1d26f1c: bl #0x1cc2704")),
    (0x1d1068c,"63edf053a63ca0a180efe6fc21eb17166dc67d53e5a4dcda233bc59db554cd2c",
     ("0x1d106e4: bl #0x2e6693c","0x1d106f4: bl #0x2e64a20",
      "0x1d10720: mov w1, w19","0x1d10728: bl #0x1d27064")),
    (0x1d0f968,"08b7a096a2415392cd0187a8910d89be2582432a1af704b9397cab627d5e230a",
     ("0x1d0f9bc: bl #0x1d26e60","0x1d0f9cc: str x19, [x8]"))):
    record=body(addr)
    assert record and record["sha256"]==expected,hex(addr)
    for instruction in instructions:
        assert instruction in record["instructions"],instruction
emit("PRIORITY_RNG_SEED_VERIFIED",{"default_seed":"low32(DateTime.UtcNow.Ticks)",
    "current_state_offset":"0x10","saved_seed_offset":"0x14",
    "reseed_writes_both":True,"static_constructor":"0x1d0f968",
    "battle_seed_lifecycle_verified":False})
key_bridge=body(0x34f5778)
assert key_bridge
for instruction in ("0x34f577c: ldr x0, [x0, #0x1a0]",
                    "0x34f578c: b #0x346d340"):
    assert instruction in key_bridge["instructions"],instruction
# Inspect exact direct callers of the key bridge and time-based reset,
# and the known seed producers. Limit output by target.
trace_targets={0x34f5778,0x1d1068c}
trace_counts=defaultdict(int)
for j,addr in enumerate(starts[:-1]):
    size=starts[j+1]-addr
    if not 0<size<=131072 or size%4:continue
    raw=region(addr,size)
    if raw is None:continue
    for i,(word,) in enumerate(struct.iter_unpack("<I",raw)):
        if word&0x7c000000!=0x14000000:continue
        imm=word&0x03ffffff
        if imm&0x02000000:imm-=0x04000000
        pc=addr+i*4
        target=pc+imm*4
        if target not in trace_targets:continue
        trace_counts[target]+=1
        if trace_counts[target]>16:continue
        lo=max(addr,pc-64)
        hi=min(addr+size,pc+12)
        emit("PRIORITY_SEED_KEY_BRIDGE_CALLER",{"owner":hex(addr),"target":hex(target),
             "pc":hex(pc),"metadata":methods[addr],"instructions":[
             f"{op.address:#x}: {op.mnemonic} {op.op_str}"
             for op in cs.disasm(raw[lo-addr:hi-addr],lo)]})
# These routines were identified by direct seed edges; output only
# metadata calls and bounded seed windows rather than entire large bodies.
for addr in (0x311dc48,0x31ccf74,0x31f2570,0x31f37b4,0x33c289c,0x34f5778):
    record=body(addr)
    if record:
        emit("PRIORITY_SEED_KEY_OWNER",{"address":hex(addr),"metadata":methods[addr],
             "calls":record["calls"][:60]})
emit("PRIORITY_SEED_KEY_BRIDGE_SCOPE",{"direct_counts":{
    hex(a):trace_counts[a] for a in sorted(trace_targets)},
    "indirect_sites_resolved":False,"player_selection_verified":False})
# Audit 47582766423: original integer range and probability consumers.
for addr,expected,instructions in (
    (0x1d26fec,"d30852a0327b1532ebaaee7b7a2104854f6846424a60bca2c774902a3aa05bc3",
     ("0x1d26ff4: bl #0x1d26f34","0x1d26ff8: ucvtf s1, w19",
      "0x1d26ffc: fmul s0, s0, s1","0x1d27004: fcvtzu w9, s0")),
    (0x1d2715c,"ede75cc3226c14c2bc5df0bbdad5e151341e19714367dea8a604321d0b8f9b64",
     ("0x1d27168: sub w20, w2, w1","0x1d2716c: bl #0x1d26f34",
      "0x1d27170: ucvtf s1, w20","0x1d27174: fmul s0, s0, s1",
      "0x1d27184: csel w8, w8, w9, mi","0x1d27188: add w0, w8, w19")),
    (0x1d27018,"6f64274d69e81f6ccd2b62e9b673fc11b259b213c134a365b174621a51367b03",
     ("0x1d27028: bl #0x1d26f34","0x1d27030: fmul s0, s0, s8",
      "0x1d27034: fcmp s0, s9","0x1d27038: cset w0, mi")),
    (0x1d0fa60,"4e84dcdad287e80f655cbdb9e38330137c1dad739b5a2edfefa08012227f0a7c",
     ("0x1d0fa90: fcmp s9, s8","0x1d0fa94: b.le #0x1d0faa8",
      "0x1d0fa9c: mov w0, #1","0x1d0fae4: b #0x1d27018")),
    (0x1d27230,"8e097053a1d303fdb720d66f9709e18978ff4ef0ce9905d5eba99d23aec1cf61",
     ("0x1d2723c: fsub s9, s1, s0","0x1d27240: bl #0x1d26f34",
      "0x1d27248: fmul s0, s9, s0","0x1d2724c: fadd s0, s0, s8"))):
    record=body(addr)
    assert record and record["sha256"]==expected,hex(addr)
    for instruction in instructions:
        assert instruction in record["instructions"],instruction
emit("PRIORITY_RNG_RANGE_VERIFIED",{"uint_range":"wrapping delta, f32 scale, native conversion, wrapping add",
     "float_range":"min + (max-min)*fraction","chance":"strict less than",
     "global_chance_shortcut":"threshold > maximum","seed_consumption":"two words per fraction"})
# The alternate route's direct actor caller is now known; inspect the
# actor's branch conditions and only exact inbound calls to this method.
for addr in (0x33a72f8,0x31ccf74,0x311dc48):
    record=body(addr)
    if record:emit("PRIORITY_KEY_OR_RESEED_BODY",record)
actor_key=body(0x33a72f8)
assert actor_key and any(c["target"]=="0x34f5778" for c in actor_key["calls"])
actor_key_sites=[]
for j,addr in enumerate(starts[:-1]):
    size=starts[j+1]-addr
    if not 0<size<=131072 or size%4:continue
    raw=region(addr,size)
    if raw is None:continue
    for i,(word,) in enumerate(struct.iter_unpack("<I",raw)):
        if word&0x7c000000!=0x14000000:continue
        imm=word&0x03ffffff
        if imm&0x02000000:imm-=0x04000000
        pc=addr+i*4
        if pc+imm*4!=0x33a72f8:continue
        actor_key_sites.append((addr,pc))
        if len(actor_key_sites)>24:continue
        lo=max(addr,pc-64)
        hi=min(addr+size,pc+12)
        emit("PRIORITY_ACTOR_KEY_CALLER",{"owner":hex(addr),"pc":hex(pc),
             "metadata":methods[addr],"instructions":[
             f"{op.address:#x}: {op.mnemonic} {op.op_str}"
             for op in cs.disasm(raw[lo-addr:hi-addr],lo)]})
emit("PRIORITY_ACTOR_KEY_SCOPE",{"direct_sites":len(actor_key_sites),
     "indirect_sites_resolved":False,"physical_input_verified":False})
# Audit 47582987702: the alternative KeyPressed producer is gated
# by an actor counter and a consumed ObscuredBool, not by the event enum.
actor_key=body(0x33a72f8)
assert actor_key and actor_key["sha256"]=="caac9730d73f6318873fe40006bc942910b238a2d09aad79003b474e86904a36"
for instruction in ("0x33a7328: tbz w20, #0, #0x33a73a0",
                    "0x33a732c: ldr w8, [x19, #0x2d0]",
                    "0x33a7330: subs w9, w8, #1",
                    "0x33a7334: b.lt #0x33a7340",
                    "0x33a7338: str w9, [x19, #0x2d0]",
                    "0x33a7340: cbz w8, #0x33a7358",
                    "0x33a7358: mov w0, #1",
                    "0x33a736c: mov w8, #-1",
                    "0x33a7378: str w8, [x19, #0x2d0]",
                    "0x33a7384: bl #0x1b712c4",
                    "0x33a7388: tbz w0, #0, #0x33a7468",
                    "0x33a738c: mov w0, wzr",
                    "0x33a73b0: str xzr, [x0, #0x20]!",
                    "0x33a7408: cbz x8, #0x33a7468",
                    "0x33a7464: b #0x34f5778"):
    assert instruction in actor_key["instructions"],instruction
emit("PRIORITY_ACTOR_KEY_GATE",{"counter":"0x2d0","one_shot_bool":"0x2dc",
     "true_path":"positive counter decrements and returns; zero arms and consumes flag; negative tests flag",
     "false_path":"bypasses counter and flag","descriptor_context_clear":"0xd8 -> 0x20",
     "missing_controller":"return after context clear","physical_input_verified":False})
# Keep caller origins separate: AI/controller method and actor update.
for addr in (0x302ec50,0x33a8c4c):
    record=body(addr)
    assert record and any(c["target"]=="0x33a72f8" for c in record["calls"])
    emit("PRIORITY_ACTOR_KEY_CALLER_BODY",record)
# Find names and field declarations without guessing their semantics.
for name in ("HPDIKFPFIEI","NDABNAKKEFE"):
    match=re.search(r"(?m)^[^\n;]*\b(?:class|struct)\s+"+re.escape(name)+r"(?=\s|:)[^\n]*\n\{",dump)
    if not match:continue
    end=dump.find("\n}",match.end())
    if end<0:continue
    fields=[line.strip() for line in dump[match.start():end+2].splitlines()
            if re.search(r"// 0x(?:2D0|2DC|2E4|148|D8|20|1F0)$",line,re.I)]
    emit("PRIORITY_ACTOR_KEY_FIELDS",{"name":name,"fields":fields})
# Verify the two caller bodies from audit 47583227729 before interpreting
# actor/controller mode. Numeric mode values alone do not identify player/AI.
for addr,digest,required_ops in (
    (0x302ec50,"997613fbab1f85220803ef92aed5541b0962300b441d26ffdfa6d8e361f64420",
     ("0x302ec60: mov w1, wzr","0x302ec68: bl #0x33a72f8",
      "0x302ec78: str w8, [x19, #0x88]","0x302ec7c: strb w9, [x19, #0x69]",
      "0x302ec80: str w10, [x19, #0x60]")),
    (0x33a8c4c,"2318e7016bf8759896116c1aeb952dae353fa0fd97f9f6a07d86e1b7654c434e",
     ("0x33a8c80: ldrb w8, [x8, #0x68]","0x33a8cd8: ldrb w8, [x8, #0x21]",
      "0x33a8ce0: ldp x0, x1, [x19, #0x170]","0x33a8cec: cmp w0, #2",
      "0x33a8cfc: ldr x8, [x8, #0x1f0]","0x33a8d08: cmp w8, #2",
      "0x33a8d10: cmp w8, #1","0x33a8d28: b #0x33a72f8",
      "0x33a8d44: b #0x339da88"))):
    record=body(addr)
    assert record and record["sha256"]==digest,hex(addr)
    for op in required_ops:
        assert op in record["instructions"],op
# Look for writes/address-taking to the two actor fields and their gate
# inputs only within the actual actor class. Offsets can refer to other
# objects; emit surrounding instructions as evidence, not inferred writers.
actor_field_sites=defaultdict(int)
actor_field_offsets=re.compile(r"#0x(?:2d0|2dc|2e4|170|178)(?![0-9a-f])",re.I)
for addr in starts:
    if not any(owner=="HPDIKFPFIEI" for owner,_ in methods[addr]):continue
    index=bisect.bisect_right(starts,addr)
    if index==len(starts):continue
    size=starts[index]-addr
    if not 0<size<=131072 or size%4:continue
    raw=region(addr,size)
    if raw is None:continue
    ops=list(cs.disasm(raw,addr))
    for i,op in enumerate(ops):
        if not (op.mnemonic.startswith(("str","stur","stp","add")) and actor_field_offsets.search(op.op_str)):
            continue
        actor_field_sites[addr]+=1
        if actor_field_sites[addr]>12:continue
        emit("PRIORITY_ACTOR_FIELD_WRITE_CANDIDATE",{"owner":hex(addr),"metadata":methods[addr],
             "pc":hex(op.address),"instructions":[f"{x.address:#x}: {x.mnemonic} {x.op_str}"
             for x in ops[max(0,i-12):i+9]]})
emit("PRIORITY_ACTOR_FIELD_WRITE_SCOPE",{"methods":len(actor_field_sites),
     "sites":sum(actor_field_sites.values()),"receiver_alias_verified":False})
# Direct callers of the two branches: include tail calls, but do not
# mistake direct-edge coverage for virtual/delegate dispatch coverage.
route_targets={0x302ec50,0x33a8c4c,0x339f07c,0x339aad8,0x339cad4,0x33a7134,0x33a4cac,0x34eeeac,0x34e9f04,0x34e6854,0x34ef534,0x34f231c,0x33a7b18,0x34ebbf4,0x34f2178}
route_sites=defaultdict(int)
for j,addr in enumerate(starts[:-1]):
    size=starts[j+1]-addr
    if not 0<size<=131072 or size%4:continue
    raw=region(addr,size)
    if raw is None:continue
    for i,(word,) in enumerate(struct.iter_unpack("<I",raw)):
        if word&0x7c000000!=0x14000000:continue
        imm=word&0x03ffffff
        if imm&0x02000000:imm-=0x04000000
        pc=addr+i*4
        target=pc+imm*4
        if target not in route_targets:continue
        route_sites[target]+=1
        if route_sites[target]>24:continue
        lo=max(addr,pc-64)
        hi=min(addr+size,pc+36)
        emit("PRIORITY_ACTOR_ROUTE_CALLER",{"owner":hex(addr),"target":hex(target),
             "pc":hex(pc),"metadata":methods[addr],"instructions":[
             f"{x.address:#x}: {x.mnemonic} {x.op_str}"
             for x in cs.disasm(raw[lo-addr:hi-addr],lo)]})
emit("PRIORITY_ACTOR_ROUTE_SCOPE",{"direct_sites":{hex(x):route_sites[x] for x in sorted(route_targets)},
     "indirect_sites_resolved":False,"physical_input_verified":False})
# Resolve declarations of the mode-holder and the actor's descriptor.
for name in ("HPDIKFPFIEI","EFPINIIBPLJ","NDABNAKKEFE"):
    match=re.search(r"(?m)^[^\n;]*\b(?:class|struct)\s+"+re.escape(name)+r"(?=\s|:)[^\n]*\n\{",dump)
    if not match:continue
    end=dump.find("\n}",match.end())
    if end<0:continue
    fields=[line.strip() for line in dump[match.start():end+2].splitlines()
            if re.search(r"// 0x(?:10|21|60|68|69|88|148|170|178|1F0|2D0|2DC|2E4)$",line,re.I)]
    emit("PRIORITY_ACTOR_MODE_FIELDS",{"name":name,"fields":fields})
# Audit 47583688956 located the counter writers and the mode object.
# Inspect exact source bodies and direct callers without guessing that
# mode 1/2 is player/AI or that counter values are physical input delays.
for addr,required in (
    (0x339f07c,("0x339f07c: str w1, [x0, #0x2d0]",)),
    (0x339aad8,("0x339ac08: bl #0x31ef93c","0x339ac0c: str w0, [x19, #0x2d0]")),
    (0x339cad4,("0x339cb18: mov w8, #-1","0x339cb24: str w8, [x19, #0x2d0]")),
    (0x33a7134,("0x33a7140: tbz w1, #0, #0x33a715c","0x33a7158: str wzr, [x19, #0x2d0]")),
    (0x33a4cac,("0x33a4d28: bl #0x33a4d40","0x33a4d2c: str wzr, [x20, #0x2d0]")),
    (0x34eeeac,("0x34ef288: bl #0x33a8c4c","0x34ef2a8: bl #0x3470ba0"))):
    record=body(addr)
    assert record,hex(addr)
    for op in required:assert op in record["instructions"],op
    emit("ACTOR_GATE_WRITER_BODY",record)
for addr in (0x31ef93c,0x33a4d40,0x3470ba0,0x31d0e58,0x339d538):
    record=body(addr)
    if record:
        emit("ACTOR_GATE_SOURCE_BODY",record)
    else:
        emit("ACTOR_GATE_SOURCE_UNRESOLVED",{"address":hex(addr)})
# Constructor register provenance: the counter is written from w27.
# Emit all instructions that mention that register, plus the neighboring
# instructions, so its value is not inferred from the final store alone.
constructor=body(0x33987c0)
if constructor:
    ins=constructor["instructions"]
    assert "0x3399f74: str w27, [x19, #0x2d0]" in ins
    chosen=set()
    for i,op in enumerate(ins):
        if re.search(r"\b(?:w27|x27)\b",op) or "#0x2d0]" in op or "#0x2dc" in op:
            chosen.update(range(max(0,i-3),min(len(ins),i+4)))
    emit("ACTOR_GATE_CONSTRUCTOR",{"address":constructor["address"],
        "sha256":constructor["sha256"],"metadata":constructor["metadata"],
        "instructions":[ins[i] for i in sorted(chosen)]})
else:
    emit("ACTOR_GATE_SOURCE_UNRESOLVED",{"address":"0x33987c0"})
# Resolve the real mode field's declared type and enum constants, if it
# is an enum. Include only declarations and exact field-access methods.
mode_match=re.search(r"(?m)^[^\n;]*\b(?:class|struct)\s+PFIODMAFNPM(?=\s|:)[^\n]*\n\{",dump)
if mode_match:
    end=dump.find("\n}",mode_match.end())
    if end>=0:
        declaration=dump[mode_match.start():end+2]
        mode_fields=[line.strip() for line in declaration.splitlines()
            if re.search(r"// 0x10$",line,re.I)]
        emit("ACTOR_GATE_MODE_DECLARATION",{"name":"PFIODMAFNPM","fields":mode_fields})
        for field in mode_fields:
            match=re.search(r"\b([\w.]+)\s+\w+;\s*// 0x10$",field)
            if not match:continue
            type_name=match.group(1).split(".")[-1]
            enum_match=re.search(r"(?m)^[^\n;]*\benum\s+(?:[\w.]+\.)?"+re.escape(type_name)+r"(?=\s|:)[^\n]*\n\{",dump)
            if enum_match:
                enum_end=dump.find("\n}",enum_match.end())
                if enum_end>=0:
                    emit("ACTOR_GATE_MODE_ENUM",{"type":match.group(1),
                        "declaration":dump[enum_match.start():enum_end+2]})
mode_accesses=0
for addr in starts:
    if not any(owner=="PFIODMAFNPM" for owner,_ in methods[addr]):continue
    index=bisect.bisect_right(starts,addr)
    if index==len(starts):continue
    size=starts[index]-addr
    if not 0<size<=16384 or size%4:continue
    raw=region(addr,size)
    if raw is None:continue
    ops=list(cs.disasm(raw,addr))
    for i,op in enumerate(ops):
        if not (op.mnemonic.startswith(("str","stur","stp","ldr","ldur","ldp"))
            and re.search(r"\[[^]]+, #0x10\]",op.op_str)):continue
        mode_accesses+=1
        if mode_accesses>80:continue
        emit("ACTOR_GATE_MODE_ACCESS",{"owner":hex(addr),"metadata":methods[addr],
            "pc":hex(op.address),"instructions":[f"{x.address:#x}: {x.mnemonic} {x.op_str}"
            for x in ops[max(0,i-7):i+8]]})
emit("ACTOR_GATE_SOURCE_SCOPE",{"mode_access_sites":mode_accesses,
    "mode_access_log_limit":80,"receiver_alias_verified":False,
    "constructor_value_verified":False,"physical_input_verified":False})
# Trace the actual XML producers of tactic modes and counter delays.
# Reuse the current APK, not the older AI overlay's native digest.
tactic_xml_functions=(0x35787cc,0x357a6c0,0x31efc28,0x31ef93c,0x31eee48,0x3499dec)
tactic_xml_literals=set()
for addr in tactic_xml_functions:
    record=body(addr)
    assert record,hex(addr)
    emit("TACTIC_XML_BODY",record)
    if addr==0x357a6c0:
        assert "0x357ad1c: bl #0x35787cc" in record["instructions"]
        assert "0x357ad20: str w0, [x21, #0x10]" in record["instructions"]
    if addr==0x31ef93c:
        assert record["sha256"]=="fae9423889d01aac8d6ef99de5731aa42416f48e80eeccae5aca536162ff1061"
    size=record["size"]
    ops=list(cs.disasm(region(addr,size),addr))
    slots=set()
    # Restrict to a same-register ADRP/LDR pair with no intervening
    # instruction; unresolved indirect slots are not interpreted.
    for left,right in zip(ops,ops[1:]):
        if left.mnemonic!="adrp" or right.mnemonic!="ldr":continue
        page=re.fullmatch(r"(x\d+), #0x([0-9a-f]+)",left.op_str)
        load=re.fullmatch(r"x\d+, \[(x\d+)(?:, #0x([0-9a-f]+))?\]",right.op_str)
        if not page or not load or page.group(1)!=load.group(1):continue
        slot=int(page.group(2),16)+int(load.group(2) or "0",16)
        slots.add(slot)
    for slot in sorted(slots):
        literal=resolve_literal(slot)
        value=literal["value"]
        if value is not None and 0<len(value)<=128:
            tactic_xml_literals.add(value)
            emit("TACTIC_XML_LITERAL",{"owner":hex(addr),"slot":hex(slot),"value":value})
# The delay rule list is EKNJNHJPAIP +0x18. Include this class and
# exact nested declarations to locate XML construction without naming
# unknown obfuscated members according to guesswork.
for addr in starts:
    if not any(owner=="EKNJNHJPAIP" for owner,_ in methods[addr]):continue
    record=body(addr)
    if not record:continue
    if ".ctor(" in str(record["metadata"]) or any("Xml" in signature for _,signature in methods[addr]):
        emit("TACTIC_DELAY_XML_LOADER",record)
# These two paths are independently established by apply_original_ai.py.
# Emit bounded structural excerpts, preserving actual file order.
with zipfile.ZipFile(p / "SF2_mod.apk") as z:
    for name in ("tacticSettings.xml","ComputerSettings.xml"):
        data=z.read("assets/sfml_data/mod/gamedata/"+name)
        xml=ET.fromstring(data)
        parent_of={child:parent for parent in xml.iter() for child in parent}
        counts=defaultdict(int)
        for node in xml.iter():counts[node.tag]+=1
        emit("TACTIC_XML_SCHEMA",{"file":name,"sha256":sha(data),"root":xml.tag,
            "root_attributes":dict(xml.attrib),"tag_counts":dict(counts)})
        # Always include the Random subtree separately: generic Animation
        # matches can exhaust the general logging budget before reaching it.
        if name=="tacticSettings.xml":
            for node in xml.iter("Random"):
                emit("TACTIC_RANDOM_SOURCE",{"xml":ET.tostring(node,encoding="unicode")})
            for node in xml.iter("Tactic"):
                emit("TACTIC_PROFILE_HEADER",{"attributes":dict(node.attrib)})
        xml_rows=0
        for node in xml.iter():
            vocabulary={node.tag,*node.attrib.keys(),*node.attrib.values()}
            matches=sorted(vocabulary & tactic_xml_literals)
            if not matches and not any(re.search(r"tactic|delay|reaction|random",v,re.I)
                for v in (node.tag,*node.attrib.keys())):continue
            xml_rows+=1
            if xml_rows>80:continue
            ancestry=[]; parent=parent_of.get(node)
            while parent is not None:
                ancestry.append({"tag":parent.tag,"attributes":dict(parent.attrib)})
                parent=parent_of.get(parent)
            emit("TACTIC_XML_ROW",{"file":name,"matches":matches,"tag":node.tag,
                "attributes":dict(node.attrib),"ancestors":list(reversed(ancestry))[-5:],
                "children":[{"tag":child.tag,"attributes":dict(child.attrib)}
                    for child in list(node)[:8]]})
        emit("TACTIC_XML_SCOPE",{"file":name,"matching_rows":xml_rows,"log_limit":80})
# The existing AI overlay expects an older libil2cpp digest. Report the
# exact current-region hashes for its scalar core; do not activate the
# old Rust overlay just because the method addresses still resolve.
legacy_ai_regions=(
    (0x2ffb12c,0x110,"e4bc5fa8f2d7881c28869fcc1bc5082d466cb7df961077c94b0135858da9fd87"),
    (0x2ffb23c,0x11c,"bbd34233e993eb1099406b57046bb64f5582d94adec5aa3746529f465d6cf618"),
    (0x2ffb358,0x380,"d75a67bdf29deade0fd155f716caaccedd4a96f204b850ca4c58e36b4c72fd95"),
    (0x2ffb6d8,0x540,"42648546347c72227c40c2122c71140f5c99708edc3db6a8e67271a1531c6bff"),
    (0x2ffc290,0x6dc,"7212bdfee14829f283b11cf095dc789251055fd3593b02c4b2c1b3ad8edfe2cf"),
)
for addr,size,old in legacy_ai_regions:
    current=region(addr,size)
    digest=sha(current) if current is not None else None
    emit("TACTIC_LEGACY_SCALAR_REGION",{"address":hex(addr),"size":size,
        "previous":old,"current":digest,"byte_match":digest==old})
emit("SCOPE",{"wall_rows":len(rows),"methods_examined":len(seen),
              "equal_priority_verified":False,"event_lifecycle_verified":False})
print("RF_WALL_SELECTOR_AUDIT_COMPLETE: native evidence only")

# Resolve the ordinary KeyPressed registration, not the alternative AI
# route. Search only these exact method identities and their pointer slots.
# ADRP references are candidates; a later register-use proof is mandatory.
normal_targets={0x346d1ac:"selector_default",0x31d0cf8:"physical_press",0x31d0498:"physical_release",
                0x31d0774:"release_dispatch",0x31d0448:"press_dispatch"}
normal_slots=defaultdict(set)
for address,role in normal_targets.items():
    normal_slots[address].add(role)
for row in script.get("ScriptMetadataMethod",[]):
    name=str(row.get("Name",""))
    raw=row.get("MethodAddress")
    try:
        target=int(raw,0) if isinstance(raw,str) else int(raw)
        slot=row.get("Address")
        slot=int(slot,0) if isinstance(slot,str) else int(slot)
    except (TypeError,ValueError):
        continue
    if target in normal_targets:
        normal_slots[slot].add(normal_targets[target])
        emit("DEFAULT_KEY_METADATA_SLOT",{"role":normal_targets[target],"slot":hex(slot),
             "target":hex(target),"name":name})
# Include actual relocations to method entries and metadata slots.
for slot,target in relative_addends.items():
    if target in normal_targets:
        normal_slots[slot].add(normal_targets[target])
for off,va,length in load_segments:
    if (off,va,length) in segments:continue
    for i,(word,) in enumerate(struct.iter_unpack("<Q",memoryview(elf)[off:off+length-length%8])):
        if word in normal_targets:
            normal_slots[va+8*i].add(normal_targets[word])
# One additional GOT indirection, without recursively following arbitrary data.
base_slots={a:set(v) for a,v in normal_slots.items()}
for slot,target in relative_addends.items():
    if target in base_slots:
        normal_slots[slot].update(base_slots[target])
pages={a&~0xfff for a in normal_slots}
normal_counts=defaultdict(int)
normal_seen=set()
for off,va,length in segments:
    data=memoryview(elf)[off:off+length-length%4]
    for i,(word,) in enumerate(struct.iter_unpack("<I",data)):
        if word&0x9f000000!=0x90000000:continue
        pc=va+i*4
        imm=(((word>>5)&0x7ffff)<<2)|((word>>29)&3)
        if imm&0x100000:imm-=0x200000
        page=(pc&~0xfff)+(imm<<12)
        if page not in pages:continue
        register=word&31
        for j in range(i+1,min(i+9,len(data)//4)):
            op=struct.unpack_from("<I",data,j*4)[0]
            if (op>>5)&31!=register:continue
            if op&0xffc00000==0xf9400000:
                address=page+((op>>10)&0xfff)*8
            elif op&0xffc00000==0x91000000:
                address=page+((op>>10)&0xfff)
            else:continue
            if address not in normal_slots:continue
            site=va+j*4
            k=bisect.bisect_right(starts,site)-1
            if k<0 or k+1>=len(starts):continue
            owner=starts[k]
            if pc<owner:continue
            for role in sorted(normal_slots[address]):
                identity=(site,address,role)
                if identity in normal_seen:continue
                normal_seen.add(identity)
                normal_counts[role]+=1
                if normal_counts[role]>24:continue
                lo=max(owner,pc-16)
                hi=min(starts[k+1],site+96)
                raw=region(lo,hi-lo)
                if raw is None:continue
                emit("DEFAULT_KEY_POINTER_XREF",{"role":role,"slot":hex(address),
                    "owner":hex(owner),"metadata":methods[owner],"pc":hex(site),
                    "instructions":[f"{x.address:#x}: {x.mnemonic} {x.op_str}"
                                    for x in cs.disasm(raw,lo)]})
emit("DEFAULT_KEY_POINTER_SCOPE",{"targets":{hex(a):v for a,v in normal_targets.items()},
    "slot_count":len(normal_slots),"counts":dict(normal_counts),
    "log_limit_per_role":24,"registration_verified":False,
    "physical_input_verified":False})

# Both physical dispatch wrappers tail-call the same generic method, with
# event ids 0 (press) and 1 (release). Resolve that dispatcher and its
# actual typed registrations rather than treating a metadata pointer as
# evidence of a live subscription.
for address,flag in ((0x31d0774,1),(0x31d0448,0)):
    record=body(address)
    assert record and any(x.endswith("b #0x2210fd4") for x in record["instructions"])
    assert any(x.endswith("ldr x2, [x19, #0x28]") for x in record["instructions"])
    assert any(x.endswith("mov w1, #1" if flag else "mov w1, wzr") for x in record["instructions"])
emit("DEFAULT_KEY_PHYSICAL_DISPATCH",{"press":0,"release":1,"snapshot_field":"0x28",
     "generic_target":"0x2210fd4","selector_connection_verified":False})
# Generic method bodies may be absent from dump.cs. Use the complete
# ScriptMethod address table and never read beyond the next entry.
generic=0x2210fd4
gi=bisect.bisect_right(script_starts,generic)
if generic in script_starts and gi<len(script_starts):
    size=script_starts[gi]-generic
    raw=region(generic,size) if 0<size<=8192 and size%4==0 else None
    if raw is not None:
        emit("DEFAULT_KEY_GENERIC_DISPATCH",{"address":hex(generic),"size":size,
             "sha256":sha(raw),"metadata":[m["Name"] for m in method_rows if m["Address"]==generic],
             "instructions":[f"{x.address:#x}: {x.mnemonic} {x.op_str}" for x in cs.disasm(raw,generic)]})
# Inspect the event declaration and the exact callback-field accessor
# methods on the two known owning classes, not unrelated class trees.
key_names={"GFPBHHBMA","HPDIKFPFIEI"}
for block in re.split(r"(?m)(?=^// Namespace:)",dump):
    match=re.search(r"(?m)^\s*(?:public|private|internal|protected)\s+(?:(?:sealed|abstract|static|partial)\s+)*(?:class|struct)\s+([\w.$<>]+)",block)
    if not match or match.group(1) not in key_names:continue
    emit("DEFAULT_KEY_CLASS_FIELDS",{"owner":match.group(1),"fields":[x.strip() for x in block.splitlines() if re.search(r"// 0x[0-9A-Fa-f]+\s*$",x)][:180]})
callback_targets={}
for address,meta in methods.items():
    for owner,sig in meta:
        if owner=="GFPBHHBMA" and (".ctor(" in sig or "Action<" in sig or "CMOEHGCMIHD" in sig):
            callback_targets[address]="physical_callback"
        elif owner=="HPDIKFPFIEI" and "Action<HPDIKFPFIEI.JPBPBNDDGKJ>" in sig:
            record=body(address)
            if record and any(re.search(r"\[x\d+, #0x70\]",x) for x in record["instructions"]):
                callback_targets[address]="actor_key_callback"
for address,role in sorted(callback_targets.items())[:32]:
    record=body(address)
    if record:emit("DEFAULT_KEY_CALLBACK_BODY",dict(record,role=role))
# Resolve direct inbound calls to these exact accessors and the physical
# press/release entrypoints. Bounded output, count all matching edges.
callback_targets.update({0x31d0498:"physical_release",0x31d0cf8:"physical_press",0x346d1ac:"selector_default"})
callback_counts=defaultdict(int)
for off,va,length in segments:
    for i,(word,) in enumerate(struct.iter_unpack("<I",memoryview(elf)[off:off+length-length%4])):
        if word&0x7c000000!=0x14000000:continue
        imm=word&0x03ffffff
        if imm&0x02000000:imm-=0x04000000
        pc=va+i*4
        target=pc+imm*4
        if target not in callback_targets:continue
        callback_counts[target]+=1
        if callback_counts[target]>12:continue
        k=bisect.bisect_right(starts,pc)-1
        if k<0 or k+1>=len(starts):continue
        owner=starts[k]
        lo=max(owner,pc-48);hi=min(starts[k+1],pc+20)
        raw=region(lo,hi-lo)
        if raw is not None:
            emit("DEFAULT_KEY_CALLBACK_INBOUND",{"role":callback_targets[target],"target":hex(target),
                 "owner":hex(owner),"metadata":methods[owner],"pc":hex(pc),
                 "instructions":[f"{x.address:#x}: {x.mnemonic} {x.op_str}" for x in cs.disasm(raw,lo)]})
emit("DEFAULT_KEY_CALLBACK_SCOPE",{"counts":{hex(a):callback_counts[a] for a in sorted(callback_targets)},
     "registration_verified":False,"physical_input_verified":False})

# Pin edge polarity from actual physical record stores, not names of
# obfuscated actor wrappers or event enum guesses.
for address,required in (
    (0x31d0498,("0x31d04fc: strb wzr, [x0, #0x18]","0x31d0614: b #0x31d0774")),
    (0x31d0cf8,("0x31d0d68: mov w8, #1","0x31d0d6c: strb w8, [x9, #0x18]","0x31d0e50: b #0x31d0448"))):
    record=body(address)
    assert record and all(x in record["instructions"] for x in required),hex(address)
emit("DEFAULT_KEY_EDGE_POLARITY",{"press_entry":"0x31d0cf8","release_entry":"0x31d0498",
    "press_dispatch":0,"release_dispatch":1,"record_down_field":"0x18",
    "actor_press_wrapper":"0x33a6224","actor_release_wrapper":"0x3397a10"})
# Registration call site recovered by the last audit. Resolve the specific
# GOT slot and compare it with the known selector method metadata identity.
registration=body(0x346f19c)
assert registration
for ins in ("0x346f410: adrp x8, #0x40dd000","0x346f414: ldr x8, [x8, #0x998]",
            "0x346f424: ldr x2, [x8]","0x346f428: bl #0x237f4a4",
            "0x346f438: bl #0x33a50e4"):
    assert ins in registration["instructions"],ins
slot=0x40dd998
raw=read_qword(slot)
relocated=relative_addends.get(slot)
identities={0x41db7b0,0x346d1ac}
resolved=any(v in identities for v in (raw,relocated))
emit("DEFAULT_KEY_REGISTRATION_SLOT",{"slot":hex(slot),
    "raw":hex(raw) if raw is not None else None,
    "rela":hex(relocated) if relocated is not None else None,
    "method_metadata":"0x41db7b0","callback_accessor":"0x33a50e4",
    "direct_identity_match":resolved,"instructions":registration["instructions"]})
# Inspect only the actor class for reads of the KeyPressed delegate and
# physical-buffer field. A field-offset match is a candidate, not proof
# of the receiver's type; retain the adjacent operations for review.
actor_field_counts=defaultdict(int)
for address,meta in methods.items():
    if not any(owner=="HPDIKFPFIEI" for owner,_ in meta):continue
    record=body(address)
    if not record:continue
    ins=record["instructions"]
    for i,line in enumerate(ins):
        m=re.search(r"\bldr x\d+, \[x\d+, #(0x70|0x258)\]",line)
        if not m:continue
        field=m.group(1)
        actor_field_counts[field]+=1
        if actor_field_counts[field]>32:continue
        emit("DEFAULT_KEY_ACTOR_FIELD_READ",{"address":hex(address),
            "metadata":meta,"field":field,
            "instructions":ins[max(0,i-5):i+15]})
emit("DEFAULT_KEY_ACTOR_FIELD_SCOPE",{"counts":dict(actor_field_counts),
    "registration_identity_match":resolved,"physical_input_verified":False})

# Resolve the two exact delegate constructions at actor buffer registration.
# Match metadata identity through the GOT, then inspect the receiver body.
physical_registration_sites=(
    (0x3398108,0,0x40d6000,0x0,0x3398460),
    (0x3398108,1,0x40d6000,0x9b0,0x33984a0),
    (0x33a3a60,1,0x40d6000,0x9b0,0x33a3df4),
)
metadata_by_slot=defaultdict(list)
for row in script.get("ScriptMetadataMethod",[]):
    try:
        addr=row.get("Address")
        addr=int(addr,0) if isinstance(addr,str) else int(addr)
        target=row.get("MethodAddress")
        target=int(target,0) if isinstance(target,str) else int(target)
    except (TypeError,ValueError):
        continue
    metadata_by_slot[addr].append((target,str(row.get("Name",""))))
# The first delegate's GOT slot is loaded before the known call sequence.
# Recover the register definitions rather than guessing that slot.
for owner,event,page,offset,site in physical_registration_sites:
    record=body(owner)
    assert record,hex(owner)
    instructions=record["instructions"]
    at=next(i for i,x in enumerate(instructions) if x.startswith(f"{site:#x}:"))
    window=instructions[max(0,at-45):at+1]
    assert window[-1].endswith("bl #0x2210d40"),hex(site)
    assert any(x.endswith("mov w1, wzr" if event==0 else "mov w1, #1") for x in window[-8:])
    # Print the complete bounded construction window, including any earlier
    # page/register definitions, and resolve all GOT references in it.
    slots={}
    register_pages={}
    for line in window:
        m=re.search(r": adrp (x\d+), #(0x[0-9a-f]+)$",line)
        if m:
            register_pages[m.group(1)]=int(m.group(2),16)
            continue
        m=re.search(r": ldr (x\d+), \[(x\d+)(?:, #(0x[0-9a-f]+))?\]$",line)
        if m:
            dst,src,off=m.groups()
            if src in register_pages:
                got=register_pages[src]+int(off or "0",16)
                values={v for v in (read_qword(got),relative_addends.get(got)) if v is not None}
                matches=[{"metadata_slot":hex(v),"target":hex(t),"name":n}
                    for v in sorted(values|{got}) for t,n in metadata_by_slot.get(v,[])]
                if matches:
                    slots[hex(got)]={"instruction":line,"matches":matches}
            register_pages.pop(dst,None)
    emit("DEFAULT_KEY_PHYSICAL_REGISTRATION_WINDOW",{"owner":hex(owner),"event":event,
        "call_site":hex(site),"slots":slots,"instructions":window})
# Independently resolve the exact known release delegate slot and the
# actor KeyPressed invocation identity. No claim is made from offsets alone.
for got in (0x40d69b0,0x40d6980):
    values={v for v in (read_qword(got),relative_addends.get(got)) if v is not None}
    matches=[{"metadata_slot":hex(v),"target":hex(t),"name":n,"body":body(t)}
        for v in sorted(values|{got}) for t,n in metadata_by_slot.get(v,[])]
    emit("DEFAULT_KEY_PHYSICAL_CALLBACK_SLOT",{"got":hex(got),
        "values":[hex(v) for v in sorted(values)],"matches":matches})
for addr,role in ((0x33a64a4,"actor_key_pressed_invoke"),
                  (0x33a6224,"actor_press_admission"),
                  (0x3397a10,"actor_release_admission"),
                  (0x33a7134,"actor_input_enable")):
    record=body(addr)
    assert record,hex(addr)
    emit("DEFAULT_KEY_EXACT_ACTOR_BODY",dict(record,role=role))

# Trace the controller's actual physical-input enable broadcaster.
# This is distinct from the alternate selector counter and from
# descriptor eligibility. Do not equate its bool with RoundStage yet.
input_broadcaster=body(0x34e9f04)
assert input_broadcaster
assert "0x34e9fac: mov w1, w19" in input_broadcaster["instructions"]
assert "0x34e9fb4: bl #0x33a7134" in input_broadcaster["instructions"]
emit("PHYSICAL_ENABLE_BROADCASTER",input_broadcaster)
# Resolve metadata identities for potential delegate bindings to the
# broadcaster; a metadata pointer alone is not evidence of invocation.
input_enable_metadata=[]
for slot,entries in sorted(metadata_by_slot.items()):
    for target,name in entries:
        if target==0x34e9f04:
            input_enable_metadata.append({"slot":hex(slot),"name":name})
emit("PHYSICAL_ENABLE_METADATA",{"entries":input_enable_metadata})
# Enumerate only actual actor/controller declarations for the two fields.
for cls in ("HPDIKFPFIEI","CPPLNBDPBGM"):
    match=re.search(r"(?m)^[^\n;]*\b(?:class|struct)\s+"+re.escape(cls)+r"(?=\s|:)[^\n]*\n\{",dump)
    if not match:continue
    end=dump.find("\n}",match.end())
    if end<0:continue
    fields=[line.strip() for line in dump[match.start():end+2].splitlines()
            if re.search(r"// 0x(?:160|258|2D0)$",line,re.I)]
    emit("PHYSICAL_ENABLE_FIELDS",{"owner":cls,"fields":fields})
# Examine writes whose byte range might cover the actor gate, including
# multi-byte initialization stores. Receiver provenance is still required.
for addr in (0x33987c0,0x33a7134,0x33a7b18,0x33a3a60):
    rec=body(addr)
    if rec is None:continue
    ins=rec["instructions"]
    windows=[]
    for i,line in enumerate(ins):
        m=re.search(r": (strb|sturb|strh|sturh|str|stur|stp|stnp) ([^\[]+)\[x\d+, #(0x[0-9a-f]+)\]",line)
        if not m:continue
        op,regs,offset=m.groups()
        start=int(offset,16)
        reg=regs.strip().split(",")[0].strip()
        width=1 if op.endswith("b") else 2 if op.endswith("h") else {"w":4,"s":4,"x":8,"d":8,"q":16}.get(reg[0],0)
        if op in ("stp","stnp"):width*=2
        if start<=0x160<start+width:
            windows.append({"pc":line.split(":")[0],"instructions":ins[max(0,i-8):i+5]})
    emit("PHYSICAL_ENABLE_STORE_CANDIDATES",{"owner":hex(addr),"metadata":rec["metadata"],
         "windows":windows,"receiver_provenance_verified":False})
emit("PHYSICAL_ENABLE_LIFECYCLE_SCOPE",{"direct_broadcaster_call_sites":route_sites[0x34e9f04],
     "metadata_entries":len(input_enable_metadata),"actor_initial_flag_verified":False,
     "round_lifecycle_verified":False,"live_binding_verified":False})

# Run 47620715937 established these three direct broadcaster calls.
# Preserve the full parent methods and their inbound edges (printed by
# route_targets above), not a guessed mapping to UI/round stage names.
for addr,site,enable,required in (
    (0x34e6854,0x34e68c0,True,"0x34e68b8: mov w1, #1"),
    (0x34ef534,0x34ef76c,False,"0x34ef768: mov w1, wzr"),
    (0x34f231c,0x34f23a8,True,"0x34f239c: mov w1, #1")):
    rec=body(addr)
    assert rec and required in rec["instructions"],hex(addr)
    assert f"{site:#x}: bl #0x34e9f04" in rec["instructions"],hex(site)
    emit("PHYSICAL_ENABLE_PARENT",dict(rec,enable=enable,call_site=hex(site)))
    slots=[{"slot":hex(slot),"name":name}
           for slot,entries in metadata_by_slot.items()
           for target,name in entries if target==addr]
    emit("PHYSICAL_ENABLE_PARENT_METADATA",{"owner":hex(addr),"slots":slots})
# Explicit initialization and reset stores; expose receiver prologue
# and intervening x19 writes for provenance instead of inferring from offset.
for addr,site in ((0x33987c0,0x3399e38),(0x33a7b18,0x33a7c5c)):
    rec=body(addr)
    assert rec and f"{site:#x}: strb wzr, [x19, #0x160]" in rec["instructions"]
    ins=rec["instructions"]
    idx=next(i for i,line in enumerate(ins) if line.startswith(f"{site:#x}:"))
    emit("PHYSICAL_ENABLE_ZERO_RECEIVER",{"owner":hex(addr),"site":hex(site),
         "prologue":ins[:40],"x19_mentions_before_store":[line for line in ins[:idx] if re.search(r": \w+ x19(?:,|$)|: \w+ x\d+, x19(?:,|$)",line)],
         "store_window":ins[max(0,idx-8):idx+5]})
emit("PHYSICAL_ENABLE_PARENT_SCOPE",{"parents":3,"enable_calls":2,"disable_calls":1,
    "incoming_direct_sites":{hex(addr):route_sites[addr] for addr in (0x34e6854,0x34ef534,0x34f231c,0x33a7b18)},
    "round_lifecycle_verified":False,"live_binding_verified":False})

# Resolve the exact stage enum passed to the controller prior to
# enabling input. Do not equate arbitrary stage numbers with UI labels.
stage_declarations=[]
for match in re.finditer(r"(?m)^[^\n;]*\benum\s+(?:BOBOOHEAMNP\.)?DKBILAKHNJD\b[^\n]*\n\{",dump):
    end=dump.find("\n}",match.end())
    if end<0:continue
    declaration=dump[match.start():end+2]
    stage_declarations.append(declaration)
    emit("PHYSICAL_ENABLE_STAGE_ENUM",{"declaration":declaration})
for addr,role in ((0x34ebbf4,"stage_write"),(0x34f2178,"stage_enable_parent"),
                  (0x34e7408,"disable_neighbor"),(0x34f0ba0,"enable_neighbor")):
    rec=body(addr)
    if rec:emit("PHYSICAL_ENABLE_STAGE_BODY",dict(rec,role=role))
# The disable branch checks actor descriptors at 0x98/0xa0 and an
# auxiliary pointer at 0xd0. Retain the actual declarations for review.
for cls,offsets in (("CPPLNBDPBGM",("38","58","98","A0","D0","179","198","1A8")),
                    ("HPDIKFPFIEI",("10E","160"))):
    match=re.search(r"(?m)^[^\n;]*\bclass\s+"+cls+r"(?=\s|:)[^\n]*\n\{",dump)
    if not match:continue
    end=dump.find("\n}",match.end())
    if end<0:continue
    fields=[line.strip() for line in dump[match.start():end+2].splitlines()
            if re.search(r"// 0x(?:"+"|".join(offsets)+r")$",line,re.I)]
    emit("PHYSICAL_ENABLE_STAGE_FIELDS",{"owner":cls,"fields":fields})
emit("PHYSICAL_ENABLE_STAGE_SCOPE",{"enum_declarations":len(stage_declarations),
    "enable_preceded_by_stage_value":2,"disable_is_conditional":True,
    "round_lifecycle_verified":False,"live_binding_verified":False})


# Template inheritance: a reference closure is not the native merge order.
# Collect the exact declarations and overlapping predicate/event blocks,
# then locate the real loader's Template literal and direct call edges.
# No generated movement or host selector is modified by this audit.
def template_blocks(node):
    return {tag:[ET.tostring(child,encoding="unicode").strip()
                 for child in node.findall(tag)]
            for tag in ("Conditions","Locks","Events")}
def template_refs(node):
    return [name for name in node.get("Template","").split("|") if name]
template_samples=("LaidoKatanaSlash","LaidoKatanaDoubleSlash",
                  "LaidoKatanaHeavySlash","LaidoKatanaSuperSlash",
                  "ThrowForward","ThrowThroughTheBack","DoubleSweep")
reachable=set()
for name in template_samples:
    for order,move in enumerate(release_moves):
        if move.get("Name")!=name:continue
        refs=template_refs(move)
        closure=release_template_closure(move)
        reachable.update(closure)
        emit("TEMPLATE_MERGE_MOVE",{"order":order,"name":name,
             "priority":move.get("Priority"),"no_animation":move.get("NoAnimation"),
             "refs":refs,"closure":sorted(closure),"blocks":template_blocks(move)})
for name in sorted(reachable):
    for index,node in release_template_index.get(name,[]):
        emit("TEMPLATE_MERGE_DECLARATION",{"index":index,"name":name,
             "refs":template_refs(node),"attributes":dict(node.attrib),
             "blocks":template_blocks(node)})
# Preserve authored rows and inherited NoAnimation declarations; do
# not assume that a side effect is represented by a host animation.
side_count=0
for order,move in enumerate(release_moves):
    inherited=[node for name in release_template_closure(move)
               for _,node in release_template_index.get(name,[])]
    if move.get("NoAnimation")!="1" and not any(node.get("NoAnimation")=="1" for node in inherited):continue
    side_count+=1
    if side_count<=40:
        emit("NO_ANIMATION_XML_ROW",{"order":order,"name":move.get("Name"),
            "attrs":dict(move.attrib),"children":[ET.tostring(child,encoding="unicode")[:2400] for child in move],
            "inherited":[{"name":node.get("Name"),"attrs":dict(node.attrib),
                "children":[ET.tostring(child,encoding="unicode")[:1600] for child in node]} for node in inherited[:8]]})
emit("NO_ANIMATION_XML_SCOPE",{"candidate_rows":side_count,"reported":min(side_count,40)})
overlap=defaultdict(int)
for move in release_moves:
    direct=template_blocks(move)
    inherited=[node for name in release_template_closure(move)
               for _,node in release_template_index.get(name,[])]
    for tag in ("Conditions","Locks","Events"):
        if direct[tag] and any(node.find(tag) is not None for node in inherited):
            overlap[tag]+=1
emit("TEMPLATE_MERGE_XML_SCOPE",{"moves":len(release_moves),
     "template_declarations":len(release_templates),
     "direct_and_inherited_block_overlap":dict(overlap),
     "sample_missing":sorted(reachable-set(release_template_index)),
     "merge_order_verified":False})

# Use the known movement XML loader and its metadata owner rather than
# scanning unrelated native functions. Resolve only literal references
# with the existing metadata-v31 decoder.
merge_literals={"Template","Templates","Conditions","Locks","Events","Move","Moves"}
merge_owner={cls.split(".")[0] for cls,_ in methods.get(loader_start,[])}
assert merge_owner,hex(loader_start)
merge_cache={}
def merge_refs(addr,ops):
    refs=[]
    for i,op in enumerate(ops):
        if op.mnemonic!="adrp":continue
        match=re.fullmatch(r"(x\d+), #(0x[0-9a-f]+)",op.op_str)
        if not match:continue
        reg,page=match.group(1),int(match.group(2),16)
        for follow in ops[i+1:i+9]:
            if follow.mnemonic not in ("ldr","add"):continue
            if follow.mnemonic=="ldr":
                load=re.fullmatch(r"x\d+, \["+re.escape(reg)+r"(?:, #(0x[0-9a-f]+|[0-9]+))?\]",follow.op_str)
            else:
                load=re.fullmatch(r"x\d+, "+re.escape(reg)+r", #(0x[0-9a-f]+|[0-9]+)",follow.op_str)
            if not load:continue
            slot=page+int(load.group(1) or "0",0)
            if slot not in merge_cache:merge_cache[slot]=resolve_literal(slot)["value"]
            value=merge_cache[slot]
            if value in merge_literals:
                refs.append({"pc":hex(follow.address),"slot":hex(slot),"value":value})
    return list({(r["pc"],r["slot"]):r for r in refs}.values())

merge_hits=[]
for addr in starts:
    if not any(cls.split(".")[0] in merge_owner for cls,_ in methods[addr]):continue
    index=bisect.bisect_right(starts,addr)
    if index==len(starts):continue
    size=starts[index]-addr
    if not 0<size<=32768 or size%4:continue
    raw=region(addr,size)
    if raw is None:continue
    ops=list(cs.disasm(raw,addr))
    refs=merge_refs(addr,ops)
    if not refs and addr!=loader_start:continue
    merge_hits.append((addr,refs))
    emit("TEMPLATE_MERGE_LITERAL_REFS",{"address":hex(addr),"metadata":methods[addr],
         "sha256":sha(raw),"refs":refs})
merge_seeds=[addr for addr,refs in merge_hits
             if addr==loader_start or any(r["value"] in ("Template","Templates") for r in refs)]
merge_edges=set()
for addr in merge_seeds[:12]:
    rec=body(addr)
    if not rec:
        # Large loader: print bounded windows and exact branch targets
        # rather than treating an omitted body as absence of references.
        index=bisect.bisect_right(starts,addr)
        raw=region(addr,starts[index]-addr)
        if raw is None:continue
        ops=list(cs.disasm(raw,addr))
        sites={int(r["pc"],16) for a,refs in merge_hits if a==addr for r in refs}
        for i,op in enumerate(ops):
            if op.address not in sites:continue
            excerpt=ops[max(0,i-8):i+25]
            emit("TEMPLATE_MERGE_LOADER_WINDOW",{"owner":hex(addr),"site":hex(op.address),
                 "instructions":[f"{x.address:#x}: {x.mnemonic} {x.op_str}" for x in excerpt]})
            for x in excerpt:
                if x.mnemonic in ("bl","b") and x.op_str.startswith("#0x"):
                    target=int(x.op_str[1:],16)
                    if target in methods:merge_edges.add(target)
    else:
        emit("TEMPLATE_MERGE_LOADER_BODY",rec)
        merge_edges.update(int(c["target"],16) for c in rec["calls"])
# Inspect only direct callees belonging to this loader or the movement
# declaration class. Do not equate any string match with merge semantics.
for addr in sorted(merge_edges-set(merge_seeds)):
    if not any(cls.split(".")[0] in merge_owner|{"IADCIOMJMEI"} for cls,_ in methods[addr]):continue
    rec=body(addr)
    if rec:emit("TEMPLATE_MERGE_DIRECT_CALLEE",rec)
# Follow the exact dispatch sites in AFJBCLJFIAG (0x33488e8).
# Conditions and Locks share HADFEPAOMJC; Events has its own reader.
# FJDELJPLACI is a separate Conditions-related path, not assumed equivalent.
block_merge_targets={
    0x334a510:"Events",
    0x334b5a8:"Conditions/Locks",
    0x334a68c:"Conditions secondary path",
}
block_merge_seen=set(block_merge_targets)
block_merge_frontier=list(block_merge_targets)
# Bound traversal to two levels and only methods of the audited loader.
# The complete call metadata still exposes constructors and generic list helpers.
for depth in range(2):
    next_frontier=[]
    for addr in sorted(block_merge_frontier):
        rec=body(addr)
        if not rec:
            emit("TEMPLATE_BLOCK_READER_MISSING",{"address":hex(addr),"depth":depth})
            continue
        raw=region(addr,rec["size"])
        refs=merge_refs(addr,list(cs.disasm(raw,addr))) if raw is not None else []
        emit("TEMPLATE_BLOCK_READER",dict(rec,depth=depth,
             role=block_merge_targets.get(addr,"loader helper"),literal_refs=refs))
        for call in rec["calls"]:
            target=int(call["target"],16)
            if target in block_merge_seen:continue
            if not any(cls.split(".")[0] in merge_owner for cls,_ in methods[target]):continue
            block_merge_seen.add(target)
            next_frontier.append(target)
    block_merge_frontier=next_frontier
emit("TEMPLATE_BLOCK_READER_SCOPE",{
    "roots":{hex(k):v for k,v in block_merge_targets.items()},
    "discovered":[hex(k) for k in sorted(block_merge_seen)],
    "unexpanded":[hex(k) for k in sorted(block_merge_frontier)],
    "condition_merge_verified":False,"lock_merge_verified":False,
    "event_merge_verified":False})
# Locks are stored at descriptor +0x30 (0x33489fc), distinct from
# Conditions +0x18. Find candidate consumers, not arbitrary 0x30 loads.
# Limit to the movement, actor and candidate registration classes.
lock_owners={"IADCIOMJMEI","HPDIKFPFIEI","GDLFKAADEPJ","NDABNAKKEFE"}
lock_read_sites=[]
for addr in starts:
    if not any(cls.split(".")[0] in lock_owners for cls,_ in methods[addr]):continue
    index=bisect.bisect_right(starts,addr)
    if index==len(starts):continue
    size=starts[index]-addr
    if not 0<size<=16384 or size%4:continue
    raw=region(addr,size)
    if raw is None:continue
    ops=list(cs.disasm(raw,addr))
    for i,op in enumerate(ops):
        if op.mnemonic!="ldr":continue
        match=re.fullmatch(r"(x[0-9]+), \[x[0-9]+, #0x78\]",op.op_str)
        if not match:continue
        reg=match.group(1)
        for k,follow in enumerate(ops[i+1:i+9],i+1):
            if follow.mnemonic=="ldr" and re.fullmatch(r"x[0-9]+, \["+reg+r", #0x30\]",follow.op_str):
                lock_read_sites.append((addr,op.address,follow.address))
                emit("LOCK_DESCRIPTOR_READ_CANDIDATE",{"owner":hex(addr),"metadata":methods[addr],
                     "descriptor_load":hex(op.address),"lock_load":hex(follow.address),
                     "instructions":[f"{x.address:#x}: {x.mnemonic} {x.op_str}" for x in ops[max(0,i-5):k+17]]})
                break
            if follow.mnemonic in ("bl","blr","b","ret") or follow.op_str.startswith(reg+", "):
                break
for addr in sorted({a for a,_,_ in lock_read_sites}):
    rec=body(addr)
    if rec:emit("LOCK_DESCRIPTOR_CONSUMER",rec)
emit("LOCK_DESCRIPTOR_SCOPE",{"owners":sorted(lock_owners),
    "candidate_sites":len(lock_read_sites),"candidate_methods":len({a for a,_,_ in lock_read_sites}),
    "descriptor_offset":"0x78","lock_offset":"0x30",
    "registration_verified":False,"runtime_execution_verified":False})
# The previous bounded descriptor scan found no direct reads in four
# classes. The shared evaluator accepts an explicit list in x2, so look
# for its exact direct callers across executable segments, including
# registration and equipment/UI owners outside the four-class scope.
lock_eval_target=0x33eebc8
lock_eval_inbound=defaultdict(list)
for off,va,length in segments:
    for i,(word,) in enumerate(struct.iter_unpack("<I",memoryview(elf)[off:off+length-length%4])):
        if word&0x7c000000!=0x14000000:continue
        imm=word&0x03ffffff
        if imm&0x02000000:imm-=0x04000000
        pc=va+i*4
        if pc+imm*4!=lock_eval_target:continue
        k=bisect.bisect_right(starts,pc)-1
        if k>=0:lock_eval_inbound[starts[k]].append(pc)
for owner,sites in sorted(lock_eval_inbound.items()):
    rec=body(owner)
    if not rec:
        emit("LOCK_EVAL_CALLER_MISSING",{"owner":hex(owner),"sites":[hex(pc) for pc in sites]})
        continue
    for pc in sites:
        prefix=f"{pc:#x}:"
        ix=next((i for i,line in enumerate(rec["instructions"]) if line.startswith(prefix)),None)
        if ix is None:continue
        emit("LOCK_EVAL_CALLSITE",{"owner":hex(owner),"metadata":methods[owner],
             "site":hex(pc),"sha256":rec["sha256"],
             "instructions":rec["instructions"][max(0,ix-28):ix+9]})
    if len(lock_eval_inbound)<=24:emit("LOCK_EVAL_CALLER_BODY",rec)
emit("LOCK_EVAL_SCOPE",{"target":hex(lock_eval_target),
     "direct_callers":len(lock_eval_inbound),"direct_sites":sum(map(len,lock_eval_inbound.values())),
     "indirect_calls_resolved":False,"explicit_lock_argument_verified":False})
emit("TEMPLATE_MERGE_SCOPE",{"loader":hex(loader_start),"owners":sorted(merge_owner),
     "literal_methods":len(merge_hits),"template_seed_methods":[hex(a) for a in merge_seeds],
     "direct_edges":len(merge_edges),"merge_order_verified":False,
     "condition_merge_verified":False,"lock_merge_verified":False,
     "event_merge_verified":False,"live_selection_verified":False})

# Search beyond the four originally inspected classes. First use the exact
# ARM64 LDR X unsigned-offset encodings, then inspect candidate windows.
# A matching offset pair is not proof of descriptor identity or execution.
registration_pairs=defaultdict(set)
registration_typed=defaultdict(set)
registration_skipped=0
for addr in starts:
    idx=bisect.bisect_right(starts,addr)
    if idx==len(starts):continue
    size=starts[idx]-addr
    if not 0<size<=16384 or size%4:
        registration_skipped+=1
        continue
    raw=region(addr,size)
    if raw is None:continue
    descriptor_typed=any("AGKMAEOHMHG" in cls or "AGKMAEOHMHG" in sig
                         for cls,sig in methods[addr])
    recent={}
    for i,(word,) in enumerate(struct.iter_unpack("<I",raw)):
        pc=addr+i*4
        if word&0xffc00000!=0xf9400000:continue
        offset=((word>>10)&0xfff)*8
        src=(word>>5)&31
        dst=word&31
        if offset==0x30:
            if descriptor_typed:registration_typed[addr].add(pc)
            prev=recent.get(src)
            if prev is not None and 0<pc-prev<=32:
                registration_pairs[addr].add((prev,pc))
        recent.pop(dst,None)
        if offset==0x78 and dst!=31:recent[dst]=pc
# Print metadata and exact windows; register provenance and branch reachability
# still need review (including non-LDR writes and aliasing).
registration_candidates=set(registration_pairs)|set(registration_typed)
for addr in sorted(registration_candidates):
    rec=body(addr)
    if not rec:continue
    windows=[]
    for first,last in sorted(registration_pairs.get(addr,set())):
        ix=next((i for i,line in enumerate(rec["instructions"])
                 if line.startswith(f"{last:#x}:")),None)
        if ix is not None:
            windows.append({"descriptor_load":hex(first),"lock_load":hex(last),
                "instructions":rec["instructions"][max(0,ix-12):ix+12]})
    for pc in sorted(registration_typed.get(addr,set())):
        ix=next((i for i,line in enumerate(rec["instructions"])
                 if line.startswith(f"{pc:#x}:")),None)
        if ix is not None:
            windows.append({"typed_offset_load":hex(pc),
                "instructions":rec["instructions"][max(0,ix-8):ix+12]})
    emit("LOCK_REGISTRATION_READ_CANDIDATE",{"address":hex(addr),
         "metadata":methods[addr],"sha256":rec["sha256"],"windows":windows})
# Recover exact incoming branches to the candidates and to the known
# movement callback-registration entry. No assumption that equipment
# changes are connected until the caller bodies establish the route.
registration_roots=registration_candidates|{0x346f19c}
registration_inbound=defaultdict(set)
for off,va,length in segments:
    for i,(word,) in enumerate(struct.iter_unpack("<I",memoryview(elf)[off:off+length-length%4])):
        if word&0x7c000000!=0x14000000:continue
        imm=word&0x03ffffff
        if imm&0x02000000:imm-=0x04000000
        pc=va+i*4
        target=pc+imm*4
        if target not in registration_roots:continue
        k=bisect.bisect_right(starts,pc)-1
        if k>=0 and starts[k]!=target:
            registration_inbound[target].add((starts[k],pc))
for target,sites in sorted(registration_inbound.items()):
    emit("LOCK_REGISTRATION_INBOUND",{"target":hex(target),
        "sites":[{"owner":hex(owner),"site":hex(pc),"metadata":methods[owner]}
                 for owner,pc in sorted(sites)]})
emit("LOCK_REGISTRATION_SCOPE",{"offset_pair_methods":len(registration_pairs),
    "typed_offset_methods":len(registration_typed),"bounded_methods_skipped":registration_skipped,
    "incoming_direct_sites":sum(map(len,registration_inbound.values())),
    "callback_registration_root":"0x346f19c",
    "register_provenance_verified":False,"equipment_route_verified":False,
    "indirect_calls_resolved":False,"lock_execution_verified":False})

# Follow callers of the registration consumers one additional level.
# Prioritize the known callback entry and typed descriptor candidates.
# All edges must be decoded as direct B/BL instructions by body(); raw
# segment matches alone may be data, padding, or an adjacent method.
registration_first_edges=defaultdict(set)
registration_body_cache={}
def registration_edge(owner,pc,target):
    if owner not in registration_body_cache:
        registration_body_cache[owner]=body(owner)
    rec=registration_body_cache[owner]
    if not rec:return None
    if not any(call["pc"]==hex(pc) and call["target"]==hex(target)
               for call in rec["calls"]):return None
    ix=next((i for i,line in enumerate(rec["instructions"])
             if line.startswith(f"{pc:#x}:")),None)
    if ix is None:return None
    return {"owner":hex(owner),"site":hex(pc),"target":hex(target),
            "metadata":methods[owner],"sha256":rec["sha256"],
            "instruction":rec["instructions"][ix],
            "window":rec["instructions"][max(0,ix-8):ix+5]}

registration_ranked_edges=sorted(
    ((target,owner,pc) for target,sites in registration_inbound.items()
     for owner,pc in sites),
    key=lambda edge:(edge[0] not in {0x31d19e0,0x333ec84,0x333f718},
                     edge[0]!=0x346f19c,
                     edge[0] not in registration_typed,edge))
registration_first_limit=128
for target,owner,pc in registration_ranked_edges[:registration_first_limit]:
    edge=registration_edge(owner,pc,target)
    if edge:
        registration_first_edges[owner].add((target,pc))
        emit("LOCK_REGISTRATION_FIRST_HOP_EDGE",edge)

registration_second_limit=64
registration_second_owners=sorted(registration_first_edges,
    key=lambda owner:(not any(target==0x346f19c
                          for target,_ in registration_first_edges[owner]),
                      not any(target in registration_typed
                          for target,_ in registration_first_edges[owner]),owner))
registration_second_roots=set(registration_second_owners[:registration_second_limit])
registration_second_sites=defaultdict(set)
if registration_second_roots:
    for off,va,length in segments:
        for i,(word,) in enumerate(struct.iter_unpack("<I",memoryview(elf)[off:off+length-length%4])):
            if word&0x7c000000!=0x14000000:continue
            imm=word&0x03ffffff
            if imm&0x02000000:imm-=0x04000000
            pc=va+i*4
            target=pc+imm*4
            if target not in registration_second_roots:continue
            k=bisect.bisect_right(starts,pc)-1
            if k>=0 and starts[k]!=target:
                registration_second_sites[target].add((starts[k],pc))
registration_second_edges=sorted(
    (mid,owner,pc) for mid,sites in registration_second_sites.items()
    for owner,pc in sites)
registration_second_edge_limit=128
registration_verified_chains=0
for mid,owner,pc in registration_second_edges[:registration_second_edge_limit]:
    edge=registration_edge(owner,pc,mid)
    if not edge:continue
    for target,first_pc in sorted(registration_first_edges[mid]):
        # A two-edge call-graph route is not proof of execution order,
        # object identity, equipment changes, or the Locks predicate.
        if owner==target:continue
        registration_verified_chains+=1
        emit("LOCK_REGISTRATION_SECOND_HOP_CHAIN",{
            "upper_edge":edge,"intermediate":hex(mid),
            "lower_site":hex(first_pc),"candidate":hex(target),
            "candidate_metadata":methods[target]})
emit("LOCK_REGISTRATION_SECOND_HOP_SCOPE",{
    "first_raw_edges":len(registration_ranked_edges),
    "first_edges_inspected":min(len(registration_ranked_edges),registration_first_limit),
    "first_verified_edges":sum(map(len,registration_first_edges.values())),
    "intermediate_methods":len(registration_second_owners),
    "intermediate_methods_scanned":len(registration_second_roots),
    "second_raw_edges":len(registration_second_edges),
    "second_edges_inspected":min(len(registration_second_edges),registration_second_edge_limit),
    "verified_direct_call_graph_chains":registration_verified_chains,
    "truncated":len(registration_ranked_edges)>registration_first_limit
                or len(registration_second_owners)>registration_second_limit
                or len(registration_second_edges)>registration_second_edge_limit,
    "equipment_route_verified":False,"lock_execution_verified":False,
    "indirect_calls_resolved":False})

# Run 47633193464 confirmed the same explicit x2 list argument and
# boolean result branch at these three sites. Pin the observed sequences
# before interpreting the callee; do not infer equipment timing yet.
explicit_lock_sites=(
    (0x31d19e0,0x31d1ea8,0x31d1ebc,0x31d1ec0,0x31d1e5c),
    (0x333ec84,0x333ee4c,0x333ee60,0x333ee64,0x333ee2c),
    (0x333f718,0x333fa7c,0x333fa90,0x333fa94,0x333fa5c),
)
for owner,load,call,branch,target in explicit_lock_sites:
    rec=body(owner)
    assert rec,hex(owner)
    expected=(
        f"{load:#x}: ldr x2, [x8, #0x30]",
        f"{call:#x}: bl #0x33ee010",
        f"{branch:#x}: tbz w0, #0, #{target:#x}",
    )
    for instruction in expected:
        assert instruction in rec["instructions"],instruction
    emit("LOCK_EXPLICIT_EVALUATOR_SITE",{
        "owner":hex(owner),"metadata":methods[owner],
        "sha256":rec["sha256"],"instructions":expected})
explicit_lock_body=body(0x33ee010)
assert explicit_lock_body,"explicit Locks evaluator body unavailable"
emit("LOCK_EXPLICIT_EVALUATOR_BODY",explicit_lock_body)
emit("LOCK_EXPLICIT_EVALUATOR_SCOPE",{
    "address":"0x33ee010","explicit_list_sites":len(explicit_lock_sites),
    "caller_result_branch_verified":True,
    "predicate_semantics_verified":False,"equipment_route_verified":False,
    "rust_runtime_parity_verified":False})

# The explicit evaluator is now byte-pinned (run 47633441066). Resolve
# its virtual predicate family using dump.cs declarations and generated
# vtables, rather than assigning a slot number from an assumed class ABI.
assert explicit_lock_body["sha256"]=="eee20ed1b96138c6afb968a88555e6b398743bbef6fcd93f45bb6bfe8d3553d7"
for instruction in ("0x33ee104: ldp x9, x2, [x8, #0x188]",
                    "0x33ee108: mov x1, x19",
                    "0x33ee10c: blr x9",
                    "0x33ee110: tbnz w0, #0, #0x33ee0e8"):
    assert instruction in explicit_lock_body["instructions"],instruction
predicate_base="PHIBLBGGKJO"
predicate_class_re=re.compile(r"^\s*(?:(?:public|private|internal|protected|sealed|abstract|static|partial|new)\s+)*(?:class|struct)\s+([\w.$<>]+)(?:\s*:\s*([^/{]+))?\s*(?://.*)?$")
predicate_classes=defaultdict(set)
predicate_decl_rows=defaultdict(list)
predicate_owner=None
predicate_rva=None
predicate_slot=None
for line in dump.splitlines():
    decl=predicate_class_re.match(line)
    if decl:
        predicate_owner=decl.group(1)
        if decl.group(2):
            predicate_classes[predicate_owner].update(
                x.strip() for x in decl.group(2).split(",") if x.strip())
        else:predicate_classes[predicate_owner]
        predicate_rva=None
        predicate_slot=None
        continue
    rva=re.search(r"//\s*RVA:\s*(0x[0-9a-fA-F]+|-1)\s+Offset:\s*\S+\s+VA:\s*(0x[0-9a-fA-F]+|-1)",line)
    if rva:
        predicate_rva=int(rva.group(2),16) if rva.group(2)!="-1" else 0
        slot_match=re.search(r"Slot:\s*(\d+)",line)
        predicate_slot=int(slot_match.group(1)) if slot_match else None
        continue
    if predicate_rva is None or not line.strip() or line.lstrip().startswith(("//","[")):
        continue
    if predicate_owner and "(" in line:
        predicate_decl_rows[predicate_owner].append({
            "address":hex(predicate_rva),"slot":predicate_slot,"signature":line.strip()})
    predicate_rva=None
    predicate_slot=None
predicate_family={predicate_base}
while True:
    additions={cls for cls,bases in predicate_classes.items()
               if bases&predicate_family}-predicate_family
    if not additions:break
    predicate_family.update(additions)
def predicate_context_bool(row):
    return bool(re.search(r"\bbool\s+\w+\s*\(\s*HEJIMFJIGDE\b",row["signature"]))
predicate_base_rows=[row for row in predicate_decl_rows[predicate_base]
                     if predicate_context_bool(row)]
predicate_slots={row["slot"] for row in predicate_base_rows if row["slot"] is not None}
emit("LOCK_PREDICATE_BASE_DECLARATION",{
    "owner":predicate_base,"rows":predicate_base_rows,
    "context_type":"HEJIMFJIGDE","class_offset":"0x188"})
predicate_header=p/"dump/il2cpp.h"
predicate_vtables=0
predicate_candidates=[]
for cls in sorted(predicate_family):
    rows=[row for row in predicate_decl_rows[cls]
          if predicate_context_bool(row) or
          (row["slot"] is not None and row["slot"] in predicate_slots)]
    emit("LOCK_PREDICATE_CLASS",{"owner":cls,"bases":sorted(predicate_classes[cls]),"rows":rows})
    for row in rows:
        addr=int(row["address"],16)
        if addr in methods:predicate_candidates.append((cls,addr,row))
if predicate_header.is_file():
    predicate_header_text=predicate_header.read_text(encoding="utf-8",errors="replace")
    # Inspect the base vtable and class layout exactly as generated.
    # No offset-to-slot conversion is asserted here.
    for cls in sorted(predicate_family)[:64]:
        vt=re.search(r"struct\s+"+re.escape(cls)+r"_VTable\s*\{(.*?)\};",
                     predicate_header_text,re.S)
        if vt:
            predicate_vtables+=1
            emit("LOCK_PREDICATE_VTABLE",{"owner":cls,"entries":vt.group(1).strip().splitlines()[:32]})
    for cls in ("Il2CppType","VirtualInvokeData","Il2CppClass_1","Il2CppClass_2",predicate_base+"_c"):
        layout=re.search(r"struct\s+"+re.escape(cls)+r"\s*\{(.*?)\};",predicate_header_text,re.S)
        if layout:emit("LOCK_PREDICATE_LAYOUT",{"name":cls,"fields":layout.group(1).strip().splitlines()[:80]})
predicate_body_limit=64
predicate_addresses=sorted({addr for _,addr,_ in predicate_candidates})
for addr in predicate_addresses[:predicate_body_limit]:
    rec=body(addr)
    if rec:emit("LOCK_PREDICATE_VIRTUAL_BODY",rec)
# Inspect the three known Locks-filter routes, including the actor
# method reached from EFEBLAILCLI; these are direct call graph evidence,
# not a verified equipment-change event.
for addr in (0x31d1888,0x31d19e0,0x333e8e0,0x333ec84,0x333f718,
             0x339ba2c,0x33a4468,0x33a82a0):
    rec=body(addr)
    if rec:emit("LOCK_PREDICATE_REGISTRATION_ROUTE",rec)
emit("LOCK_PREDICATE_VIRTUAL_SCOPE",{
    "family_size":len(predicate_family),"base_slots":sorted(predicate_slots),
    "candidate_bodies":len(predicate_addresses),"body_limit":predicate_body_limit,
    "vtables_found":predicate_vtables,"slot_offset_verified":False,
    "perk_identity_verified":False,"item_identity_verified":False,
    "equipment_route_verified":False})

# The block reader calls the predicate factory with each XML node.
# Establish the mapping from authored tag to concrete class before
# attributing any virtual predicate implementation to Perk or Item.
lock_factory_addr=0x3193688
lock_reader=body(0x334a830)
assert lock_reader and any(c["target"]==hex(lock_factory_addr)
                           for c in lock_reader["calls"])
lock_xml_shapes=defaultdict(set)
lock_xml_counts=defaultdict(int)
for container in root.iter("Locks"):
    for node in container.iter():
        if node is container:continue
        lock_xml_counts[node.tag]+=1
        lock_xml_shapes[node.tag].add(tuple(sorted(node.attrib)))
emit("LOCK_XML_TAG_INVENTORY",{
    "tags":[{"tag":tag,"count":lock_xml_counts[tag],
             "attribute_shapes":[list(shape) for shape in sorted(lock_xml_shapes[tag])]}
            for tag in sorted(lock_xml_counts)]})
# Reuse the audited literal decoder for the exact tag names only.
# Restore its original filter when the scoped factory scan finishes.
lock_factory_old_literals=set(merge_literals)
merge_literals.update(lock_xml_counts)
merge_literals.update(("Perk","Item"))
lock_factory_frontier={lock_factory_addr}
lock_factory_seen=set()
lock_factory_ref_count=0
lock_factory_limit=24
try:
    for depth in range(2):
        next_factory_frontier=set()
        for addr in sorted(lock_factory_frontier-lock_factory_seen):
            if len(lock_factory_seen)>=lock_factory_limit:break
            lock_factory_seen.add(addr)
            idx=bisect.bisect_right(starts,addr)
            if idx==len(starts):continue
            size=starts[idx]-addr
            if not 0<size<=65536 or size%4:
                emit("LOCK_XML_FACTORY_BODY_LIMIT",{"address":hex(addr),"size":size})
                continue
            raw=region(addr,size)
            if raw is None:continue
            ops=list(cs.disasm(raw,addr))
            refs=[ref for ref in merge_refs(addr,ops)
                  if ref["value"] in lock_xml_counts or ref["value"] in ("Perk","Item")]
            lock_factory_ref_count+=len(refs)
            if addr==lock_factory_addr or refs:
                emit("LOCK_XML_FACTORY_METHOD",{"address":hex(addr),
                    "metadata":methods[addr],"sha256":sha(raw),"size":size,
                    "depth":depth,"literal_refs":refs})
            rec=body(addr)
            if rec and (addr==lock_factory_addr or refs):
                emit("LOCK_XML_FACTORY_BODY",rec)
            for ref in refs:
                ix=next((i for i,op in enumerate(ops)
                         if op.address==int(ref["pc"],16)),None)
                if ix is None:continue
                emit("LOCK_XML_FACTORY_TAG_WINDOW",{
                    "address":hex(addr),"ref":ref,"instructions":[
                        f"{op.address:#x}: {op.mnemonic} {op.op_str}"
                        for op in ops[max(0,ix-8):ix+48]]})
            for op in ops:
                if op.mnemonic not in ("b","bl") or not op.op_str.startswith("#0x"):continue
                target=int(op.op_str[1:],16)
                if target not in methods:continue
                if any(cls in predicate_family or cls=="HDIJJAKNDAK"
                       for cls,_ in methods[target]):
                    next_factory_frontier.add(target)
                    emit("LOCK_XML_FACTORY_TYPED_EDGE",{
                        "owner":hex(addr),"site":hex(op.address),
                        "target":hex(target),"metadata":methods[target]})
        lock_factory_frontier=next_factory_frontier
finally:
    merge_literals.clear()
    merge_literals.update(lock_factory_old_literals)
emit("LOCK_XML_FACTORY_SCOPE",{
    "factory":hex(lock_factory_addr),"reader_edge_verified":True,
    "methods_inspected":len(lock_factory_seen),"body_limit":lock_factory_limit,
    "tag_literal_refs":lock_factory_ref_count,
    "unexpanded":[hex(addr) for addr in sorted(lock_factory_frontier-lock_factory_seen)],
    "perk_class_identity_verified":False,"item_class_identity_verified":False,
    "virtual_predicate_semantics_verified":False})

# Run 47633994068 established slot 5 for the context-only bool
# overload and generated a VTable for every predicate-family class.
# The same method name also occurs at slot 6; do not conflate overloads.
assert predicate_slots=={5},predicate_slots
assert len(predicate_base_rows)==1
assert predicate_base_rows[0]["address"]=="0x33875fc"
slot5_rows=[]
if predicate_header.is_file():
    for cls in sorted(predicate_family):
        vt=re.search(r"struct\s+"+re.escape(cls)+r"_VTable\s*\{(.*?)\};",
                     predicate_header_text,re.S)
        if not vt:continue
        entries=re.findall(r"VirtualInvokeData\s+_(\d+)_(\w+)\s*;",vt.group(1))
        by_slot={int(slot):name for slot,name in entries}
        assert by_slot.get(5)=="HGMAFEPKKGB",(cls,by_slot)
        slot5_rows.append(cls)
emit("LOCK_PREDICATE_SLOT5_EVIDENCE",{
    "base":"PHIBLBGGKJO","slot":5,"method":"HGMAFEPKKGB",
    "base_address":"0x33875fc","vtables_verified":len(slot5_rows),
    "dispatch_instruction":"0x33ee104: ldp x9, x2, [x8, #0x188]",
    "context_only_overload_verified":True})
# Check XML load methods on this exact family. These are distinct from
# the slot 5 evaluator. Collect literal names and constructor fields
# for matching against the factory's tag-specific creation branches.
lock_parser_literals={"Name","Type","SubType","Not","Player","Level","Perk","Item"}
lock_parser_saved=set(merge_literals)
merge_literals.update(lock_parser_literals)
lock_parser_count=0
try:
    for cls in sorted(predicate_family):
        for addr in sorted(a for a,rows in methods.items()
                           if any(owner==cls and "XmlNode" in sig
                                  for owner,sig in rows)):
            rec=body(addr)
            if not rec:continue
            raw=region(addr,rec["size"])
            if raw is None:continue
            refs=[ref for ref in merge_refs(addr,list(cs.disasm(raw,addr)))
                  if ref["value"] in lock_parser_literals]
            if not refs:continue
            lock_parser_count+=1
            emit("LOCK_PREDICATE_XML_PARSER",{
                "owner":cls,"address":hex(addr),"sha256":rec["sha256"],
                "metadata":methods[addr],"refs":refs,"calls":rec["calls"],
                "instructions":rec["instructions"]})
finally:
    merge_literals.clear()
    merge_literals.update(lock_parser_saved)
# Pin and inspect the candidate that actually consumes a perk-shaped
# object list. This relationship alone does not establish its XML tag.
for addr in (0x346bd54,0x346baf8,0x339aa60,0x339acc0,0x33879a0):
    rec=body(addr)
    if rec:emit("LOCK_PREDICATE_OWNERSHIP_CANDIDATE",rec)
emit("LOCK_PREDICATE_XML_PARSER_SCOPE",{
    "parsers_with_relevant_literals":lock_parser_count,
    "ownership_candidate":"0x346bd54","ownership_list_helper":"0x346baf8",
    "perk_tag_mapping_verified":False,"item_tag_mapping_verified":False,
    "equipment_route_verified":False})

# Run 47634143191 recovered the tag-to-enum converter and a 25-entry
# byte jump table. Decode the actual case targets, not source-order
# constructor guesses or a literal named Perk inside another parser.
lock_factory_rec=body(0x3193688)
assert lock_factory_rec and lock_factory_rec["sha256"]=="e4c47368842909655208cbcbbfd95c1970d9cf7b2f6190aed7fdd8d88b200431"
for instruction in ("0x3193820: bl #0x33387a8",
                    "0x3193824: sub w8, w0, #1",
                    "0x3193828: cmp w8, #0x18",
                    "0x3193830: adrp x9, #0xd0d000",
                    "0x3193834: add x9, x9, #0x57d",
                    "0x3193838: adr x10, #0x3193848",
                    "0x319383c: ldrb w11, [x9, x8]",
                    "0x3193840: add x10, x10, x11, lsl #2",
                    "0x3193844: br x10"):
    assert instruction in lock_factory_rec["instructions"],instruction
lock_enum_rows=[]
for enum_match in re.finditer(r"(?m)^[^\n;]*\benum\s+(?:PHIBLBGGKJO\.)?KOHLDMEOMMG\b[^\n]*\n\s*\{",dump):
    enum_end=dump.find("}",enum_match.end())
    if enum_end<0:continue
    for name,value in re.findall(r"(?m)^\s*public\s+const\s+\S+\s+(\w+)\s*=\s*(-?(?:0x[0-9a-fA-F]+|\d+))\s*;",dump[enum_match.end():enum_end]):
        lock_enum_rows.append({"name":name,"value":int(value,0)})
emit("LOCK_FACTORY_ENUM_DECLARATION",{"rows":lock_enum_rows})
lock_tag_converter=body(0x33387a8)
if lock_tag_converter:emit("LOCK_FACTORY_TAG_CONVERTER",lock_tag_converter)
lock_case_table=file_region(0xd0d57d,25)
assert lock_case_table is not None and len(lock_case_table)==25
lock_case_targets=[0x3193848+offset*4 for offset in lock_case_table]
lock_factory_ops=list(cs.disasm(region(0x3193688,lock_factory_rec["size"]),0x3193688))
lock_factory_op_index={op.address:i for i,op in enumerate(lock_factory_ops)}
lock_case_candidates={}
for index,target in enumerate(lock_case_targets):
    assert target in lock_factory_op_index,hex(target)
    ix=lock_factory_op_index[target]
    window=[]
    constructors=[]
    # Cases may share a tail; stop on the first unconditional transfer.
    for op in lock_factory_ops[ix:ix+24]:
        window.append(f"{op.address:#x}: {op.mnemonic} {op.op_str}")
        if op.mnemonic in ("b","bl") and op.op_str.startswith("#0x"):
            destination=int(op.op_str[1:],16)
            for cls,sig in methods.get(destination,[]):
                if cls in predicate_family and ".ctor(" in sig:
                    constructors.append({"address":hex(destination),"owner":cls,"signature":sig})
        if op.mnemonic in ("b","br","ret"):break
    lock_case_candidates[index+1]=constructors
    emit("LOCK_FACTORY_ENUM_CASE",{"value":index+1,"target":hex(target),
        "enum_names":[r["name"] for r in lock_enum_rows if r["value"]==index+1],
        "constructors":constructors,"instructions":window})
emit("LOCK_FACTORY_ENUM_CASE_SCOPE",{
    "table_address":"0xd0d57d","table_sha256":sha(lock_case_table),
    "case_count":len(lock_case_targets),"enum_rows":len(lock_enum_rows),
    "cases_with_direct_constructors":sum(bool(v) for v in lock_case_candidates.values()),
    "tag_converter_address":"0x33387a8",
    "perk_mapping_verified":False,"item_mapping_verified":False,
    "operator_mapping_verified":False,"screen_mapping_verified":False})

# The constructor with a child predicate list reads XML Type and stores
# the result of a string comparison in +0x28. Its virtual evaluator
# enumerates children in order and short-circuits on the decisive result.
# Resolve the exact comparison literal before mapping XML And/Or.
lock_operator_pins={
    0x303c6b8:"9a9bcb8b90373062836e3f84807de8e668ebfa331ad04a929f5fb476b54e797e",
    0x303c528:"7e93cea43265b56475aee77bc3dea5eb537358772b364b240c1b7ffdb58074b3",
    0x303c7e4:"5b805e6736c7b11f8086d7760e2bc8a9cbf356aaeccff0246e7a02b7200db45d",
}
for addr,digest in lock_operator_pins.items():
    rec=body(addr)
    assert rec and rec["sha256"]==digest,hex(addr)
    emit("LOCK_OPERATOR_BODY",rec)
for address,expected in (
    (0x303c6b8,("0x303c7ac: bl #0x2d0db3c","0x303c7b4: str w8, [x20, #0x28]",
                "0x303c7b8: str x19, [x20, #0x30]")),
    (0x303c528,("0x303c5d4: ldp x9, x2, [x8, #0x188]",
                "0x303c5e8: tbz w0, #0, #0x303c5f8",
                "0x303c5ec: cmp w8, #1","0x303c5f8: cbnz w8, #0x303c5b8",
                "0x303c620: cset w21, eq")),
    (0x303c7e4,("0x303c7fc: eor w8, w0, w8",)),
):
    rec=body(address)
    for instruction in expected:assert instruction in rec["instructions"],instruction
lock_operator_literal=resolve_literal(0x40baa78)
emit("LOCK_OPERATOR_COMPARE_LITERAL",lock_operator_literal)
lock_operator_shapes=defaultdict(int)
lock_leaf_values=defaultdict(int)
for container in root.iter("Locks"):
    for node in container.iter():
        if node.tag=="Operator":
            lock_operator_shapes[(node.get("Type"),node.get("Not"),
                                 tuple(child.tag for child in node))]+=1
        elif node.tag in ("Item","Perk","Screen"):
            for attr in ("Type","Player","SubType") if node.tag!="Screen" else ("Name",):
                if attr in node.attrib:lock_leaf_values[(node.tag,attr,node.get(attr))]+=1
emit("LOCK_OPERATOR_XML_SHAPES",{
    "rows":[{"type":kind,"not":neg,"children":list(children),"count":count}
            for (kind,neg,children),count in sorted(lock_operator_shapes.items(),key=lambda x:repr(x[0]))]})
emit("LOCK_LEAF_CONTEXT_VALUES",{
    "rows":[{"tag":tag,"attribute":attr,"value":value,"count":count}
            for (tag,attr,value),count in sorted(lock_leaf_values.items())]})
emit("LOCK_OPERATOR_ORDER_SCOPE",{
    "candidate_owner":"PLDKCFEKJIG","constructor":"0x303c6b8",
    "evaluator":"0x303c528","virtual_wrapper":"0x303c7e4",
    "comparison_literal":lock_operator_literal["value"],
    "mode_zero_short_circuits_on_false":True,
    "mode_one_short_circuits_on_true":True,
    "empty_mode_zero_result":True,"empty_mode_one_result":False,
    "xml_operator_type_binding_verified":lock_operator_literal["value"]=="Or",
    "leaf_context_verified":False,"runtime_registration_verified":False})


# Narrow Locks context audit: the native Screen compares the context enum,
# while Perk selects one of seven routes before searching exact names.
# Keep these routes separate from the Rust profile's partial ownership list.
for addr, expected in (
    (0x3315f98, ("0x3315fa0: ldr w8, [x1, #0x80]",
                 "0x3315fa4: ldr w9, [x0, #0x28]",
                 "0x3315fbc: eor w0, w8, w9")),
    (0x346bd54, ("0x346bd90: ldr x1, [x20, #0xf8]",
                  "0x346bdf0: ldr x1, [x20, #0x100]",
                  "0x346be80: b #0x33879a0")),
    (0x346baf8, ("0x346bbc8: ldr x0, [x19, #0x28]",
                  "0x346bbcc: ldr x1, [x8, #0x40]",
                  "0x346bbd4: bl #0x2d0db3c")),
):
    rec=body(addr)
    assert rec, hex(addr)
    for instruction in expected:
        assert instruction in rec["instructions"], instruction
    emit("LOCK_CONTEXT_EVALUATOR",rec)
perk_table=file_region(0xd0d9b4,7)
assert perk_table is not None and len(perk_table)==7
emit("LOCK_PERK_CONTEXT_SWITCH",{
    "table_address":"0xd0d9b4","targets":[{"value":i+1,"target":hex(0x346bd8c+4*v)}
    for i,v in enumerate(perk_table)],"sha256":sha(perk_table)})
# Dump just the relevant enum declarations and the predicate constructors;
# this avoids inferring Screen or Player from the host UI names.
for enum_name in ("BICIDADPEHA","MGLFEINFCFJ"):
    match=re.search(r"(?m)^[^\n;]*\benum\s+"+enum_name+r"\b[^\n]*\n\s*\{",dump)
    if match:
        end=dump.find("}",match.end())
        if end>=0:
            emit("LOCK_CONTEXT_ENUM",{"name":enum_name,"declaration":dump[match.start():end+1]})
for address, rows in sorted(methods.items()):
    for owner, signature in rows:
        if owner in ("KBBGGODDINK","DCCFCAECJII","DOAHILAHKHB") and ".ctor(" in signature:
            rec=body(address)
            if rec:emit("LOCK_CONTEXT_CONSTRUCTOR",rec)
# Inspect the actual equipment list argument and context writes at each
# already identified registration entry point, without expanding the graph.
for address in (0x333ec84,0x333f718,0x346f19c,0x333d94c):
    rec=body(address)
    if rec:emit("LOCK_CONTEXT_REGISTRATION_BODY",rec)
emit("LOCK_CONTEXT_XML_SCREENS",{"names":sorted({node.get("Name") for container in root.iter("Locks")
    for node in container.iter("Screen") if node.get("Name") is not None})})


# Resolve the Screen constructor's XML-name converter, not just the enum
# declaration: its default and comparison branches are part of parity.
screen_converter=body(0x3315cac)
assert screen_converter
screen_names={node.get("Name") for container in root.iter("Locks")
              for node in container.iter("Screen") if node.get("Name") is not None}
saved_screen_literals=set(merge_literals)
merge_literals.update(screen_names|{"None","GeneralMenu","Name","Player","Me","Enemy","Both","Any","Or","And"})
try:
    for address in (0x3315cac,0x3315c00,0x346bca8,0x2fb722c):
        record=body(address)
        assert record, hex(address)
        ops=list(cs.disasm(region(address,record["size"]),address))
        emit("LOCK_CONTEXT_XML_BINDING",dict(record,literal_refs=merge_refs(address,ops)))
finally:
    merge_literals.clear()
    merge_literals.update(saved_screen_literals)
# Keep registration input evidence explicit: live actor screen and
# item list are copied before evaluation, not taken from a key snapshot.
reg_record=body(0x333f718)
assert reg_record
for instruction in ("0x333f96c: str x0, [x24, #0x20]!",
                    "0x333f9a8: str w8, [x21, #0x80]",
                    "0x333f9e0: str x1, [x20, #0xf8]!",
                    "0x333fa90: bl #0x33ee010",
                    "0x333fa94: tbz w0, #0, #0x333fa5c"):
    assert instruction in reg_record["instructions"], instruction
emit("LOCK_CONTEXT_REGISTRATION_BINDING",{"entry":"0x333f718",
    "equipment_offset":"0x20","screen_offset":"0x80","perk_offset":"0xf8",
    "lock_evaluator":"0x33ee010","reject_branch":"0x333fa94"})


# Locks: trace only the exact virtual item-list producer, the Perk list
# getter, and the base predicate XML Player field. Do not equate an
# inventory or a list of purchased perks with these registration lists.
for cls in ("HPDIKFPFIEI","EFPINIIBPLJ","GAIOKEPOMOD","JCOBHBPIHCP","PHIBLBGGKJO"):
    decl=perk_class_declaration(cls)
    if decl:
        fields=[line.strip() for line in decl.splitlines() if re.search(r"// 0x[0-9A-Fa-f]+$",line)]
        emit("LOCK_PRODUCER_CLASS",{"name":cls,"fields":fields,"signature":decl.splitlines()[0]})
# Slot 5 in the generated IL2CPP table is class+0x188.
# Locate overrides by their exact return type, not guessed method names.
for address, rows in sorted(methods.items()):
    for owner, signature in rows:
        if re.search(r"\bList<GAIOKEPOMOD>\s+\w+\(",signature):
            if "virtual" not in signature and "override" not in signature and owner!="EFPINIIBPLJ":
                continue
            rec=body(address)
            if rec:emit("LOCK_ITEM_LIST_PRODUCER",rec)
for address in (0x316a910,0x33879d4,0x339acc0,0x339aa60,0x333f718):
    rec=body(address)
    if rec:emit("LOCK_PERK_LIST_PRODUCER",rec)
# Resolve the base XML Player parsing and enum values with a narrow
# class-scoped scan. Not is applied by the virtual predicate, not here.
base_decl=perk_class_declaration("PHIBLBGGKJO")
if base_decl:
    emit("LOCK_BASE_DECLARATION",{"declaration":base_decl})
old_lock_literals=set(merge_literals)
merge_literals.update({"Player","Me","Enemy","Both","Any","Not","Name","Type","SubType"})
try:
    for address, rows in sorted(methods.items()):
        if not any(owner=="PHIBLBGGKJO" for owner,_ in rows):continue
        rec=body(address)
        if not rec:continue
        refs=merge_refs(address,list(cs.disasm(region(address,rec["size"]),address)))
        if refs or address==0x33879d4:
            emit("LOCK_BASE_XML_PLAYER",dict(rec,literal_refs=refs))
finally:
    merge_literals.clear()
    merge_literals.update(old_lock_literals)


# Decode the base Player converter called by PHIBLBGKJO's XML parser.
# Route names are not inferred from the order of the native jump table.
player_converter=body(0x32426c0)
assert player_converter
old_player_literals=set(merge_literals)
merge_literals.update({"Player","Me","Enemy","Both","Any","None","Parent","Root","Owner","Self","Master","Opponent","Target"})
for lock_container in root.iter("Locks"):
    for lock_node in lock_container.iter():
        if lock_node.get("Player") is not None:
            merge_literals.add(lock_node.get("Player"))
try:
    emit("LOCK_PLAYER_CONVERTER",dict(player_converter,literal_refs=merge_refs(
        0x32426c0,list(cs.disasm(region(0x32426c0,player_converter["size"]),0x32426c0)))))
finally:
    merge_literals.clear()
    merge_literals.update(old_player_literals)
# Verify six base equipment slots and the two subclass additions, with
# the precise order used by the Item evaluator's registration list.
for address,base_register,offsets in (
    (0x316a594,"x20",(0xb8,0xc0,0xd8,0xe0,0xc8,0xd0)),
    (0x3542b20,"x20",(0x260,0x268)),
):
    rec=body(address)
    assert rec
    reads=[next(i for i,ins in enumerate(rec["instructions"])
                if ins.endswith(f"ldr x1, [{base_register}, #{offset:#x}]"))
           for offset in offsets]
    assert reads==sorted(reads)
    emit("LOCK_ITEM_SLOT_ORDER",{"address":hex(address),
         "offsets":[hex(x) for x in offsets],"sha256":rec["sha256"]})
# Inspect the actual slot population code before identifying any field
# as a Rust Weapon/Armor/Magic/etc. Limit to model-owner methods that
# write the recovered item offsets.
for cls,offsets in (("EFPINIIBPLJ",(0xb8,0xc0,0xd8,0xe0,0xc8,0xd0)),
                    ("KEOOAFHAEHO",(0x260,0x268))):
    hits=[]
    for address,rows in sorted(methods.items()):
        if not any(owner==cls for owner,_ in rows):continue
        rec=body(address)
        if not rec:continue
        writes=[ins for ins in rec["instructions"] if re.search(r": st(?:r|ur|p) x\d+",ins)
                and any(f"#{offset:#x}]" in ins or f"#{offset:#x}]!" in ins for offset in offsets)]
        if writes:
            hits.append({"address":hex(address),"metadata":rec["metadata"],"writes":writes[:16]})
    emit("LOCK_ITEM_SLOT_WRITERS",{"owner":cls,"count":len(hits),"rows":hits[:32]})


# Resolve all comparison literals directly; the previous filtered
# literal search deliberately did not guess the other Player names.
player_compare_slots=((1,0x40b8a20),(2,0x40b8a28),(3,0x40cc610),
                      (4,0x40cc608),(5,0x40cc600),(6,0x40cc620),
                      (7,0x40cc618),(0,0x4095be8))
player_expected={0:"Null",1:"Me",2:"Enemy",3:"Parent",4:"Child",
                 5:"Both",6:"EnemyChild",7:"SuperParent"}
for value,slot in player_compare_slots:
    literal=resolve_literal(slot)
    assert literal.get("value")==player_expected[value],(value,literal)
    emit("LOCK_PLAYER_EXACT_LITERAL",dict(literal,route=value))
for address in (0x316d990,0x3542ca8,0x35431e4,0x354332c):
    rec=body(address)
    if rec:emit("LOCK_ITEM_SLOT_BINDING_BODY",rec)
decl=perk_class_declaration("CCBAMLLHLPK")
if decl:
    emit("LOCK_ITEM_SLOT_INPUT_DECLARATION",{"declaration":decl})
# Item evaluates only its supplied registration list (+0x20).
# Verify whether it overrides the Player-setting virtual method (slot 8)
# before treating authored Player as inert for that predicate.
for address,rows in sorted(methods.items()):
    if any(owner=="DOAHILAHKHB" for owner,_ in rows):
        emit("LOCK_ITEM_METHOD_DECLARATION",{"address":hex(address),"metadata":rows})


# Locks: assert the concrete live actor graph and registration lifecycle.
# Evidence from 47638216355. Do not equate any source list with a
# partial Rust profile, and do not infer missing child objects as empty.
for address,required in (
    (0x346bd54,(
        "0x346bdac: ldr x8, [x8, #0x270]",
        "0x346bdd0: bl #0x339aa60",
        "0x346be14: ldr x0, [x8, #0x130]",
        "0x346be20: bl #0x339aa60",
        "0x346be48: bl #0x339acc0",
        "0x346be58: ldr x1, [x8, #0x1b0]")),
    (0x339aa60,(
        "0x339aa98: ldr x0, [x19, #0x230]",
        "0x339aaa0: ldr w8, [x0, #0x18]",
        "0x339aaa4: subs w1, w8, #1")),
    (0x339acc0,(
        "0x339acc4: ldr x0, [x0, #0x270]",
        "0x339acc8: cbnz x0, #0x339acc0")),
    (0x339ba2c,(
        "0x339bb8c: tbz w19, #0, #0x339bb98",
        "0x339bb94: bl #0x33a4468")),
    (0x33a4468,(
        "0x33a44ac: ldr x8, [x19, #0x3a0]",
        "0x33a44c8: stp wzr, w9, [x8, #0x18]",
        "0x33a44dc: bl #0x2ea8194",
        "0x33a44f0: mov w1, #1",
        "0x33a44fc: bl #0x333f718",
        "0x33a450c: bl #0x33a9834",
        "0x33a4520: bl #0x33a9504",
        "0x33a4528: bl #0x339aec4")),
    (0x333f718,(
        "0x333f844: ldr x22, [x0, #0x1b0]",
        "0x333f858: bl #0x316a910",
        "0x333f9ac: bl #0x339acc0",
        "0x333f9c8: ldr x1, [x0, #0x1b0]",
        "0x333f9d4: bl #0x316a910",
        "0x333f9e0: str x1, [x20, #0xf8]!",
        "0x333f9f4: str x22, [x20, #8]",
        "0x333fa90: bl #0x33ee010",
        "0x333fa94: tbz w0, #0, #0x333fa5c",
        "0x333fab0: bl #0x33f1490",
        "0x333fab4: tbnz w0, #0, #0x333fa5c",
        "0x333fab8: ldr x0, [x19, #0x3a0]")),
):
    record=body(address)
    assert record, hex(address)
    indexes=[record["instructions"].index(ins) for ins in required]
    assert indexes==sorted(indexes),(hex(address),indexes)
    emit("LOCK_REREGISTRATION_ORDER",{"address":hex(address),
         "instructions":list(required),"sha256":record["sha256"]})
# Inspect the three post-registration refresh operations and the two
# real perk producers' downstream helpers, without a broad graph scan.
for address in (0x33a9834,0x33a9504,0x339aec4,0x33f1490,
                0x316b098,0x31d2ac0,0x32975a0,0x33c7c3c):
    record=body(address)
    if record:
        emit("LOCK_REREGISTRATION_FOLLOWUP",record)


# Resolve the post-Locks exclusion source, not a guessed Template alias.
# The compare function and caller have already been recovered in
# 47638534384; assert their exact branch order and inspect field writers.
for address,required in (
    (0x33f1490,("0x33f1500: ldr x0, [x20, #0x168]",
                 "0x33f154c: tbz w0, #0, #0x33f15f4",
                 "0x33f1594: bl #0x2d0db3c",
                 "0x33f1598: tbz w0, #0, #0x33f1578",
                 "0x33f15a0: mov w22, #1",
                 "0x33f160c: and w0, w22, w8")),
    (0x333f718,("0x333fa94: tbz w0, #0, #0x333fa5c",
                "0x333faa0: ldr x1, [x8, #0x40]",
                "0x333faa4: cbz x1, #0x333fab8",
                "0x333fab0: bl #0x33f1490",
                "0x333fab4: tbnz w0, #0, #0x333fa5c")),
):
    record=body(address)
    assert record, hex(address)
    indexes=[record["instructions"].index(ins) for ins in required]
    assert indexes==sorted(indexes),(hex(address),indexes)
    emit("LOCK_POST_FILTER_ORDER",{"address":hex(address),"sha256":record["sha256"],
        "instructions":list(required)})
for cls,offset,field in (("IADCIOMJMEI",0x168,"NBABALIKCCE"),
                         ("EFPINIIBPLJ",0x40,"HBKJAKJKJNB")):
    decl=perk_class_declaration(cls)
    if decl:
        emit("LOCK_POST_FILTER_FIELD",{"owner":cls,"field":field,
             "declaration":[line.strip() for line in decl.splitlines() if field in line]})
    writers=[]
    for address,rows in sorted(methods.items()):
        if not any(owner==cls for owner,_ in rows):continue
        record=body(address)
        if not record:continue
        hits=[ins for ins in record["instructions"] if re.search(r": st(?:r|ur|p) x\d+",ins)
              and (f"#{offset:#x}]" in ins or f"#{offset:#x}]!" in ins)]
        named=any(field in sig for owner,sig in rows if owner==cls)
        if hits or named:
            writers.append(address)
            emit("LOCK_POST_FILTER_WRITER",dict(record,field=field,matching_writes=hits))
    emit("LOCK_POST_FILTER_WRITER_SCOPE",{"owner":cls,"field":field,
          "addresses":[hex(a) for a in writers]})
# Attribute and direct child inventory from the pinned original moves.xml.
# Recover the actual alias loader before interpreting any of these names.
from collections import Counter
move_rows=root.findall("./Moves/Move")
emit("LOCK_POST_FILTER_XML_VOCABULARY",{
    "move_attributes":dict(Counter(k for row in move_rows for k in row.attrib)),
    "move_children":dict(Counter(c.tag for row in move_rows for c in row)),
    "template_attributes":dict(Counter(k for row in root.iter("Template") for k in row.attrib))})
# Exact event-bucket dispatch will be the next stage after the exclusion
# source is bound. Inspect the event enum getter and bucket table.
for address in (0x30c8ed0,0x33a97a4):
    record=body(address)
    if record:emit("LOCK_EVENT_BUCKET_ROUTE",record)


# Decode the full 16-way native event selector, including codes which
# share a bucket. The default route is +0x10, also the all-moves list.
event_table=file_region(0xd0d898,16)
assert event_table is not None and len(event_table)==16
bucket_body=body(0x33a97a4)
assert bucket_body
event_offsets={0x33a97e0:0x10,0x33a97c8:0x18,0x33a97d0:0x20,
               0x33a97d8:0x28,0x33a97f8:0x30,0x33a9800:0x40,
               0x33a9808:0x48,0x33a9810:0x50,0x33a97e8:0x58,
               0x33a97f0:0x60,0x33a9818:0x68,0x33a9820:0x70,
               0x33a9828:0x78}
event_routes=[{"code":i+1,"target":hex(0x33a97c8+4*value),
               "offset":hex(event_offsets[0x33a97c8+4*value])}
              for i,value in enumerate(event_table)]
emit("LOCK_EVENT_BUCKET_TABLE",{"table_address":"0xd0d898",
    "sha256":sha(event_table),"routes":event_routes,"default_offset":"0x10"})
# Identify the extra +0x80 bucket's boolean and why +0x88 is cleared
# but not filled by this routine. Record exact declarations only.
for cls in ("HPDIKFPFIEI.OHJCHGMDPMK","IADCIOMJMEI.AGKMAEOHMHG.BEFHKIEBLNE"):
    decl=perk_class_declaration(cls)
    if decl:emit("LOCK_EVENT_BUCKET_CLASS",{"name":cls,"declaration":decl})
for address,required in (
    (0x33a9504,("0x33a95c8: ldrb w8, [x8, #0x10]",
                "0x33a95d0: ldr x0, [x20, #0x80]",
                "0x33a966c: bl #0x30c8ed0",
                "0x33a9678: bl #0x33a97a4",
                "0x33a969c: cmp x0, x22",
                "0x33a96a0: b.eq #0x33a9700",
                "0x33a9710: ldr x0, [x20, #0x10]")),
):
    record=body(address)
    assert record
    indexes=[record["instructions"].index(ins) for ins in required]
    assert indexes==sorted(indexes)
    emit("LOCK_EVENT_BUCKET_INSERT_ORDER",{"address":hex(address),
          "instructions":list(required),"sha256":record["sha256"]})


# Pin the runtime table and trace actual alias setter and bucket callsites.
assert [int(row["offset"],16) for row in event_routes]==[
    0x18,0x20,0x28,0x10,0x10,0x58,0x60,0x10,0x30,0x40,0x10,0x48,0x50,0x68,0x70,0x78]
for cls in ("BILJGPLODGO.JKIPNAFFIHH","IADCIOMJMEI","EFPINIIBPLJ"):
    decl=perk_class_declaration(cls)
    if decl:
        fields=[line.strip() for line in decl.splitlines()
                if cls=="BILJGPLODGO.JKIPNAFFIHH" or
                "NBABALIKCCE" in line or "HBKJAKJKJNB" in line]
        emit("LOCK_EVENT_SOURCE_METADATA",{"class":cls,"fields":fields})
source_targets={0x33ed0f0,0x33a9504,0x33a9ae0,0x33a97a4}
source_inbound=defaultdict(list)
for off,va,length in segments:
    for i,(word,) in enumerate(struct.iter_unpack("<I",memoryview(elf)[off:off+length-length%4])):
        if word&0x7c000000!=0x14000000:continue
        imm=word&0x03ffffff
        if imm&0x02000000:imm-=0x04000000
        pc=va+i*4
        target=pc+imm*4
        if target not in source_targets:continue
        k=bisect.bisect_right(starts,pc)-1
        if k>=0:source_inbound[target].append((starts[k],pc))
for target in sorted(source_targets):
    sites=source_inbound[target]
    emit("LOCK_EVENT_SOURCE_CALLER_SCOPE",{"target":hex(target),"sites":len(sites),
         "owners":[hex(a) for a in sorted({a for a,_ in sites})]})
    for owner,pc in sites:
        rec=body(owner)
        if not rec:continue
        ix=next((i for i,line in enumerate(rec["instructions"]) if line.startswith(f"{pc:#x}:")),None)
        if ix is not None:
            emit("LOCK_EVENT_SOURCE_CALLSITE",{"target":hex(target),"owner":hex(owner),
                "metadata":methods[owner],"site":hex(pc),"sha256":rec["sha256"],
                "instructions":rec["instructions"][max(0,ix-24):ix+9]})


# The XML event reader creates each concrete object, then initializes it.
# Resolve exact XML literals and concrete constructor/virtual getter edges
# before translating XML node names into registry membership.
event_reader=body(0x3345f3c)
assert event_reader
assert any(c["target"]=="0x30cde28" for c in event_reader["calls"])
assert any(c["target"]=="0x30c8ee0" for c in event_reader["calls"])
event_xml_shapes=defaultdict(set)
event_xml_counts=defaultdict(int)
for container in root.iter("Events"):
    for node in container:
        event_xml_counts[node.tag]+=1
        event_xml_shapes[node.tag].add(tuple(sorted(node.attrib)))
emit("LOCK_EVENT_XML_TAG_INVENTORY",{
    "tags":[{"tag":tag,"count":event_xml_counts[tag],
             "attribute_shapes":[list(shape) for shape in sorted(event_xml_shapes[tag])]}
            for tag in sorted(event_xml_counts)]})
event_factory_old_literals=set(merge_literals)
merge_literals.update(event_xml_counts)
event_factory_addresses={0x30cde28,0x30c8ee0,0x30c8ed0}
try:
    for address in sorted(event_factory_addresses):
        idx=bisect.bisect_right(starts,address)
        if idx==len(starts):continue
        size=starts[idx]-address
        if not 0<size<=65536 or size%4:
            emit("LOCK_EVENT_FACTORY_BODY_LIMIT",{"address":hex(address),"size":size})
            continue
        raw=region(address,size)
        if raw is None:continue
        ops=list(cs.disasm(raw,address))
        refs=merge_refs(address,ops)
        rec=body(address)
        if rec:emit("LOCK_EVENT_FACTORY_BODY",dict(rec,literal_refs=refs))
        for ref in refs:
            ix=next((i for i,op in enumerate(ops) if op.address==int(ref["pc"],16)),None)
            if ix is not None:
                emit("LOCK_EVENT_FACTORY_LITERAL_WINDOW",{"address":hex(address),"ref":ref,
                     "instructions":[f"{op.address:#x}: {op.mnemonic} {op.op_str}"
                                     for op in ops[max(0,ix-8):ix+48]]})
        for op in ops:
            if op.mnemonic not in ("b","bl") or not op.op_str.startswith("#0x"):continue
            target=int(op.op_str[1:],16)
            if target not in methods:continue
            emit("LOCK_EVENT_FACTORY_TYPED_EDGE",{"owner":hex(address),"site":hex(op.address),
                 "target":hex(target),"metadata":methods[target]})
finally:
    merge_literals.clear()
    merge_literals.update(event_factory_old_literals)
emit("LOCK_EVENT_FACTORY_SCOPE",{"factory":"0x30cde28","reader_edge_verified":True,
    "initializer_edge_verified":True,"xml_to_concrete_type_verified":False,
    "extra_bucket_source_verified":False})

# Exact constructor baseline for the actor-model exclusion list. The
# empty allocation does not establish subsequent source list writers.
record=body(0x316f958)
assert record and any(owner=="EFPINIIBPLJ" and ".ctor()" in sig for owner,sig in record["metadata"])
required=("0x316fb48: ldr x0, [x24]","0x316fb4c: bl #0x1a755f8",
          "0x316fb58: bl #0x26630ec","0x316fb5c: mov x0, x19",
          "0x316fb60: str x20, [x0, #0x40]!","0x316fb68: bl #0x1a75310")
assert all(i in record["instructions"] for i in required)
emit("ACTOR_EXCLUSION_CONSTRUCTOR",{"address":record["address"],"sha256":record["sha256"],"instructions":required})
# Dump only the seven original rows and their exact template closure
# so the next runtime failure can be checked against authored predicates.
ordinary_names={"HighKneeUp","BackKick","ReverseJumpKick","ShortJumpKick","AxeKick","DodgeReverseKick","DodgeKick"}
ordinary_rows=[m for m in move_rows if m.get("Name") in ordinary_names]
assert {m.get("Name") for m in ordinary_rows}==ordinary_names
for m in ordinary_rows:
    emit("ORDINARY_KICK_XML",{"name":m.get("Name"),"xml":ET.tostring(m,encoding="unicode"),
         "templates":[ET.tostring(t,encoding="unicode") for name in sorted(release_template_closure(m))
                      for _,t in release_template_index.get(name,[])]})
