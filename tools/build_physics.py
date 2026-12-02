#!/usr/bin/env python3
"""Import original SFML root motion, collision edges and attack impulses; no Unity runtime."""
import json,struct,math,hashlib,xml.etree.ElementTree as E
from pathlib import Path
R=Path(__file__).resolve().parents[1]; S=R/'source_data'; D=R/'assets/equipment'
def load(p): return json.loads(p.read_text())
def num(x,k,default=0): return float(x.get(k,default))
def root_track(p):
 b=p.read_bytes(); n,=struct.unpack_from('<I',b); off=4; xs=[]
 for _ in range(n):
  flag,c=struct.unpack_from('<BI',b,off);off+=5; assert flag in range(6) and c>=67
  x,y,z=struct.unpack_from('<fff',b,off+18*12);off+=c*12;assert all(math.isfinite(v) for v in (x,y,z));xs.append(x)
 assert off==len(b) or (off+1==len(b) and b[off:]==b'\1');return xs
cfg=E.parse(S/'config/internalSettings.xml').getroot(); p=cfg.find('Physics'); params={'fps':int(cfg.find('FrameRate').get('Value')),'friction':num(p.find('FrictionForce'),'Value'),'gravity':num(p.find('Gravitation'),'Value'),'iterations':int(p.find('IterativeProcess').get('Value'))}
sk=E.parse(S/'equipment/mdl_skeleton.xml').getroot(); names=[x.tag for x in sk.find('Nodes')]; assert names[18]=='NPivot'
def edges(r):
 out={}
 for e in r.findall('./Edges/*'):
  if e.get('Type')!='Edge':continue
  out[e.tag]={'radius':num(e,'Radius'),'margin1':num(e,'Margin1'),'margin2':num(e,'Margin2')}
 return out
body=[]
for e in sk.findall('./Edges/*'):
 if e.get('Collisible')!='1' or num(e,'Radius')<=0 or not e.get('BodyPart'):continue
 a,b=e.get('End1'),e.get('End2');assert a in names and b in names
 body.append(dict(name=e.tag,a=names.index(a),b=names.index(b),head=e.get('Defense')=='HeadDefense',**edges(sk)[e.tag]))
model_edges={}
from import_equipment import xml
for f in sorted((S/'equipment').glob('*.xml')):
 try: v=edges(xml(f.read_bytes()))
 except Exception:continue
 if v:model_edges[f.stem]=v
tracks={}; hashes={}
legacy=load(R/'assets/fight/clips.json')['clips']; idx=load(D/'motion_index.json')
raw=(D/'motion.bin').read_bytes()
reactions=load(D/'reactions.json')['clips']
for n in sorted(set(legacy)|set(idx)|set(reactions)):
 candidates=[S/'reactions'/f'{n}.bytes',S/'equipment'/f'{n}.bytes',S/'clips'/f'{n}.bytes',S/'clips'/f'{n.removeprefix("armed_")}.bytes']
 f=next((x for x in candidates if x.is_file()),None)
 if f is None:continue
 x=root_track(f); expected=len(reactions[n]) if n in reactions else len(legacy[n]['frames']) if n not in idx else struct.unpack_from('<I',raw,idx[n])[0]
 assert len(x)==expected,(n,len(x),expected)
 tracks[n]=x;hashes[n]={'source':str(f.relative_to(R)),'sha256':hashlib.sha256(f.read_bytes()).hexdigest()}
moves={}; by_clip={}; variants={}
for m in E.parse(S/'config/animations/moves.xml').getroot().find('Moves'):
 name=m.get('Name',''); clip=Path(m.get('FileName','')).stem.lower(); iv=[]; guards=[]
 if not clip:continue
 for i in m.findall('./Intervals/Interval'):
  try:lo=int(i.get('Start','1'))-1;hi=int(i.get('End','99999'))-1
  except ValueError:continue
  if i.get('Type')=='Block':guards.append([lo,hi])
  if i.get('Type')!='Attack':continue
  imp=i.find('Impulse'); hit=i.find('Hit'); damage=i.find('Damage')
  if damage is None:continue
  iv.append({'start':lo,'end':hi,'damage':num(damage,'Value')*100,'edges':[e.get('Name') for e in i.findall('./AttackingParts/Edge') if e.get('Name')], 'impulse':[num(imp,k) if imp is not None else 0 for k in 'XYZ'],'reaction':hit.get('Name','') if hit is not None else '', 'attack_id':i.get('ID',''), 'damage_types':[{'attribute':v.get('Type',''),'shift':num(v,'Shift')} for v in damage.findall('Damage')], 'defense_types':[{'attribute':v.get('Type',''),'shift':num(v,'Shift')} for v in damage.findall('Defense')], 'body_part':damage.get('BodyPart',''), 'no_critical':damage.get('NoCritical')=='1', 'ignores_block':i.find('IgnoresBlock') is not None, 'style_factor':num(m,'StyleFactor',1)})
 moves[name]={'attacks':iv,'guards':guards,'midframes':int(m.get('MidFrames','2')) if m.get('MidFrames','2').isdigit() else 2}
 variants.setdefault((name,clip),[]).append(moves[name])
 # Prefer standard player definitions, not boss/assistant variants.
 if clip in tracks and (clip not in by_clip or name.lower().replace('_','')==clip.replace('_','')):by_clip[clip]=name
for n in tracks:
 if n.startswith('armed_') and n not in by_clip and n[6:] in by_clip:by_clip[n]=by_clip[n[6:]]
# Explicit original generic names selected by file and name to avoid unrelated boss variants.
for clip,name in {'high_punch':'HighPunch','middle_hit':'MiddleHit','middle_hit_fall':'MiddleHitFall','front_jump_kick':'FrontJumpKick','step_forward':'SL_StepForward','step_back':'SL_StepBack','forward_roll':'ForwardRoll','back_roll':'BackRoll'}.items():
 if name in moves:by_clip[clip]=name
for n in tracks:
 if n.startswith('armed_') and n[6:] in by_clip:by_clip[n]=by_clip[n[6:]]
# Do not use a generic arbitrary boss clip for combat fallback; only generic shared attacks.
for n in list(by_clip):
 if n not in legacy:continue
 if n.removeprefix('armed_') in ('front_kick','low_kick','high_kick','heavy_punch'):
  wanted={'front_kick':'FrontKick','low_kick':'LowKick','high_kick':'HighKick','heavy_punch':'HeavyPunch'}[n.removeprefix('armed_')]
  if wanted in moves:by_clip[n]=wanted
def key(i):return (i['start'],i['end'],round(i['damage'],5),tuple(i['edges']))
selected={}
for fam,actions in load(D/'moves.json').items():
 for action,v in actions.items():
  vv=variants.get((v['name'],v['clip']),[]); required={key(i) for i in v['intervals']}; match=next((m for m in vv if required<={key(i) for i in m['attacks']}),None)
  assert match is not None,(fam,action,v['name'])
  selected[fam+'|'+v['name']+'|'+v['clip']]=match
out={'selected':selected,'params':params,'body':body,'skeleton_edges':edges(sk),'model_edges':model_edges,'tracks':tracks,'moves':moves,'by_clip':by_clip}
(D/'physics.json').write_text(json.dumps(out,separators=(',',':'),allow_nan=False)); (R/'analysis/physics_report.json').write_text(json.dumps({'params':params,'colliders':len(body),'root_tracks':len(tracks),'root_frames':sum(map(len,tracks.values())),'move_definitions':len(moves),'model_edge_sets':len(model_edges),'provenance':hashes},indent=2)); print('physics:',len(body),'body capsules;',len(tracks),'tracks;',sum(map(len,tracks.values())),'frames;',len(moves),'moves;',len(model_edges),'model edge sets')
