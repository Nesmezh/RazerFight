#!/usr/bin/env python3
"""Validate recovered TMP atlas bytes, glyph metrics, shader reference and integration. No GPU execution."""
import hashlib,itertools,json,math,struct,sys
from pathlib import Path
from PIL import Image
R=Path(__file__).resolve().parents[1]
sha=lambda b:hashlib.sha256(b).hexdigest()
load=lambda p:json.loads((R/p).read_text())
db=load('assets/data/tmp_preview22.json');faces=db['faces'];assert len(faces)==5
count=0;pixels=0
for face in faces.values():
 p=R/'assets'/face['file'];assert sha(p.read_bytes())==face['source']['png_sha256'];im=Image.open(p).convert('RGBA');assert list(im.size)==face['size']==[512,512];alpha=im.getchannel('A');assert sha(alpha.transpose(Image.Transpose.FLIP_TOP_BOTTOM).tobytes())==face['source']['alpha_sha256'];pixels+=im.width*im.height
 assert face['ascent']>face['baseline']>face['descent'] and face['point_size']>0 and face['line_height']>0
 assert len(face['chars'])==229 and face['material']['_GradientScale']==6 and face['padding']==5
 assert all(str(ord(ch)) in face['chars'] for ch in 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789 ')
 for key,g in face['chars'].items():
  x,y,w,h=g['rect'];gw,gh,bx,by,advance=g['metrics'];assert all(map(math.isfinite,g['metrics'])) and 0<=x<=x+w<=512 and 0<=y<=y+h<=512 and advance>=0
  if w>0 and h>0 and gw>0 and gh>0:
   assert min(x,y)>=face['padding'] and max(x+w,y+h)<=512-face['padding']
   assert alpha.crop((x,y,x+w,y+h)).getextrema()[1]>0
  count+=1
assert count==1145
# Compare both original branches in the recovered default material (zero outline,
# softness, dilate, weight), and verify monotone coverage for arbitrary width/softness.
clamp=lambda x:min(max(x,0.),1.)
checks=0
for scale,width,soft in itertools.product((.01,.1,1.,2.,8.,32.,1024.),(0.,.04,.1,.25),(0.,.02,.1)):
 prev=[0.,0.]
 for i in range(257):
  s=i/256;ss=scale/(1+soft*scale);mobile=clamp(s*ss-(.5*ss-.5)+width*ss*.5);d=(.5+.5/scale-s)*scale;full=1-clamp((d-width*scale*.5+soft*scale*.5)/(1+soft*scale));assert all(math.isfinite(v) and 0<=v<=1 for v in (mobile,full));assert mobile>=prev[0]-1e-8 and full>=prev[1]-1e-8;prev=[mobile,full]
  if width==soft==0:assert abs(mobile-full)<1e-9
  checks+=1
report=load('analysis/core_shaders_preview22.json');assert len(report['objects'])==5 and len(report['material_inventory'])==32 and len(report['shader_inventory'])==73
assert not any(m['gradient_properties'] for m in report['material_inventory'])
programs=0
for obj in report['objects']:
 for x in [obj]+obj['programs']+[g for p in obj['programs'] for g in p['glsl']]:
  b=(R/'source_data/shaders_preview22'/x['file']).read_bytes();assert len(b)==x['bytes'] and sha(b)==x['sha256']
 for p in obj['programs']:programs+=len(p['glsl'])
assert programs==16
mobile=next(o for o in report['objects'] if o['name']=='Mobile/Particles/Additive');assert any(b'SV_Target0 = u_xlat16_0 * vs_COLOR0' in (R/'source_data/shaders_preview22'/g['file']).read_bytes() for p in mobile['programs'] for g in p['glsl'])
# Integration and all known arena source colors: no synthetic light/gradient presets.
live=load('assets/data/live_arenas.json');assert all(len(a['color'])==3 and all(0<=c<=1 for c in a['color']) for a in live.values())
lib=(R/'src/lib.rs').read_text();menu=(R/'src/menu_fidelity.rs').read_text();rust=(R/'src/tmp_text.rs').read_text();shader=(R/'assets/shaders/tmp_distance_field_preview22.wgsl').read_text();arena=(R/'src/arena.rs').read_text();ci=(R/'.github/workflows/build.yml').read_text();apk=(R/'tools/verify_apk.py').read_text()
assert 'tmp_text::plugin' in lib and 'tmp_text::Label::new' in menu and 'Text::new(value.clone())' in menu
assert 'UiMaterialPlugin::<TmpMaterial>' in rust and 'fallback.display=Display::None' in rust and 'images.get(atlas).is_none()' in rust and 'face.chars.get' in rust
assert 'textureSample(atlas, atlas_sampler, uv).a' in shader and 'material.settings.y > 0.5' in shader and 'dpdx(texel)' in shader and 'result.rgb / max(result.a' in shader
assert 'live.background_color(requested)' in arena and 'python tools/verify_tmp_preview22.py' in ci and 'tmp_distance_field_preview22.wgsl' in apk
print(f'TMP: {len(faces)} original SDF atlases, {count} glyph/character records, {pixels} original alpha pixels; {checks} reference coverage cases; {programs} core GLSL programs; {len(live)} arena colors. Static/CPU verification only.')
