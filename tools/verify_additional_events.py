#!/usr/bin/env python3
"""Original APK evidence and isolated scalar checks; Rust/runtime is not executed."""
import argparse, hashlib, json, struct, random, zipfile, xml.etree.ElementTree as ET
from pathlib import Path
R=Path(__file__).resolve().parents[1]
p=argparse.ArgumentParser();p.add_argument('--apk',type=Path,required=True);p.add_argument('--magic',type=Path,required=True);a=p.parse_args()
with zipfile.ZipFile(a.apk) as z:
 xml=z.read('assets/sfml_data/mod/gamedata/perks.xml');b=z.read('lib/arm64-v8a/libil2cpp.so')
root=ET.fromstring(xml);rows=[]
for perk in root.iter('Perk'):
 for trigger in perk.findall('Trigger'):
  for action in trigger.iter('ChangeAdditionalDamageValue'):
   rows.append((perk.attrib['Name'],action.get('Value'),action.get('Frames'),[v.tag for v in trigger.find('Events')]))
assert rows==[
 ('PERK_MONK_SET_WHIRL','0.45','1',['HitPreCrit','HitPreCrit']),
 ('PERK_REVIVAL_SET_REGEN','0.175','1',['HitPreCrit','HitPreCrit']),
 ('PERK_REVIVAL_SET_REGEN','0.225','1',['HitPreCrit','HitPreCrit']),
 ('PERK_REVIVAL_SET_REGEN','0.275','1',['HitPreCrit','HitPreCrit']),
 ('PERK_GUST_SET_WIND_MAKER','0.3','1',['HitPreCrit','HitPreCrit']),
 ('PERK_MAGMA_VOLCANO_SET','0.1','1',['HitPreCrit']),
 ('PERK_KARCER_HUNGER_SET','_AdditionalHungerDamage','1',['HitPostCrit'])],rows
hunger=root.find(".//Perk[@Name='PERK_KARCER_HUNGER_SET']/Set");assert hunger.get('AdditionalHungerDamage')=='0.15'
magic=json.loads(a.magic.read_text());assert 'PERK_REVIVAL_SET_REGEN' not in magic['perks'];assert all(name in magic['perks'] for name,_,_,_ in rows if name!='PERK_REVIVAL_SET_REGEN')
e=json.loads((R/'analysis/battle_binding_native_context.json').read_text());assert hashlib.sha256(b).hexdigest()==e['il2cpp_sha256']
for k,v in e['slices'].items():
 off=int(v['va'],16)-0x4000;assert b[off:off+4*len(v['words'])]==b''.join(struct.pack('<I',int(w,16)) for w in v['words']),k
# Native scalar instructions: the addition precedes ratio, block, crit, attribute and model.
off=0x33a07ac-0x4000;words=struct.unpack_from('<8I',b,off);assert words==(0x1e2d2981,0x1e210961,0x1e210921,0x1e210941,0x1e210901,0x1e200820,0x1e2703e1,0x1e216800)
f=lambda x:struct.unpack('<f',struct.pack('<f',x))[0]
r=random.Random(0x33a07ac);n=0
for extra in [0.,.45,.175,.225,.275,.3,.1,.15]:
 for _ in range(1024):
  base=f(r.uniform(.001,.9));ratio=f(r.uniform(.1,4));block=f(r.choice([.2,1.]));crit=f(r.choice([1.,1.5]));attr=f(r.uniform(.1,3));model=f(r.uniform(.1,2));
  regs=[0.]*32;regs[12]=base;regs[13]=f(extra);regs[11]=ratio;regs[9]=block;regs[10]=crit;regs[8]=attr;regs[0]=model
  for w in words:
   d=w&31;x=(w>>5)&31;y=(w>>16)&31;op=w&0xffe0fc00
   if op==0x1e202800:regs[d]=f(regs[x]+regs[y])
   elif op==0x1e200800:regs[d]=f(regs[x]*regs[y])
   elif op==0x1e206800:regs[d]=max(regs[x],regs[y])
   elif w==0x1e2703e1:regs[1]=0.
   else:raise AssertionError(hex(w))
  v=f(base+f(extra))
  for x in [ratio,block,crit,attr,model]:v=f(v*x)
  assert regs[0]==max(0.,v)
  n+=1
s={k:(R/'src'/f'{k}.rs').read_text() for k in ['damage','enchant','mythic_extra','core','combat','special']}
assert 'base, extra_base, ratio' in s['damage'] and 'rule,plan.extra_hp' in s['damage']
assert 'plan.no_critical' in s['damage'] and 'plan.pre_unblock' in s['damage'] and 'plan.post_unblock' in s['damage']
assert 'if authored.is_none(){damage+=45.;}' in s['enchant'] and 'if !native_additional{d+=e.n("AdditionalHungerDamage"' in s['mythic_extra']
assert 'if !native_additional&&active(a,Kind::Magma)' in s['mythic_extra']
assert 's.pulse_wait=2;a.status.extra.gust_fly=true' in s['mythic_extra'] and 'p|p.gust' in s['enchant']
for k in ['core','combat','special']:assert 'last_blocked' in s[k]
print(f'7 XML actions; 4 previously connected perk definitions, 3 original Revival branches; {sum(len(v["words"]) for v in e["slices"].values())} recorded instruction words + 8 scalar words; {n} f32 scalar comparisons; structural wiring checked. Rust not executed.')
print('perks.xml SHA-256:',hashlib.sha256(xml).hexdigest())
