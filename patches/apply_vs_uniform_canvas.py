#!/usr/bin/env python3
"""Preserve original VS source proportions on every screen aspect ratio."""
from pathlib import Path
import json, os, struct, hashlib, math, zipfile, re
import xml.etree.ElementTree as ET

root = Path.cwd()

# Repair the shop patch's currency helper if a prior workflow overlay emitted a literal backslash-n.
p = root / "src/menu_fidelity.rs"
text = p.read_text(encoding="utf-8")
literal = r"\nfn fit_number"
if literal in text:
    text = text.replace(literal, "\nfn fit_number", 1)
if "fn format_currency" not in text or "\nfn fit_number" not in text:
    raise SystemExit("Currency formatter newline repair failed")
if literal in text:
    raise SystemExit("Literal backslash-n remains in menu_fidelity.rs")
p.write_text(text, encoding="utf-8")

# Source identity and serialized field offsets recovered by audit 48622732709.
# The additional AppendInterval is loaded from the exact ARM64 image, not
# estimated from video. Both APK and host integration workflows supply it.
def source_vs():
    import UnityPy
    apk = Path(os.environ.get("RF_ORIGINAL_APK", ""))
    if apk.is_dir():
        candidates = sorted(apk.glob("*.apk"))
        if len(candidates) == 1: apk = candidates[0]
    if not apk.is_file():
        raise SystemExit("Original APK required to bind exact VS sequence")
    with zipfile.ZipFile(apk) as z:
        elf = z.read("lib/arm64-v8a/libil2cpp.so")
        if hashlib.sha256(elf).hexdigest() != "989303f321fc6abfc8dc4e7a15fb348b5038adc2a042b93aa7f7d36de98ed4d9":
            raise SystemExit("Original VS native source hash changed")
        ph = struct.unpack_from("<Q", elf, 32)[0]
        es, ct = struct.unpack_from("<HH", elf, 54)
        def native_bytes(addr,count):
            for i in range(ct):
                kind, flags, off, va, _, size, _, _ = struct.unpack_from("<IIQQQQQQ", elf, ph+i*es)
                if kind == 1 and va <= addr and addr+count <= va+size:
                    return elf[off+addr-va:off+addr-va+count]
            raise SystemExit(f"Unresolved native source {addr:#x}")
        def native_seconds(addr):
            v=struct.unpack("<f",native_bytes(addr,4))[0]
            if math.isfinite(v) and 0<v<=60:return v
            raise SystemExit(f"Unresolved native inscription duration {addr:#x}")
        extra=native_seconds(0xc66ca8)
        # ScreenFight.CreateRound 0x3163ea0 / CreateFight 0x3163a34
        # load these constants before calling the shared inscription timer.
        round_seconds=native_seconds(0xc66cf8)
        fight_seconds=native_seconds(0xc66e84)
        env = UnityPy.load(z.read("assets/bin/Data/sharedassets0.assets"))
        # UnityPy assigns a temporary name to an in-memory serialized file.
        # Bind to the stable APK member, path ID and payload digest instead.
        candidates = [o for o in env.objects if o.path_id==144 and o.type.name=="MonoBehaviour" and hashlib.sha256(o.get_raw_data()).hexdigest()=="ad0254b4b322fcb0a9f53576957dfdc7a67aa1794c7ef2fa912b075b2fbf05e7"]
        if len(candidates)!=1:
            raise SystemExit("Original VS component identity unresolved")
        controller=candidates[0]
        objects={o.path_id:o for o in env.objects if o.assets_file is controller.assets_file}
        raw=controller.get_raw_data()
        fields = struct.unpack_from("<15f", raw, 32)
        rects = {}
        def tree(o):
            try: return o.read_typetree()
            except Exception: return o.read_typetree(check_read=False)
        for o in objects.values():
            if o.type.name != "RectTransform": continue
            q = tree(o)
            rects[q["m_GameObject"]["m_PathID"]] = q
        def rect_data(q):
            def xy(key): return [q[key]["x"],q[key]["y"]]
            return {"position":xy("m_AnchoredPosition"),"size":xy("m_SizeDelta"),"scale":xy("m_LocalScale"),"pivot":xy("m_Pivot"),"rotation":q["m_LocalRotation"]}
        def component_rect(index):
            file_id, path_id = struct.unpack_from("<iq", raw, 92+index*12)
            if file_id != 0: raise SystemExit("Unexpected external VS component")
            component = objects[path_id]
            file_id, go = struct.unpack_from("<iq", component.get_raw_data(), 0)
            if file_id != 0: raise SystemExit("Unexpected external VS GameObject")
            q = rects[go]
            result = rect_data(q)
            result["parent"] = q["m_Father"]
            # Use named Unity fields only when actually present in the
            # serialized type tree; never infer offsets from a byte pattern.
            try: t = tree(component)
            except Exception: t = {}
            result["image_fields"] = {k:t[k] for k in ("m_Color","m_Type","m_FillMethod","m_FillAmount","m_FillOrigin") if k in t}
            # Unity player strips inherited Image fields from the type tree.
            # Audit 48624715721 recovered all three exact serialized payloads.
            # The Graphic RGBA and Image fields below follow the serialized
            # Unity UI base-class layout; require the full payload identity.
            image_hashes={
                2:"8b05ee10f8bd9fab098ace3c0eee4403f9715974765b4922c923c1bcd39e5c78",
                3:"c66d9d1559c18945f3305f2b87d12e87dc520ccfa757d47fe249f8621179e4e2",
                4:"ec9626e29f4879ab71dd60cd88c3c525d19d424b7d205d12df562c6f7bb2ae3a"}
            if index in image_hashes:
                b=component.get_raw_data()
                if hashlib.sha256(b).hexdigest()!=image_hashes[index]:
                    raise SystemExit("VS image payload identity changed")
                im={"m_Color":dict(zip(("r","g","b","a"),struct.unpack_from("<4f",b,44))),
                    "m_Type":struct.unpack_from("<i",b,100)[0],
                    "m_FillMethod":struct.unpack_from("<i",b,112)[0],
                    "m_FillAmount":struct.unpack_from("<f",b,116)[0],
                    "m_FillOrigin":struct.unpack_from("<i",b,124)[0]}
                for k,v in result["image_fields"].items():
                    if im[k]!=v:raise SystemExit(f"VS image field mismatch: {k}")
                result["image_fields"]=im
                result["image_layout"]="hash-locked serialized Unity UI fields"
            return result
        rects_source = [component_rect(i) for i in range(7)]
        # Audit 15: the VS root stretches to its dynamically assigned parent;
        # it is not itself a Canvas and has no serialized CanvasScaler.
        vs_root=objects[86]
        assert hashlib.sha256(vs_root.get_raw_data()).hexdigest()=="a14fccbb0a91454db88d0b3c5c7b4473baeeb8d6456c3c2449b3f89febfbd681"
        root_tree=tree(vs_root)
        assert root_tree["m_GameObject"]=={"m_FileID":0,"m_PathID":10}
        assert root_tree["m_Father"]=={"m_FileID":0,"m_PathID":0}
        assert root_tree["m_AnchorMin"]=={"x":0.0,"y":0.0} and root_tree["m_AnchorMax"]=={"x":1.0,"y":1.0}
        assert root_tree["m_SizeDelta"]=={"x":0.0,"y":0.0}
        root_canvas={"source":"sharedassets0.assets","rect_id":86,"game_object":10,"anchors":[[0.,0.],[1.,1.]],"size_delta":[0.,0.],"runtime_parent_verified":False,"current_scaling":"fight scene height match; runtime parent and widescreen behavior pending device comparison"}
        print("RF_VS_ROOT_CANVAS",json.dumps(root_canvas))
        # Audit 23: FightScene and the scaler share GameObject 5 in level6.
        # FightScene's serialized module reference points to PreFight.
        # This is static source evidence; the device runtime remains unverified.
        fight_env=UnityPy.load(z.read("assets/bin/Data/level6"))
        scalers=[o for o in fight_env.objects if o.type.name=="MonoBehaviour" and o.path_id==28 and hashlib.sha256(o.get_raw_data()).hexdigest()=="63a5ee1adcacbe83ebde44f4da55cf06504cdc6820fa0781a59d7bd63865b9d5"]
        assert len(scalers)==1,"Battle CanvasScaler source identity changed"
        scaler=struct.unpack_from("<iffffif",scalers[0].get_raw_data(),32)
        assert scaler==(1,100.,1.,2048.,1536.,0,1.)
        scenes=[o for o in fight_env.objects if o.type.name=="MonoBehaviour" and o.path_id==29 and hashlib.sha256(o.get_raw_data()).hexdigest()=="fe85d60f9c04ee9236d29e17e5134343343d5894903e4603c677a642151b4747"]
        assert len(scenes)==1,"FightScene source identity changed"
        assert struct.unpack_from("<iq",scenes[0].get_raw_data(),0)==(0,5)
        assert struct.unpack_from("<iq",scalers[0].get_raw_data(),0)==(0,5)
        assert struct.unpack_from("<iq",scenes[0].get_raw_data(),48)==(5,3)
        pre_env=UnityPy.load(z.read("assets/bin/Data/f4e7c67db3e479543b3d2409dd5829af"))
        pre=[o for o in pre_env.objects if o.type.name=="MonoBehaviour" and o.path_id==3 and hashlib.sha256(o.get_raw_data()).hexdigest()=="65937812567c4b5d5356a9f6375029b33f71e2d455e373e9275001cb99bfbd1b"]
        assert len(pre)==1,"PreFight source identity changed"
        fight_canvas={"reference_resolution":[scaler[3],scaler[4]],"match_width_or_height":scaler[6],"screen_match_mode":scaler[5],"reference_ppu":scaler[1],"fight_scene_id":29,"owner_id":5,"prefight_ref":[5,3],"static_binding_verified":True,"runtime_parent_verified":False}
        print("RF_VS_FIGHT_CANVAS_CANDIDATE",json.dumps(fight_canvas))
        # Audit 24: this exact APK returns immediately from the wide-screen
        # child-offset setter and visible-width limiter. Do not revive the
        # unreachable 16:9 restriction from the instructions after RET.
        ret=bytes.fromhex("c0035fd6")
        assert native_bytes(0x30e3958,4)==ret
        assert native_bytes(0x30e3bc0,4)==ret
        assert hashlib.sha256(native_bytes(0x30e3958,84)).hexdigest()=="ec8b6af85d81f4609cddae3b24cfc76fbf5a2610231f96c73f6caf400acc05cb"
        assert hashlib.sha256(native_bytes(0x30e3bc0,28)).hexdigest()=="889a0869b08a285dbc1afd031631a9dcf2d84d8d3c9483e465fef0f55ff5376a"
        wide=[o for o in fight_env.objects if o.type.name=="MonoBehaviour" and o.path_id==24 and hashlib.sha256(o.get_raw_data()).hexdigest()=="89a486a98464d41ca5eb3221e7720b6086cd8d794e41dd0b9a513e7ebc25a8ea"]
        assert len(wide)==1,"WideScreenController source identity changed"
        wide_raw=wide[0].get_raw_data()
        assert struct.unpack_from("<iq",wide_raw,32)==(0,4)
        assert struct.unpack_from("<iq",wide_raw,44)==(0,6)
        borders=[]
        for rid,gid,digest in ((19,4,"a7bc46449052750713d88556327772ab7bdca0ba7bbd20709b2e5ea7ffb5ac10"),(21,6,"8838dfeb89295b2d34f42a879997021bbf6fc59aed2f8494afa5ced044c2274e")):
            matches=[o for o in fight_env.objects if o.type.name=="RectTransform" and o.path_id==rid and hashlib.sha256(o.get_raw_data()).hexdigest()==digest]
            assert len(matches)==1
            q=tree(matches[0])
            assert q["m_GameObject"]=={"m_FileID":0,"m_PathID":gid}
            assert q["m_LocalScale"]=={"x":0.0,"y":0.0,"z":0.0}
            borders.append({"id":rid,"game_object":gid,"scale":[0,0,0],"serialized_position":q["m_AnchoredPosition"],"serialized_size":q["m_SizeDelta"]})
        wide_screen={"offset_setter_entry":"RET","visible_width_entry":"RET","borders":borders,"aspect_threshold":struct.unpack("<f",native_bytes(0xc66d78,4))[0],"runtime_verified":False}
        assert abs(wide_screen["aspect_threshold"]-16/9)<1e-6
        print("RF_VS_WIDE_SCREEN_SOURCE",json.dumps(wide_screen))
        # Audit 14 resolved the actual DOTweenSettings asset and both
        # LabelAlias components. Lock their original payloads rather than
        # relying on constructor defaults or manually selected font sizes.
        settings_path="assets/bin/Data/3118b91750be54c12a6c1832b0cfdff5"
        settings_env=UnityPy.load(z.read(settings_path))
        settings=[o for o in settings_env.objects if o.type.name=="MonoBehaviour" and o.path_id==1 and hashlib.sha256(o.get_raw_data()).hexdigest()=="d93a6ecb77854c1105ad069481ea44873b5c37441948fd72ad008bbac20c4f47"]
        assert len(settings)==1,"Original DOTweenSettings identity changed"
        settings_raw=settings[0].get_raw_data()
        assert tree(settings[0])["m_Name"]=="DOTweenSettings"
        ease=struct.unpack_from("<i",settings_raw,108)[0]
        assert ease==6,"Original DOTweenSettings ease no longer OutQuad"
        labels=[]
        for slot,cid,digest,shadow_id,shadow_hash in (
            (5,135,"8c64019945c292fb0ca273e0508dd510b1a25ab4c0605710637020b0be0374f5",137,"0303cc5dba3d162af46ebec6b923a864d49ce62fddca2813446d00ebe729fe8e"),
            (6,131,"4b77c3bdc9ef820cdd7f4c245353361a68c103c975c984737ff06c44f4646b1e",132,"7d1d3de94aa4c75a51fab45a9d78b2ff81d1ff515ef2cbb8d0e9a2bab77d11b3")):
            assert struct.unpack_from("<iq",raw,92+slot*12)==(0,cid)
            b=objects[cid].get_raw_data()
            assert hashlib.sha256(b).hexdigest()==digest and struct.unpack_from("<iq",b,16)==(1,156)
            color=list(struct.unpack_from("<4f",b,44))
            size=struct.unpack_from("<i",b,100)[0]
            best_fit,minimum,maximum,alignment=struct.unpack_from("<4i",b,108)
            assert all(math.isfinite(v) and 0<=v<=1 for v in color)
            assert best_fit==1 and 0<minimum<=size<=maximum and alignment==4
            shadow=objects[shadow_id].get_raw_data()
            assert hashlib.sha256(shadow).hexdigest()==shadow_hash
            assert struct.unpack_from("<iq",shadow,16)==(1,3025) and len(shadow)==60
            shadow_color=list(struct.unpack_from("<4f",shadow,32))
            shadow_offset=list(struct.unpack_from("<2f",shadow,48))
            assert all(math.isfinite(v) and 0<=v<=1 for v in shadow_color)
            assert all(math.isfinite(v) for v in shadow_offset)
            assert struct.unpack_from("<i",shadow,56)[0]==1
            labels.append({"component":cid,"sha256":digest,"color":color,"font_size":size,
                "shadow_color":shadow_color,"shadow_offset":shadow_offset,"shadow_use_graphic_alpha":True,
                "best_fit":bool(best_fit),"min_size":minimum,"max_size":maximum,"alignment":alignment,
                "effect_component":shadow_id,"effect_raw":shadow.hex()})
        tween_settings={"source":settings_path,"id":1,"sha256":hashlib.sha256(settings_raw).hexdigest(),"default_ease":ease,"ease_name":"OutQuad"}
        print("RF_VS_LABEL_SOURCE",json.dumps(labels))
        print("RF_VS_TWEEN_SOURCE",json.dumps(tween_settings))
        parent = rects_source[3]["parent"]
        if parent != rects_source[4]["parent"] or parent["m_FileID"]!=0:
            raise SystemExit("Unexpected VS stripe hierarchy")
        stripe_parent = rect_data(tree(objects[parent["m_PathID"]]))
        rot = stripe_parent["rotation"]
        if abs(rot["x"])+abs(rot["y"])>1e-5:
            raise SystemExit("VS stripe parent is not planar")
        # Quaternion z is sin(angle/2), not the rotation angle.
        stripe_parent["angle_unity"] = 2*math.atan2(rot["z"],rot["w"])
        stripe_parent["angle_ui"] = -stripe_parent["angle_unity"]
        logo_fields = rects_source[2]["image_fields"]
        logo_alpha = logo_fields.get("m_Color",{}).get("a")
        fills=[]
        for i,r in enumerate(rects_source[3:5]):
            im=r["image_fields"]
            exact=im.get("m_Type")==3 and im.get("m_FillMethod")==0 and im.get("m_FillOrigin") in (0,1) and "m_FillAmount" in im
            fills.append({"source_bound":exact,"origin":int(im["m_FillOrigin"]) if exact else 1-i,"start":float(im["m_FillAmount"]) if exact else 0.})
        result = {"fields":list(fields),"extra_interval":extra,"round_seconds":round_seconds,"fight_seconds":fight_seconds,"rects":rects_source,"stripe_parent":stripe_parent,"stripe_fills":fills,"logo_alpha_source_bound":logo_alpha is not None,"logo_alpha_start":float(logo_alpha) if logo_alpha is not None else 0.,"animation_seconds":sum(fields[8:]),"sequence_seconds":sum(fields[8:])+extra}
        result["root_canvas"]=root_canvas
        result["fight_canvas_candidate"]=fight_canvas
        result["wide_screen"]=wide_screen
        result["labels"]=labels
        result["tween_settings"]=tween_settings
        print("RF_VS_BOUND_SOURCE",json.dumps(result))
        return result

source = source_vs()

def recover_missing_vs_portraits():
    """Import missing exact-name original sprites, never a lookalike."""
    import UnityPy,gc
    from io import BytesIO
    mapping_path=root/"assets/data/prefight_portraits.json"
    mapping=json.loads(mapping_path.read_text(encoding="utf-8"))
    db=json.loads((root/"assets/data/content.json").read_text(encoding="utf-8"))
    wanted={w["attrs"].get("Avatar","").lower() for st in db["fights"] for w in st["warriors"]}
    wanted.add(db["profile"]["attrs"].get("Avatar","avatar_hero").lower())
    wanted={n for n in wanted if re.fullmatch(r"[a-z0-9_]+",n)}
    # The full source database also contains unused story opponents.
    # Report the map's actual zone families separately from that inventory.
    playable_zones={"ZONE_1","ZONE_RAIDDEMONS"}|{"ZONE_BOSSES_RF2_"+str(i) for i in range(1,7)}
    used={w["attrs"].get("Avatar","").lower() for st in db["fights"] if st.get("zone") in playable_zones for w in st["warriors"]}
    used.add(db["profile"]["attrs"].get("Avatar","avatar_hero").lower())
    used=used&wanted
    # A catalog key is not coverage if its packaged image is missing.
    stale=sorted(k for k,v in mapping.items() if not (root/"assets"/v).is_file())
    for key in stale:del mapping[key]
    # Reuse exact, already imported Users bindings from the source import
    # manifest. The filename alone is not proof of a portrait's identity.
    manifest_reused=[]
    manifest_path=root/"analysis/ui_import_report.json"
    if manifest_path.is_file():
        sprite_rows=json.loads(manifest_path.read_text(encoding="utf-8")).get("sprites",{})
        exact_manifest={}
        for name,row in sprite_rows.items():
            match=re.fullmatch(r"mod\.Users\.([a-z0-9_]+)",name,re.IGNORECASE)
            if not match or not isinstance(row,dict):continue
            key=match[1].lower()
            file=row.get("file")
            if key not in wanted or key in mapping or not isinstance(file,str):continue
            asset=root/"assets"/file
            if not asset.is_file() or asset.suffix.lower()!=".png":continue
            exact_manifest.setdefault(key,set()).add(file)
        for key,files in sorted(exact_manifest.items()):
            if len(files)!=1:continue
            file=next(iter(files))
            mapping[key]=file
            manifest_reused.append({"avatar":key,"file":file,"sha256":hashlib.sha256((root/"assets"/file).read_bytes()).hexdigest()})
    missing=wanted-set(mapping)
    candidates={}
    resource_candidates=[]
    errors=[]
    apk=Path(os.environ["RF_ORIGINAL_APK"])
    if apk.is_dir():
        files=sorted(apk.glob("*.apk"))
        if len(files)==1:apk=files[0]
    # Resolve exact Users namespace keys regardless of how Unity serialized
    # their path separators. Never strip arbitrary suffixes from avatar names.
    def users_key(name):
        name=str(name).replace("\\","/").lower()
        if name.endswith((".png",".asset",".sprite")):name=name.rsplit(".",1)[0]
        m=re.search(r"(?:^|/)(?:mod[./])?users[./]([a-z0-9_]+)$",name)
        return m[1] if m else None
    def avatar_key(name):
        return users_key(name) or str(name).lower()
    assert users_key("Assets/Resources/Mod/Users/boss_lynx.png")=="boss_lynx"
    assert users_key("mod.users.boss_lynx")=="boss_lynx"
    assert users_key("Users/boss_lynx_hd.png")=="boss_lynx_hd"
    assert users_key("unrelated/boss_lynx.png") is None
    # Record possible variant names for unresolved entries, but do not
    # import them until the original resource selector is recovered.
    variant_evidence={}
    def note_variant(name,path,obj_id=None):
        n=avatar_key(name)
        for k in missing:
            if n==k:continue
            if re.search(r"(?:^|[./_ -])"+re.escape(k)+r"(?:$|[./_ -])",n):
                rows=variant_evidence.setdefault(k,[])
                row={"name":str(name),"source":path,"id":obj_id}
                if row not in rows and len(rows)<16:rows.append(row)
    direct_images=[]
    magic_bundle_paths=[]
    resource_manager_evidence=[]
    catalog_evidence=[]
    if missing:
        with zipfile.ZipFile(apk) as z:
            for index,path in enumerate(z.namelist()):
                # Separate resource-catalog evidence from direct image imports.
                # A manifest hit is not a portrait until its target is resolved.
                base=path.rsplit("/",1)[-1].lower()
                if re.search(r"catalog|manifest|resource|assetbundle|addressable",base) and base.endswith((".json",".xml",".txt",".bytes",".bin")):
                    info=z.getinfo(path)
                    if info.file_size<=16*1024*1024:
                        raw=z.read(path)
                        for m in re.finditer(rb"(?i)(?:mod[./\\])?users[./\\]([a-z0-9_]+)",raw):
                            key=m[1].decode("ascii").lower()
                            if key in missing and len(catalog_evidence)<256:
                                catalog_evidence.append({"avatar":key,"source":path,"offset":m.start(),"key":m[0].decode("ascii"),"sha256":hashlib.sha256(raw).hexdigest()})
                note_variant(path,path)
                # Some Unity projects keep unbundled Users textures in the
                # APK. Only an exact namespaced PNG path is eligible.
                key=users_key(path)
                if key in missing and path.lower().endswith(".png"):
                    try:
                        from PIL import Image
                        raw=z.read(path)
                        with Image.open(BytesIO(raw)) as im:
                            if im.format!="PNG":raise ValueError("not a PNG")
                            image=im.convert("RGBA")
                        w,h=image.size
                        if min(w,h)<=0:raise ValueError("empty image")
                        stream=BytesIO();image.save(stream,format="PNG")
                        payload=stream.getvalue()
                        row={"avatar":key,"source":path,"name":path,"size":[w,h],
                             "object_type":"APK_PNG","source_key_bound":True,
                             "png_sha256":hashlib.sha256(payload).hexdigest(),
                             "source_sha256":hashlib.sha256(raw).hexdigest()}
                        direct_images.append(row)
                        rank=(1,w*h)
                        rows=candidates.setdefault(key,[])
                        if not rows or rank>=rows[0][0]:
                            if rows and rank>rows[0][0]:rows.clear()
                            if not any(r[1]["png_sha256"]==row["png_sha256"] for r in rows):
                                rows.append((rank,row,payload))
                    except Exception as exc:
                        if len(errors)<40:errors.append({"source":path,"error":str(exc)})
                basename=path.rsplit("/",1)[-1]
                unity_ext=basename.lower().endswith((".assets",".bundle",".unity3d",".assetbundle"))
                in_data=path.startswith("assets/bin/Data/")
                # Some Unity resource bundles can be placed in StreamingAssets
                # or other APK asset directories, not only bin/Data.
                known=(in_data or (path.startswith("assets/") and unity_ext)) and bool(re.fullmatch(r"[a-fA-F0-9]{32,64}",basename) or unity_ext or re.fullmatch(r"level\d+",basename))
                if not known:
                    if not path.startswith("assets/") or path.endswith("/"):continue
                    with z.open(path) as stream:header=stream.read(16)
                    if not header.startswith((b"UnityFS",b"UnityRaw",b"UnityWeb")):continue
                    magic_bundle_paths.append(path)
                try:
                    env=UnityPy.load(z.read(path))
                    # Resource paths may identify portraits even if the
                    # Sprite's internal name is different. Only accept an
                    # exact original Users resource key, never a basename
                    # from an arbitrary texture atlas.
                    resource_keys={}
                    for key,ptr in env.container.items():
                        note_variant(key,path)
                        match=users_key(key)
                        if match not in missing:continue
                        try:
                            # UnityPy 1.25 PPtr uses deref(), not get_obj().
                            obj=ptr.deref() if hasattr(ptr,"deref") else ptr if hasattr(ptr,"get_raw_data") else None
                            if obj is None:raise ValueError("unresolved container PPtr")
                            if obj is None:continue
                            if obj.type.name not in {"Sprite","Texture2D"}:continue
                            resource_keys.setdefault((obj.assets_file.name,obj.path_id),set()).add(match)
                            resource_candidates.append({"avatar":match,"resource":str(key),"source":path,"id":obj.path_id,"type":obj.type.name})
                        except Exception as exc:
                            if len(errors)<40:errors.append({"source":path,"resource":str(key),"error":str(exc)})
                    # Inspect the original ResourceManager itself: its exact
                    # local PPtrs may not be exposed by env.container.
                    # Never resolve an external PPtr by path ID alone.
                    local_objects={(o.assets_file.name,o.path_id):o for o in env.objects}
                    for manager in env.objects:
                        if manager.type.name not in {"ResourceManager","AssetBundle"}:continue
                        try:
                            try:tree=manager.read_typetree()
                            except Exception:tree=manager.read_typetree(check_read=False)
                            entries=tree.get("m_Container",[])
                            if isinstance(entries,dict):entries=entries.items()
                            for entry in entries:
                                if isinstance(entry,dict):
                                    key,ptr=entry.get("first"),entry.get("second")
                                elif isinstance(entry,(tuple,list)) and len(entry)==2:
                                    key,ptr=entry
                                else:continue
                                match=users_key(key)
                                if match not in missing or not isinstance(ptr,dict):continue
                                # AssetBundle.m_Container stores AssetInfo;
                                # ResourceManager.m_Container stores a PPtr.
                                ptr=ptr.get("asset",ptr)
                                if not isinstance(ptr,dict):continue
                                fid,pid=ptr.get("m_FileID"),ptr.get("m_PathID")
                                row={"avatar":match,"resource":str(key),"source":path,
                                     "manager_type":manager.type.name,"manager_id":manager.path_id,"file_id":fid,"path_id":pid}
                                obj=local_objects.get((manager.assets_file.name,pid)) if fid==0 else None
                                if obj is not None and obj.type.name in {"Sprite","Texture2D"}:
                                    resource_keys.setdefault((obj.assets_file.name,obj.path_id),set()).add(match)
                                    row["resolved_type"]=obj.type.name
                                if fid and isinstance(fid,int) and fid>0:
                                    externals=getattr(manager.assets_file,"externals",[])
                                    if fid<=len(externals):
                                        external=externals[fid-1]
                                        row["external_path"]=str(getattr(external,"path",""))
                                        guid=getattr(external,"guid",None)
                                        if isinstance(guid,bytes):row["external_guid"]=guid.hex()
                                resource_manager_evidence.append(row)
                        except Exception as exc:
                            if len(errors)<40:errors.append({"source":path,"manager":manager.path_id,"error":str(exc)})
                    for o in env.objects:
                        if o.type.name not in {"Sprite","Texture2D"}:continue
                        try:
                            name=o.peek_name()
                            if not isinstance(name,str):
                                name=o.read().m_Name
                        except Exception:
                            try:name=o.read().m_Name
                            except Exception:continue
                        note_variant(name,path,o.path_id)
                        keys=set(resource_keys.get((o.assets_file.name,o.path_id),set()))
                        exact=avatar_key(name)
                        if exact in missing and (o.type.name=="Sprite" or users_key(name)==exact):
                            keys.add(exact)
                        # Conflicting name and resource key is not a match.
                        if len(keys)!=1:continue
                        key=next(iter(keys))
                        if key not in missing:continue
                        if key=="boss_jingle_belle":
                            # Audit 20: high-only loader returns Sprite, not Texture2D.
                            # The baron texture is 512x512 but its actual Sprite is 356x356.
                            # Prefer the largest exact bound Sprite for the HD port.
                            # Bundle precedence in the live original remains unverified.
                            if o.type.name!="Sprite":continue
                            expected={
                                "assets/sfml_data/gamedata/bundles/ADDITIONAL/baron":("c5db80e707746b95bea786b3833f9940566d010869b12030f489dafb252a6fe7",(356,356)),
                                "assets/sfml_data/gamedata/bundles/RAIDS V3 CONTENT/EXTRAS_2":("2615491b7c15ba6936621edb3e84f3d32eab99b7acd0d3f0c6fc28e4b52f482c",(512,512)),
                            }
                            if path not in expected or key not in resource_keys.get((o.assets_file.name,o.path_id),set()):
                                raise SystemExit("Unverified Jingle Belle Sprite candidate")
                            assert hashlib.sha256(o.get_raw_data()).hexdigest()==expected[path][0]
                        try:
                            image=o.read().image.convert("RGBA")
                            if key=="boss_jingle_belle":assert image.size==expected[path][1]
                            w,h=image.size
                            if min(w,h)<=0:continue
                            stream=BytesIO();image.save(stream,format="PNG")
                            payload=stream.getvalue()
                            row={"avatar":key,"source":path,"id":o.path_id,"name":name,"size":[w,h],
                                 "object_type":o.type.name,"source_key_bound":key in resource_keys.get((o.assets_file.name,o.path_id),set()),
                                 "sprite_sha256":hashlib.sha256(o.get_raw_data()).hexdigest(),
                                 "png_sha256":hashlib.sha256(payload).hexdigest()}
                            # Exact Users resource paths outrank bare names.
                            # Within the same evidence class, retain the HD candidate.
                            # Distinct equally ranked images remain ambiguous.
                            rows=candidates.setdefault(key,[])
                            area=(int(row["source_key_bound"]),w*h)
                            if rows and area<rows[0][0]:continue
                            if rows and area>rows[0][0]:rows.clear()
                            same=next((i for i,r in enumerate(rows) if r[1]["png_sha256"]==row["png_sha256"]),None)
                            if same is None:
                                rows.append((area,row,payload))
                            elif row["object_type"]=="Sprite" and rows[same][1]["object_type"]!="Sprite":
                                # The original high-mode loader returns Sprite.
                                # Prefer a Sprite only when decoded pixels are identical;
                                # never resolve conflicting images by this preference.
                                rows[same]=(area,row,payload)
                        except Exception as exc:
                            if len(errors)<40:errors.append({"source":path,"name":name,"error":str(exc)})
                    del env
                except Exception as exc:
                    if len(errors)<40:errors.append({"source":path,"error":str(exc)})
                if index%32==0:gc.collect()
    imported=[];ambiguous=[]
    for key,rows in sorted(candidates.items()):
        if len(rows)!=1:
            ambiguous.append({"avatar":key,"candidates":[r[1] for r in rows]});continue
        _,row,payload=rows[0]
        dest=root/"assets/original_ui/prefight"/(key+".png")
        dest.parent.mkdir(parents=True,exist_ok=True)
        dest.write_bytes(payload)
        mapping[key]=dest.relative_to(root/"assets").as_posix()
        imported.append(row)
    for row in imported:
        if row["avatar"]=="boss_jingle_belle":
            assert row["source"]=="assets/sfml_data/gamedata/bundles/RAIDS V3 CONTENT/EXTRAS_2" and row["size"]==[512,512] and row["object_type"]=="Sprite"
            row["selection_policy"]="largest exact original Sprite for high-only VS; live bundle precedence unverified"
    mapping_path.write_text(json.dumps(mapping,sort_keys=True),encoding="utf-8")
    report={"wanted":len(wanted),"mapped":len(wanted.intersection(mapping)),"imported":imported,
        "unmatched":sorted(wanted-set(mapping)),"stale_mapping":stale,"ambiguous":ambiguous,"errors":errors,
        "map_zone_wanted":len(used),"map_zone_mapped":len(used.intersection(mapping)),
        "map_zone_unmatched":sorted(used-set(mapping)),"manifest_reused":manifest_reused,"exact_resource_candidates":resource_candidates,
        "direct_original_png":direct_images,"resource_manager_evidence":resource_manager_evidence,
        "catalog_evidence":catalog_evidence,"magic_discovered_bundles":magic_bundle_paths,
        "map_zone_coverage":{zone:{"wanted":sorted(keys),"missing":sorted(keys-set(mapping))}
            for zone in sorted(playable_zones)
            for keys in [{w["attrs"].get("Avatar","").lower() for st in db["fights"] if st.get("zone")==zone for w in st["warriors"]}&wanted]},
        "unresolved_variant_evidence":{k:v for k,v in sorted(variant_evidence.items()) if k not in mapping},
        "limitations":["Map zone coverage is not a guarantee of actual mode reachability.","Exact Users resource keys outrank bare names; largest candidate within the same evidence class is not yet proven to match original resolution-selection metadata."]}
    # Report the exact current selector's first Warrior separately from
    # every catalog entry. Map zone membership alone is not reachability.
    selected_by_mode={}
    for st in db["fights"]:
        if st.get("zone") not in playable_zones or not st["warriors"]:continue
        avatar=st["warriors"][0]["attrs"].get("Avatar","").lower()
        mode=st.get("kind") or st.get("battle") or "unknown"
        row=selected_by_mode.setdefault(mode,{"stages":0,"missing_avatar_stages":0,"keys":set()})
        row["stages"]+=1
        if avatar:row["keys"].add(avatar)
        else:row["missing_avatar_stages"]+=1
    selected_keys=set()
    for row in selected_by_mode.values():
        keys=row.pop("keys")
        selected_keys.update(keys)
        row.update({"wanted":sorted(keys),"mapped":sorted(keys.intersection(mapping)),"missing":sorted(keys-set(mapping))})
    report["current_selector_map_zone"]={"wanted":len(selected_keys),"mapped":len(selected_keys.intersection(mapping)),"missing":sorted(selected_keys-set(mapping)),"by_mode":selected_by_mode}
    print("RF_VS_PORTRAIT_RECOVERY",json.dumps(report,ensure_ascii=False),flush=True)
    return report

source["portrait_recovery"]=recover_missing_vs_portraits()

def recover_vs_font_metrics():
    # Measure the actual localized source font in normalized canvas units.
    # The font's measured advances and pair adjustments are used for
    # a bounded word-wrap fit. Unity TextGenerator parity still requires
    # device comparison, especially shaping and locale scaling.
    from PIL import ImageFont
    catalog=json.loads((root/"assets/data/original_font_bindings.json").read_text(encoding="utf-8"))
    locale=catalog["locales"][catalog["language"]]
    font_path=root/"assets"/locale["content"]
    font=ImageFont.truetype(str(font_path),size=256)
    db=json.loads((root/"assets/data/content.json").read_text(encoding="utf-8"))
    # Include the localized alphabet and all printable characters in content.
    chars=set(chr(n) for a,b in ((32,127),(160,256),(0x400,0x530)) for n in range(a,b))
    def visit(v):
        if isinstance(v,str):chars.update(c for c in v if c.isprintable())
        elif isinstance(v,dict):
            for x in v.values():visit(x)
        elif isinstance(v,list):
            for x in v:visit(x)
    visit(db)
    advances={str(ord(c)):font.getlength(c)/256.0 for c in sorted(chars)}
    # Cover Latin and Russian names without measuring the Cartesian
    # product of every unrelated character in the content database.
    alphabet=sorted(c for c in chars if c==" " or c.isalpha() and (ord(c)<128 or 0x400<=ord(c)<0x450 or c in "Ёё"))
    adjustments={}
    for a in alphabet:
        for b in alphabet:
            delta=font.getlength(a+b)/256.0-advances[str(ord(a))]-advances[str(ord(b))]
            if abs(delta)>1e-5:
                adjustments[a+b]=delta
    metrics={"source":locale["content"],"font_sha256":hashlib.sha256(font_path.read_bytes()).hexdigest(),
        "language":catalog["language"],"locale_scale":locale["scale"],"line_spacing":locale["line_spacing"],
        "advances":advances,"pair_adjustments":adjustments,"missing_advance":font.getlength("\ufffd")/256.0}
    (root/"assets/data/vs_font_metrics.json").write_text(json.dumps(metrics,ensure_ascii=False),encoding="utf-8")
    print("RF_VS_FONT_METRICS",json.dumps({k:v for k,v in metrics.items() if k not in {"advances","pair_adjustments"}}|{"glyphs":len(advances),"pairs_measured":len(alphabet)**2,"nonzero_pair_adjustments":len(adjustments)}))
    return {"source":metrics["source"],"glyphs":len(advances),"language":metrics["language"]}
source["font_metrics"]=recover_vs_font_metrics()

# The retained source catalog includes UI prefabs stored in separate bundles,
# which are not part of sharedassets0.assets. Bind only a unique exact
# FightUI.round sprite reference; never substitute a round-win marker.
def source_round_art():
    catalog=json.loads((root/"assets/data/original_ui_catalog.json").read_text())
    candidates=[]
    for scene,sc in catalog["scenes"].items():
        nodes={n["path_id"]:n for n in sc["nodes"]}
        def bounds(i,seen=()):
            if i in seen:raise ValueError("cyclic RectTransform")
            n=nodes[i];p=n["parent"]
            x,y,pw,ph=bounds(p[1],seen+(i,)) if p[0]==0 and p[1] in nodes else (0.,0.,2730.,1536.)
            a,b,v,o,d=[n[k] for k in ("anchor_min","anchor_max","pivot","anchored_position","size_delta")]
            w=pw*(b[0]-a[0])+d[0];h=ph*(b[1]-a[1])+d[1]
            return x+pw*(a[0]+(b[0]-a[0])*v[0])+o[0]-w*v[0],y+ph*(a[1]+(b[1]-a[1])*v[1])+o[1]-h*v[1],w,h
        for i,n in nodes.items():
            for c in n["components"]:
                im=c.get("image") or {};file=im.get("file") or ""
                if Path(file).name.lower()!="fightui.round.png" or not (root/"assets"/file).is_file():continue
                try:x,y,w,h=bounds(i)
                except (KeyError,ValueError):continue
                if not all(math.isfinite(v) for v in (x,y,w,h)) or min(w,h)<=0:continue
                # ScreenFight.CreateRound (0x3163d3c) activates the same
                # inscription image and a separate numeric Text component.
                # Resolve only a unique numeric label in the local hierarchy.
                def ancestors(k):
                    result=[]
                    while k in nodes and k not in result:
                        result.append(k)
                        parent=nodes[k]["parent"]
                        if parent[0]!=0:break
                        k=parent[1]
                    return result
                branch=ancestors(i)[:3]
                labels=[];shades=[]
                for j,other in nodes.items():
                    if j==i or not set(branch).intersection(ancestors(j)[:3]):continue
                    try:lx,ly,lw,lh=bounds(j)
                    except (KeyError,ValueError):continue
                    if not all(math.isfinite(v) for v in (lx,ly,lw,lh)) or min(lw,lh)<=0:continue
                    rr=[lx,1536.-ly-lh,lw,lh]
                    for comp in other["components"]:
                        label=comp.get("label") or {}
                        if label:
                            name=re.sub(r"[^a-z0-9]","",other["name"].lower())
                            value=str(label.get("text","")).strip()
                            if name in {"roundnumber","roundnum","roundcount","numberround","roundindex"} or (name in {"number","num","count","round","roundtext","text","label"} and re.fullmatch(r"[0-9]+",value)):
                                color=label.get("color");size=label.get("font_size")
                                if isinstance(color,list) and len(color)==4 and isinstance(size,(int,float)) and size>0 and all(isinstance(v,(int,float)) and math.isfinite(v) for v in color):
                                    labels.append({"id":j,"name":other["name"],"text":value,"binding":scene+":"+str(j),"rect":rr,"font_size":size,"color":color,"alignment":label.get("alignment")})
                        im=comp.get("image") or {}
                        name=re.sub(r"[^a-z0-9]","",other["name"].lower())
                        color=im.get("color")
                        if name in {"darken","darkening","blackout","fade","fadescreen","shade","darkbackground","darkenbackground","roundbackground","roundshade"} and isinstance(color,list) and len(color)==4 and all(isinstance(v,(int,float)) and math.isfinite(v) for v in color) and max(abs(v) for v in color[:3])<1e-5 and 0<color[3]<=1 and lx<=1 and ly<=1 and lx+lw>=2729 and ly+lh>=1535 and not im.get("file"):
                            shades.append({"id":j,"name":other["name"],"color":color,"rect":rr})
                print("RF_ROUND_RELATED",json.dumps({"scene":scene,"id":i,"labels":labels,"shades":shades,"branch":branch}))
                candidates.append({"scene":scene,"source":sc["source"],"sha256":sc["sha256"],"id":i,"file":file,"rect":[x,1536.-y-h,w,h],"number":labels[0] if len(labels)==1 else None,"shade":shades[0] if len(shades)==1 else None})
    print("RF_ROUND_ART_CANDIDATES",json.dumps(candidates))
    return candidates[0] if len(candidates)==1 else None
round_art=source_round_art()

# Resolve the authored FIGHT sprite independently of ROUND. Do not treat
# the old 34%-of-window layout as original, or infer a shared transform
# just because ScreenFight uses the same inscription timer.
def source_fight_art():
    catalog=json.loads((root/"assets/data/original_ui_catalog.json").read_text())
    candidates=[]
    for scene,sc in catalog["scenes"].items():
        nodes={n["path_id"]:n for n in sc["nodes"]}
        def bounds(i,seen=()):
            if i in seen:raise ValueError("cyclic RectTransform")
            n=nodes[i];p=n["parent"]
            x,y,pw,ph=bounds(p[1],seen+(i,)) if p[0]==0 and p[1] in nodes else (0.,0.,2730.,1536.)
            a,b,v,o,d=[n[k] for k in ("anchor_min","anchor_max","pivot","anchored_position","size_delta")]
            w=pw*(b[0]-a[0])+d[0];h=ph*(b[1]-a[1])+d[1]
            return x+pw*(a[0]+(b[0]-a[0])*v[0])+o[0]-w*v[0],y+ph*(a[1]+(b[1]-a[1])*v[1])+o[1]-h*v[1],w,h
        for i,n in nodes.items():
            for c in n["components"]:
                im=c.get("image") or {};file=im.get("file") or ""
                if Path(file).name.lower()!="fightui.fight.png" or not (root/"assets"/file).is_file():continue
                try:x,y,w,h=bounds(i)
                except (KeyError,ValueError):continue
                if not all(math.isfinite(v) for v in (x,y,w,h)) or min(w,h)<=0:continue
                color=im.get("color")
                if not (isinstance(color,list) and len(color)==4 and all(isinstance(v,(int,float)) and math.isfinite(v) and 0<=v<=1 for v in color)):
                    color=None
                candidates.append({"scene":scene,"source":sc["source"],"sha256":sc["sha256"],"id":i,"file":file,"rect":[x,1536.-y-h,w,h],"color":color})
    print("RF_FIGHT_ART_CANDIDATES",json.dumps(candidates,ensure_ascii=False))
    return candidates[0] if len(candidates)==1 else None
fight_art=source_fight_art()

def source_shared_inscription():
    # ScreenFight.CreateFight and CreateRound both address image +0x68.
    # The retained prefab has a HorizontalLayoutGroup; the single active
    # FIGHT child is centered, unlike the authored ROUND + number pair.
    import UnityPy
    apk=Path(os.environ.get("RF_ORIGINAL_APK",""))
    if apk.is_dir():
        candidates=sorted(apk.glob("*.apk"))
        if len(candidates)==1:apk=candidates[0]
    member="assets/bin/Data/7face4393a9ff8549b623e3cb44295e4"
    with zipfile.ZipFile(apk) as z: raw=z.read(member)
    if hashlib.sha256(raw).hexdigest()!="bbcaa4b828d4e2000d940d4c45191fb531f71232b1ed873aa61f1bddf15303fe":
        raise SystemExit("Original shared inscription prefab identity changed")
    env=UnityPy.load(raw)
    objects={o.path_id:o for o in env.objects}
    def locked(i,digest):
        b=objects[i].get_raw_data()
        if hashlib.sha256(b).hexdigest()!=digest:raise SystemExit(f"Inscription component {i} identity changed")
        return b
    controller=locked(18,"5ff7d39310677f339affbaa99c157521a547aa44d3c855a58cf0da964040fc73")
    group=locked(19,"00b7a945c80ff2acb8c640a547bf7ae9b71303fc63136394cd71dfcc2e890dd3")
    shade=locked(26,"fd73a0ed635ae7137cec41589d06d1dd7ee9ca6c2a88d015d46a15ed6ec70903")
    def tree(i):
        try:return objects[i].read_typetree()
        except Exception:return objects[i].read_typetree(check_read=False)
    panel=tree(13); image=tree(16); root_rect=tree(15); bg=tree(12)
    def xy(q,key):return [q[key]["x"],q[key]["y"]]
    def stretched(q):
        return xy(q,"m_AnchorMin")==[0,0] and xy(q,"m_AnchorMax")==[1,1] and xy(q,"m_SizeDelta")==[0,0] and xy(q,"m_AnchoredPosition")==[0,0]
    assert stretched(panel) and stretched(root_rect) and stretched(bg)
    assert image["m_Father"]["m_PathID"]==13
    assert [p["m_PathID"] for p in panel["m_Children"]]==[16,17]
    padding=list(struct.unpack_from("<4i",group,32))
    alignment,spacing=struct.unpack_from("<if",group,48)
    assert padding==[0,0,0,0] and alignment==4
    color=list(struct.unpack_from("<4f",shade,44))
    assert color[:3]==[0,0,0] and 0<=color[3]<=1
    shade_active=bool(tree(4).get("m_IsActive",False))
    go=image["m_GameObject"]["m_PathID"]
    image_components=[p["component"]["m_PathID"] for p in tree(go)["m_Component"]]
    component_ids=[i for i in image_components if objects[i].type.name=="MonoBehaviour"]
    payloads=[{"id":i,"sha256":hashlib.sha256(objects[i].get_raw_data()).hexdigest(),"raw_hex":objects[i].get_raw_data().hex()} for i in component_ids]
    # The serialized ScreenFight image PPtr resolves to component 24.
    # All component bytes are covered by the original prefab digest.
    assert struct.unpack_from("<iq",controller,72)==(0,24) and 24 in component_ids
    image_raw=objects[24].get_raw_data()
    assert struct.unpack_from("<iq",image_raw,0)==(0,go) and len(image_raw)>=136
    image_color=list(struct.unpack_from("<4f",image_raw,44))
    assert all(math.isfinite(v) and 0<=v<=1 for v in image_color)
    image_type=struct.unpack_from("<i",image_raw,100)[0]
    preserve_aspect=bool(image_raw[104])
    # Match LayoutElement by the exact original MonoScript PPtr.
    layout_script=struct.unpack_from("<iq",objects[21].get_raw_data(),16)
    layout=[]
    for i in component_ids:
        b=objects[i].get_raw_data()
        if len(b)==64 and struct.unpack_from("<iq",b,16)==layout_script:
            layout.append({"id":i,"ignore":bool(b[32]),"min":list(struct.unpack_from("<2f",b,36)),
                "preferred":list(struct.unpack_from("<2f",b,44)),"flexible":list(struct.unpack_from("<2f",b,52)),
                "priority":struct.unpack_from("<i",b,60)[0]})
    # PNG header verifies artwork aspect only, not Unity pixels-per-unit.
    art=(root/"assets/original_ui/FightUI.fight.png").read_bytes()
    assert hashlib.sha256(art).hexdigest()=="f38557e5a057fbd24465dfca8d479dd1d1deecd66ea44d3a4cc8e42f75b59679"
    assert art[:8]==b"\x89PNG\r\n\x1a\n"
    art_size=list(struct.unpack_from(">2I",art,16))
    assert min(art_size)>0
    controls=tuple(struct.unpack_from("<7i",group,56))
    assert controls==(0,0,1,1,0,0,0)
    # Audit 9 resolved both original atlas variants. The packaged PNG is HD.
    # Verify the original sprite object itself before using Unity Image's
    # preferred dimension formula: rect / (sprite PPU / canvas reference PPU).
    variants=[]
    with zipfile.ZipFile(apk) as z:
        for quality,member_name,digest in (
            ("HD","dcb2e1eee7245544cb45281e1f5188b6","5b60962af5505669ac66f9edc08f8f2fda396a119ffd02877fdc4919bf5af41f"),
            ("SD","588a165a3d6e9ea4a8f91fd00f9ae75c","dacc0437882074815bad1cc18a98335e6aeaecf0613aa170016859a2e8f903f3")):
            bundle_path="assets/bin/Data/"+member_name
            bundle=UnityPy.load(z.read(bundle_path))
            matches=[o for o in bundle.objects if o.type.name=="Sprite" and o.path_id==16 and hashlib.sha256(o.get_raw_data()).hexdigest()==digest]
            assert len(matches)==1, f"Original FIGHT {quality} sprite identity changed"
            try:q=matches[0].read_typetree()
            except Exception:q=matches[0].read_typetree(check_read=False)
            assert q["m_Name"]=="FightUI.fight"
            dims=[q["m_Rect"]["width"],q["m_Rect"]["height"]]
            ppu=float(q["m_PixelsToUnits"])
            assert all(math.isfinite(n) and n>0 for n in dims+[ppu])
            variants.append({"quality":quality,"source":bundle_path,"id":16,"sha256":digest,"size":dims,"ppu":ppu})
    hd,sd=variants
    assert hd["size"]==art_size and hd["ppu"]==sd["ppu"] and hd["size"]==[2*n for n in sd["size"]]
    assert image_type==0 # Unity Image.Type.Simple
    assert len(layout)==1
    v=layout[0]
    assert not v["ignore"] and v["priority"]>0 and all(math.isfinite(n) and n>0 for n in v["min"]) and all(n<=0 for n in v["flexible"])
    minimum=v["min"]
    # Audit 10 resolved CanvasScaler MonoScript 176 in globalgamemanagers.assets.
    # All 23 recovered scalers agree on serialized reference PPU. Verify a
    # representative set of both reference-resolution families directly from
    # the APK each build. This does not identify ScreenFight's runtime parent.
    scaler_sources=[]
    with zipfile.ZipFile(apk) as z:
        for member_name,component,digest in (
            ("level4",341,"b89f269dd97b6fd5454021bf4246aab317d0dd5762509d717beed3e937d99310"),
            ("level6",28,"63a5ee1adcacbe83ebde44f4da55cf06504cdc6820fa0781a59d7bd63865b9d5"),
            ("level7",445,"20f109cddc2e617ff0be648de26fd6af0043262835993c53f43bd7ef0a54859b"),
            ("9ed2eda0e2018e34e80cfbdc348285e4",395,"8a29cd8fecd28978d8d68c460ab34a9cf15d4af939ca463c03e7b6727bfc539c")):
            path="assets/bin/Data/"+member_name
            bundle=UnityPy.load(z.read(path))
            matches=[o for o in bundle.objects if o.type.name=="MonoBehaviour" and o.path_id==component and hashlib.sha256(o.get_raw_data()).hexdigest()==digest]
            assert len(matches)==1, f"Original CanvasScaler identity changed: {path}/{component}"
            raw=matches[0].get_raw_data()
            assert len(raw)>=80 and struct.unpack_from("<iq",raw,16)==(1,176)
            mode,ppu,factor,rw,rh,match_mode,match_ratio=struct.unpack_from("<iffffif",raw,32)
            assert mode==1 and math.isfinite(ppu) and ppu>0
            scaler_sources.append({"source":path,"id":component,"sha256":digest,"reference_ppu":ppu,
                "reference_resolution":[rw,rh],"scale_factor":factor,"screen_match_mode":match_mode,"match_width_or_height":match_ratio})
    ppus={row["reference_ppu"] for row in scaler_sources}
    assert len(ppus)==1, "Original CanvasScaler reference PPU differs between verified sources"
    reference_ppu=ppus.pop()
    sprite_preferred=[n*reference_ppu/hd["ppu"] for n in hd["size"]]
    preferred=[max(lo,override if override>=0 else base) for lo,override,base in zip(minimum,v["preferred"],sprite_preferred)]
    render_size=preferred
    # ROUND uses the very same Image and LayoutElement. Recover its own
    # sprite metrics independently, without borrowing FIGHT dimensions.
    round_variants=[]
    with zipfile.ZipFile(apk) as z:
        for variant in variants:
            path=variant["source"]
            bundle=UnityPy.load(z.read(path))
            for o in bundle.objects:
                if o.type.name!="Sprite":continue
                try:
                    try:q=o.read_typetree()
                    except Exception:q=o.read_typetree(check_read=False)
                    if q.get("m_Name")!="FightUI.round":continue
                    dims=[float(q["m_Rect"][k]) for k in ("width","height")]
                    ppu=float(q["m_PixelsToUnits"])
                    if not all(math.isfinite(n) and n>0 for n in dims+[ppu]):continue
                    round_variants.append({"quality":variant["quality"],"source":path,"id":o.path_id,
                        "sha256":hashlib.sha256(o.get_raw_data()).hexdigest(),"size":dims,"ppu":ppu})
                except Exception:continue
    # CI 781 resolved both exact original ROUND sprite objects. Preserve
    # their identity and PPU so later imports cannot silently regress.
    expected_round={
        "HD":(31,"6b1b13e1f314af314e54426d86c383aedb9b55e817e86bfe62f1554d29e43e85",[733,155],100.),
        "SD":(31,"0a7268b77e3e2249edf998bdca2abe5fe57c4c043cb4c2ada76609a38aa75312",[367,78],100.)}
    for quality,(pid,digest,dims,ppu) in expected_round.items():
        matches=[row for row in round_variants if row["quality"]==quality and row["id"]==pid and row["sha256"]==digest and row["size"]==dims and row["ppu"]==ppu]
        assert len(matches)==1, f"Original ROUND {quality} sprite identity changed"
    round_render_size=None
    if round_art:
        art_bytes=(root/"assets"/round_art["file"]).read_bytes()
        if art_bytes[:8]==bytes.fromhex("89504e470d0a1a0a"):
            packaged_size=list(struct.unpack_from(">2I",art_bytes,16))
            exact=[row for row in round_variants if row["size"]==packaged_size]
            # Multiple exact candidates must agree on PPU and dimensions.
            pairs={(tuple(row["size"]),row["ppu"]) for row in exact}
            if len(pairs)==1:
                dims,ppu=pairs.pop()
                round_render_size=[max(lo,override if override>=0 else n*reference_ppu/ppu)
                    for lo,override,n in zip(minimum,v["preferred"],dims)]
    assert round_render_size==[733.,155.], "Verified original ROUND HD preferred layout missing"
    result={"source":member,"panel":13,"rect":16,"image_game_object":go,
        "image_components":payloads,"centered_single_child":True,"padding":padding,"spacing":spacing,
        "layout_group_fields_hex":group[56:].hex(),"authored_size":xy(image,"m_SizeDelta"),
        "image_color":image_color,"image_type":image_type,"preserve_aspect":preserve_aspect,"art_size":art_size,"layout_elements":layout,"preferred_size":preferred,"minimum_size":minimum,"render_size":render_size,"size_status":"native_preferred_formula_hd_common_source_ppu_parent_unverified","sprite_variants":variants,"canvas_reference_ppu":reference_ppu,"canvas_reference_ppu_sources":scaler_sources,"sprite_preferred":sprite_preferred,
        "shade":{"active":shade_active,"color":color},
        "round_sprite_variants":round_variants,"round_render_size":round_render_size}
    print("RF_FIGHT_SHARED_INSCRIPTION",json.dumps(result,ensure_ascii=False))
    return result
shared_inscription=source_shared_inscription()
source["fight_art"]=fight_art
source["shared_inscription"]=shared_inscription
# Preserve the existing source catalog, and log any unresolved visual binding.
source["round_art"]=round_art
round_number=round_art.get("number") if round_art else None
round_shade=round_art.get("shade") if round_art else None
def source_round_digit_metrics():
    # Match the actual bound source font; do not silently substitute the
    # VS name font when the ROUND Text binding is unresolved.
    if not round_number:return None
    from PIL import ImageFont
    catalog=json.loads((root/"assets/data/original_font_bindings.json").read_text(encoding="utf-8"))
    binding=catalog["bindings"].get(round_number["binding"])
    if not binding:return None
    scale=1.
    file=binding.get("file")
    if binding.get("script")=="LabelAlias":
        locale=catalog["locales"][catalog["language"]]
        file=locale["content"];scale=float(locale["scale"])
    if not file or not (root/"assets"/file).is_file():return None
    font=ImageFont.truetype(str(root/"assets"/file),size=256)
    advances=[font.getlength(str(d))/256. for d in range(10)]
    pairs=[[font.getlength(str(a)+str(b))/256.-advances[a]-advances[b] for b in range(10)] for a in range(10)]
    result={"file":file,"font_sha256":hashlib.sha256((root/"assets"/file).read_bytes()).hexdigest(),
        "binding":round_number["binding"],"scale":scale,"advances":advances,"pairs":pairs}
    print("RF_ROUND_DIGIT_METRICS",json.dumps(result))
    return result
round_digits=source_round_digit_metrics()
source["round_digit_metrics"]=round_digits
def rust_float(v): return repr(float(v)) + "f32"
def rust_pair(v): return "["+", ".join(rust_float(x) for x in v)+"]"
fields=source["fields"]
rs=source["rects"]
constants = "\n".join([
    "pub const VS_TICKS: u32 = "+str(math.ceil(source["sequence_seconds"]*60-0.0001))+";",
    "const VS_CANVAS_REFERENCE: [f32;2] = "+rust_pair(source["fight_canvas_candidate"]["reference_resolution"])+";",
    "const VS_CANVAS_MATCH: f32 = "+rust_float(source["fight_canvas_candidate"]["match_width_or_height"])+";",
    "pub(crate) const ROUND_TICKS: u32 = "+str(math.ceil(source["round_seconds"]*60-0.0001))+";",
    "pub(crate) const FIGHT_TICKS: u32 = "+str(math.ceil(source["fight_seconds"]*60-0.0001))+";",
    "const FIGHT_ART: Option<(&str,[f32;4])> = "+("Some(("+json.dumps(fight_art["file"])+","+rust_pair(fight_art["rect"])+"))" if fight_art else "None")+";",
    "const FIGHT_SHARED_SIZE: [f32;2] = "+rust_pair(shared_inscription["render_size"])+";",
    "const FIGHT_ART_SIZE: [f32;2] = "+rust_pair(shared_inscription["art_size"])+";",
    "const FIGHT_SHARED_COLOR: [f32;4] = "+rust_pair(shared_inscription["image_color"])+";",
    "const FIGHT_PRESERVE_ASPECT: bool = "+str(shared_inscription["preserve_aspect"]).lower()+";",
    "const FIGHT_SHARED_SHADE: Option<[f32;4]> = "+("Some("+rust_pair(shared_inscription["shade"]["color"])+")" if shared_inscription["shade"]["active"] else "None")+";",
    "const FIGHT_COLOR: Option<[f32;4]> = "+("Some("+rust_pair(fight_art["color"])+")" if fight_art and fight_art["color"] is not None else "None")+";",
    "const ROUND_ART: Option<(&str,[f32;4])> = "+("Some(("+json.dumps(round_art["file"])+","+rust_pair(round_art["rect"])+"))" if round_art else "None")+";",
    "const ROUND_NUMBER: Option<(&str,[f32;4],f32,[f32;4],u8)> = "+("Some(("+json.dumps(round_number["binding"])+","+rust_pair(round_number["rect"])+","+rust_float(round_number["font_size"])+","+rust_pair(round_number["color"])+","+str(round_number["alignment"])+"))" if round_number and isinstance(round_number["alignment"],int) and 0<=round_number["alignment"]<=8 else "None")+";",
    "const ROUND_GROUP_SPACING: f32 = "+rust_float(shared_inscription["spacing"])+";",
    "const ROUND_RENDER_SIZE: Option<[f32;2]> = "+("Some("+rust_pair(shared_inscription["round_render_size"])+")" if shared_inscription["round_render_size"] else "None")+";",
    "const ROUND_DIGIT_ADVANCES: Option<[f32;10]> = "+("Some("+rust_pair(round_digits["advances"])+")" if round_digits else "None")+";",
    "const ROUND_DIGIT_PAIRS: [[f32;10];10] = "+("["+", ".join(rust_pair(row) for row in round_digits["pairs"])+"]" if round_digits else "[[0.;10];10]")+";",
    "const ROUND_DIGIT_SCALE: f32 = "+rust_float(round_digits["scale"] if round_digits else 1.)+";",
    "const ROUND_SHADE: Option<[f32;4]> = "+("Some("+rust_pair(round_shade["color"])+")" if round_shade else "None")+";",
    "const VS_MOVE: f32 = "+rust_float(fields[8])+";",
    "const VS_AFTER_MOVE: f32 = "+rust_float(fields[9])+";",
    "const VS_SCALE_TIME: f32 = "+rust_float(fields[10])+";",
    "const VS_AFTER_SCALE: f32 = "+rust_float(fields[11])+";",
    "const VS_FILL_TIME: f32 = "+rust_float(fields[12])+";",
    "const VS_AFTER_FILL: f32 = "+rust_float(fields[13])+";",
    "const VS_NAME_HOLD: f32 = "+rust_float(fields[14])+";",
    "const VS_EXTRA: f32 = "+rust_float(source["extra_interval"])+";",
    "const VS_AVATAR_START: [[f32;2];2] = ["+", ".join(rust_pair(r["position"]) for r in rs[:2])+"];",
    "const VS_AVATAR_END: [[f32;2];2] = ["+rust_pair(fields[:2])+", "+rust_pair(fields[2:4])+"];",
    "const VS_AVATAR_SIZE: [[f32;2];2] = ["+", ".join(rust_pair([r["size"][i]*r["scale"][i] for i in range(2)]) for r in rs[:2])+"];",
    "const VS_AVATAR_PIVOT: [[f32;2];2] = ["+", ".join(rust_pair(r["pivot"]) for r in rs[:2])+"];",
    "const VS_IMAGE_POS: [f32;2] = "+rust_pair(rs[2]["position"])+";",
    "const VS_IMAGE_SIZE: [f32;2] = "+rust_pair(rs[2]["size"])+";",
    "const VS_IMAGE_PIVOT: [f32;2] = "+rust_pair(rs[2]["pivot"])+";",
    "const VS_IMAGE_START: [f32;2] = "+rust_pair(rs[2]["scale"])+";",
    "const VS_IMAGE_END: [f32;2] = "+rust_pair(fields[4:6])+";",
    "const VS_ALPHA_END: f32 = "+rust_float(fields[6])+";",
    "const VS_ALPHA_START: f32 = "+rust_float(source["logo_alpha_start"])+";",
    "const VS_FILL_END: f32 = "+rust_float(fields[7])+";",
    "const VS_FILL_START: [f32;2] = "+rust_pair([r["start"] for r in source["stripe_fills"]])+";",
    "const VS_FILL_ORIGIN: [u8;2] = ["+", ".join(str(r["origin"]) for r in source["stripe_fills"])+"];",
    "const VS_STRIPE_ANGLE: f32 = "+rust_float(source["stripe_parent"]["angle_ui"])+";",
    "const VS_STRIPE_PARENT_SCALE: [f32;2] = "+rust_pair(source["stripe_parent"]["scale"])+";",
    "const VS_STRIPE_POS: [[f32;2];2] = ["+", ".join(rust_pair(r["position"]) for r in rs[3:5])+"];",
    "const VS_STRIPE_SIZE: [[f32;2];2] = ["+", ".join(rust_pair([r["size"][i]*r["scale"][i] for i in range(2)]) for r in rs[3:5])+"];",
    "const VS_STRIPE_PIVOT: [[f32;2];2] = ["+", ".join(rust_pair(r["pivot"]) for r in rs[3:5])+"];",
    "const VS_DEFAULT_EASE: i32 = "+str(source["tween_settings"]["default_ease"])+";",
    "const VS_NAME_FONT: [f32;2] = "+rust_pair([r["font_size"] for r in source["labels"]])+";",
    "const VS_NAME_MIN: [f32;2] = "+rust_pair([r["min_size"] for r in source["labels"]])+";",
    "const VS_NAME_MAX: [f32;2] = "+rust_pair([r["max_size"] for r in source["labels"]])+";",
    "const VS_NAME_SHADOW_COLOR: [[f32;4];2] = ["+", ".join(rust_pair(r["shadow_color"]) for r in source["labels"])+"];",
    "const VS_NAME_SHADOW_OFFSET: [[f32;2];2] = ["+", ".join(rust_pair(r["shadow_offset"]) for r in source["labels"])+"];",
    "const VS_NAME_COLOR: [[f32;4];2] = ["+", ".join(rust_pair(r["color"]) for r in source["labels"])+"];",
    "const VS_NAME_POS: [[f32;2];2] = ["+", ".join(rust_pair(r["position"]) for r in rs[5:7])+"];",
    "const VS_NAME_SIZE: [[f32;2];2] = ["+", ".join(rust_pair([r["size"][i]*r["scale"][i] for i in range(2)]) for r in rs[5:7])+"];",
    "const VS_NAME_PIVOT: [[f32;2];2] = ["+", ".join(rust_pair(r["pivot"]) for r in rs[5:7])+"];",
])
vs_source = r'''//! Original VS assets and imported Unity reference layout (sharedassets0.assets).
//! All source-sized VS elements share one uniform 2730x1536 canvas scale.
use bevy::{prelude::*, window::PrimaryWindow};
use crate::{campaign::Session, content::Content, core::Fight};
// SOURCE_VS_CONSTANTS
const REF_W: f32 = 2730.0;
const REF_H: f32 = 1536.0;
#[derive(Component)] pub struct VsRoot;
#[derive(Component)] pub struct VsCanvas;
#[derive(Component)] pub struct FightBanner;
#[derive(Component)] pub(crate) struct RoundNumber;
#[derive(Component)] pub(crate) struct RoundShade;
#[derive(Component)] pub struct Part(u8);
#[derive(Component)] pub(crate) struct StripePart(u8);
#[derive(Component)] pub(crate) struct NameText(u8);
fn rect(r: [f32; 4]) -> Node {
    Node { position_type: PositionType::Absolute, left: Val::Percent(r[0] * 100.0), top: Val::Percent(r[1] * 100.0), width: Val::Percent(r[2] * 100.0), height: Val::Percent(r[3] * 100.0), ..default() }
}
fn px_rect(x: f32, y: f32, w: f32, h: f32) -> Node {
    Node { position_type: PositionType::Absolute, left: Val::Px(x), top: Val::Px(y), width: Val::Px(w), height: Val::Px(h), ..default() }
}
// Original CanvasScaler.HandleScaleWithScreenSize, 0x3db3928.
// FightScene shares its CanvasScaler and has a serialized PreFight reference.
// Use this geometry for VS only; keep legacy ROUND/FIGHT geometry separate.
// In the exact source APK the WideScreenController child-offset setter and
// visible-width limiter return immediately (audit 24). Keep the whole canvas;
// do not clamp to 16:9. The source border transforms have zero scale.
// Actual scene rendering still requires device comparison.
fn vs_canvas_geometry(w:f32,h:f32)->(f32,f32,f32,f32,f32){
    let log_w=(w/VS_CANVAS_REFERENCE[0]).log2();
    let log_h=(h/VS_CANVAS_REFERENCE[1]).log2();
    let scale=(log_w+(log_h-log_w)*VS_CANVAS_MATCH).exp2();
    (scale,0.,0.,w,h)
}
fn canvas_geometry(w: f32, h: f32) -> (f32, f32, f32, f32, f32) {
    let scale = (w / REF_W).min(h / REF_H);
    let cw = REF_W * scale;
    let ch = REF_H * scale;
    (scale, (w - cw) * 0.5, (h - ch) * 0.5, cw, ch)
}
// Native Init uses Append/Join, with two sequential half-duration fills.
#[derive(Clone, Copy, Debug)]
struct VsSample { avatar:f32, logo:f32, stripe:[f32;2], names:bool }
fn vs_ease(t:f32)->f32 {
    // DOTweenSettings.defaultEaseType=6, verified from the original asset.
    debug_assert_eq!(VS_DEFAULT_EASE,6);
    let t=t.clamp(0.,1.); 1.-(1.-t)*(1.-t)
}
fn vs_sample(seconds:f32)->VsSample {
    let logo_start=VS_MOVE+VS_AFTER_MOVE;
    let stripe_start=logo_start+VS_SCALE_TIME+VS_AFTER_SCALE;
    let half=VS_FILL_TIME*0.5;
    let name_start=stripe_start+VS_FILL_TIME+VS_AFTER_FILL;
    VsSample{avatar:vs_ease(seconds/VS_MOVE),
        logo:vs_ease((seconds-logo_start)/VS_SCALE_TIME),
        stripe:[VS_FILL_START[0]+vs_ease((seconds-stripe_start)/half)*(VS_FILL_END-VS_FILL_START[0]),VS_FILL_START[1]+vs_ease((seconds-stripe_start-half)/half)*(VS_FILL_END-VS_FILL_START[1])],
        names:seconds+0.00001>=name_start}
}
// Presentation can sample the original curve between 60 Hz simulation
// ticks. Visibility and the ROUND transition still use integer ticks.
// Keep the first VS tick at its authored initial state.
fn vs_render_seconds(left:u32,fraction:f32)->f32{
    let ticks=VS_TICKS.saturating_sub(left);
    let extra=if ticks==0||left==0{0.}else{fraction.clamp(0.,1.)};
    (ticks as f32+extra).min(VS_TICKS as f32)/60.
}
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
enum InscriptionPhase { Hidden, Round, Fight }
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
enum EntryPresentation { Hidden, Vs, Round, Fight }
fn entry_presentation(f:&Fight,active:bool)->EntryPresentation{
    if !active || !f.ready || f.ended{return EntryPresentation::Hidden;}
    if f.vs_left>0{return EntryPresentation::Vs;}
    if !f.start_banner{return EntryPresentation::Hidden;}
    if f.cinematic.fight_banner_age.is_some(){EntryPresentation::Fight}
    else if crate::cinematic::round_visible(f){EntryPresentation::Round}
    else{EntryPresentation::Hidden}
}
fn vs_visible(f:&Fight,active:bool)->bool{
    entry_presentation(f,active)==EntryPresentation::Vs
}
fn inscription_phase(f:&Fight,active:bool)->InscriptionPhase{
    match entry_presentation(f,active){
        EntryPresentation::Round=>InscriptionPhase::Round,
        EntryPresentation::Fight=>InscriptionPhase::Fight,
        _=>InscriptionPhase::Hidden,
    }
}
fn inscription_shade(phase:InscriptionPhase)->Option<[f32;4]>{
    match phase{
        InscriptionPhase::Round=>ROUND_SHADE.or(FIGHT_SHARED_SHADE),
        InscriptionPhase::Fight=>FIGHT_SHARED_SHADE,
        InscriptionPhase::Hidden=>None,
    }
}
fn fight_shared_rect(ww:f32,wh:f32,scale:f32)->Node{
    let mut w=FIGHT_SHARED_SIZE[0]*scale;
    let mut h=FIGHT_SHARED_SIZE[1]*scale;
    if FIGHT_PRESERVE_ASPECT{
        let fit=(w/FIGHT_ART_SIZE[0]).min(h/FIGHT_ART_SIZE[1]);
        w=FIGHT_ART_SIZE[0]*fit;h=FIGHT_ART_SIZE[1]*fit;
    }
    px_rect((ww-w)*0.5,(wh-h)*0.5,w,h)
}

/// The retained ROUND rectangles are local to the prefab, not to the
/// 2730x1536 screen. Recenter the pair using its authored child dimensions
/// and the original HorizontalLayoutGroup middle-center alignment.
fn round_art_rect(mut art:[f32;4])->[f32;4]{
    if let Some(size)=ROUND_RENDER_SIZE{art[2]=size[0];art[3]=size[1];}
    art
}
fn round_number_rect(mut r:[f32;4],value:&str,size:f32)->[f32;4]{
    if let Some(advances)=ROUND_DIGIT_ADVANCES{
        let mut width=0.;
        let mut prev:Option<usize>=None;
        for c in value.bytes(){
            if !c.is_ascii_digit(){return r;}
            let d=(c-b'0') as usize;
            width+=advances[d];
            if let Some(p)=prev{width+=ROUND_DIGIT_PAIRS[p][d];}
            prev=Some(d);
        }
        // Preserve the serialized child width as the minimum until its
        // Text LayoutElement override semantics are fully verified.
        r[2]=r[2].max(width*size*ROUND_DIGIT_SCALE);
    }
    r
}
fn round_group_rects(art:[f32;4],number:Option<[f32;4]>,ww:f32,wh:f32,scale:f32)->(Node,Option<Node>){
    let aw=art[2]*scale;let ah=art[3]*scale;
    let nw=number.map_or(0.,|r|r[2]*scale);
    let gap=if number.is_some(){ROUND_GROUP_SPACING*scale}else{0.};
    let x=(ww-aw-gap-nw)*0.5;
    let artwork=px_rect(x,(wh-ah)*0.5,aw,ah);
    let numeral=number.map(|r|px_rect(x+aw+gap,(wh-r[3]*scale)*0.5,nw,r[3]*scale));
    (artwork,numeral)
}
fn inscription_rect(r:[f32;4],ww:f32,wh:f32)->Node {
    let (scale,left,top,_,_)=canvas_geometry(ww,wh);
    px_rect(left+r[0]*scale,top+r[1]*scale,r[2]*scale,r[3]*scale)
}
fn source_rect(pos:[f32;2],size:[f32;2],pivot:[f32;2],scale:f32,cw:f32,ch:f32)->Node {
    px_rect(cw*0.5+(pos[0]-size[0]*pivot[0])*scale,
        ch*0.5-(pos[1]+size[1]*(1.-pivot[1]))*scale,size[0]*scale,size[1]*scale)
}
fn lerp_pair(a:[f32;2],b:[f32;2],t:f32)->[f32;2]{
    [a[0]+(b[0]-a[0])*t,a[1]+(b[1]-a[1])*t]
}
fn logo_geometry(sample:VsSample,scale:f32,cw:f32,ch:f32)->(Node,Color){
    let z=lerp_pair(VS_IMAGE_START,VS_IMAGE_END,sample.logo);
    let alpha=VS_ALPHA_START+sample.logo*(VS_ALPHA_END-VS_ALPHA_START);
    (source_rect(VS_IMAGE_POS,[VS_IMAGE_SIZE[0]*z[0],VS_IMAGE_SIZE[1]*z[1]],VS_IMAGE_PIVOT,scale,cw,ch),
        Color::srgba(1.,1.,1.,alpha))
}
// Crop in the already-scaled source rectangle, before the parent rotation.
// This keeps the original fixed edge stationary throughout the fill.
fn stripe_geometry(i:usize,fill:f32,scale:f32,cw:f32,ch:f32)->(Node,f32){
    let fill=fill.clamp(0.,1.);
    let shift=if VS_FILL_ORIGIN[i]==1{1.-fill}else{0.};
    let size=VS_STRIPE_SIZE[i];
    let pos=VS_STRIPE_POS[i];
    let pivot=VS_STRIPE_PIVOT[i];
    let x=cw*0.5+(pos[0]+size[0]*(shift-pivot[0]))*scale;
    let y=ch*0.5-(pos[1]+size[1]*(1.-pivot[1]))*scale;
    (px_rect(x,y,size[0]*scale*fill,size[1]*scale),shift)
}
#[derive(serde::Deserialize)]
struct VsFontMetrics{
    advances:std::collections::BTreeMap<u32,f32>,
    pair_adjustments:std::collections::BTreeMap<String,f32>,
    missing_advance:f32,
    line_spacing:f32,
    locale_scale:f32,
}
fn vs_font_metrics()->&'static VsFontMetrics{
    static METRICS:std::sync::OnceLock<VsFontMetrics>=std::sync::OnceLock::new();
    METRICS.get_or_init(||serde_json::from_str(include_str!("../assets/data/vs_font_metrics.json")).expect("original VS font metrics"))
}
fn vs_text_advance(value:&str,m:&VsFontMetrics)->f32{
    let mut previous=None;
    let mut width=0.;
    let mut pair=String::with_capacity(8);
    for c in value.chars(){
        width+=m.advances.get(&(c as u32)).copied().unwrap_or(m.missing_advance);
        if let Some(p)=previous{
            pair.clear();pair.push(p);pair.push(c);
            width+=m.pair_adjustments.get(&pair).copied().unwrap_or(0.);
        }
        previous=Some(c);
    }
    width.max(0.)
}
fn vs_name_fits(value:&str,i:usize,size:f32)->bool{
    let m=vs_font_metrics();
    // LabelAlias uses the source locale scale. The best-fit search and
    // rendered TextFont must use the same effective size.
    let effective_size=size*m.locale_scale;
    let limit=VS_NAME_SIZE[i][0]/effective_size;
    let mut lines=0usize;
    for paragraph in value.split('\n'){
        lines+=1;
        let mut line=String::new();
        for word in paragraph.split_whitespace(){
            if vs_text_advance(word,m)>limit+1e-5{return false;}
            let mut candidate=line.clone();
            if !candidate.is_empty(){candidate.push(' ');}
            candidate.push_str(word);
            if !line.is_empty()&&vs_text_advance(&candidate,m)>limit+1e-5{
                lines+=1;line=word.to_owned();
            }else{line=candidate;}
        }
    }
    lines as f32*effective_size*m.line_spacing<=VS_NAME_SIZE[i][1]+0.001
}
fn vs_name_fit(value:&str,i:usize)->f32{
    // Largest integral size in the authored BestFit range that fits
    // both the label width and height. Measured kerning and word wrapping
    // improve the previous width-only estimate; not exact TextGenerator.
    let lo=VS_NAME_MIN[i] as u32;
    let hi=VS_NAME_FONT[i].min(VS_NAME_MAX[i]) as u32;
    (lo..=hi).rev().find(|&size|vs_name_fits(value,i,size as f32)).unwrap_or(lo) as f32
}
fn name(c: &mut Commands, parent: Entity, index: u8) {
    let mut node = px_rect(0.0, 0.0, 0.0, 0.0);
    node.align_items = AlignItems::Center;
    node.justify_content = JustifyContent::Center;
    let e = c.spawn((node, Part(2 + index), GlobalZIndex(20))).id();
    c.entity(parent).add_child(e);
    let i=index as usize;let color=VS_NAME_COLOR[i];
    let shadow=VS_NAME_SHADOW_COLOR[i];let offset=VS_NAME_SHADOW_OFFSET[i];
    c.entity(e).with_child((NameText(index), Node{width:Val::Percent(100.),..default()}, Text::new(""), TextFont { font_size: VS_NAME_FONT[i]*vs_font_metrics().locale_scale, ..default() }, crate::fonts::SourceFont::new(if index == 0 { "sharedassets0.assets:91" } else { "sharedassets0.assets:84" }, None), TextColor(Color::srgba(color[0],color[1],color[2],color[3])),TextLayout::new_with_justify(JustifyText::Center),
        bevy::ui::TextShadow{color:Color::srgba(shadow[0],shadow[1],shadow[2],shadow[3]*color[3]),offset:Vec2::new(offset[0],-offset[1])}));
}
#[derive(Resource)]
pub(crate) struct VsPreloaded {
    // Strong handles retain original art across the whole VS -> ROUND handoff.
    portraits:std::collections::BTreeMap<&'static str,Handle<Image>>,
    round:Option<Handle<Image>>,
    fight:Handle<Image>,
}
fn preload_vs(server:&AssetServer)->VsPreloaded{
    VsPreloaded{
        portraits:portrait_map().values().map(|&path|(path,server.load(path))).collect(),
        round:ROUND_ART.map(|(path,_)|server.load(path)),
        fight:server.load(FIGHT_ART.map_or("original_ui/FightUI.fight.png",|(path,_)|path)),
    }
}
pub fn setup(mut c: Commands, server: Res<AssetServer>, windows: Query<&Window, With<PrimaryWindow>>) {
    c.insert_resource(preload_vs(&server));
    let (ww, wh) = windows.single().ok().map_or((640.0, 360.0), |w| (w.width(), w.height()));
    let (scale, left, top, cw, ch) = vs_canvas_geometry(ww, wh);
    let root = c.spawn((VsRoot, rect([0.0, 0.0, 1.0, 1.0]), BackgroundColor(Color::BLACK), GlobalZIndex(16), Visibility::Hidden)).id();
    let bg = c.spawn((rect([0.0, 0.0, 1.0, 1.0]), ImageNode::new(server.load("original_ui/VS_Fon.img.png")), bevy::ui::FocusPolicy::Pass)).id();
    c.entity(root).add_child(bg);
    let canvas = c.spawn((px_rect(left, top, cw, ch), VsCanvas)).id();
    c.entity(root).add_child(canvas);
    let stripes = c.spawn((rect([0.0, 0.0, 1.0, 1.0]), Transform::from_scale(Vec3::new(VS_STRIPE_PARENT_SCALE[0],VS_STRIPE_PARENT_SCALE[1],1.)).with_rotation(Quat::from_rotation_z(VS_STRIPE_ANGLE)), GlobalZIndex(17), bevy::ui::FocusPolicy::Pass)).id();
    c.entity(canvas).add_child(stripes);
    // Child pivots match Unity: left stripe pivots on its right edge, right stripe on its left.
    let left_stripe = c.spawn((stripe_geometry(0,VS_FILL_START[0],scale,cw,ch).0, ImageNode::new(server.load("original_ui/ui3/Stripe.left.png")), StripePart(0), bevy::ui::FocusPolicy::Pass)).id();
    c.entity(stripes).add_child(left_stripe);
    let right_stripe = c.spawn((stripe_geometry(1,VS_FILL_START[1],scale,cw,ch).0, ImageNode::new(server.load("original_ui/ui3/Stripe.right.png")), StripePart(1), bevy::ui::FocusPolicy::Pass)).id();
    c.entity(stripes).add_child(right_stripe);
    let (logo_node,logo_color)=logo_geometry(vs_sample(0.),scale,cw,ch);
    let mut logo_image=ImageNode::new(server.load("original_ui/VSScreen.VS.png"));
    logo_image.color=logo_color;
    let vs = c.spawn((logo_node, logo_image, Part(4), GlobalZIndex(18), bevy::ui::FocusPolicy::Pass)).id();
    c.entity(canvas).add_child(vs);
    for i in 0..2{
        let mut image=ImageNode::default();
        image.color=Color::NONE;
        image.flip_x=i==0;
        let avatar=c.spawn((source_rect(VS_AVATAR_START[i],VS_AVATAR_SIZE[i],VS_AVATAR_PIVOT[i],scale,cw,ch),
            image,Part(i as u8),GlobalZIndex(19),bevy::ui::FocusPolicy::Pass)).id();
        c.entity(canvas).add_child(avatar);
    }
    name(&mut c, canvas, 0);
    name(&mut c, canvas, 1);
    c.spawn((FightBanner, px_rect(0.,0.,0.,0.), ImageNode::new(server.load("original_ui/FightUI.fight.png")), GlobalZIndex(16), Visibility::Hidden, bevy::ui::FocusPolicy::Pass));
    if let Some((binding,_,size,color,alignment))=ROUND_NUMBER{
        let (scale,_,_,_,_)=canvas_geometry(ww,wh);
        let justify=match alignment%3{0=>JustifyText::Left,1=>JustifyText::Center,_=>JustifyText::Right};
        c.spawn((RoundNumber,Text::new(""),TextFont{font_size:size*scale,..default()},crate::fonts::SourceFont::new(binding,None),TextColor(Color::srgba(color[0],color[1],color[2],color[3])),TextLayout::new_with_justify(justify),px_rect(0.,0.,0.,0.),GlobalZIndex(17),Visibility::Hidden,bevy::ui::FocusPolicy::Pass));
    }
    if let Some(color)=ROUND_SHADE.or(FIGHT_SHARED_SHADE){
        c.spawn((RoundShade,rect([0.,0.,1.,1.]),BackgroundColor(Color::srgba(color[0],color[1],color[2],color[3])),GlobalZIndex(1),Visibility::Hidden,bevy::ui::FocusPolicy::Pass));
    }
}
fn portrait_map()->&'static std::collections::BTreeMap<&'static str,&'static str>{
    static MAP:std::sync::OnceLock<std::collections::BTreeMap<&'static str,&'static str>>=std::sync::OnceLock::new();
    MAP.get_or_init(||serde_json::from_str(include_str!("../assets/data/prefight_portraits.json")).expect("original portrait map"))
}
pub(crate) fn portrait(avatar: &str) -> Option<&'static str> {
    portrait_map().get(avatar.to_ascii_lowercase().as_str()).copied()
}
pub(crate) fn update(
    f: Res<Fight>, s: Res<Session>, content: Res<Content>, preloaded: Res<VsPreloaded>,
    windows: Query<&Window, With<PrimaryWindow>>,
    images: Res<Assets<Image>>,
    fixed_time: Res<Time<Fixed>>,
    mut roots: Query<&mut Visibility, (With<VsRoot>, Without<FightBanner>)>,
    mut canvases: Query<&mut Node, (With<VsCanvas>, Without<FightBanner>)>,
    mut stripe_nodes: Query<(&StripePart, &mut Node, &mut ImageNode), (Without<VsCanvas>, Without<Part>, Without<FightBanner>)>,
    mut banner: Query<(&mut Visibility, &mut Node, &mut ImageNode), (With<FightBanner>, Without<Part>, Without<VsRoot>, Without<VsCanvas>, Without<StripePart>)>,
    mut parts: Query<(&Part, &mut Node, Option<&mut ImageNode>, &mut Visibility), (Without<FightBanner>, Without<VsRoot>, Without<VsCanvas>, Without<StripePart>)>,
    mut names: Query<(&NameText, &mut Text, &mut TextFont, &mut bevy::ui::TextShadow)>,
    mut numbers: Query<(&mut Text,&mut TextFont,&mut Node,&mut Visibility),(With<RoundNumber>,Without<NameText>,Without<VsRoot>,Without<VsCanvas>,Without<Part>,Without<StripePart>,Without<FightBanner>)>,
    mut shades: Query<(&mut Visibility,&mut BackgroundColor),(With<RoundShade>,Without<RoundNumber>,Without<VsRoot>,Without<Part>,Without<FightBanner>)>,
) {
    let (ww, wh) = windows.single().ok().map_or((640.0, 360.0), |w| (w.width(), w.height()));
    let (vs_scale, left, top, cw, ch) = vs_canvas_geometry(ww, wh);
    for mut node in &mut canvases { *node = px_rect(left, top, cw, ch); }
    let seconds=vs_render_seconds(f.vs_left,fixed_time.overstep_fraction());
    let sample=vs_sample(seconds);
    for (stripe, mut node, mut img) in &mut stripe_nodes {
        let i=stripe.0 as usize;
        let fill=sample.stripe[i].clamp(0.,1.);
        let (geometry,shift)=stripe_geometry(i,fill,vs_scale,cw,ch);
        *node=geometry;
        img.color=if fill>0. && images.get(&img.image).is_some(){Color::WHITE}else{Color::NONE};
        img.rect=images.get(&img.image).map(|image|{
            let size=image.size().as_vec2();
            Rect::new(size.x*shift,0.,size.x*(shift+fill),size.y)
        });
    }
    let vs_active = vs_visible(&f,s.active());
    for mut visibility in &mut roots { *visibility = if vs_active { Visibility::Inherited } else { Visibility::Hidden }; }
    let (scale,_,_,_,_)=canvas_geometry(ww,wh);
    let phase=inscription_phase(&f,s.active());
    let fight=phase==InscriptionPhase::Fight;
    let round=phase==InscriptionPhase::Round;
    for (mut visibility,mut background) in &mut shades{
        if let Some(c)=inscription_shade(phase){
            *visibility=Visibility::Inherited;
            let color=Color::srgba(c[0],c[1],c[2],c[3]);
            if background.0!=color{background.0=color;}
        }else{
            *visibility=Visibility::Hidden;
        }
    }
    let round_value=(s.wins+s.losses+1).to_string();
    let number_rect=ROUND_NUMBER.map(|(_,r,size,_,_)|round_number_rect(r,&round_value,size));
    for (mut text,mut font,mut node,mut visibility) in &mut numbers{
        *visibility=if round{Visibility::Inherited}else{Visibility::Hidden};
        if let Some((_,r,size,_,_))=ROUND_NUMBER{
            if text.0!=round_value{**text=round_value.clone();}
            font.font_size=size*scale*ROUND_DIGIT_SCALE;
            *node=if let Some((_,art))=ROUND_ART{
                round_group_rects(round_art_rect(art),number_rect,ww,wh,scale).1.expect("round numeral")
            }else{inscription_rect(number_rect.unwrap_or(r),ww,wh)};
        }
    }
    for (mut visibility, mut node, mut img) in &mut banner {
        if let Some((_,r))=ROUND_ART.filter(|_|round){
            *visibility=Visibility::Inherited;
            *node=round_group_rects(round_art_rect(r),number_rect,ww,wh,scale).0;
            if let Some(handle)=preloaded.round.as_ref(){if &img.image!=handle{img.image=handle.clone();}}
            img.color=Color::WHITE;continue;
        }
        *visibility = if fight { Visibility::Inherited } else { Visibility::Hidden };
        // Do not change the shared sprite when there is no visible FIGHT.
        if !fight{continue;}
        // Use the original FIGHT RectTransform when uniquely identified.
        // Otherwise use the confirmed shared layout and original HD artwork.
        if let Some((_,r))=FIGHT_ART{
            *node=inscription_rect(r,ww,wh);
            if img.image!=preloaded.fight{img.image=preloaded.fight.clone();}
            img.color=FIGHT_COLOR.map_or(Color::WHITE,|c|Color::srgba(c[0],c[1],c[2],c[3]));
        }else{
            if img.image!=preloaded.fight{img.image=preloaded.fight.clone();}
            *node = fight_shared_rect(ww,wh,scale);
            let c=FIGHT_SHARED_COLOR;
            img.color=Color::srgba(c[0],c[1],c[2],c[3]);
        }
        // ScreenFight activates the inscription and hides it on timer expiry.
    }
    if !vs_active{return;}
    let scale=vs_scale;
    // Identity is captured at round creation from the same Warrior used
    // for equipment and damage stats, never re-selected during presentation.
    let opponent = f.cinematic.opponent_identity.as_ref();
    let left_name = content.profile.attrs.get("FirstName").map(|v| content.tr(v)).unwrap_or_else(|| "SHADOW".into());
    let right_name = opponent.and_then(|w| w.first_name.as_ref()).map(|v| content.tr(v)).unwrap_or_else(|| "RIVAL".into());
    let left_avatar = content.profile.attrs.get("Avatar").map(String::as_str).unwrap_or("avatar_hero");
    let right_avatar = opponent.and_then(|w| w.avatar.as_deref()).unwrap_or("");
    for (part, mut node, img, mut visibility) in &mut parts {
        *visibility=if matches!(part.0,2|3)&&!sample.names{Visibility::Hidden}else{Visibility::Inherited};
        match part.0 {
            0 | 1 => {
                let is_left = part.0 == 0;
                if let Some(mut img) = img {
                    let path = portrait(if is_left { left_avatar } else { right_avatar });
                    if let Some(handle) = path.and_then(|path|preloaded.portraits.get(path)) { if &img.image != handle { img.image = handle.clone(); } img.color = if images.get(handle).is_some(){Color::WHITE}else{Color::NONE}; img.flip_x=is_left; }
                    else { img.color = Color::NONE; }
                }
                let i=part.0 as usize;
                *node=source_rect(lerp_pair(VS_AVATAR_START[i],VS_AVATAR_END[i],sample.avatar),
                    VS_AVATAR_SIZE[i],VS_AVATAR_PIVOT[i],scale,cw,ch);
            }
            2 | 3 => {
                let i=(part.0-2) as usize;
                *node=source_rect(VS_NAME_POS[i],VS_NAME_SIZE[i],VS_NAME_PIVOT[i],scale,cw,ch);
                node.align_items=AlignItems::Center;
                node.justify_content=JustifyContent::Center;
            }
            4 => {
                let (geometry,color)=logo_geometry(sample,scale,cw,ch);
                *node=geometry;
                if let Some(mut img)=img{img.color=color;}
            }
            _ => {}
        }
    }
    for (name, mut text, mut font, mut shadow) in &mut names {
        let value = if name.0 == 0 { &left_name } else { &right_name };
        if text.0 != *value { **text = value.clone(); }
        let i=name.0 as usize;
        let size=vs_name_fit(value,i)*vs_font_metrics().locale_scale*scale;
        if (font.font_size - size).abs() > 0.1 { font.font_size = size; }
        let offset=VS_NAME_SHADOW_OFFSET[i];
        let offset=Vec2::new(offset[0]*scale,-offset[1]*scale);
        if shadow.offset!=offset{shadow.offset=offset;}
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use bevy::ecs::system::{IntoSystem, System};

    #[test]
    fn original_vs_label_and_ease_parameters(){
        assert_eq!(VS_DEFAULT_EASE,6);
        assert!((vs_ease(0.5)-0.75).abs()<1e-6);
        assert_eq!(VS_NAME_FONT,[150.,150.]);
        assert_eq!(VS_NAME_MIN,[90.,90.]);
        assert_eq!(VS_NAME_MAX,[150.,150.]);
        assert_eq!(VS_NAME_COLOR[0],VS_NAME_COLOR[1]);
        assert_eq!(VS_NAME_SHADOW_COLOR[0],[0.,0.,0.,0.5]);
        assert_eq!(VS_NAME_SHADOW_OFFSET[0],[3.,-5.]);
        assert!((vs_font_metrics().locale_scale-0.69).abs()<0.0001);
        assert_eq!(vs_name_fit("Иту",0),150.);
        assert!((vs_name_fit("Иту",0)*vs_font_metrics().locale_scale-103.5).abs()<0.001);
        let long=vs_name_fit("РАЗРУШИТЕЛЬ ДЖУН",1);
        assert!((90. ..=150.).contains(&long));
        if long>90.{assert!(vs_name_fits("РАЗРУШИТЕЛЬ ДЖУН",1,long));}
        if long<150.&&vs_name_fits("РАЗРУШИТЕЛЬ ДЖУН",1,long){assert!(!vs_name_fits("РАЗРУШИТЕЛЬ ДЖУН",1,long+1.));}
        assert!(!vs_name_fits("Иту\nИту\nИту",0,150.));
        assert!(vs_name_fit("Иту\nИту\nИту",0)<150.);
    }
    #[test]
    fn original_portrait_geometry_and_missing_lookup(){
        fn px(v:Val)->f32{if let Val::Px(x)=v{x}else{panic!("expected px")}}
        assert!(portrait("avatar_hero").is_some());
        assert_eq!(portrait("AVATAR_HERO"),portrait("avatar_hero"));
        assert!(portrait("__unmapped_original_avatar__").is_none());
        for i in 0..2{
            let n=source_rect(VS_AVATAR_END[i],VS_AVATAR_SIZE[i],VS_AVATAR_PIVOT[i],1.,REF_W,REF_H);
            assert_eq!(px(n.width),1024.);
            assert_eq!(px(n.height),1024.);
            assert!((px(n.left)+512.-REF_W*0.5-VS_AVATAR_END[i][0]).abs()<0.001);
            assert!((px(n.top)+512.-REF_H*0.5+VS_AVATAR_END[i][1]).abs()<0.001);
        }
    }
    #[test]
    fn native_vs_sequence_boundaries(){
        assert_eq!(vs_sample(0.).avatar,0.);
        assert!((vs_sample(VS_MOVE).avatar-1.).abs()<1e-5);
        let logo=VS_MOVE+VS_AFTER_MOVE;
        assert_eq!(vs_sample(logo-0.01).logo,0.);
        let stripe=logo+VS_SCALE_TIME+VS_AFTER_SCALE;
        let middle=vs_sample(stripe+VS_FILL_TIME*0.5);
        assert!((middle.stripe[0]-VS_FILL_END).abs()<1e-5);
        assert!((middle.stripe[1]-VS_FILL_START[1]).abs()<1e-5);
        let names=stripe+VS_FILL_TIME+VS_AFTER_FILL;
        assert!(!vs_sample(names-1./60.).names);
        assert!(vs_sample(names).names);
        let end=names+VS_NAME_HOLD+VS_EXTRA;
        assert!((VS_TICKS as f32/60.-end).abs()<1./60.+1e-5);
    }
    #[test]
    fn vs_every_tick_and_round_handoff(){
        let mut f=Fight::default();
        f.ready=true;f.ended=false;f.start_banner=true;
        f.cinematic.intro_age=Some(0);f.cinematic.round_done=false;f.cinematic.fight_banner_age=None;
        let mut previous=vs_sample(0.);
        for left in (1..=VS_TICKS).rev(){
            f.vs_left=left;
            assert!(vs_visible(&f,true));
            assert!(!vs_visible(&f,false));
            assert_eq!(inscription_phase(&f,true),InscriptionPhase::Hidden);
            let now=vs_sample((VS_TICKS-left) as f32/60.);
            assert!(now.avatar>=previous.avatar && now.logo>=previous.logo);
            for i in 0..2{assert!(now.stripe[i]>=previous.stripe[i]);}
            assert!(!previous.names||now.names);
            previous=now;
        }
        assert!(previous.names);
        assert!((previous.logo-1.).abs()<1e-5);
        assert!((previous.stripe[0]-VS_FILL_END).abs()<1e-5);
        assert!((previous.stripe[1]-VS_FILL_END).abs()<1e-5);
        f.vs_left=0;
        assert!(!vs_visible(&f,true));
        assert_eq!(inscription_phase(&f,true),InscriptionPhase::Round);
        f.ended=true;f.vs_left=1;
        assert!(!vs_visible(&f,true));
        assert_eq!(inscription_phase(&f,true),InscriptionPhase::Hidden);
    }
    #[test]
    fn vs_render_sampling_at_30_60_120_fps(){
        fn px(v:Val)->f32{if let Val::Px(x)=v{x}else{panic!("expected px")}}
        for fps in [30u32,60,120]{
            let frames=VS_TICKS*fps/60;
            let mut f=Fight::default();
            f.ready=true;f.ended=false;f.start_banner=true;
            f.cinematic.intro_age=Some(0);f.cinematic.round_done=false;f.cinematic.fight_banner_age=None;
            let mut prev=vs_sample(0.);
            for frame in 0..=frames{
                let tick=(frame*60/fps).min(VS_TICKS);
                f.vs_left=VS_TICKS-tick;
                let fraction=(frame*60%fps) as f32/fps as f32;
                let sample=vs_sample(vs_render_seconds(f.vs_left,fraction));
                assert!(sample.logo>=prev.logo && sample.avatar>=prev.avatar);
                for i in 0..2{assert!(sample.stripe[i]>=prev.stripe[i]);}
                assert_eq!(vs_visible(&f,true),tick<VS_TICKS);
                assert_eq!(inscription_phase(&f,true)==InscriptionPhase::Round,tick==VS_TICKS);
                for (w,h) in [(2730.,1536.),(1920.,1080.),(2160.,1080.),(2400.,1080.),(2520.,1080.),(1440.,1080.)]{
                    let (scale,_,_,cw,ch)=vs_canvas_geometry(w,h);
                    let (n,_)=logo_geometry(sample,scale,cw,ch);
                    assert!((px(n.left)+px(n.width)*VS_IMAGE_PIVOT[0]-cw*0.5-VS_IMAGE_POS[0]*scale).abs()<0.1);
                    assert!((px(n.top)+px(n.height)*(1.-VS_IMAGE_PIVOT[1])-ch*0.5+VS_IMAGE_POS[1]*scale).abs()<0.1);
                }
                prev=sample;
            }
            assert!(prev.names);
            assert!((prev.logo-1.).abs()<1e-5);
        }
    }
    #[test]
    fn active_vs_canvas_aspect_matrix(){
        for (w,h) in [(2048.,1536.),(1920.,1080.),(2160.,1080.),(2400.,1080.),(2520.,1080.),(1024.,768.)]{
            let (s,x,y,cw,ch)=vs_canvas_geometry(w,h);
            assert!((s-h/1536.).abs()<1e-6);
            assert_eq!((x,y,cw,ch),(0.,0.,w,h));
            assert!((1024.*s-h*2./3.).abs()<0.001);
            for i in 0..2 {
                let n=source_rect(VS_AVATAR_END[i],VS_AVATAR_SIZE[i],VS_AVATAR_PIVOT[i],s,cw,ch);
                assert_eq!(n.width,Val::Px(1024.*s));
                assert_eq!(n.height,Val::Px(1024.*s));
            }
        }
        let (old,_,_,_,_)=canvas_geometry(1024.,768.);
        assert!(old<vs_canvas_geometry(1024.,768.).0);
    }
    #[test]
    fn vs_wide_screen_noop_and_comparison_geometry(){
        fn px(v:Val)->f32{if let Val::Px(x)=v{x}else{panic!("expected px")}}
        for (w,h) in [(1440.,1080.),(1920.,1080.),(1921.,1080.),(2160.,1080.),(2400.,1080.),(2520.,1080.)]{
            let (s,x,y,cw,ch)=vs_canvas_geometry(w,h);
            assert_eq!((x,y,cw,ch),(0.,0.,w,h));
            assert!((s-h/VS_CANVAS_REFERENCE[1]).abs()<1e-6);
            let final_sample=vs_sample(VS_TICKS as f32/60.);
            let logo=logo_geometry(final_sample,s,cw,ch).0;
            let avatars:Vec<[f32;4]>=(0..2).map(|i|{
                let n=source_rect(VS_AVATAR_END[i],VS_AVATAR_SIZE[i],VS_AVATAR_PIVOT[i],s,cw,ch);
                [px(n.left),px(n.top),px(n.width),px(n.height)]
            }).collect();
            let names:Vec<[f32;4]>=(0..2).map(|i|{
                let n=source_rect(VS_NAME_POS[i],VS_NAME_SIZE[i],VS_NAME_PIVOT[i],s,cw,ch);
                [px(n.left),px(n.top),px(n.width),px(n.height)]
            }).collect();
            assert!(avatars.iter().flatten().chain(names.iter().flatten()).all(|v|v.is_finite()));
            println!("RF_VS_VISUAL_GEOMETRY {}x{} scale={} logo={:?} avatars={:?} names={:?}",w,h,s,[px(logo.left),px(logo.top),px(logo.width),px(logo.height)],avatars,names);
        }
    }
    #[test]
    fn vs_source_checkpoint_fixture_matches_render_geometry(){
        fn px(v:Val)->f32{if let Val::Px(x)=v{x}else{panic!("expected px")}}
        fn scalar(v:&serde_json::Value)->f32{v.as_f64().expect("fixture number") as f32}
        fn check(actual:f32,expected:&serde_json::Value,tolerance:f32){
            assert!((actual-scalar(expected)).abs()<=tolerance,"actual {actual}, source fixture {expected}");
        }
        fn check_rect(n:Node,r:&serde_json::Value){
            for (i,v) in [n.left,n.top,n.width,n.height].into_iter().enumerate(){check(px(v),&r[i],0.05);}
        }
        let fixture:serde_json::Value=serde_json::from_str(include_str!("../tests/fixtures/vs_source_geometry.json")).expect("source VS checkpoints");
        assert_eq!(fixture["schema"].as_u64(),Some(1));
        assert_eq!(fixture["vs_ticks"].as_u64(),Some(VS_TICKS as u64));
        assert_eq!(fixture["round_ticks"].as_u64(),Some(ROUND_TICKS as u64));
        assert_eq!(fixture["fight_ticks"].as_u64(),Some(FIGHT_TICKS as u64));
        check(VS_STRIPE_ANGLE,&fixture["stripe_parent_angle"],0.00001);
        for i in 0..2{check(VS_STRIPE_PARENT_SCALE[i],&fixture["stripe_parent_scale"][i],0.00001);}
        let frames=fixture["frames"].as_array().expect("checkpoints");
        assert_eq!(frames.len(),96);
        for row in frames{
            let (w,h)=(scalar(&row["w"]),scalar(&row["h"]));
            let tick=row["tick"].as_u64().unwrap() as u32;
            let (scale,x,y,cw,ch)=vs_canvas_geometry(w,h);
            assert_eq!((x,y,cw,ch),(0.,0.,w,h));
            check(scale,&row["scale"],0.00001);
            let mut f=Fight::default();
            f.ready=true;f.ended=false;f.start_banner=true;
            f.cinematic.intro_age=Some(0);f.cinematic.round_done=false;f.cinematic.fight_banner_age=None;
            f.vs_left=VS_TICKS-tick;
            let sample=vs_sample(vs_render_seconds(f.vs_left,0.));
            assert_eq!(vs_visible(&f,true),row["vs_visible"].as_bool().unwrap());
            assert_eq!(sample.names,row["names_visible"].as_bool().unwrap());
            let (logo,color)=logo_geometry(sample,scale,cw,ch);
            check_rect(logo,&row["logo"]);
            check(color.to_srgba().alpha,&row["logo_alpha"],0.00001);
            for i in 0..2{
                check_rect(source_rect(lerp_pair(VS_AVATAR_START[i],VS_AVATAR_END[i],sample.avatar),VS_AVATAR_SIZE[i],VS_AVATAR_PIVOT[i],scale,cw,ch),&row["avatars"][i]);
                check_rect(stripe_geometry(i,sample.stripe[i],scale,cw,ch).0,&row["stripes"][i]);
                check_rect(source_rect(VS_NAME_POS[i],VS_NAME_SIZE[i],VS_NAME_PIVOT[i],scale,cw,ch),&row["names"][i]);
            }
        }
        println!("RF_VS_SOURCE_CHECKPOINTS {} passed (computed source geometry, not runtime screenshots)",frames.len());
    }
    #[test]
    fn vs_compatibility_canvas_aspect_matrix(){
        // This verifies the current port's geometry, not the runtime Unity parent.
        for (w,h) in [(1920.,1080.),(2160.,1080.),(2400.,1080.),(2520.,1080.)]{
            let (s,x,y,cw,ch)=canvas_geometry(w,h);
            assert!(s>0. && x>=-0.01 && y>=-0.01);
            assert!((x*2.+cw-w).abs()<0.01 && (y*2.+ch-h).abs()<0.01);
            assert!((cw/ch-REF_W/REF_H).abs()<1e-5);
            assert!((cw-w).abs()<0.01 || (ch-h).abs()<0.01);
        }
    }
    #[test]
    fn vs_subtick_render_is_smooth_without_advancing_phase(){
        assert_eq!(vs_render_seconds(VS_TICKS,0.5),0.);
        assert_eq!(vs_render_seconds(0,0.5),VS_TICKS as f32/60.);
        let left=VS_TICKS-12;
        let a=vs_sample(vs_render_seconds(left,0.));
        let b=vs_sample(vs_render_seconds(left,0.5));
        let c=vs_sample(vs_render_seconds(left-1,0.));
        assert!(a.avatar<b.avatar && b.avatar<c.avatar);
        let logo_tick=((VS_MOVE+VS_AFTER_MOVE)*60.).round() as u32+2;
        let left=VS_TICKS-logo_tick;
        let a=vs_sample(vs_render_seconds(left,0.));
        let b=vs_sample(vs_render_seconds(left,0.5));
        let c=vs_sample(vs_render_seconds(left-1,0.));
        assert!(a.logo<b.logo && b.logo<c.logo);
        let stripe_tick=((VS_MOVE+VS_AFTER_MOVE+VS_SCALE_TIME+VS_AFTER_SCALE)*60.).round() as u32+2;
        let left=VS_TICKS-stripe_tick;
        let a=vs_sample(vs_render_seconds(left,0.));
        let b=vs_sample(vs_render_seconds(left,0.5));
        let c=vs_sample(vs_render_seconds(left-1,0.));
        assert!(a.stripe[0]<b.stripe[0] && b.stripe[0]<c.stripe[0]);
        let mut f=Fight::default();
        f.ready=true;f.ended=false;f.start_banner=true;
        f.cinematic.intro_age=Some(0);f.cinematic.round_done=false;f.cinematic.fight_banner_age=None;
        f.vs_left=1;
        assert!(vs_visible(&f,true));
        assert_eq!(inscription_phase(&f,true),InscriptionPhase::Hidden);
        f.vs_left=0;
        assert!(!vs_visible(&f,true));
        assert_eq!(inscription_phase(&f,true),InscriptionPhase::Round);
    }
    #[test]
    fn stripe_crop_preserves_source_edge(){
        fn px(v:Val)->f32{if let Val::Px(x)=v{x}else{panic!("expected px")}}
        for i in 0..2{
            let (full,_)=stripe_geometry(i,1.,1.,REF_W,REF_H);
            let (part,shift)=stripe_geometry(i,0.25,1.,REF_W,REF_H);
            assert!((px(part.width)-px(full.width)*0.25).abs()<0.001);
            if VS_FILL_ORIGIN[i]==1{
                assert!((px(part.left)+px(part.width)-px(full.left)-px(full.width)).abs()<0.001);
                assert!((shift-0.75).abs()<0.001);
            }else{
                assert!((px(part.left)-px(full.left)).abs()<0.001);
                assert_eq!(shift,0.);
            }
        }
    }
    #[test]
    fn round_number_width_retains_source_minimum_and_expands(){
        assert_eq!(ROUND_RENDER_SIZE,Some([733.,155.]));
        assert!(ROUND_ART.is_some() && ROUND_NUMBER.is_some());
        assert!(ROUND_DIGIT_ADVANCES.is_some());
        assert!(ROUND_SHADE.or(FIGHT_SHARED_SHADE).is_some());
        if let Some((_,r,size,_,_))=ROUND_NUMBER{
            for value in ["1","2","5","10","99"]{
                let got=round_number_rect(r,value,size);
                assert!(got[2]>=r[2] && got[2].is_finite());
                assert_eq!(got[3],r[3]);
            }
            if ROUND_DIGIT_ADVANCES.is_some(){
                assert!(round_number_rect(r,"9999",size)[2]>=round_number_rect(r,"9",size)[2]);
            }
        }
    }
    #[test]
    fn round_pair_is_centered_on_every_aspect(){
        fn px(v:Val)->f32{if let Val::Px(x)=v{x}else{panic!("expected px")}}
        if let (Some((_,art)),Some((_,number,_,_,_)))=(ROUND_ART,ROUND_NUMBER){
            for (ww,wh) in [(2730.,1536.),(2400.,1080.),(1920.,1080.),(1440.,1080.)]{
                let (scale,_,_,_,_)=canvas_geometry(ww,wh);
                let (a,b)=round_group_rects(art,Some(number),ww,wh,scale);
                let b=b.unwrap();
                assert!((px(b.left)-px(a.left)-px(a.width)-ROUND_GROUP_SPACING*scale).abs()<0.01);
                assert!(((px(a.left)+px(b.left)+px(b.width))*0.5-ww*0.5).abs()<0.01);
                for n in [&a,&b]{
                    assert!((px(n.top)+px(n.height)*0.5-wh*0.5).abs()<0.01);
                }
                let (solo,absent)=round_group_rects(art,None,ww,wh,scale);
                assert!(absent.is_none());
                assert!((px(solo.left)+px(solo.width)*0.5-ww*0.5).abs()<0.01);
            }
        }
    }
    #[test]
    fn fight_shared_hd_size_and_center(){
        fn px(v:Val)->f32{if let Val::Px(x)=v{x}else{panic!("expected px")}}
        for (ww,wh) in [(2730.,1536.),(2400.,1080.),(1920.,1080.),(1440.,1080.)]{
            let (scale,_,_,_,_)=canvas_geometry(ww,wh);
            let n=fight_shared_rect(ww,wh,scale);
            assert!((px(n.width)-FIGHT_SHARED_SIZE[0]*scale).abs()<0.001);
            assert!((px(n.height)-FIGHT_SHARED_SIZE[1]*scale).abs()<0.001);
            assert!((px(n.left)+px(n.width)*0.5-ww*0.5).abs()<0.001);
            assert!((px(n.top)+px(n.height)*0.5-wh*0.5).abs()<0.001);
        }
        assert_eq!(FIGHT_SHARED_SIZE,FIGHT_ART_SIZE);
    }
    #[test]
    fn fight_art_preserves_authored_rect_across_aspects(){
        fn px(v:Val)->f32{if let Val::Px(x)=v{x}else{panic!("expected px")}}
        // The synthetic rectangle verifies the geometry algorithm even when
        // the retained catalog has no unique original FIGHT entry.
        let r=FIGHT_ART.map_or([950.,670.,830.,196.],|(_,r)|r);
        for (ww,wh) in [(2730.,1536.),(2400.,1080.),(1920.,1080.),(1440.,1080.)]{
            let (scale,left,top,_,_)=canvas_geometry(ww,wh);
            let n=inscription_rect(r,ww,wh);
            assert!((px(n.left)-left-r[0]*scale).abs()<0.001);
            assert!((px(n.top)-top-r[1]*scale).abs()<0.001);
            assert!((px(n.width)/px(n.height)-r[2]/r[3]).abs()<0.001);
            assert!((px(n.width)-r[2]*scale).abs()<0.001);
        }
    }
    #[test]
    fn shared_inscription_phases_are_exclusive_and_reset(){
        let mut f=Fight::default();
        f.ready=true;f.start_banner=true;f.ended=false;
        f.cinematic.intro_age=Some(0);
        f.cinematic.round_done=false;
        f.cinematic.fight_banner_age=None;
        f.vs_left=1;
        assert_eq!(inscription_phase(&f,true),InscriptionPhase::Hidden);
        f.vs_left=0;
        assert_eq!(inscription_phase(&f,true),InscriptionPhase::Round);
        f.cinematic.round_done=true;
        assert_eq!(inscription_phase(&f,true),InscriptionPhase::Hidden);
        f.cinematic.fight_banner_age=Some(0);
        assert_eq!(inscription_phase(&f,true),InscriptionPhase::Fight);
        assert_eq!(inscription_phase(&f,false),InscriptionPhase::Hidden);
        // Even a stale ROUND flag cannot display its number over FIGHT.
        f.cinematic.round_done=false;
        assert_eq!(inscription_phase(&f,true),InscriptionPhase::Fight);
        f.ended=true;
        assert_eq!(inscription_phase(&f,true),InscriptionPhase::Hidden);
        f.ended=false;f.start_banner=false;
        assert_eq!(inscription_phase(&f,true),InscriptionPhase::Hidden);
        assert_eq!(inscription_shade(InscriptionPhase::Fight),FIGHT_SHARED_SHADE);
        assert_eq!(inscription_shade(InscriptionPhase::Round),ROUND_SHADE.or(FIGHT_SHARED_SHADE));
        assert_eq!(inscription_shade(InscriptionPhase::Hidden),None);
    }
    #[test]
    fn entry_presentation_is_atomic_at_vs_boundary(){
        let mut f=Fight::default();
        f.ready=true;f.start_banner=true;f.cinematic.intro_age=Some(0);
        f.vs_left=1;
        assert_eq!(entry_presentation(&f,true),EntryPresentation::Vs);
        f.vs_left-=1;
        assert_eq!(entry_presentation(&f,true),EntryPresentation::Round);
        f.cinematic.round_done=true;
        assert_eq!(entry_presentation(&f,true),EntryPresentation::Hidden);
        f.cinematic.fight_banner_age=Some(0);
        assert_eq!(entry_presentation(&f,true),EntryPresentation::Fight);
        assert_eq!(entry_presentation(&f,false),EntryPresentation::Hidden);
        f.ended=true;
        assert_eq!(entry_presentation(&f,true),EntryPresentation::Hidden);
    }
    #[test]
    fn vs_update_system_initializes_without_query_conflicts() {
        let mut world = World::new();
        let mut system = IntoSystem::into_system(update);
        system.initialize(&mut world);
    }
}
'''
vs_source=vs_source.replace("// SOURCE_VS_CONSTANTS",constants,1)
# CI builds an unpacked release in a separate working directory. Stage
# the tracked fixture beside generated src/prefight.rs for include_str!.
fixture_source=Path(__file__).resolve().parent.parent/"tests/fixtures/vs_source_geometry.json"
fixture_bytes=fixture_source.read_bytes()
fixture=json.loads(fixture_bytes)
assert fixture["schema"]==1 and len(fixture["frames"])==96
fixture_target=root/"tests/fixtures/vs_source_geometry.json"
fixture_target.parent.mkdir(parents=True,exist_ok=True)
fixture_target.write_bytes(fixture_bytes)
p = root / "src/prefight.rs"
p.write_text(vs_source, encoding="utf-8")

# Bind the existing cinematic entry clips to exact original Move definitions.
# Do not assume a weapon family name is a native Lock or that two moves sharing
# a clip have the same entry window. Keep unmatched legacy entries unchanged.
def bind_intro_source():
    apk=Path(os.environ.get("RF_ORIGINAL_APK",""))
    if apk.is_dir():
        candidates=sorted(apk.glob("*.apk"))
        if len(candidates)==1:apk=candidates[0]
    index={};sources=[]
    lynx_idle_rows={}
    hermit_entry_rows={}
    itu_stance_clips=("laido_katana_idle","laido_katana_stance_e_idle")
    itu_stance_moves={clip:[] for clip in itu_stance_clips}
    with zipfile.ZipFile(apk) as z:
        for path in z.namelist():
            # The live move registry uses the battle animation table, not
            # credits or other screens with their own duplicate declarations.
            if path.casefold()!="assets/sfml_data/mod/gamedata/animations/moves.xml":continue
            raw=z.read(path)
            normalized=re.sub(br'(?i)(encoding\s*=\s*["\'])WiHM_1-ows-1251(["\'])',br'\g<1>windows-1251\2',raw,count=1)
            try:tree=ET.fromstring(normalized)
            except (ET.ParseError,LookupError,UnicodeError,ValueError) as exc:
                sources.append({"path":path,"error":str(exc)});continue
            digest=hashlib.sha256(raw).hexdigest()
            sources.append({"path":path,"sha256":digest})
            for m in tree.iter():
                if m.tag.rsplit("}",1)[-1]!="Move":continue
                a=m.attrib;templates=a.get("Template","").split("|")
                clip=Path(a.get("FileName","")).stem.casefold()
                if set(templates).intersection({"StanceLeft","StanceRight","StartIdleStance","TitanStartIdleStance"}) and clip:
                    selectors=[ET.tostring(e,encoding="unicode") for e in m if e.tag.rsplit("}",1)[-1] in {"Locks","Conditions","Events","Align"}]
                    hermit_lock=any(e.get("Type")=="Weapon" and e.get("Not")!="1" and
                        ("hermit" in e.get("Name","").casefold() or
                         set(e.get("SubType","").casefold().split("|")).intersection({"hermitswords","chineseswords","hermit"}))
                        for group in m if group.tag.rsplit("}",1)[-1]=="Locks" for e in group.iter())
                    if hermit_lock or "hermit" in a.get("Name","").casefold() or "hermit" in clip:
                        row={"attributes":dict(a),"selectors":selectors,"clip":clip,"path":path,"sha256":digest}
                        hermit_entry_rows[json.dumps(row,sort_keys=True)]=row
                if clip=="lynx_st_id" and a.get("Name")=="LynxStartStanceIdle":
                    row={"attributes":dict(a),"selectors":[ET.tostring(e,encoding="unicode") for e in m if e.tag.rsplit("}",1)[-1] in {"Locks","Conditions","Events","Align"}],"path":path,"sha256":digest}
                    lynx_idle_rows[json.dumps(row,sort_keys=True)]=row
                if clip in itu_stance_moves:
                    itu_stance_moves[clip].append({
                        "move":a.get("Name"),"template":a.get("Template"),
                        "first_frame":a.get("FirstFrame"),"end_frame":a.get("EndFrame"),
                        "ends_stage":a.get("EndsStage"),"priority":a.get("Priority"),
                        "mid_frames":a.get("MidFrames"),"mirror_node":a.get("MirrorNode"),
                        "alignment_axes":next((child.get("Axis") for child in m if child.tag.rsplit("}",1)[-1]=="Align"),None),
                        "selectors":{
                            tag:[{"kind":child.tag.rsplit("}",1)[-1],"attrs":dict(child.attrib)}
                                 for group in m if group.tag.rsplit("}",1)[-1]==tag for child in group]
                            for tag in ("Locks","Conditions","Events","Align")
                        }
                    })
                for side,template in (("left","StanceLeft"),("right","StanceRight")):
                    if template not in templates or not a.get("Name") or not a.get("FileName"):continue
                    record={"attributes":dict(a),"locks":[ET.tostring(e,encoding="unicode") for e in m if e.tag.rsplit("}",1)[-1] in {"Locks","Conditions","Events","Align"}],"path":path,"sha256":digest}
                    index.setdefault((a["Name"],side),[]).append(record)
    p=root/"assets/data/cinematic.json"
    db=json.loads(p.read_text(encoding="utf-8"))
    results=[]
    for family,entries in db["families"].items():
        for side in ("left","right"):
            c=entries.get(side)
            if not c:continue
            c["native_intro"]=False
            c["native_no_interp"]=False
            row={"family":family,"side":side,"name":c["name"],"clip":c["clip"],"legacy_first":c["first"],"legacy_mid":c["mid"]}
            matches=index.get((c["name"],side),[])
            # Deduplicate identical declarations from the mod/base trees,
            # while retaining different lock/condition declarations.
            unique={}
            for m in matches:
                a=m["attributes"]
                key=json.dumps([a,m["locks"]],sort_keys=True)
                unique.setdefault(key,m)
            matches=list(unique.values())
            # The existing cinematic clip must be the same source file, not
            # just a similarly named stance. The frame window must be intact.
            clip=Path(c["clip"]).stem.casefold()
            matches=[m for m in matches if Path(m["attributes"]["FileName"]).stem.casefold()==clip]
            timings={}
            for m in matches:
                a=m["attributes"]
                try:
                    first=int(a["FirstFrame"]);mid=int(a["MidFrames"])
                except (KeyError,ValueError):continue
                if first<1 or mid<0 or mid>120:continue
                if first!=c["first"]:continue
                # Native EndFrame is a raw zero-based inclusive index;
                # the retained cinematic end is a one-based inclusive index.
                # Zero denotes the source buffer's default last frame.
                try:
                    end_raw=int(a.get("EndFrame","0"))
                    if end_raw<0 or (end_raw>0 and end_raw+1!=c["end"]):continue
                    if "LastFrame" in a and int(a["LastFrame"])!=c["end"]:continue
                except ValueError:continue
                timings.setdefault((first,mid),[]).append(m)
            frames=db["clips"].get(c["clip"],[])
            roots=db["root_tracks"].get(c["clip"],[])
            if len(timings)==1 and 1<=c["first"]<=c["end"]<=len(frames) and len(roots)==len(frames):
                (first,mid),evidence=next(iter(timings.items()))
                c["mid"]=mid;c["native_intro"]=True
                c["native_no_interp"]=all(m["attributes"].get("NoInterpolationFrames")=="1" for m in evidence)
                row.update({"status":"bound","mid":mid,"interval_60hz":mid+1,"no_interpolation_frames":c["native_no_interp"],"source":evidence,
                            "stage_fields":[{k:m["attributes"][k] for k in ("EndsStage","CameraCOMAlignStage","MirrorNode","EndFrame","Priority") if k in m["attributes"]} for m in evidence]})
            else:
                row.update({"status":"unresolved","matching_declarations":len(matches),"timing_candidates":len(timings)})
            results.append(row)
    lynx_clip="lynx_st"
    lynx_name="LynxStartStance-Right"
    lynx_source=[row for row in index.get((lynx_name,"right"),[])
                 if Path(row["attributes"]["FileName"]).stem.casefold()==lynx_clip]
    lynx_expected={"FirstFrame":"4","MidFrames":"2","NoInterpolationFrames":"1","MirrorNode":"NHeel_1"}
    def is_lynx_opponent(row):
        attributes=row["attributes"]
        if any(attributes.get(key)!=value for key,value in lynx_expected.items()) or attributes.get("EndFrame","0")!="0":
            return False
        groups={e.tag.rsplit("}",1)[-1]:e for e in map(ET.fromstring,row["locks"])}
        locks=groups.get("Locks")
        conditions=groups.get("Conditions")
        return (locks is not None and conditions is not None
                and {(e.get("Type"),e.get("SubType")) for e in locks.findall("Item")}
                    =={("Weapon","Lynx"),("Skeleton","Skeleton")}
                and len(locks)==2 and len(conditions)==1
                and conditions[0].tag=="Player" and conditions[0].attrib=={"Number":"2"})
    lynx_frames=db["clips"].get(lynx_clip,[])
    lynx_roots=db["root_tracks"].get(lynx_clip,[])
    lynx_bound=bool(lynx_source) and all(map(is_lynx_opponent,lynx_source)) and len(lynx_frames)==len(lynx_roots)==99
    # The replay clip uses the source buffer origin. ClipRef's presentation
    # coordinate is one-based, so raw index 4 is represented by 5 here.
    db["lynx_replay_right"]={"name":lynx_name,"clip":lynx_clip,"first":5,"end":99,"mid":2,
                             "native_intro":True,"native_no_interp":True} if lynx_bound else None
    lynx_report={"bound":lynx_bound,"stage_alias":"BOSS_LYNX_SF3","stage_kind":"BOSSES_REPLAYABLE",
                 "equipment":"WEAPON_NAMESTEALER","side":"right","raw_first":4,"raw_last":98,
                 "source":lynx_source,"phase":"opening stance"}
    # Prepare the second stage from the exact authored declaration. The
    # candidate is not a playable binding until the original pose and root
    # tracks have been imported; never substitute a normal claws idle.
    idle_clip="lynx_st_id"
    idle_expected={"Name":"LynxStartStanceIdle","Template":"StartIdleStance|Stance",
                   "FirstFrame":"1","EndFrame":"40","MidFrames":"2","Priority":"11",
                   "EndsStage":"1","MirrorNode":"NHeel_1","TacticWeapon":"Claws"}
    idle_rows=list(lynx_idle_rows.values())
    def is_lynx_start_idle(row):
        if any(row["attributes"].get(k)!=v for k,v in idle_expected.items()):
            return False
        groups={e.tag.rsplit("}",1)[-1]:e for e in map(ET.fromstring,row["selectors"])}
        locks=groups.get("Locks")
        conditions=groups.get("Conditions")
        if locks is None or conditions is None or len(locks)!=2 or len(conditions)!=1:
            return False
        if {tuple(sorted(e.attrib.items())) for e in locks} != {
            (("SubType","Lynx"),("Type","Weapon")),
            (("SubType","Skeleton"),("Type","Skeleton"))} or any(e.tag!="Item" for e in locks):
            return False
        operator=conditions[0]
        return (operator.tag=="Operator" and operator.attrib=={"Type":"Or"} and len(operator)==4
                and all(e.tag=="CurrentAnimation" and set(e.attrib)=={"Name"} for e in operator)
                and {e.get("Name") for e in operator}=={"StanceLeft","StanceRight","Win","$Move"})
    idle_declared=len(idle_rows)==1 and is_lynx_start_idle(idle_rows[0])
    idle_poses=db["clips"].get(idle_clip,[])
    idle_roots=db["root_tracks"].get(idle_clip,[])
    battle_clips=json.loads((root/"assets/fight/clips.json").read_text(encoding="utf-8"))["clips"]
    # Resolve exact HermitSwords equipment identifiers from the original item
    # table (ChineseSwords is the base-source spelling used by the boss audit).
    hermit_weapon_ids=set()
    for path in [root/"source_data/config/list.xml",*sorted((root/"source_data/base_config").glob("list*.xml"))]:
        if not path.is_file():continue
        for item in ET.parse(path).getroot().findall("./Items/Item"):
            if item.get("Type")=="Weapon" and item.get("SubType") in {"HermitSwords","ChineseSwords"} and item.get("Name"):
                hermit_weapon_ids.add(item.get("Name"))
    db["hermit_weapon_ids"]=sorted(hermit_weapon_ids)
    print("RF_ENTRY_HERMIT_WEAPONS",json.dumps(db["hermit_weapon_ids"],ensure_ascii=False))
    hermit_report=[]
    for row in hermit_entry_rows.values():
        clip=row["clip"]
        hermit_report.append({**row,"cinematic_frames":len(db["clips"].get(clip,[])),
            "root_frames":len(db["root_tracks"].get(clip,[])),
            "battle_frames":len(battle_clips.get(clip,{}).get("frames",[]))})
    print("RF_ENTRY_HERMIT_SOURCE",json.dumps({"candidates":hermit_report,"runtime_enabled":False},ensure_ascii=False))
    idle_battle_frames=len(battle_clips.get(idle_clip,{}).get("frames",[]))
    idle_candidate={"name":"LynxStartStanceIdle","clip":idle_clip,"first":2,"end":41,"mid":2,
                    "native_intro":True,"native_no_interp":False,"ends_stage":True} if idle_declared else None
    idle_has_data=len(idle_poses)==len(idle_roots) and len(idle_poses)>=41
    # Keep the transition descriptor separate from the live clip binding.
    # Seam alignment and native stage dispatch must be verified before use.
    lynx_report["start_idle"]={"declaration_verified":idle_declared,"source":idle_rows,
        "candidate":idle_candidate,"raw_first":1,"raw_last":40,"physical_ticks":120,
        "cinematic_frames":len(idle_poses),"root_frames":len(idle_roots),
        "battle_frames":idle_battle_frames,"has_cinematic_range":idle_has_data,
        "runtime_enabled":False,
        "status":"source_unresolved" if not idle_declared else
                 "ready_for_seam_validation" if idle_has_data else "original_clip_import_required"}
    print("RF_ENTRY_LYNX_START_IDLE",json.dumps(lynx_report["start_idle"],ensure_ascii=False))
    print("RF_ENTRY_LYNX_REPLAY",json.dumps(lynx_report,ensure_ascii=False))
    # Itu's alternate 75-node stance is not a standard 67-node family
    # clip. Bind its original left declaration separately. The verified
    # raw pack (imported later in the build) must contain all 96 frames.
    itu_matches=[m for m in index.get(("LaidoKatanaStartStance-Left","left"),[])
                 if Path(m["attributes"]["FileName"]).stem.casefold()=="laido_katana_stance_e"]
    itu_expected={"FirstFrame":"2","MidFrames":"1","NoInterpolationFrames":"1",
                  "EndsStage":"1","CameraCOMAlignStage":"StartStance","MirrorNode":"NHeel_1"}
    itu_bound=bool(itu_matches) and all(all(m["attributes"].get(k)==val for k,val in itu_expected.items())
                 and m["attributes"].get("EndFrame","0")=="0" for m in itu_matches)
    db["itu_intro"]={"name":"LaidoKatanaStartStance-Left","clip":"laido_katana_stance_e",
                     "first":3,"end":96,"mid":1,"native_intro":True,"native_no_interp":True,
                     "ends_stage":itu_matches[0]["attributes"]["EndsStage"]=="1"} if itu_bound else None
    follow_clip="laido_katana_stance_e_idle"
    follow_rows=itu_stance_moves[follow_clip]
    follow_expected={"move":"LaidoKatanaStartStanceIdle","template":"StartIdleStance|Stance",
                     "first_frame":"2","end_frame":"39","mid_frames":"2","ends_stage":"1",
                     "mirror_node":"NHeel_1","alignment_axes":"X|Z"}
    follow_alignment=[{"kind":"Pivot","attrs":{"Object":"Nodes","Part":"NHeel_2"}},
                      {"kind":"Position","attrs":{"Player":"Me","Object":"Pivot"}}]
    follow_bound=itu_bound and len(follow_rows)==1 and all(follow_rows[0].get(k)==v for k,v in follow_expected.items()) and follow_rows[0]["selectors"]["Align"]==follow_alignment
    db["itu_start_idle"]={"name":follow_rows[0]["move"],"clip":follow_clip,"first":3,"end":40,"mid":2,
                          "native_intro":True,"native_no_interp":False,"ends_stage":True} if follow_bound else None
    db["itu_mirror_node"]=itu_matches[0]["attributes"]["MirrorNode"] if itu_bound else None
    db["itu_stance_moves"]=itu_stance_moves
    itu_report={"bound":itu_bound,"source":itu_matches,"raw_first":2,"raw_last":95,
                "nodes":75,"raw_pack_sha256":"35c16baca11fdc91a9d92a70d7d2da04d8abdebcd5e13cdab98a8cf63db04a49",
                "mirror_node":db.get("itu_mirror_node"),"ends_stage":itu_bound,
                "start_idle":db["itu_start_idle"],
                "scope":"left authored entry; runtime raw buffer and equipment identity required; authored EndsStage marks the fixed-step endpoint transfer in the port; host seam test tracks the declared heel; native EndsStage and MirrorNode alignment are unresolved"}
    print("RF_ENTRY_ITU_SOURCE",json.dumps(itu_report,ensure_ascii=False))
    p.write_text(json.dumps(db,ensure_ascii=False,separators=(",",":")),encoding="utf-8")
    report={"itu_intro":itu_report,"lynx_replay":lynx_report,"hermit_candidates":hermit_report,"sources":sources,"entries":results,"bound":sum(r["status"]=="bound" for r in results),"total":len(results),"limitations":["Existing family selection retained; definitive native registration rejection suppresses the matching entry; unknown stage conditions preserve legacy selection. Boss-specific stage selection not yet reproduced.","Native regular interval used only for exact source matches in the battle animation table, excluding credits. Explicit native EndFrame is checked against the retained window. Entry fade removed for exact NoInterpolationFrames=1. The left 75-node Itu entry can play StartIdleStance before transferring its terminal pose. The follow-up is placed by the resolved NHeel_2 node on X and Z. The shared stage controller, legacy exit blends and native pose interpolation remain partially implemented."]}
    (root/"analysis/fight_intro_source.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
    print("RF_ENTRY_INTRO_BINDINGS",json.dumps({"bound":report["bound"],"total":report["total"],"unresolved":[[r["family"],r["side"],r["name"],r["clip"]] for r in results if r["status"]!="bound"]},ensure_ascii=False))
    return {"bound":report["bound"],"total":report["total"],"report":"analysis/fight_intro_source.json"}
intro_source=bind_intro_source()

# Reuse the existing cinematic gate, which is already before gameplay,
# input, damage and AI in the fixed-step controller. Keep intro_age set
# until FIGHT has expired so existing input guards remain effective.
p = root / "src/cinematic.rs"
cinematic = p.read_text(encoding="utf-8")
def replace_once(s,a,b):
    if s.count(a)!=1:raise SystemExit("Fight entry anchor missing: "+a[:100])
    return s.replace(a,b,1)
# The cinematic clock advances by two legacy 120-unit ticks per fixed
# 60-Hz update. Native regular playback uses MidFrames+1 physical ticks,
# not MidFrames. Keep victory and unresolved intro timings untouched.
# Preserve the legacy 46-clip catalogue invariant, accounting only for
# the newly imported source idle. Do not remove the count assertion.
legacy_test=re.compile(r"(?m)^[^\n]*\bfn original_parameters\s*\(\s*\)[^\n]*")
legacy_match=legacy_test.search(cinematic)
assert legacy_match is not None,"original_parameters test missing"
start=legacy_match.start()
# The original compact test occupies one line; also allow multiline formatting.
fn_start=cinematic.index("{",start)
depth_count=1
fn_end=fn_start+1
while depth_count and fn_end<len(cinematic):
    ch=cinematic[fn_end]
    if ch=="{":depth_count+=1
    elif ch=="}":depth_count-=1
    fn_end+=1
assert depth_count==0,"original_parameters test boundary"
original_test=cinematic[start:fn_end]
updated_test,count=re.subn(r"(assert_eq!\s*\(\s*[^;\n]*?\.clips\.len\(\)\s*,\s*)46\b",
    r'\g<1>46+usize::from(data().clips.contains_key("lynx_st_id"))',original_test)
if count==0:
    # The original uses a compact local alias for the data, so identify
    # the single 46-valued collection-size expectation within this test.
    updated_test,count=re.subn(r"(assert_eq!\s*\(\s*[^;\n]*?\.len\(\)\s*,\s*)46\b",
        r'\g<1>46+usize::from(data().clips.contains_key("lynx_st_id"))',original_test)
assert count==1,("original clip-count assertion",original_test)
cinematic=cinematic[:start]+updated_test+cinematic[fn_end:]
cinematic=replace_once(cinematic,
    "end:usize, mid:u32 }",
    "end:usize, mid:u32, #[serde(default)] native_intro:bool, #[serde(default)] native_no_interp:bool, #[serde(default)] ends_stage:bool }")
cinematic=replace_once(cinematic,
    "struct Data {",
    "struct Data { #[serde(default)] itu_intro:Option<ClipRef>, #[cfg(test)] #[serde(default)] hermit_weapon_ids:Vec<String>, #[serde(default)] knuckles_intro_right:Option<ClipRef>, #[serde(default)] knuckles_start_idle:Option<ClipRef>, #[serde(default)] knuckles_open_heel:Option<String>, #[serde(default)] knuckles_idle_heel:Option<String>, #[serde(default)] knuckles_open_shift_x:Option<f32>, #[serde(default)] titan_giant_sword_intro_right:Option<ClipRef>, #[serde(default)] titan_giant_sword_start_idle:Option<ClipRef>, #[serde(default)] titan_giant_sword_open_heel:Option<String>, #[serde(default)] titan_giant_sword_idle_heel:Option<String>, #[serde(default)] titan_giant_sword_open_shift_x:Option<f32>, #[serde(default)] fans_intro_right:Option<ClipRef>, #[serde(default)] fans_start_idle:Option<ClipRef>, #[serde(default)] fans_open_heel:Option<String>, #[serde(default)] fans_idle_heel:Option<String>, #[serde(default)] fans_open_shift_x:Option<f32>, #[serde(default)] composite_staff_intro_right:Option<ClipRef>, #[serde(default)] composite_staff_start_idle:Option<ClipRef>, #[serde(default)] composite_staff_open_heel:Option<String>, #[serde(default)] composite_staff_idle_heel:Option<String>, #[serde(default)] composite_staff_open_shift_x:Option<f32>, #[serde(default)] scythe_intro_right:Option<ClipRef>, #[serde(default)] scythe_start_idle:Option<ClipRef>, #[serde(default)] scythe_open_heel:Option<String>, #[serde(default)] scythe_idle_heel:Option<String>, #[serde(default)] scythe_open_shift_x:Option<f32>, #[serde(default)] one_handed_sword_intro_right:Option<ClipRef>, #[serde(default)] one_handed_sword_start_idle:Option<ClipRef>, #[serde(default)] one_handed_sword_open_heel:Option<String>, #[serde(default)] one_handed_sword_idle_heel:Option<String>, #[serde(default)] one_handed_sword_open_shift_x:Option<f32>, #[serde(default)] knives_intro_right:Option<ClipRef>, #[serde(default)] knives_start_idle:Option<ClipRef>, #[serde(default)] knives_open_heel:Option<String>, #[serde(default)] knives_idle_heel:Option<String>, #[serde(default)] knives_open_shift_x:Option<f32>, #[serde(default)] staff_intro_right:Option<ClipRef>, #[serde(default)] staff_start_idle:Option<ClipRef>, #[serde(default)] staff_open_heel:Option<String>, #[serde(default)] staff_idle_heel:Option<String>, #[serde(default)] staff_open_shift_x:Option<f32>, #[serde(default)] glaive_intro_right:Option<ClipRef>, #[serde(default)] glaive_start_idle:Option<ClipRef>, #[serde(default)] glaive_open_heel:Option<String>, #[serde(default)] glaive_idle_heel:Option<String>, #[serde(default)] glaive_open_shift_x:Option<f32>, #[serde(default)] power_fists_intro_right:Option<ClipRef>, #[serde(default)] power_fists_start_idle:Option<ClipRef>, #[serde(default)] power_fists_open_heel:Option<String>, #[serde(default)] power_fists_idle_heel:Option<String>, #[serde(default)] power_fists_open_shift_x:Option<f32>, #[serde(default)] tonfa_intro_right:Option<ClipRef>, #[serde(default)] tonfa_start_idle:Option<ClipRef>, #[serde(default)] tonfa_open_heel:Option<String>, #[serde(default)] tonfa_idle_heel:Option<String>, #[serde(default)] tonfa_open_shift_x:Option<f32>, #[serde(default)] batons_intro_right:Option<ClipRef>, #[serde(default)] batons_start_idle:Option<ClipRef>, #[serde(default)] batons_open_heel:Option<String>, #[serde(default)] batons_idle_heel:Option<String>, #[serde(default)] batons_open_shift_x:Option<f32>, #[serde(default)] swords_intro_right:Option<ClipRef>, #[serde(default)] swords_start_idle:Option<ClipRef>, #[serde(default)] swords_open_heel:Option<String>, #[serde(default)] swords_idle_heel:Option<String>, #[serde(default)] swords_open_shift_x:Option<f32>, #[serde(default)] hunter_claws_intro_right:Option<ClipRef>, #[serde(default)] hunter_claws_start_idle:Option<ClipRef>, #[serde(default)] hunter_claws_open_heel:Option<String>, #[serde(default)] hunter_claws_idle_heel:Option<String>, #[serde(default)] hunter_claws_open_shift_x:Option<f32>, #[serde(default)] katana_intro_right:Option<ClipRef>, #[serde(default)] katana_start_idle:Option<ClipRef>, #[serde(default)] katana_open_heel:Option<String>, #[serde(default)] katana_idle_heel:Option<String>, #[serde(default)] katana_open_shift_x:Option<f32>, #[serde(default)] two_handed_intro_right:Option<ClipRef>, #[serde(default)] two_handed_start_idle:Option<ClipRef>, #[serde(default)] two_handed_open_heel:Option<String>, #[serde(default)] two_handed_idle_heel:Option<String>, #[serde(default)] two_handed_open_shift_x:Option<f32>, #[serde(default)] spear_intro_right:Option<ClipRef>, #[serde(default)] spear_start_idle:Option<ClipRef>, #[serde(default)] spear_open_heel:Option<String>, #[serde(default)] spear_idle_heel:Option<String>, #[serde(default)] spear_open_shift_x:Option<f32>, #[serde(default)] axes_intro_right:Option<ClipRef>, #[serde(default)] axes_start_idle:Option<ClipRef>, #[serde(default)] axes_open_heel:Option<String>, #[serde(default)] axes_idle_heel:Option<String>, #[serde(default)] axes_open_shift_x:Option<f32>, #[serde(default)] claws_intro_right:Option<ClipRef>, #[serde(default)] claws_start_idle:Option<ClipRef>, #[serde(default)] shadow_sf3_intro_right:Option<ClipRef>, #[serde(default)] shadow_sf3_start_idle:Option<ClipRef>, #[serde(default)] nonna_intro_right:Option<ClipRef>, #[serde(default)] nonna_start_idle:Option<ClipRef>, #[serde(default)] kibo_intro_right:Option<ClipRef>, #[serde(default)] kibo_start_idle:Option<ClipRef>, #[serde(default)] june_entry_effects:Vec<JuneEntryEffect>, #[serde(default)] june_entry_persistent:bool, #[serde(default)] june_intro_right:Option<ClipRef>, #[serde(default)] june_start_idle:Option<ClipRef>, #[serde(default)] june_open_shift_x:Option<f32>, #[serde(default)] hermit_intro_right:Option<ClipRef>, #[serde(default)] hermit_start_idle:Option<ClipRef>, #[serde(default)] lynx_replay_right:Option<ClipRef>, #[serde(default)] lynx_start_idle:Option<ClipRef>, #[serde(default)] lynx_idle_align_node:Option<String>, #[serde(default)] itu_start_idle:Option<ClipRef>, #[cfg(test)] #[serde(default)] itu_mirror_node:Option<String>, #[cfg(test)] #[serde(default)] itu_stance_moves:serde_json::Value,")
cinematic=replace_once(cinematic,
    "fn length(c:&ClipRef)->u32{((c.end-c.first+1) as u32*c.mid*2).max(1)}",
    """fn stride(c:&ClipRef)->u32{if c.native_intro{(c.mid+1)*2}else{c.mid*2}}
fn length(c:&ClipRef)->u32{((c.end-c.first+1) as u32*stride(c)).max(1)}""")
cinematic=replace_once(cinematic,"/(2*c.mid) as f32","/stride(c).max(1) as f32")
cinematic=replace_once(cinematic,"let stride=c.mid*2;let n=length(c);","let stride=stride(c).max(1);let n=length(c);")
# These two imported ClipRefs explicitly convert raw FirstFrame to a
# one-based presentation index. Audio index retains the raw XML Frame.
cinematic=replace_once(cinematic,
    "let frame=c.first as u32+age/stride;",
    "let first=if power_fists_follow_up(c).is_some()||composite_staff_follow_up(c).is_some(){c.first.saturating_sub(1)}else{c.first};let frame=first as u32+age/stride;")
# The original fighters are hidden during ROUND. For an exact source entry
# with NoInterpolationFrames=1, do not fade from the unrelated idle pose.
# Keep the existing exit blend until the original handoff is recovered.
cinematic=replace_once(cinematic,
    "let mix=if enter{crate::transition::weight(age/BLEND as f32)*crate::transition::weight((length(c) as f32+BLEND as f32-age)/BLEND as f32)}else{crate::transition::weight(age/BLEND as f32)};",
    "let mix=stage_mix(c,age,enter);")
cinematic=replace_once(cinematic,"fn pose(c:&ClipRef,age:f32,base:&Frame,enter:bool)->(Frame,f32){", """fn stage_mix(c:&ClipRef,age:f32,enter:bool)->f32{
 let start=if enter&&c.native_intro&&c.native_no_interp{1.}else{crate::transition::weight(age/BLEND as f32)};
 if enter{start*crate::transition::weight((length(c) as f32+BLEND as f32-age)/BLEND as f32)}else{start}
}
fn pose(c:&ClipRef,age:f32,base:&Frame,enter:bool)->(Frame,f32){""")
cinematic=replace_once(cinematic,
    "fn intro(a:&Actor,i:usize)->Option<&'static ClipRef>{clip(a,if i==0{\"left\"}else{\"right\"})}",
    """fn intro(a:&Actor,i:usize)->Option<&'static ClipRef>{
 if i==0&&!a.dummy&&crate::equipment::static_model(&a.armor_id).is_none()&&
    a.weapon.armed()&&a.weapon_id=="WPN_ITU_IPRAXHIM_MADE"{
  if let Some(c)=data().itu_intro.as_ref().filter(|c|crate::original_absolute_pose::frame_count(&c.clip)==Some(c.end)){
   return Some(c)
  }
 }
 clip(a,if i==0{"left"}else{"right"})
}
pub(crate) fn bind_boss_replay_intro(f:&mut Fight,stage:Option<&crate::content::Stage>){
 f.cinematic.lynx_replay=stage.is_some_and(|s|s.kind=="BOSSES_REPLAYABLE"&&
  s.battle_attrs.get("Alias").is_some_and(|alias|alias=="BOSS_LYNX_SF3"));
 f.cinematic.june_replay=stage.is_some_and(|s|s.kind=="BOSSES_REPLAYABLE"&&
  s.battle_attrs.get("Alias").is_some_and(|alias|alias=="BOSS_JUNE"));
 f.cinematic.kibo_replay=stage.is_some_and(|s|s.kind=="BOSSES_REPLAYABLE"&&
  s.battle_attrs.get("Alias").is_some_and(|alias|alias=="BOSS_KIBO"));
 f.cinematic.nonna_replay=stage.is_some_and(|s|s.kind=="BOSSES_REPLAYABLE"&&
  s.battle_attrs.get("Alias").is_some_and(|alias|alias=="BOSS_NONNA"));
 // The base and SF3 Shadow share an alias; equipment identity is checked
 // again by round_intro and the handoff, never the alias alone.
 f.cinematic.shadow_sf3_replay=stage.is_some_and(|s|s.kind=="BOSSES_REPLAYABLE"&&
  s.battle_attrs.get("Alias").is_some_and(|alias|alias=="BOSS_SHADOW"));
}
fn round_intro(f:&Fight,i:usize)->Option<&'static ClipRef>{
 let a=&f.actors[i];
 if i==1&&f.cinematic.lynx_replay&&!a.dummy&&a.weapon.armed()&&a.weapon_id=="WEAPON_NAMESTEALER"&&
    crate::equipment::static_model(&a.armor_id).is_none(){
  if let Some(c)=data().lynx_replay_right.as_ref(){return Some(c)}
 }
 if i==1&&f.cinematic.june_replay&&!a.dummy&&a.weapon.armed()&&a.weapon_id=="WEAPON_JUNE"&&
    crate::equipment::static_model(&a.armor_id).is_none(){
  if let Some(c)=data().june_intro_right.as_ref().filter(|c|june_follow_up(c).is_some()){return Some(c)}
 }
 if i==1&&f.cinematic.kibo_replay&&!a.dummy&&a.weapon.armed()&&a.weapon_id=="WEAPON_BURNING_PROMISES_ABILITY"&&
    crate::equipment::static_model(&a.armor_id).is_none(){
  if let Some(c)=data().kibo_intro_right.as_ref().filter(|c|kibo_follow_up(c).is_some()){return Some(c)}
 }
 if i==1&&f.cinematic.nonna_replay&&!a.dummy&&a.weapon.armed()&&a.weapon_id=="WEAPON_NONNA"&&
    crate::equipment::static_model(&a.armor_id).is_none(){
  if let Some(c)=data().nonna_intro_right.as_ref().filter(|c|nonna_follow_up(c).is_some()){return Some(c)}
 }
 if i==1&&f.cinematic.shadow_sf3_replay&&!a.dummy&&a.weapon.armed()&&a.weapon_id=="WEAPON_SHADOW_SF3"&&
    crate::equipment::static_model(&a.armor_id).is_none(){
  if let Some(c)=data().shadow_sf3_intro_right.as_ref().filter(|c|shadow_sf3_follow_up(c).is_some()){return Some(c)}
 }
 let legacy=intro(a,i)?;
 if i==1&&!a.dummy&&a.weapon.armed()&&crate::equipment::static_model(&a.armor_id).is_none()&&
    legacy.name=="KnucklesStartStance-Right"&&legacy.clip=="knuckles_stance"{
  if let Some(c)=data().knuckles_intro_right.as_ref().filter(|c|knuckles_follow_up(c).is_some()){return Some(c)}
 }
 if i==1&&!a.dummy&&a.weapon.armed()&&crate::equipment::static_model(&a.armor_id).is_none()&&
    matches!(crate::equipment::family(a),"TitanGiantSword")&&legacy.name=="TitanGiantSwordStartStance-Right"&&legacy.clip=="titan_giant_sword_stance"{
  if let Some(c)=data().titan_giant_sword_intro_right.as_ref().filter(|c|titan_giant_sword_follow_up(c).is_some()){return Some(c)}
 }
 if i==1&&!a.dummy&&a.weapon.armed()&&crate::equipment::static_model(&a.armor_id).is_none()&&
    matches!(crate::equipment::family(a),"Fans")&&legacy.name=="FansStartStance-Right"&&legacy.clip=="fans_stance"{
  if let Some(c)=data().fans_intro_right.as_ref().filter(|c|fans_follow_up(c).is_some()){return Some(c)}
 }
 if i==1&&!a.dummy&&a.weapon.armed()&&crate::equipment::static_model(&a.armor_id).is_none()&&
    matches!(crate::equipment::family(a),"CompositeStaff")&&legacy.name=="CompositeStaffStartStance-Right"&&legacy.clip=="composite_staff_stance"{
  if let Some(c)=data().composite_staff_intro_right.as_ref().filter(|c|composite_staff_follow_up(c).is_some()){return Some(c)}
 }
 if i==1&&!a.dummy&&a.weapon.armed()&&crate::equipment::static_model(&a.armor_id).is_none()&&
    matches!(crate::equipment::family(a),"Scythe")&&legacy.name=="ScytheStartStance-Right"&&legacy.clip=="scythe_stance"{
  if let Some(c)=data().scythe_intro_right.as_ref().filter(|c|scythe_follow_up(c).is_some()){return Some(c)}
 }
 if i==1&&!a.dummy&&a.weapon.armed()&&crate::equipment::static_model(&a.armor_id).is_none()&&
    crate::equipment::family(a)=="OneHandedSword"&&legacy.name=="OneHandedSwordStartStance-Right"&&legacy.clip=="one_handed_sword_stance"{
  if let Some(c)=data().one_handed_sword_intro_right.as_ref().filter(|c|one_handed_sword_follow_up(c).is_some()){return Some(c)}
 }
 if i==1&&!a.dummy&&a.weapon.armed()&&crate::equipment::static_model(&a.armor_id).is_none()&&
    matches!(crate::equipment::family(a),"Knives"|"Keris")&&legacy.name=="KnivesStartStance-Right"&&legacy.clip=="knives_stance"{
  if let Some(c)=data().knives_intro_right.as_ref().filter(|c|knives_follow_up(c).is_some()){return Some(c)}
 }
 if i==1&&!a.dummy&&a.weapon.armed()&&crate::equipment::static_model(&a.armor_id).is_none()&&
    matches!(crate::equipment::family(a),"Staff"|"WandererStaff")&&legacy.name=="StaffStartStance-Right"&&legacy.clip=="staff_stance"{
  if let Some(c)=data().staff_intro_right.as_ref().filter(|c|staff_follow_up(c).is_some()){return Some(c)}
 }
 if i==1&&!a.dummy&&a.weapon.armed()&&crate::equipment::static_model(&a.armor_id).is_none()&&
    matches!(crate::equipment::family(a),"Glaive"|"SilverGlaive")&&legacy.name=="GlaiveStartStance-Right"&&legacy.clip=="glaive_stance"{
  if let Some(c)=data().glaive_intro_right.as_ref().filter(|c|glaive_follow_up(c).is_some()){return Some(c)}
 }
 if i==1&&!a.dummy&&a.weapon.armed()&&crate::equipment::static_model(&a.armor_id).is_none()&&
    matches!(crate::equipment::family(a),"PowerFists"|"PowerFistsPrometheus")&&legacy.name=="PowerFistsStartStance-Right"&&legacy.clip=="power_fists_stance"{
  if let Some(c)=data().power_fists_intro_right.as_ref().filter(|c|power_fists_follow_up(c).is_some()){return Some(c)}
 }
 if i==1&&!a.dummy&&a.weapon.armed()&&crate::equipment::static_model(&a.armor_id).is_none()&&
    matches!(crate::equipment::family(a),"Tonfa"|"TonfaGuns")&&legacy.name=="TonfaStartStance-Right"&&legacy.clip=="tonfa_stance"{
  if let Some(c)=data().tonfa_intro_right.as_ref().filter(|c|tonfa_follow_up(c).is_some()){return Some(c)}
 }
 if i==1&&!a.dummy&&a.weapon.armed()&&crate::equipment::static_model(&a.armor_id).is_none()&&
    matches!(crate::equipment::family(a),"Batons"|"BattleHammers"|"FireBatons")&&legacy.name=="BatonsStartStance-Right"&&legacy.clip=="stance_weapon_1"{
  if let Some(c)=data().batons_intro_right.as_ref().filter(|c|batons_follow_up(c).is_some()){return Some(c)}
 }
 if i==1&&!a.dummy&&a.weapon.armed()&&crate::equipment::static_model(&a.armor_id).is_none()&&
    legacy.name=="SwordsStartStance-Right"&&legacy.clip=="stance_weapon_1"{
  if let Some(c)=data().swords_intro_right.as_ref().filter(|c|swords_follow_up(c).is_some()){return Some(c)}
 }
 if i==1&&!a.dummy&&a.weapon.armed()&&crate::equipment::static_model(&a.armor_id).is_none()&&
    legacy.name=="HunterClawsStartStance-Right"&&legacy.clip=="claws_stance"{
  if let Some(c)=data().hunter_claws_intro_right.as_ref().filter(|c|hunter_claws_follow_up(c).is_some()){return Some(c)}
 }
 if i==1&&!a.dummy&&a.weapon.armed()&&crate::equipment::static_model(&a.armor_id).is_none()&&
    matches!(crate::equipment::family(a),"Katana"|"NinjaSword"|"ShogunKatana")&&legacy.name=="KatanaStartStance-Right"&&legacy.clip=="katana_stance"{
  if let Some(c)=data().katana_intro_right.as_ref().filter(|c|katana_follow_up(c).is_some()){return Some(c)}
 }
 if i==1&&!a.dummy&&a.weapon.armed()&&crate::equipment::static_model(&a.armor_id).is_none()&&
    matches!(crate::equipment::family(a),"TwoHanded"|"TwoHandedBlunt"|"Cudgel")&&legacy.name=="TwoHandedStartStance-Right"&&legacy.clip=="two_hand_stance"{
  if let Some(c)=data().two_handed_intro_right.as_ref().filter(|c|two_handed_follow_up(c).is_some()){return Some(c)}
 }
 if i==1&&!a.dummy&&a.weapon.armed()&&crate::equipment::static_model(&a.armor_id).is_none()&&
    matches!(crate::equipment::family(a),"Spear"|"Naginata"|"Trident"|"MagariYari"|"GuanDao")&&legacy.name=="SpearStartStance-Right"&&legacy.clip=="spear_stance"{
  if let Some(c)=data().spear_intro_right.as_ref().filter(|c|spear_follow_up(c).is_some()){return Some(c)}
 }
 if i==1&&!a.dummy&&a.weapon.armed()&&crate::equipment::static_model(&a.armor_id).is_none()&&
    legacy.name=="AxesStartStance-Right"&&legacy.clip=="axe_stance"{
  if let Some(c)=data().axes_intro_right.as_ref().filter(|c|axes_follow_up(c).is_some()){return Some(c)}
 }
 if i==1&&!a.dummy&&a.weapon.armed()&&crate::equipment::static_model(&a.armor_id).is_none()&&
    legacy.name=="ClawsStartStance-Right"&&legacy.clip=="claws_stance"{
  if let Some(c)=data().claws_intro_right.as_ref().filter(|c|claws_follow_up(c).is_some()){return Some(c)}
 }
 if i==1&&!a.dummy&&a.weapon.armed()&&crate::equipment::static_model(&a.armor_id).is_none()&&
    legacy.name=="SaiStartStance-Right"&&legacy.clip=="sai_stance"{
  if let Some(c)=data().hermit_intro_right.as_ref().filter(|c|hermit_follow_up(c).is_some()){return Some(c)}
 }
 Some(legacy)
}
fn select_intro(f:&Fight,i:usize)->Option<&'static ClipRef>{
 let c=round_intro(f,i)?;
 if !c.native_intro{return Some(c)}
 let side=if i==0{"StanceLeft"}else{"StanceRight"};
 let result=crate::core::source_intro_registration(&f.actors[i],&f.actors[1-i],&c.name,&c.clip,side);
 // Preserve the existing family mapping when native stage context is
 // incomplete; reject only a definitively excluded exact declaration.
 if result==Some(false){None}else{Some(c)}
}
fn selected_intro(f:&Fight,i:usize)->Option<&'static ClipRef>{
 f.cinematic.intro_selection.map_or_else(||round_intro(f,i),|selected|selected[i])
}""")
step_definition=re.compile(r"(?m)^(?:pub(?:\([^)]*\))?\s+)?fn intro_step\s*\(\s*f\s*:\s*&mut\s+Fight\s*\)\s*->\s*bool\s*\{")
assert len(step_definition.findall(cinematic))==1, "Fight entry tick definition missing"
cinematic=step_definition.sub("fn intro_step_with(f:&mut Fight,lib:Option<&Library>)->bool{",cinematic,count=1)
cinematic=replace_once(cinematic,
    "let end=f.actors.iter().enumerate().filter_map(|(i,a)|intro(a,i).map(length)).max().map_or(0,|t|t+BLEND);",
    """if f.cinematic.intro_selection.is_none(){
  f.cinematic.intro_selection=Some([select_intro(f,0),select_intro(f,1)]);
 }
 if let Some(lib)=lib{finish_itu_entry(f,lib,age);finish_lynx_entry(f,lib,age);finish_hermit_entry(f,lib,age);finish_june_entry(f,lib,age);finish_kibo_entry(f,lib,age);finish_nonna_entry(f,lib,age);finish_shadow_sf3_entry(f,lib,age);finish_claws_entry(f,lib,age);finish_axes_entry(f,lib,age);finish_spear_entry(f,lib,age);finish_two_handed_entry(f,lib,age);finish_katana_entry(f,lib,age);finish_hunter_claws_entry(f,lib,age);finish_swords_entry(f,lib,age);finish_batons_entry(f,lib,age);finish_tonfa_entry(f,lib,age);finish_power_fists_entry(f,lib,age);finish_glaive_entry(f,lib,age);finish_staff_entry(f,lib,age);finish_knives_entry(f,lib,age);finish_one_handed_sword_entry(f,lib,age);finish_scythe_entry(f,lib,age);finish_composite_staff_entry(f,lib,age);finish_fans_entry(f,lib,age);finish_titan_giant_sword_entry(f,lib,age);finish_knuckles_entry(f,lib,age);}
 let end=(0..2).filter_map(|i|selected_intro(f,i).map(intro_end)).max().unwrap_or(0);""")
cinematic=replace_once(cinematic,"if let Some(c)=intro(&f.actors[i],i){stage_audio","if let Some(c)=selected_intro(f,i){stage_audio")
cinematic=replace_once(cinematic,
    "pub intro_age:Option<u32>,pub victory:",
    "pub intro_age:Option<u32>,pub(crate) opponent_identity:Option<crate::campaign::OpponentIdentity>,intro_selection:Option<[Option<&'static ClipRef>;2]>,lynx_replay:bool,june_replay:bool,june_handoff_done:bool,kibo_replay:bool,kibo_handoff_done:bool,nonna_replay:bool,nonna_handoff_done:bool,shadow_sf3_replay:bool,shadow_sf3_handoff_done:bool,claws_handoff_done:bool,axes_handoff_done:bool,spear_handoff_done:bool,two_handed_handoff_done:bool,katana_handoff_done:bool,hunter_claws_handoff_done:bool,swords_handoff_done:bool,batons_handoff_done:bool,tonfa_handoff_done:bool,power_fists_handoff_done:bool,glaive_handoff_done:bool,staff_handoff_done:bool,knives_handoff_done:bool,one_handed_sword_handoff_done:bool,scythe_handoff_done:bool,composite_staff_handoff_done:bool,fans_handoff_done:bool,titan_giant_sword_handoff_done:bool,knuckles_handoff_done:bool,lynx_handoff_done:bool,hermit_handoff_done:bool,itu_handoff_done:bool,pub round_age:u32,pub round_done:bool,pub fight_banner_age:Option<u32>,pub victory:")
cinematic=replace_once(cinematic,
    " let Some(age)=f.cinematic.intro_age else{return false};",
    """ let Some(age)=f.cinematic.intro_age else{return false};
 if f.start_banner&&!f.cinematic.round_done{
  if f.cinematic.round_age+1<crate::prefight::ROUND_TICKS{
   f.cinematic.round_age+=1;return true;
  }
  f.cinematic.round_done=true;
 }
 if let Some(banner_age)=f.cinematic.fight_banner_age{
  if banner_age+1<crate::prefight::FIGHT_TICKS{
   f.cinematic.fight_banner_age=Some(banner_age+1);return true;
  }
  f.cinematic.fight_banner_age=None;f.cinematic.intro_age=None;f.start_banner=false;f.message.clear();return false;
 }""")
cinematic=replace_once(cinematic,
    " if age>=end{f.cinematic.intro_age=None;f.message.clear();return false;}",
    """ if age>=end{
  if f.start_banner{f.cinematic.fight_banner_age=Some(0);return true;}
  f.cinematic.intro_age=None;f.message.clear();return false;
 }""")
cinematic=replace_once(cinematic,
    " if let Some(age)=f.cinematic.intro_age{if let Some(c)=intro(a,i)",
    " if let Some(age)=f.cinematic.intro_age.filter(|_|!round_visible(f)&&f.cinematic.fight_banner_age.is_none()){if let Some(c)=selected_intro(f,i)")
cinematic=replace_once(cinematic,
    "if let Some(c)=selected_intro(f,i){let (p,dx)=pose(c,age.saturating_sub(2) as f32+alpha*2.,&base,true);",
    "if let Some(c)=selected_intro(f,i){if is_itu_intro(c){if let Some((frame,root,_))=itu_entry_sample(f,i,lib,alpha){return(frame,root,true)}return(base,x,false)}if lynx_follow_up(c).is_some(){if let Some((frame,root,_))=lynx_entry_sample(f,i,lib,alpha){return(frame,root,true)}return(base,x,false)}if hermit_follow_up(c).is_some(){if let Some((frame,root,_))=hermit_entry_sample(f,i,lib,alpha){return(frame,root,true)}return(base,x,false)}if june_follow_up(c).is_some(){if let Some((frame,root,_))=june_entry_sample(f,i,lib,alpha){return(frame,root,true)}return(base,x,false)}if kibo_follow_up(c).is_some(){if let Some((frame,root,_))=kibo_entry_sample(f,i,lib,alpha){return(frame,root,true)}return(base,x,false)}if nonna_follow_up(c).is_some(){if let Some((frame,root,_))=nonna_entry_sample(f,i,lib,alpha){return(frame,root,true)}return(base,x,false)}if shadow_sf3_follow_up(c).is_some(){if let Some((frame,root,_))=shadow_sf3_entry_sample(f,i,lib,alpha){return(frame,root,true)}return(base,x,false)}if claws_follow_up(c).is_some(){if let Some((frame,root,_))=claws_entry_sample(f,i,lib,alpha){return(frame,root,true)}return(base,x,false)}if axes_follow_up(c).is_some(){if let Some((frame,root,_))=axes_entry_sample(f,i,lib,alpha){return(frame,root,true)}return(base,x,false)}if spear_follow_up(c).is_some(){if let Some((frame,root,_))=spear_entry_sample(f,i,lib,alpha){return(frame,root,true)}return(base,x,false)}if two_handed_follow_up(c).is_some(){if let Some((frame,root,_))=two_handed_entry_sample(f,i,lib,alpha){return(frame,root,true)}return(base,x,false)}if katana_follow_up(c).is_some(){if let Some((frame,root,_))=katana_entry_sample(f,i,lib,alpha){return(frame,root,true)}return(base,x,false)}if hunter_claws_follow_up(c).is_some(){if let Some((frame,root,_))=hunter_claws_entry_sample(f,i,lib,alpha){return(frame,root,true)}return(base,x,false)}if swords_follow_up(c).is_some(){if let Some((frame,root,_))=swords_entry_sample(f,i,lib,alpha){return(frame,root,true)}return(base,x,false)}if batons_follow_up(c).is_some(){if let Some((frame,root,_))=batons_entry_sample(f,i,lib,alpha){return(frame,root,true)}return(base,x,false)}if tonfa_follow_up(c).is_some(){if let Some((frame,root,_))=tonfa_entry_sample(f,i,lib,alpha){return(frame,root,true)}return(base,x,false)}if power_fists_follow_up(c).is_some(){if let Some((frame,root,_))=power_fists_entry_sample(f,i,lib,alpha){return(frame,root,true)}return(base,x,false)}if glaive_follow_up(c).is_some(){if let Some((frame,root,_))=glaive_entry_sample(f,i,lib,alpha){return(frame,root,true)}return(base,x,false)}if staff_follow_up(c).is_some(){if let Some((frame,root,_))=staff_entry_sample(f,i,lib,alpha){return(frame,root,true)}return(base,x,false)}if knives_follow_up(c).is_some(){if let Some((frame,root,_))=knives_entry_sample(f,i,lib,alpha){return(frame,root,true)}return(base,x,false)}if one_handed_sword_follow_up(c).is_some(){if let Some((frame,root,_))=one_handed_sword_entry_sample(f,i,lib,alpha){return(frame,root,true)}return(base,x,false)}if scythe_follow_up(c).is_some(){if let Some((frame,root,_))=scythe_entry_sample(f,i,lib,alpha){return(frame,root,true)}return(base,x,false)}if composite_staff_follow_up(c).is_some(){if let Some((frame,root,_))=composite_staff_entry_sample(f,i,lib,alpha){return(frame,root,true)}return(base,x,false)}if fans_follow_up(c).is_some(){if let Some((frame,root,_))=fans_entry_sample(f,i,lib,alpha){return(frame,root,true)}return(base,x,false)}if titan_giant_sword_follow_up(c).is_some(){if let Some((frame,root,_))=titan_giant_sword_entry_sample(f,i,lib,alpha){return(frame,root,true)}return(base,x,false)}if knuckles_follow_up(c).is_some(){if let Some((frame,root,_))=knuckles_entry_sample(f,i,lib,alpha){return(frame,root,true)}return(base,x,false)}let (p,dx)=pose(c,age.saturating_sub(2) as f32+alpha*2.,&base,true);")
cinematic+=r'''
/// The dedicated original Itu entry uses the raw 75-node source, not the
/// legacy 67-node cinematic cache. Raw XML FirstFrame=2 is index 2;
/// ClipRef stores the corresponding one-based index 3.
fn is_itu_intro(c:&ClipRef)->bool{
 c.native_intro&&c.name=="LaidoKatanaStartStance-Left"&&c.clip=="laido_katana_stance_e"&&c.first==3&&c.end==96
}
fn itu_follow_up(c:&ClipRef)->Option<(&'static ClipRef,usize)>{
 if !is_itu_intro(c)||!c.ends_stage{return None}
 let follow=data().itu_start_idle.as_ref()?;
 if crate::original_absolute_pose::frame_count(&follow.clip)!=Some(73){return None}
 let heel=crate::original_transition_xml::standard_node("NHeel_2")?;
 Some((follow,heel))
}
fn intro_end(c:&ClipRef)->u32{
 let duration=length(c);
 if is_itu_intro(c)&&c.ends_stage{
  duration+itu_follow_up(c).map_or(0,|(follow,_)|length(follow))
 }else if let Some((follow,_))=lynx_follow_up(c).or_else(||hermit_follow_up(c)).or_else(||june_follow_up(c)).or_else(||kibo_follow_up(c)).or_else(||nonna_follow_up(c)).or_else(||shadow_sf3_follow_up(c)).or_else(||claws_follow_up(c)).or_else(||axes_follow_up(c)).or_else(||spear_follow_up(c)).or_else(||two_handed_follow_up(c)).or_else(||katana_follow_up(c)).or_else(||hunter_claws_follow_up(c)).or_else(||swords_follow_up(c)).or_else(||batons_follow_up(c)).or_else(||tonfa_follow_up(c)).or_else(||power_fists_follow_up(c)).or_else(||glaive_follow_up(c)).or_else(||staff_follow_up(c)).or_else(||knives_follow_up(c)).or_else(||one_handed_sword_follow_up(c)).or_else(||scythe_follow_up(c)).or_else(||composite_staff_follow_up(c)).or_else(||fans_follow_up(c)).or_else(||titan_giant_sword_follow_up(c)).or_else(||knuckles_follow_up(c)){duration+length(follow)}else{duration+BLEND}
}

 // This port-side stage chain is deliberately restricted to the exact
 // replay declaration and a source-verified 67-node follow-up.
fn lynx_follow_up(c:&ClipRef)->Option<(&'static ClipRef,usize)>{
 let opening=data().lynx_replay_right.as_ref()?;
 if !std::ptr::eq(opening,c)||c.ends_stage{return None}
 let follow=data().lynx_start_idle.as_ref()?;
 if !follow.ends_stage||follow.first!=2||follow.end!=41||
    crate::original_absolute_pose::frame_count(&c.clip)!=Some(99)||
    crate::original_absolute_pose::frame_count(&follow.clip)?<follow.end{return None}
 let heel=crate::original_transition_xml::standard_node(data().lynx_idle_align_node.as_deref()?)?;
 Some((follow,heel))
}
fn lynx_authored(c:&ClipRef,age:f32)->Option<Vec<Vec3>>{
 let pos=((c.first-1) as f32+age.max(0.)/stride(c).max(1) as f32).min((c.end-1) as f32);
 let lo=pos.floor() as usize;let hi=(lo+1).min(c.end-1);
 let (_,a)=crate::original_absolute_pose::raw_frame(&c.clip,lo)?;
 let (_,b)=crate::original_absolute_pose::raw_frame(&c.clip,hi)?;
 let count=match c.clip.as_str(){"power_fists_stance"|"power_fists_stance_idle"=>209,"composite_staff_stance"|"composite_staff_stance_idle"=>75,_=>67};
 if a.len()!=count||b.len()!=count{return None}
 Some(a.iter().zip(&b).map(|(p,q)|p.lerp(*q,pos.fract())).collect())
}
fn lynx_entry_at(a:&Actor,c:&ClipRef,lib:&Library,age:f32,alpha:f32)->Option<(Frame,f32,Vec<Vec3>)>{
 let (follow,heel)=lynx_follow_up(c)?;
 standard_entry_at(a,c,follow,heel,lib,age,alpha)
}
fn standard_entry_at(a:&Actor,c:&ClipRef,follow:&ClipRef,heel:usize,lib:&Library,age:f32,alpha:f32)->Option<(Frame,f32,Vec<Vec3>)>{
 let (mut base,x)=crate::physics::render_pose(a,lib,alpha);
 let body=crate::physics::presented(a,lib,alpha);
 let last=lynx_authored(c,length(c) as f32)?;
 let (sample,origin)=if age>=length(c) as f32{
  let first=lynx_authored(follow,0.)?;
  let anchor=last[heel]-last[18];
  let origin=anchor-first[heel];
  (lynx_authored(follow,age-length(c) as f32)?,origin)
 }else{
  (lynx_authored(c,age)?,-last[18])
 };
 let pivot=sample[18];
 let root=(x+(pivot.x+origin.x)*a.facing).clamp(-crate::ragdoll::WALL,crate::ragdoll::WALL);
 let mut points=Vec::with_capacity(67);let mut world=Vec::with_capacity(67);
 for p in &sample{
  let xy=Vec2::new(p.x-pivot.x,-p.y);
  points.push(xy.to_array());
  world.push(Vec3::new(root+xy.x*a.facing,xy.y,p.z+origin.z+body[18].z));
 }
 if !world.iter().all(|p|p.is_finite()){return None}
 base.points=points;Some((base,root,world))
}
fn lynx_entry_sample(f:&Fight,i:usize,lib:&Library,alpha:f32)->Option<(Frame,f32,Vec<Vec3>)>{
 if i!=1||f.cinematic.lynx_handoff_done||!f.cinematic.lynx_replay{return None}
 let age=f.cinematic.intro_age.filter(|_|!round_visible(f)&&f.cinematic.fight_banner_age.is_none())?;
 let a=&f.actors[i];let c=selected_intro(f,i)?;
 if a.weapon_id!="WEAPON_NAMESTEALER"||!a.weapon.armed(){return None}
 lynx_entry_at(a,c,lib,age.saturating_sub(2) as f32+alpha.clamp(0.,1.)*2.,alpha)
}
fn finish_lynx_entry(f:&mut Fight,lib:&Library,age:u32){
 if f.cinematic.lynx_handoff_done||!f.cinematic.lynx_replay{return}
 let Some(c)=selected_intro(f,1) else{return};
 let Some((follow,_))=lynx_follow_up(c) else{return};
 let end=intro_end(c);
 if age<end{return}
 let a=&f.actors[1];
 let samples=lynx_entry_at(a,c,lib,end as f32-2.,1.).zip(lynx_entry_at(a,c,lib,end as f32-4.,1.));
 if let Some(((_,_,now),(_,_,prev)))=samples{
  f.cinematic.lynx_handoff_done=crate::physics::consume_lynx_intro(&mut f.actors[1],&now,&prev,&follow.clip,follow.end-1);
 }
}
fn hermit_follow_up(c:&ClipRef)->Option<(&'static ClipRef,usize)>{
 let opening=data().hermit_intro_right.as_ref()?;
 if !std::ptr::eq(opening,c)||!c.ends_stage||c.first!=5||c.end!=40{return None}
 let follow=data().hermit_start_idle.as_ref()?;
 if !follow.ends_stage||follow.first!=4||follow.end!=44||
    crate::original_absolute_pose::frame_count(&c.clip)!=Some(40)||
    crate::original_absolute_pose::frame_count(&follow.clip)!=Some(44){return None}
 Some((follow,crate::original_transition_xml::standard_node("NHeel_2")?))
}
fn hermit_entry_sample(f:&Fight,i:usize,lib:&Library,alpha:f32)->Option<(Frame,f32,Vec<Vec3>)>{
 if i!=1||f.cinematic.hermit_handoff_done{return None}
 let age=f.cinematic.intro_age.filter(|_|!round_visible(f)&&f.cinematic.fight_banner_age.is_none())?;
 let a=&f.actors[i];let c=selected_intro(f,i)?;
 let (follow,heel)=hermit_follow_up(c)?;
 standard_entry_at(a,c,follow,heel,lib,age.saturating_sub(2) as f32+alpha.clamp(0.,1.)*2.,alpha)
}
fn finish_hermit_entry(f:&mut Fight,lib:&Library,age:u32){
 if f.cinematic.hermit_handoff_done{return}
 let Some(c)=selected_intro(f,1) else{return};
 let Some((follow,heel))=hermit_follow_up(c) else{return};
 let end=intro_end(c);
 if age<end{return}
 let a=&f.actors[1];
 let samples=standard_entry_at(a,c,follow,heel,lib,end as f32-2.,1.)
  .zip(standard_entry_at(a,c,follow,heel,lib,end as f32-4.,1.));
 if let Some(((_,_,now),(_,_,prev)))=samples{
  f.cinematic.hermit_handoff_done=crate::physics::consume_hermit_intro(&mut f.actors[1],&now,&prev,&follow.clip,follow.end-1);
 }
}
fn june_follow_up(c:&ClipRef)->Option<(&'static ClipRef,usize)>{
 let opening=data().june_intro_right.as_ref()?;
 if !std::ptr::eq(opening,c)||!c.ends_stage||c.first!=5||c.end!=118||data().june_open_shift_x!=Some(-180.){return None}
 let follow=data().june_start_idle.as_ref()?;
 if !follow.ends_stage||follow.first!=3||follow.end<3||
    crate::original_absolute_pose::frame_count(&c.clip)!=Some(c.end)||
    crate::original_absolute_pose::frame_count(&follow.clip)!=Some(follow.end){return None}
 Some((follow,crate::original_transition_xml::standard_node("NHeel_2")?))
}
/// Source-defined opening heel alignment with ShiftX=-180 in actor-local
/// coordinates, followed by the unshifted idle seam. The Y axis is not aligned.
fn june_entry_at(a:&Actor,c:&ClipRef,lib:&Library,age:f32,alpha:f32)->Option<(Frame,f32,Vec<Vec3>)>{
 let (follow,heel)=june_follow_up(c)?;
 aligned_right_entry_at(a,c,follow,heel,heel,data().june_open_shift_x?,lib,age,alpha)
}
fn aligned_right_entry_at(a:&Actor,c:&ClipRef,follow:&ClipRef,opening_heel:usize,heel:usize,shift_x:f32,lib:&Library,age:f32,alpha:f32)->Option<(Frame,f32,Vec<Vec3>)>{
 let (mut base,x)=crate::physics::render_pose(a,lib,alpha);
 let body=crate::physics::presented(a,lib,alpha);
 let first=lynx_authored(c,0.)?;
 let mut origin=Vec3::new(shift_x,0.,0.)-first[opening_heel];
 origin.y=0.;
 let (sample,origin)=if age>=length(c) as f32{
  let last=lynx_authored(c,length(c) as f32)?;
  let next=lynx_authored(follow,0.)?;
  let mut aligned=last[heel]+origin-next[heel];aligned.y=0.;
  (lynx_authored(follow,age-length(c) as f32)?,aligned)
 }else{(lynx_authored(c,age)?,origin)};
 let pivot=sample[18];
 let root=(x+(pivot.x+origin.x)*a.facing).clamp(-crate::ragdoll::WALL,crate::ragdoll::WALL);
 let mut points=Vec::with_capacity(67);let mut world=Vec::with_capacity(67);
 for p in &sample{
  let xy=Vec2::new(p.x-pivot.x,-p.y);
  points.push(xy.to_array());
  world.push(Vec3::new(root+xy.x*a.facing,xy.y,p.z+origin.z+body[18].z));
 }
 if !world.iter().all(|p|p.is_finite()){return None}
 base.points=points;Some((base,root,world))
}
fn june_entry_sample(f:&Fight,i:usize,lib:&Library,alpha:f32)->Option<(Frame,f32,Vec<Vec3>)>{
 if i!=1||f.cinematic.june_handoff_done||!f.cinematic.june_replay{return None}
 let age=f.cinematic.intro_age.filter(|_|!round_visible(f)&&f.cinematic.fight_banner_age.is_none())?;
 let a=&f.actors[i];let c=selected_intro(f,i)?;
 if a.weapon_id!="WEAPON_JUNE"||!a.weapon.armed(){return None}
 june_entry_at(a,c,lib,age.saturating_sub(2) as f32+alpha.clamp(0.,1.)*2.,alpha)
}
fn finish_june_entry(f:&mut Fight,lib:&Library,age:u32){
 if f.cinematic.june_handoff_done||!f.cinematic.june_replay{return}
 let Some(c)=selected_intro(f,1) else{return};
 let Some((follow,_))=june_follow_up(c) else{return};
 let end=intro_end(c);
 if age<end{return}
 let a=&f.actors[1];
 let samples=june_entry_at(a,c,lib,end as f32-2.,1.).zip(june_entry_at(a,c,lib,end as f32-4.,1.));
 if let Some(((_,_,now),(_,_,prev)))=samples{
  f.cinematic.june_handoff_done=crate::physics::consume_june_intro(&mut f.actors[1],&now,&prev,&follow.clip,follow.end-1);
 }
}
fn kibo_follow_up(c:&ClipRef)->Option<(&'static ClipRef,usize)>{
 let opening=data().kibo_intro_right.as_ref()?;
 if !std::ptr::eq(opening,c)||!c.ends_stage||c.first!=5||c.end<5||
    c.clip!="katana_stance"||crate::original_absolute_pose::frame_count(&c.clip)!=Some(c.end){return None}
 let follow=data().kibo_start_idle.as_ref()?;
 if !follow.ends_stage||follow.first!=3||follow.end!=40||follow.clip!="katana_stance_idle"||
    crate::original_absolute_pose::frame_count(&follow.clip)?<follow.end{return None}
 Some((follow,crate::original_transition_xml::standard_node("NHeel_2")?))
}
fn kibo_entry_at(a:&Actor,c:&ClipRef,lib:&Library,age:f32,alpha:f32)->Option<(Frame,f32,Vec<Vec3>)>{
 let (follow,heel)=kibo_follow_up(c)?;
 aligned_right_entry_at(a,c,follow,heel,heel,0.,lib,age,alpha)
}
fn kibo_entry_sample(f:&Fight,i:usize,lib:&Library,alpha:f32)->Option<(Frame,f32,Vec<Vec3>)>{
 if i!=1||f.cinematic.kibo_handoff_done||!f.cinematic.kibo_replay{return None}
 let age=f.cinematic.intro_age.filter(|_|!round_visible(f)&&f.cinematic.fight_banner_age.is_none())?;
 let a=&f.actors[i];let c=selected_intro(f,i)?;
 if a.weapon_id!="WEAPON_BURNING_PROMISES_ABILITY"||!a.weapon.armed(){return None}
 kibo_entry_at(a,c,lib,age.saturating_sub(2) as f32+alpha.clamp(0.,1.)*2.,alpha)
}
fn finish_kibo_entry(f:&mut Fight,lib:&Library,age:u32){
 if f.cinematic.kibo_handoff_done||!f.cinematic.kibo_replay{return}
 let Some(c)=selected_intro(f,1) else{return};
 let Some((follow,_))=kibo_follow_up(c) else{return};
 let end=intro_end(c);
 if age<end{return}
 let a=&f.actors[1];
 let samples=kibo_entry_at(a,c,lib,end as f32-2.,1.).zip(kibo_entry_at(a,c,lib,end as f32-4.,1.));
 if let Some(((_,_,now),(_,_,prev)))=samples{
  f.cinematic.kibo_handoff_done=crate::physics::consume_kibo_intro(&mut f.actors[1],&now,&prev,&follow.clip,follow.end-1);
 }
}
fn nonna_follow_up(c:&ClipRef)->Option<(&'static ClipRef,usize)>{
 let opening=data().nonna_intro_right.as_ref()?;
 if !std::ptr::eq(opening,c)||!c.ends_stage||c.first!=2||c.mid!=1||c.end<2||
    c.clip!="nonna_start"||crate::original_absolute_pose::frame_count(&c.clip)!=Some(c.end){return None}
 let follow=data().nonna_start_idle.as_ref()?;
 if !follow.ends_stage||follow.first!=2||follow.mid!=1||follow.end<2||follow.clip!="nonna_idle"||
    crate::original_absolute_pose::frame_count(&follow.clip)!=Some(follow.end){return None}
 Some((follow,crate::original_transition_xml::standard_node("NHeel_2")?))
}
fn nonna_entry_at(a:&Actor,c:&ClipRef,lib:&Library,age:f32,alpha:f32)->Option<(Frame,f32,Vec<Vec3>)>{
 let (follow,heel)=nonna_follow_up(c)?;
 let opening_heel=crate::original_transition_xml::standard_node("NHeel_1")?;
 aligned_right_entry_at(a,c,follow,opening_heel,heel,-50.,lib,age,alpha)
}
fn nonna_entry_sample(f:&Fight,i:usize,lib:&Library,alpha:f32)->Option<(Frame,f32,Vec<Vec3>)>{
 if i!=1||f.cinematic.nonna_handoff_done||!f.cinematic.nonna_replay{return None}
 let age=f.cinematic.intro_age.filter(|_|!round_visible(f)&&f.cinematic.fight_banner_age.is_none())?;
 let a=&f.actors[i];let c=selected_intro(f,i)?;
 if a.weapon_id!="WEAPON_NONNA"||!a.weapon.armed(){return None}
 nonna_entry_at(a,c,lib,age.saturating_sub(2) as f32+alpha.clamp(0.,1.)*2.,alpha)
}
fn finish_nonna_entry(f:&mut Fight,lib:&Library,age:u32){
 if f.cinematic.nonna_handoff_done||!f.cinematic.nonna_replay{return}
 let Some(c)=selected_intro(f,1) else{return};
 let Some((follow,_))=nonna_follow_up(c) else{return};
 let end=intro_end(c);
 if age<end{return}
 let a=&f.actors[1];
 let samples=nonna_entry_at(a,c,lib,end as f32-2.,1.).zip(nonna_entry_at(a,c,lib,end as f32-4.,1.));
 if let Some(((_,_,now),(_,_,prev)))=samples{
  f.cinematic.nonna_handoff_done=crate::physics::consume_nonna_intro(&mut f.actors[1],&now,&prev,&follow.clip,follow.end-1);
 }
}
fn shadow_sf3_follow_up(c:&ClipRef)->Option<(&'static ClipRef,usize)>{
 let opening=data().shadow_sf3_intro_right.as_ref()?;
 if !std::ptr::eq(opening,c)||!c.ends_stage||c.first!=3||c.mid!=1||c.end<3||
    c.clip!="shadow_real_start"||crate::original_absolute_pose::frame_count(&c.clip)!=Some(c.end){return None}
 let follow=data().shadow_sf3_start_idle.as_ref()?;
 if !follow.ends_stage||follow.first!=3||follow.mid!=6||follow.end<3||follow.clip!="real_startid"||
    crate::original_absolute_pose::frame_count(&follow.clip)!=Some(follow.end){return None}
 Some((follow,crate::original_transition_xml::standard_node("NHeel_2")?))
}
fn shadow_sf3_entry_at(a:&Actor,c:&ClipRef,lib:&Library,age:f32,alpha:f32)->Option<(Frame,f32,Vec<Vec3>)>{
 let (follow,heel)=shadow_sf3_follow_up(c)?;
 aligned_right_entry_at(a,c,follow,heel,heel,-30.,lib,age,alpha)
}
fn shadow_sf3_entry_sample(f:&Fight,i:usize,lib:&Library,alpha:f32)->Option<(Frame,f32,Vec<Vec3>)>{
 if i!=1||f.cinematic.shadow_sf3_handoff_done||!f.cinematic.shadow_sf3_replay{return None}
 let age=f.cinematic.intro_age.filter(|_|!round_visible(f)&&f.cinematic.fight_banner_age.is_none())?;
 let a=&f.actors[i];let c=selected_intro(f,i)?;
 if a.weapon_id!="WEAPON_SHADOW_SF3"||!a.weapon.armed(){return None}
 shadow_sf3_entry_at(a,c,lib,age.saturating_sub(2) as f32+alpha.clamp(0.,1.)*2.,alpha)
}
fn finish_shadow_sf3_entry(f:&mut Fight,lib:&Library,age:u32){
 if f.cinematic.shadow_sf3_handoff_done||!f.cinematic.shadow_sf3_replay{return}
 let Some(c)=selected_intro(f,1) else{return};
 let Some((follow,_))=shadow_sf3_follow_up(c) else{return};
 let end=intro_end(c);
 if age<end{return}
 let a=&f.actors[1];
 let samples=shadow_sf3_entry_at(a,c,lib,end as f32-2.,1.).zip(shadow_sf3_entry_at(a,c,lib,end as f32-4.,1.));
 if let Some(((_,_,now),(_,_,prev)))=samples{
  f.cinematic.shadow_sf3_handoff_done=crate::physics::consume_shadow_sf3_intro(&mut f.actors[1],&now,&prev,&follow.clip,follow.end-1);
 }
}
/// Exact, source-indexed attached effect cues. Ordinals remain independent
/// so repeated names on two arms are never coalesced by the frame renderer.
#[derive(Deserialize)]
pub(crate) struct JuneEntryEffect{
 pub(crate) ordinal:usize,pub(crate) raw_frame:usize,
 root:usize,tip:usize,#[serde(default)] macro_weights:Vec<(usize,f32)>,pub(crate) sequence:String,pub(crate) scale:[f32;2],
 pub(crate) rate:f32,pub(crate) angle:f32,pub(crate) looped:bool,pub(crate) background:bool,
}
/// Sample the same physical pose and stage clock that the body renderer
/// uses. Intro-local elapsed time does not advance the battle clock.
pub(crate) fn june_entry_effect_draws(f:&Fight,lib:&Library,alpha:f32)->Vec<(&'static JuneEntryEffect,Vec2,f32,f32)>{
 let Some(c)=selected_intro(f,1) else{return Vec::new()};
 if june_follow_up(c).is_none()||f.actors[1].weapon_id!="WEAPON_JUNE"||!f.cinematic.june_replay{return Vec::new()}
 if !f.actors[1].weapon.armed()||round_visible(f)||f.cinematic.intro_selection.is_none(){return Vec::new()}
 let fraction=alpha.clamp(0.,1.)*2.;
 // Until the physical handoff, use exactly the rendered entry pose.
 // Afterwards use the live owner pose and keep the same clock origin.
 let (world,clock)=if !f.cinematic.june_handoff_done{
  let Some(age)=f.cinematic.intro_age else{return Vec::new()};
  let Some((_,_,world))=june_entry_sample(f,1,lib,alpha) else{return Vec::new()};
  (world,age.saturating_sub(2) as f32+fraction)
 }else{
  if !data().june_entry_persistent{return Vec::new()}
  let a=&f.actors[1];
  let world=crate::physics::presented(a,lib,alpha).to_vec();
  let end=(0..2).filter_map(|i|selected_intro(f,i).map(intro_end)).max().unwrap_or(0);
  let clock=if let Some(age)=f.cinematic.fight_banner_age{
   end as f32+age as f32*2.+fraction
  }else if let Some(age)=f.cinematic.intro_age{
   age.saturating_sub(2) as f32+fraction
  }else{
   end as f32+if f.start_banner{0.}else{crate::prefight::FIGHT_TICKS as f32*2.}
      +f.physics_ticks.saturating_sub(2) as f32+fraction
  };
  (world,clock)
 };
 static BASIS:OnceLock<Option<[f32;3]>>=OnceLock::new();
 let Some([bx,by,factor])=*BASIS.get_or_init(||serde_json::from_str(include_str!("../assets/data/shop_attachment_basis.json")).expect("original attachment basis")) else{return Vec::new()};
 if ![bx,by,factor].iter().all(|v|v.is_finite()){return Vec::new()}
 let mut out=Vec::new();
 for cue in &data().june_entry_effects{
  let born=(cue.raw_frame as f32-(c.first-1) as f32)*stride(c) as f32;
  if clock<born{continue}
  let (at,rotation)=if !cue.macro_weights.is_empty(){
   let point=cue.macro_weights.iter().try_fold(Vec3::ZERO,|sum,(index,weight)|
      world.get(*index).map(|p|sum+*p * *weight));
   let Some(point)=point else{continue};
   (point.truncate(),cue.angle.to_radians())
  }else{
   let (Some(root),Some(tip))=(world.get(cue.root),world.get(cue.tip)) else{continue};
   let root=root.truncate();let delta=tip.truncate()-root;let theta=delta.y.atan2(delta.x);
   let length=delta.length();let (sin,cos)=theta.sin_cos();
   (root+Vec2::new(length*(bx*cos-by*sin),length*(bx*sin+by*cos)),(theta*factor+cue.angle).to_radians())
  };
  if at.is_finite()&&rotation.is_finite(){
   out.push((cue,at,rotation,(clock-born)/120.));
  }
 }
 out.sort_by_key(|(cue,_,_,_)|cue.ordinal);
 out
}
#[cfg(test)]
#[test]
fn june_entry_effect_ordinals_remain_distinct(){
 let cues=&data().june_entry_effects;
 if cues.is_empty(){return}
 assert_eq!(cues.iter().filter(|cue|cue.macro_weights.is_empty()).count(),8);
 let mut ordinals:Vec<_>=cues.iter().map(|cue|cue.ordinal).collect();ordinals.sort_unstable();ordinals.dedup();
 assert_eq!(ordinals.len(),cues.len());
 for glow in cues.iter().filter(|cue|!cue.macro_weights.is_empty()){
  assert_eq!(glow.raw_frame,2);assert_eq!(glow.sequence,"mgc_glow");assert_eq!(glow.macro_weights.len(),4);
  assert!((glow.macro_weights.iter().map(|(_,w)|w).sum::<f32>()-1.).abs()<1e-6);
 }
 for frame in [30,40,50,60]{
  let pair:Vec<_>=cues.iter().filter(|cue|cue.raw_frame==frame).collect();
  assert_eq!(pair.len(),2);assert_ne!(pair[0].root,pair[1].root);assert_ne!(pair[0].tip,pair[1].tip);
  assert!(pair.iter().all(|cue|cue.sequence=="mgc_effect_purple_acid"&&cue.scale==[0.5,0.5]&&cue.rate==2.&&cue.looped));
 }
}
fn claws_follow_up(c:&ClipRef)->Option<(&'static ClipRef,usize)>{
 let opening=data().claws_intro_right.as_ref()?;
 if !std::ptr::eq(opening,c)||!c.ends_stage||c.first!=5||c.mid!=2||c.end<5||
    c.clip!="claws_stance"||crate::original_absolute_pose::frame_count(&c.clip)!=Some(c.end){return None}
 let follow=data().claws_start_idle.as_ref()?;
 if !follow.ends_stage||follow.first!=4||follow.mid!=2||follow.end!=48||follow.clip!="claws_stance_idle"||
    crate::original_absolute_pose::frame_count(&follow.clip)?<follow.end{return None}
 Some((follow,crate::original_transition_xml::standard_node("NHeel_2")?))
}
fn claws_entry_at(a:&Actor,c:&ClipRef,lib:&Library,age:f32,alpha:f32)->Option<(Frame,f32,Vec<Vec3>)>{
 let (follow,heel)=claws_follow_up(c)?;
 aligned_right_entry_at(a,c,follow,heel,heel,-20.,lib,age,alpha)
}
fn claws_entry_sample(f:&Fight,i:usize,lib:&Library,alpha:f32)->Option<(Frame,f32,Vec<Vec3>)>{
 if i!=1||f.cinematic.claws_handoff_done{return None}
 let age=f.cinematic.intro_age.filter(|_|!round_visible(f)&&f.cinematic.fight_banner_age.is_none())?;
 claws_entry_at(&f.actors[i],selected_intro(f,i)?,lib,age.saturating_sub(2) as f32+alpha.clamp(0.,1.)*2.,alpha)
}
fn finish_claws_entry(f:&mut Fight,lib:&Library,age:u32){
 if f.cinematic.claws_handoff_done{return}
 let Some(c)=selected_intro(f,1) else{return};
 let Some((follow,_))=claws_follow_up(c) else{return};
 let end=intro_end(c);
 if age<end{return}
 let a=&f.actors[1];
 let samples=claws_entry_at(a,c,lib,end as f32-2.,1.).zip(claws_entry_at(a,c,lib,end as f32-4.,1.));
 if let Some(((_,_,now),(_,_,prev)))=samples{
  f.cinematic.claws_handoff_done=crate::physics::consume_claws_intro(&mut f.actors[1],&now,&prev,&follow.clip,follow.end-1);
 }
}
fn axes_follow_up(c:&ClipRef)->Option<(&'static ClipRef,usize)>{
 let opening=data().axes_intro_right.as_ref()?;
 if !std::ptr::eq(opening,c)||!c.ends_stage||c.first!=5||c.mid!=2||c.end<5||
    c.clip!="axe_stance"||crate::original_absolute_pose::frame_count(&c.clip)!=Some(c.end){return None}
 let follow=data().axes_start_idle.as_ref()?;
 if !follow.ends_stage||follow.first!=3||follow.mid!=2||follow.end!=42||follow.clip!="axe_stance_idle"||
    crate::original_absolute_pose::frame_count(&follow.clip)?<follow.end{return None}
 Some((follow,crate::original_transition_xml::standard_node(data().axes_idle_heel.as_deref()?)?))
}
fn axes_entry_at(a:&Actor,c:&ClipRef,lib:&Library,age:f32,alpha:f32)->Option<(Frame,f32,Vec<Vec3>)>{
 let (follow,heel)=axes_follow_up(c)?;
 let opening_heel=crate::original_transition_xml::standard_node(data().axes_open_heel.as_deref()?)?;
 let shift=data().axes_open_shift_x.filter(|v|v.is_finite())?;
 aligned_right_entry_at(a,c,follow,opening_heel,heel,shift,lib,age,alpha)
}
fn axes_entry_sample(f:&Fight,i:usize,lib:&Library,alpha:f32)->Option<(Frame,f32,Vec<Vec3>)>{
 if i!=1||f.cinematic.axes_handoff_done{return None}
 let age=f.cinematic.intro_age.filter(|_|!round_visible(f)&&f.cinematic.fight_banner_age.is_none())?;
 axes_entry_at(&f.actors[i],selected_intro(f,i)?,lib,age.saturating_sub(2) as f32+alpha.clamp(0.,1.)*2.,alpha)
}
fn finish_axes_entry(f:&mut Fight,lib:&Library,age:u32){
 if f.cinematic.axes_handoff_done{return}
 let Some(c)=selected_intro(f,1) else{return};
 let Some((follow,_))=axes_follow_up(c) else{return};
 let end=intro_end(c);
 if age<end{return}
 let a=&f.actors[1];
 let samples=axes_entry_at(a,c,lib,end as f32-2.,1.).zip(axes_entry_at(a,c,lib,end as f32-4.,1.));
 if let Some(((_,_,now),(_,_,prev)))=samples{
  f.cinematic.axes_handoff_done=crate::physics::consume_axes_intro(&mut f.actors[1],&now,&prev,&follow.clip,follow.end-1);
 }
}
fn spear_follow_up(c:&ClipRef)->Option<(&'static ClipRef,usize)>{
 let opening=data().spear_intro_right.as_ref()?;
 if !std::ptr::eq(opening,c)||!c.ends_stage||c.first!=5||c.mid!=2||c.end<5||
    c.clip!="spear_stance"||crate::original_absolute_pose::frame_count(&c.clip)!=Some(c.end){return None}
 let follow=data().spear_start_idle.as_ref()?;
 if !follow.ends_stage||follow.first!=3||follow.mid!=2||follow.end!=42||follow.clip!="spear_stance_idle"||
    crate::original_absolute_pose::frame_count(&follow.clip)?<follow.end{return None}
 Some((follow,crate::original_transition_xml::standard_node(data().spear_idle_heel.as_deref()?)?))
}
fn spear_entry_at(a:&Actor,c:&ClipRef,lib:&Library,age:f32,alpha:f32)->Option<(Frame,f32,Vec<Vec3>)>{
 let (follow,heel)=spear_follow_up(c)?;
 let opening_heel=crate::original_transition_xml::standard_node(data().spear_open_heel.as_deref()?)?;
 let shift=data().spear_open_shift_x.filter(|v|v.is_finite())?;
 aligned_right_entry_at(a,c,follow,opening_heel,heel,shift,lib,age,alpha)
}
fn spear_entry_sample(f:&Fight,i:usize,lib:&Library,alpha:f32)->Option<(Frame,f32,Vec<Vec3>)>{
 if i!=1||f.cinematic.spear_handoff_done{return None}
 let age=f.cinematic.intro_age.filter(|_|!round_visible(f)&&f.cinematic.fight_banner_age.is_none())?;
 spear_entry_at(&f.actors[i],selected_intro(f,i)?,lib,age.saturating_sub(2) as f32+alpha.clamp(0.,1.)*2.,alpha)
}
fn finish_spear_entry(f:&mut Fight,lib:&Library,age:u32){
 if f.cinematic.spear_handoff_done{return}
 let Some(c)=selected_intro(f,1) else{return};
 let Some((follow,_))=spear_follow_up(c) else{return};
 let end=intro_end(c);
 if age<end{return}
 let a=&f.actors[1];
 let samples=spear_entry_at(a,c,lib,end as f32-2.,1.).zip(spear_entry_at(a,c,lib,end as f32-4.,1.));
 if let Some(((_,_,now),(_,_,prev)))=samples{
  f.cinematic.spear_handoff_done=crate::physics::consume_spear_intro(&mut f.actors[1],&now,&prev,&follow.clip,follow.end-1);
 }
}
fn two_handed_follow_up(c:&ClipRef)->Option<(&'static ClipRef,usize)>{
 let opening=data().two_handed_intro_right.as_ref()?;
 if !std::ptr::eq(opening,c)||!c.ends_stage||c.first!=5||c.mid!=2||c.end<5||
    c.clip!="two_hand_stance"||crate::original_absolute_pose::frame_count(&c.clip)!=Some(c.end){return None}
 let follow=data().two_handed_start_idle.as_ref()?;
 if !follow.ends_stage||follow.first!=3||follow.mid!=2||follow.end!=50||follow.clip!="two_hand_stance_idle"||
    crate::original_absolute_pose::frame_count(&follow.clip)?<follow.end{return None}
 Some((follow,crate::original_transition_xml::standard_node(data().two_handed_idle_heel.as_deref()?)?))
}
fn two_handed_entry_at(a:&Actor,c:&ClipRef,lib:&Library,age:f32,alpha:f32)->Option<(Frame,f32,Vec<Vec3>)>{
 let (follow,heel)=two_handed_follow_up(c)?;
 let opening_heel=crate::original_transition_xml::standard_node(data().two_handed_open_heel.as_deref()?)?;
 let shift=data().two_handed_open_shift_x.filter(|v|v.is_finite())?;
 aligned_right_entry_at(a,c,follow,opening_heel,heel,shift,lib,age,alpha)
}
fn two_handed_entry_sample(f:&Fight,i:usize,lib:&Library,alpha:f32)->Option<(Frame,f32,Vec<Vec3>)>{
 if i!=1||f.cinematic.two_handed_handoff_done{return None}
 let age=f.cinematic.intro_age.filter(|_|!round_visible(f)&&f.cinematic.fight_banner_age.is_none())?;
 two_handed_entry_at(&f.actors[i],selected_intro(f,i)?,lib,age.saturating_sub(2) as f32+alpha.clamp(0.,1.)*2.,alpha)
}
fn finish_two_handed_entry(f:&mut Fight,lib:&Library,age:u32){
 if f.cinematic.two_handed_handoff_done{return}
 let Some(c)=selected_intro(f,1) else{return};
 let Some((follow,_))=two_handed_follow_up(c) else{return};
 let end=intro_end(c);
 if age<end{return}
 let a=&f.actors[1];
 let samples=two_handed_entry_at(a,c,lib,end as f32-2.,1.).zip(two_handed_entry_at(a,c,lib,end as f32-4.,1.));
 if let Some(((_,_,now),(_,_,prev)))=samples{
  f.cinematic.two_handed_handoff_done=crate::physics::consume_two_handed_intro(&mut f.actors[1],&now,&prev,&follow.clip,follow.end-1);
 }
}
fn katana_follow_up(c:&ClipRef)->Option<(&'static ClipRef,usize)>{
 let opening=data().katana_intro_right.as_ref()?;
 if !std::ptr::eq(opening,c)||!c.ends_stage||c.first!=5||c.mid!=2||c.end<5||
    c.clip!="katana_stance"||crate::original_absolute_pose::frame_count(&c.clip)!=Some(c.end){return None}
 let follow=data().katana_start_idle.as_ref()?;
 if !follow.ends_stage||follow.first!=3||follow.mid!=2||follow.end!=40||follow.clip!="katana_stance_idle"||
    crate::original_absolute_pose::frame_count(&follow.clip)?<follow.end{return None}
 Some((follow,crate::original_transition_xml::standard_node(data().katana_idle_heel.as_deref()?)?))
}
fn katana_entry_at(a:&Actor,c:&ClipRef,lib:&Library,age:f32,alpha:f32)->Option<(Frame,f32,Vec<Vec3>)>{
 let (follow,heel)=katana_follow_up(c)?;
 let opening_heel=crate::original_transition_xml::standard_node(data().katana_open_heel.as_deref()?)?;
 let shift=data().katana_open_shift_x.filter(|v|v.is_finite())?;
 aligned_right_entry_at(a,c,follow,opening_heel,heel,shift,lib,age,alpha)
}
fn katana_entry_sample(f:&Fight,i:usize,lib:&Library,alpha:f32)->Option<(Frame,f32,Vec<Vec3>)>{
 if i!=1||f.cinematic.katana_handoff_done{return None}
 let age=f.cinematic.intro_age.filter(|_|!round_visible(f)&&f.cinematic.fight_banner_age.is_none())?;
 katana_entry_at(&f.actors[i],selected_intro(f,i)?,lib,age.saturating_sub(2) as f32+alpha.clamp(0.,1.)*2.,alpha)
}
fn finish_katana_entry(f:&mut Fight,lib:&Library,age:u32){
 if f.cinematic.katana_handoff_done{return}
 let Some(c)=selected_intro(f,1) else{return};
 let Some((follow,_))=katana_follow_up(c) else{return};
 let end=intro_end(c);
 if age<end{return}
 let a=&f.actors[1];
 let samples=katana_entry_at(a,c,lib,end as f32-2.,1.).zip(katana_entry_at(a,c,lib,end as f32-4.,1.));
 if let Some(((_,_,now),(_,_,prev)))=samples{
  f.cinematic.katana_handoff_done=crate::physics::consume_katana_intro(&mut f.actors[1],&now,&prev,&follow.clip,follow.end-1);
 }
}
fn hunter_claws_follow_up(c:&ClipRef)->Option<(&'static ClipRef,usize)>{
 let opening=data().hunter_claws_intro_right.as_ref()?;
 if !std::ptr::eq(opening,c)||!c.ends_stage||c.first!=5||c.mid!=2||c.end<5||
    c.clip!="claws_stance"||crate::original_absolute_pose::frame_count(&c.clip)!=Some(c.end){return None}
 let follow=data().hunter_claws_start_idle.as_ref()?;
 if !follow.ends_stage||follow.first!=4||follow.mid!=2||follow.end!=48||follow.clip!="claws_stance_idle"||
    crate::original_absolute_pose::frame_count(&follow.clip)?<follow.end{return None}
 Some((follow,crate::original_transition_xml::standard_node(data().hunter_claws_idle_heel.as_deref()?)?))
}
fn hunter_claws_entry_at(a:&Actor,c:&ClipRef,lib:&Library,age:f32,alpha:f32)->Option<(Frame,f32,Vec<Vec3>)>{
 let (follow,heel)=hunter_claws_follow_up(c)?;
 let opening_heel=crate::original_transition_xml::standard_node(data().hunter_claws_open_heel.as_deref()?)?;
 let shift=data().hunter_claws_open_shift_x.filter(|v|v.is_finite())?;
 aligned_right_entry_at(a,c,follow,opening_heel,heel,shift,lib,age,alpha)
}
fn hunter_claws_entry_sample(f:&Fight,i:usize,lib:&Library,alpha:f32)->Option<(Frame,f32,Vec<Vec3>)>{
 if i!=1||f.cinematic.hunter_claws_handoff_done{return None}
 let age=f.cinematic.intro_age.filter(|_|!round_visible(f)&&f.cinematic.fight_banner_age.is_none())?;
 hunter_claws_entry_at(&f.actors[i],selected_intro(f,i)?,lib,age.saturating_sub(2) as f32+alpha.clamp(0.,1.)*2.,alpha)
}
fn finish_hunter_claws_entry(f:&mut Fight,lib:&Library,age:u32){
 if f.cinematic.hunter_claws_handoff_done{return}
 let Some(c)=selected_intro(f,1) else{return};
 let Some((follow,_))=hunter_claws_follow_up(c) else{return};
 let end=intro_end(c);
 if age<end{return}
 let a=&f.actors[1];
 let samples=hunter_claws_entry_at(a,c,lib,end as f32-2.,1.).zip(hunter_claws_entry_at(a,c,lib,end as f32-4.,1.));
 if let Some(((_,_,now),(_,_,prev)))=samples{
  f.cinematic.hunter_claws_handoff_done=crate::physics::consume_hunter_claws_intro(&mut f.actors[1],&now,&prev,&follow.clip,follow.end-1);
 }
}
fn swords_follow_up(c:&ClipRef)->Option<(&'static ClipRef,usize)>{
 let opening=data().swords_intro_right.as_ref()?;
 if !std::ptr::eq(opening,c)||!c.ends_stage||c.first!=5||c.mid!=2||c.end<5||
    c.clip!="stance_weapon_1"||crate::original_absolute_pose::frame_count(&c.clip)!=Some(c.end){return None}
 let follow=data().swords_start_idle.as_ref()?;
 if !follow.ends_stage||follow.first!=3||follow.mid!=2||follow.end<3||follow.clip!="swords_stance_idle"||
    crate::original_absolute_pose::frame_count(&follow.clip)!=Some(follow.end){return None}
 Some((follow,crate::original_transition_xml::standard_node(data().swords_idle_heel.as_deref()?)?))
}
fn swords_entry_at(a:&Actor,c:&ClipRef,lib:&Library,age:f32,alpha:f32)->Option<(Frame,f32,Vec<Vec3>)>{
 let (follow,heel)=swords_follow_up(c)?;
 let opening_heel=crate::original_transition_xml::standard_node(data().swords_open_heel.as_deref()?)?;
 let shift=data().swords_open_shift_x.filter(|v|v.is_finite())?;
 aligned_right_entry_at(a,c,follow,opening_heel,heel,shift,lib,age,alpha)
}
fn swords_entry_sample(f:&Fight,i:usize,lib:&Library,alpha:f32)->Option<(Frame,f32,Vec<Vec3>)>{
 if i!=1||f.cinematic.swords_handoff_done{return None}
 let age=f.cinematic.intro_age.filter(|_|!round_visible(f)&&f.cinematic.fight_banner_age.is_none())?;
 swords_entry_at(&f.actors[i],selected_intro(f,i)?,lib,age.saturating_sub(2) as f32+alpha.clamp(0.,1.)*2.,alpha)
}
fn finish_swords_entry(f:&mut Fight,lib:&Library,age:u32){
 if f.cinematic.swords_handoff_done{return}
 let Some(c)=selected_intro(f,1) else{return};
 let Some((follow,_))=swords_follow_up(c) else{return};
 let end=intro_end(c);
 if age<end{return}
 let a=&f.actors[1];
 let samples=swords_entry_at(a,c,lib,end as f32-2.,1.).zip(swords_entry_at(a,c,lib,end as f32-4.,1.));
 if let Some(((_,_,now),(_,_,prev)))=samples{
  f.cinematic.swords_handoff_done=crate::physics::consume_swords_intro(&mut f.actors[1],&now,&prev,&follow.clip,follow.end-1);
 }
}
fn batons_follow_up(c:&ClipRef)->Option<(&'static ClipRef,usize)>{
 let opening=data().batons_intro_right.as_ref()?;
 if !std::ptr::eq(opening,c)||!c.ends_stage||c.first!=5||c.mid!=2||c.end<5||
    c.clip!="stance_weapon_1"||crate::original_absolute_pose::frame_count(&c.clip)!=Some(c.end){return None}
 let follow=data().batons_start_idle.as_ref()?;
 if !follow.ends_stage||follow.first!=3||follow.mid!=2||follow.end<3||follow.clip!="sticks_stance_idle"||
    crate::original_absolute_pose::frame_count(&follow.clip)!=Some(follow.end){return None}
 Some((follow,crate::original_transition_xml::standard_node(data().batons_idle_heel.as_deref()?)?))
}
fn batons_entry_at(a:&Actor,c:&ClipRef,lib:&Library,age:f32,alpha:f32)->Option<(Frame,f32,Vec<Vec3>)>{
 let (follow,heel)=batons_follow_up(c)?;
 let opening_heel=crate::original_transition_xml::standard_node(data().batons_open_heel.as_deref()?)?;
 let shift=data().batons_open_shift_x.filter(|v|v.is_finite())?;
 aligned_right_entry_at(a,c,follow,opening_heel,heel,shift,lib,age,alpha)
}
fn batons_entry_sample(f:&Fight,i:usize,lib:&Library,alpha:f32)->Option<(Frame,f32,Vec<Vec3>)>{
 if i!=1||f.cinematic.batons_handoff_done{return None}
 let age=f.cinematic.intro_age.filter(|_|!round_visible(f)&&f.cinematic.fight_banner_age.is_none())?;
 batons_entry_at(&f.actors[i],selected_intro(f,i)?,lib,age.saturating_sub(2) as f32+alpha.clamp(0.,1.)*2.,alpha)
}
fn finish_batons_entry(f:&mut Fight,lib:&Library,age:u32){
 if f.cinematic.batons_handoff_done{return}
 let Some(c)=selected_intro(f,1) else{return};
 let Some((follow,_))=batons_follow_up(c) else{return};
 let end=intro_end(c);
 if age<end{return}
 let a=&f.actors[1];
 let samples=batons_entry_at(a,c,lib,end as f32-2.,1.).zip(batons_entry_at(a,c,lib,end as f32-4.,1.));
 if let Some(((_,_,now),(_,_,prev)))=samples{
  f.cinematic.batons_handoff_done=crate::physics::consume_batons_intro(&mut f.actors[1],&now,&prev,&follow.clip,follow.end-1);
 }
}
fn tonfa_follow_up(c:&ClipRef)->Option<(&'static ClipRef,usize)>{
 let opening=data().tonfa_intro_right.as_ref()?;
 if !std::ptr::eq(opening,c)||!c.ends_stage||c.first!=5||c.mid!=2||c.end<5||
    c.clip!="tonfa_stance"||crate::original_absolute_pose::frame_count(&c.clip)!=Some(c.end){return None}
 let follow=data().tonfa_start_idle.as_ref()?;
 if !follow.ends_stage||follow.first!=3||follow.mid!=2||follow.end<3||follow.clip!="tonfa_stance_idle"||
    crate::original_absolute_pose::frame_count(&follow.clip)!=Some(follow.end){return None}
 Some((follow,crate::original_transition_xml::standard_node(data().tonfa_idle_heel.as_deref()?)?))
}
fn tonfa_entry_at(a:&Actor,c:&ClipRef,lib:&Library,age:f32,alpha:f32)->Option<(Frame,f32,Vec<Vec3>)>{
 let (follow,heel)=tonfa_follow_up(c)?;
 let opening_heel=crate::original_transition_xml::standard_node(data().tonfa_open_heel.as_deref()?)?;
 let shift=data().tonfa_open_shift_x.filter(|v|v.is_finite())?;
 aligned_right_entry_at(a,c,follow,opening_heel,heel,shift,lib,age,alpha)
}
fn tonfa_entry_sample(f:&Fight,i:usize,lib:&Library,alpha:f32)->Option<(Frame,f32,Vec<Vec3>)>{
 if i!=1||f.cinematic.tonfa_handoff_done{return None}
 let age=f.cinematic.intro_age.filter(|_|!round_visible(f)&&f.cinematic.fight_banner_age.is_none())?;
 tonfa_entry_at(&f.actors[i],selected_intro(f,i)?,lib,age.saturating_sub(2) as f32+alpha.clamp(0.,1.)*2.,alpha)
}
fn finish_tonfa_entry(f:&mut Fight,lib:&Library,age:u32){
 if f.cinematic.tonfa_handoff_done{return}
 let Some(c)=selected_intro(f,1) else{return};
 let Some((follow,_))=tonfa_follow_up(c) else{return};
 let end=intro_end(c);
 if age<end{return}
 let a=&f.actors[1];
 let samples=tonfa_entry_at(a,c,lib,end as f32-2.,1.).zip(tonfa_entry_at(a,c,lib,end as f32-4.,1.));
 if let Some(((_,_,now),(_,_,prev)))=samples{
  f.cinematic.tonfa_handoff_done=crate::physics::consume_tonfa_intro(&mut f.actors[1],&now,&prev,&follow.clip,follow.end-1);
 }
}
fn power_fists_follow_up(c:&ClipRef)->Option<(&'static ClipRef,usize)>{
 let opening=data().power_fists_intro_right.as_ref()?;
 if !std::ptr::eq(opening,c)||!c.ends_stage||c.first!=5||c.mid!=2||c.end<5||
    c.clip!="power_fists_stance"||crate::original_absolute_pose::frame_count(&c.clip)!=Some(c.end){return None}
 let follow=data().power_fists_start_idle.as_ref()?;
 if !follow.ends_stage||follow.first!=3||follow.mid!=2||follow.end<3||follow.clip!="power_fists_stance_idle"||
    crate::original_absolute_pose::frame_count(&follow.clip)!=Some(follow.end){return None}
 Some((follow,crate::original_transition_xml::standard_node(data().power_fists_idle_heel.as_deref()?)?))
}
fn power_fists_entry_at(a:&Actor,c:&ClipRef,lib:&Library,age:f32,alpha:f32)->Option<(Frame,f32,Vec<Vec3>)>{
 let (follow,heel)=power_fists_follow_up(c)?;
 let opening_heel=crate::original_transition_xml::standard_node(data().power_fists_open_heel.as_deref()?)?;
 let shift=data().power_fists_open_shift_x.filter(|v|v.is_finite())?;
 aligned_right_entry_at(a,c,follow,opening_heel,heel,shift,lib,age,alpha)
}
fn power_fists_entry_sample(f:&Fight,i:usize,lib:&Library,alpha:f32)->Option<(Frame,f32,Vec<Vec3>)>{
 if i!=1||f.cinematic.power_fists_handoff_done{return None}
 let age=f.cinematic.intro_age.filter(|_|!round_visible(f)&&f.cinematic.fight_banner_age.is_none())?;
 power_fists_entry_at(&f.actors[i],selected_intro(f,i)?,lib,age.saturating_sub(2) as f32+alpha.clamp(0.,1.)*2.,alpha)
}
fn finish_power_fists_entry(f:&mut Fight,lib:&Library,age:u32){
 if f.cinematic.power_fists_handoff_done{return}
 let Some(c)=selected_intro(f,1) else{return};
 let Some((follow,_))=power_fists_follow_up(c) else{return};
 let end=intro_end(c);
 if age<end{return}
 let a=&f.actors[1];
 let samples=power_fists_entry_at(a,c,lib,end as f32-2.,1.).zip(power_fists_entry_at(a,c,lib,end as f32-4.,1.));
 if let Some(((_,_,now),(_,_,prev)))=samples{
  f.cinematic.power_fists_handoff_done=crate::physics::consume_power_fists_intro(&mut f.actors[1],&now,&prev,&follow.clip,follow.end-1);
 }
}
fn glaive_follow_up(c:&ClipRef)->Option<(&'static ClipRef,usize)>{
 let opening=data().glaive_intro_right.as_ref()?;
 if !std::ptr::eq(opening,c)||!c.ends_stage||c.first!=5||c.mid!=2||c.end<5||
    c.clip!="glaive_stance"||crate::original_absolute_pose::frame_count(&c.clip)!=Some(c.end){return None}
 let follow=data().glaive_start_idle.as_ref()?;
 if !follow.ends_stage||follow.first!=3||follow.mid!=2||follow.end<3||follow.clip!="glaive_stance_idle"||
    crate::original_absolute_pose::frame_count(&follow.clip)!=Some(follow.end){return None}
 Some((follow,crate::original_transition_xml::standard_node(data().glaive_idle_heel.as_deref()?)?))
}
fn glaive_entry_at(a:&Actor,c:&ClipRef,lib:&Library,age:f32,alpha:f32)->Option<(Frame,f32,Vec<Vec3>)>{
 let (follow,heel)=glaive_follow_up(c)?;
 let opening_heel=crate::original_transition_xml::standard_node(data().glaive_open_heel.as_deref()?)?;
 let shift=data().glaive_open_shift_x.filter(|v|v.is_finite())?;
 aligned_right_entry_at(a,c,follow,opening_heel,heel,shift,lib,age,alpha)
}
fn glaive_entry_sample(f:&Fight,i:usize,lib:&Library,alpha:f32)->Option<(Frame,f32,Vec<Vec3>)>{
 if i!=1||f.cinematic.glaive_handoff_done{return None}
 let age=f.cinematic.intro_age.filter(|_|!round_visible(f)&&f.cinematic.fight_banner_age.is_none())?;
 glaive_entry_at(&f.actors[i],selected_intro(f,i)?,lib,age.saturating_sub(2) as f32+alpha.clamp(0.,1.)*2.,alpha)
}
fn finish_glaive_entry(f:&mut Fight,lib:&Library,age:u32){
 if f.cinematic.glaive_handoff_done{return}
 let Some(c)=selected_intro(f,1) else{return};
 let Some((follow,_))=glaive_follow_up(c) else{return};
 let end=intro_end(c);
 if age<end{return}
 let a=&f.actors[1];
 let samples=glaive_entry_at(a,c,lib,end as f32-2.,1.).zip(glaive_entry_at(a,c,lib,end as f32-4.,1.));
 if let Some(((_,_,now),(_,_,prev)))=samples{
  f.cinematic.glaive_handoff_done=crate::physics::consume_glaive_intro(&mut f.actors[1],&now,&prev,&follow.clip,follow.end-1);
 }
}
fn staff_follow_up(c:&ClipRef)->Option<(&'static ClipRef,usize)>{
 let opening=data().staff_intro_right.as_ref()?;
 if !std::ptr::eq(opening,c)||!c.ends_stage||c.first!=5||c.mid!=2||c.end<5||
    c.clip!="staff_stance"||crate::original_absolute_pose::frame_count(&c.clip)!=Some(c.end){return None}
 let follow=data().staff_start_idle.as_ref()?;
 if !follow.ends_stage||follow.first!=3||follow.mid!=2||follow.end<3||follow.clip!="staff_stance_idle"||
    crate::original_absolute_pose::frame_count(&follow.clip)!=Some(follow.end){return None}
 Some((follow,crate::original_transition_xml::standard_node(data().staff_idle_heel.as_deref()?)?))
}
fn staff_entry_at(a:&Actor,c:&ClipRef,lib:&Library,age:f32,alpha:f32)->Option<(Frame,f32,Vec<Vec3>)>{
 let (follow,heel)=staff_follow_up(c)?;
 let opening_heel=crate::original_transition_xml::standard_node(data().staff_open_heel.as_deref()?)?;
 let shift=data().staff_open_shift_x.filter(|v|v.is_finite())?;
 aligned_right_entry_at(a,c,follow,opening_heel,heel,shift,lib,age,alpha)
}
fn staff_entry_sample(f:&Fight,i:usize,lib:&Library,alpha:f32)->Option<(Frame,f32,Vec<Vec3>)>{
 if i!=1||f.cinematic.staff_handoff_done{return None}
 let age=f.cinematic.intro_age.filter(|_|!round_visible(f)&&f.cinematic.fight_banner_age.is_none())?;
 staff_entry_at(&f.actors[i],selected_intro(f,i)?,lib,age.saturating_sub(2) as f32+alpha.clamp(0.,1.)*2.,alpha)
}
fn finish_staff_entry(f:&mut Fight,lib:&Library,age:u32){
 if f.cinematic.staff_handoff_done{return}
 let Some(c)=selected_intro(f,1) else{return};
 let Some((follow,_))=staff_follow_up(c) else{return};
 let end=intro_end(c);
 if age<end{return}
 let a=&f.actors[1];
 let samples=staff_entry_at(a,c,lib,end as f32-2.,1.).zip(staff_entry_at(a,c,lib,end as f32-4.,1.));
 if let Some(((_,_,now),(_,_,prev)))=samples{
  f.cinematic.staff_handoff_done=crate::physics::consume_staff_intro(&mut f.actors[1],&now,&prev,&follow.clip,follow.end-1);
 }
}
fn knives_follow_up(c:&ClipRef)->Option<(&'static ClipRef,usize)>{
 let opening=data().knives_intro_right.as_ref()?;
 if !std::ptr::eq(opening,c)||!c.ends_stage||c.first!=5||c.mid!=2||c.end<5||
    c.clip!="knives_stance"||crate::original_absolute_pose::frame_count(&c.clip)!=Some(c.end){return None}
 let follow=data().knives_start_idle.as_ref()?;
 if !follow.ends_stage||follow.first!=3||follow.mid!=2||follow.end!=54||follow.clip!="knives_stance_idle"||
    crate::original_absolute_pose::frame_count(&follow.clip)?<follow.end{return None}
 Some((follow,crate::original_transition_xml::standard_node(data().knives_idle_heel.as_deref()?)?))
}
fn knives_entry_at(a:&Actor,c:&ClipRef,lib:&Library,age:f32,alpha:f32)->Option<(Frame,f32,Vec<Vec3>)>{
 let (follow,heel)=knives_follow_up(c)?;
 let opening_heel=crate::original_transition_xml::standard_node(data().knives_open_heel.as_deref()?)?;
 let shift=data().knives_open_shift_x.filter(|v|v.is_finite())?;
 aligned_right_entry_at(a,c,follow,opening_heel,heel,shift,lib,age,alpha)
}
fn knives_entry_sample(f:&Fight,i:usize,lib:&Library,alpha:f32)->Option<(Frame,f32,Vec<Vec3>)>{
 if i!=1||f.cinematic.knives_handoff_done{return None}
 let age=f.cinematic.intro_age.filter(|_|!round_visible(f)&&f.cinematic.fight_banner_age.is_none())?;
 knives_entry_at(&f.actors[i],selected_intro(f,i)?,lib,age.saturating_sub(2) as f32+alpha.clamp(0.,1.)*2.,alpha)
}
fn finish_knives_entry(f:&mut Fight,lib:&Library,age:u32){
 if f.cinematic.knives_handoff_done{return}
 let Some(c)=selected_intro(f,1) else{return};
 let Some((follow,_))=knives_follow_up(c) else{return};
 let end=intro_end(c);
 if age<end{return}
 let a=&f.actors[1];
 let samples=knives_entry_at(a,c,lib,end as f32-2.,1.).zip(knives_entry_at(a,c,lib,end as f32-4.,1.));
 if let Some(((_,_,now),(_,_,prev)))=samples{
  f.cinematic.knives_handoff_done=crate::physics::consume_knives_intro(&mut f.actors[1],&now,&prev,&follow.clip,follow.end-1);
 }
}
fn one_handed_sword_follow_up(c:&ClipRef)->Option<(&'static ClipRef,usize)>{
 let opening=data().one_handed_sword_intro_right.as_ref()?;
 if !std::ptr::eq(opening,c)||!c.ends_stage||c.first!=3||c.mid!=2||c.end<3||
    c.clip!="one_handed_sword_stance"||crate::original_absolute_pose::frame_count(&c.clip)!=Some(c.end){return None}
 let follow=data().one_handed_sword_start_idle.as_ref()?;
 if !follow.ends_stage||follow.first!=3||follow.mid!=2||follow.end!=42||follow.clip!="one_handed_sword_stance_idle"||
    crate::original_absolute_pose::frame_count(&follow.clip)?<follow.end{return None}
 Some((follow,crate::original_transition_xml::standard_node(data().one_handed_sword_idle_heel.as_deref()?)?))
}
fn one_handed_sword_entry_at(a:&Actor,c:&ClipRef,lib:&Library,age:f32,alpha:f32)->Option<(Frame,f32,Vec<Vec3>)>{
 let (follow,heel)=one_handed_sword_follow_up(c)?;
 let opening_heel=crate::original_transition_xml::standard_node(data().one_handed_sword_open_heel.as_deref()?)?;
 let shift=data().one_handed_sword_open_shift_x.filter(|v|v.is_finite())?;
 aligned_right_entry_at(a,c,follow,opening_heel,heel,shift,lib,age,alpha)
}
fn one_handed_sword_entry_sample(f:&Fight,i:usize,lib:&Library,alpha:f32)->Option<(Frame,f32,Vec<Vec3>)>{
 if i!=1||f.cinematic.one_handed_sword_handoff_done{return None}
 let age=f.cinematic.intro_age.filter(|_|!round_visible(f)&&f.cinematic.fight_banner_age.is_none())?;
 one_handed_sword_entry_at(&f.actors[i],selected_intro(f,i)?,lib,age.saturating_sub(2) as f32+alpha.clamp(0.,1.)*2.,alpha)
}
fn finish_one_handed_sword_entry(f:&mut Fight,lib:&Library,age:u32){
 if f.cinematic.one_handed_sword_handoff_done{return}
 let Some(c)=selected_intro(f,1) else{return};
 let Some((follow,_))=one_handed_sword_follow_up(c) else{return};
 let end=intro_end(c);
 if age<end{return}
 let a=&f.actors[1];
 let samples=one_handed_sword_entry_at(a,c,lib,end as f32-2.,1.).zip(one_handed_sword_entry_at(a,c,lib,end as f32-4.,1.));
 if let Some(((_,_,now),(_,_,prev)))=samples{
  f.cinematic.one_handed_sword_handoff_done=crate::physics::consume_one_handed_sword_intro(&mut f.actors[1],&now,&prev,&follow.clip,follow.end-1);
 }
}
fn scythe_follow_up(c:&ClipRef)->Option<(&'static ClipRef,usize)>{
 let opening=data().scythe_intro_right.as_ref()?;
 if !std::ptr::eq(opening,c)||!c.ends_stage||c.first!=5||c.mid!=2||c.end<5||
    c.clip!="scythe_stance"||crate::original_absolute_pose::frame_count(&c.clip)!=Some(c.end){return None}
 let follow=data().scythe_start_idle.as_ref()?;
 if !follow.ends_stage||follow.first!=3||follow.mid!=2||follow.end<3||follow.clip!="scythe_stance_idle"||
    crate::original_absolute_pose::frame_count(&follow.clip)!=Some(follow.end){return None}
 Some((follow,crate::original_transition_xml::standard_node(data().scythe_idle_heel.as_deref()?)?))
}
fn scythe_entry_at(a:&Actor,c:&ClipRef,lib:&Library,age:f32,alpha:f32)->Option<(Frame,f32,Vec<Vec3>)>{
 let (follow,heel)=scythe_follow_up(c)?;
 let opening_heel=crate::original_transition_xml::standard_node(data().scythe_open_heel.as_deref()?)?;
 let shift=data().scythe_open_shift_x.filter(|v|v.is_finite())?;
 aligned_right_entry_at(a,c,follow,opening_heel,heel,shift,lib,age,alpha)
}
fn scythe_entry_sample(f:&Fight,i:usize,lib:&Library,alpha:f32)->Option<(Frame,f32,Vec<Vec3>)>{
 if i!=1||f.cinematic.scythe_handoff_done{return None}
 let age=f.cinematic.intro_age.filter(|_|!round_visible(f)&&f.cinematic.fight_banner_age.is_none())?;
 scythe_entry_at(&f.actors[i],selected_intro(f,i)?,lib,age.saturating_sub(2) as f32+alpha.clamp(0.,1.)*2.,alpha)
}
fn finish_scythe_entry(f:&mut Fight,lib:&Library,age:u32){
 if f.cinematic.scythe_handoff_done{return}
 let Some(c)=selected_intro(f,1) else{return};
 let Some((follow,_))=scythe_follow_up(c) else{return};
 let end=intro_end(c);
 if age<end{return}
 let a=&f.actors[1];
 let samples=scythe_entry_at(a,c,lib,end as f32-2.,1.).zip(scythe_entry_at(a,c,lib,end as f32-4.,1.));
 if let Some(((_,_,now),(_,_,prev)))=samples{
  f.cinematic.scythe_handoff_done=crate::physics::consume_scythe_intro(&mut f.actors[1],&now,&prev,&follow.clip,follow.end-1);
 }
}
fn composite_staff_follow_up(c:&ClipRef)->Option<(&'static ClipRef,usize)>{
 let opening=data().composite_staff_intro_right.as_ref()?;
 if !std::ptr::eq(opening,c)||!c.ends_stage||c.first!=3||c.mid!=2||c.end<3||
    c.clip!="composite_staff_stance"||crate::original_absolute_pose::frame_count(&c.clip)!=Some(c.end){return None}
 let follow=data().composite_staff_start_idle.as_ref()?;
 if !follow.ends_stage||follow.first!=2||follow.mid!=2||follow.end<2||follow.clip!="composite_staff_stance_idle"||
    crate::original_absolute_pose::frame_count(&follow.clip)!=Some(follow.end){return None}
 Some((follow,crate::original_transition_xml::standard_node(data().composite_staff_idle_heel.as_deref()?)?))
}
fn composite_staff_entry_at(a:&Actor,c:&ClipRef,lib:&Library,age:f32,alpha:f32)->Option<(Frame,f32,Vec<Vec3>)>{
 let (follow,heel)=composite_staff_follow_up(c)?;
 let opening_heel=crate::original_transition_xml::standard_node(data().composite_staff_open_heel.as_deref()?)?;
 let shift=data().composite_staff_open_shift_x.filter(|v|v.is_finite())?;
 aligned_right_entry_at(a,c,follow,opening_heel,heel,shift,lib,age,alpha)
}
fn composite_staff_entry_sample(f:&Fight,i:usize,lib:&Library,alpha:f32)->Option<(Frame,f32,Vec<Vec3>)>{
 if i!=1||f.cinematic.composite_staff_handoff_done{return None}
 let age=f.cinematic.intro_age.filter(|_|!round_visible(f)&&f.cinematic.fight_banner_age.is_none())?;
 composite_staff_entry_at(&f.actors[i],selected_intro(f,i)?,lib,age.saturating_sub(2) as f32+alpha.clamp(0.,1.)*2.,alpha)
}
fn finish_composite_staff_entry(f:&mut Fight,lib:&Library,age:u32){
 if f.cinematic.composite_staff_handoff_done{return}
 let Some(c)=selected_intro(f,1) else{return};
 let Some((follow,_))=composite_staff_follow_up(c) else{return};
 let end=intro_end(c);
 if age<end{return}
 let a=&f.actors[1];
 let samples=composite_staff_entry_at(a,c,lib,end as f32-2.,1.).zip(composite_staff_entry_at(a,c,lib,end as f32-4.,1.));
 if let Some(((_,_,now),(_,_,prev)))=samples{
  f.cinematic.composite_staff_handoff_done=crate::physics::consume_composite_staff_intro(&mut f.actors[1],&now,&prev,&follow.clip,follow.end-1);
 }
}
fn fans_follow_up(c:&ClipRef)->Option<(&'static ClipRef,usize)>{
 let opening=data().fans_intro_right.as_ref()?;
 if !std::ptr::eq(opening,c)||!c.ends_stage||c.first!=5||c.mid!=2||c.end<5||
    c.clip!="fans_stance"||crate::original_absolute_pose::frame_count(&c.clip)!=Some(c.end){return None}
 let follow=data().fans_start_idle.as_ref()?;
 if !follow.ends_stage||follow.first!=4||follow.mid!=2||follow.end<4||follow.clip!="fans_stance_idle"||
    crate::original_absolute_pose::frame_count(&follow.clip)!=Some(follow.end){return None}
 Some((follow,crate::original_transition_xml::standard_node(data().fans_idle_heel.as_deref()?)?))
}
fn fans_entry_at(a:&Actor,c:&ClipRef,lib:&Library,age:f32,alpha:f32)->Option<(Frame,f32,Vec<Vec3>)>{
 let (follow,heel)=fans_follow_up(c)?;
 let opening_heel=crate::original_transition_xml::standard_node(data().fans_open_heel.as_deref()?)?;
 let shift=data().fans_open_shift_x.filter(|v|v.is_finite())?;
 aligned_right_entry_at(a,c,follow,opening_heel,heel,shift,lib,age,alpha)
}
fn fans_entry_sample(f:&Fight,i:usize,lib:&Library,alpha:f32)->Option<(Frame,f32,Vec<Vec3>)>{
 if i!=1||f.cinematic.fans_handoff_done{return None}
 let age=f.cinematic.intro_age.filter(|_|!round_visible(f)&&f.cinematic.fight_banner_age.is_none())?;
 fans_entry_at(&f.actors[i],selected_intro(f,i)?,lib,age.saturating_sub(2) as f32+alpha.clamp(0.,1.)*2.,alpha)
}
fn finish_fans_entry(f:&mut Fight,lib:&Library,age:u32){
 if f.cinematic.fans_handoff_done{return}
 let Some(c)=selected_intro(f,1) else{return};
 let Some((follow,_))=fans_follow_up(c) else{return};
 let end=intro_end(c);
 if age<end{return}
 let a=&f.actors[1];
 let samples=fans_entry_at(a,c,lib,end as f32-2.,1.).zip(fans_entry_at(a,c,lib,end as f32-4.,1.));
 if let Some(((_,_,now),(_,_,prev)))=samples{
  f.cinematic.fans_handoff_done=crate::physics::consume_fans_intro(&mut f.actors[1],&now,&prev,&follow.clip,follow.end-1);
 }
}
fn titan_giant_sword_follow_up(c:&ClipRef)->Option<(&'static ClipRef,usize)>{
 let opening=data().titan_giant_sword_intro_right.as_ref()?;
 if !std::ptr::eq(opening,c)||!c.ends_stage||c.first!=5||c.mid!=2||c.end<5||
    c.clip!="titan_giant_sword_stance"||crate::original_absolute_pose::frame_count(&c.clip)!=Some(c.end){return None}
 let follow=data().titan_giant_sword_start_idle.as_ref()?;
 if !follow.ends_stage||follow.first!=3||follow.mid!=2||follow.end<3||follow.clip!="titan_giant_sword_idle"||
    crate::original_absolute_pose::frame_count(&follow.clip)!=Some(follow.end){return None}
 Some((follow,crate::original_transition_xml::standard_node(data().titan_giant_sword_idle_heel.as_deref()?)?))
}
fn titan_giant_sword_entry_at(a:&Actor,c:&ClipRef,lib:&Library,age:f32,alpha:f32)->Option<(Frame,f32,Vec<Vec3>)>{
 let (follow,heel)=titan_giant_sword_follow_up(c)?;
 let opening_heel=crate::original_transition_xml::standard_node(data().titan_giant_sword_open_heel.as_deref()?)?;
 let shift=data().titan_giant_sword_open_shift_x.filter(|v|v.is_finite())?;
 aligned_right_entry_at(a,c,follow,opening_heel,heel,shift,lib,age,alpha)
}
fn titan_giant_sword_entry_sample(f:&Fight,i:usize,lib:&Library,alpha:f32)->Option<(Frame,f32,Vec<Vec3>)>{
 if i!=1||f.cinematic.titan_giant_sword_handoff_done{return None}
 let age=f.cinematic.intro_age.filter(|_|!round_visible(f)&&f.cinematic.fight_banner_age.is_none())?;
 titan_giant_sword_entry_at(&f.actors[i],selected_intro(f,i)?,lib,age.saturating_sub(2) as f32+alpha.clamp(0.,1.)*2.,alpha)
}
fn finish_titan_giant_sword_entry(f:&mut Fight,lib:&Library,age:u32){
 if f.cinematic.titan_giant_sword_handoff_done{return}
 let Some(c)=selected_intro(f,1) else{return};
 let Some((follow,_))=titan_giant_sword_follow_up(c) else{return};
 let end=intro_end(c);
 if age<end{return}
 let a=&f.actors[1];
 let samples=titan_giant_sword_entry_at(a,c,lib,end as f32-2.,1.).zip(titan_giant_sword_entry_at(a,c,lib,end as f32-4.,1.));
 if let Some(((_,_,now),(_,_,prev)))=samples{
  f.cinematic.titan_giant_sword_handoff_done=crate::physics::consume_titan_giant_sword_intro(&mut f.actors[1],&now,&prev,&follow.clip,follow.end-1);
 }
}
fn knuckles_follow_up(c:&ClipRef)->Option<(&'static ClipRef,usize)>{
 let opening=data().knuckles_intro_right.as_ref()?;
 if !std::ptr::eq(opening,c)||!c.ends_stage||c.first!=5||c.mid!=2||c.end<5||
    c.clip!="knuckles_stance"||crate::original_absolute_pose::frame_count(&c.clip)!=Some(c.end){return None}
 let follow=data().knuckles_start_idle.as_ref()?;
 if !follow.ends_stage||follow.first!=3||follow.mid!=2||follow.end<3||follow.clip!="knuckles_stance_idle"||
    crate::original_absolute_pose::frame_count(&follow.clip)!=Some(follow.end){return None}
 Some((follow,crate::original_transition_xml::standard_node(data().knuckles_idle_heel.as_deref()?)?))
}
fn knuckles_entry_at(a:&Actor,c:&ClipRef,lib:&Library,age:f32,alpha:f32)->Option<(Frame,f32,Vec<Vec3>)>{
 let (follow,heel)=knuckles_follow_up(c)?;
 let opening_heel=crate::original_transition_xml::standard_node(data().knuckles_open_heel.as_deref()?)?;
 let shift=data().knuckles_open_shift_x.filter(|v|v.is_finite())?;
 aligned_right_entry_at(a,c,follow,opening_heel,heel,shift,lib,age,alpha)
}
fn knuckles_entry_sample(f:&Fight,i:usize,lib:&Library,alpha:f32)->Option<(Frame,f32,Vec<Vec3>)>{
 if i!=1||f.cinematic.knuckles_handoff_done{return None}
 let age=f.cinematic.intro_age.filter(|_|!round_visible(f)&&f.cinematic.fight_banner_age.is_none())?;
 knuckles_entry_at(&f.actors[i],selected_intro(f,i)?,lib,age.saturating_sub(2) as f32+alpha.clamp(0.,1.)*2.,alpha)
}
fn finish_knuckles_entry(f:&mut Fight,lib:&Library,age:u32){
 if f.cinematic.knuckles_handoff_done{return}
 let Some(c)=selected_intro(f,1) else{return};
 let Some((follow,_))=knuckles_follow_up(c) else{return};
 let end=intro_end(c);
 if age<end{return}
 let a=&f.actors[1];
 let samples=knuckles_entry_at(a,c,lib,end as f32-2.,1.).zip(knuckles_entry_at(a,c,lib,end as f32-4.,1.));
 if let Some(((_,_,now),(_,_,prev)))=samples{
  f.cinematic.knuckles_handoff_done=crate::physics::consume_knuckles_intro(&mut f.actors[1],&now,&prev,&follow.clip,follow.end-1);
 }
}
fn itu_authored(c:&ClipRef,age:f32)->Option<(Vec<Vec3>,f32)>{
 if crate::original_absolute_pose::frame_count(&c.clip)?<c.end{return None}
 let pos=((c.first-1) as f32+age.max(0.)/stride(c).max(1) as f32).min((c.end-1) as f32);
 let lo=pos.floor() as usize;let hi=(lo+1).min(c.end-1);
 let (_,a)=crate::original_absolute_pose::raw_frame(&c.clip,lo)?;
 let (_,b)=crate::original_absolute_pose::raw_frame(&c.clip,hi)?;
 let (_,last)=crate::original_absolute_pose::raw_frame(&c.clip,c.end-1)?;
 if a.len()!=75||b.len()!=75||last.len()!=75{return None}
 let sample:Vec<_>=a.iter().zip(&b).map(|(p,q)|p.lerp(*q,pos.fract())).collect();
 let dx=sample[18].x-last[18].x;
 Some((sample,dx))
}
/// Shared by the displayed frame, camera and the weapon mesh.
/// The exact authored Itu endpoint is transferred to physical history;
/// native EndsStage dispatch and MirrorNode alignment still need verification.
fn itu_entry_sample(f:&Fight,i:usize,lib:&Library,alpha:f32)->Option<(Frame,f32,Vec<Vec3>)>{
 if f.cinematic.itu_handoff_done{return None}
 let age=f.cinematic.intro_age.filter(|_|!round_visible(f)&&f.cinematic.fight_banner_age.is_none())?;
 let a=&f.actors[i];let c=selected_intro(f,i)?;
 if !a.weapon.armed()||a.weapon_id!="WPN_ITU_IPRAXHIM_MADE"||!is_itu_intro(c){return None}
 let age=age.saturating_sub(2) as f32+alpha.clamp(0.,1.)*2.;
 itu_entry_at(a,c,lib,age,alpha)
}
/// Use the same coordinate conversion for the staged display and consumed
/// physical endpoint. No interpolation towards an unrelated idle frame.
fn itu_entry_at(a:&Actor,c:&ClipRef,lib:&Library,age:f32,alpha:f32)->Option<(Frame,f32,Vec<Vec3>)>{
 let (mut base,x)=crate::physics::render_pose(a,lib,alpha);
 let body=crate::physics::presented(a,lib,alpha);
 if base.points.len()<67{return None}
 let follow_age=age-length(c) as f32;
 let (sample,dx,dz)=if let Some((follow,heel))=itu_follow_up(c).filter(|_|follow_age>=0.){
  let (terminal,_)=itu_authored(c,length(c) as f32)?;
  let (first,_)=itu_authored(follow,0.)?;
  let (sample,_)=itu_authored(follow,follow_age)?;
  // Use one X/Z translation across the follow-up, anchored at the seam.
  let anchor=terminal[heel]-terminal[18];
  let origin=anchor-first[heel];
  let dx=sample[18].x+origin.x;
  let dz=sample[18].z+origin.z;
  (sample,dx,dz)
 }else{
  let (sample,dx)=itu_authored(c,age)?;
  (sample,dx,0.)
 };
 let root=(x+dx*a.facing).clamp(-crate::ragdoll::WALL,crate::ragdoll::WALL);
 let pivot=sample[18];let mut world=Vec::with_capacity(75);let mut points=Vec::with_capacity(75);
 for p in &sample{
  let xy=Vec2::new(p.x-pivot.x,-p.y);
  let z=p.z-pivot.z+body[18].z+dz;
  points.push(xy.to_array());world.push(Vec3::new(root+xy.x*a.facing,xy.y,z));
 }
 if !world.iter().all(|p|p.is_finite()){return None}
 base.points=points;Some((base,root,world))
}
/// Consume the terminal pose before this tick can enter FIGHT or unlock
/// combat. Selection and the completion marker come from the staged clip.
fn finish_itu_entry(f:&mut Fight,lib:&Library,age:u32){
 if f.cinematic.itu_handoff_done{return}
 let Some(c)=selected_intro(f,0).filter(|c|is_itu_intro(c)&&c.ends_stage) else{return};
 let end=intro_end(c);
 if age<end{return}
 let a=&f.actors[0];
 let terminal=itu_follow_up(c).map_or(c,|(follow,_)|follow);
 let end=end as f32;
 // Each physical tick advances the presentation clock by two units.
 let samples=itu_entry_at(a,c,lib,end-2.,1.).zip(itu_entry_at(a,c,lib,end-4.,1.));
 if let Some(((_,_,now),(_,_,prev)))=samples{
  f.cinematic.itu_handoff_done=crate::physics::consume_itu_intro(&mut f.actors[0],&now,&prev,&terminal.clip,terminal.end-1);
 }
}
pub(crate) fn intro_step_live(f:&mut Fight,lib:&Library)->bool{
 intro_step_with(f,Some(lib))
}
#[cfg(test)]fn intro_step(f:&mut Fight)->bool{
 intro_step_with(f,None)
}
pub(crate) fn staged_itu_world(f:&Fight,i:usize,lib:&Library,alpha:f32)->Option<Vec<Vec3>>{
 itu_entry_sample(f,i,lib,alpha).map(|(_,_,world)|world)
}
#[cfg(test)]mod itu_fight_entry_tests{
 use super::*;
 #[test]fn original_itu_entry_uses_all_75_nodes_and_raw_xml_range(){
  let c=data().itu_intro.as_ref().expect("verified Itu left declaration");
  assert!(is_itu_intro(c)&&c.ends_stage);assert_eq!(stride(c),4);assert_eq!(length(c),94*4);
  let (first,_)=itu_authored(c,0.).unwrap();
  let (_,expected)=crate::original_absolute_pose::raw_frame(&c.clip,2).unwrap();
  assert_eq!(first,expected);assert_eq!(first.len(),75);
  let (last,dx)=itu_authored(c,length(c) as f32).unwrap();
  let (_,expected)=crate::original_absolute_pose::raw_frame(&c.clip,95).unwrap();
  assert_eq!(last,expected);assert_eq!(dx,0.);
  assert!((67..75).any(|j|first[j]!=last[j]));
 }
 /// Compare authored shapes in raw coordinates. A uniform translation or
 /// a consistent axis reflection cannot change these distance residuals.
 fn compare_authored_stances(c:&ClipRef,heel:usize,pivot:usize)->serde_json::Value{
  let (_,terminal)=crate::original_absolute_pose::raw_frame(&c.clip,c.end-1).expect("terminal entry frame");
  assert_eq!(terminal.len(),75);
  let rows=data().itu_stance_moves.as_object().expect("stance move report");
  assert_eq!(rows.len(),2);
  let mut report=Vec::new();
  for (clip,moves) in rows{
   let moves=moves.as_array().expect("stance move declarations");
   let declared:std::collections::BTreeSet<usize>=moves.iter()
    .filter_map(|m|m["first_frame"].as_str()?.parse().ok()).collect();
   let mut comparisons=Vec::new();
   for frame in std::iter::once(0).chain(declared.into_iter().filter(|n|*n!=0)){
    let (_,points)=crate::original_absolute_pose::raw_frame(clip,frame).expect("stance frame");
    assert_eq!(points.len(),terminal.len());
    let heel_shift=points[heel]-terminal[heel];
    let pivot_shift=points[pivot]-terminal[pivot];
    let residual:Vec<_>=points.iter().zip(&terminal).map(|(after,before)|{
     (*after-*before-heel_shift).length()
    }).collect();
    comparisons.push(serde_json::json!({
     "frame":frame,"heel_shift_raw":heel_shift.to_array(),"pivot_shift_raw":pivot_shift.to_array(),
     "max_body_residual":residual[..67].iter().copied().fold(0.,f32::max),
     "max_weapon_residual":residual[67..].iter().copied().fold(0.,f32::max),
    }));
   }
   report.push(serde_json::json!({"clip":clip,"moves":moves,"comparisons":comparisons}));
  }
  serde_json::Value::Array(report)
 }
 /// Compare the consumed regular pose and its world-space capture.
 fn trace_combat_idle_step(tick:u32,a:&Actor,held:&crate::transition::Pose,
  world:&crate::transition::Pose,pivot:usize,heel:usize,other_heel:usize)->serde_json::Value{
  let (prepared,depth_offset)=crate::physics::idle_projection_for_test(a);
  let prepared=prepared.map(|p|{
   let root_shift=a.x-p[pivot].x;
   let max_error=p.iter().zip(world).fold(Vec3::ZERO,|max,(prepared,actual)|{
    let projected=Vec3::new(prepared.x+root_shift,prepared.y+a.motion.elevation,prepared.z);
    max.max((projected-*actual).abs())
   });
   serde_json::json!({
    "pivot_delta":(p[pivot]-held[pivot]).to_array(),
    "heel_1_delta":(p[heel]-held[heel]).to_array(),
    "heel_2_delta":(p[other_heel]-held[other_heel]).to_array(),
    "max_projection_error_xyz":max_error.to_array(),
   })
  });
  serde_json::json!({
   "tick":tick,
   "sampled_frame":crate::physics::sampled_move_frame(a),
   "depth_offset":depth_offset,
   "world_pivot_delta":(world[pivot]-held[pivot]).to_array(),
   "world_heel_1_delta":(world[heel]-held[heel]).to_array(),
   "world_heel_2_delta":(world[other_heel]-held[other_heel]).to_array(),
   "prepared":prepared,
  })
 }
 #[test]fn declared_heel_remains_continuous_into_first_combat_step(){
  use crate::assets::ClipDb;
  let c=data().itu_intro.as_ref().expect("verified Itu left declaration");
  let heel_name=data().itu_mirror_node.as_deref().expect("entry must declare MirrorNode");
  let heel=crate::original_transition_xml::standard_node(heel_name).expect("named heel in fighter rig");
  let pivot=crate::original_transition_xml::standard_node("NPivot").expect("pivot in fighter rig");
  assert_eq!(heel_name,"NHeel_1");
  assert_eq!(heel,31);

  let (follow,seam_heel)=itu_follow_up(c).expect("verified StartIdleStance phase");
  assert_eq!(length(follow),38*6);
  let mut reports=Vec::new();
  for start_banner in [false,true]{
   let mut db:ClipDb=serde_json::from_str(include_str!("../assets/fight/clips.json")).unwrap();
   crate::equipment::add_clips(&mut db);
   crate::ragdoll::add_clips(&mut db);
   crate::magic_casts::add_clips(&mut db);
   let lib=Library{db,pages:vec![],bg:Default::default(),front:Default::default()};
   let mut f=Fight::default();
   f.start_banner=start_banner;
   f.cinematic.round_done=start_banner;
   f.actors[0]=Actor::new(0.,1.,crate::inventory::Weapon::Katana);
   f.actors[0].weapon_id="WPN_ITU_IPRAXHIM_MADE".into();
   f.cinematic.intro_selection=Some([Some(c),None]);
   f.cinematic.intro_age=Some(length(c)-2);

   let a=&f.actors[0];
   let selected_before_handoff=a.clip().to_owned();
   let boundary=length(c);
   let (_,_,opening_end)=itu_entry_at(a,c,&lib,boundary as f32-2.,1.).expect("opening endpoint");
   let (_,_,follow_start)=itu_entry_at(a,c,&lib,boundary as f32,1.).expect("StartIdleStance first frame");
   let seam_delta=follow_start[seam_heel]-opening_end[seam_heel];
   assert!(seam_delta.x.abs()<0.001&&seam_delta.z.abs()<0.001,"heel alignment: {seam_delta:?}");
   let end=intro_end(c);
   let (_,_,authored)=itu_entry_at(a,c,&lib,end as f32-2.,1.).expect("StartIdleStance endpoint");
   for _ in (boundary-2..end).step_by(2){
    assert!(intro_step_live(&mut f,&lib));
    assert!(!f.cinematic.itu_handoff_done);
    assert!(f.cinematic.fight_banner_age.is_none());
   }
   assert_eq!(f.cinematic.intro_age,Some(end));
   assert_eq!(intro_step_live(&mut f,&lib),start_banner);
   assert!(f.cinematic.itu_handoff_done);
   if start_banner{
    assert_eq!(f.cinematic.fight_banner_age,Some(0));
    for age in 1..crate::prefight::FIGHT_TICKS{
     assert!(intro_step_live(&mut f,&lib));
     assert_eq!(f.cinematic.fight_banner_age,Some(age));
    }
    assert!(!intro_step_live(&mut f,&lib));
   }
   let a=&mut f.actors[0];
   let held=crate::physics::presented(a,&lib,1.);
   let mut depth_reference=a.clone();
   for (node,(actual,expected)) in held.iter().zip(&authored).enumerate(){
    assert!(actual.distance(*expected)<0.001,"node {node} changed at handoff: {actual:?}, authored: {expected:?}");
   }

   crate::core::step_idle_animation_for_test(a,&lib);
   let source_move=crate::physics::source_move(a).expect("combat idle source move");
   assert_eq!(source_move,"LaidoKatanaIdle");
   let spec=crate::original_ai_state::spec(source_move,a.clip()).expect("combat idle declaration");
   assert_eq!(spec.first_frame,3);
   let clock=a.anim.source_clock().expect("combat idle clock started");
   let configured_frame=clock.start_tick() as f32*0.5;
   let requested_frame=a.anim.pose_tick(true)*0.5;
   let planned_event_index=crate::physics::native_event_index(a);
   crate::physics::advance(a,true,&lib);
   crate::physics::capture(a,&lib);
   let sampled_frame=crate::physics::sampled_move_frame(a);
   let sample_tick=crate::physics::sample_tick_for_test(a);
   let first_start=crate::physics::presented(a,&lib,0.);
   let first_end=crate::physics::presented(a,&lib,1.);
   for (node,(start,end)) in first_start.iter().zip(&first_end).enumerate(){
    assert!(start.distance(held[node])<0.001,"node {node} changed at first step start: {start:?}, held: {:?}",held[node]);
    assert!(end.is_finite(),"node {node} must stay finite on the first combat step");
   }

   // Subtract the same heel translation from every node to distinguish
   // a world translation from a change of the stance's shape.
   let heel_delta=first_end[heel]-held[heel];
   let other_heel_delta=first_end[seam_heel]-held[seam_heel];
   let pivot_delta=first_end[pivot]-held[pivot];
   let residual=held.iter().zip(&first_end).map(|(before,after)| {
    (*after-*before-heel_delta).length()
   }).fold(0.,f32::max);
   let mut max_pivot_depth_drift=pivot_delta.z.abs();
   let clip=a.clip();
   let mut trace=vec![trace_combat_idle_step(1,a,&held,&first_end,pivot,heel,seam_heel)];
   for tick in 2..=12{
    crate::core::step_idle_animation_for_test(a,&lib);
    crate::physics::advance(a,true,&lib);
    crate::physics::capture(a,&lib);
    let world=crate::physics::presented(a,&lib,1.);
    trace.push(trace_combat_idle_step(tick,a,&held,&world,pivot,heel,seam_heel));
    max_pivot_depth_drift=max_pivot_depth_drift.max((world[pivot].z-held[pivot].z).abs());
   }
   for _ in 0..12{
    crate::physics::advance(&mut depth_reference,true,&lib);
    crate::physics::capture(&mut depth_reference,&lib);
    let pivot_z=crate::physics::presented(&depth_reference,&lib,1.)[pivot].z;
    assert!((pivot_z-held[pivot].z).abs()<0.001,"idle projection reset the handed-off depth");
   }
   reports.push(serde_json::json!({
    "fight_banner":start_banner,
    "clip_before_handoff":selected_before_handoff,
    "start_idle_clip":follow.clip,
    "start_idle_ticks":length(follow)/2,
    "heel_seam_delta":seam_delta.to_array(),
    "clip":clip,
    "source_move":source_move,
    "xml_first_frame":spec.first_frame,
    "configured_frame_zero_based":configured_frame,
    "first_requested_frame_zero_based":requested_frame,
    "first_sampled_frame_zero_based":sampled_frame,
    "first_sample_tick":sample_tick,
    "first_planned_event_index":planned_event_index,
    "heel_delta":heel_delta.to_array(),
    "other_heel_delta":other_heel_delta.to_array(),
    "pivot_delta":pivot_delta.to_array(),
    "max_pivot_depth_drift_12_ticks":max_pivot_depth_drift,
    "trace_12_ticks":trace,
    "max_node_residual_after_heel_translation":residual,
   }));
  }
  let report=serde_json::json!({
   "authored_stances":compare_authored_stances(c,heel,pivot),
   "runtime":reports,
  });
  if let Some(path)=std::env::var_os("RF_ITU_FIRST_TICK_REPORT"){
   std::fs::write(path,report.to_string()).expect("write the first combat tick report");
  }
  println!("RF_ENTRY_FIRST_TICK {report}");
 }
 #[test]fn direct_handoff_entry_does_not_wait_for_idle_blend(){
  let c=data().itu_intro.as_ref().expect("verified Itu left declaration");
  let end=intro_end(c);
  assert_eq!(end,length(c)+38*6);

  let mut f=Fight::default();
  f.cinematic.intro_selection=Some([Some(c),None]);
  f.cinematic.intro_age=Some(end-2);
  assert!(intro_step(&mut f));
  assert_eq!(f.cinematic.intro_age,Some(end));
  assert!(!intro_step(&mut f));
  assert!(f.cinematic.intro_age.is_none());

  f.start_banner=true;
  f.cinematic.round_done=true;
  f.cinematic.intro_age=Some(end);
  assert!(intro_step(&mut f));
  assert_eq!(f.cinematic.fight_banner_age,Some(0));
 }
}
'''
# Exercise the exact live gate without requiring animation assets.
cinematic+="""
/// ROUND begins immediately after VS, including rounds without a VS screen.
/// Existing input guards remain active because intro_age is not consumed.
pub(crate) fn round_visible(f:&Fight)->bool{
 f.ready&&f.vs_left==0&&f.start_banner&&f.cinematic.intro_age.is_some()&&!f.cinematic.round_done&&!f.ended
}
/// Consume exactly one fixed tick of the VS interval. The core returns on
/// the last VS tick too, so ROUND is visible immediately at its boundary.
pub(crate) fn advance_vs(f:&mut Fight)->bool{
 if f.vs_left==0{return false;}
 f.vs_left-=1;
 true
}
/// Suppress presentation only. Preserve every pre-existing hidden state.
pub(crate) fn entry_visibility(f:&Fight,base:Visibility)->Visibility{
 if round_visible(f){Visibility::Hidden}else{base}
}
""";
cinematic+="""
#[cfg(test)]
mod fight_entry_gate_tests{
 use super::*;
 fn report_handoff_case(index:usize,weapon:&str){
  println!("RF_BOSS_ENTRY_TESTED {}",serde_json::json!([index,weapon]));
 }
 #[test]fn lynx_sf3_replay_starts_on_its_right_source_frame(){
   use crate::{campaign::Session,content::Content,input::Controls,profile::Profile};
   let content=Content::load();
   let index=content.fights.iter().position(|stage|stage.kind=="BOSSES_REPLAYABLE"&&
    stage.battle_attrs.get("Alias").is_some_and(|alias|alias=="BOSS_LYNX_SF3"))
    .expect("Lynx SF3 replay in the battle catalog");
   let stage=&content.fights[index];
   let mut session=Session::default();
   let mut f=Fight::default();
   let mut controls=Controls::default();
   crate::campaign::begin(&mut session,&Profile::default(),&content,&mut f,&mut controls,Some(index),&stage.kind);
   assert!(f.cinematic.lynx_replay);
   assert_eq!(f.actors[1].weapon_id,"WEAPON_NAMESTEALER");
   f.cinematic.round_done=true;
   assert!(intro_step(&mut f));
   let c=selected_intro(&f,1).expect("right Lynx opening");
   assert!(std::ptr::eq(c,data().lynx_replay_right.as_ref().expect("verified Lynx source")));
   assert_eq!(c.first-1,4);
   assert_eq!(c.end,99);
   assert_eq!(stride(c),6);
   let points=&data().clips[&c.clip];
   assert_ne!(points[3],points[4]);
   let base=Frame{page:0,rect:[0.;4],offset:[0.;2],size:[0.;2],points:vec![[0.;2];67]};
   let (frame,_)=pose(c,0.,&base,true);
   assert_eq!(frame.points.as_slice(),&points[4][..67]);
   assert!(!round_intro(&f,0).is_some_and(|left|std::ptr::eq(left,c)));

   // Require the original 41-frame follow-up and verify the actual
   // endpoint transfer, not merely the presence of the source metadata.
   let (follow,heel)=lynx_follow_up(c).expect("source-verified Lynx idle binding");
   assert_eq!(follow.clip,"lynx_st_id");
   assert_eq!(crate::original_absolute_pose::frame_count(&follow.clip),Some(41));
   assert_eq!(heel,crate::original_transition_xml::standard_node("NHeel_2").unwrap());
   assert_eq!(length(c),570);
   assert_eq!(length(follow),240);
   assert_eq!(intro_end(c),810);
   let mut db:crate::assets::ClipDb=serde_json::from_str(include_str!("../assets/fight/clips.json")).unwrap();
   crate::equipment::add_clips(&mut db);
   crate::ragdoll::add_clips(&mut db);
   crate::magic_casts::add_clips(&mut db);
   let lib=Library{db,pages:vec![],bg:Default::default(),front:Default::default()};
   // Use an interior root to isolate the authored X/Z seam from arena clamping.
   f.actors[1].x=0.;
   f.cinematic.intro_selection=Some([None,Some(c)]);
   f.cinematic.intro_age=Some(length(c)-2);
   let a=&f.actors[1];
   let (_,_,last)=lynx_entry_at(a,c,&lib,length(c) as f32-2.,1.).expect("opening terminal pose");
   let (_,_,first)=lynx_entry_at(a,c,&lib,length(c) as f32,1.).expect("idle initial pose");
   let delta=first[heel]-last[heel];
   assert!(delta.x.abs()<0.001&&delta.z.abs()<0.001,"Lynx seam: {delta:?}");
   let end=intro_end(c);
   let (_,_,expected)=lynx_entry_at(a,c,&lib,end as f32-2.,1.).unwrap();
   let (_,_,previous)=lynx_entry_at(a,c,&lib,end as f32-4.,1.).unwrap();
   for _ in (length(c)-2..end).step_by(2){
    assert!(intro_step_live(&mut f,&lib));
    assert!(!f.cinematic.lynx_handoff_done);
   }
   assert_eq!(f.cinematic.intro_age,Some(end));
   let start_banner=f.start_banner;
   assert_eq!(intro_step_live(&mut f,&lib),start_banner);
   assert!(f.cinematic.lynx_handoff_done);
   let held=crate::physics::presented(&f.actors[1],&lib,1.);
   assert_eq!(expected.len(),67);
   for (node,(actual,wanted)) in held.iter().zip(&expected).enumerate(){
    assert!(actual.distance(*wanted)<0.001,"Lynx handoff node {node}: {actual:?} != {wanted:?}");
   }
   assert!(previous.iter().all(|p|p.is_finite()));
    assert!(crate::physics::lynx_intro_history_matches(&f.actors[1],&expected,&previous));
    if start_banner{
     for _ in 1..crate::prefight::FIGHT_TICKS{
      assert!(intro_step_live(&mut f,&lib));
     }
     assert!(!intro_step_live(&mut f,&lib));
    }
    let pivot=crate::original_transition_xml::standard_node("NPivot").unwrap();
    let other_heel=crate::original_transition_xml::standard_node("NHeel_1").unwrap();
    let a=&mut f.actors[1];
    let mut trace=Vec::new();
    let mut prior=held;
    for tick in 1..=12{
     crate::core::step_idle_animation_for_test(a,&lib);
     crate::physics::advance(a,true,&lib);
     crate::physics::capture(a,&lib);
     let start=crate::physics::presented(a,&lib,0.);
     let world=crate::physics::presented(a,&lib,1.);
     let max_start_error=start.iter().zip(&prior).map(|(p,q)|p.distance(*q)).fold(0.,f32::max);
     if tick==1{assert!(max_start_error<0.001,"Lynx first combat sample reset: {max_start_error}");}
     assert!(start.iter().chain(&world).all(|p|p.is_finite()),"nonfinite Lynx pose at tick {tick}");
     let heel_delta=world[heel]-prior[heel];
     let max_shape_delta=world.iter().zip(&prior).map(|(p,q)|(*p-*q-heel_delta).length()).fold(0.,f32::max);
     trace.push(serde_json::json!({"tick":tick,"clip":a.clip(),"source_move":crate::physics::source_move(a),
      "sampled_frame":crate::physics::sampled_move_frame(a),"max_start_error":max_start_error,
      "pivot_delta":(world[pivot]-prior[pivot]).to_array(),"heel_2_delta":heel_delta.to_array(),
      "heel_1_delta":(world[other_heel]-prior[other_heel]).to_array(),"max_shape_delta":max_shape_delta}));
     prior=world;
    }
    println!("RF_LYNX_SF3_FIRST_TICKS {}",serde_json::json!({"fight_banner":start_banner,"nodes":67,"trace":trace}));
   report_handoff_case(index,&f.actors[1].weapon_id);
   println!("RF_LYNX_SF3_HANDOFF nodes=67 seam={:?} physical_ticks={}",delta,intro_end(c)/2);

   bind_boss_replay_intro(&mut f,None);
   let ordinary=round_intro(&f,1).expect("ordinary Lynx opening");
   assert!(std::ptr::eq(ordinary,&data().families["Lynx"]["right"]));
   crate::equipment::equip(&mut f.actors[1],"WEAPON_LYNX_CLAWS".into(),String::new(),String::new(),String::new());
   bind_boss_replay_intro(&mut f,Some(stage));
   assert_eq!(round_intro(&f,1).map(|c|c.name.as_str()),Some("ClawsStartStance-Right"));
 }
 #[test]fn hermit_right_source_chain_holds_all_standard_nodes(){
   let c=data().hermit_intro_right.as_ref().expect("verified Sai/Hermit right declaration");
   let (follow,heel)=hermit_follow_up(c).expect("verified Sai/Hermit idle declaration");
   assert_eq!((length(c),length(follow),intro_end(c)),(216,246,462));
   let mut db:crate::assets::ClipDb=serde_json::from_str(include_str!("../assets/fight/clips.json")).unwrap();
   crate::equipment::add_clips(&mut db);
   crate::ragdoll::add_clips(&mut db);
   crate::magic_casts::add_clips(&mut db);
   let lib=Library{db,pages:vec![],bg:Default::default(),front:Default::default()};
   // Exercise the common source sampler and fixed-step endpoint transfer.
   // Campaign identity and normal idle continuation require separate coverage.
   let mut f=Fight::default();
   f.actors[1]=Actor::new(0.,-1.,crate::inventory::Weapon::Katana);
   f.cinematic.round_done=true;
   f.cinematic.intro_selection=Some([None,Some(c)]);
   f.cinematic.intro_age=Some(length(c)-2);
   let a=&f.actors[1];
   let (_,_,last)=standard_entry_at(a,c,follow,heel,&lib,length(c) as f32-2.,1.).unwrap();
   let (_,_,first)=standard_entry_at(a,c,follow,heel,&lib,length(c) as f32,1.).unwrap();
   let delta=first[heel]-last[heel];
   assert!(delta.x.abs()<0.001&&delta.z.abs()<0.001,"Hermit X/Z seam: {delta:?}");
   let end=intro_end(c);
   let (_,_,now)=standard_entry_at(a,c,follow,heel,&lib,end as f32-2.,1.).unwrap();
   let (_,_,prev)=standard_entry_at(a,c,follow,heel,&lib,end as f32-4.,1.).unwrap();
   for _ in (length(c)-2..end).step_by(2){
    assert!(intro_step_live(&mut f,&lib));
    assert!(!f.cinematic.hermit_handoff_done);
   }
   let _=intro_step_live(&mut f,&lib);
   assert!(f.cinematic.hermit_handoff_done);
   assert!(crate::physics::lynx_intro_history_matches(&f.actors[1],&now,&prev));
   let held=crate::physics::presented(&f.actors[1],&lib,1.);
   for (node,(actual,expected)) in held.iter().zip(&now).enumerate(){
    assert!(actual.distance(*expected)<0.001,"Hermit endpoint node {node}");
   }
   println!("RF_HERMIT_ENTRY_HANDOFF nodes=67 seam={:?} physical_ticks={}",delta,end/2);
 }
 #[test]fn hermit_campaign_right_entry_and_first_combat_ticks(){
   use crate::{campaign::Session,content::Content,input::Controls,profile::Profile};
   let content=Content::load();
   let source=data().hermit_intro_right.as_ref().expect("verified Hermit source");
   let (follow,heel)=hermit_follow_up(source).unwrap();
   assert!(!data().hermit_weapon_ids.is_empty(),"no original HermitSwords equipment IDs");
   let mut candidates=Vec::new();
   let mut selected=None;
   for (index,stage) in content.fights.iter().enumerate(){
    if !matches!(stage.kind.as_str(),"BOSS"|"BOSSES"|"BOSSES_REPLAYABLE"){continue}
    let mut session=Session::default();
    let mut f=Fight::default();
    let mut controls=Controls::default();
    crate::campaign::begin(&mut session,&Profile::default(),&content,&mut f,&mut controls,Some(index),&stage.kind);
    let id=f.actors[1].weapon_id.clone();
    if !data().hermit_weapon_ids.contains(&id){continue}
    let alias=stage.battle_attrs.get("Alias").cloned().unwrap_or_default();
    let legacy=intro(&f.actors[1],1).map(|c|c.name.clone());
    let resolved=select_intro(&f,1);
    let bound=resolved.is_some_and(|c|std::ptr::eq(c,source));
    candidates.push(serde_json::json!({"index":index,"alias":alias,"kind":stage.kind,
      "weapon":id,"legacy":legacy,"selected":resolved.map(|c|c.name.as_str()),"bound":bound}));
    if bound&&selected.is_none(){selected=Some((index,f));}
   }
   println!("RF_HERMIT_CAMPAIGN_SELECTION {}",serde_json::json!({"candidates":candidates}));
   let (index,mut f)=selected.expect("at least one actual boss encounter with verified HermitSwords entry");
   let mut db:crate::assets::ClipDb=serde_json::from_str(include_str!("../assets/fight/clips.json")).unwrap();
   crate::equipment::add_clips(&mut db);
   crate::ragdoll::add_clips(&mut db);
   crate::magic_casts::add_clips(&mut db);
   let lib=Library{db,pages:vec![],bg:Default::default(),front:Default::default()};
   f.cinematic.round_done=true;
   // Let the production selector freeze the entry instead of injecting a clip.
   assert!(intro_step_live(&mut f,&lib));
   assert!(selected_intro(&f,1).is_some_and(|c|std::ptr::eq(c,source)));
   let end=intro_end(source);
   let (_,_,now)=standard_entry_at(&f.actors[1],source,follow,heel,&lib,end as f32-2.,1.).unwrap();
   let (_,_,prev)=standard_entry_at(&f.actors[1],source,follow,heel,&lib,end as f32-4.,1.).unwrap();
   while f.cinematic.intro_age.is_some_and(|age|age<end){
    assert!(intro_step_live(&mut f,&lib));
   }
   let _=intro_step_live(&mut f,&lib);
   assert!(f.cinematic.hermit_handoff_done);
   assert!(crate::physics::lynx_intro_history_matches(&f.actors[1],&now,&prev));
   // The other fighter may have a longer introduction. Drain the actual
   // remaining stage gate and FIGHT banner before advancing combat physics.
   for _ in 0..2000{
    if !intro_step_live(&mut f,&lib){break}
   }
   assert!(f.cinematic.intro_age.is_none());
   let a=&mut f.actors[1];
   let pivot=crate::original_transition_xml::standard_node("NPivot").unwrap();
   let other_heel=crate::original_transition_xml::standard_node("NHeel_1").unwrap();
   let mut prior=crate::physics::presented(a,&lib,1.);
   let mut trace=Vec::new();
   for tick in 1..=12{
    crate::core::step_idle_animation_for_test(a,&lib);
    crate::physics::advance(a,true,&lib);
    crate::physics::capture(a,&lib);
    let start=crate::physics::presented(a,&lib,0.);
    let world=crate::physics::presented(a,&lib,1.);
    let max_start_error=start.iter().zip(&prior).map(|(p,q)|p.distance(*q)).fold(0.,f32::max);
    if tick==1{assert!(max_start_error<0.001,"Hermit first combat sample reset: {max_start_error}");}
    assert!(start.iter().chain(&world).all(|p|p.is_finite()),"nonfinite Hermit pose at tick {tick}");
    let heel_delta=world[heel]-prior[heel];
    let max_shape_delta=world.iter().zip(&prior).map(|(p,q)|(*p-*q-heel_delta).length()).fold(0.,f32::max);
    trace.push(serde_json::json!({"tick":tick,"clip":a.clip(),"source_move":crate::physics::source_move(a),
      "sampled_frame":crate::physics::sampled_move_frame(a),"max_start_error":max_start_error,
      "pivot_delta":(world[pivot]-prior[pivot]).to_array(),"heel_2_delta":heel_delta.to_array(),
      "heel_1_delta":(world[other_heel]-prior[other_heel]).to_array(),"max_shape_delta":max_shape_delta}));
    prior=world;
   }
   report_handoff_case(index,&a.weapon_id);
   println!("RF_HERMIT_CAMPAIGN_FIRST_TICKS {}",serde_json::json!({"index":index,"weapon":a.weapon_id,"nodes":67,"trace":trace}));
 }
 #[test]fn shared_claws_replay_handoff_preserves_live_history(){
   use crate::{campaign::Session,content::Content,input::Controls,profile::Profile};
   let source=data().claws_intro_right.as_ref().expect("verified Claws right declaration");
   let (follow,heel)=claws_follow_up(source).expect("verified Claws idle declaration");
   assert_eq!((source.first,source.end,source.mid,follow.first,follow.end,follow.mid),(5,47,2,4,48,2));
   let content=Content::load();
   let mut db:crate::assets::ClipDb=serde_json::from_str(include_str!("../assets/fight/clips.json")).unwrap();
   crate::equipment::add_clips(&mut db);crate::ragdoll::add_clips(&mut db);crate::magic_casts::add_clips(&mut db);
   let lib=Library{db,pages:vec![],bg:Default::default(),front:Default::default()};
   for (alias,weapon) in [
    ("BOSS_NIGHTMARE_OF_THE_FOREST","WEAPON_BP_S1_GUARDIAN"),
    ("BOSS_JAGUAR_RF2","WEAPON_JAGUAR_CLAWS"),
    ("BOSS_TZIMITZIL","WEAPON_TZIMITZIL_CLAWS"),
    ("BOSS_LYNX","WEAPON_LYNX_CLAWS"),
    ("BLACKNESS","WEAPON_REAL_CLAWS"),
    ("RAIDBOSS_Tenebris","WEAPON_LYNX_CLAWS"),
   ]{
    let mut matched=None;
    for (index,stage) in content.fights.iter().enumerate().filter(|(_,s)|s.battle_attrs.get("Alias").is_some_and(|v|v==alias)){
     let mut session=Session::default();let mut f=Fight::default();let mut controls=Controls::default();
     crate::campaign::begin(&mut session,&Profile::default(),&content,&mut f,&mut controls,Some(index),&stage.kind);
     if f.actors[1].weapon_id==weapon{matched=Some((index,f));break}
    }
    let (index,mut f)=matched.unwrap_or_else(||panic!("missing playable shared Claws loadout {alias} {weapon}"));
    assert!(matches!(crate::equipment::family(&f.actors[1]),"Claws"|"SteelClaws"|"ShockerClaws"));
    assert!(select_intro(&f,1).is_some_and(|c|std::ptr::eq(c,source)),"{alias} selected another entry");
    f.cinematic.round_done=true;
    assert!(intro_step_live(&mut f,&lib));
    let end=intro_end(source);
    let (_,_,last)=claws_entry_at(&f.actors[1],source,&lib,length(source) as f32-2.,1.).unwrap();
    let (_,_,first)=claws_entry_at(&f.actors[1],source,&lib,length(source) as f32,1.).unwrap();
    let seam=first[heel]-last[heel];
    assert!(seam.x.abs()<0.001&&seam.z.abs()<0.001,"{alias} X/Z seam: {seam:?}");
    let (_,_,now)=claws_entry_at(&f.actors[1],source,&lib,end as f32-2.,1.).unwrap();
    let (_,_,prev)=claws_entry_at(&f.actors[1],source,&lib,end as f32-4.,1.).unwrap();
    while f.cinematic.intro_age.is_some_and(|age|age<end){assert!(intro_step_live(&mut f,&lib));}
    let _=intro_step_live(&mut f,&lib);
    assert!(f.cinematic.claws_handoff_done,"{alias} no handoff");
    assert!(crate::physics::lynx_intro_history_matches(&f.actors[1],&now,&prev),"{alias} history mismatch");
    for _ in 0..2000{if !intro_step_live(&mut f,&lib){break}}
    assert!(f.cinematic.intro_age.is_none());
    let a=&mut f.actors[1];
    let mut prior=crate::physics::presented(a,&lib,1.);
    for tick in 1..=12{
     crate::core::step_idle_animation_for_test(a,&lib);crate::physics::advance(a,true,&lib);crate::physics::capture(a,&lib);
     let start=crate::physics::presented(a,&lib,0.);let world=crate::physics::presented(a,&lib,1.);
     let err=start.iter().zip(&prior).map(|(p,q)|p.distance(*q)).fold(0.,f32::max);
     if tick==1{assert!(err<0.001,"{alias} first combat sample reset: {err}");}
     assert!(start.iter().chain(&world).all(|p|p.is_finite()));
     prior=world;
    }
    report_handoff_case(index,weapon);
    println!("RF_SHARED_CLAWS_LIVE_HANDOFF alias={alias} weapon={weapon} nodes=67 seam={seam:?} combat_ticks=12");
   }
 }
 #[test]fn shared_axes_replay_handoff_preserves_live_history(){
   use crate::{campaign::Session,content::Content,input::Controls,profile::Profile};
   let source=data().axes_intro_right.as_ref().expect("verified Axes right declaration");
   let (follow,heel)=axes_follow_up(source).expect("verified Axes idle declaration");
   assert_eq!((source.first,source.mid,follow.first,follow.end,follow.mid),(5,2,3,42,2));
   let content=Content::load();
   let mut db:crate::assets::ClipDb=serde_json::from_str(include_str!("../assets/fight/clips.json")).unwrap();
   crate::equipment::add_clips(&mut db);crate::ragdoll::add_clips(&mut db);crate::magic_casts::add_clips(&mut db);
   let lib=Library{db,pages:vec![],bg:Default::default(),front:Default::default()};
   for (alias,weapon) in [
    ("BOSS_ANCIENT","WEAPON_SECTIONAL_SCYTHE"),
    ("BOSS_BUTCHER","WEAPON_BUTCHER_KNIVES"),
    ("RAIDBOSS_Hoaxen","WEAPON_SUPER_AXES"),
    ("RAIDBOSS_Hunger","WEAPON_HUNGER"),
   ]{
    let mut matched=None;
    for (index,stage) in content.fights.iter().enumerate().filter(|(_,s)|s.battle_attrs.get("Alias").is_some_and(|v|v==alias)){
     let mut session=Session::default();let mut f=Fight::default();let mut controls=Controls::default();
     crate::campaign::begin(&mut session,&Profile::default(),&content,&mut f,&mut controls,Some(index),&stage.kind);
     if f.actors[1].weapon_id==weapon{matched=Some((index,f));break}
    }
    let (index,mut f)=matched.unwrap_or_else(||panic!("missing playable shared Axes loadout {alias} {weapon}"));
    assert!(matches!(crate::equipment::family(&f.actors[1]),"Axes"|"ButcherKnives"|"DoubleScythe"|"ElectroHammers"));
    assert!(select_intro(&f,1).is_some_and(|c|std::ptr::eq(c,source)),"{alias} selected another entry");
    f.cinematic.round_done=true;
    assert!(intro_step_live(&mut f,&lib));
    let end=intro_end(source);
    let (_,_,last)=axes_entry_at(&f.actors[1],source,&lib,length(source) as f32-2.,1.).unwrap();
    let (_,_,first)=axes_entry_at(&f.actors[1],source,&lib,length(source) as f32,1.).unwrap();
    let seam=first[heel]-last[heel];
    assert!(seam.x.abs()<0.001&&seam.z.abs()<0.001,"{alias} X/Z seam: {seam:?}");
    let (_,_,now)=axes_entry_at(&f.actors[1],source,&lib,end as f32-2.,1.).unwrap();
    let (_,_,prev)=axes_entry_at(&f.actors[1],source,&lib,end as f32-4.,1.).unwrap();
    while f.cinematic.intro_age.is_some_and(|age|age<end){assert!(intro_step_live(&mut f,&lib));}
    let _=intro_step_live(&mut f,&lib);
    assert!(f.cinematic.axes_handoff_done,"{alias} no handoff");
    assert!(crate::physics::lynx_intro_history_matches(&f.actors[1],&now,&prev),"{alias} history mismatch");
    for _ in 0..2000{if !intro_step_live(&mut f,&lib){break}}
    assert!(f.cinematic.intro_age.is_none());
    let a=&mut f.actors[1];
    let mut prior=crate::physics::presented(a,&lib,1.);
    for tick in 1..=12{
     crate::core::step_idle_animation_for_test(a,&lib);crate::physics::advance(a,true,&lib);crate::physics::capture(a,&lib);
     let start=crate::physics::presented(a,&lib,0.);let world=crate::physics::presented(a,&lib,1.);
     let err=start.iter().zip(&prior).map(|(p,q)|p.distance(*q)).fold(0.,f32::max);
     if tick==1{assert!(err<0.001,"{alias} first combat sample reset: {err}");}
     assert!(start.iter().chain(&world).all(|p|p.is_finite()));
     prior=world;
    }
    report_handoff_case(index,weapon);
    println!("RF_SHARED_AXES_LIVE_HANDOFF alias={alias} weapon={weapon} nodes=67 seam={seam:?} combat_ticks=12");
   }
 }
 #[test]fn shared_spear_replay_handoff_preserves_live_history(){
   use crate::{campaign::Session,content::Content,input::Controls,profile::Profile};
   let source=data().spear_intro_right.as_ref().expect("verified Spear right declaration");
   let (follow,heel)=spear_follow_up(source).expect("verified Spear idle declaration");
   assert_eq!((source.first,source.mid,follow.first,follow.end,follow.mid),(5,2,3,42,2));
   let content=Content::load();
   let mut db:crate::assets::ClipDb=serde_json::from_str(include_str!("../assets/fight/clips.json")).unwrap();
   crate::equipment::add_clips(&mut db);crate::ragdoll::add_clips(&mut db);crate::magic_casts::add_clips(&mut db);
   let lib=Library{db,pages:vec![],bg:Default::default(),front:Default::default()};
   for (alias,weapon) in [
    ("RAIDBOSS_Arkhos","WEAPON_SUPER_SPEAR"),
    ("BOSS_SENTINEL","WEAPON_C2_Z3_SENTINEL_SPEAR"),
    ("BOSS_ARROW_RF2","WEAPON_SILVER_SPEAR"),
    ("BOSS_WASP","WEAPON_WASP_NAGINATA"),
   ]{
    let mut matched=None;
    for (index,stage) in content.fights.iter().enumerate().filter(|(_,s)|s.battle_attrs.get("Alias").is_some_and(|v|v==alias)){
     let mut session=Session::default();let mut f=Fight::default();let mut controls=Controls::default();
     crate::campaign::begin(&mut session,&Profile::default(),&content,&mut f,&mut controls,Some(index),&stage.kind);
     if f.actors[1].weapon_id==weapon{matched=Some((index,f));break}
    }
    let (index,mut f)=matched.unwrap_or_else(||panic!("missing playable shared Spear loadout {alias} {weapon}"));
    assert!(matches!(crate::equipment::family(&f.actors[1]),"Spear"|"Naginata"|"Trident"|"MagariYari"|"GuanDao"));
    assert!(select_intro(&f,1).is_some_and(|c|std::ptr::eq(c,source)),"{alias} selected another entry");
    f.cinematic.round_done=true;
    assert!(intro_step_live(&mut f,&lib));
    let end=intro_end(source);
    let (_,_,last)=spear_entry_at(&f.actors[1],source,&lib,length(source) as f32-2.,1.).unwrap();
    let (_,_,first)=spear_entry_at(&f.actors[1],source,&lib,length(source) as f32,1.).unwrap();
    let seam=first[heel]-last[heel];
    assert!(seam.x.abs()<0.001&&seam.z.abs()<0.001,"{alias} X/Z seam: {seam:?}");
    let (_,_,now)=spear_entry_at(&f.actors[1],source,&lib,end as f32-2.,1.).unwrap();
    let (_,_,prev)=spear_entry_at(&f.actors[1],source,&lib,end as f32-4.,1.).unwrap();
    while f.cinematic.intro_age.is_some_and(|age|age<end){assert!(intro_step_live(&mut f,&lib));}
    let _=intro_step_live(&mut f,&lib);
    assert!(f.cinematic.spear_handoff_done,"{alias} no handoff");
    assert!(crate::physics::lynx_intro_history_matches(&f.actors[1],&now,&prev),"{alias} history mismatch");
    for _ in 0..2000{if !intro_step_live(&mut f,&lib){break}}
    assert!(f.cinematic.intro_age.is_none());
    let a=&mut f.actors[1];
    let mut prior=crate::physics::presented(a,&lib,1.);
    for tick in 1..=12{
     crate::core::step_idle_animation_for_test(a,&lib);crate::physics::advance(a,true,&lib);crate::physics::capture(a,&lib);
     let start=crate::physics::presented(a,&lib,0.);let world=crate::physics::presented(a,&lib,1.);
     let err=start.iter().zip(&prior).map(|(p,q)|p.distance(*q)).fold(0.,f32::max);
     if tick==1{assert!(err<0.001,"{alias} first combat sample reset: {err}");}
     assert!(start.iter().chain(&world).all(|p|p.is_finite()));
     prior=world;
    }
    report_handoff_case(index,weapon);
    println!("RF_SHARED_SPEAR_LIVE_HANDOFF alias={alias} weapon={weapon} nodes=67 seam={seam:?} combat_ticks=12");
   }
 }
 #[test]fn shared_two_handed_replay_handoff_preserves_live_history(){
   use crate::{campaign::Session,content::Content,input::Controls,profile::Profile};
   let source=data().two_handed_intro_right.as_ref().expect("verified TwoHanded right declaration");
   let (follow,heel)=two_handed_follow_up(source).expect("verified TwoHanded idle declaration");
   assert_eq!((source.first,source.mid,follow.first,follow.end,follow.mid),(5,2,3,50,2));
   let content=Content::load();
   let mut db:crate::assets::ClipDb=serde_json::from_str(include_str!("../assets/fight/clips.json")).unwrap();
   crate::equipment::add_clips(&mut db);crate::ragdoll::add_clips(&mut db);crate::magic_casts::add_clips(&mut db);
   let lib=Library{db,pages:vec![],bg:Default::default(),front:Default::default()};
   for (alias,weapon) in [
    ("BOSS_CAMERA","WEAPON_BP_S4_SCRIPTWRITER"),
    ("BOSS_SKANDA","WEAPON_BP_S2_SKANDA"),
    ("BOSS_FROSTELLE_RF2","NY20_WEAPON_MACE"),
    ("RAIDBOSS_Mushroom","WEAPON_TWO_HANDED_CUDGEL"),
   ]{
    let mut matched=None;
    for (index,stage) in content.fights.iter().enumerate().filter(|(_,s)|s.battle_attrs.get("Alias").is_some_and(|v|v==alias)){
     let mut session=Session::default();let mut f=Fight::default();let mut controls=Controls::default();
     crate::campaign::begin(&mut session,&Profile::default(),&content,&mut f,&mut controls,Some(index),&stage.kind);
     if f.actors[1].weapon_id==weapon{matched=Some((index,f));break}
    }
    let (index,mut f)=matched.unwrap_or_else(||panic!("missing playable shared TwoHanded loadout {alias} {weapon}"));
    assert!(matches!(crate::equipment::family(&f.actors[1]),"TwoHanded"|"TwoHandedBlunt"|"Cudgel"));
    assert!(select_intro(&f,1).is_some_and(|c|std::ptr::eq(c,source)),"{alias} selected another entry");
    f.cinematic.round_done=true;
    assert!(intro_step_live(&mut f,&lib));
    let end=intro_end(source);
    let (_,_,last)=two_handed_entry_at(&f.actors[1],source,&lib,length(source) as f32-2.,1.).unwrap();
    let (_,_,first)=two_handed_entry_at(&f.actors[1],source,&lib,length(source) as f32,1.).unwrap();
    let seam=first[heel]-last[heel];
    assert!(seam.x.abs()<0.001&&seam.z.abs()<0.001,"{alias} X/Z seam: {seam:?}");
    let (_,_,now)=two_handed_entry_at(&f.actors[1],source,&lib,end as f32-2.,1.).unwrap();
    let (_,_,prev)=two_handed_entry_at(&f.actors[1],source,&lib,end as f32-4.,1.).unwrap();
    while f.cinematic.intro_age.is_some_and(|age|age<end){assert!(intro_step_live(&mut f,&lib));}
    let _=intro_step_live(&mut f,&lib);
    assert!(f.cinematic.two_handed_handoff_done,"{alias} no handoff");
    assert!(crate::physics::lynx_intro_history_matches(&f.actors[1],&now,&prev),"{alias} history mismatch");
    for _ in 0..2000{if !intro_step_live(&mut f,&lib){break}}
    assert!(f.cinematic.intro_age.is_none());
    let a=&mut f.actors[1];
    let mut prior=crate::physics::presented(a,&lib,1.);
    for tick in 1..=12{
     crate::core::step_idle_animation_for_test(a,&lib);crate::physics::advance(a,true,&lib);crate::physics::capture(a,&lib);
     let start=crate::physics::presented(a,&lib,0.);let world=crate::physics::presented(a,&lib,1.);
     let err=start.iter().zip(&prior).map(|(p,q)|p.distance(*q)).fold(0.,f32::max);
     if tick==1{assert!(err<0.001,"{alias} first combat sample reset: {err}");}
     assert!(start.iter().chain(&world).all(|p|p.is_finite()));
     prior=world;
    }
    report_handoff_case(index,weapon);
    println!("RF_SHARED_TWO_HANDED_LIVE_HANDOFF alias={alias} weapon={weapon} nodes=67 seam={seam:?} combat_ticks=12");
   }
 }
 #[test]fn shared_katana_replay_handoff_preserves_live_history(){
   use crate::{campaign::Session,content::Content,input::Controls,profile::Profile};
   let source=data().katana_intro_right.as_ref().expect("verified Katana right declaration");
   let (follow,heel)=katana_follow_up(source).expect("verified Katana idle declaration");
   assert_eq!((source.first,source.mid,follow.first,follow.end,follow.mid),(5,2,3,40,2));
   let content=Content::load();
   let mut db:crate::assets::ClipDb=serde_json::from_str(include_str!("../assets/fight/clips.json")).unwrap();
   crate::equipment::add_clips(&mut db);crate::ragdoll::add_clips(&mut db);crate::magic_casts::add_clips(&mut db);
   let lib=Library{db,pages:vec![],bg:Default::default(),front:Default::default()};
   for (alias,weapon) in [
    ("BOSS_LUCIUS","WEAPON_GOLDEN_KATANA"),
    ("BOSS_PHOENIX","WEAPON_RAID_VOLCANO_SET"),
    ("BOSS_SAMURAI","WEAPON_SHOGUN_KATANA"),
    ("BOSS_SENSEI","WEAPON_SENSEI"),
   ]{
    let mut matched=None;
    for (index,stage) in content.fights.iter().enumerate().filter(|(_,s)|s.battle_attrs.get("Alias").is_some_and(|v|v==alias)){
     let mut session=Session::default();let mut f=Fight::default();let mut controls=Controls::default();
     crate::campaign::begin(&mut session,&Profile::default(),&content,&mut f,&mut controls,Some(index),&stage.kind);
     if f.actors[1].weapon_id==weapon{matched=Some((index,f));break}
    }
    let (index,mut f)=matched.unwrap_or_else(||panic!("missing playable shared Katana loadout {alias} {weapon}"));
    assert!(matches!(crate::equipment::family(&f.actors[1]),"Katana"|"NinjaSword"|"ShogunKatana"));
    assert!(select_intro(&f,1).is_some_and(|c|std::ptr::eq(c,source)),"{alias} selected another entry");
    f.cinematic.round_done=true;
    assert!(intro_step_live(&mut f,&lib));
    let end=intro_end(source);
    let (_,_,last)=katana_entry_at(&f.actors[1],source,&lib,length(source) as f32-2.,1.).unwrap();
    let (_,_,first)=katana_entry_at(&f.actors[1],source,&lib,length(source) as f32,1.).unwrap();
    let seam=first[heel]-last[heel];
    assert!(seam.x.abs()<0.001&&seam.z.abs()<0.001,"{alias} X/Z seam: {seam:?}");
    let (_,_,now)=katana_entry_at(&f.actors[1],source,&lib,end as f32-2.,1.).unwrap();
    let (_,_,prev)=katana_entry_at(&f.actors[1],source,&lib,end as f32-4.,1.).unwrap();
    while f.cinematic.intro_age.is_some_and(|age|age<end){assert!(intro_step_live(&mut f,&lib));}
    let _=intro_step_live(&mut f,&lib);
    assert!(f.cinematic.katana_handoff_done,"{alias} no handoff");
    assert!(crate::physics::lynx_intro_history_matches(&f.actors[1],&now,&prev),"{alias} history mismatch");
    for _ in 0..2000{if !intro_step_live(&mut f,&lib){break}}
    assert!(f.cinematic.intro_age.is_none());
    let a=&mut f.actors[1];
    let mut prior=crate::physics::presented(a,&lib,1.);
    for tick in 1..=12{
     crate::core::step_idle_animation_for_test(a,&lib);crate::physics::advance(a,true,&lib);crate::physics::capture(a,&lib);
     let start=crate::physics::presented(a,&lib,0.);let world=crate::physics::presented(a,&lib,1.);
     let err=start.iter().zip(&prior).map(|(p,q)|p.distance(*q)).fold(0.,f32::max);
     if tick==1{assert!(err<0.001,"{alias} first combat sample reset: {err}");}
     assert!(start.iter().chain(&world).all(|p|p.is_finite()));
     prior=world;
    }
    report_handoff_case(index,weapon);
    println!("RF_SHARED_KATANA_LIVE_HANDOFF alias={alias} weapon={weapon} nodes=67 seam={seam:?} combat_ticks=12");
   }
 }
 #[test]fn shared_hunter_claws_replay_handoff_preserves_live_history(){
   use crate::{campaign::Session,content::Content,input::Controls,profile::Profile};
   let source=data().hunter_claws_intro_right.as_ref().expect("verified HunterClaws right declaration");
   let (follow,heel)=hunter_claws_follow_up(source).expect("verified HunterClaws idle declaration");
   assert_eq!((source.first,source.mid,follow.first,follow.end,follow.mid),(5,2,4,48,2));
   let content=Content::load();
   let mut db:crate::assets::ClipDb=serde_json::from_str(include_str!("../assets/fight/clips.json")).unwrap();
   crate::equipment::add_clips(&mut db);crate::ragdoll::add_clips(&mut db);crate::magic_casts::add_clips(&mut db);
   let lib=Library{db,pages:vec![],bg:Default::default(),front:Default::default()};
   for (alias,weapon) in [
    ("BOSS_PREDATOR","WEAPON_RAID_KARCER_SET"),
    ("RAIDBOSS_HUNTER","WEAPON_HUNTER_CLAWS"),
   ]{
    let mut matched=None;
    for (index,stage) in content.fights.iter().enumerate().filter(|(_,s)|s.battle_attrs.get("Alias").is_some_and(|v|v==alias)){
     let mut session=Session::default();let mut f=Fight::default();let mut controls=Controls::default();
     crate::campaign::begin(&mut session,&Profile::default(),&content,&mut f,&mut controls,Some(index),&stage.kind);
     if f.actors[1].weapon_id==weapon{matched=Some((index,f));break}
    }
    let (index,mut f)=matched.unwrap_or_else(||panic!("missing playable shared HunterClaws loadout {alias} {weapon}"));
    assert!(matches!(crate::equipment::family(&f.actors[1]),"HunterClaws"));
    assert!(select_intro(&f,1).is_some_and(|c|std::ptr::eq(c,source)),"{alias} selected another entry");
    f.cinematic.round_done=true;
    assert!(intro_step_live(&mut f,&lib));
    let end=intro_end(source);
    let (_,_,last)=hunter_claws_entry_at(&f.actors[1],source,&lib,length(source) as f32-2.,1.).unwrap();
    let (_,_,first)=hunter_claws_entry_at(&f.actors[1],source,&lib,length(source) as f32,1.).unwrap();
    let seam=first[heel]-last[heel];
    assert!(seam.x.abs()<0.001&&seam.z.abs()<0.001,"{alias} X/Z seam: {seam:?}");
    let (_,_,now)=hunter_claws_entry_at(&f.actors[1],source,&lib,end as f32-2.,1.).unwrap();
    let (_,_,prev)=hunter_claws_entry_at(&f.actors[1],source,&lib,end as f32-4.,1.).unwrap();
    while f.cinematic.intro_age.is_some_and(|age|age<end){assert!(intro_step_live(&mut f,&lib));}
    let _=intro_step_live(&mut f,&lib);
    assert!(f.cinematic.hunter_claws_handoff_done,"{alias} no handoff");
    assert!(crate::physics::lynx_intro_history_matches(&f.actors[1],&now,&prev),"{alias} history mismatch");
    for _ in 0..2000{if !intro_step_live(&mut f,&lib){break}}
    assert!(f.cinematic.intro_age.is_none());
    let a=&mut f.actors[1];
    let mut prior=crate::physics::presented(a,&lib,1.);
    for tick in 1..=12{
     crate::core::step_idle_animation_for_test(a,&lib);crate::physics::advance(a,true,&lib);crate::physics::capture(a,&lib);
     let start=crate::physics::presented(a,&lib,0.);let world=crate::physics::presented(a,&lib,1.);
     let err=start.iter().zip(&prior).map(|(p,q)|p.distance(*q)).fold(0.,f32::max);
     if tick==1{assert!(err<0.001,"{alias} first combat sample reset: {err}");}
     assert!(start.iter().chain(&world).all(|p|p.is_finite()));
     prior=world;
    }
    report_handoff_case(index,weapon);
    println!("RF_SHARED_HUNTER_CLAWS_LIVE_HANDOFF alias={alias} weapon={weapon} nodes=67 seam={seam:?} combat_ticks=12");
   }
 }
 #[test]fn shared_swords_replay_handoff_preserves_live_history(){
   use crate::{campaign::Session,content::Content,input::Controls,profile::Profile};
   let source=data().swords_intro_right.as_ref().expect("verified Swords right declaration");
   let (follow,heel)=swords_follow_up(source).expect("verified Swords idle declaration");
   assert_eq!((source.first,source.mid,follow.first,follow.mid),(5,2,3,2));
   assert_eq!(crate::original_absolute_pose::frame_count(&follow.clip),Some(follow.end));
   let content=Content::load();
   let mut db:crate::assets::ClipDb=serde_json::from_str(include_str!("../assets/fight/clips.json")).unwrap();
   crate::equipment::add_clips(&mut db);crate::ragdoll::add_clips(&mut db);crate::magic_casts::add_clips(&mut db);
   let lib=Library{db,pages:vec![],bg:Default::default(),front:Default::default()};
   for (alias,weapon) in [
    ("BOSS_CHIEF","WEAPON_BP_S3_WIND_MAKER"),
    ("BOSS_NEIBIRII","WEAPON_ADMIRAL_SABERS"),
    ("RAIDBOSS_FIRE","WEAPON_SUPER_SABERS"),
    ("RAIDBOSS_War","WEAPON_WAR_SHUANG_GOU"),
   ]{
    let mut matched=None;
    for (index,stage) in content.fights.iter().enumerate().filter(|(_,s)|s.battle_attrs.get("Alias").is_some_and(|v|v==alias)){
     let mut session=Session::default();let mut f=Fight::default();let mut controls=Controls::default();
     crate::campaign::begin(&mut session,&Profile::default(),&content,&mut f,&mut controls,Some(index),&stage.kind);
     if f.actors[1].weapon_id==weapon{matched=Some((index,f));break}
    }
    let (index,mut f)=matched.unwrap_or_else(||panic!("missing playable shared Swords loadout {alias} {weapon}"));
    assert!(matches!(crate::equipment::family(&f.actors[1]),"Swords"|"ShuangGou"|"ChineseSabers"|"BigSwords"|"Sickles"|"Machete"|"Wakidzashi"));
    assert!(select_intro(&f,1).is_some_and(|c|std::ptr::eq(c,source)),"{alias} selected another entry");
    f.cinematic.round_done=true;
    assert!(intro_step_live(&mut f,&lib));
    let end=intro_end(source);
    let (_,_,last)=swords_entry_at(&f.actors[1],source,&lib,length(source) as f32-2.,1.).unwrap();
    let (_,_,first)=swords_entry_at(&f.actors[1],source,&lib,length(source) as f32,1.).unwrap();
    let seam=first[heel]-last[heel];
    assert!(seam.x.abs()<0.001&&seam.z.abs()<0.001,"{alias} X/Z seam: {seam:?}");
    let (_,_,now)=swords_entry_at(&f.actors[1],source,&lib,end as f32-2.,1.).unwrap();
    let (_,_,prev)=swords_entry_at(&f.actors[1],source,&lib,end as f32-4.,1.).unwrap();
    while f.cinematic.intro_age.is_some_and(|age|age<end){assert!(intro_step_live(&mut f,&lib));}
    let _=intro_step_live(&mut f,&lib);
    assert!(f.cinematic.swords_handoff_done,"{alias} no handoff");
    assert!(crate::physics::lynx_intro_history_matches(&f.actors[1],&now,&prev),"{alias} history mismatch");
    for _ in 0..2000{if !intro_step_live(&mut f,&lib){break}}
    assert!(f.cinematic.intro_age.is_none());
    let a=&mut f.actors[1];
    let mut prior=crate::physics::presented(a,&lib,1.);
    for tick in 1..=12{
     crate::core::step_idle_animation_for_test(a,&lib);crate::physics::advance(a,true,&lib);crate::physics::capture(a,&lib);
     let start=crate::physics::presented(a,&lib,0.);let world=crate::physics::presented(a,&lib,1.);
     let err=start.iter().zip(&prior).map(|(p,q)|p.distance(*q)).fold(0.,f32::max);
     if tick==1{assert!(err<0.001,"{alias} first combat sample reset: {err}");}
     assert!(start.iter().chain(&world).all(|p|p.is_finite()));
     prior=world;
    }
    report_handoff_case(index,weapon);
    println!("RF_SHARED_SWORDS_LIVE_HANDOFF alias={alias} weapon={weapon} nodes=67 seam={seam:?} combat_ticks=12");
   }
 }
 #[test]fn shared_batons_replay_handoff_preserves_live_history(){
   use crate::{campaign::Session,content::Content,input::Controls,profile::Profile};
   let source=data().batons_intro_right.as_ref().expect("verified Batons right declaration");
   let (follow,heel)=batons_follow_up(source).expect("verified Batons idle declaration");
   assert_eq!((source.first,source.mid,follow.first,follow.mid),(5,2,3,2));
   assert_eq!(crate::original_absolute_pose::frame_count(&follow.clip),Some(follow.end));
   let content=Content::load();
   let mut db:crate::assets::ClipDb=serde_json::from_str(include_str!("../assets/fight/clips.json")).unwrap();
   crate::equipment::add_clips(&mut db);crate::ragdoll::add_clips(&mut db);crate::magic_casts::add_clips(&mut db);
   let lib=Library{db,pages:vec![],bg:Default::default(),front:Default::default()};
   for (alias,weapon) in [
    ("RAIDBOSS_SATURN","WEAPON_ELECTRO_BATONS"),
    ("BOSS_CORDYPEPS","WEAPON_RAID_FUNGUS_SET"),
    ("BOSS_MAY","WEAPON_MAY"),
   ]{
    let mut matched=None;
    for (index,stage) in content.fights.iter().enumerate().filter(|(_,s)|s.battle_attrs.get("Alias").is_some_and(|v|v==alias)){
     let mut session=Session::default();let mut f=Fight::default();let mut controls=Controls::default();
     crate::campaign::begin(&mut session,&Profile::default(),&content,&mut f,&mut controls,Some(index),&stage.kind);
     if f.actors[1].weapon_id==weapon{matched=Some((index,f));break}
    }
    let (index,mut f)=matched.unwrap_or_else(||panic!("missing playable shared Batons loadout {alias} {weapon}"));
    assert!(matches!(crate::equipment::family(&f.actors[1]),"Batons"|"BattleHammers"|"FireBatons"));
    assert!(select_intro(&f,1).is_some_and(|c|std::ptr::eq(c,source)),"{alias} selected another entry");
    f.cinematic.round_done=true;
    assert!(intro_step_live(&mut f,&lib));
    let end=intro_end(source);
    let (_,_,last)=batons_entry_at(&f.actors[1],source,&lib,length(source) as f32-2.,1.).unwrap();
    let (_,_,first)=batons_entry_at(&f.actors[1],source,&lib,length(source) as f32,1.).unwrap();
    let seam=first[heel]-last[heel];
    assert!(seam.x.abs()<0.001&&seam.z.abs()<0.001,"{alias} X/Z seam: {seam:?}");
    let (_,_,now)=batons_entry_at(&f.actors[1],source,&lib,end as f32-2.,1.).unwrap();
    let (_,_,prev)=batons_entry_at(&f.actors[1],source,&lib,end as f32-4.,1.).unwrap();
    while f.cinematic.intro_age.is_some_and(|age|age<end){assert!(intro_step_live(&mut f,&lib));}
    let _=intro_step_live(&mut f,&lib);
    assert!(f.cinematic.batons_handoff_done,"{alias} no handoff");
    assert!(crate::physics::lynx_intro_history_matches(&f.actors[1],&now,&prev),"{alias} history mismatch");
    for _ in 0..2000{if !intro_step_live(&mut f,&lib){break}}
    assert!(f.cinematic.intro_age.is_none());
    let a=&mut f.actors[1];
    let mut prior=crate::physics::presented(a,&lib,1.);
    for tick in 1..=12{
     crate::core::step_idle_animation_for_test(a,&lib);crate::physics::advance(a,true,&lib);crate::physics::capture(a,&lib);
     let start=crate::physics::presented(a,&lib,0.);let world=crate::physics::presented(a,&lib,1.);
     let err=start.iter().zip(&prior).map(|(p,q)|p.distance(*q)).fold(0.,f32::max);
     if tick==1{assert!(err<0.001,"{alias} first combat sample reset: {err}");}
     assert!(start.iter().chain(&world).all(|p|p.is_finite()));
     prior=world;
    }
    report_handoff_case(index,weapon);
    println!("RF_SHARED_BATONS_LIVE_HANDOFF alias={alias} weapon={weapon} nodes=67 seam={seam:?} combat_ticks=12");
   }
 }
 #[test]fn shared_tonfa_replay_handoff_preserves_live_history(){
   use crate::{campaign::Session,content::Content,input::Controls,profile::Profile};
   let source=data().tonfa_intro_right.as_ref().expect("verified Tonfa right declaration");
   let (follow,heel)=tonfa_follow_up(source).expect("verified Tonfa idle declaration");
   assert_eq!((source.first,source.mid,follow.first,follow.mid),(5,2,3,2));
   assert_eq!(crate::original_absolute_pose::frame_count(&follow.clip),Some(follow.end));
   let content=Content::load();
   let mut db:crate::assets::ClipDb=serde_json::from_str(include_str!("../assets/fight/clips.json")).unwrap();
   crate::equipment::add_clips(&mut db);crate::ragdoll::add_clips(&mut db);crate::magic_casts::add_clips(&mut db);
   let lib=Library{db,pages:vec![],bg:Default::default(),front:Default::default()};
   for (alias,weapon) in [
    ("BOSS_THIEF","WEAPON_WEASEL"),
    ("BOSS_MAY_TITAN","WEAPON_TONFA_GUNS"),
   ]{
    let mut matched=None;
    for (index,stage) in content.fights.iter().enumerate().filter(|(_,s)|s.battle_attrs.get("Alias").is_some_and(|v|v==alias)){
     let mut session=Session::default();let mut f=Fight::default();let mut controls=Controls::default();
     crate::campaign::begin(&mut session,&Profile::default(),&content,&mut f,&mut controls,Some(index),&stage.kind);
     if f.actors[1].weapon_id==weapon{matched=Some((index,f));break}
    }
    let (index,mut f)=matched.unwrap_or_else(||panic!("missing playable shared Tonfa loadout {alias} {weapon}"));
    assert!(matches!(crate::equipment::family(&f.actors[1]),"Tonfa"|"TonfaGuns"));
    assert!(select_intro(&f,1).is_some_and(|c|std::ptr::eq(c,source)),"{alias} selected another entry");
    f.cinematic.round_done=true;
    assert!(intro_step_live(&mut f,&lib));
    let end=intro_end(source);
    let (_,_,last)=tonfa_entry_at(&f.actors[1],source,&lib,length(source) as f32-2.,1.).unwrap();
    let (_,_,first)=tonfa_entry_at(&f.actors[1],source,&lib,length(source) as f32,1.).unwrap();
    let seam=first[heel]-last[heel];
    assert!(seam.x.abs()<0.001&&seam.z.abs()<0.001,"{alias} X/Z seam: {seam:?}");
    let (_,_,now)=tonfa_entry_at(&f.actors[1],source,&lib,end as f32-2.,1.).unwrap();
    let (_,_,prev)=tonfa_entry_at(&f.actors[1],source,&lib,end as f32-4.,1.).unwrap();
    while f.cinematic.intro_age.is_some_and(|age|age<end){assert!(intro_step_live(&mut f,&lib));}
    let _=intro_step_live(&mut f,&lib);
    assert!(f.cinematic.tonfa_handoff_done,"{alias} no handoff");
    assert!(crate::physics::lynx_intro_history_matches(&f.actors[1],&now,&prev),"{alias} history mismatch");
    for _ in 0..2000{if !intro_step_live(&mut f,&lib){break}}
    assert!(f.cinematic.intro_age.is_none());
    let a=&mut f.actors[1];
    let mut prior=crate::physics::presented(a,&lib,1.);
    for tick in 1..=12{
     crate::core::step_idle_animation_for_test(a,&lib);crate::physics::advance(a,true,&lib);crate::physics::capture(a,&lib);
     let start=crate::physics::presented(a,&lib,0.);let world=crate::physics::presented(a,&lib,1.);
     let err=start.iter().zip(&prior).map(|(p,q)|p.distance(*q)).fold(0.,f32::max);
     if tick==1{assert!(err<0.001,"{alias} first combat sample reset: {err}");}
     assert!(start.iter().chain(&world).all(|p|p.is_finite()));
     prior=world;
    }
    report_handoff_case(index,weapon);
    println!("RF_SHARED_TONFA_LIVE_HANDOFF alias={alias} weapon={weapon} nodes=67 seam={seam:?} combat_ticks=12");
   }
 }
 #[test]fn shared_power_fists_replay_handoff_preserves_live_history(){
   use crate::{campaign::Session,content::Content,input::Controls,profile::Profile};
   let source=data().power_fists_intro_right.as_ref().expect("verified PowerFists right declaration");
   let (follow,heel)=power_fists_follow_up(source).expect("verified PowerFists idle declaration");
   assert_eq!((source.first,source.mid,follow.first,follow.mid),(5,2,3,2));
   assert_eq!(crate::original_absolute_pose::frame_count(&follow.clip),Some(follow.end));
   let content=Content::load();
   let mut db:crate::assets::ClipDb=serde_json::from_str(include_str!("../assets/fight/clips.json")).unwrap();
   crate::equipment::add_clips(&mut db);crate::ragdoll::add_clips(&mut db);crate::magic_casts::add_clips(&mut db);
   let lib=Library{db,pages:vec![],bg:Default::default(),front:Default::default()};
   for (alias,weapon) in [
    ("RAIDBOSS_GATEKEEPER","WEAPON_POWER_FISTS"),
   ]{
    let mut matched=None;
    for (index,stage) in content.fights.iter().enumerate().filter(|(_,s)|s.battle_attrs.get("Alias").is_some_and(|v|v==alias)){
     let mut session=Session::default();let mut f=Fight::default();let mut controls=Controls::default();
     crate::campaign::begin(&mut session,&Profile::default(),&content,&mut f,&mut controls,Some(index),&stage.kind);
     if f.actors[1].weapon_id==weapon{matched=Some((index,f));break}
    }
    let (index,mut f)=matched.unwrap_or_else(||panic!("missing playable shared PowerFists loadout {alias} {weapon}"));
    assert!(matches!(crate::equipment::family(&f.actors[1]),"PowerFists"|"PowerFistsPrometheus"));
    assert!(select_intro(&f,1).is_some_and(|c|std::ptr::eq(c,source)),"{alias} selected another entry");
    f.cinematic.round_done=true;
    assert!(intro_step_live(&mut f,&lib));
    let end=intro_end(source);
    let (_,_,last)=power_fists_entry_at(&f.actors[1],source,&lib,length(source) as f32-2.,1.).unwrap();
    let (_,_,first)=power_fists_entry_at(&f.actors[1],source,&lib,length(source) as f32,1.).unwrap();
    let seam=first[heel]-last[heel];
    assert!(seam.x.abs()<0.001&&seam.z.abs()<0.001,"{alias} X/Z seam: {seam:?}");
    let (_,_,now)=power_fists_entry_at(&f.actors[1],source,&lib,end as f32-2.,1.).unwrap();
    let (_,_,prev)=power_fists_entry_at(&f.actors[1],source,&lib,end as f32-4.,1.).unwrap();
    while f.cinematic.intro_age.is_some_and(|age|age<end){assert!(intro_step_live(&mut f,&lib));}
    let _=intro_step_live(&mut f,&lib);
    assert!(f.cinematic.power_fists_handoff_done,"{alias} no handoff");
    assert_eq!((now.len(),prev.len()),(209,209));
    let (extra,extra_prev)=crate::physics::power_fists_entry_history(&f.actors[1]).expect("extended physical seed");
    assert_eq!(extra,&now[67..]);assert_eq!(extra_prev,&prev[67..]);
    assert!(crate::physics::lynx_intro_history_matches(&f.actors[1],&now[..67],&prev[..67]),"{alias} history mismatch");
    for _ in 0..2000{if !intro_step_live(&mut f,&lib){break}}
    assert!(f.cinematic.intro_age.is_none());
    let a=&mut f.actors[1];
    let mut prior=crate::physics::presented(a,&lib,1.);
    for tick in 1..=12{
     crate::core::step_idle_animation_for_test(a,&lib);crate::physics::advance(a,true,&lib);crate::physics::capture(a,&lib);
     let start=crate::physics::presented(a,&lib,0.);let world=crate::physics::presented(a,&lib,1.);
     let err=start.iter().zip(&prior).map(|(p,q)|p.distance(*q)).fold(0.,f32::max);
     if tick==1{assert!(err<0.001,"{alias} first combat sample reset: {err}");}
     assert!(start.iter().chain(&world).all(|p|p.is_finite()));
     prior=world;
    }
    report_handoff_case(index,weapon);
    println!("RF_SHARED_POWER_FISTS_LIVE_HANDOFF alias={alias} weapon={weapon} authored_nodes=209 live_body_nodes=67 seam={seam:?} combat_ticks=12");
   }
 }
 #[test]fn shared_glaive_replay_handoff_preserves_live_history(){
   use crate::{campaign::Session,content::Content,input::Controls,profile::Profile};
   let source=data().glaive_intro_right.as_ref().expect("verified Glaive right declaration");
   let (follow,heel)=glaive_follow_up(source).expect("verified Glaive idle declaration");
   assert_eq!((source.first,source.mid,follow.first,follow.mid),(5,2,3,2));
   assert_eq!(crate::original_absolute_pose::frame_count(&follow.clip),Some(follow.end));
   let content=Content::load();
   let mut db:crate::assets::ClipDb=serde_json::from_str(include_str!("../assets/fight/clips.json")).unwrap();
   crate::equipment::add_clips(&mut db);crate::ragdoll::add_clips(&mut db);crate::magic_casts::add_clips(&mut db);
   let lib=Library{db,pages:vec![],bg:Default::default(),front:Default::default()};
   for (alias,weapon) in [
    ("RAIDBOSS_Vortex","WEAPON_SILVER_GLAIVE"),
   ]{
    let mut matched=None;
    for (index,stage) in content.fights.iter().enumerate().filter(|(_,s)|s.battle_attrs.get("Alias").is_some_and(|v|v==alias)){
     let mut session=Session::default();let mut f=Fight::default();let mut controls=Controls::default();
     crate::campaign::begin(&mut session,&Profile::default(),&content,&mut f,&mut controls,Some(index),&stage.kind);
     if f.actors[1].weapon_id==weapon{matched=Some((index,f));break}
    }
    let (index,mut f)=matched.unwrap_or_else(||panic!("missing playable shared Glaive loadout {alias} {weapon}"));
    assert!(matches!(crate::equipment::family(&f.actors[1]),"Glaive"|"SilverGlaive"));
    assert!(select_intro(&f,1).is_some_and(|c|std::ptr::eq(c,source)),"{alias} selected another entry");
    f.cinematic.round_done=true;
    assert!(intro_step_live(&mut f,&lib));
    let end=intro_end(source);
    let (_,_,last)=glaive_entry_at(&f.actors[1],source,&lib,length(source) as f32-2.,1.).unwrap();
    let (_,_,first)=glaive_entry_at(&f.actors[1],source,&lib,length(source) as f32,1.).unwrap();
    let seam=first[heel]-last[heel];
    assert!(seam.x.abs()<0.001&&seam.z.abs()<0.001,"{alias} X/Z seam: {seam:?}");
    let (_,_,now)=glaive_entry_at(&f.actors[1],source,&lib,end as f32-2.,1.).unwrap();
    let (_,_,prev)=glaive_entry_at(&f.actors[1],source,&lib,end as f32-4.,1.).unwrap();
    while f.cinematic.intro_age.is_some_and(|age|age<end){assert!(intro_step_live(&mut f,&lib));}
    let _=intro_step_live(&mut f,&lib);
    assert!(f.cinematic.glaive_handoff_done,"{alias} no handoff");
    assert!(crate::physics::lynx_intro_history_matches(&f.actors[1],&now,&prev),"{alias} history mismatch");
    for _ in 0..2000{if !intro_step_live(&mut f,&lib){break}}
    assert!(f.cinematic.intro_age.is_none());
    let a=&mut f.actors[1];
    let mut prior=crate::physics::presented(a,&lib,1.);
    for tick in 1..=12{
     crate::core::step_idle_animation_for_test(a,&lib);crate::physics::advance(a,true,&lib);crate::physics::capture(a,&lib);
     let start=crate::physics::presented(a,&lib,0.);let world=crate::physics::presented(a,&lib,1.);
     let err=start.iter().zip(&prior).map(|(p,q)|p.distance(*q)).fold(0.,f32::max);
     if tick==1{assert!(err<0.001,"{alias} first combat sample reset: {err}");}
     assert!(start.iter().chain(&world).all(|p|p.is_finite()));
     prior=world;
    }
    report_handoff_case(index,weapon);
    println!("RF_SHARED_GLAIVE_LIVE_HANDOFF alias={alias} weapon={weapon} nodes=67 seam={seam:?} combat_ticks=12");
   }
 }
 #[test]fn shared_staff_replay_handoff_preserves_live_history(){
   use crate::{campaign::Session,content::Content,input::Controls,profile::Profile};
   let source=data().staff_intro_right.as_ref().expect("verified Staff right declaration");
   let (follow,heel)=staff_follow_up(source).expect("verified Staff idle declaration");
   assert_eq!((source.first,source.mid,follow.first,follow.mid),(5,2,3,2));
   assert_eq!(crate::original_absolute_pose::frame_count(&follow.clip),Some(follow.end));
   let content=Content::load();
   let mut db:crate::assets::ClipDb=serde_json::from_str(include_str!("../assets/fight/clips.json")).unwrap();
   crate::equipment::add_clips(&mut db);crate::ragdoll::add_clips(&mut db);crate::magic_casts::add_clips(&mut db);
   let lib=Library{db,pages:vec![],bg:Default::default(),front:Default::default()};
   for (alias,weapon) in [
    ("BOSS_MOROK","WEAPON_C4_Z1_WARLOCK_STAFF"),
   ]{
    let mut matched=None;
    for (index,stage) in content.fights.iter().enumerate().filter(|(_,s)|s.battle_attrs.get("Alias").is_some_and(|v|v==alias)){
     let mut session=Session::default();let mut f=Fight::default();let mut controls=Controls::default();
     crate::campaign::begin(&mut session,&Profile::default(),&content,&mut f,&mut controls,Some(index),&stage.kind);
     if f.actors[1].weapon_id==weapon{matched=Some((index,f));break}
    }
    let (index,mut f)=matched.unwrap_or_else(||panic!("missing playable shared Staff loadout {alias} {weapon}"));
    assert!(matches!(crate::equipment::family(&f.actors[1]),"Staff"|"WandererStaff"));
    assert!(select_intro(&f,1).is_some_and(|c|std::ptr::eq(c,source)),"{alias} selected another entry");
    f.cinematic.round_done=true;
    assert!(intro_step_live(&mut f,&lib));
    let end=intro_end(source);
    let (_,_,last)=staff_entry_at(&f.actors[1],source,&lib,length(source) as f32-2.,1.).unwrap();
    let (_,_,first)=staff_entry_at(&f.actors[1],source,&lib,length(source) as f32,1.).unwrap();
    let seam=first[heel]-last[heel];
    assert!(seam.x.abs()<0.001&&seam.z.abs()<0.001,"{alias} X/Z seam: {seam:?}");
    let (_,_,now)=staff_entry_at(&f.actors[1],source,&lib,end as f32-2.,1.).unwrap();
    let (_,_,prev)=staff_entry_at(&f.actors[1],source,&lib,end as f32-4.,1.).unwrap();
    while f.cinematic.intro_age.is_some_and(|age|age<end){assert!(intro_step_live(&mut f,&lib));}
    let _=intro_step_live(&mut f,&lib);
    assert!(f.cinematic.staff_handoff_done,"{alias} no handoff");
    assert!(crate::physics::lynx_intro_history_matches(&f.actors[1],&now,&prev),"{alias} history mismatch");
    for _ in 0..2000{if !intro_step_live(&mut f,&lib){break}}
    assert!(f.cinematic.intro_age.is_none());
    let a=&mut f.actors[1];
    let mut prior=crate::physics::presented(a,&lib,1.);
    for tick in 1..=12{
     crate::core::step_idle_animation_for_test(a,&lib);crate::physics::advance(a,true,&lib);crate::physics::capture(a,&lib);
     let start=crate::physics::presented(a,&lib,0.);let world=crate::physics::presented(a,&lib,1.);
     let err=start.iter().zip(&prior).map(|(p,q)|p.distance(*q)).fold(0.,f32::max);
     if tick==1{assert!(err<0.001,"{alias} first combat sample reset: {err}");}
     assert!(start.iter().chain(&world).all(|p|p.is_finite()));
     prior=world;
    }
    report_handoff_case(index,weapon);
    println!("RF_SHARED_STAFF_LIVE_HANDOFF alias={alias} weapon={weapon} nodes=67 seam={seam:?} combat_ticks=12");
   }
 }
 #[test]fn shared_knives_replay_handoff_preserves_live_history(){
   use crate::{campaign::Session,content::Content,input::Controls,profile::Profile};
   let source=data().knives_intro_right.as_ref().expect("verified Knives right declaration");
   let (follow,heel)=knives_follow_up(source).expect("verified Knives idle declaration");
   assert_eq!((source.first,source.mid,follow.first,follow.mid),(5,2,3,2));
   assert_eq!(follow.end,54);
   assert!(crate::original_absolute_pose::frame_count(&follow.clip).is_some_and(|n|n>=follow.end));
   let content=Content::load();
   let mut db:crate::assets::ClipDb=serde_json::from_str(include_str!("../assets/fight/clips.json")).unwrap();
   crate::equipment::add_clips(&mut db);crate::ragdoll::add_clips(&mut db);crate::magic_casts::add_clips(&mut db);
   let lib=Library{db,pages:vec![],bg:Default::default(),front:Default::default()};
   for (alias,weapon) in [
    ("BOSS_CHRONOS","WEAPON_BP_S5_TIME_SHIFTER"),
   ]{
    let mut matched=None;
    for (index,stage) in content.fights.iter().enumerate().filter(|(_,s)|s.battle_attrs.get("Alias").is_some_and(|v|v==alias)){
     let mut session=Session::default();let mut f=Fight::default();let mut controls=Controls::default();
     crate::campaign::begin(&mut session,&Profile::default(),&content,&mut f,&mut controls,Some(index),&stage.kind);
     if f.actors[1].weapon_id==weapon{matched=Some((index,f));break}
    }
    let (index,mut f)=matched.unwrap_or_else(||panic!("missing playable shared Knives loadout {alias} {weapon}"));
    assert!(matches!(crate::equipment::family(&f.actors[1]),"Knives"|"Keris"));
    assert!(select_intro(&f,1).is_some_and(|c|std::ptr::eq(c,source)),"{alias} selected another entry");
    f.cinematic.round_done=true;
    assert!(intro_step_live(&mut f,&lib));
    let end=intro_end(source);
    let (_,_,last)=knives_entry_at(&f.actors[1],source,&lib,length(source) as f32-2.,1.).unwrap();
    let (_,_,first)=knives_entry_at(&f.actors[1],source,&lib,length(source) as f32,1.).unwrap();
    let seam=first[heel]-last[heel];
    assert!(seam.x.abs()<0.001&&seam.z.abs()<0.001,"{alias} X/Z seam: {seam:?}");
    let (_,_,now)=knives_entry_at(&f.actors[1],source,&lib,end as f32-2.,1.).unwrap();
    let (_,_,prev)=knives_entry_at(&f.actors[1],source,&lib,end as f32-4.,1.).unwrap();
    while f.cinematic.intro_age.is_some_and(|age|age<end){assert!(intro_step_live(&mut f,&lib));}
    let _=intro_step_live(&mut f,&lib);
    assert!(f.cinematic.knives_handoff_done,"{alias} no handoff");
    assert!(crate::physics::lynx_intro_history_matches(&f.actors[1],&now,&prev),"{alias} history mismatch");
    for _ in 0..2000{if !intro_step_live(&mut f,&lib){break}}
    assert!(f.cinematic.intro_age.is_none());
    let a=&mut f.actors[1];
    let mut prior=crate::physics::presented(a,&lib,1.);
    for tick in 1..=12{
     crate::core::step_idle_animation_for_test(a,&lib);crate::physics::advance(a,true,&lib);crate::physics::capture(a,&lib);
     let start=crate::physics::presented(a,&lib,0.);let world=crate::physics::presented(a,&lib,1.);
     let err=start.iter().zip(&prior).map(|(p,q)|p.distance(*q)).fold(0.,f32::max);
     if tick==1{assert!(err<0.001,"{alias} first combat sample reset: {err}");}
     assert!(start.iter().chain(&world).all(|p|p.is_finite()));
     prior=world;
    }
    report_handoff_case(index,weapon);
    println!("RF_SHARED_KNIVES_LIVE_HANDOFF alias={alias} weapon={weapon} nodes=67 seam={seam:?} combat_ticks=12");
   }
 }
 #[test]fn shared_one_handed_sword_replay_handoff_preserves_live_history(){
   use crate::{campaign::Session,content::Content,input::Controls,profile::Profile};
   let source=data().one_handed_sword_intro_right.as_ref().expect("verified OneHandedSword right declaration");
   let (follow,heel)=one_handed_sword_follow_up(source).expect("verified OneHandedSword idle declaration");
   assert_eq!((source.first,source.mid,follow.first,follow.mid),(3,2,3,2));
   assert_eq!(follow.end,42);
   assert!(crate::original_absolute_pose::frame_count(&follow.clip).is_some_and(|n|n>=follow.end));
   let content=Content::load();
   let mut db:crate::assets::ClipDb=serde_json::from_str(include_str!("../assets/fight/clips.json")).unwrap();
   crate::equipment::add_clips(&mut db);crate::ragdoll::add_clips(&mut db);crate::magic_casts::add_clips(&mut db);
   let lib=Library{db,pages:vec![],bg:Default::default(),front:Default::default()};
   for (alias,weapon) in [
    ("BOSS_QUANTUM_GUARDIAN","WEAPON_C1_Z4_NEO_WANDERER"),
   ]{
    let mut matched=None;
    for (index,stage) in content.fights.iter().enumerate().filter(|(_,s)|s.battle_attrs.get("Alias").is_some_and(|v|v==alias)){
     let mut session=Session::default();let mut f=Fight::default();let mut controls=Controls::default();
     crate::campaign::begin(&mut session,&Profile::default(),&content,&mut f,&mut controls,Some(index),&stage.kind);
     if f.actors[1].weapon_id==weapon{matched=Some((index,f));break}
    }
    let (index,mut f)=matched.unwrap_or_else(||panic!("missing playable shared OneHandedSword loadout {alias} {weapon}"));
    assert!(matches!(crate::equipment::family(&f.actors[1]),"OneHandedSword"|"OneHandedSawblade"));
    assert!(select_intro(&f,1).is_some_and(|c|std::ptr::eq(c,source)),"{alias} selected another entry");
    f.cinematic.round_done=true;
    assert!(intro_step_live(&mut f,&lib));
    let end=intro_end(source);
    let (_,_,last)=one_handed_sword_entry_at(&f.actors[1],source,&lib,length(source) as f32-2.,1.).unwrap();
    let (_,_,first)=one_handed_sword_entry_at(&f.actors[1],source,&lib,length(source) as f32,1.).unwrap();
    let seam=first[heel]-last[heel];
    assert!(seam.x.abs()<0.001&&seam.z.abs()<0.001,"{alias} X/Z seam: {seam:?}");
    let (_,_,now)=one_handed_sword_entry_at(&f.actors[1],source,&lib,end as f32-2.,1.).unwrap();
    let (_,_,prev)=one_handed_sword_entry_at(&f.actors[1],source,&lib,end as f32-4.,1.).unwrap();
    while f.cinematic.intro_age.is_some_and(|age|age<end){assert!(intro_step_live(&mut f,&lib));}
    let _=intro_step_live(&mut f,&lib);
    assert!(f.cinematic.one_handed_sword_handoff_done,"{alias} no handoff");
    assert!(crate::physics::lynx_intro_history_matches(&f.actors[1],&now,&prev),"{alias} history mismatch");
    for _ in 0..2000{if !intro_step_live(&mut f,&lib){break}}
    assert!(f.cinematic.intro_age.is_none());
    let a=&mut f.actors[1];
    let mut prior=crate::physics::presented(a,&lib,1.);
    for tick in 1..=12{
     crate::core::step_idle_animation_for_test(a,&lib);crate::physics::advance(a,true,&lib);crate::physics::capture(a,&lib);
     let start=crate::physics::presented(a,&lib,0.);let world=crate::physics::presented(a,&lib,1.);
     let err=start.iter().zip(&prior).map(|(p,q)|p.distance(*q)).fold(0.,f32::max);
     if tick==1{assert!(err<0.001,"{alias} first combat sample reset: {err}");}
     assert!(start.iter().chain(&world).all(|p|p.is_finite()));
     prior=world;
    }
    report_handoff_case(index,weapon);
    println!("RF_SHARED_ONE_HANDED_SWORD_LIVE_HANDOFF alias={alias} weapon={weapon} nodes=67 seam={seam:?} combat_ticks=12");
   }
 }
 #[test]fn shared_scythe_replay_handoff_preserves_live_history(){
   use crate::{campaign::Session,content::Content,input::Controls,profile::Profile};
   let source=data().scythe_intro_right.as_ref().expect("verified Scythe right declaration");
   let (follow,heel)=scythe_follow_up(source).expect("verified Scythe idle declaration");
   assert_eq!((source.first,source.mid,follow.first,follow.mid),(5,2,3,2));
   assert_eq!(crate::original_absolute_pose::frame_count(&follow.clip),Some(follow.end));
   let content=Content::load();
   let mut db:crate::assets::ClipDb=serde_json::from_str(include_str!("../assets/fight/clips.json")).unwrap();
   crate::equipment::add_clips(&mut db);crate::ragdoll::add_clips(&mut db);crate::magic_casts::add_clips(&mut db);
   let lib=Library{db,pages:vec![],bg:Default::default(),front:Default::default()};
   for (alias,weapon) in [
    ("RAIDBOSS_Fatum","WEAPON_HW15_SCYTHE"),
   ]{
    let mut matched=None;
    for (index,stage) in content.fights.iter().enumerate().filter(|(_,s)|s.battle_attrs.get("Alias").is_some_and(|v|v==alias)){
     let mut session=Session::default();let mut f=Fight::default();let mut controls=Controls::default();
     crate::campaign::begin(&mut session,&Profile::default(),&content,&mut f,&mut controls,Some(index),&stage.kind);
     if f.actors[1].weapon_id==weapon{matched=Some((index,f));break}
    }
    let (index,mut f)=matched.unwrap_or_else(||panic!("missing playable shared Scythe loadout {alias} {weapon}"));
    assert!(matches!(crate::equipment::family(&f.actors[1]),"Scythe"));
    assert!(select_intro(&f,1).is_some_and(|c|std::ptr::eq(c,source)),"{alias} selected another entry");
    f.cinematic.round_done=true;
    assert!(intro_step_live(&mut f,&lib));
    let end=intro_end(source);
    let (_,_,last)=scythe_entry_at(&f.actors[1],source,&lib,length(source) as f32-2.,1.).unwrap();
    let (_,_,first)=scythe_entry_at(&f.actors[1],source,&lib,length(source) as f32,1.).unwrap();
    let seam=first[heel]-last[heel];
    assert!(seam.x.abs()<0.001&&seam.z.abs()<0.001,"{alias} X/Z seam: {seam:?}");
    let (_,_,now)=scythe_entry_at(&f.actors[1],source,&lib,end as f32-2.,1.).unwrap();
    let (_,_,prev)=scythe_entry_at(&f.actors[1],source,&lib,end as f32-4.,1.).unwrap();
    while f.cinematic.intro_age.is_some_and(|age|age<end){assert!(intro_step_live(&mut f,&lib));}
    let _=intro_step_live(&mut f,&lib);
    assert!(f.cinematic.scythe_handoff_done,"{alias} no handoff");
    assert!(crate::physics::lynx_intro_history_matches(&f.actors[1],&now,&prev),"{alias} history mismatch");
    for _ in 0..2000{if !intro_step_live(&mut f,&lib){break}}
    assert!(f.cinematic.intro_age.is_none());
    let a=&mut f.actors[1];
    let mut prior=crate::physics::presented(a,&lib,1.);
    for tick in 1..=12{
     crate::core::step_idle_animation_for_test(a,&lib);crate::physics::advance(a,true,&lib);crate::physics::capture(a,&lib);
     let start=crate::physics::presented(a,&lib,0.);let world=crate::physics::presented(a,&lib,1.);
     let err=start.iter().zip(&prior).map(|(p,q)|p.distance(*q)).fold(0.,f32::max);
     if tick==1{assert!(err<0.001,"{alias} first combat sample reset: {err}");}
     assert!(start.iter().chain(&world).all(|p|p.is_finite()));
     prior=world;
    }
    report_handoff_case(index,weapon);
    println!("RF_SHARED_SCYTHE_LIVE_HANDOFF alias={alias} weapon={weapon} nodes=67 seam={seam:?} combat_ticks=12");
   }
 }
 #[test]fn shared_composite_staff_replay_handoff_preserves_live_history(){
   use crate::{campaign::Session,content::Content,input::Controls,profile::Profile};
   let source=data().composite_staff_intro_right.as_ref().expect("verified CompositeStaff right declaration");
   let (follow,heel)=composite_staff_follow_up(source).expect("verified CompositeStaff idle declaration");
   assert_eq!((source.first,source.mid,follow.first,follow.mid),(3,2,2,2));
   assert_eq!(crate::original_absolute_pose::frame_count(&follow.clip),Some(follow.end));
   let content=Content::load();
   let mut db:crate::assets::ClipDb=serde_json::from_str(include_str!("../assets/fight/clips.json")).unwrap();
   crate::equipment::add_clips(&mut db);crate::ragdoll::add_clips(&mut db);crate::magic_casts::add_clips(&mut db);
   let lib=Library{db,pages:vec![],bg:Default::default(),front:Default::default()};
   for (alias,weapon) in [
    ("BOSS_CYPHER","WEAPON_CYPHER"),
   ]{
    let mut matched=None;
    for (index,stage) in content.fights.iter().enumerate().filter(|(_,s)|s.battle_attrs.get("Alias").is_some_and(|v|v==alias)){
     let mut session=Session::default();let mut f=Fight::default();let mut controls=Controls::default();
     crate::campaign::begin(&mut session,&Profile::default(),&content,&mut f,&mut controls,Some(index),&stage.kind);
     if f.actors[1].weapon_id==weapon{matched=Some((index,f));break}
    }
    let (index,mut f)=matched.unwrap_or_else(||panic!("missing playable shared CompositeStaff loadout {alias} {weapon}"));
    assert!(matches!(crate::equipment::family(&f.actors[1]),"CompositeStaff"));
    assert!(select_intro(&f,1).is_some_and(|c|std::ptr::eq(c,source)),"{alias} selected another entry");
    f.cinematic.round_done=true;
    assert!(intro_step_live(&mut f,&lib));
    let end=intro_end(source);
    let (_,_,last)=composite_staff_entry_at(&f.actors[1],source,&lib,length(source) as f32-2.,1.).unwrap();
    let (_,_,first)=composite_staff_entry_at(&f.actors[1],source,&lib,length(source) as f32,1.).unwrap();
    let seam=first[heel]-last[heel];
    assert!(seam.x.abs()<0.001&&seam.z.abs()<0.001,"{alias} X/Z seam: {seam:?}");
    let (_,_,now)=composite_staff_entry_at(&f.actors[1],source,&lib,end as f32-2.,1.).unwrap();
    let (_,_,prev)=composite_staff_entry_at(&f.actors[1],source,&lib,end as f32-4.,1.).unwrap();
    while f.cinematic.intro_age.is_some_and(|age|age<end){assert!(intro_step_live(&mut f,&lib));}
    let _=intro_step_live(&mut f,&lib);
    assert!(f.cinematic.composite_staff_handoff_done,"{alias} no handoff");
    assert_eq!((now.len(),prev.len()),(75,75));
    let (extra,extra_prev)=crate::physics::composite_staff_entry_history(&f.actors[1]).expect("extended physical seed");
    assert_eq!(extra.as_slice(),&now[67..]);assert_eq!(extra_prev.as_slice(),&prev[67..]);
    assert!(crate::physics::lynx_intro_history_matches(&f.actors[1],&now[..67],&prev[..67]),"{alias} history mismatch");
    for _ in 0..2000{if !intro_step_live(&mut f,&lib){break}}
    assert!(f.cinematic.intro_age.is_none());
    let a=&mut f.actors[1];
    let mut prior=crate::physics::presented(a,&lib,1.);
    for tick in 1..=12{
     crate::core::step_idle_animation_for_test(a,&lib);crate::physics::advance(a,true,&lib);crate::physics::capture(a,&lib);
     let start=crate::physics::presented(a,&lib,0.);let world=crate::physics::presented(a,&lib,1.);
     let err=start.iter().zip(&prior).map(|(p,q)|p.distance(*q)).fold(0.,f32::max);
     if tick==1{assert!(err<0.001,"{alias} first combat sample reset: {err}");}
     assert!(start.iter().chain(&world).all(|p|p.is_finite()));
     prior=world;
    }
    report_handoff_case(index,weapon);
    println!("RF_SHARED_COMPOSITE_STAFF_LIVE_HANDOFF alias={alias} weapon={weapon} authored_nodes=75 live_body_nodes=67 seam={seam:?} combat_ticks=12");
   }
 }
 #[test]fn shared_fans_replay_handoff_preserves_live_history(){
   use crate::{campaign::Session,content::Content,input::Controls,profile::Profile};
   let source=data().fans_intro_right.as_ref().expect("verified Fans right declaration");
   let (follow,heel)=fans_follow_up(source).expect("verified Fans idle declaration");
   assert_eq!((source.first,source.mid,follow.first,follow.mid),(5,2,4,2));
   assert_eq!(crate::original_absolute_pose::frame_count(&follow.clip),Some(follow.end));
   let content=Content::load();
   let mut db:crate::assets::ClipDb=serde_json::from_str(include_str!("../assets/fight/clips.json")).unwrap();
   crate::equipment::add_clips(&mut db);crate::ragdoll::add_clips(&mut db);crate::magic_casts::add_clips(&mut db);
   let lib=Library{db,pages:vec![],bg:Default::default(),front:Default::default()};
   for (alias,weapon) in [
    ("BOSS_HUNTRESS","WEAPON_WIDOW_FANS"),
   ]{
    let mut matched=None;
    for (index,stage) in content.fights.iter().enumerate().filter(|(_,s)|s.battle_attrs.get("Alias").is_some_and(|v|v==alias)){
     let mut session=Session::default();let mut f=Fight::default();let mut controls=Controls::default();
     crate::campaign::begin(&mut session,&Profile::default(),&content,&mut f,&mut controls,Some(index),&stage.kind);
     if f.actors[1].weapon_id==weapon{matched=Some((index,f));break}
    }
    let (index,mut f)=matched.unwrap_or_else(||panic!("missing playable shared Fans loadout {alias} {weapon}"));
    assert!(matches!(crate::equipment::family(&f.actors[1]),"Fans"));
    assert!(select_intro(&f,1).is_some_and(|c|std::ptr::eq(c,source)),"{alias} selected another entry");
    f.cinematic.round_done=true;
    assert!(intro_step_live(&mut f,&lib));
    let end=intro_end(source);
    let (_,_,last)=fans_entry_at(&f.actors[1],source,&lib,length(source) as f32-2.,1.).unwrap();
    let (_,_,first)=fans_entry_at(&f.actors[1],source,&lib,length(source) as f32,1.).unwrap();
    let seam=first[heel]-last[heel];
    assert!(seam.x.abs()<0.001&&seam.z.abs()<0.001,"{alias} X/Z seam: {seam:?}");
    let (_,_,now)=fans_entry_at(&f.actors[1],source,&lib,end as f32-2.,1.).unwrap();
    let (_,_,prev)=fans_entry_at(&f.actors[1],source,&lib,end as f32-4.,1.).unwrap();
    while f.cinematic.intro_age.is_some_and(|age|age<end){assert!(intro_step_live(&mut f,&lib));}
    let _=intro_step_live(&mut f,&lib);
    assert!(f.cinematic.fans_handoff_done,"{alias} no handoff");
    assert!(crate::physics::lynx_intro_history_matches(&f.actors[1],&now,&prev),"{alias} history mismatch");
    for _ in 0..2000{if !intro_step_live(&mut f,&lib){break}}
    assert!(f.cinematic.intro_age.is_none());
    let a=&mut f.actors[1];
    let mut prior=crate::physics::presented(a,&lib,1.);
    for tick in 1..=12{
     crate::core::step_idle_animation_for_test(a,&lib);crate::physics::advance(a,true,&lib);crate::physics::capture(a,&lib);
     let start=crate::physics::presented(a,&lib,0.);let world=crate::physics::presented(a,&lib,1.);
     let err=start.iter().zip(&prior).map(|(p,q)|p.distance(*q)).fold(0.,f32::max);
     if tick==1{assert!(err<0.001,"{alias} first combat sample reset: {err}");}
     assert!(start.iter().chain(&world).all(|p|p.is_finite()));
     prior=world;
    }
    report_handoff_case(index,weapon);
    println!("RF_SHARED_FANS_LIVE_HANDOFF alias={alias} weapon={weapon} nodes=67 seam={seam:?} combat_ticks=12");
   }
 }
 #[test]fn shared_titan_giant_sword_replay_handoff_preserves_live_history(){
   use crate::{campaign::Session,content::Content,input::Controls,profile::Profile};
   let source=data().titan_giant_sword_intro_right.as_ref().expect("verified TitanGiantSword right declaration");
   let (follow,heel)=titan_giant_sword_follow_up(source).expect("verified TitanGiantSword idle declaration");
   assert_eq!((source.first,source.mid,follow.first,follow.mid),(5,2,3,2));
   assert_eq!(crate::original_absolute_pose::frame_count(&follow.clip),Some(follow.end));
   let content=Content::load();
   let mut db:crate::assets::ClipDb=serde_json::from_str(include_str!("../assets/fight/clips.json")).unwrap();
   crate::equipment::add_clips(&mut db);crate::ragdoll::add_clips(&mut db);crate::magic_casts::add_clips(&mut db);
   let lib=Library{db,pages:vec![],bg:Default::default(),front:Default::default()};
   for (alias,weapon) in [
    ("BOSS_TITAN","WEAPON_TITAN_GIANT_SWORD"),
   ]{
    let mut matched=None;
    for (index,stage) in content.fights.iter().enumerate().filter(|(_,s)|s.battle_attrs.get("Alias").is_some_and(|v|v==alias)){
     let mut session=Session::default();let mut f=Fight::default();let mut controls=Controls::default();
     crate::campaign::begin(&mut session,&Profile::default(),&content,&mut f,&mut controls,Some(index),&stage.kind);
     if f.actors[1].weapon_id==weapon{matched=Some((index,f));break}
    }
    let (index,mut f)=matched.unwrap_or_else(||panic!("missing playable shared TitanGiantSword loadout {alias} {weapon}"));
    assert!(matches!(crate::equipment::family(&f.actors[1]),"TitanGiantSword"));
    assert!(select_intro(&f,1).is_some_and(|c|std::ptr::eq(c,source)),"{alias} selected another entry");
    f.cinematic.round_done=true;
    assert!(intro_step_live(&mut f,&lib));
    let end=intro_end(source);
    let (_,_,last)=titan_giant_sword_entry_at(&f.actors[1],source,&lib,length(source) as f32-2.,1.).unwrap();
    let (_,_,first)=titan_giant_sword_entry_at(&f.actors[1],source,&lib,length(source) as f32,1.).unwrap();
    let seam=first[heel]-last[heel];
    assert!(seam.x.abs()<0.001&&seam.z.abs()<0.001,"{alias} X/Z seam: {seam:?}");
    let (_,_,now)=titan_giant_sword_entry_at(&f.actors[1],source,&lib,end as f32-2.,1.).unwrap();
    let (_,_,prev)=titan_giant_sword_entry_at(&f.actors[1],source,&lib,end as f32-4.,1.).unwrap();
    while f.cinematic.intro_age.is_some_and(|age|age<end){assert!(intro_step_live(&mut f,&lib));}
    let _=intro_step_live(&mut f,&lib);
    assert!(f.cinematic.titan_giant_sword_handoff_done,"{alias} no handoff");
    assert!(crate::physics::lynx_intro_history_matches(&f.actors[1],&now,&prev),"{alias} history mismatch");
    for _ in 0..2000{if !intro_step_live(&mut f,&lib){break}}
    assert!(f.cinematic.intro_age.is_none());
    let a=&mut f.actors[1];
    let mut prior=crate::physics::presented(a,&lib,1.);
    for tick in 1..=12{
     crate::core::step_idle_animation_for_test(a,&lib);crate::physics::advance(a,true,&lib);crate::physics::capture(a,&lib);
     let start=crate::physics::presented(a,&lib,0.);let world=crate::physics::presented(a,&lib,1.);
     let err=start.iter().zip(&prior).map(|(p,q)|p.distance(*q)).fold(0.,f32::max);
     if tick==1{assert!(err<0.001,"{alias} first combat sample reset: {err}");}
     assert!(start.iter().chain(&world).all(|p|p.is_finite()));
     prior=world;
    }
    report_handoff_case(index,weapon);
    println!("RF_SHARED_TITAN_GIANT_SWORD_LIVE_HANDOFF alias={alias} weapon={weapon} nodes=67 seam={seam:?} combat_ticks=12");
   }
 }
 #[test]fn shared_knuckles_replay_handoff_preserves_live_history(){
   use crate::{campaign::Session,content::Content,input::Controls,profile::Profile};
   let source=data().knuckles_intro_right.as_ref().expect("verified Knuckles right declaration");
   let (follow,heel)=knuckles_follow_up(source).expect("verified Knuckles idle declaration");
   assert_eq!((source.first,source.mid,follow.first,follow.mid),(5,2,3,2));
   assert_eq!(crate::original_absolute_pose::frame_count(&follow.clip),Some(follow.end));
   let content=Content::load();
   let mut db:crate::assets::ClipDb=serde_json::from_str(include_str!("../assets/fight/clips.json")).unwrap();
   crate::equipment::add_clips(&mut db);crate::ragdoll::add_clips(&mut db);crate::magic_casts::add_clips(&mut db);
   let lib=Library{db,pages:vec![],bg:Default::default(),front:Default::default()};
   for (alias,weapon) in [
    ("BOSS_MONK","WEAPON_C2_Z2_MONK_KATAR"),
    ("BOSS_SHADOW","WEAPON_KNUCKLES"),
    ("BOSS_KENADO_RF2","WEAPON_SPRING25_KNUCKLES"),
    ("BOSS_MR_RAZER","WEAPON_KNUCKLES"),
    ("RAIDBOSS_Stone","WEAPON_SUPER_KNUCKLES"),
   ]{
    let mut matched=None;
    for (index,stage) in content.fights.iter().enumerate().filter(|(_,s)|s.battle_attrs.get("Alias").is_some_and(|v|v==alias)){
     let mut session=Session::default();let mut f=Fight::default();let mut controls=Controls::default();
     crate::campaign::begin(&mut session,&Profile::default(),&content,&mut f,&mut controls,Some(index),&stage.kind);
     if f.actors[1].weapon_id==weapon{matched=Some((index,f));break}
    }
    let (index,mut f)=matched.unwrap_or_else(||panic!("missing playable shared Knuckles loadout {alias} {weapon}"));
    assert!(matches!(crate::equipment::family(&f.actors[1]),"Knuckles"|"CrescentKnives"|"Katars"|"MonkKatars"));
    assert!(select_intro(&f,1).is_some_and(|c|std::ptr::eq(c,source)),"{alias} selected another entry");
    f.cinematic.round_done=true;
    assert!(intro_step_live(&mut f,&lib));
    let end=intro_end(source);
    let (_,_,last)=knuckles_entry_at(&f.actors[1],source,&lib,length(source) as f32-2.,1.).unwrap();
    let (_,_,first)=knuckles_entry_at(&f.actors[1],source,&lib,length(source) as f32,1.).unwrap();
    let seam=first[heel]-last[heel];
    assert!(seam.x.abs()<0.001&&seam.z.abs()<0.001,"{alias} X/Z seam: {seam:?}");
    let (_,_,now)=knuckles_entry_at(&f.actors[1],source,&lib,end as f32-2.,1.).unwrap();
    let (_,_,prev)=knuckles_entry_at(&f.actors[1],source,&lib,end as f32-4.,1.).unwrap();
    while f.cinematic.intro_age.is_some_and(|age|age<end){assert!(intro_step_live(&mut f,&lib));}
    let _=intro_step_live(&mut f,&lib);
    assert!(f.cinematic.knuckles_handoff_done,"{alias} no handoff");
    assert!(crate::physics::lynx_intro_history_matches(&f.actors[1],&now,&prev),"{alias} history mismatch");
    for _ in 0..2000{if !intro_step_live(&mut f,&lib){break}}
    assert!(f.cinematic.intro_age.is_none());
    let a=&mut f.actors[1];
    let mut prior=crate::physics::presented(a,&lib,1.);
    for tick in 1..=12{
     crate::core::step_idle_animation_for_test(a,&lib);crate::physics::advance(a,true,&lib);crate::physics::capture(a,&lib);
     let start=crate::physics::presented(a,&lib,0.);let world=crate::physics::presented(a,&lib,1.);
     let err=start.iter().zip(&prior).map(|(p,q)|p.distance(*q)).fold(0.,f32::max);
     if tick==1{assert!(err<0.001,"{alias} first combat sample reset: {err}");}
     assert!(start.iter().chain(&world).all(|p|p.is_finite()));
     prior=world;
    }
    report_handoff_case(index,weapon);
    println!("RF_SHARED_KNUCKLES_LIVE_HANDOFF alias={alias} weapon={weapon} nodes=67 seam={seam:?} combat_ticks=12");
   }
 }
 #[test]fn june_replay_handoff_and_first_combat_ticks(){
   use crate::{campaign::Session,content::Content,input::Controls,profile::Profile};
   let source=data().june_intro_right.as_ref().expect("verified June right declaration");
   let (follow,heel)=june_follow_up(source).expect("verified June idle declaration");
   let content=Content::load();
   let (index,stage)=content.fights.iter().enumerate().find(|(_,s)|s.kind=="BOSSES_REPLAYABLE"&&
     s.battle_attrs.get("Alias").is_some_and(|alias|alias=="BOSS_JUNE")).expect("playable June stage");
   let mut session=Session::default();let mut f=Fight::default();let mut controls=Controls::default();
   crate::campaign::begin(&mut session,&Profile::default(),&content,&mut f,&mut controls,Some(index),&stage.kind);
   assert_eq!(f.actors[1].weapon_id,"WEAPON_JUNE");
   assert!(f.cinematic.june_replay);
   assert!(select_intro(&f,1).is_some_and(|c|std::ptr::eq(c,source)));
   let mut db:crate::assets::ClipDb=serde_json::from_str(include_str!("../assets/fight/clips.json")).unwrap();
   crate::equipment::add_clips(&mut db);crate::ragdoll::add_clips(&mut db);crate::magic_casts::add_clips(&mut db);
   let lib=Library{db,pages:vec![],bg:Default::default(),front:Default::default()};
   f.cinematic.round_done=true;
   assert!(intro_step_live(&mut f,&lib));
   assert!(selected_intro(&f,1).is_some_and(|c|std::ptr::eq(c,source)));
   let end=intro_end(source);
   let (_,_,last)=june_entry_at(&f.actors[1],source,&lib,length(source) as f32-2.,1.).unwrap();
   let (_,_,first)=june_entry_at(&f.actors[1],source,&lib,length(source) as f32,1.).unwrap();
   let seam=first[heel]-last[heel];
   assert!(seam.x.abs()<0.001&&seam.z.abs()<0.001,"June X/Z seam: {seam:?}");
   let (_,_,now)=june_entry_at(&f.actors[1],source,&lib,end as f32-2.,1.).unwrap();
   let (_,_,prev)=june_entry_at(&f.actors[1],source,&lib,end as f32-4.,1.).unwrap();
   while f.cinematic.intro_age.is_some_and(|age|age<end){assert!(intro_step_live(&mut f,&lib));}
   let _=intro_step_live(&mut f,&lib);
   assert!(f.cinematic.june_handoff_done);
   assert!(crate::physics::lynx_intro_history_matches(&f.actors[1],&now,&prev));
   for _ in 0..2000{if !intro_step_live(&mut f,&lib){break}}
   assert!(f.cinematic.intro_age.is_none());
   let a=&mut f.actors[1];let mut prior=crate::physics::presented(a,&lib,1.);
   for (node,(actual,expected)) in prior.iter().zip(&now).enumerate(){
    assert!(actual.distance(*expected)<0.001,"June endpoint node {node}");
   }
   for tick in 1..=12{
    crate::core::step_idle_animation_for_test(a,&lib);crate::physics::advance(a,true,&lib);crate::physics::capture(a,&lib);
    let start=crate::physics::presented(a,&lib,0.);let world=crate::physics::presented(a,&lib,1.);
    let err=start.iter().zip(&prior).map(|(p,q)|p.distance(*q)).fold(0.,f32::max);
    if tick==1{assert!(err<0.001,"June first combat sample reset: {err}");}
    assert!(start.iter().chain(&world).all(|p|p.is_finite()));
    prior=world;
   }
   report_handoff_case(index,&f.actors[1].weapon_id);
   if data().june_entry_persistent{
    let first=june_entry_effect_draws(&f,&lib,1.);
    assert_eq!(first.len(),data().june_entry_effects.len());
    assert!(first.iter().all(|(_,at,rotation,age)|at.is_finite()&&rotation.is_finite()&&*age>=0.));
    let before=first.iter().map(|(_,_,_,age)|*age).collect::<Vec<_>>();
    f.physics_ticks+=120;
    let after=june_entry_effect_draws(&f,&lib,1.);
    assert_eq!(after.len(),before.len());
    assert!(after.iter().zip(before).all(|((_,_,_,age),old)|(*age-old-1.).abs()<0.02));
    f.actors[1].weapon_id.clear();
    assert!(june_entry_effect_draws(&f,&lib,1.).is_empty());
   }
   println!("RF_JUNE_ENTRY_HANDOFF nodes=67 seam={:?} physical_ticks={} idle_frames={} combat_ticks=12",seam,end/2,follow.end);
 }
 #[test]fn nonna_replay_handoff_and_first_combat_ticks(){
   use crate::{campaign::Session,content::Content,input::Controls,profile::Profile};
   let source=data().nonna_intro_right.as_ref().expect("verified Nonna right declaration");
   let (follow,heel)=nonna_follow_up(source).expect("verified Nonna idle declaration");
   assert_eq!((source.first,source.mid,follow.first,follow.mid),(2,1,2,1));
   let content=Content::load();
   let (index,stage)=content.fights.iter().enumerate().find(|(_,s)|s.kind=="BOSSES_REPLAYABLE"&&
     s.battle_attrs.get("Alias").is_some_and(|alias|alias=="BOSS_NONNA")).expect("playable Nonna stage");
   let mut session=Session::default();let mut f=Fight::default();let mut controls=Controls::default();
   crate::campaign::begin(&mut session,&Profile::default(),&content,&mut f,&mut controls,Some(index),&stage.kind);
   assert_eq!(f.actors[1].weapon_id,"WEAPON_NONNA");
   assert!(f.cinematic.nonna_replay);
   assert!(select_intro(&f,1).is_some_and(|c|std::ptr::eq(c,source)));
   let mut db:crate::assets::ClipDb=serde_json::from_str(include_str!("../assets/fight/clips.json")).unwrap();
   crate::equipment::add_clips(&mut db);crate::ragdoll::add_clips(&mut db);crate::magic_casts::add_clips(&mut db);
   let lib=Library{db,pages:vec![],bg:Default::default(),front:Default::default()};
   f.cinematic.round_done=true;
   assert!(intro_step_live(&mut f,&lib));
   assert!(selected_intro(&f,1).is_some_and(|c|std::ptr::eq(c,source)));
   let end=intro_end(source);
   let (_,_,last)=nonna_entry_at(&f.actors[1],source,&lib,length(source) as f32-2.,1.).unwrap();
   let (_,_,first)=nonna_entry_at(&f.actors[1],source,&lib,length(source) as f32,1.).unwrap();
   let seam=first[heel]-last[heel];
   assert!(seam.x.abs()<0.001&&seam.z.abs()<0.001,"Nonna X/Z seam: {seam:?}");
   let (_,_,now)=nonna_entry_at(&f.actors[1],source,&lib,end as f32-2.,1.).unwrap();
   let (_,_,prev)=nonna_entry_at(&f.actors[1],source,&lib,end as f32-4.,1.).unwrap();
   while f.cinematic.intro_age.is_some_and(|age|age<end){assert!(intro_step_live(&mut f,&lib));}
   let _=intro_step_live(&mut f,&lib);
   assert!(f.cinematic.nonna_handoff_done);
   assert!(crate::physics::lynx_intro_history_matches(&f.actors[1],&now,&prev));
   for _ in 0..2000{if !intro_step_live(&mut f,&lib){break}}
   assert!(f.cinematic.intro_age.is_none());
   let a=&mut f.actors[1];let mut prior=crate::physics::presented(a,&lib,1.);
   for (node,(actual,expected)) in prior.iter().zip(&now).enumerate(){
    assert!(actual.distance(*expected)<0.001,"Nonna endpoint node {node}");
   }
   for tick in 1..=12{
    crate::core::step_idle_animation_for_test(a,&lib);crate::physics::advance(a,true,&lib);crate::physics::capture(a,&lib);
    let start=crate::physics::presented(a,&lib,0.);let world=crate::physics::presented(a,&lib,1.);
    let err=start.iter().zip(&prior).map(|(p,q)|p.distance(*q)).fold(0.,f32::max);
    if tick==1{assert!(err<0.001,"Nonna first combat sample reset: {err}");}
    assert!(start.iter().chain(&world).all(|p|p.is_finite()));
    prior=world;
   }
   report_handoff_case(index,&a.weapon_id);
   println!("RF_NONNA_ENTRY_HANDOFF nodes=67 seam={:?} physical_ticks={} idle_frames={} combat_ticks=12",seam,end/2,follow.end);
 }
 #[test]fn shadow_sf3_replay_handoff_and_first_combat_ticks(){
   use crate::{campaign::Session,content::Content,input::Controls,profile::Profile};
   let source=data().shadow_sf3_intro_right.as_ref().expect("verified Shadow SF3 right declaration");
   let (follow,heel)=shadow_sf3_follow_up(source).expect("verified Shadow SF3 idle declaration");
   assert_eq!((source.first,source.mid,follow.first,follow.mid),(3,1,3,6));
   let content=Content::load();
   let mut selected=None;
   for (index,stage) in content.fights.iter().enumerate().filter(|(_,s)|s.kind=="BOSSES_REPLAYABLE"&&
     s.battle_attrs.get("Alias").is_some_and(|alias|alias=="BOSS_SHADOW")){
    let mut session=Session::default();let mut f=Fight::default();let mut controls=Controls::default();
    crate::campaign::begin(&mut session,&Profile::default(),&content,&mut f,&mut controls,Some(index),&stage.kind);
    if f.actors[1].weapon_id=="WEAPON_SHADOW_SF3"{selected=Some((index,f));break;}
    assert!(!select_intro(&f,1).is_some_and(|c|std::ptr::eq(c,source)),"ordinary Shadow must not use SF3 entry");
   }
   let (index,mut f)=selected.expect("playable Shadow SF3 encounter and exact weapon");
   assert!(f.cinematic.shadow_sf3_replay);
   assert!(select_intro(&f,1).is_some_and(|c|std::ptr::eq(c,source)));
   let mut db:crate::assets::ClipDb=serde_json::from_str(include_str!("../assets/fight/clips.json")).unwrap();
   crate::equipment::add_clips(&mut db);crate::ragdoll::add_clips(&mut db);crate::magic_casts::add_clips(&mut db);
   let lib=Library{db,pages:vec![],bg:Default::default(),front:Default::default()};
   f.cinematic.round_done=true;
   assert!(intro_step_live(&mut f,&lib));
   assert!(selected_intro(&f,1).is_some_and(|c|std::ptr::eq(c,source)));
   let end=intro_end(source);
   let (_,_,last)=shadow_sf3_entry_at(&f.actors[1],source,&lib,length(source) as f32-2.,1.).unwrap();
   let (_,_,first)=shadow_sf3_entry_at(&f.actors[1],source,&lib,length(source) as f32,1.).unwrap();
   let seam=first[heel]-last[heel];
   assert!(seam.x.abs()<0.001&&seam.z.abs()<0.001,"Shadow SF3 X/Z seam: {seam:?}");
   let (_,_,now)=shadow_sf3_entry_at(&f.actors[1],source,&lib,end as f32-2.,1.).unwrap();
   let (_,_,prev)=shadow_sf3_entry_at(&f.actors[1],source,&lib,end as f32-4.,1.).unwrap();
   while f.cinematic.intro_age.is_some_and(|age|age<end){assert!(intro_step_live(&mut f,&lib));}
   let _=intro_step_live(&mut f,&lib);
   assert!(f.cinematic.shadow_sf3_handoff_done);
   assert!(crate::physics::lynx_intro_history_matches(&f.actors[1],&now,&prev));
   for _ in 0..2000{if !intro_step_live(&mut f,&lib){break}}
   assert!(f.cinematic.intro_age.is_none());
   let a=&mut f.actors[1];let mut prior=crate::physics::presented(a,&lib,1.);
   for (node,(actual,expected)) in prior.iter().zip(&now).enumerate(){
    assert!(actual.distance(*expected)<0.001,"Shadow SF3 endpoint node {node}");
   }
   for tick in 1..=12{
    crate::core::step_idle_animation_for_test(a,&lib);crate::physics::advance(a,true,&lib);crate::physics::capture(a,&lib);
    let start=crate::physics::presented(a,&lib,0.);let world=crate::physics::presented(a,&lib,1.);
    let err=start.iter().zip(&prior).map(|(p,q)|p.distance(*q)).fold(0.,f32::max);
    if tick==1{assert!(err<0.001,"Shadow SF3 first combat sample reset: {err}");}
    assert!(start.iter().chain(&world).all(|p|p.is_finite()));
    prior=world;
   }
   report_handoff_case(index,&a.weapon_id);
   println!("RF_SHADOW_SF3_ENTRY_HANDOFF nodes=67 seam={:?} physical_ticks={} idle_frames={} combat_ticks=12",seam,end/2,follow.end);
 }
 #[test]fn kibo_replay_handoff_and_first_combat_ticks(){
   use crate::{campaign::Session,content::Content,input::Controls,profile::Profile};
   let source=data().kibo_intro_right.as_ref().expect("verified Kibo right declaration");
   let (follow,heel)=kibo_follow_up(source).expect("verified Kibo idle declaration");
   assert_eq!((follow.first,follow.end,length(follow)),(3,40,228));
   let content=Content::load();
   let (index,stage)=content.fights.iter().enumerate().find(|(_,s)|s.kind=="BOSSES_REPLAYABLE"&&
     s.battle_attrs.get("Alias").is_some_and(|alias|alias=="BOSS_KIBO")).expect("playable Kibo stage");
   let mut session=Session::default();let mut f=Fight::default();let mut controls=Controls::default();
   crate::campaign::begin(&mut session,&Profile::default(),&content,&mut f,&mut controls,Some(index),&stage.kind);
   assert_eq!(f.actors[1].weapon_id,"WEAPON_BURNING_PROMISES_ABILITY");
   assert!(f.cinematic.kibo_replay);
   assert!(select_intro(&f,1).is_some_and(|c|std::ptr::eq(c,source)));
   let mut db:crate::assets::ClipDb=serde_json::from_str(include_str!("../assets/fight/clips.json")).unwrap();
   crate::equipment::add_clips(&mut db);crate::ragdoll::add_clips(&mut db);crate::magic_casts::add_clips(&mut db);
   let lib=Library{db,pages:vec![],bg:Default::default(),front:Default::default()};
   f.cinematic.round_done=true;
   assert!(intro_step_live(&mut f,&lib));
   assert!(selected_intro(&f,1).is_some_and(|c|std::ptr::eq(c,source)));
   let end=intro_end(source);
   let (_,_,last)=kibo_entry_at(&f.actors[1],source,&lib,length(source) as f32-2.,1.).unwrap();
   let (_,_,first)=kibo_entry_at(&f.actors[1],source,&lib,length(source) as f32,1.).unwrap();
   let seam=first[heel]-last[heel];
   assert!(seam.x.abs()<0.001&&seam.z.abs()<0.001,"Kibo X/Z seam: {seam:?}");
   let (_,_,now)=kibo_entry_at(&f.actors[1],source,&lib,end as f32-2.,1.).unwrap();
   let (_,_,prev)=kibo_entry_at(&f.actors[1],source,&lib,end as f32-4.,1.).unwrap();
   while f.cinematic.intro_age.is_some_and(|age|age<end){assert!(intro_step_live(&mut f,&lib));}
   let _=intro_step_live(&mut f,&lib);
   assert!(f.cinematic.kibo_handoff_done);
   assert!(crate::physics::lynx_intro_history_matches(&f.actors[1],&now,&prev));
   for _ in 0..2000{if !intro_step_live(&mut f,&lib){break}}
   assert!(f.cinematic.intro_age.is_none());
   let a=&mut f.actors[1];let mut prior=crate::physics::presented(a,&lib,1.);
   for (node,(actual,expected)) in prior.iter().zip(&now).enumerate(){
    assert!(actual.distance(*expected)<0.001,"Kibo endpoint node {node}");
   }
   for tick in 1..=12{
    crate::core::step_idle_animation_for_test(a,&lib);crate::physics::advance(a,true,&lib);crate::physics::capture(a,&lib);
    let start=crate::physics::presented(a,&lib,0.);let world=crate::physics::presented(a,&lib,1.);
    let err=start.iter().zip(&prior).map(|(p,q)|p.distance(*q)).fold(0.,f32::max);
    if tick==1{assert!(err<0.001,"Kibo first combat sample reset: {err}");}
    assert!(start.iter().chain(&world).all(|p|p.is_finite()));
    prior=world;
   }
   report_handoff_case(index,&a.weapon_id);
   println!("RF_KIBO_ENTRY_HANDOFF nodes=67 seam={:?} physical_ticks={} idle_frames={} combat_ticks=12",seam,end/2,follow.end);
 }
 #[test]fn fight_banner_blocks_gameplay_until_native_duration(){
  let mut f=Fight::default();
  f.start_banner=true;
  f.cinematic.intro_age=Some(u32::MAX);
  f.cinematic.round_done=true;
  let remaining=f.remaining;
  assert!(intro_step(&mut f));
  assert_eq!(f.cinematic.fight_banner_age,Some(0));
  for age in 1..crate::prefight::FIGHT_TICKS{
   assert!(intro_step(&mut f));
   assert_eq!(f.cinematic.fight_banner_age,Some(age));
   assert!(f.cinematic.intro_age.is_some());
  }
  assert!(!intro_step(&mut f));
  assert!(f.cinematic.intro_age.is_none());
  assert!(f.cinematic.fight_banner_age.is_none());
  assert!(!f.start_banner);
  assert_eq!(f.remaining,remaining);
  assert_eq!(f.ticks,0);
 }
 #[test]fn round_precedes_intro_and_fight(){
  let mut f=Fight::default();
  f.ready=true;f.start_banner=true;f.cinematic.intro_age=Some(u32::MAX);
  f.vs_left=1;assert!(!round_visible(&f));f.vs_left=0;
  let remaining=f.remaining;
  for age in 1..crate::prefight::ROUND_TICKS{
   assert!(round_visible(&f));assert!(intro_step(&mut f));
   assert_eq!(f.cinematic.round_age,age);
   assert!(f.cinematic.fight_banner_age.is_none());
   assert_eq!(f.cinematic.intro_age,Some(u32::MAX));
  }
  assert!(intro_step(&mut f));assert!(!round_visible(&f));
  assert_eq!(f.cinematic.fight_banner_age,Some(0));
  assert_eq!(f.remaining,remaining);assert_eq!(f.ticks,0);
 }
 #[test]fn entire_entry_chain_consumes_only_authored_intervals(){
  let itu=data().itu_intro.as_ref().expect("verified Itu left declaration");
  for clip in [None,Some(itu)]{
   for with_vs in [false,true]{
    let mut f=Fight::default();
    f.ready=true;f.start_banner=true;f.cinematic.intro_age=Some(0);
    f.cinematic.intro_selection=Some([clip,None]);
    f.vs_left=if with_vs{crate::prefight::VS_TICKS}else{0};
    let remaining=f.remaining;
    let vs=f.vs_left;
    for _ in 0..vs{
     assert!(!round_visible(&f));
     assert!(advance_vs(&mut f));
     assert_eq!(f.cinematic.intro_age,Some(0));
    }
    assert!(!advance_vs(&mut f));
    assert!(round_visible(&f));
    for age in 1..crate::prefight::ROUND_TICKS{
     assert!(intro_step(&mut f));
     assert!(round_visible(&f));
     assert_eq!(f.cinematic.round_age,age);
     assert_eq!(f.cinematic.intro_age,Some(0));
    }
    let intro_ticks=clip.map_or(0,|c|(intro_end(c)+1)/2);
    for tick in 1..=intro_ticks{
     assert!(intro_step(&mut f));
     assert!(!round_visible(&f));
     assert!(f.cinematic.fight_banner_age.is_none());
     assert_eq!(f.cinematic.intro_age,Some(tick*2));
    }
    assert!(intro_step(&mut f));
    assert_eq!(f.cinematic.fight_banner_age,Some(0));
    for age in 1..crate::prefight::FIGHT_TICKS{
     assert!(intro_step(&mut f));
     assert_eq!(f.cinematic.fight_banner_age,Some(age));
    }
    assert!(!intro_step(&mut f));
    assert!(!f.start_banner);
    assert!(f.cinematic.intro_age.is_none());
    assert_eq!(f.remaining,remaining);
    assert_eq!(f.ticks,0);
    println!("RF_ENTRY_CHAIN_TICKS vs={} round={} intro={} fight={}",vs,crate::prefight::ROUND_TICKS,intro_ticks,crate::prefight::FIGHT_TICKS);
   }
  }
 }
 #[test]fn round_visibility_restores_existing_render_state(){
  let mut f=Fight::default();
  f.ready=true;f.start_banner=true;f.cinematic.intro_age=Some(0);
  for base in [Visibility::Visible,Visibility::Inherited,Visibility::Hidden]{
   assert_eq!(entry_visibility(&f,base),Visibility::Hidden);
  }
  f.cinematic.round_done=true;
  for base in [Visibility::Visible,Visibility::Inherited,Visibility::Hidden]{
   assert_eq!(entry_visibility(&f,base),base);
  }
  f.cinematic.round_done=false;f.vs_left=1;
  assert_eq!(entry_visibility(&f,Visibility::Visible),Visibility::Visible);
  f.vs_left=0;f.start_banner=false;
  assert_eq!(entry_visibility(&f,Visibility::Visible),Visibility::Visible);
 }
 #[test]fn source_intro_clock_uses_native_interval_without_changing_victory(){
  for mid in [0,1,2,3,6]{
   let mut c=ClipRef{name:"test".into(),clip:"test".into(),first:2,end:5,mid,native_intro:true,native_no_interp:true,ends_stage:false};
   assert_eq!(stride(&c)/2,mid+1);
   assert_eq!(length(&c),4*(mid+1)*2);
   assert_eq!(stage_mix(&c,0.,true),1.);
   assert_eq!(stage_mix(&c,(length(&c)+BLEND) as f32,true),0.);
   assert_eq!(stage_mix(&c,0.,false),0.);
   c.native_intro=false;
   assert_eq!(stage_mix(&c,0.,true),0.);
   assert_eq!(stride(&c),mid*2);
  }
 }
 #[test]fn no_banner_for_training_without_intro(){
  let mut f=Fight::default();
  assert!(!intro_step(&mut f));
  assert!(f.cinematic.fight_banner_age.is_none());
 }
}
"""
cinematic+=r'''
/// Only the idle section has an independently confirmed model-channel map.
pub(crate) fn entry_weapon_idle_active(f:&Fight,i:usize)->bool{
 if i!=1||round_visible(f)||f.cinematic.fight_banner_age.is_some(){return false}
 let Some(c)=selected_intro(f,i)else{return false};
 let Some(age)=f.cinematic.intro_age else{return false};
 if age.saturating_sub(2)<length(c)||age>=intro_end(c){return false}
 (f.actors[i].weapon_id=="WEAPON_POWER_FISTS"&&!f.cinematic.power_fists_handoff_done&&power_fists_follow_up(c).is_some())||
 (f.actors[i].weapon_id=="WEAPON_CYPHER"&&!f.cinematic.composite_staff_handoff_done&&composite_staff_follow_up(c).is_some())
}
'''
p.write_text(cinematic,encoding="utf-8")
# June intro uses the existing original-atlas effect player while the
# normal battle effects are suppressed by intro_age. Do not mutate shop state.
june_vfx_path=root/"src/vfx.rs"
june_vfx=june_vfx_path.read_text(encoding="utf-8")
june_vfx=replace_once(june_vfx,
    " draw_controller(&mut out,&server,&f.vfx.detached,None,f.physics_ticks,alpha);",
    r''' // Authored June attachments are sampled against the physical entry pose.
 {
  let fit=Transform::from_xyz(0.,-174.,0.);
  for (cue,at,rotation,elapsed) in crate::cinematic::june_entry_effect_draws(&f,&lib,alpha){
   let sprites=shop_effect_draw(&server,&cue.sequence,elapsed,at,&fit,cue.scale,cue.rate,cue.looped,cue.background,rotation);
   let free=MAX_SPRITES.saturating_sub(out.len());
   out.extend(sprites.into_iter().take(free).map(|(sprite,transform)|Draw{sprite,transform,blend:None,decoration:None}));
  }
 }
 draw_controller(&mut out,&server,&f.vfx.detached,None,f.physics_ticks,alpha);''')
june_vfx_path.write_text(june_vfx,encoding="utf-8")
p=root/"src/campaign.rs"
campaign=p.read_text(encoding="utf-8")
screen_transition='s.screen=Screen::Fight;s.dirty=true;s.notice=crate::equipment::note(&f.actors[0]);'
# Keep the current deterministic stage ordering until the source selector
# for multiple Warriors is independently recovered. Resolve exactly once.
campaign=replace_once(campaign,"let tactic=crate::ai::opponent_tactic(s.stage.and_then(|i|c.fights.get(i)));",
    "let selected=resolve_opponent(s.stage.and_then(|i|c.fights.get(i)));let tactic=crate::ai::opponent_tactic(s.stage.and_then(|i|c.fights.get(i)));")
campaign=replace_once(campaign,"if let Some(w)=st.warriors.first(){","if let Some(w)=selected{")
campaign=replace_once(campaign,"s.stage.and_then(|i|c.fights.get(i)).and_then(|st|st.warriors.first()).and_then(|w|crate::damage::enemy(w,c))",
    "selected.and_then(|w|crate::damage::enemy(w,c))")
campaign=replace_once(campaign,screen_transition,
    'f.cinematic.opponent_identity=selected.map(OpponentIdentity::from_warrior);crate::cinematic::bind_boss_replay_intro(f,s.stage.and_then(|i|c.fights.get(i)));'+screen_transition)
campaign+=r'''
/// The exact Warrior used to create the opponent is the only identity source.
pub(crate) fn resolve_opponent(stage:Option<&crate::content::Stage>)->Option<&crate::content::Warrior>{
    stage.and_then(|st|st.warriors.first())
}
#[derive(Clone,Debug,PartialEq,Eq)]
pub(crate) struct OpponentIdentity{
    pub(crate) first_name:Option<String>,
    pub(crate) avatar:Option<String>,
}
impl OpponentIdentity{
    fn from_warrior(w:&crate::content::Warrior)->Self{
        Self{first_name:w.attrs.get("FirstName").cloned(),avatar:w.attrs.get("Avatar").cloned()}
    }
}
#[cfg(test)]
mod opponent_identity_tests{
    use super::*;
    #[test]
    fn exact_stage_identity_and_empty_stage(){
        let c=crate::content::Content::load();
        assert!(resolve_opponent(None).is_none());
        let mut count=0;
        for st in &c.fights{
            match resolve_opponent(Some(st)){
                Some(w)=>{
                    assert!(std::ptr::eq(w,&st.warriors[0]));
                    let id=OpponentIdentity::from_warrior(w);
                    assert_eq!(id.first_name.as_ref(),w.attrs.get("FirstName"));
                    assert_eq!(id.avatar.as_ref(),w.attrs.get("Avatar"));
                    count+=1;
                },
                None=>assert!(st.warriors.is_empty()),
            }
        }
        assert!(count>0);
        let mut f=crate::core::Fight::default();
        let st=c.fights.iter().find(|st|!st.warriors.is_empty()).unwrap();
        f.cinematic.opponent_identity=resolve_opponent(Some(st)).map(OpponentIdentity::from_warrior);
        assert!(f.cinematic.opponent_identity.is_some());
        f=crate::core::Fight::default();
        assert!(f.cinematic.opponent_identity.is_none());
    }
    #[test]
    fn live_round_binds_identity_for_map_zone_stages(){
        let c=crate::content::Content::load();
        let p=crate::profile::Profile::default();
        let mut f=crate::core::Fight::default();
        let mut session=Session::default();
        let mut controls=crate::input::Controls::default();
        let mut count=0;
        for (index,st) in c.fights.iter().enumerate(){
            if !(st.zone=="ZONE_1"||st.zone=="ZONE_RAIDDEMONS"||st.zone.starts_with("ZONE_BOSSES_RF2_")){continue;}
            let expected=resolve_opponent(Some(st)).map(OpponentIdentity::from_warrior);
            begin(&mut session,&p,&c,&mut f,&mut controls,Some(index),&st.kind);
            assert_eq!(f.cinematic.opponent_identity,expected,"stage {}",st.id);
            count+=1;
        }
        assert!(count>0);
        begin(&mut session,&p,&c,&mut f,&mut controls,None,"Training");
        assert!(f.cinematic.opponent_identity.is_none());
        assert_eq!(f.vs_left,0);
    }
}
'''
p.write_text(campaign,encoding="utf-8")
# The fixed-step controller is the only production caller of this live
# handoff; unit tests for the generic stage gate retain the old signature.
p=root/"src/core.rs"
core=p.read_text(encoding="utf-8")
core=replace_once(core,"if f.vs_left>0{f.vs_left-=1;*c=default();return;}","if crate::cinematic::advance_vs(&mut f){*c=default();return;}")
core=replace_once(core,"crate::cinematic::intro_step(&mut f)","crate::cinematic::intro_step_live(&mut f,&lib)")
core+=r'''
#[cfg(test)]
pub(crate) fn step_idle_animation_for_test(a:&mut Actor,lib:&Library){
 animate(a,Move::Idle,lib);
 physics::prepare_event_step(a,lib);
}
'''
p.write_text(core,encoding="utf-8")
# The complete build applies the extended Itu physics overlay later.
# Keep the handoff within the same MotionState implementation so all
# existing regular transitions consume the physical history normally.
p=root/"src/physics.rs"
physics=p.read_text(encoding="utf-8")
physics=replace_once(physics,"pub struct MotionState{",
    "pub struct MotionState{\n power_fists_entry_history:Option<(String,Vec<Vec3>,Vec<Vec3>)>,\n composite_staff_entry_history:Option<(String,[Vec3;8],[Vec3;8])>,")
physics+=r'''
/// Source-bound endpoint transfer for the left Itu entry. This is the
/// port's handoff, not a reconstruction of the native EndsStage executor.
/// Keep all 75 world points, including the previous physical sample.

 /// Transfer the exact last two samples of the Lynx replay follow-up.
 /// This is a port-side endpoint transfer, not the native EndsStage executor.
pub(crate) fn consume_lynx_intro(a:&mut Actor,now:&[Vec3],prev:&[Vec3],clip:&str,raw_last:usize)->bool{
 if a.weapon_id!="WEAPON_NAMESTEALER"||!a.weapon.armed()||
    a.motion.ragdoll.is_some()||now.len()!=67||prev.len()!=67||
    !now.iter().chain(prev).all(|p|p.is_finite())||
    (clip,raw_last)!=("lynx_st_id",40){return false}
 let body:crate::transition::Pose=std::array::from_fn(|i|now[i]);
 let previous:crate::transition::Pose=std::array::from_fn(|i|prev[i]);
 a.x=body[18].x;
 let m=&mut a.motion;
 m.kinematic=Some(body);m.last_world=Some(body);m.previous_world=Some(previous);
 m.anchor_x=a.x;m.anchor_y=m.elevation;m.facing=a.facing;
 m.depth_offset=body[18].z;
 m.clip=clip.into();m.sample_tick=(raw_last*2) as f32;
 m.blend=None;m.native_regular=None;m.native_sample_root=None;
 m.sampled_action=None;m.sampled_source=None;m.advanced_since_capture=false;
 true
}
/// Standard Sai/Hermit right entry, reached only after the source stage gate.
pub(crate) fn consume_hermit_intro(a:&mut Actor,now:&[Vec3],prev:&[Vec3],clip:&str,raw_last:usize)->bool{
 if a.dummy||!a.weapon.armed()||a.motion.ragdoll.is_some()||now.len()!=67||prev.len()!=67||
    !now.iter().chain(prev).all(|p|p.is_finite())||(clip,raw_last)!=("sai_stance_idle",43){return false}
 let body:crate::transition::Pose=std::array::from_fn(|i|now[i]);
 let previous:crate::transition::Pose=std::array::from_fn(|i|prev[i]);
 a.x=body[18].x;
 let m=&mut a.motion;
 m.kinematic=Some(body);m.last_world=Some(body);m.previous_world=Some(previous);
 m.anchor_x=a.x;m.anchor_y=m.elevation;m.facing=a.facing;m.depth_offset=body[18].z;
 m.clip=clip.into();m.sample_tick=(raw_last*2) as f32;
 m.blend=None;m.native_regular=None;m.native_sample_root=None;
 m.sampled_action=None;m.sampled_source=None;m.advanced_since_capture=false;
 true
}
/// Exact two-sample endpoint transfer for the playable June replay.
pub(crate) fn consume_june_intro(a:&mut Actor,now:&[Vec3],prev:&[Vec3],clip:&str,raw_last:usize)->bool{
 if a.dummy||a.weapon_id!="WEAPON_JUNE"||!a.weapon.armed()||a.motion.ragdoll.is_some()||
    now.len()!=67||prev.len()!=67||!now.iter().chain(prev).all(|p|p.is_finite())||
    clip!="june_start_idle"||crate::original_absolute_pose::frame_count(clip)!=raw_last.checked_add(1){return false}
 let body:crate::transition::Pose=std::array::from_fn(|i|now[i]);
 let previous:crate::transition::Pose=std::array::from_fn(|i|prev[i]);
 a.x=body[18].x;
 let m=&mut a.motion;
 m.kinematic=Some(body);m.last_world=Some(body);m.previous_world=Some(previous);
 m.anchor_x=a.x;m.anchor_y=m.elevation;m.facing=a.facing;m.depth_offset=body[18].z;
 m.clip=clip.into();m.sample_tick=(raw_last*2) as f32;
 m.blend=None;m.native_regular=None;m.native_sample_root=None;
 m.sampled_action=None;m.sampled_source=None;m.advanced_since_capture=false;
 true
}
pub(crate) fn consume_nonna_intro(a:&mut Actor,now:&[Vec3],prev:&[Vec3],clip:&str,raw_last:usize)->bool{
 if a.dummy||a.weapon_id!="WEAPON_NONNA"||!a.weapon.armed()||a.motion.ragdoll.is_some()||
    now.len()!=67||prev.len()!=67||!now.iter().chain(prev).all(|p|p.is_finite())||
    clip!="nonna_idle"||crate::original_absolute_pose::frame_count(clip)!=raw_last.checked_add(1){return false}
 let body:crate::transition::Pose=std::array::from_fn(|i|now[i]);
 let previous:crate::transition::Pose=std::array::from_fn(|i|prev[i]);
 a.x=body[18].x;
 let m=&mut a.motion;
 m.kinematic=Some(body);m.last_world=Some(body);m.previous_world=Some(previous);
 m.anchor_x=a.x;m.anchor_y=m.elevation;m.facing=a.facing;m.depth_offset=body[18].z;
 m.clip=clip.into();m.sample_tick=(raw_last*2) as f32;
 m.blend=None;m.native_regular=None;m.native_sample_root=None;
 m.sampled_action=None;m.sampled_source=None;m.advanced_since_capture=false;
 true
}
pub(crate) fn consume_shadow_sf3_intro(a:&mut Actor,now:&[Vec3],prev:&[Vec3],clip:&str,raw_last:usize)->bool{
 if a.dummy||a.weapon_id!="WEAPON_SHADOW_SF3"||!a.weapon.armed()||a.motion.ragdoll.is_some()||
    now.len()!=67||prev.len()!=67||!now.iter().chain(prev).all(|p|p.is_finite())||
    clip!="real_startid"||crate::original_absolute_pose::frame_count(clip)!=raw_last.checked_add(1){return false}
 let body:crate::transition::Pose=std::array::from_fn(|i|now[i]);
 let previous:crate::transition::Pose=std::array::from_fn(|i|prev[i]);
 a.x=body[18].x;
 let m=&mut a.motion;
 m.kinematic=Some(body);m.last_world=Some(body);m.previous_world=Some(previous);
 m.anchor_x=a.x;m.anchor_y=m.elevation;m.facing=a.facing;m.depth_offset=body[18].z;
 m.clip=clip.into();m.sample_tick=(raw_last*2) as f32;
 m.blend=None;m.native_regular=None;m.native_sample_root=None;
 m.sampled_action=None;m.sampled_source=None;m.advanced_since_capture=false;
 true
}
pub(crate) fn consume_claws_intro(a:&mut Actor,now:&[Vec3],prev:&[Vec3],clip:&str,raw_last:usize)->bool{
 if a.dummy||!a.weapon.armed()||a.motion.ragdoll.is_some()||
    now.len()!=67||prev.len()!=67||!now.iter().chain(prev).all(|p|p.is_finite())||
    (clip,raw_last)!=("claws_stance_idle",47)||crate::original_absolute_pose::frame_count(clip).is_none_or(|n|n<=raw_last){return false}
 let body:crate::transition::Pose=std::array::from_fn(|i|now[i]);
 let previous:crate::transition::Pose=std::array::from_fn(|i|prev[i]);
 a.x=body[18].x;
 let m=&mut a.motion;
 m.kinematic=Some(body);m.last_world=Some(body);m.previous_world=Some(previous);
 m.anchor_x=a.x;m.anchor_y=m.elevation;m.facing=a.facing;m.depth_offset=body[18].z;
 m.clip=clip.into();m.sample_tick=(raw_last*2) as f32;
 m.blend=None;m.native_regular=None;m.native_sample_root=None;
 m.sampled_action=None;m.sampled_source=None;m.advanced_since_capture=false;
 true
}
pub(crate) fn consume_axes_intro(a:&mut Actor,now:&[Vec3],prev:&[Vec3],clip:&str,raw_last:usize)->bool{
 if a.dummy||!matches!(crate::equipment::family(a),"Axes"|"ButcherKnives"|"DoubleScythe"|"ElectroHammers")||!a.weapon.armed()||a.motion.ragdoll.is_some()||
    now.len()!=67||prev.len()!=67||!now.iter().chain(prev).all(|p|p.is_finite())||
    (clip,raw_last)!=("axe_stance_idle",41)||crate::original_absolute_pose::frame_count(clip).is_none_or(|n|n<=raw_last){return false}
 let body:crate::transition::Pose=std::array::from_fn(|i|now[i]);
 let previous:crate::transition::Pose=std::array::from_fn(|i|prev[i]);
 a.x=body[18].x;
 let m=&mut a.motion;
 m.kinematic=Some(body);m.last_world=Some(body);m.previous_world=Some(previous);
 m.anchor_x=a.x;m.anchor_y=m.elevation;m.facing=a.facing;m.depth_offset=body[18].z;
 m.clip=clip.into();m.sample_tick=(raw_last*2) as f32;
 m.blend=None;m.native_regular=None;m.native_sample_root=None;
 m.sampled_action=None;m.sampled_source=None;m.advanced_since_capture=false;
 true
}
pub(crate) fn consume_spear_intro(a:&mut Actor,now:&[Vec3],prev:&[Vec3],clip:&str,raw_last:usize)->bool{
 if a.dummy||!matches!(crate::equipment::family(a),"Spear"|"Naginata"|"Trident"|"MagariYari"|"GuanDao")||!a.weapon.armed()||a.motion.ragdoll.is_some()||
    now.len()!=67||prev.len()!=67||!now.iter().chain(prev).all(|p|p.is_finite())||
    (clip,raw_last)!=("spear_stance_idle",41)||crate::original_absolute_pose::frame_count(clip).is_none_or(|n|n<=raw_last){return false}
 let body:crate::transition::Pose=std::array::from_fn(|i|now[i]);
 let previous:crate::transition::Pose=std::array::from_fn(|i|prev[i]);
 a.x=body[18].x;
 let m=&mut a.motion;
 m.kinematic=Some(body);m.last_world=Some(body);m.previous_world=Some(previous);
 m.anchor_x=a.x;m.anchor_y=m.elevation;m.facing=a.facing;m.depth_offset=body[18].z;
 m.clip=clip.into();m.sample_tick=(raw_last*2) as f32;
 m.blend=None;m.native_regular=None;m.native_sample_root=None;
 m.sampled_action=None;m.sampled_source=None;m.advanced_since_capture=false;
 true
}
pub(crate) fn consume_two_handed_intro(a:&mut Actor,now:&[Vec3],prev:&[Vec3],clip:&str,raw_last:usize)->bool{
 if a.dummy||!matches!(crate::equipment::family(a),"TwoHanded"|"TwoHandedBlunt"|"Cudgel")||!a.weapon.armed()||a.motion.ragdoll.is_some()||
    now.len()!=67||prev.len()!=67||!now.iter().chain(prev).all(|p|p.is_finite())||
    (clip,raw_last)!=("two_hand_stance_idle",49)||crate::original_absolute_pose::frame_count(clip).is_none_or(|n|n<=raw_last){return false}
 let body:crate::transition::Pose=std::array::from_fn(|i|now[i]);
 let previous:crate::transition::Pose=std::array::from_fn(|i|prev[i]);
 a.x=body[18].x;
 let m=&mut a.motion;
 m.kinematic=Some(body);m.last_world=Some(body);m.previous_world=Some(previous);
 m.anchor_x=a.x;m.anchor_y=m.elevation;m.facing=a.facing;m.depth_offset=body[18].z;
 m.clip=clip.into();m.sample_tick=(raw_last*2) as f32;
 m.blend=None;m.native_regular=None;m.native_sample_root=None;
 m.sampled_action=None;m.sampled_source=None;m.advanced_since_capture=false;
 true
}
pub(crate) fn consume_katana_intro(a:&mut Actor,now:&[Vec3],prev:&[Vec3],clip:&str,raw_last:usize)->bool{
 if a.dummy||!matches!(crate::equipment::family(a),"Katana"|"NinjaSword"|"ShogunKatana")||!a.weapon.armed()||a.motion.ragdoll.is_some()||
    now.len()!=67||prev.len()!=67||!now.iter().chain(prev).all(|p|p.is_finite())||
    (clip,raw_last)!=("katana_stance_idle",39)||crate::original_absolute_pose::frame_count(clip).is_none_or(|n|n<=raw_last){return false}
 let body:crate::transition::Pose=std::array::from_fn(|i|now[i]);
 let previous:crate::transition::Pose=std::array::from_fn(|i|prev[i]);
 a.x=body[18].x;
 let m=&mut a.motion;
 m.kinematic=Some(body);m.last_world=Some(body);m.previous_world=Some(previous);
 m.anchor_x=a.x;m.anchor_y=m.elevation;m.facing=a.facing;m.depth_offset=body[18].z;
 m.clip=clip.into();m.sample_tick=(raw_last*2) as f32;
 m.blend=None;m.native_regular=None;m.native_sample_root=None;
 m.sampled_action=None;m.sampled_source=None;m.advanced_since_capture=false;
 true
}
pub(crate) fn consume_hunter_claws_intro(a:&mut Actor,now:&[Vec3],prev:&[Vec3],clip:&str,raw_last:usize)->bool{
 if a.dummy||!matches!(crate::equipment::family(a),"HunterClaws")||!a.weapon.armed()||a.motion.ragdoll.is_some()||
    now.len()!=67||prev.len()!=67||!now.iter().chain(prev).all(|p|p.is_finite())||
    (clip,raw_last)!=("claws_stance_idle",47)||crate::original_absolute_pose::frame_count(clip).is_none_or(|n|n<=raw_last){return false}
 let body:crate::transition::Pose=std::array::from_fn(|i|now[i]);
 let previous:crate::transition::Pose=std::array::from_fn(|i|prev[i]);
 a.x=body[18].x;
 let m=&mut a.motion;
 m.kinematic=Some(body);m.last_world=Some(body);m.previous_world=Some(previous);
 m.anchor_x=a.x;m.anchor_y=m.elevation;m.facing=a.facing;m.depth_offset=body[18].z;
 m.clip=clip.into();m.sample_tick=(raw_last*2) as f32;
 m.blend=None;m.native_regular=None;m.native_sample_root=None;
 m.sampled_action=None;m.sampled_source=None;m.advanced_since_capture=false;
 true
}
pub(crate) fn consume_swords_intro(a:&mut Actor,now:&[Vec3],prev:&[Vec3],clip:&str,raw_last:usize)->bool{
 if a.dummy||!matches!(crate::equipment::family(a),"Swords"|"ShuangGou"|"ChineseSabers"|"BigSwords"|"Sickles"|"Machete"|"Wakidzashi")||!a.weapon.armed()||a.motion.ragdoll.is_some()||
    now.len()!=67||prev.len()!=67||!now.iter().chain(prev).all(|p|p.is_finite())||
    clip!="swords_stance_idle"||crate::original_absolute_pose::frame_count(clip)!=raw_last.checked_add(1){return false}
 let body:crate::transition::Pose=std::array::from_fn(|i|now[i]);
 let previous:crate::transition::Pose=std::array::from_fn(|i|prev[i]);
 a.x=body[18].x;
 let m=&mut a.motion;
 m.kinematic=Some(body);m.last_world=Some(body);m.previous_world=Some(previous);
 m.anchor_x=a.x;m.anchor_y=m.elevation;m.facing=a.facing;m.depth_offset=body[18].z;
 m.clip=clip.into();m.sample_tick=(raw_last*2) as f32;
 m.blend=None;m.native_regular=None;m.native_sample_root=None;
 m.sampled_action=None;m.sampled_source=None;m.advanced_since_capture=false;
 true
}
pub(crate) fn consume_batons_intro(a:&mut Actor,now:&[Vec3],prev:&[Vec3],clip:&str,raw_last:usize)->bool{
 if a.dummy||!matches!(crate::equipment::family(a),"Batons"|"BattleHammers"|"FireBatons")||!a.weapon.armed()||a.motion.ragdoll.is_some()||
    now.len()!=67||prev.len()!=67||!now.iter().chain(prev).all(|p|p.is_finite())||
    clip!="sticks_stance_idle"||crate::original_absolute_pose::frame_count(clip)!=raw_last.checked_add(1){return false}
 let body:crate::transition::Pose=std::array::from_fn(|i|now[i]);
 let previous:crate::transition::Pose=std::array::from_fn(|i|prev[i]);
 a.x=body[18].x;
 let m=&mut a.motion;
 m.kinematic=Some(body);m.last_world=Some(body);m.previous_world=Some(previous);
 m.anchor_x=a.x;m.anchor_y=m.elevation;m.facing=a.facing;m.depth_offset=body[18].z;
 m.clip=clip.into();m.sample_tick=(raw_last*2) as f32;
 m.blend=None;m.native_regular=None;m.native_sample_root=None;
 m.sampled_action=None;m.sampled_source=None;m.advanced_since_capture=false;
 true
}
pub(crate) fn consume_tonfa_intro(a:&mut Actor,now:&[Vec3],prev:&[Vec3],clip:&str,raw_last:usize)->bool{
 if a.dummy||!matches!(crate::equipment::family(a),"Tonfa"|"TonfaGuns")||!a.weapon.armed()||a.motion.ragdoll.is_some()||
    now.len()!=67||prev.len()!=67||!now.iter().chain(prev).all(|p|p.is_finite())||
    clip!="tonfa_stance_idle"||crate::original_absolute_pose::frame_count(clip)!=raw_last.checked_add(1){return false}
 let body:crate::transition::Pose=std::array::from_fn(|i|now[i]);
 let previous:crate::transition::Pose=std::array::from_fn(|i|prev[i]);
 a.x=body[18].x;
 let m=&mut a.motion;
 m.kinematic=Some(body);m.last_world=Some(body);m.previous_world=Some(previous);
 m.anchor_x=a.x;m.anchor_y=m.elevation;m.facing=a.facing;m.depth_offset=body[18].z;
 m.clip=clip.into();m.sample_tick=(raw_last*2) as f32;
 m.blend=None;m.native_regular=None;m.native_sample_root=None;
 m.sampled_action=None;m.sampled_source=None;m.advanced_since_capture=false;
 true
}
pub(crate) fn consume_power_fists_intro(a:&mut Actor,now:&[Vec3],prev:&[Vec3],clip:&str,raw_last:usize)->bool{
 if a.dummy||!matches!(crate::equipment::family(a),"PowerFists"|"PowerFistsPrometheus")||!a.weapon.armed()||a.motion.ragdoll.is_some()||
    now.len()!=209||prev.len()!=209||!now.iter().chain(prev).all(|p|p.is_finite())||
    clip!="power_fists_stance_idle"||crate::original_absolute_pose::frame_count(clip)!=raw_last.checked_add(1){return false}
 let body:crate::transition::Pose=std::array::from_fn(|i|now[i]);
 let previous:crate::transition::Pose=std::array::from_fn(|i|prev[i]);
 a.x=body[18].x;
 let m=&mut a.motion;
 m.power_fists_entry_history=Some((a.weapon_id.clone(),now[67..].to_vec(),prev[67..].to_vec()));
 m.kinematic=Some(body);m.last_world=Some(body);m.previous_world=Some(previous);
 m.anchor_x=a.x;m.anchor_y=m.elevation;m.facing=a.facing;m.depth_offset=body[18].z;
 m.clip=clip.into();m.sample_tick=(raw_last*2) as f32;
 m.blend=None;m.native_regular=None;m.native_sample_root=None;
 m.sampled_action=None;m.sampled_source=None;m.advanced_since_capture=false;
 true
}
/// Exact original extended endpoint, scoped to the equipped weapon identity.
/// This is a seed for the weapon solver, not a replacement for live macro evaluation.
pub(crate) fn power_fists_entry_history(a:&Actor)->Option<(&[Vec3],&[Vec3])>{
 let (weapon,now,prev)=a.motion.power_fists_entry_history.as_ref()?;
 if a.weapon_id!=*weapon||!a.weapon.armed()||a.motion.ragdoll.is_some()||
    !matches!(crate::equipment::family(a),"PowerFists"|"PowerFistsPrometheus")||
    now.len()!=142||prev.len()!=142{return None}
 Some((now.as_slice(),prev.as_slice()))
}
pub(crate) fn consume_glaive_intro(a:&mut Actor,now:&[Vec3],prev:&[Vec3],clip:&str,raw_last:usize)->bool{
 if a.dummy||!matches!(crate::equipment::family(a),"Glaive"|"SilverGlaive")||!a.weapon.armed()||a.motion.ragdoll.is_some()||
    now.len()!=67||prev.len()!=67||!now.iter().chain(prev).all(|p|p.is_finite())||
    clip!="glaive_stance_idle"||crate::original_absolute_pose::frame_count(clip)!=raw_last.checked_add(1){return false}
 let body:crate::transition::Pose=std::array::from_fn(|i|now[i]);
 let previous:crate::transition::Pose=std::array::from_fn(|i|prev[i]);
 a.x=body[18].x;
 let m=&mut a.motion;
 m.kinematic=Some(body);m.last_world=Some(body);m.previous_world=Some(previous);
 m.anchor_x=a.x;m.anchor_y=m.elevation;m.facing=a.facing;m.depth_offset=body[18].z;
 m.clip=clip.into();m.sample_tick=(raw_last*2) as f32;
 m.blend=None;m.native_regular=None;m.native_sample_root=None;
 m.sampled_action=None;m.sampled_source=None;m.advanced_since_capture=false;
 true
}
pub(crate) fn consume_staff_intro(a:&mut Actor,now:&[Vec3],prev:&[Vec3],clip:&str,raw_last:usize)->bool{
 if a.dummy||!matches!(crate::equipment::family(a),"Staff"|"WandererStaff")||!a.weapon.armed()||a.motion.ragdoll.is_some()||
    now.len()!=67||prev.len()!=67||!now.iter().chain(prev).all(|p|p.is_finite())||
    clip!="staff_stance_idle"||crate::original_absolute_pose::frame_count(clip)!=raw_last.checked_add(1){return false}
 let body:crate::transition::Pose=std::array::from_fn(|i|now[i]);
 let previous:crate::transition::Pose=std::array::from_fn(|i|prev[i]);
 a.x=body[18].x;
 let m=&mut a.motion;
 m.kinematic=Some(body);m.last_world=Some(body);m.previous_world=Some(previous);
 m.anchor_x=a.x;m.anchor_y=m.elevation;m.facing=a.facing;m.depth_offset=body[18].z;
 m.clip=clip.into();m.sample_tick=(raw_last*2) as f32;
 m.blend=None;m.native_regular=None;m.native_sample_root=None;
 m.sampled_action=None;m.sampled_source=None;m.advanced_since_capture=false;
 true
}
pub(crate) fn consume_knives_intro(a:&mut Actor,now:&[Vec3],prev:&[Vec3],clip:&str,raw_last:usize)->bool{
 if a.dummy||!matches!(crate::equipment::family(a),"Knives"|"Keris")||!a.weapon.armed()||a.motion.ragdoll.is_some()||
    now.len()!=67||prev.len()!=67||!now.iter().chain(prev).all(|p|p.is_finite())||
    (clip,raw_last)!=("knives_stance_idle",53)||crate::original_absolute_pose::frame_count(clip).is_none_or(|n|n<=raw_last){return false}
 let body:crate::transition::Pose=std::array::from_fn(|i|now[i]);
 let previous:crate::transition::Pose=std::array::from_fn(|i|prev[i]);
 a.x=body[18].x;
 let m=&mut a.motion;
 m.kinematic=Some(body);m.last_world=Some(body);m.previous_world=Some(previous);
 m.anchor_x=a.x;m.anchor_y=m.elevation;m.facing=a.facing;m.depth_offset=body[18].z;
 m.clip=clip.into();m.sample_tick=(raw_last*2) as f32;
 m.blend=None;m.native_regular=None;m.native_sample_root=None;
 m.sampled_action=None;m.sampled_source=None;m.advanced_since_capture=false;
 true
}
pub(crate) fn consume_one_handed_sword_intro(a:&mut Actor,now:&[Vec3],prev:&[Vec3],clip:&str,raw_last:usize)->bool{
 if a.dummy||!matches!(crate::equipment::family(a),"OneHandedSword"|"OneHandedSawblade")||!a.weapon.armed()||a.motion.ragdoll.is_some()||
    now.len()!=67||prev.len()!=67||!now.iter().chain(prev).all(|p|p.is_finite())||
    (clip,raw_last)!=("one_handed_sword_stance_idle",41)||crate::original_absolute_pose::frame_count(clip).is_none_or(|n|n<=raw_last){return false}
 let body:crate::transition::Pose=std::array::from_fn(|i|now[i]);
 let previous:crate::transition::Pose=std::array::from_fn(|i|prev[i]);
 a.x=body[18].x;
 let m=&mut a.motion;
 m.kinematic=Some(body);m.last_world=Some(body);m.previous_world=Some(previous);
 m.anchor_x=a.x;m.anchor_y=m.elevation;m.facing=a.facing;m.depth_offset=body[18].z;
 m.clip=clip.into();m.sample_tick=(raw_last*2) as f32;
 m.blend=None;m.native_regular=None;m.native_sample_root=None;
 m.sampled_action=None;m.sampled_source=None;m.advanced_since_capture=false;
 true
}
pub(crate) fn consume_scythe_intro(a:&mut Actor,now:&[Vec3],prev:&[Vec3],clip:&str,raw_last:usize)->bool{
 if a.dummy||!matches!(crate::equipment::family(a),"Scythe")||!a.weapon.armed()||a.motion.ragdoll.is_some()||
    now.len()!=67||prev.len()!=67||!now.iter().chain(prev).all(|p|p.is_finite())||
    clip!="scythe_stance_idle"||crate::original_absolute_pose::frame_count(clip)!=raw_last.checked_add(1){return false}
 let body:crate::transition::Pose=std::array::from_fn(|i|now[i]);
 let previous:crate::transition::Pose=std::array::from_fn(|i|prev[i]);
 a.x=body[18].x;
 let m=&mut a.motion;
 m.kinematic=Some(body);m.last_world=Some(body);m.previous_world=Some(previous);
 m.anchor_x=a.x;m.anchor_y=m.elevation;m.facing=a.facing;m.depth_offset=body[18].z;
 m.clip=clip.into();m.sample_tick=(raw_last*2) as f32;
 m.blend=None;m.native_regular=None;m.native_sample_root=None;
 m.sampled_action=None;m.sampled_source=None;m.advanced_since_capture=false;
 true
}
pub(crate) fn consume_composite_staff_intro(a:&mut Actor,now:&[Vec3],prev:&[Vec3],clip:&str,raw_last:usize)->bool{
 if a.dummy||!matches!(crate::equipment::family(a),"CompositeStaff")||!a.weapon.armed()||a.motion.ragdoll.is_some()||
    now.len()!=75||prev.len()!=75||!now.iter().chain(prev).all(|p|p.is_finite())||
    clip!="composite_staff_stance_idle"||crate::original_absolute_pose::frame_count(clip)!=raw_last.checked_add(1){return false}
 let body:crate::transition::Pose=std::array::from_fn(|i|now[i]);
 let previous:crate::transition::Pose=std::array::from_fn(|i|prev[i]);
 a.x=body[18].x;
 let m=&mut a.motion;
 m.composite_staff_entry_history=Some((a.weapon_id.clone(),std::array::from_fn(|i|now[67+i]),std::array::from_fn(|i|prev[67+i])));
 m.kinematic=Some(body);m.last_world=Some(body);m.previous_world=Some(previous);
 m.anchor_x=a.x;m.anchor_y=m.elevation;m.facing=a.facing;m.depth_offset=body[18].z;
 m.clip=clip.into();m.sample_tick=(raw_last*2) as f32;
 m.blend=None;m.native_regular=None;m.native_sample_root=None;
 m.sampled_action=None;m.sampled_source=None;m.advanced_since_capture=false;
 true
}
/// Preserve the source endpoint for a future CompositeStaff weapon solver.
pub(crate) fn composite_staff_entry_history(a:&Actor)->Option<(&[Vec3;8],&[Vec3;8])>{
 let (weapon,now,prev)=a.motion.composite_staff_entry_history.as_ref()?;
 if a.weapon_id!=*weapon||!a.weapon.armed()||a.motion.ragdoll.is_some()||
    crate::equipment::family(a)!="CompositeStaff"{return None}
 Some((now,prev))
}
// Named access to the original extended idle samples. Model identity is
// explicit: a shared move family alone does not establish a model binding.
mod entry_weapon_channels_generated { include!("entry_weapon_channels_generated.rs"); }
pub(crate) fn named_entry_weapon_seed(a:&Actor,model:&str)->Option<Vec<(&'static str,Vec3,Vec3)>>{
 use self::entry_weapon_channels_generated as map;
 let (rows,now,prev):(&[(&'static str,usize)],&[Vec3],&[Vec3])=
  if model==map::POWER_FISTS_MODEL && a.motion.clip=="power_fists_stance_idle" {
   let (now,prev)=power_fists_entry_history(a)?;
   (map::POWER_FISTS,now,prev)
  }else if model==map::COMPOSITE_STAFF_MODEL && a.motion.clip=="composite_staff_stance_idle" {
   let (now,prev)=composite_staff_entry_history(a)?;
   (map::COMPOSITE_STAFF,now,prev)
  }else{return None};
 if rows.is_empty(){return None}
 // The seed is valid only at the retained endpoint, never during a
 // subsequent move or after its animation clock has advanced.
 let end=crate::original_absolute_pose::frame_count(&a.motion.clip)?.checked_sub(1)?;
 if a.motion.sample_tick!=(end*2) as f32||a.motion.advanced_since_capture{return None}
 rows.iter().map(|&(name,i)|Some((name,*now.get(i)?,*prev.get(i)?))).collect()
}
/// The retained idle endpoint is a physical sample, not a new animation.
/// Never expose it once an ordinary move or a different model takes over.
pub(crate) fn entry_weapon_endpoint_frame(a:&Actor,frame:&crate::assets::Frame,x:f32,alpha:f32)->Option<crate::assets::Frame>{
 if a.anim.action!=crate::animation::Move::Idle||frame.points.len()<67||!x.is_finite()||!alpha.is_finite(){return None}
 let key=crate::equipment::model_keys(a)[2]?;
 let (now,prev):(&[Vec3],&[Vec3])=match key{
  "mdl_weapon_power_fists"=>{named_entry_weapon_seed(a,entry_weapon_channels_generated::POWER_FISTS_MODEL)?;power_fists_entry_history(a)?},
  "mdl_weapon_composite_staff"=>{
   named_entry_weapon_seed(a,entry_weapon_channels_generated::COMPOSITE_STAFF_MODEL)?;
   let (now,prev)=composite_staff_entry_history(a)?;
   (&now[..],&prev[..])
  },
  _=>return None,
 };
 let mut out=frame.clone();out.points.truncate(67);
 for (p,q) in prev.iter().zip(now){
  let v=p.lerp(*q,alpha.clamp(0.,1.));
  if !v.is_finite(){return None}
  out.points.push([(v.x-x)*a.facing,v.y]);
 }
 Some(out)
}
pub(crate) fn consume_fans_intro(a:&mut Actor,now:&[Vec3],prev:&[Vec3],clip:&str,raw_last:usize)->bool{
 if a.dummy||!matches!(crate::equipment::family(a),"Fans")||!a.weapon.armed()||a.motion.ragdoll.is_some()||
    now.len()!=67||prev.len()!=67||!now.iter().chain(prev).all(|p|p.is_finite())||
    clip!="fans_stance_idle"||crate::original_absolute_pose::frame_count(clip)!=raw_last.checked_add(1){return false}
 let body:crate::transition::Pose=std::array::from_fn(|i|now[i]);
 let previous:crate::transition::Pose=std::array::from_fn(|i|prev[i]);
 a.x=body[18].x;
 let m=&mut a.motion;
 m.kinematic=Some(body);m.last_world=Some(body);m.previous_world=Some(previous);
 m.anchor_x=a.x;m.anchor_y=m.elevation;m.facing=a.facing;m.depth_offset=body[18].z;
 m.clip=clip.into();m.sample_tick=(raw_last*2) as f32;
 m.blend=None;m.native_regular=None;m.native_sample_root=None;
 m.sampled_action=None;m.sampled_source=None;m.advanced_since_capture=false;
 true
}
pub(crate) fn consume_titan_giant_sword_intro(a:&mut Actor,now:&[Vec3],prev:&[Vec3],clip:&str,raw_last:usize)->bool{
 if a.dummy||!matches!(crate::equipment::family(a),"TitanGiantSword")||!a.weapon.armed()||a.motion.ragdoll.is_some()||
    now.len()!=67||prev.len()!=67||!now.iter().chain(prev).all(|p|p.is_finite())||
    clip!="titan_giant_sword_idle"||crate::original_absolute_pose::frame_count(clip)!=raw_last.checked_add(1){return false}
 let body:crate::transition::Pose=std::array::from_fn(|i|now[i]);
 let previous:crate::transition::Pose=std::array::from_fn(|i|prev[i]);
 a.x=body[18].x;
 let m=&mut a.motion;
 m.kinematic=Some(body);m.last_world=Some(body);m.previous_world=Some(previous);
 m.anchor_x=a.x;m.anchor_y=m.elevation;m.facing=a.facing;m.depth_offset=body[18].z;
 m.clip=clip.into();m.sample_tick=(raw_last*2) as f32;
 m.blend=None;m.native_regular=None;m.native_sample_root=None;
 m.sampled_action=None;m.sampled_source=None;m.advanced_since_capture=false;
 true
}
pub(crate) fn consume_knuckles_intro(a:&mut Actor,now:&[Vec3],prev:&[Vec3],clip:&str,raw_last:usize)->bool{
 if a.dummy||!matches!(crate::equipment::family(a),"Knuckles"|"CrescentKnives"|"Katars"|"MonkKatars")||!a.weapon.armed()||a.motion.ragdoll.is_some()||
    now.len()!=67||prev.len()!=67||!now.iter().chain(prev).all(|p|p.is_finite())||
    clip!="knuckles_stance_idle"||crate::original_absolute_pose::frame_count(clip)!=raw_last.checked_add(1){return false}
 let body:crate::transition::Pose=std::array::from_fn(|i|now[i]);
 let previous:crate::transition::Pose=std::array::from_fn(|i|prev[i]);
 a.x=body[18].x;
 let m=&mut a.motion;
 m.kinematic=Some(body);m.last_world=Some(body);m.previous_world=Some(previous);
 m.anchor_x=a.x;m.anchor_y=m.elevation;m.facing=a.facing;m.depth_offset=body[18].z;
 m.clip=clip.into();m.sample_tick=(raw_last*2) as f32;
 m.blend=None;m.native_regular=None;m.native_sample_root=None;
 m.sampled_action=None;m.sampled_source=None;m.advanced_since_capture=false;
 true
}
pub(crate) fn consume_kibo_intro(a:&mut Actor,now:&[Vec3],prev:&[Vec3],clip:&str,raw_last:usize)->bool{
 if a.dummy||a.weapon_id!="WEAPON_BURNING_PROMISES_ABILITY"||!a.weapon.armed()||a.motion.ragdoll.is_some()||
    now.len()!=67||prev.len()!=67||!now.iter().chain(prev).all(|p|p.is_finite())||
    (clip,raw_last)!=("katana_stance_idle",39)||crate::original_absolute_pose::frame_count(clip).is_none_or(|n|n<=raw_last){return false}
 let body:crate::transition::Pose=std::array::from_fn(|i|now[i]);
 let previous:crate::transition::Pose=std::array::from_fn(|i|prev[i]);
 a.x=body[18].x;
 let m=&mut a.motion;
 m.kinematic=Some(body);m.last_world=Some(body);m.previous_world=Some(previous);
 m.anchor_x=a.x;m.anchor_y=m.elevation;m.facing=a.facing;m.depth_offset=body[18].z;
 m.clip=clip.into();m.sample_tick=(raw_last*2) as f32;
 m.blend=None;m.native_regular=None;m.native_sample_root=None;
 m.sampled_action=None;m.sampled_source=None;m.advanced_since_capture=false;
 true
}
#[cfg(test)]
pub(crate) fn lynx_intro_history_matches(a:&Actor,now:&[Vec3],prev:&[Vec3])->bool{
 let m=&a.motion;
 m.kinematic.as_ref().is_some_and(|p|p.as_slice()==now)&&
 m.last_world.as_ref().is_some_and(|p|p.as_slice()==now)&&
 m.previous_world.as_ref().is_some_and(|p|p.as_slice()==prev)&&
 m.depth_offset==now[18].z
}
pub(crate) fn consume_itu_intro(a:&mut Actor,now:&[Vec3],prev:&[Vec3],clip:&str,raw_last:usize)->bool{
 if a.weapon_id!="WPN_ITU_IPRAXHIM_MADE"||!a.weapon.armed()||
    a.motion.ragdoll.is_some()||now.len()!=75||prev.len()!=75||
    !now.iter().chain(prev).all(|p|p.is_finite())||
    !matches!((clip,raw_last),("laido_katana_stance_e",95)|("laido_katana_stance_e_idle",39)){return false}
 let body:crate::transition::Pose=std::array::from_fn(|i|now[i]);
 let previous:crate::transition::Pose=std::array::from_fn(|i|prev[i]);
 let extra:[Vec3;8]=std::array::from_fn(|i|now[67+i]);
 let previous_extra:[Vec3;8]=std::array::from_fn(|i|prev[67+i]);
 a.x=body[18].x;
 let m=&mut a.motion;
 m.kinematic=Some(body);m.last_world=Some(body);m.previous_world=Some(previous);
 m.itu_last=Some(extra);m.itu_previous=Some(previous_extra);m.itu_uncaptured_seed=None;
 m.anchor_x=a.x;m.anchor_y=m.elevation;m.facing=a.facing;
 // Combat clips store Z relative to NPivot. Keep the staged root depth
 // when the first ordinary sample is projected back into world space.
 m.depth_offset=body[18].z;
 m.clip=clip.into();m.sample_tick=(raw_last*2) as f32;
 m.blend=None;m.native_regular=None;m.native_sample_root=None;
 m.sampled_action=None;m.sampled_source=None;m.advanced_since_capture=false;
 true
}
#[cfg(test)]
pub(crate) fn sample_tick_for_test(a:&Actor)->f32{a.motion.sample_tick}
#[cfg(test)]
pub(crate) fn idle_projection_for_test(a:&Actor)->(Option<crate::transition::Pose>,f32){
 let prepared=a.motion.native_regular.as_ref().and_then(|r|r.sample(r.age)).map(|(p,_)|p);
 (prepared,a.motion.depth_offset)
}
#[cfg(test)]mod itu_intro_handoff_tests{
 use super::*;
 #[test]fn transfers_every_point_and_previous_sample_without_macro_rebuild(){
  let mut a=Actor::new(0.,1.,crate::inventory::Weapon::Katana);
  a.weapon_id="WPN_ITU_IPRAXHIM_MADE".into();
  let now: [Vec3;75]=std::array::from_fn(|i|Vec3::new(i as f32,2.,3.));
  let prev=now.map(|v|v-Vec3::X);
  a.motion.depth_offset=-8.;
  let clip="laido_katana_stance_e_idle";
  assert!(!consume_itu_intro(&mut a,&now[..74],&prev,clip,39));
  assert!(!consume_itu_intro(&mut a,&now,&prev,clip,95));
  assert_eq!(a.motion.depth_offset,-8.);
  assert!(consume_itu_intro(&mut a,&now,&prev,clip,39));
  assert_eq!(a.x,now[18].x);
  assert_eq!(a.motion.depth_offset,now[18].z);
  assert_eq!(a.motion.kinematic.unwrap().as_slice(),&now[..67]);
  assert_eq!(a.motion.last_world.unwrap().as_slice(),&now[..67]);
  assert_eq!(a.motion.previous_world.unwrap().as_slice(),&prev[..67]);
  assert_eq!(a.motion.itu_last.unwrap().as_slice(),&now[67..]);
  assert_eq!(a.motion.itu_previous.unwrap().as_slice(),&prev[67..]);
  assert!(!a.motion.advanced_since_capture);
  assert!(a.motion.blend.is_none());
 }
}
'''
p.write_text(physics,encoding="utf-8")

# Gate only the existing battle render systems, not the camera, simulation,
# arena layers, preview render targets or Home training. Preserve their
# normal hidden/visible decisions and re-evaluate them every render update.
# The complete Rust sources are extracted from the release during the workflow.
# Report exact coverage rather than claiming that a missing anchor was patched.
def bind_entry_render():
    targets={"render","render_static","render_assistants","render_boss_geometry","render_dropped"}
    p=root/"src/rendering.rs"
    src=p.read_text(encoding="utf-8")
    headers=list(re.finditer(r"(?m)^(?:pub(?:\([^)\n]*\))?\s+)?fn\s+(\w+)\s*\(",src))
    # Scan balanced braces, skipping comments and Rust string literals.
    token=re.compile(r'//[^\n]*|/\*[\s\S]*?\*/|r(?P<hash>#{0,16})"[\s\S]*?"(?P=hash)|"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])\'|[{}]')
    edits=[];coverage={}
    for m in headers:
        name=m.group(1)
        if name not in targets:continue
        start=src.find("{",m.end())
        if start<0:continue
        depth=0;end=None
        for t in token.finditer(src,start):
            if t.group()=="{":depth+=1
            elif t.group()=="}":
                depth-=1
                if depth==0:end=t.end();break
        if end is None:
            coverage[name]={"status":"unresolved function boundary"};continue
        header=src[m.start():start]
        body=src[start:end]
        fight=re.search(r"\b(\w+)\s*:\s*Res(?:Mut)?\s*<\s*(?:crate::core::)?Fight\s*>",header)
        if not fight:
            coverage[name]={"status":"no existing Fight resource; not modified","signature":header[:500]};continue
        var=fight.group(1)
        # Match only assignments, if/else result expressions and explicit
        # set_if_neq calls. Do not rewrite match patterns or comparisons.
        visible=re.compile(r"(?P<prefix>(?<![=!<>])=(?!=)\s*|\{\s*|\.set_if_neq\(\s*)Visibility::(?P<state>Visible|Inherited)\b(?=\s*[;},)])")
        body,n=visible.subn(lambda x:x.group("prefix")+"crate::cinematic::entry_visibility(&"+var+",Visibility::"+x.group("state")+")",body)
        mode="visibility expressions"
        # Some shadow renderers use a color/alpha gate rather than Visibility.
        # Only bind the existing battle-visible condition when an explicit
        # transparent branch is present. Never hide an entire arena.
        if n==0 and name=="render_shadows" and "Color::NONE" in body:
            body,n=re.subn(r"\b(\w+)\.battle_visible\(\)",lambda x:"("+x.group(0)+"&&!crate::cinematic::round_visible(&"+var+"))",body)
            mode="existing transparent shadow branch"
        coverage[name]={"status":"bound" if n else "unresolved visibility expression","sites":n,"mode":mode}
        if n:edits.append((start,end,body))
    for a,b,value in reversed(edits):src=src[:a]+value+src[b:]
    if edits:p.write_text(src,encoding="utf-8")
    for name in sorted(targets):coverage.setdefault(name,{"status":"function not found"})
    # The ground-shadow compositor is a separate system, not a function
    # in rendering.rs. Hide its output before reading potentially stale
    # fighter mesh visibility; recompute normally on the first intro frame.
    shadow=root/"src/shadow_mask.rs"
    if shadow.is_file():
        source=shadow.read_text(encoding="utf-8")
        anchor="if !session.battle_visible()||!fight.ready{*vis=Visibility::Hidden;return;}"
        if source.count(anchor)==1:
            source=source.replace(anchor,"if !session.battle_visible()||!fight.ready||crate::cinematic::round_visible(&fight){*vis=Visibility::Hidden;return;}",1)
            shadow.write_text(source,encoding="utf-8")
            coverage["render_shadows"]={"status":"bound","sites":1,"mode":"ground-shadow output gate in shadow_mask.rs"}
        else:
            coverage["render_shadows"]={"status":"unresolved exact ground-shadow anchor"}
    else:
        coverage["render_shadows"]={"status":"shadow_mask.rs missing"}
    # Retain exact anchors for unresolved render paths and shadow-mask helper.
    for name in ("src/rendering.rs","src/shadow_mask.rs"):
        p=root/name
        if not p.is_file():continue
        for i,line in enumerate(p.read_text(encoding="utf-8").splitlines()):
            if "Visibility" in line or "fn render" in line or "battle_visible()" in line:
                print("RF_ENTRY_RENDER_ANCHOR",name,i+1,line[:1600])
    print("RF_ENTRY_RENDER_COVERAGE",json.dumps(coverage,sort_keys=True))
    return coverage
render_coverage=bind_entry_render()
# Use the confirmed original model only for its own authored idle frames.
# The complete Rust sources are unpacked by the workflow: guard the exact
# shared surface call and keep ordinary geometry if its signature differs.
def bind_entry_weapon_surface():
    p=root/"src/rendering.rs"
    src=p.read_text(encoding="utf-8")
    signature=re.search(r"(?m)^(?:pub(?:\([^)]*\))?\s+)?fn actor_surface\(([^\n]*?)\)\s*->",src)
    calls=list(re.finditer(r"actor_surface\(a,\s*&pose,\s*&frame,\s*x,\s*alpha,\s*([^(),\n]+)\)",src))
    if signature is None or len(calls)!=2 or src.count("actor_surface(")!=3:
        print("RF_ENTRY_WEAPON_SURFACE",json.dumps({"bound":False,"reason":"unmatched surface call","anchors":[l[:1800] for l in src.splitlines() if "actor_surface(" in l or "weapon_model(" in l]}))
        return
    start=signature.end()
    end=src.find("\n}",start)
    if end<0 or src[start:end].count("equipment::weapon_model(a)")!=1:
        print("RF_ENTRY_WEAPON_SURFACE",json.dumps({"bound":False,"reason":"unmatched weapon model call","anchors":[l[:1800] for l in src.splitlines() if "actor_surface(" in l or "weapon_model(" in l]}))
        return
    edits=[(signature.start(1),signature.end(1),signature.group(1)+",entry_weapon:Option<&'static equipment::Geometry>")]
    pos=src.index("equipment::weapon_model(a)",start,end)
    edits.append((pos,pos+len("equipment::weapon_model(a)"),"entry_weapon.or_else(||equipment::weapon_model(a))"))
    # The extended geometry indexes the authored Frame, not the 67-node
    # standard Pose. Bypass the generic depth/flex branch for this model.
    loop_anchor="let Some(g)=g else{continue};"
    if src[start:end].count(loop_anchor)!=1:return
    loc=src.index(loop_anchor,start,end)
    edits.append((loc,loc,'''if let Some(g)=g.filter(|g|entry_weapon.is_some_and(|w|std::ptr::eq(w,*g))){
   let before=surface.positions.len();
   g.append_flex(frame,&mut surface.positions,None,x,a.facing,alpha);
   surface.normals.extend(std::iter::repeat_n([0.,0.,1.],surface.positions.len()-before));
   continue;
  }
  '''))
    for call in calls:
        is_assistant=call.start()>src.index("pub fn render_assistants(")
        extra="None" if is_assistant else "entry_weapon"
        edits.append((call.end()-1,call.end()-1,","+extra))
    if sum(v==",entry_weapon" for _,_,v in edits)!=1:return
    for a,b,v in sorted(edits,reverse=True):src=src[:a]+v+src[b:]
    # Include the exact geometry-selection state in the mesh cache key so
    # crossing the idle boundary cannot leave the wrong weapon on screen.
    gear_anchor='let gear=format!("{:?}|{}|{}|{}",a.weapon,a.weapon_id,a.armor_id,a.helm_id);'
    if src.count(gear_anchor)==1:
        src=src.replace(gear_anchor,'let mut frame=frame;let entry_weapon=entry_weapon_surface(&f,id.0,&mut frame,x,alpha);let gear=format!("{:?}|{}|{}|{}|{}",a.weapon,a.weapon_id,a.armor_id,a.helm_id,entry_weapon.is_some());',1)
    else:
        print("RF_ENTRY_WEAPON_SURFACE",json.dumps({"bound":False,"reason":"unmatched mesh cache key"}))
        return
    src+=r'''
fn entry_weapon_surface(f:&Fight,i:usize,frame:&mut crate::assets::Frame,x:f32,alpha:f32)->Option<&'static equipment::Geometry>{
 let a=&f.actors[i];
 if crate::cinematic::entry_weapon_idle_active(f,i){
  return equipment::entry_weapon_geometry(a,frame);
 }
 // Also retain the same geometry after EndsStage, during the FIGHT banner
 // and before the first normal combat capture. No stale coordinates later.
 if let Some(full)=crate::physics::entry_weapon_endpoint_frame(a,frame,x,alpha){
  let g=equipment::entry_weapon_geometry(a,&full)?;
  *frame=full;return Some(g)
 }
 None
}
'''
    p.write_text(src,encoding="utf-8")
    print("RF_ENTRY_WEAPON_SURFACE",json.dumps({"bound":True,"scope":"idle and retained physical endpoint; shared contact geometry"}))
bind_entry_weapon_surface()

# Share the exact extended geometry with the existing weapon contact path.
# Keep the downstream Itu overlay's original append_flex anchor intact.
equipment_path=root/"src/equipment.rs"
equipment_source=equipment_path.read_text(encoding="utf-8")
contact_anchor="let mut vertices=vec![];"
contact_start=equipment_source.index("pub fn weapon_surface(")
contact_end=equipment_source.index("\n}",contact_start)
assert equipment_source[contact_start:contact_end].count(contact_anchor)==1
contact_at=equipment_source.index(contact_anchor,contact_start,contact_end)+len(contact_anchor)
equipment_source=equipment_source[:contact_at]+r'''
 if let Some(full)=crate::physics::entry_weapon_endpoint_frame(a,&frame,x,1.){
  if let Some(g)=entry_weapon_geometry(a,&full){
   g.append_flex(&full,&mut vertices,None,x,a.facing,1.);
   return vertices.chunks_exact(3).map(|t|std::array::from_fn(|i|Vec2::new(x+a.facing*t[i][0],t[i][1]))).collect();
  }
 }
'''+equipment_source[contact_at:]
equipment_source+=r'''
/// Model-scoped source geometry shared by presentation and contact triangles.
pub(crate) fn entry_weapon_geometry(a:&Actor,frame:&Frame)->Option<&'static Geometry>{
 static FISTS:OnceLock<Option<Geometry>>=OnceLock::new();
 static STAFF:OnceLock<Option<Geometry>>=OnceLock::new();
 match (model_keys(a)[2]?,frame.points.len()){
  ("mdl_weapon_power_fists",209)=>FISTS.get_or_init(||serde_json::from_str(include_str!("../assets/data/entry_power_fists_geometry.json")).ok().flatten()).as_ref(),
  ("mdl_weapon_composite_staff",75)=>STAFF.get_or_init(||serde_json::from_str(include_str!("../assets/data/entry_composite_staff_geometry.json")).ok().flatten()).as_ref(),
  _=>None,
 }
}
'''
equipment_path.write_text(equipment_source,encoding="utf-8")

report_path = root / "analysis/shop_vs_reference_report.json"
report = json.loads(report_path.read_text(encoding="utf-8"))
report.setdefault("changes", []).append("VS layout: source 2730x1536 canvas uses a uniform fit scale, preserving original VS and stripe proportions on ultrawide screens; the background remains full-screen.")
report.setdefault("changes", []).append("VS stripe rectangles and parent scale come from the original component references. Quaternion rotation is converted to the full planar UI angle; cropping preserves the source edge.")
report.setdefault("vs_source", {})["canvas_reference"] = [2730, 1536]
report["vs_source"]["canvas_fit"] = "uniform min(window_width/2730, window_height/1536)"
report["vs_source"]["native_sequence"] = source
report["vs_source"]["round_group_layout"] = {"alignment":"middle center","spacing":shared_inscription["spacing"],"dimensions":"source sprite PPU when resolved; measured digit advances with authored minimum","limitations":["Unity TextGenerator preferred metrics and numeric LayoutElement override, runtime Canvas parent and Android visual parity remain unverified."]}
report["fight_entry"]={"round_duration_seconds":source["round_seconds"],"fight_duration_seconds":source["fight_seconds"],"fight_gate":"cinematic fixed-step before gameplay","round_gate_connected":True,"round_art":round_art,"round_number":round_number,"round_shade":round_shade,"render_visibility":render_coverage,"intro_source":intro_source,"fight_art":fight_art,"shared_inscription":shared_inscription,"limitations":["FIGHT render visibility requires compiled and device verification."]+([] if fight_art else ["FIGHT uses the original shared panel and HD sprite preferred-size formula with common source CanvasScaler reference PPU."])+([] if fight_art else ["FIGHT runtime parent Canvas, resolution selection and exact screen scaling remain unverified."])+["Unresolved battle render path: "+name for name,value in render_coverage.items() if value["status"]!="bound"]+([] if round_art else ["ROUND art not uniquely resolved from retained catalog; no substitute used."])+([] if round_number else ["ROUND number not uniquely resolved; no substitute used."])+([] if round_shade else ["ROUND shade not uniquely resolved; no substitute opacity used."])}
report["vs_source"]["name_layout"]={"font":source["font_metrics"]["source"],"locale_scale_applied":True,"fit_measurement":"same locale-scaled size as renderer","limitations":["Unity TextGenerator shaping and exact best-fit order need device comparison."]}
report.setdefault("limitations", []).append("VS native durations, endpoints and DOTween global OutQuad setting are source-bound; per-tween overrides and PvP-specific callback binding remain to be verified.")
if not source["logo_alpha_source_bound"] or not all(r["source_bound"] for r in source["stripe_fills"]):
    report["limitations"].append("Stripped Image type trees: initial alpha and/or horizontal fill origin still use the explicitly reported compatibility values.")
report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

assert "VsCanvas" in vs_source and "canvas_geometry" in vs_source and "GlobalZIndex(20)" in vs_source
assert "pub(crate) struct StripePart" in vs_source and "pub(crate) struct NameText" in vs_source
assert r"\nfn fit_number" not in (root / "src/menu_fidelity.rs").read_text(encoding="utf-8")
print("Uniform original VS canvas and currency formatter verified.")
