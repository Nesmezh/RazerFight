"""Reverse direct branch evidence for original projectile and magic hit paths."""
import bisect, collections, json, re, struct

ROOTS={0x3124d28,0x306d380,0x339becc,0x339c008,0x311637c,0x3470624}
INTEREST=re.compile(r"throw(?:ing|able)?|projectile|magic|childmodel|child_model|create.?player|player.?create|spawn.?child|punch.?bag|dojo|disciple",re.I)

def projectile_initialization_trace(n,index,starts):
    """Bounded native CreatePlayer initialization evidence, not a launch implementation."""
    roots={
        0x325f68c:"child constructor candidate",
        0x326097c:"item dispatcher candidate",
        0x3260cf0:"parameter dispatcher candidate",
        0x3260ae8:"child PlayAnimation dispatcher candidate",
        0x33a2f08:"child animation-controller assignment candidate",
        0x347cda0:"controller model assignment",
    }
    # Preserve the dataflow around calls and writes. Offsets alone do not
    # identify an object: the full root instructions retain base registers.
    stores=re.compile(r":\s+(?:str\w*|stur\w*|stp)\s")
    field=re.compile(r"#0x(?:18|20|28|30|33|38|3c|40|48|50|58|60|68|70|78|80|88|90|98|100|108|110|118|120|128|130|138|140|144|148|150|158)\]")
    vector_signature=re.compile(r"Vector[234]|Quaternion|Single|float|Boolean|bool",re.I)
    def window(address,label,cap):
        i=bisect.bisect_right(starts,address)
        if i>=len(starts) or address not in index:
            return None
        size=min(starts[i]-address,cap)&~3
        if size<4:
            return None
        row=n.region(address,label,size)
        row["metadata"]=index[address]
        row["next_metadata_start"]=hex(starts[i])
        row["window_capped"]=size<starts[i]-address
        row["field_write_candidates"]=[
            line for line in row["assembly"] if stores.search(line) and field.search(line)]
        for call in row["calls"]:
            pc=int(call["pc"],16)
            target=int(call["target"],16)
            raw=n.read(pc,4,True)
            op=int.from_bytes(raw,"little")
            if op&0xfc000000 not in (0x94000000,0x14000000):
                raise ValueError(f"initializer branch opcode changed at {pc:#x}")
            delta=op&0x03ffffff
            if delta&0x02000000:delta-=0x04000000
            if pc+4*delta!=target:
                raise ValueError(f"initializer branch target changed at {pc:#x}")
            call["instruction_bytes"]=raw.hex()
            call["metadata"]=index.get(target,[])
        return row

    root_rows=[]
    candidates={}
    for address,label in roots.items():
        row=window(address,label,16384)
        if row is None:
            raise ValueError(f"missing projectile initializer root {address:#x}")
        root_rows.append(row)
        for call in row["calls"]:
            target=int(call["target"],16)
            if target in roots or target not in index:
                continue
            metadata=index[target]
            # Prefer vector/flag methods and the actual actor/controller
            # classes already identified by the root metadata.
            preferred=any(vector_signature.search(m["signature"]) or
                m["class"] in {"HPDIKFPFIEI","FOEDLNHCMNF","ModelContainer"}
                for m in metadata)
            entry=candidates.setdefault(target,{"preferred":False,"sites":[]})
            entry["preferred"]|=preferred
            entry["sites"].append({"root":hex(address),"pc":call["pc"]})
    selected=sorted(candidates,key=lambda a:(not candidates[a]["preferred"],a))[:32]
    callees=[]
    for address in selected:
        row=window(address,"direct initializer callee candidate",4096)
        if row is None:
            continue
        row["direct_root_sites"]=candidates[address]["sites"]
        callees.append(row)
    for row in root_rows:
        print("DOJO_PROJECTILE_INIT_ROOT",json.dumps(row,ensure_ascii=True),flush=True)
    for row in callees:
        print("DOJO_PROJECTILE_INIT_CALLEE",json.dumps(row,ensure_ascii=True),flush=True)
    result={"roots":root_rows,"direct_callees":callees,
        "candidate_callee_count":len(candidates),"selected_callee_count":len(selected),
        "omitted_callees":[hex(a) for a in sorted(set(candidates)-set(selected))],
        "limitations":["Metadata bounds and field-write candidates require register dataflow verification.",
            "Only direct branches are verified; indirect dispatch and native launch remain unresolved."]}
    print("DOJO_PROJECTILE_INIT_SUMMARY",json.dumps({
        "roots":len(root_rows),"direct_callees":len(callees),
        "omitted_callees":len(result["omitted_callees"])},ensure_ascii=True),flush=True)
    return result

def cloth_solver_initialization_trace(n,index,starts):
    """Recover solver constructor and runtime scalar provenance without guessing defaults."""
    owner="MBDELIBDHAH"
    owned=[a for a in starts if any(m["class"]==owner for m in index[a])]
    roots={a:"solver owner method" for a in owned}
    roots.update({0x354aae0:"shared solver entry",0x354ab10:"shared solver downstream",
                  0x354b0a0:"gravity scale",0x3320e90:"node integration",
                  0x31fe29c:"common model parser",0x30349a0:"attenuation parser"})
    field=re.compile(r"\[[^\]]*,\s*#(?:0x(?:14|18|20|28|3c|80|84)|20|24|32|40|60|128|132)\]",re.I)
    def window(a,label,cap=16384):
        i=bisect.bisect_right(starts,a)
        if i>=len(starts):return None
        size=min(starts[i]-a,cap)&~3
        if size<4:return None
        try:row=n.region(a,label,size)
        except ValueError:return None
        row["metadata"]=index.get(a,[])
        row["window_capped"]=size<starts[i]-a
        row["field_access_candidates"]=[line for line in row["assembly"] if field.search(line)]
        for call in row["calls"]:
            call["metadata"]=index.get(int(call["target"],16),[])
        return row
    regions=[row for a,label in sorted(roots.items()) if (row:=window(a,label)) is not None]
    constructors={a for a in owned if any(".ctor(" in m["signature"] or ".cctor(" in m["signature"] for m in index[a] if m["class"]==owner)}
    # Full caller context preserves register identity; offsets alone are not semantics.
    targets=constructors|{0x354b0a0,0x354aae0}
    callers=[]
    for call in n.callers(targets):
        pc=int(call["pc"],16)
        i=bisect.bisect_right(starts,pc)-1
        if i<0 or i+1>=len(starts) or pc-starts[i]>=32768:continue
        lo=max(starts[i],pc-0x90)
        hi=min(starts[i+1],pc+0x40)
        if hi<=lo:continue
        try:context=n.region(lo,"solver initializer or gravity callsite",hi-lo)
        except ValueError:continue
        callers.append({"call":call,"owner":hex(starts[i]),"metadata":index[starts[i]],"context":context})
    # Follow direct initializer and gravity callees, prioritizing owner methods.
    candidates={}
    for row in regions:
        a=int(row["address"],16)
        if a not in constructors and a!=0x354b0a0:continue
        for call in row["calls"]:
            target=int(call["target"],16)
            if target not in roots and target in index:
                candidates.setdefault(target,[]).append({"owner":row["address"],"pc":call["pc"]})
    selected=sorted(candidates,key=lambda a:(not any(m["class"]==owner or re.search(r"gravity|physics|float|Single|int",m["signature"],re.I) for m in index[a]),a))[:32]
    callees=[]
    for a in selected:
        row=window(a,"solver initialization callee",4096)
        if row is not None:
            row["direct_sites"]=candidates[a]
            callees.append(row)
    summary={"owner":owner,"owner_methods":len(owned),"constructors":[hex(a) for a in sorted(constructors)],
             "roots":len(regions),"callers":len(callers),"callees":len(callees),
             "omitted_callees":[hex(a) for a in sorted(set(candidates)-set(selected))]}
    print("DOJO_CLOTH_SOLVER_SUMMARY",json.dumps(summary),flush=True)
    for row in regions:
        print("DOJO_CLOTH_SOLVER_ROOT",json.dumps(row,ensure_ascii=True),flush=True)
    for row in callers[:64]:
        print("DOJO_CLOTH_SOLVER_CALLER",json.dumps(row,ensure_ascii=True),flush=True)
    for row in callees:
        print("DOJO_CLOTH_SOLVER_CALLEE",json.dumps(row,ensure_ascii=True),flush=True)
    return {"summary":summary,"regions":regions,"callers":callers,"callees":callees,
            "limitations":["Metadata-bounded direct branch evidence only. Field +0x14, gravity and iteration semantics require register dataflow verification; no gameplay defaults inferred."]}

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
        0x311637c,0x33a20f8,0x33a1e38,0x306d724,0x306da00,
        0x307ce78,0x308311c,0x3083a74,0x3078a4c,0x3084968}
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
    # Reuse the SHA-pinned native animation windows from the absolute
    # pose overlay. Follow actual callers of the model parser, raw frame
    # loader, working-buffer construction and consumer, without claiming
    # that an XML node order is the order of the native animation list.
    animation_roots=[
        (0x31fb7f8,2156,"990391255849da104cf71d8a94cefed3828e7ebd4f3b03a10648ccddd395f9ba","model parser"),
        (0x33efdc0,0x2a8,"1006480830c734d3e8ea6341d8caa80458d387c91cb76082865892ddd8c5237e","raw frame loader"),
        (0x349b0bc,0xf8,"d0eb52867a1a14d0e448cb577d0e90709bcb12afe737c63d0924cc11d4187628","working frame construction candidate"),
        (0x349b230,0x160,"71d53c1f9e959f3d6ad53ef4d75a067ac0d62f404b69378f79993ac638236d65","working frame construction candidate"),
        (0x34806ec,0x238,"118eca9869d722da77f2c12989af655f1243a442f246e6232023a30fc19e4615","node buffer consumption"),
        (0x347fe1c,0x98,"a433506d6707c309d44dfd29e30b2de594dcec49c158929f504a3bf66bed14ce","animation controller candidate"),
        (0x347f598,0x98,"b13107d7839f053d5ad2ffd723ab52e93eb5689ff421ed98c6e4f65d0f3dbe9b","next offset update"),
        (0x347f1d0,0x1e8,"be577c320f6f15526dd40cee9494b0da9d91c41497feb04d7d3210a523445597","animation controller candidate"),
    ]
    animation_regions=[]
    for address,size,digest,label in animation_roots:
        row=n.region(address,label,size,digest)
        row["metadata"]=index.get(address,[])
        for call in row["calls"]:
            call["metadata"]=index.get(int(call["target"],16),[])
        animation_regions.append(row)
    animation_calls=[]
    for call in n.callers({a for a,_,_,_ in animation_roots}):
        pc=int(call["pc"],16)
        i=bisect.bisect_right(starts,pc)-1
        owner=starts[i] if i>=0 else None
        animation_calls.append({**call,"owner":hex(owner) if owner is not None else None,
            "metadata":index.get(owner,[])})
    # Preserve all direct call sites; inspect bounded caller windows for
    # exact list writes and controller handoff. No inferred vtable calls.
    animation_callers=[]
    grouped=collections.defaultdict(list)
    for call in animation_calls:
        if call["owner"] is not None:
            grouped[int(call["owner"],16)].append(call)
    for address,edges in sorted(grouped.items()):
        i=bisect.bisect_right(starts,address)
        if i>=len(starts):continue
        size=min(starts[i]-address,8192)&~3
        if size<4:continue
        try:row=n.region(address,"native projectile animation caller candidate",size)
        except ValueError:continue
        row["metadata"]=index.get(address,[])
        row["calls_to_animation_roots"]=edges
        for c in row["calls"]:c["metadata"]=index.get(int(c["target"],16),[])
        animation_callers.append(row)
    # A caller's first 8192 bytes need not include its actual call.
    # Preserve the exact instruction and nearby register producers for
    # every direct loader/constructor/consumer call, including calls
    # later in a large method. Metadata bounds remain candidates only.
    animation_sites=[]
    for call in animation_calls:
        pc=int(call["pc"],16)
        owner=int(call["owner"],16) if call["owner"] is not None else None
        i=bisect.bisect_right(starts,pc)
        lo=max(pc-0x100,owner if owner is not None else pc-0x100)
        hi=min(pc+0x44,starts[i] if i<len(starts) else pc+0x44)
        try:
            context=n.region(lo,"exact projectile animation callsite",hi-lo)
            word=n.read(pc,4,True)
        except ValueError:
            animation_sites.append({"call":call,"context":None})
            continue
        op=int.from_bytes(word,"little")
        assert op&0xfc000000 in (0x94000000,0x14000000)
        delta=op&0x03ffffff
        if delta&0x02000000:delta-=0x04000000
        assert pc+4*delta==int(call["target"],16)
        animation_sites.append({"call":call,"instruction_bytes":word.hex(),
            "context":context,"owner_candidate":call["owner"]})
    # Follow the concrete consumer's control flow upstream, not the
    # authored frame list. Previous APK audit 47516362924 shows the
    # three calls from NAKIMBDKMKM to AAIAGBNNNKK and the conditional
    # offset branch. Capture the complete bounded producer candidates
    # and direct callees for the next exact runtime port.
    handoff_roots={
        0x348199c:"controller tick / three sample-consumption callsites",
        0x347cf30:"interval setup called before sample consumption",
        0x347d164:"sample-consumption predicate",
        0x3481030:"tick preparation",
        0x348011c:"post-consumption update",
        0x3480b34:"controller tick tail",
        0x348092c:"nonzero offset branch",
        0x33f096c:"offset branch scalar getter",
        0x32b6434:"native ordered model node list getter",
        0x339a634:"sample stride divisor getter",
        0x347d140:"interval interpolation count getter",
        0x349b1bc:"native working frame selector",
        0x2fd6428:"native interpolation capacity setup",
        0x2fd63bc:"native three-frame interpolation producer",
        0x2fd6198:"actual interpolation sample generation tail",
        0x2fa7210:"pair preparation before three-frame generation",
        0x31fde38:"XML model loader ordered-list construction candidate",
        0x31fd150:"model finalization ordered-list construction candidate",
        0x3549e64:"alternate model parser ordered-list construction candidate",
        0x347cda0:"animation controller model assignment candidate",
        0x2fa66b4:"special offset node position decode",
        0x2fa625c:"special offset node position encode",
    }
    # Recheck the exact BL/B edges recovered from the original audit.
    # ARM64 direct branches use a signed 26-bit PC-relative displacement.
    handoff_edges={
        0x3481a10:0x3481030,0x3481a2c:0x347d164,
        0x3481a38:0x34806ec,0x3481a4c:0x348011c,
        0x3481b1c:0x347cf30,0x3481b38:0x34806ec,
        0x3481b6c:0x347cf30,0x3481b80:0x34806ec,
        0x3481bac:0x3480b34,0x348086c:0x33f096c,
        0x348087c:0x348092c,0x3480798:0x32b6434,
        0x34808dc:0x339a634,
        # Verified in successful APK audit 47518949312: three working
        # frame lists enter the actual per-node interpolation producer.
        0x347cfc0:0x339a634,0x347cfdc:0x347d140,
        0x347cffc:0x349b1bc,0x347d01c:0x349b1bc,
        0x347d03c:0x349b1bc,0x347d060:0x2fd6428,
        0x347d10c:0x2fd63bc,0x3480988:0x32b6434,
        0x3480a34:0x2fa66b4,0x3480a4c:0x33f096c,
        0x3480a64:0x3e1f150,0x3480a94:0x2fa625c,
        0x3480aa4:0x3321460,
        # Verified by the completed APK audit 47519440163.
        0x2fd63e4:0x2fa7210,0x2fd63fc:0x2fa7210,
        0x2fd6420:0x2fd6198,0x31fd1cc:0x32b6434,
        0x31fe3a4:0x32b6434,0x31fe598:0x32b6434,
        0x3549ef4:0x32b6434,0x347ce10:0x32b6434,
    }
    verified_handoff=[]
    for pc,target in handoff_edges.items():
        raw=n.read(pc,4,True)
        op=int.from_bytes(raw,"little")
        if op&0xfc000000 not in (0x94000000,0x14000000):
            raise ValueError(f"projectile handoff branch missing at {pc:#x}")
        delta=op&0x03ffffff
        if delta&0x02000000:delta-=0x04000000
        if pc+4*delta!=target:
            raise ValueError(f"projectile handoff branch changed at {pc:#x}")
        verified_handoff.append({"pc":hex(pc),"target":hex(target),"bytes":raw.hex()})
    handoff_regions=[]
    seen_handoff=set()
    frontier_handoff=set(handoff_roots)
    for depth in range(2):
        following=set()
        for address in sorted(frontier_handoff-seen_handoff):
            seen_handoff.add(address)
            i=bisect.bisect_right(starts,address)
            if i>=len(starts):continue
            size=min(starts[i]-address,8192)&~3
            if size<4:continue
            try:
                row=n.region(address,handoff_roots.get(address,"direct handoff callee candidate"),size)
            except ValueError:
                if address in handoff_roots:raise
                continue
            row["metadata"]=index.get(address,[])
            row["depth"]=depth
            row["next_metadata_start"]=hex(starts[i])
            row["window_capped"]=size<starts[i]-address
            for call in row["calls"]:
                dst=int(call["target"],16)
                call["metadata"]=index.get(dst,[])
                if dst in index and any(re.fullmatch(r"[A-Z]{11}",m["class"]) for m in call["metadata"]):
                    following.add(dst)
            # Candidate writes only: the base register and object identity
            # still need dataflow analysis before a Rust field is assigned.
            row["buffer_field_write_candidates"]=[
                line for line in row["assembly"]
                if re.search(r":\s+(?:str\w*|stur\w*|stp)\s",line)
                and re.search(r"#0x(?:138|140|144|120|100|108|130|158|33)\]",line)
            ]
            handoff_regions.append(row)
        frontier_handoff=set(sorted(following-seen_handoff)[:40])
    if not set(handoff_roots).issubset({int(row["address"],16) for row in handoff_regions}):
        raise ValueError("missing projectile handoff root")
    # Pin the complete native interval setup, predicate, list getter
    # and rotation branch to the windows verified by audit 47518949312.
    handoff_pins={
        0x347cf30:"94c402af71ea2649098d80c304cd4fa134ae7695010ffaac38c188c34c8495a8",
        0x347d164:"f83e6b6776c2c42abc94e85f585f0ba374da2a4c7d5674788fa358c46c201041",
        0x32b6434:"39dbaa7a2463c3b0f1edd00dd3a1df26d3e0676707ed5727f29d04815c27d414",
        0x348092c:"8ffe9cf217adca37a5e35a0412e5c21f16cb8448adb9e9514609a350bfc1bc16",
        0x2fd63bc:"766f943fe6e351921cdf27dbcc94d6d88ccebadc082ab0d20f843df62a16e729",
        0x349b1bc:"95b74afdaa03b61962db966f9fd7122411633d693502f1091d09e79e204672da",
        0x347d140:"026abebb6b52883d7f4ba0672f0b267099aef3aefe81a24bdff88aea997374cb",
    }
    by_address={int(row["address"],16):row for row in handoff_regions}
    for address,digest in handoff_pins.items():
        if by_address[address]["sha256"]!=digest:
            raise ValueError(f"projectile handoff window changed at {address:#x}")
    # Getter loads [model+0x10]+0x28; this is not the XML node array.
    # Record concrete callers and all direct field accesses in the getter
    # owner's methods. These are candidate accesses, not inferred writes
    # to the same object. Capture exact callsite context for later tracing.
    ordered_getter=by_address[0x32b6434]
    for instruction in ("0x32b6438: ldr x8, [x0, #0x10]",
                        "0x32b6440: ldr x0, [x8, #0x28]"):
        if instruction not in ordered_getter["assembly"]:
            raise ValueError("native ordered node list getter changed")
    ordered_callers=[]
    for call in n.callers({0x32b6434}):
        pc=int(call["pc"],16)
        i=bisect.bisect_right(starts,pc)-1
        if i<0 or i+1>=len(starts):continue
        owner=starts[i]
        lo=max(owner,pc-0x40)
        hi=min(starts[i+1],pc+0x24)
        try:
            context=n.region(lo,"native ordered node list callsite",hi-lo)
        except ValueError:
            context=None
        ordered_callers.append({"call":call,"owner":hex(owner),
            "metadata":index[owner],"context":context})
    # Prove the native model-node list construction and its animation handoff.
    # The getter is a List<ILLIPBFOIJK>; the parser assigns each node's index
    # from Count before appending that same node to the list.
    parser = by_address[0x31fde38]
    node_list_instructions = (
        "0x31fe3a4: bl #0x32b6434",
        "0x31fe3ac: ldr w8, [x0, #0x18]",
        "0x31fe3b4: str w8, [x21, #0x54]",
        "0x31fe598: bl #0x32b6434",
        "0x31fe5d4: str x21, [x8, #0x20]!",
    )
    for instruction in node_list_instructions:
        if instruction not in parser["assembly"]:
            raise ValueError("native model-node append/index sequence changed")
    controller_model = by_address[0x347cda0]
    if "0x347ce10: bl #0x32b6434" not in controller_model["assembly"]:
        raise ValueError("animation controller no longer reads the native node list")
    consumer = by_address[0x34806ec]
    for instruction in ("0x3480798: bl #0x32b6434",
                        "0x34807a4: mov w1, w20"):
        if instruction not in consumer["assembly"]:
            raise ValueError("animation consumer no longer indexes the native node list")

    # Recover direct callers of the XML node parser, finalizer, alternate
    # parser and animation-controller model assignment. Their contexts show
    # whether the XML child traversal and CreatePlayer model handoff preserve
    # the exact list order; no indirect call is silently treated as resolved.
    node_order_callers = []
    node_order_targets = {
        0x31fda78: "XML node-list iterator",
        0x31fde38: "XML node parser",
        0x31fd150: "model finalizer",
        0x3549e64: "alternate model parser",
        0x325f68c: "CreatePlayer child-model constructor",
        0x325e1a8: "ModelContainer child-model initialization",
        0x326097c: "UpdateModel_ItemInfo CreatePlayer dispatcher candidate",
        0x3260cf0: "UpdateModel_Parameters child model dispatcher candidate",
        0x3267528: "static child model update dispatcher candidate",
        0x3260ae8: "child actor PlayAnimation dispatcher",
        0x307ce78: "XML child model item constructor candidate",
        0x308311c: "child model action handler candidate",
        0x3083a74: "child model action query candidate",
        0x3078a4c: "child model owner accessor candidate",
        0x3084968: "child model callback candidate",
        0x33a1e38: "child actor model initialization",
        0x33a2f08: "child actor animation-controller assignment",
        0x347cda0: "animation controller model assignment",
    }
    for target, label in node_order_targets.items():
        for call in n.callers({target}):
            pc = int(call["pc"], 16)
            i = bisect.bisect_right(starts, pc)
            if i <= 0 or i >= len(starts):
                continue
            owner = starts[i - 1]
            lo = max(owner, pc - 0x100)
            hi = min(starts[i], pc + 0x44)
            context = None
            if hi > lo:
                try:
                    context = n.region(lo, "native node-order handoff caller", hi - lo)
                except ValueError:
                    pass
            node_order_callers.append({
                "target": hex(target), "label": label, "call": call,
                "owner": hex(owner), "metadata": index.get(owner, []),
                "context": context,
            })
    parser_parent = next((row for row in node_order_callers
                          if row["target"] == hex(0x31fde38)
                          and row["owner"] == hex(0x31fda78)), None)
    if parser_parent is None or not parser_parent["context"]:
        raise ValueError("native XML node-list iterator callsite was not recovered")
    parser_loop_instructions = (
        "0x31fdbb0: ldur x11, [x10, #-8]",
        "0x31fdbbc: subs x9, x9, #1",
        "0x31fdbc0: add x10, x10, #0x10",
        "0x31fdbc4: b.ne #0x31fdbb0",
    )
    for instruction in parser_loop_instructions:
        if instruction not in parser_parent["context"]["assembly"]:
            raise ValueError("native XML child traversal order changed")
    node_order_evidence = {
        "getter": "0x32b6434 -> [model+0x10]+0x28",
        "parser": "0x31fde38 assigns node index from list Count and appends node",
        "source_order": "KMGJMADMHKN.DKOBGPECKLP traverses XmlNodeList forward (stride 0x10)",
        "controller": "0x347cda0 reads the same getter",
        "consumer": "0x34806ec reads the same list by integer index",
        "verified_instructions": list(node_list_instructions),
        "verified_parser_loop": list(parser_loop_instructions),
        "direct_callers": node_order_callers,
    }
    initialization=projectile_initialization_trace(n,index,starts)
    cloth_solver=cloth_solver_initialization_trace(n,index,starts)
    # Search IL2CPP literal references and action-model methods for the
    # actual CreatePlayer XML event dispatcher. Direct BL/B edges above do
    # not cover virtual/interface dispatch, so preserve the literal owners
    # and their direct call sites separately.
    create_player_literal_indices=[]
    literal_offset,literal_size=n.sections[0]
    for literal_index in range(literal_size//8):
        try:literal=n.literal(literal_index)
        except (ValueError,UnicodeError,struct.error):continue
        if literal.casefold().replace("_","")=="createplayer":
            create_player_literal_indices.append({"index":literal_index,"literal":literal})
    create_player_dispatch=[]
    related_terms=("GAIOKEPOMOD","EFPINIIBPLJ","ModelContainer","Move","Animation",
        "Action","Player","Controller","Magic","Ranged","Fight","Battle")
    for address,owner,signature in methods:
        descriptor=owner+" "+signature
        if not any(term.casefold() in descriptor.casefold() for term in related_terms):
            continue
        i=bisect.bisect_right(starts,address)
        if i>=len(starts):continue
        size=min(starts[i]-address,8192)&~3
        if size<4:continue
        try:raw=n.read(address,size,True)
        except ValueError:continue
        refs=n.refs(address,raw)
        hits=[ref for ref in refs if "createplayer" in ref["literal"].casefold().replace("_","")]
        if not hits:continue
        row=n.region(address,"CreatePlayer XML action dispatcher candidate",size)
        row["metadata"]=index.get(address,[])
        row["create_player_literals"]=hits
        for call in row["calls"]:
            call["metadata"]=index.get(int(call["target"],16),[])
        callers=[]
        for call in n.callers({address}):
            pc=int(call["pc"],16)
            owner_index=bisect.bisect_right(starts,pc)-1
            if owner_index<0 or owner_index+1>=len(starts):continue
            owner_address=starts[owner_index]
            lo=max(owner_address,pc-0x80)
            hi=min(starts[owner_index+1],pc+0x40)
            if hi<=lo:continue
            try:context=n.region(lo,"CreatePlayer dispatcher caller",hi-lo)
            except ValueError:context=None
            callers.append({"call":call,"owner":hex(owner_address),
                "metadata":index.get(owner_address,[]),"context":context})
        row["direct_callers"]=callers[:64]
        create_player_dispatch.append(row)
    gaio_methods=[{"address":hex(address),"class":owner,"signature":signature}
        for address,owner,signature in methods
        if "GAIOKEPOMOD" in signature or "EFPINIIBPLJ" in signature]
    print("DOJO_CREATE_PLAYER_LITERAL_INDICES",
        json.dumps(create_player_literal_indices,ensure_ascii=True),flush=True)
    print("DOJO_CREATE_PLAYER_GAIO_METHODS",
        json.dumps(gaio_methods,ensure_ascii=True),flush=True)
    for row in create_player_dispatch:
        print("DOJO_CREATE_PLAYER_DISPATCH",
            json.dumps(row,ensure_ascii=True),flush=True)
    print("DOJO_PROJECTILE_NODE_ORDER", json.dumps({
        k: v for k, v in node_order_evidence.items() if k != "direct_callers"
    }, ensure_ascii=True), flush=True)
    for row in node_order_callers:
        print("DOJO_PROJECTILE_NODE_ORDER_CALLER",
              json.dumps(row, ensure_ascii=True), flush=True)
    # 0x34809e0 loads this exact scalar before the sin/cos helper call.
    # Record the bytes, not a guessed degrees-to-radians constant.
    rotation_raw=n.read(0xc66cd8,4,False)
    if rotation_raw.hex()!="35fa8e3c":
        raise ValueError("projectile rotation constant changed")
    # Recover the exact parser call contexts even beyond the capped root
    # window, and expose every direct call from the two interpolation kernels.
    # This is static provenance; it does not resolve indirect execution.
    producer_sites=[]
    for address in (0x2fd6198,0x2fa7210):
        for call in by_address[address]["calls"]:
            pc=int(call["pc"],16)
            i=bisect.bisect_right(starts,pc)
            lo=max(address,pc-0x40)
            hi=min(pc+0x24,starts[i] if i<len(starts) else pc+0x24)
            producer_sites.append({"owner":hex(address),"call":call,
                "context":n.region(lo,"interpolation producer callsite",hi-lo)})
    for row in producer_sites:
        print("DOJO_PROJECTILE_INTERPOLATOR_CALL",__import__("json").dumps(row,ensure_ascii=True),flush=True)
    rotation_constant={"address":"0xc66cd8","bytes":rotation_raw.hex(),
        "float32":struct.unpack("<f",rotation_raw)[0]}
    print("DOJO_PROJECTILE_ROTATION_CONSTANT",json.dumps(rotation_constant,allow_nan=False),flush=True)
    for row in ordered_callers:
        print("DOJO_PROJECTILE_ORDER_CALLER",json.dumps(row,ensure_ascii=True),flush=True)
    for row in handoff_regions:
        if row["depth"]==0 or row["buffer_field_write_candidates"]:
            print("DOJO_PROJECTILE_HANDOFF",json.dumps(row,ensure_ascii=True),flush=True)
    print("DOJO_PROJECTILE_HANDOFF_EDGES",json.dumps(verified_handoff),flush=True)
    for row in animation_regions:
        print("DOJO_PROJECTILE_ANIMATION_ROOT",json.dumps(row,ensure_ascii=True),flush=True)
    print("DOJO_PROJECTILE_ANIMATION_CALLERS",len(animation_calls),"direct sites;",len(animation_callers),"caller windows",flush=True)
    for site in animation_sites:
        if site["context"] is None:continue
        if site["call"]["target"] not in {"0x33efdc0","0x34806ec","0x349b0bc","0x349b230"}:continue
        # Compact uncompressed evidence for the next controller pass.
        print("DOJO_PROJECTILE_CALLSITE",json.dumps({
            "call":site["call"],"instruction_bytes":site["instruction_bytes"],
            "assembly":site["context"]["assembly"][-32:]},ensure_ascii=True),flush=True)
    for row in producer_regions:
        if int(row["address"],16) in producer_roots:
            print("DOJO_SPECIAL_PRODUCER",json.dumps(row,ensure_ascii=True),flush=True)
    print("DOJO_SPECIAL_PRODUCER_CALLERS",json.dumps(producer_callers,ensure_ascii=True),flush=True)
    for row in chain_regions:
        if int(row["address"],16) in {0x3470624,0x3470ba0,0x325e1a8,0x34eeeac,0x306d724,0x306da00,
                                       0x307ce78,0x308311c,0x3083a74,0x3078a4c,0x3084968,
                                       0x325f68c,0x33a1e38,0x33a2f08}:
            print("DOJO_SPECIAL_CHAIN",json.dumps(row,ensure_ascii=True),flush=True)
    print("DOJO_SPECIAL_DISPATCH",len(dojo_regions),"scene methods;",len(special_regions),"direct special callers;",len(chain_regions),"chain methods",flush=True)
    return {"projectile_animation":{"roots":animation_regions,"calls":animation_calls,"caller_regions":animation_callers,"exact_call_sites":animation_sites,
        "handoff_regions":handoff_regions,"verified_handoff_edges":verified_handoff,
        "ordered_node_list_callers":ordered_callers,"native_node_order":node_order_evidence,"rotation_constant":rotation_constant,
        "interpolation_producer_sites":producer_sites,
        "native_initialization":initialization,"cloth_solver_initialization":cloth_solver,
        "limitations":["Native XML child-node order and animation-controller list are verified; combat CreatePlayer dispatch and active interval remain unresolved."]},"dojo_regions":dojo_regions,"special_regions":special_regions,"chain_regions":chain_regions,"edge_parser":edge_parser,"producer_regions":producer_regions,"producer_callers":producer_callers,"levels":levels,"limitations":["Metadata intervals are candidate owners, not verified function boundaries.",
        "Direct branches only. Indirect dispatch, special target eligibility and event execution remain unproven."]}
