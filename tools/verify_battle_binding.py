#!/usr/bin/env python3
"""Verify source-to-stage data and resolved scalar math; not a Rust or whole-native execution test."""
import argparse, json, math, random, struct, hashlib
from pathlib import Path
from extract_alignment_rules import extract
from generate_battle_alignment import generate
R=Path(__file__).resolve().parents[1]
p=argparse.ArgumentParser();p.add_argument('--apk',required=True,type=Path);p.add_argument('--content',required=True,type=Path);a=p.parse_args()
source=extract(a.apk);assert source==json.loads((R/'analysis/alignment_source.json').read_text())
content=json.loads(a.content.read_text());db=generate(source,content);assert db==json.loads((R/'assets/data/battle_alignment_recovered.json').read_text())
assert len(db['stages'])==56 and len(db['excluded'])==5
source_by={(s['source'],s['id']):s for s in source['fights']}
for stage in db['stages']:
 w=source_by[stage['source'],stage['id']]['warriors'][0]
 prio=max(int(r.get('Priority',0)) for r in w['local_rules'])
 assert [(r['weight'],r['shift'],r['priority']) for r in stage['rules']]==[(float(r['Factor']),float(r['Shift']),prio) for r in w['local_rules'] if int(r.get('Priority',0))==prio]
 assert all(r['eclipse_enum']==2 for r in stage['rules'])
f=lambda x:struct.unpack('<f',struct.pack('<f',x))[0]
# Direct replay of scalar ARM instructions 0x33b9af8..0x33b9b08 / 0x33b9c08..0x33b9c18.
def arm(raw,target,weight,shift,minimum):
 return f(f(f(target*weight)+f(raw*f(1-weight)))+(-shift if minimum else shift))
def adapter(raw,target,weight,shift,minimum):
 blended=f(f(target*weight)+f(raw*f(1-weight)))
 return f(blended-shift if minimum else blended+shift)
def modified(x,m,minimum):
 if x<m['threshold'] or m['apply_to_player']!=minimum:return x
 q=f(f(m['multiplier'])**f(-x/10.));net=f(m['net_damage']);v=f(f(1-f(f(1-net)*q))/net)
 return f(10*f(math.log(v)/math.log(2)))
rng=random.Random(0x33b97b4); comparisons=0; modified_count=0
for stage in db['stages']:
 for key in ['WeaponDamage','UnarmedDamage','RangedDamage','MagicDamage']:
  for defense_key in ['BodyDefense','HeadDefense']:
   for minimum in [False,True]:
    for _ in range(32):
     attack=rng.randrange(-50,2501);defense=rng.randrange(-50,2501);offset=rng.randrange(-20,21)
     raw=f(f(attack+offset)-defense); target=f(db['targets'][key]-db['targets'][defense_key]); candidates=[]; reference=[]
     for rule in stage['rules']:
      w=f(rule['weight']);shift=f(rule['shift']);candidates.append(adapter(raw,target,w,shift,minimum));reference.append(arm(raw,target,w,shift,minimum))
     select=min if minimum else max;got=select(candidates);want=select(reference);assert got==want
     if key in db['modified']:
      m=db['modified'][key];adj=modified(got,m,minimum)
      if minimum and got>=m['threshold']:
       assert abs(2**(adj/10)-(1-0.7*1.4**(-got/10))/0.3)<2e-6;modified_count+=1
      else: assert adj==got
     comparisons+=1
# Structural checks of the actual live code wiring, not a substitute for compilation.
d=(R/'src/damage.rs').read_text();c=(R/'src/campaign.rs').read_text();lib=(R/'src/lib.rs').read_text();n=(R/'src/native_battle_context.rs').read_text()
assert 'aligned_ratio(aa,bb,source,rule,defense).unwrap_or_else' in d
assert 'crate::damage::bind_round(&mut f.actors,st)' in c
assert 'mod native_battle_context;' in lib and 'math::aggregate_native(&terms' in n
assert 'let (ca,cb)=(a.alignment?,b.alignment?)' in d
assert 'fn live_convert_uses_bound_rules_and_clone_inherits_role' in d
print(f'56 stage bindings; 5 explicit exclusions; {comparisons} stage/role/attack/defense scalar comparisons; {modified_count} ranged transformations. Source extraction and structural wiring checked. Rust not executed.')
