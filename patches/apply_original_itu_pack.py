#!/usr/bin/env python3
"""Import only byte-verified Itu source clips from the supplied ITU_ANIMS bundle.

The uploaded bundle is identified by its exact SHA-256; a differently packed
original APK bundle is accepted only when each TextAsset matches its pinned
payload SHA-256. Never map the extra eight coordinates to guessed bone names.
The five-node collision controller is deliberately separate from fighter poses.
"""
import hashlib,json,math,os,struct,zipfile
from pathlib import Path
import xml.etree.ElementTree as ET

PACK_SHA="a501cc24768844f299b17ec55a3f233fc1f9fd7eb0f92a8a510eab2b4ad009a8"
PACK_SIZE=1440758
XML_SHA="9fdcce0387db79376ca8506663f1f6de76cd07568e142ff3a9c2596b8c645d14"
# Captured from the actual ITU PACK.zip TextAsset payloads, not filenames alone.
EXPECTED={
"collision_box_trigger":(11,5,"c96d8eb749efc40dfca443de25a6147f0a57ce39609314467c7783031ccadd95"),
"hoaxen_ability_hit":(71,67,"5d6e3a07f6679c6856ac069e4769b9ced0b78a7619207e44edd49aa1310f1c15"),
"laido_katana_basic_slash_1":(52,75,"4c5868a8a6a84458bee3a9760438820e3aade8ab617e368b11791928f9d139bf"),
"laido_katana_basic_slash_3":(87,75,"e50d3798bf65adb4ba7d27acca7ed72ad3f2847e5168e1d857523f0b5c2449dc"),
"laido_katana_concentrate":(67,75,"576c19f4d77dd93d9107ed1b775cd0150d538bb6fb7ab779168f4dd9c0aa76bf"),
"laido_katana_heavy_slash":(52,75,"3f480a2aa69ccfcb309d4ad1dd82ada51ba494f5bb476e17d8544135f7354d2c"),
"laido_katana_idle":(102,75,"e44028fce8b6ea4586731abe60c6997fd447911fd5e91580f463eac025924085"),
"laido_katana_low_slash_2":(78,75,"6b4ba7f500e06ef6e2f981c12493cb92bfe8809756464c7cda22cf986649a103"),
"laido_katana_sf3_front_shadow_space_slash":(132,75,"72a73ac5a98ee266bbaae63751d164b117db7853b2531e647ecb71729a92bea6"),
"laido_katana_sf3_shadow_back_1":(67,75,"b0ebc516add12aac35f4202fd7de3de11bdc936234f9b874a3c03b8f0bf95861"),
"laido_katana_sf3_shadow_back_2":(107,75,"bf09829edb4f0bf7806518ad9dd461beeb05705ce41f23dc78df47d86acf328b"),
"laido_katana_sf3_shadow_back_hit":(65,67,"19dfaddfb21d99937dd032a541ca87f49da7df079f520810271998a8b0765b22"),
"laido_katana_space_cuts":(145,75,"427ac132ed0d4eb3e1d9731845d7d777d4ef2a0750ae766db1b61ecff71497ee"),
"laido_katana_spacetime_slash":(82,75,"2f84b11cb733aaf1fb17d60e9e905c1b723c243812bf7edc223a9f773af3bede"),
"laido_katana_spinning_slash_1":(55,75,"ab8a599fe70c34caac7b53697f6c7933ac350957603405099eca61e60c293619"),
"laido_katana_spinning_slash_2":(100,75,"43d95c2cb0845529c02c5b51dd4f43de06e4257b999f9cf05002664a3086bc7c"),
"laido_katana_spinnish_slash_hit_sf3":(70,67,"4f3ece80a06a0cd4a9e8271aae569f56f65bb41d4a4ef8162a1429965b53f1fc"),
"laido_katana_stance_e":(96,75,"35c16baca11fdc91a9d92a70d7d2da04d8abdebcd5e13cdab98a8cf63db04a49"),
"laido_katana_stance_e_idle":(73,75,"71e599b78880c1332ba36d3e1a3da4c82c66688e32ddacd3d6fe3b7f372ff7fa"),
"laido_katana_step_back":(23,75,"5802a4e6f492c79a43f5b923d71993db20e20801a0c1bb28286ad1132b716275"),
"laido_katana_step_forward":(23,75,"31b2a7d25525837ad727f88fcdba421d7b38d17aa70713d3f7cb2b36e0823fd5"),
"laido_katana_super_slash_4":(121,75,"b9ce9d2b25d059e89dbab9d177492c7a6bdb22536739cdb6c8b3c3f7a086b282"),
"laido_katana_upper_slash":(59,75,"3d01bb8886db3caefa27ead98fe0886ae6fdf20f6a42ee4c67b4cbdb06038c71"),
"laido_katana_win_e":(144,75,"a3f7d083e40a68eb98fa51dc0a5b429031281bb4eaf2581e0b2b53ba8e1809ea"),
}
BASE={"laido_katana_"+s for s in ("basic_slash_1","basic_slash_3","heavy_slash","idle","low_slash_2","spinning_slash_1","step_back","step_forward","super_slash_4","upper_slash")}
assert len(EXPECTED)==24 and sum(v[1]==75 for v in EXPECTED.values())==20
def sha(data):return hashlib.sha256(data).hexdigest()
def read(path):return json.loads(path.read_text(encoding="utf-8"))
def save(path,data):path.write_text(json.dumps(data,separators=(",",":"),allow_nan=False),encoding="utf-8")
def parse(name,b):
    count,nodes,digest=EXPECTED[name]
    if sha(b)!=digest:raise ValueError("unverified Itu payload "+name)
    assert struct.unpack_from("<I",b)[0]==count
    off=4; frames=[]; points=[]; roots=[]; depth=bytearray()
    for _ in range(count):
        marker,n=struct.unpack_from("<BI",b,off);off+=5
        assert marker in range(6) and n==nodes and off+n*12<=len(b),name
        p=list(struct.iter_unpack("<fff",b[off:off+n*12]))
        assert all(math.isfinite(x) for v in p for x in v),name
        if n>=67:
            roots.append(p[18][0])
            frames.append([marker,n,*struct.unpack_from("<III",b,off+18*12)])
            points.append([[x-p[18][0],y] for x,y,z in p])
            for i in range(67):depth.extend(b[off+i*12+8:off+i*12+12])
        off+=n*12
    assert off==len(b) or b[off:]==b"\1",name
    return frames,points,roots,bytes(depth)

def bundle_assets(blob):
    # This UnityFS v8 bundle has compressed block info at the end (0x80).
    # Decode just its storage blocks, then match the exact length-prefixed
    # TextAsset name and payload hash. False textual hits cannot be accepted.
    import lz4.block
    assert blob.startswith(b"UnityFS\0") and struct.unpack_from(">I",blob,8)[0] in (6,7,8)
    version=struct.unpack_from(">I",blob,8)[0]
    off=12
    for _ in range(2):off=blob.index(b"\0",off)+1
    size,compressed,uncompressed,flags=struct.unpack_from(">QIII",blob,off);off+=20
    assert size==len(blob) and 0<compressed<=size and 20<=uncompressed<=1_000_000
    if version>=7:off=(off+15)&~15
    def inflate(b,n,kind):
        if kind==0:assert len(b)==n;return b
        if kind in (2,3):return lz4.block.decompress(b,uncompressed_size=n)
        if kind==1:
            import lzma
            out=lzma.decompress(b)
            assert len(out)==n
            return out
        raise ValueError("unsupported UnityFS compression "+str(kind))
    info_start=size-compressed if flags&0x80 else off
    info=inflate(blob[info_start:info_start+compressed],uncompressed,flags&63)
    if not flags&0x80:off+=compressed
    if flags&0x200:off=(off+15)&~15
    block_count=struct.unpack_from(">I",info,16)[0]
    assert 0<block_count<=10000
    p=20;storage=bytearray()
    for _ in range(block_count):
        n,c,f=struct.unpack_from(">IIH",info,p);p+=10
        assert n<=64*1024*1024 and c<=len(blob)-off
        storage.extend(inflate(blob[off:off+c],n,f&63));off+=c
    lower=bytes(storage).lower()
    result={}
    for name in EXPECTED:
        needle=name.encode("ascii");start=0
        while True:
            i=lower.find(needle,start)
            if i<0:break
            start=i+len(needle)
            if i<4 or i%4 or struct.unpack_from("<I",storage,i-4)[0]!=len(needle):continue
            j=(start+3)&~3
            if j+4>len(storage):continue
            n=struct.unpack_from("<I",storage,j)[0]
            if j+4+n>len(storage):continue
            payload=bytes(storage[j+4:j+4+n])
            if sha(payload)==EXPECTED[name][2]:
                parse(name,payload)
                result[name]=payload
    return result

def collect(root,raw):
    found={};sources={};errors=[];bundles=[]
    def accept(name,data,source):
        if name in EXPECTED and sha(data)==EXPECTED[name][2]:
            parse(name,data);found[name]=data;sources[name]=source
    def bundle(data,source,strict=False):
        if strict and sha(data)!=PACK_SHA:raise ValueError("supplied ITU_ANIMS identity changed")
        try:
            rows=bundle_assets(data)
            bundles.append({"source":source,"sha256":sha(data),"matching_clips":len(rows)})
            for name,b in rows.items():accept(name,b,source+":"+name)
        except (ValueError,AssertionError,struct.error,ImportError,RuntimeError) as err:
            errors.append({"source":source,"error":str(err)[:250]})
            if strict:raise
    provided=os.environ.get("RF_ITU_PACK")
    if provided:
        p=Path(provided)
        if zipfile.is_zipfile(p):
            with zipfile.ZipFile(p) as z:
                names=[n for n in z.namelist() if Path(n).name.casefold()=="itu_anims"]
                assert len(names)==1,names
                bundle(z.read(names[0]),str(p)+":"+names[0],True)
        else:bundle(p.read_bytes(),str(p),True)
        assert set(found)==set(EXPECTED),"supplied pack incomplete"
    for name in EXPECTED:
        if name in found:continue
        row=raw.get(name,{})
        paths=[root/row["source"]] if row.get("source") else []
        names=[name]
        if name.endswith("_e"):names.append(name[:-1]+"E")
        if name.endswith("_e_idle"):names.append(name.replace("_e_idle","_E_idle"))
        for folder in ("equipment","reactions","boss191","clips"):
            paths.extend(root/"source_data"/folder/(n+".bytes") for n in names)
        for p in paths:
            if p.is_file():accept(name,p.read_bytes(),str(p.relative_to(root)))
            if name in found:break
    apk=Path(os.environ.get("RF_ORIGINAL_APK",""))
    apks=[apk] if apk.is_file() else list(apk.glob("*.apk")) if apk.is_dir() else []
    if len(apks)==1 and len(found)!=len(EXPECTED):
        with zipfile.ZipFile(apks[0]) as z:
            # Use named bundle or exact uploaded size, plus existing catalogue
            # entries for these particular TextAssets. Never crawl all bundles.
            members={i.filename:i for i in z.infolist() if not i.is_dir()}
            candidates={n for n,i in members.items() if Path(n).name.casefold()=="itu_anims" or i.file_size==PACK_SIZE}
            catalog=root/"analysis/bundle_catalog.json"
            if catalog.is_file():
                for row in read(catalog):
                    if any(Path(str(a.get("name",""))).stem.casefold() in EXPECTED for a in row.get("text_assets",[])):
                        if row.get("name") in members:candidates.add(row["name"])
            for n in sorted(candidates):
                if len(found)==len(EXPECTED):break
                data=z.read(n)
                if data.startswith(b"UnityFS\0"):bundle(data,n)
            for n in members:
                name=Path(n).stem.casefold()
                if name in EXPECTED and name not in found:accept(name,z.read(n),n)
    return found,sources,errors,bundles


def build_itu_rig(root, found):
    """Compile the alternate 75-node geometry from the original named macro graph.
    Preserve the old 67-node model for generic moves and ragdoll. The candidate
    order is validated by original idle positions and original model XML order;
    it is not evidence that the live native animation buffer is already wired.
    """
    import ast, copy, sys
    model_path=root/"source_data/equipment/mdl_weapon_itu_cosmic_katana.xml"
    skeleton_path=root/"source_data/equipment/mdl_skeleton.xml"
    model_bytes=model_path.read_bytes();skeleton_bytes=skeleton_path.read_bytes()
    assert sha(model_bytes)=="c167cf3fb675ea509c3a556b0d80492a31e0dd4a40535b290ef1990cada50168"
    assert sha(skeleton_bytes)=="c8e77fd9b5d3808b1c730d2f9d65e49c40470e5bbcf1af8f745d6c30a88e78fc"
    model=ET.fromstring(model_bytes);skeleton=ET.fromstring(skeleton_bytes)
    base=list(skeleton.find("Nodes"));nodes=list(model.find("Nodes"))
    assert len(base)==67 and len(nodes)==1292
    names=[n.tag for n in base]
    extra=["kNode"+str(i) for i in range(1,5)]+["sNode"+str(i) for i in range(1,5)]
    assert [n.tag for n in nodes[:8]]==extra
    # MKOAKJBABIJ.IBDHACHOPIC: the pinned native parser pairs only
    # names ending in "_1" with the same prefix followed by "_2".
    # Verify the extended ordered model against exactly that rule.
    def native_pairs(ordered):
        return [(i,ordered.index(n[:-2]+"_2")) for i,n in enumerate(ordered)
                if n.endswith("_1") and n[:-2]+"_2" in ordered]
    ordinary_pairs=native_pairs(names)
    extended_pairs=native_pairs(names+extra)
    assert len(set(names+extra))==75
    assert [31,30] in [list(p) for p in ordinary_pairs]
    assert ordinary_pairs==extended_pairs,("extended mirror pairs differ",extended_pairs)
    assert all(not n.endswith(("_1","_2")) for n in extra)
    assert all(n.get("Type")=="MacroNode" and n.get("NodesCount")=="4" for n in nodes[:8])
    weights=[]
    for n in nodes[:8]:
        children=[names.index(n.get("ChildNode"+str(i))) for i in range(1,5)]
        assert children==[22,21,20,19],(n.tag,children)
        weights.append([(j,float(n.get("LCC"+str(i+1)))) for i,j in enumerate(children)])
    def raw_pose(clip,frame):
        b=found[clip];offset=4
        for i in range(EXPECTED[clip][0]):
            marker,n=struct.unpack_from("<BI",b,offset);offset+=5
            if i==frame:
                assert n==75
                return list(struct.iter_unpack("<fff",b[offset:offset+12*n]))
            offset+=n*12
        raise ValueError("invalid original frame")
    def projected(p,w):
        return tuple(sum(p[j][axis]*v for j,v in w) for axis in range(3))
    def distance(a,b):
        return math.sqrt(sum((x-y)**2 for x,y in zip(a,b)))
    idle=raw_pose("laido_katana_idle",0)
    error=max(distance(projected(idle,w),idle[67+i]) for i,w in enumerate(weights))
    assert error<1.0,("candidate macro order does not match idle",error)
    # The independent authored nodes are genuinely required in the draw phase.
    attack=raw_pose("laido_katana_basic_slash_1",10)
    displacement=max(distance(projected(attack,w),attack[67+i]) for i,w in enumerate(weights))
    assert displacement>100.0,("no independently animated macro anchor",displacement)
    # Reuse the versioned source geometry importer itself. Execute definitions
    # and imports only (not its APK import entry point or top-level writes).
    converter=root/"tools/import_equipment.py"
    source=ast.parse(converter.read_text(encoding="utf-8"),filename=str(converter))
    allowed=[]
    for node in source.body:
        if isinstance(node,(ast.Import,ast.ImportFrom,ast.FunctionDef,ast.ClassDef)):
            allowed.append(node)
        elif isinstance(node,(ast.Assign,ast.AnnAssign)):
            try:ast.literal_eval(node.value)
            except (ValueError,TypeError,SyntaxError):continue
            allowed.append(node)
    scope={"__file__":str(converter),"__name__":"itu_source_geometry"}
    sys.path.insert(0,str(converter.parent))
    try:exec(compile(ast.Module(body=allowed,type_ignores=[]),str(converter),"exec"),scope)
    finally:sys.path.pop(0)
    def get_geometry(value):
        if isinstance(value,dict) and {"vertices","triangles","edges","capsules"}<=set(value):
            return {k:value[k] for k in ("vertices","triangles","edges","capsules")}
        if isinstance(value,(tuple,list)):
            for v in value:
                result=get_geometry(v)
                if result is not None:return result
        return None
    convert=scope["geometry"]
    old=get_geometry(convert(model_bytes,skeleton))
    assert old is not None,"source converter geometry schema changed"
    expected=read(root/"assets/equipment/geometry.json")["mdl_weapon_itu_cosmic_katana"]
    # Confirm the existing converter and exact source topology before changing anchors.
    assert json.loads(json.dumps(old))=={k:expected[k] for k in old},"baseline source geometry differs"
    extended_skeleton=copy.deepcopy(skeleton)
    extended_model=copy.deepcopy(model)
    sknodes=extended_skeleton.find("Nodes");mnodes=extended_model.find("Nodes")
    for n in list(mnodes)[:8]:
        sknodes.append(copy.deepcopy(n))
        mnodes.remove(n)
    extended=get_geometry(convert(ET.tostring(extended_model,encoding="utf-8"),extended_skeleton))
    assert extended is not None,"extended source geometry missing"
    assert len(old["triangles"])==len(extended["triangles"])==1577
    assert len(old["capsules"])==len(extended["capsules"])
    assert set(old["edges"])==set(extended["edges"])
    used={j for v in extended["vertices"] for j,w in v if w!=0.0}
    # The pinned 1577-figure model conversion uses kNode1..4. The other
    # four coordinates remain in the original pose buffer; do not require
    # them to appear in the rendered vertex weights or fabricate geometry.
    used_extra=used&set(range(67,75))
    assert used<=set(range(75)) and used_extra==set(range(67,71)),("unexpected source anchor set",sorted(used))
    source_macro_references={name:sum(v==name for e in nodes[8:] for k,v in e.attrib.items() if k.startswith("ChildNode")) for name in extra}
    def flatten(vertex,extended_flag):
        out=[0.0]*67
        for j,w in vertex:
            if j<67:out[j]+=w
            else:
                assert extended_flag and j<75
                for i,k in weights[j-67]:out[i]+=w*k
        return out
    before=[flatten(v,False) for v in old["vertices"]]
    after=[flatten(v,True) for v in extended["vertices"]]
    def match(a,b):
        assert max(abs(x-y) for x,y in zip(before[a],after[b]))<0.0002,("changed source LCC",a,b)
    # The converter retains source figure order. Validate every triangle and
    # named edge by collapsing the new anchors back through their original LCC.
    for a,b in zip(old["triangles"],extended["triangles"]):
        for i,j in zip(a,b):match(i,j)
    for name,e in old["edges"].items():
        for i,j in zip(e,extended["edges"][name]):match(i,j)
    for a,b in zip(old["capsules"],extended["capsules"]):
        match(a[0],b[0]);match(a[1],b[1]);assert a[2:]==b[2:]
    save(root/"assets/data/itu_extended_geometry.json",extended)
    # Exact model LCC for entry from an ordinary 67-node pose. Never
    # synthesize an additional animated node while a 75-node capture exists.
    save(root/"assets/data/itu_entry_weights.json",weights)
    report={"model_sha256":sha(model_bytes),"skeleton_sha256":sha(skeleton_bytes),
            "candidate_node_order":dict(zip(extra,range(67,75))),
            "native_suffix_mirror_pairs":extended_pairs,
            "extra_mirror_permutation":list(range(67,75)),
            "idle_lcc_error":error,"attack_anchor_displacement":displacement,
            "triangles":len(extended["triangles"]),"vertices":len(extended["vertices"]),
            "extra_indices":sorted(used_extra),"unreferenced_extended_indices":sorted(set(range(67,75))-used_extra),
            "source_macro_references":source_macro_references,
            "source_topology_verified":True,"live_native_binding_verified":False}
    print("RF_ITU_EXTENDED_RIG",json.dumps(report,ensure_ascii=True),flush=True)
    return report


def import_spin_chain(root,moves_bytes,found):
    """Preserve the two authored AnimationEnd branches and enable the
    ordinary cooldown. The enemy-specific reaction controller is separate."""
    names=("LaidoKatanaSpinningSlash1","LaidoKatanaSpinningSlashCoolDown1",
           "LaidoKatanaSpinningSlash2")
    moves=ET.fromstring(moves_bytes).find("Moves")
    by_name={}
    for name in names:
        rows=[m for m in moves if m.get("Name")==name]
        assert len(rows)==1,name
        by_name[name]=rows[0]
    start,cool,follow=(by_name[n] for n in names)
    clip=lambda m:Path(m.get("FileName")).stem.casefold()
    assert clip(start)==clip(cool)=="laido_katana_spinning_slash_1"
    assert clip(follow)=="laido_katana_spinning_slash_2"
    assert (start.get("FirstFrame"),start.get("EndFrame"))==("2","24")
    assert cool.get("FirstFrame")==follow.get("FirstFrame")=="25"
    assert all(m.get("MidFrames")=="1" for m in (start,cool,follow))
    assert all(m.find("./Events/AnimationEnd") is not None for m in (start,cool,follow))
    assert cool.find("./Conditions/Operator/CurrentAnimation").attrib=={"Name":names[0]}
    assert follow.find("./Conditions/Operator/CurrentAnimation").attrib=={"Player":"Enemy","Name":"LaidoKatanaSpinningSlashHit"}
    assert int(follow.get("Priority"))==550>int(cool.get("Priority"))==450
    assert {clip(start),clip(follow)}<=set(found)
    motion_path=root/"assets/equipment/moves.json"
    motion=read(motion_path)
    family=motion["LaidoKatana"]
    assert family["Spin"]["name"]==names[0] and family["Spin"]["clip"]==clip(start)
    # No damage intervals in the original cooldown; do not repeat first
    # phase's collision windows or invent a second strike.
    assert not cool.findall(".//Attack")
    assert not any(i.get("Name")=="Attack" for i in cool.findall("./Intervals/Interval"))
    family["ItuSpinCooldown"]={"name":names[1],"clip":clip(cool),"types":["LaidoKatana"],
        "action":"ItuSpinCooldown","priority":int(cool.get("Priority")),"intervals":[]}
    # Reuse the original build_physics.py attack conversion, checking
    # every source field before the follow-up becomes an available action.
    physics=read(root/"assets/equipment/physics.json")
    def verified_intervals(m):
        attacks=physics["moves"][m.get("Name")]["attacks"]
        authored=[i for i in m.findall("./Intervals/Interval") if i.get("Type")=="Attack"]
        assert len(attacks)==len(authored)
        for a,i in zip(attacks,authored):
            d=i.find("Damage");imp=i.find("Impulse")
            assert a["attack_id"]==i.get("ID")
            assert (a["start"],a["end"])==(int(i.get("Start"))-1,int(i.get("End"))-1)
            assert math.isclose(a["damage"],float(d.get("Value"))*100,abs_tol=1e-6)
            assert a["edges"]==[e.get("Name") for e in i.findall("./AttackingParts/Edge")]
            assert a["impulse"]==[float(imp.get(k,"0")) for k in "XYZ"]
            assert a["reaction"]==i.find("Hit").get("Name")
            assert a["damage_types"]==[{"attribute":v.get("Type"),"shift":float(v.get("Shift","0"))} for v in d.findall("Damage")]
        return attacks
    first_attacks=verified_intervals(start)
    follow_attacks=verified_intervals(follow)
    assert [(a["attack_id"],a["start"],a["end"],a["reaction"]) for a in first_attacks]==[("913",16,22,"LaidoKatanaSpinningSlashHit")]
    assert [(a["attack_id"],a["start"],a["end"],a["reaction"]) for a in follow_attacks]==[("914",32,34,"NoReaction"),("915",61,63,"Spinning")]
    family["ItuSpinFollow"]={"name":names[2],"clip":clip(follow),"types":["LaidoKatana"],
        "action":"ItuSpinFollow","priority":int(follow.get("Priority")),
        "intervals":[{k:a[k] for k in ("start","end","damage","edges")} for a in follow_attacks]}
    event="LaidoKatanaSpinningSlashHit"
    reactions=[m for m in moves if m.get("Name")==event]
    assert len(reactions)==1
    reaction=reactions[0];reaction_clip=clip(reaction)
    assert reaction_clip=="laido_katana_spinnish_slash_hit_sf3" and reaction_clip in found
    assert EXPECTED[reaction_clip][:2]==(70,67)
    assert reaction.find("./Events/Hit").attrib=={"Name":event}
    assert reaction.find("Align").attrib=={"Axis":"X|Z","ShiftModelNode":"NPivot"}
    assert reaction.find("./Align/Pivot").attrib=={"Object":"Nodes","Part":"NPivot"}
    assert reaction.find("./Align/Position").attrib=={"Player":"Enemy","Object":"Pivot","ShiftX":"-155"}
    assert reaction.find("./SetDirection/Impulse").attrib=={"Reverse":"1"}
    assert reaction.find("./Conditions/ModExists").attrib=={"Name":"MOD_TITAN","Not":"1"}
    assert reaction.find("./Conditions/CurrentAnimation").attrib=={"Name":"Physical","Not":"1"}
    assert reaction.find("./Conditions/CurrentInterval").attrib=={"Name":"TitanUnhittable","Not":"1"}
    # Do not silently force this named reaction through the generic hit
    # handler. Its enemy-pivot alignment and exclusion predicates still
    # require the original entry controller. Preserve the existing map.
    mapped=read(root/"assets/equipment/reactions.json")["mapping"].get("hit",{}).get(event)
    if mapped is not None:
        assert mapped.get("move",mapped.get("name"))==event and mapped["clip"]==reaction_clip
    timing=read(root/"assets/data/combat_timing.json")
    assert all(n+"|"+clip(by_name[n]) in timing["moves"] for n in names), "original spin timing missing"
    save(motion_path,motion)
    report={"first":names[0],"cooldown":names[1],"follow":names[2],
        "cooldown_current":names[0],"follow_enemy":"LaidoKatanaSpinningSlashHit",
        "branches":[{"name":m.get("Name"),"priority":int(m.get("Priority")),
            "clip":clip(m),"first":int(m.get("FirstFrame")),
            "end":int(m.get("EndFrame","0")),"xml":ET.tostring(m,encoding="unicode")} for m in (start,cool,follow)],
        "reaction":{"name":event,"clip":reaction_clip,"xml":ET.tostring(reaction,encoding="unicode"),
            "existing_hit_mapping":mapped,"enemy_pivot_entry_verified":False},
        "attack_ids":["913","914","915"],"follow_runtime_enabled":True}
    save(root/"assets/data/itu_spin_chain.json",report)
    print("RF_ITU_SPIN_CHAIN",json.dumps({k:v for k,v in report.items() if k!="branches"}),flush=True)

def import_itu(root):
    root=Path(root)
    raw_path=root/"analysis/native_transition_raw_frames.json"
    depth_path=root/"assets/equipment/ragdoll.json"
    depth_bin=root/"assets/equipment/ragdoll_depth.bin"
    clips_path=root/"assets/fight/clips.json"
    phys_path=root/"assets/equipment/physics.json"
    raw=read(raw_path);rd=read(depth_path);depth=rd["depth"];zdata=bytearray(depth_bin.read_bytes())
    clips=read(clips_path);phys=read(phys_path)
    found,sources,errors,bundles=collect(root,raw)
    assert BASE<=set(found),("ten known base clips no longer match",sorted(BASE-set(found)))
    moves_bytes=(root/"source_data/config/animations/moves.xml").read_bytes()
    assert sha(moves_bytes)==XML_SHA
    source_moves={}
    for m in ET.fromstring(moves_bytes).find("Moves"):
        name=Path(m.get("FileName","")).stem.casefold()
        if name in EXPECTED:
            source_moves.setdefault(name,[]).append(m.get("Name") or m.get("name"))
    out=root/"analysis/itu_raw";out.mkdir(parents=True,exist_ok=True)
    data_dir=root/"assets/data";data_dir.mkdir(parents=True,exist_ok=True)
    report={};child_payload=bytearray()
    for name,b in sorted(found.items()):
        frames,points,roots,z=parse(name,b)
        count,nodes,digest=EXPECTED[name]
        report[name]={"sha256":digest,"frames":count,"nodes":nodes,"source":sources[name],
                      "source_moves":source_moves.get(name,[])}
        path=out/(name+".bin");path.write_bytes(b)
        if nodes<67:
            report[name]["child_offset"]=len(child_payload)
            report[name]["child_bytes"]=len(b)
            child_payload.extend(b)
            continue
        if name in raw:
            assert raw[name]["sha256"]==digest and raw[name]["frames"]==frames,(name,"raw index conflict")
        raw[name]={"source":path.relative_to(root).as_posix(),"sha256":digest,"frames":frames}
        if name in depth:
            row=depth[name];off=row["offset"]
            assert row["frames"]==count and zdata[off:off+len(z)]==z,(name,"depth conflict")
        else:
            depth[name]={"frames":count,"offset":len(zdata)};zdata.extend(z)
        if name in phys["tracks"]:assert phys["tracks"][name]==roots,(name,"root conflict")
        phys["tracks"][name]=roots
        if name in clips["clips"]:
            existing=clips["clips"][name]["frames"]
            assert len(existing)==count
            for f,expected in zip(existing,points):
                assert len(f["points"])==nodes and all(math.isclose(x,y,abs_tol=1e-5,rel_tol=0.) for u,v in zip(f["points"],expected) for x,y in zip(u,v)),(name,"point conflict")
        else:
            clips["clips"][name]={"fps":30.0,"frames":[{"page":0,"rect":[0.]*4,"offset":[0.]*2,"size":[0.]*2,"points":p} for p in points],
                                  "source":name+".bytes","armed":False}
        names=set(source_moves.get(name,[]))
        if len(names)==1 and next(iter(names)) in phys["moves"]:
            phys["by_clip"].setdefault(name,next(iter(names)))
    save(raw_path,raw);save(depth_path,rd);depth_bin.write_bytes(zdata)
    save(clips_path,clips);save(phys_path,phys)
    (data_dir/"itu_child_frames.bin").write_bytes(child_payload)
    rig_report=build_itu_rig(root,found)
    import_spin_chain(root,moves_bytes,found)
    manifest={"pack_sha256":PACK_SHA,"clips":report,"rig_geometry":rig_report,"missing":sorted(set(EXPECTED)-set(found)),
              "bundles":bundles,"errors":errors,"rig_binding_verified":False}
    save(data_dir/"itu_original_clips.json",manifest)
    print("RF_ITU_IMPORT",json.dumps(manifest,ensure_ascii=True),flush=True)
    return manifest

if __name__=="__main__":
    # Standalone extraction check for the original supplied file.
    import sys
    p=Path(sys.argv[1])
    with zipfile.ZipFile(p) as z:
        names=[n for n in z.namelist() if Path(n).name.casefold()=="itu_anims"]
        assert len(names)==1
        b=z.read(names[0])
    assert sha(b)==PACK_SHA
    rows=bundle_assets(b);assert set(rows)==set(EXPECTED),sorted(set(EXPECTED)-set(rows))
    print("PASS: verified all 24 original payloads",sum(EXPECTED[n][0] for n in rows),"frames")
