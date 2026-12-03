#!/usr/bin/env python3
"""Independent event-lifecycle and source evidence checks; not Rust execution."""
import collections, json, math, xml.etree.ElementTree as ET
from pathlib import Path
from import_magic_controller_preview32 import build
R=Path(__file__).resolve().parents[1]
def read(p):return json.loads((R/p).read_text())
d=read('assets/data/magic_controller_preview32.json');r=read('analysis/magic_controller_preview32_report.json');assert [d,r]==json.loads(json.dumps(build()));raw=read('analysis/magic_vfx_preview31_report.json');assert r['all_original_commands']==1042
by={(a['move'],a['index']):a for a in raw['actions']}
seq=read('assets/data/vfx18.json')['sequences'];stages=read('assets/data/combat_fidelity_preview12.json')['magic_stages'];nodes=[e.tag for e in ET.parse(R/'source_data/equipment/mdl_skeleton.xml').getroot().find('Nodes')]
for sub,p in d['actor'].items():
 for c in p['commands']:
  a=by[p['move'],c['index']];assert a['tag']==c['kind'] and a['attrs']['Name']==c['name']
  if c['kind']=='Effect':assert nodes[c['anchor']]==a['position'].get('Part','NPivot')
for sub,v in d['child'].items():
 assert [p['duration'] for p in v['stages']]==[p['duration'] for p in stages[sub]['stages']]
for kind in ['actor','child']:
 for sub,v in d[kind].items():
  for p in [v] if kind=='actor' else v['stages']:
   for c in p['commands']:
    a=by[p['move'],c['index']];assert a['tag']==c['kind'] and a['attrs']['Name']==c['name']; assert c['event']==a['attrs'].get('Event','Frame');assert c['frame']==(int(a['attrs']['Frame']) if 'Frame' in a['attrs'] else None)
    if c['kind']=='Effect':
     q=c['profile'];k=a['attrs']['Sequence'];assert q['sequence']==(k if k in seq else r['aliases'][k]); assert c['ttl']==math.ceil(4*len(seq[q['sequence']]['frames'])/q['clock_rate']); assert q['scale']==[float(a['attrs'].get('ScaleX',a['attrs'].get('Scale','1'))),float(a['attrs'].get('ScaleY',a['attrs'].get('Scale','1')))]
     assert c['follow']==(a['position'].get('Follow','0')=='1') and c['shift']==[float(a['position'].get('ShiftX','0')),float(a['position'].get('ShiftY','0'))]
# Model reference for authored event ordering, name scope, and detachment.
class Ref:
 def __init__(self): self.t=None;self.age=-1;self.live={};self.trace=[]
 def execute(self,c,now,pos):
  self.trace.append((now,c['index'],c['kind'],c['name']))
  n=c['name'];k=c['kind']
  if k=='Effect':self.live[n]={'c':c,'born':now,'at':pos,'follow':c['follow']}
  elif k=='StopEffect':self.live.pop(n,None)
  elif k=='StopFollowEffect' and n in self.live and self.live[n]['follow']:self.live[n]['at']=pos;self.live[n]['follow']=False
 def event(self,event,now,pos):
  if self.t:
   for c in self.t['commands']:
    if c['event']==event:self.execute(c,now,pos)
 def sync(self,t,age,now,pos,child=True):
  self.live={k:v for k,v in self.live.items() if v['c']['profile']['looped'] or now-v['born']<v['c']['ttl']}
  for v in self.live.values():
   if v['follow']:v['at']=pos
  same=self.t is t and self.age<=age
  if not same:
   if self.t and self.age+2>=self.t.get('duration',240):self.event('AnimationEnd',now,pos)
   if not child:self.live={k:v for k,v in self.live.items() if not v['c']['profile']['looped']}
   self.t=t;self.age=-1;self.event('AnimationStart',now,pos)
  if t:
   frame=t['first']+age//2;prev=t['first']+self.age//2 if same else -1
   for c in t['commands']:
    if c['event']=='Frame' and t['first']<=c['frame']<=frame and (not same or c['frame']>prev):self.execute(c,now,pos)
   self.age=age
 def detach(self):return {k:v for k,v in self.live.items() if not v['follow'] and not v['c']['profile']['looped']}
def stage(v,age):
 a,b=v['stages'];x=age%(a['duration']+b['duration']) if v['repeat_from']==0 else age
 return (a,x) if x<a['duration'] else (b,(x-a['duration'])%b['duration'])
checks=0
for sub,v in d['child'].items():
 for hit_at in (None,1,7,23,37,59,101,179):
  a=Ref();b=Ref();isolated=Ref()
  for age in range(240):
   p,k=stage(v,age);a.sync(p,k,age*2,age*3);b.sync(p,k,age*2,age*3);n=len(b.trace);b.sync(p,k,age*2,age*3);assert len(b.trace)==n
   if age==hit_at:a.event('Strike',age*2,age*3);b.event('Strike',age*2,age*3)
   assert a.trace==b.trace and a.live==b.live and not isolated.live;assert all(math.isfinite(x['at']) for x in a.live.values());checks+=1
  assert all(not x['follow'] and not x['c']['profile']['looped'] for x in a.detach().values())
for sub,p in d['actor'].items():
 for interruption in (2,18,40,70,120,240):
  a=Ref();b=Ref()
  for age in range(interruption):
   a.sync(p,age,age*2,age,False);b.sync(p,age,age*2,age,False);n=len(b.trace);b.sync(p,age,age*2,age,False);assert len(b.trace)==n;checks+=1
  a.event('Hit',interruption*2,interruption);b.event('Hit',interruption*2,interruption);a.sync(None,0,interruption*2,interruption,False);b.sync(None,0,interruption*2,interruption,False);assert a.trace==b.trace and a.live==b.live;assert all(not x['c']['profile']['looped'] for x in a.live.values())
# Direct independent freeze/delete, even for an effect name reused by other players.
c=next(c for p in d['actor'].values() for c in p['commands'] if c['kind']=='Effect' and c['follow']); a=Ref();b=Ref();a.execute(c,0,10);b.execute(c,0,20);stop={'name':c['name'],'kind':'StopFollowEffect','index':999};a.execute(stop,1,15);assert a.live[c['name']]['at']==15 and not a.live[c['name']]['follow'] and b.live[c['name']]['follow'];stop['kind']='StopEffect';a.execute(stop,2,100);assert not a.live and b.live
assert 'ComboSphere3' not in d['actor'] and 'ComboSphere3' not in d['child'];assert 'Sphere3' in d['actor']
for p,ns in {'src/core.rs':['sync_controllers','controller_contact','authored_visual'],'src/special.rs':['s.visual.sync','s.visual.event("Strike"','f.vfx.append_detached(detached_fx);f.vfx.append_magic_tails(visual_tails);hits','next.visual=Default::default()'],'src/vfx.rs':['p.visual.controlled()','draw_controller','self.controllers[i].sync','self.detached'],'src/magic_vfx_controller.rs':['"StopFollowEffect"','"StopEffect"','"AnimationEnd"','"AnimationStart"','std::ptr::eq']}.items():
 text=(R/p).read_text();assert all(n in text for n in ns),p
print(f'Preview32: {r["all_original_commands"]} source records; {r["actor_subtypes"]} actor timelines / {r["actor_commands"]} commands; {r["child_subtypes"]} staged child profiles / {r["child_commands"]} commands; {checks} independent Python event/state checks; Rust/GPU not executed.')
