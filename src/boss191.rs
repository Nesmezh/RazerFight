//! Source-authored child sequences and paired attacks. Spatial alignment and
//! damage scaling are port adaptations; the IL2CPP child controller is not decoded.
use crate::{core::{Actor,Fight},animation::Move,assets::Library,combat,physics,enchant::{self,Source},inventory::Weapon};
use bevy::prelude::*;
use serde::Deserialize;
use std::{collections::BTreeMap,sync::OnceLock};
#[derive(Deserialize)]struct Db{perks:BTreeMap<String,enchant::Def>,items:BTreeMap<String,Vec<enchant::Ref>>}
fn db()->&'static Db{static DB:OnceLock<Db>=OnceLock::new();DB.get_or_init(||serde_json::from_str(include_str!("../assets/data/boss191.json")).expect("boss191 definitions"))}
pub fn definition(id:&str)->Option<&'static enchant::Def>{db().perks.get(id)}
pub fn items(id:&str)->&'static [enchant::Ref]{db().items.get(id).map(Vec::as_slice).unwrap_or(&[])}
#[derive(Clone,Copy,Debug)]pub enum Variant{Katana,Naginata,Yari,Glaive,TitanRifle}
impl Variant{
 fn moves(self)->(&'static str,&'static str,Option<&'static str>,&'static str,u32,u32,u32){match self{
 Self::Katana=>("AssistantLongKatanaPlayer","AssistantLongKatanaStart",Some("AssistantLongKatanaEnd"),"WEAPON_NODACHI",3,19,31),
 Self::Naginata=>("AssistantBigNaginataPlayer","AssistantBigNaginataStart",None,"WEAPON_BG_NAGINATA",1,25,25),
 Self::Yari=>("AssistantBigMagariYariPlayer","AssistantBigMagariYariStart",None,"WEAPON_BG_YARI",3,43,43),
 Self::TitanRifle=>("AssistantTitanRiflePlayer","AssistantTitanRifleStart",Some("AssistantTitanRifleEnd"),"WEAPON_RIFLE",3,19,46),
 Self::Glaive=>("AssistantUniqGlaivePlayer","AssistantUniqGlaiveStart",Some("AssistantUniqGlaiveEnd"),"WEAPON_BG_GLAIVE",3,17,0),}}
}
#[derive(Clone,Debug)]pub struct Child{pub actor:Actor,variant:Variant,stage:u8}
#[derive(Clone,Copy,Debug)]pub struct Pending{variant:Variant,remaining:u32}
#[derive(Clone,Copy,Debug,PartialEq,Eq)]pub enum Pair{Titan,Kibo}
#[derive(Default)]pub struct State{pub children:[Option<Child>;2],pending:[Option<Pending>;2],pub pair:Option<(usize,Pair)>,pub kibo_input_held:bool}
fn play(a:&mut Actor,action:Move,name:&'static str){let c=crate::magic_casts::cast(name).expect("verified boss191 clip");a.react(action,Some((&c.clip,name)));a.anim.tick=c.first_frame.saturating_sub(1)*2;}
pub fn source(a:&Actor)->Option<&'static str>{a.reaction.filter(|(m,c,_)|*m==a.anim.action&&c.starts_with("boss191_")).map(|(_,_,n)|n)}
pub fn kibo_start(a:&Actor)->bool{source(a)==Some("KiboAbilityStartPlayer")}
pub fn is_child_attack(a:&Actor)->bool{source(a).is_some_and(|n|n.starts_with("Assistant")&&!n.ends_with("Player"))}
pub fn unblockable(a:&Actor)->bool{kibo_start(a)||is_child_attack(a)||crate::boss_geometry::active(a)}
pub fn start_tentacles(a:&mut Actor,id:&str){play(a,Move::Cast,if id=="PERK_HOAXEN_TENTACLES"{"HoaxenSpikeStrikePlayer"}else{"DirectorHoaxenSpikeStrikePlayer"});}
pub fn titan(a:&Actor)->bool{crate::equipment::family(a)=="TitanGiantSword"}
pub fn kibo_range(a:&Actor,b:&Actor)->bool{(100.0..=350.0).contains(&(a.x-b.x).abs())&&crate::equipment::family(a)=="LightKatana"}
pub fn start_kibo(a:&mut Actor){play(a,Move::Cast,"KiboAbilityStartPlayer");}
pub fn start_summon(f:&mut Fight,owner:usize){start_summon_kind(f,owner,false);}
pub fn start_summon_kind(f:&mut Fight,owner:usize,rifle:bool){if f.boss191.children[owner].is_some()||f.boss191.pending[owner].is_some(){return;}let v=if rifle{Variant::TitanRifle}else{match (f.rng>>8)%4{0=>Variant::Katana,1=>Variant::Naginata,2=>Variant::Yari,_=>Variant::Glaive}};let (name,_,_,_,frame,_,_)=v.moves();play(&mut f.actors[owner],Move::Cast,name);f.boss191.pending[owner]=Some(Pending{variant:v,remaining:frame.saturating_sub(1)*2+1});}
pub fn can_summon(f:&Fight,i:usize)->bool{f.boss191.children[i].is_none()&&f.boss191.pending[i].is_none()}
/// Spawn only on the authored event and cancel a cast interrupted before it.
fn spawn_pending(f:&mut Fight){for i in 0..2{let Some(mut p)=f.boss191.pending[i].take()else{continue};let (name,start,_,weapon,_,_,_)=p.variant.moves();let parent=&f.actors[i];if parent.hp<=0.||source(parent)!=Some(name){continue;}p.remaining=p.remaining.saturating_sub(1);if p.remaining>0{f.boss191.pending[i]=Some(p);continue;}
 let target=&f.actors[1-i];let x=if matches!(p.variant,Variant::Glaive){target.x+parent.facing*500.}else{parent.x-parent.facing*470.};let mut a=Actor::new(x.clamp(-crate::ragdoll::WALL,crate::ragdoll::WALL),if matches!(p.variant,Variant::Glaive){-parent.facing}else{parent.facing},Weapon::Other);let (armor,helm)=if matches!(p.variant,Variant::TitanRifle){("BODY_TITAN","HEAD_TITAN")}else{("ARMOR_CENTURION","HELM_CRESCENT")};crate::equipment::equip(&mut a,weapon.into(),armor.into(),helm.into(),String::new());a.power=parent.power;a.damage_stats=parent.damage_stats.clone();play(&mut a,Move::Cast,start);enchant::init_round(&mut a);f.boss191.children[i]=Some(Child{actor:a,variant:p.variant,stage:0});}}
/// The helpers are separate animated actors, not missiles. Original sequences
/// are invulnerable; their hit geometry uses the same CCD as the main actors.
pub fn step_children(f:&mut Fight,lib:&Library,first:bool,old:[&combat::Snapshot;2],new:[&combat::Snapshot;2]){
 if !first{spawn_pending(f);}
 for i in 0..2{let Some(mut child)=f.boss191.children[i].take()else{continue};if f.actors[i].hp<=0.||f.actors[1-i].hp<=0.{continue;}let a=&mut child.actor;let (_,_,end,_,_,start_end,end_end)=child.variant.moves();
 if first{let stop=if child.stage==0{start_end}else{end_end};let limit=if stop>0{stop as usize}else{lib.len(a.clip())};if a.anim.frame()+1>=limit{if child.stage==0{if let Some(end)=end{play(a,Move::Cast,end);child.stage=1;}else{continue;}}else{continue;}}else{a.anim.tick+=1;}}
 if source(a)==Some("AssistantTitanRifleEnd"){for (j,frame) in [16,21,24].into_iter().enumerate(){if a.anim.frame()>=frame&&a.anim.hit_mask&(1<<j)==0{a.anim.hit_mask|=1<<j;f.shots.push(crate::special::rifle_shot(i,a,lib));f.audio.shot_launch(true,"RifleShot","");}}}
 crate::mythic_extra::observe_magma_intervals(a,first);let windows=if source(a)==Some("AssistantTitanRifleEnd"){vec![]}else{combat::windows(a,first)};let before=combat::snapshot(a,lib,&windows);physics::advance(a,first,lib);physics::advance_flex(a,lib);let after=combat::snapshot(a,lib,&windows);let target=&mut f.actors[1-i];let hits=combat::detect(a,target,&windows,&before,&after,&after,old[1-i],new[1-i],new[1-i],first);for h in hits{combat::register(a,&h);let hp=target.hp;combat::apply(target,a,h,&mut f.rng,lib);let blocked=a.damage_state.last_blocked;let critical=a.damage_state.last_critical&&target.hp<hp;f.audio.strike(a,i,blocked,critical);f.vfx.impact(f.physics_ticks,h.point,blocked,critical,None,false,h.direction);}physics::capture(a,lib);f.boss191.children[i]=Some(child);}
}
pub fn start_titan(f:&mut Fight,owner:usize){if f.boss191.pair.is_some(){return;}let (a,b)=if owner==0{let [a,b]=&mut f.actors;(a,b)}else{let [b,a]=&mut f.actors;(a,b)};play(a,Move::Throw,"TitanThrowForward");play(b,Move::Thrown,"TitanThrowForwardV");b.facing=-a.facing;b.x=(a.x+a.facing*45.).clamp(-crate::ragdoll::WALL,crate::ragdoll::WALL);f.boss191.pair=Some((owner,Pair::Titan));}
pub fn start_kibo_pair(f:&mut Fight,owner:usize){if f.boss191.pair.is_some(){return;}let (a,b)=if owner==0{let [a,b]=&mut f.actors;(a,b)}else{let [b,a]=&mut f.actors;(a,b)};if a.hp<=0.||b.hp<=0.||!kibo_start(a){return;}b.motion=Default::default();b.push=0.;a.push=0.;play(a,Move::Cast,"KiboAbilityStartPlayerHit");play(b,Move::Thrown,"KiboHit");b.facing=-a.facing;a.x=(b.x-a.facing*150.).clamp(-crate::ragdoll::WALL,crate::ragdoll::WALL);f.boss191.pair=Some((owner,Pair::Kibo));}
/// Paired clips own the actors until the scripted attack ends. Attack events
/// are committed once per interval, without also invoking ordinary throw damage.
pub fn pair_tick(f:&mut Fight,lib:&Library){let Some((i,kind))=f.boss191.pair else{return};let (a,b)=if i==0{let [a,b]=&mut f.actors;(a,b)}else{let [b,a]=&mut f.actors;(a,b)};let expected=if kind==Pair::Titan{"TitanThrowForward"}else{"KiboAbilityStartPlayerHit"};if a.hp<=0.||a.motion.ragdoll.is_some()||b.motion.ragdoll.is_some()||source(a)!=Some(expected)||b.anim.action!=Move::Thrown{f.boss191.pair=None;if b.anim.action==Move::Thrown{b.react(Move::Fall,None);}return;}
 let frame=a.anim.frame();let intervals=physics::attacks(a);for (j,h) in intervals.iter().enumerate(){if j>=64||frame<h.start||a.anim.hit_mask&(1<<j)!=0{continue;}a.anim.hit_mask|=1<<j;crate::damage::resolve_authored(a,b,h.damage,if kind==Pair::Titan{Source::Unarmed}else{Source::Weapon},false,false,false,false,Some(h),&mut f.rng);}
 let end=lib.len(a.clip()).min(if kind==Pair::Titan{85}else{90});if frame+1>=end{f.boss191.pair=None;a.react(Move::Idle,None);if !physics::start_ragdoll(b,lib,a.facing,[0.,0.,0.],None){b.react(Move::Fall,None);}}
}
#[cfg(test)]mod tests{use super::*;#[test]fn source_helpers_have_clips_and_equipment(){for v in [Variant::Katana,Variant::Naginata,Variant::Yari,Variant::Glaive,Variant::TitanRifle]{let (p,s,e,w,_,_,_)=v.moves();assert!(crate::magic_casts::cast(p).is_some());assert!(crate::magic_casts::cast(s).is_some());assert!(e.is_none_or(|n|crate::magic_casts::cast(n).is_some()));assert!(crate::equipment::model(w).is_some());}}#[test]fn reset_clears_children(){let mut f=Fight::default();start_summon(&mut f,1);assert!(!can_summon(&f,1));assert!(can_summon(&Fight::default(),1));}}
