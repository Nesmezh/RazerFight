"""Read-only evidence for model input names and slots in the fitting audit."""

import argparse
import bisect
import collections
import json
import re
from pathlib import Path

import numpy as np

from audit_original_rendering import Native
from audit_original_training import methods_from_dump


LITERALS = ("CopyParentType", "CopyParentName", "SkeletonMissile", "CreatePlayer")


def literal_addresses(native, tokens):
    """Find both the metadata cells and their file-backed pointer aliases."""
    addresses = {}
    targets = tokens
    for _ in range(2):
        matches = {}
        if not targets:
            break
        for offset, base, size, flags in native.segments:
            if flags & 1:
                continue
            start = (-base) % 8
            if size - start < 8:
                continue
            words = np.frombuffer(native.elf, dtype="<u8", count=(size-start)//8,
                                  offset=offset+start)
            for i in np.flatnonzero(np.isin(words, list(targets))).tolist():
                matches[base + start + 8*i] = targets[int(words[i])]
        addresses.update(matches)
        targets = matches
    return addresses


def literal_references(native, addresses):
    """Adjacent ADRP+LDR/ADD references to the selected literal cells."""
    references = []
    pages = {address & ~0xfff for address in addresses}
    if not pages:
        return references
    for offset, base, size, flags in native.segments:
        if not flags & 1:
            continue
        start = (-base) % 4
        if size - start < 8:
            continue
        words = np.frombuffer(native.elf, dtype="<u4", count=(size-start)//4,
                              offset=offset+start)
        indices = np.flatnonzero((words[:-1] & 0x9f000000) == 0x90000000)
        adrp = words[indices]
        immediate = ((adrp >> 5) & 0x7ffff).astype(np.int64) * 4 + ((adrp >> 29) & 3)
        immediate = np.where(immediate >= 0x100000, immediate - 0x200000, immediate)
        pcs = base + start + 4*indices.astype(np.int64)
        targets = (pcs & ~0xfff) + immediate * 4096
        for j in np.flatnonzero(np.isin(targets, list(pages))).tolist():
            first, second = map(int, words[indices[j]:indices[j]+2])
            if ((second >> 5) & 31) != (first & 31):
                continue
            if second & 0xffc00000 == 0xf9400000:
                delta = ((second >> 10) & 0xfff) * 8
            elif second & 0xffc00000 == 0x91000000:
                delta = (second >> 10) & 0xfff
            else:
                continue
            target = int(targets[j]) + delta
            if target in addresses:
                references.append({"pc": hex(int(pcs[j])), "address": hex(target),
                                   "literal": addresses[target]})
    return references


def parse_virtual_slots(lines):
    """Match IL2CPP dump slot comments to methods on the model receivers."""
    wanted = {"EFPINIIBPLJ": {8, 9}, "KEOOAFHAEHO": {8, 9}, "GAIOKEPOMOD": {6}}
    owner = ""
    slots = []
    for line in lines:
        declaration = re.match(r"\s*(?:\w+\s+)*(?:class|struct|interface|enum)\s+([\w.$<>]+)", line)
        if declaration:
            owner = declaration[1]
        if owner not in wanted:
            continue
        match = re.search(r"\bVA:\s*(0x[0-9a-fA-F]+)\b.*\bSlot:\s*(\d+)", line)
        if not match:
            continue
        slot = int(match[2])
        if slot in wanted[owner]:
            slots.append({"class": owner, "slot": slot, "address": match[1].lower()})
    return slots


def trace_inputs(native, index, starts, class_lines):
    """Trace the parsed item record and the first writers of the skeleton field."""
    parents = {}
    declarations = {}
    for line in class_lines:
        match = re.match(r"\s*(?:\w+\s+)*class\s+([\w.$<>]+)(?:\s*:\s*([\w.$<>]+))?", line)
        if match:
            name, parent = match.groups()
            declarations[name] = line.strip()
            if parent:
                parents[name] = parent
    skeleton_types = {"CCBAMLLHLPK"}
    while True:
        descendants = {name for name, parent in parents.items() if parent in skeleton_types}
        if descendants <= skeleton_types:
            break
        skeleton_types.update(descendants)

    def method(address):
        i = bisect.bisect_right(starts, address)
        if address not in index or i >= len(starts):
            return None
        size = min(starts[i]-address, 16384) & ~3
        if size < 4:
            return None
        try:
            row = native.region(address, "fitting input flow", size)
        except ValueError:
            return None
        row["metadata"] = index[address]
        for edge in row["calls"]:
            edge["metadata"] = index.get(int(edge["target"], 16), [])
        return row

    record_constructor = 0x3222844
    record_owners = {row["class"] for row in index.get(record_constructor, [])}
    virtual_slots = parse_virtual_slots(class_lines)
    roots = {record_constructor, 0x357bed4, 0x357bfa8}
    roots.update(int(row["address"], 16) for row in virtual_slots)
    typed_consumer = re.compile(r"\b(?:" + "|".join(map(re.escape, sorted(record_owners | {"CCNNJHEEPDK"}))) + r")\b")
    roots.update(address for address, rows in index.items()
                 if any(row["class"] in record_owners or typed_consumer.search(row["signature"])
                        for row in rows))
    methods = {}
    for depth in range(2):
        following = set()
        for address in sorted(roots - methods.keys()):
            region = method(address)
            if region is None:
                continue
            methods[address] = region
            for line in region["assembly"]:
                tail = re.search(r": b #(0x[0-9a-f]+)$", line)
                if tail:
                    target = int(tail[1], 16)
                    if target in index:
                        following.add(target)
            for edge in region["calls"]:
                if any(re.search(r"ModelContainer|GAIOKEPOMOD|CCBAMLLHLPK|HPDIKFPFIEI|CreatePlayer",
                                 row["class"] + " " + row["signature"]) for row in edge["metadata"]):
                    following.add(int(edge["target"], 16))
        roots = following
    callers = []
    targets = {record_constructor, 0x357bfa8, 0x2ff8504, 0x2ff8680}
    targets.update(address for address, row in methods.items()
                   if any(item["class"] in record_owners for item in row["metadata"]))
    for edge in native.callers(targets):
        pc = int(edge["pc"], 16)
        i = bisect.bisect_right(starts, pc) - 1
        if not 0 <= i < len(starts)-1:
            continue
        owner = starts[i]
        try:
            start, end = max(owner, pc-36), min(starts[i+1], pc+20)
            row = native.region(start, "fitting direct caller", end-start)
        except ValueError:
            continue
        callers.append({**edge, "caller": hex(owner), "metadata": index[owner],
                        "context": row["assembly"], "literals": row["literals"]})

    skeleton_writes = []
    for address, metadata in index.items():
        declared = any(row["class"] in skeleton_types for row in metadata)
        if not declared and not any(re.search(r"\bCCBAMLLHLPK\b", row["signature"])
                                    for row in metadata):
            continue
        region = method(address)
        if region is None:
            continue
        for i, line in enumerate(region["assembly"]):
            if re.search(r": (?:str|stur|stp)\s+x\w+.*\[x\d+,\s*#0x10\]", line):
                skeleton_writes.append({
                    "method": hex(address), "metadata": metadata, "owner_in_hierarchy": declared,
                    "instruction": line, "entry": region["assembly"][:10],
                    "context": region["assembly"][max(0, i-6):i+4],
                })

    return {
        "record_owners": sorted(record_owners), "methods": list(methods.values()), "direct_callers": callers,
        "virtual_slots": virtual_slots,
        "skeleton_receiver_types": [declarations.get(name, name) for name in sorted(skeleton_types)],
        "skeleton_source_writes": skeleton_writes,
    }


def audit(native, methods, class_lines=()):
    index = collections.defaultdict(list)
    for address, owner, signature in methods:
        index[address].append({"class": owner, "signature": signature})
    starts = sorted(index)
    wanted = {name.casefold(): name for name in LITERALS}
    tokens = {}
    for i in range(native.sections[0][1]//8):
        try:
            value = native.literal(i).casefold()
        except (ValueError, UnicodeError):
            continue
        if value in wanted:
            tokens[0xa0000001 | (i << 1)] = wanted[value]

    def context(pc):
        i = bisect.bisect_right(starts, pc) - 1
        if not 0 <= i < len(starts)-1:
            return {"method": None, "metadata": [], "instructions": []}
        owner = starts[i]
        start, end = max(owner, pc-20), min(starts[i+1], pc+40)
        try:
            instructions = [f"{ins.address:#x}: {ins.mnemonic} {ins.op_str}"
                            for ins in native.cs.disasm(native.read(start, end-start, True), start)]
        except ValueError:
            instructions = []
        return {"method": hex(owner), "metadata": index[owner], "instructions": instructions}

    addresses = literal_addresses(native, tokens)
    refs = [{**row, **context(int(row["pc"], 16))}
            for row in literal_references(native, addresses)]
    counts = {name: {
        "literal_entries": sum(value == name for value in tokens.values()),
        "native_addresses": sum(value == name for value in addresses.values()),
        "adjacent_references": sum(row["literal"] == name for row in refs),
    } for name in LITERALS}
    owners = {"GAIOKEPOMOD": "0x30", "EFPINIIBPLJ": "0xb8", "CCBAMLLHLPK": "0x10"}
    slot_writes = {owner: [] for owner in owners}
    for i, address in enumerate(starts[:-1]):
        classes = {row["class"] for row in index[address]} & owners.keys()
        if not classes:
            continue
        size = min(starts[i+1]-address, 16384) & ~3
        if size < 4:
            continue
        try:
            assembly = [f"{ins.address:#x}: {ins.mnemonic} {ins.op_str}"
                        for ins in native.cs.disasm(native.read(address, size, True), address)]
        except ValueError:
            continue
        for owner in classes:
            pattern = re.compile(rf": (?:str|stur|stp)\s+.+\[x\d+,\s*#{owners[owner]}\]")
            for pos, line in enumerate(assembly):
                if pattern.search(line):
                    slot_writes[owner].append({"method": hex(address), "metadata": index[address],
                        "instruction": line, "entry": assembly[:10],
                        "context": assembly[max(0, pos-8):pos+5]})
    parser_owner = "CCNNJHEEPDK"
    parser_methods = []
    for i, address in enumerate(starts[:-1]):
        if not any(row["class"] == parser_owner for row in index[address]):
            continue
        size = min(starts[i+1]-address, 16384) & ~3
        if size < 4:
            continue
        try:
            region = native.region(address, "item inheritance method", size)
        except ValueError:
            continue
        region["metadata"] = index[address]
        for call in region["calls"]:
            call["metadata"] = index.get(int(call["target"], 16), [])
        parser_methods.append(region)
    return {"literal_inventory": counts, "literal_references": refs,
            "slot_write_candidates": slot_writes, "inheritance_methods": parser_methods,
            "input_flow": trace_inputs(native, index, starts, class_lines)}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("elf", type=Path)
    parser.add_argument("metadata", type=Path)
    parser.add_argument("dump", type=Path)
    parser.add_argument("summary", type=Path)
    args = parser.parse_args()
    native = Native(args.elf.read_bytes(), args.metadata.read_bytes())
    report = audit(native, methods_from_dump(args.dump),
                   args.dump.read_text(encoding="utf-8-sig").splitlines())
    with args.summary.open("a", encoding="utf-8") as summary:
        summary.write("### Fitting item inheritance and base skeleton\n\n```json\n")
        json.dump(report, summary, ensure_ascii=True, indent=2)
        summary.write("\n```\n")

    def notice(title, data):
        print(f"::notice title={title}::{json.dumps(data, ensure_ascii=True).replace('%', '%25')}")

    flow = report["input_flow"]
    methods = {row["address"]: row for row in flow["methods"]}
    assignments = {}
    targets = {}
    for slot in flow["virtual_slots"]:
        if slot["slot"] != 9 or slot["address"] not in methods:
            continue
        row = methods[slot["address"]]
        start = int(row["address"], 16)
        end = start + row["length"]
        assembly = row["assembly"]
        transfers = []
        for i, line in enumerate(assembly):
            branch = re.search(r": (b|bl) #(0x[0-9a-f]+)$", line)
            if not branch:
                continue
            target = int(branch[2], 16)
            if start <= target < end or target in {0x1a75310, 0x1a75604, 0x2d0db3c}:
                continue
            transfers.append({"instruction": line, "target": branch[2],
                              "context": assembly[max(0, i-6):i+2]})
            if branch[2] in methods:
                targets[branch[2]] = methods[branch[2]]
        comparison = next((i for i, line in enumerate(assembly) if "bl #0x2d0db3c" in line), 0)
        assignments[row["address"]] = {
            "class": slot["class"], "address": row["address"], "metadata": row["metadata"],
            "string_literals": row["literals"],
            "dispatch_instructions": assembly[max(0, comparison-5):],
            "external_transfers": transfers,
        }
    for row in assignments.values():
        instructions = row["dispatch_instructions"]
        literal_refs = [ref for ref in row["string_literals"]
                        if ref["literal"] in {"Skeleton", "Weapon", "Ranged"}]
        notice("Fitting model slot dispatch", {
            "class": row["class"], "address": row["address"], "literals": literal_refs,
            "transfers": [{"instruction": transfer["instruction"], "target": transfer["target"]}
                          for transfer in row["external_transfers"]],
        })
        for offset in range(0, min(len(instructions), 110), 43):
            notice("Fitting model slot branch instructions", {
                "address": row["address"], "instructions": instructions[offset:offset+43],
            })

    slot_write = re.compile(r": (?:str|stur|stp|add)\s+.+#0x(?:b8|c0)(?:\]|$)")
    endpoints = []
    for address, row in targets.items():
        writes = [line for line in row["assembly"] if slot_write.search(line)]
        model_method = any(item["class"] in {"EFPINIIBPLJ", "KEOOAFHAEHO"} for item in row["metadata"])
        if writes or model_method:
            endpoints.append({"address": address, "metadata": row["metadata"],
                              "slot_writes": writes, "instructions": row["assembly"][:16]})
    notice("Fitting skeleton and weapon slot endpoints", endpoints[:5])


if __name__ == "__main__":
    main()
