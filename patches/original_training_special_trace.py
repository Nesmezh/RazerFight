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
    # Resolve special paths against actual DojoScene and rule descriptors.
    # A name match alone is insufficient to enable magic/ranged in Home.
    dojo_roots={address for address,rows in index.items() if any(
        m["class"]=="DojoScene" for m in rows)}
    dojo_regions=[]
    for address in sorted(dojo_roots):
        i=bisect.bisect_right(starts,address)
        if i>=len(starts):continue
        size=min(starts[i]-address,8192)&~3
        if size<4:continue
        try:row=n.region(address,"source DojoScene special target gate",size)
        except ValueError:continue
        row["metadata"]=index[address]
        for c in row["calls"]:c["metadata"]=index.get(int(c["target"],16),[])
        dojo_regions.append(row)
    # Keep direct projectile/magic contact callers even when obfuscated.
    special_regions=[]
    for level in levels:
        for caller in level["callers"]:
            if not any(c["target"] in {"0x311637c","0x3470624"} for c in caller["calls_to_frontier"]):continue
            address=int(caller["address"],16)
            try:row=n.region(address,"special event producer or dispatcher",min(caller["window_size"],8192))
            except ValueError:continue
            row["metadata"]=index[address]
            for c in row["calls"]:c["metadata"]=index.get(int(c["target"],16),[])
            special_regions.append(row)
    # The earlier reverse trace actually reached the fixed model loop,
    # its special model constructor and the battle-level collision wrapper.
    # Preserve these obfuscated callers even if they have no Magic literal.
    exact_chain={0x325f68c,0x325e1a8,0x3260c6c,0x3470ba0,0x3470624,
        0x34eeeac,0x34eee70,0x34ec2e4,0x3143788,0x339d4ec,
        0x311637c,0x33a20f8,0x33a1e38,0x306d724,0x306da00}
    chain_regions=[]
    for address in sorted(exact_chain):
        i=bisect.bisect_right(starts,address)
        if i>=len(starts):continue
        size=min(starts[i]-address,8192)&~3
        if size<4:continue
        try:row=n.region(address,"source special collision chain",size)
        except ValueError:continue
        row["metadata"]=index[address]
        for c in row["calls"]:c["metadata"]=index.get(int(c["target"],16),[])
        chain_regions.append(row)
    # Pin the original parser defaults used for the four anniversary
    # collidable links. The XML omits margins, but the native reader
    # receives float zero explicitly and writes the parsed values.
    edge_parser=n.region(0x31fb7f8,"original edge XML defaults",2156,
        "990391255849da104cf71d8a94cefed3828e7ebd4f3b03a10648ccddd395f9ba")
    for pc in (0x31fba58,0x31fba94,0x31fbad4):
        assert f"{pc:#x}: fmov s0, wzr" in edge_parser["assembly"]
    # Recover the specific contact record producer, plus its direct
    # callees and reverse call sites of the object-identity hit gate.
    producer_roots={0x346fd48,0x306d724,0x32b82f0,0x30349a0,0x349a874}
    producer_regions=[]
    seen_producers=set()
    frontier_producers=set(producer_roots)
    for depth in range(3):
        following=set()
        for address in sorted(frontier_producers):
            if address in seen_producers:continue
            seen_producers.add(address)
            i=bisect.bisect_right(starts,address)
            if i>=len(starts):continue
            size=min(starts[i]-address,8192)&~3
            if size<4:continue
            try:row=n.region(address,"source contact producer and edge defaults",size)
            except ValueError:continue
            row["metadata"]=index.get(address,[])
            row["depth"]=depth
            for c in row["calls"]:
                dst=int(c["target"],16)
                c["metadata"]=index.get(dst,[])
                if any(re.fullmatch(r"[A-Z]{11}",m["class"]) for m in c["metadata"]):
                    following.add(dst)
            producer_regions.append(row)
        frontier_producers=set(sorted(following-seen_producers)[:48])
    producer_callers=[]
    for call in n.callers({0x306d724,0x346fd48}):
        pc=int(call["pc"],16)
        i=bisect.bisect_right(starts,pc)-1
        owner=starts[i] if i>=0 else None
        producer_callers.append({**call,"owner":hex(owner) if owner is not None else None,"metadata":index.get(owner,[])})
    import json
    for row in producer_regions:
        if int(row["address"],16) in producer_roots:
            print("DOJO_SPECIAL_PRODUCER",json.dumps(row,ensure_ascii=True),flush=True)
    print("DOJO_SPECIAL_PRODUCER_CALLERS",json.dumps(producer_callers,ensure_ascii=True),flush=True)
    for row in chain_regions:
        if int(row["address"],16) in {0x3470624,0x3470ba0,0x325e1a8,0x34eeeac,0x306d724,0x306da00}:
            print("DOJO_SPECIAL_CHAIN",json.dumps(row,ensure_ascii=True),flush=True)
    print("DOJO_SPECIAL_DISPATCH",len(dojo_regions),"scene methods;",len(special_regions),"direct special callers;",len(chain_regions),"chain methods",flush=True)
    return {"dojo_regions":dojo_regions,"special_regions":special_regions,"chain_regions":chain_regions,"edge_parser":edge_parser,"producer_regions":producer_regions,"producer_callers":producer_callers,"levels":levels,"limitations":["Metadata intervals are candidate owners, not verified function boundaries.",
        "Direct branches only. Indirect dispatch, special target eligibility and event execution remain unproven."]}
