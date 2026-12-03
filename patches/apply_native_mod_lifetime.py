#!/usr/bin/env python3
"""Bind the recovered native modifier age/cleanup order to the live SlowModel
pair already supported by the port. No speculative execution of missing perks."""
import os, json, hashlib, struct, zipfile, xml.etree.ElementTree as ET
from pathlib import Path
R=Path(os.environ.get("PROJECT_DIR",".")).resolve()
SHA="989303f321fc6abfc8dc4e7a15fb348b5038adc2a042b93aa7f7d36de98ed4d9"
p=Path(os.environ["RF_ORIGINAL_APK"])
if p.is_dir():
 apks=list(p.glob("*.apk"));assert len(apks)==1;p=apks[0]
with zipfile.ZipFile(p) as z:
 elf=z.read("lib/arm64-v8a/libil2cpp.so")
 raw=z.read("assets/sfml_data/mod/gamedata/perks.xml")
assert hashlib.sha256(elf).hexdigest()==SHA
ph=struct.unpack_from("<Q",elf,32)[0];es,ct=struct.unpack_from("<HH",elf,54)
def read(a,n):
 for i in range(ct):
  k,fl,o,v,_,fs,_,_=struct.unpack_from("<IIQQQQQQ",elf,ph+i*es)
  if k==1 and fl&1 and v<=a and a+n<=v+fs:return elf[o+a-v:o+a-v+n]
 raise ValueError(hex(a))
regions=[
 (0x3273fe4,0x114,"ed85fbe588634dc791adb990f848b7d9bf964cdb01c7e791d0edfcab32bdd55b"),
 (0x32740f8,0x504,"8c0f845bd4b408c9a1b265f2809641b155f1c4952c7c56e8344c31fa9679158f"),
 (0x3273b9c,0xbc,"0ddf9566dbb908232d9a540958a941ee5e53496732f4381fbd6e287683289651"),
 (0x3273c58,0x1c8,"88ee600b7e2d58eba6726217a3709536f8f3a8e7aadb775ec62b0a42aa99b147"),
 (0x3273674,0x90,"3851aefa757275dcf1bed202400df5cb865a2a9a4a4a2735a1b28e97736c9cb6"),
 (0x3458900,0x78,"cef512956f3248110c07dcd6f00c37eabb03b741e2a04157781001e8ef1f650e"),
 (0x3271bb0,0x150,"c1f8af30fca75afd140f238850dc86cfdf748bfca53d11b24ab468b60a50cba8"),
 (0x3464a30,4,"110f46b5b35c069160560c6ad6786f647dd44e8760a52a46fc22dbbcd7630b91"),
 (0x32c3298,0x18c,"943b230f1202a346d1dddd46c3df1ab654b63a8ec28e52afd06359fb00ebaeba"),
]
for a,n,h in regions:assert hashlib.sha256(read(a,n)).hexdigest()==h,hex(a)
def call(a,target):
 w=struct.unpack("<I",read(a,4))[0];assert w>>26==0x25
 imm=w&0x3ffffff
 if imm&0x2000000:imm-=0x4000000
 assert a+4*imm==target
call(0x32740a4,0x32740f8)
call(0x3273c20,0x32740f8)
call(0x32742c4,0x3273674)
call(0x32743a0,0x3273c58)
call(0x32745b4,0x345723c)
assert struct.unpack("<I",read(0x32740b0,4))[0]==0xb90032a8
del elf
root=ET.fromstring(raw)
clear=root.find(".//Perk[@Name='EndStanceClear']")
assert clear is not None
assert any(t.find("Events/RoundStageStart[@Name='EndStance']") is not None and
 t.find("Actions/ClearMods") is not None for t in clear.findall("Trigger"))
ts=root.find(".//Perk[@Name='PERK_TIME_SHIFT_SET_TIME_SHIFTER']")
itu=root.find(".//Perk[@Name='PERK_ITU_PURPLE_CUT']")
for perk,name in [(ts,"IsSlowedDown"),(itu,"ItuCutSlowed")]:
 assert perk is not None and perk.get("Template")=="EndStanceClear"
 trig=next(t for t in perk.findall("Trigger") if t.find("Actions/SlowModel") is not None)
 slow=trig.find("Actions/SlowModel");icon=trig.find("Actions/ModIcon[@Name='"+name+"']")
 assert icon is not None and icon.get("Frames")==slow.get("Frames")=="_SlowFrames"
 assert icon.get("Player")==slow.get("Player")=="Enemy"
cooldown=next(t for t in ts.findall("Trigger") if t.find("Events/ModExpires[@Name='IsSlowedDown']") is not None)
assert cooldown.find("Actions/ModIcon[@Name='SlowedCD']").get("Frames")=="_CDFrames"
assert cooldown.find("Conditions/PerkStart") is not None
def rep(s,a,b):
 n=s.count(a)
 if n!=1:raise RuntimeError(f"Expected one anchor, found {n}: {a[:140]!r}")
 return s.replace(a,b,1)
def edit(path,fn):
 p=R/path;s=p.read_text(encoding="utf-8");v=fn(s);assert v!=s,path;p.write_text(v,encoding="utf-8")
(R/"src/original_mod_lifetime.rs").write_text(r'''//! DDLDDJPDPHJ::NAKIMBDKMKM (0x3273fe4) and FMNLFDBJFMC (0x3273b9c).
//! The original entry stores deletion flag at +0x10, age +0x30,
//! duration +0x34. Update is called before the age/flag test.
//! A separate cleanup pass can remove marked indefinite entries.
//! This is an entry lifetime kernel, not the complete global mod registry.
#[derive(Clone,Copy,Debug,PartialEq,Eq)]
pub(crate) struct Lifetime{age:i32,duration:i32,marked:bool}
impl Lifetime{
 pub(crate) fn new(duration:i32)->Self{Self{age:0,duration,marked:false}}
 pub(crate) fn mark(&mut self){self.marked=true;}
 /// The virtual update must have been executed by the caller.
 /// SlowModel's inherited update is a no-op (0x3464a30).
 /// True means invoke native-style finishing/removal, not increment age.
 pub(crate) fn after_update(&mut self)->bool{
  if self.duration<1{return false}
  if self.age>=self.duration||self.marked{return true}
  self.age=self.age.wrapping_add(1);false
 }
 pub(crate) fn cleanup_requested(self,force:bool)->bool{force||self.marked}
 /// Compatibility projection for existing UI/guard countdowns. The
 /// original checks the current age before increment, so age==duration
 /// is still live until the next modifier update.
 pub(crate) fn remaining(self)->u32{
  if self.duration<1{return 1}
  self.duration.saturating_sub(self.age).max(1) as u32
 }
}
#[cfg(test)]mod tests{
 use super::*;
 #[test]fn age_is_checked_before_increment(){
  let mut m=Lifetime::new(2);
  assert_eq!(m.remaining(),2);
  assert!(!m.after_update());assert_eq!(m.remaining(),1);
  assert!(!m.after_update());assert_eq!(m.remaining(),1);
  assert!(m.after_update());
 }
 #[test]fn marked_timed_and_indefinite_paths(){
  let mut timed=Lifetime::new(360);timed.mark();
  assert!(timed.after_update());
  let mut indefinite=Lifetime::new(0);
  for _ in 0..10{assert!(!indefinite.after_update());}
  assert!(!indefinite.cleanup_requested(false));
  assert!(indefinite.cleanup_requested(true));
  indefinite.mark();
  assert!(!indefinite.after_update());
  assert!(indefinite.cleanup_requested(false));
 }
}
''',encoding="utf-8")
edit("src/lib.rs",lambda s:rep(s,"#[allow(dead_code)] mod original_perk_predicates;","#[allow(dead_code)] mod original_perk_predicates;\nmod original_mod_lifetime;"))
def effects(s):
 s=rep(s,"dependent:Option<ClockValue>}","dependent:Option<ClockValue>,lifetime:Option<crate::original_mod_lifetime::Lifetime>,expired:Option<SlowSource>}")
 s=rep(s,"pub(crate) fn start_time_shift(&mut self){\n  if self.dependent.is_some(){return}\n  self.source=Some(SlowSource::TimeShift);",
 r'''pub(crate) fn start_time_shift(&mut self){self.start_time_shift_for(TIME_SHIFT_FRAMES);}
 pub(crate) fn start_time_shift_for(&mut self,frames:u32){
  if self.dependent.is_some(){return}
  self.expired=None;
  self.lifetime=Some(crate::original_mod_lifetime::Lifetime::new(frames.min(i32::MAX as u32) as i32));
  self.source=Some(SlowSource::TimeShift);''')
 s=rep(s,"pub(crate) fn start_itu(&mut self){\n  if self.dependent.is_some(){return}\n  self.source=Some(SlowSource::Itu);",
 r'''pub(crate) fn start_itu(&mut self){self.start_itu_for(ITU_FRAMES);}
 pub(crate) fn start_itu_for(&mut self,frames:u32){
  if self.dependent.is_some(){return}
  self.expired=None;
  self.lifetime=Some(crate::original_mod_lifetime::Lifetime::new(frames.min(i32::MAX as u32) as i32));
  self.source=Some(SlowSource::Itu);''')
 s=rep(s,"pub(crate) fn expire_time_shift(&mut self){\n  if self.source.take().is_some(){",
 r'''pub(crate) fn expire_time_shift(&mut self){
  self.lifetime=None;
  if self.source.take().is_some(){''')
 s=rep(s,"pub(crate) fn time_shift(self)->bool{self.source.is_some()}",
 r'''/// Return None for effects not managed by the recovered lifecycle.
 /// The existing coarse countdown remains for unsupported producers.
 pub(crate) fn update_lifetime(&mut self)->Option<u32>{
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
 }
 pub(crate) fn take_expired(&mut self)->Option<SlowSource>{self.expired.take()}
 pub(crate) fn time_shift(self)->bool{self.source.is_some()}''')
 s=rep(s,"self.source=None;\n  self.dependent=Some(owner.value());","self.source=None;\n  self.lifetime=None;\n  self.expired=None;\n  self.dependent=Some(owner.value());")
 return s+r'''
#[cfg(test)]mod native_mod_lifetime_live_tests{
 use super::*;
 #[test]fn registered_time_shift_and_itu_expire_after_native_age_check(){
  let mut e=Effects::default();e.request_rule(2);
  e.start_time_shift_for(2);
  assert_eq!(e.update_lifetime(),Some(1));assert_eq!(e.multiplier(),5);
  assert_eq!(e.update_lifetime(),Some(1));assert_eq!(e.multiplier(),5);
  assert_eq!(e.update_lifetime(),Some(0));assert_eq!(e.multiplier(),2);
  assert_eq!(e.take_expired(),Some(SlowSource::TimeShift));
  assert_eq!(e.take_expired(),None);
  e.start_itu_for(240);e.mark_managed();
  assert_eq!(e.multiplier(),5);assert!(e.flush_managed());
  assert_eq!(e.multiplier(),2);assert_eq!(e.take_expired(),Some(SlowSource::Itu));
  assert!(!e.flush_managed());
 }
 #[test]fn clear_is_deferred_and_dependents_do_not_store_a_second_lifetime(){
  let mut owner=Effects::default();owner.start_itu();
  let mut child=Effects::default();child.inherit_owner(owner);
  assert_eq!(child.update_lifetime(),None);assert_eq!(child.multiplier(),5);
  owner.mark_managed();assert_eq!(owner.multiplier(),5);
  assert!(owner.flush_managed());child.inherit_owner(owner);
  assert_eq!(child.multiplier(),1);assert_eq!(child.take_expired(),None);
 }
}
'''
edit("src/original_animation_clock_live.rs",effects)
def mythic(s):
 s=rep(s,"dec(&mut a.status.slow);if a.status.slow==0{a.status.native_clock.expire_time_shift();}",
 "if let Some(remaining)=a.status.native_clock.update_lifetime(){a.status.slow=remaining;}else{dec(&mut a.status.slow);}")
 s=rep(s,"b.status.native_clock.start_time_shift();","b.status.native_clock.start_time_shift_for(b.status.slow);")
 # Existing source-specific ability dispatch is retained. The XML pairs
 # the same-duration icon with the SlowModel and starts its cooldown when
 # the icon expires. Deliver that bounded event to the actual other actor.
 return s+r'''
/// Two-main-fighter adapter for the already migrated TimeShift producer.
/// Its original ModIcon and SlowModel have identical Frames. The complete
/// native icon registry and PerkStart interpreter remain separate work.
pub(crate) fn dispatch_slow_expiry(actors:&mut [Actor;2]){
 for i in 0..2{
  let event=actors[i].status.native_clock.take_expired();
  if event==Some(crate::original_animation_clock_live::SlowSource::TimeShift){
   if let Some(e)=active(&actors[1-i],Kind::TimeShift){
    let cooldown=frames(e,"CDFrames",360.);
    actors[1-i].status.extra.time.cooldown=cooldown;
   }
  }
 }
}
'''
edit("src/mythic_extra.rs",mythic)
edit("src/boss.rs",lambda s:rep(s,"b.status.native_clock.start_itu();","b.status.native_clock.start_itu_for(t);"))
edit("src/enchant.rs",lambda s:rep(s,"pub(crate) fn end_round(a:&mut Actor){a.status.mythic.revival=Default::default();}",
 "pub(crate) fn end_round(a:&mut Actor){a.status.mythic.revival=Default::default();a.status.native_clock.mark_managed();if a.status.native_clock.flush_managed(){a.status.slow=0;}let _=a.status.native_clock.take_expired();}"))
# Insert at the end of the actual per-fighter fixed enchantment tick block.
def core(s):
 needle='if bomb{f.vfx.bomb(now,Vec2::new(x,124.));}}'
 return rep(s,needle,needle+'\n  crate::mythic_extra::dispatch_slow_expiry(&mut f.actors);')
edit("src/core.rs",core)
# Update the live integration regression to request actual deferred cleanup
# rather than mutating the old compatibility countdown behind the controller.
edit("src/physics.rs",lambda s:rep(s,"a.status.slow=1;\n    crate::mythic_extra::tick(&mut a);",
 "a.status.native_clock.mark_managed();\n    crate::mythic_extra::tick(&mut a);"))
# Do not terminate an existing migrated assistant window just because
# its integer frame reached the final frame while the buffer still has samples.
def child(s):
 return rep(s,"if a.anim.frame()+1>=limit{if child.stage==0",
 "if a.anim.source_clock().map_or(a.anim.frame()+1>=limit,|c|c.done()){if child.stage==0")
edit("src/boss191.rs",child)
report={"native_sha256":SHA,"source_xml_sha256":hashlib.sha256(raw).hexdigest(),
 "regions":[{"address":hex(a),"length":n,"sha256":h} for a,n,h in regions],
 "fields":{"marked":"0x10","age":"0x30","duration":"0x34"},
 "fixed_update":"virtual update, positive duration check, age>=duration or mark triggers finishing, otherwise increment",
 "cleanup":"separate force-or-mark pass includes indefinite entries; finishing action precedes registry removal, optional event 14 afterwards",
 "live":["TimeShift and Itu use explicit timed lifetime and mark/flush","EndStanceClear removes migrated effects","source-paired TimeShift expiry routed to existing other fighter cooldown","child stage waits for active migrated buffer exhaustion"],
 "limitations":["The full global modifier registry and general event payload dispatch are not implemented","TimeShift paired icon expiry is a bounded adapter, not native ModIcon registry parity","Original trigger and PerkStart semantics, other SlowModel producers and unverified dependent models remain outstanding","Host fixed update ordering relative to native creation needs differential traces","CI and device parity pending"]}
(R/"analysis/native_mod_lifetime_report.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
print("Native modifier lifetime: original age/mark branches, two live effect timers, source EndStanceClear and cooldown adapter")
