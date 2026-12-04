#!/usr/bin/env python3
"""Read-only, source-bound rendering audit. Requires only the original APK.
No Rust archive, game build, Android SDK, or reconstructed renderer.
"""
import argparse
import hashlib
import json
import math
import os
import struct
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path, PurePosixPath
import numpy as np
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_LITTLE_ENDIAN
import UnityPy
from original_rendering_core import (
    as_pairs, camera_pptr, source_trs, source_pass_state,
    source_camera_depth_policy, self_test,
)

NATIVE_SHA = "989303f321fc6abfc8dc4e7a15fb348b5038adc2a042b93aa7f7d36de98ed4d9"
METADATA_SHA = "2bd627b8e4170f7a30ff596ca2fda7c75a4e1edb2a5d4774c1b105ccc0ffcad2"
AUTUMN_XML = "assets/sfml_data/mod/gamedata/locations/autumn/autumn_params.xml"
CAMERA_XML = "assets/sfml_data/mod/gamedata/internalSettings.xml"
ZONE = "assets/sfml_data/gamedata/bundles/ZONES/ZONE_2"
KNOWN = {
    0x317ce74: ("parent_particle", 0x134, "878806dc4eec088746cd871970f0260f78732b63822e09fcbcc24f3049a74446"),
    0x317cad0: ("parent_picture", 0x15c, "d825856e48eff294e693b91c6506337b7da17dcc5cc4b21a71cf30cc2a353e69"),
    0x317cc2c: ("layer_constructor", 0x1c4, "346ca8916ae7aea8a79b3849c4247fec5c030afcb2984fe561c1746e8b559bf1"),
    0x318b634: ("scene_parent_constructor", 0x13c, "6fc313bdab8eacc893dfcbec6a78797de0a0016da541d4ba2ef1362a2916eda4"),
}
# These are exact APK addresses observed in #201, not assumed method bounds.
WINDOWS = {
    0x312eecc: ("picture_factory_target", 0x300),
    0x312ee3c: ("picture_registration_caller", 0x130),
    0x3130fb0: ("layer_constructor_caller", 0x220),
    0x318b220: ("alternate_layer_constructor_caller", 0x160),
    0x325f554: ("zero_z_constructor_caller", 0xa0),
    0x3b80334: ("component_access_target", 0x80),
    0x343123c: ("SetLocalPositionZ", 0x4c),
}
EXPECTED_WORDS = {
    0x312ee88: "11000094",
    0x312ee9c: "0d370194",
    0x3131044: "e103162a",
    0x318b2a0: "c10e0051",
    0x325f5a8: "e1031f2a",
}
def sha(data):
    return hashlib.sha256(data).hexdigest()

def emit(label, data):
    print(label + ": " + json.dumps(data, ensure_ascii=True, sort_keys=True, default=str), flush=True)

def save(path, data):
    path.write_text(json.dumps(data, ensure_ascii=True, indent=2, default=str), encoding="utf-8")

class Native:
    def __init__(self, elf, metadata):
        assert sha(elf) == NATIVE_SHA and sha(metadata) == METADATA_SHA, "Original native identity changed"
        assert elf[:6] == b"\x7fELF\x02\x01" and struct.unpack_from("<H", elf, 18)[0] == 183
        self.elf, self.metadata = elf, metadata
        ph = struct.unpack_from("<Q", elf, 32)[0]
        es, ct = struct.unpack_from("<HH", elf, 54)
        self.segments = []
        for i in range(ct):
            kind, flags, off, va, _, size, _, _ = struct.unpack_from("<IIQQQQQQ", elf, ph+i*es)
            if kind == 1:
                assert off+size <= len(elf)
                self.segments.append((off,va,size,flags))
        h = struct.unpack_from("<64I", metadata)
        assert h[0] == 0xfab11baf and h[1] == 31
        self.sections = list(zip(h[2::2],h[3::2]))
        self.cs = Cs(CS_ARCH_ARM64, CS_MODE_LITTLE_ENDIAN)
    def read(self, addr, size, executable=False):
        for off,va,fs,flags in self.segments:
            if (not executable or flags&1) and va <= addr and addr+size <= va+fs:
                return self.elf[off+addr-va:off+addr-va+size]
        raise ValueError(f"unmapped {addr:#x}+{size:#x}")
    def literal(self, idx):
        a,b = self.sections[0]
        if idx<0 or idx>=b//8:raise ValueError("invalid literal index")
        n,o = struct.unpack_from("<II",self.metadata,a+idx*8)
        d,total = self.sections[1]
        if n>4096 or o+n>total:raise ValueError("invalid literal size")
        return self.metadata[d+o:d+o+n].decode("utf-8")
    def refs(self, addr, raw):
        words=struct.unpack("<"+"I"*(len(raw)//4),raw[:len(raw)//4*4])
        results=[]
        for i,op in enumerate(words[:-1]):
            if op&0x9f000000!=0x90000000:continue
            reg=op&31
            imm=((op>>5)&0x7ffff)<<2|((op>>29)&3)
            if imm&0x100000:imm-=0x200000
            page=((addr+4*i)&~0xfff)+(imm<<12)
            ldr=words[i+1]
            if ldr&0xffc00000!=0xf9400000 or ((ldr>>5)&31)!=reg:continue
            slot=page+((ldr>>10)&0xfff)*8
            try:
                ptr=struct.unpack("<Q",self.read(slot,8))[0]
                token=struct.unpack("<Q",self.read(ptr,8))[0]
                if token>>32 or token&0xe0000001!=0xa0000001:continue
                idx=(token&0x1fffffff)>>1
                results.append({"pc":hex(addr+4*i),"slot":hex(slot),"token":hex(token),"literal":self.literal(idx)})
            except (ValueError,UnicodeError,struct.error):continue
        return results
    def region(self, addr, label, size, digest=None):
        raw=self.read(addr,size,True)
        if digest is not None:assert sha(raw)==digest,label
        branches=[]
        for off,(word,) in enumerate(struct.iter_unpack("<I",raw[:len(raw)//4*4])):
            if word&0xfc000000==0x94000000:
                d=word&0x03ffffff
                if d&0x02000000:d-=0x04000000
                pc=addr+4*off
                branches.append({"pc":hex(pc),"target":hex(pc+4*d)})
        return {"address":hex(addr),"label":label,"length":len(raw),"sha256":sha(raw),
            "verified_method_length":digest is not None,"calls":branches,"literals":self.refs(addr,raw),
            "assembly":[f"{i.address:#x}: {i.mnemonic} {i.op_str}" for i in self.cs.disasm(raw,addr)]}
    def callers(self, targets):
        result=[]
        for off,va,fs,flags in self.segments:
            if not flags&1:continue
            for begin in range(0,fs-fs%4,4*1024*1024):
                size=min(4*1024*1024,fs-fs%4-begin)
                words=np.frombuffer(self.elf,dtype="<u4",count=size//4,offset=off+begin)
                hits=np.flatnonzero((words&0xfc000000)==0x94000000)
                imm=(words[hits]&0x03ffffff).astype(np.int64)
                delta=np.where(imm>=0x02000000,imm-0x04000000,imm)
                pcs=va+begin+hits.astype(np.int64)*4
                destinations=pcs+4*delta
                for target in targets:
                    for pc in pcs[destinations==target].tolist():
                        result.append({"target":hex(target),"pc":hex(pc)})
        return sorted(result,key=lambda r:(r["target"],r["pc"]))

def collect_native(z, out):
    meta=[n for n in z.namelist() if n.endswith("/global-metadata.dat")]
    assert len(meta)==1
    n=Native(z.read("lib/arm64-v8a/libil2cpp.so"),z.read(meta[0]))
    assert n.literal(11769)=="Scaling" and n.literal(10231)=="Path"
    for addr,word in EXPECTED_WORDS.items():assert n.read(addr,4,True).hex()==word,hex(addr)
    regions=[n.region(addr,label,size,digest) for addr,(label,size,digest) in KNOWN.items()]
    regions += [n.region(addr,label,size) for addr,(label,size) in WINDOWS.items()]
    callers=n.callers(set(KNOWN)|{0x312eecc})
    report={"native_sha256":NATIVE_SHA,"metadata_sha256":METADATA_SHA,"regions":regions,"callers":callers,
        "limitations":["Disassembly windows without known method length are not complete functions.",
                       "Direct BL calls and adjacent metadata literal loads only; no inferred runtime assignment."]}
    save(out/"native_rendering.json",report)
    for row in regions:emit("RF_NATIVE_REGION",row)
    emit("RF_NATIVE_CALLERS",callers)
    return report

def decode_camera(entry, cam, objects):
    try:
        q=cam.read_typetree()
        mode="strict"
    except Exception as exc:
        if "Expected to read" not in str(exc):raise
        q=cam.read_typetree(check_read=False)
        mode="relaxed_typetree_unverified"
    ptr=camera_pptr(q.get("m_GameObject"))
    if not ptr or ptr[0]!=0 or ptr[1] not in objects:raise ValueError("camera GameObject PPtr unresolved")
    go=objects[ptr[1]].read_typetree()
    transforms=[]
    for c in go.get("m_Component",[]):
        p=camera_pptr(c.get("component",c.get("second",c))) if isinstance(c,dict) else camera_pptr(c[1]) if isinstance(c,(list,tuple)) and len(c)==2 else None
        if p and p[0]==0 and p[1] in objects and objects[p[1]].type.name in ("Transform","RectTransform"):
            transforms.append(objects[p[1]])
    if len(transforms)!=1:raise ValueError("camera Transform not unique")
    chain=[];world=np.eye(4,dtype=np.float64);seen=set();cur=transforms[0]
    while True:
        if cur.path_id in seen:raise ValueError("cyclic Transform")
        seen.add(cur.path_id)
        t=cur.read_typetree()
        p,r,s=(t[k] for k in ("m_LocalPosition","m_LocalRotation","m_LocalScale"))
        world=source_trs(p,r,s)@world
        father=camera_pptr(t.get("m_Father"))
        chain.append({"id":cur.path_id,"sha256":sha(cur.get_raw_data()),"position":p,"rotation":r,"scale":s,"father":father})
        if father is None:raise ValueError("missing Transform parent")
        if father[1]==0:break
        if father[0]!=0 or father[1] not in objects:raise ValueError("external Transform parent unresolved")
        cur=objects[father[1]]
    inv=np.linalg.inv(world)
    return {"entry":entry,"id":cam.path_id,"sha256":sha(cam.get_raw_data()),"game_object":go.get("m_Name"),
        "game_object_active":go.get("m_IsActive"),"enabled":q.get("m_Enabled"),
        "orthographic":q.get("orthographic"),"orthographic_size":q.get("orthographic size"),
        "near":q.get("near clip plane"),"far":q.get("far clip plane"),"depth_texture_mode":q.get("m_DepthTextureMode"),
        "culling_mask":q.get("m_CullingMask"),"viewport":q.get("m_NormalizedViewPortRect"),
        "world_to_local":inv.tolist(),"source_eye_depth_row":inv[2].tolist(),"chain":chain,
        "decode_mode":mode,"runtime_verified":False}

def collect_assets(z,out,root):
    # Enumerate original serialized assets without downloading the Rust package.
    # Filter by object class, never by guessed CAB identity.
    names=z.namelist()
    entries=[n for n in names if n.startswith("assets/bin/Data/") and not n.endswith(("/",".resS",".resource",".dat",".xml",".json",".txt",".config",".assets.resS"))]
    if ZONE in names:entries.append(ZONE)
    atlas_names={l.get("Atlas") for l in root.findall("Layer") if l.get("Atlas")}
    wanted_names={e.get("ClassName") for l in root.findall("Layer") for e in l if e.get("ClassName")}
    wanted_names.update(("leafs_orange","leafs_red","Sprites-Default"))
    shader_rows={};material_rows=[];cameras=[];quality=[];errors=[];inventory=[]
    for entry in entries:
        base=PurePosixPath(entry).name
        # Large streaming archives under nested paths are not serialized scene
        # containers. The dedicated ZONE_2 bundle is explicitly retained.
        if entry!=ZONE and PurePosixPath(entry).parent.as_posix()!="assets/bin/Data":continue
        try:
            env=UnityPy.load(z.read(entry))
            by_file={}
            for obj in env.objects:by_file.setdefault(obj.assets_file.name,{})[obj.path_id]=obj
            if not by_file:continue
            for cab,objects in by_file.items():
                counts={}
                for obj in objects.values():
                    typ=obj.type.name
                    if typ not in ("Shader","Material","Camera","QualitySettings","SpriteRenderer","MeshRenderer"):continue
                    counts[typ]=counts.get(typ,0)+1
                    try:
                        if typ=="Shader":
                            q=obj.read_typetree()
                            state=source_pass_state(q)
                            name=state.get("name") or ""
                            if not name:continue
                            row={"entry":entry,"cab":cab,"id":obj.path_id,"sha256":sha(obj.get_raw_data()),"state":state}
                            shader_rows[(str(cab).rsplit("/",1)[-1],obj.path_id)]=row
                            if any(k in name.lower() for k in ("sprite","particle","unlit","shadow","transparent")):
                                emit("RF_SOURCE_SHADER",row)
                        elif typ=="Material":
                            q=obj.read_typetree()
                            name=q.get("m_Name","")
                            shader=camera_pptr(q.get("m_Shader"))
                            ext=getattr(obj.assets_file,"externals",[])
                            shader_file=None
                            if shader:
                                if shader[0]==0:shader_file=str(cab).rsplit("/",1)[-1]
                                elif 0<shader[0]<=len(ext):
                                    shader_file=str(getattr(ext[shader[0]-1],"path","")).replace("\\","/").rsplit("/",1)[-1]
                            props=q.get("m_SavedProperties",{})
                            material_rows.append({"entry":entry,"cab":cab,"id":obj.path_id,
                                "sha256":sha(obj.get_raw_data()),"name":name,
                                "shader_pptr":shader,"shader_file":shader_file,
                                "queue":q.get("m_CustomRenderQueue"),"floats":dict(as_pairs(props.get("m_Floats",[]))),
                                "ints":dict(as_pairs(props.get("m_Ints",[]))),
                                "disabled_passes":q.get("disabledShaderPasses",q.get("m_DisabledShaderPasses")) or [],
                                "texture_pptrs":{str(k):camera_pptr(v.get("m_Texture")) for k,v in as_pairs(props.get("m_TexEnvs",[])) if isinstance(v,dict)},
                                "runtime_assignment_verified":False})
                        elif typ=="Camera":cameras.append(decode_camera(entry,obj,objects))
                        elif typ=="QualitySettings":
                            q=obj.read_typetree()
                            quality.append({"entry":entry,"id":obj.path_id,"sha256":sha(obj.get_raw_data()),
                                "current":q.get("m_CurrentQuality"),"platform_defaults":q.get("m_PerPlatformDefaultQuality"),
                                "levels":[{"name":v.get("name"),"softParticles":v.get("softParticles")} for v in q.get("m_QualitySettings",[])]})
                    except Exception as exc:errors.append({"entry":entry,"cab":cab,"id":obj.path_id,"type":typ,"error":str(exc)})
                if counts:inventory.append({"entry":entry,"cab":cab,"counts":counts})
        except Exception as exc:errors.append({"entry":entry,"error":str(exc)})
    resolved=0
    for row in material_rows:
        ptr=row["shader_pptr"]
        candidate=shader_rows.get((row["shader_file"],ptr[1])) if ptr and row["shader_file"] else None
        # No name-only matching or fallback from a different serialized file.
        row["resolved_shader"]=None if candidate is None else {k:candidate[k] for k in ("entry","cab","id","sha256")}
        row["shader_name"]=None if candidate is None else candidate["state"]["name"]
        row["camera_depth_policy"]=source_camera_depth_policy(
            None if candidate is None else candidate["state"],row["queue"],row["floats"],row["ints"],row["disabled_passes"])
        if candidate:resolved+=1
        if row["name"] in wanted_names or row["name"] in atlas_names or "sprite" in (row["shader_name"] or "").lower():
            emit("RF_SOURCE_MATERIAL",row)
    report={"cameras":cameras,"quality":quality,"inventory":inventory,
        "materials":material_rows,"shaders":list(shader_rows.values()),"errors":errors,
        "resolved_materials":resolved,"runtime_assignment_verified":False}
    save(out/"asset_rendering.json",report)
    emit("RF_CAMERA_TRANSFORMS",cameras)
    emit("RF_QUALITY",quality)
    emit("RF_ASSET_SUMMARY",{"materials":len(material_rows),"shaders":len(shader_rows),"resolved_materials":resolved,
        "cameras":len(cameras),"quality_objects":len(quality),"errors":errors[:30]})
    assert any(c["entry"]=="assets/bin/Data/level3" and c["id"]==9 and c["sha256"]=="0783eec0e1aad3123b377828da05bbd9ea3a1a3c75a39264c1a0ac4fa866287e" for c in cameras), "Original Dojo camera not decoded"
    return report

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apk",type=Path,required=True)
    parser.add_argument("--out",type=Path,required=True)
    args=parser.parse_args()
    self_test()
    args.out.mkdir(parents=True,exist_ok=True)
    with zipfile.ZipFile(args.apk) as z:
        source=z.read(AUTUMN_XML);settings=z.read(CAMERA_XML)
        assert sha(source)=="0ecdc281629cf8c3b886d90f8af0855a63e4b454ddd436d50b829e9df741ef47"
        assert sha(settings)=="c69865a003630d71feae3959c6bf741361c0e943abe43602a41a5bddd4d65148"
        root=ET.fromstring(source)
        rows=[{"index":i,"attributes":dict(l.attrib),"objects":[{"index":j,"type":e.tag,"attributes":dict(e.attrib)} for j,e in enumerate(l)]} for i,l in enumerate(root.findall("Layer"))]
        save(args.out/"original_scene.json",{"xml_sha256":sha(source),"settings_sha256":sha(settings),"layers":rows})
        emit("RF_ORIGINAL_LAYERS",rows)
        native=collect_native(z,args.out)
        assets=collect_assets(z,args.out,root)
    summary={"native_regions":len(native["regions"]),"native_calls":len(native["callers"]),
        "materials":len(assets["materials"]),"resolved_materials":assets["resolved_materials"],
        "cameras":len(assets["cameras"]),"shader_count":len(assets["shaders"]),
        "runtime_assignment_verified":False}
    emit("RF_RENDERING_AUDIT_COMPLETE",summary)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"],"a",encoding="utf-8") as f:
            f.write("## Original APK rendering audit\n\n")
            for k,v in summary.items():f.write(f"- {k}: {v}\n")
            f.write("\nNo Android build or game source archive was used. Runtime assignment remains unverified.\n")
if __name__=="__main__":
    main()
