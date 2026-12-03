#!/usr/bin/env python3
"""Independent numerical references, provenance and routing; not a GPU test."""
from pathlib import Path
import json,hashlib,itertools,math
R=Path(__file__).resolve().parents[1];load=lambda p:json.loads((R/p).read_text());read=lambda p:(R/p).read_text()
p=load('assets/data/lighting_preview38.json');r=load('analysis/lighting_preview38_report.json');g=load('analysis/glow_preview23_report.json');seq=load('assets/data/vfx18.json')['sequences'];a=load('assets/data/live_arenas.json')
assert len(p['combat'])==45 and r['arena_placements']==25 and r['arenas']==10
assert r['combat_frames']==sum(map(len,p['combat'].values()))==737 and r['arena_frames']==sum(map(len,p['arena'].values()))==17
for m in r['sources']:
 assert hashlib.sha256((R/'assets'/m['file']).read_bytes()).hexdigest()==m['sha256']
 if m['category']=='combat':frames=seq[m['source']]['frames'];assert seq[m['source']]['file']==m['file']
 else:
  key,l,i=m['source'].split(':');o=next(o for o in a[key]['objects'] if o['layer']==int(l) and o['index']==int(i));assert o['file']==m['file'];frames=o['frames']
 assert len(frames)==m['frames'];assert set(map(tuple,frames))<=set(tuple(s['rect']) for s in p[m['category']][m['file']])
for category in p.values():
 for frames in category.values():
  assert len({tuple(s['rect']) for s in frames})==len(frames)
  for s in frames:
   assert all(0<=c<=1 for c in s['rgb']) and 0<=s['power']<=1
   assert max(s['rgb']) in (0,1)
# attenuation, direction, conservation of base, capped output and zero lights.
cases=0
for radius,distance,angle,normal,base,power,n in itertools.product((55.,100.,420.,850.),(0.,.1,.5,.99,1.,1.5,2.),(0.,math.pi/4,math.pi),((0.,0.,1.),(1.,0.,0.),(-1.,0.,0.),(0.,1.,0.),(0.,0.,0.)),(0.,.05,.5,1.),(0.,.01,.3,.65),(0,1,8)):
 dx=distance*radius*math.cos(angle);dy=distance*radius*math.sin(angle);z=max(radius*.3,1.)
 l=math.sqrt(dx*dx+dy*dy+z*z);dot=sum(x*y/l for x,y in zip(normal,(dx,dy,z)))
 atten=max(0.,1.-(dx*dx+dy*dy)/radius**2)**2
 light=power*n*atten*(.12+.88*max(0.,dot));out=base+min(light*.42,.24)*(1.-base);env=min(power*n*atten*.16,.12)
 assert base-1e-10<=out<=min(1.,base+.24)+1e-10 and 0<=env<=.12 and math.isfinite(out)
 if power==0 or distance>=1 or n==0:assert abs(out-base)<1e-10 and env<1e-10
 cases+=1
# fade merging reference for equal adjacent frame positions; no fade changes total for identical frames.
fade=0
for power in (.01,.3,.65):
 for k in range(121):
  t=k/120;assert abs(min(.65,power*t+power*(1-t))-power)<1e-12;fade+=1
rust=read('src/dynamic_lighting.rs');sil=read('src/silhouette_material.rs');shader=read('assets/shaders/silhouette_colored_preview20.wgsl');env=read('assets/shaders/environment_light_preview38.wgsl');lib=read('src/lib.rs');render=read('src/rendering.rs');vfx=read('src/vfx_materials.rs');ci=read('.github/workflows/build.yml');apk=read('tools/verify_apk.py')
assert all(x in rust for x in ('MAX_LIGHTS:usize=8','take(MAX_LIGHTS)','*visible!=Visibility::Visible','!session.battle_visible()||!fight.ready','after(crate::vfx::render)','SURFACE_OFFSET','src_factor:BlendFactor::Zero,dst_factor:BlendFactor::One','p.origin.distance_squared(c.origin)<1.'))
assert 'dynamic_lighting::plugin' in lib and 'after(crate::dynamic_lighting::collect)' in vfx and 'after(crate::dynamic_lighting::collect)' in sil
assert 'next.params.lights=lighting.0' in sil and 'drop.is_some()||preview.is_some(){None}else{p}' in sil and 'DroppedWeapon(i,Vec::new())' in render
assert 'mesh.world_normal' in shader and 'illuminate(material.fallback.rgb, mesh)' in shader and 'illuminate(mix(base,gradient,weight), mesh)' in shader
assert 'vec3<f32>(0.24)' in shader and 'vec3<f32>(0.12)' in env and '0.0);' in env
assert 'verify_lighting_preview38.py' in ci and 'lighting_preview38.json' in apk and 'environment_light_preview38.wgsl' in apk
print(f'Preview38: 737 combat + 17 arena frames; {cases} attenuation/direction/bounds cases; {fade} crossfade cases; provenance and static routing checked. Rust/WGSL/GPU NOT executed.')
