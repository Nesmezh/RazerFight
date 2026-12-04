"""Follow actual direct ARM64 branches from original DojoScene controller.
Windows are bounded by metadata and never asserted to be full functions."""
import bisect, collections, struct

ROOTS={0x31083bc:"DojoScene entry",0x3108778:"DojoScene exit",
       0x3108844:"DojoScene.FixedUpdate",0x34ec2e4:"fixed update tail target",
       0x33c4f50:"controller factory call",0x34f4c28:"controller cleanup tail target",
       0x34f0d30:"first update stage",0x34eee70:"second update stage",
       0x34eeeac:"second stage callee A",0x34e92e8:"second stage callee B",
       0x33a849c:"first stage callee",0x318b078:"first stage scalar getter",
       0x34e4f38:"controller constructor",0x33c289c:"factory participant selection",
       0x33a1e38:"participant update",0x3470624:"global pre-update",0x3470ba0:"global update",
       0x347f9f8:"participant parameter handler",0x33a8c4c:"participant later update",
       0x345710c:"auxiliary update",0x3456db4:"auxiliary later update",
       0x31fb7f8:"model parser",0x311637c:"edge impulse",0x3320e90:"node integration",
       0x31b563c:"edge constraint",0x354b0a0:"gravity scale",
       0x354aae0:"participant physical solver entry",0x354ac04:"active endpoint selection",
       0x3321304:"effective endpoint mass",0x3320724:"node type mask",
       0x3320688:"node type getter",0x32b5e74:"participant COM pass",
       0x32b8228:"participant macro pass",0x3326234:"macro update candidate",
       0x33264a0:"macro update candidate B",0x354ab10:"physical solver downstream"}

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


    # Byte-for-byte cross-check of the original shared ragdoll kernels already
    # ported in apply_native_ragdoll_impulse/constraints. Do not equate
    # a shared participant update with proof of every dojo-specific branch.
    physical_regions=[
        (0x33a1e38,0x2c0,"1111c20a51719d1e5b18c8df3b01e3239a847649c4e1c201d250ad1f1ad04f1e"),
        (0x311637c,0x1c8,"208fd90e67d4f3961c52a98930359187837eab1473708133691d57400cff39f3"),
        (0x31161d4,0x178,"9d1ccff46906c692c7d7a58aee699b07b0445c9a374cc76bc02a33f36e2804cc"),
        (0x3320e90,0x148,"83c143d02e9c67f7308f044e0bafed97d85813d16bb0dbcc90d931036c32eb34"),
        (0x31b563c,0x184,"6563714b4137cf1c7b4587641ce4243292832f9f670d7bae30624e416215a37a"),
        (0x354b0a0,0x98,"1e4a725515758c376c654de54aa00d9eebba56b6103976a485d46eb5f8ac9016"),
        (0x354aae0,0x30,"4de1fcd1d1ee94e044851a9f34867985ff5b0adedc72a2cd80143b742bcbb64e"),
        (0x354ac04,0x1a0,"ac61e5cbd5071c2c76778afb8235f7dee690d1865c12c1a048aadbeb8ecb07a5"),
        (0x3321304,0x30,"94ec3d9f68062095ef2d0d0e8863a746cf4bcdf1d2feee4d776d753be4480121"),
        (0x3320724,0x7c,"246b45c6ec1beda295e906e5e0a8b5288bd8fc9c531f6245a991356f04f6e983"),
        (0x3320688,0x14,"e11b9c05cd82b90d6ca39da57e79b43e0358e03ae58de27dd8013a4b3620b6cb"),
        (0x32b5e74,0x16c,"c8be572901f30009ebef385be7ecf954daa6519a58dbe185873ed7b9867cd386"),
        (0x32b8228,0xac,"8fcfd62e05af7419e278a28603e9309d2c558bc80dfb03e5810c0f4530c0af6b"),
        (0x3326234,0x108,"168df31833684c8e6b633bd48989c57a4607ac483c8f2e8ff9df14fd90402e51"),
        (0x33264a0,0x120,"7d2f486a2cac7c3593484834f78c6f446540438a7078d7e2293f2cd9bb49b6a6"),
        (0x354ab10,0xf4,"e1f99250153e41851fcd5f802fd93b12a5cc2c5ce10a6d304b2a4819d1c5da01"),
        (0x354ada4,0xa8,"9c7aa9f867679889ba54caec0ae2f7fe82c2a1c9e3fa1cc7b3a680412029eacc"),
        (0x354b308,0x68,"154c8143b17e632a251cc6c627b9a7d8aab3bcec410bd352d4cf53a0dad2de0f"),
        (0x354ae5c,0x7c,"4fb31eb75b2225c35f009a5c4875a9176f68b1a90a7bb6cd0c3d36f100fbcc0f"),
        (0x3124d28,0x304,"57c41124cf733bc16d00a46c4283f2b8185b4fa2ee76f51d6769acc075f8a058"),
        (0x31b59dc,0xa4,"91b38f09a896a53e4828c49605ea19bfda3ed84194a26fa3a986f3510ece2694"),
        (0x306d380,0x1b0,"4edab8374e5326bfbd4e418a4108d87f9c4983b1fbbb1c786d6dfe6f421bfd6a"),
        (0x339becc,0x13c,"417ef78f5cb37e752e75b376ca637f7de439299566530c2ee0c6c887eb1235d7"),
        (0x339c008,0x84c,"2be269074b6bec21a7f70aa9c9980cad568ba0464939c86213dc410bdce5e45e"),
    ]
    verified=[n.region(a,"shared_physical_kernel",size,digest) for a,size,digest in physical_regions]
    for row in verified:
        row["metadata"]=index.get(int(row["address"],16),[])

    return {"shared_physical_kernels":verified,"roots":{hex(a):v for a,v in ROOTS.items()},"regions":regions,"truncated":bool(pending),"limitations":["Direct branch candidates only; virtual dispatch, indirect calls and full function boundaries unresolved."]}
