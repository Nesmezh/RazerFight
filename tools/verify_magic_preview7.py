#!/usr/bin/env python3
"""Original source values and independent timing references; not Rust execution."""
from pathlib import Path
import hashlib,json,xml.etree.ElementTree as ET
from build_ragdoll import read_frames
R=Path(__file__).resolve().parents[1]; A=R/'assets/data'; C=R/'source_data/config'; J=lambda p:json.loads(p.read_text()); sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
m={x.get('Name'):x for x in ET.parse(C/'animations/moves.xml').getroot().find('Moves')}; p=ET.parse(C/'perks.xml').getroot(); casts=J(A/'magic_casts.json')['casts']; rules=J(A/'magic_attack_preview7.json'); timing=J(A/'magic_timing_preview7.json')
for sub,v in rules.items():
 assert casts[sub]['move']==v['caster']; a=m[v['child']].find('./Intervals/Interval[@Type="Attack"]'); d=a.find('Damage'); imp=a.find('Impulse')
 assert a.get('ID')==v['attack_id'] and float(d.get('Value'))==v['damage']; assert v['unblockable']==(a.find('IgnoresBlock') is not None); assert v['body_only']==(d.get('BodyPart')=='Body'); assert v['no_critical']==(d.get('NoCritical')=='1'); assert v['impulse']==[float(imp.get(k,'0')) for k in 'XYZ']; assert v['reaction']==a.find('Hit').get('Name'); assert v['ignores_invulnerable']==a.find('IgnoresInvulnerable').get('Name')
for sub,v in timing.items():
 if 'attack_start' in v:
  child=m[v['child']]; a=child.find('./Intervals/Interval[@Type="Attack"]'); c=casts[sub]; step=int(child.get('MidFrames','2')); lo,hi=int(a.get('Start')),int(a.get('End')); assert (lo,hi)==(v['attack_start'],v['attack_end']); assert v['ttl']==(hi-lo+1)*step; assert v['delay']==(c['spawn_frame']-c['first_frame'])*2+(lo-int(child.get('FirstFrame','1')))*step+1
th=p.find('Perk[@Name="PERK_MAGIC_THORNS"]/Set'); mu=p.find('Perk[@Name="PERK_MAGIC_MUSHROOM"]/Set'); assert timing['MagicThorns']['ttl']==int(th.get('Duration')); assert timing['MagicThorns']['interval']==int(th.get('Step')); assert timing['Mushroom']['ttl']==int(mu.get('Frames')); assert timing['Mushroom']['interval']==int(mu.get('DotFrames')); assert timing['MagicThorns']['impact_ttl']==48
status=J(A/'magic_status_preview7.json'); prov=J(R/'analysis/magic_status_preview7.json'); frames=0
for n,v in prov.items():
 f=R/'source_data/magic_status_preview7'/f'{n}.bytes'; assert sha(f)==v['sha256']; raw=read_frames(f.read_bytes()); assert len(raw)==v['raw_frames']; track=status['clips']['status7_'+n]; clipped=raw[v['first_frame']-1:v['end_frame']]; assert len(clipped)==v['active_frames']==len(track['frames']); frames+=len(clipped)
 for a,b,d,r in zip(clipped,track['frames'],track['depth'],track['root']):
  assert b['points']==[[q[0]-a[18][0],q[1]] for q in a]; assert d==[q[2] for q in a[:67]] and r==a[18][0]
assert sum(1 for i in range(300) if i%60>=50)==50
assert abs(50*0.6-30)<1e-8
assert abs(300*.05-15)<1e-8
assert [i for i in range(750) if i%240==0]==[0,240,480,720]
for fps in (60,120):
 for ticks in (120,240,300,600,750): assert ticks*fps//60/fps==ticks/60
assert len(rules)==48 and len({v['child'] for v in rules.values()})==30 and len(timing)==7 and frames==63
report={'scope':'Original XML values, decoded animation geometry and independent numerical references. Not runtime parity.','magic_attack_subtypes':len(rules),'source_attack_moves':len({v['child'] for v in rules.values()}),'timing_rules':len(timing),'status_clips':len(prov),'status_active_frames':frames,'source_sha256':{n:sha(C/n) for n in ('perks.xml','internalSettings.xml','animations/moves.xml','list.xml')},'limitations':['native damage/Aspect converter','multi-stage child controllers','interpretation of MidFrames','actual Rust/Android execution']}
(R/'analysis/magic_preview7_report.json').write_text(json.dumps(report,indent=2)+'\n');print('OK: 48 attack profiles, 30 XML moves, 7 timings, 63 source animation frames')
