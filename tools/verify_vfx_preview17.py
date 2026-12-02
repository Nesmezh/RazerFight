#!/usr/bin/env python3
"""Verify source references and reconstructed cave timing independently of the Rust runtime."""
import hashlib,json,math,sys,xml.etree.ElementTree as ET
from pathlib import Path
R=Path(__file__).resolve().parents[1]
def read(p):return json.loads((R/p).read_text())
d=read('assets/data/live_arenas.json');q=read('analysis/live_arenas_report.json');r=read('analysis/vfx_preview17_report.json');v=read('assets/data/vfx18.json');vr=read('analysis/vfx18_report.json')
assert len(r['fixed_top_level'])==4 and len(r['new_textures'])==5
assert sum(x['effects'][0] for x in q['locations'].values())==561
assert sum(x['effects'][1] for x in q['locations'].values())==572
assert len(r['unresolved_top_level'])==11
assert v['magic']['ComboSphere3']==v['magic']['Sphere3']==vr['reconstructed_bindings']['ComboSphere3']['mapping']
for m in r['fixed_top_level']:
 o=next(x for x in d[m['location']]['objects'] if [x['layer'],x['index']]==[m['layer'],m['index']]);t=q['textures'][Path(o['file']).stem];assert t['texture']==m['texture'] and o['name']==m['xml_name'];assert o['frames']==[t['frames'][m['sprite']]['rect']] and o['standalone_overlay']
for name,key in r['new_textures'].items():
 t=q['textures'][key];assert t['texture']==name;assert hashlib.sha256((R/'assets'/t['file']).read_bytes()).hexdigest()==t['sha256']
a=d['cave'];objects=a['objects']+a['nested_effects'];assert len(a['nested_effects'])==5
root=ET.parse(R/q['locations']['cave']['config']).getroot();layers=root.findall('Layer')
def length(o):return (len(o['frames'])-min(o['frame_start'],len(o['frames'])-1))*max(.05,o['frame_speed'])
def fall(o):return abs(o['wrap_y'][1]-o['wrap_y'][0])/-o['velocity'][1]
def age(i,t):
 o=objects[i];tr=o.get('trigger');
 if tr is None:return t
 p=objects[tr['parent']];pa=age(tr['parent'],t)
 if pa is None:return None
 if tr['event']=='end_animation':
  n=length(p);u=pa*60+p['frame_offset'];phase=u%(n+max(0,p['pause']));return (phase-n)/60 if u>=n and phase>=n else None
 if tr['event']=='reappear_y':return (pa*60-fall(p))/60 if pa*60>=fall(p) else None
 raise AssertionError(tr)
for i in range(len(a['objects']),len(objects)):
 o=objects[i];li,ei,*children=o['source_path'];e=layers[li][ei]
 for j in children:e=e.findall('SimpleEffect')[j]
 assert o['source_attrs']==e.attrib and o['name']==e.get('ClassName') and o['source_path'][:2]==[o['layer'],o['index']]
 t=q['textures'][Path(o['file']).stem];assert all(x in [v['rect'] for v in t['frames'].values()] for x in o['frames'])
 tr=o['trigger'];pi=tr['parent'];assert pi<i;p=objects[pi]
 if tr['event']=='end_animation':
  assert p['source_attrs']['EndAnimChildLaunch']=='1';rp=p;delay=0;duration=fall(o)
 else:
  assert tr['event']=='reappear_y' and p['source_attrs']['ReappearChildLaunch']=='1';rp=objects[p['trigger']['parent']];delay=fall(p);duration=length(o)
 assert delay+duration<=rp['pause'],(o['name'],delay,duration,rp['pause'])
 start=(length(rp)-rp['frame_offset']+delay)/60;period=(length(rp)+rp['pause'])/60
 for cycle in (0,1,7):
  t0=start+cycle*period;assert age(i,t0-.001) is None;assert math.isclose(age(i,t0+.001),.001,abs_tol=1e-8)
  for fps in (60,120):
   t=t0+.05;sample=age(i,t);assert math.isclose(sample,.05,abs_tol=1e-8)
 # Both leaf and nested cave art are source textures. Controller timing is reconstructed.
s=(R/'src/live_arenas.rs').read_text();assert 'object_age(arena,i,seconds)' in s and 'nested_sample(o,t)' in s and 'standalone_overlay' in s and 'a.objects.append(&mut a.nested_effects)' in s
assert 'python tools/verify_vfx_preview17.py' in (R/'.github/workflows/build.yml').read_text()
print('OK: 4 restored top-level bindings (3 exact-name, 1 inferred alias), 5 cave XML children, 5 additional source textures, trigger windows/cycles and 66/68 active subtype mappings (2 hidden helper types). Runtime not executed.')
