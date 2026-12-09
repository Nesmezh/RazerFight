#!/usr/bin/env python3
"""Resident anonymous writable mapping inventory and audited wind rig identity."""
import re
from pathlib import Path

def resident_ranges(text):
    rows = []
    current = None
    for line in text.splitlines():
        m = re.match(r"^([0-9a-f]+)-([0-9a-f]+) (rw.p) [0-9a-f]+ \S+ \d+\s*(.*)$", line)
        if re.match(r"^[0-9a-f]+-[0-9a-f]+ ", line):
            current = None
        if m:
            start,end,_,name=m.groups()
            if not name or name.startswith(("[anon:", "[heap]", "/dev/ashmem", "/memfd:", "memfd:")):
                current={"base":"0x"+start,"size":int(end,16)-int(start,16),"rss":0,"name":name}
                rows.append(current)
        elif current is not None and line.startswith("Rss:"):
            current["rss"]=int(line.split()[1])*1024
    return rows

def audited_reference():
    # Exact name sequences pinned by original APK XML digest checks in
    # audit_original_training.py (Audit 268), not a runtime-order claim.
    names=([f"Ranged-Node{i}_1" for i in range(1,5)] +
           [f"MacroKunaiOfWind-Node{i}" for i in range(1,48)] +
           [f"MacroKunaiOfWind-RANGED-Node{i:02d}" for i in range(1,3)] +
           [f"MacroKunaiOfWindStrip-Node{i}" for i in range(1,17)])
    return {"native_order_candidate":{"general_names":names,"native_verified":False},
            "source":"audit_original_training.py: Audit 268 pinned XML names",
            "xml_sha256":{"mdl_skeleton_missile":"0c1ee6674b041a2ad3ab1a9e12dda16e17cf12af4ee4c5491639fcb2ea624f06",
                          "mdl_ranged_kunai_of_wind":"2c7430a4976a3683ec22e13c0faff08a40f0dc2230c5dfb19dc8087f8e9b6b9e"}}
