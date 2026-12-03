#!/usr/bin/env python3
"""Recover actual Unity 2022.3.62f2 particle prefabs from hashed core files.
Fixed layout inferred from the stripped objects, checked across all 35 prefabs.
Raw components preserved for subsequent module decoding. No claim of full Unity simulation.
"""
import sys,zipfile,struct,re,json,hashlib,math
from pathlib import Path
from serial import objects
from import_materials_preview24 import externals,parse
R=Path(__file__).resolve().parents[1]
sha=lambda x:hashlib.sha256(x).hexdigest()
u=lambda b,p:struct.unpack_from('<I',b,p)[0]
f=lambda b,p:struct.unpack_from('<f',b,p)[0]
def curve(d,p):
 m,a,b=struct.unpack_from('<Iff',d,p);assert m<=3 and all(math.isfinite(x) for x in (a,b));q=p+12;ks=[]
 for _ in range(2):
  n=u(d,q);assert n<100;q+=4;keys=[list(struct.unpack_from('<4fi2f',d,q+28*k)) for k in range(n)];q+=28*n;assert all(all(math.isfinite(x) for x in k) for k in keys);q+=12;ks.append(keys)
 return dict(mode=m,max=a,min=b,max_keys=ks[0],min_keys=ks[1],offset=p),q
def eval_curve(keys,t):
 if not keys:return 1.
 if t<=keys[0][0]:return keys[0][1]
 for a,b in zip(keys,keys[1:]):
  if t<=b[0]:
   dt=b[0]-a[0];x=(t-a[0])/dt;return (2*x**3-3*x*x+1)*a[1]+(x**3-2*x*x+x)*dt*a[3]+(-2*x**3+3*x*x)*b[1]+(x**3-x*x)*dt*b[2]
 return keys[-1][1]
def interval(c):
 if c['mode']==0:return [c['max']]*2
 if c['mode']==3:return sorted([c['min'],c['max']])
 # Curves sampled over emitter phase, not incorrectly interpreted as constants.
 vals=[c['max']*eval_curve(c['max_keys'],i/128) for i in range(129)]
 if c['mode']==2:vals += [c['min']*eval_curve(c['min_keys'],i/128) for i in range(129)]
 return [min(vals),max(vals)]
def gradient(d,p):
 colors=[list(struct.unpack_from('<4f',d,p+16*i)) for i in range(8)]
 times=struct.unpack_from('<16H',d,p+128);mode,space,nc,na=d[p+160:p+164]
 assert mode in (0,1,2) and 1<=nc<=8 and 1<=na<=8
 rgb=[[times[i]/65535,*colors[i][:3]] for i in range(nc)];alpha=[[times[8+i]/65535,colors[i][3]] for i in range(na)]
 assert all(a[0]<=b[0] for keys in (rgb,alpha) for a,b in zip(keys,keys[1:]))
 assert all(0<=v<=1 for keys in (rgb,alpha) for k in keys for v in k)
 return dict(mode=mode,color_space=space,rgb=rgb,alpha=alpha)
def recover(d):
 life,p=curve(d,124);speed,p=curve(d,p);color_offset=p;p+=364
 size,p=curve(d,p);sy,p=curve(d,p);sz,p=curve(d,p);rx,p=curve(d,p);ry,p=curve(d,p);rz,p=curve(d,p)
 maxp=u(d,p+8);gravity,shape=curve(d,p+28);em=shape+352;rate,q=curve(d,em+4);distance,q=curve(d,q)
 assert u(d,shape)==1 and u(d,em)==1 and u(d,q)==0 and rate['mode']==0
 assert 0<maxp<=1000 and f(d,12)>0 and 0<rate['max']<=150
 scale=list(struct.unpack_from('<3f',d,shape+60));assert all(0<=x<=2000 for x in scale)
 assert all(0<=x<=100 for x in interval(life)+interval(size))
 # Main start color constants (min/max colors follow the mode), preserve raw gradient separately.
 mode=u(d,color_offset);colors=list(struct.unpack_from('<8f',d,color_offset+4));assert mode<=4 and all(0<=x<=1 for x in colors)
 # The following module boundaries follow the zero-burst emission block.
 size_flags=list(struct.unpack_from('<2I',d,q+4));sp=q+12;size_over=[]
 for _ in range(3):c,sp=curve(d,sp);size_over.append(c)
 rotation_flags=list(struct.unpack_from('<2I',d,sp));sp+=8;rot_over=[]
 for _ in range(3):c,sp=curve(d,sp);rot_over.append(c)
 color_flags=list(struct.unpack_from('<2I',d,sp));assert all(x<=1 for x in size_flags+rotation_flags+color_flags)
 color_mode=u(d,sp+8);assert color_mode<=4
 col_over=gradient(d,sp+44);col_min=gradient(d,sp+208)
 return dict(size_flags=size_flags,size_over=size_over,rotation_flags=rotation_flags,rotation_over=rot_over,color_flags=color_flags,color_over_mode=color_mode,color_over=col_over,color_over_min=col_min,duration=f(d,12),simulation_speed=f(d,16),lifetime=life,start_speed=speed,start_size=size,size_y=sy,size_z=sz,rotation_x=rx,rotation_y=ry,rotation_z=rz,gravity=gravity,max_particles=maxp,shape_type=u(d,shape+4),shape_scale=scale,rate=rate,rate_distance=distance,start_color_mode=mode,start_colors=colors,shape_offset=shape,emission_offset=em)
def run(apk):
 dest=R/'source_data/particles_preview28';dest.mkdir(exist_ok=True)
 mats={(p['source'],p['path_id']):p for p in json.loads((R/'analysis/materials_preview24.json').read_text())}
 old=json.loads((R/'assets/data/materials_preview24.json').read_text());report24=json.loads((R/'analysis/materials_preview24_report.json').read_text());assets=report24['textures']
 # Map exact serialized texture identity, not material name guesses.
 texture_by_id={(v['source']['source'],v['source']['path_id']):(k,v['size']) for k,v in assets.items()}
 profiles={};report={};scanned=0
 with zipfile.ZipFile(apk) as z:
  for n in z.namelist():
   if not re.fullmatch('assets/bin/Data/[0-9a-f]{32}',n):continue
   raw=z.read(n);scanned+=1;objs={k:(i,d) for i,k,d in objects(raw)}
   if 198 not in objs:continue
   assert set(objs)=={1,4,198,199};go=objs[1][1];name=go[48:48+u(go,44)].decode();assert re.fullmatch('[a-z0-9_]+',name)
   d=objs[198][1];renderer=objs[199][1];assert struct.unpack_from('<iq',d)==(0,1) and struct.unpack_from('<iq',renderer)==(0,1)
   ex=externals(raw);fi,pid=struct.unpack_from('<iq',renderer,72);assert 0<fi<=len(ex) and u(renderer,68)==2
   material_source='assets/bin/Data/'+ex[fi-1];mat=mats[(material_source,pid)];material=next(b for i,k,b in objects(z.read(material_source)) if i==pid and k==21);assert sha(material)==mat['sha256']
   tex=mat['textures']['_MainTex']['object'];file,tsize=texture_by_id[(tex['source'],tex['path_id'])];shader=mat['shader_object']['name'];assert shader in ('Mobile/Particles/Additive','Mobile/Particles/Alpha Blended','Legacy Shaders/Particles/Alpha Blended')
   params=recover(d);p=dict(file=file,texture_size=tsize,additive=shader=='Mobile/Particles/Additive',life=interval(params['lifetime']),size=interval(params['start_size']),speed=interval(params['start_speed']),rotation=interval(params['rotation_z']),gravity=interval(params['gravity']),rate=params['rate']['max'],max_particles=params['max_particles'],spread=params['shape_scale'][:2],lifetime_curve=params['lifetime'],duration=params['duration'])
   # Use recovered source start color if constant; gradient interpolation remains pending.
   p['start_color']=params['start_colors'][:4] if params['start_color_mode']==0 else [1.]*4
   p['color_over']=params['color_over'] if params['color_flags'][1] and params['color_over_mode']==1 else None
   p['angular_speed']=interval(params['rotation_over'][2]) if params['rotation_flags'][1] else [0.,0.]
   p['size_over']=params['size_over'][0] if params['size_flags'][0] else None
   p['simulation_speed']=params['simulation_speed']
   profiles[name]=p
   files={}
   for k,(i,b) in objs.items():
    fn=f'{name}_{k}.bin';(dest/fn).write_bytes(b);files[str(k)]={'file':fn,'path_id':i,'sha256':sha(b),'bytes':len(b)}
   (dest/f'{name}_serialized.bin').write_bytes(raw)
   report[name]=dict(source=n,source_sha256=sha(raw),serialized_file=f'{name}_serialized.bin',components=files,material=mat['name'],material_source=material_source,material_path_id=pid,shader=shader,texture=tex,parameters=params)
 data=json.loads((R/'assets/data/live_arenas.json').read_text());bindings=[];missing=[]
 for a,v in data.items():
  for o in v['objects']:
   if not o.get('kind'):continue
   key=o['name'];row=dict(arena=a,layer=o['layer'],index=o['index'],name=key)
   if key in profiles:bindings.append(row)
   else:missing.append(row)
 assert len(profiles)==35 and len(bindings)+len(missing)==67
 (R/'assets/data/particles_preview28.json').write_text(json.dumps(profiles,indent=2)+'\n')
 (R/'analysis/particles_preview28_report.json').write_text(json.dumps(dict(scanned=scanned,prefabs=report,bindings=bindings,missing=missing,notes='Original component and material pointers exact. ParticleSystem field offsets inferred across 35 stripped prefabs. Main/shape/emission subset and 17 color-over-life gradients recovered. Full velocity/noise/renderer mesh, original RNG and Unity integration still pending.'),indent=2)+'\n')
 print('Prefabs',len(profiles),'bound',len(bindings),'missing',missing,'scanned',scanned)
if __name__=='__main__':run(sys.argv[1])
