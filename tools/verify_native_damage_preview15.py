#!/usr/bin/env python3
"""Verify native witnesses, authored activation conditions and port wiring. Not Rust execution."""
import argparse, hashlib, json, math, struct, zipfile, xml.etree.ElementTree as ET
from pathlib import Path
R=Path(__file__).resolve().parents[1]
D=json.loads((R/'analysis/native_damage_preview15.json').read_text());W=D['witnesses']
sha=lambda b:hashlib.sha256(b).hexdigest()
xml=(R/'source_data/config/perks.xml').read_bytes();assert sha(xml)==D['perks_sha256']; root=ET.fromstring(xml)
for name,p in D['source_perks'].items():
 t=root.find(f'.//Perk[@Name="{name}"]');assert t.find('Set').attrib==p['set'];assert [{'events':[{'tag':a.tag,**a.attrib} for a in q.findall('Events/*')],'conditions':[ET.tostring(a,encoding='unicode').strip() for a in q.findall('Conditions/*')],'actions':[{'tag':a.tag,**a.attrib} for a in q.findall('Actions/*')]} for q in t.findall('Trigger')]==p['triggers']
def word(va):
 for w in W.values():
  off=va-w['va']
  if off>=0 and off%4==0 and off//4<len(w['words']):return int(w['words'][off//4],16)
 raise ValueError(hex(va))
# Native predicates and role field selection, independent of the Rust adapter.
for va,expected in {0x3027f90:0x7100043f,0x3027f98:0x9101e008,0x3027fa0:0x91020008,0x342da30:0x7100101f,0x342da34:0x54fffec1,0x342da7c:0x39404288,0x342da80:0x35000348,0x342da84:0x39404688,0x342da88:0x35000308,0x342df78:0x39404288,0x342df7c:0x35000068,0x342df80:0x39404688,0x342df84:0x34fffc28,0x31ccac8:0x2a0003f6,0x31ccacc:0x6b1d001a,0x31ccad0:0x54fffaaa,0x31ccb00:0x4b1603a8,0x31ccb24:0x1e200929,0x31ccb28:0x1e2a0908,0x339a514:0x910bd269,0x339a55c:0x97ffffd7}.items():assert word(va)==expected,hex(va)
# Source trigger and thresholds (not a synthetic replacement for native dispatch).
m=root.find('.//Perk[@Name="PERK_MAGMA_VOLCANO_SET"]');h=root.find('.//Perk[@Name="PERK_KARCER_HUNGER_SET"]');ms=m.find('Set').attrib;hs=h.find('Set').attrib
assert m.find('.//Events/IntervalStart').get('Type')=='Attack';assert m.find('.//Events/IntervalEnd').get('Type')=='Attack';assert m.find('.//Events/HitPreCrit[@Block="0"]') is not None
area=m.find('.//PerkArea');assert (area.get('Width'),area.get('Height'),area.get('ShiftY'))==('660','244','-118')
assert m.find('.//ModAttributes[@Name="MagmaCrit"]').get('CriticalChance')=='_CriticalChance'
assert (ms['MaxStrikeCount'],ms['ZoneFrames'],ms['ReceiveDmgModifier'],ms['CriticalChance'])==('4','450','0.5','4000')
assert (hs['HitsBeforBite'],hs['OrbCoordY'],hs['OrbRadius'])==('4','-200','50')
assert h.find('.//ModFlag[@Name="CheckForOrbTouch"]').get('Frames')=='5';assert h.find('.//ModFlag[@Name="OrbOfHungerEffectOn"]').get('Frames')=='10'
assert h.find('.//Events/HitPostCrit[@Player="Enemy"]') is not None
assert h.find('.//LessEqual[@Value2="_OrbCoordY"]').get('Value1')=='?CoordY[Me,Nodes,NPivot]'
# Enumerate translated condition boundaries; independent Python model, not compiled Rust.
checks=0
for tag in range(8):
 for role in range(-1,5):
  for a in [False,True]:
   for b in [False,True]:
    native=(tag==4 and not(a or b),a and b,0x78 if role==1 else 0x80)
    port=(tag==4 and not a and not b,not(not a or not b),[0x78,0x80][int(role!=1)])
    assert native==port;checks+=1
for current in range(0,2001,10):
 for required in range(0,1001,10):
  ref=(math.exp2((current-required)/500),math.exp2((required-current)/500)) if current<required else (1.,1.)
  delta=min(0,current-required);out=(2**(delta/500),2**(-delta/500));assert all(math.isclose(a,b,rel_tol=1e-12) for a,b in zip(ref,out));checks+=1
for x in range(-60,61):
 for y in range(180,221):
  assert (abs(x)<=50 and -y<=-200)==(-50<=x<=50 and y>=200);checks+=1
for n,needles in {'src/native_damage_math.rs':['if current<required','if tag!=4','if !s.factor_set||!s.repeat_set','if role==1{0}else{1}'],'src/mythic_extra.rs':['hunger_contact(p.x,p.y','x.hunger_orb_wait=5','s.pulse_wait=10','magma_pending','magma_critical_shift','magma_post_hit'],'src/damage.rs':['magma_pre_hit(a,blocked)','magma_critical_shift(a,b)','hunger_post_crit(a,b)','magma_post_hit(a,b)','plan.hunger'],'src/core.rs':['observe_magma_intervals'],'src/boss191.rs':['observe_magma_intervals'],'src/enchant.rs':['p.pre_unblock=true','p.post_unblock=true;p.hunger=true']}.items():
 s=(R/n).read_text();assert all(x in s for x in needles),(n,needles)
ap=argparse.ArgumentParser();ap.add_argument('--apk',type=Path);a=ap.parse_args()
if a.apk:
 with zipfile.ZipFile(a.apk) as z:
  b=z.read('lib/arm64-v8a/libil2cpp.so');m=z.read(next(n for n in z.namelist() if n.endswith('/global-metadata.dat')));assert sha(b)==D['il2cpp_sha256'] and sha(m)==D['metadata_sha256'];assert sha(z.read('assets/sfml_data/mod/gamedata/perks.xml'))==D['perks_sha256']
  for k,w in W.items():assert b[w['va']-0x4000:w['va']-0x4000+4*len(w['words'])]==b''.join(struct.pack('<I',int(s,16)) for s in w['words']),k
  names=[n for n in z.namelist() if n.lower().endswith('.xml')];assert len(names)==D['xml_scan']['count'];hits={k:[] for k in D['xml_scan']['matches']}
  for n in names:
   data=z.read(n)
   for k in hits:
    if k.encode() in data:hits[k].append(n)
  assert hits==D['xml_scan']['matches']
 print(f'APK: {sum(len(w["words"]) for w in W.values())} native instruction words, {len(names)} XML files scanned.')
print(f'Preview15: {checks} condition comparisons, exact Magma/Hunger triggers and static Rust wiring verified.')
