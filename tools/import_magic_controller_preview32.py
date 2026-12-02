#!/usr/bin/env python3
"""Compile source effect commands for cast and staged projectile schedulers.
Only explicit, supported predicates and bindings are executable; retain every
original command in the Preview31 catalogue. No guessed ComboSphere3 mapping.
"""
import collections, hashlib, json, math, sys, zipfile, xml.etree.ElementTree as ET
from pathlib import Path
R=Path(__file__).resolve().parents[1]
def read(p): return json.loads((R/p).read_text())
def dump(p,d): (R/p).write_text(json.dumps(d,ensure_ascii=False,indent=2,sort_keys=True)+'\n')
def build():
 raw=(R/'source_data/config/animations/moves.xml').read_bytes(); root=ET.fromstring(raw).find('Moves'); moves={m.get('Name'):m for m in root}
 seq=read('assets/data/vfx18.json')['sequences']; casts={}
 for f in ('magic_casts','boss_casts','boss191_casts'): casts.update(read('assets/data/'+f+'.json')['casts'])
 stages=read('assets/data/combat_fidelity_preview12.json')['magic_stages']
 nodes={n.tag:i for i,n in enumerate(ET.parse(R/'source_data/equipment/mdl_skeleton.xml').getroot().find('Nodes'))}
 cat=read('analysis/magic_vfx_preview31_report.json'); assert hashlib.sha256(raw).hexdigest()==cat['source_sha256']
 by=collections.defaultdict(list)
 for a in cat['actions']: by[a['move']].append(a)
 # The prefixed XML path is distinct from the flattened atlas key. Only the three
 # unambiguous forest names and the existing LagoonBall end alias are admitted.
 aliases={k:k.rsplit('/',1)[1] for k in ('forest_demon/mgc_forest_magic_start_vfx','forest_demon/mgc_forest_magic_loop_vfx','forest_demon/mgc_forest_magic_background_vfx')}
 aliases['mgc_magic_lagoon_ball_end']='magic_lagoon_ball_end'
 def applicable(a,sub):
  if not a['conditions']:return True
  c=ET.fromstring(a['conditions']); kids=list(c)
  if len(kids)==1 and kids[0].tag=='Item' and set(kids[0].attrib)=={'Type','SubType'} and kids[0].get('Type') in ('Magic','Weapon'):
   return kids[0].get('SubType')==sub
  return None
 def command(a,kind):
  attrs=a['attrs']; pos=a['position']; event=attrs.get('Event','Frame'); frame=int(attrs['Frame']) if 'Frame' in attrs else None
  if event not in ('Frame','AnimationStart','AnimationEnd','Hit','Strike') or (event=='Frame' and frame is None):return None,'unsupported trigger'
  if event!='Frame' and frame is not None:return None,'combined Frame/Event semantics not recovered'
  name=attrs.get('Name');
  if not name:return None,'unnamed effect'
  out=dict(index=a['index'],name=name,kind=a['tag'],event=event,frame=frame)
  if a['tag']!='Effect':return out,None
  key=attrs.get('Sequence'); k=key if key in seq else aliases.get(key)
  if k not in seq:return None,'sequence not recovered'
  if any(x in attrs for x in ('Rotation','Color','Player','Priority')):return None,'unsupported effect property'
  player=pos.get('Player','Me');part=pos.get('Part','NPivot');obj=pos.get('Object','Nodes')
  if obj!='Nodes' or player not in ('Me','Enemy','Parent'):return None,'unsupported anchor'
  if kind=='actor':
   if player=='Parent' or part not in nodes:return None,'unavailable actor node'
   anchor=nodes[part]
  else:
   if player!='Me' or part not in ('Fireball-MacroNode2','Magic-Node2_1','Magic-Node3_1','MassBomb-MacroNode1'):return None,'unavailable child node'
   # Explicit spatial adapter to the current projected projectile pivot; native
   # child macro-node transforms have not been decoded. Preserve exact part name.
   anchor=18
  sx=float(attrs.get('ScaleX',attrs.get('Scale','1')));sy=float(attrs.get('ScaleY',attrs.get('Scale','1')));ts=float(attrs.get('TimeScale','2'))
  shift=[float(pos.get('ShiftX','0')),float(pos.get('ShiftY','0'))];rotation=float(attrs.get('StartRotation','0'))
  if not all(map(math.isfinite,[sx,sy,ts,rotation,*shift])) or not (0<sx<=8 and 0<sy<=8 and .1<=ts<=8):return None,'invalid playback parameters'
  out.update(profile=dict(sequence=k,scale=[sx,sy],clock_rate=2/ts,looped=attrs.get('Looped','0')=='1'),ttl=math.ceil(len(seq[k]['frames'])*4/(2/ts)),anchor=anchor,player=player,part=part,shift=shift,follow=pos.get('Follow','0')=='1',background=attrs.get('OnBackground','0')=='1',rotation=rotation)
  return out,None
 report=[]; actor={}; child={}; rejected=[]
 def compile_move(sub,m,kind):
  result=[];bad=[]
  for a in by[m]:
   yes=applicable(a,sub)
   if yes is False:continue
   if yes is None:c,why=None,'unsupported predicate'
   else:c,why=command(a,kind)
   if c is None:bad.append(dict(subtype=sub,move=m,index=a['index'],reason=why,source=a['attrs']))
   else:result.append(c)
  return dict(move=m,first=int(moves[m].get('FirstFrame','1')),commands=result),bad
 for sub,c in sorted(casts.items()):
  p,b=compile_move(sub,c['move'],'actor');rejected.extend(b)
  # Partial actor timelines can safely add distinct source effects; keep fallback for unsupported commands.
  if p['commands']:actor[sub]=p
 for sub,st in sorted(stages.items()):
  profiles=[];bad=[]
  for s in st['stages']:
   p,b=compile_move(sub,s['movement'],'child');p['duration']=s['duration'];profiles.append(p);bad.extend(b)
  rejected.extend(bad)
  # Replace the existing projectile visuals only for complete supported timelines
  # with an authored effect in either stage. No removal of legacy missing visuals.
  if bad or not any(c['kind']=='Effect' for p in profiles for c in p['commands']):continue
  child[sub]=dict(repeat_from=st['repeat_from'],stages=profiles)
 return dict(actor=actor,child=child),dict(source_sha256=cat['source_sha256'],all_original_commands=len(cat['actions']),actor_subtypes=len(actor),actor_commands=sum(len(p['commands']) for p in actor.values()),child_subtypes=len(child),child_commands=sum(len(p['commands']) for v in child.values() for p in v['stages']),rejected=rejected,aliases=aliases,child_anchor_adapter='projectile pivot, child macro transforms not decoded',unmapped_combo='ComboSphere3 item exists but no exact controller; Sphere3 raid controller distinct',not_reconstructed=['native TimeScale semantics','template inheritance','combined Frame/Event triggers','all non-staged child players','source child local transforms','other effects outside cast scope'])
if __name__=='__main__':
 d,r=build()
 if len(sys.argv)>1:
  with zipfile.ZipFile(sys.argv[1]) as z:assert hashlib.sha256(z.read('assets/sfml_data/mod/gamedata/animations/moves.xml')).hexdigest()==r['source_sha256']
 dump('assets/data/magic_controller_preview32.json',d);dump('analysis/magic_controller_preview32_report.json',r);print({k:v for k,v in r.items() if isinstance(v,int)});print('rejected',len(r['rejected']));print('staged',list(d['child']))
