#!/usr/bin/env python3
"""Source-data and static wiring audit. Does not execute Bevy or Rust tests."""
import hashlib,json,math,re,xml.etree.ElementTree as ET
from pathlib import Path
R=Path(__file__).resolve().parents[1]
read=lambda p:json.loads((R/p).read_text())
text=lambda p:(R/p).read_text()
cat=read('assets/data/mythic_forge.json'); orig=ET.parse(R/'source_data/config/forge.xml').getroot()
ids=set(); price_rows=0
for g in cat['groups']:
 x=next(x for x in orig.iter('Recipe') if x.get('Name')==g['id']);assert x.get('Alias')==g['alias']
 assert g['perks']==[p.get('Name') for p in x.findall('./Variations/Variation/Enchantments/Perk')]
 assert g['slots']==[p.get('Type') for p in x.findall('./Items/Item')]
 assert len(g['slots'])==5 and len(g['perks'])==4 and not(ids&set(g['perks']));ids.update(g['perks'])
 assert g['prices']=={p.get('Name'):[c.attrib for c in p] for p in x.findall('./Prices/PriceBlock')};price_rows+=sum(map(len,g['prices'].values()))
assert [g['id'] for g in cat['groups']]==['Complex','Complex2','Complex3'];assert len(ids)==12 and ids=={d['id'] for d in cat['effects']}
c=read('assets/data/content.json');sets=read('assets/data/coverage_extras.json')['sets'];items={i['id']:i['kind'] for i in c['items']}
for d in cat['effects']:
 assert len(sets[d['id']])==5 and len(set(sets[d['id']]))==5
 assert {items[i] for i in sets[d['id']]}==set(cat['groups'][0]['slots'])
 for l in ['eng','rus']:
  assert all(c['localization'][l][d[k]] for k in ['name','description'])
 assert d['id'] in text('src/enchant.rs')
geo=read('assets/data/ui20_source_geometry.json');W,H=geo['reference_canvas'];groups={g['source'].split('/')[-1]:{r['path_id']:r for r in g['rect_transforms']} for g in read('analysis/original_rect_transforms.json')}
def resolve(g,i,seen=()):
 r=groups[g][i];p=r['parent'];assert i not in seen
 if g in ('level4','level7') and r['name'] in ('[Shop]','[Profile]'):return 0.,0.,W,H
 px,py,pw,ph=resolve(g,p[1],seen+(i,)) if p[0]==0 and p[1] in groups[g] else (0.,0.,W,H)
 mn,mx,po,sz,pv=[r[k] for k in ('anchor_min','anchor_max','anchored_position','size_delta','pivot')]
 w=pw*(mx[0]-mn[0])+sz[0];h=ph*(mx[1]-mn[1])+sz[1]
 return px+pw*(mn[0]+(mx[0]-mn[0])*pv[0])+po[0]-w*pv[0],py+ph*(mn[1]+(mx[1]-mn[1])*pv[1])+po[1]-h*pv[1],w,h
for b in geo['bindings'].values():
 r=groups[b['source']][b['path_id']];assert all(b[k]==r[k] for k in ['name','pivot','size_delta']);x,y,w,h=resolve(b['source'],b['path_id']);assert all(math.isclose(a,c,abs_tol=1e-8) for a,c in zip(b['rect'],[x/W,(H-y-h)/H,w/W,h/H]))
assert len(geo['bindings'])==18
panels=read('assets/data/ui20_panels.json')['panels'];ch=100*panels['category_bar']['size_delta'][1]/H
rect=lambda k:[100*x for x in geo['bindings'][k]['rect']];checks=0
for screen in ['Shop','Inventory','Forge']:
 x,y,w,h=rect('profile_items' if screen=='Inventory' else 'shop_items');y=max(13,y);h=min(h,100-ch-y-1)
 dx,dy,dw,dh=rect('profile_info')
 if screen=='Forge':dw=100*panels['forge']['size_delta'][0]/W;dx=99-dw;dy=min(dy,13.5);dh=67
 dx=min(max(dx,x+w+1),99-dw);dy=max(dy,13);dh=min(max(dh,64),100-ch-dy-1)
 for sw,sh in [(640,360),(1280,720),(2400,1080)]:
  for a,b,c,e in [(x,y,w,h),(dx,dy,dw,dh),(8,19,x-9,49)]:assert min(a,b,c,e)>=0 and a+c<=100.0001 and b+e<=100.0001
  assert x+w<dx and y+h<100-ch and dy+dh<100-ch;checks+=1
art=set(re.findall(r'"((?:FightPause|DialogStripes)\.[A-Za-z0-9_]+)"',text('src/menu_source.rs')));sprites=read('analysis/ui_import_report.json')['sprites']
for n in art:assert hashlib.sha256((R/'assets/original_ui'/f'{n}.png').read_bytes()).hexdigest()==sprites[n]['sha256'],n
v=text('src/vfx.rs').split('fn draw_mythics(')[1].split('fn draw_status(')[0];seq=set(re.findall(r'"(mgc_[A-Za-z0-9_]+)"',v));assert seq<=set(read('assets/data/vfx18.json')['sequences']) and len(seq)==12
for f,needles in {'src/profile.rs':['pub mythic_enchantments:','#[serde(default)]','p.mythic_enchantments.entry'], 'src/mythic_forge.rs':['pub const SLOTS','pub fn apply','p.owned.contains_key','p.mythic_enchantments.insert','separate_slots_and_full_set'], 'src/campaign.rs':['mythic_forge::resolved(p)','pub fn active(&self)->bool{self.screen==Screen::Fight}','Screen::Fight|Screen::Pause'], 'src/enchant.rs':['slots.iter().all(|s|s==id)','native_mythic','sets.insert(p.id.clone())'], 'src/menu_equipment.rs':['Act::ApplyMythic','Act::MythicPicker','menu_source::percent_rect'], 'src/lib.rs':['mod mythic_forge;','mod menu_source;','ui::mythic_status']}.items():
 for n in needles:assert n in text(f),(f,n)
print(json.dumps({'recipe_groups':3,'mythic_ids':len(ids),'native_equipment_slots':60,'original_price_rows':price_rows,'localization_languages_checked':2,'source_geometry_records':len(geo['bindings']),'original_pause_settings_sprite_hashes':len(art),'panel_bounds_checks':checks,'vfx_sequence_references':len(seq),'limitations':'Data/static checks only; original economy and dynamic UI not reproduced; Rust and Android runtime untested.'},indent=2))
