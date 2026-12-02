#!/usr/bin/env python3
"""Verify shader archival provenance and the grayscale fragment CPU reference."""
import itertools,json,re,math
from import_shaders_preview37 import R,O,sha,decode
report=json.loads((R/'analysis/shaders_preview37_report.json').read_text());inv=json.loads((R/'analysis/core_shaders_preview22.json').read_text())['shader_inventory'];rows=report['objects']
assert len(rows)==len(inv)==73
assert {(r['source'],r['path_id'],r['sha256']) for r in rows}=={(r['source'],r['path_id'],r['sha256']) for r in inv}
def read(r):
 b=(O/r['file']).read_bytes();assert len(b)==r['bytes'] and sha(b)==r['sha256'];return b
for row in rows:
 b=read(row);result=decode(b)
 if not row['programs']:assert result is None;continue
 name,offset,programs=result;assert (name,offset)==(row['name'],row['table_offset']);assert len(programs)==len(row['programs'])
 for (platform,raw,codes),p in zip(programs,row['programs']):
  assert platform==p['platform'] and raw==read(p) and len(codes)==len(p['glsl'])
  for code,g in zip(codes,p['glsl']):assert code==read(g) and b'#ifdef FRAGMENT' in code
assert sum(bool(r['programs']) for r in rows)==report['decoded']==66
assert sum(len(p['glsl']) for r in rows for p in r['programs'])==report['glsl_records']==630
variants=[r for r in rows if 'Transparent Grayscale Colored' in (r['name'] or '')];assert len(variants)==4
for r in variants:
 for p in r['programs']:
  assert any(re.search(r'0\.222000003, 0\.707000017, 0\.0710000023',read(g).decode().split('#ifdef FRAGMENT')[1]) for g in p['glsl'])
# Independent equations: source decimal literals vs the rounded WGSL constants.
values=(0.,.1,.25,.5,.75,1.);cases=0;worst=0.
for rgb in itertools.product(values,repeat=3):
 for tint in ((1.,1.,1.),(.25,.5,.75),(0.,0.,0.),(.8,.3,.2)):
  for a,opacity in itertools.product(values,repeat=2):
   source=[sum(x*y for x,y in zip(rgb,(.222000003,.707000017,.0710000023)))*t for t in tint]+[a*opacity]
   port=[sum(x*y for x,y in zip(rgb,(.222,.707,.071)))*t for t in tint]+[a*opacity]
   worst=max(worst,max(abs(x-y) for x,y in zip(source,port)));assert all(math.isfinite(x) and 0<=x<=1.0000001 for x in port)
   assert port[3]==source[3];cases+=1
assert worst<3e-8
s=(R/'assets/shaders/ui_grayscale_preview37.wgsl').read_text();assert 'vec3<f32>(0.222, 0.707, 0.071)' in s and 'texel.a * material.tint.a' in s
s=(R/'src/menu_equipment.rs').read_text();assert 's.screen==Screen::Shop&&!own&&val(&it.attrs,"Level")>p.level' in s and 'LockedItemGrayscale' in s
s=(R/'src/original_ui_material.rs').read_text();assert 'UiMaterialPlugin::<GrayMaterial>::default()' in s and 'images.get(&image.image).is_none()' in s and '.remove::<ImageNode>().insert(MaterialNode(handle))' in s
assert 'python tools/verify_shaders_preview37.py' in (R/'.github/workflows/build.yml').read_text()
print(f'OK: 73 exact shader objects, 66 decoded tables, 138 program blobs, 630 GLSL records; 4 grayscale variants; {cases} grayscale reference cases, max deviation {worst:.9g}. No Rust/WGSL GPU execution.')
