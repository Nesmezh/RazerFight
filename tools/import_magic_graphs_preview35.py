#!/usr/bin/env python3
"""Compile missing visual graphs from explicit move/trigger records. No damage changes.
Native animation and perk clock semantics remain reconstructed; see report."""
import collections, hashlib, json, math, xml.etree.ElementTree as ET
from pathlib import Path
from import_magic_nodes_preview33 import frames
R=Path(__file__).resolve().parents[1]
S=R/'source_data/magic_graphs_preview35'; P=R/'source_data/magic_graphs_preview34'
def read(p):return json.loads((R/p).read_text())
def sha(b):return hashlib.sha256(b).hexdigest()
def dump(p,v):(R/p).write_text(json.dumps(v,ensure_ascii=False,indent=2,sort_keys=True,allow_nan=False)+'\n')
def build():
 raw=(R/'source_data/config/animations/moves.xml').read_bytes(); perk_raw=(R/'source_data/config/perks.xml').read_bytes(); root=ET.fromstring(raw); moves={m.get('Name'):m for m in root.find('Moves')}; casts=read('assets/data/magic_casts.json')['casts']; original=read('analysis/magic_vfx_preview31_report.json'); assert sha(raw)==original['source_sha256']; by=collections.defaultdict(list)
 for a in original['actions']:by[a['move']].append(a)
 seq=read('assets/data/vfx18.json')['sequences']; nodes={n.tag:i for i,n in enumerate(ET.parse(R/'source_data/equipment/mdl_skeleton.xml').getroot().find('Nodes'))}; assert nodes['NPivot']==18
 prov=read('source_data/magic_graphs_preview35/provenance.json'); oldprov=read('source_data/magic_graphs_preview34/provenance.json'); assert all(sha((S/v['file']).read_bytes())==v['sha256'] for v in prov.values())
 def clip(move):
  n=Path(moves[move].get('FileName')).stem; folder=S if n in prov else P; p=folder/(n+'.bytes'); assert sha(p.read_bytes())==(prov if folder==S else oldprov)[n]['sha256']; return frames(p.read_bytes())
 def info(move):
  m=moves[move]; fs=clip(move); first=int(m.get('FirstFrame','1')); end=int(m.get('EndFrame',str(len(fs)))); step=int(m.get('MidFrames','2')); assert 1<=first<=end<=len(fs); return first,end,step,fs
 def clock(move):
  a,b,s,_=info(move); return (b-a+1)*s
 def ypath(move,base=0.):
  first,last,step,fs=info(move); return dict(start=0,step=step,values=[[0.,f[1][1]+base] for f in fs[first-1:last]])
 def compile(move,at,scope,mode='',motion=None,stretch=0):
  first,last,step,_=info(move); dur=(last-first+1)*step+stretch; out=[]
  for a in by[move]:
   t=a['attrs']; p=a['position']; assert not a['conditions']; e=t.get('Event','Frame'); assert e in ('Frame','AnimationEnd'); f=int(t['Frame']) if 'Frame' in t else None; tick=at+((f-first)*step if f is not None else dur); assert at<=tick<=at+dur,(move,f,tick,dur)
   name=t.get('Name',''); c=dict(name=scope+'/'+name if name else '',kind=a['tag'],event='Frame',frame=tick,source_move=move,index=a['index'],source_frame=f,source_event=e,scope=scope)
   if a['tag']=='Effect':
    key=t['Sequence'].split('/')[-1]; assert key in seq,(move,key); player=p.get('Player','Me'); part=p.get('Part','NPivot'); assert p.get('Object','Nodes')=='Nodes' and player in ('Me','Parent') and (part=='Magic-Node2_1' if player=='Me' else part=='NPivot')
    sx=float(t.get('ScaleX',t.get('Scale','1')));sy=float(t.get('ScaleY',t.get('Scale','1'))); ts=float(t.get('TimeScale','2')); assert .1<=ts<=8
    c.update(profile=dict(sequence=key,scale=[sx,sy],clock_rate=2/ts,looped=t.get('Looped','0')=='1'),ttl=math.ceil(len(seq[key]['frames'])*4/(2/ts)),anchor=0 if player=='Me' else nodes[part],part=part,player=player,shift=[float(p.get('ShiftX','0')),float(p.get('ShiftY','0'))],rotation=float(t.get('StartRotation','0')),follow=p.get('Follow','0')=='1',background=t.get('OnBackground','0')=='1',origin_mode=mode)
    if motion: c['motion']={**motion,'start':at+motion['start']}
   out.append(c)
  return out
 def spawn(sub):
  c=casts[sub];a,=moves[c['move']].findall('Actions/CreatePlayer');assert int(a.get('Frame'))==c['spawn_frame'];return (c['spawn_frame']-c['first_frame'])*int(moves[c['move']].get('MidFrames','2'))
 def graph(sub,cmds,duration,source):
  assert all(0<=c['frame']<duration for c in cmds);return dict(repeat_from=1,spawn_delay=spawn(sub),stages=[dict(move=source,first=0,duration=duration,frame_step=1,terminal=True,commands=sorted(cmds,key=lambda c:c['frame']))])
 out={}; details={}
 # Explicit named AnimationEnd edges; source alignment offsets accumulate.
 chain=['LightingChainStart','LightingChain50','LightingChain150','LightingChain300','LightingChain400']; cmds=[]; at=0; x=0.; records=[]
 for i,m in enumerate(chain):
  if i:assert moves[m].find('Events/AnimationEnd').get('Name')==chain[i-1]
  align=moves[m].find('Align/Position');assert moves[m].find('Align').get('Axis')=='X|Z';x+=float(align.get('ShiftX','0')); path=ypath(m);path['values']=[[x,v[1]] for v in path['values']];cmds+=compile(m,at,'chain','parent_birth_x',path); records.append(dict(move=m,start=at,duration=clock(m),cumulative_x=x));at+=clock(m)
 out['BossLightningChain']=graph('BossLightningChain',cmds,at+1,'LightingChainStart');details['BossLightningChain']=records
 # Last authored effect is two frames beyond the 15-frame clip: extend only
 # the visual event clock. Parent anchor means no invented model samples needed.
 m='MagicFearRayStart';first,last,step,_=info(m);max_frame=max(int(a['attrs']['Frame']) for a in by[m]);extra=max(0,max_frame-last)*step
 assert (last,max_frame)==(15,17);cmds=compile(m,0,'fear',stretch=extra);out['FearRay']=graph('FearRay',cmds,clock(m)+extra+1,m);details['FearRay']=dict(clip_frames=last,last_effect_frame=max_frame,extra_ticks=extra,source_parent_shift=490)
 # Nested stone is independent of root deletion. Source unnamed StopEffect
 # must stop only this child scope, not the root eruption or another cast.
 rootm='MagicVolcanoStart'; stone='MagicVolcanoStoneStart'; end='MagicVolcanoStoneEnd';a,=moves[rootm].findall('Actions/CreatePlayer');assert a.get('StartAnimation')==stone; first,_,step,_=info(rootm);birth=(int(a.get('Frame'))-first)*step; rootpath=ypath(rootm);root_cmds=compile(rootm,0,'volcano','enemy_birth_x',rootpath);assert moves[end].find('Conditions/CurrentAnimation').get('Name')==stone
 align=moves[stone].find('Align/Position');v=float(moves[stone].find('Velocity').get('Y'));shift=float(align.get('ShiftY'));sf,sl,ss,_=info(stone);assert (v,shift)==(-20.,120.); stonepath=dict(start=0,step=ss,values=[[0.,rootpath['values'][0][1]+shift+v*i] for i in range(sl-sf+1)])
 stone_end=birth+clock(stone);cmds=root_cmds+compile(stone,birth,'stone','enemy_birth_x',stonepath)+compile(end,stone_end,'stone','enemy_x',ypath(end));out['MagicVolcano']=graph('MagicVolcano',cmds,max(clock(rootm),stone_end+clock(end))+1,rootm);details['MagicVolcano']=dict(stone_birth=birth,root_end=clock(rootm),stone_transition=stone_end,stone_end=stone_end+clock(end),source_velocity_y=v,source_shift_y=shift)
 # Explicit perk expiry events: clock projection from the source flags, not
 # an assertion that the native modifier engine has been implemented.
 perk=next(p for p in ET.fromstring(perk_raw) if p.get('Name')=='PERK_MAGIC_MUSHROOM');params=perk.find('Set');life=int(params.get('Frames'));period=int(params.get('DotFrames'));flags=[(a.get('Name'),a.get('Frames')) for a in perk.findall('Trigger/Actions/ModFlag')];assert flags==[('Mushroom_Attack','1'),('Mushroom_Alive','_Frames'),('Mushroom_Attack','_DotFrames'),('Mushroom_End','1')]
 for name,anim in [('Mushroom_Attack','MushroomAttack'),('Mushroom_End','MushroomEnd')]:
  t=next(t for t in root.find('Triggers') if t.find('Events/ModExpires') is not None and t.find('Events/ModExpires').get('Name')==name and t.find('Actions/PlayAnimation') is not None); assert t.find('Actions/PlayAnimation').get('Animation')==anim
 start='MushroomStart'; attack='MushroomAttack'; cloud='MushroomCloudAttack'; end='MushroomEnd'; sf,_,ss,_=info(start); activation=(int(moves[start].find('Intervals/Interval[@Name="MushroomStart"]').get('End'))-sf+1)*ss; first_attack=activation+1; expiry=activation+life+1; a,=moves[attack].findall('Actions/CreatePlayer');assert a.get('StartAnimation')==cloud; af,_,astep,_=info(attack); delay=(int(a.get('Frame'))-af)*astep
 births=[t+delay for t in range(first_attack,activation+life,period)];cmds=compile(start,0,'mushroom','enemy_birth_x',ypath(start));
 for i,b in enumerate(births):cmds+=compile(cloud,b,f'cloud{i}','enemy_birth_x',ypath(cloud))
 cmds+=compile(end,expiry,'mushroom','enemy_birth_x',ypath(end));delete=int(moves[end].find('Actions/Delete').get('Frame'));ef,_,es,_=info(end);finish=max(expiry+(delete-ef+1)*es,max(births)+clock(cloud));out['Mushroom']=graph('Mushroom',cmds,finish+1,start);details['Mushroom']=dict(activation=activation,alive_ticks=life,pulse_ticks=period,cloud_births=births,expiry=expiry,end_delete=expiry+(delete-ef+1)*es,flags=[list(f) for f in flags])
 old=read('analysis/magic_controller_preview34_report.json');bindings={(c['source_move'],c['index']) for g in out.values() for t in g['stages'] for c in t['commands']};coverage={k:dict(v) for k,v in old['cast_coverage'].items()}
 for k in out:coverage[k]['child']=True
 report=dict(source_sha256=sha(raw),perks_sha256=sha(perk_raw),cast_coverage=coverage,details=details,source_bindings=len(bindings),scheduled_commands=sum(len(g['stages'][0]['commands']) for g in out.values()),new_child_subtypes=len(out),new_original_clips=len(prov),remaining_no_controller=[k for k,v in coverage.items() if not (v['actor'] or v['child'])],limitations=['Visual-only event compilation; not a native gameplay child-player or perk VM','FearRay frame 17 exceeds clip frame count 15: event clock extended without invented geometry','BossLightningChain X offsets cumulative and aligned to caster birth position; source Y interpreted as projected world Y','Volcano stone velocity interpreted per animation frame; root X captured at visual birth and falling stone enemy X captured when its first effect appears; native velocity/align ordering unknown','Mushroom flags projected onto visual clock, assumes uninterrupted cast and natural expiry; original runtime predicates not executed','ComboSphere3 remains unconfirmed; Sphere3 is not substituted','Shop child graphs not added; Rust/GPU/Android untested'])
 return dict(actor={},child=out),report
if __name__=='__main__':
 d,r=build();dump('assets/data/magic_graphs_preview35.json',d);dump('analysis/magic_controller_preview35_report.json',r);print({k:v for k,v in r.items() if isinstance(v,int)},r['details'])
