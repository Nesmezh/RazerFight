"""Follow actual direct ARM64 branches from original DojoScene controller.
Windows are bounded by metadata and never asserted to be full functions."""
import bisect, collections, struct

ROOTS={0x31083bc:"DojoScene entry",0x3108778:"DojoScene exit",
       0x3108844:"DojoScene.FixedUpdate",0x34ec2e4:"fixed update tail target",
       0x33c4f50:"controller factory call",0x34f4c28:"controller cleanup tail target"}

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
    return {"roots":{hex(a):v for a,v in ROOTS.items()},"regions":regions,"truncated":bool(pending),"limitations":["Direct branch candidates only; virtual dispatch, indirect calls and full function boundaries unresolved."]}
