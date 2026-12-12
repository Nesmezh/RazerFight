#!/usr/bin/env python3
"""Read-only fight-entry evidence from the original APK, not timing guesses."""
import argparse, bisect, collections, hashlib, json, re, struct, zipfile
import xml.etree.ElementTree as ET
from pathlib import Path, PurePosixPath

ENTRY = re.compile(r"versus|vs.?screen|pre.?fight|fight.?start|start.?fight|battle.?start|start.?battle|round.?start|start.?round|round.?intro|fight.?intro|battle.?intro|peaceful.?start|fight.?begin|begin.?fight|round.?begin|begin.?round|intro|entrance|fight.?banner|round.?banner|viewerfight|gamecontroller|battlecontroller|fightcontroller|roundcontroller|round.?announce|fight.?announce|^vs$|^fight!?$|^round[ _]?[0-9]*$", re.I)
MODE = re.compile(r"fight|battle|tournament|challenge|survival|duel|boss|raid|story|quest|event|chapter|act|stage|warrior|opponent", re.I)
UI = re.compile(r"vs.?screen|versus|vs.?fon|^vs$|^stripe[._ ]|^round|^fight!?$|fightui|viewerfight|gamecontroller|battlecontroller|fightcontroller|roundcontroller|^fader|^fade.?screen|fight.?intro|battle.?intro|round.?intro", re.I)
def sha(raw): return hashlib.sha256(raw).hexdigest()
def save(out, name, obj):
    (out/name).write_text(json.dumps(obj, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
def emit(label, value):
    print("RF_ENTRY_"+label, json.dumps(value, ensure_ascii=True, separators=(",",":"), default=str), flush=True)
def tag(e): return e.tag.rsplit("}",1)[-1]
def attrs_text(e): return " ".join([tag(e), *e.attrib.keys(), *e.attrib.values()])
def parse_xml(raw):
    # The mod APK uses this malformed declaration in some XML files.
    # Normalize only the declaration in memory; retain the raw source hash
    # and explicitly record the decoding assumption. Never replace bytes
    # or silently ignore invalid characters.
    declaration=re.match(br"^(?:\xef\xbb\xbf)?\s*<\?xml\b[^?]*\?>",raw,re.I)
    if declaration:
        m=re.search(br"\bencoding\s*=\s*(['\"])(WiHM_1-ows-1251)\1",declaration.group(),re.I)
        if m:
            start=declaration.start()+m.start(2); end=declaration.start()+m.end(2)
            return ET.fromstring(raw[:start]+b"windows-1251"+raw[end:]), "WiHM_1-ows-1251 -> windows-1251 (in-memory declaration only)"
    return ET.fromstring(raw),None
def xml_evidence(z, out):
    catalog=[]; matches=[]; modes=[]; errors=[]; normalized=[]
    for path in z.namelist():
        if not path.startswith("assets/sfml_data/") or not path.lower().endswith(".xml"): continue
        raw=z.read(path)
        try: root,normalization=parse_xml(raw)
        except (ET.ParseError,LookupError,UnicodeError,ValueError) as exc:
            errors.append({"path":path,"sha256":sha(raw),"error":str(exc)}); continue
        if normalization: normalized.append({"path":path,"sha256":sha(raw),"normalization":normalization})
        parents={child:parent for parent in root.iter() for child in parent}
        def ancestry(e):
            chain=[]
            while e in parents:
                e=parents[e]; chain.append({"tag":tag(e),"attributes":e.attrib})
            return chain[::-1]
        entry_count=0; mode_count=0
        for e in root.iter():
            if ENTRY.search(attrs_text(e)):
                # Preserve the entire authored Move or matching entry subtree,
                # not just its name. Do not copy entire unrelated catalogs.
                node=e
                while node in parents and tag(node)!="Move" and tag(parents[node])!="Move":
                    if len(node)>0: break
                    node=parents[node]
                if node in parents and tag(parents[node])=="Move": node=parents[node]
                data=ET.tostring(node,encoding="unicode")
                if len(data)>60000:
                    node=e; data=ET.tostring(e,encoding="unicode")
                if len(data)>60000: data=None
                matches.append({"path":path,"sha256":sha(raw) if entry_count==0 else None,"ancestry":ancestry(node),"tag":tag(node),"attributes":node.attrib,"xml":data})
                entry_count+=1
            if MODE.fullmatch(tag(e)) or (MODE.search(PurePosixPath(path).stem) and tag(e).lower() in {"fight","battle","warrior","opponent","stage","mode","level","event","round"}):
                # Exact source attributes, with parent identifiers for mode/boss
                # mapping. No assumption that every entry uses one intro.
                if e.attrib:
                    modes.append({"path":path,"ancestry":ancestry(e),"tag":tag(e),"attributes":e.attrib})
                    mode_count+=1
        if entry_count or mode_count or MODE.search(PurePosixPath(path).stem):
            catalog.append({"path":path,"sha256":sha(raw),"root":tag(root),"entry_matches":entry_count,"mode_records":mode_count})
    unique={}
    for row in matches:
        key=json.dumps([row["path"],row["ancestry"],row["tag"],row["attributes"],row["xml"]],sort_keys=True)
        unique.setdefault(key,row)
    save(out,"xml_entry.json",list(unique.values()))
    save(out,"mode_catalog.json",modes)
    save(out,"xml_inventory.json",{"files":catalog,"errors":errors,"normalized_declarations":normalized})
    emit("XML",{"files":len(catalog),"entry_records":len(unique),"mode_records":len(modes),"parse_errors":len(errors),"normalized_declarations":len(normalized)})
    for row in errors[:20]: emit("XML_ERROR",row)
    for row in normalized[:20]: emit("XML_ENCODING",row)
    for row in catalog:
        if row["entry_matches"] or row["mode_records"]: emit("XML_FILE",row)
    # Keep a compact, readable index in the logs even when artifact
    # download is unavailable. The full XML remains in the JSON report.
    for row in unique.values():
        if PurePosixPath(row["path"]).name.lower() in {"moves.xml","templates.xml","internalsettings.xml"}:
            emit("ENTRY_RECORD",{"path":row["path"],"tag":row["tag"],"attributes":row["attributes"],"ancestry":row["ancestry"][-2:]})
def unity_evidence(z,out):
    import UnityPy
    rows=[]; errors=[]; scripts=set(); inventory=[]
    for path in z.namelist():
        if PurePosixPath(path).parent.as_posix()!="assets/bin/Data": continue
        name=PurePosixPath(path).name
        if not (re.fullmatch(r"level\d+",name) or name.endswith(".assets")): continue
        try: env=UnityPy.load(z.read(path))
        except Exception as exc:
            errors.append({"path":path,"error":str(exc)}); continue
        objects=list(env.objects); counts=collections.Counter(o.type.name for o in objects)
        inventory.append({"path":path,"counts":dict(counts)})
        def resolve(ptr):
            try: return ptr.read()
            except Exception: return None
        def add(o, name, kind, extra=None):
            row={"path":path,"cab":o.assets_file.name,"id":o.path_id,"type":kind,"name":name,"sha256":sha(o.get_raw_data())}
            if extra: row.update(extra)
            try: row["tree"]=o.read_typetree()
            except Exception as exc: row["tree_error"]=str(exc)
            rows.append(row)
        for o in objects:
            kind=o.type.name
            if kind not in {"GameObject","MonoBehaviour","AnimationClip","AnimatorController","MonoScript","Sprite","Texture2D","AudioClip"}: continue
            try:
                data=o.read()
                name=getattr(data,"m_Name","") or ""
                if kind=="MonoBehaviour":
                    go=resolve(getattr(data,"m_GameObject",None)); script=resolve(getattr(data,"m_Script",None))
                    go_name=getattr(go,"m_Name","") or ""
                    class_name=getattr(script,"m_ClassName","") or ""
                    if not (UI.search(go_name) or ENTRY.search(class_name) or UI.search(name)): continue
                    if class_name: scripts.add(class_name)
                    add(o,go_name or name,kind,{"script":class_name,"namespace":getattr(script,"m_Namespace","")})
                elif kind=="MonoScript":
                    class_name=getattr(data,"m_ClassName","") or ""
                    if ENTRY.search(class_name):
                        scripts.add(class_name); add(o,class_name,kind,{"namespace":getattr(data,"m_Namespace","")})
                elif (ENTRY if kind in {"AnimationClip","AnimatorController","AudioClip"} else UI).search(name):
                    # Texture and sprite trees can contain huge pixel buffers.
                    if kind in {"Texture2D","Sprite","AudioClip"}:
                        rows.append({"path":path,"cab":o.assets_file.name,"id":o.path_id,"type":kind,"name":name,"sha256":sha(o.get_raw_data())})
                    else: add(o,name,kind)
            except Exception as exc:
                if len(errors)<500: errors.append({"path":path,"id":o.path_id,"type":kind,"error":str(exc)})
    save(out,"unity_entry.json",rows)
    save(out,"unity_inventory.json",{"files":inventory,"errors":errors})
    emit("UNITY",{"containers":len(inventory),"objects":len(rows),"scripts":sorted(scripts),"errors":len(errors)})
    for row in rows:
        if row["type"] in {"AnimationClip","AnimatorController","MonoBehaviour"}:
            emit("UNITY_OBJECT",{k:v for k,v in row.items() if k not in {"tree","tree_error"}})
            if row["type"]=="MonoBehaviour":
                tree=row.get("tree",{})
                if isinstance(tree,dict):
                    scalar={k:v for k,v in tree.items() if isinstance(v,(str,int,float,bool)) and re.search(r"time|delay|duration|speed|fade|round|intro|start|end|fight|versus",k,re.I)}
                    if scalar:emit("UNITY_TIMING",{"name":row["name"],"script":row.get("script"),"id":row["id"],"fields":scalar})
            elif row["type"]=="AnimationClip":
                tree=row.get("tree",{})
                if isinstance(tree,dict):
                    emit("CLIP_TIMING",{"name":row["name"],"id":row["id"],"sample_rate":tree.get("m_SampleRate"),"settings":tree.get("m_AnimationClipSettings")})
    return scripts
def vs_scene_evidence(z,out,index_path=None):
    import UnityPy
    # Index all serialized containers before resolving cross-file PPtrs.
    # MonoBehaviour payloads can lack type trees in a player build.
    files=[]; index={}; errors=[]; rows=[]
    def base(name):return str(name).replace("\\","/").rsplit("/",1)[-1].lower()
    def tree(o):
        try:return o.read_typetree()
        except Exception:return o.read_typetree(check_read=False)
    hud_members={"assets/bin/Data/b11ce08164ff9cc48bb528b55f14a4fa","assets/bin/Data/417ae4247a7074cffa8214cf1165bb6b"}
    selected=set(hud_members)
    if index_path:
        import sqlite3
        with sqlite3.connect(index_path) as db:
            meta=json.loads(db.execute("SELECT value FROM metadata WHERE key='audit_summary'").fetchone()[0])
            assert meta["apk_sha256"]=="d2cb0b20da2391e702bed71dea57fbeb1f69f809531f44bea69f9924348b0e88"
            assert meta["archive_complete"] and meta["all_candidates_parsed"]
            hits=db.execute("""SELECT DISTINCT a.path,o.name,o.type FROM objects o JOIN archive a USING(entry_id)
                WHERE (lower(o.name) LIKE '%prefight%' OR lower(o.name) LIKE '%fightscene%') AND o.type IN ('GameObject','MonoScript','MonoBehaviour','RectTransform','Transform')
                UNION SELECT DISTINCT a.path,s.alias,s.type FROM aliases s JOIN archive a USING(entry_id)
                WHERE lower(s.alias) LIKE '%prefight%' OR lower(s.alias) LIKE '%fightscene%'""").fetchall()
            selected.update(row[0] for row in hits)
            hud_hits=db.execute("""SELECT DISTINCT a.path,o.name,o.type FROM objects o JOIN archive a USING(entry_id)
                WHERE (lower(o.name) LIKE '%viewerfight%' OR lower(o.name) LIKE '%healthbar%' OR lower(o.name) LIKE '%activeperk%' OR lower(o.name) LIKE '%comboitem%' OR lower(o.name) LIKE '%crazybar%' OR lower(o.name) LIKE '%fightui%')
                UNION SELECT DISTINCT a.path,s.alias,s.type FROM aliases s JOIN archive a USING(entry_id)
                WHERE lower(s.alias) LIKE '%viewerfight%' OR lower(s.alias) LIKE '%healthbar%' OR lower(s.alias) LIKE '%activeperk%' OR lower(s.alias) LIKE '%comboitem%' OR lower(s.alias) LIKE '%crazybar%' OR lower(s.alias) LIKE '%fightui%'""").fetchall()
            selected.update(h[0] for h in hud_hits)
            icons=db.execute("""SELECT DISTINCT a.path,o.name FROM objects o JOIN archive a USING(entry_id)
                WHERE o.type='Sprite' AND (lower(o.name) LIKE '%perk%' OR lower(o.name) LIKE '%enchant%' OR lower(o.name) LIKE '%buff%')""").fetchall()
            effect_paths=db.execute("""SELECT DISTINCT a.path FROM objects o JOIN archive a USING(entry_id)
                WHERE o.type='Sprite' AND (o.name LIKE 'SkillsEnch01.%' OR o.name LIKE 'SkillsEnch02.%' OR o.name='Icons01.IconExpiration' OR o.name='Icons02.IconBlockBreaker')""").fetchall()
            selected.update(row[0] for row in effect_paths)
            save(out,"perk_atlases.json",icons)
            save(out,"hud_resource_index_hits.json",{"hits":hud_hits,"paths":sorted({h[0] for h in hud_hits})})
            emit("HUD_INDEX_RESULT",{"hits":len(hud_hits),"paths":len({h[0] for h in hud_hits})})
            emit("INDEX_PREFIGHT_TARGETS",{"paths":sorted(selected),"hits":hits})
            save(out,"index_prefight_targets.json",{"paths":sorted(selected),"hits":hits})
    for path in z.namelist():
        name=PurePosixPath(path).name
        standard=PurePosixPath(path).parent.as_posix()=="assets/bin/Data" and (re.fullmatch(r"level\d+",name) or name.endswith(".assets") or name=="7face4393a9ff8549b623e3cb44295e4")
        if not standard and path not in selected:continue
        try:
            env=UnityPy.load(z.read(path)); groups=collections.defaultdict(dict)
            for o in env.objects:groups[o.assets_file.name][o.path_id]=o
            for cab,objects in groups.items():
                entry={"path":path,"cab":cab,"objects":objects,"env":env}
                files.append(entry)
                for key in {base(cab),base(path)}:index.setdefault(key,[]).append(entry)
        except Exception as exc:errors.append({"path":path,"error":str(exc)})
    def ptr(v):
        if not isinstance(v,dict):return None
        return (v.get("m_FileID",0),v.get("m_PathID",0))
    def resolve(owner,o,p):
        if not p or not p[1]:return None
        if p[0]==0:return owner["objects"].get(p[1])
        ext=o.assets_file.externals
        if not 0<p[0]<=len(ext):return None
        key=base(getattr(ext[p[0]-1],"path",""))
        candidates=[f["objects"][p[1]] for f in index.get(key,[]) if p[1] in f["objects"]]
        return candidates[0] if len(candidates)==1 else None
    def objname(o,key="m_Name"):
        if o is None:return ""
        try:return tree(o).get(key,"") or ""
        except Exception:
            try:return getattr(o.read(),key,"") or ""
            except Exception:return ""
    target=re.compile(r"(^\\[?vs\\]?$|vs.?screen|versus|vsstripe|vs.?fon|prefight|pvpvs|^stripe[._ ]|^vs[._ ]|screenfight|activeperk|comboitem|fightui|^round(?:[._ ]|$)|^fight!?$|^inscription|^fade.?screen|^darken)",re.I)
    for f in files:
        objects=f["objects"]; go_names={i:objname(o) for i,o in objects.items() if o.type.name=="GameObject"}
        selected=set(go_names) if f["path"] in hud_members else {i for i,n in go_names.items() if target.search(n)}
        # Follow RectTransform/Transform descendants of the selected roots.
        transforms={}
        for i,o in objects.items():
            if o.type.name not in {"RectTransform","Transform"}:continue
            try:
                q=tree(o); go=ptr(q.get("m_GameObject")); parent=ptr(q.get("m_Father"))
                if go and go[0]==0:transforms[i]=(go[1],parent,q)
            except Exception:continue
        active={i for i,(g,_,_) in transforms.items() if g in selected}
        while True:
            new={i for i,(g,p,_) in transforms.items() if p and p[0]==0 and p[1] in active}
            if new<=active:break
            active|=new
        # Resolve serialized sibling order from the parent's actual child list.
        # Keep the whole path: the anchors need not share an immediate parent.
        for anchor in (77,94,84,107):
            if anchor not in active:continue
            chain=[]; seen=set(); node=anchor
            while node in transforms and node not in seen:
                seen.add(node)
                owner,parent,q=transforms[node]
                pid=parent[1] if parent and parent[0]==0 else None
                children=transforms[pid][2].get("m_Children") or [] if pid in transforms else []
                sibling_index=next((k for k,child in enumerate(children) if ptr(child)==(0,node)),None)
                chain.append({"id":node,"name":go_names.get(owner,""),"index":sibling_index})
                node=pid
            if len(chain)>1:
                emit("HUD_SIBLING_PATH",{"source":f["path"],"cab":str(f["cab"]),
                    "anchor":anchor,"path":chain[::-1]})
        selected|={transforms[i][0] for i in active}
        for i,o in objects.items():
            kind=o.type.name
            if kind not in {"GameObject","RectTransform","Transform","MonoBehaviour","AnimationClip","AnimatorController","Animator"}:continue
            raw=o.get_raw_data(); q=None; go=None; script=None; cls=""
            if kind=="MonoBehaviour":
                # Standard serialized MonoBehaviour header: PPtr<GameObject>,
                # enabled byte + padding, PPtr<MonoScript>. Only accept a
                # resolved pointer of the expected Unity object type.
                try:q=tree(o)
                except Exception:pass
                if isinstance(q,dict):
                    go=ptr(q.get("m_GameObject"));script=ptr(q.get("m_Script"))
                if (not go or not script) and len(raw)>=28:
                    endian=o.reader.endian
                    go=struct.unpack_from(endian+"iq",raw,0)
                    script=struct.unpack_from(endian+"iq",raw,16)
                g=resolve(f,o,go); m=resolve(f,o,script)
                if g is not None and g.type.name!="GameObject":g=None
                if m is not None and m.type.name!="MonoScript":m=None
                cls=objname(m,"m_ClassName")
                name=objname(g)
                if not ((go and go[0]==0 and go[1] in selected and g is not None) or target.search(cls) or target.search(name)):continue
            elif kind=="GameObject":
                if i not in selected:continue
                name=go_names[i]
            elif kind in {"RectTransform","Transform"}:
                if i not in active:continue
                g,_,q=transforms[i];name=go_names.get(g,"")
            elif kind=="Animator":
                try:q=tree(o);go=ptr(q.get("m_GameObject"))
                except Exception:continue
                if not go or go[0]!=0 or go[1] not in selected:continue
                name=go_names.get(go[1],"")
            else:
                name=objname(o)
                if not target.search(name):continue
            if q is None:
                try:q=tree(o)
                except Exception as exc:errors.append({"path":f["path"],"id":i,"type":kind,"error":str(exc)})
            row={"path":f["path"],"cab":f["cab"],"id":i,"type":kind,"name":name,"script":cls,"game_object_ptr":go,"script_ptr":script,"sha256":sha(raw),"size":len(raw),"tree":q}
            if kind=="MonoBehaviour":
                row["raw_hex"]=raw.hex() if len(raw)<=4096 else None
            rows.append(row)
            if kind=="MonoBehaviour" and target.search(cls):
                emit("VS_COMPONENT",{k:v for k,v in row.items() if k!="tree"})
            elif kind in {"AnimationClip","AnimatorController"}:
                emit("VS_CLIP",{"path":f["path"],"id":i,"name":name,"type":kind,"tree":q if len(str(q))<10000 else None})
            elif kind=="RectTransform" and target.search(name):
                emit("VS_RECT",{"path":f["path"],"id":i,"name":name,"tree":q})
    # ComboItem's child label and sprite have independent serialized
    # components. Do not equate its custom Color field with label tint
    # until the native setter and actual Text component are inspected.
    combo_path="assets/bin/Data/e834d1c7452cdd44ca2058ee3605e4f1"
    combo_rows=[row for row in rows if row["path"]==combo_path]
    for row in combo_rows:
        emit("COMBO_PREFAB_OBJECT",row)
        if row["script"]=="ComboItem" and row.get("raw_hex"):
            raw=bytes.fromhex(row["raw_hex"])
            if len(raw)>=52:
                emit("COMBO_PREFAB_COLOR_CANDIDATE",{"id":row["id"],
                     "offset":32,"rgba":list(struct.unpack_from("<4f",raw,32)),
                     "raw_hex":raw[32:48].hex(),"field_verified":False})
    save(out,"combo_prefab_source.json",{"rows":combo_rows,"color_field_verified":False})
    # Retain exact HUD prefab fields and links separately from VS evidence.
    hud_rows=[row for row in rows if row["path"] in hud_members]
    hud_classes=sorted({row["script"] for row in hud_rows if row["script"]})
    save(out,"battle_hud_source.json",{"rows":hud_rows,"classes":hud_classes,"runtime_verified":False})
    emit("HUD_PREFAB_RESULT",{"objects":len(hud_rows),"rects":sum(r["type"]=="RectTransform" for r in hud_rows),"classes":hud_classes,"paths":sorted({r["path"] for r in hud_rows})})
    # RoundsPanel.Init creates one ResolutionImage per requested victory,
    # sums actual width and takes maximum height. Preserve Sprite metadata
    # from each source bundle rather than treating the prefab width as fixed.
    round_aliases={"FightUI.Round_Undone","FightUI.Round_Done","FightUI.RoundBlue_Done",
                   "FightUI.Round_Undone_Right","FightUI.Round_Done_Right","FightUI.RoundBlue_Done_Right"}
    style_aliases={"FightUI."+x for x in ("Hard","Brutal","Aggressive","Crazy","Fantastic","Combo","First_Strike","Head_Hit","Critical","shock")}
    zone_icons={n:[] for n in ("SkillsEnch01.IconAdamantiumArmor","SkillsEnch02.EmpoweredConterAttack",
                                "SkillsEnch01.IconCriticalChance","Icons02.IconBlockBreaker")}
    perk_sprites=[]
    round_sprites=[]
    for f in files:
        for i,o in f["objects"].items():
            if o.type.name!="Sprite":continue
            name=objname(o)
            if name in zone_icons:
                sprite=o.read()
                zone_icons[name].append([f["path"],sprite.m_Rect.width,sprite.m_Rect.height])
            if name.startswith(("SkillsEnch01.","SkillsEnch02.","Icons01.IconExpiration")):
                q=tree(o)
                perk_sprites.append([f["path"],name,q.get("m_Rect")])
            if name not in round_aliases|style_aliases:continue
            try:
                q=tree(o)
                round_sprites.append({"path":f["path"],"cab":str(f["cab"]),"id":i,"name":name,
                    "sha256":sha(o.get_raw_data()),"rect":q.get("m_Rect"),"pixels_to_units":q.get("m_PixelsToUnits"),
                    "pivot":q.get("m_Pivot"),"border":q.get("m_Border"),"offset":q.get("m_Offset")})
            except Exception as exc:
                errors.append({"path":f["path"],"id":i,"type":"RoundSprite","error":str(exc)})
    emit("ZONE_ICON_SOURCES",zone_icons)
    save(out,"perk_sprites.json",perk_sprites)
    save(out,"style_sprite_metrics.json",[r for r in round_sprites if r["name"] in style_aliases])
    round_sprites=[r for r in round_sprites if r["name"] in round_aliases]
    save(out,"round_marker_source.json",{"sprites":round_sprites,"components":[r for r in hud_rows if r["name"] in {"RoundsPanel_left","RoundsPanel_right"}],"runtime_verified":False})
    emit("ROUND_MARKER_SPRITES",round_sprites)
    # Follow the actual PlayerLifeBar owner hierarchy, not fuzzy names.
    # Preserve the source image serialization and resolved sprite identities;
    # missing type trees or external references remain explicit unresolved data.
    health_reports=[]
    for f in files:
        if f["path"] not in hud_members:continue
        local=[r for r in hud_rows if r["path"]==f["path"] and str(r["cab"])==str(f["cab"])]
        rects={r["id"]:r for r in local if r["type"] in {"RectTransform","Transform"} and isinstance(r["tree"],dict)}
        for bar in local:
            if bar["script"]!="PlayerLifeBar":continue
            go=bar["game_object_ptr"]
            roots={i for i,r in rects.items() if ptr(r["tree"].get("m_GameObject"))==go}
            active=set(roots)
            while True:
                children={i for i,r in rects.items() if ptr(r["tree"].get("m_Father")) in {(0,j) for j in active}}
                if children<=active:break
                active.update(children)
            owners={ptr(rects[i]["tree"].get("m_GameObject")) for i in active}
            images=[]
            for row in local:
                if row["game_object_ptr"] not in owners or row["script"] not in {"Image","ResolutionImage","ResolutionImageSkew","ResolutionImageAvatar"}:continue
                q=row["tree"] if isinstance(row["tree"],dict) else {}
                sprite_ptr=ptr(q.get("m_Sprite"))
                obj=f["objects"].get(row["id"])
                sprite=resolve(f,obj,sprite_ptr) if obj is not None and sprite_ptr else None
                if sprite is not None and sprite.type.name!="Sprite":sprite=None
                # Audit 26/27: exact 184-byte ResolutionImageSkew payloads.
                # Unity strips inherited fields; decode only known hashes.
                locked_images={
                    111:"ed9b0223ce7845245cc88f1a00b803b993a44e1d62397460b117e1db8ce03fc3",
                    127:"1791d38261aaf5bc6d8dbeed5bcae2d0dd41f8e298725788fd36dabcd39505d9",
                    147:"5737c83dfb7960abb0904d6225c4992da98f5a87682d633da454d6ec70e7877d",
                    114:"2c23ff5f2696f36c464b3ab63d2b1752a76121a846418fd16bbb488c843bbc92",
                    123:"7f06538c6c7b6f6d31ae1bac5b0d958706ebd649d80c7dd98804e39febeaf0ac",
                    138:"14499079e08df3ec62b7970e51e53f69eb0a4430bbdd705e8f323279cd756c85"}
                serialized=None
                if row["script"]=="ResolutionImageSkew" and row["id"] in locked_images and row["sha256"]==locked_images[row["id"]]:
                    b=bytes.fromhex(row["raw_hex"])
                    assert len(b)==184 and sha(b)==row["sha256"]
                    def read_string(offset):
                        size=struct.unpack_from("<I",b,offset)[0]
                        end=offset+4+size
                        assert end<=len(b)
                        return b[offset+4:end].decode("utf-8"),(end+3)&~3
                    atlas,next_offset=read_string(136)
                    alias,next_offset=read_string(next_offset)
                    assert next_offset==180
                    serialized={"m_Type":struct.unpack_from("<i",b,100)[0],"m_FillMethod":struct.unpack_from("<i",b,112)[0],
                        "m_FillAmount":struct.unpack_from("<f",b,116)[0],"m_FillOrigin":struct.unpack_from("<i",b,124)[0],
                        "atlas":atlas,"alias":alias,"skew_angle":struct.unpack_from("<f",b,180)[0]}
                images.append({"component":row,"sprite_ptr":sprite_ptr,"hash_locked_serialization":serialized,
                    "sprite":None if sprite is None else {"id":sprite.path_id,"name":objname(sprite),"sha256":sha(sprite.get_raw_data())},
                    "serialized_image_fields":{k:q[k] for k in ("m_Type","m_FillMethod","m_FillOrigin","m_FillAmount","m_FillClockwise","m_PreserveAspect","m_Color","m_Sprite") if k in q}})
            health_reports.append({"path":f["path"],"cab":str(f["cab"]),"controller":bar,
                "root_transforms":sorted(roots),"transforms":[rects[i] for i in sorted(active)],"images":images})
    save(out,"health_bar_source.json",{"bars":health_reports,"runtime_verified":False})
    locked_layers=[i["hash_locked_serialization"] for b in health_reports for i in b["images"] if i["hash_locked_serialization"] is not None]
    emit("HEALTH_BAR_LOCKED_LAYERS",{"count":len(locked_layers),"layers":locked_layers})
    # Controller serialization contains the exact layer color and sprite
    # references; retain raw bytes and typed fields, if present, for both sides.
    for bar in health_reports:
        controller=bar["controller"]
        emit("HEALTH_CONTROLLER_SERIALIZATION",{"path":bar["path"],"id":controller["id"],
            "sha256":controller.get("sha256"),"raw_hex":controller.get("raw_hex"),
            "tree":controller.get("tree")})
    emit("HEALTH_BAR_SOURCE_RESULT",{"bars":len(health_reports),
        "transforms":sum(len(b["transforms"]) for b in health_reports),
        "images":sum(len(b["images"]) for b in health_reports),
        "resolved_sprites":sum(i["sprite"] is not None for b in health_reports for i in b["images"]),
        "serialized_fill_fields":sum("m_FillAmount" in i["serialized_image_fields"] for b in health_reports for i in b["images"])})
    # Resolve the seven exact VsScreen component references, including the
    # Image serialization payloads and their RectTransforms, not name matches.
    exact=[]
    for f in files:
        if f["path"]!="assets/bin/Data/sharedassets0.assets":continue
        objects=f["objects"]; controller=objects.get(144)
        if controller is None or controller.type.name!="MonoBehaviour":continue
        raw=controller.get_raw_data()
        if sha(raw)!="ad0254b4b322fcb0a9f53576957dfdc7a67aa1794c7ef2fa912b075b2fbf05e7":continue
        exact.append(controller.path_id)
        # Walk the actual controller owner's ancestor chain, including external
        # transforms. The prefab's local reference size is not a CanvasScaler.
        def owner_file(obj):
            return next((row for row in files if row["objects"].get(obj.path_id) is obj),None)
        go=struct.unpack_from("<iq",raw,0)
        owner=resolve(f,controller,go)
        chain=[];seen=set()
        current=owner
        while current is not None:
            current_file=owner_file(current)
            if current_file is None:break
            identity=(current_file["path"],current_file["cab"],current.path_id)
            if identity in seen:break
            seen.add(identity)
            components=[];transform=None
            for obj in current_file["objects"].values():
                if obj.type.name not in {"RectTransform","Transform","Canvas","MonoBehaviour"}:continue
                b=obj.get_raw_data()
                if len(b)<12 or struct.unpack_from(obj.reader.endian+"iq",b,0)!=(0,current.path_id):continue
                kind=obj.type.name
                if kind in {"RectTransform","Transform"}:
                    transform=obj
                script=resolve(current_file,obj,struct.unpack_from(obj.reader.endian+"iq",b,16)) if kind=="MonoBehaviour" and len(b)>=28 else None
                cls=objname(script,"m_ClassName") or kind
                try:q=tree(obj)
                except Exception:q=None
                row={"id":obj.path_id,"type":cls,"sha256":sha(b),"tree":q,"raw_hex":b.hex() if len(b)<=512 else None}
                if cls=="CanvasScaler" and len(b)>=60:
                    mode,ppu,factor,rw,rh,match_mode,ratio=struct.unpack_from(obj.reader.endian+"iffffif",b,32)
                    row["serialized_scaler"]={"mode":mode,"reference_ppu":ppu,"scale_factor":factor,"reference_resolution":[rw,rh],"screen_match_mode":match_mode,"match_width_or_height":ratio}
                components.append(row)
            chain.append({"path":current_file["path"],"cab":str(current_file["cab"]),"game_object":current.path_id,"name":objname(current),"components":components})
            if transform is None:break
            try:parent=ptr(tree(transform).get("m_Father"))
            except Exception:break
            parent_transform=resolve(current_file,transform,parent)
            if parent_transform is None:break
            parent_file=owner_file(parent_transform)
            if parent_file is None:break
            try:current=resolve(parent_file,parent_transform,ptr(tree(parent_transform).get("m_GameObject")))
            except Exception:break
        canvas_found=any(c["type"]=="Canvas" for row in chain for c in row["components"])
        scaler_found=any(c["type"]=="CanvasScaler" for row in chain for c in row["components"])
        ancestry={"controller":controller.path_id,"chain":chain,"serialized_canvas_found":canvas_found,"serialized_scaler_found":scaler_found,"runtime_parent_verified":False}
        save(out,"vs_canvas_ancestry.json",ancestry)
        emit("VS_CANVAS_ANCESTRY",ancestry)
        for i,name in enumerate(("left_avatar","right_avatar","logo","left_stripe","right_stripe","left_name","right_name")):
            p=struct.unpack_from("<iq",raw,92+i*12);o=resolve(f,controller,p)
            assert o is not None
            b=o.get_raw_data();go=struct.unpack_from("<iq",b,0)
            q=next((r for r in rows if r["type"]=="RectTransform" and r["path"]==f["path"] and str(r["cab"])==str(f["cab"]) and ptr((r["tree"] or {}).get("m_GameObject"))==go),None)
            try:t=tree(o)
            except Exception:t=None
            emit("VS_EXACT_REF",{"role":name,"id":o.path_id,"sha256":sha(b),"raw_hex":b.hex(),"tree":t,"rect":q["tree"] if q else None})
    assert exact==[144],f"Unresolved stable VS component: {exact}"
    # ScreenFight owns the dynamically instantiated VS prefab. Recover its
    # serialized scene parents and compare against all actual CanvasScalers.
    scene_canvas=[];screen_owners=[];prefight_owners=[];fight_scene_owners=[];wide_owners=[]
    for f in files:
        for obj in f["objects"].values():
            if obj.type.name!="MonoBehaviour":continue
            b=obj.get_raw_data()
            if len(b)<28:continue
            endian=obj.reader.endian
            script=resolve(f,obj,struct.unpack_from(endian+"iq",b,16))
            cls=objname(script,"m_ClassName")
            if cls not in {"CanvasScaler","ScreenFight","PreFight","FightScene","WideScreenController"}:continue
            g=resolve(f,obj,struct.unpack_from(endian+"iq",b,0))
            row={"path":f["path"],"cab":str(f["cab"]),"id":obj.path_id,"class":cls,"owner":g.path_id if g else None,"owner_name":objname(g),"raw_hex":b.hex(),"sha256":sha(b)}
            if cls=="CanvasScaler":
                if len(b)>=60:
                    mode,ppu,factor,rw,rh,match_mode,ratio=struct.unpack_from(endian+"iffffif",b,32)
                    row["serialized_scaler"]={"mode":mode,"reference_ppu":ppu,"scale_factor":factor,"reference_resolution":[rw,rh],"screen_match_mode":match_mode,"match_width_or_height":ratio}
                scene_canvas.append(row)
                continue
            chain=[];seen=set()
            while g is not None:
                owner=next((x for x in files if x["objects"].get(g.path_id) is g),None)
                if owner is None:break
                key=(owner["path"],str(owner["cab"]),g.path_id)
                if key in seen:break
                seen.add(key)
                components=[]
                transform=None
                for candidate in owner["objects"].values():
                    if candidate.type.name not in {"Transform","RectTransform","Canvas","MonoBehaviour"}:continue
                    raw=candidate.get_raw_data()
                    if len(raw)<12 or struct.unpack_from(candidate.reader.endian+"iq",raw,0)!=(0,g.path_id):continue
                    kind=candidate.type.name
                    if kind in {"Transform","RectTransform"}:transform=candidate
                    elif kind=="MonoBehaviour" and len(raw)>=28:
                        kind=objname(resolve(owner,candidate,struct.unpack_from(candidate.reader.endian+"iq",raw,16)),"m_ClassName") or kind
                    components.append({"id":candidate.path_id,"type":kind})
                chain.append({"path":owner["path"],"cab":str(owner["cab"]),"id":g.path_id,"name":objname(g),"components":components})
                if transform is None:break
                try:parent=resolve(owner,transform,ptr(tree(transform).get("m_Father")))
                except Exception:break
                if parent is None:break
                parent_owner=next((x for x in files if x["objects"].get(parent.path_id) is parent),None)
                if parent_owner is None:break
                try:g=resolve(parent_owner,parent,ptr(tree(parent).get("m_GameObject")))
                except Exception:break
            row["parent_chain"]=chain
            if cls=="PreFight":prefight_owners.append(row)
            elif cls in {"FightScene","WideScreenController"}:
                # Record only actually resolvable PPtr-shaped fields.
                # Offsets are candidate serialized fields, not CLR offsets.
                refs=[]
                for off in range(32,len(b)-11,4):
                    p=struct.unpack_from(endian+"iq",b,off)
                    if p[0]<0 or not p[1]:continue
                    target=resolve(f,obj,p)
                    if target is None:continue
                    typ=target.type.name
                    name=objname(target)
                    if typ=="MonoBehaviour":
                        raw=target.get_raw_data()
                        target_owner=next((x for x in files if x["objects"].get(target.path_id) is target),None)
                        if target_owner and len(raw)>=28:
                            name=objname(resolve(target_owner,target,struct.unpack_from(target.reader.endian+"iq",raw,16)),"m_ClassName")
                    refs.append({"offset":off,"file_id":p[0],"path_id":str(p[1]),"type":typ,"name":name})
                row["candidate_refs"]=refs
                if cls=="FightScene":
                    fight_scene_owners.append(row)
                else:
                    # Preserve full serialized rects for the actual referenced
                    # border/canvas objects, rather than inventing aspect cutoffs.
                    row["rects"]=[]
                    for ref in refs:
                        target=resolve(f,obj,(ref["file_id"],int(ref["path_id"])))
                        if target is None:continue
                        owner=next((x for x in files if x["objects"].get(target.path_id) is target),None)
                        if owner is None:continue
                        if target.type.name=="RectTransform":
                            rects=[target]
                        elif target.type.name=="GameObject":
                            rects=[x for x in owner["objects"].values() if x.type.name=="RectTransform" and len(x.get_raw_data())>=12 and struct.unpack_from(x.reader.endian+"iq",x.get_raw_data(),0)==(0,target.path_id)]
                        else:rects=[]
                        for rect in rects:
                            try:q=tree(rect)
                            except Exception:q=None
                            row["rects"].append({"ref_offset":ref["offset"],"path":owner["path"],"id":rect.path_id,"sha256":sha(rect.get_raw_data()),"tree":q})
                    wide_owners.append(row)
            else:screen_owners.append(row)
    report={"screen_fight":screen_owners,"pre_fight":prefight_owners,"fight_scene":fight_scene_owners,"wide_screen":wide_owners,"canvas_scalers":scene_canvas,"runtime_parent_verified":False}
    save(out,"screen_fight_canvas_candidates.json",report)
    for row in screen_owners:emit("SCREEN_FIGHT_PARENT",row)
    for row in prefight_owners:emit("PRE_FIGHT_PARENT",row)
    for row in fight_scene_owners:emit("FIGHT_SCENE_PARENT",row)
    for row in wide_owners:emit("WIDE_SCREEN_SOURCE",row)
    for row in scene_canvas:emit("SCENE_CANVAS_SCALER",row)
    emit("SCREEN_FIGHT_CANVAS_RESULT",{"screen_fight":len(screen_owners),"pre_fight":len(prefight_owners),"fight_scene":len(fight_scene_owners),"canvas_scalers":len(scene_canvas),"runtime_parent_verified":False})
    # DOTweenSettings is a ScriptableObject, not a scene component.
    settings_count=0
    for f in files:
        for o in f["objects"].values():
            if o.type.name!="MonoBehaviour":continue
            raw=o.get_raw_data()
            if len(raw)<28:continue
            script=resolve(f,o,struct.unpack_from(o.reader.endian+"iq",raw,16))
            if objname(script,"m_ClassName")!="DOTweenSettings" and b"DOTweenSettings" not in raw[:96]:continue
            try:t=tree(o)
            except Exception:t=None
            settings_count+=1
            emit("VS_TWEEN_SETTINGS",{"path":f["path"],"id":o.path_id,"sha256":sha(raw),"raw_hex":raw.hex(),"tree":t})
    emit("VS_TWEEN_SETTINGS_COUNT",settings_count)
    # Retain exact round screen hierarchy and stripped payloads. Sprite
    # names are recorded directly rather than assuming a file naming scheme.
    round_pattern=re.compile(r"screenfight|fightui|^round(?:[._ ]|$)|^fight!?$|^inscription|^fade.?screen|^darken",re.I)
    for row in rows:
        if round_pattern.search(row["name"]) or round_pattern.search(row["script"]):
            emit("ROUND_SCENE",{k:v for k,v in row.items() if k!="tree" or len(str(v))<16000})
    for f in files:
        for o in f["objects"].values():
            if o.type.name not in {"Sprite","Texture2D"}:continue
            # Read the object name only; no pixel export during this pass.
            try:name=o.peek_name()
            except Exception:
                try:name=o.read().m_Name
                except Exception:continue
            if isinstance(name,str) and re.search(r"fightui|^round(?:[._ ]|$)|^fight!?$",name,re.I):
                emit("ROUND_ASSET",{"path":f["path"],"id":o.path_id,"name":name,"type":o.type.name})
    # Capture the actual parent chain of the known authored inscription.
    # Parent bounds and CanvasScaler are necessary to interpret its local
    # coordinates. Do not equate this prefab's root with the VS canvas.
    inscription_files=[f for f in files if f["path"]=="assets/bin/Data/7face4393a9ff8549b623e3cb44295e4"]
    emit("FIGHT_INSCRIPTION_CONTAINER",{"containers":len(inscription_files),"objects":sum(len(f["objects"]) for f in inscription_files)})
    for f in inscription_files:
        objects=f["objects"]; go_names={i:objname(o) for i,o in objects.items() if o.type.name=="GameObject"}
        transforms={}
        for i,o in objects.items():
            if o.type.name not in {"RectTransform","Transform"}:continue
            try:
                q=tree(o);go=ptr(q.get("m_GameObject"))
                if go and go[0]==0:transforms[i]=(go[1],q)
            except Exception:continue
        for i,(g,q) in transforms.items():
            if g!=16 and not re.search(r"round|fight|inscription",go_names.get(g,""),re.I):continue
            chain=[];seen=set();k=i
            while k in transforms and k not in seen:
                seen.add(k);g,q=transforms[k]
                components=[]
                for cid,o in objects.items():
                    if o.type.name not in {"MonoBehaviour","Canvas"}:continue
                    try:
                        b=o.get_raw_data()
                        if len(b)<12 or struct.unpack_from(o.reader.endian+"iq",b,0)!=(0,g):continue
                        script=resolve(f,o,struct.unpack_from(o.reader.endian+"iq",b,16)) if o.type.name=="MonoBehaviour" and len(b)>=28 else None
                        cls=objname(script,"m_ClassName") or o.type.name
                        try:t=tree(o)
                        except Exception:t=None
                        components.append({"id":cid,"type":cls,"sha256":sha(b),"raw_hex":b.hex() if len(b)<=4096 else None,"tree":t})
                    except Exception:continue
                chain.append({"id":k,"name":go_names.get(g,""),"game_object":g,"transform":q,"components":components})
                parent=ptr(q.get("m_Father"))
                if not parent or parent[0]!=0:break
                k=parent[1]
            emit("FIGHT_INSCRIPTION_HIERARCHY",{"path":f["path"],"chain":chain})
    save(out,"vs_scene.json",{"objects":rows,"errors":errors})
    emit("VS_SCENE",{"containers":len(files),"objects":len(rows),"errors":len(errors),"scripts":sorted({r["script"] for r in rows if r["script"]})})
    for e in errors[:10]:emit("VS_SCENE_ERROR",e)
def vs_label_and_tween_evidence(z,out):
    import UnityPy,gc
    import math
    # The original VS prefab controller has exactly seven serialized UI
    # references. Resolve the name components from those pointers, not
    # from approximate scene positions or guessed font sizes.
    member="assets/bin/Data/sharedassets0.assets"
    env=UnityPy.load(z.read(member))
    controllers=[o for o in env.objects if o.type.name=="MonoBehaviour" and o.path_id==144 and sha(o.get_raw_data())=="ad0254b4b322fcb0a9f53576957dfdc7a67aa1794c7ef2fa912b075b2fbf05e7"]
    assert len(controllers)==1
    controller=controllers[0]
    objects={o.path_id:o for o in env.objects if o.assets_file is controller.assets_file}
    def tree(o):
        try:return o.read_typetree()
        except Exception:
            try:return o.read_typetree(check_read=False)
            except Exception:return {}
    labels=[]
    for i in (0,1,5,6):
        fid,cid=struct.unpack_from("<iq",controller.get_raw_data(),92+i*12)
        assert fid==0
        component=objects[cid]
        go_file,go=struct.unpack_from("<iq",component.get_raw_data(),0)
        assert go_file==0
        rows=[]
        for item in tree(objects[go]).get("m_Component",[]):
            oid=item["component"]["m_PathID"]
            o=objects[oid];raw=o.get_raw_data();row={"id":oid,"type":o.type.name,"sha256":sha(raw),"fields":tree(o)}
            if len(raw)<=4096:row["raw_hex"]=raw.hex()
            if o.type.name=="MonoBehaviour" and len(raw)>=28:
                sf,si=struct.unpack_from("<iq",raw,16)
                ext=o.assets_file.externals
                row["script_pointer"]=[sf,si]
                row["script_source"]=getattr(ext[sf-1],"path","") if 0<sf<=len(ext) else o.assets_file.name
                try:row["script_class"]=o.read().m_Script.read().m_ClassName
                except Exception:pass
            rows.append(row)
        row={"source":member,"slot":i,"component":cid,"game_object":go,"components":rows}
        labels.append(row);emit("VS_EXACT_COMPONENTS",row)
    del env,objects,controller,controllers
    gc.collect()
    # Settings are an actual ScriptableObject loaded by DOTween.Init.
    # Scan only original serialized containers and retain exact named
    # settings payloads. Do not equate the constructor default with a
    # settings asset override.
    settings=[];errors=[]
    for index,path in enumerate(z.namelist()):
        if not path.startswith("assets/bin/Data/"):continue
        n=PurePosixPath(path).name
        if not (re.fullmatch(r"[a-fA-F0-9]{32,64}",n) or n.endswith((".assets",".bundle",".unity3d",".assetbundle")) or re.fullmatch(r"level\d+",n)):continue
        try:
            e=UnityPy.load(z.read(path))
            for o in e.objects:
                if o.type.name!="MonoBehaviour":continue
                try:name=o.peek_name()
                except Exception:name=""
                if name!="DOTweenSettings":
                    try:
                        q=o.read();name=getattr(q,"m_Name","")
                    except Exception:continue
                if name!="DOTweenSettings":continue
                raw=o.get_raw_data()
                row={"source":path,"id":o.path_id,"sha256":sha(raw),"fields":tree(o),"raw_hex":raw.hex() if len(raw)<=4096 else None}
                settings.append(row);emit("VS_DOTWEEN_SETTINGS",row)
            del e
        except Exception as exc:
            if len(errors)<20:errors.append({"source":path,"error":str(exc)})
        if index%32==0:gc.collect()
    save(out,"vs_label_tween.json",{"components":labels,"settings":settings,"errors":errors})
    emit("VS_LABEL_TWEEN_RESULT",{"components":len(labels),"settings":len(settings),"errors":errors})

def fight_atlas_evidence(z,out):
    """Scan original bundles one at a time; retain metadata, not image/audio bytes."""
    import UnityPy,gc
    sprite_names=re.compile(r"^(?:fightui[._/])?(?:fight|round)(?:[._ ](?:hd|sd|1|2|3))?$",re.I)
    audio_names=re.compile(r"fight|round|announc|start.?battle|battle.?start|gong|bell",re.I)
    atlas_names=re.compile(r"fightui|ui[/\\]atlases",re.I)
    sprites=[];audio=[];atlases=[];scalers=[];errors=[];count=0
    script_index=collections.defaultdict(set); canvas_components=[]; canvas_records=[]
    def key(n):return str(n).replace("\\","/").rsplit("/",1)[-1].lower()
    def name(o):
        try:
            n=o.peek_name()
            if isinstance(n,str) and n:return n
        except Exception:pass
        try:return getattr(o.read(),"m_Name","") or ""
        except Exception:return ""
    def fields(o):
        try:return o.read_typetree()
        except Exception:
            try:return o.read_typetree(check_read=False)
            except Exception:return {}
    def small(v):
        if isinstance(v,dict):return {k:small(x) for k,x in v.items() if not isinstance(x,(bytes,bytearray)) and not (isinstance(x,list) and len(x)>100)}
        if isinstance(v,list):return [small(x) for x in v[:100]]
        return v
    for p in z.namelist():
        if not p.startswith("assets/") or p.endswith("/"):continue
        n=PurePosixPath(p).name
        if audio_names.search(n) and re.search(r"\.(?:ogg|wav|mp3|aac|bank|fsb)$",n,re.I):
            audio.append({"path":p,"kind":"file","name":n,"size":z.getinfo(p).file_size})
        # The source prefab and atlas may use extensionless hash names.
        # Inspect actual Unity bundle/serialized members, not every loose asset.
        is_data=PurePosixPath(p).parent.as_posix()=="assets/bin/Data"
        is_bundle=bool(re.fullmatch(r"[a-fA-F0-9]{32,64}",n) or n.lower().endswith((".assets",".bundle",".unity3d",".assetbundle")) or re.fullmatch(r"level\d+",n))
        if not (is_data and is_bundle or is_bundle and p.startswith("assets/")):continue
        try:
            env=UnityPy.load(z.read(p))
            count+=1
            for key,ptr in env.container.items():
                if atlas_names.search(str(key)):
                    atlases.append({"path":p,"container_key":str(key),"id":getattr(ptr,"path_id",None)})
            canvas_owners=set()
            for o in env.objects:
                if o.type.name=="MonoScript":
                    try:
                        q=o.read(); cls=getattr(q,"m_ClassName","")
                        for alias in {key(p),key(o.assets_file.name)}:
                            script_index[(alias,o.path_id)].add(cls)
                    except Exception:pass
                elif o.type.name=="Canvas":
                    raw=o.get_raw_data()
                    if len(raw)<12:continue
                    file_id,go=struct.unpack_from(o.reader.endian+"iq",raw,0)
                    if file_id!=0:continue
                    canvas_owners.add((o.assets_file.name,go))
                    canvas_records.append({"path":p,"cab":o.assets_file.name,"id":o.path_id,"go":go,"fields":small(fields(o)),"sha256":sha(raw)})
            for o in env.objects:
                kind=o.type.name
                if kind not in {"Sprite","SpriteAtlas","AudioClip","MonoBehaviour"}:continue
                if kind=="MonoBehaviour":
                    # Retain exact script pointers on Canvas game objects even
                    # when the cross-bundle MonoScript cannot be resolved yet.
                    raw=o.get_raw_data()
                    if len(raw)>=28:
                        go_file,go=struct.unpack_from(o.reader.endian+"iq",raw,0)
                        sf,si=struct.unpack_from(o.reader.endian+"iq",raw,16)
                        if go_file==0 and (o.assets_file.name,go) in canvas_owners:
                            ext=o.assets_file.externals
                            target=key(o.assets_file.name) if sf==0 else key(getattr(ext[sf-1],"path","")) if 0<sf<=len(ext) else ""
                            canvas_components.append({"path":p,"cab":o.assets_file.name,"id":o.path_id,"go":go,"script_key":target,"script_id":si,"fields":small(fields(o)),"raw_hex":raw.hex() if len(raw)<=512 else None,"sha256":sha(raw)})
                    # CanvasScaler can be stripped; resolve its script when available.
                    try:
                        data=o.read(); script=data.m_Script.read()
                        cls=getattr(script,"m_ClassName","")
                    except Exception:continue
                    if cls!="CanvasScaler":continue
                    q=fields(o)
                    scalers.append({"path":p,"id":o.path_id,"fields":small(q),"raw_hex":o.get_raw_data().hex() if len(o.get_raw_data())<=512 else None})
                    continue
                n0=name(o)
                if kind=="AudioClip" and audio_names.search(n0):
                    q=fields(o)
                    audio.append({"path":p,"kind":kind,"id":o.path_id,"name":n0,
                        "sha256":sha(o.get_raw_data()),"length":q.get("m_Length"),"frequency":q.get("m_Frequency")})
                elif kind=="Sprite" and (sprite_names.fullmatch(n0) or re.search(r"fightui[._/]?(fight|round)",n0,re.I)):
                    q=fields(o)
                    row={"path":p,"id":o.path_id,"name":n0,"sha256":sha(o.get_raw_data()),
                        "rect":q.get("m_Rect"),"pixels_per_unit":q.get("m_PixelsToUnits"),"border":q.get("m_Border"),"atlas":q.get("m_SpriteAtlas")}
                    sprites.append(row);emit("FIGHT_SPRITE_METRICS",row)
                elif kind=="SpriteAtlas" and atlas_names.search(n0):
                    q=fields(o)
                    atlases.append({"path":p,"kind":kind,"id":o.path_id,"name":n0,"fields":small(q)})
            del env
        except Exception as exc:
            if len(errors)<100:errors.append({"path":p,"error":str(exc)})
        if count%32==0:gc.collect()
    for row in canvas_components:
        names=sorted(script_index.get((row["script_key"],row["script_id"]),set()))
        row["resolved_classes"]=names
        if names==["CanvasScaler"]:
            scalers.append(row)
            emit("FIGHT_CANVAS_SCALER",row)
    # Canvas ownership is evidence, not proof that a particular Canvas
    # hosts the dynamically instantiated ScreenFight prefab.
    save(out,"fight_canvas_inventory.json",{"canvases":canvas_records,"components":canvas_components,"resolved_scalers":scalers})
    for row in canvas_records:
        emit("FIGHT_CANVAS",{"path":row["path"],"cab":row["cab"],"id":row["id"],"go":row["go"],"fields":row["fields"]})
    report={"containers":count,"sprites":sprites,"atlases":atlases,"audio_candidates":audio,"canvas_scalers":scalers,"errors":errors,
        "limitations":["Audio names are candidates only; event binding must be confirmed from original handlers.","Sprite PPU alone does not establish Canvas reference PPU."]}
    save(out,"fight_atlas_audio.json",report)
    for row in audio:emit("FIGHT_AUDIO_CANDIDATE",row)
    emit("FIGHT_ATLAS_RESULT",{"containers":count,"sprites":sprites,"atlases":len(atlases),"audio":len(audio),"canvas_scalers":len(scalers),"errors":errors[:8]})

def fight_audio_config(z,out):
    # A named clip is not a playback event. Retain the actual authored
    # references (including enclosing XML elements) rather than inferring
    # a sound from the asset name.
    rows=[]
    for p in z.namelist():
        if not p.startswith("assets/") or not p.lower().endswith((".xml",".json",".txt",".csv")):continue
        raw=z.read(p)
        if b"snd_gong" not in raw.lower():continue
        if p.lower().endswith(".xml"):
            try:
                root,_=parse_xml(raw)
                parents={child:parent for parent in root.iter() for child in parent}
                for e in root.iter():
                    if "snd_gong" not in (attrs_text(e)+" "+(e.text or "")).lower():continue
                    par=parents.get(e)
                    row={"source":p,"sha256":sha(raw),"tag":tag(e),"attributes":e.attrib,"text":e.text,
                         "parent":None if par is None else {"tag":tag(par),"attributes":par.attrib}}
                    rows.append(row);emit("FIGHT_GONG_XML_REF",row)
                continue
            except Exception:pass
        for match in re.finditer(br"snd_gong",raw,re.I):
            row={"source":p,"sha256":sha(raw),"offset":match.start(),"context":raw[max(0,match.start()-120):match.end()+120].decode("utf-8",errors="replace")}
            rows.append(row);emit("FIGHT_GONG_TEXT_REF",row)
    save(out,"fight_gong_config.json",{"references":rows})
    emit("FIGHT_GONG_CONFIG_RESULT",{"references":len(rows)})

def native_evidence(elf_path,dump_path,scripts,out,vs_only=False):
    from capstone import Cs,CS_ARCH_ARM64,CS_MODE_LITTLE_ENDIAN
    elf=elf_path.read_bytes()
    assert elf[:6]==b"\x7fELF\x02\x01" and struct.unpack_from("<H",elf,18)[0]==183
    ph=struct.unpack_from("<Q",elf,32)[0]; es,ct=struct.unpack_from("<HH",elf,54)
    seg=[]; data_seg=[]
    for i in range(ct):
        kind,flags,off,va,_,size,_,_=struct.unpack_from("<IIQQQQQQ",elf,ph+i*es)
        if kind==1:
            data_seg.append((off,va,size))
            if flags&1:seg.append((off,va,size))
    def region(addr,size,code=True):
        for off,va,fs in (seg if code else data_seg):
            if va<=addr and addr+size<=va+fs:return elf[off+addr-va:off+addr-va+size]
        return None
    methods=collections.defaultdict(list); owner=""; pending=None
    dump=dump_path.read_text(encoding="utf-8")
    if vs_only:
        for m in re.finditer(r"(?m)^[^\n]*\bclass\s+(?:VsScreen|PvpVsScreen|PvpVsScreenBossAbilityHint|DOTween|DOTweenSettings|Graphic|MaskableGraphic|Image|ResolutionImage|ResolutionImageAvatar|ScreenFight|PreFight|FightScene|WideScreenController|UIModule|CanvasScaler|Canvas)\b[^\n]*\n\{",dump):
            block=dump[m.start():dump.index("\n}",m.end())+2]
            fields=block.split("// Methods",1)[0]
            emit("VS_FIELDS",fields)
    for line in dump.splitlines():
        c=re.search(r"\b(?:class|struct|interface|enum)\s+([\w.$<>]+)",line)
        if c and not line.lstrip().startswith("//") and not line.rstrip().endswith(";"): owner=c.group(1)
        m=re.search(r"//\s*RVA:\s*(0x[0-9a-fA-F]+|-1)\s+Offset:\s*\S+\s+VA:\s*(0x[0-9a-fA-F]+|-1)",line)
        if m:
            pending=int(m.group(2),16) if m.group(2)!="-1" else None; continue
        if pending is None or not line.strip() or line.lstrip().startswith(("//","[")):continue
        if "(" in line and pending>0 and region(pending,4):methods[pending].append((owner,line.strip()))
        pending=None
    starts=sorted(methods)
    if vs_only:
        raw=region(0xc66ca8,4,code=False)
        emit("VS_EXTRA_INTERVAL",{"address":"0xc66ca8","value":struct.unpack("<f",raw)[0] if raw else None})
        for name,addr in (("round",0xc66cf8),("fight",0xc66e84)):
            raw=region(addr,4,code=False)
            emit("ROUND_DURATION",{"name":name,"address":hex(addr),"seconds":struct.unpack("<f",raw)[0] if raw else None})
        # The three delegates are metadata slots, not direct BL targets.
        # Keep raw values for later relocation/metadata resolution.
        for addr in (0x40bdf78,0x40bdf88,0x40bdf80):
            value=None
            for i in range(ct):
                kind,flags,off,va,_,size,_,_=struct.unpack_from("<IIQQQQQQ",elf,ph+i*es)
                if kind==1 and va<=addr and addr+8<=va+size:
                    value=hex(struct.unpack_from("<Q",elf,off+addr-va)[0]);break
            emit("VS_CALLBACK_SLOT",{"address":hex(addr),"raw":value})
    # Select named original scene script classes and exact entry-related
    # method signatures; retain obfuscated one-hop callees as candidates.
    # Move directly to the next entry phase while preserving the VS evidence.
    round_classes={"PreFight","ScreenFight","FightScene","WideScreenController","IntroModule","StartBattleCommand"}
    def round_seed(c,sig):
        if c=="ViewerFight":return bool(re.search(r"\b(?:Play|Reset|PreInit)\(",sig))
        if c in round_classes or any(c.startswith(k+".") for k in round_classes):
            if c=="PreFight":return bool(re.search(r"CreateRound|CreateFight\(|CreateVS|ClearInscription|InitPreFight|ViewerPlay|\.ctor",sig))
            return True
        return bool(re.search(r"CreateRound|CreateFight\(|StartBattle|RoundIntro|FightIntro|RoundStart|StartRound|FightStart|StartFight",sig.split("(",1)[0],re.I))
    def tween_seed(c,sig):
        return (c in {"DOTween","DOTweenSettings","DOTweenComponent","Sequence","Tween","Tweener"} and re.search(r"\.cctor\(|\.ctor\(|\bInit\(|\bApplySettings\(|\bCreateSequence\(|\bSetup\(|\bReset\(",sig))
    seeds=[a for a in starts if any(((c in {"VsScreen","PvpVsScreen","PvpVsScreenBossAbilityHint","ResolutionImage","ResolutionImageAvatar"} or (c=="CanvasScaler" and re.search(r"Handle|OnEnable|Update|SetScaleFactor|SetReferencePixelsPerUnit",sig)) or (c=="JPKHGABDLNC" and re.search(r"MBFJOALDOGD|JGEMFKNNLBK|LGLIEGDJMIP|MBCJIGLIINE|FLNFJFDFBDF|HBELDHICGEO|LOHCKJNBAIN",sig)) or "UseHighModeOnly" in sig or tween_seed(c,sig) or round_seed(c,sig)) if vs_only else c in scripts or ENTRY.search(c) or ENTRY.search(sig.split("(",1)[0])) for c,sig in methods[a])]
    cs=Cs(CS_ARCH_ARM64,CS_MODE_LITTLE_ENDIAN)
    def decode(a):
        i=bisect.bisect_right(starts,a)
        if i>=len(starts):return None
        bound=starts[i]-a; size=min(bound,8192); size-=size%4
        if size<=0:return None
        raw=region(a,size)
        if raw is None:return None
        ins=list(cs.disasm(raw,a)); calls=[]
        for op in ins:
            if op.mnemonic in ("b","bl") and op.op_str.startswith("#0x"):
                target=int(op.op_str[1:],16)
                calls.append({"pc":hex(op.address),"target":hex(target),"metadata":methods.get(target,[])})
        return {"address":hex(a),"metadata":methods[a],"size":size,"next_method_distance":bound,"truncated":size<bound,"sha256":sha(raw),"calls":calls,"instructions":[f"{x.address:#x} {x.mnemonic} {x.op_str}" for x in ins]}
    if vs_only:
        hud_classes={"ViewerFight"}
        hud_report=out/"battle_hud_source.json"
        if hud_report.is_file():
            hud_classes.update(json.loads(hud_report.read_text(encoding="utf-8"))["classes"])
        # Avoid dumping generic Unity engine and text/image classes in full.
        hud_classes={c for c in hud_classes if re.search(r"ViewerFight|Health|Life|Timer|Round|Crazy|Style|Combo|Buff|Perk|Indicator|Avatar|FightHUD|FightUI",c,re.I)}
        hud_fields={}
        for m in re.finditer(r"(?m)^[^\n]*\bclass\s+([\w.$<>]+)\b[^\n]*\n\{",dump):
            if m.group(1) in hud_classes:
                end=dump.find("\n}",m.end())
                if end!=-1:hud_fields[m.group(1)]=dump[m.start():end+2].split("// Methods",1)[0]
        hud_native=[]
        for a in starts:
            if not any(c in hud_classes for c,sig in methods[a]):continue
            row=decode(a)
            if row:hud_native.append(row)
        save(out,"battle_hud_native.json",{"classes":sorted(hud_classes),"fields":hud_fields,"methods":hud_native,"runtime_verified":False})
        emit("HUD_NATIVE_RESULT",{"classes":sorted(hud_classes),"methods":len(hud_native),"fields":sorted(hud_fields)})
        # StyleBarStrip is instantiated dynamically and absent from prefab
        # MonoBehaviour discovery. Include exact methods, serialized fields,
        # and call sites from the original viewer and style-panel controllers.
        # ComboModel.ctor reads pairs of f32 at 0x333b328/0x333b32c.
        combo_constants={name:struct.unpack("<ff",region(addr,8,code=False))
                         for name,addr in (("speed",0xc67920),("origin",0xc67690))}
        combo_getters=[decode(a) for a in (0x33cb624,0x33c2194,0x33c030c) if a in methods]
        save(out,"combo_timing.json",{"constants":combo_constants,"getters":combo_getters})
        combo_classes={"ComboItem","ComboModel"}
        combo_fields={}
        for match in re.finditer(r"(?m)^[^\n]*\bclass\s+([\w.$<>]+)\b[^\n]*\n\{",dump):
            if match[1] not in combo_classes:continue
            end=dump.find("\n}",match.end())
            if end!=-1:
                combo_fields[match[1]]=dump[match.start():end].split("// Methods",1)[0]
                emit("COMBO_NATIVE_FIELDS",{"class":match[1],"fields":combo_fields[match[1]]})
        combo_methods=[]
        for address in starts:
            if not any(c in combo_classes or (c=="ViewerFight" and "RenderComboModel" in sig)
                       for c,sig in methods[address]):continue
            row=decode(address)
            if not row:continue
            combo_methods.append(row)
            emit("COMBO_NATIVE_METHOD",{k:row[k] for k in ("address","metadata","size","truncated","calls")})
            for offset in range(0,len(row["instructions"]),48):
                emit("COMBO_NATIVE_CODE",{"address":row["address"],"offset":offset,
                     "instructions":row["instructions"][offset:offset+48]})
        save(out,"combo_native_source.json",{"fields":combo_fields,"methods":combo_methods,
             "color_binding_verified":False,"runtime_verified":False})
        emit("COMBO_NATIVE_COVERAGE",{"classes":sorted(combo_fields),"methods":len(combo_methods),
             "truncated":[row["address"] for row in combo_methods if row["truncated"]]})
        # MoveTo 0x333b6ec loads the squared-distance tolerance from ELF.
        raw=region(0xc66bd4,4,code=False)
        tolerance={"address":"0xc66bd4","raw_hex":raw.hex() if raw else None,
                   "value":struct.unpack("<f",raw)[0] if raw else None}
        # Trace direct call sites of ViewerFight.RenderComboModel and
        # ComboModel.Render; do not infer render cadence from method names.
        # Audit 50 establishes PreFight as the upstream direct wrapper.
        # Audit 51: CPPLNBDPBGM.DBLPPCDLFKE wrapper and the FixedUpdate delegate.
        combo_render_targets={0x34eee70,0x34e92e8,0x34ec2e4,0x31e4934,0x315bf4c,0x333ba90}
        for address,signatures in methods.items():
            if any(c=="ScreenModel" and "RenderComboModel(" in sig for c,sig in signatures):
                combo_render_targets.add(address)
        render_callers=collections.defaultdict(list)
        for off,va,size in seg:
            for i,(word,) in enumerate(struct.iter_unpack("<I",memoryview(elf)[off:off+size-size%4])):
                if word>>26 not in (0b000101,0b100101):continue
                pc=va+i*4
                imm=word&0x3ffffff
                if imm&0x2000000:imm-=0x4000000
                target=pc+imm*4
                if target not in combo_render_targets:continue
                idx=bisect.bisect_right(starts,pc)-1
                if idx>=0:render_callers[starts[idx]].append({"pc":hex(pc),"target":hex(target)})
        render_rows=[]
        for address,refs in sorted(render_callers.items()):
            row=decode(address)
            if not row:continue
            render_rows.append({"method":row,"refs":refs})
            emit("COMBO_RENDER_CALLER",{"address":row["address"],"metadata":row["metadata"],
                 "refs":refs,"truncated":row["truncated"]})
            for offset in range(0,len(row["instructions"]),48):
                emit("COMBO_RENDER_CODE",{"address":row["address"],"offset":offset,
                     "instructions":row["instructions"][offset:offset+48]})
        # Audit 52: distinguish a fixed update from an individual simulation step.
        # Only count call sites actually decoded within the enclosing method.
        edges={(r["method"]["address"],c["target"]) for r in render_rows
               for c in r["method"]["calls"]}
        chain=[0x34ec2e4,0x34eee70,0x34e92e8,0x31e4934,0x315bf4c,0x336bef4,0x333ba90]
        paths={}
        for scene,start in (("FightScene",0x3234c50),("DojoScene",0x3108844),("FightHolder",0x3085f14)):
            route=list(map(hex,[start]+chain))
            missing=[pair for pair in zip(route,route[1:]) if pair not in edges]
            paths[scene]={"route":route,"missing":missing}
        # Search for byte and packed stores overlapping pause or the HUD flags.
        # Other objects can share these offsets, so retain context for review.
        stores=[]
        widths={"strb":1,"sturb":1,"strh":2,"sturh":2,"str":4,"stur":4,"stp":8}
        for address,signatures in sorted(methods.items()):
            if not any(c=="CPPLNBDPBGM" for c,_ in signatures):continue
            row=decode(address)
            if not row:continue
            lines=row["instructions"]
            for i,line in enumerate(lines):
                m=re.search(r" (strb|sturb|strh|sturh|str|stur|stp) ([wx])\w+.*\[x\d+, #(0x[\da-f]+|\d+)\]$",line)
                if not m:continue
                op,reg,offset=m.groups()
                lo=int(offset,0)
                hi=lo+widths[op]*(2 if reg=="x" else 1)
                flags=[hex(n) for n in (0x19,0x61,0x62) if lo<=n<hi]
                if not flags:continue
                candidate={"address":hex(address),"metadata":signatures,"flags":flags,
                           "store":line,"context":lines[max(0,i-5):i+3]}
                stores.append(candidate)
                emit("COMBO_FLAG_STORE_CANDIDATE",candidate)
        emit("COMBO_FIXED_PATHS",{"paths":paths,"candidate_stores":len(stores)})
        save(out,"combo_fixed_paths.json",{"paths":paths,"candidate_stores":stores,
             "runtime_cadence_verified":False})
        # Include relevant upstream virtual update entry points as well:
        # a call through an interface or vtable will not appear as a BL
        # to PreFight.RenderComboModel. Log candidates, not proven cadence.
        upstream=[]
        for address,signatures in methods.items():
            if address not in {0x34e92e8,0x34ec2e4,0x30bd5cc} and not any(c in {"PreFight","FightScene","ViewerFight","GameController"}
                       and re.search(r"\b(?:FixedUpdate|LateUpdate|Update|Render|RenderComboModel)\(",sig)
                       for c,sig in signatures):continue
            row=decode(address)
            if not row:continue
            upstream.append(row)
            emit("COMBO_UPSTREAM_METHOD",{k:row[k] for k in ("address","metadata","size","truncated","calls")})
            for offset in range(0,len(row["instructions"]),48):
                emit("COMBO_UPSTREAM_CODE",{"address":row["address"],"offset":offset,
                     "instructions":row["instructions"][offset:offset+48]})
        emit("COMBO_UPSTREAM_COVERAGE",{"methods":len(upstream),
             "truncated":[row["address"] for row in upstream if row["truncated"]]})
        save(out,"combo_upstream_render.json",{"methods":upstream,"runtime_cadence_verified":False})
        save(out,"combo_render_cadence.json",{"tolerance":tolerance,"callers":render_rows,
             "runtime_cadence_verified":False})
        emit("COMBO_MOVE_TOLERANCE",tolerance)
        emit("COMBO_RENDER_COVERAGE",{"targets":sorted(map(hex,combo_render_targets)),
             "callers":len(render_rows),"truncated":[row["method"]["address"] for row in render_rows if row["method"]["truncated"]]})
        classes={"ActivePerkItem","ActivePerkItemContainer","ActivePerkModel","DCCDOKEMMHL","LCMMHPGEJPF.DCCDOKEMMHL"}
        perk_fields={}
        for m in re.finditer(r"(?m)^[^\n]*\b(?:class|struct)\s+([\w.$<>]+)\b[^\n]*\n\{",dump):
            if m[1] in classes:perk_fields[m[1]]=dump[m.start():dump.find("\n}",m.end())].split("// Methods",1)[0]
        perk_methods=[row for a in starts if any(c in classes for c,_ in methods[a])
                      if (row:=decode(a)) is not None]
        save(out,"perk_methods.json",{"fields":perk_fields,"methods":perk_methods})
        # The full evidence archive is retained, but expose the container and
        # model methods in the audit log as well for direct source comparison.
        # Keep instruction order and raw addresses, including unknown callees.
        container_classes={"ActivePerkItemContainer","ActivePerkModel"}
        container_methods=[row for row in perk_methods if any(c in container_classes for c,_ in row["metadata"])]
        for cls in sorted(container_classes):
            if cls in perk_fields:emit("PERK_CONTAINER_FIELDS",{"class":cls,"fields":perk_fields[cls]})
        for row in container_methods:
            emit("PERK_CONTAINER_METHOD",{k:row[k] for k in ("address","metadata","size","truncated","sha256","calls")})
            for offset in range(0,len(row["instructions"]),48):
                emit("PERK_CONTAINER_CODE",{"address":row["address"],"offset":offset,"instructions":row["instructions"][offset:offset+48]})
        emit("PERK_CONTAINER_COVERAGE",{"classes":sorted(container_classes),
             "method_count":len(container_methods),"truncated":[row["address"] for row in container_methods if row["truncated"]]})
        # Audit 44: AddActivePerkItem reads descriptor +0x40 (Stack).
        # ActivePerkModel.Init reads a vector at static +0x18; new
        # containers read static +0x2c/+0x30 from the same type slot.
        # Resolve the original metadata instead of assuming 60-unit spacing.
        script=json.loads(dump_path.with_name("script.json").read_text(encoding="utf-8-sig"))
        slot_addresses={0x40b7960,0x408bef8,0x40e36a0,0x40e3698,0x40e36c0,
                        0x40b9a38,0x40b9a40}
        def record_address(record):
            value=record.get("Address")
            try:return int(value,0) if isinstance(value,str) else int(value)
            except (TypeError,ValueError):return None
        slot_rows=[]
        for section in ("ScriptMetadata","ScriptMetadataMethod","ScriptString","ScriptMethod"):
            for record in script.get(section,[]):
                if record_address(record) in slot_addresses:
                    slot_rows.append({"section":section,"record":record})
        for row in slot_rows:emit("PERK_DESCRIPTOR_SLOT",row)
        names=set()
        for row in slot_rows:
            if record_address(row["record"])!=0x40b7960:continue
            name=row["record"].get("Name","")
            if isinstance(name,str):
                name=name.split("_TypeInfo",1)[0].split("$",1)[0]
                names.add(re.split(r"[./+]",name)[-1])
        descriptor_classes={"DCCDOKEMMHL","LCMMHPGEJPF.DCCDOKEMMHL"}
        targets=descriptor_classes|{name for name in names if name}
        fields={}
        for match in re.finditer(r"(?m)^[^\n]*\b(?:class|struct)\s+([\w.$<>]+)\b[^\n]*\n\{",dump):
            if match[1] in targets:
                end=dump.find("\n}",match.end())
                if end!=-1:fields[match[1]]=dump[match.start():end].split("// Methods",1)[0]
        for cls,field_text in fields.items():
            emit("PERK_DESCRIPTOR_FIELDS",{"class":cls,"fields":field_text})
        descriptor_methods=[]
        for address in starts:
            if not any(c in descriptor_classes or (c in targets and re.search(r"\.cctor\(|\.ctor\(|\bInit\(",sig))
                       for c,sig in methods[address]):continue
            row=decode(address)
            if not row:continue
            descriptor_methods.append(row)
            emit("PERK_DESCRIPTOR_METHOD",{k:row[k] for k in ("address","metadata","size","truncated","calls")})
            for offset in range(0,len(row["instructions"]),48):
                emit("PERK_DESCRIPTOR_CODE",{"address":row["address"],"offset":offset,"instructions":row["instructions"][offset:offset+48]})
        save(out,"perk_descriptor_source.json",{"slots":slot_rows,"fields":fields,"methods":descriptor_methods,
             "spacing_source_resolved":False,"stack_mapping_verified":False})
        emit("PERK_DESCRIPTOR_COVERAGE",{"slots":len(slot_rows),"classes":sorted(fields),"methods":len(descriptor_methods)})
        # Audit 45: the XML confirms StackShiftX/Y but not the local
        # transform application or the descriptor writer. Expose item methods
        # and callers of descriptor construction, including exact field stores.
        item_methods=[row for row in perk_methods if any(c=="ActivePerkItem" for c,_ in row["metadata"])]
        for row in item_methods:
            emit("PERK_ITEM_METHOD",{k:row[k] for k in ("address","metadata","size","truncated","calls")})
            for offset in range(0,len(row["instructions"]),48):
                emit("PERK_ITEM_CODE",{"address":row["address"],"offset":offset,"instructions":row["instructions"][offset:offset+48]})
        ctor_targets={0x34e7408,0x32740f8,0x3273e30,0x3457fe4,0x3271760,0x3271ee4,0x33a8194,0x34e97a4,0x3458900,0x345902c,0x3532620,0x353262c,0x336c41c,0x336b6c8,0x336bb48,0x336c6dc,0x336cae4}
        life_setters={addr for addr,sigs in methods.items() if any("SetLockLifeUpdate(" in sig for _,sig in sigs)}
        life_targets=life_setters|{0x34f12f8,0x34ef534,0x34f1d44,0x34eb120,0x34f0d0c,0x34f2660,0x34eafe0}
        ctor_targets.update(life_targets)
        caller_hits=collections.defaultdict(list)
        for off,va,size in seg:
            for i,(word,) in enumerate(struct.iter_unpack("<I",memoryview(elf)[off:off+size-size%4])):
                if word>>26 not in (0b000101,0b100101):continue
                pc=va+i*4
                imm=word&0x3ffffff
                if imm&0x2000000:imm-=0x4000000
                target=pc+imm*4
                if target not in ctor_targets:continue
                idx=bisect.bisect_right(starts,pc)-1
                if idx>=0:caller_hits[starts[idx]].append({"pc":hex(pc),"target":hex(target)})
        for addr in starts:
            if not any(c in {"ScreenModel","ViewerFight","PlayerLifeBar","CPPLNBDPBGM"} for c,_ in methods[addr]):continue
            item=decode(addr)
            if not item:continue
            for i,line in enumerate(item["instructions"]):
                if re.search(r"\b(?:strb|sturb|strh|str) .*\[x\d+, #0xa8\]",line):
                    emit("LIFE_LOCK_STORE",{"address":hex(addr),"type":methods[addr][0][0],
                        "code":item["instructions"][max(i-4,0):i+2]})
        for addr in sorted(life_targets|{a for a,refs in caller_hits.items() if any(int(r["target"],16) in life_targets for r in refs)}):
            if addr not in methods:continue
            row=decode(addr)
            if not row:continue
            sites=[int(r["pc"],16) for r in caller_hits.get(addr,[]) if int(r["target"],16) in life_targets]
            emit("LIFE_SWITCH_SOURCE",{"address":hex(addr),"metadata":row["metadata"],"truncated":row["truncated"],
                "instructions":[i for i in row["instructions"] if addr in life_setters or addr in (0x34eb120,0x34f12f8,0x34f1d44) or any(p-80<=int(i.split()[0],16)<=p+8 for p in sites)],
                "calls":[[x["pc"],x["metadata"][0]] for x in row["calls"] if x["metadata"] and addr in life_targets]})
        # Dispatch uses the descriptor list enumerator and a byte jump table.
        # Verify the source instruction sequence before interpreting the table.
        dispatch=decode(0x3271760)
        table=region(0xd0d716,33,code=False)
        checks=["0x32718b0 adrp x20, #0xd0d000","0x32718b4 add x20, x20, #0x716",
                "0x3271918 sub w8, w0, #1","0x327191c cmp w8, #0x20",
                "0x3271924 adr x9, #0x3271934","0x3271928 ldrb w10, [x20, x8]",
                "0x327192c add x9, x9, x10, lsl #2","0x3271940 bl #0x3271ee4"]
        verified=bool(dispatch and table and len(table)==33 and all(x in dispatch["instructions"] for x in checks))
        routes_by_type={i+1:hex(0x3271934+4*b) for i,b in enumerate(table)} if verified else {}
        emit("PERK_DISPATCH_TABLE",{"verified":verified,"targets":routes_by_type,
            "icon_types":[k for k,v in routes_by_type.items() if v=="0x3271934"]})
        # A visible StackCount does not imply a non-empty descriptor Stack.
        # Check both direct handlers, including the second switch (16..33).
        alt=decode(0x32740f8)
        alt_table=region(0xd0d737,18,code=False)
        expected=["0x327420c sub w8, w0, #0x10","0x3274210 cmp w8, #0x11",
                  "0x3274218 adrp x9, #0xd0d000","0x327421c add x9, x9, #0x737",
                  "0x3274220 adr x10, #0x3274230","0x3274224 ldrb w11, [x9, x8]",
                  "0x3274228 add x10, x10, x11, lsl #2","0x3274240 cmp w0, #1",
                  "0x3274244 b.eq #0x3274264","0x3274264 mov w2, #1","0x3274270 bl #0x3271ee4"]
        valid=bool(alt and alt_table and len(alt_table)==18 and all(x in alt["instructions"] for x in expected))
        alternate={16+i:hex(0x3274230+4*b) for i,b in enumerate(alt_table)} if valid else {}
        emit("PERK_ALT_SWITCH",{"verified":valid,"targets":alternate,
             "icon_types":([1]+[k for k,v in alternate.items() if v=="0x3274264"]) if valid else []})
        # Include indirect stores after advancing a descriptor pointer.
        # Limit the scan to a single basic block; report candidates for review.
        def shifted_stores(lines):
            bases={}
            for line in lines:
                pc,op,args=(line.split(" ",2)+[""])[:3]
                if op in ("ret","b","br","cbz","cbnz","tbz","tbnz") or op.startswith("b."):
                    bases.clear();continue
                if op in ("bl","blr"):
                    bases={k:v for k,v in bases.items() if 19<=k<=28}
                    continue
                m=re.fullmatch(r"(x\d+)(?:, x\d+)?, \[x(\d+), #(0x[\da-f]+|\d+)\](!?)",args)
                if m and op in ("str","stur","stp"):
                    reg=int(m[2]); off=int(m[3],0)
                    origin,delta=bases.get(reg,(None,0))
                    if origin and delta+off in ([56,64] if op=="stp" else [64]):
                        yield [origin,line]
                    if m[4]:bases[reg]=(origin or line,delta+off)
                    continue
                m=re.fullmatch(r"x(\d+), x(\d+)(?:, #(0x[\da-f]+|\d+))?",args)
                if m and op in ("mov","add"):
                    origin,delta=bases.get(int(m[2]),(None,0))
                    bases[int(m[1])]=(origin or line,delta+int(m[3] or "0",0))
                elif not op.startswith(("st","cmp","tst")):
                    for dst in args.split(", ")[:2 if op=="ldp" else 1]:
                        if re.fullmatch(r"[wx]\d+",dst):bases.pop(int(dst[1:]),None)
        probes=[]
        for addr in starts:
            if not any(c in {"DDLDDJPDPHJ","LCMMHPGEJPF","NONJPPFLMJJ","ActivePerkItemContainer"} or
                       c in descriptor_classes or "DCCDOKEMMHL" in sig for c,sig in methods[addr]):continue
            row=decode(addr)
            if not row:continue
            is_container=any(c=="ActivePerkItemContainer" for c,_ in methods[addr])
            hits=[]
            for line in row["instructions"]:
                if is_container:
                    if re.search(r"\b(?:ldr|ldur|ldp|str|stp|stur|add)\w* .*x\d+, #0x2[04]\b",line):hits.append(line)
                elif re.search(r"\b(?:str|stur|stp|add)\w* .*x\d+, #0x40\b|\bstp x\d+, x\d+, \[x\d+, #0x38\]",line):
                    hits.append(line)
            indirect=list(shifted_stores(row["instructions"]))
            if indirect:emit("PERK_SHIFTED_STORES",{"address":hex(addr),"pairs":indirect})
            probes.append((row["address"],row["truncated"],hits))
            if hits:emit("PERK_FIELD_PROBE",{"address":row["address"],"class":methods[addr][0][0],"hits":hits})
        emit("PERK_FIELD_COVERAGE",{"methods":len(probes),"truncated":[a for a,t,_ in probes if t]})
        writers=[]
        for address,refs in sorted(caller_hits.items()):
            row=decode(address)
            if not row:continue
            # Exclude ARM64 stack saves and include address materialization
            # used by IL2CPP reference writes (add x0, xN, #0x40; str...).
            stores=[ins for ins in row["instructions"]
                    if re.search(r"\b(?:str|stur|stp)\s.*\[(?:x[0-9]+), #0x40\]!?",ins)
                    or re.search(r"\badd\s+x[0-9]+, x[0-9]+, #0x40\b",ins)]
            entry={"method":row,"refs":refs,"offset_40_store_candidates":stores}
            writers.append(entry)
            emit("PERK_STACK_WRITER_CANDIDATE",{"address":row["address"],"metadata":row["metadata"],
                "refs":refs,"stores":stores,"truncated":row["truncated"]})
            if stores or any(ref["target"] in {"0x34e7408","0x32740f8","0x3273e30","0x3457fe4","0x3271760","0x3271ee4","0x33a8194","0x3458900","0x345902c","0x34e97a4","0x336c41c","0x336b6c8","0x336bb48","0x336c6dc","0x336cae4"} for ref in refs):
                for offset in range(0,len(row["instructions"]),48):
                    emit("PERK_STACK_WRITER_CODE",{"address":row["address"],"offset":offset,"instructions":row["instructions"][offset:offset+48]})
        save(out,"perk_stack_layout_source.json",{"item_methods":item_methods,"descriptor_caller_candidates":writers,
             "stack_mapping_verified":False})
        emit("PERK_STACK_LAYOUT_COVERAGE",{"item_methods":len(item_methods),"caller_candidates":len(writers),
             "store_candidates":sum(bool(row["offset_40_store_candidates"]) for row in writers)})
        # Audit 47: the direct callers of the constructors do not set Stack.
        # Follow the descriptor type through signatures, including callbacks
        # and interface implementations which do not directly call .ctor().
        # Also inspect the original modifier class held at descriptor +0x28.
        descriptor_type="DCCDOKEMMHL"
        modifier_type="LHNAALOCIOA"
        source_fields={}
        for match in re.finditer(r"(?m)^[^\n]*\b(?:class|struct|interface)\s+([\w.$<>]+)\b[^\n]*\n\{",dump):
            if match[1] not in {modifier_type,"LCMMHPGEJPF","NONJPPFLMJJ"}:continue
            end=dump.find("\n}",match.end())
            if end!=-1:
                source_fields[match[1]]=dump[match.start():end].split("// Methods",1)[0]
                emit("PERK_MODIFIER_FIELDS",{"class":match[1],"fields":source_fields[match[1]]})
        routes=[]
        for address in starts:
            signatures=methods[address]
            if not any(descriptor_type in sig or c==modifier_type for c,sig in signatures):continue
            row=decode(address)
            if not row:continue
            candidates=[ins for ins in row["instructions"]
                        if re.search(r"\b(?:str|stur|stp)\s.*\[x[0-9]+, #0x40\]!?",ins)
                        or re.search(r"\badd\s+x[0-9]+, x[0-9]+, #0x40\b",ins)]
            entry={"method":row,"offset_40_candidates":candidates}
            routes.append(entry)
            emit("PERK_MODIFIER_ROUTE",{"address":row["address"],"metadata":row["metadata"],
                  "candidates":candidates,"truncated":row["truncated"]})
            # These are candidates, not proven descriptor stores. Retain the
            # surrounding instructions so the object register can be traced.
            if candidates:
                for offset in range(0,len(row["instructions"]),48):
                    emit("PERK_MODIFIER_CODE",{"address":row["address"],"offset":offset,
                         "instructions":row["instructions"][offset:offset+48]})
        save(out,"perk_modifier_routes.json",{"fields":source_fields,"routes":routes,
             "stack_mapping_verified":False})
        emit("PERK_MODIFIER_COVERAGE",{"classes":sorted(source_fields),"routes":len(routes),
             "candidate_methods":sum(bool(r["offset_40_candidates"]) for r in routes),
             "truncated":[r["method"]["address"] for r in routes if r["method"]["truncated"]]})
        # Rank factor getter, style row parser and dynamically created combo item.
        targets={"POLPNOCDGOH","JJKPCAPGLBN","ComboItem","NHKIKEOOILC"}
        detail=[decode(a) for a in starts if any(c in targets for c,_ in methods[a])]
        fields={}
        for match in re.finditer(r"(?m)^[^\n]*\bclass\s+([\w.$<>]+)\b[^\n]*\n\{",dump):
            if match[1] in targets:
                fields[match[1]]=dump[match.start():dump.find("\n}",match.end())].split("// Methods",1)[0]
        # Resolve the math call through the ELF jump slot.
        imports=[]
        stub=region(0x3e1f1d0,16)
        if stub:
            old_detail=cs.detail;cs.detail=True
            ops=list(cs.disasm(stub,0x3e1f1d0))
            if len(ops)>=2 and ops[0].mnemonic=="adrp" and ops[1].mnemonic=="ldr":
                slot=ops[0].operands[1].imm+ops[1].operands[1].mem.disp
                sh=struct.unpack_from("<Q",elf,40)[0]
                stride,count=struct.unpack_from("<HH",elf,58)
                sections=[struct.unpack_from("<IIQQQQIIQQ",elf,sh+i*stride) for i in range(count)]
                for sec in sections:
                    if sec[1]!=4 or sec[9]!=24:continue
                    for off in range(sec[4],sec[4]+sec[5],24):
                        ptr,info=struct.unpack_from("<QQ",elf,off)
                        if ptr!=slot:continue
                        sym=sections[sec[6]]
                        name=struct.unpack_from("<I",elf,sym[4]+(info>>32)*sym[9])[0]+sections[sym[6]][4]
                        imports.append(elf[name:elf.index(b"\0",name)].decode())
            cs.detail=old_detail
        save(out,"style_combo_methods.json",{"methods":detail,"fields":fields,"math":imports})
        style_classes={"StyleBar","StylePanel","StyleBarStrip"}
        style_methods=[row for row in hud_native if any(c in style_classes for c,sig in row["metadata"])]
        for address in starts:
            if any(c=="StyleBarStrip" for c,sig in methods[address]):
                row=decode(address)
                if row:style_methods.append(row)
        style_fields={k:v for k,v in hud_fields.items() if k in style_classes}
        for match in re.finditer(r"(?m)^[^\n]*\bclass\s+StyleBarStrip\b[^\n]*\n\{",dump):
            end=dump.find("\n}",match.end())
            if end!=-1:style_fields["StyleBarStrip"]=dump[match.start():end+2].split("// Methods",1)[0]
        style_calls=[{"caller":row["address"],"metadata":row["metadata"],"calls":[call for call in row["calls"] if any(c in style_classes for c,sig in call["metadata"])]} for row in hud_native]
        style_calls=[row for row in style_calls if row["calls"]]
        save(out,"style_bar_native.json",{"fields":style_fields,"methods":style_methods,"callers":style_calls,"runtime_verified":False})
        emit("STYLE_BAR_NATIVE",{"methods":len(style_methods),"fields":sorted(style_fields),"callers":len(style_calls),"truncated":[row["address"] for row in style_methods if row["truncated"]]})
        health_methods=[row for row in hud_native if any(c=="PlayerLifeBar" for c,sig in row["metadata"])]
        # Literal loads in PlayerLifeBar::MAAMINLIICH recovered in audit 26.
        # Decode bytes from the original ELF, not from guessed timing values.
        health_literals={}
        for address,fmt,label in ((0xc67618,"<2i","heal_step_counters"),(0xc66e04,"<f","damage_delay_threshold"),(0xc66bf0,"<f","skew_degree_multiplier")):
            raw=region(address,struct.calcsize(fmt),code=False)
            if raw is not None:
                health_literals[label]={"address":hex(address),"raw_hex":raw.hex(),"value":list(struct.unpack(fmt,raw))}
        save(out,"health_bar_literals.json",health_literals)
        emit("HEALTH_BAR_LITERALS",health_literals)
        skew_methods=[decode(a) for a in starts if any(c=="ResolutionImageSkew" for c,sig in methods[a])]
        skew_methods=[row for row in skew_methods if row]
        save(out,"health_bar_skew_native.json",{"methods":skew_methods,"runtime_verified":False})
        emit("HEALTH_BAR_SKEW",{"methods":len(skew_methods),"signatures":[row["metadata"] for row in skew_methods]})
        cadence=decode(0x33c275c) if 0x33c275c in methods else None
        viewer_render=[row for row in hud_native if any(c=="ViewerFight" and "Render" in sig for c,sig in row["metadata"])]
        # Keep virtual dispatch and cadence distinct: the divisor getter alone
        # does not prove how often the controller is called on a device.
        # The divisor getter reads an ObscuredInt at static +0xf0. Find
        # its initialization/writers and the actual ViewerFight call sites.
        clock_methods=[]
        clock_fields=None
        for match in re.finditer(r"(?m)^[^\n]*\bclass\s+NJBJOBKIPLM\b[^\n]*\n\{",dump):
            end=dump.find("\n}",match.end())
            if end!=-1:clock_fields=dump[match.start():end+2].split("// Methods",1)[0]
        for address in starts:
            if not any(c=="NJBJOBKIPLM" for c,sig in methods[address]):continue
            row=decode(address)
            if row is None:continue
            hits=[i for i in row["instructions"] if re.search(r"#0xf0\]|#0xf0\b|#0xf8\]",i)]
            if hits or any(".cctor(" in sig for c,sig in row["metadata"]):
                clock_methods.append({"method":row,"offset_hits":hits})
        screen_render=decode(0x336bce8) if 0x336bce8 in methods else None
        clock_targets={0x315b6ec,0x33c275c,0x336bce8,0x33c4a68,0x31e34f0,0x34eeeac}
        notice_targets={0x333bfcc,0x333c3b8,0x333c438,0x333c4b4,0x315cc0c}
        # ActivePerkItem setters are often inlined. Keep direct caller
        # evidence and distinguish stack/pulse updates from plain additions.
        notice_targets.update({0x3532de0,0x3532620,0x3533384,0x2fe2e80,0x2fe32a0})
        notice_targets.update({0x336b6c8,0x336bb48,0x336c6dc,0x336cae4})
        notice_targets.update(a for a in starts if any(c=="ViewerFight" and re.search("Shock|Critical|FirstStrike|HeadStrike",sig) for c,sig in methods[a]))
        notice_refs=[]
        clock_refs=[]
        life_targets={0x34f2660,0x315bb40,0x336c914,0x34f0d0c,0x34e7408,0x34eb120}
        life_refs=[]
        # The initializer reads +0x22c as layer count, +0x21c as maximum.
        # Trace the actor setters and the attack eligibility setter rather
        # than inferring boss metadata from XML names.
        health_input_targets={0x316dddc,0x3171010,0x339cb78}
        health_input_refs=[]
        # Setters have no direct callers in audit 70; find inlined ADD
        # of actor metadata offsets followed by an integer pair store.
        # These are candidates, not verified actor-object provenance.
        health_inline_refs=[]
        for off,va,size in seg:
            for i,(word,) in enumerate(struct.iter_unpack("<I",memoryview(elf)[off:off+size-size%4])):
                if word&0xffc00000==0x91000000 and (word>>10)&0xfff in (0x21c,0x22c):
                    reg=word&31
                    for j in range(1,9):
                        if (i+j)*4+4>size:break
                        store=struct.unpack_from("<I",elf,off+(i+j)*4)[0]
                        # STP Xn,Xm,[Xreg,#imm], signed offset form.
                        if store&0xffc00000==0xa9000000 and (store>>5)&31==reg:
                            pc=va+i*4
                            idx=bisect.bisect_right(starts,pc)-1
                            if idx>=0:health_inline_refs.append((starts[idx],pc,va+(i+j)*4,(word>>10)&0xfff))
                            break
                if word>>26 not in (0b000101,0b100101):continue
                pc=va+i*4
                imm=word&0x3ffffff
                if imm&0x2000000:imm-=0x4000000
                target=pc+imm*4
                if target in notice_targets:
                    idx=bisect.bisect_right(starts,pc)-1
                    if idx>=0:notice_refs.append((starts[idx],pc,target))
                if target in life_targets:
                    idx=bisect.bisect_right(starts,pc)-1
                    if idx>=0:life_refs.append((starts[idx],pc,target))
                if target in health_input_targets:
                    idx=bisect.bisect_right(starts,pc)-1
                    if idx>=0:health_input_refs.append((starts[idx],pc,target))
                if target not in clock_targets:continue
                idx=bisect.bisect_right(starts,pc)-1
                caller=starts[idx] if idx>=0 else None
                clock_refs.append({"pc":hex(pc),"target":hex(target),"caller":hex(caller) if caller is not None else None,"metadata":methods.get(caller,[])})
        save(out,"notice_sources.json",{"refs":notice_refs,"methods":[decode(a) for a in sorted({r[0] for r in notice_refs})]})
        callers=[]
        for caller in sorted({int(x["caller"],16) for x in clock_refs if x["caller"] and int(x["target"],16) in {0x315b6ec,0x33c4a68,0x31e34f0,0x34eeeac}}):
            row=decode(caller)
            if row:callers.append(row)
        clock_sites=[x for x in clock_refs if x["target"] in {"0x33c4a68","0x31e34f0","0x34eeeac"}]
        # Capture the instructions feeding the setter and the parent render
        # call, with full method evidence retained in the report.
        for site in clock_sites:
            pc=int(site["pc"],16)
            caller=next((x for x in callers if x["address"]==site["caller"]),None)
            if caller:
                site["window"]=[i for i in caller["instructions"] if pc-64<=int(i.split()[0],16)<=pc+16]
        emit("HEALTH_BAR_CLOCK_CALL_SITES",clock_sites)
        for addr in (0x34e7408,0x33c4a68,0x315b6ec,0x336bce8,0x31e34f0):
            if addr not in methods:continue
            row=decode(addr)
            if row:
                emit("HUD_CLOCK_PATH",{"address":hex(addr),"metadata":row["metadata"],
                    "calls":[[x["pc"],x["target"]] for x in row["calls"] if x["metadata"]],
                    "code":row["instructions"][:64] if addr in (0x34e7408,0x33c4a68) else []})
        # 0x33c7820..0x33c7834 initializes CBLNLGPKBKA and
        # NAKEMEFNEJC together from the actual original ELF literal.
        clock_raw=region(0xc67218,8,code=False)
        clock_defaults=None if clock_raw is None else {"address":"0xc67218","raw_hex":clock_raw.hex(),"static_0x2a4_0x2a8":list(struct.unpack("<2i",clock_raw))}
        save(out,"health_bar_clock_defaults.json",clock_defaults)
        emit("HEALTH_BAR_CLOCK_DEFAULTS",clock_defaults)
        # Native level calculation calls a libm-style remainder helper.
        # Record the exact target bytes for independent symbol resolution.
        level_helper=region(0x3e1f120,16)
        emit("HEALTH_BAR_LEVEL_HELPER",{"address":"0x3e1f120","raw_hex":level_helper.hex() if level_helper else None})
        # Resolve the level helper through the AArch64 PLT and DT_JMPREL.
        def level_symbol():
            if not level_helper or len(level_helper)!=16:return None
            page,load,_,_=struct.unpack("<4I",level_helper)
            if page&0x9f00001f!=0x90000010 or load&0xffc003ff!=0xf9400211:return None
            imm=((page>>29)&3)|(((page>>5)&0x7ffff)<<2)
            if imm&0x100000:imm-=0x200000
            got=(0x3e1f120&~4095)+imm*4096+((load>>10)&4095)*8
            tags={}
            for i in range(ct):
                kind,_,off,_,_,size,_,_=struct.unpack_from("<IIQQQQQQ",elf,ph+i*es)
                if kind!=2:continue
                for pos in range(off,off+size,16):
                    tag,value=struct.unpack_from("<QQ",elf,pos)
                    if not tag:break
                    tags[tag]=value
            if not all(t in tags for t in (2,5,6,23)):return None
            rel=region(tags[23],tags[2],False)
            if not rel or len(rel)%24:return None
            for slot,info,_ in struct.iter_unpack("<QQq",rel):
                if slot!=got:continue
                symbol=region(tags[6]+(info>>32)*tags.get(11,24),4,False)
                if symbol:
                    name=region(tags[5]+int.from_bytes(symbol,"little"),64,False)
                    if name:return name.split(b"\0",1)[0].decode("ascii","replace")
        emit("LIFE_LEVEL_SYMBOL",{"name":level_symbol()})
        emit("LIFE_LOCK_FIELDS",[x.strip() for x in dump.splitlines() if "locklife" in x.lower()][:30])
        for method in health_methods:
            if int(method["address"],16) in (0x300496c,0x30052a0,0x3005350,0x3004b54,0x30055e4,0x300551c):
                emit("LIFE_METHOD_CODE",{"address":method["address"],"instructions":method["instructions"],
                    "calls":[c for c in method["calls"] if c["metadata"]]})
        for addr in starts:
            if not any(c=="CPPLNBDPBGM" for c,_ in methods[addr]):continue
            method=decode(addr)
            if not method:continue
            lines=method["instructions"]
            for i,line in enumerate(lines):
                if re.search(r"\b(?:strb|strh|str|stur|sturb|sturh) .*?\[x\d+, #0x14[189]\]",line):
                    emit("LIFE_MODE_WRITE",{"address":hex(addr),"site":line,"context":lines[max(0,i-5):i+2]})
        # Resolve the battle object at +0x30, then its +0x18 discriminator.
        def life_field(owner,offset):
            # A word boundary also matches CPPLNBDPBGM.<iterator>.
            # Only accept a complete type identifier, never a nested prefix.
            matches=re.finditer(r"(?m)^[^\n]*\b(?:class|struct)\s+"+re.escape(owner)+r"(?=[ \t:]|\n)[^\n]*\n\{",dump)
            for m in matches:
                body=dump[m.start():dump.find("\n}",m.end())].split("// Methods",1)[0]
                line=next((x for x in body.splitlines() if re.search(r"//\s*"+hex(offset)+r"\b",x,re.I)),None)
                if line:
                    emit("LIFE_OWNER_FIELD",{"owner":owner,"field":line.strip()})
                    return line.split(";")[0].split()[-2]
            emit("LIFE_FIELD_UNRESOLVED",{"owner":owner,"offset":hex(offset)})
            return None
        owner=life_field("CPPLNBDPBGM",0x30)
        discriminator=life_field(owner,0x18) if owner else None
        if discriminator:
            matches=re.finditer(r"(?m)^[^\n]*\benum\s+"+re.escape(discriminator)+r"(?=[ \t:]|\n)[^\n]*\n\{",dump)
            for m in matches:
                emit("LIFE_KIND_ENUM",dump[m.start():dump.find("\n}",m.end())][:3000])
        life_field("CPPLNBDPBGM",0x70)
        for offset in (0x21c,0x22c):life_field("EFPINIIBPLJ",offset)
        # Keep the complete guard and each call-site argument window.
        life_routes=[]
        for addr in sorted(life_targets|{a for a,_,_ in life_refs}):
            if addr not in methods:continue
            row=decode(addr)
            if not row:continue
            refs=[{"pc":hex(pc),"target":hex(target),
                "window":[line for line in row["instructions"] if pc-48<=int(line.split()[0],16)<=pc+12]}
                for a,pc,target in life_refs if a==addr]
            life_routes.append({"method":row,"refs":refs})
            emit("LIFE_ROUTE",{"address":hex(addr),"metadata":row["metadata"],"refs":refs})
            if addr in life_targets:
                for offset in range(0,len(row["instructions"]),48):
                    emit("LIFE_ROUTE_CODE",{"address":hex(addr),"offset":offset,
                        "instructions":row["instructions"][offset:offset+48]})
        # Resolve the original hit prediction and move-kind predicates before
        # connecting deferred mode to the Rust hit event. Preserve unknown
        # type/member names rather than assuming a perk or animation category.
        pending_callees=[]
        for addr in (0x339aca8,0x2d0db3c,0x3397e00,0x30d8de4,0x33a03a4,
                     0x339cb78,0x34f54e8,0x34eeeac,0x34ef500,0x34eaf60):
            row=decode(addr) if addr in methods else None
            if row:
                pending_callees.append(row)
                emit("LIFE_PENDING_CALLEE",{"address":hex(addr),"metadata":row["metadata"],
                    "calls":[c for c in row["calls"] if c["metadata"]]})
                for offset in range(0,len(row["instructions"]),48):
                    emit("LIFE_PENDING_CODE",{"address":hex(addr),"offset":offset,
                        "instructions":row["instructions"][offset:offset+48]})
            else:
                emit("LIFE_PENDING_CALLEE_UNRESOLVED",{"address":hex(addr)})
        for offset in (0x58,0x141,0x144,0x148,0x149,0x150):
            life_field("CPPLNBDPBGM",offset)
        for offset in (0x10,0x18,0x20):
            life_field("HPDIKFPFIEI.JPBPBNDDGKJ",offset)
        # Resolve timeout literal, static config field, move enum, controller
        # gates and actual actor metadata writers together in one source run.
        timeout_raw=region(0xc66e7c,4,code=False)
        emit("LIFE_TIMEOUT_STEP",{"address":"0xc66e7c","raw":timeout_raw.hex() if timeout_raw else None,
            "value":struct.unpack("<f",timeout_raw)[0] if timeout_raw else None})
        for owner,offsets in (("GNCICMKMPFD",(0x20,)),("HPDIKFPFIEI",(0x270,0x290,0x308)),
                              ("IADCIOMJMEI",(0x68,)),("EFPINIIBPLJ",(0x208,0x21c,0x22c))):
            for offset in offsets:life_field(owner,offset)
        for match in re.finditer(r"(?m)^[^\n]*\benum\s+MHGFFEDNJDM\.FJLONGLCHAM(?=[ \t:]|\n)[^\n]*\n\{",dump):
            emit("LIFE_MOVE_KIND_ENUM",dump[match.start():dump.find("\n}",match.end())][:5000])
        for owner in ("CPPLNBDPBGM.LKLACDJKBJD","PlayerLifeBar"):
            for addr in starts:
                if not any(c==owner for c,_ in methods[addr]):continue
                row=decode(addr)
                if not row:continue
                if owner=="PlayerLifeBar" and addr not in (0x3004d10,0x3005498):continue
                emit("LIFE_LAYER_OR_COROUTINE",{"address":hex(addr),"metadata":row["metadata"],
                    "calls":[c for c in row["calls"] if c["metadata"]]})
                for offset in range(0,len(row["instructions"]),48):
                    emit("LIFE_LAYER_OR_COROUTINE_CODE",{"address":hex(addr),"offset":offset,
                        "instructions":row["instructions"][offset:offset+48]})
        for addr in starts:
            if not any(c in ("EFPINIIBPLJ","NJBJOBKIPLM") for c,_ in methods[addr]):continue
            row=decode(addr)
            if not row:continue
            offsets="(?:21c|22c)" if any(c=="EFPINIIBPLJ" for c,_ in methods[addr]) else "(?:15c|170|184)"
            hits=[i for i,line in enumerate(row["instructions"]) if re.search(r"#0x"+offsets+r"\b",line)]
            if hits:
                emit("LIFE_METADATA_ACCESS",{"address":hex(addr),"metadata":row["metadata"],
                    "windows":[row["instructions"][max(0,i-24):i+9] for i in hits]})
        input_routes=[]
        for addr in sorted({a for a,_,_ in health_input_refs}):
            row=decode(addr)
            if not row:continue
            refs=[{"pc":hex(pc),"target":hex(target),
                "window":[line for line in row["instructions"] if pc-96<=int(line.split()[0],16)<=pc+20]}
                for a,pc,target in health_input_refs if a==addr]
            input_routes.append({"method":row,"refs":refs})
            emit("LIFE_INPUT_WRITER",{"address":hex(addr),"metadata":row["metadata"],"refs":refs})
        inline_routes=[]
        for addr in sorted({a for a,_,_,_ in health_inline_refs}):
            row=decode(addr)
            if not row:continue
            refs=[{"pc":hex(pc),"store":hex(store),"offset":hex(offset),
                "window":[line for line in row["instructions"] if pc-64<=int(line.split()[0],16)<=store+16]}
                for a,pc,store,offset in health_inline_refs if a==addr]
            inline_routes.append({"method":row,"refs":refs})
            emit("LIFE_INLINE_INPUT_WRITER",{"address":hex(addr),"metadata":row["metadata"],"refs":refs})
        # Audit 71 isolated actual actor metadata assignments in the
        # battle constructor and a loader. The constructor exceeds decode's
        # 8192-byte cap, so capture its exact bounded tail separately.
        # Resolve the battle object, the source config and the divisor.
        # 0x30ae10c writes the flag into GCLPFGGMKCI+0x198,
        # not directly into the scene MonoBehaviour.
        life_field("PreFight",0x24)
        for owner,offsets in (("GCLPFGGMKCI",(0x198,0x128)),("LNLMKKDPHAO",(0x1c,0x20)),
                              ("DNCGJIDCJOJ",(0x20,)),("EFPINIIBPLJ",(0x23c,))):
            for offset in offsets:life_field(owner,offset)
        for addr in (0x3135790,0x33c045c,0x334c900,0x3168b04,0x334c534):
            if addr not in methods:continue
            row=decode(addr)
            if not row:continue
            emit("LIFE_INIT_PRODUCER",{"address":hex(addr),"metadata":row["metadata"],"calls":row["calls"]})
            for offset in range(0,len(row["instructions"]),48):
                emit("LIFE_INIT_PRODUCER_CODE",{"address":hex(addr),"offset":offset,
                    "instructions":row["instructions"][offset:offset+48]})
        metadata_windows=[]
        for addr,size in ((0x34e6268,0x98),(0x30ae10c,0x170)):
            raw=region(addr,size)
            if raw:
                instructions=list(cs.disasm(raw,addr))
                row={"address":hex(addr),"sha256":sha(raw),"instructions":[
                    f"{x.address:#x} {x.mnemonic} {x.op_str}" for x in instructions],
                    "calls":[{"pc":hex(x.address),"target":x.op_str[1:],
                        "metadata":methods.get(int(x.op_str[1:],16),[])}
                        for x in instructions if x.mnemonic in ("b","bl") and x.op_str.startswith("#0x")]}
                metadata_windows.append(row)
                emit("LIFE_METADATA_TAIL",row)
        save(out,"health_input_writers.json",{"routes":input_routes,"inline_candidates":inline_routes,
            "metadata_windows":metadata_windows,"runtime_verified":False})
        # The pending-hit exclusion compares a move string to a metadata
        # slot. Resolve only exact companion-dump addresses; no name guess.
        script_json=dump_path.with_name("script.json")
        if script_json.is_file():
            records=json.loads(script_json.read_text(encoding="utf-8")).get("ScriptString",[])
            for record in records:
                address=record.get("Address")
                try:address=int(address,0) if isinstance(address,str) else int(address)
                except (TypeError,ValueError):continue
                if address==0x40e1a78:
                    emit("LIFE_EXCLUDED_MOVE_STRING",record)
        save(out,"health_pending_callees.json",{"methods":pending_callees,"runtime_verified":False})
        save(out,"health_life_routes.json",{"routes":life_routes,"runtime_verified":False})
        # Exact actor HP storage used by PlayerLifeBar. Retain the class
        # metadata, not a guessed mapping to Rust normalized HP.
        for match in re.finditer(r"(?m)^[^\n]*\bclass\s+EFPINIIBPLJ\b[^\n]*\n\{",dump):
            end=dump.find("\n}",match.end())
            if end!=-1:
                fields=dump[match.start():end+2].split("// Methods",1)[0]
                save(out,"health_bar_actor_fields.json",{"fields":fields,"offsets":["0x208","0x21c","0x22c"]})
                emit("HEALTH_BAR_ACTOR_FIELDS",[line.strip() for line in fields.splitlines() if re.search(r"// 0x(?:208|21C|22C)\b",line,re.I)])
        save(out,"health_bar_clock_provenance.json",{"fields":clock_fields,"clock_methods":clock_methods,"screen_render":screen_render,"direct_refs":clock_refs,"viewer_callers":callers,"runtime_verified":False})
        emit("HEALTH_BAR_CLOCK_PROVENANCE",{"field_metadata":clock_fields,"candidate_writers":[{"address":x["method"]["address"],"metadata":x["method"]["metadata"],"offset_hits":x["offset_hits"]} for x in clock_methods],"viewer_refs":[x for x in clock_refs if x["target"]=="0x315b6ec"],"screen_render_calls":screen_render["calls"] if screen_render else []})
        save(out,"health_bar_render_cadence.json",{"divisor_getter":cadence,"viewer_render_methods":viewer_render,"runtime_verified":False})
        emit("HEALTH_BAR_CADENCE",{"divisor_getter":cadence,"viewer_render_methods":[{"address":row["address"],"metadata":row["metadata"]} for row in viewer_render]})
        save(out,"health_bar_native.json",{"fields":hud_fields.get("PlayerLifeBar"),"methods":health_methods,"runtime_verified":False})
        emit("HEALTH_BAR_NATIVE_RESULT",{"methods":len(health_methods),
            "signatures":[{"address":row["address"],"metadata":row["metadata"],"truncated":row["truncated"]} for row in health_methods]})
    if vs_only:
        wide=[]
        for a in starts:
            if not any(c=="WideScreenController" for c,sig in methods[a]):continue
            row=decode(a)
            if row:
                wide.append(row);emit("WIDE_SCREEN_NATIVE",row)
        save(out,"wide_screen_native.json",{"methods":wide,"runtime_verified":False})
        emit("WIDE_SCREEN_RESULT",{"methods":len(wide)})
    if vs_only:
        # The battle controller stores PreFight at +0x198 (audit 19).
        # Find writers to that field, not more readers of InitPreFight.
        field_writers=[]
        for a in starts:
            if not any(c=="CPPLNBDPBGM" for c,sig in methods[a]):continue
            row=decode(a)
            if not row:continue
            hits=[i for i in row["instructions"] if re.search(r"\b(?:str|stur|stp) x\d+, \[x\d+, #0x198\]|\badd x\d+, x\d+, #0x198",i)]
            if hits:
                row["field_hits"]=hits
                field_writers.append(row)
                emit("PREFIGHT_FIELD_WRITER",row)
        save(out,"prefight_field_writers.json",{"field":"0x198","methods":field_writers,"limitation":"Field-offset matches require register provenance; not all stores are necessarily PreFight."})
        emit("PREFIGHT_FIELD_WRITER_RESULT",{"methods":len(field_writers)})
    if vs_only:
        # Exact high-quality single-Sprite path calls the generic resource
        # loader at 0x3098274, with name normalization bypassed.
        roots=(0x3098274,0x332b32c,0x332b8a4,0x315d24c,0x315d704)
        # 0x3098274 is a generic method instance absent from dump.cs.
        # Resolve its identity from the companion Il2CppDumper script.json.
        script_json=dump_path.with_name("script.json")
        generic_matches=[]
        if script_json.is_file():
            for record in json.loads(script_json.read_text(encoding="utf-8")).get("ScriptMethod",[]):
                address=record.get("Address")
                try:address=int(address,0) if isinstance(address,str) else int(address)
                except (TypeError,ValueError):continue
                if address in roots:
                    generic_matches.append(record)
        emit("VS_RESOURCE_GENERIC_METADATA",generic_matches)
        loaded=[]
        for address in roots:
            if address in methods:
                row=decode(address)
                if row:
                    loaded.append(row)
                    emit("VS_RESOURCE_LOADER",row)
        if 0x3098274 not in methods:
            a=0x3098274
            i=bisect.bisect_right(starts,a)
            # Bound this evidence window; it is not a verified method size.
            size=min(0x4c,starts[i]-a) if i<len(starts) else 0x4c
            size-=size%4
            raw=region(a,size)
            if raw:
                instructions=list(cs.disasm(raw,a))
                row={"address":hex(a),"size":size,"bounded_window":True,"sha256":sha(raw),
                     "metadata":[r for r in generic_matches if str(r.get("Address"))==str(a)],
                     "instructions":[f"{x.address:#x} {x.mnemonic} {x.op_str}" for x in instructions],
                     "calls":[{"pc":hex(x.address),"target":x.op_str[1:],"metadata":methods.get(int(x.op_str[1:],16),[])} for x in instructions if x.mnemonic in ("b","bl") and x.op_str.startswith("#0x")]}
                loaded.append(row)
                emit("VS_RESOURCE_GENERIC_WINDOW",row)
        save(out,"vs_resource_loader.json",{"methods":loaded,"generic_metadata":generic_matches,"limitations":["Bundle order must be resolved from actual resource registration, not texture size.","Generic raw window is not a verified function boundary."]})
    if vs_only:
        # The 0x3098274 wrapper returns a custom-loader result if non-null,
        # otherwise tail-calls the original fallback at 0x1f208c8.
        # Keep distinct bounded windows rather than conflating adjacent methods.
        windows=[]
        for addr,limit in ((0x3098154,0x120),(0x1f208c8,0xc4),(0x1ec9f3c,0x100)):
            raw=region(addr,limit)
            if raw is None:continue
            ins=list(cs.disasm(raw,addr))
            row={"address":hex(addr),"bounded_window":True,"size":limit,"sha256":sha(raw),
                 "instructions":[f"{x.address:#x} {x.mnemonic} {x.op_str}" for x in ins],
                 "calls":[{"pc":hex(x.address),"target":x.op_str[1:],"metadata":methods.get(int(x.op_str[1:],16),[])} for x in ins if x.mnemonic in ("b","bl") and x.op_str.startswith("#0x")]}
            windows.append(row);emit("VS_LOADER_AND_COMPONENT_WINDOWS",row)
        save(out,"vs_loader_and_component_windows.json",{"windows":windows,"limitations":["Raw bounded windows do not prove generic method identity or runtime resource registration."]})
    # CreateFight and CreateRound both set SpriteName on ScreenFight+0x68
    # then invoke the same virtual slot. The original sprite-dependent
    # sizing and inscription event subscribers need independent evidence.
    if vs_only:
        exact_ui=[a for a in starts if any(c=="ResolutionImage" or (c=="Image" and re.search(r"set_sprite\(|SetNativeSize\(|get_preferredWidth\(|get_preferredHeight\(|get_pixelsPerUnit\(",sig)) or (c=="CanvasScaler" and re.search(r"Handle|SetReferencePixelsPerUnit|OnEnable|\.ctor\(",sig)) for c,sig in methods[a])]
        ui_rows=[r for a in exact_ui if (r:=decode(a))]
        for row in ui_rows:
            emit("FIGHT_RESOLUTION_IMAGE",row)
        save(out,"fight_resolution_image.json",{"methods":ui_rows,"shared_image_field":"0x68",
            "sprite_name_field":"0x118","virtual_refresh_slot":"0x408",
            "limitations":["Virtual dispatch target must be resolved from type metadata or method implementation; do not assume ROUND dimensions are FIGHT dimensions."]})
        # The original start/end handlers dispatch a stage value to the
        # shared event at this address. Record bounded raw instructions
        # even if metadata does not name this generic method.
        # Direct BL cross-references to the verified inscription methods:
        # recover the actual stage caller instead of guessing that snd_gong
        # is played by the UI. Decode only matching callers.
        targets={0x3163930,0x31e4a0c,0x2a75580,0x31e2908,0x34e4f38,0x33c4fe0,0x31e28e4}
        xrefs=[]
        owners=set()
        for off,va,size in seg:
            for i,(word,) in enumerate(struct.iter_unpack("<I",memoryview(elf)[off:off+size-size%4])):
                if word>>26 not in (0b100101,0b000101):continue
                pc=va+i*4
                delta=word&0x3ffffff
                if delta&0x2000000:delta-=0x4000000
                target=pc+delta*4
                if target not in targets:continue
                j=bisect.bisect_right(starts,pc)-1
                owner=starts[j] if j>=0 else None
                row={"pc":hex(pc),"branch":"bl" if word>>26==0b100101 else "b","target":hex(target),"owner":hex(owner) if owner else None,"metadata":methods.get(owner,[])}
                xrefs.append(row)
                if owner is not None and pc-owner<8192:owners.add(owner)
        caller_rows=[r for a in sorted(owners) if (r:=decode(a))]
        for row in xrefs:emit("FIGHT_EVENT_XREF",row)
        for row in caller_rows:emit("FIGHT_EVENT_CALLER",row)
        save(out,"fight_event_callers.json",{"xrefs":xrefs,"callers":caller_rows,"limitations":["Direct B/BL only; the generic UnityEvent dispatch is shared with unrelated UI and is not evidence of sound playback."]})
        # OnStartScreen and OnStopScreen are serialized UnityEvents. The
        # shared dispatcher also appears in shop UI, so do not equate it
        # with audio. Record enum and typed subscriber/registration methods.
        blocks=[]
        for m in re.finditer(r"(?m)^[^\n]*\b(?:enum|class)\s+(?:JLOBCNMNEAB|Ease)\b[^\n]*\n\{",dump):
            blocks.append(dump[m.start():dump.index("\n}",m.end())+2])
        for block in blocks:emit("FIGHT_EVENT_ENUM",block)
        subscriber_addrs=[a for a in starts if any("JLOBCNMNEAB" in sig and c not in {"ScreenFight","ScreenFight.GBNINPOLBLM"} for c,sig in methods[a])]
        subscribers=[r for a in subscriber_addrs if (r:=decode(a))]
        for row in subscribers:emit("FIGHT_EVENT_TYPED_SUBSCRIBER",row)
        save(out,"fight_event_subscribers.json",{"enum":blocks,"methods":subscribers,"limitations":["A typed parameter alone does not establish registration or audio playback."]})
        # Audit 11: TYPE_INFO_FIGHT=5 reaches POJKDIODJLA from the
        # typed stage-stop subscriber. Follow named calls within the
        # battle controller and original audio services, keeping each
        # edge and exact native instructions. This is not a sound binding.
        stage_roots=(0x34f231c,0x34ec7f4,0x34e9ed4,0x34f1664,0x34f2178)
        stage_seen=set(); stage_rows=[]; pending=collections.deque((a,0) for a in stage_roots)
        audio_pattern=re.compile(r"audio|sound|music|gong|playclip|playsfx|playeffect",re.I)
        while pending and len(stage_seen)<120:
            address,depth=pending.popleft()
            if address in stage_seen:continue
            stage_seen.add(address)
            row=decode(address)
            if not row:continue
            row["depth"]=depth
            stage_rows.append(row);emit("FIGHT_STAGE_CHAIN",row)
            if depth>=3:continue
            for call in row["calls"]:
                target=int(call["target"],16)
                if any(c=="CPPLNBDPBGM" or c in {"PreFight","StartBattleCommand","IntroModule"} or audio_pattern.search(c+" "+sig) for c,sig in call["metadata"]):
                    pending.append((target,depth+1))
        audio_methods=[{"address":hex(a),"metadata":methods[a]} for a in starts if any(audio_pattern.search(c+" "+sig) and re.search(r"gong|startbattle|fightstart|startfight|roundstart|startround|playsound",c+" "+sig,re.I) for c,sig in methods[a])]
        for row in audio_methods:emit("FIGHT_AUDIO_METHOD",row)
        save(out,"fight_stage_chain.json",{"roots":[hex(a) for a in stage_roots],"rows":stage_rows,"audio_methods":audio_methods,
            "remaining_queue":len(pending),"limitations":["Named call graph depth three; indirect or obfuscated audio calls and string arguments require separate confirmation."]})
        # Resolve the original managed string literal slots using the
        # Il2CppDumper export, then scan executable ARM64 segments for
        # ADRP+LDR/ADD address references. This finds obfuscated callers
        # without requiring their method names to contain "sound".
        script_path=dump_path.with_name("script.json")
        script=json.loads(script_path.read_text(encoding="utf-8-sig"))
        literals={}
        for item in script.get("ScriptString",[]):
            value=item.get("Value","")
            if not isinstance(value,str) or not re.search(r"(^|[/_.])(?:snd_)?gong(?:$|[./_])|^snd_(?:fight|round|battle_start|start_battle)$",value,re.I):continue
            addr=item.get("Address")
            if isinstance(addr,str):addr=int(addr,0)
            if isinstance(addr,int):
                literals[addr]=value
                emit("FIGHT_AUDIO_LITERAL",{"address":hex(addr),"value":value})
        pages={a&~0xfff for a in literals}
        string_refs=[];ref_owners=set()
        if pages:
            for off,va,size in seg:
                view=memoryview(elf)[off:off+size-size%4]
                for i,(word,) in enumerate(struct.iter_unpack("<I",view)):
                    if word&0x9f000000!=0x90000000:continue # ADRP
                    pc=va+i*4
                    imm=((word>>5)&0x7ffff)<<2 | ((word>>29)&3)
                    if imm&(1<<20):imm-=1<<21
                    page=(pc&~0xfff)+(imm<<12)
                    if page not in pages:continue
                    reg=word&31
                    # A bounded nearby-use window. Restrict to exact
                    # 64-bit unsigned LDR or immediate ADD with the
                    # ADRP register as base, not general data flow.
                    for j in range(i+1,min(i+9,len(view)//4)):
                        w=struct.unpack_from("<I",view,j*4)[0]
                        if (w>>5)&31!=reg:continue
                        if w&0xffc00000==0xf9400000:
                            dest=page+((w>>10)&0xfff)*8;kind="adrp_ldr"
                        elif w&0xffc00000==0x91000000:
                            dest=page+(((w>>10)&0xfff)<<(12 if w&(1<<22) else 0));kind="adrp_add"
                        else:continue
                        if dest not in literals:continue
                        use_pc=va+j*4
                        idx=bisect.bisect_right(starts,use_pc)-1
                        owner=starts[idx] if idx>=0 else None
                        if owner is not None and owner<=pc and use_pc-owner<8192:
                            ref_owners.add(owner)
                        row={"adrp_pc":hex(pc),"use_pc":hex(use_pc),"kind":kind,
                             "slot":hex(dest),"value":literals[dest],"owner":hex(owner) if owner else None,"metadata":methods.get(owner,[])}
                        string_refs.append(row);emit("FIGHT_AUDIO_LITERAL_REF",row)
        ref_rows=[r for a in sorted(ref_owners) if (r:=decode(a))]
        for row in ref_rows:emit("FIGHT_AUDIO_LITERAL_CALLER",row)
        save(out,"fight_audio_literal_refs.json",{"literals":{hex(a):v for a,v in literals.items()},"references":string_refs,"callers":ref_rows,
            "limitations":["Nearby ADRP use is a candidate reference, not a fully validated register dataflow or playback call.","Indirect resource keys may not have a managed literal."]})
        emit("FIGHT_AUDIO_LITERAL_RESULT",{"literals":len(literals),"refs":len(string_refs),"callers":len(ref_rows)})
        callback=0x2a75580
        raw=region(callback,0x250)
        emit("FIGHT_INSCRIPTION_EVENT",{"address":hex(callback),"metadata":methods.get(callback,[]),
            "instructions":[f"{x.address:#x} {x.mnemonic} {x.op_str}" for x in cs.disasm(raw,callback)] if raw else [],
            "scope":"bounded instruction sample; not an established method boundary"})
        emit("FIGHT_SPRITE_METADATA_SLOTS",{"fight":"0x40c5410","round":"0x40c5428",
            "raw":{hex(a):region(a,8,code=False).hex() if region(a,8,code=False) else None for a in (0x40c5410,0x40c5428)},
            "scope":"raw slots, not resolved strings"})
    primary=[r for a in seeds if (r:=decode(a))]
    seedset=set(seeds)
    targets=collections.Counter(int(c["target"],16) for row in primary for c in row["calls"] if c["metadata"] and int(c["target"],16) not in seedset)
    # Bound the first pass; remaining addresses stay in the exact call graph.
    selected=[a for a,_ in targets.most_common(160)]
    secondary=[r for a in selected if (r:=decode(a))]
    save(out,"native_entry.json",{"elf_sha256":sha(elf),"dump_sha256":sha(dump_path.read_bytes()),"primary":primary,"one_hop":secondary,"unexpanded_targets":len(targets)-len(selected)})
    emit("NATIVE",{"primary":len(primary),"one_hop":len(secondary),"unexpanded_targets":len(targets)-len(selected),"elf_sha256":sha(elf)})
    for row in primary:
        emit("METHOD",{"address":row["address"],"metadata":row["metadata"],"size":row["size"],"calls":len(row["calls"])})
        if vs_only:
            emit("ROUND_NATIVE" if any(round_seed(c,sig) for c,sig in row["metadata"]) else "VS_NATIVE",row)
    if vs_only:
        round_targets={int(c["target"],16) for row in primary if any(round_seed(k,sig) for k,sig in row["metadata"]) for c in row["calls"] if c["metadata"]}
        for row in secondary:
            if int(row["address"],16) in round_targets:
                emit("ROUND_CALLEE",row)
            elif any(re.search(r"tween|sequence|ease|delay|duration|animation|fade|append|join|insert|callback",c+" "+sig,re.I) for c,sig in row["metadata"]):
                emit("VS_CALLEE",{"address":row["address"],"metadata":row["metadata"],"calls":row["calls"]})
def vs_portrait_reference_evidence(z,out):
    """Find source references for known unresolved map keys; never import by similarity."""
    import UnityPy,gc
    missing=set("boss_arkhos boss_arrow boss_blackness boss_butcher boss_crystal boss_fatum boss_gatekeeper boss_hermit boss_hunger boss_huntress boss_jaguar boss_jingle_belle boss_kenado boss_mushroom boss_nebiri_1 boss_saturn boss_shogun boss_titan boss_war boss_wasp character_ancient character_cypher character_justice_2 character_kali character_thief hunter_raid sfs_girl_claws".split())
    pattern=re.compile(rb"(?<![a-z0-9_])(?:"+b"|".join(k.encode() for k in sorted(missing))+rb")(?![a-z0-9_])",re.I)
    refs=[];unusual=[];errors=[]
    for info in z.infolist():
        path=info.filename
        if not path.startswith("assets/") or info.is_dir():continue
        basename=PurePosixPath(path).name
        known=bool(re.fullmatch(r"[a-fA-F0-9]{32,64}|level\d+",basename) or basename.lower().endswith((".assets",".bundle",".unity3d",".assetbundle")))
        with z.open(info) as stream:header=stream.read(16)
        bundle=header.startswith((b"UnityFS",b"UnityRaw",b"UnityWeb"))
        if bundle and not known:
            unusual.append(path)
            try:
                env=UnityPy.load(z.read(path))
                for obj in env.objects:
                    if obj.type.name not in {"Sprite","Texture2D"}:continue
                    try:name=obj.peek_name()
                    except Exception:continue
                    if not isinstance(name,str):continue
                    if pattern.search(name.encode("utf-8")):
                        refs.append({"source":path,"kind":"unusual_bundle_object","id":obj.path_id,"type":obj.type.name,"name":name,"sha256":sha(obj.get_raw_data())})
                del env
            except Exception as exc:errors.append({"source":path,"error":str(exc)})
        # Bounded scan of loose data and catalog files, including extensionless
        # data. Hits are references only, not proof of an image identity.
        if bundle or known or info.file_size>16*1024*1024:continue
        raw=z.read(path)
        matches=list(pattern.finditer(raw))[:40]
        for m in matches:
            refs.append({"source":path,"kind":"literal_reference","avatar":m.group().decode("ascii").lower(),"offset":m.start(),"sha256":sha(raw),"context_hex":raw[max(0,m.start()-24):m.end()+24].hex()})
    report={"missing_keys":sorted(missing),"unusual_bundle_paths":unusual,"references":refs,"errors":errors,"imported":0}
    save(out,"vs_portrait_reference_evidence.json",report)
    emit("VS_PORTRAIT_REFERENCE_RESULT",{"keys":len(missing),"unusual_bundles":len(unusual),"references":len(refs),"errors":errors[:10]})

def jingle_belle_bundle_evidence(z,out):
    import UnityPy
    rows=[]
    for path in ("assets/sfml_data/gamedata/bundles/ADDITIONAL/baron","assets/sfml_data/gamedata/bundles/RAIDS V3 CONTENT/EXTRAS_2"):
        env=UnityPy.load(z.read(path))
        names=[];managers=[];portraits=[]
        for o in env.objects:
            if o.type.name in {"Sprite","Texture2D"}:
                name=o.peek_name()
                if isinstance(name,str):
                    names.append(name)
                    if name.lower()=="boss_jingle_belle":
                        data=o.read();image=data.image.convert("RGBA")
                        portraits.append({"type":o.type.name,"id":str(o.path_id),"name":name,"size":list(image.size),"rgba_sha256":sha(image.tobytes()),"raw_sha256":sha(o.get_raw_data())})
            elif o.type.name=="AssetBundle":
                try:q=o.read_typetree()
                except Exception:q=o.read_typetree(check_read=False)
                managers.append({"id":str(o.path_id),"name":q.get("m_Name"),"bundle_name":q.get("m_AssetBundleName"),"dependencies":q.get("m_Dependencies"),"container_keys":[str(k) for k,v in (q.get("m_Container",{}).items() if isinstance(q.get("m_Container"),dict) else [])]})
        row={"source":path,"portraits":portraits,"manager":managers,"image_names":sorted(set(names))}
        rows.append(row)
        emit("JINGLE_BELLE_BUNDLE",row)
    save(out,"jingle_belle_bundle_evidence.json",{"sources":rows,"runtime_selection_verified":False})

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--apk",type=Path,required=True);p.add_argument("--elf",type=Path,required=True)
    p.add_argument("--dump",type=Path,required=True);p.add_argument("--out",type=Path,required=True)
    p.add_argument("--all",action="store_true",help="Repeat full entry inventory rather than targeted VS recovery")
    p.add_argument("--index",type=Path,help="Verified original SQLite resource index")
    a=p.parse_args();a.out.mkdir(parents=True,exist_ok=True)
    sample='<?xml version="1.0" encoding="WiHM_1-ows-1251"?><Root Name="Тень"/>'.encode("cp1251")
    root,normalized=parse_xml(sample)
    assert root.get("Name")=="Тень" and normalized
    assert parse_xml(b"<Root/>")[1] is None
    with zipfile.ZipFile(a.apk) as z:
        if a.all:
            xml_evidence(z,a.out)
            scripts=unity_evidence(z,a.out)
        else:
            # Match the source rules to the live damage controller. Only
            # retain style and combo fields, never the whole configuration.
            health_keys=collections.Counter(); health_examples={}; replayable=[]
            stack_events=[]
            perk_config=[]
            perks=[]
            for path in z.namelist():
                if not path.startswith("assets/sfml_data/") or not path.lower().endswith(".xml"):continue
                try:root,_=parse_xml(z.read(path))
                except (ET.ParseError,LookupError,UnicodeError,ValueError):continue
                for el in root.iter():
                    if el.get("Alias") in {"BOSS_LYNX_SF3","BOSS_JUNE","BOSS_KIBO","BOSS_NONNA","BOSS_SHADOW"}:
                        emit("LIFE_BOSS_SOURCE",{"path":path,"alias":el.get("Alias"),"tag":tag(el),
                            "health":[[tag(ch),k,v] for ch in el.iter() for k,v in ch.attrib.items()
                                if re.search(r"health|life|hp|barcount|hitpoints",k,re.I)],
                            "fields":sorted(set(k for ch in el.iter() for k in ch.attrib))[:90]})
                    if "BOSSES_REPLAYABLE" in el.attrib.values():
                        replayable.append((path,tag(el),el.get("Name"),[(tag(ch),ch.get("Name"),ch.get("Avatar")) for ch in el.iter() if ch.get("Avatar")][:12]))
                    for key,v in el.attrib.items():
                        if not re.search("life|health|hitpoints|^hp$|^hpbar|^maxhp",key,re.I):continue
                        label=tag(el)+"."+key
                        health_keys[label]+=1
                        if len(health_examples.setdefault(label,[]))<3:
                            health_examples[label].append([PurePosixPath(path).name,el.get("Name"),v[:80]])
                for block in root.iter("PerkIcons"):
                    entries=[(tag(c),c.attrib) for c in block.iter()]
                    perk_config.append(["PerkIcons",entries])
                    for i,(kind,attrs) in enumerate(entries):
                        emit("PERK_ICON_REGISTRY",{"source":path,"index":i,"tag":kind,"attrs":attrs})
                for perk in root.iter("Perk"):
                    icons=[e.attrib for e in perk.iter("ModIcon")]
                    for trigger in perk.findall("Trigger"):
                        actions=[(tag(e),e.attrib) for e in trigger.findall("Actions//*")
                                 if re.search(r"Icon|Stack|^Pulse|EffectPerk",tag(e)+" "+str(e.attrib),re.I)
                                 or re.search("WARLOCK_SET|GUST_SET|KARCER_HUNGER|ARCANE_MARTIAL|CORDYCEPS_FUNGUS|MAGMA_VOLCANO",perk.get("Name",""))]
                        if actions:
                            stack_events.append([perk.get("Name"),[(tag(e),e.attrib) for e in trigger.findall("Events/*")],actions])
                    if not icons:continue
                    sets=[e.attrib for e in perk.findall("Set")]
                    perk_config.append([perk.get("Name"),sets,icons])
                    emit("PERK_ICON_BINDINGS",{"source":path,"name":perk.get("Name"),"sets":sets,"icons":icons})
                for e in root.iter():
                    if re.search("activeperk|showperk|perkicon|showeffect",tag(e),re.I) or (
                        re.search("perk|enchant|bonus|effect",path+" "+tag(e)+" "+e.get("Name",""),re.I)
                        and any(re.search("icon|image|sprite",k,re.I) for k in e.attrib)):
                        perks.append([PurePosixPath(path).name,tag(e),e.attrib])
            emit("LIFE_REPLAYABLE",{"count":len(replayable),"examples":replayable[:8]})
            for key,n in sorted(health_keys.items()):
                emit("LIFE_XML_KEY",{"key":key,"count":n,"examples":health_examples[key]})
            save(a.out,"perk_stack_events.json",stack_events)
            # Do not sort XML actions by atlas index: document order is evidence
            # for individual triggers, not a proof of cross-trigger dispatch order.
            for name,events,actions in stack_events:
                relevant=[(i,kind,attrs) for i,(kind,attrs) in enumerate(actions)
                          if re.search(r"Icon|Stack|Pulse|EffectPerk",kind+" "+str(attrs),re.I)]
                if relevant:
                    emit("PERK_XML_ACTION_ORDER",{"perk":name,"events":events,"actions":relevant})
            save(a.out,"perk_config.json",perk_config)
            save(a.out,"perk_icons.json",perks)
            settings=[]
            for path in z.namelist():
                if PurePosixPath(path).name.lower()!="internalsettings.xml":continue
                root,_=parse_xml(z.read(path))
                for e in root.iter():
                    attrs={k:v for k,v in e.attrib.items() if re.search("style|combo|announcement|notification",k,re.I)}
                    if re.search("style|combo|announcement|notification|firststrike|headhit",tag(e),re.I) or "BarImage" in e.attrib:
                        attrs=dict(e.attrib)
                    if attrs:settings.append([tag(e),attrs])
            save(a.out,"style_settings.json",settings)
            vs_scene_evidence(z,a.out,a.index)
            vs_label_and_tween_evidence(z,a.out)
            jingle_belle_bundle_evidence(z,a.out)
            # Full resource inventory and targeted SQLite index now retain portrait references.
            scripts=set()
    native_evidence(a.elf,a.dump,scripts,a.out,vs_only=not a.all)
    emit("COMPLETE",{"reports":sorted(p.name for p in a.out.glob("*.json")),"runtime_verified":False})
if __name__=="__main__":main()
