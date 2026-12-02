//! Source-derived kinematic motion and capsule collisions. Impulse integration is a reconstruction,
//! not a reproduction of the original IL2CPP constraint solver.
use bevy::prelude::*;
use serde::Deserialize;
use std::{collections::BTreeMap,sync::OnceLock};
use crate::{core::Actor,animation::Move,assets::{Library,Frame},equipment,ragdoll};
#[derive(Deserialize)] pub struct Parameters{pub fps:u32,pub friction:f32,pub gravity:f32,pub iterations:usize}
#[derive(Clone,Copy,Deserialize)] pub struct Edge{pub radius:f32,pub margin1:f32,pub margin2:f32}
#[derive(Deserialize)] struct BodyEdge{name:String,a:usize,b:usize,head:bool,#[serde(flatten)] edge:Edge}
#[derive(Deserialize,Debug)]pub struct DamageTerm{pub attribute:String,pub shift:f32}
#[derive(Deserialize,Debug)] pub struct Attack{pub start:usize,pub end:usize,pub damage:f32,pub edges:Vec<String>,pub impulse:[f32;3],pub reaction:String,pub attack_id:String,pub damage_types:Vec<DamageTerm>,#[serde(default)]pub defense_types:Vec<DamageTerm>,pub body_part:String,pub no_critical:bool,pub ignores_block:bool,pub style_factor:f32}
#[derive(Deserialize)] struct Motion{attacks:Vec<Attack>,guards:Vec<[usize;2]>,midframes:u32}
#[derive(Deserialize)] struct Data{selected:BTreeMap<String,Motion>,params:Parameters,body:Vec<BodyEdge>,skeleton_edges:BTreeMap<String,Edge>,model_edges:BTreeMap<String,BTreeMap<String,Edge>>,tracks:BTreeMap<String,Vec<f32>>,moves:BTreeMap<String,Motion>,by_clip:BTreeMap<String,String>}
fn data()->&'static Data{static DB:OnceLock<Data>=OnceLock::new();DB.get_or_init(||serde_json::from_str(include_str!("../assets/equipment/physics.json")).expect("original physics data"))}
pub fn fps()->f64{crate::transition::HZ as f64}
fn motion(a:&Actor)->Option<&'static Motion>{let db=data();if crate::boss::flight(a){if let Some(c)=crate::magic_casts::cast(&a.status.extra.cast_subtype){return db.moves.get(&c.r#move);}}if let Some((action,_,name))=a.reaction{if action==a.anim.action{return db.moves.get(name)}}if let Some(m)=equipment::motion(a,a.anim.action){let key=format!("{}|{}|{}",equipment::family(a),m.name,m.clip);return db.selected.get(&key).or_else(||db.moves.get(&m.name))}let name=db.by_clip.get(a.clip())?;db.moves.get(name)}
pub fn source_move(a:&Actor)->Option<&'static str>{if let Some(n)=crate::boss191::source(a){return Some(n)}if let Some(m)=equipment::motion(a,a.anim.action){Some(m.name.as_str())}else{data().by_clip.get(a.clip()).map(String::as_str)}}
pub fn sample_tick(a:&Actor)->f32{if state_clip_same(a,a.clip()){a.motion.sample_tick}else{a.anim.tick as f32}}
pub fn attacks(a:&Actor)->&'static [Attack]{motion(a).map(|m|m.attacks.as_slice()).unwrap_or(&[])}
pub fn named_attack(movement:&str,id:&str)->Option<&'static Attack>{data().moves.get(movement)?.attacks.iter().find(|a|a.attack_id==id)}
pub fn guard(a:&Actor,attacker:&Actor)->bool{if a.motion.ragdoll.is_some()||(attacker.x-a.x)*a.facing<0.||a.status.stun>0||a.hp<=0.{return false}if a.anim.action==Move::Block{return true}let f=a.anim.frame();motion(a).is_some_and(|m|m.guards.iter().any(|r|r[0]<=f&&f<=r[1]))}
#[derive(Clone,Debug,Default)] pub struct MotionState{
 clip:String, sample_tick:f32, facing:f32, pub elevation:f32,pub vertical_speed:f32,
 kinematic:Option<crate::transition::Pose>, anchor_x:f32, anchor_y:f32, depth_offset:f32,
 blend:Option<crate::transition::Blend>,pub ragdoll:Option<ragdoll::Ragdoll>,
 last_world:Option<crate::transition::Pose>,previous_world:Option<crate::transition::Pose>,advanced_since_capture:bool,pub flex:crate::flex::EquipmentFlex,
}
fn sample_at(track:&[f32],tick:f32)->f32{let k=tick.max(0.)*0.5;let i=k.floor() as usize;let a=track[i.min(track.len()-1)];let b=track[(i+1).min(track.len()-1)];a+(b-a)*(k-i as f32)}
/// Authored root displacement in clip frames, relative to the first frame.
pub fn root_displacement(clip:&str,frame:f32)->f32{data().tracks.get(clip).filter(|v|!v.is_empty()).map(|v|sample_at(v,frame*2.)-v[0]).unwrap_or(0.)}
#[cfg(test)]fn sample(track:&[f32],tick:u32)->f32{sample_at(track,tick as f32)}
/// Current pose including corrections since the last kinematic sample. Never jumps to a
/// newly selected animation until that animation is actually sampled by advance().
pub fn current_world(a:&Actor,lib:&Library)->crate::transition::Pose{
 if let Some(r)=&a.motion.ragdoll{return r.world();}
 if let Some(mut p)=a.motion.kinematic{let delta=Vec3::new(a.x-a.motion.anchor_x,a.motion.elevation-a.motion.anchor_y,0.);for v in &mut p{*v+=delta;}return p;}
 ragdoll::world_points(&lib.sample(a.clip(),a.anim.tick),a.clip(),a.anim.tick,a.x,a.facing,a.motion.elevation)
}
/// Current NPivot for source spatial predicates, with a neutral fallback for uninitialised poses.
/// Source coordinates use Y down; this port's world uses Y up.
pub fn event_pivot(a:&Actor)->Vec2{
 if let Some(r)=&a.motion.ragdoll{return r.world()[18].truncate();}
 if let Some(p)=&a.motion.kinematic{return p[18].truncate()+Vec2::new(a.x-a.motion.anchor_x,a.motion.elevation-a.motion.anchor_y);}
 Vec2::new(a.x,106.+a.motion.elevation)
}
pub fn release_velocity(a:&Actor,now:&crate::transition::Pose)->crate::transition::Pose{history_velocity(a,now)}
fn history_velocity(a:&Actor,now:&crate::transition::Pose)->crate::transition::Pose{
 let old=if a.motion.advanced_since_capture{a.motion.last_world.as_ref()}else{a.motion.previous_world.as_ref()};
 old.map(|p|crate::transition::velocity(p,now)).unwrap_or([Vec3::ZERO;67])
}
/// Capture after separation and hit events, so the renderer and next release inherit
/// the corrected pose, not a stale, pre-collision sample.
pub fn advance_flex(a:&mut Actor,lib:&Library){let p=current_world(a,lib);crate::flex::advance(a,&p);}
pub fn capture(a:&mut Actor,lib:&Library){let p=current_world(a,lib);a.motion.previous_world=a.motion.last_world.replace(p);a.motion.advanced_since_capture=false;}
pub fn presented(a:&Actor,lib:&Library,alpha:f32)->crate::transition::Pose{
 let current=a.motion.last_world.unwrap_or_else(||current_world(a,lib));
 let previous=a.motion.previous_world.unwrap_or(current);
 crate::transition::interpolate(&previous,&current,alpha)
}
pub fn render_pose(a:&Actor,lib:&Library,alpha:f32)->(Frame,f32){let p=presented(a,lib,alpha);let x=p[18].x; (ragdoll::frame(&p,x,a.facing),x)}
pub fn render_camera(actors:&[Actor;2],lib:&Library,alpha:f32)->f32{((presented(&actors[0],lib,alpha)[18].x+presented(&actors[1],lib,alpha)[18].x)*0.5).clamp(-80.,80.)}
/// Simulation at 120 Hz; clip ticks remain in original 60 Hz units. The first
/// half-step samples the midpoint, the second samples the full authored tick.
fn state_clip_same(a:&Actor,clip:&str)->bool{a.motion.clip==clip&&a.motion.facing==a.facing}
pub fn advance(a:&mut Actor,first_half:bool,lib:&Library){
 use crate::transition::{DT,RATIO,Blend};
 if let Some(mut r)=a.motion.ragdoll.take(){
  r.step();a.x=r.x();a.motion.elevation=0.;a.motion.vertical_speed=0.;a.push=0.;
  if a.hp>0.&&r.ready_for_recovery(){recover(a,lib,r,first_half);}else{a.motion.ragdoll=Some(r);}
  a.motion.advanced_since_capture=true;return;
 }
 let clip=a.clip();let mid=motion(a).map(|m|m.midframes).unwrap_or(2).min(6);
 let mut tick=a.anim.pose_tick(first_half);let authored_start=a.anim.source_clock().map(|c|c.start_tick() as f32);let step_start=a.anim.span(first_half).0;if a.status.slow>0&&state_clip_same(a,clip){tick=tick.max(a.motion.sample_tick);}
 if a.motion.blend.as_ref().is_some_and(|b|b.recovery)&&a.motion.clip==clip{tick=a.motion.sample_tick;}
 let old=current_world(a,lib);let velocity=history_velocity(a,&old);
 let flight=crate::boss::flight(a);let boss=&a.status.boss;let state=&mut a.motion;let db=data();
 let changed=state.clip!=clip||state.facing!=a.facing||tick<state.sample_tick;
 let mut delta=0.;
 if let Some(track)=db.tracks.get(clip).map(Vec::as_slice).or_else(||ragdoll::recovery_track(clip)).or_else(||crate::magic_casts::root(clip)){
  if !track.is_empty(){let sample=|t|{let v=sample_at(track,t);if flight{crate::boss::flight_root(boss,v,track[0])}else{v}};if !changed{delta=sample(tick)-sample(state.sample_tick);}else if let Some(start)=authored_start{if state.clip!=clip||tick<state.sample_tick{delta=sample(tick)-sample(step_start.max(start).min(tick));}}else if tick<=2.{delta=sample(tick)-sample(0.);}}
 }
 if changed {state.blend=if state.kinematic.is_some()&&mid>0{Some(Blend::new(old,velocity,mid*RATIO,false,0.))}else{None};}
 let shift=state.blend.as_mut().map(Blend::advance).unwrap_or(0.);
 let step=DT*db.params.fps as f32;let damping=(1.-db.params.friction).clamp(0.,1.).powf(step);
 a.x=(a.x+delta*a.facing+a.push*DT+shift).clamp(-ragdoll::WALL,ragdoll::WALL);a.push*=damping;
 if state.elevation>0.||state.vertical_speed>0.{state.vertical_speed-=db.params.gravity*db.params.fps.pow(2) as f32*DT;state.elevation+=state.vertical_speed*DT;if state.elevation<=0.{state.elevation=0.;state.vertical_speed=0.;}}
 let next=lib.sample_at(clip,tick);let root_remaining=state.blend.as_ref().filter(|b|b.recovery).map(|b|b.root_shift-b.applied_shift).unwrap_or(0.);
 let mut target=ragdoll::world_points_at(&next,clip,tick,(a.x+root_remaining).clamp(-ragdoll::WALL,ragdoll::WALL),a.facing,state.elevation);for p in &mut target{p.z+=state.depth_offset;}
 let mut p=target;
 if let Some(blend)=&state.blend{p=blend.sample(&target);if blend.recovery{ragdoll::stabilize_recovery(&mut p,&blend.from,&target,blend.progress());}}
 if state.blend.as_ref().is_some_and(Blend::done){state.blend=None;}
 state.kinematic=Some(p);state.anchor_x=a.x;state.anchor_y=state.elevation;state.clip=clip.into();state.sample_tick=tick;state.facing=a.facing;state.advanced_since_capture=true;
}
/// Transfer the exact world-space pose and its velocity into physical simulation.
pub fn start_ragdoll(a:&mut Actor,lib:&Library,dir:f32,imp:[f32;3],point:Option<Vec2>)->bool {
 if a.armor_id=="BODY_GATEKEEPER" {return false;}
 let vector=Vec3::new(dir*imp[0],imp[1],imp[2]);
 let point=point.unwrap_or(Vec2::new(a.x,120.+a.motion.elevation));
 if let Some(r)=&mut a.motion.ragdoll {r.kick(point,vector,0.);return true;}
 let world=current_world(a,lib);
 let velocity=history_velocity(a,&world);
 let old=std::array::from_fn(|i|world[i]-velocity[i]*crate::transition::DT);
 let mut r=ragdoll::Ragdoll::new(world,Some(&old));
 // Inherited pose velocity already contains movement/previous impulses. Do not double it.
 let extra=if a.motion.last_world.is_none(){Vec3::new(a.push,a.motion.vertical_speed,0.)}else{Vec3::ZERO};
 r.kick(point,vector+extra,dir);
 a.anim=crate::animation::Animator{action:Move::Fall,tick:0,connected:false,hit_mask:0,clock:None};a.reaction=None;
 a.motion.elevation=0.;a.motion.vertical_speed=0.;a.push=0.;a.x=r.x();a.motion.ragdoll=Some(r);a.motion.blend=None;true
}
fn recover(a:&mut Actor,lib:&Library,r:ragdoll::Ragdoll,first_half:bool){
 let back=r.back();let (clip,name,tick)=ragdoll::recovery(back);
 let direction=r.anchor(false).x-r.neck_x();if direction.abs()>1.{a.facing=direction.signum();}
 let anchor=if back{1}else{18};let target=lib.sample(clip,tick);
 let target_x=(r.anchor(back).x-target.points[anchor][0]*a.facing).clamp(-ragdoll::WALL,ragdoll::WALL);
 // Retain the physical pivot; move toward the original recovery anchor gradually.
 a.x=r.x();let from=r.world();let velocity=r.velocity();
 a.react(Move::Hit,Some((clip,name)));a.anim.tick=tick;
 a.motion.clip=clip.into();a.motion.sample_tick=tick as f32;a.motion.facing=a.facing;a.motion.kinematic=Some(from);
 a.motion.anchor_x=a.x;a.motion.anchor_y=0.;
 let mut goal=ragdoll::world_points(&target,clip,tick,target_x,a.facing,0.);
 // The original recovery Align explicitly uses X and Z. Keep the physical depth anchor.
 let z=r.anchor(back).z-goal[anchor].z;a.motion.depth_offset=z;for p in &mut goal{p.z+=z;}
 let next_tick=tick as f32+0.5;let root=ragdoll::recovery_track(clip).map(|t|(sample_at(t,next_tick)-sample_at(t,tick as f32))*a.facing).unwrap_or(0.);
 let mut next=ragdoll::world_points_at(&lib.sample_at(clip,next_tick),clip,next_tick,(target_x+root).clamp(-ragdoll::WALL,ragdoll::WALL),a.facing,0.);for p in &mut next{p.z+=z;}
 let duration=crate::transition::recovery_ticks(&from,&goal,first_half);
 let mut blend=crate::transition::Blend::new(from,velocity,duration,true,target_x-a.x);blend.end_velocity=crate::transition::velocity(&goal,&next);a.motion.blend=Some(blend);
}
pub fn recovering(a:&Actor)->bool{a.motion.blend.as_ref().is_some_and(|b|b.recovery)}
pub fn protected(a:&Actor)->bool{a.motion.ragdoll.is_none()&&(crate::boss::flight(a)||matches!(crate::boss191::source(a),Some("TitanThrowForward"|"TitanThrowForwardV"|"KiboAbilityStartPlayerHit"|"KiboHit"))||ragdoll::recovery_protected(a.clip(),a.anim.tick))}
pub fn unstable(a:&Actor)->bool{
 if a.motion.ragdoll.is_some(){return true;}if protected(a)||a.anim.action==Move::Block{return false;}
 let frame=a.anim.frame();if motion(a).is_some_and(|m|m.guards.iter().any(|r|r[0]<=frame&&frame<=r[1])){return false;}
 let name=if let Some((action,_,name))=a.reaction.filter(|(action,_,_)|*action==a.anim.action){let _=action;name}else if let Some(m)=equipment::motion(a,a.anim.action){m.name.as_str()}else{data().by_clip.get(a.clip()).map(String::as_str).unwrap_or("")};
 ragdoll::unstable(name,a.clip(),a.anim.frame())
}
/// Trigger physical falls for KOs, explicit original Physycal events and interrupted
/// unstable intervals. Scripted throws release into physics at the end of their clip.
pub fn physical_hit(a:&mut Actor,lib:&Library,dir:f32,imp:[f32;3],point:Option<Vec2>,event:&str,blocked:bool)->bool{
 if crate::boss::no_fall(a)&&a.motion.ragdoll.is_none(){return false;}
 if a.anim.action==Move::Thrown&&a.motion.ragdoll.is_none(){return false;}
 let should=a.motion.ragdoll.is_some()||a.hp<=0.||(!blocked&&(event=="Physycal"||event=="Physical"||unstable(a)));
 should&&start_ragdoll(a,lib,dir,if blocked{imp.map(|v|v*0.2)}else{imp},point)
}
pub fn finish_throw(a:&mut Actor,lib:&Library){if a.anim.action==Move::Thrown&&a.anim.frame()+1>=lib.len(a.clip()){
 let dir=-a.facing;if !start_ragdoll(a,lib,dir,[0.,0.,0.],None){a.react(if a.hp<=0.{Move::Fall}else{Move::Idle},None);}
}}

pub fn impulse(a:&mut Actor,dir:f32,imp:[f32;3],blocked:bool){let factor=if blocked{0.12}else{0.35};a.push+=dir*imp[0]*factor;if !blocked&&imp[1]>0.{a.motion.vertical_speed+=imp[1]*factor;}}
#[derive(Clone,Copy)]pub struct Capsule{pub a:Vec2,pub b:Vec2,pub radius:f32,pub head:bool}
fn world(a:&Actor,p:Vec2)->Vec2{Vec2::new(a.x+a.facing*p.x,p.y+a.motion.elevation)}
fn capsule(a:&Actor,p:Vec2,q:Vec2,e:Edge,head:bool)->Capsule{Capsule{a:world(a,p+(q-p)*e.margin1),b:world(a,q+(p-q)*e.margin2),radius:e.radius.max(0.),head}}
pub fn body(a:&Actor,f:&Frame)->Vec<Capsule>{data().body.iter().filter_map(|e|Some(capsule(a,Vec2::from_array(*f.points.get(e.a)?),Vec2::from_array(*f.points.get(e.b)?),e.edge,e.head))).collect()}
/// Damage targets include the original body capsules and source arm/finger radii.
/// Keep body() unchanged for movement separation (hands must not push fighters apart).
pub fn hurt_body(a:&Actor,f:&Frame)->Vec<Capsule>{hurt_body_regions(a,f).into_iter().map(|(c,_)|c).collect()}
pub fn hurt_body_regions(a:&Actor,f:&Frame)->Vec<(Capsule,bool)>{let mut out:Vec<_>=data().body.iter().filter_map(|e|Some((capsule(a,Vec2::from_array(*f.points.get(e.a)?),Vec2::from_array(*f.points.get(e.b)?),e.edge,e.head),e.name.starts_with("EThigh")||e.name.starts_with("ECalf")||e.name.starts_with("EInstep")))).collect();for name in ["EArm_1","EForearm_1","EHand_1","EFingers_1","EArm_2","EForearm_2","EHand_2","EFingers_2"]{if let (Some(e),Some((p,q)))=(data().skeleton_edges.get(name),equipment::rig_edge(name,f)){out.push((capsule(a,p,q,*e,false),false));}}out}
pub fn weapon_edge_name(name:&str)->bool{!data().skeleton_edges.contains_key(name)}
/// Current sample time used for guarding, in authored frame units.
pub fn guard_at(a:&Actor,source_x:f32,victim_x:f32,frame:f32)->bool{if a.motion.ragdoll.is_some()||(source_x-victim_x)*a.facing<0.||a.status.stun>0||a.hp<=0.{return false;}if a.anim.action==Move::Block{return true;}motion(a).is_some_and(|m|m.guards.iter().any(|r|r[0] as f32<=frame&&frame<(r[1]+1) as f32))}
pub fn attack_edge(a:&Actor,f:&Frame,name:&str)->Option<(Capsule,bool)>{if let Some(c)=crate::boss_geometry::edge(a,f,name){return Some((c,false));}let db=data();if let Some(w)=equipment::weapon_model(a){if let Some((p,q))=w.edge(name,f).map(|(p,q)|{if let (Some(state),Some([i,j]))=(a.motion.flex.weapon.as_ref().filter(|s|equipment::model_keys(a)[2].is_some_and(|k|s.matches_key(k))),w.edge_indices(name)){let local=|v:Vec3|Vec2::new((v.x-a.x)*a.facing,v.y-a.motion.elevation);(state.vertex(i,1.).map(local).unwrap_or(p),state.vertex(j,1.).map(local).unwrap_or(q))}else{(p,q)}}){if let Some(e)=equipment::item(&a.weapon_id).and_then(|i|db.model_edges.get(&i.model)).or_else(||if a.weapon_id.is_empty(){db.model_edges.get("mdl_weapon_cool_katana")}else{None}).and_then(|m|m.get(name)){return Some((capsule(a,p,q,*e,false),!db.skeleton_edges.contains_key(name)))}}}let e=*db.skeleton_edges.get(name)?;let (p,q)=equipment::body_model(a).edge(name,f).or_else(||equipment::rig_edge(name,f))?;Some((capsule(a,p,q,e,false),false))}
fn cross(a:Vec2,b:Vec2)->f32{a.x*b.y-a.y*b.x}
pub fn segment_distance(a:Vec2,b:Vec2,c:Vec2,d:Vec2)->f32{let u=b-a;let v=d-c;let den=cross(u,v);if den.abs()>1e-6{let t=cross(c-a,v)/den;let s=cross(c-a,u)/den;if (0.0..=1.0).contains(&t)&&(0.0..=1.0).contains(&s){return 0.}}crate::skeleton::distance(a,c,d).min(crate::skeleton::distance(b,c,d)).min(crate::skeleton::distance(c,a,b)).min(crate::skeleton::distance(d,a,b))}
pub fn overlaps(a:Capsule,b:Capsule)->bool{segment_distance(a.a,a.b,b.a,b.b)<=a.radius+b.radius}
pub fn pose(a:&Actor,lib:&Library)->Frame{let mut f=ragdoll::frame(&current_world(a,lib),a.x,a.facing);for p in &mut f.points{p[1]-=a.motion.elevation;}f}
pub fn separate(a:&mut Actor,b:&mut Actor,lib:&Library){let af=pose(a,lib);let bf=pose(b,lib);
 if a.motion.ragdoll.is_some()||b.motion.ragdoll.is_some(){
  if a.motion.ragdoll.is_some()&&b.motion.ragdoll.is_none(){let contacts=body(b,&bf);if let Some(r)=&mut a.motion.ragdoll{r.collide_kinematic(&contacts);a.x=r.x();}}
  else if b.motion.ragdoll.is_some()&&a.motion.ragdoll.is_none(){let contacts=body(a,&af);if let Some(r)=&mut b.motion.ragdoll{r.collide_kinematic(&contacts);b.x=r.x();}}
  return;
 }for _ in 0..data().params.iterations{let ac=body(a,&af);let bc=body(b,&bf);let mut penetration=0f32;for p in &ac{for q in &bc{let overlap=p.radius+q.radius-segment_distance(p.a,p.b,q.a,q.b);penetration=penetration.max(overlap);}}if penetration<=0.{break}let sign=if b.x>=a.x{1.}else{-1.};let shift=penetration.min(30./crate::transition::RATIO as f32)*0.5;let ax=(a.x-sign*shift).clamp(-420.,420.);let bx=(b.x+sign*shift).clamp(-420.,420.);let left=(shift-(ax-a.x).abs()).max(0.);let right=(shift-(bx-b.x).abs()).max(0.);a.x=(ax-sign*right).clamp(-420.,420.);b.x=(bx+sign*left).clamp(-420.,420.);}}
#[cfg(test)]mod tests{use super::*;#[test]fn crossing_capsules(){assert_eq!(segment_distance(Vec2::new(-1.,0.),Vec2::new(1.,0.),Vec2::new(0.,-1.),Vec2::new(0.,1.)),0.);assert!((segment_distance(Vec2::ZERO,Vec2::X,Vec2::Y,Vec2::ONE)-1.).abs()<1e-5);}#[test]fn original_root(){let t=&data().tracks["step_forward"];assert!((sample(t,30)-sample(t,0)-66.).abs()<1.);assert_eq!(data().body.len(),13);assert_eq!(data().params.iterations,2);}}

#[derive(Deserialize)]struct Reaction{clip:String,#[serde(rename="move")] name:String}
#[derive(Deserialize)]struct Reactions{mapping:BTreeMap<String,BTreeMap<String,Reaction>>}
pub fn reaction(event:&str,blocked:bool,dead:bool)->Option<(&'static str,&'static str)>{static R:OnceLock<Reactions>=OnceLock::new();let r=R.get_or_init(||serde_json::from_str(include_str!("../assets/equipment/reactions.json")).expect("reactions"));let k=if dead{"fall"}else if blocked{"guard"}else{"hit"};let a=r.mapping.get(k)?.get(event)?;Some((&a.clip,&a.name))}

#[cfg(test)]
mod ragdoll_integration_tests {
 use super::*;
 use crate::{assets::ClipDb,core::Fight,inventory::Weapon};
 fn library()->Library {
  let mut db:ClipDb=serde_json::from_str(include_str!("../assets/fight/clips.json")).unwrap();
  crate::equipment::add_clips(&mut db);crate::ragdoll::add_clips(&mut db);
  Library{db,pages:vec![],bg:Handle::default(),front:Handle::default()}
 }
 #[test]fn ordinary_block_preserved_and_physical_hit_recovers(){
  let lib=library();let mut f=Fight::default();let a=&mut f.actors[0];a.x=0.;a.weapon=Weapon::Fists;advance(a,false,&lib);capture(a,&lib);
  assert!(!physical_hit(a,&lib,1.,[525.,0.,0.],None,"Middle",true));
  assert!(physical_hit(a,&lib,1.,[525.,150.,200.],None,"Physycal",false));
  assert!(a.motion.ragdoll.is_some());assert_eq!(a.anim.action,Move::Fall);
  for _ in 0..721{advance(a,false,&lib);capture(a,&lib);if a.motion.ragdoll.is_none(){break;}}
  assert!(a.motion.ragdoll.is_none());assert!(matches!(a.clip(),"standup"|"standup_back"));assert!(protected(a));
  assert!(pose(a,&lib).points.iter().flatten().all(|v|v.is_finite()));
 }
 #[test]fn dead_actor_does_not_get_up(){
  let lib=library();let mut f=Fight::default();let a=&mut f.actors[0];a.x=0.;a.weapon=Weapon::Fists;advance(a,false,&lib);capture(a,&lib);a.hp=0.;
  assert!(physical_hit(a,&lib,-1.,[350.,0.,0.],None,"Middle",false));
  for _ in 0..721{advance(a,false,&lib);capture(a,&lib);}
  assert!(a.motion.ragdoll.is_some());assert_eq!(a.hp,0.);assert_eq!(a.anim.action,Move::Fall);
 }
 #[test]fn authored_throw_releases_into_physics(){
  let lib=library();let mut f=Fight::default();let a=&mut f.actors[0];a.weapon=Weapon::Fists;a.anim.set(Move::Thrown);a.anim.tick=((lib.len(a.clip())-1)*2) as u32;
  advance(a,false,&lib);capture(a,&lib);finish_throw(a,&lib);assert!(a.motion.ragdoll.is_some());assert_eq!(a.anim.action,Move::Fall);
 }
 #[test]fn original_unstable_interval(){
  let mut f=Fight::default();let a=&mut f.actors[0];a.react(Move::Hit,Some(("middle_hit","MiddleHit")));a.anim.tick=8;assert!(unstable(a));a.anim.tick=0;assert!(!unstable(a));
 }
}

#[cfg(test)]mod continuity_tests{
 use super::*;use crate::{core::Fight,assets::ClipDb,inventory::Weapon};
 fn library()->Library{let mut db:ClipDb=serde_json::from_str(include_str!("../assets/fight/clips.json")).unwrap();crate::equipment::add_clips(&mut db);crate::ragdoll::add_clips(&mut db);Library{db,pages:vec![],bg:Handle::default(),front:Handle::default()}}
 #[test]fn no_pose_jump_at_release_or_recovery(){let lib=library();let mut f=Fight::default();let a=&mut f.actors[0];a.weapon=Weapon::Fists;advance(a,false,&lib);capture(a,&lib);let p=current_world(a,&lib);assert!(start_ragdoll(a,&lib,1.,[525.,150.,200.],None));assert_eq!(p,current_world(a,&lib));let mut r=a.motion.ragdoll.take().unwrap();for _ in 0..720{r.step();if r.ready_for_recovery(){break;}}let p=r.world();recover(a,&lib,r,false);assert_eq!(p,current_world(a,&lib));let duration=a.motion.blend.as_ref().unwrap().duration;for i in 0..duration{advance(a,i%2==0,&lib);capture(a,&lib);assert!(current_world(a,&lib).iter().all(|v|v.is_finite()));}assert!(a.motion.blend.is_none());let mut target=ragdoll::world_points(&lib.sample(a.clip(),a.anim.tick),a.clip(),a.anim.tick,a.x,a.facing,a.motion.elevation);for p in &mut target{p.z+=a.motion.depth_offset;}assert!(current_world(a,&lib).iter().zip(target).all(|(p,q)|p.distance(q)<1e-4));}
 #[test]fn interrupted_recovery_releases_exact_pose(){let lib=library();let mut f=Fight::default();let a=&mut f.actors[0];a.weapon=Weapon::Fists;advance(a,false,&lib);capture(a,&lib);assert!(start_ragdoll(a,&lib,1.,[525.,150.,200.],None));let mut r=a.motion.ragdoll.take().unwrap();for _ in 0..720{r.step();if r.ready_for_recovery(){break;}}recover(a,&lib,r,false);for i in 0..8{advance(a,i%2==0,&lib);capture(a,&lib);}let before=current_world(a,&lib);assert!(start_ragdoll(a,&lib,-1.,[350.,200.,0.],None));assert_eq!(before,current_world(a,&lib));assert!(!recovering(a));}
 #[test]fn separation_is_part_of_capture(){let lib=library();let mut f=Fight::default();let a=&mut f.actors[0];advance(a,false,&lib);let p=current_world(a,&lib);a.x+=7.;capture(a,&lib);assert!((presented(a,&lib,1.)[18].x-p[18].x-7.).abs()<1e-4);}
}
