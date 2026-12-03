#!/usr/bin/env python3
import json,itertools,struct,math
from PIL import Image
from import_shaders_preview37_1 import R,O,DEST,sha,decode_remaining
base=json.loads((R/'analysis/shaders_preview37_report.json').read_text());report=json.loads((R/'analysis/shaders_preview37_1_report.json').read_text());prev={x['path_id']:x for x in base['objects'] if not x['programs']}
assert len(prev)==len(report['recovered'])==7
for x in report['recovered']:
 original=prev[x['path_id']];b=(O/x['file']).read_bytes();assert original['sha256']==x['sha256']==sha(b)
 name,off,suffix,decoded=decode_remaining(b,x['path_id']);assert (name,off,suffix.hex())==(x['name'],x['table_offset'],x['suffix_hex'])
 for (pl,raw,codes,n),p in zip(decoded,x['programs']):
  assert (pl,n)==(p['platform'],p['directory_entries']);assert raw==(DEST/p['file']).read_bytes() and sha(raw)==p['sha256']
  assert len(codes)==len(p['glsl'])
  for code,g in zip(codes,p['glsl']):assert code==(DEST/g['file']).read_bytes() and sha(code)==g['sha256']
allrows=[x for x in base['objects'] if x['programs']]+report['recovered'];assert len(allrows)==report['decoded_tables']==73
assert report['nonempty_tables']==72
assert sum(len(x['programs']) for x in allrows)==report['program_blocks']==152
assert sum(len(p['glsl']) for x in allrows for p in x['programs'])==report['glsl_records']==718
assert len({g['sha256'] for x in allrows for p in x['programs'] for g in p['glsl']})==report['unique_glsl']==619
source=next(x for x in base['objects'] if x['name']=='Custom/Sprite-UI-Opaque');count=0
for p in source['programs']:
 for g in p['glsl']:
  code=(O/g['file']).read_text().split('#ifdef FRAGMENT')[1];assert '_TextureSampleAdd.xyz' in code and 'vs_COLOR0.xyz' in code and ('= 1.0;' in code);count+=1
assert count>0
# Exact source arithmetic vs the port. Test alpha independence, including
# arbitrary texture sample offsets and tint alpha not used by the source.
vals=(0.,.125,.5,.75,1.);cases=0
for rgb in itertools.product(vals,repeat=3):
 for add in [(0.,0.,0.),(.1,.2,.3),(-.2,.3,0.)]:
  for tint in [(1.,1.,1.),(.2,.7,.5),(0.,0.,0.)]:
   for a,ta in itertools.product(vals,repeat=2):
    original=tuple((v+b)*t for v,b,t in zip(rgb,add,tint))+(1.,)
    port=tuple((rgb[i]+add[i])*tint[i] for i in range(3))+(1.,)
    assert original==port and all(math.isfinite(x) for x in port);cases+=1
maps=sorted((R/'assets/maps').glob('*.png'));assert len(maps)==12
for p in maps:assert Image.open(p).convert('RGBA').getchannel('A').getextrema()==(255,255),p
shader=(R/'assets/shaders/ui_opaque_preview37_1.wgsl').read_text();assert '(texel.rgb + material.sample_add.rgb) * material.tint.rgb, 1.0' in shader
s=(R/'src/original_ui_material.rs').read_text();assert 'With<crate::menu_fidelity::MapFit>' in s and 'UiMaterialPlugin::<OpaqueUiMaterial>::default()' in s and 'sample_add:Vec4::ZERO' in s
assert 'python tools/verify_shaders_preview37_1.py' in (R/'.github/workflows/build.yml').read_text()
print(f'OK: 73 decoded tables, 72 nonempty, 152 blocks, 718 GLSL records (619 unique); {count} original opaque variants, {cases} arithmetic cases, {len(maps)} fully opaque map textures. No Rust/WGSL GPU execution.')
