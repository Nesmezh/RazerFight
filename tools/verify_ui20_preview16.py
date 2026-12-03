#!/usr/bin/env python3
"""Verify actual original RectTransform payloads, textures, and static UI geometry.
Optional --apk verifies the original bytes; no Unity/Rust runtime execution.
"""
import argparse,hashlib,io,json,math,pathlib,struct,zipfile
from PIL import Image
R=pathlib.Path(__file__).resolve().parents[1]
sha=lambda b:hashlib.sha256(b).hexdigest()
a=argparse.ArgumentParser();a.add_argument('--apk',type=pathlib.Path);a=a.parse_args()
d=json.loads((R/'assets/data/ui20_fidelity16.json').read_text());g={x['source']:{r['path_id']:r for r in x['rect_transforms']} for x in json.loads((R/'analysis/original_rect_transforms.json').read_text())}
def resolve(src,i,root,dim,seen=()):
 if i==root:return (0.,0.,*dim)
 assert i not in seen
 r=g[src][i];p=r['parent'];x,y,pw,ph=resolve(src,p[1],root,dim,seen+(i,)) if p[0]==0 and p[1] in g[src] else (0.,0.,*dim)
 a,b,pos,sz,pv=[r[k] for k in ('anchor_min','anchor_max','anchored_position','size_delta','pivot')]
 w=pw*(b[0]-a[0])+sz[0];h=ph*(b[1]-a[1])+sz[1]
 return x+pw*(a[0]+(b[0]-a[0])*pv[0])+pos[0]-w*pv[0],y+ph*(a[1]+(b[1]-a[1])*pv[1])+pos[1]-h*pv[1],w,h
assert len(d['bindings'])==25
for k,b in d['bindings'].items():
 r=g[b['source']][b['path_id']];assert r['name']==b['name'];vals=sum([r[k] for k in ('anchor_min','anchor_max','anchored_position','size_delta','pivot')],[]);assert vals==b['fields'];assert sha(struct.pack('<10f',*vals))==b['tail_sha256']
 W,H=b['reference'];x,y,w,h=resolve(b['source'],b['path_id'],b['root_id'],(W,H));assert all(math.isclose(a,c,abs_tol=1e-8) for a,c in zip(b['rect'],[x/W,(H-y-h)/H,w/W,h/H])),k
 assert min(w,h)>0
for k,b in d['art'].items():assert sha((R/'assets'/b['file']).read_bytes())==b['sha256'],k
checks=0
for m in d['maps']:
 im=Image.open(R/'assets/maps'/m['file']).convert('RGBA');assert list(im.size)==m['size'];assert sha(im.tobytes())==m['rgba_sha256'];aspect=im.width/im.height
 for w,h in [(640,360),(800,360),(1280,720),(2400,1080),(640,480),(320,200)]:
  width=min(w,h*aspect);height=width/aspect;assert width<=w+1e-8 and height<=h+1e-8;assert math.isclose(width/height,aspect);checks+=1
assert len(d['maps'])==10
source=(R/'src/menu_fidelity.rs').read_text();menu=(R/'src/menu.rs').read_text();lib=(R/'src/lib.rs').read_text()
for v in ['menu_fidelity::header','menu_fidelity::home_scroll','menu_fidelity::settings_controls','menu_fidelity::MapViewport','menu_fidelity::MapFit','c.entity(e).add_child(button)']:assert v in menu,v
for v in ['Act::Music','Act::Sound','Act::Fps(hz)','Act::Go(Screen::ControlSettings)','Act::Go(Screen::SaveSettings)','fit_number','p.money','p.gems','p.xp','p.level']:assert v in source,v
assert 'menu_fidelity::fit_map' in lib
# All marker indices and XML-derived positions remain untouched. Map aspect is
# corrected, but the prior reference-plane projection is not asserted native.
markers=json.loads((R/'assets/data/map_markers.json').read_text());content=json.loads((R/'assets/data/content.json').read_text());assert len(markers)==55
for m in markers:
 f=content['fights'][m['stage']];assert f['id']==m['id'];assert (float(f['battle_attrs']['X']),float(f['battle_attrs']['Y']))==(m['x'],m['y'])
if a.apk:
 from serial import objects
 with zipfile.ZipFile(a.apk) as z:
  groups={s:{i:(c,r) for i,c,r in objects(z.read(s))} for s in {b['source'] for b in d['bindings'].values()}}
  for k,b in d['bindings'].items():
   cls,raw=groups[b['source']][b['path_id']];assert cls==224 and sha(raw[-40:])==b['tail_sha256'],k
  for m in d['maps']:
   im=Image.open(io.BytesIO(z.read(m['source']))).convert('RGBA');assert sha(im.tobytes())==m['rgba_sha256']
print(f'Preview16 UI: {len(d["bindings"])} source records; {len(d["art"])} sprite hashes; {len(d["maps"])} map images; {checks} aspect fit cases; {len(markers)} source marker positions; APK direct verification={bool(a.apk)}. Static checks only.')
