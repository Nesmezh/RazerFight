#!/usr/bin/env python3
"""Port the native reported-index interval dispatcher and bind it to the
guarded regular transition. Preserve the existing fallback for unsupported
controllers; this does not implement all event/condition action handlers.
"""
import json,os,struct,hashlib,zipfile,collections,xml.etree.ElementTree as ET
from pathlib import Path
R=Path(os.environ.get("PROJECT_DIR",".")).resolve()
SHA="989303f321fc6abfc8dc4e7a15fb348b5038adc2a042b93aa7f7d36de98ed4d9"
def sha(b):return hashlib.sha256(b).hexdigest()
identity=json.loads((R/"analysis/original_ai_native_identity.json").read_text())
assert identity["release_native_sha256"]==SHA
regions=[
 (0x3480b34,0x44,"a7532abe0179138c3b3db8e83b0de0451038926fa8d2eeb5b4ec9ad46b826e3e"),
 (0x34815e0,0x2c0,"2a063ef4752babb3a62e7d6f6ad2dab8853f9b0f873b506770cb7d291c142c74"),
 (0x33ee7c4,0x34c,"1566f2a7ecaf3b0087717b54a24fa23f6484ed974289a569ffa9e3dac2c7eeb9"),
 (0x348011c,0x2d8,"0836a724ee2dd764514f241ce9455892a801cbdca80f46c54f52ded4a5c192c1"),
 (0x30bb948,0x28,"4e036dfe30d8c109927ed5d201d194d232ae802ec7e0374df60d7f608527b5cc"),
 (0x347eabc,0x48,"c0fc638c9ced7cf74574a5986e5f2d25d0d299a3e1edb95a5263d2f61bc02a3f"),
]
p=Path(os.environ["RF_ORIGINAL_APK"])
if p.is_dir():
 apks=list(p.glob("*.apk"));p=apks[0] if len(apks)==1 else p
direct=False
if p.is_file() and p.suffix.lower()==".apk":
 with zipfile.ZipFile(p) as z:elf=z.read("lib/arm64-v8a/libil2cpp.so")
 assert sha(elf)==SHA
 ph=struct.unpack_from("<Q",elf,32)[0];es,ct=struct.unpack_from("<HH",elf,54)
 def read(a,n):
  for i in range(ct):
   k,fl,o,v,_,fs,_,_=struct.unpack_from("<IIQQQQQQ",elf,ph+i*es)
   if k==1 and v<=a and a+n<=v+fs:return elf[o+a-v:o+a-v+n]
  raise ValueError(hex(a))
 for a,n,h in regions:assert sha(read(a,n))==h,hex(a)
 direct=True
 del elf
xml=R/"source_data/config/animations/moves.xml"
assert sha(xml.read_bytes())=="9fdcce0387db79376ca8506663f1f6de76cd07568e142ff3a9c2596b8c645d14"
# Record source identities, all interval bounds and actual frame cues.
# Absent attributes are retained as null rather than interpreting a guessed
# parser default. Existing runtime attack/guard records already have bounds.
variants=collections.defaultdict(list);counts=collections.Counter()
for m in ET.parse(xml).getroot().find("Moves"):
 name=m.get("Name","");clip=Path(m.get("FileName","")).stem.lower()
 if not name or not clip:continue
 intervals=[]
 for e in m.findall("./Intervals/Interval"):
  intervals.append({"attributes":dict(e.attrib),"xml":ET.tostring(e,encoding="unicode")})
  counts["intervals"]+=1
 actions=[]
 for e in m.findall("./Actions/*"):
  actions.append({"tag":e.tag,"attributes":dict(e.attrib),"xml":ET.tostring(e,encoding="unicode")})
  counts["actions"]+=1
 events=[]
 for e in m.findall("./Events/*"):
  events.append({"tag":e.tag,"attributes":dict(e.attrib),"xml":ET.tostring(e,encoding="unicode")})
  counts["events"]+=1
 variants[name+"|"+clip].append({"intervals":intervals,"actions":actions,"events":events,"templates":m.get("Template","")})
catalog={k:v[0] for k,v in variants.items() if len(v)==1}
(R/"analysis/native_event_source_catalog.json").write_text(json.dumps(catalog,ensure_ascii=False,separators=(",",":")),encoding="utf-8")
(R/"src/original_event_dispatch.rs").write_text(r'''//! Native GKAAPEJPFDF, JPJEGMECJKM, GDKNPMBEPDO: index-change
//! dispatch, inclusive active intervals, and separate ended intervals.
//! All indices in this module are one-based native reported indices.
#[derive(Clone,Copy,Debug,PartialEq,Eq)]
pub(crate) enum Membership{Active,Ended,Neither}
/// 0x33ee914..0x33eea20. Clamp to the native move range before checking.
/// If active takes precedence, a malformed reversed range is not repaired.
pub(crate) fn membership(index:i32,start:i32,end:i32,first:i32,last:i32)->Membership{
 let lo=start.max(first);let hi=end.min(last);
 if lo<=index&&index<=hi{Membership::Active}
 else if index.wrapping_sub(1)==hi{Membership::Ended}
 else{Membership::Neither}
}
/// 0x3480b34: update only when the reported index differs from +0x7c.
#[derive(Clone,Copy,Debug,Default,PartialEq,Eq)]
pub(crate) struct IndexChange{last:Option<i32>}
impl IndexChange{
 pub(crate) fn observe(&mut self,index:i32)->bool{
  if self.last==Some(index){return false}
  self.last=Some(index);true
 }
}
/// LDODCBBJAEB: only kind zero and exact frame, then native condition.
pub(crate) fn frame_event(kind:i32,frame:i32,index:i32,condition:bool)->bool{
 kind==0&&frame==index&&condition
}
/// Existing imported attack ranges are zero-based inclusive. Adapt only
/// that representation; do not turn an index change into a fractional clock.
pub(crate) fn imported_active(index:i32,start:usize,end:usize)->bool{
 let Some(f)=index.checked_sub(1).and_then(|v|usize::try_from(v).ok())else{return false};
 start<=f&&f<=end
}
#[cfg(test)]mod tests{
 use super::*;
 #[test]fn native_interval_clamp_and_ended(){
  assert_eq!(membership(3,1,7,3,5),Membership::Active);
  assert_eq!(membership(5,1,7,3,5),Membership::Active);
  assert_eq!(membership(6,1,7,3,5),Membership::Ended);
  assert_eq!(membership(7,1,7,3,5),Membership::Neither);
  assert_eq!(membership(2,1,7,3,5),Membership::Neither);
  assert!(imported_active(4,3,4));assert!(imported_active(5,3,4));assert!(!imported_active(6,3,4));
 }
 #[test]fn exact_index_event_and_no_replay_during_hold(){
  let mut d=IndexChange::default();
  assert!(d.observe(2));assert!(!d.observe(2));assert!(d.observe(3));
  assert!(frame_event(0,3,3,true));assert!(!frame_event(0,2,3,true));
  assert!(!frame_event(1,3,3,true));assert!(!frame_event(0,3,3,false));
 }
}
''',encoding="utf-8")
def edit(path,fn):
 p=R/path;s=p.read_text(encoding="utf-8");v=fn(s);assert v!=s,path;p.write_text(v,encoding="utf-8")
def rep(s,a,b):
 assert s.count(a)==1,(a[:120],s.count(a))
 return s.replace(a,b,1)
edit("src/lib.rs",lambda s:rep(s,"#[allow(dead_code)] mod original_orientation_loop;","#[allow(dead_code)] mod original_orientation_loop;\n#[allow(dead_code)] mod original_event_dispatch;"))
def phys(s):
 # The prepared event index is for the same pose that advance() will
 # consume. Invalidate it on action/source/clock change, not render time.
 s=rep(s,"native_regular:Option<crate::original_regular_transition::Regular>, pub elevation",
 "native_regular:Option<crate::original_regular_transition::Regular>, planned_event:Option<(&'static str,Move,&'static str,u32,i32)>, pub elevation")
 s=rep(s,"pub(crate) fn native_regular_finished(a:&Actor)->bool{",
 r'''/// Preflight the next native regular sample before attack windows are
 /// constructed. Uses the identical preparation and eligibility checks
 /// as advance(), including actual captured node history.
 pub(crate) fn prepare_event_step(a:&mut Actor,lib:&Library){
  let plan=(||{
   let source=source_move(a)?;let clip=a.clip();let age=a.anim.source_clock()?.age();
   let r=regular_for_step(a,lib,current_world(a,lib))?;
   r.sample(age)?;
   Some((source,a.anim.action,clip,age,r.reported_index(age)))
  })();
  a.motion.planned_event=plan;
 }
 /// Index for the current scheduled/consumed regular pose. Do not return
 /// a stale index if a reaction or new clip has replaced it.
 pub(crate) fn native_event_index(a:&Actor)->Option<i32>{
  let (source,action,clip,age,index)=a.motion.planned_event?;
  if a.motion.ragdoll.is_some()||source_move(a)!=Some(source)||a.anim.action!=action||
     a.clip()!=clip||a.anim.source_clock()?.age()!=age{return None}
  Some(index)
 }
 pub(crate) fn native_regular_finished(a:&Actor)->bool{''')
 # Direct guard calls outside sweep also use consumed or planned index.
 s=rep(s,"let f=a.anim.frame();motion(a).is_some_and(|m|m.guards.iter().any(|r|r[0]<=f&&f<=r[1]))",
 "let f=a.anim.frame();motion(a).is_some_and(|m|m.guards.iter().any(|r|native_event_index(a).map_or(r[0]<=f&&f<=r[1],|i|crate::original_event_dispatch::imported_active(i,r[0],r[1]))))")
 return s
edit("src/physics.rs",phys)
def combat(s):
 s=rep(s,"pub fn frame_span(a:&Actor,first:bool)->(f32,f32){let (start,end)=a.anim.span(first);",
 "pub fn frame_span(a:&Actor,first:bool)->(f32,f32){if let Some(i)=physics::native_event_index(a){let f=(i-1).max(0) as f32;return (f,f)}let (start,end)=a.anim.span(first);")
 # use exact inclusive membership for the actual reported frame; collision
 # still uses the existing sweep within this fixed step (not native solver).
 s=rep(s,"let (lo,hi)=active_slice(start,end,attack.start as f32,(attack.end+1) as f32)?;",
 "let (lo,hi)=if let Some(i)=physics::native_event_index(a){if !crate::original_event_dispatch::imported_active(i,attack.start,attack.end){return None}(0.,1.)}else{active_slice(start,end,attack.start as f32,(attack.end+1) as f32)?};")
 return s
edit("src/combat.rs",combat)
def core(s):
 # Must happen after animate() and paired controllers, before the first
 # audio capture and combat snapshots. No new independent simulation step.
 needle=" crate::audio::capture(&mut f,&lib);\n let mut seed=f.rng;let tie=f.fixed_steps%2;"
 s=rep(s,needle," for a in &mut f.actors{physics::prepare_event_step(a,&lib);}\n crate::audio::capture(&mut f,&lib);\n let mut seed=f.rng;let tie=f.fixed_steps%2;")
 return s
edit("src/core.rs",core)
def audio(s):
 s=rep(s,"tick:u32,end_tick:u32,generation:u64,ragdoll:bool,grounded:bool,connected:bool}",
 "tick:u32,end_tick:u32,generation:u64,ragdoll:bool,grounded:bool,connected:bool,native_index:Option<i32>}")
 s=rep(s,"let tick=a.anim.tick;let end_tick=","let tick=a.anim.tick;let native_index=crate::physics::native_event_index(a);let end_tick=")
 s=rep(s,'self.cues(movement,a,owner,"",Some((a.anim.source_clock().map(|c|c.start_tick()).unwrap_or(0),tick)),generation);\n   }else if tick>old.tick{self.cues(movement,a,owner,"",Some((old.tick.saturating_add(1),tick)),generation);}',
 r'''if let Some(i)=native_index{
     if let Ok(frame)=u32::try_from(i){let t=frame.saturating_mul(2);self.cues(movement,a,owner,"",Some((t,t)),generation);}
    }else{self.cues(movement,a,owner,"",Some((a.anim.source_clock().map(|c|c.start_tick()).unwrap_or(0),tick)),generation);}
   }else if let Some(i)=native_index{
    if old.native_index!=Some(i){if let Ok(frame)=u32::try_from(i){let t=frame.saturating_mul(2);self.cues(movement,a,owner,"",Some((t,t)),generation);}}
   }else if tick>old.tick{self.cues(movement,a,owner,"",Some((old.tick.saturating_add(1),tick)),generation);}''')
 s=rep(s,"generation,ragdoll,grounded,connected:a.anim.connected};","generation,ragdoll,grounded,connected:a.anim.connected,native_index};")
 return s
edit("src/audio.rs",audio)
# Guard decisions on the current sampled geometry continue using the
# already connected sampled_move_frame and sampled_root_displacement.
# Step lock checks use the same reported index when a valid pose exists.
# The user-tuned free-movement gate no longer consults step locks.
# Keep the sampled-frame rewrite compatible with older source payloads.
def sampled_step_lock(s):
 old="in_lock(name,a.clip(),a.anim.frame(),step_or_idle)"
 if old in s:
  return rep(s,old,"in_lock(name,a.clip(),crate::physics::sampled_move_frame(a).map(|f|f.floor() as usize).unwrap_or_else(||a.anim.frame()),step_or_idle)")
 assert "pub(crate) fn may_change_free_move(_a:&Actor,_desired:Move)->bool{\n true\n}" in s
 return s
p=R/"src/combat_timing.rs"
s=p.read_text(encoding="utf-8");v=sampled_step_lock(s)
if v!=s:p.write_text(v,encoding="utf-8")
# Add an actual runtime preflight test to prove dispatch is not dead code.
def tests(s):
 return s+r'''
#[cfg(test)]mod native_event_live_tests{
 use super::*;
 #[test]fn scheduled_event_index_matches_consumed_regular_pose(){
  use crate::assets::{ClipDb,Library};
  let mut db:ClipDb=serde_json::from_str(include_str!("../assets/fight/clips.json")).unwrap();
  crate::equipment::add_clips(&mut db);crate::ragdoll::add_clips(&mut db);
  let lib=Library{db,pages:vec![],bg:Handle::default(),front:Handle::default()};
  let mut a=Actor::new(0.,1.,crate::inventory::Weapon::Fists);
  for _ in 0..2{advance(&mut a,true,&lib);capture(&mut a,&lib);}
  a.anim.set(Move::Punch);
  let w=crate::combat_timing::window(&a,&lib).unwrap();a.anim.begin_source(w);
  let mut seen=false;let mut attack=false;
  for _ in 0..60{
   let c=a.anim.clock.as_mut().unwrap();if c.done(){break}
   c.advance(true);a.anim.tick=c.tick();
   prepare_event_step(&mut a,&lib);
   let i=native_event_index(&a).expect("regular event index");
   assert_eq!(crate::combat::frame_span(&a,true),((i-1).max(0) as f32,(i-1).max(0) as f32));
   let windows=crate::combat::windows(&a,true);
   if !windows.is_empty(){attack=true;for w in windows{assert!(crate::original_event_dispatch::imported_active(i,w.attack.start,w.attack.end));}}
   advance(&mut a,true,&lib);capture(&mut a,&lib);
   let r=a.motion.native_regular.as_ref().unwrap();
   assert_eq!(r.reported_index(r.age),i);seen=true;
   if r.finished(){break}
  }
  assert!(seen&&attack);
  a.anim.set(Move::Idle);assert!(native_event_index(&a).is_none());
 }
}
'''
edit("src/physics.rs",tests)
report={"native_sha256":SHA,"direct_region_verification":direct,
 "native_regions":[{"va":hex(a),"length":hex(n),"sha256":h} for a,n,h in regions],
 "direct_source_records":len(catalog),"xml_counts_all_records":dict(counts),
 "native_interval":"max(start,first)<=index<=min(end,last); otherwise index-1==clamped end => ended",
 "native_index_change":"dispatch only when reported index differs from prior",
 "live_integration":["Preflight regular transition's upcoming reported index before combat windows","Attack intervals and guard frame use reported index, not fractional legacy tick","Frame sound cues use exact reported frame and suppress repeated frame dispatch","Move locks read the consumed pose frame; AI retains sampled frame/root path"],
 "limitations":["Native interval action types and condition interpreter not fully ported; catalog is audit only","Native end/loop and all special controller events, event masks and action handlers not fully integrated","Collision sweep and damage solver remain port implementations; exact index gating is not native collision parity","Fallback paths and audio generation/end events remain existing logic","Tests and Android comparison pending"]}
(R/"analysis/native_event_dispatch_report.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
print("Native event dispatch: ",len(catalog),"direct XML identities; reported-index gate for regular attack/block/audio/locks")
