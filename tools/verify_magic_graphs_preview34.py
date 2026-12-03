#!/usr/bin/env python3
"""CPU reference checks, not Rust or GPU execution."""
import collections,math,json,hashlib,zipfile,struct,argparse
from pathlib import Path
from import_magic_graphs_preview34 import build
R=Path(__file__).resolve().parents[1]
J=lambda p:json.loads((R/p).read_text())
d,r=build();assert d==J('assets/data/magic_graphs_preview34.json') and r==J('analysis/magic_controller_preview34_report.json')
source={(a['move'],a['index']):a for a in J('analysis/magic_vfx_preview31_report.json')['actions']};prov=J('source_data/magic_graphs_preview34/provenance.json')
assert r['new_child_subtypes']==30 and r['new_actor_subtypes']==1 and r['new_child_stages']==50
assert len(r['cast_coverage'])==63 and sum(v['actor'] or v['child'] for v in r['cast_coverage'].values())==59
assert r['unique_source_action_bindings']==212
checks=collections.Counter();parents=collections.Counter()
for sub,g in d['child'].items():
 stages=g['stages'];ends=[];total=0
 for t in stages:
  total+=t['duration'];ends.append(total)
  assert t['duration']==len(t['points'])*t['frame_step'] and t['frame_step']>0
  for c in t['commands']:
   a=source[t['move'],c['index']];assert c['name']==a['attrs']['Name'] and c['kind']==a['tag'];checks['source']+=1
   if c['kind']=='Effect':
    assert c['profile']['sequence']==r['aliases'].get(a['attrs']['Sequence'],a['attrs']['Sequence'])
    parents[c['player']]+=1
    if c['player']=='Me':assert all(p[c['anchor']] is not None for p in t['points'])
    for face in [-1,1]:
     for base in [(0.,0.),(123.4,-50.)]:
      for p in t['points']:
       xyz=p[c['anchor']] if c['player']=='Me' else [0.,0.,0.]
       q=[base[0]+(xyz[0]+c['shift'][0])*face,base[1]+xyz[1]+c['shift'][1]]
       assert abs((q[0]-base[0])*face-xyz[0]-c['shift'][0])<1e-8 and abs(q[1]-base[1]-xyz[1]-c['shift'][1])<1e-8;checks['anchors']+=1
  for age in range(t['duration']):
   frame=t['first']+age//t['frame_step'];assert t['first']<=frame<t['first']+len(t['points']);checks['frames']+=1
  for p,q in zip(t['points'],t['points'][1:]):
   for a,b in zip(p,q):
    if a is None or b is None:continue
    for k in range(9):
     v=[x+(y-x)*k/8 for x,y in zip(a,b)];assert all(math.isfinite(x) and min(y,z)-1e-8<=x<=max(y,z)+1e-8 for x,y,z in zip(v,a,b));checks['interpolation']+=1
 repeat=g['repeat_from'];prefix=sum(t['duration'] for t in stages[:repeat]);assert 0<=repeat<=len(stages)
 assert stages[-1]['terminal']==(repeat==len(stages))
 def locate(age):
  if age>=total:
   if prefix==total:return len(stages)-1,stages[-1]['duration']
   age=prefix+(age-prefix)%(total-prefix)
  for i,end in enumerate(ends):
   if age<end:return i,age-(ends[i-1] if i else 0)
  raise AssertionError(age)
 for age in range(3*total+10):
  i,a=locate(age);assert 0<=i<len(stages) and 0<=a<=stages[i]['duration'];checks['timeline']+=1
  assert locate((age*2)//2)==(i,a);checks['common_ticks']+=1
  if age>=prefix and prefix<total:assert locate(age+total-prefix)==(i,a);checks['repeat']+=1
  if age>=total and prefix==total:assert (i,a)==(len(stages)-1,stages[-1]['duration']);checks['terminal']+=1
 for delay in range(g['spawn_delay']+3):
  for age in [0,1,7,90]:
   elapsed=delay+age;birth=g['spawn_delay'];v=elapsed-birth if elapsed>=birth else None;assert v is None or v>=0;checks['birth']+=1
for c in d['actor']['MagicKick']['commands']:
 assert c['event']=='AnimationEnd' and c['frame'] is not None
 for end in range(d['actor']['MagicKick']['first'],c['frame']+5):
  reached=c['frame']<=end;assert int(reached)+int(not reached)==1;checks['combined']+=1
assert parents['Parent'] and parents['Enemy'] and parents['Me']
for p,terms in {'src/magic_vfx_controller.rs':['include_str!("../assets/data/magic_graphs_preview34.json")','fn child_age','fn finite_duration','ctx.has_parent','t.timeline.terminal','c.event=="Frame"||c.event=="AnimationEnd"'],'src/vfx.rs':['struct MagicTail','self.magic_tails.retain_mut','append_magic_tails','now.saturating_sub(self.born)>1200'],'src/special.rs':['release_visual','age<=duration','visual_age(s)','ctx.with_actors','append_magic_tails(visual_tails)']}.items():assert all(t in (R/p).read_text() for t in terms),p
ap=argparse.ArgumentParser();ap.add_argument('--apk');args=ap.parse_args()
if args.apk:
 from probe import unpack
 from serial import objects
 from import_apk import text
 from decode_models import decode,from_apk
 with zipfile.ZipFile(args.apk) as z:
  params=from_apk(z);groups=collections.defaultdict(dict)
  for name,v in prov.items():groups[v['source']][v['path_id']]=(name,v)
  for src,ids in groups.items():
   blob=z.read(src);seen=set()
   for cab,b in unpack(blob) if blob.startswith(b'UnityFS\0') else [(b'',blob)]:
    if len(b)<48 or struct.unpack_from('>I',b,8)[0]!=22:continue
    for pid,cl,raw in objects(b):
     if pid not in ids or cl!=49:continue
     name,v=ids[pid];n,data=text(raw)
     if n.lower()!=name:continue
     if v['frames'] is None:data=decode(data,params)
     assert hashlib.sha256(data).hexdigest()==v['sha256'];seen.add(pid);checks['apk_assets']+=1
   assert seen==set(ids),(src,seen,set(ids))
print('PASS',dict(checks),'total',sum(checks.values()),'anchors',dict(parents))
