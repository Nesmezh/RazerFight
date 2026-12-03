#!/usr/bin/env python3
"""Verify native UI2 bindings against original source bytes and test layout math.
This does not execute Bevy or verify runtime visual parity."""
import json, hashlib, math, zipfile, struct
from pathlib import Path
from serial import objects
from import_ui2_layout import build, nodes
R=Path(__file__).resolve().parents[1]
d=json.loads((R/'assets/data/original_ui2_layout.json').read_text());assert d==build()
G=json.loads((R/'analysis/original_ui_scene_graph.json').read_text());S={s['source']:{n['path_id']:n for n in s['nodes']} for s in G['scenes']}
ui=json.loads((R/'analysis/ui_import_report.json').read_text())['sprites'];files={}
with zipfile.ZipFile(R/'source_data/original_ui_scene_files.zip') as z:
 for b in list(d['bindings'].values())+d['profile_audit']:
  src=b['source'];raw=z.read(src);assert hashlib.sha256(raw).hexdigest()==b['source_sha256'];
  if src not in files:files[src]={i:(c,buf) for i,c,buf in objects(raw)}
  cls,buf=files[src][b['id']];assert cls==224
  n=S[src][b['id']];assert buf[-40:]==struct.pack('<10f',*sum([n[k] for k in ('anchor_min','anchor_max','anchored_position','size_delta','pivot')],[]));assert n['name']==b['name']
  for name in b['sprites']:
   v=ui[name];p=R/'assets'/v['file'];assert hashlib.sha256(p.read_bytes()).hexdigest()==v['sha256'],name
assert d['cell_size']==[800,400] and d['bottom_cell_size']==[236,236] and d['bottom_panel_size'][1]==235
assert d['map_panel_size'][1]==1300
b=d['bindings'];r=lambda k:b[k]['rect']
def inside(a,z):return a[0]>=z[0]-1e-6 and a[1]>=z[1]-1e-6 and a[0]+a[2]<=z[0]+z[2]+1e-6 and a[1]+a[3]<=z[1]+z[3]+1e-6
for k in ('music','sound','credits','language','settings_header','settings_top','settings_bottom'):assert inside(r(k),r('settings_roll')),k
for k in ('cell_level','cell_equipped','cell_owned'):
 x,y,w,h=r(k);assert inside([x,y-0.15,w,h],[0,0,1,1]),k
assert inside(r('cell_lock'),[0,0,1,1]);assert inside(r('shop_table'),[0,0,1,1]);assert inside(r('map_panel'),[0,0,1,1])
for k in ('shop_roll_top_right','shop_roll_bottom_right'):
 x,y,w,h=r(k);assert inside([x-w,y,w,h],[0,0,1,1])
# Test same pitch and hit bounds formulas as native scroll, including fractional offsets.
cases=0
for width in (70,100,150,180,220,320,500,700):
 pitch=max(20,width/2+2)
 for count in (1,5,50,864):
  for height in (80,140,200,500):
   limit=max(0,count*pitch-2-height)
   for off in (0,limit*.13,limit*.5,limit):
    for i in range(count):
     y=i*pitch+pitch*.5-off
     if 0<=y<height:
      pos=y+off;assert int(pos//pitch)==i and pos%pitch<pitch-2;cases+=1
   for i in (0,count-1):assert (i*pitch+pitch-1)%pitch>=pitch-2
assert cases>0
m=(R/'src/menu.rs').read_text();f=(R/'src/menu_fidelity.rs').read_text();e=(R/'src/menu_equipment.rs').read_text();s=(R/'src/equipment_scroll.rs').read_text()
for v in ('original_settings','SettingsAdvanced','MapPage','map_lamps','source_rect("map_panel")','settings_controls'):assert v in m,v
for v in ('source_ui::settings','source_rect("map_lamp")','source_rect("map_location")','Act::Music','Act::Sound','Act::Go(Screen::Tools)'):assert v in f,v
for v in ('shop_paper','source_rect("shop_table")','source_rect("cell_image")','source_rect("cell_level")','source_rect("cell_lock")','Act::Buy','Act::Equip','Act::Upgrade','Act::TryItem'):assert v in e,v
for v in ('adapt_pitch','shop_cell_aspect','pos%pitch','With<Cell>','drag.moved'):assert v in s,v
print(f'UI2: {len(b)} runtime layout records, {len(d["profile_audit"])} profile audit records, {len(files)} source files, {cases} visible-cell hit tests; static source/data checks only.')
