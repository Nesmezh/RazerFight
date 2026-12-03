#!/usr/bin/env python3
"""Integrate the recovered native quadratic kernel into ordinary combat.

This is deliberately a bounded integration, NOT an assertion that the native
entry/loop/exit state machine has been recovered. Use the already recovered
source AI authored-index map as the bridge to the current fixed clock. Keep
the port's existing event coordinates and boundary transition path. Never
invent a missing frame, node, offset, or speed multiplier.
"""
import json,os,hashlib
from pathlib import Path
R=Path(os.environ.get("PROJECT_DIR",".")).resolve()
def edit(path,fn):
 p=R/path;s=p.read_text(encoding="utf-8");v=fn(s);assert v!=s,path;p.write_text(v,encoding="utf-8")
def rep(s,a,b):
 assert s.count(a)==1,(a[:120],s.count(a))
 return s.replace(a,b,1)
a=json.loads((R/"analysis/native_absolute_pose_report.json").read_text())
assert a["native_sha256"]=="989303f321fc6abfc8dc4e7a15fb348b5038adc2a042b93aa7f7d36de98ed4d9"
assert hashlib.sha256((R/"assets/data/native_absolute_frames.bin").read_bytes()).hexdigest()==a["payload_sha256"]
def clock(s):
 return rep(s," pub(crate) fn start_tick(self)->u32",r''' /// Use the original positive AI index mapping for the interior only.
 /// The native entry list cursor is a separate, not-yet-replaced state.
 pub(crate) fn native_interior_phase(self,spec:crate::original_ai_state::ClockSpec)->Option<(usize,u32,u32)>{
  if self.age==0||self.done()||spec.first_frame<1||spec.midframes<0{return None}
  let interval=crate::original_animation_playback::interval_ticks(spec.midframes as u32,1)?;
  if self.window.first!=usize::try_from(spec.first_frame-1).ok()?||self.window.mid!=f64::from(interval){return None}
  let center=usize::try_from(spec.pose_index(i32::try_from(self.age).ok()?)?).ok()?;
  // Avoid both entry and terminal triples; their working-list coordinates
  // can include synthetic poses and alignment branches.
  if center<=self.window.first||center.checked_add(1)?>=self.window.end{return None}
  Some((center,interval,(self.age-1)%interval))
 }
 pub(crate) fn start_tick(self)->u32''')
edit("src/combat_timing.rs",clock)
def raw(s):
 return s+r'''
/// One sample of three actual, absolute source frames. Compute the root from
/// the exact same weights as all geometry, then convert to the established
/// port-local convention: pivot-relative X/Z, world-up Y. No synthetic data.
pub(crate) fn interior_local(clip:&str,center:usize,interval:u32,step:u32)->Option<(crate::transition::Pose,f32)>{
 let (_,a)=raw_frame(clip,center.checked_sub(1)?)?;
 let (_,b)=raw_frame(clip,center)?;
 let (_,c)=raw_frame(clip,center.checked_add(1)?)?;
 let n=crate::transition::N;
 if a.len()!=n||b.len()!=n||c.len()!=n{return None}
 let w=crate::original_animation_playback::SampleWeights::at(interval,step)?;
 let p:crate::transition::Pose=std::array::from_fn(|i|w.vector(a[i],b[i],c[i]));
 let pivot=p[18];
 Some((std::array::from_fn(|i|Vec3::new(p[i].x-pivot.x,-p[i].y,p[i].z-pivot.z)),pivot.x))
}
#[cfg(test)]mod live_source_tests{
 use super::*;
 #[test]fn local_sample_and_root_share_native_weights(){
  let (_,a)=raw_frame("high_punch",0).unwrap();
  let (_,b)=raw_frame("high_punch",1).unwrap();
  let (_,c)=raw_frame("high_punch",2).unwrap();
  let w=crate::original_animation_playback::SampleWeights::at(3,1).unwrap();
  let (p,r)=interior_local("high_punch",1,3,1).unwrap();
  let pivot=w.vector(a[18],b[18],c[18]);assert_eq!(r.to_bits(),pivot.x.to_bits());
  assert_eq!(p[18].x,0.);assert_eq!(p[18].z,0.);
  for i in 0..crate::transition::N{
   let v=w.vector(a[i],b[i],c[i]);assert_eq!(p[i],Vec3::new(v.x-pivot.x,-v.y,v.z-pivot.z));
  }
  assert!(interior_local("high_punch",0,3,1).is_none());
 }
}
'''
edit("src/original_absolute_pose.rs",raw)
def phys(s):
 s=rep(s,"native_align_row:Option<usize>, pub elevation","native_align_row:Option<usize>, native_sample_root:Option<f32>, pub elevation")
 s=rep(s,"pub fn attacks(a:&Actor)->&'static [Attack]",r'''/// Read the same root sample as the kinematic pose, if still current.
pub(crate) fn sampled_root_displacement(a:&Actor,frame:f32)->f32{
 if sampled_move_frame(a).is_some(){
  if let Some(root)=a.motion.native_sample_root{
   if let Some(first)=data().tracks.get(a.clip()).and_then(|t|t.first()){return root-*first}
  }
 }
 root_displacement(a.clip(),frame)
}
/// Narrow scope: direct ordinary self-pivot alignment, standard 67-node
/// geometry, exact integer timing, and no active dedicated status/reaction
/// path. Special moves and unsupported XML stay on their existing path.
fn native_live_sample(a:&Actor,lib:&Library)->Option<(crate::transition::Pose,f32)>{
 if a.reaction.is_some()||a.status.slow!=0||a.status.stun!=0||a.hp<=0.||
    crate::boss::flight(a)||a.motion.ragdoll.is_some()||
    !(a.anim.action.free()||a.anim.action.attack()||matches!(a.anim.action,Move::Jump|Move::Roll|Move::BackRoll)){return None}
 let clip=a.clip();
 let source=source_move(a)?;
 let c=lib.db.clips.get(clip)?;
 if c.fps!=30.||crate::original_absolute_pose::frame_count(clip)?!=c.frames.len(){return None}
 let r=crate::original_transition_xml::row(crate::original_transition_xml::direct_row(source,clip)?)?;
 let s=r.source.as_ref()?;let t=r.target.as_ref()?;
 if s.object!=1||s.player!=1||s.standard_node.is_none()||t.object!=4||t.player!=1||
    r.axes!=Some([true,false,true])||r.shift_model_index.is_some(){return None}
 for o in [r.shift_x.as_ref()?,r.shift_y.as_ref()?]{if o.key.is_some()||o.literal!=0.{return None}}
 let spec=crate::original_ai_state::spec(source,clip)?;
 let (center,interval,step)=a.anim.source_clock()?.native_interior_phase(spec)?;
 // An exact root track must exist for the previous/fallback boundary.
 data().tracks.get(clip)?.get(center)?;
 crate::original_absolute_pose::interior_local(clip,center,interval,step)
}
pub fn attacks(a:&Actor)->&'static [Attack]''')
 s=rep(s,"let old=current_world(a,lib);let velocity=history_velocity(a,&old);","let old=current_world(a,lib);let velocity=history_velocity(a,&old);\n let native=if a.motion.blend.is_none()&&state_clip_same(a,clip)&&tick>=a.motion.sample_tick{native_live_sample(a,lib)}else{None};")
 s=rep(s,"let changed=state.clip!=clip||state.facing!=a.facing||tick<state.sample_tick;",
 "let changed=state.clip!=clip||state.facing!=a.facing||tick<state.sample_tick||state.sampled_source!=source||state.sampled_action!=Some(action);")
 s=rep(s,"if !changed{delta=sample(tick)-sample(state.sample_tick);}else if let Some(start)=authored_start",
 "if !changed{let now=native.as_ref().map(|(_,r)|*r).unwrap_or_else(||sample(tick));let before=state.native_sample_root.unwrap_or_else(||sample(state.sample_tick));delta=now-before;}else if let Some(start)=authored_start")
 s=rep(s,"let mut target=ragdoll::world_points_at(&next,clip,tick,(a.x+root_remaining).clamp(-ragdoll::WALL,ragdoll::WALL),a.facing,state.elevation);for p in &mut target{p.z+=state.depth_offset;}",
 r'''let mut target=if let Some((local,_))=native.as_ref(){
  std::array::from_fn(|i|Vec3::new(a.x+local[i].x*a.facing,local[i].y+state.elevation,local[i].z))
 }else{ragdoll::world_points_at(&next,clip,tick,(a.x+root_remaining).clamp(-ragdoll::WALL,ragdoll::WALL),a.facing,state.elevation)};
 for p in &mut target{p.z+=state.depth_offset;}''')
 s=rep(s,"state.native_align_row=native_align_row;state.facing=",
 "state.native_align_row=native_align_row;state.native_sample_root=native.as_ref().map(|(_,r)|*r);state.facing=")
 # On a changed move, a prior native pose must never be treated as the new
 # sample even when two source IDs reuse the same clip.
 s=rep(s,"let native=if a.motion.blend.is_none()&&state_clip_same(a,clip)&&tick>=a.motion.sample_tick",
 "let native=if a.motion.blend.is_none()&&state_clip_same(a,clip)&&tick>=a.motion.sample_tick&&a.motion.sampled_source==source_move(a)&&a.motion.sampled_action==Some(a.anim.action)")
 s+=r'''
#[cfg(test)]mod live_native_interior_tests{
 use super::*;
 #[test]fn live_combat_consumes_native_geometry_and_root(){
  use crate::assets::{ClipDb,Library};
  let mut db:ClipDb=serde_json::from_str(include_str!("../assets/fight/clips.json")).unwrap();
  crate::equipment::add_clips(&mut db);crate::ragdoll::add_clips(&mut db);
  let lib=Library{db,pages:vec![],bg:Handle::default(),front:Handle::default()};
  let mut a=Actor::new(0.,1.,crate::inventory::Weapon::Fists);
  a.anim.set(Move::Punch);
  let w=crate::combat_timing::window(&a,&lib).expect("source punch clock");
  a.anim.begin_source(w);
  let mut used=0;
  for _ in 0..60{
   let c=a.anim.clock.as_mut().unwrap();if c.done(){break}
   c.advance(true);a.anim.tick=c.tick();
   let want=if a.motion.blend.is_none()&&state_clip_same(&a,a.clip())&&a.motion.sampled_source==source_move(&a)&&a.motion.sampled_action==Some(a.anim.action){native_live_sample(&a,&lib)}else{None};
   advance(&mut a,true,&lib);
   if let Some((p,root))=want{
    used+=1;assert_eq!(a.motion.native_sample_root,Some(root));
    let actual=current_world(&a,&lib);
    for i in 0..crate::transition::N{
     assert!(actual[i].distance(Vec3::new(a.x+p[i].x*a.facing,p[i].y+a.motion.elevation,p[i].z+a.motion.depth_offset))<0.001);
    }
    let base=data().tracks[a.clip()][0];
    assert_eq!(sampled_root_displacement(&a,a.anim.frame() as f32),root-base);
    // The existing collision projection is derived from the same world pose.
    let f=pose(&a,&lib);assert!((f.points[18][0]-(actual[18].x-a.x)*a.facing).abs()<0.001);
    capture(&mut a,&lib);assert_eq!(presented(&a,&lib,1.),actual);
   }
  }
  assert!(used>0,"native path must actually execute in the combat update");
 }
}
'''
 return s
edit("src/physics.rs",phys)
edit("src/ai.rs",lambda s:rep(s,"let root=physics::root_displacement(b.clip(),enemy_frame);","let root=physics::sampled_root_displacement(b,enemy_frame);"))
# Audit real potential scope, not a count of played animations.
catalog=json.loads((R/"assets/data/original_transition_align.json").read_text())
rawcat=json.loads((R/"assets/data/native_absolute_frames.json").read_text())
timing=json.loads((R/"assets/data/combat_timing.json").read_text())["moves"]
exact=json.loads((R/"assets/data/original_ai_animation_clock.json").read_text())
eligible=[]
for key,i in catalog["direct"].items():
 r=catalog["rows"][i]
 if r["invalid"]:continue
 s,t=r["source"],r["target"]
 if not(s["object"]==1 and s["player"]==1 and s["standard_node"] is not None and t["object"]==4 and t["player"]==1 and r["axes"]==[True,False,True] and r["shift_model_index"] is None):continue
 if any(r[k]["key"] is not None or r[k]["literal"]!=0 for k in ("shift_x","shift_y")):continue
 if key not in timing or key not in exact:continue
 ts,es=timing[key],exact[key]
 if ts["first_frame"]!=es["first_frame"] or ts["midframes"]!=es["midframes"]:continue
 clip=key.split("|",1)[1]
 if clip not in rawcat:continue
 if all(fr[1]==67 for fr in rawcat[clip]["frames"]):eligible.append(key)
report={"native_sha256":a["native_sha256"],"eligible_catalog_keys":len(eligible),"catalog_keys":eligible,
 "live_native_interpolator":True,
 "live_scope":"ordinary direct self-pivot aligned standard-rig interior with exact integer timing, no active blend or status/reaction special path",
 "clock_bridge":"existing source fixed clock age -> recovered native positive AI authored-pose index; not a claim of native entry-list cursor parity",
 "shared_sample":"original f32 three-pose recurrence, raw absolute XYZ, root and physical geometry from one sample; existing collision/render capture consume it",
 "ai":"current root displacement taken from consumed native sample; original prediction/decision solver still incomplete",
 "limitations":["Existing entry/terminal blends and canonical attack event windows retained","Native source-to-working-buffer phase, special flags, alternate align and complete transition state need original device trace verification","Boundary change uses actual previous/current root sample; full native spatial correction not yet enabled","No claim of 1:1 animation or overall physics readiness; tests pending"]}
(R/"analysis/native_live_interior_report.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
print("Live native interior kernel: ",len(eligible),"potential direct catalog identities; actual runtime guarded; shared geometry/root/AI")
