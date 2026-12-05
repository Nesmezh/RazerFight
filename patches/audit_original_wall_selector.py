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
# The selector, native reported-index event dispatcher and interval predicate
# are already identified by prior audits. Follow only direct game-code edges,
# never a whole executable or unconstrained recursive call graph.
seed = [0x302c034,0x33f08e4,0x3480b20,0x33ee914]
allowed = {"NDABNAKKEFE","IADCIOMJMEI","HPDIKFPFIEI","FOEDLNHCMNF","LKGHJMAEKCL"}
seen=set(pinned)
pending=[(a,0) for a in seed]
while pending and len(seen)<20:
    addr,depth=pending.pop(0)
    if addr in seen:
        continue
    seen.add(addr)
    record=body(addr)
    if not record:
        continue
    emit("BODY",record)
    if depth<2:
        for c in record["calls"]:
            target=int(c["target"],16)
            if target not in seen and any(cls in allowed for cls,_ in c["metadata"]):
                pending.append((target,depth+1))
# Output only field layouts and signatures of the exact selection classes.
for name in sorted(allowed):
    m=re.search(r"(?m)^[^\n;]*\b(?:class|struct|enum)\s+"+re.escape(name)+r"(?=\s|:)[^\n]*\n\{",dump)
    if m:
        end=dump.find("\n}",m.end())
        if end>=0:
            declaration=dump[m.start():end+2]
            fields=[line.strip() for line in declaration.splitlines() if re.search(r"// 0x[0-9A-Fa-f]+$",line)]
            emit("FIELDS",{"name":name,"fields":fields[:100]})
emit("SCOPE",{"wall_rows":len(rows),"methods_examined":len(seen),
              "equal_priority_verified":False,"event_lifecycle_verified":False})
print("RF_WALL_SELECTOR_AUDIT_COMPLETE: native evidence only")
