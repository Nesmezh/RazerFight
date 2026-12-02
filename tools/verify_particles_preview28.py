#!/usr/bin/env python3
"""Offline identity, parameter and analytic slot-scheduling reference checks."""
import hashlib,json,math,struct,xml.etree.ElementTree as ET
from pathlib import Path
from PIL import Image
from import_particles_preview28 import recover, interval, eval_curve
from import_materials_preview24 import externals
from serial import objects
R=Path(__file__).resolve().parents[1];load=lambda f:json.loads((R/f).read_text());sha=lambda b:hashlib.sha256(b).hexdigest()
D=load('assets/data/particles_preview28.json');A=load('assets/data/live_arenas.json');report=load('analysis/particles_preview28_report.json');M={(m['source'],m['path_id']):m for m in load('analysis/materials_preview24.json')};T=load('analysis/materials_preview24_report.json')['textures'];root=R/'source_data/particles_preview28'
assert len(D)==len(report['prefabs'])==35 and report['scanned']==984
components=0
for name,v in report['prefabs'].items():
 raw=(root/v['serialized_file']).read_bytes();assert sha(raw)==v['source_sha256'];objs={k:(i,b) for i,k,b in objects(raw)};assert set(objs)=={1,4,198,199}
 for k,meta in v['components'].items():
  i,b=objs[int(k)];assert i==meta['path_id'] and len(b)==meta['bytes'] and sha(b)==meta['sha256'] and b==(root/meta['file']).read_bytes();components+=1
 go=objs[1][1];assert go[48:48+struct.unpack_from('<I',go,44)[0]].decode()==name
 fi,pid=struct.unpack_from('<iq',objs[199][1],72);assert 'assets/bin/Data/'+externals(raw)[fi-1]==v['material_source'] and pid==v['material_path_id']
 m=M[(v['material_source'],pid)];assert m['name']==v['material'] and m['shader_object']['name']==v['shader'] and m['textures']['_MainTex']['object']==v['texture']
 assert sha((R/'source_data/materials_preview24'/m['file']).read_bytes())==m['sha256']
 p=D[name];t=T[p['file']];assert t['source']==v['texture'] and p['texture_size']==t['size'];img=Image.open(R/'assets'/p['file']).convert('RGBA');assert list(img.size)==p['texture_size'] and sha(img.tobytes())==t['rgba_sha256']
 assert p['additive']==(v['shader']=='Mobile/Particles/Additive')
 a=recover(objs[198][1]);assert a==v['parameters']
 for x,y in [('life','lifetime'),('size','start_size'),('speed','start_speed'),('rotation','rotation_z'),('gravity','gravity')]:assert p[x]==interval(a[y])
 assert p['rate']==a['rate']['max'] and p['max_particles']==a['max_particles'] and p['spread']==a['shape_scale'][:2] and p['lifetime_curve']==a['lifetime'] and p['duration']==a['duration'] and p['simulation_speed']==a['simulation_speed']
 assert p['start_color']==(a['start_colors'][:4] if a['start_color_mode']==0 else [1.]*4)
 assert p['color_over']==(a['color_over'] if a['color_flags'][1] and a['color_over_mode']==1 else None)
 assert p['angular_speed']==(interval(a['rotation_over'][2]) if a['rotation_flags'][1] else [0.,0.])
 assert p['size_over']==(a['size_over'][0] if a['size_flags'][0] else None)
expected={(k,o['layer'],o['index'],o['name']) for k,a in A.items() for o in a['objects'] if o.get('kind')}
row=lambda x:(x['arena'],x['layer'],x['index'],x['name'])
assert set(map(row,report['bindings']+report['missing']))==expected and len(expected)==67
assert len(report['bindings'])==65 and len({x['arena'] for x in report['bindings']})==29 and len({x['name'] for x in report['bindings']})==33
assert {b['name'] for b in report['missing']}=={'leafs_dojo','leafs_bridge'}
for k,l,i,n in expected:
 xml=ET.parse(R/'source_data/config/locations'/k/f'{k}_params.xml').getroot();assert xml.findall('Layer')[l][i].get('ClassName')==n
assert D['rain4']['rate']==150. and D['rain4']['life']==[1.5,1.5] and D['snow']['life']==[5.,10.]
assert sum(p['color_over'] is not None for p in D.values())==17
# Same deterministic hash and source Hermite reference as Rust.
def rand(seed):
 mask=0xffffffff;x=(seed+0x9e3779b9)&mask;x^=x>>16;x=x*0x7feb352d&mask;x^=x>>15;x=x*0x846ca68b&mask;x^=x>>16;return (x>>8)/16777216.
def mix(a,b,t):return a+(b-a)*t
def sample(c,t,r):
 if c['mode']==0:return c['max']
 if c['mode']==3:return mix(c['min'],c['max'],r)
 hi=c['max']*eval_curve(c['max_keys'],t)
 return hi if c['mode']==1 else mix(c['min']*eval_curve(c['min_keys'],t),hi,r)
def channel(keys,j,t,mode):
 if t<=keys[0][0]:return keys[0][j]
 for a,b in zip(keys,keys[1:]):
  if t<=b[0]:return b[j] if mode==1 or b[0]<=a[0] else mix(a[j],b[j],(t-a[0])/(b[0]-a[0]))
 return keys[-1][j]
def slot(p,i,n,t,seed):
 t*=p['simulation_speed'];rate=max(.001,min(p['rate'],n/max(.001,p['life'][1])));period=n/rate;clock=t+period-i/rate;cyc=math.floor(clock/period);age=clock%period;seed=(seed+cyc*0x9e3779b9)&0xffffffff;phase=((t-age)/p['duration'])%1;life=max(.001,min(p['life'][1],sample(p['lifetime_curve'],phase,rand(seed))));return age,life,seed
budget=512;checks=0;peak=0;limited=[];source_slots=0
fallback={'rain':48,'snow':32,'leaf':18,'smoke':7,'ash':22,'dust':18,'spark':14,'star':14}
for k,a in A.items():
 emit=[o for o in a['objects'] if o.get('kind')];desired=[max(1,min(D[o['name']]['max_particles'],math.ceil(D[o['name']]['rate']*D[o['name']]['life'][1]))) if o['name'] in D else fallback.get(o['kind'],8) for o in emit];total=sum(desired);remaining=budget;allocated=[]
 for o,want in zip(emit,desired):
  n=min(remaining,max(1,want*budget//max(total,budget)));remaining-=n;allocated.append(n);assert 0<n<=want
  if o['name'] not in D:continue
  p=D[o['name']];source_slots+=n
  for i in range(n):
   seed=(o['layer']*65537+o['index']*257+i)&0xffffffff
   for frame in [0,1,7,30,60,120,240,600,1200,1800,6000]:
    t=frame/60;assert t==frame*2/120
    age,life,s=slot(p,i,n,t,seed);assert (age,life,s)==slot(p,i,n,frame*2/120,seed);assert 0<=age and 0<life<=p['life'][1]+1e-8
    if age<life:
     phase=age/life;size=mix(*p['size'],rand(s+63));assert 0<size<=p['size'][1]+1e-8
     if g:=p['color_over']:
      c=[channel(g['rgb'],j,phase,g['mode']) for j in (1,2,3)]+[channel(g['alpha'],1,phase,g['mode'])];assert all(0<=v<=1 for v in c)
    checks+=1
 assert sum(allocated)<=budget;peak=max(peak,sum(allocated))
 if total>budget:limited.append((k,total,sum(allocated)))
src=(R/'src/live_arenas.rs').read_text();assert all(x in src for x in ('particles_preview28.json','controllers.get(&o.name)','o.original_additive=p.additive','p.lifetime_curve.sample','p.color_over.as_ref()','PARTICLE_BUDGET:usize=512','part.particle_count','if age>=life{return false;}'))
print(f'OK: {components} original components / 35 complete serialized files / 65 exact controller placements in 29 arenas, 17 gradients, {checks} slot/time reference checks at 60/120 FPS, {source_slots} allocated source slots across locations, peak {peak}, limited {limited}. Full Unity simulation and Rust/GPU execution not tested.')
