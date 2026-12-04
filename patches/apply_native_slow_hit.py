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
 (0x32c3468,0x210,"eb90aea79c082efb8086f132f7d48a03d4bad8adea61f9fe2310ba22b2753d6f"),
 (0x32c3298,0x18c,"943b230f1202a346d1dddd46c3df1ab654b63a8ec28e52afd06359fb00ebaeba"),
 (0x1d1b24c,0x140,"0d991ec28f824661f379c29c25c62ad86db491e53cfa25153cb3afcbfc8cb629"),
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
# The action constructor defaults IsRulePerk to false, maps true to mode 1
# and false to mode 2. Finishing sends integer 1 in the stored mode.
assert struct.unpack("<I",read(0x32c3538,4))[0]==0x2a1f03e1
assert struct.unpack("<I",read(0x32c3558,4))[0]==0x1a881508
assert struct.unpack("<I",read(0x32c32f8,4))[0]==0x52800020
assert struct.unpack("<I",read(0x1d1b36c,4))[0]==0x1e380008
branch(0x32c340c,0x33a6ee0,False)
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

# Compile all authored SlowModel requests into a typed source command table.
# Only the three previously bound producers are connected to battle events.
# Other rows are exercised at the command/selector boundary, not activated.
commands=[]
for perk in pr.iter("Perk"):
 for trigger_index,t in enumerate(perk.findall("Trigger")):
  for ordinal,a in enumerate(t.iter("SlowModel")):
   speed=a.get("Speed");rule=a.get("IsRulePerk","false")
   assert speed is not None and rule in ("true","false"),(perk.get("Name"),a.attrib)
   if speed.startswith("_"):
    assert speed=="_Speed",a.attrib
    rust_speed="CommandSpeed::Parameter"
   else:
    value=float(speed)
    assert value in (1.7,2.,3.2,5.,7.,10.,500.),a.attrib
    rust_speed="CommandSpeed::Literal("+repr(value)+"_f32)"
   commands.append({"perk":perk.get("Name"),"trigger":trigger_index,"ordinal":ordinal,
    "name":a.get("Name"),"player":a.get("Player","Me"),"frames":a.get("Frames"),
    "speed":speed,"rule":rule=="true","rust_speed":rust_speed})
assert len(commands)==12 and len({c["perk"] for c in commands})==9
assert sum(c["rule"] for c in commands)==1
assert sum(c["speed"]=="1.7" for c in commands)==3
assert sum(c["speed"]=="3.2" for c in commands)==1
def command_index(name):
 found=[i for i,c in enumerate(commands) if c["perk"]==name]
 assert len(found)==1,name
 return found[0]
indices={k:command_index(n) for k,n in [
 ("TimeShift","PERK_TIME_SHIFT_SET_TIME_SHIFTER"),("Itu","PERK_ITU_PURPLE_CUT"),
 ("Freeze","PERK_FREEZ_SLOW_ABILITY")]}
rows=[]
for c in commands:
 rows.append(" SourceCommand{perk:"+json.dumps(c["perk"])+",trigger:"+str(c["trigger"])+
  ",ordinal:"+str(c["ordinal"])+",speed:"+c["rust_speed"]+",rule:"+str(c["rule"]).lower()+"},")
table="\n".join(rows)
matches=",".join("SlowSource::"+k+"=>"+str(v) for k,v in indices.items())
def command_clock(s):
 s=rep(s,"self.request_evaluated(TIME_SHIFT_SPEED as f32,false,false);",
  "let _=source_command(SlowSource::TimeShift).apply(self,None);")
 s=rep(s,"self.request_evaluated(ITU_SPEED,false,false);",
  "let _=source_command(SlowSource::Itu).apply(self,None);")
 s=rep(s,"self.request_evaluated(speed,false,false);true",
  "let _=source_command(SlowSource::Freeze).apply(self,Some(speed));true")
 s=rep(s,"if self.source.take().is_some(){\n   self.request_evaluated(1.,false,false);",
  "if let Some(source)=self.source.take(){\n   let _=source_command(source).finish(self);")
 return s+r'''
/// LDMFLFEBAAH action constructor 0x32c3468 and execution 0x32c3298:
/// apply evaluated integer in its XML-selected mode; finishing always
/// requests 1 in that same mode. Source parameter resolution is supplied
/// by the actual perk instance; unsupported event producers stay disabled.
#[derive(Clone,Copy,Debug)]
enum CommandSpeed{Literal(f32),Parameter}
#[derive(Clone,Copy,Debug)]
struct SourceCommand{perk:&'static str,trigger:usize,ordinal:usize,speed:CommandSpeed,rule:bool}
impl SourceCommand{
 fn apply(self,effects:&mut Effects,parameter:Option<f32>)->Option<(ClockMode,u32)>{
  let speed=match self.speed{CommandSpeed::Literal(v)=>v,CommandSpeed::Parameter=>parameter?};
  effects.request_evaluated(speed,self.rule,false)
 }
 fn finish(self,effects:&mut Effects)->Option<(ClockMode,u32)>{
  effects.request_evaluated(1.,self.rule,false)
 }
}
const SOURCE_COMMANDS:[SourceCommand;12]=[
'''+table+r'''
];
fn source_command(source:SlowSource)->SourceCommand{
 SOURCE_COMMANDS[match source{'''+matches+r'''}]
}
#[cfg(test)]mod source_slow_command_tests{
 use super::*;
 #[test]fn all_original_action_rows_follow_native_conversion_and_mode(){
  let mut seen=std::collections::BTreeSet::new();
  for c in SOURCE_COMMANDS{
   assert!(seen.insert((c.perk,c.trigger,c.ordinal)));
   let mut e=Effects::default();
   let want=match c.speed{
    CommandSpeed::Literal(v)=>v as u32,
    CommandSpeed::Parameter=>{assert_eq!(c.apply(&mut e,None),None);5}
   };
   let mode=if c.rule{ClockMode::FromRules}else{ClockMode::FromPerk};
   let result=c.apply(&mut e,Some(5.));
   assert_eq!(e.multiplier(),want);
   assert_eq!(result,Some((if want==1{ClockMode::Regular}else{mode},want)));
   assert_eq!(c.finish(&mut e),Some((ClockMode::Regular,1)));
   assert_eq!(e.multiplier(),1);
  }
  assert_eq!(seen.len(),12);
 }
 #[test]fn authored_fractional_requests_clear_or_truncate_not_round(){
  let wasp=SOURCE_COMMANDS.iter().find(|c|c.perk=="BOSS_PERK_WASP_SUMMER_HIT").unwrap();
  let yeong=SOURCE_COMMANDS.iter().find(|c|c.perk=="ALLYTRAIT_ACTIVE_YEONG_ASSIST").unwrap();
  let area=SOURCE_COMMANDS.iter().find(|c|c.perk=="PERK_AREA_SLOW_TIME").unwrap();
  let mut e=Effects::default();
  area.apply(&mut e,None);assert_eq!(e.multiplier(),2);
  yeong.apply(&mut e,None);assert_eq!(e.multiplier(),3);
  wasp.apply(&mut e,None);assert_eq!(e.multiplier(),2);
  area.finish(&mut e);assert_eq!(e.multiplier(),1);
 }
 #[test]fn live_sources_use_compiled_original_action_and_restore_rule(){
  let mut e=Effects::default();e.request_rule(2);
  e.start_time_shift_for(2);assert_eq!(e.multiplier(),5);
  e.expire_time_shift();assert_eq!(e.multiplier(),2);
  e.start_itu_for(2);assert_eq!(e.multiplier(),5);
  e.expire_time_shift();assert_eq!(e.multiplier(),2);
  assert!(e.start_freeze_for(3.2,2));assert_eq!(e.multiplier(),3);
  e.expire_time_shift();assert_eq!(e.multiplier(),2);
 }
}
'''
edit("src/original_animation_clock_live.rs",command_clock)
report["source_command_coverage"]={
 "commands":[{k:v for k,v in c.items() if k!="rust_speed"} for c in commands],
 "command_rows":len(commands),"live_producers":list(indices),
 "native_action":"constructor 0x32c3468; execution and finish 0x32c3298; FCVTZS 0x1d1b36c",
 "remaining":"Other event producers, named modifier registry and expressions are not executed; rule-area producer remains intentionally disabled."}
(R/"analysis/native_slow_hit_report.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
print("Native SlowModel command table: 12 source rows; three existing live producers now share XML-selected apply/finish; three additional Rust tests")

# Keep separate registered entries for SlowModel and ModIcon, with the
# source owner identity carried by the existing two-fighter adapter.
# No other source commands are enabled without their original event producers.
for source,perk_id,icon in [
 ("TimeShift","PERK_TIME_SHIFT_SET_TIME_SHIFTER","IsSlowedDown"),
 ("Itu","PERK_ITU_PURPLE_CUT","ItuCutSlowed"),
 ("Freeze","PERK_FREEZ_SLOW_ABILITY","IsSlowedDown")]:
 perk=pr.find(".//Perk[@Name='"+perk_id+"']")
 trigger=next(t for t in perk.findall("Trigger") if t.find("Actions/SlowModel") is not None)
 actions=list(trigger.find("Actions"))
 slow=next(a for a in actions if a.tag=="SlowModel")
 marker=next(a for a in actions if a.tag=="ModIcon" and a.get("Name")==icon)
 assert actions.index(slow)<actions.index(marker)
 assert marker.get("Player")==slow.get("Player")=="Enemy"
 assert marker.get("Frames")==slow.get("Frames")=="_SlowFrames"
 blocks=[a for a in actions if a.tag=="ModFlag" and a.get("Name")=="PhysicalFallBlock"]
 assert len(blocks)==1 and blocks[0].attrib=={"Frames":"_SlowFrames","Name":"PhysicalFallBlock","Player":"Enemy"}
 assert actions.index(marker)<actions.index(blocks[0])
ts=pr.find(".//Perk[@Name='PERK_TIME_SHIFT_SET_TIME_SHIFTER']")
expiry=next(t for t in ts.findall("Trigger") if t.find("Events/ModExpires[@Name='IsSlowedDown']") is not None)
assert expiry.find("Events/ModExpires").attrib=={"Name":"IsSlowedDown","Player":"Enemy"}
cd=expiry.find("Actions/ModIcon")
assert cd.get("Name")=="SlowedCD" and cd.get("Frames")=="_CDFrames"
assert cd.get("MarkUsed")=="false" and expiry.find("Conditions/PerkStart") is not None
def named_clock(s):
 s=rep(s,"lifetime:Option<crate::original_mod_lifetime::Lifetime>,expired:Option<SlowSource>}",
  "lifetime:Option<crate::original_mod_lifetime::Lifetime>,expired:Option<SlowSource>,active_icon:Option<NamedIcon>,cooldown_icon:Option<NamedIcon>,physical_fall_block:Option<crate::original_mod_lifetime::Lifetime>}")
 for source in ("TimeShift","Itu","Freeze"):
  old="self.source=Some(SlowSource::"+source+");"
  s=rep(s,old,old+"\n  self.active_icon=Some(NamedIcon::active(SlowSource::"+source+",frames));\n  self.physical_fall_block=Some(crate::original_mod_lifetime::Lifetime::new(frames.min(i32::MAX as u32) as i32));")
 s=rep(s,'''pub(crate) fn expire_time_shift(&mut self){
  self.lifetime=None;
  if let Some(source)=self.source.take(){
   let _=source_command(source).finish(self);
  }
 }''',r'''pub(crate) fn expire_time_shift(&mut self){
  // Explicit compatibility reset, not a native ModExpires event.
  self.finish_slow();
  self.active_icon=None;
  self.physical_fall_block=None;
 }
 fn finish_slow(&mut self){
  self.lifetime=None;
  if let Some(source)=self.source.take(){
   let _=source_command(source).finish(self);
  }
 }''')
 s=rep(s,'''pub(crate) fn update_lifetime(&mut self)->Option<u32>{
  let mut life=self.lifetime?;
  if life.after_update(){
   self.finish_managed();
   Some(0)
  }else{
   self.lifetime=Some(life);Some(life.remaining())
  }
 }
 fn finish_managed(&mut self){
  let expired=self.source;
  self.expire_time_shift();
  self.expired=expired;
 }
 pub(crate) fn mark_managed(&mut self){
  if let Some(life)=self.lifetime.as_mut(){life.mark();}
 }
 /// Separate cleanup pass used for EndStanceClear, after the mark.
 pub(crate) fn flush_managed(&mut self)->bool{
  if !self.lifetime.is_some_and(|l|l.cleanup_requested(false)){return false}
  self.finish_managed();true
 }''',r'''pub(crate) fn update_lifetime(&mut self)->Option<u32>{
  // XML registers SlowModel before ModIcon. Each has its own age and
  // marked bit. Finishing the first entry does not skip the next one.
  let remaining=if let Some(mut life)=self.lifetime{
   if life.after_update(){self.finish_slow();Some(0)}
   else{self.lifetime=Some(life);Some(life.remaining())}
  }else{None};
  if self.active_icon.as_mut().is_some_and(|i|i.life.after_update()){
   self.finish_active_icon();
  }
  if self.physical_fall_block.as_mut().is_some_and(|flag|flag.after_update()){
   self.physical_fall_block=None;
  }
  remaining
 }
 fn finish_active_icon(&mut self){
  // Only the icon's own expiry supplies the named event, not SlowModel.
  self.expired=self.active_icon.take().map(|i|i.parent);
 }
 pub(crate) fn mark_managed(&mut self){
  if let Some(life)=self.lifetime.as_mut(){life.mark();}
  if let Some(icon)=self.active_icon.as_mut(){icon.life.mark();}
  if let Some(flag)=self.physical_fall_block.as_mut(){flag.mark();}
 }
 /// Name matching is by action name, not a target's current multiplier.
 /// The marked entry stays registered until the cleanup pass.
 pub(crate) fn mark_named(&mut self,name:&str){
  for icon in [&mut self.active_icon,&mut self.cooldown_icon].into_iter().filter_map(Option::as_mut){
   if name.is_empty()||name==icon.name{icon.life.mark();}
  }
  if name.is_empty()||name=="PhysicalFallBlock"{
   if let Some(flag)=self.physical_fall_block.as_mut(){flag.mark();}
  }
  if name.is_empty(){if let Some(life)=self.lifetime.as_mut(){life.mark();}}
 }
 /// Separate cleanup pass used for EndStanceClear, after the mark.
 pub(crate) fn flush_managed(&mut self)->bool{
  let slow=self.lifetime.is_some_and(|l|l.cleanup_requested(false));
  if slow{self.finish_slow();}
  if self.active_icon.is_some_and(|i|i.life.cleanup_requested(false)){self.finish_active_icon();}
  if self.cooldown_icon.is_some_and(|i|i.life.cleanup_requested(false)){self.cooldown_icon=None;}
  if self.physical_fall_block.is_some_and(|flag|flag.cleanup_requested(false)){self.physical_fall_block=None;}
  slow
 }
 pub(crate) fn start_cooldown_icon(&mut self,frames:u32){
  self.cooldown_icon=Some(NamedIcon::new("SlowedCD",SlowSource::TimeShift,frames));
 }
 pub(crate) fn update_cooldown_icon(&mut self)->Option<u32>{
  let mut icon=self.cooldown_icon?;
  if icon.life.after_update(){self.cooldown_icon=None;Some(0)}
  else{let left=icon.life.remaining();self.cooldown_icon=Some(icon);Some(left)}
 }''')
 s=rep(s,'''pub(crate) fn local_mod_exists(self,name:&str)->bool{
  let names:&[&str]=match self.source{
   Some(SlowSource::TimeShift|SlowSource::Freeze)=>&["IsSlowedDown"],
   Some(SlowSource::Itu)=>&["ItuCutSlowed"],
   None=>&[],
  };
  crate::original_perk_predicates::mod_exists(name,"",&[],Some(names))
 }''',r'''pub(crate) fn local_mod_exists(self,name:&str)->bool{
  self.active_icon.is_some_and(|i|i.name==name)||
  self.cooldown_icon.is_some_and(|i|i.name==name)||
  (name=="PhysicalFallBlock"&&self.physical_fall_block.is_some())
 }''')
 s=rep(s,"self.lifetime=None;\n  self.expired=None;\n  self.dependent=Some(owner.value());",
  "self.lifetime=None;\n  self.expired=None;\n  self.active_icon=None;\n  self.cooldown_icon=None;\n  self.physical_fall_block=None;\n  self.dependent=Some(owner.value());")
 return s+r'''
/// Two explicit named ModIcon registrations used by the already bound
/// source producers. The SlowModel action has its own separate entry.
/// Parent identifies the perk in the current two-main-fighter adapter;
/// this is not yet a full per-perk instance identity registry.
#[derive(Clone,Copy,Debug)]
struct NamedIcon{name:&'static str,parent:SlowSource,life:crate::original_mod_lifetime::Lifetime}
impl NamedIcon{
 fn new(name:&'static str,parent:SlowSource,frames:u32)->Self{
  Self{name,parent,life:crate::original_mod_lifetime::Lifetime::new(frames.min(i32::MAX as u32) as i32)}
 }
 fn active(parent:SlowSource,frames:u32)->Self{
  Self::new(match parent{SlowSource::Itu=>"ItuCutSlowed",_=>"IsSlowedDown"},parent,frames)
 }
}
#[cfg(test)]mod named_icon_lifetime_tests{
 use super::*;
 #[test]fn named_icon_clear_does_not_finish_unnamed_slow(){
  let mut e=Effects::default();
  e.start_time_shift_for(3);
  assert!(e.local_mod_exists("IsSlowedDown"));
  e.mark_named("IsSlowedDown");
  assert!(e.local_mod_exists("IsSlowedDown"));
  assert!(!e.flush_managed());
  assert!(!e.local_mod_exists("IsSlowedDown"));
  assert_eq!(e.multiplier(),5);
  assert_eq!(e.take_expired(),Some(SlowSource::TimeShift));
  assert_eq!(e.take_expired(),None);
  e.mark_managed();assert!(e.flush_managed());
  assert_eq!(e.multiplier(),1);assert_eq!(e.take_expired(),None);
 }
 #[test]fn cooldown_icon_is_a_separate_timed_registration(){
  let mut e=Effects::default();
  e.start_cooldown_icon(2);e.start_itu_for(4);
  assert!(e.local_mod_exists("SlowedCD")&&e.local_mod_exists("ItuCutSlowed"));
  assert_eq!(e.update_cooldown_icon(),Some(1));
  assert_eq!(e.update_cooldown_icon(),Some(1));
  assert_eq!(e.update_cooldown_icon(),Some(0));
  assert!(!e.local_mod_exists("SlowedCD")&&e.local_mod_exists("ItuCutSlowed"));
  assert_eq!(e.multiplier(),5);
  assert_eq!(e.take_expired(),None);
  e.mark_named("");assert!(e.flush_managed());
  assert_eq!(e.take_expired(),Some(SlowSource::Itu));
 }
 #[test]fn physical_fall_block_has_independent_named_lifetime(){
  let mut e=Effects::default();
  e.start_time_shift_for(3);
  assert!(e.local_mod_exists("PhysicalFallBlock"));
  e.mark_named("PhysicalFallBlock");
  assert!(e.local_mod_exists("PhysicalFallBlock"));
  assert!(!e.flush_managed());
  assert!(!e.local_mod_exists("PhysicalFallBlock"));
  assert!(e.local_mod_exists("IsSlowedDown"));
  assert_eq!(e.multiplier(),5);
  assert_eq!(e.take_expired(),None);
 }
 #[test]fn physical_fall_block_lifetime_for_three_source_producers(){
  for source in [SlowSource::TimeShift,SlowSource::Itu,SlowSource::Freeze]{
   let mut e=Effects::default();
   match source{
    SlowSource::TimeShift=>e.start_time_shift_for(2),
    SlowSource::Itu=>e.start_itu_for(2),
    SlowSource::Freeze=>{assert!(e.start_freeze_for(5.,2));},
   }
   assert!(e.local_mod_exists("PhysicalFallBlock"));
   for _ in 0..2{
    assert!(e.update_lifetime().is_some());
    assert!(e.local_mod_exists("PhysicalFallBlock"));
   }
   assert_eq!(e.update_lifetime(),Some(0));
   assert!(!e.local_mod_exists("PhysicalFallBlock"));
  }
 }
 #[test]fn natural_expiry_removes_both_entries_in_source_order(){
  let mut e=Effects::default();e.request_rule(2);
  assert!(e.start_freeze_for(5.,1));
  assert_eq!(e.update_lifetime(),Some(1));
  assert!(e.local_mod_exists("IsSlowedDown"));
  assert_eq!(e.update_lifetime(),Some(0));
  assert_eq!(e.multiplier(),2);
  assert!(!e.local_mod_exists("IsSlowedDown"));
  assert_eq!(e.take_expired(),Some(SlowSource::Freeze));
 }
}
'''
edit("src/original_animation_clock_live.rs",named_clock)
def named_mythic(s):
 s=rep(s,"a.status.extra.time.cooldown!=0||b.status.slow!=0||",
  'a.status.extra.time.cooldown!=0||a.status.native_clock.local_mod_exists("SlowedCD")||b.status.slow!=0||')
 s=rep(s,"actors[1-i].status.extra.time.cooldown=cooldown;",
  "actors[1-i].status.native_clock.start_cooldown_icon(cooldown);\n    actors[1-i].status.extra.time.cooldown=cooldown;")
 return rep(s,"observe_charge(a);}\n",
  "if let Some(left)=a.status.native_clock.update_cooldown_icon(){a.status.extra.time.cooldown=left;}observe_charge(a);}\n")
edit("src/mythic_extra.rs",named_mythic)
edit("src/enchant.rs",lambda s:rep(s,"a.status.native_clock.mark_managed();if a.status.native_clock.flush_managed()",
 'a.status.native_clock.mark_named("");if a.status.native_clock.flush_managed()'))
report["named_icon_lifecycle"]={
 "scope":"Existing TimeShift, Itu and Freeze: separate action, named icon and PhysicalFallBlock entries; cooldown icon on TimeShift source actor",
 "evidence":["DDLDDJPDPHJ::DBBHCGKAPHI 0x3271bb0..0x3271c90 registers action instances and names",
 "NAKIMBDKMKM 0x3273fe4 processes the next entry after removal",
 "HCDNOIJKEFL 0x32740f8 finishes before registry removal and event dispatch",
 "GNMDBKCKABK 0x3272ad8 marks matching names for deferred cleanup",
 "Original XML SlowModel then ModIcon then PhysicalFallBlock; TimeShift ModExpires -> SlowedCD"],
 "limitations":["No general multi-perk instance registry or new Chaos/Magmarion/Wasp/Yeong event producers",
 "Two-fighter source identity adapter and legacy cooldown/overlap guards retained",
 "No icon rendering, sound or tint parity claim"]}
(R/"analysis/native_slow_hit_report.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
print("Native modifier lifecycle: separate slow, active icon, cooldown icon and PhysicalFallBlock; five additional regression tests")
