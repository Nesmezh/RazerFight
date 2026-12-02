#!/usr/bin/env python3
"""Validate source data and numerical reference; scalar exponent updated in Preview 13. Not Rust runtime."""
import collections, hashlib, json, math, xml.etree.ElementTree as ET
from pathlib import Path
R=Path(__file__).resolve().parents[1]
J=lambda p: json.loads((R/p).read_text())
r=J('assets/data/combat_rules_preview11.json'); p=J('assets/equipment/physics.json')
for name,h in r['source_sha256'].items(): assert hashlib.sha256((R/'source_data/config'/name).read_bytes()).hexdigest()==h,name
xml=ET.parse(R/'source_data/config/animations/moves.xml').getroot().find('Moves')
raw={}; variants=collections.defaultdict(list)
for m in xml:
 if not m.get('FileName'):continue
 seq=[]
 for i in m.findall('./Intervals/Interval'):
  d=i.find('Damage')
  if i.get('Type')!='Attack' or d is None:continue
  try: a,b=int(i.get('Start','1'))-1,int(i.get('End','99999'))-1
  except ValueError:continue
  seq.append((a,b,i.get('ID',''),[(n.get('Type',''),float(n.get('Shift','0'))) for n in d.findall('Damage')],d.get('BodyPart',''),d.get('NoCritical')=='1',i.find('IgnoresBlock') is not None,float(m.get('StyleFactor','1'))))
 raw[m.get('Name','')]=seq
 variants[m.get('Name',''),Path(m.get('FileName')).stem.lower()].append(seq)
def sig(a):return (a['start'],a['end'],a['attack_id'],[(n['attribute'],n['shift']) for n in a['damage_types']],a['body_part'],a['no_critical'],a['ignores_block'],a['style_factor'])
for name,m in p['moves'].items(): assert [sig(a) for a in m['attacks']]==raw[name],name
for k,m in p['selected'].items():
 _,name,clip=k.split('|'); seq=[sig(a) for a in m['attacks']]; candidates=variants[name,clip]
 if candidates: assert all(any(a in v for v in candidates) for a in seq),k
magic=J('assets/data/magic_attack_preview7.json')
for k,v in magic.items():assert any(a['attack_id']==v['attack_id'] for a in p['moves'][v['child']]['attacks']),k
for s in r['styles']:
 for key in ('BarImage','TextImage'):
  if s[key]:assert (R/'assets/original_ui'/f'{s[key]}.png').is_file(),s[key]
assert r['combo_min']==3 and r['combo_time']==90 and r['shock_delay']==12 and r['doubling']==10
assert r['difficulty']==[0.,.82,1.3,2.6,5.2]
ex=lambda x:2**x; checks=0
for attack in range(-60,61):
 for defense in range(-60,61):
  q=ex((attack-defense)/r['doubling']); assert math.isfinite(q) and 1/4096<=q<=4096
  assert math.isclose(ex((attack+10-defense)/r['doubling']),2*q)
  checks+=1
assert abs(ex(r['starting']['BlockDamageFactor']*r['base'])-.2)<1e-4
assert abs(ex(r['starting']['CriticalDamage']*r['base'])-1.5)<.001
attacks=[a for m in p['moves'].values() for a in m['attacks']]
print('Preview11:',len(p['moves']),'moves;',len(attacks),'attack intervals;',sum(bool(a['damage_types']) for a in attacks),'typed;',sum(a['no_critical'] for a in attacks),'no critical;',sum(a['ignores_block'] for a in attacks),'ignore block;',len(magic),'magic bindings;',checks,'numerical reference checks.')
