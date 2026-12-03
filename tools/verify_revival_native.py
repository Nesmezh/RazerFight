#!/usr/bin/env python3
"""Checks against original XML and ARM64 instruction bytes; not a Rust execution test."""
import argparse, hashlib, json, struct, random, zipfile, xml.etree.ElementTree as ET
from pathlib import Path
R=Path(__file__).resolve().parents[1]
p=argparse.ArgumentParser();p.add_argument('--apk',required=True);a=p.parse_args()
D='assets/sfml_data/mod/gamedata/'
with zipfile.ZipFile(a.apk) as z:
 b=z.read('lib/arm64-v8a/libil2cpp.so'); xml=z.read(D+'perks.xml'); settings=ET.fromstring(z.read(D+'internalSettings.xml'))
 refs={n:z.read(n).count(b'PERK_REVIVAL_SET_REGEN') for n in z.namelist() if '/gamedata/' in n and n.endswith('.xml')}
assert hashlib.sha256(b).hexdigest()=='867371a7fb9cd8dfac18a29a949f74b2cb7a1f3de421e626e65b57e689d175aa'
refs={n:v for n,v in refs.items() if v}; assert refs=={D+'perks.xml':1,D+'animations/moves.xml':4,D+'credits/moves.xml':4},refs
perk=ET.fromstring(xml).find(".//Perk[@Name='PERK_REVIVAL_SET_REGEN']")
data=json.loads((R/'assets/data/revival_recovered.json').read_text())
assert ET.tostring(perk)==ET.tostring(ET.fromstring(data['source_perk_xml'])) or ET.tostring(perk).strip()==ET.tostring(ET.fromstring(data['source_perk_xml'])).strip()
assert perk.find('Set').attrib==data['params']; assert perk.get('ItemSet')==data['item_set']=='MONK_SET'
assert [float(i.get('Value')) for i in perk.iter('ChangeAdditionalDamageValue')]==data['additional_damage']
assert int(perk.find('.//EveryFrame').get('Step'))==data['pulse_frames']==10
assert float(settings.find('.//Regeneration').get('Base'))==data['regen_base']
assert float(settings.find('.//ResistanceDoublingRange').get('Value'))==500
slices={0x316fe24:'910103e8 1e2e1000 97a885c7 b94053e8 3dc013e0 91057269 52a7f00a b90073e8 3d801be0 b9001128 3d800120 910083e8 1e2703e0 aa1f03e0 b901ae6a',0x3027f88:'7100083f 540000a0 7100043f 54000061 9101e008 14000002 91020008 f9400100 d65f03c0',0x30260e8:'1e2e1000 1e2e1001 2a1f03e1 2a1f03e2 aa0003f4 9400003e aa1303e0 f8078c14 aa1403e1 97a93c81 f9400360 97a93d39 1e2e1000 1e2e1001 2a1f03e1 2a1f03e2 aa0003f4 94000032 aa1303e0 f8080c14',0x316f5d8:'f94002c2 aa1303e0 2a1503e1 97d3d01b f94002e1 aa1f03e2 97ee7953 370000c0 b9401a68 110006b5 6b0802bf 54fffeab 14000003 bd41ae80 1e280808',0x31ccb00:'4b1603a8 4ea01c0b 1e220100 1e2a1800 943149a8 4ea01c0a 1e220340 1e2b1800 943149a4 1e200929 1e2a0908 17ffffbe',0x31ccb40:'aa1303e0 4ea91d20 aa1f03e1 9407365b b40001f4 aa1403e0 4ea81d00 aa1f03e1 94073656',0x33a0828:'979fc37a 1e200908 910bd2a8 bd008be8 b9401109'}
for addr,ws in slices.items():
 expected=tuple(int(w,16) for w in ws.split()); assert struct.unpack_from('<%dI'%len(expected),b,addr-0x4000)==expected,hex(addr)
f=lambda x:struct.unpack('<f',struct.pack('<f',x))[0]
r=random.Random(310)
# Isolated f32 arithmetic model; compare independently rounded operands, not an emulator.
for _ in range(4096):
 pairs=[(r.randrange(0,2001),r.randrange(0,2001)) for _ in range(4)]
 first=second=1.; left=right=1.
 for current,required in pairs:
  if current<required:
   delta=f(current-required);first=f(first*f(2**f(delta/500)));second=f(second*f(2**f(-delta/500)))
   left=f(left*f(2**f((current-required)/500)));right=f(right*f(2**f((required-current)/500)))
 assert (first,second)==(left,right)
 assert abs(first*second-1)<1e-6
s=(R/'src/enchant.rs').read_text();d=(R/'src/damage.rs').read_text();v=(R/'src/vfx.rs').read_text()
assert 'revival_post_hit(a,base_damage,source,blocked)' in s and 'let heal=revival_tick(a)' in s and 'revival_additional_hp(a.status.mythic.revival.step)' in s
assert 'model_factor:aa.native_hit.model' in d and 'role_factor:aa.native_hit.role, actor_factor:aa.native_hit.actor' in d
assert 'effect_heal_loop' in v and 'a.status.mythic.revival.step>0' in v
print(f'Revival XML + {sum(len(w.split()) for w in slices.values())} native words; 4096 isolated f32 resistance comparisons; structural wiring checked. Rust not executed.')
