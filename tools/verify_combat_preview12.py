#!/usr/bin/env python3
"""Validate original XML and extracted binary evidence plus numerical hypotheses; not a Rust execution test."""
from pathlib import Path
import json,hashlib,struct,math,xml.etree.ElementTree as ET,argparse,zipfile
R=Path(__file__).resolve().parents[1]; C=R/'source_data/config'; J=lambda p:json.loads((R/p).read_text()); sha=lambda b:hashlib.sha256(b).hexdigest()
d=J('assets/data/combat_fidelity_preview12.json');p=J('assets/equipment/physics.json')
for n,h in d['source_sha256'].items():assert sha((C/n).read_bytes())==h,n
settings=ET.parse(C/'internalSettings.xml').getroot();assert d['aspect']=={k:float(v) for k,v in settings.find('Aspect').attrib.items()};assert d['resistance_doubling']==float(settings.find('ResistanceDoublingRange').get('Value'))
raw=ET.parse(C/'animations/moves.xml').getroot().find('Moves');moves={m.get('Name',''):m for m in raw}
def original(m):
 return {(i.get('ID',''),int(i.get('Start','1'))-1,int(i.get('End','99999'))-1):[{'attribute':v.get('Type',''),'shift':float(v.get('Shift','0'))} for v in i.find('Damage').findall('Defense')] for i in m.findall('./Intervals/Interval') if i.get('Type')=='Attack' and i.find('Damage') is not None}
count=explicit=0
for n,m in p['moves'].items():
 o=original(moves[n]);
 for a in m['attacks']:
  assert a['defense_types']==o[a['attack_id'],a['start'],a['end']],n;count+=1;explicit+=bool(a['defense_types'])
for k,m in p['selected'].items():
 _,n,clip=k.split('|');cand=[x for x in raw if x.get('Name')==n and Path(x.get('FileName','')).stem.lower()==clip.lower()] or [moves[n]]
 for a in m['attacks']:assert any(original(c).get((a['attack_id'],a['start'],a['end']))==a['defense_types'] for c in cand),k
perks=ET.parse(C/'perks.xml').getroot();rules={}
for perk in perks.iter('Perk'):
 n=perk.get('Name','');ex=sorted(set(x.get('Chance','') for x in perk.iter('Random') if '?Aspect[' in x.get('Chance','')))
 if n.startswith('PERK_ITEM_SPECIAL_') and ex:rules[n]=ex
assert set(rules)==set(d['chance']);
for n,ex in rules.items():
 assert ex==d['chance'][n]['expressions']; assert all('EnchantmentResistance' in x for x in ex)
 pref=ex[0].split(' * ?Aspect[')[0];kind='adaptive' if 'EffectChanceFactor' in pref else 'authored' if 'BaseDamage' in pref else 'converted' if 'DamageConverter' in pref else 'fixed';assert kind==d['chance'][n]['kind']
frames=0
for n,c in d['source_clips'].items():
 b=(R/'source_data/magic_stages_preview12'/f'{n}.bytes').read_bytes();assert sha(b)==c['sha256'];f=struct.unpack_from('<I',b)[0];assert f==c['frames'];frames+=f;off=4;ns=set()
 for _ in range(f):
  flag,nn=struct.unpack_from('<BI',b,off);ns.add(nn);off+=5+12*nn
 assert sorted(ns)==c['nodes'] and (off==len(b) or (off+1==len(b) and b[off:]==b'\1'))
casts=J('assets/data/magic_casts.json')['casts'];magic=J('assets/data/magic_attack_preview7.json')
for sub,v in d['magic_stages'].items():
 a,b=v['stages'];assert a['movement']==magic[sub]['child'];assert v['spawn_delay']==max(1,(casts[sub]['spawn_frame']-casts[sub]['first_frame'])*2+1)
 assert any(c.get('Name')==a['movement'] for c in moves[b['movement']].findall('./Conditions//CurrentAnimation')) and moves[b['movement']].findall('./Events/AnimationEnd')
 assert v['repeat_from']==(0 if any(c.get('Name')==b['movement'] and c.get('Not','0')=='0' for c in moves[a['movement']].findall('./Conditions//CurrentAnimation')) else 1)
 for st in (a,b):
  m=moves[st['movement']];at=next(a for a in p['moves'][st['movement']]['attacks'] if a['attack_id']==st['attack_id']);f=int(m.get('FirstFrame','1'));e=min(int(m.get('EndFrame','99999')),d['source_clips'][st['clip']]['frames']);assert st['duration']==(e-f+1)*2;assert st['active_from']==max(0,(at['start']+1-f)*2);assert st['active_until']==min(st['duration'],max(0,(at['end']+2-f)*2));assert 0<=st['active_from']<st['active_until']<=st['duration'];assert st['velocity_x']==(float(m.find('Velocity').get('X','0')) if m.find('Velocity') is not None else None)
# Updated in Preview 13: native piecewise Aspect from ARM64 (see new verifier).
r=d['aspect'];f=lambda a,b:(r['Antilimit']+2**((a-b)/r['DoublingRange']) if a<b else r['Limit']-(r['Limit']-1)*2**(-(a-b)/r['DoublingRange']))
checks=0
for a in range(-500,2501,25):
 for b in range(-500,2501,25):
  x=f(a,b);assert r['Antilimit']<=x<=r['Limit'] and f(a+1,b)>=x>=f(a,b+1);assert abs(f(a+200,b+200)-x)<1e-12;checks+=1
assert f(0,0)==1.0
for name,needles in {'src/enchant.rs':['raw_damage=damage','e.chance(base_damage,raw_damage,crate::damage::resistance(a),attacker_converter)','allow_critical'],'src/core.rs':['counter_ab','counter_ba','d.interact(owner,actors'],'src/special.rs':['combat_fidelity::stage','resolve_contact'],'src/damage.rs':['defense_types','contact_impulse','combat_ccd::surface','owner_clear']}.items():
 for n in needles:assert n in (R/name).read_text(),(name,n)
ap=argparse.ArgumentParser();ap.add_argument('--apk',type=Path);args=ap.parse_args()
if args.apk:
 with zipfile.ZipFile(args.apk) as z:
  for n,a in d['native'].items():
   raw=z.read(a['path']);assert len(raw)==a['bytes'] and sha(raw)==a['sha256']
 print('Native APK evidence SHA-256 verified; see Preview 13 for decoded scalar functions.')
print(f'Preview12: {count} attack windows, {explicit} explicit defense types, {len(rules)} perk expressions, {len(d["magic_stages"])} staged magic subtypes, {len(d["source_clips"])} raw clips / {frames} frames, {checks} numerical reference checks.')
