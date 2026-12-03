#!/usr/bin/env python3
"""Bind verified SlowModel lifecycle to the guarded ordinary native buffer.
Special controllers retain the existing fallback until independently decoded."""
import os, json, hashlib, struct, zipfile, xml.etree.ElementTree as ET
from pathlib import Path
R=Path(os.environ.get("PROJECT_DIR",".")).resolve()
SHA="989303f321fc6abfc8dc4e7a15fb348b5038adc2a042b93aa7f7d36de98ed4d9"
audit=json.loads((R/"analysis/native_animation_playback_report.json").read_text())
assert audit["native_sha256"]==SHA
assert audit["native_clock_selector"]["modes"]=={"Regular":0,"FromRules":1,"FromPerk":2}
# Read the exact release XML, not an external version or a guessed coefficient.
p=Path(os.environ["RF_ORIGINAL_APK"])
if p.is_dir():
 apks=list(p.glob("*.apk"))
 assert len(apks)==1, "This overlay requires the verified original SF2_mod.apk"
 p=apks[0]
with zipfile.ZipFile(p) as z:
 native=z.read("lib/arm64-v8a/libil2cpp.so")
 assert hashlib.sha256(native).hexdigest()==SHA
 xp="assets/sfml_data/mod/gamedata/perks.xml"
 raw=z.read(xp)
# Verify the actual native expression-to-int conversion, action parser,
# root selector and owner/attachment propagation before enabling this overlay.
regions=[
 (0x1d1b24c,0x140,"0d991ec28f824661f379c29c25c62ad86db491e53cfa25153cb3afcbfc8cb629"),
 (0x32c3468,0x210,"eb90aea79c082efb8086f132f7d48a03d4bad8adea61f9fe2310ba22b2753d6f"),
 (0x32c3298,0x18c,"943b230f1202a346d1dddd46c3df1ab654b63a8ec28e52afd06359fb00ebaeba"),
 (0x33a6ee0,0xd4,"48594a6a606e073bc4ca749cdae7736b677a1d72cc31d966d17b783a5db53a05"),
 (0x33a6020,0x180,"1e6b413ea04a72327c1a4935267ef6406b3fdb4e6d67fd823665347659682df0"),
 (0x3480ae4,0x18,"1ccc287f7e6bab8110357785282d8cd1a068510cf0c764bf839ccf8ced0e2f54"),
]
assert native[:6]==b"\x7fELF\x02\x01" and struct.unpack_from("<H",native,18)[0]==183
ph=struct.unpack_from("<Q",native,32)[0];es,ct=struct.unpack_from("<HH",native,54)
def region(addr,n):
 for i in range(ct):
  k,fl,o,v,_,fs,_,_=struct.unpack_from("<IIQQQQQQ",native,ph+i*es)
  if k==1 and fl&1 and v<=addr and addr+n<=v+fs:return native[o+addr-v:o+addr-v+n]
 raise ValueError(hex(addr))
for a,n,h in regions:assert hashlib.sha256(region(a,n)).hexdigest()==h,hex(a)
assert struct.unpack("<I",region(0x1d1b36c,4))[0]==0x1e380008 # FCVTZS W8,S0
assert struct.unpack("<I",region(0x32c3360,4))[0]==0x7100001f # CMP W0,#0
del native
root=ET.fromstring(raw)
perk=root.find(".//Perk[@Name='PERK_TIME_SHIFT_SET_TIME_SHIFTER']")
assert perk is not None
settings=perk.find("Set")
assert settings is not None and settings.get("SlowFrames")=="360"
actions=[(t,a) for t in perk.findall("Trigger") for a in t.findall("Actions/SlowModel")]
assert len(actions)==1
trigger,action=actions[0]
assert action.attrib=={"Player":"Enemy","Speed":"5","IsRulePerk":"false","Frames":"_SlowFrames"}
assert any(e.get("Player")=="Enemy" and e.get("Animation")=="MagicMissile" for e in trigger.findall("Events/HitPreCrit"))
assert any(e.get("Name")=="IsSlowedDown" and e.get("Player")=="Enemy" for e in perk.findall("Trigger/Events/ModExpires"))
# Preserve complete source trigger trees, including nested Switch/Operator
# conditions, local settings, template names, and related cleanup triggers.
# This is an evidence catalog, not an unconditional action interpreter.
def tree(e):
 return {"tag":e.tag,"attributes":dict(e.attrib),"children":[tree(c) for c in e]}
rows=[]
for p in root.iter("Perk"):
 for index,t in enumerate(p.findall("Trigger")):
  commands=list(t.iter("SlowModel"))
  if not commands:continue
  rows.append({"perk":p.get("Name"),"template":p.get("Template"),"perk_attributes":dict(p.attrib),
   "settings":[tree(e) for e in p.findall("Set")],"trigger_index":index,"trigger":tree(t),
   "actions":[dict(a.attrib) for a in commands],
   "cleanup":[tree(other) for other in p.findall("Trigger") if any(e.tag in ("ClearMods","ModExpires","SetModFrames") for e in other.iter())]})
assert rows
# Archive the source template chain separately, rather than invent precedence.
templates={p.get("Name"):p for p in root.iter("Perk") if p.get("Name")}
chains={}
for row in rows:
 name=row["template"];chain=[];seen=set()
 while name and name in templates and name not in seen:
  seen.add(name);t=templates[name];chain.append(tree(t));name=t.get("Template")
 chains[row["perk"]]={"resolved":chain,"unresolved_tail":name}
itu=root.find(".//Perk[@Name='PERK_ITU_PURPLE_CUT']")
assert itu is not None
assert itu.find("Set").get("SlowFrames")=="240"
itu_action=itu.find("Trigger/Actions/SlowModel")
assert itu_action is not None and itu_action.attrib=={"Player":"Enemy","Speed":"5","IsRulePerk":"false","Frames":"_SlowFrames"}
assert any(e.get("Animation")=="MagicMissile" and e.get("Player")=="Enemy" for e in itu.findall("Trigger/Events/HitPreCrit"))
catalog={"source":xp,"sha256":hashlib.sha256(raw).hexdigest(),"trigger_count":len(rows),
 "action_count":sum(len(r["actions"]) for r in rows),"perk_count":len({r["perk"] for r in rows}),
 "triggers":rows,"template_chains":chains}
(R/"analysis/original_slow_model_catalog.json").write_text(json.dumps(catalog,indent=2,ensure_ascii=False),encoding="utf-8")
def rep(s,a,b):
 n=s.count(a)
 if n!=1:raise RuntimeError(f"Expected one anchor, found {n}: {a[:140]!r}")
 return s.replace(a,b,1)
def edit(path,fn):
 p=R/path;s=p.read_text(encoding="utf-8");v=fn(s);assert v!=s,path;p.write_text(v,encoding="utf-8")
(R/"src/original_animation_clock_live.rs").write_text(r'''//! Original SlowModel start/clear and ordinary generated-buffer timing.
//! 0x32c3298: positive integer mode request; clearing sends 1.
//! 0x3480ae4: store multiplier/reciprocal without replacing queued samples.
//! 0x348199c, 0x347cf30: consume queued samples, refill using current multiplier.
use crate::original_animation_playback::{ClockMode,NativeClockSelector};
pub(crate) const TIME_SHIFT_SPEED:u32=5;
pub(crate) const TIME_SHIFT_FRAMES:u32=360;
pub(crate) const ITU_SPEED:f32=5.;
pub(crate) const ITU_FRAMES:u32=240;
/// BHAFIIFPFBL::ACOIFJOBHDC: evaluate to f32, FCVTZS to i32,
/// then reject <=0 in LDMFLFEBAAH::IGDLMMLDMLG.
/// +infinity is explicitly mapped to INT_MIN by the native routine.
/// Speed 1 is a clear request, not a fractional time dilation.
pub(crate) fn evaluated_multiplier(value:f32)->Option<u32>{
 if value==f32::INFINITY{return None}
 let n=value as i32;
 (n>0).then_some(n as u32)
}
#[derive(Clone,Copy,Debug,PartialEq,Eq)]
pub(crate) enum SlowSource{TimeShift,Itu}
/// The native setter updates the integer and its reciprocal on the owner's
/// controller and every present controller in its registered dependent list.
/// This adapter requires the actual owner/dependent list from the caller;
/// it deliberately does not infer a relation from scene proximity or VFX.
#[derive(Clone,Copy,Debug,PartialEq)]
pub(crate) struct ClockValue{pub multiplier:u32,pub reciprocal:f32}
impl ClockValue{
 pub(crate) fn from_selector(s:NativeClockSelector)->Self{
  Self{multiplier:s.multiplier(),reciprocal:s.reciprocal()}
 }
 pub(crate) fn publish(self,owner:Option<&mut Self>,dependents:&mut [Option<Self>]){
  if let Some(out)=owner{*out=self;}
  for out in dependents.iter_mut().flatten(){*out=self;}
 }
}
/// Owner chain reads use the terminal parent; cycle and bounds checks are
/// Rust safety guards, not claimed to be original IL2CPP checks.
pub(crate) fn root_owner(parents:&[Option<usize>],mut i:usize)->Option<usize>{
 for _ in 0..parents.len(){
  match *parents.get(i)?{Some(p)=>i=p,None=>return Some(i)}
 }
 None
}
#[derive(Clone,Copy,Debug,Default)]
pub(crate) struct Effects{selector:NativeClockSelector,source:Option<SlowSource>}
impl Effects{
 /// SlowModel's already-evaluated expression. Rule flag maps to mode 1,
 /// false/default maps to mode 2. Dependent writes are ignored by native.
 pub(crate) fn request_evaluated(&mut self,value:f32,is_rule:bool,dependent:bool)->Option<(ClockMode,u32)>{
  let value=evaluated_multiplier(value)?;
  self.selector.request(if is_rule{ClockMode::FromRules}else{ClockMode::FromPerk},value,dependent)
 }
 pub(crate) fn start_time_shift(&mut self){
  self.source=Some(SlowSource::TimeShift);
  self.request_evaluated(TIME_SHIFT_SPEED as f32,false,false);
 }
 pub(crate) fn start_itu(&mut self){
  self.source=Some(SlowSource::Itu);
  self.request_evaluated(ITU_SPEED,false,false);
 }
 pub(crate) fn expire_time_shift(&mut self){
  if self.source.take().is_some(){
   self.request_evaluated(1.,false,false);
  }
 }
 pub(crate) fn time_shift(self)->bool{self.source.is_some()}
 pub(crate) fn source(self)->Option<SlowSource>{self.source}
 pub(crate) fn value(self)->ClockValue{ClockValue::from_selector(self.selector)}
 pub(crate) fn multiplier(self)->u32{self.selector.multiplier()}
 // Rule producers may use this selector after their original conditions
 // are implemented. Do not enable excluded special trial rules.
 pub(crate) fn request_rule(&mut self,value:u32){
  self.selector.request(ClockMode::FromRules,value,false);
 }
}
/// One-based consumed samples within the current generated triple.
/// The multiplier is latched at refill, not used to reinterpret past age.
#[derive(Clone,Copy,Debug,PartialEq,Eq)]
pub(crate) struct Cursor{pub block:u32,pub step:u32,pub interval:u32}
impl Cursor{
 pub(crate) fn from_regular_age(age:u32,base:u32)->Option<Self>{
  if base==0||base>65536{return None}
  Some(if age==0{Self{block:0,step:0,interval:base}}else{
   Self{block:(age-1)/base,step:(age-1)%base+1,interval:base}
  })
 }
 pub(crate) fn advance(&mut self,base:u32,multiplier:u32)->Option<()>{
  if self.step==0||self.step==self.interval{
   let next=base.checked_mul(multiplier)?;
   if next==0||next>65536{return None}
   if self.step!=0{self.block=self.block.checked_add(1)?;}
   self.interval=next;self.step=0;
  }
  self.step=self.step.checked_add(1)?;
  Some(())
 }
 pub(crate) fn position(self)->f64{
  self.block as f64+self.step as f64/self.interval as f64
 }
 pub(crate) fn finished(self,blocks:usize)->bool{
  self.step==self.interval&&(self.block as usize).saturating_add(1)>=blocks
 }
}
#[cfg(test)]mod tests{
 use super::*;
 #[test]fn native_float_conversion_and_clear(){
  for (v,want) in [(1.7,Some(1)),(3.2,Some(3)),(5.,Some(5)),(500.,Some(500)),(0.9,None),(-1.7,None),(f32::NAN,None),(f32::INFINITY,None),(f32::NEG_INFINITY,None)]{
   assert_eq!(evaluated_multiplier(v),want);
  }
  let mut e=Effects::default();e.request_evaluated(3.2,false,false);
  assert_eq!(e.multiplier(),3);
  assert_eq!(e.request_evaluated(500.,false,true),None);
  assert_eq!(e.multiplier(),3);
  e.request_evaluated(1.7,false,false);assert_eq!(e.multiplier(),1);
 }
 #[test]fn itu_lifecycle_and_registered_dependents(){
  let mut e=Effects::default();e.request_rule(2);e.start_itu();
  assert_eq!(e.source(),Some(SlowSource::Itu));
  let initial=ClockValue{multiplier:1,reciprocal:1.};
  let mut owner=initial;let mut children=[Some(initial),None,Some(initial)];
  e.value().publish(Some(&mut owner),&mut children);
  assert_eq!(owner,ClockValue{multiplier:5,reciprocal:0.2});
  assert_eq!(children,[Some(owner),None,Some(owner)]);
  e.expire_time_shift();assert_eq!(e.source(),None);
  e.value().publish(Some(&mut owner),&mut children);
  assert_eq!(owner.multiplier,2);assert_eq!(children[2],Some(owner));
  assert_eq!(root_owner(&[None,Some(0),Some(1)],2),Some(0));
  assert_eq!(root_owner(&[Some(1),Some(0)],0),None);
 }
 #[test]fn start_expire_and_restore_rule(){
  let mut e=Effects::default();e.request_rule(2);
  e.start_time_shift();assert_eq!(e.multiplier(),5);assert!(e.time_shift());
  e.request_rule(7);assert_eq!(e.multiplier(),5);
  e.expire_time_shift();assert_eq!(e.multiplier(),7);assert!(!e.time_shift());
  e.request_rule(1);assert_eq!(e.multiplier(),1);
 }
 #[test]fn refill_latches_multiplier_without_rewinding(){
  let mut c=Cursor::from_regular_age(2,3).unwrap();
  c.advance(3,5).unwrap();assert_eq!((c.block,c.step,c.interval),(0,3,3));
  c.advance(3,5).unwrap();assert_eq!((c.block,c.step,c.interval),(1,1,15));
  let p=c.position();
  for _ in 0..14{c.advance(3,1).unwrap();}
  assert!(c.position()>p);assert_eq!((c.block,c.step,c.interval),(1,15,15));
  c.advance(3,1).unwrap();assert_eq!((c.block,c.step,c.interval),(2,1,3));
 }
 #[test]fn regular_cursor_matches_fixed_age(){
  for n in 1..=12{let mut c=Cursor::from_regular_age(0,n).unwrap();
   for age in 1..100{c.advance(n,1).unwrap();
    assert_eq!(c,Cursor::from_regular_age(age,n).unwrap());
   }
  }
 }
 #[test]fn new_slow_move_and_finish(){
  let mut c=Cursor::from_regular_age(0,3).unwrap();
  for _ in 0..15{c.advance(3,5).unwrap();}
  assert!(c.finished(1));assert!(!c.finished(2));
 }
}
''',encoding="utf-8")
edit("src/lib.rs",lambda s:rep(s,"#[allow(dead_code)] mod original_animation_playback;","#[allow(dead_code)] mod original_animation_playback;\n#[allow(dead_code)] mod original_animation_clock_live;"))
# Existing TimeShift and Itu applications share the native timed-mode lifecycle.
# Keep the existing status counter and trigger conditions for other consumers.
edit("src/enchant.rs",lambda s:rep(s,"pub slow:u32,","pub slow:u32,pub(crate) native_clock:crate::original_animation_clock_live::Effects,"))
def mythic(s):
 s=rep(s,'b.status.slow=frames(&e,"SlowFrames",360.);','b.status.slow=frames(&e,"SlowFrames",crate::original_animation_clock_live::TIME_SHIFT_FRAMES as f32);b.status.native_clock.start_time_shift();')
 return rep(s,"dec(&mut a.status.slow);","dec(&mut a.status.slow);if a.status.slow==0{a.status.native_clock.expire_time_shift();}")
edit("src/mythic_extra.rs",mythic)
def boss(s):
 s=rep(s,'ticks(p,"SlowFrames",240.)','ticks(p,"SlowFrames",crate::original_animation_clock_live::ITU_FRAMES as f32)')
 s=rep(s,'b.status.slow=t;b.status.boss.no_fall=t;','b.status.slow=t;b.status.native_clock.start_itu();b.status.boss.no_fall=t;')
 # Extend the existing real hit test, preserving the original conditions.
 s=rep(s,'assert_eq!(b.status.slow,240);assert!(!can_throw(a,b));','assert_eq!(b.status.slow,240);assert_eq!(b.status.native_clock.multiplier(),5);assert_eq!(b.status.native_clock.source(),Some(crate::original_animation_clock_live::SlowSource::Itu));assert!(!can_throw(a,b));')
 return s
edit("src/boss.rs",boss)
def clock(s):
 s=rep(s,"struct Clock{window:Window,age:u32,from:f32,to:f32}","struct Clock{window:Window,age:u32,from:f32,to:f32,native_cursor:Option<crate::original_animation_clock_live::Cursor>}")
 s=rep(s,"Self{window,age:0,from:p,to:p}","Self{window,age:0,from:p,to:p,native_cursor:None}")
 s=rep(s,"pub(crate) fn done(self)->bool{self.age as f64+1e-8>=self.window.duration()}",
 r'''pub(crate) fn native_cursor(self)->Option<crate::original_animation_clock_live::Cursor>{self.native_cursor}
 pub(crate) fn native_base(self)->Option<u32>{
  let m=self.window.mid;
  (m.is_finite()&&m>=1.&&m<=65536.&&m.fract()==0.).then_some(m as u32)
 }
 pub(crate) fn advance_native(&mut self,multiplier:u32){
  let base=self.native_base().expect("verified integer native window");
  let mut c=self.native_cursor.unwrap_or_else(||crate::original_animation_clock_live::Cursor::from_regular_age(self.age,base).expect("native interval"));
  c.advance(base,multiplier).expect("bounded verified multiplier");
  self.from=self.to;self.age=self.age.saturating_add(1);
  self.to=(2.*(self.window.first as f64+c.position().min((self.window.end-self.window.first) as f64))) as f32;
  self.native_cursor=Some(c);
 }
 pub(crate) fn done(self)->bool{
  self.native_cursor.map_or_else(||self.age as f64+1e-8>=self.window.duration(),|c|c.finished(self.window.end-self.window.first))
 }''')
 s=rep(s,"if self.age==0||self.done()||spec.first_frame<1||spec.midframes<0{return None}","if self.native_cursor.is_some()||self.age==0||self.done()||spec.first_frame<1||spec.midframes<0{return None}")
 return s
edit("src/combat_timing.rs",clock)
def regular(s):
 s=rep(s,"pub(crate) age:u32,pub(crate) last_world_root:f32,","pub(crate) age:u32,pub(crate) last_world_root:f32,live_phase:Option<(u32,crate::original_animation_clock_live::Cursor)>,")
 s=rep(s,"looped:s.looped,age:0,last_world_root}","looped:s.looped,age:0,last_world_root,live_phase:None}")
 s=rep(s,"let (buffer,step)=crate::original_orientation_loop::phase(age,self.interval,self.frames.len(),self.first,self.looped)?;\n  let w=crate::original_animation_playback::SampleWeights::at(self.interval,step)?;",
 "let (buffer,step,interval)=self.phase(age)?;\n  let w=crate::original_animation_playback::SampleWeights::at(interval,step)?;")
 s=rep(s,"pub(crate) fn reported_index(&self,age:u32)->i32{\n  let counter=crate::original_orientation_loop::phase(age,self.interval,self.frames.len(),self.first,self.looped).map(|(b,_)|b.counter_after as i32).unwrap_or(0);",
 r'''fn phase(&self,age:u32)->Option<(crate::original_orientation_loop::Buffer,u32,u32)>{
  if let Some((at,c))=self.live_phase.filter(|(at,_)|*at==age){
   let _=at;
   if c.step==0||self.looped{return None}
   let b=crate::original_orientation_loop::next_buffer(c.block as usize,self.frames.len(),self.first,false)?;
   return Some((b,c.step-1,c.interval))
  }
  let (b,k)=crate::original_orientation_loop::phase(age,self.interval,self.frames.len(),self.first,self.looped)?;
  Some((b,k,self.interval))
 }
 pub(crate) fn with_clock(mut self,clock:crate::combat_timing::Clock)->Option<Self>{
  self.live_phase=clock.native_cursor().map(|c|(clock.age(),c));
  if clock.age()!=0{self.phase(clock.age())?;}
  Some(self)
 }
 pub(crate) fn reported_index(&self,age:u32)->i32{
  let counter=self.phase(age).map(|(b,_,_)|b.counter_after as i32).unwrap_or(0);''')
 s=rep(s,"pub(crate) fn finished(&self)->bool{!self.looped&&self.age>=self.duration()}",
 "pub(crate) fn finished(&self)->bool{!self.looped&&self.live_phase.filter(|(at,_)|*at==self.age).map_or_else(||self.age>=self.duration(),|(_,c)|c.finished(self.frames.len()-2))}")
 return s
edit("src/original_regular_transition.rs",regular)
def physics(s):
 s=rep(s,"if !matches!(a.facing,1.0|-1.0)||a.reaction.is_some()||a.status.slow!=0||a.status.stun!=0||a.hp<=0.||",
 "if !matches!(a.facing,1.0|-1.0)||a.reaction.is_some()||(a.status.slow!=0&&!a.status.native_clock.time_shift())||a.status.stun!=0||a.hp<=0.||")
 s=rep(s,"let (spec,anchor)=regular_entry_spec(a,lib)?;\n let age=a.anim.source_clock()?.age();",
 "let (spec,anchor)=regular_entry_spec(a,lib)?;\n let clock=a.anim.source_clock()?;let age=clock.age();\n if a.status.slow!=0&&clock.native_cursor().is_none(){return None}")
 s=rep(s,"if let Some(r)=&a.motion.native_regular{if age>=r.age&&age<=r.duration(){return Some(r.clone())}}",
 "if let Some(r)=&a.motion.native_regular{if age>=r.age{if let Some(v)=r.clone().with_clock(clock){return Some(v)}}}")
 s=rep(s,"crate::original_regular_transition::Regular::prepare_oriented(a.clip(),spec,anchor,old,prev,a.facing as i32,selector)",
 "crate::original_regular_transition::Regular::prepare_oriented(a.clip(),spec,anchor,old,prev,a.facing as i32,selector)?.with_clock(clock)")
 s=rep(s,"pub(crate) fn prepare_event_step(a:&mut Actor,lib:&Library){",
 r'''pub(crate) fn can_start_native_clock(a:&Actor,lib:&Library)->bool{
  let Some(c)=a.anim.source_clock()else{return false};
  let Some((spec,_))=regular_entry_spec(a,lib)else{return false};
  if c.native_base()!=spec.midframes.checked_add(1)||c.native_base().is_none(){return false}
  if c.native_base().and_then(|b|b.checked_mul(a.status.native_clock.multiplier())).is_none_or(|n|n==0||n>65536){return false}
  let same=state_clip_same(a,a.clip())&&a.motion.sampled_source==source_move(a)&&a.motion.sampled_action==Some(a.anim.action);
  if c.age()==0{return a.motion.kinematic.is_some()&&a.motion.previous_world.is_some()}
  same&&a.motion.native_regular.as_ref().is_some_and(|r|r.age==c.age())
 }
 pub(crate) fn prepare_event_step(a:&mut Actor,lib:&Library){''')
 return s
edit("src/physics.rs",physics)
def live_tests(s):
 return s+r'''
#[cfg(test)]mod native_time_shift_integration_tests{
 use super::*;
 #[test]fn time_shift_buffer_and_combat_index_share_one_cursor(){
  use crate::assets::{ClipDb,Library};
  let mut db:ClipDb=serde_json::from_str(include_str!("../assets/fight/clips.json")).unwrap();
  crate::equipment::add_clips(&mut db);crate::ragdoll::add_clips(&mut db);
  let lib=Library{db,pages:vec![],bg:Handle::default(),front:Handle::default()};
  let mut a=Actor::new(0.,1.,crate::inventory::Weapon::Fists);
  for _ in 0..2{advance(&mut a,true,&lib);capture(&mut a,&lib);}
  a.anim.set(Move::Punch);
  let w=crate::combat_timing::window(&a,&lib).unwrap();a.anim.begin_source(w);
  let c=a.anim.clock.as_mut().unwrap();c.advance(true);a.anim.tick=c.tick();
  prepare_event_step(&mut a,&lib);advance(&mut a,true,&lib);capture(&mut a,&lib);
  assert!(a.motion.native_regular.is_some());
  a.status.slow=360;a.status.native_clock.start_time_shift();
  assert!(can_start_native_clock(&a,&lib));
  let base=a.anim.source_clock().unwrap().native_base().unwrap();
  let mut saw_slow=false;let mut saw_restored=false;let mut previous=0.;
  // The expiry must not truncate an already generated slow buffer.
  for _ in 0..200{
   if native_regular_finished(&a)||a.anim.source_clock().unwrap().done(){break}
   let speed=a.status.native_clock.multiplier();
   let c=a.anim.clock.as_mut().unwrap();c.advance_native(speed);a.anim.tick=c.tick();
   let phase=c.native_cursor().unwrap();
   assert!(phase.position()>=previous);previous=phase.position();
   prepare_event_step(&mut a,&lib);
   let i=native_event_index(&a).expect("planned native index during TimeShift");
   let expected=(i-1).max(0) as f32;
   assert_eq!(crate::combat::frame_span(&a,true),(expected,expected));
   advance(&mut a,true,&lib);capture(&mut a,&lib);
   let r=a.motion.native_regular.as_ref().expect("consumed native buffer during TimeShift");
   assert_eq!(r.reported_index(r.age),i);
   assert_eq!(sampled_move_frame(&a),Some(expected));
   if phase.interval==base*5&&!saw_slow{
    saw_slow=true;
    a.status.slow=1;
    crate::mythic_extra::tick(&mut a);
    assert_eq!(a.status.slow,0);assert_eq!(a.status.native_clock.multiplier(),1);
   }else if saw_slow&&phase.interval==base{saw_restored=true;break}
  }
  assert!(saw_slow&&saw_restored);
 }
}
'''
edit("src/physics.rs",live_tests)
def core(s):
 return rep(s,'let c=a.anim.clock.as_mut().expect("source clock");\n  if c.done()||native_finished{true}else{c.advance(run);a.anim.tick=c.tick();false}',
 r'''let native_clock=a.anim.source_clock().is_some_and(|c|c.native_cursor().is_some())||
   (a.status.native_clock.time_shift()&&physics::can_start_native_clock(a,lib));
  let multiplier=a.status.native_clock.multiplier();
  let c=a.anim.clock.as_mut().expect("source clock");
  if c.done()||native_finished{true}else{
   if native_clock{c.advance_native(multiplier);}else{c.advance(run);}
   a.anim.tick=c.tick();false
  }''')
edit("src/core.rs",core)
report={"native_sha256":SHA,"source_xml":xp,"source_xml_sha256":hashlib.sha256(raw).hexdigest(),
 "source_perk":perk.get("Name"),"source_action":dict(action.attrib),"source_duration":int(settings.get("SlowFrames")),
 "live_scope":"Existing TimeShift and Itu hit application/expiry; guarded ordinary standard-rig nonlooped native transition only; multiplier latched when next triple is generated",
 "slow_model_catalog":{"perks":catalog["perk_count"],"triggers":catalog["trigger_count"],"actions":catalog["action_count"],"file":"analysis/original_slow_model_catalog.json"},
 "native_float_conversion":"FCVTZS from evaluated f32, reject nonpositive, +infinity maps to INT_MIN; 1 clears",
 "owner_propagation":"Verified native root pointer and registered dependent-controller update; Rust adapter and unit tests, actual model list not yet connected",
 "additional_regions":[{"address":hex(a),"length":n,"sha256":h} for a,n,h in regions],
 "shared_clock":["canonical pose coordinate","native Regular sample weights and buffer index","planned native attack/guard/audio index","consumed sampled frame for AI"],
 "tests":["selector lifecycle and rule restoration","buffer refill and expiry","baseline cursor equivalence","slow entry and completion","live native pose, combat index and AI sampled frame across TimeShift expiry"],
 "limitations":["Existing TimeShift and Itu trigger paths are port magic-hit approximations, not the complete native condition interpreter","Other SlowModel trigger trees and template chains are extracted but not executed; no invented conditions","Rule selector tested but excluded trial rule producers not enabled","Dependent-model runtime list, full expression evaluation, special buffer paths, and actual device parity not established","Tests and Android build pending"]}
(R/"analysis/native_animation_clock_live_report.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
print("Native SlowModel:",catalog["perk_count"],"perks,",catalog["trigger_count"],"triggers,",catalog["action_count"],"actions; TimeShift and Itu bound; FCVTZS and owner propagation kernels verified")
