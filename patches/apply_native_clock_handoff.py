#!/usr/bin/env python3
"""General owner clock handoff. No new perk, special rule or Chaos activation.

A mode request can occur after pose preflight but before physical consumption.
Preserve the current buffer, and read the effective owner multiplier only at
the next refill, including FromRules and generic FromPerk requests.
"""
import os,json,hashlib,struct,zipfile
from pathlib import Path
R=Path(os.environ.get("PROJECT_DIR",".")).resolve()
SHA="989303f321fc6abfc8dc4e7a15fb348b5038adc2a042b93aa7f7d36de98ed4d9"
p=Path(os.environ["RF_ORIGINAL_APK"])
if p.is_dir():
 apks=list(p.glob("*.apk"));assert len(apks)==1;p=apks[0]
with zipfile.ZipFile(p) as z:
 native=z.read("lib/arm64-v8a/libil2cpp.so")
 assert hashlib.sha256(native).hexdigest()==SHA
ph=struct.unpack_from("<Q",native,32)[0];es,ct=struct.unpack_from("<HH",native,54)
def read(a,n):
 for i in range(ct):
  k,fl,o,v,_,fs,_,_=struct.unpack_from("<IIQQQQQQ",native,ph+i*es)
  if k==1 and fl&1 and v<=a and a+n<=v+fs:return native[o+a-v:o+a-v+n]
 raise ValueError(hex(a))
regions=[
 (0x33a6ee0,0xd4,"48594a6a606e073bc4ca749cdae7736b677a1d72cc31d966d17b783a5db53a05"),
 (0x33a6020,0x180,"1e6b413ea04a72327c1a4935267ef6406b3fdb4e6d67fd823665347659682df0"),
 (0x3480ae4,0x18,"1ccc287f7e6bab8110357785282d8cd1a068510cf0c764bf839ccf8ced0e2f54"),
 (0x348199c,0x244,"cd2b108831605419cec27596c155e27a58fb352258437282eb285f2a4a9b635d"),
]
for a,n,h in regions:assert hashlib.sha256(read(a,n)).hexdigest()==h,hex(a)
# Setter writes only the future multiplier and reciprocal, and never
# overwrites the generated queue/counter. The refill obtains the owner
# value again and multiplies it by (MidFrames + 1).
opcodes={
 0x3480ae4:0x1e220020,0x3480aec:0x1e201820,
 0x3480af0:0xb9014401,0x3480af4:0xbd011000,
 0x347cfcc:0xb9014660,0x347cfd0:0x1e201820,
 0x347d050:0x110006e9,0x347d054:0x1b097f01,
 0x347d1dc:0x6b08027f,0x347d1e0:0x1a9fa7e0,
}
for a,w in opcodes.items():assert struct.unpack("<I",read(a,4))[0]==w,hex(a)
def call_target(a):
 w,=struct.unpack("<I",read(a,4));assert w>>26==0x25
 i=w&0x3ffffff
 if i&0x2000000:i-=0x4000000
 return a+i*4
assert call_target(0x347cfc0)==0x339a634
assert call_target(0x347d060)==0x2fd6428
assert call_target(0x3481a2c)==0x347d164
assert call_target(0x3481b6c)==0x347cf30
del native
def rep(s,a,b):
 n=s.count(a)
 if n!=1:raise RuntimeError(f"Expected one anchor, found {n}: {a[:160]!r}")
 return s.replace(a,b,1)
def edit(path,fn):
 p=R/path;s=p.read_text(encoding="utf-8");v=fn(s);assert v!=s,path;p.write_text(v,encoding="utf-8")
def effects(s):
 # time_shift() remains the compatibility query for the three migrated
 # SlowModel producers. The animation clock must NOT depend on their IDs.
 s=rep(s,"pub(crate) fn time_shift(self)->bool{self.source.is_some()}",
  r'''pub(crate) fn time_shift(self)->bool{self.source.is_some()}
 /// A root mode or inherited owner value drives the common clock,
 /// independent of the legacy ability countdown and SlowSource enum.
 pub(crate) fn requires_cursor(self)->bool{
  self.multiplier()!=1||self.source.is_some()
 }''')
 return s+r'''
#[cfg(test)]mod common_mode_tests{
 use super::*;
 #[test]fn generic_rule_perk_and_dependent_requests_share_effective_clock(){
  let mut root=Effects::default();assert!(!root.requires_cursor());
  root.request_rule(2);assert!(root.requires_cursor());assert_eq!(root.source(),None);
  root.request_evaluated(3.2,false,false);assert_eq!(root.multiplier(),3);
  root.request_rule(7);assert_eq!(root.multiplier(),3);
  let mut child=Effects::default();child.inherit_owner(root);
  assert!(child.requires_cursor());assert_eq!(child.multiplier(),3);
  child.request_evaluated(500.,false,false);assert_eq!(child.multiplier(),3);
  root.request_evaluated(1.7,false,false);assert_eq!(root.multiplier(),7);
  child.inherit_owner(root);assert_eq!(child.multiplier(),7);
  root.request_rule(1);child.inherit_owner(root);
  assert!(!root.requires_cursor()&&!child.requires_cursor());
 }
 #[test]fn refill_is_atomic_when_interval_exceeds_port_safety_bound(){
  let mut c=Cursor::from_regular_age(1,3).unwrap();
  // Invalid future request does not invalidate already queued samples.
  c.advance(3,u32::MAX).unwrap();c.advance(3,u32::MAX).unwrap();
  assert_eq!((c.block,c.step,c.interval),(0,3,3));
  let before=c;assert_eq!(c.advance(3,u32::MAX),None);
  assert_eq!(c,before);
  c.advance(3,5).unwrap();assert_eq!((c.block,c.step,c.interval),(1,1,15));
 }
 #[test]
 fn timed_override_expiry_preserves_owner_and_child_queues() {
  let mut owner=Effects::default();
  owner.request_rule(2);
  let mut child=Effects::default();
  child.inherit_owner(owner);
  let mut owner_cursor=Cursor::from_regular_age(0,3).unwrap();
  let mut child_cursor=owner_cursor;
  owner_cursor.advance(3,owner.multiplier()).unwrap();
  child_cursor.advance(3,child.multiplier()).unwrap();

  assert!(owner.start_freeze_for(3.2,6));
  owner.request_rule(7);
  for _ in 0..6 {
   owner.update_lifetime();
   child.inherit_owner(owner);
   owner_cursor.advance(3,owner.multiplier()).unwrap();
   child_cursor.advance(3,child.multiplier()).unwrap();
   assert_eq!(owner_cursor,child_cursor);
  }
  assert_eq!(owner_cursor,Cursor{block:1,step:1,interval:9});

  assert_eq!(owner.update_lifetime(),Some(0));
  child.inherit_owner(owner);
  assert_eq!(owner.multiplier(),7);
  assert_eq!(child.multiplier(),7);
  for step in 2..=9 {
   owner_cursor.advance(3,owner.multiplier()).unwrap();
   child_cursor.advance(3,child.multiplier()).unwrap();
   assert_eq!(owner_cursor,Cursor{block:1,step,interval:9});
   assert_eq!(owner_cursor,child_cursor);
  }
  owner_cursor.advance(3,owner.multiplier()).unwrap();
  child_cursor.advance(3,child.multiplier()).unwrap();
  assert_eq!(owner_cursor,Cursor{block:2,step:1,interval:21});
  assert_eq!(owner_cursor,child_cursor);
 }
}
'''
edit("src/original_animation_clock_live.rs",effects)
def timing(s):
 s=rep(s,'''pub(crate) fn advance_native(&mut self,multiplier:u32){
  let base=self.native_base().expect("verified integer native window");
  let mut c=self.native_cursor.unwrap_or_else(||crate::original_animation_clock_live::Cursor::from_regular_age(self.age,base).expect("native interval"));
  c.advance(base,multiplier).expect("bounded verified multiplier");
  self.from=self.to;self.age=self.age.saturating_add(1);
  self.to=(2.*(self.window.first as f64+c.position().min((self.window.end-self.window.first) as f64))) as f32;
  self.native_cursor=Some(c);
 }''',r'''/// Consume exactly one native buffer sample. A Rust safety rejection at
 /// a new refill does not rewind the pose, advance age, or panic.
 /// Shipped source multipliers are within the existing sample-size bound.
 pub(crate) fn advance_native(&mut self,multiplier:u32)->bool{
  let Some(base)=self.native_base()else{self.from=self.to;return false};
  let Some(mut c)=self.native_cursor.or_else(||crate::original_animation_clock_live::Cursor::from_regular_age(self.age,base))else{self.from=self.to;return false};
  if c.advance(base,multiplier).is_none(){self.from=self.to;return false}
  self.from=self.to;self.age=self.age.saturating_add(1);
  self.to=(2.*(self.window.first as f64+c.position().min((self.window.end-self.window.first) as f64))) as f32;
  self.native_cursor=Some(c);true
 }''')
 return s+r'''
#[cfg(test)]mod common_clock_safety_tests{
 use super::*;
 #[test]fn rejected_refill_keeps_age_pose_and_span_then_recovers(){
  let mut c=Clock::new(Window{first:1,end:20,mid:3.});
  assert!(c.advance_native(1));assert!(c.advance_native(u32::MAX));assert!(c.advance_native(u32::MAX));
  let before=c;
  assert!(!c.advance_native(u32::MAX));
  assert_eq!(c.age(),before.age());assert_eq!(c.tick(),before.tick());
  assert_eq!(c.native_cursor(),before.native_cursor());
  assert_eq!(c.span(true),(before.to,before.to));
  assert!(c.advance_native(5));assert_eq!(c.native_cursor().unwrap().interval,15);
 }
}
'''
edit("src/combat_timing.rs",timing)
def physics(s):
 s=rep(s,"(a.status.slow!=0&&!a.status.native_clock.time_shift())",
  "(a.status.slow!=0&&!a.status.native_clock.requires_cursor())")
 # The previous code dropped a valid planned/consumed buffer if a hit
 # or ability set status.slow in the middle of the same physical step.
 # Plain clock age still represents the previously generated regular
 # queue, even when the owner has just received a new multiplier.
 s=rep(s," if a.status.slow!=0&&clock.native_cursor().is_none(){return None}\n","")
 s=rep(s,"pub(crate) fn prepare_event_step(a:&mut Actor,lib:&Library){",
 r'''/// Shared entry point for ordinary source clocks. Keep an existing
 /// cursor after the final override is cleared, until the move ends.
 /// The next refill consults the effective multiplier, not ability ID.
 pub(crate) fn advance_actor_source(a:&mut Actor,lib:&Library,run:bool,native_finished:bool)->bool{
  let use_native=a.anim.source_clock().is_some_and(|c|c.native_cursor().is_some())||
   (a.status.native_clock.requires_cursor()&&can_start_native_clock(a,lib));
  let multiplier=a.status.native_clock.multiplier();
  let c=a.anim.clock.as_mut().expect("source clock");
  if c.done()||native_finished{return true}
  if use_native{let _=c.advance_native(multiplier);}else{c.advance(run);}
  a.anim.tick=c.tick();false
 }
 pub(crate) fn prepare_event_step(a:&mut Actor,lib:&Library){''')
 return s+r'''
#[cfg(test)]mod common_clock_handoff_tests{
 use super::*;
 fn library()->Library{
  let mut db:crate::assets::ClipDb=serde_json::from_str(include_str!("../assets/fight/clips.json")).unwrap();
  crate::equipment::add_clips(&mut db);crate::ragdoll::add_clips(&mut db);
  Library{db,pages:vec![],bg:Handle::default(),front:Handle::default()}
 }
 fn actor(lib:&Library,facing:f32)->Actor{
  let mut a=Actor::new(0.,facing,crate::inventory::Weapon::Fists);
  for _ in 0..2{advance(&mut a,true,lib);capture(&mut a,lib);}
  a.anim.set(Move::Punch);
  let w=crate::combat_timing::window(&a,lib).unwrap();
  a.anim.begin_source(w);
  a
 }
 fn consume(a:&mut Actor,lib:&Library)->i32{
  prepare_event_step(a,lib);
  let i=native_event_index(a).expect("verified native source frame");
  assert_eq!(crate::combat::frame_span(a,true),((i-1).max(0) as f32,(i-1).max(0) as f32));
  advance(a,true,lib);capture(a,lib);
  let r=a.motion.native_regular.as_ref().expect("native regular pose preserved");
  assert_eq!(r.reported_index(r.age),i);i
 }
 #[test]fn rule_only_and_generic_perk_override_reach_real_pose_clock(){
  let lib=library();
  for facing in [1.,-1.]{
   let mut a=actor(&lib,facing);
   a.status.native_clock.request_rule(2);
   assert_eq!(a.status.native_clock.source(),None);
   assert_eq!(a.status.slow,0);
   assert!(can_start_native_clock(&a,&lib));
   assert!(!advance_actor_source(&mut a,&lib,true,false));
   let base=a.anim.source_clock().unwrap().native_base().unwrap();
   let cursor=a.anim.source_clock().unwrap().native_cursor().unwrap();
   assert_eq!((cursor.step,cursor.interval),(1,base*2));
   consume(&mut a,&lib);
   a.status.native_clock.request_evaluated(5.,false,false);
   a.status.native_clock.request_rule(3);
   for _ in 1..base*2{
    assert!(!advance_actor_source(&mut a,&lib,true,false));
    assert_eq!(a.anim.source_clock().unwrap().native_cursor().unwrap().interval,base*2);
    consume(&mut a,&lib);
   }
   assert!(!advance_actor_source(&mut a,&lib,true,false));
   assert_eq!(a.anim.source_clock().unwrap().native_cursor().unwrap().interval,base*5);
   consume(&mut a,&lib);
   a.status.native_clock.request_evaluated(1.,false,false);
   assert_eq!(a.status.native_clock.multiplier(),3);
   for _ in 1..base*5{
    assert!(!advance_actor_source(&mut a,&lib,true,false));
    assert_eq!(a.anim.source_clock().unwrap().native_cursor().unwrap().interval,base*5);
    consume(&mut a,&lib);
   }
   assert!(!advance_actor_source(&mut a,&lib,true,false));
   assert_eq!(a.anim.source_clock().unwrap().native_cursor().unwrap().interval,base*3);
   consume(&mut a,&lib);
   a.status.native_clock.request_rule(1);
   for _ in 1..base*3{
    assert!(!advance_actor_source(&mut a,&lib,true,false));consume(&mut a,&lib);
   }
   assert!(!advance_actor_source(&mut a,&lib,true,false));
   assert_eq!(a.anim.source_clock().unwrap().native_cursor().unwrap().interval,base);
   consume(&mut a,&lib);
  }
 }
 #[test]fn slow_request_after_event_preflight_does_not_drop_the_current_pose(){
  let lib=library();let mut a=actor(&lib,1.);
  assert!(!advance_actor_source(&mut a,&lib,true,false));
  assert!(a.anim.source_clock().unwrap().native_cursor().is_none());
  prepare_event_step(&mut a,&lib);
  let index=native_event_index(&a).expect("planned ordinary frame");
  // Same ordering as a Freeze action dispatched between preflight and
  // advance(): a live status change, but no replacement of the move.
  a.status.slow=240;a.status.native_clock.start_itu_for(240);
  advance(&mut a,true,&lib);capture(&mut a,&lib);
  let r=a.motion.native_regular.as_ref().expect("existing buffer must survive");
  assert_eq!(r.reported_index(r.age),index);
  assert!(can_start_native_clock(&a,&lib));
  let base=a.anim.source_clock().unwrap().native_base().unwrap();
  for _ in 1..base{
   assert!(!advance_actor_source(&mut a,&lib,true,false));
   let c=a.anim.source_clock().unwrap().native_cursor().unwrap();
   assert_eq!(c.interval,base);consume(&mut a,&lib);
  }
  assert!(!advance_actor_source(&mut a,&lib,true,false));
  let c=a.anim.source_clock().unwrap().native_cursor().unwrap();
  assert_eq!((c.step,c.interval),(1,base*5));consume(&mut a,&lib);
 }
}
'''
edit("src/physics.rs",physics)
def core(s):
 return rep(s,'''let native_clock=a.anim.source_clock().is_some_and(|c|c.native_cursor().is_some())||
   (a.status.native_clock.time_shift()&&physics::can_start_native_clock(a,lib));
  let multiplier=a.status.native_clock.multiplier();
  let c=a.anim.clock.as_mut().expect("source clock");
  if c.done()||native_finished{true}else{
   if native_clock{c.advance_native(multiplier);}else{c.advance(run);}
   a.anim.tick=c.tick();false
  }''',"physics::advance_actor_source(a,lib,run,native_finished)")
edit("src/core.rs",core)
def child(s):
 # Once a child has a generated cursor, a rejected future interval must
 # not fall through to the legacy tick increment in step_children.
 s=rep(s,"  if base.checked_mul(multiplier).is_none_or(|n|n==0||n>65536){return false}\n","")
 s=rep(s,"  if !a.anim.clock.is_some_and(|c|c.matches(w,a.anim.tick)){\n   if a.anim.tick!=(first*2) as u32{return false}",
  "  if !a.anim.clock.is_some_and(|c|c.matches(w,a.anim.tick)){\n   if base.checked_mul(multiplier).is_none_or(|n|n==0||n>65536){return false}\n   if a.anim.tick!=(first*2) as u32{return false}")
 return rep(s,"if !c.done(){c.advance_native(multiplier);a.anim.tick=c.tick();}",
  "if !c.done(){let _=c.advance_native(multiplier);a.anim.tick=c.tick();}")
edit("src/boss191.rs",child)
report={"native_sha256":SHA,"regions":[{"address":hex(a),"length":n,"sha256":h} for a,n,h in regions],
 "checked_opcodes":{hex(a):hex(w) for a,w in opcodes.items()},
 "verified_behavior":["setter stores multiplier and reciprocal without replacing buffer",
 "refill refreshes root owner multiplier before allocating (MidFrames+1)*multiplier samples",
 "queued sample availability compares cursor against generated queue length",
 "FromRules and generic FromPerk drive the same ordinary cursor as existing migrated SlowModel producers"],
 "live_changes":["core::animate delegates to shared advance_actor_source",
 "preserve ordinary prepared pose if slow is activated between event preflight and physical consumption",
 "dependent child does not fall back to legacy tick for an already active cursor at rejected refill",
 "bounded Rust safety rejection leaves current pose and clock age unchanged"],
 "regression_tests":5,
 "limitations":["Ordinary grounded standard-rig eligible source transitions and existing registered assistant children only",
 "No excluded rule/trial producer or new Chaos action enabled",
 "The 65536-sample bound is Rust safety behavior, not claimed native parity",
 "Special NoInterpolationFrames, direct reactions, arbitrary dependent rig transitions and other native controller branches still need recovery",
 "CI and on-device frame comparisons not verified"]}
(R/"analysis/native_clock_handoff_report.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
print("Common native animation clock: all effective modes, buffer handoff after event preflight, safe refill and dependent continuation; five Rust tests")
