#!/usr/bin/env python3
"""Bind SlowModel magic-hit gates to the source attack animation rather than
the damage attribute. Recover the native name/template and PerkStart kernels.
Retain existing handling for hits whose child movement is not source-proven."""
import os,json,hashlib,struct,zipfile,collections,xml.etree.ElementTree as ET
from pathlib import Path
R=Path(os.environ.get("PROJECT_DIR",".")).resolve()
D=R/"assets/data"
SHA="989303f321fc6abfc8dc4e7a15fb348b5038adc2a042b93aa7f7d36de98ed4d9"
p=Path(os.environ["RF_ORIGINAL_APK"])
if p.is_dir():
 apks=list(p.glob("*.apk"));assert len(apks)==1;p=apks[0]
with zipfile.ZipFile(p) as z:
 elf=z.read("lib/arm64-v8a/libil2cpp.so")
 moves=z.read("assets/sfml_data/mod/gamedata/animations/moves.xml")
 perks=z.read("assets/sfml_data/mod/gamedata/perks.xml")
assert hashlib.sha256(elf).hexdigest()==SHA
ph=struct.unpack_from("<Q",elf,32)[0];es,ct=struct.unpack_from("<HH",elf,54)
def read(a,n):
 for i in range(ct):
  k,fl,o,v,_,fs,_,_=struct.unpack_from("<IIQQQQQQ",elf,ph+i*es)
  if k==1 and fl&1 and v<=a and a+n<=v+fs:return elf[o+a-v:o+a-v+n]
 raise ValueError(hex(a))
regions=[
 (0x2fadad8,0x524,"c85b8859a1f641080b95c1c83fdf7677bd49e413898a8a25caa74843e5d8be86"),
 (0x33f2be0,0x44,"18c3e3ea2a239fea80dc82eadb36f87aae53908c183364dc9876274521979453"),
 (0x33f23d4,0xa4,"1717bdf009950bc475018bb6076e1b15dabf391fa64d887de3b0abc7692c05a0"),
 (0x3357d64,0xe4,"7e73589ce3f63e1181a7d243cac90026feb4b8e2096dec45a2cc8f0abaa3b353"),
 (0x3357e48,0x40,"63bbc930ad9161bc03cb73e41eccb4df6dddae088b24716bf9be21d6a42d6973"),
 (0x3458ea4,0x94,"cc907ff411cf0437e0dedf0936c7f03d2f7f5c3e92bd452a2223e3134d4d4fda"),
 (0x345626c,0x120,"d627116ec47e52e796e38c68c1c108eba82d820521c5975b4d81eedf28d9c47c"),
 (0x3458f38,0xb4,"aa698febd1d3af9a8ae5c81d74eca738a3fa482de26f52b5de721540c0587be2"),
 (0x339785c,0x24,"ae1cb1e4751ea6b469e39ee658b9bdc5a620c53e07f2e9909b5f94a15c49010b"),
]
for a,n,h in regions:assert hashlib.sha256(read(a,n)).hexdigest()==h,hex(a)
# Verify actual calls and the name/type dictionary pointer rather than
# identifying a condition solely by its XML name.
def branch(a,target,link=True):
 w=struct.unpack("<I",read(a,4))[0];assert w>>26==(0x25 if link else 5)
 imm=w&0x3ffffff
 if imm&0x2000000:imm-=0x4000000
 assert a+4*imm==target
branch(0x2fadee4,0x33f2be0)
branch(0x33f2c20,0x33f23d4,False)
branch(0x3357db0,0x339785c)
branch(0x3357e40,0x3458ea4,False)
assert struct.unpack("<I",read(0x3357e60,4))[0]==0x52800201
del elf
root=ET.fromstring(moves)
templates=collections.defaultdict(set)
for e in root.find("Moves"):
 name=e.get("Name")
 if name:
  tags=tuple(sorted(set(t for t in e.get("Template","").split("|") if t)))
  templates[name].add(tags)
# Native name equality, then string membership in the template list.
# A conflicting variant is not classified from its name alone.
categories={}
for name,variants in templates.items():
 vals={name=="MagicMissile" or "MagicMissile" in v for v in variants}
 if len(vals)==1:categories[name]=vals.pop()
assert categories["FireballStart"] and categories["FireballMiddle"]
assert not categories["MagicArcaneMartialArtMagicKickHitBox"]
assert categories["ButcherEarthquakeStart"]
pr=ET.fromstring(perks)
for name in ("PERK_ITU_PURPLE_CUT","PERK_TIME_SHIFT_SET_TIME_SHIFTER"):
 perk=pr.find(".//Perk[@Name='"+name+"']")
 t=next(t for t in perk.findall("Trigger") if t.find("Actions/SlowModel") is not None)
 assert t.find("Events/HitPreCrit").attrib=={"Player":"Enemy","Animation":"MagicMissile"}
 assert t.find("Conditions/PerkStart") is not None
 assert t.find("Actions/SlowModel").get("Speed")=="5"
 flags=t.findall("Actions/ModFlag")
 assert [(f.get("Name"),f.get("Player","Me"),f.get("Frames")) for f in flags]==[
  ("TimeShiftSFX","Me","1"),("PhysicalFallBlock","Enemy","_SlowFrames"),
  ("ThrowFallBlock","Enemy","_SlowFrames"),("FallBlock","Enemy","_SlowFrames"),
  ("ThrowBlock","Me","_SlowFrames"),("ThrowBlock","Enemy","_SlowFrames")]
(D/"original_magic_missile_membership.json").write_text(json.dumps(categories,separators=(",",":")),encoding="utf-8")
def rep(s,a,b):
 n=s.count(a)
 if n!=1:raise RuntimeError(f"Expected one anchor, found {n}: {a[:140]!r}")
 return s.replace(a,b,1)
def edit(path,fn):
 p=R/path;s=p.read_text(encoding="utf-8");v=fn(s);assert v!=s,path;p.write_text(v,encoding="utf-8")
(R/"src/original_slow_hit.rs").write_text(r'''//! Original IADCIOMJMEI::OPEEIDHHFIA: compare move name, then
//! template names. Source hit identity is carried from the actual attack
//! record selected by the projectile contact path, not the current caster.
use std::{collections::BTreeMap,sync::OnceLock};
use crate::{core::Actor,enchant::Source};
pub(crate) fn magic_missile(animation:Option<&str>)->Option<bool>{
 static DB:OnceLock<BTreeMap<String,bool>>=OnceLock::new();
 DB.get_or_init(||serde_json::from_str(include_str!("../assets/data/original_magic_missile_membership.json")).expect("source animation categories")).get(animation?).copied()
}
/// FMDPGKFIICK::HGMAFEPKKGB: the count gate is used only when both
/// the model flag and the runtime KEOOAFHAEHO type check are true.
/// LCMMHPGEJPF::FHFPOGFDINM returns count > 0. No decrement here.
pub(crate) fn perk_start(model_flag:bool,restricted_type:bool,count:i32)->bool{
 !model_flag||!restricted_type||count>0
}
/// Returns true when the source animation classification is authoritative.
/// Ordinary offline fighters have no restricted native character type.
/// The unresolved legacy hit path is preserved only for unknown identities.
pub(crate) fn precrit(a:&mut Actor,b:&mut Actor,source:Source,animation:Option<&str>,seed:&mut u64)->bool{
 if source!=Source::Magic{return false}
 let Some(missile)=magic_missile(animation)else{return false};
 if missile&&perk_start(false,false,0){
  crate::boss::activate_itu_slow(a,b,seed);
  crate::mythic_extra::activate_time_shift(a,b);
 }
 true
}
#[cfg(test)]mod tests{
 use super::*;
 #[test]fn exact_source_magic_categories_and_perk_start(){
  assert_eq!(magic_missile(Some("FireballStart")),Some(true));
  assert_eq!(magic_missile(Some("MagicArcaneMartialArtMagicKickHitBox")),Some(false));
  assert_eq!(magic_missile(Some("ButcherEarthquakeStart")),Some(true));
  assert_eq!(magic_missile(Some("no-such-source")),None);
  assert!(perk_start(false,true,0));assert!(perk_start(true,false,0));
  assert!(!perk_start(true,true,0));assert!(perk_start(true,true,1));
 }
 #[test]fn actual_contact_provenance_gates_itu_before_critical_processing(){
  use crate::{core::Fight,enchant};
  let mut f=Fight::default();let [a,b]=&mut f.actors;
  a.enchants.clear();b.enchants.clear();
  a.enchants.push(enchant::compile(&enchant::Ref{id:"PERK_ITU_PURPLE_CUT".into(),params:Default::default()}).unwrap());
  enchant::init_round(a);enchant::init_round(b);
  let _=crate::damage::resolve_contact_animation(a,b,1.,Source::Magic,false,false,false,None,false,Some("MagicArcaneMartialArtMagicKickHitBox"),&mut f.rng);
  assert_eq!(b.status.slow,0);
  let _=crate::damage::resolve_contact_animation(a,b,1.,Source::Magic,true,false,false,None,false,Some("FireballStart"),&mut f.rng);
  assert_eq!(b.status.slow,240);assert_eq!(b.status.native_clock.multiplier(),5);
 }
}
''',encoding="utf-8")
edit("src/lib.rs",lambda s:rep(s,"mod original_freeze_slow;","mod original_freeze_slow;\nmod original_slow_hit;"))
def boss(s):
 # Reuse the already migrated guards and application body, but ensure
 # original HitPreCrit provenance can bypass the legacy generic-Magic hook.
 line=next(l for l in s.splitlines() if 'if src==Source::Magic&&b.status.slow==0' in l)
 assert 'b.status.native_clock.start_itu_for(t);' in line and 'titan_flag(a,b)' in line
 body=line.strip().replace("if src==Source::Magic&&","if ",1)
 s=rep(s,line," if src==Source::Magic&&!slow_precrit_handled{activate_itu_slow(a,b,seed);}")
 s=rep(s,"pub fn before(a:&mut Actor,b:&mut Actor,mut d:f32,src:Source,blocked:bool,seed:&mut u64)->f32{",
 "pub(crate) fn activate_itu_slow(a:&mut Actor,b:&mut Actor,seed:&mut u64){\n "+body+"\n}\npub fn before(a:&mut Actor,b:&mut Actor,mut d:f32,src:Source,blocked:bool,seed:&mut u64)->f32{before_with_slow(a,b,d,src,blocked,false,seed)}\npub(crate) fn before_with_slow(a:&mut Actor,b:&mut Actor,mut d:f32,src:Source,blocked:bool,slow_precrit_handled:bool,seed:&mut u64)->f32{")
 return s
edit("src/boss.rs",boss)
def mythic(s):
 start=' if src==Source::Magic{if let Some(e)=active(a,Kind::TimeShift).cloned(){'
 line=next(l for l in s.splitlines() if l.startswith(start))
 assert line.endswith("}}") and 'start_time_shift_for' in line
 # Existing cooldown and global guards are retained. The immutable
 # global registry lookup precedes the mutable per-perk state borrow.
 s=rep(s,line," if src==Source::Magic{if !slow_precrit_handled{activate_time_shift(a,b);}")
 helper=r'''
pub(crate) fn activate_time_shift(a:&mut Actor,b:&mut Actor){
 let Some(e)=active(a,Kind::TimeShift).cloned()else{return};
 if a.status.extra.time.cooldown!=0||b.status.slow!=0||
 b.status.native_clock.local_mod_exists("IsSlowedDown")||
 active(b,Kind::Titan).is_some()||crate::original_mod_namespace::titan_flag(a,b)||
 crate::boss::has(b,"PERK_TITAN"){return}
 let t=frames(&e,"SlowFrames",crate::original_animation_clock_live::TIME_SHIFT_FRAMES as f32);
 b.status.slow=t;b.status.native_clock.start_time_shift_for(t);
 // The three source fall flags and two ThrowBlock flags currently
 // project onto the port's existing coarse fall/throw gates.
 b.status.boss.no_fall=b.status.boss.no_fall.max(t);
 b.status.boss.no_throw=b.status.boss.no_throw.max(t);
 a.status.boss.no_throw=a.status.boss.no_throw.max(t);
 let s=&mut a.status.extra.time;s.stacks=0;
 s.cooldown=t.saturating_add(frames(&e,"CDFrames",360.));
}
'''
 s=rep(s,"pub fn after(a:&mut Actor,b:&mut Actor,actual:f32,src:Source,blocked:bool,seed:&mut u64,legs:bool,native_phases:bool){",
 helper+"pub fn after(a:&mut Actor,b:&mut Actor,actual:f32,src:Source,blocked:bool,seed:&mut u64,legs:bool,native_phases:bool){after_with_slow(a,b,actual,src,blocked,seed,legs,native_phases,false)}\npub(crate) fn after_with_slow(a:&mut Actor,b:&mut Actor,actual:f32,src:Source,blocked:bool,seed:&mut u64,legs:bool,native_phases:bool,slow_precrit_handled:bool){")
 return s
edit("src/mythic_extra.rs",mythic)
def enchant(s):
 s=rep(s,"pub native_phases:bool}","pub native_phases:bool,pub slow_precrit_handled:bool}")
 s=rep(s,"damage=crate::boss::before(a,b,damage,source,blocked,seed);",
 "damage=crate::boss::before_with_slow(a,b,damage,source,blocked,plan.is_some_and(|p|p.slow_precrit_handled),seed);")
 return rep(s,"crate::mythic_extra::after(a,b,actual,source,blocked,seed,legs,plan.is_some_and(|p|p.native_phases));",
 "crate::mythic_extra::after_with_slow(a,b,actual,source,blocked,seed,legs,plan.is_some_and(|p|p.native_phases),plan.is_some_and(|p|p.slow_precrit_handled));")
edit("src/enchant.rs",enchant)
def damage(s):
 s=rep(s,"resolve_phases(a,b,base,source,blocked,head,Some(critical),legs,rule,allow_critical,seed)",
 "resolve_phases(a,b,base,source,blocked,head,Some(critical),legs,rule,allow_critical,None,seed)")
 s=rep(s,"resolve_phases(a,b,base,source,blocked,head,None,legs,rule,allow_critical,seed)\n}",
 "resolve_contact_animation(a,b,base,source,blocked,head,legs,rule,allow_critical,None,seed)\n}\npub(crate) fn resolve_contact_animation(a:&mut Actor,b:&mut Actor,base:f32,source:Source,blocked:bool,head:bool,legs:bool,rule:Option<&crate::physics::Attack>,allow_critical:bool,source_animation:Option<&str>,seed:&mut u64)->f32{\n resolve_phases(a,b,base,source,blocked,head,None,legs,rule,allow_critical,source_animation,seed)\n}")
 s=rep(s,"fn resolve_phases(a:&mut Actor,b:&mut Actor,base:f32,source:Source,blocked:bool,head:bool,forced_critical:Option<bool>,legs:bool,rule:Option<&crate::physics::Attack>,allow_critical:bool,seed:&mut u64)->f32{",
 "fn resolve_phases(a:&mut Actor,b:&mut Actor,base:f32,source:Source,blocked:bool,head:bool,forced_critical:Option<bool>,legs:bool,rule:Option<&crate::physics::Attack>,allow_critical:bool,source_animation:Option<&str>,seed:&mut u64)->f32{")
 return rep(s,"let mut plan=crate::enchant::additional_precrit(a,b,source,blocked);",
 "let slow_precrit_handled=crate::original_slow_hit::precrit(a,b,source,source_animation,seed);\n let mut plan=crate::enchant::additional_precrit(a,b,source,blocked);\n plan.slow_precrit_handled=slow_precrit_handled;")
edit("src/damage.rs",damage)
def special(s):
 s=rep(s,"pub struct ShotHit{pub(crate) visual_strike:bool,","pub struct ShotHit{pub(crate) visual_strike:bool,source_animation:Option<&'static str>,")
 s=rep(s,"hits.push(ShotHit{visual_strike,owner:s.owner,",
 r'''let source_animation=if let Some((stage,_))=phase.filter(|(p,_)|crate::combat_fidelity::attack(p).is_some()){
   Some(stage.movement.as_str())
  }else if s.magic{
   crate::magic_casts::attack(&s.subtype).filter(|r|crate::physics::named_attack(&r.child,&r.attack_id).is_some()).map(|r|r.child.as_str())
  }else{None};
  hits.push(ShotHit{visual_strike,source_animation,owner:s.owner,''')
 s=rep(s,"let actual=crate::damage::resolve_contact(attacker,victim,h.damage,",
 "let actual=crate::damage::resolve_contact_animation(attacker,victim,h.damage,")
 return rep(s,"block,h.head,false,authored,h.allow_critical,seed);",
 "block,h.head,false,authored,h.allow_critical,h.source_animation,seed);")
edit("src/special.rs",special)
report={"native_sha256":SHA,"source_moves_sha256":hashlib.sha256(moves).hexdigest(),"source_perks_sha256":hashlib.sha256(perks).hexdigest(),
 "regions":[{"address":hex(a),"length":n,"sha256":h} for a,n,h in regions],
 "unique_category_records":len(categories),"magic_missile_records":sum(categories.values()),
 "ambiguous_category_names":sorted(set(templates)-set(categories)),
 "live_scope":"Source-identified projectile attack record -> exact move/template category -> HitPreCrit for TimeShift/Itu; no duplicate legacy trigger; authored TimeShift fall/throw flags projected to existing gates",
 "perk_start":"Verified condition 16: unrestricted returns true; flagged KEOOAFHAEHO uses global count > 0. No restricted model asserted in current offline runtime.",
 "limitations":["Unidentified projectile records and direct legacy hit callers retain previous behavior","Existing per-perk coarse guard, RNG and two-fighter payload adapters remain; restricted PerkStart count producers and native full event order not ported","The source flag projection is not a full independently scoped ModFlag registry","Other SlowModel abilities, special animation clocks and on-device parity still incomplete"]}
(R/"analysis/native_slow_hit_report.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
print("Original SlowModel hit gates:",len(categories),"source animation categories,",sum(categories.values()),"MagicMissile; real contact provenance and PerkStart predicate")
