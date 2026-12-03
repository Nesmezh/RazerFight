#!/usr/bin/env python3
"""Compile additional source-authored child timelines from verified APK clips.
The visual clock is separate from the reconstructed gameplay contact proxy.
Explicit Birth/CreatePlayer and AnimationEnd relations only; unresolved graphs
remain on the old renderer. Frame+AnimationEnd is a documented reconstruction.
"""
import collections,hashlib,json,math,xml.etree.ElementTree as ET
from pathlib import Path
from import_magic_nodes_preview33 import frames
R=Path(__file__).resolve().parents[1]
S=R/'source_data/magic_graphs_preview34'
PARTS=['Magic-Node2_1','Magic-Node3_1','Fireball-MacroNode2','MassBomb-MacroNode1','FirePillar-MacroNode1','MAGIC_ASTEROID-Node2','MAGIC_ASTEROID-Node4']
# Explicit source Move names and complete linear chains; repeats are derived
# from the final move's CurrentAnimation condition, not inferred from spell names.
GROUPS=[
 (['MassBomb','MassBombSeedOfCreation'],['MassBombStart','MassBombMiddle']),
 (['FireSplash'],['FireSplashStart','FireSplashMiddle']),
 (['FirePillar','SpiritPillar'],['FirePillarStart','FirePillarMiddle']),
 (['MagicFireAura','MagicColdAura','MagicRevenantAura'],['MagicFireAuraMiddle']),
 (['MagicAcidCloud','MagicSnowCloud'],['MagicAcidCloud']),
 (['MagicDeathRay','MagicHeliosRay','MagicCyberDragonRay'],['MagicDeathRayStart','MagicDeathRayMiddle']),
 (['MagicDragon'],['MagicDragonSentinel']),
 (['MagicSaw'],['MagicSawStart','MagicSawMiddle']),
 (['MagicScythe'],['MagicScytheStart']),
 (['RatWave'],['RatWaveStart','RatWaveMiddle']),
 (['MagicHungerClaws'],['MagicHungerClaws']),
 (['HungerClaws'],['PerkHungerClaws']),
 (['Sphere1'],['RaidChargeSphere1Start','RaidChargeSphere1Middle']),
 (['Sphere2'],['RaidChargeSphere2Start','RaidChargeSphere2Middle']),
 (['Sphere3'],['RaidChargeSphere3Middle']),
 (['RootStun'],['RootStunStart','RootStunMiddle','RootStunEnd']),
 (['FlowerRootStun'],['FlowerRootStunStart','FlowerRootStunMiddle','FlowerRootStunEnd']),
 (['MagicAsteroid'],['MagicAsteroidMiddle']),
 (['WaterWave'],['WaterWaveStart','WaterWaveMiddle']),
 (['VodooMagic','Windball'],['Fireball_2Start','Fireball_2Middle']),
 (['MagicDarkWave'],['MagicWaveStart','MagicWaveMiddle']),
 (['FuturistChestRayMagic'],['FuturistRayStart']),
]
def read(p):return json.loads((R/p).read_text())
def sha(b):return hashlib.sha256(b).hexdigest()
def dump(p,v):(R/p).write_text(json.dumps(v,ensure_ascii=False,indent=2,sort_keys=True,allow_nan=False)+'\n')
def build():
 raw=(R/'source_data/config/animations/moves.xml').read_bytes();moves={m.get('Name',''):m for m in ET.fromstring(raw).find('Moves')}
 original=read('analysis/magic_vfx_preview31_report.json');assert sha(raw)==original['source_sha256'];by=collections.defaultdict(list)
 for a in original['actions']:by[a['move']].append(a)
 seq=read('assets/data/vfx18.json')['sequences'];atlases=read('analysis/vfx18_report.json')['atlases'];aliases={'magic_wave_pink_start':'magic_wave_start',**{f'chest_laser/mgc_ray_{p}':f'mgc_ray_{p}' for p in ('start','loop','end')}};assert all(f['name'].startswith('magic_wave_pink_start_') for f in atlases['magic_wave_start']['frames']);assert all(atlases[k]['source'].endswith('WEEKLY_OFFER_20_FUTURIST_MAGIC') for k in ('mgc_ray_start','mgc_ray_loop','mgc_ray_end'));casts=read('assets/data/magic_casts.json')['casts'];old=read('assets/data/magic_controller_preview32.json')
 prov=read('source_data/magic_graphs_preview34/provenance.json');assert all(sha((S/v['file']).read_bytes())==v['sha256'] for v in prov.values())
 nodes={n.tag:i for i,n in enumerate(ET.parse(R/'source_data/equipment/mdl_skeleton.xml').getroot().find('Nodes'))}
 rig={n.tag:i for i,n in enumerate(ET.parse(R/'source_data/equipment/mdl_skeleton_magic.xml').getroot().find('Nodes'))};assert len(rig)==4
 models=collections.defaultdict(set)
 for e in read('assets/data/magic.json')['magic']+read('assets/data/magic_extra.json')['base_magic']:models[e['subtype']].add(e['attrs'].get('Model',''))
 model_files={p.stem:p for folder in (R/'source_data/magic_models_preview33',S) for p in folder.glob('*.xml')}
 def compile_commands(sub,move,kind):
  result=[]
  for a in by[move]:
   if a['conditions']:
    c=ET.fromstring(a['conditions']);kids=list(c)
    assert len(kids)==1 and kids[0].tag=='Item' and set(kids[0].attrib)=={'Type','SubType'} and kids[0].get('Type') in ('Magic','Weapon'),(sub,move,a['index'],'predicate')
    if kids[0].get('SubType')!=sub:continue
   at=a['attrs'];pos=a['position'];event=at.get('Event','Frame');frame=int(at['Frame']) if 'Frame' in at else None
   assert event in ('Frame','AnimationStart','AnimationEnd','Hit','Strike') and (event!='Frame' or frame is not None),(sub,move,a['index'],'event')
   assert frame is None or event in ('Frame','AnimationEnd'),(sub,move,a['index'],'combined trigger')
   c=dict(index=a['index'],name=at['Name'],kind=a['tag'],event=event,frame=frame)
   if a['tag']=='Effect':
    source_key=at['Sequence'];key=aliases.get(source_key,source_key);assert key in seq,(sub,move,key)
    assert not any(x in at for x in ('Rotation','Color','Player','Priority')),(sub,move,at)
    player=pos.get('Player','Me');part=pos.get('Part','NPivot');assert pos.get('Object','Nodes')=='Nodes' and player in ('Me','Parent','Enemy'),(sub,move,pos)
    if kind=='child' and player=='Me':assert part in PARTS,(sub,move,part);anchor=PARTS.index(part)
    else:assert part in nodes and (kind=='child' or player!='Parent'),(sub,move,pos);anchor=nodes[part]
    sx=float(at.get('ScaleX',at.get('Scale','1')));sy=float(at.get('ScaleY',at.get('Scale','1')));ts=float(at.get('TimeScale','2'));shift=[float(pos.get('ShiftX','0')),float(pos.get('ShiftY','0'))];rotation=float(at.get('StartRotation','0'))
    assert all(map(math.isfinite,[sx,sy,ts,*shift,rotation])) and 0<abs(sx)<=8 and 0<abs(sy)<=8 and .1<=ts<=8
    c.update(profile=dict(sequence=key,scale=[sx,sy],clock_rate=2/ts,looped=at.get('Looped','0')=='1'),ttl=math.ceil(len(seq[key]['frames'])*4/(2/ts)),anchor=anchor,part=part,player=player,shift=shift,rotation=rotation,follow=pos.get('Follow','0')=='1',background=at.get('OnBackground','0')=='1')
   result.append(c)
  return result
 def points(sub,fs,keys):
  model,=models[sub];model_file=model_files.get(model);mn=list(ET.parse(model_file).getroot().find('Nodes')) if model_file else []
  weights={k:[float(i==v) for i in range(4)] for k,v in rig.items()}
  for n in mn:
   if n.get('Type')=='MacroNode':
    count=int(n.get('NodesCount'));w=[0.]*4
    for k in range(1,count+1):
     child=n.get(f'ChildNode{k}')
     if child not in rig:break
     w[rig[child]]+=float(n.get(f'LCC{k}'))
    else:weights[n.tag]=w
  # Asteroid has 4 skeleton nodes plus 10 model nodes. In the source clip the
  # model nodes follow XML declaration order; validate their preserved Z values.
  direct={}
  if model=='mdl_magic_asteroid':
   assert all(len(f)==4+len(mn) for f in fs)
   for i,n in enumerate(mn):
    if n.get('Type')=='Node':
     assert abs(fs[0][4+i][2]-float(n.get('Z','0')))<1e-4,(n.tag,'first-frame depth ordering')
     direct[n.tag]=4+i
  assert keys<=set(weights)|set(direct),(sub,keys,set(weights)|set(direct))
  out=[]
  for f in fs:
   center=f[rig['Magic-Node2_1']]
   out.append([[sum(weights[k][i]*(f[i][axis]-center[axis]) for i in range(4)) for axis in range(3)] if k in weights else [f[direct[k]][axis]-center[axis] for axis in range(3)] if k in direct else None for k in PARTS])
  return out
 child={};rejected=[]
 for subs,chain in GROUPS:
  for sub in subs:
   try:
    cast=casts[sub];creates=moves[cast['move']].findall('Actions/CreatePlayer');start=moves[chain[0]]
    candidates={x.get('Value') for x in start.findall('Conditions/Name')}|{x.get('Name') for x in start.findall('Conditions/Birth')}
    create=[c for c in creates if c.get('Name') in candidates or c.get('StartAnimation')==chain[0]];assert len(create)==1,(sub,'birth',candidates)
    spawn=int(create[0].get('Frame'));launch=max(0,(spawn-cast['first_frame'])*2)
    stages=[]
    for i,name in enumerate(chain):
     m=moves[name];conditions=m.findall('Conditions//CurrentAnimation');prior=[c.get('Name') for c in conditions if c.get('Player','Me')=='Me' and c.get('Not','0')=='0']
     if i:assert chain[i-1] in prior and m.find('Events/AnimationEnd') is not None,(sub,name,'transition')
     clip=Path(m.get('FileName')).stem;fs=frames((S/(clip+'.bytes')).read_bytes());first=int(m.get('FirstFrame','1'));end=min(int(m.get('EndFrame','99999')),len(fs));step=int(m.get('MidFrames','2'));assert step in (1,2,3) and first<=end
     cmds=compile_commands(sub,name,'child');assert all(c['frame'] is None or first<=c['frame']<=end for c in cmds),(sub,name,'frame outside clip');keys={c['part'] for c in cmds if c['kind']=='Effect' and c['player']=='Me'}
     stages.append(dict(move=name,clip=clip,first=first,duration=(end-first+1)*step,frame_step=step,commands=cmds,points=points(sub,fs[first-1:end],keys)))
    repeat_from=len(stages)-1 if chain[-1] in prior else len(stages)
    stages[-1]['terminal']=repeat_from==len(stages)
    assert any(c['kind']=='Effect' for p in stages for c in p['commands'])
    child[sub]=dict(repeat_from=repeat_from,spawn_delay=launch,stages=stages)
   except (AssertionError,KeyError,ValueError) as e:rejected.append(dict(subtype=sub,chain=chain,reason=str(e)))
 actor={};sub='MagicKick';m=casts[sub]['move'];actor[sub]=dict(move=m,first=casts[sub]['first_frame'],commands=compile_commands(sub,m,'actor'))
 assert len(actor[sub]['commands'])==5 and all(c['event']=='AnimationEnd' and c['frame'] is not None for c in actor[sub]['commands'])
 d=dict(actor=actor,child=child);union_actor=set(old['actor'])|set(actor);union_child=set(old['child'])|set(child)
 coverage={sub:dict(actor=sub in union_actor,child=sub in union_child,move=cast['move']) for sub,cast in casts.items()}
 source_bindings={(p['move'],c['index']) for v in (old,d) for kind in ('actor','child') for entry in v[kind].values() for p in ([entry] if kind=='actor' else entry['stages']) for c in p['commands']}
 report=dict(source_sha256=sha(raw),source_commands=len(original['actions']),new_child_subtypes=len(child),new_actor_subtypes=len(actor),new_child_stages=sum(len(v['stages']) for v in child.values()),new_child_commands=sum(len(t['commands']) for v in child.values() for t in v['stages']),new_actor_commands=sum(len(t['commands']) for t in actor.values()),total_actor_subtypes=len(union_actor),total_child_subtypes=len(union_child),total_unique_subtypes=len(union_actor|union_child),unique_source_action_bindings=len(source_bindings),cast_coverage=coverage,remaining_no_controller=sorted(s for s in casts if s not in union_actor|union_child),new_clips=len([v for v in prov.values() if v['frames'] is not None]),new_models=len([v for v in prov.values() if v['frames'] is None]),aliases=aliases,frame_samples=sum(len(t['points']) for v in child.values() for t in v['stages']),rejected=rejected,limitations=['Frame+AnimationEnd interpreted as frame trigger with natural-end fallback; IL2CPP semantics unverified','MidFrames used as 60 Hz ticks per frame; exact source engine cadence not proven','child nodes projected onto reconstructed shot center; asteroid model-node order inferred from serialized order and first-frame Z','finite visual tails independent of gameplay collision; exact template destruction semantics unknown','ComboSphere3 has item/localization but no confirmed source controller; no Sphere3 substitution','other multi-player and conditional graphs, template inheritance and shop child scheduling not complete; Futurist invisible damage extender not modified; duplicate MagicDarkWave start commands use the existing name replacement convention'])
 return d,report
if __name__=='__main__':
 d,r=build();dump('assets/data/magic_graphs_preview34.json',d);dump('analysis/magic_controller_preview34_report.json',r);print({k:v for k,v in r.items() if isinstance(v,int)});print('new',list(d['child']));print('rejected',r['rejected']);print('uncovered',r['remaining_no_controller'])
