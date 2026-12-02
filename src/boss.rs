//! Source-defined boss flags, cooldowns and local damage adapters.
//! Original IL2CPP modifier math and child actor controllers are not decoded.
use crate::{core::Actor,enchant::{Def,Ref,Effect,Source},animation::Move};
use serde::Deserialize;
use std::{collections::BTreeMap,sync::OnceLock};
#[derive(Deserialize)]struct Db{perks:BTreeMap<String,Def>,items:BTreeMap<String,Vec<Ref>>}
fn db()->&'static Db{static DB:OnceLock<Db>=OnceLock::new();DB.get_or_init(||serde_json::from_str(include_str!("../assets/data/boss19.json")).expect("boss19 source definitions"))}
pub fn definition(id:&str)->Option<&'static Def>{db().perks.get(id)}
pub fn items(id:&str)->&'static [Ref]{db().items.get(id).map(Vec::as_slice).unwrap_or(&[])}
#[derive(Clone,Debug,Default)]pub struct State{pub invisible:bool,pub cloak_grace:u32,pub revealed:bool,pub cloak_flash:u32,pub shadow_hits:u8,pub shadow_timer:u32,pub gatekeeper:u32,pub no_fall:u32,pub no_throw:u32,pub mirror:u32,pub flight_min:f32,pub flight_back:f32,pub flight_forward:f32}
const CLOAK:&str="PERK_INVISIBILITY";
const SHADOW:&str="PERK_SHADOW_SHIELD";
const GATE:&str="PERK_GATEKEEPER";
const ITU:&str="PERK_ITU_PURPLE_CUT";
const NO_FALL:&str="PERK_NO_PHYSICAL_FALL";
const MIRROR:&str="PERK_MIRROR";
fn perk<'a>(a:&'a Actor,id:&str)->Option<&'a Effect>{a.enchants.iter().find(|e|e.id==id)}
pub fn has(a:&Actor,id:&str)->bool{perk(a,id).is_some()}
pub fn ticks(p:&Effect,key:&str,default:f32)->u32{p.n(key,default).clamp(1.,36000.) as u32}
pub fn initial(p:&Effect)->u32{if p.id=="PERK_ABILITY_KIBO_THOUSANDS_CUT"{return 0;}if p.id=="BOSS_PERK_ADMIRAL_CANNONS"{ticks(p,"Cooldown",600.)}else{ticks(p,"InitialFrames",300.)}}
pub fn cooldown(p:&Effect)->u32{if p.id=="BOSS_PERK_ADMIRAL_CANNONS"{ticks(p,"Cooldown",600.)}else{ticks(p,"Frames",300.)}}
pub fn spec(id:&str)->Option<(&'static str,&'static str)>{Some(match id{CLOAK=>("BossInvisibility","cloak"),"PERK_JAGUAR_RAY"=>("BossJaguarRay","target"),"PERK_SUPER_BLASTER"=>("BossBlaster","projectile"),"PERK_GRASP_OF_DARKNESS"=>("BossGrasp","root"),"PERK_WASPFLY"=>("BossWasp200","flight"),"PERK_HUNTERFLY"=>("BossHunter200","flight"),"BOSS_PERK_ADMIRAL_CANNONS"=>("BossCannons","target"),_=>return None})}
pub fn eligible(a:&Actor,id:&str)->bool{id!=CLOAK||!a.status.boss.invisible}
pub fn range(id:&str,a:&Actor,b:&Actor)->bool{let d=(a.x-b.x).abs();match id{CLOAK|"BOSS_PERK_ADMIRAL_CANNONS"=>d>=400.||(d>=100.&&(b.motion.ragdoll.is_some()||b.anim.action==Move::Fall)),"PERK_ASSISTANT_TITAN"=>d>=400.&&back_distance(a)>=300.,"PERK_JAGUAR_RAY"=>(300.0..=600.0).contains(&d),"PERK_GRASP_OF_DARKNESS"=>d>=450.,"PERK_WASPFLY"|"PERK_HUNTERFLY"=>flight_variant(a,id).is_some(),_=>true}}
fn back_distance(a:&Actor)->f32{crate::ragdoll::WALL+a.x*a.facing}
pub fn flight_variant(a:&Actor,id:&str)->Option<&'static str>{let d=back_distance(a);let v=if (80.0..150.0).contains(&d){0}else if (150.0..230.0).contains(&d){1}else if (230.0..300.0).contains(&d){2}else if (300.0..=370.0).contains(&d){3}else{return None};let names=match id{"PERK_WASPFLY"=>["BossWasp150","BossWasp200","BossWasp300","BossWasp370"],"PERK_HUNTERFLY"=>["BossHunter150","BossHunter200","BossHunter300","BossHunter370"],_=>return None};Some(names[v])}
pub fn flight(a:&Actor)->bool{a.anim.action==Move::Cast&&(a.status.extra.cast_subtype.starts_with("BossWasp")||a.status.extra.cast_subtype.starts_with("BossHunter"))}
pub fn wasp(a:&Actor)->bool{flight(a)&&a.status.extra.cast_subtype.starts_with("BossWasp")}
pub fn prepare_flight(a:&mut Actor,sub:&str){if let Some(root)=crate::magic_casts::cast(sub).and_then(|c|crate::magic_casts::root(&c.clip)){let lo=root.iter().copied().fold(f32::INFINITY,f32::min);let hi=root.iter().copied().fold(f32::NEG_INFINITY,f32::max);let back=(back_distance(a)-70.).max(0.);let s=&mut a.status.boss;s.flight_min=lo;s.flight_back=back/(root[0]-lo).max(1.);s.flight_forward=(2.*crate::ragdoll::WALL-140.-back).max(0.)/(hi-root[0]).max(1.);}}
/// The original root travels across a wider arena. Preserve its turnaround
/// and timing while adapting the two horizontal distances to our arena walls.
pub fn flight_root(s:&State,raw:f32,initial:f32)->f32{let v=raw-s.flight_min;let split=initial-s.flight_min;v.min(split)*s.flight_back+(v-split).max(0.)*s.flight_forward}
pub fn init(a:&mut Actor){a.status.boss=State{shadow_hits:if has(a,SHADOW){3}else{0},..Default::default()};}
pub fn tick(a:&mut Actor){let step=perk(a,SHADOW).map(|p|ticks(p,"StepFrames",300.));let s=&mut a.status.boss;for t in [&mut s.cloak_grace,&mut s.cloak_flash,&mut s.gatekeeper,&mut s.no_fall,&mut s.no_throw,&mut s.mirror]{*t=t.saturating_sub(1);}if let Some(step)=step{if s.shadow_hits<3{s.shadow_timer+=1;if s.shadow_timer>=step{s.shadow_hits+=1;s.shadow_timer=0;}}}}
pub fn cloak(a:&mut Actor){a.status.boss.invisible=true;a.status.boss.cloak_grace=1200;a.status.boss.cloak_flash=36;}
pub fn reveal(a:&mut Actor,blocked:bool,critical:bool){if !a.status.boss.invisible||(!critical&&(blocked||a.status.boss.cloak_grace>0)){return}let cd=perk(a,CLOAK).map(cooldown).unwrap_or(600);a.status.boss.invisible=false;a.status.boss.revealed=true;a.status.boss.cloak_grace=0;a.status.boss.cloak_flash=36;a.status.extra.boss_wait.insert(CLOAK.into(),cd);}
pub fn tactic(a:&Actor)->Option<&'static str>{if a.status.boss.invisible{Some("Lynx_Invisible")}else if a.status.boss.revealed{Some("Lynx_Ranged")}else if let Some(wait)=a.status.extra.boss_wait.get("BOSS_PERK_ADMIRAL_CANNONS"){Some(if *wait==0{"Boss_Super_Can_Move"}else{"Standard"})}else{None}}
pub fn can_throw(a:&Actor,b:&Actor)->bool{a.status.boss.no_throw==0&&b.status.boss.no_throw==0&&!has(b,GATE)}
pub fn no_fall(a:&Actor)->bool{a.hp>0.&&a.status.boss.no_fall>0}
/// Apply XML pre-hit flags before ordinary effects. A fully absorbed strike
/// does not trigger bleed, lifesteal or hit reactions through this adapter.
pub fn before(a:&mut Actor,b:&mut Actor,mut d:f32,src:Source,blocked:bool,seed:&mut u64)->f32{
 if d<=0.{return d;}
 if src==Source::Weapon{if let Some(t)=perk(a,NO_FALL).map(|p|ticks(p,"Frames",120.)){b.status.boss.no_fall=b.status.boss.no_fall.max(t);}}
 if src==Source::Magic&&b.status.slow==0&&!has(b,"PERK_TITAN"){if let Some((t,chance))=perk(a,ITU).map(|p|(ticks(p,"SlowFrames",240.),p.n("Chance",1.))){if crate::enchant::rand(seed)<chance.clamp(0.,1.){b.status.slow=t;b.status.boss.no_fall=t;b.status.boss.no_throw=t;a.status.boss.no_throw=t;}}}
 if has(b,SHADOW){b.status.boss.shadow_timer=0;if b.status.boss.shadow_hits>0{b.status.boss.shadow_hits-=1;return 0.;}}
 if blocked{if let Some((t,p))=perk(b,MIRROR).map(|p|(ticks(p,"Frames",120.),p.n("Chance",0.2))){if crate::enchant::rand(seed)<p.clamp(0.,1.){b.status.boss.mirror=t;}}}
 if a.status.boss.mirror>0&&matches!(src,Source::Weapon|Source::Unarmed){if let Some(p)=perk(a,MIRROR){d*=1.+p.n("DamageFactor",5850.)/10000.;}}
 d
}
pub fn after(b:&mut Actor,actual:f32,src:Source,blocked:bool){if actual<=0.{return}reveal(b,blocked,false);if src==Source::Ranged&&b.status.boss.gatekeeper==0{if let Some(t)=perk(b,GATE).map(|p|ticks(p,"Frames",300.)){b.status.boss.gatekeeper=t;}}}
#[cfg(test)]mod tests{use super::*;use crate::{core::Fight,enchant};fn equip(a:&mut Actor,id:&str){a.enchants.push(enchant::compile(&Ref{id:id.into(),params:Default::default()}).unwrap());enchant::init_round(a);}
#[test]fn shadow_three_hits_then_recharge(){let mut f=Fight::default();let [a,b]=&mut f.actors;equip(b,SHADOW);for _ in 0..3{assert_eq!(enchant::hit(a,b,10.,Source::Weapon,false,false,&mut f.rng),0.);}assert_eq!(enchant::hit(a,b,10.,Source::Weapon,false,false,&mut f.rng),10.);for _ in 0..299{enchant::tick(b);}assert_eq!(b.status.boss.shadow_hits,0);enchant::tick(b);assert_eq!(b.status.boss.shadow_hits,1);}
#[test]fn cloak_grace_and_critical(){let mut f=Fight::default();let a=&mut f.actors[0];equip(a,CLOAK);cloak(a);reveal(a,false,false);assert!(a.status.boss.invisible);reveal(a,false,true);assert!(!a.status.boss.invisible);assert_eq!(a.status.extra.boss_wait[CLOAK],300);cloak(a);for _ in 0..1200{tick(a);}reveal(a,false,false);assert!(!a.status.boss.invisible);}
#[test]fn itu_titan_immunity_and_throw_lock(){let mut f=Fight::default();let [a,b]=&mut f.actors;equip(a,ITU);enchant::hit(a,b,1.,Source::Magic,false,false,&mut f.rng);assert_eq!(b.status.slow,240);assert!(!can_throw(a,b));enchant::init_round(b);b.status.slow=0;equip(b,"PERK_TITAN");enchant::hit(a,b,1.,Source::Magic,false,false,&mut f.rng);assert_eq!(b.status.slow,0);}
#[test]fn gatekeeper_first_ranged_hit_arms_shield(){let mut f=Fight::default();let [a,b]=&mut f.actors;equip(b,GATE);assert_eq!(b.status.boss.gatekeeper,0);assert!(!can_throw(a,b));enchant::hit(a,b,1.,Source::Ranged,false,false,&mut f.rng);assert_eq!(b.status.boss.gatekeeper,300);}
}
