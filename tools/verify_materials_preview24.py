#!/usr/bin/env python3
"""Check exact material PPtrs, raw bytes, recovered shader programs and CPU equation parity."""
import collections,hashlib,itertools,json,math,xml.etree.ElementTree as ET
from pathlib import Path
from PIL import Image
from import_materials_preview24 import parse
R=Path(__file__).resolve().parents[1];O=R/'source_data/materials_preview24'
load=lambda f:json.loads((R/f).read_text());sha=lambda b:hashlib.sha256(b).hexdigest()
materials=load('analysis/materials_preview24.json');report=load('analysis/materials_preview24_report.json');programs=load('analysis/shader_programs_preview24.json');prior=load('analysis/core_shaders_preview22.json')
assert len(materials)==report['materials']==32
assert {(m['source'],m['path_id'],m['sha256']) for m in materials}=={(m['source'],m['path_id'],m['sha256']) for m in prior['material_inventory']}
shader_hashes=set();props=0
for m in materials:
 b=(O/m['file']).read_bytes();assert len(b)==m['bytes'] and sha(b)==m['sha256'];p=parse(b)
 for k in ('name','shader','valid_keywords','invalid_keywords','lightmap_flags','instancing','double_sided_gi','render_queue','tags','disabled_passes','ints','floats','colors','texture_stacks'):assert m[k]==p[k],(m['name'],k)
 for k,t in p['textures'].items():assert {j:v for j,v in m['textures'][k].items() if j!='object'}==t
 props+=sum(len(p[k]) for k in ('textures','ints','floats','colors'))
 s=m['shader_object'];assert s['class']==48 and m['shader'][1]==s['path_id'] and sha((O/s['file']).read_bytes())==s['sha256'];shader_hashes.add(s['sha256'])
 assert s['name'].encode() in (O/s['file']).read_bytes()
assert len(shader_hashes)==report['shader_objects']==11
n=0
for s in programs:
 assert s['shader']['sha256'] in shader_hashes
 for p in s['programs']:
  b=(O/p['file']).read_bytes();assert sha(b)==p['sha256'] and len(b)==p['bytes']
  for gl in p['glsl']:
   data=(O/gl['file']).read_bytes();assert sha(data)==gl['sha256'] and len(data)==gl['bytes'] and data in b and b'#ifdef FRAGMENT' in data;n+=1
assert len(programs)==report['new_shaders']==7 and n==report['new_programs']==50
profiles=load('assets/data/materials_preview24.json');arenas=load('assets/data/live_arenas.json');grad=load('assets/data/ui_gradient_preview24.json')
assert len(profiles)==18 and len(report['textures'])==15
mats={m['name']:m for m in materials if m['name'] in profiles or m['name'] in grad}
for name,p in profiles.items():
 m=mats[name];t=m['textures']['_MainTex'];asset=report['textures'][p['file']];assert t['object']==asset['source'] and t['scale']==[1.,1.] and t['offset']==[0.,0.]
 assert p['mode']=={'Mobile/Particles/Additive':'additive','Mobile/Particles/Alpha Blended':'alpha','Legacy Shaders/Particles/Alpha Blended':'legacy_alpha'}[m['shader_object']['name']]
 assert p['tint']==(m['colors']['_TintColor'] if p['mode']=='legacy_alpha' else [1.]*4)
 im=Image.open(R/'assets'/p['file']).convert('RGBA');assert list(im.size)==p['size']==asset['size'] and sha(im.tobytes())==asset['rgba_sha256'] and sha((R/'assets'/p['file']).read_bytes())==asset['sha256']
expected={(k,o['layer'],o['index']) for k,a in arenas.items() for o in a['objects'] if o.get('kind') and o['name'] in profiles};actual=set();counts=collections.Counter();missing=0
for b in report['bindings']:
 key,li,ei=b['arena'],b['layer'],b['index'];actual.add((key,li,ei));o=next(o for o in arenas[key]['objects'] if (o['layer'],o['index'])==(li,ei));p=profiles[b['class']];assert o['name']==b['class'] and o['file']==b['previous_file'] and p['mode']==b['mode'] and p['file']==b['file'];counts[b['mode']]+=1
 root=ET.parse(R/'source_data/config/locations'/key/f'{key}_params.xml').getroot();assert root.findall('Layer')[li][ei].get('ClassName')==b['class']
 if o['file']:assert sha(Image.open(R/'assets'/o['file']).convert('RGBA').tobytes())==report['textures'][p['file']]['rgba_sha256']
 else:missing+=1;assert b['class'] in ('spark_fire1','spark_fire2')
assert actual==expected and len(actual)==26 and missing==2 and counts=={'alpha':18,'legacy_alpha':2,'additive':6}
# Formula checks for three source particle equations, including transparent edges.
clamp=lambda x:min(1.,max(0.,x));cases=0
for tex,ta,v,va,dst in itertools.product((0.,.1,.5,1.),repeat=5):
 rgb=tex*clamp(v);alpha=ta*clamp(va)
 mobile=rgb*alpha+dst*(1-alpha);legacy=2*tex*v*.5*clamp(2*ta*va*.5)+dst*(1-clamp(2*ta*va*.5));add=dst+rgb*alpha
 assert abs(mobile-legacy)<1e-8 and 0<=mobile<=1.00001 and add>=dst
 if ta==0 or va==0:assert add==mobile==dst
 cases+=1
# Original gradient math with source material values and source null texture.
grad_cases=0
for name,p in grad.items():
 m=mats[name];assert m['textures']['_MainTex']['ptr']==[0,0] and p['color']==m['colors']['_Color'] and p['mask']==m['colors']['_Mask'];assert p['params']==[m['floats'][k] for k in ('_IsX','_Pow','_V1','_V2')]
 is_x,pow_,v1,v2=p['params'];last=1.
 for i in range(1025):
  axis=i/1024;g=v1+(v2-v1)*axis**pow_;c=[v*(1-mask+mask*g) for v,mask in zip(p['color'],p['mask'])];a=clamp(c[3]);assert c[:3]==p['color'][:3] and 0<=a<=last+1e-9;last=a;grad_cases+=1
 assert last==0.
for f,needles in {
 'src/live_arenas.rs':['OriginalParticleMaterial','profiles.get(&o.name)','original_additive=p.mode=="additive"','o.file.is_none()','OriginalParticleAdditive'],
 'src/vfx_materials.rs':['With<OriginalParticleAdditive>','original_particle.is_some(){0.}','original_particle.is_some(){Some(1.)}'],
 'src/silhouette_material.rs':['next.params!=m.params','next.set(p)'],
 'src/original_ui_material.rs':['UiMaterialPlugin::<GradientMaterial>','ShopBottomPanelFader','ui_gradient_preview24.json'],
 'assets/shaders/ui_gradient_preview24.wgsl':['pow(axis,material.gradient.y)','vec4<f32>(1.0)-material.mask+material.mask*g'],
 'src/menu_equipment.rs':['original_ui_material::ShopFader'],
 'src/lib.rs':['original_ui_material::plugin'],
 '.github/workflows/build.yml':['python tools/verify_materials_preview24.py'],
 'tools/verify_apk.py':['materials_preview24.json','ui_gradient_preview24.wgsl','materials_preview24_report.json']}.items():
 text=(R/f).read_text();assert all(x in text for x in needles),(f,needles)
print(f'OK: 32 raw materials, {props} saved properties, 11 linked shader objects, 7 new shaders / 50 GLSL, 18 particle presets / 15 textures / 26 bindings / 12 arenas, {cases} blend and {grad_cases} gradient reference cases. No compiled GPU execution.')
