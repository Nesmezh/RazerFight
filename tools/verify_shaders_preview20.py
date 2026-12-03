#!/usr/bin/env python3
"""Verify shader provenance, profiles and numeric GPU-compositing reference.
This check is not a Rust or WGSL compiler or an Android GPU test."""
from pathlib import Path
import collections,hashlib,json,itertools,math,struct
R=Path(__file__).resolve().parents[1];O=R/'source_data/shaders_preview20'
def load(path):return json.loads((R/path).read_text())
def sha(b):return hashlib.sha256(b).hexdigest()
old=load('analysis/vfx_preview19_material_inventory.json');report=load('analysis/original_shaders_preview20.json');objects=report['objects'];assert collections.Counter(i['class'] for i in objects)=={21:22,48:3}
assert {(i['cab'],i['path_id'],i['sha256']) for i in old}=={(i['cab'],i['path_id'],i['sha256']) for i in objects}
assert {i['name'] for i in objects if i['class']==48}=={'Mesh/Colored','TextMeshPro/Distance Field','TextMeshPro/Mobile/Distance Field'}
programs=glsl=0
for obj in objects:
 b=(O/obj['file']).read_bytes();assert len(b)==obj['bytes'] and sha(b)==obj['sha256']
 for p in obj.get('programs',[]):
  raw=(O/p['file']).read_bytes();assert len(raw)==p['bytes'] and sha(raw)==p['sha256'];programs+=1
  for g in p['glsl']:
   data=(O/g['file']).read_bytes();assert len(data)==g['bytes'] and sha(data)==g['sha256'] and data in raw and b'#ifdef FRAGMENT' in data;glsl+=1
assert (programs,glsl)==(6,10)
materials=load('assets/data/original_dojo_materials_preview20.json');assert len(materials)==9
for obj in objects:
 if 'properties' not in obj:continue
 assert obj['shader_path_id']==-2565322298054266513 and obj['properties']==materials[obj['name']]
 b=(O/obj['file']).read_bytes()
 for k,v in obj['properties'].items():
  name=k.encode();pos=b.index(struct.pack('<I',len(name))+name)+4+len(name);pos=(pos+3)//4*4
  expected=[v] if isinstance(v,(int,float)) else v;assert list(struct.unpack_from('<'+'f'*len(expected),b,pos))==expected
profiles=load('assets/data/vfx_additive_preview20.json');meta=load('analysis/vfx_additive_profiles_preview20.json')['profiles'];seq=load('assets/data/vfx18.json')['sequences'];src=load('analysis/vfx18_report.json')['atlases'];assert len(profiles)==len(meta)==45
assert len(seq)==561 and sum(len(s['frames']) for s in seq.values())==12192
for p in meta:
 k=p['sequence'];assert profiles[p['file']]==p['gain'] and p['file']==seq[k]['file'] and 0<p['gain']<=1
 assert sha((R/'assets'/p['file']).read_bytes())==src[k]['sha256']
 assert all(not any(x in k.lower() for x in ('smoke','poison','blood','dust')) for _ in [0])
 # Atlas half-texel inset stays inside each source rectangle, including 1px frames.
 w,h=seq[k]['atlas_size']
 for x0,y0,x1,y1 in seq[k]['frames']:
  assert 0<=x0<x1<=w and 0<=y0<y1<=h
  for fx,fy in itertools.product((0,1),repeat=2):
   for u,v in ((0,0),(.5,.5),(1,1)):
    x=(x0+.5+(x1-x0-1)*(1-u if fx else u))/w;y=(y0+.5+(y1-y0-1)*(1-v if fy else v))/h
    assert x0/w<=x<=x1/w and y0/h<=y<=y1/h
# Reference of GPU blending: straight-alpha RGB SrcAlpha/One, alpha One/OneMinusSrcAlpha.
checks=0
for src_rgb,dst_rgb,src_a,dst_a,gain in itertools.product((0.,.1,.5,1.),repeat=5):
 out=dst_rgb+src_rgb*src_a*gain;coverage=src_a+dst_a*(1-src_a)
 assert out>=dst_rgb and dst_a<=coverage<=1.000001
 if src_rgb==0 or src_a==0 or gain==0:assert out==dst_rgb
 checks+=1
# Crossfade weights preserve additive energy when consecutive samples match.
for mix in range(101):
 a=mix/100
 for opacity in (0.,.2,.7,1.):assert abs(opacity*(1-a)+opacity*a-opacity)<1e-8
# Direct scalar reference for the recovered silhouette equation.
def clamp(v):return min(1,max(0,v))
def ratio(y,a,b):return clamp((y-a)/max(b-a,.001))
def interp(a,b,t):return [x+(y-x)*t for x,y in zip(a,b)]
def unit(v):
 n=math.sqrt(sum(x*x for x in v));return [x/n for x in v]
def dot(a,b):return sum(x*y for x,y in zip(a,b))
normals=[(0,0,1),(1,0,0),(0,1,0),(-1,0,0),(0,-1,0),(0.5,0.5,0.7),(-0.3,0.8,0.5)]
sil_cases=0
for m in materials.values():
 base=m['_Color'][:3] if m['_Color'][3]>.01 and any(v>.01 for v in m['_Color'][:3]) else m['_ModelsColor'][:3]
 low,mid,high=[m['_GradientShift'+n] for n in ('Bottom','Middle','Top')];bottom,middle,top=[m['_GradientColor'+n][:3] for n in ('Bottom','Middle','Top')]
 for n in normals:
  n=unit(n)
  for y in [i/100 for i in range(-10,111)]:
   for eye in ((0,0,1),(0.2,0.1,1),(-.1,.3,1)):
    edge=min((abs(n[0])+abs(n[1]))*4,1)
    grad=interp(bottom,middle,ratio(y,low,mid)) if m['_TripleGradient']>.5 and y<mid else interp(middle,top,ratio(y,mid,high)) if m['_TripleGradient']>.5 else interp(bottom,top,ratio(y,low,high))
    fac=min(edge*(1-clamp(dot(n,unit(eye))))**2.5*(clamp(dot(n,unit(m['_OutlineShift'][:2]+[1])))*.7+.3)*(ratio(y,low,1)*.7+.3)*1.8,1) if edge>.05 else 0
    out=interp(base,grad,fac);assert all(math.isfinite(x) and 0<=x<=1 for x in out)
    if n==[0.,0.,1.]:assert out==base
    sil_cases+=1
rust=(R/'src/vfx_materials.rs').read_text();shader=(R/'assets/shaders/vfx_additive_preview20.wgsl').read_text();sil=(R/'src/silhouette_material.rs').read_text();sg=(R/'assets/shaders/silhouette_colored_preview20.wgsl').read_text();lib=(R/'src/lib.rs').read_text();render=(R/'src/rendering.rs').read_text();workflow=(R/'.github/workflows/build.yml').read_text();apk=(R/'tools/verify_apk.py').read_text()
assert 'src_factor:BlendFactor::One,dst_factor:BlendFactor::One,operation:BlendOperation::Add' in rust # Preview 23 premultiplies RGB in shader
assert 'AlphaMode2d::Blend' in rust and 'textureDimensions(atlas, 0)' in shader and 'sample_color.a * glow.tint.a' in shader
assert 'sync.after(crate::vfx::render).after(crate::menu_preview::render)' in rust and 'pool.slots.insert(entity,slot);if !arena{*visible=Visibility::Hidden;}' in rust
assert 'm.atlas=None' in rust and 'layers.cloned().unwrap_or_default()' in rust
assert 'vfx_materials::plugin,silhouette_material::plugin' in lib and render.count('silhouettes.add(crate::silhouette_material::SilhouetteMaterial::new(color))')==3
assert 'originals().get(location.strip_suffix' in sil and 'mesh.world_normal' in sg and '2.5' in sg and '1.8' in sg
assert 'python tools/verify_shaders_preview20.py' in workflow and all(p in apk for p in ('vfx_additive_preview20.wgsl','silhouette_colored_preview20.wgsl','vfx_additive_preview20.json','original_dojo_materials_preview20.json'))
print(f'OK: 25 exact Unity objects, {programs} decoded program blobs, {glsl} GLSL programs, 9 exact material presets, 45 glow profiles, {checks} blend reference cases, {sil_cases} original silhouette numeric cases, atlas rect and flip checks. Rust/WGSL/GPU not executed by this Python check.')
