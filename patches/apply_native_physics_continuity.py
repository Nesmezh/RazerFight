#!/usr/bin/env python3
"""Source-bound physics continuity; retain fallback for unresolved controllers."""
import json
from pathlib import Path
R=Path.cwd()
macro=json.loads((R/"analysis/native_ragdoll_macro_arena_report.json").read_text())
reaction=json.loads((R/"analysis/native_reaction_clock_report.json").read_text())
assert macro["direct_region_verification"] and macro["standard_link_total"]==193
assert macro["arena_count"]==96 and macro["render_catalog_matched"]==96
assert macro["native_sha256"]==reaction["native_sha256"]
assert reaction["confirmed_recovery_conditions"]["PhysicalAfterThrow"].startswith("direct permitted branch")
raw=json.loads((R/"analysis/native_transition_raw_frames.json").read_text())
# Only exact standard-rig raw victim clips. Unresolved aliases retain fallback.
clips=[k for k in ("throw_forward_v","armed_throw_forward_v","throw_through_the_back_v","armed_throw_through_the_back_v") if k in raw and raw[k]["frames"] and all(f[1]==67 for f in raw[k]["frames"])]
def rep(s,a,b):
    if s.count(a)!=1: raise RuntimeError(f"Expected one anchor, found {s.count(a)}: {a[:140]}")
    return s.replace(a,b,1)
def edit(path,f):
    p=R/path;s=p.read_text(encoding="utf-8");p.write_text(f(s),encoding="utf-8")

def physics(s):
    s=rep(s,"}for _ in 0..data().params.iterations{let ac=body(a,&af);let bc=body(b,&bf);",
             "}for _ in 0..data().params.iterations{let af=pose(a,lib);let bf=pose(b,lib);let ac=body(a,&af);let bc=body(b,&bf);")
    s=rep(s,"pub(crate) fn set_physical_arena(a:&mut Actor,arena:&str){",
             """pub(crate) fn arena_bounds(a:&Actor)->[f32;2]{
 a.motion.physical_arena.filter(|b|b[0].is_finite()&&b[1].is_finite()&&b[0]<b[1]).unwrap_or([-ragdoll::WALL,ragdoll::WALL])
}
pub(crate) fn set_physical_arena(a:&mut Actor,arena:&str){""")
    predicate="matches!(clip,"+ "|".join(json.dumps(k) for k in clips)+")" if clips else "{let _=clip;false}"
    s=rep(s,"pub fn start_ragdoll(a:&mut Actor,lib:&Library,dir:f32,imp:[f32;3],point:Option<Vec2>)->bool {",
             "fn native_throw_clip(clip:&str)->bool{"+predicate+"}\npub fn start_ragdoll(a:&mut Actor,lib:&Library,dir:f32,imp:[f32;3],point:Option<Vec2>)->bool {")
    s=rep(s," let mut r=ragdoll::Ragdoll::new(world,Some(&old));",
             " let native_throw=a.anim.action==Move::Thrown&&vector==Vec3::ZERO&&!crate::boss_geometry::active(a)&&!crate::boss::no_fall(a)&&native_throw_clip(a.clip())&&a.motion.previous_world.is_some()&&a.motion.last_world.is_some();\n let mut r=if native_throw{let mut r=ragdoll::Ragdoll::new_native(world,&old);r.set_native_bounds(a.motion.physical_arena);r}else{ragdoll::Ragdoll::new(world,Some(&old))};")
    s=rep(s," r.kick(point,vector+extra,dir);"," if !native_throw{r.kick(point,vector+extra,dir);}")
    return s+r'''
#[cfg(test)]mod source_physics_continuity_tests{
 use super::*;
 #[test]fn ordinary_throw_handoff_preserves_visible_pose(){
  let mut db:crate::assets::ClipDb=serde_json::from_str(include_str!("../assets/fight/clips.json")).unwrap();
  crate::equipment::add_clips(&mut db);crate::ragdoll::add_clips(&mut db);
  let lib=Library{db,pages:vec![],bg:Handle::default(),front:Handle::default()};
  let mut a=Actor::new(0.,1.,crate::inventory::Weapon::Fists);
  a.anim.set(Move::Thrown);
  a.anim.tick=((lib.len(a.clip())-1)*2) as u32;
  advance(&mut a,false,&lib);capture(&mut a,&lib);capture(&mut a,&lib);
  let expected=native_throw_clip(a.clip());let before=current_world(&a,&lib);
  finish_throw(&mut a,&lib);
  let r=a.motion.ragdoll.as_ref().unwrap();
  assert_eq!(r.native_physical(),expected);
  assert_eq!(r.world(),before);
 }
}
'''
edit("src/physics.rs",physics)
def rag(s):
    s=rep(s,"self.native_physical=false;\n        let d=data(); let com=self.points[d.com];",
             "if self.native_physical&&impulse==Vec3::ZERO&&tip_dir==0.{return;}\n        self.native_physical=false;\n        let d=data(); let com=self.points[d.com];")
    return s+r'''
#[cfg(test)]mod native_zero_impulse_tests{
 use super::*;
 #[test]fn zero_impulse_does_not_demote_native_solver(){
  let db:ClipDb=serde_json::from_str(include_str!("../assets/fight/clips.json")).unwrap();
  let p=world_points(&db.clips["stance_idle"].frames[0],"stance_idle",0,0.,1.,0.);
  let mut r=Ragdoll::new_native(p,&p);
  r.kick(Vec2::ZERO,Vec3::ZERO,0.);
  assert!(r.native_physical());assert_eq!(r.world(),p);
 }
}
'''
edit("src/ragdoll.rs",rag)
def damage(s):
    s=rep(s,"velocity:bevy::math::Vec2,spin:f32,inverse_inertia:f32,radius:f32,age:u32,sleep:u16,settled:bool,owner_clear:bool,",
             "velocity:bevy::math::Vec2,spin:f32,inverse_inertia:f32,radius:f32,age:u32,sleep:u16,settled:bool,owner_clear:bool,bounds:[f32;2],")
    s=rep(s,"fn boundaries(&mut self){use bevy::math::Vec2;let wall=crate::ragdoll::WALL;for n in [Vec2::Y,Vec2::X,Vec2::NEG_X]{\n  let plane=if n==Vec2::Y{0.}else{-wall};",
             "fn boundaries(&mut self){use bevy::math::Vec2;let [left,right]=self.bounds;for (n,plane) in [(Vec2::Y,0.),(Vec2::X,left),(Vec2::NEG_X,-right)]{")
    s=rep(s,"owner_clear:false})","owner_clear:false,bounds:crate::physics::arena_bounds(a)})")
    s=rep(s,"owner_clear:true}}","owner_clear:true,bounds:[-crate::ragdoll::WALL,crate::ragdoll::WALL]}}")
    # Integrate squared radius over actual rendered triangles, rather than
    # weighting every tessellated vertex equally. This remains a port adapter.
    s=rep(s,"let moment=(pts.iter().map(|p|p.distance_squared(center)).sum::<f32>()/(pts.len() as f32)).max(4.);",
             """let moment=(if area>1e-4{
  let mut weighted=0.;for t in pts.chunks_exact(3){let w=(t[1]-t[0]).perp_dot(t[2]-t[0]).abs()*0.5;let (x,y,z)=(t[0]-center,t[1]-center,t[2]-center);weighted+=w*(x.length_squared()+y.length_squared()+z.length_squared()+x.dot(y)+x.dot(z)+y.dot(z))/6.;}
  weighted/area
 }else{pts.iter().map(|p|p.distance_squared(center)).sum::<f32>()/(pts.len() as f32)}).max(4.);""")
    s=rep(s," #[test]fn no_floor_or_wall_penetration(){",
             """ #[test]fn source_arena_weapon_boundaries(){
  let mut d=test_weapon();d.bounds=crate::original_physical_arena::bounds("dojo").unwrap();
  assert_eq!(d.bounds,[-680.,680.]);d.pos=Vec2::new(700.,200.);d.boundaries();
  assert!(d.vertices.iter().all(|p|(d.pos+Dropped::rotate(Dropped::local(p),d.angle)).x<=680.02));
  d.pos=Vec2::new(-700.,200.);d.boundaries();
  assert!(d.vertices.iter().all(|p|(d.pos+Dropped::rotate(Dropped::local(p),d.angle)).x>=-680.02));
 }
 #[test]fn no_floor_or_wall_penetration(){""")
    return s
edit("src/damage.rs",damage)
report={"native_sha256":macro["native_sha256"],"source_arenas":96,"verified_standard_victim_clips":clips,
 "changes":["Refresh fighter collision geometry after each separation iteration","Use existing native full-step solver for verified standard throw victim release with captured history, without synthetic second impulse","Preserve native solver for zero-impulse repeat notifications","Bind dropped weapon boundaries to source arena Wall and Width","Area-weighted triangle inertia in reconstructed weapon solver"],
 "limitations":["Native PhysicalAfterThrow transition conditions and throw selection/damage controller are not fully recovered; existing admission and recovery scheduling retained","Weapon inertia and surface collision remain reconstructed, not the original multi-body disarm controller","Nonzero unsupported impacts, special rigs and unmapped clips retain existing fallback","No native-vs-port device trajectory comparison; CI pending"]}
(R/"analysis/native_physics_continuity_report.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
print("Physics continuity:",clips,"source arena bounds, refreshed contact geometry, no invented throw impulse")
