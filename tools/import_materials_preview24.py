#!/usr/bin/env python3
"""Recover serialized Material fields and exact local/external object links from APK."""
import json,struct,hashlib,math,sys,zipfile,io,re
import lz4.block
from pathlib import Path
from serial import objects
R=Path(__file__).resolve().parents[1]
O=R/'source_data/materials_preview24';A=R/'assets/materials_preview24'
sha=lambda b:hashlib.sha256(b).hexdigest()
class Reader:
 def __init__(self,b):self.b=b;self.p=0
 def get(self,f):
  vals=struct.unpack_from('<'+f,self.b,self.p);self.p+=struct.calcsize('<'+f);return vals[0] if len(vals)==1 else list(vals)
 def string(self):
  n=self.get('I');assert n<100000 and self.p+n<=len(self.b);v=self.b[self.p:self.p+n].decode();self.p=(self.p+n+3)&~3;return v
 def array(self,fn):
  n=self.get('I');assert n<100000;return [fn() for _ in range(n)]
 def mapping(self,fn):
  rows=self.array(lambda:(self.string(),fn()));assert len(dict(rows))==len(rows);return dict(rows)
 def ptr(self):return self.get('iq')
def parse(b):
 r=Reader(b);out={'name':r.string(),'shader':r.ptr(),'valid_keywords':r.array(r.string),'invalid_keywords':r.array(r.string),'lightmap_flags':r.get('I'),'instancing':r.get('B'),'double_sided_gi':r.get('B')};r.p=(r.p+3)&~3
 out['render_queue']=r.get('i');out['tags']=r.mapping(r.string);out['disabled_passes']=r.array(r.string)
 out['textures']=r.mapping(lambda:{'ptr':r.ptr(),'scale':r.get('2f'),'offset':r.get('2f')});out['ints']=r.mapping(lambda:r.get('i'));out['floats']=r.mapping(lambda:r.get('f'));out['colors']=r.mapping(lambda:r.get('4f'));out['texture_stacks']=r.array(lambda:[r.string(),r.string()]);assert r.p==len(b),(out['name'],r.p,len(b));return out
# Serialized file v22 header: parse through object table and external references.
def externals(b):
 r=Reader(b);r.p=48
 def c():
  n=b.index(0,r.p);s=b[r.p:n].decode();r.p=n+1;return s
 c();r.get('i');tree=r.get('?')
 for _ in range(r.get('i')):
  cls=r.get('i');r.get('?');r.get('h');r.p+=16+(16 if cls==114 else 0)
  if tree:
   nodes=r.get('i');strings=r.get('i');r.p+=nodes*32+strings;r.p+=4+4*struct.unpack_from('<i',b,r.p)[0]
 for _ in range(r.get('i')):r.p=(r.p+3)&~3;r.p+=24
 for _ in range(r.get('i')):r.get('i');r.p=(r.p+3)&~3;r.get('q')
 out=[]
 for _ in range(r.get('i')):c();r.p+=16;r.get('i');out.append(c())
 return out

def run(apk):
 O.mkdir(exist_ok=True);A.mkdir(exist_ok=True)
 inv=json.loads((R/'analysis/core_shaders_preview22.json').read_text());known={(x['source'],x['path_id']):x['name'] for x in inv['objects']};out=[]
 with zipfile.ZipFile(apk) as z:
  names=set(z.namelist());pre='assets/bin/Data/'
  for m in inv['material_inventory']:
   raw=z.read(m['source']);b=next(d for p,c,d in objects(raw) if p==m['path_id'] and c==21);assert sha(b)==m['sha256'];p=parse(b);assert p['name']==m['name'];ex=externals(raw)
   def resolve(ptr):
    f,pid=ptr
    if pid==0:return None
    if f<0 or f>len(ex):return {'unresolved':ptr}
    target=m['source'] if f==0 else pre+ex[f-1]
    if target==pre+'Library/unity default resources' and pre+'unity default resources' in names:target=pre+'unity default resources'
    if target not in names:return {'source':target,'path_id':pid,'unresolved':True}
    obj=next(((c,d) for i,c,d in objects(z.read(target)) if i==pid),None)
    if obj is None:return {'source':target,'path_id':pid,'unresolved':True}
    cls,d=obj;return {'source':target,'path_id':pid,'class':cls,'sha256':sha(d),'name':known.get((target,pid)) if cls==48 else Reader(d).string() if cls==28 else None}
   stem=m['source'].rsplit('/',1)[-1].replace(' ','_')+'_'+str(m['path_id']);(O/(stem+'.bin')).write_bytes(b)
   p.update(m);p['file']=stem+'.bin';p['external_files']=ex;p['shader_object']=resolve(p['shader'])
   for v in p['textures'].values():v['object']=resolve(v['ptr'])
   out.append(p)
  # Preserve linked shader objects, including previously uncatalogued UI shaders.
  for p in out:
   obj=p['shader_object']
   if obj and obj.get('class')==48:
    data=next(d for i,c,d in objects(z.read(obj['source'])) if i==obj['path_id'] and c==48)
    fname='shader_'+obj['sha256']+'.bin';(O/fname).write_bytes(data);obj['file']=fname
  # Exact serialized names and the position of the program table for this APK.
  new_names={'UIMasked':'UI/Default','UIBlur':'Custom/SimpleGrabPassBlur','ShopBottomPanelFader':'Custom/SimpleQuadGradient','LeguesDialogFader':'Custom/SimpleQuadGradient','Font Material':'GUI/Text Shader','Hole':'Custom/Unlit/Hole','UIMask':'UI/Default','Sprites-Default':'Sprites/Default','FrameDebuggerRenderTargetDisplay':'Hidden/FrameDebuggerRenderTargetDisplay'}
  programs={}
  for p in out:
   obj=p['shader_object'];name=obj.get('name') or new_names[p['name']];obj['name']=name
   if name not in new_names.values() or obj['sha256'] in programs:continue
   b=(O/obj['file']).read_bytes();nb=name.encode();pos=b.index(struct.pack('<I',len(nb))+nb)+4+len(nb);pos=(pos+3)&~3
   r=Reader(b);r.p=pos+20;platforms=r.array(lambda:r.get('I'));assert set(platforms)<={5,9,18} and 5 in platforms and 9 in platforms
   offsets,lengths,sizes=[r.array(lambda:r.array(lambda:r.get('I'))) for _ in range(3)];assert len(platforms)==len(offsets)==len(lengths)==len(sizes)
   count=r.get('I');blob=b[r.p:r.p+count];assert len(blob)==count
   rows=[]
   def save(fn,data):
    (O/fn).write_bytes(data);return {'file':fn,'sha256':sha(data),'bytes':len(data)}
   for platform,oo,ll,ss in zip(platforms,offsets,lengths,sizes):
    assert len(oo)==len(ll)==len(ss)
    for i,(off,le,sz) in enumerate(zip(oo,ll,ss)):
     assert off+le<=len(blob);decoded=lz4.block.decompress(blob[off:off+le],uncompressed_size=sz);assert len(decoded)==sz
     stem=obj['sha256'][:20]+f'_{platform}_{i}';rec={'platform':platform,**save(stem+'.bin',decoded),'glsl':[]}
     for k,m in enumerate(re.finditer(rb'#ifdef VERTEX\n#version',decoded)):
      pos=m.start();l=struct.unpack_from('<I',decoded,pos-4)[0];code=decoded[pos:pos+l]
      if len(code)!=l or b'#ifdef FRAGMENT' not in code or b'\x00' in code:continue
      code.decode('ascii');rec['glsl'].append(save(stem+f'_{k}.glsl',code))
     rows.append(rec)
   programs[obj['sha256']]={'name':name,'shader':obj,'programs':rows}
  (R/'analysis/shader_programs_preview24.json').write_text(json.dumps(list(programs.values()),indent=2)+'\n')
  (R/'analysis/materials_preview24.json').write_text(json.dumps(out,indent=2)+'\n')
  from import_ui import texture
  from PIL import Image
  modes={'Mobile/Particles/Additive':'additive','Mobile/Particles/Alpha Blended':'alpha','Legacy Shaders/Particles/Alpha Blended':'legacy_alpha'}
  profiles={};assets={}
  for p in out:
   mode=modes.get((p['shader_object'] or {}).get('name'))
   if not mode:continue
   tex=p['textures']['_MainTex'];obj=tex['object'];assert obj['class']==28 and tex['scale']==[1.,1.] and tex['offset']==[0.,0.]
   raw=next(d for i,c,d in objects(z.read(obj['source'])) if i==obj['path_id'] and c==28);assert sha(raw)==obj['sha256']
   im,fmt=texture(raw,{});im=im.convert('RGBA');fname=obj['sha256'][:24]+'.png';im.save(A/fname);path='materials_preview24/'+fname
   assets[path]={'source':obj,'size':list(im.size),'format':fmt,'sha256':sha((A/fname).read_bytes()),'rgba_sha256':sha(im.tobytes())}
   # Mobile ignores _TintColor; legacy GLES doubles the product with _TintColor.
   tint=p['colors']['_TintColor'] if mode=='legacy_alpha' else [1.,1.,1.,1.]
   assert mode!='legacy_alpha' or tint==[.5]*4 # equivalent to regular sprite multiplication for these two originals
   profiles[p['name']]={'mode':mode,'file':path,'size':list(im.size),'tint':tint}
  import xml.etree.ElementTree as ET
  arenas=json.loads((R/'assets/data/live_arenas.json').read_text());bindings=[]
  for key,arena in arenas.items():
   for o in arena['objects']:
    if not o.get('kind') or o['name'] not in profiles:continue
    pr=profiles[o['name']];root=ET.parse(R/'source_data/config/locations'/key/f'{key}_params.xml').getroot();xml=root.findall('Layer')[o['layer']][o['index']];assert xml.get('ClassName')==o['name'] and xml.tag in ('ParticleEffect','NewParticleEffect')
    if o['file']:
     old=Image.open(R/'assets'/o['file']).convert('RGBA');assert old.size==tuple(pr['size']) and sha(old.tobytes())==assets[pr['file']]['rgba_sha256'],(key,o['name'])
    bindings.append({'arena':key,'layer':o['layer'],'index':o['index'],'class':o['name'],'mode':pr['mode'],'previous_file':o['file'],'file':pr['file']})
  gradients={p['name']:{'color':p['colors']['_Color'],'mask':p['colors']['_Mask'],'params':[p['floats'][k] for k in ('_IsX','_Pow','_V1','_V2')]} for p in out if p['shader_object']['name']=='Custom/SimpleQuadGradient'}
  assert len(gradients)==2 and all(p['textures']['_MainTex']['ptr']==[0,0] for p in out if p['name'] in gradients)
  (R/'assets/data/ui_gradient_preview24.json').write_text(json.dumps(gradients,indent=2)+'\n')
  (R/'assets/data/materials_preview24.json').write_text(json.dumps(profiles,indent=2)+'\n')
  report={'materials':len(out),'shader_objects':len({p['shader_object']['sha256'] for p in out if p['shader_object'] and 'sha256' in p['shader_object']}),'profiles':len(profiles),'new_programs':sum(len(p['glsl']) for x in programs.values() for p in x['programs']),'new_shaders':len(programs),'textures':assets,'bindings':bindings,'notes':'Material -> shader/texture references exact; emitter -> material matched by exact XML class and existing pixel identity when present; not recovered Unity renderer component links. Legacy half tint doubles to one. Particle simulation remains reconstructed.'}
  (R/'analysis/materials_preview24_report.json').write_text(json.dumps(report,indent=2)+'\n')
  print('Runtime',len(profiles),'profiles',len(assets),'textures',len(bindings),'bindings')
 for p in out:print(p['name'],p['shader_object'],p['colors'].get('_TintColor'),p['textures'].get('_MainTex',{}).get('object'))
if __name__=='__main__':run(sys.argv[1])
