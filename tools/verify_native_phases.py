#!/usr/bin/env python3
"""Validate original control-flow witnesses and authored perk phases; not an ARM emulator."""
import argparse, hashlib, struct, zipfile, xml.etree.ElementTree as ET
from pathlib import Path
R=Path(__file__).resolve().parents[1]
p=argparse.ArgumentParser();p.add_argument('--apk',required=True);a=p.parse_args()
with zipfile.ZipFile(a.apk) as z:
 b=z.read('lib/arm64-v8a/libil2cpp.so'); root=ET.fromstring(z.read('assets/sfml_data/mod/gamedata/perks.xml'))
assert hashlib.sha256(b).hexdigest()=='867371a7fb9cd8dfac18a29a949f74b2cb7a1f3de421e626e65b57e689d175aa'
def word(va):return struct.unpack_from('<I',b,va-0x4000)[0]
def branch(va,expected,link=True):
 w=word(va);assert w>>26==(0b100101 if link else 0b000101);d=w&0x3ffffff;d-=0x4000000 if d&0x2000000 else 0;assert va+d*4==expected
for va,t in [(0x339c4d0,0x34f5e64),(0x339c590,0x34e4bd4),(0x339c5cc,0x33a03a4),(0x339c7c8,0x34f3e38),(0x34f3f58,0x34e4bf8),(0x339c81c,0x339fe98),(0x339c844,0x33ca368)]:branch(va,t)
branch(0x339c814,0x33a0d5c,False)
# The two flags are inspected after PreCrit; the critical flag is stored before PostCrit.
slices={0x339c4dc:'3941aae8 35000068 394292a8 34001988 2a1f03e8 3901aee8',0x339c5a4:'3941af37 3941ab38 aa1f03e1 94039153 aa0003e5 aa1403e0 aa1503e1 2a1803e2 2a1703e3 aa1603e4 94000f76 bd005320',0x34f3f38:'39429288 f9407035 34000068 b4005255 3901aebf 528000e3 aa1303e0 aa1503e2 97ffc328',0x342da7c:'39404288 35000348 39404688 35000308 3900429b bd407a60 910083e8 aa1f03e0 979d8eab 3dc00be0 b94033e8 3d8013e0 b90053e8 b9002688 3c814280 3900469b bd407e60 910023e8 aa1f03e0 979d8ea0 3cc083e0 b9401be8 3d800be0 b90033e8 b9003a88 3c828280',0x342df78:'39404288 35000068 39404688 34fffc28 3900429f 910083e8 1e2e1000 aa1f03e0 979d8d6c 3dc00be0 b94033e8 3d8013e0 b90053e8 b9002688 3c814280 3900469f 910023e8 1e2e1000 aa1f03e0 979d8d61 3cc083e0 b9401be8 3d800be0 b90033e8 b9003a88 3c828280'}
for addr,ws in slices.items():
 for i,w in enumerate(ws.split()):assert word(addr+i*4)==int(w,16),hex(addr+i*4)
for name in ['HEAD','BODY']:
 t=root.find(f".//Perk[@Name='PERK_ITEM_SPECIAL_DAMAGE_ABSORPTION_{name}']/Trigger")
 assert t.find('Events/HitPreCrit') is not None and t.find('Actions/ModAttributes').get('DamageFactor')=='-100000'
t=root.find(".//Perk[@Name='PERK_ITEM_SPECIAL_PRECISION']/Trigger")
assert t.find('Events/HitPostCrit').get('Critical')=='0' and t.find('Actions/SetHit').get('Critical')=='1'
assert t.find('Actions/ModAttributes').get('DamageFactor')=='_DamageFactor'
d=(R/'src/damage.rs').read_text();e=(R/'src/enchant.rs').read_text();c=(R/'src/core.rs').read_text();h=(R/'src/boss191.rs').read_text()
phases=['additional_precrit','absorption_precrit','forced_critical.unwrap_or_else','additional_postcrit','precision_postcrit','convert_with_extra','confirmed_body_hit']
body=d[d.index('fn resolve_phases('):d.index('pub fn clear_charge_fraction')]
assert [body.index(i) for i in phases]==sorted(body.index(i) for i in phases)
assert 'damage::critical(' not in c and 'damage::critical(' not in h
for name in ['combat','special']:assert 'damage::resolve_contact(' in (R/'src'/f'{name}.rs').read_text()
assert 'saturating_sub(100000)' in e and 'saturating_add(attribute_shift)' in d
assert 'plan.native_phases' in body and '!plan.is_some_and(|p|p.native_phases)&&e.kind==Absorb' in e
print(f'Original ARM64: {sum(len(w.split()) for w in slices.values())} instruction words + 8 direct branches; original absorption/precision triggers; static phase routing verified. Rust not executed.')
