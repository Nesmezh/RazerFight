#!/usr/bin/env python3
"""Recover the exact serialized objects and LZ4 shader programs from the source APK.
Unity GLES/SPIR-V blobs are archival input, not a Bevy shader module."""
import collections, hashlib, json, math, re, struct, sys, zipfile
from pathlib import Path
import lz4.block
from probe import unpack
from serial import objects
R=Path(__file__).resolve().parents[1]
O=R/'source_data/shaders_preview20'; O.mkdir(exist_ok=True)
A=R/'assets/data'
def sha(b):return hashlib.sha256(b).hexdigest()
def u(b,o):return struct.unpack_from('<I',b,o)[0]
# Header offsets are tied to the exact SHA-256 of the three serialized objects.
HEADERS={683148379888368288:('TextMeshPro/Distance Field',8192),7030032868776217633:('TextMeshPro/Mobile/Distance Field',6024),-2565322298054266513:('Mesh/Colored',3412)}
inv=json.loads((R/'analysis/vfx_preview19_material_inventory.json').read_text());found=[];dojo={}
by_bundle=collections.defaultdict(list)
for i in inv:by_bundle[i['bundle']].append(i)
float_props=['_GradientShiftBottom','_GradientShiftMiddle','_GradientShiftTop','_TripleGradient']
vec_props=['_Color','_ModelsColor','_GradientColorBottom','_GradientColorMiddle','_GradientColorTop','_OutlineShift']
with zipfile.ZipFile(sys.argv[1]) as z:
 for bundle,entries in by_bundle.items():
  lookup={(i['cab'],i['path_id']):i for i in entries}
  for cab,raw in unpack(z.read(bundle)):
   if cab.endswith((b'.resource',b'.resS')):continue
   for p,c,d in objects(raw):
    i=lookup.get((cab.decode(),p))
    if not i:continue
    assert c==i['class'] and sha(d)==i['sha256'] and len(d)==i['bytes']
    stem=f'{c}_{p}'; fname=stem+'.bin'; (O/fname).write_bytes(d); rec={**i,'file':fname}
    if c==48:
     name,off=HEADERS[p];assert name.encode() in d
     n=u(d,off);off+=4; platforms=list(struct.unpack_from('<'+'I'*n,d,off));off+=4*n
     def nested():
      global off
      assert u(d,off)==n;off+=4;rows=[]
      for _ in range(n):
       count=u(d,off);off+=4;rows.append(list(struct.unpack_from('<'+'I'*count,d,off)));off+=4*count
      return rows
     offsets=nested();lengths=nested();sizes=nested();blen=u(d,off);off+=4;blob=d[off:off+blen];assert len(blob)==blen
     rec['name']=name;rec['programs']=[]
     for platform,oo,ll,ss in zip(platforms,offsets,lengths,sizes):
      assert len(oo)==len(ll)==len(ss)
      for j,(start,length,size) in enumerate(zip(oo,ll,ss)):
       assert start+length<=len(blob);decoded=lz4.block.decompress(blob[start:start+length],uncompressed_size=size);assert len(decoded)==size
       prog=f'{stem}_platform{platform}_{j}.bin';(O/prog).write_bytes(decoded)
       codes=[]
       for k,m in enumerate(re.finditer(rb'#ifdef VERTEX\n#version',decoded)):
        pos=m.start();l=u(decoded,pos-4);code=decoded[pos:pos+l]
        if len(code)!=l or b'#ifdef FRAGMENT' not in code or b'\x00' in code:continue
        try:text=code.decode('ascii')
        except UnicodeDecodeError:continue
        file=f'{stem}_platform{platform}_{j}_{k}.glsl';(O/file).write_bytes(code);codes.append({'file':file,'sha256':sha(code),'bytes':len(code)})
       rec['programs'].append({'platform':platform,'offset':start,'compressed_bytes':length,'bytes':size,'file':prog,'sha256':sha(decoded),'glsl':codes})
    elif 'LOCATIONS_DOJO' in bundle:
     def prop(key,count):
      kb=key.encode();hits=[m.start() for m in re.finditer(re.escape(kb),d) if m.start()>=4 and u(d,m.start()-4)==len(kb)];assert len(hits)==1,(key,hits)
      o=(hits[0]+len(kb)+3)//4*4; vals=list(struct.unpack_from('<'+'f'*count,d,o));assert all(math.isfinite(x) for x in vals);return vals[0] if count==1 else vals
     params={k:prop(k,1) for k in float_props};params.update({k:prop(k,4) for k in vec_props})
     start=(4+u(d,0)+3)//4*4;fi,pid=struct.unpack_from('<iq',d,start);assert fi==0 and pid==-2565322298054266513
     rec['shader_path_id']=pid;rec['properties']=params;dojo[i['name']]=params
    found.append(rec)
assert len(found)==25 and len(dojo)==9
# Only source-confirmed property data; mapping to gameplay location is separate.
(A/'original_dojo_materials_preview20.json').write_text(json.dumps(dojo,indent=2,sort_keys=True)+'\n')
(R/'analysis/original_shaders_preview20.json').write_text(json.dumps({'objects':found,'original_apk_sha256':hashlib.file_digest(open(sys.argv[1],'rb'),'sha256').hexdigest(),'runtime_notes':'Recovered exact GLES/Vulkan program blobs and original material objects. Mesh/Colored formula ported separately; original TMP programs are archived only. Battle glow material is a reconstructed Bevy pipeline, not original Unity program.'},indent=2)+'\n')
print('Recovered',len(found),'objects;',sum(len(x.get('programs',[])) for x in found),'program blobs;',sum(len(p['glsl']) for x in found for p in x.get('programs',[])),'GLSL programs;',len(dojo),'dojo presets')
