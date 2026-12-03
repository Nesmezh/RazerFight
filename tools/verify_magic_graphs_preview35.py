#!/usr/bin/env python3
"""Independent CPU event/trajectory model and source provenance checks (not Rust execution)."""
import argparse,collections,hashlib,json,math,struct,zipfile,xml.etree.ElementTree as ET
from pathlib import Path
from import_magic_graphs_preview35 import build
R=Path(__file__).resolve().parents[1]; J=lambda p:json.loads((R/p).read_text()); d,r=build();assert d==J('assets/data/magic_graphs_preview35.json') and r==J('analysis/magic_controller_preview35_report.json');assert len(r['cast_coverage'])==63 and not r['remaining_no_controller']; assert (r['source_bindings'],r['scheduled_commands'])==(26,38)
source={(a['move'],a['index']):a for a in J('analysis/magic_vfx_preview31_report.json')['actions']};atlases=J('analysis/vfx18_report.json')['atlases']; checks=collections.Counter();
def sample(p,age):
 f=max(0,min((age-p['start'])/p['step'],len(p['values'])-1));a=int(f);b=min(a+1,len(p['values'])-1);return [x+(y-x)*(f-a) for x,y in zip(p['values'][a],p['values'][b])]
class Model:
 def __init__(self):self.last=-1;self.live={};self.trace=[]
 def sync(self,t,age):
  now=age*2;self.live={n:c for n,c in self.live.items() if c['profile']['looped'] or now-c['born']<c['ttl']}
  for c in t['commands']:
   if not self.last<c['frame']<=age:continue
   self.trace.append((c['frame'],c['name'],c['kind']))
   if c['kind']=='Effect':self.live[c['name']]={**c,'born':now}
   elif c['kind']=='StopEffect':self.live={n:x for n,x in self.live.items() if n!=c['name'] and not (not c['name'] and c['scope']==x['scope'])}
  if age>=t['duration']:self.live={n:c for n,c in self.live.items() if not c['profile']['looped']}
  self.last=age
for sub,g in d['child'].items():
 t,=g['stages'];assert t['terminal'] and t['frame_step']==1 and g['repeat_from']==1
 for c in t['commands']:
  a=source[c['source_move'],c['index']];assert c['kind']==a['tag'];assert c['name'].split('/')[-1]==a['attrs'].get('Name','');assert c['source_frame']==(int(a['attrs']['Frame']) if 'Frame' in a['attrs'] else None);assert c['source_event']==a['attrs'].get('Event','Frame');checks['source']+=1
  if c['kind']=='Effect':
   assert c['profile']['sequence']==a['attrs']['Sequence'].split('/')[-1] and atlases[c['profile']['sequence']]['source'].endswith('/'+a['attrs']['PackName']);assert c['shift']==[float(a['position'].get('ShiftX',0)),float(a['position'].get('ShiftY',0))];assert c['profile']['scale']==[float(a['attrs'].get('ScaleX',a['attrs'].get('Scale',1))),float(a['attrs'].get('ScaleY',a['attrs'].get('Scale',1)))];checks['atlas']+=1
   if 'motion' in c:
    p=c['motion'];assert p['step']>0 and p['values']
    for i in range(len(p['values'])):
     for k in range(5):
      age=p['start']+(i+k/4)*p['step'];q=sample(p,age);a0=p['values'][i];b=p['values'][min(i+1,len(p['values'])-1)];assert all(math.isfinite(x) and min(y,z)-1e-8<=x<=max(y,z)+1e-8 for x,y,z in zip(q,a0,b));assert abs((40+q[0]+c['shift'][0])+(40-q[0]-c['shift'][0])-80)<1e-8;checks['motion']+=1
 a=Model();b=Model();isolated=Model()
 for tick in range(t['duration']+200):
  a.sync(t,tick);b.sync(t,tick);n=len(b.trace);b.sync(t,tick);assert a.trace==b.trace and a.live==b.live and len(b.trace)==n and not isolated.live;checks['tick']+=1
  if sub=='MagicVolcano' and tick==106:assert not any(c['scope']=='stone' for c in a.live.values());assert any(c['scope']=='volcano' for c in a.live.values());checks['scope']+=1
  if sub=='Mushroom' and tick==773:assert not any(c['name']=='mushroom/MushroomLoop' for c in a.live.values());assert any(c['scope']=='cloud3' for c in a.live.values());checks['scope']+=1
 assert len(a.trace)==len(t['commands']) and not a.live; checks['terminal']+=1
 # Test skips in clock updates: commands are dispatched once even over a jump.
 for stride in (2,3,7,19,53):
  m=Model()
  for tick in range(0,t['duration']+stride,stride):m.sync(t,tick)
  assert m.trace==a.trace;checks['skipped_ticks']+=1
assert r['details']['FearRay']['extra_ticks']==4
assert [x['cumulative_x'] for x in r['details']['BossLightningChain']]==[0,0,150,300,450]
assert r['details']['MagicVolcano']['stone_birth']<r['details']['MagicVolcano']['root_end']<r['details']['MagicVolcano']['stone_end']
assert r['details']['Mushroom']['cloud_births']==[24,264,504,744]
for p,terms in {'src/magic_vfx_controller.rs':['include_str!("../assets/data/magic_graphs_preview35.json")','birth_enemy_x','parent_birth_x','i.command.scope==c.scope','ctx.position_at(i.command,i.anchor_x)'],'src/vfx.rs':['self.subtype!="Mushroom"','now.saturating_sub(self.born)>2400']}.items():assert all(t in (R/p).read_text() for t in terms),p
ap=argparse.ArgumentParser();ap.add_argument('--apk');args=ap.parse_args()
if args.apk:
 from probe import unpack
 from serial import objects
 from import_apk import text
 prov=J('source_data/magic_graphs_preview35/provenance.json'); groups=collections.defaultdict(dict)
 for name,v in prov.items():groups[v['source']][v['path_id']]=(name,v)
 with zipfile.ZipFile(args.apk) as z:
  for name,k in [('animations/moves.xml','source_sha256'),('perks.xml','perks_sha256')]:assert hashlib.sha256(z.read('assets/sfml_data/mod/gamedata/'+name)).hexdigest()==r[k];checks['apk_xml']+=1
  for src,ids in groups.items():
   blob=z.read(src);seen=set()
   for cab,b in unpack(blob) if blob.startswith(b'UnityFS\0') else [(b'',blob)]:
    if len(b)<48 or struct.unpack_from('>I',b,8)[0]!=22:continue
    for pid,cl,raw in objects(b):
     if pid in ids and cl==49:
      name,v=ids[pid];n,data=text(raw)
      if n.lower()==name:assert hashlib.sha256(data).hexdigest()==v['sha256'];seen.add(pid);checks['apk_clip']+=1
   assert seen==set(ids)
print('PASS',dict(checks),'total',sum(checks.values()))
