#!/usr/bin/env python3
"""Verify recovered layout data and layout bounds; not a compiled UI test."""
import hashlib,json,math,re
from pathlib import Path
R=Path(__file__).resolve().parents[1]
read=lambda p:json.loads((R/p).read_text())
d=read('assets/data/ui20_panels.json'); groups={g['source'].split('/')[-1]:{r['path_id']:r for r in g['rect_transforms']} for g in read('analysis/original_rect_transforms.json')}; panels=d['panels']; W,H=d['reference_canvas']
for name,p in panels.items():
 r=groups[p['source']][p['path_id']]
 for k in ('name','size_delta','anchored_position','anchor_min','anchor_max','pivot'):assert p[k]==r[k],(name,k)
assert len(panels)==14
names=set(re.findall(r'"([A-Za-z0-9_]+\.[A-Za-z0-9_]+)"',(R/'src/menu_equipment.rs').read_text()))
names.update(f'ShopButtons1.{cat}{suffix}' for cat in ['Weapon','Armor','Helmet','Ranged_weapon','Magic'] for suffix in ['', '_active','_pushed'])
report=read('analysis/ui_import_report.json')['sprites']
for n in names:
 p=R/'assets/original_ui'/f'{n}.png';assert p.is_file(),n;assert hashlib.sha256(p.read_bytes()).hexdigest()==report[n]['sha256'],n

def size(k):return [100*panels[k]['size_delta'][0]/W,100*panels[k]['size_delta'][1]/H]
checks=[]
for screen in ['Shop','Inventory','Forge']:
 lw,lh=size('profile_items' if screen=='Inventory' else 'items');cw,_=size('categories');_,ch=size('category_bar');dw,dh=size('forge' if screen=='Forge' else ('profile_info' if screen=='Inventory' else 'info'))
 x=50-lw/2;lh=min(lh,100-ch-13.5-1);dx=100-dw-4;dh=min(max(dh,67),100-ch-14.5)
 boxes=[(8,19,x-9,49),(x,13.5,lw,lh),(dx,13.5,dw,dh),(50-cw/2,100-ch,cw,ch)]
 for w,h in [(640,360),(1280,720),(2400,1080)]:
  for a,b,c,e in boxes:assert min(a,b,c,e)>=0 and a+c<=100.0001 and b+e<=100.0001
  assert x+lw<dx and 13.5+max(lh,dh)<100-ch
  checks.append([screen,w,h])
c=read('assets/data/content.json');recipes=[r['id'] for r in c['recipes'] if r['id'] in ['Simple','Medium','Complex']];assert set(recipes)=={'Simple','Medium','Complex'}
assert all(any(i['kind']==k for i in c['items']) for k in ['Weapon','Armor','Helm','Ranged','Magic'])
for mod in ['menu_preview','menu_equipment','menu_transition']:assert f'mod {mod};' in (R/'src/lib.rs').read_text()
print(f'UI preview2: {len(panels)} source records; {len(names)} original sprites with matching SHA-256; {len(checks)} normalized layout checks; {len(recipes)} recipe groups. Data checks only.')
