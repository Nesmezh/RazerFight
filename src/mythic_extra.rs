//! Local, offline reconstruction of source-defined set abilities. The original
//! IL2CPP attribute converter, combo events, child actors and visuals are not
//! reproduced by this module. Each set has independent state and round reset.
use crate::{core::Actor,enchant::{Effect,Kind,Source,active,rand}};
#[derive(Clone,Debug,Default)]pub struct State{pub charge:f32,pub stacks:u32,pub timer:u32,pub cooldown:u32,pub pulses:u32,pub pulse_wait:u32,pub area_x:f32,pub orb:bool,pub ready:bool}
#[derive(Clone,Debug,Default)]pub struct Extra{pub warlock:State,pub time:State,pub skanda:State,pub fungus:State,pub magma:State,pub gust:State,pub gust_fly:bool,pub hunger:State,pub hunger_orb_wait:u32,pub magma_open:u64,pub magma_pending:u64,pub magma_clip:String,pub magma_last_tick:u32,pub arcane:State,pub director:State,pub stolen:String,pub stolen_timer:u32,pub cast_subtype:String,pub boss_wait:std::collections::BTreeMap<String,u32>}
fn frames(e:&Effect,key:&str,default:f32)->u32{e.n(key,default).clamp(1.,36000.) as u32}
fn dec(v:&mut u32){*v=v.saturating_sub(1)}
pub fn initialize(a:&mut Actor){let mut e=Extra::default();if active(a,Kind::Gust).is_some(){e.gust.stacks=3;}for p in &a.enchants{if p.kind==Kind::BossAbility{e.boss_wait.insert(p.id.clone(),crate::boss::initial(p));}}a.status.extra=e;}
pub fn observe_charge(a:&mut Actor){if a.charge>=360&&active(a,Kind::Director).is_some(){let s=&mut a.status.extra.director;if s.cooldown==0&&!s.ready{s.orb=true;}}}
pub fn tick(a:&mut Actor){let curse_duration=active(a,Kind::Warlock).map(|e|frames(e,"Frames",300.)).unwrap_or(0);let x=&mut a.status.extra;for s in [&mut x.warlock,&mut x.time,&mut x.skanda,&mut x.fungus,&mut x.magma,&mut x.gust,&mut x.hunger,&mut x.arcane,&mut x.director]{dec(&mut s.timer);dec(&mut s.cooldown);dec(&mut s.pulse_wait);}dec(&mut x.hunger_orb_wait);dec(&mut x.stolen_timer);if x.stolen_timer==0{x.stolen.clear();if x.director.timer==0{x.director.ready=false;}}for v in x.boss_wait.values_mut(){dec(v);}dec(&mut a.status.slow);if x.warlock.timer==0&&x.warlock.stacks>0{x.warlock.stacks-=1;x.warlock.charge=0.;if x.warlock.stacks>0{x.warlock.timer=curse_duration;}}if x.arcane.timer==0&&!x.arcane.ready{x.arcane.stacks=0;}if x.magma.timer==0{x.magma.ready=false;x.magma.stacks=0;}if x.skanda.timer==0&&x.skanda.stacks>=3{x.skanda.ready=true;}else if x.skanda.timer==0&&!x.skanda.ready{x.skanda.stacks=0;}observe_charge(a);}
fn melee(s:Source)->bool{matches!(s,Source::Weapon|Source::Unarmed)}
fn heal(a:&mut Actor,d:f32){if a.hp>0.{a.hp=(a.hp+d.max(0.)).min(100.);}}
fn hurt(a:&mut Actor,d:f32){a.hp=(a.hp-d.max(0.)).max(0.);}
// All timers use the existing 60 Hz gameplay clock, not the 120 Hz physics clock.
fn periodic(a:&mut Actor,b:&mut Actor){if a.hp<=0.||b.hp<=0.{return;}
 if let Some(e)=active(a,Kind::Warlock).cloned(){let s=&a.status.extra.warlock;if s.stacks>0&&s.timer>0&&s.pulse_wait==0&&!crate::enchant::titan_shield_ready(b){a.status.extra.warlock.pulse_wait=frames(&e,"DotFrames",50.);let multiplier=match a.status.extra.warlock.stacks{1=>1.,2=>1.5,_=>2.};hurt(b,e.n("BaseDmg",-3000.).abs()/1000.*multiplier);}}
 if let Some(e)=active(a,Kind::Fungus).cloned(){let x=&mut a.status.extra.fungus;if x.timer>0&&x.pulses>0&&x.pulse_wait==0{x.pulses-=1;x.pulse_wait=frames(&e,"DotCDTime",60.);let dmg=e.n("HealthStealAmount",60000.)/10000.;let actual=dmg.min(b.hp);hurt(b,actual);heal(a,actual);}else if x.timer==0&&x.cooldown==0&&a.status.mythic.age%frames(&e,"TickTime",60.)==0{x.charge=(x.charge-1.).max(0.);}}
 if let Some(e)=active(a,Kind::Hunger).cloned(){let p=crate::physics::event_pivot(a);let x=&mut a.status.extra;let s=&mut x.hunger;if s.orb&&x.hunger_orb_wait==0{if hunger_contact(p.x,p.y,s.area_x,e.n("OrbRadius",50.),e.n("OrbCoordY",-200.)){s.orb=false;s.ready=true;s.stacks=0;s.pulse_wait=10;heal(a,e.n("HungerHealFactor",150000.)/10000.);}else{x.hunger_orb_wait=5;}}}
}
/// Original orb tests: abs(X - OrbCoordX) <= radius && source Y <= OrbCoordY.
pub(crate) fn hunger_contact(x:f32,y_up:f32,orb_x:f32,radius:f32,source_y:f32)->bool{(x-orb_x).abs()<=radius&&-y_up<=source_y}
/// Original area width/height/ShiftY. Pivot-in-rectangle is a port spatial adapter;
/// the original PerkArea overlap shape is not yet recovered.
pub(crate) fn magma_contains(owner:&Actor,target:&Actor)->bool{
 let s=&owner.status.extra.magma;if !s.ready{return false;}
 let p=crate::physics::event_pivot(target);
 (p.x-s.area_x).abs()<=330.&&(p.y-118.).abs()<=122.
}
pub(crate) fn magma_critical_shift(a:&Actor,b:&Actor)->f32{
 if active(a,Kind::Magma).is_some()&&magma_contains(a,a)&&!(active(b,Kind::Magma).is_some()&&magma_contains(b,b)){
  active(a,Kind::Magma).unwrap().n("CriticalChance",4000.)
 }else{0.}
}
/// IntervalStart/IntervalEnd bridge for original WaitForStrike. Observe actual
/// authored active intervals (including already-contacted ones), not hit_mask.
pub(crate) fn observe_magma_intervals(a:&mut Actor,first:bool){
 if active(a,Kind::Magma).is_none(){return;}
 let clip=a.clip().to_owned();let tick=a.anim.tick;let (start,end)=crate::combat::frame_span(a,first);
 let enabled=a.hp>0.&&a.motion.ragdoll.is_none()&&!crate::physics::recovering(a)&&(a.anim.action.attack()||crate::boss::flight(a)||crate::boss191::kibo_start(a)||crate::boss191::is_child_attack(a)||crate::boss_geometry::active(a));
 let mask=if enabled{crate::physics::attacks(a).iter().take(64).enumerate().fold(0u64,|m,(i,r)|if r.damage>0.&&end>=r.start as f32&&start<(r.end+1) as f32{m|(1u64<<i)}else{m})}else{0};
 let x=&mut a.status.extra;let changed=x.magma_clip!=clip||tick<x.magma_last_tick;
 if changed {if x.magma_pending!=0&&!x.magma.ready{x.magma.stacks=0;}x.magma_pending=0;x.magma_open=0;}
 if x.magma_pending&!mask!=0&&!x.magma.ready{x.magma.stacks=0;}
 x.magma_pending&=mask;
 if !x.magma.ready{x.magma_pending|=mask&!x.magma_open;}
 x.magma_open=mask;x.magma_clip=clip;x.magma_last_tick=tick;
}
/// HitPreCrit unblocked contact clears WaitForStrike once; PostHit starts zone.
pub(crate) fn magma_pre_hit(a:&mut Actor,blocked:bool){
 if blocked{return;}let Some(e)=active(a,Kind::Magma).cloned()else{return;};let x=&mut a.status.extra;
 if !x.magma.ready&&x.magma_pending!=0{x.magma_pending=0;x.magma.stacks=(x.magma.stacks+1).min(e.n("MaxStrikeCount",4.) as u32);x.magma.timer=frames(&e,"ResetTime",600.);}
}
pub(crate) fn magma_post_hit(a:&mut Actor,b:&Actor){
 let Some(e)=active(a,Kind::Magma).cloned()else{return;};let x=&mut a.status.extra;let s=&mut x.magma;
 if !s.ready&&s.stacks>=e.n("MaxStrikeCount",4.) as u32{s.ready=true;s.area_x=crate::physics::event_pivot(b).x;s.timer=frames(&e,"ZoneFrames",450.);s.stacks=0;x.magma_pending=0;}
}
/// Original HitPostCrit counts blocked contacts as well; one event per contact.
pub(crate) fn hunger_post_crit(a:&mut Actor,b:&Actor){
 let Some(e)=active(a,Kind::Hunger).cloned()else{return;};let x=&mut a.status.extra;let s=&mut x.hunger;
 if !s.orb {s.stacks+=1;if s.stacks>=e.n("HitsBeforBite",4.) as u32{s.orb=true;s.area_x=crate::physics::event_pivot(b).x;x.hunger_orb_wait=5;}}
}
fn clear_gust_on_ground(a:&mut Actor,b:&Actor){if a.status.extra.gust_fly&&a.status.extra.gust.pulse_wait==0&&b.motion.elevation<=0.&&b.motion.vertical_speed<=0.&&b.motion.ragdoll.is_none(){a.status.extra.gust_fly=false;a.status.extra.gust.timer=0;}}
pub fn pair_tick(a:&mut Actor,b:&mut Actor){clear_gust_on_ground(a,b);clear_gust_on_ground(b,a);periodic(a,b);periodic(b,a);}
pub fn before(a:&mut Actor,b:&mut Actor,mut d:f32,src:Source,blocked:bool,native_additional:bool)->f32{
 if !blocked&&active(b,Kind::Magma).is_some()&&magma_contains(b,b){let e=active(b,Kind::Magma).unwrap();d*=e.n("ReceiveDmgModifier",0.5).clamp(0.,1.);}
 if !native_additional&&active(a,Kind::Magma).is_some()&&magma_contains(a,b){let e=active(a,Kind::Magma).unwrap();d+=100.*e.n("BonusDmg",0.1);}
 if blocked{return d;}
 if melee(src){if let Some(e)=active(a,Kind::TimeShift).cloned(){let s=&mut a.status.extra.time;if b.status.slow>0&&s.stacks<e.n("MaxCritCount",20.) as u32{s.stacks+=1;d*=1.4;d+=e.n("Damage",-100000.).abs()/10000.;}}
 if let Some(e)=active(a,Kind::Skanda).cloned(){let s=&mut a.status.extra.skanda;if s.ready{let scale=1.+(s.stacks.saturating_sub(e.n("ComboMinCount",3.) as u32) as f32)*e.n("BuffScale",0.25);s.ready=false;s.stacks=0;if a.hp<50.{heal(a,e.n("HealthFactor",100000.)/10000.*scale);}else{d+=e.n("Damage",300000.)/10000.*scale;}}}
 if let Some(e)=active(a,Kind::Arcane).cloned(){let s=&mut a.status.extra.arcane;if s.ready{s.ready=false;s.stacks=0;s.cooldown=frames(&e,"CD",300.);d+=20.;}}}
 if let Some(e)=active(a,Kind::Hunger).cloned(){if a.status.extra.hunger.ready&&a.status.extra.hunger.pulse_wait==0{a.status.extra.hunger.ready=false;if !native_additional{d+=e.n("AdditionalHungerDamage",0.15)*100.;}}}
 if src==Source::Magic{if let Some(e)=active(a,Kind::Director).cloned(){if a.status.extra.director.ready&&a.status.extra.director.pulse_wait==0{a.status.extra.director.ready=false;a.status.extra.director.timer=0;a.status.extra.director.cooldown=frames(&e,"CD",600.);a.status.extra.stolen_timer=0;a.status.extra.stolen.clear();d*=e.n("DamageFactor",20000.)/10000.;}}}
 d
}
pub fn after(a:&mut Actor,b:&mut Actor,actual:f32,src:Source,blocked:bool,seed:&mut u64,legs:bool,native_phases:bool){if actual<=0.||a.hp<=0.{return;}let m=melee(src);
 // The authored launch trigger accepts blocked melee contacts too.
 if m&&legs&&b.motion.elevation<=0.&&b.motion.ragdoll.is_none(){if let Some(e)=active(a,Kind::Gust).cloned(){let s=&mut a.status.extra.gust;if s.cooldown==0&&s.stacks>0{s.stacks-=1;s.cooldown=frames(&e,"CoolDown",300.);s.timer=45;s.pulse_wait=2;a.status.extra.gust_fly=true;b.motion.vertical_speed=b.motion.vertical_speed.max(360.);b.push+=a.facing*180.;}}}
 if blocked{return;}
 if m{b.status.extra.warlock.charge=0.;if let Some(e)=active(a,Kind::Warlock).cloned(){let s=&mut a.status.extra.warlock;s.charge+=actual/100.;if s.charge>=e.n("DmgLimit",0.25){s.charge=0.;if s.stacks==0{s.pulse_wait=frames(&e,"DotFrames",50.);}s.stacks=(s.stacks+1).min(3);}s.timer=frames(&e,"Frames",300.);}
 if let Some(e)=active(a,Kind::Skanda).cloned(){let s=&mut a.status.extra.skanda;if !s.ready{s.stacks=(s.stacks+1).min(e.n("ComboMaxCount",11.) as u32);s.timer=90;}}
 if let Some(e)=active(a,Kind::Arcane).cloned(){let s=&mut a.status.extra.arcane;if s.cooldown==0&&!s.ready&&rand(seed)<(e.n("BaseChance",0.3)+s.stacks as f32*e.n("AdditionalChancePerCombo",0.1)).min(1.){s.stacks+=1;s.timer=frames(&e,"Frames",300.);s.ready=s.stacks>=e.n("MaxStackCount",4.) as u32;}}
 }
 if src==Source::Magic{if let Some(e)=active(a,Kind::TimeShift).cloned(){let s=&mut a.status.extra.time;if s.cooldown==0&&b.status.slow==0&&active(b,Kind::Titan).is_none()&&!crate::boss::has(b,"PERK_TITAN"){b.status.slow=frames(&e,"SlowFrames",360.);s.stacks=0;s.cooldown=b.status.slow+frames(&e,"CDFrames",360.);}}
 if let Some(e)=active(a,Kind::Director).cloned(){let s=&mut a.status.extra.director;if s.cooldown==0&&s.orb&&!s.ready{s.orb=false;s.ready=true;s.timer=frames(&e,"StealFrames",300.);s.pulse_wait=60;a.status.extra.stolen=if b.magic_id!="MAGIC_MIND_THROW"&&crate::enchant::magic(&b.magic_id).is_some(){b.magic_id.clone()}else{String::new()};a.status.extra.stolen_timer=frames(&e,"StealFrames",300.);a.charge=360;}}}
 if let Some(e)=active(a,Kind::Fungus).cloned(){let s=&mut a.status.extra.fungus;if s.cooldown==0&&s.timer==0{s.charge+=actual*if src==Source::Ranged{1.+e.n("RangePenaltyPercent",-0.5)}else{1.};if s.charge>=e.n("MaxStacks",100.){s.charge=0.;s.pulses=e.n("DotCount",5.) as u32;s.pulse_wait=1;s.timer=frames(&e,"ActiveFrames",300.);s.cooldown=s.timer+frames(&e,"CDFrames",300.);}}}
 if !native_phases{if let Some(e)=active(a,Kind::Magma).cloned(){let s=&mut a.status.extra.magma;if !s.ready{s.stacks+=1;s.timer=frames(&e,"ResetTime",600.);if s.stacks>=e.n("MaxStrikeCount",4.) as u32{s.ready=true;s.area_x=b.x;s.timer=frames(&e,"ZoneFrames",450.);s.stacks=0;}}}
 hunger_post_crit(a,b);}
}

#[cfg(test)]mod source_condition_tests{use super::*;
 #[test]fn orb_threshold_is_inclusive_and_above_ground(){assert!(hunger_contact(50.,200.,0.,50.,-200.));assert!(!hunger_contact(50.01,200.,0.,50.,-200.));assert!(!hunger_contact(0.,199.99,0.,50.,-200.));}
}
