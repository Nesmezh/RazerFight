"""Exact source native candidate windows for cloth mass and Disciple setup.

Literal references and direct call edges are evidence, not proof of dispatch.
"""
import bisect,collections,struct,re
import numpy as np

LITERALS={"AttributesAlign","EndStanceClear","NoPerks","NoButton","RaidCharge","RandomAquiredItem","RandomRule","EquipItem","Dojo_Disciple","EachFight","Disciple","ShowDojoDisciple","Punchbag","MenuButtons.btn_disciple","MenuButtons.btn_punching_bag","/dojo_buttons"}
ROOTS={0x32989c4:"warrior XML parser",0x32a2eb4:"warrior template child block replacement",0x3554a6c:"alignment and raid XML parser",0x30365c4:"XML child copy helper",0x33b991c:"native alignment side dispatch",0x31ade70:"EquipItem constructor",0x30ac668:"RequireItem base constructor",0x34f8a68:"RandomAquiredItem constructor",0x34f8b5c:"RandomAquiredItem refresh",0x2fd1a28:"original rule factory EquipItem and RandomAquiredItem",0x355c518:"RandomRule refresh parser",0x30349a0:"XML float reader",0x349a874:"XML float reader implementation",0x3321194:"node reset",0x332051c:"effective mass setter",0x3320d00:"configured mass setter",0x33212b4:"fixed setter",0x30789c8:"preference presence",0x30747f8:"preference setter",0x3077b64:"preference getter",0x32b6f88:"model reset",0x32b70e8:"model post-reset child reference resolver",0x3326128:"append resolved macro child and coefficient",0x31db134:"native toggle action",0x33cb788:"disciple descriptor factory",0x32b46b4:"toggle sound snd_click_1",0x3328858:"named sound dispatch",0x3328518:"named sound dispatch overload",0x35255b4:"scene 3 request",0x3321304:"effective mass reader",0x3320af0:"node initializer",
0x31fe218:"node cloth parser slice",0x3549d0c:"cloth parser slice B",
0x33c289c:"participant preparation",0x33c1af0:"participant source candidate",
0x33c1dc0:"participant list candidate",0x33c1524:"participant selection candidate",0x329bcc8:"participant setup candidate",
0x1d0f680:"random state setter candidate",0x1d1068c:"random state getter candidate"}
def trace_initialization(n,methods):
    index=collections.defaultdict(list)
    for a,c,s in methods:index[a].append({"class":c,"signature":s})
    starts=sorted(index)
    def owner(pc):
        i=bisect.bisect_right(starts,pc)-1
        if i<0 or i+1==len(starts) or pc-starts[i]>=32768:return None
        return starts[i]
    def region(a,label):
        i=bisect.bisect_right(starts,a)
        if i==len(starts):return None
        size=min(8192,starts[i]-a);size-=size%4
        if size<4:return None
        try:r=n.region(a,label,size)
        except ValueError:return None
        r["metadata"]=index.get(a,[])
        for call in r["calls"]:call["metadata"]=index.get(int(call["target"],16),[])
        return r
    # Match the exact metadata string token and pointer slot, then resolve
    # executable ADRP/LDR references without scanning every method in Python.
    literals={}
    for i in range(n.sections[0][1]//8):
        try:v=n.literal(i)
        except (ValueError,UnicodeError,struct.error):continue
        if v in LITERALS:literals[0xa0000001|(i<<1)]=v
    objects={}
    for off,va,fs,flags in n.segments:
        if flags&1:continue
        delta=(-va)%8
        words=np.frombuffer(n.elf,dtype="<u8",count=(fs-delta)//8,offset=off+delta)
        for j in np.flatnonzero(np.isin(words,list(literals))):
            objects[va+delta+int(j)*8]=literals[int(words[j])]
    slots={}
    for off,va,fs,flags in n.segments:
        if flags&1:continue
        delta=(-va)%8
        words=np.frombuffer(n.elf,dtype="<u8",count=(fs-delta)//8,offset=off+delta)
        for j in np.flatnonzero(np.isin(words,list(objects))):
            slots[va+delta+int(j)*8]=objects[int(words[j])]
    refs=[]
    for off,va,fs,flags in n.segments:
        if not flags&1:continue
        words=np.frombuffer(n.elf,dtype="<u4",count=fs//4,offset=off)
        for begin in range(0,len(words)-1,1024*1024):
            chunk=words[begin:min(len(words),begin+1024*1024+1)]
            a,b=chunk[:-1],chunk[1:]
            ii=np.flatnonzero(((a&0x9f000000)==0x90000000)&((b&0xffc00000)==0xf9400000)&((a&31)==((b>>5)&31)))
            av,bv=a[ii],b[ii]
            pc=va+(begin+ii.astype(np.int64))*4
            imm=(((av>>5)&0x7ffff)<<2|((av>>29)&3)).astype(np.int64)
            imm=np.where(imm>=0x100000,imm-0x200000,imm)
            addr=(pc&~0xfff)+(imm<<12)+(((bv>>10)&0xfff).astype(np.int64)*8)
            for k in np.flatnonzero(np.isin(addr,list(slots))):
                p=int(pc[k]);o=owner(p)
                refs.append({"pc":hex(p),"literal":slots[int(addr[k])],"owner":hex(o) if o else None,"metadata":index.get(o,[])})
    roots=dict(ROOTS)
    for row in refs:
        if row["owner"]:roots.setdefault(int(row["owner"],16),"exact dojo literal reference")
    # Inspect the source node class and XML parser class for writes to
    # the configured/effective ObscuredFloat fields (+0x58..0x7c).
    mass_candidates=[]
    for a,items in index.items():
        if not any(x["class"] in {"ILLIPBFOIJK","KMGJMADMHKN","BDAEMGMNBPE","MKOAKJBABIJ"} for x in items):continue
        r=region(a,"mass candidate")
        if not r:continue
        writes=[line for line in r["assembly"] if re.search(r": st(?:r|ur|p)\w* .*#0x(?:58|5c|60|64|68|6c|70|74|78|7c)\]",line)]
        lit=[x for x in r["literals"] if x["literal"] in {"Mass","Attenuation","Cloth","MC","LCC","Fixed"}]
        if writes or lit:
            mass_candidates.append({"address":hex(a),"metadata":items,"writes":writes,"literals":lit})
            if lit or any(x["class"]=="ILLIPBFOIJK" for x in items):roots.setdefault(a,"node mass write or parser")
    # Resolve reverse edges into the effective-mass setter and reset, and
    # into the exact Disciple preference setters/getters. These are the
    # actual paths to inspect for subsequent mass and participant changes.
    reverse_targets={0x332051c,0x3321194,0x3320d00,0x3077c34,0x3081638,0x3083dc0,0x31d8d04}
    reverse=n.callers(reverse_targets)
    reverse_rows=[]
    for call in reverse:
        a=owner(int(call["pc"],16))
        row={**call,"owner":hex(a) if a is not None else None,"metadata":index.get(a,[])}
        reverse_rows.append(row)
        if a is not None:roots.setdefault(a,"direct caller of mass or disciple state")
    # Follow the known post-reset controller and its direct game-code
    # callees. Also follow the factory/toggle chain, keeping all candidates
    # and explicitly recording unresolved indirect dispatch.
    post_roots={0x32b70e8,0x33cb788,0x31db134,0x32b46b4}
    frontier=set(post_roots);seen=set()
    post=[]
    for depth in range(3):
        following=set()
        for address in sorted(frontier):
            if address in seen:continue
            seen.add(address)
            row=region(address,"model reset or disciple chain")
            if row is None:continue
            row["depth"]=depth
            post.append(row)
            # Direct BL plus unconditional external tail B instructions.
            targets={int(c["target"],16) for c in row["calls"]}
            for line in row["assembly"]:
                m=re.search(r": b #0x([0-9a-f]+)$",line)
                if m:
                    pc=int(line.split(":")[0],16);dst=int(m[1],16)
                    if owner(dst)!=owner(pc):targets.add(dst)
            for dst in targets:
                if dst in seen or dst not in index:continue
                if any(c["class"].startswith(("MKOAKJBABIJ","ILLIPBFOIJK","NJBJOBKIPLM","KAKCDLAOCKF","EAGDEBBPMII","GCIIPDNLCOL","KIDNDKJAKKL")) or re.fullmatch(r"[A-Z]{11}",c["class"]) for c in index[dst]):
                    following.add(dst)
        frontier=set(sorted(following)[:64])
    # Correct factory mapping from 0x2fd1a28: RequireItem -> CEDKKMMCJFN,
    # EquipItem -> BFDGAOPLJMF, RandomAquiredItem -> FDFBDCBDIIA.
    # The latter bypasses the base virtual parser, reads Type into +0x68,
    # and invokes 0x34f8b5c to sample an acquired item.
    equipment_types={"BFDGAOPLJMF","CEDKKMMCJFN","HJFENCBEFMD","FDFBDCBDIIA"}
    rng_types={"GCIIPDNLCOL","EAGDEBBPMII"}
    equipment_roots={a for a,items in index.items() if any(x["class"] in equipment_types for x in items)}
    assert {0x31ade70,0x30ac668,0x34f8a68,0x34f8b5c}.issubset(equipment_roots)
    fingerprints={0x31ade70:"08afbb59f4781ad61eb425cda20f0c49ca9f3360b9d2be836b4e05c8ca4bd1ba",
                  0x30ac668:"fad3ab325a25b215fcd9ee58281303aba613c26b26eff78e6643ee9b5938525e"}
    for addr,digest in fingerprints.items():
        row=region(addr,"verified constructor window")
        assert row is not None and row["sha256"]==digest, f"equipment constructor changed: {addr:#x}"
    def targets(row):
        result={int(c["target"],16) for c in row["calls"]}
        for line in row["assembly"]:
            m=re.search(r": b #0x([0-9a-f]+)$",line)
            if m:
                pc=int(line.split(":")[0],16);dst=int(m[1],16)
                if owner(pc)!=owner(dst):result.add(dst)
        return sorted(result)
    equipment_graph=[]
    visited=set()
    frontier=equipment_roots|{0x30ac1ec,0x1d27064,0x1d0f680,0x1d1068c}
    omitted=[]
    for depth in range(3):
        following=set()
        for address in sorted(frontier):
            if address in visited:continue
            visited.add(address)
            row=region(address,"equipment rule dispatch or RNG candidate")
            if row is None:
                omitted.append({"address":hex(address),"reason":"unmapped or missing method bound"});continue
            row["depth"]=depth
            row["direct_targets"]=[{"address":hex(dst),"metadata":index.get(dst,[])} for dst in targets(row)]
            row["indirect_sites"]=[line for line in row["assembly"] if re.search(r": (?:blr|br) x[0-9]+",line)]
            equipment_graph.append(row)
            for dst in targets(row):
                if dst in visited or dst not in index:continue
                names=index[dst]
                if any(c["class"] in equipment_types|rng_types or re.fullmatch(r"[A-Z]{11}",c["class"]) or c["class"] in {"Random","Math","RandomNumberGenerator"} for c in names):
                    following.add(dst)
        ranked=sorted(following,key=lambda a:(not any(c["class"] in equipment_types|rng_types for c in index[a]),a))
        omitted.extend({"address":hex(a),"reason":"next-level evidence budget"} for a in ranked[96:])
        frontier=set(ranked[:96])
    reverse_equipment=[]
    for call in n.callers(equipment_roots):
        a=owner(int(call["pc"],16))
        reverse_equipment.append({**call,"owner":hex(a) if a is not None else None,"metadata":index.get(a,[])})
    # The override is only descriptor construction, not selection. Scan
    # actual references to the source rule type slots observed in the
    # factory and constructor, and resolve the native generator class
    # reached by the seed setter. Direct calls into tiny getters are
    # absent because the compiler can inline them.
    proof_specs=[
        (0x31adee8,484,"f2ea6cccccd601af524716c73c9105beaec4af2ce545664c8c7ed5ebff7145c6"),
        (0x30ac1ec,292,"b5161a0d62129c9e5e0eb90a1d0b0e4b647777b84a8e365ad857868adb868fe3"),
        (0x312b470,312,"2c6bbcc60100d842b3e1fca0e8ba3bfef19ad021b6556437b0fc755687225b9d"),
        (0x1cc2704,8,"e5a5a8e826ac6ea384adecd27063ac602a87edf9762c758256c8e97271f4b199")]
    proof=[n.region(a,"verified acquired item and RNG evidence",size,digest) for a,size,digest in proof_specs]
    type_slots={0x40b6cd8:"EquipItem factory type",0x40b6ce0:"RequireItem base type",0x40b6cf0:"RandomAquiredItem factory type"}
    type_refs=[]
    for off,va,fs,flags in n.segments:
        if not flags&1:continue
        words=np.frombuffer(n.elf,dtype="<u4",count=fs//4,offset=off)
        for begin in range(0,len(words)-1,1024*1024):
            chunk=words[begin:min(len(words),begin+1024*1024+1)]
            a,b=chunk[:-1],chunk[1:]
            ii=np.flatnonzero(((a&0x9f000000)==0x90000000)&((b&0xffc00000)==0xf9400000)&((a&31)==((b>>5)&31)))
            av,bv=a[ii],b[ii]
            pc=va+(begin+ii.astype(np.int64))*4
            imm=(((av>>5)&0x7ffff)<<2|((av>>29)&3)).astype(np.int64)
            imm=np.where(imm>=0x100000,imm-0x200000,imm)
            addr=(pc&~0xfff)+(imm<<12)+(((bv>>10)&0xfff).astype(np.int64)*8)
            for k in np.flatnonzero(np.isin(addr,list(type_slots))):
                p=int(pc[k]);o=owner(p)
                type_refs.append({"pc":hex(p),"slot":hex(int(addr[k])),"label":type_slots[int(addr[k])],
                    "owner":hex(o) if o is not None else None,"metadata":index.get(o,[])})
    assert any(r["pc"]=="0x2fd1d8c" for r in type_refs), "EquipItem factory reference not recovered"
    assert any(r["pc"]=="0x2fd1dcc" for r in type_refs), "RandomAquiredItem factory reference not recovered"
    assert any(r["pc"]=="0x30abfec" for r in type_refs), "RequireItem base type reference not recovered"
    generator_classes={"GBKACKOEGLB","GCIIPDNLCOL","EAGDEBBPMII"}
    generator_roots={a for a,items in index.items() if any(x["class"] in generator_classes for x in items)}
    assert 0x1cc2704 in generator_roots
    runtime_owners={int(r["owner"],16) for r in type_refs if r["owner"] is not None}
    runtime_owners.update(int(r["owner"],16) for r in reverse_equipment if r["owner"] is not None)
    # Include preparation paths already observed for the source battle.
    runtime_owners.update({0x33c289c,0x33c1af0,0x33c1dc0,0x33c1524,0x329bcc8})
    runtime_regions=[]
    for address in sorted(runtime_owners|generator_roots):
        row=region(address,"source equipment consumer or RNG method")
        if row is None:continue
        row["direct_targets"]=[{"address":hex(dst),"metadata":index.get(dst,[])} for dst in targets(row)]
        row["indirect_sites"]=[line for line in row["assembly"] if re.search(r": (?:blr|br) x[0-9]+",line)]
        runtime_regions.append(row)
    rng_callers=[]
    for call in n.callers(generator_roots):
        a=owner(int(call["pc"],16))
        rng_callers.append({**call,"owner":hex(a) if a is not None else None,"metadata":index.get(a,[])})
    # Verified downstream edge: GAEHFGKOMGK.MOOHIPFLFPB (0x31d3d34)
    # calls the original bounded integer RNG at 0x31d3f2c. Capture
    # the complete consumer and its inventory helpers, not just RNG.
    selection_root=0x31d3d34
    assert any(r["owner"]==hex(selection_root) and r["pc"]=="0x31d3f2c"
               and r["target"]=="0x1d10740" for r in rng_callers)
    selection_roots={selection_root,0x31ce04c,0x34f8a68,0x34f8b5c,0x311dc48,0x31ccf74}
    selection_regions=[]
    selection_seen=set()
    selection_frontier=set(selection_roots)
    selection_omitted=[]
    for depth in range(3):
        following=set()
        for address in sorted(selection_frontier):
            if address in selection_seen:continue
            selection_seen.add(address)
            row=region(address,"equipment consumer, acquired inventory or reseeding")
            if row is None:
                selection_omitted.append(hex(address));continue
            row["depth"]=depth
            row["direct_targets"]=[{"address":hex(dst),"metadata":index.get(dst,[])} for dst in targets(row)]
            row["indirect_sites"]=[line for line in row["assembly"] if re.search(r": (?:blr|br) x[0-9]+",line)]
            selection_regions.append(row)
            for dst in targets(row):
                if dst in selection_seen or dst not in index:continue
                if any(re.fullmatch(r"[A-Z]{11}",m["class"]) for m in index[dst]):
                    following.add(dst)
        ranked=sorted(following,key=lambda a:(not any(m["class"] in {"GAEHFGKOMGK","DFEAFCIICKL","ENOAFJPMDNB","MPNDAICCHFJ"} for m in index[a]),a))
        selection_omitted.extend(hex(a) for a in ranked[64:])
        selection_frontier=set(ranked[:64])
    selector=next(r for r in selection_regions if r["address"]==hex(selection_root))
    native_selector_proof=[n.region(a,"verified acquired-item selector",size,digest) for a,size,digest in [
        (0x2fd1a28,2848,"32c13ccbde3a1d67141d044e1f1f2e8aad11ee5749540ea886a5a01af8f5f777"),
        (0x34f8a68,244,"7060cd72fe6ee4e3b25d38e06d76474a8463bdfef4806a3bc3938c792afc86cf"),
        (0x34f8b5c,284,"5c4c69fe44034d622803269bb1d70f2a30261f7ba97af180b29e15f49db0fba2"),
        (0x31d3d34,692,"b71516d1bdab46c319f1694fa16b3f8a0f8af5b686a18b9046b62e677d865421")]]
    assert any(c["pc"]=="0x31d3f2c" and c["target"]=="0x1d10740" for c in selector["calls"])
    assert selector["length"]<8192, "selector window truncated"
    direct_selection_callers=[]
    for call in n.callers({selection_root,0x31ce04c}):
        a=owner(int(call["pc"],16))
        direct_selection_callers.append({**call,"owner":hex(a) if a is not None else None,"metadata":index.get(a,[])})
    selector_report={"root":hex(selection_root),"regions":selection_regions,"verified_selector":native_selector_proof,
        "direct_callers":direct_selection_callers,"omitted":selection_omitted,
        "remaining_frontier":[hex(a) for a in sorted(selection_frontier-selection_seen)],
        "limitations":["RandomAquiredItem calls the acquired-item selector directly. Selector preserves inventory enumeration and filters non-null descriptors by exact Type. Construction/order of source inventory at +0x28 and refresh scheduling still require verification."]}
    # Publish small readable evidence separately from the compressed report.
    import json
    for row in selection_regions:
        if int(row["address"],16) in selection_roots:
            print("DOJO_ACQUIRED_SELECTOR",json.dumps(row,ensure_ascii=True),flush=True)
    print("DOJO_ACQUIRED_SELECTOR_CALLERS",json.dumps(direct_selection_callers,ensure_ascii=True),flush=True)
    # Acquired inventory is the list at GAEHFGKOMGK +0x28, read by
    # 0x31d3d34. Trace every method of this class, including aliases of
    # the list field (loads, not just stores), and refresh call sites.
    inventory_methods={a for a,items in index.items() if any(m["class"]=="GAEHFGKOMGK" for m in items)}
    assert selection_root in inventory_methods
    inventory_regions=[]
    inventory_access=[]
    refresh_roots={0x34f8b5c,0x31cdd14,0x31ccc1c,0x31ccf74,0x311dc48}
    refresh_callers=[]
    for call in n.callers(refresh_roots|inventory_methods):
        a=owner(int(call["pc"],16))
        row={**call,"owner":hex(a) if a is not None else None,"metadata":index.get(a,[])}
        refresh_callers.append(row)
    for address in sorted(inventory_methods|refresh_roots):
        row=region(address,"inventory list construction, mutation or rule refresh")
        if row is None:continue
        row["direct_targets"]=[{"address":hex(dst),"metadata":index.get(dst,[])} for dst in targets(row)]
        row["indirect_sites"]=[line for line in row["assembly"] if re.search(r": (?:blr|br) x[0-9]+",line)]
        row["inventory_field_access"]=[line for line in row["assembly"]
            if re.search(r": (?:ldr|ldur|str|stur|ldp|stp)\w* .*\[x[0-9]+, #0x28\]",line)]
        inventory_regions.append(row)
        if address in inventory_methods and row["inventory_field_access"]:
            inventory_access.append({"address":row["address"],"metadata":row["metadata"],
                "field_access":row["inventory_field_access"],"direct_targets":row["direct_targets"]})
    # Follow the known lifecycle refresh and collection initializers, plus
    # class-external refresh consumers identified by actual BL/B edges.
    lifecycle_addresses={int(r["owner"],16) for r in refresh_callers
        if r["target"] in {hex(a) for a in refresh_roots} and r["owner"] is not None}
    lifecycle_addresses.update({0x31cabe8,0x31cfaac,0x311e6e8,0x355cac8,0x312a838})
    # Resolve the predicate of the optional in-place replacement branch,
    # whose closure receives the new inventory record at +0x10.
    lifecycle_addresses.update(a for a,items in index.items() if any(
        m["class"] in {"GAEHFGKOMGK.LGHLCNIBLII","GAEHFGKOMGK.BDNCGMCLIBM"} for m in items))
    lifecycle_addresses.update(int(r["owner"],16) for r in refresh_callers
        if r["target"] in {"0x31d3728","0x31d39a4","0x31d482c"} and r["owner"] is not None)
    lifecycle=[]
    for address in sorted(lifecycle_addresses-(inventory_methods|refresh_roots)):
        row=region(address,"equipment refresh lifecycle caller")
        if row is None:continue
        row["direct_targets"]=[{"address":hex(dst),"metadata":index.get(dst,[])} for dst in targets(row)]
        lifecycle.append(row)
    lifecycle_proof=[n.region(a,"verified refresh controller",size,digest) for a,size,digest in [
        (0x31ce04c,416,"c85104bdd4d4ba44f9be898089ebd64e4304214a778894dde2ef11bbb0546d20"),
        (0x311dc48,512,"134f0ad59e4c5ffb61b94ae9ee08161e00fc5e2bcaf94fa293a28f0a64217e7b"),
        (0x31ccf74,204,"03f569ee1fa5e48df91b9514ae7a2858d2679f094b4a803c0c54394a5090aab5")]]
    inventory_proof=[n.region(a,"verified acquired inventory mutation and refresh",size,digest) for a,size,digest in [
        (0x31d3728,636,"303f7232980228ca8ac9105f1c306663da35f48f6ecbd1c5a1924130f84b7362"),
        (0x31d39a4,912,"2b0afd70e564072b880b896de6fed739e880d2dddf293b282c235df7af8c4ed7"),
        (0x31d482c,208,"217243f04c80fd86dba9b2fe071b3633ff8d924a1c0abf673f9f3ca65508ea79"),
        (0x31cdd14,444,"ff157d29fd0ca30f1ecd9b970ac7f9d60d6a95e8149bab0ae238456195d831e4")]]
    # Refresh is called from participant assignment 0x34ecde8 before
    # applying equipment at 0x316c4b0. Find the actual caller of assignment
    # and the rules constructor; do not assume two draws per Home entry.
    assignment=0x34ecde8
    apply_roots={assignment,0x316c4b0,0x316ffa8,0x33cb788,0x31db134,
                 0x33c289c,0x33c1af0,0x33c1dc0,0x33c1524,0x329bcc8,0x2fd1a28}
    assignment_proof=n.region(assignment,"verified participant equipment refresh before apply",220,
        "08c4fdb59d22e7d445309bc587e4a0d0096e56da745647f5311ec667b19598d6")
    clock_proof=n.region(0x1d1068c,"verified UTC tick reseed",180,
        "63edf053a63ca0a180efe6fc21eb17166dc67d53e5a4dcda233bc59db554cd2c")
    assert any(c["pc"]=="0x34ece5c" and c["target"]=="0x31cdd14" for c in assignment_proof["calls"])
    assert any(c["pc"]=="0x34ece78" and c["target"]=="0x316c4b0" for c in assignment_proof["calls"])
    assignment_regions=[]
    assignment_edges=[]
    visited_assignment=set()
    frontier_assignment=set(apply_roots)
    for depth in range(3):
        following=set()
        for address in sorted(frontier_assignment):
            if address in visited_assignment:continue
            visited_assignment.add(address)
            row=region(address,"participant construction and equipment application")
            if row is not None:
                row["depth"]=depth
                row["direct_targets"]=[{"address":hex(dst),"metadata":index.get(dst,[])} for dst in targets(row)]
                assignment_regions.append(row)
        for call in n.callers(frontier_assignment):
            a=owner(int(call["pc"],16))
            assignment_edges.append({**call,"owner":hex(a) if a is not None else None,"metadata":index.get(a,[])})
            if a is not None and a not in visited_assignment and any(re.fullmatch(r"[A-Z]{11}",m["class"]) for m in index[a]):
                following.add(a)
        frontier_assignment=set(sorted(following)[:64])
    assignment_report={"assignment":assignment_proof,"clock_reseed":clock_proof,
        "regions":assignment_regions,"reverse_edges":assignment_edges,
        "remaining_frontier":[hex(a) for a in sorted(frontier_assignment-visited_assignment)],
        "limitations":["Constructor refresh and participant refresh are separate native paths. The number of constructor executions per dojo scene and intervening shared RNG draws must be established before changing the port's draw count."]}
    for row in assignment_regions:
        if int(row["address"],16) in {assignment,0x316c4b0,0x316ffa8}:
            print("DOJO_EQUIPMENT_APPLY",json.dumps(row,ensure_ascii=True),flush=True)
    print("DOJO_EQUIPMENT_ASSIGNMENT_CALLERS",json.dumps([r for r in assignment_edges
        if r["target"] in {hex(assignment),"0x33cb788","0x31db134","0x316c4b0"}],ensure_ascii=True),flush=True)
    inventory_report={"verified_inventory":inventory_proof,"assignment":assignment_report,"methods":[{"address":hex(a),"metadata":index[a]} for a in sorted(inventory_methods)],
        "regions":inventory_regions,"field_access_candidates":inventory_access,
        "callers":refresh_callers,"lifecycle":lifecycle,"verified_lifecycle":lifecycle_proof,
        "limitations":["Field offsets in disassembly alone do not prove receiver identity or list mutation. Refresh of a general battle rule is not automatically a dojo-specific event."]}
    for row in lifecycle:
        if int(row["address"],16) in lifecycle_addresses and (int(row["address"],16)==0x312a838 or any(m["class"].startswith("GAEHFGKOMGK.") for m in row["metadata"])):
            print("DOJO_INVENTORY_PREDICATE",json.dumps(row,ensure_ascii=True),flush=True)
    print("DOJO_INVENTORY_METHODS",len(inventory_methods),"methods;",len(inventory_access),"field-access candidates",flush=True)
    for row in inventory_access:
        print("DOJO_INVENTORY_FIELD",json.dumps(row,ensure_ascii=True),flush=True)
    print("DOJO_ACQUIRED_REFRESH_CALLERS",json.dumps([r for r in refresh_callers
        if r["target"] in {hex(a) for a in refresh_roots}],ensure_ascii=True),flush=True)
    runtime_report={"proof":proof,"type_references":type_refs,
        "generator_methods":[{"address":hex(a),"metadata":index[a]} for a in sorted(generator_roots)],
        "generator_callers":rng_callers,"regions":runtime_regions,"selector":selector_report,"inventory_lifecycle":inventory_report,
        "limitations":["Type references and RNG calls are candidate links, not proven selection or eligibility."]}
    print("DOJO_RANDOM_RUNTIME",len(runtime_regions),"regions;",len(type_refs),"type references;",len(generator_roots),"generator methods",flush=True)
    equipment_report={"root_methods":[{"address":hex(a),"metadata":index[a]} for a in sorted(equipment_roots)],
        "constructor_fingerprints":{hex(a):v for a,v in fingerprints.items()},
        "regions":equipment_graph,"direct_callers":reverse_equipment,"omitted":omitted,"runtime_selection":runtime_report,
        "remaining_frontier":[hex(a) for a in sorted(frontier-visited)],
        "limitations":["Virtual slots require actual override resolution; no RNG or acquired-item eligibility is inferred from a candidate call."]}
    print("DOJO_RANDOM_ACQUIRED_ROOTS", equipment_report["root_methods"],flush=True)
    print("DOJO_RANDOM_ACQUIRED_GRAPH",len(equipment_graph),"regions;",len(reverse_equipment),"direct caller sites",flush=True)
    regions=[r for a,label in sorted(roots.items()) if (r:=region(a,label)) is not None]
    return {"literal_references":refs,"mass_candidates":mass_candidates,"reverse_callers":reverse_rows,"post_reset_and_disciple":post,"regions":regions,"random_acquired_item":equipment_report,
      "limitations":["Adjacent metadata bounds and direct references are candidates only; runtime mass aggregation and weapon dispatch not assumed."]}
