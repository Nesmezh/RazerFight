#!/usr/bin/env python3
"""Bind existing magic visual phases to exact Effect actions in shipped moves.xml.
No fuzzy sequence matching, no guessed child names beyond explicit CreatePlayer roots.
"""
import collections, hashlib, json, math, sys, zipfile, xml.etree.ElementTree as ET
from pathlib import Path
R=Path(__file__).resolve().parents[1]
def load(p):return json.loads((R/p).read_text())
def dump(p,data):(R/p).write_text(json.dumps(data,ensure_ascii=False,indent=2,sort_keys=True)+'\n')
def sha(b):return hashlib.sha256(b).hexdigest()
def build():
 xml=(R/'source_data/config/animations/moves.xml').read_bytes(); root=ET.fromstring(xml).find('Moves'); moves={m.get('Name'):m for m in root}; d=load('assets/data/vfx18.json'); casts=load('assets/data/magic_casts.json')['casts']; attacks=load('assets/data/magic_attack_preview7.json'); actions=[]
 for move_index,m in enumerate(root):
  for index,e in enumerate(m.findall('./Actions/*')):
   if e.tag not in ('Effect','StopEffect','StopFollowEffect'):continue
   actions.append(dict(move_index=move_index,move=m.get('Name'),index=index,tag=e.tag,attrs=e.attrib,position=e.find('Position').attrib if e.find('Position') is not None else {},conditions=ET.tostring(e.find('Conditions'),encoding='unicode').strip() if e.find('Conditions') is not None else '',subtypes=sorted({x.get('SubType') for x in e.findall('.//Conditions//Item') if x.get('SubType')}),xml=ET.tostring(e,encoding='unicode').strip()))
 profiles={};matched=[];unmatched=[]
 for sub,phases in sorted(d['magic'].items()):
  caster=casts.get(sub,{}).get('move') or attacks.get(sub,{}).get('caster'); child=attacks.get(sub,{}).get('child'); roots=[]
  if caster in moves:roots=[x.get('Name') for x in moves[caster].findall('./Actions/CreatePlayer') if x.get('Name')]
  # Child names are considered only when the exact phase sequence agrees.
  scope={n for n in moves if n and (n==caster or n==child or any(n.startswith(c) for c in roots))}
  for phase,key in sorted(phases.items()):
   candidates=[a for a in actions if a['tag']=='Effect' and a['move'] in scope and a['attrs'].get('Sequence')==key and (not a['subtypes'] or sub in a['subtypes']) and 'Not="1"' not in a['conditions']]
   # Prefer explicit subtype condition, then require a single unique action. An
   # end effect must actually fire on Strike or be a named end/explosion action.
   explicit=[a for a in candidates if sub in a['subtypes']]; candidates=explicit or candidates
   if phase=='end':candidates=[a for a in candidates if a['attrs'].get('Event')=='Strike' or any(t in a['attrs'].get('Name','').lower() for t in ('end','explosion','hit'))]
   elif phase=='start':candidates=[a for a in candidates if a['attrs'].get('Looped','0')=='0' and (a['attrs'].get('Frame') or a['attrs'].get('Event')=='AnimationStart')]
   else:candidates=[a for a in candidates if a['attrs'].get('Event')!='Strike' and (key!=phases.get('start') or a['attrs'].get('Looped')=='1')]
   # Strike actions are often duplicated in start and flight moves. Merge only
   # completely identical controller settings, including conditions/anchor.
   unique={json.dumps([a['attrs'],a['position'],a['conditions']],sort_keys=True):a for a in candidates}
   if len(unique)!=1:
    unmatched.append(dict(subtype=sub,phase=phase,sequence=key,reason='no unique scoped action',candidates=[(a['move'],a['index']) for a in candidates]));continue
   a=next(iter(unique.values())); attrs=a['attrs']; sx=float(attrs.get('ScaleX',attrs.get('Scale','1')));sy=float(attrs.get('ScaleY',attrs.get('Scale','1'))); ts=float(attrs.get('TimeScale','2'))
   if not (math.isfinite(sx) and math.isfinite(sy) and math.isfinite(ts) and 0.05<=sx<=8 and 0.05<=sy<=8 and 0.25<=ts<=8):
    unmatched.append(dict(subtype=sub,phase=phase,sequence=key,reason='outside supported profile range'));continue
   # TimeScale semantics are a reconstruction: interpret 2 as original 30 Hz
   # baseline, missing TimeScale preserves existing rate. Scale is relative to
   # previous renderer size; original absolute coordinate conversion unknown.
   p=dict(sequence=key,scale=[sx,sy],clock_rate=2/ts,looped=attrs.get('Looped','0')=='1')
   profiles.setdefault(sub,{})[phase]=p;matched.append(dict(subtype=sub,phase=phase,profile=p,action=a))
 return profiles,dict(source_sha256=sha(xml),action_count=len(actions),effects=sum(a['tag']=='Effect' for a in actions),matched=matched,unmatched=unmatched,actions=actions,notes='Exact sequence and scoped move links; original Effect attributes preserved. TimeScale interpreted as frame hold relative to 2, not verified in IL2CPP. Relative scale only. Event scheduling, bone follow and position shifts preserved as metadata, not fully executed.')
if __name__=='__main__':
 profiles,report=build()
 if len(sys.argv)>1:
  with zipfile.ZipFile(sys.argv[1]) as z:assert sha(z.read('assets/sfml_data/mod/gamedata/animations/moves.xml'))==report['source_sha256']
 dump('assets/data/magic_vfx_preview31.json',profiles);dump('analysis/magic_vfx_preview31_report.json',report)
 print('Matched',len(report['matched']),'phases across',len(profiles),'subtypes; unmatched',len(report['unmatched']),'actions',report['action_count'])
 print(collections.Counter(x['phase'] for x in report['matched']))
