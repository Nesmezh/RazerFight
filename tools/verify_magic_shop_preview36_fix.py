#!/usr/bin/env python3
"""Independent event/condition and finite-clock checks; no Rust/GPU execution."""
import argparse,collections,hashlib,json,math,xml.etree.ElementTree as ET,zipfile
from pathlib import Path
from import_magic_shop_preview36_fix import build
R=Path(__file__).resolve().parents[1];J=lambda p:json.loads((R/p).read_text());data,report=build();assert data==J('assets/data/magic_shop_preview36_fix.json');assert report==J('analysis/magic_controller_preview36_fix_report.json')
source={(a['move'],a['index']):a for a in J('analysis/magic_vfx_preview31_report.json')['actions']};moves={m.get('Name'):m for m in ET.parse(R/'source_data/config/animations/moves.xml').getroot().find('Moves')};checks=collections.Counter();assert report['template_bodies']==0 and report['template_count']==164 and report['shop_graphs']==25 and report['template_pause_graphs']==21 and not report['rejected'];assert 'ComboSphere3' not in data['shop'] and not report['combo_exact_binding']
class Model:
 def __init__(self,sub):self.sub=sub;self.live={};self.trace=[];self.last=-1
 def step(self,g,age):
  t=g['timeline']; end=min(age,t['duration']);
  for tick in range(self.last+1,end+1):
   now=tick*2;self.live={k:c for k,c in self.live.items() if c['profile']['looped'] or now-c['born']<c['ttl']}
   for c in t['commands']:
    if c['frame']!=tick or ('item_subtype'in c and c['item_subtype']!=self.sub):continue
    self.trace.append((tick,c['source_move'],c['index']));n=c['name'];kind=c['kind']
    if kind=='Effect':self.live[n]={**c,'born':now,'follow':c['follow']}
    elif kind=='StopEffect':self.live.pop(n,None)
    elif kind=='StopFollowEffect' and n in self.live:self.live[n]['follow']=False
   if tick==t['duration']:self.live={k:{**c,'follow':False} for k,c in self.live.items() if not c['profile']['looped']}
  self.last=end;self.live={k:c for k,c in self.live.items() if c['profile']['looped'] or age*2-c['born']<c['ttl']}
for sub,g in data['shop'].items():
 t=g['timeline'];assert t['first']==0 and t['frame_step']==1 and t['terminal'] and len(t['points'])==t['duration'];assert g['trial_ticks']>=g['spawn_delay']+t['duration']
 parent=moves[g['source_parent']];a=parent.find('Actions/CreatePlayer');start=moves[g['source_stages'][0]['move']];assert a.get('Name')==g['source_child'];
 if g['explicit_birth']:assert a.get('StartAnimation')==start.get('Name');checks['explicit_birth']+=1
 else:
  assert a.get('StartAnimation') is None and start.find('Events/Birth') is not None and start.find('Conditions/Name').get('Value')==a.get('Name') and start.find('Locks//Item[@Type="Weapon"][@SubType="'+g['weapon_subtype']+'"]') is not None;checks['implicit_birth']+=1
  cond=start.find('Conditions/CurrentAnimation')
  if cond is not None:assert cond.get('Player')=='Parent' and cond.get('Name') in data['memberships'][g['source_parent']];checks['birth_template']+=1
 if a.find('Item[@CopyParentType="Magic"][@Type="Weapon"]') is not None:assert g['weapon_subtype']==sub
 else:assert a.find('Item[@Type="Weapon"]').get('Name')=='MAGIC_FEAR_RAY' and g['weapon_subtype']=='FearRay' and sub=='FuturistChestRayMagic';checks['fixed_item']+=1
 assert g['spawn_delay']==(int(a.get('Frame'))-int(parent.get('FirstFrame')))*int(parent.get('MidFrames'));last=g['source_stages'][-1]
 if last['move']=='ShopMagicTryOnPause':assert 'MagicMissileEnd' in g['source_stages'][-2]['templates'] and 'ShopTryOn' in data['memberships'][g['source_parent']];checks['template_transition']+=1
 else:assert moves[last['move']].find('Actions/Delete[@Event="AnimationEnd"]') is not None;checks['delete_terminal']+=1

 for c in t['commands']:
  a=source[c['source_move'],c['index']];assert c['kind']==a['tag'] and c['name']==a['attrs'].get('Name','');assert c['source_event']==a['attrs'].get('Event','Frame');assert c['source_frame']==(int(a['attrs']['Frame']) if 'Frame'in a['attrs'] else None);assert 0<=c['frame']<t['duration'];checks['source']+=1
  if a['conditions']:assert ET.fromstring(a['conditions'])[0].get('SubType')==c['item_subtype']==g['weapon_subtype'];checks['predicate']+=1
  if c['kind']=='Effect':assert c['profile']['sequence']==a['attrs']['Sequence'].split('/')[-1];assert c['profile']['scale']==[float(a['attrs'].get('ScaleX',a['attrs'].get('Scale',1))),float(a['attrs'].get('ScaleY',a['attrs'].get('Scale',1)))];checks['effect']+=1
 for i,p in enumerate(t['points']):
  assert len(p)==7 and all(x is None or all(math.isfinite(v) for v in x) for x in p);checks['spatial']+=1
  if i:
   for a,b in zip(t['points'][i-1],p):
    if a is not None and b is not None:
     for k in (0.,.25,.5,.75,1.):assert all(min(x,y)-1e-6<=x+(y-x)*k<=max(x,y)+1e-6 for x,y in zip(a,b));checks['interpolation']+=1
 a=Model(g['weapon_subtype']);b=Model(g['weapon_subtype']);wrong=Model('Other');duration=g['trial_ticks']-g['spawn_delay'];
 for tick in range(duration+1):
  a.step(g,tick);b.step(g,tick);n=len(b.trace);b.step(g,tick);assert a.trace==b.trace and a.live==b.live and len(b.trace)==n;checks['repeat_tick']+=1
  wrong.step(g,tick)
 assert len(a.trace)==len(t['commands']);assert not a.live;assert len(wrong.trace)==sum('item_subtype'not in c for c in t['commands']);checks['isolation']+=1
 for stride in (2,3,7,19):
  other=Model(g['weapon_subtype'])
  for tick in range(0,duration+1,stride):other.step(g,tick)
  other.step(g,duration);assert other.trace==a.trace and not other.live;checks['skip']+=1
for sub,g in data['shop'].items():
 at=0;stages={}
 for st in g['source_stages']:
  stages[st['move']]=(at,st);at+=(st['event_last']-st['first']+1)*st['step']
 assert at==g['timeline']['duration']
 for c in g['timeline']['commands']:
  off,st=stages[c['source_move']];f=c['source_frame']; expected=off+(max(0,f-st['first'])*st['step'] if f is not None else (st['event_last']-st['first']+1)*st['step']-1 if c['source_event']=='AnimationEnd' else 0);assert expected==c['frame'];checks['source_tick']+=1
  if c.get('player')=='Parent':assert c['part']=='NPivot' and c['anchor']==18 and not c['follow'];checks['parent_anchor']+=1
assert {(a['subtype'],a['source_frame'],a['policy']) for a in report['timing_adjustments']}=={('EnergyBall',18,'hold final source pose'),('PinkBall',2,'first visible tick')}
for p,h in report['source_clips'].items():assert hashlib.sha256((R/p).read_bytes()).hexdigest()==h;checks['source_clip']+=1
for p,terms in {'src/magic_vfx_controller.rs':['include_str!("../assets/data/magic_shop_preview36_fix.json")','Some(required)!=self.shop_subtype','for tick in first..=end','ShopPreview::context'], 'src/vfx.rs':['ShopPreview::supported(sub)','shop.sync_sampled(sub,elapsed,'], 'src/menu_preview.rs':['shop_visual=Default::default()','shop_duration','shop_pose_offset']}.items():assert all(t in (R/p).read_text() for t in terms),p
ap=argparse.ArgumentParser();ap.add_argument('--apk');args=ap.parse_args()
if args.apk:
 with zipfile.ZipFile(args.apk) as z:
  for p,k in [('animations/moves.xml','source_sha256')]:assert hashlib.sha256(z.read('assets/sfml_data/mod/gamedata/'+p)).hexdigest()==report[k];checks['apk_xml']+=1
  for path in ('assets/sfml_data/mod/gamedata/animations/moves.xml','assets/sfml_data/mod/gamedata/credits/moves.xml','assets/bin/Data/Managed/Metadata/global-metadata.dat','lib/arm64-v8a/libil2cpp.so'):
   assert b'ComboSphere3' not in z.read(path);checks['combo_raw_search']+=1
  items=ET.fromstring(z.read('assets/sfml_data/mod/gamedata/list.xml'));assert next(x for x in items.iter('Item') if x.get('Name')=='ComboSphere3').attrib==report['combo_item'];checks['apk_item']+=1
  hits=[];paths=[p for p in z.namelist() if p.lower().endswith(('.xml','.zml','.json','.txt'))]
  for p in paths:
   raw=z.read(p)
   if b'ComboSphere3' in raw or 'ComboSphere3'.encode('utf-16le') in raw:hits.append(p)
   checks['combo_text_search']+=1
  assert set(hits)=={'assets/sfml_data/gamedata/statistics/events.json','assets/sfml_data/mod/gamedata/list.xml','assets/sfml_data/mod/gamedata/localizations/eng.xml','assets/sfml_data/mod/gamedata/localizations/rus.xml','assets/sfml_data/mod/gamedata/usersDefault.xml','assets/sfml_data/userdata/users.xml','assets/sfml_data/userdata/users_backup.xml'}
print('PASS',dict(checks),'total',sum(checks.values()))
