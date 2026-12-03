#!/usr/bin/env python3
"""Bridge the exact three-pose native kernel to imported 67-node geometry.
No inferred start/stop phase is injected into the live simulation. The same
world pose representation is used by collision, renderer and ragdoll release.
"""
import json,os,struct,hashlib,zipfile
from pathlib import Path
R=Path(os.environ.get("PROJECT_DIR",".")).resolve()
def edit(path,fn):
 p=R/path;s=p.read_text(encoding="utf-8");v=fn(s);assert v!=s,path;p.write_text(v,encoding="utf-8")
def rep(s,a,b):
 assert s.count(a)==1,(a[:120],s.count(a))
 return s.replace(a,b,1)
identity=json.loads((R/"analysis/original_ai_native_identity.json").read_text())
assert identity["release_native_sha256"]=="989303f321fc6abfc8dc4e7a15fb348b5038adc2a042b93aa7f7d36de98ed4d9"
# The previous patch already verifies the full native SHA and kernel regions.
# Same immutable APK SHA identifies the additional inspected functions.
evidence=[
 ("FOEDLNHCMNF.ICGMKPFLAKM", "0x347e334", "0x5e8", "01315adb7901943f79075a82f92a936c02d936e330492f659541b5e26439cba4"),
 ("FOEDLNHCMNF playback pose-index getter", "0x347eabc", "0x48", "c0fc638c9ced7cf74574a5986e5f2d25d0d299a3e1edb95a5263d2f61bc02a3f"),
 ("FOEDLNHCMNF native sample consumption", "0x34806ec", "0x240", "813c8f39408a6622cb32d4a5c0618905e1b140f834efd8e03d2a1d715f6571c5"),
 ("FOEDLNHCMNF sample buffer bounds", "0x347d164", "0x98", "f83e6b6776c2c42abc94e85f585f0ba374da2a4c7d5674788fa358c46c201041"),
 ("FAMNIOOBAKP indexed pose lookup", "0x349b1bc", "0x74", "95b74afdaa03b61962db966f9fd7122411633d693502f1091d09e79e204672da"),
 ("initial counter vector", "0xc67d30", "0x10", "386c3faf9f8dacbeee846f7809da25c313b598a8c37b76a919a2033d8612d005"),
]
# Existing test in the earlier pacing overlay encoded the superseded 2-tick cadence.
def timing(s):
 s=rep(s,'assert_eq!(c.tick(),24);assert_eq!(c.pose_tick(false),24.);',
   'assert_eq!(c.tick(),24);assert_eq!(c.pose_tick(false),24.); // legacy Window::from_spec test, deliberately unchanged')
 # Separate tests use native_window, so retain the legacy test's original meaning.
 return s
edit("src/combat_timing.rs",timing)
# Reaction identities must come from the selected reaction, not equipment fallback.
edit("src/physics.rs",lambda s:rep(s,
 'pub fn source_move(a:&Actor)->Option<&\'static str>{if let Some(n)=crate::boss191::source(a){return Some(n)}',
 'pub fn source_move(a:&Actor)->Option<&\'static str>{if let Some((action,_,name))=a.reaction{if action==a.anim.action{return Some(name)}}if let Some(n)=crate::boss191::source(a){return Some(n)}'))
def kernel(s):
 return s+r'''
/// One discrete sample of the original midpoint quadratic kernel, using
/// exactly the same f32 recurrence as the native list generator. Step is
/// zero based (0..interval-1), not the authored frame index.
#[derive(Clone,Copy,Debug,PartialEq)]
pub(crate) struct SampleWeights([f32;3]);
impl SampleWeights{
 pub(crate) fn at(interval:u32,step:u32)->Option<Self>{
  if interval==0||interval>65536||step>=interval{return None}
  let n=interval as f32;let inv=1.0_f32/n;let mut d=-inv/n;
  let dd=-d-d;let twice=inv+inv;
  let(mut w0,mut w1,mut w2)=(1.0_f32,0.0_f32,0.0_f32);
  for _ in 0..=step{d+=dd;w0-=twice-d;w1+=twice-d-d;w2+=d;}
  Some(Self([w0,w1,w2]))
 }
 pub(crate) fn scalar(self,a:f32,b:f32,c:f32)->f32{
  let l=a+(b-a)*0.5;let r=b+(c-b)*0.5;
  (l*self.0[0]+b*self.0[1])+r*self.0[2]
 }
 pub(crate) fn vector(self,a:bevy::prelude::Vec3,b:bevy::prelude::Vec3,c:bevy::prelude::Vec3)->bevy::prelude::Vec3{
  bevy::prelude::Vec3::new(self.scalar(a.x,b.x,c.x),self.scalar(a.y,b.y,c.y),self.scalar(a.z,b.z,c.z))
 }
}
/// Buffer cursor update: the last sample advances to the sentinel; other
/// samples advance by 1 for the ordinary multiplier, otherwise by
/// previous/current multiplier quotient, clamped to the last sample.
/// Recovered from 0x3480898..0x34808f4. No live transition mapping implied.
pub(crate) fn next_buffer_index(index:u32,len:u32,previous_multiplier:u32,current_multiplier:u32)->Option<u32>{
 let last=len.checked_sub(1)?;if index>last||current_multiplier==0{return None}
 if index==last{return index.checked_add(1)}
 let delta=if previous_multiplier<2{1}else{previous_multiplier/current_multiplier};
 Some(index.saturating_add(delta).min(last))
}
#[cfg(test)]mod native_pose_weights_tests{
 use super::*;
 #[test]fn discrete_weights_match_full_native_generator(){
  let a=[2.,9.,-4.];let b=[6.,1.,8.];let c=[17.,-3.,5.];
  for n in [1,2,3,4,9,36,59]{
   let expected=quadratic_samples(a,b,c,n).unwrap();
   for k in 0..n{let w=SampleWeights::at(n,k).unwrap();for i in 0..3{
    assert_eq!(w.scalar(a[i],b[i],c[i]).to_bits(),expected[k as usize][i].to_bits());
   }}
  }
  assert!(SampleWeights::at(3,3).is_none());
 }
 #[test]fn native_buffer_cursor_and_sentinel(){
  assert_eq!(next_buffer_index(0,3,1,1),Some(1));
  assert_eq!(next_buffer_index(1,3,1,1),Some(2));
  assert_eq!(next_buffer_index(2,3,1,1),Some(3));
  assert_eq!(next_buffer_index(1,5,4,2),Some(3));
  assert_eq!(next_buffer_index(1,5,2,4),Some(1));
  assert_eq!(next_buffer_index(3,5,9,1),Some(4));
  assert_eq!(next_buffer_index(0,0,1,1),None);
 }
}
'''
edit("src/original_animation_playback.rs",kernel)
# Use the actual 3D authored depth table and XY geometry in one sample.
# Do not invent out-of-range poses, missing depth or subframe phases.
def rag(s):
 return rep(s,'pub fn frame(points:&[Vec3;N],x:f32,facing:f32)->Frame {',r'''/// Native quadratic sample with explicit authored triple and buffer index.
 /// Callers must resolve native transition state before using this for live movement.
 #[allow(dead_code)]
 pub(crate) fn native_world_sample(lib:&crate::assets::Library,clip:&str,center:usize,
  weights:crate::original_animation_playback::SampleWeights,x:f32,facing:f32,elevation:f32)->Option<[Vec3;N]>{
  let c=lib.db.clips.get(clip)?;let d=data().depth.get(clip)?;
  let l=center.checked_sub(1)?;let r=center.checked_add(1)?;
  if c.fps!=30.||r>=c.frames.len()||r>=d.frames||
   [l,center,r].into_iter().any(|i|c.frames[i].points.len()!=N){return None}
  let at=|i:usize|world_points_at(&c.frames[i],clip,2.*i as f32,0.,1.,0.);
  let (a,b,c)=(at(l),at(center),at(r));
  Some(std::array::from_fn(|i|{let v=weights.vector(a[i],b[i],c[i]);Vec3::new(x+v.x*facing,v.y+elevation,v.z)}))
 }
pub fn frame(points:&[Vec3;N],x:f32,facing:f32)->Frame {''')
edit("src/ragdoll.rs",rag)
def phys(s):
 return s+r'''
/// One shared native sample for geometry and root motion. Existing tracks are
/// in authored-frame units; identical weights must be used on both axes of
/// movement rather than interpolating the visible skeleton independently.
#[allow(dead_code)]
pub(crate) fn native_kinematic_sample(lib:&Library,clip:&str,center:usize,
 interval:u32,step:u32,x:f32,facing:f32,elevation:f32)->Option<(crate::transition::Pose,f32)>{
 let w=crate::original_animation_playback::SampleWeights::at(interval,step)?;
 let track=data().tracks.get(clip)?;
 let l=center.checked_sub(1)?;let r=center.checked_add(1)?;
 let root=w.scalar(*track.get(l)?,*track.get(center)?,*track.get(r)?);
 let pose=ragdoll::native_world_sample(lib,clip,center,w,x,facing,elevation)?;
 Some((pose,root))
}
#[cfg(test)]mod native_shared_pose_tests{
 use super::*;
 #[test]fn explicit_native_sample_uses_all_three_axes_and_root(){
  use crate::assets::{ClipDb,Library};
  let mut db:ClipDb=serde_json::from_str(include_str!("../assets/fight/clips.json")).unwrap();
  crate::equipment::add_clips(&mut db);crate::ragdoll::add_clips(&mut db);
  let lib=Library{db,pages:vec![],bg:Handle::default(),front:Handle::default()};
  let (clip,center,pose,root)=data().tracks.iter().filter(|(_,t)|t.len()>3).find_map(|(name,_)|{
   native_kinematic_sample(&lib,name,1,3,2,0.,1.,0.).map(|(p,r)|(name,1usize,p,r))
  }).expect("at least one imported clip with matching 3D depth and root");
  let a=ragdoll::world_points_at(lib.frame(clip,center),clip,2.*center as f32,0.,1.,0.);
  let b=ragdoll::world_points_at(lib.frame(clip,center+1),clip,2.*(center+1) as f32,0.,1.,0.);
  for i in 0..crate::transition::N{assert!(pose[i].distance((a[i]+b[i])*0.5)<0.001);}
  let t=&data().tracks[clip];assert!((root-(t[center]+t[center+1])*0.5).abs()<0.001);
  let (mirrored,_)=native_kinematic_sample(&lib,clip,center,3,2,12.,-1.,7.).unwrap();
  for i in 0..crate::transition::N{
   assert!((mirrored[i].x-(12.-pose[i].x)).abs()<0.001);
   assert!((mirrored[i].y-(7.+pose[i].y)).abs()<0.001);
   assert_eq!(mirrored[i].z,pose[i].z);
  }
  assert!(native_kinematic_sample(&lib,clip,0,3,0,0.,1.,0.).is_none());
 }
 #[test]fn active_reaction_identity_precedes_equipment(){
  let mut a=Actor::new(0.,1.,crate::inventory::Weapon::Fists);
  a.react(Move::Hit,Some(("middle_hit","MiddleHit")));
  assert_eq!(source_move(&a),Some("MiddleHit"));
 }
}
'''
edit("src/physics.rs",phys)
report={"native_sha256":identity["release_native_sha256"],
 "additional_inspected_regions":[{"method":m,"va":a,"length":n,"sha256":h} for m,a,n,h in evidence],
 "native_initial_counters_0x6c_through_0x78":[0,0,-3,0],
 "native_buffer_initial_cursor":2147483647,
 "native_pose_sample_cursor":"0..length-1, length is exhausted sentinel; non-final stride is 1 if prior multiplier <2, otherwise prior/current integer quotient",
 "sample_geometry":"67 XYZ nodes and root displacement, common native f32 weights, explicit source triple and buffer index",
 "live_change":"active reaction source identity",
 "live_pose_sampler_enabled":False,
 "remaining":["Synthetic entry/exit poses and their exact native-to-imported frame identity mapping","Native node skip predicates, root offset and transition state","Rule/perk speed multiplier state","Bind runtime native phase before enabling shared geometry sample","Device and CI verification"]}
(R/"analysis/native_pose_bridge_report.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
print("Native pose bridge: shared XYZ/root sample, exact buffer cursor and active reaction identity; live spline phase not guessed")
