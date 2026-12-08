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


def audit(native, methods):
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
    owners = {"GAIOKEPOMOD": "0x30", "EFPINIIBPLJ": "0xb8"}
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
    return {"literal_inventory": counts, "literal_references": refs, "slot_write_candidates": slot_writes}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("elf", type=Path)
    parser.add_argument("metadata", type=Path)
    parser.add_argument("dump", type=Path)
    parser.add_argument("summary", type=Path)
    args = parser.parse_args()
    native = Native(args.elf.read_bytes(), args.metadata.read_bytes())
    report = audit(native, methods_from_dump(args.dump))
    with args.summary.open("a", encoding="utf-8") as summary:
        summary.write("### Fitting item inheritance and base skeleton\n\n```json\n")
        json.dump(report, summary, ensure_ascii=True, indent=2)
        summary.write("\n```\n")

    def notice(title, data):
        print(f"::notice title={title}::{json.dumps(data, ensure_ascii=True).replace('%', '%25')}")

    notice("Fitting input literal inventory", report["literal_inventory"])
    for name in ("CopyParentType", "SkeletonMissile", "CreatePlayer"):
        rows = [row for row in report["literal_references"] if row["literal"] == name]
        unique = {row["method"]: row for row in rows}
        if unique:
            notice("Fitting literal callers " + name, list(unique.values())[:3])
    for owner, rows in report["slot_write_candidates"].items():
        ordered = sorted(rows, key=lambda row: row["method"] == "0x3169dc4")
        notice("Fitting input field candidates " + owner, {"total": len(rows), "rows": ordered[:3]})


if __name__ == "__main__":
    main()
