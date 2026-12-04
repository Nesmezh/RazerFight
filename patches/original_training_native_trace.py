"""Follow actual direct ARM64 branches from original DojoScene controller.
Windows are bounded by metadata and never asserted to be full functions."""
import bisect, collections, struct

ROOTS={0x31083bc:"DojoScene entry",0x3108778:"DojoScene exit",
       0x3108844:"DojoScene.FixedUpdate",0x34ec2e4:"fixed update tail target",
       0x33c4f50:"controller factory call",0x34f4c28:"controller cleanup tail target",
       0x34f0d30:"first update stage",0x34eee70:"second update stage",
       0x34eeeac:"second stage callee A",0x34e92e8:"second stage callee B",
       0x33a849c:"first stage callee",0x318b078:"first stage scalar getter",
       0x34e4f38:"controller constructor",0x33c289c:"factory participant selection"}

def trace(n, methods):
    index=collections.defaultdict(list)
    for address,owner,signature in methods:
        index[address].append({"class":owner,"signature":signature})
    starts=sorted(index)
    pending=collections.deque((a,0) for a in ROOTS)
    seen=set()
    regions=[]
    while pending and len(regions)<90:
        address,depth=pending.popleft()
        if address in seen: continue
        seen.add(address)
        i=bisect.bisect_right(starts,address)
        if i>=len(starts): continue
        size=min(starts[i]-address,8192)
        size-=size%4
        if size<4:continue
        try:
            raw=n.read(address,size,True)
            region=n.region(address,ROOTS.get(address,"direct branch candidate"),size)
        except ValueError:continue
        region["metadata"]=index.get(address,[])
        region["next_metadata_start"]=hex(starts[i])
        region["window_capped"]=size<starts[i]-address
        branches=[]
        for offset,(word,) in enumerate(struct.iter_unpack("<I",raw)):
            kind=word&0xfc000000
            if kind not in (0x94000000,0x14000000):continue
            delta=word&0x03ffffff
            if delta&0x02000000:delta-=0x04000000
            pc=address+offset*4
            target=pc+delta*4
            if kind==0x14000000 and address<=target<address+size:continue
            branches.append({"pc":hex(pc),"target":hex(target),"kind":"BL" if kind==0x94000000 else "B","metadata":index.get(target,[])})
            if depth<2 and target in index and target not in seen:
                pending.append((target,depth+1))
        region["direct_branches"]=branches
        region["depth"]=depth
        regions.append(region)
    if not set(ROOTS).issubset({int(r["address"],16) for r in regions}):
        raise ValueError("missing native controller root")
    fixed=next(r for r in regions if r["address"]=="0x3108844")
    if not any(b["target"]=="0x34ec2e4" and b["kind"]=="B" for b in fixed["direct_branches"]):
        raise ValueError("original FixedUpdate tail branch changed")

    # Pin the byte windows already recovered from the successful original audit.
    expected={0x3108844:"a7d9d9f8d59e320255770eda6a38f7a9d78d04a3ba02e3370632b3e4de579c72",
              0x34ec2e4:"444aaaf3bc76cc7c015b6c1f0fc78f0435c32e7de99e3b03c23e671555ee4f5d",
              0x34f0d30:"9558367e45807baf52409081183e2f12736703281250368bab7ab6e00353adf7",
              0x34eee70:"df57d3239817da228ef6e688e9f8e0bffce1ef740a1ec4c72a60f5eada0d0a70"}
    by_address={int(r["address"],16):r for r in regions}
    for a,digest in expected.items():
        if by_address[a]["sha256"]!=digest:
            raise ValueError(f"source tick evidence changed: {a:#x}")
    tick=by_address[0x34ec2e4]
    expected_calls={("0x34ec394","0x31e3da0"),("0x34ec3a4","0x34f0d30"),("0x34ec3ac","0x34eee70")}
    if not expected_calls.issubset({(b["pc"],b["target"]) for b in tick["direct_branches"]}):
        raise ValueError("source tick stage order changed")

    return {"roots":{hex(a):v for a,v in ROOTS.items()},"regions":regions,"truncated":bool(pending),"limitations":["Direct branch candidates only; virtual dispatch, indirect calls and full function boundaries unresolved."]}
