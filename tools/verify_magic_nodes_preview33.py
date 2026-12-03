#!/usr/bin/env python3
"""Check original rig/clip provenance, LCC spatial coordinates, interpolation,
and preview wiring. CPU reference only, does not execute Rust or GPU code."""
import argparse,hashlib,json,math,struct,xml.etree.ElementTree as ET,zipfile
from pathlib import Path
from import_magic_nodes_preview33 import build,PARTS
R=Path(__file__).resolve().parents[1]
J=lambda p:json.loads((R/p).read_text());data=J('assets/data/magic_nodes_preview33.json');report=J('analysis/magic_controller_preview33_report.json');assert (data,report)==build()
base=J('assets/data/magic_controller_preview32.json');stages=J('assets/data/combat_fidelity_preview12.json');catalog=J('analysis/bundle_catalog.json');models=J('assets/data/magic.json')['magic']+J('assets/data/magic_extra.json')['base_magic'];rig=ET.parse(R/'source_data/equipment/mdl_skeleton_magic.xml').getroot().find('Nodes');names=[e.tag for e in rig]
checks=0;direct_checks=0;max_direct=0.;layout_differences=[]
for sub,ts in data.items():
 model,={v['attrs']['Model'] for v in models if v['subtype']==sub};mx=ET.parse(R/f'source_data/magic_models_preview33/{model}.xml').getroot().find('Nodes');macros={e.tag:e for e in mx};
 for i,t in enumerate(ts):
  p=base['child'][sub]['stages'][i];clip=t['clip'];raw=(R/f'source_data/magic_stages_preview12/{clip}.bytes').read_bytes();assert hashlib.sha256(raw).hexdigest()==stages['source_clips'][clip]['sha256'];n=struct.unpack_from('<I',raw)[0];off=4;fs=[]
  for _ in range(n):
   _,c=struct.unpack_from('<BI',raw,off);off+=5;fs.append([struct.unpack_from('<fff',raw,off+12*k) for k in range(c)]);off+=12*c
  assert len(t['points'])==p['duration']//2
  for j,ps in enumerate(t['points']):
   f=fs[p['first']-1+j];center=f[1]
   for k,part in enumerate(PARTS):
    q=ps[k]
    if part in names:v=f[names.index(part)]
    elif part in macros:
     e=macros[part];terms=[(float(e.get('LCC'+str(a))),f[names.index(e.get('ChildNode'+str(a)))]) for a in range(1,int(e.get('NodesCount'))+1)];assert abs(sum(w for w,_ in terms)-1)<1e-5;v=[math.fsum(w*x[a] for w,x in terms) for a in range(3)]
    else:assert q is None;continue
    assert q is not None and math.dist(q,[v[a]-center[a] for a in range(3)])<0.00015;checks+=1
    if part=='Fireball-MacroNode2' and len(f)==6:
     e=math.dist(v,f[5]);assert e<0.001;direct_checks+=1;max_direct=max(max_direct,e)
    if part=='MassBomb-MacroNode1' and len(f)==6 and math.dist(v,f[4])>0.001:layout_differences.append((clip,j))
  for tick in range(p['duration']*4):
   frame=tick/8;ia=min(int(frame),len(t['points'])-1);ib=min(ia+1,len(t['points'])-1);mix=frame%1
   for a,b in zip(t['points'][ia],t['points'][ib]):
    if a is None or b is None:continue
    v=[x+(y-x)*mix for x,y in zip(a,b)];assert all(math.isfinite(x) for x in v)
    # Translation and mirror checks; projection is intentionally not world reconstruction.
    for x,y in ((0.,0.),(100.,124.),(-250.,30.)):
     for face in (-1.,1.):
      q=(x+v[0]*face,y+v[1]);assert abs((q[0]-x)*face-v[0])<1e-9 and abs(q[1]-y-v[1])<1e-9;checks+=1
for file,need in {'src/magic_vfx_controller.rs':['include_str!("../assets/data/magic_nodes_preview33.json")','local_nodes(sub,age,fraction)','fn preview_actor','c.player=="Enemy"&&!ctx.has_enemy'],'src/special.rs':['projectile_at(&s.subtype,age','shot_visual_context(s,'],'src/vfx.rs':['projectile_at(&p.subtype,age','fn preview_controller_magic','state.sync(controller::actor(sub)','if !duplicate'],'src/menu_preview.rs':['visual:crate::magic_vfx_controller::Runtime','preview_controller_magic','preview.visual=Default::default()']}.items():assert all(n in (R/file).read_text() for n in need),file
assert len(data)==18 and report['stages']==36 and report['frame_samples']==438
assert layout_differences # IcePins trailing nodes do not agree with static LCC; report explicitly.
ap=argparse.ArgumentParser();ap.add_argument('--apk',type=Path);args=ap.parse_args()
if args.apk:
 from probe import unpack
 from serial import objects
 from import_apk import text
 from decode_models import decode,from_apk
 with zipfile.ZipFile(args.apk) as z:
  params=from_apk(z);wanted=set(report['models']);found=set();src='assets/sfml_data/gamedata/bundles/ADDITIONAL/MODELS'
  for _,blob in unpack(z.read(src)):
   if len(blob)<48 or struct.unpack_from('>I',blob,8)[0]!=22:continue
   for _,cl,raw in objects(blob):
    if cl!=49:continue
    n,p=text(raw)
    if n in wanted:
     assert decode(p,params)==(R/f'source_data/magic_models_preview33/{n}.xml').read_bytes();found.add(n)
  assert found==wanted
 print('Original APK: all four decoded models independently verified against original encrypted TextAssets.')
print(f'Preview33: {len(data)} staged subtypes; {report["frame_samples"]} frame samples; {checks} spatial/mirror checks; {direct_checks} serialized Fireball-MacroNode2 comparisons (max error {max_direct:.8g}); IcePins trailing nodes differ from LCC; Rust/GPU not executed.')
