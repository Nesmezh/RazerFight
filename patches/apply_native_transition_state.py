#!/usr/bin/env python3
"""Native transition list and fixed-update branch reconstruction.

Keep original obfuscated flags and offsets until their producers are recovered.
The port's existing blend is not replaced by a guessed mapping of synthetic poses.
The live AI reads the already-sampled frame when its identity is still current.
"""
import json,os
from pathlib import Path
R=Path(os.environ.get("PROJECT_DIR",".")).resolve()
def edit(path,fn):
 p=R/path;s=p.read_text(encoding="utf-8");v=fn(s);assert v!=s,path;p.write_text(v,encoding="utf-8")
def rep(s,a,b):
 assert s.count(a)==1,(a[:120],s.count(a))
 return s.replace(a,b,1)
identity=json.loads((R/"analysis/original_ai_native_identity.json").read_text())
play=json.loads((R/"analysis/native_animation_playback_report.json").read_text())
sha="989303f321fc6abfc8dc4e7a15fb348b5038adc2a042b93aa7f7d36de98ed4d9"
assert identity["release_native_sha256"]==play["native_sha256"]==sha
# The preceding playback patch verifies the entire native ELF hash against the
# exact APK. The ranges below were inspected in that same immutable binary.
regions=[
 ("FAMNIOOBAKP.GFKAPLJJLMN",0x349b5d0,0x100,"5f5e64ec1dc844518688f70ef492b240e4e2339b750d2493c75746e685403176"),
 ("signed min helper",0x2e86408,0xc,"61ef634816b49b500121857661be78559e3ae74c150b8e539a1547293da6e20d"),
 ("FOEDLNHCMNF index getter",0x347eabc,0x48,"c0fc638c9ced7cf74574a5986e5f2d25d0d299a3e1edb95a5263d2f61bc02a3f"),
 ("FOEDLNHCMNF.NAKIMBDKMKM",0x348199c,0x244,"cd2b108831605419cec27596c155e27a58fb352258437282eb285f2a4a9b635d"),
 ("FOEDLNHCMNF index change dispatch",0x3480b34,0x44,"a7532abe0179138c3b3db8e83b0de0451038926fa8d2eeb5b4ec9ad46b826e3e"),
 ("FOEDLNHCMNF.BFAAMBACINF",0x347d720,0x668,"fb3e50bed30b36a1132c74576cd8c4af7f90cce4ab17c163f9105265b3d42e6a"),
 ("FOEDLNHCMNF spatial correction",0x3481030,0x248,"7f4c6b41e409310be87a9f7945d0fbd7ea98f00b95c5bb70f964c64d181a557d"),
 ("FOEDLNHCMNF.HANBMGOOAKE",0x347d164,0x98,"f83e6b6776c2c42abc94e85f585f0ba374da2a4c7d5674788fa358c46c201041"),
 ("FOEDLNHCMNF buffer consumption",0x34806ec,0x238,"118eca9869d722da77f2c12989af655f1243a442f246e6232023a30fc19e4615"),
]
(R/"src/original_transition_state.rs").write_text(r'''//! Native list topology and branch ordering. All indices here are indices
//! in the native array or working buffer, NOT imported Rust pose indices.
//! No default is assumed for an unresolved native flag.
#[derive(Clone,Copy,Debug,PartialEq,Eq)]
pub(crate) enum Slot{EntrySeed(usize),Authored(usize)}
/// FAMNIOOBAKP.GFKAPLJJLMN 0x349b614..0x349b6b4:
/// optional two identical seed slots from min(last,start+2),
/// followed by the inclusive requested native range.
pub(crate) fn slots(source_len:usize,start:usize,end:usize,prepend:bool)->Option<Vec<Slot>>{
 if source_len==0||start>=source_len||end>=source_len||start>end{return None}
 let mut v=Vec::with_capacity(end-start+1+if prepend{2}else{0});
 if prepend{let seed=start.checked_add(2)?.min(source_len-1);v.extend([Slot::EntrySeed(seed),Slot::EntrySeed(seed)]);}
 v.extend((start..=end).map(Slot::Authored));Some(v)
}
/// FOEDLNHCMNF getter 0x347eabc. Flag is IADCIOMJMEI+0x8c.
pub(crate) fn reported_index(counter:i32,first:i32,raw:bool)->i32{
 if raw{counter}else{first.wrapping_add(if counter<3{0}else{counter.wrapping_sub(2)})}
}
/// 0x347e5c0..0x347e5e8, requested entry selection, before end clamp.
pub(crate) fn requested_start(request:i32,relative:bool,current:i32,default:i32)->i32{
 if relative{request.wrapping_add(current).wrapping_add(1)}else if request<0{default}else{request}
}
/// 0x347e678..0x347e69c: clamp only if start > end-1.
pub(crate) fn clamped_start(start:i32,end:i32)->i32{
 if start>end.wrapping_sub(1){end.wrapping_sub(1)}else{start}
}
#[derive(Clone,Copy,Debug,PartialEq,Eq)]
pub(crate) enum Work{
 Consume,Tick78,DispatchBufferEvents,GenerateDefault,
 GenerateLoop{previous:i32,center:i32},
 SetCounter70(i32),AdvancePair6c70,DispatchIndex,
 Finish,MarkInactivePending,ClearPending,AdvanceCounter70By3,
}
/// Branch portion of 0x348199c. 'special' is decoded FMOKGBFMBBC
/// (0xa8), 'repeat' is EECLEADBBAG (0x90), not a guessed Rust move category.
/// ready_after_consume is obtained by the native HANBMGOOAKE predicate.
pub(crate) fn update_plan(active:bool,pending:bool,has_move:bool,counter:i32,
 list_len:i32,first:i32,special:bool,repeat:bool,
 ready:bool,ready_after_consume:bool,ready_after_generate:bool)->Vec<Work>{
 use Work::*;
 let mut v=Vec::new();
 if !active{
  if pending&&has_move{v.extend([AdvanceCounter70By3,DispatchIndex,ClearPending]);}
  return v
 }
 let near=counter.wrapping_add(2)>=list_len;
 if ready{
  v.extend([Consume,Tick78,DispatchBufferEvents]);
  if !special||ready_after_consume||!near{return v}
  if repeat{v.extend([GenerateLoop{previous:counter,center:first.wrapping_add(1)},SetCounter70(first)]);}
  else{v.extend([Finish,MarkInactivePending]);}
  return v
 }
 if !special&&near{
  if repeat{v.extend([GenerateLoop{previous:counter,center:first.wrapping_add(1)},SetCounter70(first.wrapping_add(1)),Consume,Tick78]);}
  else{v.extend([Finish,MarkInactivePending]);}
  return v
 }
 if !near{v.push(GenerateDefault);}
 if ready_after_generate{v.push(Consume);}
 v.extend([Tick78,AdvancePair6c70,DispatchIndex]);v
}
/// Native HANBMGOOAKE: nonempty outer list and cursor less than first list count.
/// Negative cursors are not produced by the recovered caller; preserve signed comparison.
pub(crate) fn buffer_ready(outer_count:i32,first_count:i32,cursor:i32)->bool{
 outer_count>=1&&cursor<first_count
}
#[cfg(test)]mod tests{
 use super::*;
 #[test]fn exact_list_topology(){
  assert_eq!(slots(8,3,5,true),Some(vec![Slot::EntrySeed(5),Slot::EntrySeed(5),Slot::Authored(3),Slot::Authored(4),Slot::Authored(5)]));
  assert_eq!(slots(8,7,7,true),Some(vec![Slot::EntrySeed(7),Slot::EntrySeed(7),Slot::Authored(7)]));
  assert_eq!(slots(8,3,4,false),Some(vec![Slot::Authored(3),Slot::Authored(4)]));
  assert!(slots(8,3,8,true).is_none());
 }
 #[test]fn reported_index_and_entry(){
  assert_eq!((0..6).map(|c|reported_index(c,3,false)).collect::<Vec<_>>(),vec![3,3,3,4,5,6]);
  assert_eq!(reported_index(5,3,true),5);
  assert_eq!(requested_start(-1,false,10,3),3);
  assert_eq!(requested_start(-1,true,10,3),10);
  assert_eq!(clamped_start(7,7),6);
 }
 #[test]fn pending_and_regular_consume(){
  use Work::*;
  assert_eq!(update_plan(false,true,true,0,9,3,false,false,false,false,false),vec![AdvanceCounter70By3,DispatchIndex,ClearPending]);
  assert_eq!(update_plan(true,false,true,0,9,3,false,false,true,false,false),vec![Consume,Tick78,DispatchBufferEvents]);
  assert_eq!(update_plan(true,false,true,0,9,3,false,false,false,false,true),vec![GenerateDefault,Consume,Tick78,AdvancePair6c70,DispatchIndex]);
  assert!(buffer_ready(1,3,2));assert!(!buffer_ready(1,3,3));assert!(!buffer_ready(0,3,0));
 }
 #[test]fn terminal_and_loop_paths_are_distinct(){
  use Work::*;
  assert_eq!(update_plan(true,false,true,7,9,3,false,false,false,false,false),vec![Finish,MarkInactivePending]);
  assert_eq!(update_plan(true,false,true,7,9,3,false,true,false,false,false),vec![GenerateLoop{previous:7,center:4},SetCounter70(4),Consume,Tick78]);
  assert_eq!(update_plan(true,false,true,7,9,3,true,true,true,false,false),vec![Consume,Tick78,DispatchBufferEvents,GenerateLoop{previous:7,center:4},SetCounter70(3)]);
 }
}
''',encoding="utf-8")
edit("src/lib.rs",lambda s:rep(s,"#[allow(dead_code)] mod original_animation_playback;","#[allow(dead_code)] mod original_animation_playback;\n#[allow(dead_code)] mod original_transition_state;"))
def phys(s):
 s=rep(s," clip:String, sample_tick:f32, facing:f32, pub elevation:f32,pub vertical_speed:f32,",
   " clip:String, sample_tick:f32, facing:f32, sampled_source:Option<&'static str>, sampled_action:Option<Move>, pub elevation:f32,pub vertical_speed:f32,")
 s=rep(s,"pub fn attacks(a:&Actor)->&'static [Attack]",r'''/// Authored coordinate actually consumed by the physics pose, only while
/// the selected move identity is still the one that generated that pose.
/// Facing can change before AI selection without changing the captured geometry.
pub(crate) fn sampled_move_frame(a:&Actor)->Option<f32>{
 let s=&a.motion;
 if s.ragdoll.is_some()||s.kinematic.is_none()||s.clip!=a.clip()||
 s.sampled_action!=Some(a.anim.action)||s.sampled_source!=source_move(a)||s.sampled_source.is_none(){return None}
 Some(s.sample_tick*0.5)
}
pub fn attacks(a:&Actor)->&'static [Attack]''')
 s=rep(s,"let flight=crate::boss::flight(a);let boss=&a.status.boss;let state=&mut a.motion;let db=data();",
   "let source=source_move(a);let action=a.anim.action;let flight=crate::boss::flight(a);let boss=&a.status.boss;let state=&mut a.motion;let db=data();")
 s=rep(s,"state.clip=clip.into();state.sample_tick=tick;state.facing=a.facing;state.advanced_since_capture=true;",
   "state.clip=clip.into();state.sample_tick=tick;state.sampled_source=source;state.sampled_action=Some(action);state.facing=a.facing;state.advanced_since_capture=true;")
 return s+r'''
#[cfg(test)]mod sampled_move_identity_tests{
 use super::*;
 #[test]fn sampled_frame_requires_current_identity(){
  let mut a=Actor::new(0.,1.,crate::inventory::Weapon::Fists);
  assert!(sampled_move_frame(&a).is_none());
  let source=source_move(&a).expect("source idle");
  a.motion.clip=a.clip().into();a.motion.sample_tick=7.;
  a.motion.sampled_source=Some(source);a.motion.sampled_action=Some(a.anim.action);
  a.motion.kinematic=Some([Vec3::ZERO;crate::transition::N]);
  assert_eq!(sampled_move_frame(&a),Some(3.5));
  a.facing=-1.;assert_eq!(sampled_move_frame(&a),Some(3.5));
  a.anim.set(Move::Punch);assert!(sampled_move_frame(&a).is_none());
 }
}
'''
edit("src/physics.rs",phys)
edit("src/ai.rs",lambda s:rep(s,"let enemy_frame=b.anim.pose_tick(false)*0.5;","let enemy_frame=physics::sampled_move_frame(b).unwrap_or_else(||b.anim.pose_tick(false)*0.5);"))
def snapshot(s):
 s=rep(s,"let authored_pose=a.anim.frame();\n let possible_native_indices=spec(animation,a.clip()).and_then(|s|s.index_range(i32::try_from(authored_pose).ok()?));",
   "let sampled=crate::physics::sampled_move_frame(a);\n let authored_pose=sampled.map(|f|f.floor() as usize).unwrap_or_else(||a.anim.frame());\n let possible_native_indices=sampled.and_then(|_|spec(animation,a.clip())).and_then(|s|s.index_range(i32::try_from(authored_pose).ok()?));")
 return s
edit("src/original_ai_state.rs",snapshot)
report={"native_sha256":sha,"inspected_regions":[{"method":m,"va":hex(a),"length":hex(n),"sha256":h} for m,a,n,h in regions],
 "native_list":"optional two seed copies of min(source_len-1,start+2), followed by inclusive native start..end",
 "reported_index":"raw flag ? counter70 : first + max(counter70-2,0)",
 "live_change":"AI enemy prediction uses the consumed physics sample coordinate if source/action still match; otherwise existing fallback",
 "native_transition_plan":"branch order for buffer consumption, pending state, loop and finish; native flags supplied explicitly",
 "live_native_interpolator":False,
 "remaining":["Decode BFAAMBACINF entry node transforms (four-way selector branches and reference actors)","Map native source arrays and transition seeds to imported coordinate space, including per-node skip and root correction","Replace legacy blend only after exact initial/terminal samples match","Use native reported event index and multiplier states for actual collision/AI scheduling","Native solver and actual device parity not established"]}
(R/"analysis/native_transition_state_report.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
print("Native transition branch/list kernel and live AI sampled frame synchronization; transition blend remains unmodified")
