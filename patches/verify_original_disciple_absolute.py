#!/usr/bin/env python3
"""Verify the final native absolute clip catalogue against the exact APK-derived buffers."""
import hashlib,json,math,struct
from pathlib import Path
R=Path.cwd()
names=("duck","double_sweep","double_jump_kick","two_foot_jump_kick","elbow_strike","back_flip_kick","high_knee_up","back_kick","reverse_jump_kick","short_jump_kick","air_axe_kick","dodge_reverse_kick","dodge_kick")
raw=json.loads((R/"analysis/native_transition_raw_frames.json").read_text())
index=json.loads((R/"assets/data/native_absolute_frames.json").read_text())
depth=json.loads((R/"assets/equipment/ragdoll.json").read_text())["depth"]
report=[]
with (R/"assets/data/native_absolute_frames.bin").open("rb") as absolute,(R/"assets/equipment/ragdoll_depth.bin").open("rb") as ztrack:
    for name in names:
        source=raw[name]
        data=(R/source["source"]).read_bytes()
        digest=hashlib.sha256(data).hexdigest()
        assert digest==source["sha256"]==index[name]["sha256"],name
        count=struct.unpack_from("<I",data)[0]
        assert count==len(source["frames"])==len(index[name]["frames"])==depth[name]["frames"],name
        absolute.seek(index[name]["base"])
        assert absolute.read(len(data))==data,(name,"absolute bytes")
        ztrack.seek(depth[name]["offset"])
        actual=ztrack.read(count*67*4)
        expected=bytearray()
        for i,(off,n,marker) in enumerate(index[name]["frames"]):
            assert n>=67 and off>=9 and off+n*12<=len(data),(name,i)
            assert struct.unpack_from("<BI",data,off-5)==(marker,n),(name,i)
            for k in range(67):expected.extend(data[off+k*12+8:off+k*12+12])
        assert actual==expected,(name,"Z bytes")
        report.append({"clip":name,"frames":count,"sha256":digest,"source":source["source"]})
print("RF_DISCIPLE_ABSOLUTE_VERIFIED",json.dumps(report))
(R/"analysis/native_disciple_absolute_verified.json").write_text(json.dumps(report,indent=2))
