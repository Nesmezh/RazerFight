"""Reverse direct branch evidence for original projectile and magic hit paths."""
import bisect, collections, re

ROOTS={0x3124d28,0x306d380,0x339becc,0x339c008,0x311637c,0x3470624}
INTEREST=re.compile(r"throw(?:ing|able)?|projectile|magic|childmodel|child_model|punch.?bag|dojo|disciple",re.I)

def special_trace(n,methods):
    index=collections.defaultdict(list)
    for address,owner,signature in methods:
        index[address].append({"class":owner,"signature":signature})
    starts=sorted(index)
    frontier=set(ROOTS)
    seen=set(ROOTS)
    levels=[]
    for depth in range(3):
        calls=n.callers(frontier)
        owners=collections.defaultdict(list)
        unresolved=[]
        for call in calls:
            pc=int(call["pc"],16)
            i=bisect.bisect_right(starts,pc)-1
            if i<0 or i+1>=len(starts) or pc-starts[i]>=32768:
                unresolved.append(call);continue
            owners[starts[i]].append(call)
        rows=[]
        for address,edges in sorted(owners.items()):
            i=bisect.bisect_right(starts,address)
            size=min(starts[i]-address,32768)
            size-=size%4
            try:
                raw=n.read(address,size,True)
            except ValueError:
                unresolved.extend(edges);continue
            refs=n.refs(address,raw)
            named=any(INTEREST.search(m["class"]+" "+m["signature"]) for m in index[address])
            literals=[r for r in refs if INTEREST.search(r["literal"])]
            row={"address":hex(address),"metadata":index[address],"calls_to_frontier":edges,
                "interesting_literals":literals,"name_match":named,"window_size":size}
            if named or literals:
                row["region"]=n.region(address,"special caller candidate",min(size,8192))
            rows.append(row)
        levels.append({"depth":depth,"targets":[hex(x) for x in sorted(frontier)],"callers":rows,"unresolved":unresolved})
        # Limit the fan-out, but record every direct edge for the scanned layer.
        candidates=[r for r in rows if int(r["address"],16) not in seen]
        candidates.sort(key=lambda r:(not (r["name_match"] or r["interesting_literals"]),int(r["address"],16)))
        frontier={int(r["address"],16) for r in candidates[:96]}
        levels[-1]["next_frontier_truncated"]=len(candidates)>96
        seen.update(frontier)
        if not frontier:break
    return {"levels":levels,"limitations":["Metadata intervals are candidate owners, not verified function boundaries.",
        "Direct branches only. Indirect dispatch, special target eligibility and event execution remain unproven."]}
