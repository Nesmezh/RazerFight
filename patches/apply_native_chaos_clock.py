#!/usr/bin/env python3
"""Source-verified Chaos clock handlers; do not activate unported moves or perks.

The original event producers, damage actions and OD charge graph are not
substituted by generic hit or cast events. This overlay tests the clock
action and condition boundary against the existing native Rust selector.
"""
import os, json, hashlib, struct, zipfile, xml.etree.ElementTree as ET
from pathlib import Path
R=Path(os.environ.get("PROJECT_DIR",".")).resolve()
SHA="989303f321fc6abfc8dc4e7a15fb348b5038adc2a042b93aa7f7d36de98ed4d9"
p=Path(os.environ["RF_ORIGINAL_APK"])
if p.is_dir():
 apks=list(p.glob("*.apk")); assert len(apks)==1; p=apks[0]
with zipfile.ZipFile(p) as z:
 elf=z.read("lib/arm64-v8a/libil2cpp.so")
 perks=z.read("assets/sfml_data/mod/gamedata/perks.xml")
 moves=z.read("assets/sfml_data/mod/gamedata/animations/moves.xml")
assert hashlib.sha256(elf).hexdigest()==SHA
assert hashlib.sha256(perks).hexdigest()=="53c569f799cb162dc59bc81a5600b2976f0b1bac96d0cb836f73fff5a8044bec"
ph=struct.unpack_from("<Q",elf,32)[0];es,ct=struct.unpack_from("<HH",elf,54)
def read(a,n):
 for i in range(ct):
  k,fl,o,v,_,fs,_,_=struct.unpack_from("<IIQQQQQQ",elf,ph+i*es)
  if k==1 and fl&1 and v<=a and a+n<=v+fs:return elf[o+a-v:o+a-v+n]
 raise ValueError(hex(a))
regions=[
 (0x3449928,0x8c,"debd365ffc8cd51b70a1a3e4923f3217465c2cb0c7577f62cb91f3abee205ff2"),
 (0x327d5a8,0x198,"cb19f1dd7aa9f6916bdad0404c05cd31c607039c6d7106daa85a2dd18d323593"),
 (0x33f2be0,0x44,"18c3e3ea2a239fea80dc82eadb36f87aae53908c183364dc9876274521979453"),
 (0x34d2fb0,0x244,"c0688cce06774bd82b48a39911edd0c57d6e8184041e634687b256c20e022472"),
 (0x3272ad8,0x394,"75b4989cf3f247ed99cd6c7b85b3354cb3ae120a2edc8f2e8a901d622e8360b0"),
 (0x3273fe4,0x114,"ed85fbe588634dc791adb990f848b7d9bf964cdb01c7e791d0edfcab32bdd55b"),
 (0x32740f8,0x504,"8c0f845bd4b408c9a1b265f2809641b155f1c4952c7c56e8344c31fa9679158f"),
 (0x32c3298,0x18c,"943b230f1202a346d1dddd46c3df1ab654b63a8ec28e52afd06359fb00ebaeba"),
 (0x3271bb0,0x150,"c1f8af30fca75afd140f238850dc86cfdf748bfca53d11b24ab468b60a50cba8"),
]
for a,n,h in regions:assert hashlib.sha256(read(a,n)).hexdigest()==h,hex(a)
def call(a,target):
 w=struct.unpack("<I",read(a,4))[0];assert w>>26==0x25
 imm=w&0x3ffffff
 if imm&0x2000000:imm-=0x4000000
 assert a+4*imm==target
call(0x3449964,0x33f2be0)
call(0x327d720,0x33f2be0)
assert struct.unpack("<I",read(0x34499c4,4))[0]==0x528000a1
del elf
root=ET.fromstring(perks)
p=root.find(".//Perk[@Name='PERK_CHAOS_SYSTEM']")
assert p is not None
assert p.get("Template")=="EndStanceClear|PERK_ANTI_SHOCK"
triggers=p.findall("Trigger")
def children(t,part):
 e=t.find(part)
 return [] if e is None else [(c.tag,dict(c.attrib)) for c in e]
def find_one(pred):
 xs=[(i,t) for i,t in enumerate(triggers) if pred(t)]
 assert len(xs)==1,len(xs)
 return xs[0]
i0,t0=find_one(lambda t:t.find("Actions/SlowModel[@Frames='40']") is not None)
i1,t1=find_one(lambda t:t.get("Name")=="SlowCheck")
i2,t2=find_one(lambda t:t.find("Actions/SlowModel[@Name='NEOSlow']") is not None)
assert (i0,i1,i2)==(5,21,38)
assert children(t0,"Events")==[("HitPreCrit",{"Player":"Me","Animation":"UltraSkill"})]
assert children(t0,"Conditions")==[("CurrentInterval",{"Player":"Me","Name":"SpecialBlock"}),("CurrentInterval",{"Player":"Enemy","Name":"CantSlow","Not":"1"})]
assert children(t0,"Actions")==[
 ("ModFlag",{"Name":"PerfectBlock","Frames":"1","Namespace":"ChaosSystem"}),
 ("ModAttributes",{"Player":"Enemy","DamageFactor":"-100000","Frames":"1"}),
 ("AddMagicCharge",{"Value":"0.25"}),
 ("SlowModel",{"Player":"Enemy","Speed":"7","Frames":"40"})]
assert children(t1,"Events")==[]
assert children(t1,"Conditions")==[("CurrentInterval",{"Player":"Enemy","Name":"CantSlow","Not":"1"}),("CurrentInterval",{"Player":"Me","Name":"CantSlow","Not":"1"})]
assert children(t1,"Actions")==[("SlowModel",{"Player":"Enemy","Speed":"7","Name":"Slow"})]
assert children(t2,"Events")==[("AnimationStart",{"Name":"NEOReady"})]
assert children(t2,"Conditions")==[]
assert children(t2,"Actions")==[("SlowModel",{"Player":"Enemy","Speed":"10","Name":"NEOSlow"})]+[
 ("ClearMods",{"Name":name}) for name in ("OD","ODBuff","ODBuff2","ODDebuff1","ODDebuff2","ODDelayDebuff","ODColor","FallBlock","PhysicalFallBlock")
 ]+[("ModInvisibility",{"Name":"Invisibility","Player":"Enemy","Frames":"60"})]
ib,tb=find_one(lambda t:t.find("Events/HitPostCrit[@Animation='ChaosBreak']") is not None and t.find("Actions/ClearMods[@Name='Slow']") is not None)
ie,te=find_one(lambda t:t.find("Events/EveryFrame") is not None and t.find("Actions/ClearMods[@Name='Slow']") is not None)
in_,tn=find_one(lambda t:t.find("Events/IntervalEnd[@Name='NEOSlow']") is not None and t.find("Actions/ClearMods[@Name='NEOSlow']") is not None)
assert children(tb,"Events")==[("HitPostCrit",{"Player":"Enemy","Animation":"ChaosBreak","Block":"0"})]
assert children(tb,"Conditions")==[("CurrentAnimation",{"Player":"Me","Name":"ODStart","Not":"1"})]
assert children(te,"Events")==[("EveryFrame",{})]
keep=("ShadowBlastPlayer","ShadowBlastPlayerPlus","ShadowBlastLowMiddle","ShadowBlastHighMiddle","ODStart")
assert children(te,"Conditions")==[("ModExists",{"Name":"Slow"})]+[
 ("CurrentAnimation",{"Player":"Me","Name":name,"Not":"1"}) for name in keep]
assert children(tn,"Events")==[("IntervalEnd",{"Name":"NEOSlow","Player":"Me"})]
assert children(tn,"Conditions")==[("ModExists",{"Name":"NEOSlow","Player":"Enemy"})]
assert children(tn,"Actions")==[("ClearMods",{"Name":"NEOSlow"})]
end=root.find(".//Perk[@Name='EndStanceClear']")
anti=root.find(".//Perk[@Name='PERK_ANTI_SHOCK']")
assert end is not None and anti is not None
assert any(t.find("Events/RoundStageStart[@Name='EndStance']") is not None and t.find("Actions/ClearMods") is not None for t in end.findall("Trigger"))
# Export authoritative moves, including templates and interval records,
# even if the existing runtime has not imported their pose tracks.
mr=ET.fromstring(moves)
names=set(keep)|{"NEOReady","UltraSkill","ChaosBreak"}
interval_names={"SpecialBlock","CantSlow","NEOSlow"}
move_records=[]
for m in mr.find("Moves"):
 tags=set(m.get("Template","").split("|"))
 intervals=[dict(e.attrib) for e in m.findall("Intervals/Interval")]
 if m.get("Name") in names or tags&names or any(e.get("Name") in interval_names for e in intervals):
  move_records.append({"attributes":dict(m.attrib),"intervals":intervals,"xml":ET.tostring(m,encoding="unicode")})
assert move_records
# Preserve all sibling actions in the report: a caller must execute these
# in source order before it may claim complete Chaos behavior.
selected={"PerfectBlock":(i0,t0),"SlowCheck":(i1,t1),"NEOReady":(i2,t2),
 "ChaosBreak":(ib,tb),"EveryFrame":(ie,te),"NEOSlowEnd":(in_,tn)}
report={"native_sha256":SHA,"source_perks_sha256":hashlib.sha256(perks).hexdigest(),
 "source_moves_sha256":hashlib.sha256(moves).hexdigest(),
 "regions":[{"address":hex(a),"length":n,"sha256":h} for a,n,h in regions],
 "trigger_indices":{k:i for k,(i,t) in selected.items()},
 "selected_triggers":{k:ET.tostring(t,encoding="unicode") for k,(i,t) in selected.items()},
 "all_chaos_triggers":[ET.tostring(t,encoding="unicode") for t in triggers],
 "templates":[ET.tostring(t,encoding="unicode") for t in (end,anti)],
 "source_moves":move_records,
 "limitations":["Typed clock handler and scoped modifier list tested in isolation against real selector",
 "Chaos animations, event producers, non-clock effects and actual model binding not enabled",
 "Perk-local target/parent resolution must be supplied by full registry; no generic cast substitution",
 "Android parity and CI not yet verified"]}
(R/"analysis/native_chaos_clock_report.json").write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding="utf-8")
(R/"src/original_chaos_clock.rs").write_text(r'''//! Clock-only projection of the six verified PERK_CHAOS_SYSTEM triggers.
//! Source order and sibling actions are retained in native_chaos_clock_report.
//! Caller must provide actual model identities, animation template membership
//! and evaluated native predicates. Unknown producer state cannot activate
//! a trigger. This is intentionally not called from generic Rust casts.
use crate::original_animation_playback::{ClockMode,NativeClockSelector};
use crate::original_mod_lifetime::Lifetime;

#[derive(Clone,Copy,Debug,PartialEq,Eq)]
pub(crate) enum Trigger{PerfectBlock,SlowCheck,NeoReady,ChaosBreak,EveryFrame,NeoSlowEnd,EndStance}
#[derive(Clone,Copy,Debug,PartialEq,Eq)]
pub(crate) enum Event<'a>{
 HitPreCrit{player_me:bool,ultra_skill:bool},
 Provoke(&'a str),
 AnimationStart{neo_ready:bool},
 HitPostCrit{player_enemy:bool,chaos_break:bool,block:i32},
 EveryFrame,IntervalEnd{player_me:bool,name:&'a str},EndStance,
}
/// These are evaluated source conditions, not guessed from a generic
/// Move enum or a Rust clip filename. None indicates unavailable evidence.
#[derive(Clone,Copy,Debug,Default)]
pub(crate) struct Conditions{
 pub me_special_block:Option<bool>,pub me_cant_slow:Option<bool>,
 pub enemy_cant_slow:Option<bool>,pub me_od_start:Option<bool>,
 pub me_slow_keep_animation:Option<bool>,pub local_slow_exists:Option<bool>,
 pub enemy_neo_slow_exists:Option<bool>,
}
pub(crate) fn evaluate(event:Event<'_>,c:Conditions)->Option<Trigger>{
 match event{
  Event::HitPreCrit{player_me:true,ultra_skill:true}
   if c.me_special_block==Some(true)&&c.enemy_cant_slow==Some(false)=>Some(Trigger::PerfectBlock),
  Event::Provoke("SlowCheck")
   if c.enemy_cant_slow==Some(false)&&c.me_cant_slow==Some(false)=>Some(Trigger::SlowCheck),
  Event::AnimationStart{neo_ready:true}=>Some(Trigger::NeoReady),
  Event::HitPostCrit{player_enemy:true,chaos_break:true,block:0}
   if c.me_od_start==Some(false)=>Some(Trigger::ChaosBreak),
  Event::EveryFrame if c.local_slow_exists==Some(true)&&c.me_slow_keep_animation==Some(false)
   =>Some(Trigger::EveryFrame),
  Event::IntervalEnd{player_me:true,name:"NEOSlow"} if c.enemy_neo_slow_exists==Some(true)
   =>Some(Trigger::NeoSlowEnd),
  Event::EndStance=>Some(Trigger::EndStance),
  _=>None,
 }
}
/// IADCIOMJMEI::OPEEIDHHFIA 0x33f2be0 checks the exact move name
/// or template list. CurrentAnimation additionally checks the native
/// numeric frame condition; the selected XML rows have no explicit bounds.
/// This helper is for a known source identity, not an unknown fallback.
pub(crate) fn animation_matches(name:&str,templates:&[&str],wanted:&str)->bool{
 name==wanted||templates.contains(&wanted)
}
pub(crate) fn keeps_slow(name:&str,templates:&[&str])->bool{
 ["ShadowBlastPlayer","ShadowBlastPlayerPlus","ShadowBlastLowMiddle","ShadowBlastHighMiddle","ODStart"]
 .iter().any(|wanted|animation_matches(name,templates,wanted))
}
#[derive(Clone,Copy,Debug)]
struct Entry{name:&'static str,life:Lifetime}
/// One owning Chaos perk's clock action list. All three source actions
/// target its enemy. Caller supplies that target's real selector. Entries
/// are independent even with identical names; clearing a mode sends 1
/// rather than multiplying or reconstructing a previous same-mode value.
#[derive(Debug,Default)]
pub(crate) struct ClockActions{entries:Vec<Entry>}
impl ClockActions{
 fn start(&mut self,selector:&mut NativeClockSelector,name:&'static str,speed:u32,frames:i32){
  let _=selector.request(ClockMode::FromPerk,speed,false);
  self.entries.push(Entry{name,life:Lifetime::new(frames)});
 }
 pub(crate) fn exists(&self,name:&str)->bool{
  self.entries.iter().any(|e|e.name==name)
 }
 pub(crate) fn mark(&mut self,name:&str){
  for e in &mut self.entries{if name.is_empty()||e.name==name{e.life.mark();}}
 }
 /// Only execute the clock projection. PerfectBlock, ChaosBreak and
 /// NEOReady have other required actions which are not executed here.
 pub(crate) fn apply_clock(&mut self,selector:&mut NativeClockSelector,trigger:Trigger){
  match trigger{
   Trigger::PerfectBlock=>self.start(selector,"",7,40),
   Trigger::SlowCheck=>self.start(selector,"Slow",7,0),
   Trigger::NeoReady=>self.start(selector,"NEOSlow",10,0),
   Trigger::ChaosBreak|Trigger::EveryFrame=>self.mark("Slow"),
   Trigger::NeoSlowEnd=>self.mark("NEOSlow"),
   Trigger::EndStance=>self.mark(""),
  }
 }
 pub(crate) fn update(&mut self,selector:&mut NativeClockSelector){
  let mut i=0;
  while i<self.entries.len(){
   if self.entries[i].life.after_update(){
    let _=selector.request(ClockMode::FromPerk,1,false);
    self.entries.remove(i);
   }else{i+=1;}
  }
 }
 pub(crate) fn cleanup(&mut self,selector:&mut NativeClockSelector){
  let mut i=0;
  while i<self.entries.len(){
   if self.entries[i].life.cleanup_requested(false){
    let _=selector.request(ClockMode::FromPerk,1,false);
    self.entries.remove(i);
   }else{i+=1;}
  }
 }
}
#[cfg(test)]
mod tests{
 use super::*;
 #[test]fn perfect_block_needs_both_original_interval_predicates(){
  let e=Event::HitPreCrit{player_me:true,ultra_skill:true};
  let c=Conditions{me_special_block:Some(true),enemy_cant_slow:Some(false),..Default::default()};
  assert_eq!(evaluate(e,c),Some(Trigger::PerfectBlock));
  assert_eq!(evaluate(e,Conditions{enemy_cant_slow:Some(true),..c}),None);
  assert_eq!(evaluate(e,Conditions{enemy_cant_slow:None,..c}),None);
  assert_eq!(evaluate(Event::HitPreCrit{player_me:false,ultra_skill:true},c),None);
  let(mut r,mut s)=(ClockActions::default(),NativeClockSelector::default());
  r.apply_clock(&mut s,evaluate(e,c).unwrap());
  for _ in 0..40{r.update(&mut s);assert_eq!(s.multiplier(),7);}
  r.update(&mut s);assert_eq!(s.multiplier(),1);
 }
 #[test]fn slowcheck_is_named_provoke_and_indefinite(){
  let c=Conditions{me_cant_slow:Some(false),enemy_cant_slow:Some(false),..Default::default()};
  assert_eq!(evaluate(Event::Provoke("SlowCheck"),c),Some(Trigger::SlowCheck));
  assert_eq!(evaluate(Event::EveryFrame,c),None);
  assert_eq!(evaluate(Event::Provoke("SlowCheck"),Conditions{me_cant_slow:Some(true),..c}),None);
  let(mut r,mut s)=(ClockActions::default(),NativeClockSelector::default());
  r.apply_clock(&mut s,Trigger::SlowCheck);
  for _ in 0..1000{r.update(&mut s);}
  assert!(r.exists("Slow"));assert_eq!(s.multiplier(),7);
  assert!(keeps_slow("FistsODStart",&["ODStart"]));
  assert!(keeps_slow("ShadowBlastPlayerPlus",&[]));
  let q=Conditions{local_slow_exists:Some(true),me_slow_keep_animation:Some(true),..c};
  assert_eq!(evaluate(Event::EveryFrame,q),None);
  let t=evaluate(Event::EveryFrame,Conditions{me_slow_keep_animation:Some(false),..q}).unwrap();
  r.apply_clock(&mut s,t);assert!(r.exists("Slow"));assert_eq!(s.multiplier(),7);
  r.cleanup(&mut s);assert!(!r.exists("Slow"));assert_eq!(s.multiplier(),1);
 }
 #[test]fn chaosbreak_only_unblocked_and_not_during_od_start(){
  let e=Event::HitPostCrit{player_enemy:true,chaos_break:true,block:0};
  let c=Conditions{me_od_start:Some(false),..Default::default()};
  assert_eq!(evaluate(e,c),Some(Trigger::ChaosBreak));
  assert_eq!(evaluate(e,Conditions{me_od_start:Some(true),..c}),None);
  assert_eq!(evaluate(Event::HitPostCrit{player_enemy:true,chaos_break:true,block:1},c),None);
 }
 #[test]fn neo_explicit_interval_end_and_deferred_cleanup_restore_rule(){
  let(mut r,mut s)=(ClockActions::default(),NativeClockSelector::default());
  s.request(ClockMode::FromRules,2,false);
  let t=evaluate(Event::AnimationStart{neo_ready:true},Conditions::default()).unwrap();
  r.apply_clock(&mut s,t);
  for _ in 0..1000{r.update(&mut s);}
  assert_eq!(s.multiplier(),10);
  let c=Conditions{enemy_neo_slow_exists:Some(true),..Default::default()};
  assert_eq!(evaluate(Event::IntervalEnd{player_me:false,name:"NEOSlow"},c),None);
  assert_eq!(evaluate(Event::IntervalEnd{player_me:true,name:"Other"},c),None);
  let t=evaluate(Event::IntervalEnd{player_me:true,name:"NEOSlow"},c).unwrap();
  r.apply_clock(&mut s,t);assert_eq!(s.multiplier(),10);
  r.cleanup(&mut s);assert!(!r.exists("NEOSlow"));assert_eq!(s.multiplier(),2);
 }
 #[test]fn distinct_same_name_instances_are_marked_not_replaced(){
  let(mut r,mut s)=(ClockActions::default(),NativeClockSelector::default());
  r.apply_clock(&mut s,Trigger::SlowCheck);r.apply_clock(&mut s,Trigger::SlowCheck);
  r.apply_clock(&mut s,Trigger::NeoReady);
  assert_eq!(r.entries.len(),3);
  r.apply_clock(&mut s,Trigger::EveryFrame);r.cleanup(&mut s);
  assert!(!r.exists("Slow"));assert!(r.exists("NEOSlow"));
  // Same priority is one native slot, not a stack of active entries.
  assert_eq!(s.multiplier(),1);
  r.apply_clock(&mut s,Trigger::EndStance);r.cleanup(&mut s);
  assert!(r.entries.is_empty());
 }
}
''',encoding="utf-8")
lib=R/"src/lib.rs"
s=lib.read_text(encoding="utf-8")
anchor="mod original_slow_hit;"
assert s.count(anchor)==1
lib.write_text(s.replace(anchor,anchor+"\n#[allow(dead_code)] mod original_chaos_clock;",1),encoding="utf-8")
print("Chaos System: three source clock actions, three cleanup triggers, inherited EndStanceClear; five Rust tests; source move audit:",len(move_records))
