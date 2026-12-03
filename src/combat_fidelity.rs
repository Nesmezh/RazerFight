//! Source expressions and stage data; Aspect scalar decoded in Preview 13.
use std::{collections::BTreeMap,sync::OnceLock};
use serde::Deserialize;
#[derive(Deserialize)]struct Aspect{#[serde(rename="DoublingRange")] doubling:f32,#[serde(rename="Limit")] limit:f32,#[serde(rename="Antilimit")] antilimit:f32}
#[derive(Deserialize)]struct Chance{kind:String}
#[derive(Deserialize)]pub struct Stage{pub movement:String,pub attack_id:String,pub duration:u32,pub active_from:u32,pub active_until:u32,pub velocity_x:Option<f32>}
#[derive(Deserialize)]pub struct Stages{pub spawn_delay:u32,pub repeat_from:usize,pub stages:Vec<Stage>}
#[derive(Deserialize)]struct Data{aspect:Aspect,chance:BTreeMap<String,Chance>,magic_stages:BTreeMap<String,Stages>}
fn data()->&'static Data{static DB:OnceLock<Data>=OnceLock::new();DB.get_or_init(||serde_json::from_str(include_str!("../assets/data/combat_fidelity_preview12.json")).expect("source combat fidelity data"))}
/// Exact source argument: non-raid Aspect minus opposing EnchantmentResistance.
/// Native ARM64 arithmetic at 0x3018aac; no logistic approximation.
pub fn aspect_multiplier(aspect:f32,resistance:f32)->f32{let r=&data().aspect;if !aspect.is_finite()||!resistance.is_finite(){return 0.;}crate::native_damage_math::aspect(aspect-resistance,r.doubling,r.limit,r.antilimit)}
pub fn chance_kind(base:&str)->Option<&'static str>{data().chance.get(base).map(|p|p.kind.as_str())}
pub fn stages(sub:&str)->Option<&'static Stages>{data().magic_stages.get(sub)}
/// Source repeat relation loops until lifetime, wall or confirmed hit; XML's AnimationEnd
/// successor uses the first stage's authored duration. Age is in 60Hz game ticks.
pub fn stage(sub:&str,age:u32)->Option<(&'static Stage,u32)>{let p=stages(sub)?;let a=p.stages.first()?;let b=p.stages.get(1)?;let age=if p.repeat_from==0{age%(a.duration+b.duration).max(1)}else{age};if age<a.duration{Some((a,age))}else{Some((b,(age-a.duration)%b.duration.max(1)))}}
pub fn attack(s:&Stage)->Option<&'static crate::physics::Attack>{crate::physics::named_attack(&s.movement,&s.attack_id)}
/// Classify BEFORE hit masks/reactions are committed, using the original attack windows.
/// This is a local counter classification, not the native controller.
#[derive(Clone,Copy,Debug,PartialEq,Eq)]pub enum CounterPhase{None,Windup,Active,Recovery}
pub fn counter_phase(v:&crate::core::Actor,frame:f32)->CounterPhase{
 if v.hp<=0.||!v.anim.action.attack()||v.motion.ragdoll.is_some()||crate::physics::recovering(v){return CounterPhase::None;}
 let intervals=crate::physics::attacks(v);let mut future=false;let mut active=false;let mut had=false;
 for (i,a) in intervals.iter().enumerate().take(64){if a.damage<=0.{continue;}if frame>=a.start as f32{had=true;}if v.anim.hit_mask&(1u64<<i)!=0{continue;}if frame<a.start as f32{future=true;}else if frame<(a.end+1) as f32{active=true;}}
 if active{CounterPhase::Active}else if future{CounterPhase::Windup}else if had{CounterPhase::Recovery}else{CounterPhase::None}
}
#[cfg(test)]mod tests{use super::*;
 #[test]fn aspect_bounds(){assert!((aspect_multiplier(100.,100.)-1.0).abs()<0.0001);assert!(aspect_multiplier(208.,100.)>aspect_multiplier(100.,100.));assert!(aspect_multiplier(100.,208.)<aspect_multiplier(100.,100.));assert!((0.0..=1.2).contains(&aspect_multiplier(1e9,-1e9)));assert_eq!(aspect_multiplier(f32::NAN,0.),0.);}
 #[test]fn staged_fireball(){let p=stages("FireBall").unwrap();let a=&p.stages[0];assert_eq!(a.attack_id,"455");assert_eq!(stage("FireBall",a.duration-1).unwrap().0.attack_id,"455");assert_eq!(stage("FireBall",a.duration).unwrap().0.attack_id,"456");assert_eq!(stage("FireBall",a.duration+22).unwrap().1,0);assert!(attack(&p.stages[1]).is_some());}
}
