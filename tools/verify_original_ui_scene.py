#!/usr/bin/env python3
"""Verify source-derived UI transfer. Checks source payloads, PNGs, XML and integration;
not a substitute for an Android runtime screenshot comparison."""
import collections,hashlib,json,math,struct,zipfile,xml.etree.ElementTree as ET
from pathlib import Path
from PIL import Image
from serial import objects
R=Path(__file__).resolve().parents[1]
sha=lambda b:hashlib.sha256(b).hexdigest()
def read(p):return json.loads((R/p).read_text())
def verify():
 scene=read('analysis/original_ui_scene_graph.json');ui=read('analysis/ui_import_report.json');dojo=read('assets/data/original_dojo_ui.json');wheel=read('assets/data/original_menu_wheel.json')
 archive=R/'source_data/original_ui_scene_files.zip';assert sha(archive.read_bytes())==scene['source_archive_sha256'];counts=collections.Counter();refs=collections.Counter()
 with zipfile.ZipFile(archive) as z:
  assert z.testzip() is None
  for src in scene['scenes']:
   raw=z.read(src['source']);assert sha(raw)==src['sha256'];obj={p:(c,d) for p,c,d in objects(raw)};counts['files']+=1
   for node in src['nodes']:
    cl,d=obj[node['path_id']];assert cl==224;counts['nodes']+=1
    assert struct.unpack_from('<iq',d)==(0,node['game_object_id'])
    fields=sum([node[k] for k in ('anchor_min','anchor_max','anchored_position','size_delta','pivot')],[]);assert d[-40:]==struct.pack('<10f',*fields)
    go=obj[node['game_object_id']][1];assert bool(go[-1])==node['active_self']
    for comp in node['components']:
     c,d=obj[comp['path_id']];assert c==comp['class_id'] and sha(d)==comp['sha256'];counts['components']+=1
     if c==114:
      counts['monobehaviours']+=1;refs.update(comp['sprite_refs'])
  assert dict(counts)==scene['counts'];assert dict(refs)==scene['sprite_references'];assert len(refs)==272
  x=z.read(dojo['source_xml']);assert sha(x)==dojo['source_xml_sha256'];root=ET.fromstring(x);W,H=dojo['world'];assert (float(root.get('Width')),float(root.get('Height')))==(W,H)
  assert dojo['floor']==float(root.get('Floor'));expected=[];front=False
  for l in root.findall('Layer'):
   if l.get('Type')=='2':front=True;assert l.find('ModelsViewer').attrib==dojo['viewer'];continue
   for e in l:
    if e.tag not in ('Image','SimpleEffect'):continue
    expected.append((front,e))
  assert len(expected)==len(dojo['layers'])==18
  for (front,e),l in zip(expected,dojo['layers']):
   assert front==l['front'] and dict(e.attrib)==l['source_xml'];x,y,w,h=[float(e.get(k)) for k in ('X','Y','Width','Height')];assert all(math.isclose(a,b,abs_tol=1e-10) for a,b in zip(l['rect'],[(W/2+x-w/2)/W,(H/2+y-h/2)/H,w/W,h/H]));assert l['file']==dojo['sprites'][l['name']]['file']
  assert sha(z.read(wheel['source']))==wheel['source_sha256'];menu=next(s for s in scene['scenes'] if s['source']==wheel['source']);nodes={n['path_id']:n for n in menu['nodes']};assert nodes[wheel['wheel_path_id']]['size_delta']==wheel['wheel_size'];assert nodes[wheel['button_path_id']]['name']=='MenuButton'
  for p in wheel['parts']:
   node=nodes[p['path_id']];assert node['parent']==[0,wheel['wheel_path_id']];assert p['flip_x']==(node['local_scale'][0]<0);assert p['sprite'] in [ref for c in node['components'] for ref in c.get('sprite_refs',[])]
 assert sorted(set(refs)-set(ui['sprites']))==scene['unresolved_sprites'];assert not scene['decode_failures'];assert len(scene['new_sprites'])==98
 for key in scene['new_sprites']:
  v=ui['sprites'][key];p=R/'assets'/v['file'];assert sha(p.read_bytes())==v['sha256'];assert list(Image.open(p).size)==v['size']
 for name,v in dojo['sprites'].items():
  p=R/'assets'/v['file'];assert sha(p.read_bytes())==v['sha256'];im=Image.open(p).convert('RGBA');assert list(im.size)==v['size'] and sha(im.tobytes())==v['rgba_sha256']
 assert len(dojo['sprites'])==11
 s=(R/'src/menu.rs').read_text();home=s[s.index(' Screen::Home=>',s.index('pub fn draw')):s.index(' Screen::ArenaSelect=>',s.index('pub fn draw'))];assert 'crate::original_dojo::draw' in s and 'Screen::Tools=>' in home and 'Act::ToggleMenu' in s and 'menu_fidelity::menu_wheel' in s;assert 'Screen::Home=>{}' in home
 assert all(f'Act::Go(Screen::{x})' in home for x in ('ArenaSelect','MagicLab','Forge','Perks','Achievements','Editor'))
 assert 'mod original_dojo;' in (R/'src/lib.rs').read_text();assert 'original_dojo::fit' in (R/'src/lib.rs').read_text();assert 'Act::Go(Screen::Tools)' in (R/'src/menu_fidelity.rs').read_text()
 # Cover math: non-distorted world view at standard and unusual aspect ratios.
 for w,h in ((640,360),(1536,691),(2400,1080),(320,200),(4200,800)):
  a=W/H;vw=w/h;sx,sy=(a/vw,1) if vw<a else (1,vw/a);assert sx>=1 and sy>=1 and math.isclose(w*sx/(h*sy),a)
 print(f'Original UI: {counts["files"]} original files, {counts["nodes"]} transforms, {counts["components"]} components, {len(refs)} named sprite references, {len(scene["new_sprites"])} restored sprites, {len(scene["unresolved_sprites"])} unresolved names, {len(dojo["layers"])} original dojo objects, {len(dojo["sprites"])} HD crops. Static/data checks only.')
if __name__=='__main__':verify()
