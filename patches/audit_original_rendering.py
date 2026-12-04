#!/usr/bin/env python3
"""Read-only, source-bound rendering audit. Requires only the original APK.
No Rust archive, game build, Android SDK, or reconstructed renderer.
"""
import argparse
import hashlib
import json
import math
import os
import re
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
    0x312eecc: ("picture_effect_setup_and_following_code", 0x1400),
    0x312d198: ("parse_sprite_mask_dispatch_target", 0x600),
    0x312db38: ("parse_image_dispatch_target", 0x300),
    0x312de80: ("image_material_assignment_context", 0x280),
    0x3108d08: ("opaque_material_factory_entry", 0x300),
    0x3109008: ("opaque_material_factory_following_code", 0x240),
    0x3109248: ("material_factory_accessor", 0x100),
    0x3b64d64: ("renderer_material_getter", 0x3c),
    0x3035420: ("opaque_attribute_value_parser", 0x100),
    0x312d714: ("image_finalization", 0x300),
    0x317cff8: ("image_registration_tail_target", 0x140),
    0x3130a80: ("layer_iterator_setup", 0x300),
    0x3130c00: ("layer_iterator_initial_z", 0x160),
    0x312e5f8: ("parse_simple_effect_dispatch_target", 0x400),
    0x3132b84: ("parse_particle_dispatch_target", 0x280),
    0x3130ea0: ("parse_layer_entry", 0x120),
    0x31ecee4: ("picture_creation_candidate", 0x280),
    0x318b3e4: ("render_parent_scene_binding", 0x300),
    0x31328f4: ("scene_location_query", 0x180),
    0x312eacc: ("before_picture_registration", 0x370),
    0x312ee3c: ("picture_registration_caller", 0x130),
    0x3130fb0: ("layer_constructor_caller", 0x780),
    0x30bcc40: ("scene_parent_constructor_call_context", 0x280),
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
                hits=np.flatnonzero(((words&0xfc000000)==0x94000000)|((words&0xfc000000)==0x14000000))
                imm=(words[hits]&0x03ffffff).astype(np.int64)
                delta=np.where(imm>=0x02000000,imm-0x04000000,imm)
                pcs=va+begin+hits.astype(np.int64)*4
                destinations=pcs+4*delta
                for j in np.flatnonzero(np.isin(destinations,list(targets))).tolist():
                    result.append({"target":hex(int(destinations[j])),"pc":hex(int(pcs[j])),
                        "branch":"BL" if int(words[hits[j]])&0xfc000000==0x94000000 else "B"})
        return sorted(result,key=lambda r:(r["target"],r["pc"]))

# Record exact internal-call name strings and adjacent ADRP+ADD references.
# A reference to a name does not prove execution or runtime assignment.
ICALL_FILTER = re.compile(rb"(?:UnityEngine\.(?:Camera|QualitySettings|Renderer|SpriteRenderer|Material|Shader|GraphicsSettings|ParticleSystemRenderer)::)[ -~]{1,160}\x00")
ICALL_INTEREST = re.compile(rb"depth|softparticle|qualitylevel|renderqueue|material|shader|setsprite", re.I)

def icall_string_rows(blob, segments=None):
    rows=[]
    for m in ICALL_FILTER.finditer(blob):
        name=m.group()[:-1]
        if not ICALL_INTEREST.search(name.split(b"::",1)[1]):continue
        row={"name":name.decode("ascii"),"file_offset":hex(m.start())}
        if segments is not None:
            va=next((va+m.start()-off for off,va,size,_ in segments if off<=m.start() and m.end()<=off+size),None)
            row["va"]=None if va is None else hex(va)
            row["references"]=[]
        rows.append(row)
    return rows

def native_icall_refs(n, rows):
    by_address={}
    for row in rows:
        if row.get("va"):by_address.setdefault(int(row["va"],16),[]).append(row)
    if not by_address:return
    targets=np.asarray(sorted(by_address),dtype=np.int64)
    for off,va,fs,flags in n.segments:
        if not flags&1:continue
        words=np.frombuffer(n.elf,dtype="<u4",count=fs//4,offset=off)
        for begin in range(0,len(words)-1,1024*1024):
            chunk=words[begin:min(len(words),begin+1024*1024+1)]
            a,b=chunk[:-1],chunk[1:]
            idx=np.flatnonzero(((a&0x9f000000)==0x90000000)&((b&0xffc00000)==0x91000000)&((a&31)==((b>>5)&31)))
            if not len(idx):continue
            av,bv=a[idx],b[idx]
            pc=va+(begin+idx.astype(np.int64))*4
            imm=(((av>>5)&0x7ffff)<<2|((av>>29)&3)).astype(np.int64)
            imm=np.where(imm>=0x100000,imm-0x200000,imm)
            address=(pc&~0xfff)+(imm<<12)+((bv>>10)&0xfff).astype(np.int64)
            for i in np.flatnonzero(np.isin(address,targets)).tolist():
                for row in by_address[int(address[i])]:
                    row["references"].append({"pc":hex(int(pc[i])),"kind":"adjacent ADRP+ADD"})

def engine_pointer_slots(blob,segments,targets):
    """Exact raw pointer and ELF RELA relative relocation evidence only."""
    slots={}
    def add(address,target,kind):
        if target in targets:
            slots.setdefault(address,set()).add((target,kind))
    wanted=np.asarray(sorted(targets),dtype=np.uint64)
    for off,va,size,flags in segments:
        if flags&1:continue
        aligned=(-va)%8
        words=np.frombuffer(blob,dtype="<u8",offset=off+aligned,count=max(0,(size-aligned)//8))
        for i in np.flatnonzero(np.isin(words,wanted)).tolist():
            add(va+aligned+8*i,int(words[i]),"raw_pointer_candidate")
    # SHT_RELA, R_AARCH64_RELATIVE. Android packed relocations are
    # not treated as ordinary RELA; report their presence separately.
    shoff=struct.unpack_from("<Q",blob,40)[0]
    shentsize,shnum=struct.unpack_from("<HH",blob,58)
    relocation_sections=[]
    if shoff and shentsize>=64:
        for i in range(shnum):
            _,typ,_,_,off,size,_,_,_,entsize=struct.unpack_from("<IIQQQQIIQQ",blob,shoff+i*shentsize)
            if typ in (4,9,19,0x60000001,0x60000002):
                relocation_sections.append({"type":hex(typ),"size":size,"entry_size":entsize})
            if typ!=4 or entsize!=24 or off+size>len(blob):continue
            for address,info,addend in struct.iter_unpack("<QQq",blob[off:off+size-size%24]):
                if info==1027:add(address,addend,"R_AARCH64_RELATIVE")
    return slots,relocation_sections

def engine_depth_indirect_refs(n, rows, cs, global_access=False):
    # Find addresses held in relocation slots or literal pointer tables,
    # then exact references to those addresses. Do not equate xrefs with
    # actual camera-depth generation.
    targets={int(r["va"],16) for r in rows}
    slots,sections=engine_pointer_slots(n.elf,n.segments,targets)
    lookup={}
    for address,values in slots.items():
        lookup[address]=[{"target":hex(t),"kind":k} for t,k in sorted(values)]
    all_addresses=targets|set(slots)
    wanted=np.asarray(sorted(all_addresses),dtype=np.int64)
    refs=[]
    for off,va,size,flags in n.segments:
        if not flags&1:continue
        words=np.frombuffer(n.elf,dtype="<u4",count=size//4,offset=off)
        # Match ADRP followed by ADD or unsigned 64-bit LDR within a
        # short window. For nonadjacent pairs, disassemble intervening
        # instructions and reject any control transfer or register write.
        for begin in range(0,len(words),1024*1024):
            chunk=words[begin:min(len(words),begin+1024*1024+6)]
            aidx=np.flatnonzero((chunk[:min(1024*1024,len(chunk))]&0x9f000000)==0x90000000)
            av=chunk[aidx]
            pc=va+(begin+aidx.astype(np.int64))*4
            imm=(((av>>5)&0x7ffff)<<2|((av>>29)&3)).astype(np.int64)
            imm=np.where(imm>=0x100000,imm-0x200000,imm)
            page=(pc&~0xfff)+(imm<<12)
            for distance in range(1,7):
                valid=aidx+distance<len(chunk)
                ix=np.flatnonzero(valid)
                if not len(ix):continue
                b=chunk[aidx[ix]+distance]
                add=(b&0xffc00000)==0x91000000
                ldr=(b&0xffc00000)==0xf9400000
                ldrw=(b&0xffc00000)==0xb9400000 if global_access else np.zeros(len(b),dtype=bool)
                strw=(b&0xffc00000)==0xb9000000 if global_access else np.zeros(len(b),dtype=bool)
                strx=(b&0xffc00000)==0xf9000000 if global_access else np.zeros(len(b),dtype=bool)
                match=(add|ldr|ldrw|strw|strx)&((av[ix]&31)==((b>>5)&31))
                effective=page[ix]+(((b>>10)&0xfff).astype(np.int64)*np.where(ldr|strx,8,np.where(ldrw|strw,4,1)))
                for j in np.flatnonzero(match&np.isin(effective,wanted)).tolist():
                    k=ix[j];start=int(pc[k]);address=int(effective[j])
                    if ldr[j] and address not in slots and not global_access:continue
                    reg=int(av[k]&31)
                    raw=n.elf[off+start-va:off+start-va+4*(distance+1)]
                    ins=list(cs.disasm(raw,start))
                    if len(ins)!=distance+1:continue
                    safe=True
                    for mid in ins[1:-1]:
                        if mid.mnemonic.startswith(("b","cb","tb","ret","eret")):
                            safe=False;break
                        try:
                            _,written=mid.regs_access()
                            names={mid.reg_name(v) for v in written}
                        except Exception:
                            safe=False;break
                        if {"x"+str(reg),"w"+str(reg)}&names:safe=False;break
                    if not safe:continue
                    refs.append({"pc":hex(start),"address":hex(address),
                        "kind":"ADRP+LDR X" if ldr[j] else "ADRP+LDR W" if ldrw[j] else "ADRP+STR W" if strw[j] else "ADRP+STR X" if strx[j] else "ADRP+ADD",
                        "distance":distance,"slot_targets":lookup.get(address,[]),
                        "instructions":[f"{i.address:#x}: {i.mnemonic} {i.op_str}" for i in ins]})
    return {"pointer_slots":[{"address":hex(a),"targets":v} for a,v in sorted(lookup.items())],
        "relocation_sections":sections,"references":refs,
        "limitations":["Raw pointers are candidates; packed relocations are not decoded.",
            "Static string references do not establish an executed camera-depth branch."]}

def collect_native(z, out):
    meta=[n for n in z.namelist() if n.endswith("/global-metadata.dat")]
    assert len(meta)==1
    n=Native(z.read("lib/arm64-v8a/libil2cpp.so"),z.read(meta[0]))
    assert n.literal(11769)=="Scaling" and n.literal(10231)=="Path"
    for addr,word in EXPECTED_WORDS.items():assert n.read(addr,4,True).hex()==word,hex(addr)
    regions=[n.region(addr,label,size,digest) for addr,(label,size,digest) in KNOWN.items()]
    regions += [n.region(addr,label,size) for addr,(label,size) in WINDOWS.items()]
    callers=n.callers(set(KNOWN)|{0x312eecc})
    icalls=icall_string_rows(n.elf,n.segments)
    native_icall_refs(n,icalls)
    unity=z.read("lib/arm64-v8a/libunity.so")
    unity_strings=icall_string_rows(unity)
    # Locate all direct callers of ParseLayer and the actual image/particle
    # dispatch functions, including tail calls. Preserve register producers
    # before the call; never infer W22 from the XML layer index.
    trace_targets={0x3130ea0,0x312db38,0x312d198,0x312e5f8,0x3132b84,0x31ecee4,0x318b3e4,0x3b64da0,0x3b64e20,0x3b65cfc,0x3108d08,0x3109248,0x3b64d64,0x317cff8}
    trace_calls=n.callers(trace_targets)
    trace=[]
    for call in trace_calls:
        pc=int(call["pc"],16)
        try:
            region=n.region(pc-0xa0,"callsite_"+call["target"],0xc0)
        except ValueError:continue
        trace.append({"call":call,"context":region})
    # An icall string reference is inside a wrapper, not its entry.
    # Record incoming branches to nearby aligned candidate entry addresses.
    wrapper_candidates={}
    for row in icalls:
        if not any(k in row["name"] for k in ("SetMaterial(","set_renderQueue(","set_shader(","GetSharedMaterial(","CreateWithShader(")):continue
        for ref in row["references"]:
            pc=int(ref["pc"],16)
            for address in range(pc-0x40,pc+4,4):
                wrapper_candidates.setdefault(address,[]).append({"name":row["name"],"reference":ref["pc"]})
    wrapper_calls=n.callers(set(wrapper_candidates))
    wrapper_groups={}
    for call in wrapper_calls:
        address=int(call["target"],16)
        wrapper_groups.setdefault(address,[]).append(call)
    wrapper_trace=[]
    for address,calls in sorted(wrapper_groups.items()):
        try:region=n.region(address,"icall_entry_candidate",0x80)
        except ValueError:continue
        wrapper_trace.append({"candidate":hex(address),"strings":wrapper_candidates[address],
            "incoming_count":len(calls),"incoming":calls,"context":region})
    # Exact data flow from Image.IsOpaque to Renderer.SetMaterial.
    # This proves the branch, not the shader or a depth-writing draw.
    opaque_chain={0x312df30:("bl","#0x38b7e4c"),
        0x312df34:("mov","w1, wzr"),0x312df3c:("bl","#0x3035420"),
        0x312df40:("tbz","w0, #0, #0x312df84"),
        0x312df48:("bl","#0x3109248"),0x312df58:("bl","#0x3b64d64"),
        0x312df60:("mov","x1, x0"),0x312df68:("mov","x2, x22"),
        0x312df70:("bl","#0x3108d08"),0x312df74:("mov","x1, x0"),
        0x312df78:("mov","x0, x24"),0x312df80:("bl","#0x3b64da0")}
    opaque_instructions=[]
    for pc,expected in opaque_chain.items():
        raw=n.read(pc,4,True)
        instruction=list(n.cs.disasm(raw,pc))
        assert len(instruction)==1 and (instruction[0].mnemonic,instruction[0].op_str)==expected,hex(pc)
        opaque_instructions.append({"pc":hex(pc),"bytes":raw.hex(),"mnemonic":expected[0],"operands":expected[1]})
    image_region=next(v for v in regions if v["label"]=="image_material_assignment_context")
    assert any(v["pc"]=="0x312df20" and v["literal"]=="IsOpaque" for v in image_region["literals"])
    opaque_route={"attribute":"IsOpaque","default_argument":0,"factory":"0x3108d08",
        "setter":"0x3b64da0","instructions":opaque_instructions,
        "shader_assignment_verified":False,"camera_depth_eligible":None}
    # Inspect direct callees of the candidate factory window. Windows are
    # not function bounds; do not identify their targets as actual executed
    # calls until control flow has been resolved.
    factory_trace=[]
    excluded={0x1a7536c,0x1a75310,0x1a75604,0x1a754e4,0x1a755f8}
    seen=set()
    for region in regions:
        if region["label"] not in ("opaque_material_factory_entry","opaque_material_factory_following_code","material_factory_accessor"):continue
        for call in region["calls"]:
            addr=int(call["target"],16)
            if addr in excluded or addr in seen:continue
            seen.add(addr)
            if len(factory_trace)>=48:break
            try:target=n.region(addr,"factory_direct_target_candidate",0x100)
            except ValueError:continue
            factory_trace.append({"call":call,"region":target})
    # These instructions are confirmed from the preceding source-bound audit.
    layer_rule={0x3130c28:("mov","w21, wzr"),0x3130d20:("mov","w2, w21"),
        0x3130d24:("bl","#0x3130ea0"),0x3130d28:("sub","w21, w21, #3"),
        0x3130ec4:("mov","w22, w2"),0x3131044:("mov","w1, w22"),
        0x3131050:("bl","#0x317cc2c"),0x317cc78:("mov","w20, w1"),
        0x317cd68:("scvtf","s2, w20"),0x317cd78:("bl","#0x3b87f40")}
    rule_evidence=[]
    for pc,(mnemonic,operands) in layer_rule.items():
        raw=n.read(pc,4,True)
        instruction=list(n.cs.disasm(raw,pc))
        assert len(instruction)==1 and (instruction[0].mnemonic,instruction[0].op_str)==(mnemonic,operands),hex(pc)
        rule_evidence.append({"pc":hex(pc),"bytes":raw.hex(),"mnemonic":mnemonic,"operands":operands})
    layer_z_rule={"initial":0,"step":-3,"space":"constructor argument before parent transform",
        "world_z_verified":False,"instructions":rule_evidence}
    # Map original engine token offsets to loadable virtual addresses.
    # Exact adjacent instruction references are evidence, not proof of execution.
    assert unity[:6]==b"\x7fELF\x02\x01" and struct.unpack_from("<H",unity,18)[0]==183
    ph=struct.unpack_from("<Q",unity,32)[0]
    es,ct=struct.unpack_from("<HH",unity,54)
    unity_segments=[]
    for i in range(ct):
        kind,flags,off,va,_,size,_,_=struct.unpack_from("<IIQQQQQQ",unity,ph+i*es)
        if kind==1:
            assert off+size<=len(unity)
            unity_segments.append((off,va,size,flags))
    from types import SimpleNamespace
    unity_view=SimpleNamespace(elf=unity,segments=unity_segments)
    unity_depth_refs=[]
    for token in (b"_CameraDepthTexture",b"SOFTPARTICLES_ON",b"softParticles"):
        for match in re.finditer(re.escape(token),unity):
            offset=match.start()
            addr=next((va+offset-off for off,va,size,_ in unity_segments if off<=offset and match.end()<=off+size),None)
            if addr is not None:
                unity_depth_refs.append({"name":token.decode("ascii"),"file_offset":hex(offset),"va":hex(addr),"references":[]})
    native_icall_refs(unity_view,unity_depth_refs)
    for row in unity_depth_refs:
        for ref in row["references"]:
            pc=int(ref["pc"],16)
            start=pc-0x40
            for off,va,size,flags in unity_segments:
                if flags&1 and va<=start and start+0x100<=va+size:
                    raw=unity[off+start-va:off+start-va+0x100]
                    ref["assembly"]=[f"{i.address:#x}: {i.mnemonic} {i.op_str}" for i in n.cs.disasm(raw,start)]
                    break
    # Keep both exact substring occurrences and data-pointer routes. Capstone
    # detail mode supplies the register-clobber checks for separated pairs.
    detail_cs=Cs(CS_ARCH_ARM64,CS_MODE_LITTLE_ENDIAN)
    detail_cs.detail=True
    indirect=engine_depth_indirect_refs(unity_view,unity_depth_refs,detail_cs)
    for ref in indirect["references"]:
        pc=int(ref["pc"],16)
        start=pc-0x60
        for off,va,size,flags in unity_segments:
            if flags&1 and va<=start and start+0x180<=va+size:
                raw=unity[off+start-va:off+start-va+0x180]
                ref["context"]=[f"{i.address:#x}: {i.mnemonic} {i.op_str}" for i in n.cs.disasm(raw,start)]
                break
    # The preceding audit recovered three distinct property-ID storage
    # addresses and the keyword descriptor. Verify their initialization
    # sequences against the original ELF before following accesses.
    def unity_read(addr,size):
        for off,va,fs,flags in unity_segments:
            if flags&1 and va<=addr and addr+size<=va+fs:
                return unity[off+addr-va:off+addr-va+size]
        raise ValueError(hex(addr))
    registration_sites=[
        (0x529f18,0x1387af,0x11c6490,"SOFTPARTICLES_ON",0x529f28,"stp","x9, x10, [x8]"),
        (0x95c2bc,0xe00aa,0x11f8010,"_CameraDepthTexture",0x95c2cc,"bl","#0x52f574"),
        (0x975b9c,0xfd07f,0x11f8c4c,"_CameraDepthTexture",0x975bac,"bl","#0x52f574"),
        (0x95c0bc,0xfd07f,0x11f7f08,"_CameraDepthTexture",0x95c0d0,"bl","#0x52f574")]
    registrations=[]
    for pc,token,slot,name,end,mn,ops in registration_sites:
        assert any(int(x["pc"],16)==pc and int(x["address"],16)==token for x in indirect["references"])
        ins=list(detail_cs.disasm(unity_read(end,4),end))
        assert len(ins)==1 and (ins[0].mnemonic,ins[0].op_str)==(mn,ops)
        start=pc-4
        registrations.append({"name":name,"token_address":hex(token),"storage_address":hex(slot),
            "registration_pc":hex(pc),"instructions":[f"{i.address:#x}: {i.mnemonic} {i.op_str}" for i in n.cs.disasm(unity_read(start,end-start+4),start)]})
    globals_refs=engine_depth_indirect_refs(unity_view,[{"va":hex(v[2])} for v in registration_sites],detail_cs,global_access=True)
    # Store every recovered access, but keep console output focused on
    # direct access to the four registered storage locations.
    for ref in globals_refs["references"]:
        pc=int(ref["pc"],16)
        start=pc-0x70
        try:raw=unity_read(start,0x1c0)
        except ValueError:continue
        ref["context"]=[f"{i.address:#x}: {i.mnemonic} {i.op_str}" for i in n.cs.disasm(raw,start)]
    quality_serialization=[]
    for pc,offset in ((0xb7e2f0,0x90),(0xb7caa4,0x90)):
        ins=list(detail_cs.disasm(unity_read(pc,4),pc))
        assert len(ins)==1 and ins[0].mnemonic=="add" and ins[0].op_str.endswith("x20, #0x90")
        quality_serialization.append({"pc":hex(pc),"field_offset":offset,"instruction":ins[0].op_str})
    engine_depth_storage={"registrations":registrations,"accesses":globals_refs,
        "quality_serialization":quality_serialization,"runtime_activation_verified":False}
    save(out/"unity_depth_storage.json",engine_depth_storage)
    emit("RF_UNITY_DEPTH_STORAGE",{"registrations":registrations,"quality_serialization":quality_serialization,
        "reference_count":len(globals_refs["references"]),"runtime_activation_verified":False})
    for row in globals_refs["references"][:120]:emit("RF_UNITY_DEPTH_STORAGE_ACCESS",row)
    # A conditional camera-depth property binding was found in the prior
    # audit. The byte at returned_object+0x448 is NOT assumed to be the
    # serialized QualitySettings softParticles byte at offset 0x90.
    binding_gate=[]
    gate_rule={0x970f34:("bl","#0x51651c"),0x970f38:("ldrb","w8, [x0, #0x448]"),
        0x970f3c:("cbz","w8, #0x970fb4"),0x970f4c:("ldr","w8, [x8, #0xc4c]"),
        0x970f7c:("bl","#0x50f6d8"),0x970fb0:("bl","#0x50f6d8")}
    for pc,expected in gate_rule.items():
        raw=unity_read(pc,4)
        ins=list(detail_cs.disasm(raw,pc))
        assert len(ins)==1 and (ins[0].mnemonic,ins[0].op_str)==expected,hex(pc)
        binding_gate.append({"pc":hex(pc),"bytes":raw.hex(),"mnemonic":expected[0],"operands":expected[1]})
    # Recover the producer and consumer windows, including all direct
    # callers of the producer. Do not assign semantics to a field by offset.
    unity_windows=[
        (0x51651c,0x100,"binding_state_provider"),
        (0x970d40,0x300,"conditional_depth_binding_predecessors"),
        (0x970f08,0x200,"conditional_depth_binding"),
        (0x50f6d8,0x200,"conditional_property_consumer"),
        (0x50efe8,0x180,"other_property_consumer"),
        (0x93e280,0x280,"alternate_depth_binding_predecessors"),
        (0x50e8d0,0x100,"initial_property_consumer"),
        (0x506fe0,0x100,"property_reset_candidate")]
    binding_regions=[]
    for addr,size,label in unity_windows:
        raw=unity_read(addr,size)
        binding_regions.append({"label":label,"address":hex(addr),"sha256":sha(raw),
            "assembly":[f"{i.address:#x}: {i.mnemonic} {i.op_str}" for i in n.cs.disasm(raw,addr)]})
    unity_native=Native.__new__(Native)
    unity_native.elf,unity_native.segments=unity,unity_segments
    provider_calls=unity_native.callers({0x51651c})
    field_accesses=[]
    # Restrict to direct calls followed by a load from the returned X0.
    # Wider aliases and setters are investigated separately.
    for call in provider_calls:
        pc=int(call["pc"],16)
        try:raw=unity_read(pc,0x40)
        except ValueError:continue
        ins=list(detail_cs.disasm(raw,pc))
        for i in ins[1:]:
            if i.mnemonic.startswith(("b","cb","tb","ret")):break
            if i.mnemonic in ("ldrb","strb") and "[x0, #0x448]" in i.op_str:
                field_accesses.append({"call":call,"field_pc":hex(i.address),
                    "assembly":[f"{v.address:#x}: {v.mnemonic} {v.op_str}" for v in ins]})
                break
            _,written=i.regs_access()
            if any(i.reg_name(v) in ("x0","w0") for v in written):break
    gate_report={"gate_instructions":binding_gate,"provider_call_count":len(provider_calls),
        "direct_field_accesses":field_accesses,"regions":binding_regions,
        "field_semantics_verified":False,"runtime_activation_verified":False}
    save(out/"unity_depth_binding_gate.json",gate_report)
    emit("RF_UNITY_BINDING_GATE",{"gate_instructions":binding_gate,
        "provider_call_count":len(provider_calls),"direct_field_access_count":len(field_accesses),
        "field_semantics_verified":False})
    for row in binding_regions:emit("RF_UNITY_BINDING_REGION",row)
    for row in field_accesses[:60]:emit("RF_UNITY_BINDING_FIELD_ACCESS",row)
    # Provider is a three-instruction getter for a global pointer. Trace
    # its initialization separately from QualitySettings serialization.
    provider_rule={0x51651c:("adrp","x8, #0x11c5000"),
        0x516520:("ldr","x0, [x8, #0xd00]"),0x516524:("ret","")}
    for pc,expected in provider_rule.items():
        ins=list(detail_cs.disasm(unity_read(pc,4),pc))
        assert len(ins)==1 and (ins[0].mnemonic,ins[0].op_str)==expected,hex(pc)
    provider_global=engine_depth_indirect_refs(unity_view,[{"va":"0x11c5d00"}],detail_cs,global_access=True)
    for row in provider_global["references"]:
        pc=int(row["pc"],16)
        try:raw=unity_read(pc-0x40,0x140)
        except ValueError:continue
        row["context"]=[f"{i.address:#x}: {i.mnemonic} {i.op_str}" for i in n.cs.disasm(raw,pc-0x40)]
    # Locate stores covering offset 0x448 (including wider writes).
    # Offset matches alone cannot establish the base object's identity.
    stores=[]
    for off,va,size,flags in unity_segments:
        if not flags&1:continue
        words=np.frombuffer(unity,dtype="<u4",count=size//4,offset=off)
        for mask,opcode,width in ((0xffc00000,0x39000000,1),
            (0xffc00000,0x79000000,2),(0xffc00000,0xb9000000,4),
            (0xffc00000,0xf9000000,8),(0xffc00000,0x3d800000,16)):
            offset=((words>>10)&0xfff)*width
            hits=np.flatnonzero(((words&mask)==opcode)&(offset<=0x448)&(offset+width>0x448))
            for i in hits.tolist():
                pc=va+i*4
                raw=unity_read(pc,4)
                ins=list(n.cs.disasm(raw,pc))
                if len(ins)!=1:continue
                try:context=unity_read(pc-0x50,0x94)
                except ValueError:continue
                stores.append({"pc":hex(pc),"width":width,"offset":int(offset[i]),
                    "instruction":f"{ins[0].mnemonic} {ins[0].op_str}",
                    "base_identity_verified":False,
                    "context":[f"{v.address:#x}: {v.mnemonic} {v.op_str}" for v in n.cs.disasm(context,pc-0x50)]})
    # Prioritize byte stores and nearby global-getter calls, but retain all.
    stores.sort(key=lambda v:(not any("bl #0x51651c" in t for t in v["context"]),v["width"]!=1,int(v["pc"],16)))
    prepare_rule={0x970e34:("ldrb","w8, [x0, #0x448]"),
        0x970e38:("cbz","w8, #0x970ee4"),0x970e40:("tbnz","w8, #0, #0x970e64"),
        0x970e4c:("cmp","w8, #1"),0x970e54:("ldr","w8, [x9, #0xb8]"),
        0x970e5c:("cset","w8, ne"),0x970e6c:("ldr","w9, [x9, #0x50c]"),
        0x970e70:("and","w7, w9, #1"),0x970e74:("tbnz","w8, #0, #0x970e7c"),
        0x970e78:("cbz","w7, #0x970ee4"),0x970ea8:("bl","#0x977fdc")}
    prepare_evidence=[]
    for pc,expected in prepare_rule.items():
        raw=unity_read(pc,4)
        ins=list(detail_cs.disasm(raw,pc))
        assert len(ins)==1 and (ins[0].mnemonic,ins[0].op_str)==expected,hex(pc)
        prepare_evidence.append({"pc":hex(pc),"bytes":raw.hex(),"mnemonic":expected[0],"operands":expected[1]})
    extra_windows=[(0x516528,0x300,"global_state_constructor_candidate"),
        (0x977fdc,0x300,"depth_preparation_target"),(0x973a20,0x160,"alternate_depth_gate"),
        (0x93f690,0x200,"depth_request_mask_logic"),(0x7d261c,0x100,"capability_mask_candidate")]
    extra_regions=[]
    for addr,size,label in extra_windows:
        raw=unity_read(addr,size)
        extra_regions.append({"label":label,"address":hex(addr),"sha256":sha(raw),
            "assembly":[f"{i.address:#x}: {i.mnemonic} {i.op_str}" for i in n.cs.disasm(raw,addr)]})
    producer_report={"global_pointer":"0x11c5d00","global_accesses":provider_global,"offset_store_candidates":stores,
        "prepare_gate":prepare_evidence,"regions":extra_regions,
        "field_semantics_verified":False,"quality_link_verified":False}
    save(out/"unity_depth_state_producer.json",producer_report)
    emit("RF_UNITY_STATE_PRODUCER",{"global_pointer":"0x11c5d00","global_access_count":len(provider_global["references"]),
        "offset_store_count":len(stores),"prepare_gate":prepare_evidence,
        "field_semantics_verified":False,"quality_link_verified":False})
    for row in provider_global["references"][:60]:emit("RF_UNITY_STATE_GLOBAL_ACCESS",row)
    for row in stores[:60]:emit("RF_UNITY_STATE_STORE_CANDIDATE",row)
    for row in extra_regions:emit("RF_UNITY_STATE_REGION",row)
    # Inspect the two hardware-looking writes recovered by the previous
    # audit. Keep their base provenance separate from the identical
    # offsets found in unrelated objects.
    capability_regions=[]
    cap_windows=[
        (0xa06000,0x300,"capability_writer_A_predecessors"),
        (0xa06260,0x300,"capability_writer_A"),
        (0xa064d0,0x120,"capability_writer_A_alternate"),
        (0xa09350,0x100,"capability_writer_A_false_branch"),
        (0xa17c44,0x80,"capability_query_A"),
        (0xa17c60,0x80,"capability_query_B"),
        (0xa72100,0x300,"capability_writer_B_predecessors"),
        (0xa72380,0x200,"capability_writer_B"),
        (0xa62750,0x100,"capability_query_C"),
        (0x516528,0x228,"global_state_constructor_complete_candidate")]
    def unity_data(addr,size):
        for off,va,fs,flags in unity_segments:
            if va<=addr and addr+size<=va+fs:
                return unity[off+addr-va:off+addr-va+size]
        raise ValueError(hex(addr))
    for addr,size,label in cap_windows:
        raw=unity_read(addr,size)
        ins=list(detail_cs.disasm(raw,addr))
        # Recover literal strings from adjacent ADRP+ADD pairs, only
        # where the referenced bytes are printable and NUL terminated.
        strings=[]
        for i,j in zip(ins,ins[1:]):
            if i.mnemonic!="adrp" or j.mnemonic!="add":continue
            a=i.op_str.split(", ");b=j.op_str.split(", ")
            if len(a)!=2 or len(b)!=3 or a[0]!=b[1] or not b[2].startswith("#"):continue
            try:target=int(a[1].lstrip("#"),0)+int(b[2].lstrip("#"),0)
            except ValueError:continue
            try:rawstr=unity_data(target,192).split(b"\x00",1)[0]
            except ValueError:continue
            if len(rawstr)>=4 and all(32<=v<127 for v in rawstr):
                strings.append({"pc":hex(i.address),"address":hex(target),"text":rawstr.decode("ascii")})
        capability_regions.append({"label":label,"address":hex(addr),"sha256":sha(raw),
            "assembly":[f"{i.address:#x}: {i.mnemonic} {i.op_str}" for i in ins],"strings":strings})
    # In both candidate writers capture the exact last instructions.
    # These are local data-flow identities, not yet proven global writes.
    capability_words={0xa062a8:("strb","w8, [x27, #0x447]"),
        0xa062c8:("cbz","w8, #0xa062dc"),0xa062cc:("ldrb","w8, [x27, #0x59c]"),
        0xa062d4:("cset","w8, eq"),0xa062d8:("and","w8, w0, w8"),
        0xa062dc:("strb","w8, [x27, #0x448]"),
        0xa723b0:("bl","#0xa62750"),0xa723b8:("cbz","w1, #0xa723e0"),
        0xa723d0:("blr","x8"),0xa723d4:("ldr","w8, [sp, #0x484]"),
        0xa723d8:("and","w8, w8, #1"),0xa723e0:("mov","w8, wzr"),
        0xa723e4:("strb","w8, [x20, #0x448]")}
    capability_evidence=[]
    for pc,expected in capability_words.items():
        raw=unity_read(pc,4)
        ins=list(detail_cs.disasm(raw,pc))
        assert len(ins)==1 and (ins[0].mnemonic,ins[0].op_str)==expected,hex(pc)
        capability_evidence.append({"pc":hex(pc),"bytes":raw.hex(),"mnemonic":expected[0],"operands":expected[1]})
    # Find plausible containing entry points by scanning backwards for
    # frame prologues; confirm direct incoming branches, do not declare
    # an entry solely from the presence of a stack instruction.
    entries={}
    for site in (0xa062dc,0xa723e4):
        start=site-0x6000
        raw=unity_read(start,0x6004)
        words=np.frombuffer(raw,dtype="<u4")
        candidates=[]
        for i in np.flatnonzero(((words&0xffc003ff)==0xd10003ff)|
                               ((words&0xffc07fff)==0xa9807bfd)).tolist():
            candidates.append(start+4*i)
        calls=unity_native.callers(set(candidates))
        for call in calls:
            entry=int(call["target"],16)
            entries.setdefault((site,entry),[]).append(call)
    enclosing=[]
    for (site,entry),calls in sorted(entries.items(),key=lambda v:(v[0][0],-v[0][1])):
        raw=unity_read(entry,0x100)
        enclosing.append({"writer":hex(site),"entry_candidate":hex(entry),"incoming":calls[:20],
            "distance":site-entry,"assembly":[f"{v.address:#x}: {v.mnemonic} {v.op_str}" for v in n.cs.disasm(raw,entry)]})
    cap_report={"instructions":capability_evidence,"regions":capability_regions,
        "enclosing_entry_candidates":enclosing,"global_base_proven":False,
        "device_feature_mapping_verified":False}
    save(out/"unity_depth_capability_init.json",cap_report)
    emit("RF_UNITY_CAPABILITY_INIT",{"instructions":capability_evidence,"entry_count":len(enclosing),
        "global_base_proven":False,"device_feature_mapping_verified":False})
    for row in capability_regions:emit("RF_UNITY_CAPABILITY_REGION",row)
    for site in (0xa062dc,0xa723e4):
        for row in [v for v in enclosing if v["writer"]==hex(site)][:8]:emit("RF_UNITY_CAPABILITY_ENTRY",row)
    # Resolve actual extension names from the original GL capability
    # table. The indexed pointer table is read from the ELF, never from
    # a guessed enum in another version of Unity.
    gl_indices=[0x83,0x64,0x9b,0xc,0x8c,0x45]
    # Include every immediate argument in the local depth capability
    # branch, preserving the original index and query kind.
    ins=list(detail_cs.disasm(unity_read(0xa06260,0x80),0xa06260))
    for i,j in zip(ins,ins[1:]):
        if i.mnemonic=="mov" and i.op_str.startswith("w0, #") and j.mnemonic=="bl" and j.op_str=="#0xa17c44":
            gl_indices.append(int(i.op_str.split("#")[1],0))
    # Android ELF RELA entries may supply the pointer only at load time.
    # Resolve relative relocations by exact slot; never use a host pointer.
    relative={}
    shoff=struct.unpack_from("<Q",unity,40)[0]
    shentsize,shnum=struct.unpack_from("<HH",unity,58)
    for i in range(shnum):
        _,typ,_,_,off,size,_,_,_,entsize=struct.unpack_from("<IIQQQQIIQQ",unity,shoff+i*shentsize)
        if typ!=4 or entsize!=24 or off+size>len(unity):continue
        for address,info,addend in struct.iter_unpack("<QQq",unity[off:off+size-size%24]):
            if info==1027:relative[address]=addend
    gl_table=[]
    for index in sorted(set(gl_indices)):
        slot=0x1150730+8*index
        try:
            ptr=relative.get(slot)
            if ptr is None:ptr=struct.unpack("<Q",unity_data(slot,8))[0]
            # The original accessor passes pointer+1 to its extension-name query.
            raw=unity_data(ptr+1,192).split(b"\x00",1)[0]
            if not raw or any(v<32 or v>=127 for v in raw):raise ValueError("unresolved literal")
            gl_table.append({"index":index,"slot":hex(slot),"pointer":hex(ptr),"name":raw.decode("ascii"),"relative_relocation":slot in relative})
        except (ValueError,struct.error):
            gl_table.append({"index":index,"slot":hex(slot),"name":None})
    # Recover direct argument provenance for the backend A writer.
    provenance_windows=[
        (0xa02eb0,0x180,"gl_backend_caller"),(0xa0330c,0x100,"gl_backend_entry"),
        (0xa06230,0x100,"gl_depth_flag_expression"),(0xa064d0,0x100,"gl_version_alternate"),
        (0xa09350,0x100,"gl_extension_alternate"),(0xa17c74,0x20,"gl_extension_name_accessor"),
        (0xa713e0,0x6c,"backend_B_caller"),(0xa7144c,0xc0,"backend_B_entry"),
        (0xa72380,0x90,"backend_B_depth_flag_expression"),(0xa62750,0x20,"backend_B_query_accessor")]
    provenance=[]
    for addr,size,label in provenance_windows:
        raw=unity_read(addr,size)
        provenance.append({"label":label,"address":hex(addr),"sha256":sha(raw),
            "assembly":[f"{i.address:#x}: {i.mnemonic} {i.op_str}" for i in n.cs.disasm(raw,addr)]})
    # Collect writes to the extension bitset itself, including word stores.
    extension_slots=[{"va":hex(0x1202f88+4*i)} for i in range(6)]
    extension_access=engine_depth_indirect_refs(unity_view,extension_slots,detail_cs,global_access=True)
    for row in extension_access["references"]:
        pc=int(row["pc"],16)
        try:raw=unity_read(pc-0x40,0xc0)
        except ValueError:continue
        row["context"]=[f"{i.address:#x}: {i.mnemonic} {i.op_str}" for i in n.cs.disasm(raw,pc-0x40)]
    backend_report={"gl_extension_table":gl_table,"regions":provenance,
        "extension_bitset_accesses":extension_access,"global_base_proven":False,
        "device_feature_mapping_verified":False}
    # Both callers pass the singleton returned by 0x51651c into their
    # respective backend initialization functions. Verify exact register flow.
    base_rules={0xa02ed0:("bl","#0x51651c"),0xa02ed4:("mov","x21, x0"),
        0xa02f60:("mov","x1, x21"),0xa02f68:("bl","#0xa0330c"),
        0xa0334c:("mov","x27, x1"),0xa7141c:("bl","#0x51651c"),
        0xa71424:("bl","#0xa7144c"),0xa71494:("mov","x20, x0")}
    base_evidence=[]
    for pc,expected in base_rules.items():
        raw=unity_read(pc,4)
        ins=list(detail_cs.disasm(raw,pc))
        assert len(ins)==1 and (ins[0].mnemonic,ins[0].op_str)==expected,hex(pc)
        base_evidence.append({"pc":hex(pc),"bytes":raw.hex(),"mnemonic":expected[0],"operands":expected[1]})
    backend_report["caller_argument_evidence"]=base_evidence
    backend_report["global_base_proven_at_entry"]=True
    backend_report["local_gate_expression"]={"gl":"flag_447 && flag_584 && !flag_59c",
        "backend_B":"query_present && (query_word & 1) != 0",
        "quality_link_verified":False,"live_register_preservation_requires_full_control_flow":True}
    emit("RF_DEPTH_BACKEND_GATE",backend_report["local_gate_expression"])
    save(out/"unity_depth_backend_provenance.json",backend_report)
    emit("RF_GL_DEPTH_EXTENSIONS",gl_table)
    for row in provenance:emit("RF_DEPTH_BACKEND_PROVENANCE",row)
    emit("RF_GL_EXTENSION_ACCESS_COUNT",len(extension_access["references"]))
    for row in extension_access["references"][:40]:emit("RF_GL_EXTENSION_ACCESS",row)
    # Search for a real game-side quality selection, including stripped
    # wrappers and configuration strings. Serialized quality is not runtime.
    quality_pattern=re.compile(r"quality|softparticles|graphicslevel|graphicsettings|graphicssettings|devicequality",re.I)
    quality_literals=[]
    for i in range(n.sections[0][1]//8):
        try:value=n.literal(i)
        except (ValueError,UnicodeError,struct.error):continue
        if len(value)<=256 and quality_pattern.search(value):
            quality_literals.append({"index":i,"value":value})
    quality_names={}
    for label,blob in (("il2cpp",n.elf),("unity",unity),("metadata",n.metadata)):
        rows=[]
        for match in re.finditer(rb"[ -~]{4,200}\x00",blob):
            value=match.group()[:-1].decode("ascii")
            if quality_pattern.search(value):
                rows.append({"offset":hex(match.start()),"name":value})
        quality_names[label]=rows
    quality_configs=[]
    for entry in z.infolist():
        if entry.file_size>8*1024*1024 or not entry.filename.lower().endswith((".xml",".json",".txt",".ini",".cfg")):continue
        try:raw=z.read(entry).decode("utf-8-sig")
        except (UnicodeError,ValueError):continue
        if not quality_pattern.search(raw):continue
        snippets=[]
        for match in quality_pattern.finditer(raw):
            lo=max(0,match.start()-100);hi=min(len(raw),match.end()+100)
            snippets.append(raw[lo:hi])
            if len(snippets)>=30:break
        quality_configs.append({"entry":entry.filename,"matches":snippets})
    quality_report={"metadata_literals":quality_literals,"native_names":quality_names,
        "configs":quality_configs,"runtime_selection_verified":False}
    save(out/"original_quality_selection.json",quality_report)
    emit("RF_QUALITY_SELECTION_LITERALS",quality_literals[:100])
    for label,rows in quality_names.items():emit("RF_QUALITY_SELECTION_NAMES",{"binary":label,"count":len(rows),"names":rows[:100]})
    for row in quality_configs[:30]:emit("RF_QUALITY_SELECTION_CONFIG",row)
    # Resolve exact game-side graphics configuration, without exposing
    # unrelated player save fields. Game HIGH is not Unity tier 4 or 5.
    base="assets/sfml_data/mod/gamedata/"
    device_bytes=z.read(base+"devices.xml")
    settings_bytes=z.read(base+"internalSettings.xml")
    user_bytes=z.read(base+"usersDefault.xml")
    devices=ET.fromstring(device_bytes)
    settings=ET.fromstring(settings_bytes)
    user=ET.fromstring(user_bytes).find("CurrentUser")
    def xml_record(node):
        return {"tag":node.tag,"attributes":dict(node.attrib),
                "children":[xml_record(child) for child in node]}
    conditions=devices.find("QualityConditions")
    options=settings.find("QualityOptions")
    assert conditions is not None and options is not None and user is not None
    game_quality={"device_config_sha256":sha(device_bytes),
        "settings_config_sha256":sha(settings_bytes),
        "quality_conditions":xml_record(conditions),
        "quality_options":xml_record(options),
        "default_graphics_settings":user.get("GraphicsSettings"),
        "default_textures_quality":user.get("TexturesQuality"),
        "default_locations_quality":user.get("LocationsQuality"),
        "unity_tier_mapping_verified":False}
    # IL2CPP metadata literal tokens are encoded as 0xa0000001 | index<<1.
    # Scan file-backed data for these exact tokens, then follow pointer
    # slots to the adjacent native ADRP/LDR pairs verified by Native.refs.
    wanted={"GraphicsSettings","QualityCondition","QualityConditions","QualityOptions",
        "TexturesQuality","LocationsQuality","Settings_Graphics_Quality",
        "QualityOption::getOptionFromString - unknown type: {0}",
        "QualityOption::turnOption - unknown type: {0}"}
    token_index={0xa0000001|(v["index"]<<1):v for v in quality_literals if v["value"] in wanted}
    token_addresses={}
    for off,va,fs,flags in n.segments:
        if flags&1:continue
        aligned=(-va)%8
        words=np.frombuffer(n.elf,dtype="<u8",offset=off+aligned,count=max(0,(fs-aligned)//8))
        for i in np.flatnonzero(np.isin(words,list(token_index))).tolist():
            token_addresses[va+aligned+i*8]=token_index[int(words[i])]
    token_slots,_=engine_pointer_slots(n.elf,n.segments,set(token_addresses))
    literal_slot_candidates={addr:[token_addresses[target] for target,_ in sorted(values)]
        for addr,values in token_slots.items()}
    literal_xrefs=engine_depth_indirect_refs(n,[{"va":hex(addr)} for addr in literal_slot_candidates],
        detail_cs,global_access=True)["references"] if literal_slot_candidates else []
    confirmed=[]
    seen_refs=set()
    for ref in literal_xrefs:
        if ref["distance"]!=1 or ref["kind"]!="ADRP+LDR X":continue
        pc=int(ref["pc"],16)
        if pc in seen_refs:continue
        for item in n.refs(pc,n.read(pc,8,True)):
            if item["literal"] not in wanted:continue
            seen_refs.add(pc)
            try:region=n.region(pc-0x40,"game_quality_literal_context",0x100)
            except ValueError:continue
            confirmed.append({"literal":item,"region":region})
    game_quality["literal_token_count"]=len(token_addresses)
    game_quality["literal_slot_count"]=len(literal_slot_candidates)
    game_quality["confirmed_native_xrefs"]=confirmed
    save(out/"game_graphics_quality_route.json",game_quality)
    emit("RF_GAME_QUALITY_CONFIG",{k:v for k,v in game_quality.items() if k!="confirmed_native_xrefs"})
    emit("RF_GAME_QUALITY_XREF_COUNT",len(confirmed))
    for row in confirmed[:80]:emit("RF_GAME_QUALITY_XREF",row)
    # Inspect the original option dispatcher, not a guessed mapping
    # from the three game modes to Unity's six internal tiers.
    quality_route_windows=[
        (0x31651b0,0x1a0,"quality_option_dispatch"),
        (0x3165348,0x180,"quality_condition_low"),
        (0x31659c0,0x190,"quality_option_name_parser"),
        (0x3165b3c,0x200,"quality_condition_name_parser"),
        (0x3316bf4,0xa0,"graphics_settings_reader"),
        (0x3317210,0x280,"user_graphics_settings_record"),
        (0x1eff254,0x140,"graphics_setting_value_parser"),
        (0x3547b10,0x200,"graphics_settings_menu"),
        (0x1cd6a68,0x180,"device_quality_condition"),
        (0x31c5420,0x190,"quality_condition_lookup")]
    quality_route_regions=[]
    for addr,size,label in quality_route_windows:
        try:quality_route_regions.append(n.region(addr,label,size))
        except ValueError:continue
    game_quality["native_route_regions"]=quality_route_regions
    save(out/"game_graphics_quality_route.json",game_quality)
    for row in quality_route_regions:emit("RF_GAME_QUALITY_ROUTE",row)
    # Trace the static field owner used by the option dispatcher, then
    # discriminate actual consumers from unrelated structs with equal offsets.
    # A verified slot load and static-field pointer are required in each window.
    owner_slot=0x40b4e58
    owner_ptr=struct.unpack("<Q",n.read(owner_slot,8))[0]
    owner_access=engine_depth_indirect_refs(n,[{"va":hex(owner_slot)},{"va":hex(owner_ptr)}],
        detail_cs,global_access=True)["references"]
    owner_regions=[]
    seen=set()
    for row in owner_access:
        pc=int(row["pc"],16)
        if pc in seen:continue
        seen.add(pc)
        try:
            region=n.region(pc-0x20,"quality_static_owner_context",0x180)
        except ValueError:continue
        accesses=[v for v in region["assembly"] if re.search(r"\[x\d+, #0x32[9a]\]",v)]
        if accesses:owner_regions.append({"reference":row,"accesses":accesses,"region":region})
    # Enumerate byte access instructions, including reads before conditional
    # skips. These are candidates unless the static owner is independently bound.
    byte_candidates=[]
    for off,va,fs,flags in n.segments:
        if not flags&1:continue
        words=np.frombuffer(n.elf,dtype="<u4",count=fs//4,offset=off)
        imm=(words>>10)&0xfff
        hits=np.flatnonzero((((words&0xffc00000)==0x39400000)|
                             ((words&0xffc00000)==0x39000000))&np.isin(imm,[0x329,0x32a]))
        for i in hits.tolist():
            pc=va+i*4
            try:region=n.region(pc-0x40,"quality_flag_byte_access",0x100)
            except ValueError:continue
            byte_candidates.append({"pc":hex(pc),"offset":hex(int(imm[i])),
                "operation":"read" if int(words[i])&0xffc00000==0x39400000 else "write",
                "owner_slot_nearby":any(abs(int(v["pc"],16)-pc)<=0x80 for v in owner_access),
                "region":region})
    byte_candidates.sort(key=lambda v:(not v["owner_slot_nearby"],v["operation"]!="read",int(v["pc"],16)))
    consumers={"owner_slot":hex(owner_slot),"owner_pointer":hex(owner_ptr),
        "owner_access_count":len(owner_access),"owner_contexts":owner_regions,
        "byte_candidates":byte_candidates,"consumer_identity_verified":False}
    save(out/"game_quality_consumers.json",consumers)
    emit("RF_GAME_QUALITY_CONSUMERS",{"owner_slot":hex(owner_slot),"owner_pointer":hex(owner_ptr),
        "owner_access_count":len(owner_access),"owner_context_count":len(owner_regions),
        "byte_candidate_count":len(byte_candidates),"consumer_identity_verified":False})
    for row in owner_regions[:50]:emit("RF_GAME_QUALITY_OWNER_CONTEXT",row)
    for row in byte_candidates[:70]:emit("RF_GAME_QUALITY_FLAG_CANDIDATE",row)
    depth_tokens={}
    for label,blob in (("il2cpp",n.elf),("unity",unity),("metadata",n.metadata)):
        depth_tokens[label]={}
        for token in (b"depthTextureMode",b"DepthTextureMode",b"_CameraDepthTexture",b"SOFTPARTICLES_ON",b"softParticles",b"SoftParticles"):
            hits=[hex(m.start()) for m in re.finditer(re.escape(token),blob)]
            depth_tokens[label][token.decode("ascii")]={"count":len(hits),"offsets":hits[:128]}
    report={"native_sha256":NATIVE_SHA,"metadata_sha256":METADATA_SHA,"regions":regions,"callers":callers,
        "il2cpp_icall_strings":icalls,"unity_sha256":sha(unity),"unity_icall_strings":unity_strings,
        "layer_dispatch_trace":trace,"material_wrapper_candidates":wrapper_trace,"depth_token_occurrences":depth_tokens,
        "layer_z_rule":layer_z_rule,"unity_depth_refs":unity_depth_refs,"unity_depth_indirect":indirect,
        "unity_depth_storage_report":"unity_depth_storage.json",
        "opaque_material_route":opaque_route,"opaque_factory_trace":factory_trace,
        "limitations":["Disassembly windows without known method length are not complete functions.",
                       "Direct BL/B callers, adjacent metadata literal loads and internal-call string references; no inferred runtime assignment."]}
    save(out/"native_rendering.json",report)
    for row in regions:
        emit("RF_NATIVE_REGION",row if row["length"]<=0x300 else {k:v for k,v in row.items() if k!="assembly"})
    emit("RF_NATIVE_CALLERS",callers)
    emit("RF_RENDER_ICALLS",{"il2cpp":icalls,"unity":unity_strings})
    for row in trace:emit("RF_LAYER_DISPATCH_TRACE",row)
    for row in wrapper_trace:
        emit("RF_MATERIAL_WRAPPER",{"candidate":row["candidate"],"strings":row["strings"],
            "incoming_count":row["incoming_count"],"incoming":row["incoming"][:30],"context":row["context"]})
    emit("RF_DEPTH_TOKENS",depth_tokens)
    emit("RF_LAYER_Z_RULE",layer_z_rule)
    emit("RF_OPAQUE_MATERIAL_ROUTE",opaque_route)
    for row in factory_trace:emit("RF_OPAQUE_FACTORY_TARGET",row)
    emit("RF_UNITY_DEPTH_REFS",unity_depth_refs)
    emit("RF_UNITY_DEPTH_POINTERS",{k:v for k,v in indirect.items() if k!="references"})
    for row in indirect["references"]:emit("RF_UNITY_DEPTH_XREF",row)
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
        "depth_related_fields":{k:v for k,v in q.items() if "depth" in k.lower() or "renderingpath" in k.lower()},
        "serialized_keys":sorted(q),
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
    shader_rows={};material_rows=[];renderer_rows=[];cameras=[];quality=[];errors=[];inventory=[]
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
                    if typ not in ("Shader","Material","Camera","QualitySettings","SpriteRenderer","MeshRenderer","ParticleSystemRenderer","SkinnedMeshRenderer"):continue
                    counts[typ]=counts.get(typ,0)+1
                    try:
                        if typ=="Shader":
                            q=obj.read_typetree()
                            state=source_pass_state(q)
                            name=state.get("name") or ""
                            if not name:continue
                            row={"entry":entry,"cab":cab,"id":obj.path_id,"sha256":sha(obj.get_raw_data()),"state":state}
                            shader_rows[(entry,str(cab),obj.path_id)]=row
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
                        elif typ in ("SpriteRenderer","MeshRenderer","ParticleSystemRenderer","SkinnedMeshRenderer"):
                            q=obj.read_typetree()
                            ptr=camera_pptr(q.get("m_GameObject"))
                            go=objects.get(ptr[1]) if ptr and ptr[0]==0 else None
                            name=go.read_typetree().get("m_Name") if go is not None and go.type.name=="GameObject" else None
                            ext=getattr(obj.assets_file,"externals",[])
                            renderer_rows.append({"entry":entry,"cab":cab,"id":obj.path_id,"type":typ,
                                "sha256":sha(obj.get_raw_data()),"game_object":name,"game_object_pptr":ptr,
                                "material_pptrs":[camera_pptr(v) for v in q.get("m_Materials",[])],
                                "externals":[str(getattr(v,"path","")).replace("\\","/") for v in ext],
                                "sprite_pptr":camera_pptr(q.get("m_Sprite")),"mesh_pptr":camera_pptr(q.get("m_Mesh")),
                                "enabled":q.get("m_Enabled"),"runtime_assignment_verified":False})
                        elif typ=="Camera":cameras.append(decode_camera(entry,obj,objects))
                        elif typ=="QualitySettings":
                            q=obj.read_typetree()
                            quality.append({"entry":entry,"id":obj.path_id,"sha256":sha(obj.get_raw_data()),
                                "current":q.get("m_CurrentQuality"),"platform_defaults":q.get("m_PerPlatformDefaultQuality"),
                                "platform_fields":{k:v for k,v in q.items() if "platform" in k.lower()},"serialized_keys":sorted(q),
                                "levels":[{"name":v.get("name"),"softParticles":v.get("softParticles")} for v in q.get("m_QualitySettings",[])]})
                    except Exception as exc:errors.append({"entry":entry,"cab":cab,"id":obj.path_id,"type":typ,"error":str(exc)})
                if counts:inventory.append({"entry":entry,"cab":cab,"counts":counts})
        except Exception as exc:errors.append({"entry":entry,"error":str(exc)})
    # Resolve only a unique exact serialized-file/path-ID identity.
    # An external basename can equal the CAB name or the APK entry name.
    # Ambiguity, including built-in resource files missing from the APK, remains unresolved.
    def resolve(rows, owner, ptr, file_name):
        if not ptr or not ptr[1]:return None
        if ptr[0]==0:
            candidates=[v for v in rows if v["id"]==ptr[1] and v["entry"]==owner["entry"] and v["cab"]==owner["cab"]]
        elif file_name:
            candidates=[v for v in rows if v["id"]==ptr[1] and
                file_name in (str(v["cab"]).replace("\\","/").rsplit("/",1)[-1],PurePosixPath(v["entry"]).name)]
        else:candidates=[]
        return candidates[0] if len(candidates)==1 else None
    for renderer in renderer_rows:
        links=[]
        for ptr in renderer["material_pptrs"]:
            external=renderer["externals"]
            file_name=external[ptr[0]-1].rsplit("/",1)[-1] if ptr and 0<ptr[0]<=len(external) else None
            candidate=resolve(material_rows,renderer,ptr,file_name)
            links.append({"pptr":ptr,"external":file_name,
                "material":None if candidate is None else {k:candidate[k] for k in ("entry","cab","id","sha256","name")}})
        renderer["serialized_material_links"]=links
        if renderer["game_object"] in wanted_names or any(x["material"] and x["material"]["name"] in wanted_names for x in links):
            emit("RF_RENDERER_BINDING",renderer)
    resolved=0
    for row in material_rows:
        ptr=row["shader_pptr"]
        candidate=resolve(shader_rows.values(),row,ptr,row["shader_file"])
        # No name-only matching or fallback from a different serialized file.
        row["resolved_shader"]=None if candidate is None else {k:candidate[k] for k in ("entry","cab","id","sha256")}
        row["shader_name"]=None if candidate is None else candidate["state"]["name"]
        row["camera_depth_policy"]=source_camera_depth_policy(
            None if candidate is None else candidate["state"],row["queue"],row["floats"],row["ints"],row["disabled_passes"])
        if candidate:resolved+=1
        if row["name"] in wanted_names or row["name"] in atlas_names or any(k in (row["shader_name"] or "").lower() for k in ("sprite","opaque")):
            emit("RF_SOURCE_MATERIAL",row)
    report={"cameras":cameras,"quality":quality,"inventory":inventory,
        "materials":material_rows,"shaders":list(shader_rows.values()),"renderers":renderer_rows,"errors":errors,
        "resolved_materials":resolved,"runtime_assignment_verified":False}
    save(out/"asset_rendering.json",report)
    emit("RF_CAMERA_TRANSFORMS",cameras)
    emit("RF_QUALITY",quality)
    emit("RF_ASSET_SUMMARY",{"materials":len(material_rows),"shaders":len(shader_rows),"resolved_materials":resolved,
        "cameras":len(cameras),"quality_objects":len(quality),"renderers":len(renderer_rows),
        "resolved_renderer_material_links":sum(x["material"] is not None for r in renderer_rows for x in r["serialized_material_links"]),
        "errors":errors[:30]})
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
        opaque_images=[{"layer":l["index"],"index":o["index"],"name":o["attributes"].get("ClassName"),"attribute":o["attributes"].get("IsOpaque")} for l in rows for o in l["objects"] if o["type"]=="Image" and o["attributes"].get("IsOpaque")=="1"]
        opaque_shaders=[{"entry":v["entry"],"id":v["id"],"sha256":v["sha256"],"state":v["state"]} for v in assets["shaders"] if "opaque" in v["state"]["name"].lower()]
        opaque_report={"images":opaque_images,"candidate_shaders":opaque_shaders,"route":native["opaque_material_route"],"runtime_assignment_verified":False}
        save(args.out/"opaque_materials.json",opaque_report)
        emit("RF_OPAQUE_IMAGE_CANDIDATES",opaque_report)
        rule=native["layer_z_rule"]
        emit("RF_LAYER_Z_SEQUENCE",{"constructor_arguments":[rule["initial"]+i*rule["step"] for i in range(len(rows))],
            "world_z_verified":False,"xml_order_candidate":True})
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
