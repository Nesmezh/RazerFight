#!/usr/bin/env python3
"""Recover explicit shop CreatePlayer chains. Templates are named groups, not XML bodies.
No claim of native alignment or velocity clock equivalence."""
import collections,hashlib,json,math,xml.etree.ElementTree as ET
from pathlib import Path
from import_magic_nodes_preview33 import frames
R=Path(__file__).resolve().parents[1]
J=lambda p:json.loads((R/p).read_text())
sha=lambda b:hashlib.sha256(b).hexdigest()
PARTS=['Magic-Node2_1','Magic-Node3_1','Fireball-MacroNode2','MassBomb-MacroNode1','FirePillar-MacroNode1','MAGIC_ASTEROID-Node2','MAGIC_ASTEROID-Node4']
def build():
 raw=(R/'source_data/config/animations/moves.xml').read_bytes(); root=ET.fromstring(raw); moves={m.get('Name'):m for m in root.find('Moves') if m.get('Name')}; names={t.get('Name') for t in root.find('Templates')}; assert all(not len(t) and set(t.attrib)=={'Name'} for t in root.find('Templates'))
 groups={n: m.get('Template','').split('|') if m.get('Template') else [] for n,m in moves.items()}; refs=collections.Counter(t for ts in groups.values() for t in ts)
 cat=J('analysis/magic_vfx_preview31_report.json');assert sha(raw)==cat['source_sha256']; by=collections.defaultdict(list)
 for a in cat['actions']:by[a['move']].append(a)
 seq=J('assets/data/vfx18.json')['sequences']; casts=J('assets/data/magic_casts.json')['casts']; models=collections.defaultdict(set)
 for m in J('assets/data/magic.json')['magic']+J('assets/data/magic_extra.json')['base_magic']:models[m['subtype']].add(m['attrs'].get('Model',''))
 rig={n.tag:i for i,n in enumerate(ET.parse(R/'source_data/equipment/mdl_skeleton_magic.xml').getroot().find('Nodes'))}; assert len(rig)==4
 files={p.stem:p for folder in ('magic_models_preview33','magic_graphs_preview34') for p in (R/'source_data'/folder).glob('*.xml')}
 clips={p.name:p for folder in ('magic_stages_preview12','magic_graphs_preview34','magic_graphs_preview35') for p in (R/'source_data'/folder).glob('*.bytes')}; provenance={}; timing_adjustments=[]
 def member(move,name):return move==name or name in groups[move]
 def chain(start,child,parent):
  out=[start]
  while True:
   # Explicit successor takes precedence over template-based generic pause.
   nxt=[n for n,m in moves.items() if n.startswith('ShopMagicTryOn') and n not in out and m.find('Events/AnimationEnd') is not None and any(x.get('Name')==out[-1] and x.get('Player','Me')=='Me' for x in m.findall('Conditions/CurrentAnimation')) and all(x.get('Value')==child for x in m.findall('Conditions/Name'))]
   if not nxt:break
   assert len(nxt)==1,(out,nxt);out.append(nxt[0]);assert len(out)<12
  if moves[out[-1]].find('Actions/Delete[@Event="AnimationEnd"]') is not None:return out
  pause=moves["ShopMagicTryOnPause"];conditions=pause.findall("Conditions/CurrentAnimation");assert len(conditions)==2
  if all(member(parent if c.get("Player")=="Parent" else out[-1],c.get("Name")) for c in conditions):
   assert pause.find('Actions/TryOnEnd[@Event="AnimationEnd"]') is not None;out.append(pause.get("Name"))
  return out
 def weights(sub):
  model,=models[sub]; w={k:[float(i==v) for i in range(4)] for k,v in rig.items()}
  if model in files:
   for e in ET.parse(files[model]).getroot().find('Nodes'):
    if e.get('Type')!='MacroNode':continue
    v=[0.]*4
    for k in range(1,int(e.get('NodesCount'))+1):
     node=e.get(f'ChildNode{k}')
     if node not in rig:break
     v[rig[node]]+=float(e.get(f'LCC{k}'))
    else:w[e.tag]=v
  if model=='mdl_magic_asteroid':
   nodes=list(ET.parse(files[model]).getroot().find('Nodes'));assert len(nodes)==10 and all(n.get('Type')=='Node' for n in nodes)
   w={k:v+[0.]*len(nodes) for k,v in w.items()}
   for i,n in enumerate(nodes):w[n.tag]=[float(j==4+i) for j in range(4+len(nodes))]
  return w
 def compile(sub,parent,create):
  start=create.get('StartAnimation'); child=create.get('Name')
  copied=create.find('Item[@CopyParentType="Magic"][@Type="Weapon"]') is not None
  weapon_sub=sub
  if not copied:
   item=create.find('Item[@Type="Weapon"][@Name]');assert item is not None,'copy binding'
   matches={x.get('SubType') for x in ET.parse(R/'source_data/config/list.xml').getroot().iter('Item') if x.get('Name')==item.get('Name')};assert len(matches)==1,'fixed child item unresolved';weapon_sub=matches.pop()
  if start is None:
   candidates=[n for n,m in moves.items() if n.startswith('ShopMagicTryOn') and m.find('Events/Birth') is not None and m.find('Conditions/Name[@Value="'+child+'"]') is not None and m.find('Conditions/CurrentAnimation[@Player="Parent"][@Name="ShopTryOn"]') is not None and m.find('Locks//Item[@Type="Weapon"][@SubType="'+weapon_sub+'"]') is not None]
   if not candidates:
    candidates=[n for n,m in moves.items() if m.find('Events/Birth') is not None and len(m.findall('Conditions/*'))==1 and m.find('Conditions/Name[@Value="'+child+'"]') is not None and m.find('Locks/Item[@Type="Weapon"][@SubType="'+weapon_sub+'"]') is not None]
   assert len(candidates)==1,('implicit child selection',candidates);start=candidates[0]
  assert start in moves
  child=create.get('Name'); w=weights(weapon_sub); chain_names=chain(start,child,parent.get("Name")); stages=[]; all_points=[]; commands=[]; at=0; travel=0.; clip_info=[]; last_y=None
  for n in chain_names:
   m=moves[n]; assert all(member(n,t) for t in groups[n]); path=clips.get(m.get('FileName')); assert path is not None,'clip missing'; b=path.read_bytes(); fs=frames(b); first=int(m.get('FirstFrame','1')); last=int(m.get('EndFrame',str(len(fs)))); step=int(m.get('MidFrames','2')); assert 1<=first<=last<=len(fs) and step>0; duration=(last-first+1)*step
   # Preserve original source frame, explicitly reconstruct out-of-range events.
   # A late event extends only the visual clock, holding the last authored pose.
   applicable=[int(a['attrs']['Frame']) for a in by[n] if 'Frame' in a['attrs'] and (not a['conditions'] or ET.fromstring(a['conditions'])[0].get('SubType')==weapon_sub)]
   event_last=max([last]+applicable);duration+=(event_last-last)*step
   if any(len(v)>4 for v in w.values()):
    assert all(len(f)==14 for f in fs)
    model,=models[weapon_sub]
    for i,nod in enumerate(ET.parse(files[model]).getroot().find('Nodes')):assert abs(fs[0][4+i][2]-float(nod.get('Z','0')))<1e-4
   provenance[str(path.relative_to(R))]=sha(b);clip_info.append(dict(move=n,first=first,last=last,step=step,templates=groups[n],event_last=event_last)); velocity=m.find('Velocity'); assert velocity is None or set(velocity.attrib)<= {'X'},'non-X velocity'; vx=float(velocity.get('X','0')) if velocity is not None else 0.
   # Retain exact node coordinates relative to the child pivot. Velocity X is
   # interpreted per authored frame, not proof of the native integration unit.
   points=[]; pivot=rig['Magic-Node2_1']; initial=fs[first-1][pivot]; align=m.find('Align'); pos=align.find('Position') if align is not None else None; axis=align.get('Axis','') if align is not None else ''; y0=initial[1]
   if pos is not None:
    travel+=float(pos.get('ShiftX','0'))
    if 'Y' in axis and last_y is not None:y0=last_y
    y0+=float(pos.get('ShiftY','0'))
   for i,f in enumerate(fs[first-1:last]):
    center=f[pivot]; offset=[travel+center[0]-initial[0]+vx*i,y0+center[1]-initial[1],0.];points.append([None if k not in w else [sum(w[k][j]*(f[j][d]-center[d]) for j in range(len(w[k])))+offset[d] for d in range(3)] for k in PARTS])
   for i in range(duration):
    a=points[min(i//step,len(points)-1)];q=points[min(i//step+1,len(points)-1)];t=(i%step)/step;all_points.append([None if x is None or y is None else [x[d]+(y[d]-x[d])*t for d in range(3)] for x,y in zip(a,q)])
   travel+=fs[last-1][pivot][0]-initial[0]+vx*(last-first+1);last_y=y0+fs[last-1][pivot][1]-initial[1]
   for a in by[n]:
    cond=None
    if a['conditions']:
     c=ET.fromstring(a['conditions']); assert len(c)==1 and c[0].tag=='Item' and set(c[0].attrib)=={'Type','SubType'} and c[0].get('Type')=='Weapon','unsupported item predicate'; cond=c[0].get('SubType')
     if cond!=weapon_sub:continue
    attrs=a['attrs'];pos=a['position']; event=attrs.get('Event','Frame');f=int(attrs['Frame']) if 'Frame' in attrs else None
    if event=='Strike':continue # no target/damage in fitting
    assert event in ('Frame','AnimationStart','AnimationEnd') and (event=='Frame')==(f is not None),'unsupported trigger'; tick=at+(max(0,f-first)*step if f is not None else duration-1 if event=='AnimationEnd' else 0); assert at<=tick<at+duration,'frame outside clip'
    if f is not None and not first<=f<=last:timing_adjustments.append(dict(subtype=sub,move=n,index=a['index'],source_frame=f,first=first,last=last,visual_tick=tick,policy='first visible tick' if f<first else 'hold final source pose'))
    c=dict(name=attrs.get('Name',''),kind=a['tag'],event='Frame',frame=tick,source_move=n,index=a['index'],source_event=event,source_frame=f)
    if cond:c['item_subtype']=cond
    if a['tag']=='Effect':
     key=attrs['Sequence'].split('/')[-1];assert key in seq,'missing atlas'
     if key!=attrs['Sequence']:
      assert attrs['Sequence']=='chest_laser/'+key and J('analysis/vfx18_report.json')['atlases'][key]['source'].endswith('WEEKLY_OFFER_20_FUTURIST_MAGIC'),'unverified atlas alias'
     part=pos.get('Part','NPivot');player=pos.get('Player','Me');assert pos.get('Object','Nodes')=='Nodes' and ((player=='Me' and part in PARTS and part in w) or (player=='Parent' and part=='NPivot' and pos.get('Follow','0')=='0')),'unsupported anchor'; assert not any(k in attrs for k in ('Rotation','Color','Player','Priority')),'unsupported visual property'; ts=float(attrs.get('TimeScale','2')); assert .1<=ts<=8; sx=float(attrs.get('ScaleX',attrs.get('Scale','1')));sy=float(attrs.get('ScaleY',attrs.get('Scale','1')));assert 0<abs(sx)<=8 and 0<abs(sy)<=8
     c.update(profile=dict(sequence=key,scale=[sx,sy],clock_rate=2/ts,looped=attrs.get('Looped','0')=='1'),ttl=math.ceil(len(seq[key]['frames'])*4/(2/ts)),anchor=PARTS.index(part) if player=='Me' else 18,part=part,player=player,shift=[float(pos.get('ShiftX','0')),float(pos.get('ShiftY','0'))],rotation=float(attrs.get('StartRotation','0')),follow=pos.get('Follow','0')=='1',background=attrs.get('OnBackground','0')=='1')
    commands.append(c)
   at+=duration
  assert any(c['kind']=='Effect' for c in commands),'no exact effect';assert len(all_points)==at
  # Terminal tick freezes following and removes loops; detached one-shots age out.
  spawn=(int(create.get('Frame'))-int(parent.get('FirstFrame','1')))*int(parent.get('MidFrames','2')); assert spawn>=0
  battle=moves[casts[sub]['move']];assert battle.get('FileName')==parent.get('FileName') and battle.get('MidFrames')==parent.get('MidFrames'),'different caster clip';pose_offset=(int(parent.get('FirstFrame','1'))-int(battle.get('FirstFrame','1')))*int(parent.get('MidFrames','2'));assert pose_offset>=0
  trial_ticks=spawn+max([at]+[c['frame']+math.ceil(c['ttl']/2) for c in commands if c['kind']=='Effect' and not c['profile']['looped']]);assert trial_ticks<=600
  return dict(spawn_delay=spawn,pose_offset=pose_offset,trial_ticks=trial_ticks,timeline=dict(first=0,frame_step=1,duration=at,terminal=True,points=all_points,commands=sorted(commands,key=lambda c:c['frame'])),source_parent=parent.get('Name'),source_child=child,weapon_subtype=weapon_sub,explicit_birth=create.get('StartAnimation') is not None,source_stages=clip_info)
 out={};rejected={}
 for parent in moves.values():
  if not parent.get('Name').startswith('ShopMagicTryOn') or parent.find('Events/RoundStageStart[@Name="TryOn"]') is None:continue
  create=parent.find('Actions/CreatePlayer')
  if create is None:continue
  for x in parent.findall('Locks//Item[@Type="Magic"][@SubType]'):
   sub=x.get('SubType');
   if sub not in casts:continue
   try:
    g=compile(sub,parent,create);assert sub not in out,'ambiguous parent';out[sub]=g
   except (AssertionError,KeyError,ValueError,TypeError) as e:rejected[sub]=str(e)
 base=(R/'source_data/base_config/moves_6658ab22e2b82c44a966538bc87c6deb_1.xml').read_bytes(); items=ET.parse(R/'source_data/config/list.xml').getroot(); combo=next(x for x in items.iter('Item') if x.get('Name')=='ComboSphere3');assert b'ComboSphere3' not in raw and b'ComboSphere3' not in base
 report=dict(source_sha256=sha(raw),base_moves_sha256=sha(base),template_count=len(names),template_refs=sum(refs.values()),undeclared_template_refs=sorted(set(refs)-names),template_bodies=0,template_pause_graphs=sum(g["source_stages"][-1]["move"]=="ShopMagicTryOnPause" for g in out.values()),shop_graphs=len(out),commands=sum(len(g['timeline']['commands']) for g in out.values()),conditional_commands=sum('item_subtype' in c for g in out.values() for c in g['timeline']['commands']),source_clips=provenance,rejected=rejected,combo_item=combo.attrib,combo_exact_binding=False,timing_adjustments=timing_adjustments,limitations=['Templates are named groups only; native inheritance code not recovered','Shop X velocity clock reconstructed; birth X uses hand position and source projected Y; not exact original alignment','No Strike event in isolated preview; no damage or opponent','Out-of-range authored events use explicit visual-only reconstruction; early events at first tick, late events extend clock with last pose held','Asteroid wall direction in preview uses fixed facing; no actual walls','Parent anchor in isolated preview samples caster pose at each authored tick','Atlas names match existing imported atlas keys; pack variants not independently recovered here','Unique explicit or Birth/Name/Parent-template/Weapon matching chains; unhandled spells keep previous preview'])
 return dict(shop=out,templates=sorted(names),memberships=groups),report
if __name__=='__main__':
 d,r=build();
 for p,v in [('assets/data/magic_shop_preview36_fix.json',d),('analysis/magic_controller_preview36_fix_report.json',r)]: (R/p).write_text(json.dumps(v,ensure_ascii=False,sort_keys=True,separators=(',',':'))+'\n')
 print({k:v for k,v in r.items() if k not in ('source_clips','limitations','combo_item')});print('supported',list(d['shop']))
