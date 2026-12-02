#!/usr/bin/env python3
"""Source equality, geometry, and reference math checks; does not execute Rust."""
import json, math, pathlib, xml.etree.ElementTree as ET
R=pathlib.Path(__file__).resolve().parents[1]
def read(n):return json.loads((R/n).read_text())
def text(n):return (R/n).read_text()
forge=ET.parse(R/'source_data/config/forge.xml').getroot(); users=ET.parse(R/'source_data/config/usersDefault.xml').getroot();c=read('assets/data/forge_economy.json');cur=next(e for e in users.iter('Currencies') if 'ForgeMaterial1' in e.attrib)
assert c['initial']==[int(cur.get('ForgeMaterial'+str(i))) for i in range(1,4)]
rows=checks=0
for name,d in c['recipes'].items():
 r=next(r for r in forge.iter('Recipe') if r.get('Name')==name)
 assert d['prices']=={b.get('Name'):[p.attrib for p in b] for b in r.find('Prices')}
 assert d['slots']=={i.get('Type'):i.get('Prices') for i in r.find('Items')}
 assert d['variations']==[{'slot':v.find('Conditions/Item').get('Type') if v.find('Conditions/Item') is not None else None,'perks':[p.get('Name') for p in v.find('Enchantments')]} for v in r.find('Variations')]
 rows+=sum(map(len,d['prices'].values()))
 for b in d['prices'].values():
  for l in range(1,101):
   matched=[x for x in b if 'Level' in x and int(x['Level'])==l] if any('Level'in x and int(x['Level'])==l for x in b) else [x for x in b if 'Level' not in x and int(x.get('MinLevel',1))<=l<=int(x.get('MaxLevel',10**9))]
   assert len(matched)==1,(name,l);assert all(int(matched[0].get('ForgeMaterial'+str(i),0))>=0 for i in range(1,4));checks+=1
assert rows==1275 and len(c['recipes'])==5
G={a['source'].split('/')[-1]:{r['path_id']:r for r in a['rect_transforms']} for a in read('analysis/original_rect_transforms.json')}
W,H=2730,1536
def resolve(group,i):
 r=G[group][i];p=r['parent']
 if r['name'] in ('[Shop]','[Profile]'):return 0,0,W,H
 px,py,pw,ph=resolve(group,p[1]) if p[0]==0 and p[1] in G[group] else (0,0,W,H)
 mn,mx,po,sz,pv=[r[k] for k in ('anchor_min','anchor_max','anchored_position','size_delta','pivot')];w=pw*(mx[0]-mn[0])+sz[0];h=ph*(mx[1]-mn[1])+sz[1];return px+pw*(mn[0]+(mx[0]-mn[0])*pv[0])+po[0]-w*pv[0],py+ph*(mn[1]+(mx[1]-mn[1])*pv[1])+po[1]-h*pv[1],w,h
for b in read('assets/data/ui20_dynamic.json').values():
 group,i,parent=b['source'],b['path_id'],b['parent'];assert G[group][i]['name']==b['source_name'];x,y,w,h=resolve(group,i);px,py,pw,ph=resolve(group,parent);r=[(x-px)/pw,(py+ph-y-h)/ph,w/pw,h/ph];assert all(math.isclose(a,c,abs_tol=1e-8) for a,c in zip(r,b['relative']));x,y,w,h=[100*n for n in r];top=max(y,12);assert min(x,top,w,h)>0 and x+min(w,98-x)<=100 and top+min(h,94-top)<=100
# Real-time reference arithmetic and continuous list bounds, not Rust runtime tests.
for fps in (60,120):
 t=0;swaps=0;prev=0
 while t<.38:
  prev=t;t+=1/fps
  if prev<.16<=t:swaps+=1
 assert swaps==1 and 0<=t-.38<=1/fps+1e-9
for n in (0,1,5,50,236):
 for h in (100,200,600):
  maximum=max(0,n*44-2-h);assert maximum>=0
  if n*44-2>h:assert abs(n*44-2-maximum-h)<1e-9
p=read('assets/data/magic.json')['perks']
def flat(n):
 yield n
 for c in n['children']:yield from flat(c)
g=list(flat(p['PERK_GUST_SET_WIND_MAKER']['raw']));assert any(n['attrs'].get('Value1')=='?Hit[].BodyPart' and n['attrs'].get('Value2')=='Legs' for n in g);assert any(n['attrs'].get('Name')=='StackCount' and n['attrs'].get('Value')=='3' for n in g)
f=p['PERK_CORDYCEPS_FUNGUS_SET'];assert f['params']['DotCount']=='5' and f['params']['DotCDTime']=='60';assert any(n['tag']=='ModFlag' and n['attrs'].get('Name')=='DotTick' and n['attrs'].get('Frames')=='1' for n in flat(f['raw']))
d=list(flat(p['PERK_DIRECTOR_SET_PLOT_TWIST']['raw']));assert any(n['tag']=='MagicCharged' for n in d) and any(n['tag']=='ModFlag' and n['attrs']=={'Frames':'60','Name':'Gag'} for n in d)
body=read('assets/equipment/physics.json')['body'];legs=[b for b in body if b['name'].startswith(('EThigh','ECalf','EInstep'))];assert len(legs)==6
for name,needles in {'src/forge_economy.rs':['afford(p,c)?','debit(p,c)','atomic_purchase'],'src/equipment_scroll.rs':['iter_just_released','drag.moved','limit(','-7.*dt'],'src/combat.rs':['hurt_body_regions','legs:c.legs','resolve_contact'],'src/damage.rs':['confirmed_body_hit'],'src/mythic_extra.rs':['legs&&b.motion.elevation<=0.','s.pulse_wait=1','observe_charge','s.pulse_wait=60'],'src/menu_transition.rs':['self.elapsed-OUT','long_frame_preserves_elapsed']}.items():
 for n in needles:assert n in text(name),(name,n)
assert 'x.gust.stacks=3' not in text('src/mythic_extra.rs')
print(json.dumps({'recipe_groups':5,'price_rows':rows,'price_level_checks':checks,'table_source_records':2,'leg_collision_edges':len(legs),'source_mythic_conditions_checked':3,'reference_fps_modes':[60,120],'scope':'XML, data, source assertions and Python reference arithmetic; no Rust/Android runtime'},indent=2))
