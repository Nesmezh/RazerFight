//! Per-subtype local magic dispatch. Timings/ranges are reconstructed, not IL2CPP equivalents.
use bevy::prelude::*;
use std::{collections::BTreeMap,sync::OnceLock};
use crate::{core::Fight,input::Controls,animation::Move,campaign::Session,enchant::{self,Source}};
#[derive(Clone,Debug)]pub struct Shot{pub(crate) visual:crate::magic_vfx_controller::Runtime,pub owner:usize,pub y:Option<f32>,pub x:f32,pub previous_x:f32,pub last_pulse:Option<u32>,pub speed:f32,pub damage:f32,pub magic:bool,pub ttl:u32,pub age:u32,pub delay:u32,pub initial_delay:u32,pub radius:f32,pub subtype:String,pub style:String,pub facing:f32,pub interval:u32,pub ranged_id:String,pub unblockable:bool,pub detached:bool,pub waves:u32,pub wave_delay:u32}
/// Source-identified boss abilities with a local implementation. Other boss IDs
/// are intentionally not advertised as supported until their child actors exist.
pub fn boss_spec(id:&str)->Option<(&'static str,&'static str)>{Some(match id{
 "PERK_HOAXEN_TENTACLES"=>("HoaxenSpikeStrikePlayer","tentacles"),"PERK_DIRECTOR_HOAXEN_TENTACLES"=>("DirectorHoaxenSpikeStrikePlayer","tentacles"),"PERK_ASSISTANT_TITAN"=>("AssistantTitanRiflePlayer","summon"),"PERK_ASSISTANTS"=>("AssistantLongKatanaPlayer","summon"),"PERK_ABILITY_KIBO_THOUSANDS_CUT"=>("KiboAbilityStartPlayer","paired"),"PERK_MINE"=>("MinePlayerBot","mine"),"PERK_EARTHQUAKE"=>("Earthquake","ground"),"PERK_HERMITSTORM"=>("HermitStorm","target"),"PERK_FEAR_RAY"=>("FearRay","beam"),"PERK_RAT_WAVE"=>("RatWave","wave"),"PERK_WAR_WHIRL"=>("WarWhirl","aura"),"PERK_TELEPORTATION"=>("BossTeleport","teleport"),"PERK_POWER_FIELD"=>("BossPowerField","aura"),"PERK_LIGHTING_CHAIN"=>("BossLightningChain","target"),_=>return crate::boss::spec(id)})}
#[derive(serde::Deserialize)]struct MagicParams{magic_perk_params:BTreeMap<String,crate::content::Attr>}
fn param(perk:&str,key:&str,fallback:f32)->f32{static DATA:OnceLock<MagicParams>=OnceLock::new();DATA.get_or_init(||serde_json::from_str(include_str!("../assets/data/magic_extra.json")).expect("magic perk parameters")).magic_perk_params.get(perk).and_then(|p|p.get(key)).and_then(|v|v.parse().ok()).unwrap_or(fallback)}
fn shot(i:usize,a:&crate::core::Actor,target:f32,magic:bool,boss:Option<(&str,&str)>)->Shot{
 let m=if magic{enchant::magic(enchant::cast_magic_id(a))}else{None};let subtype=boss.map(|v|v.0).or_else(||m.map(|m|m.subtype.as_str())).unwrap_or("");let style=boss.map(|v|v.1).or_else(||m.map(|m|m.style.as_str())).unwrap_or("projectile");
 let (mut x,mut speed,mut radius,mut delay,mut ttl,mut interval,mut factor)=match style{
 "wave"=>(a.x+a.facing*35.,6.,45.,18,100,0,1.),"target"=>(target,0.,65.,35,36,0,1.2),"ground"=>(a.x,0.,450.,28,29,0,1.),"beam"=>(a.x+a.facing*200.,0.,200.,25,26,0,1.1),"melee"=>(a.x+a.facing*45.,0.,65.,16,17,0,1.3),"aura"=>(a.x,0.,100.,18,150,24,0.28),"root"=>(target,0.,50.,28,29,0,0.7),"mind"=>(target,0.,50.,25,26,0,0.9),"teleport"=>(target,0.,0.,26,1,0,0.),_=>(a.x+a.facing*30.,if magic{8.}else{12.},22.,if magic{20}else{8},100,0,1.)};
 // The creation frame is the earliest possible child event, not necessarily
 // the first damage frame. Preserve the existing reconstructed child delay.
 if magic{if let Some(c)=crate::magic_casts::cast(subtype){if let Some(frame)=c.spawn_frame{delay=delay.max(frame.saturating_sub(c.first_frame)*2+1);}}}
 let mut unblockable=false;let mut actual_style=style;
 match subtype{
 "MagicThorns"=>{actual_style="aura";x=a.x;speed=0.;radius=param("PERK_MAGIC_THORNS","Distance",250.);delay=78;ttl=param("PERK_MAGIC_THORNS","Duration",300.) as u32;interval=param("PERK_MAGIC_THORNS","Step",1.) as u32;factor=0.;unblockable=true;},
 "Mushroom"=>{actual_style="trap";x=target;speed=0.;radius=70.;ttl=param("PERK_MAGIC_MUSHROOM","Frames",750.) as u32;interval=param("PERK_MAGIC_MUSHROOM","DotFrames",240.) as u32;factor=0.45;},
 "SporeOfDecay"=>{actual_style="wave";speed=6.;radius=45.;interval=0;factor=0.25;unblockable=true;},
 "WarWhirl"=>{delay=28;ttl=112;interval=0;radius=95.;factor=2.045;unblockable=true;},
 "BossPowerField"=>{delay=40;ttl=12;interval=0;radius=155.;factor=1.818;unblockable=true;},
 "BossLightningChain"=>{delay=40;ttl=120;interval=30;radius=72.;factor=0.4;},
 "BossTeleport"=>{factor=0.;},
 "BossInvisibility"=>{delay=26;ttl=1;factor=0.;speed=0.;radius=0.;},
 "BossJaguarRay"=>{delay=83;ttl=30;radius=72.;factor=1.;},
 "BossBlaster"=>{delay=45;ttl=100;radius=25.;factor=0.8;},
 "BossGrasp"=>{delay=15;ttl=55;radius=55.;factor=0.7;},
 "BossCannons"=>{delay=27;ttl=32;radius=55.;factor=0.65;},
 "MinePlayerBot"=>{delay=5;ttl=1800;radius=28.;factor=1.;speed=0.;x=a.x+a.facing*40.;unblockable=true;},
 _=>{}
 }
 if boss.is_none(){if let Some(t)=crate::magic_casts::timing(subtype){delay=t.delay;ttl=t.ttl;interval=t.interval;}}
 if subtype=="MagicThorns"{if let Some(t)=crate::magic_casts::timing(subtype){delay=t.impact_delay;ttl=t.impact_ttl;interval=0;}}
 let rule=if magic{crate::magic_casts::attack(subtype)}else{None};
 if let Some(r)=rule{unblockable=r.unblockable;}
 if magic&&boss.is_none(){if let Some(p)=crate::combat_fidelity::stages(subtype){delay=p.spawn_delay;ttl=ttl.max(p.stages[0].duration+p.stages[1].duration);}}
 // Same normalized coefficient convention as melee; native rating conversion not recovered.
 let damage=if subtype=="MinePlayerBot"{23.}else if let Some(r)=rule{100.*r.damage}else if magic{22.*factor}else{12.};
 Shot{visual:Default::default(),owner:i,y:None,x,previous_x:x,last_pulse:None,speed:speed*a.facing,damage,magic,ttl,age:0,delay,initial_delay:delay,radius,subtype:subtype.into(),style:actual_style.into(),facing:a.facing,interval,ranged_id:a.ranged_id.clone(),unblockable,detached:false,waves:1,wave_delay:0}
}
/// Motion, contact and consumption are 120 Hz. Authored cooldowns, launch
/// delays, TTL and aura pulse cadence still advance on the 60 Hz gameplay tick.
pub fn advance_shots(f:&mut Fight,_first:bool,lib:&crate::assets::Library){let now=f.physics_ticks;let actors=&f.actors;for s in &mut f.shots{s.previous_x=s.x;if s.delay==0{if matches!(s.style.as_str(),"aura"|"thorn_dot"){s.x=actors[s.owner].x;}else{if let Some((stage,_))=crate::combat_fidelity::stage(&s.subtype,s.age){if let Some(v)=stage.velocity_x{s.speed=v*0.5*s.facing;}}s.x+=s.speed*0.5;}}if s.magic{if let Some(global_age)=visual_age(s){if let Some((t,age))=crate::magic_vfx_controller::child(&s.subtype,global_age){let ctx=shot_visual_context(s,global_age,if _first{0.}else{0.5},actors,lib);s.visual.sync(Some(t),age,t.duration,now,&ctx,true);}}}}}
pub(crate) fn visual_age(s:&Shot)->Option<u32>{crate::magic_vfx_controller::child_age(&s.subtype,s.age,s.initial_delay,s.delay)}
fn shot_visual_context(s:&Shot,age:u32,fraction:f32,actors:&[crate::core::Actor;2],lib:&crate::assets::Library)->crate::magic_vfx_controller::Context{let ctx=crate::magic_vfx_controller::Context::projectile_at(&s.subtype,age,fraction,Vec2::new(s.x,s.y.unwrap_or_else(||crate::vfx::shot_y(&s.style))),s.facing,crate::vfx::shot_size(s));if crate::magic_vfx_controller::extended_graph(&s.subtype){ctx.with_actors(&actors[s.owner],&actors[1-s.owner],lib,None)}else{ctx}}
// Finish a finite visual graph without keeping its gameplay collider alive.
fn release_visual(s:&mut Shot,now:u64,point:Vec2,detached:&mut Vec<crate::magic_vfx_controller::Instance>,tails:&mut Vec<crate::vfx::MagicTail>){if let (Some(age),Some(duration))=(visual_age(s),crate::magic_vfx_controller::finite_duration(&s.subtype)){if age<=duration&&s.visual.controlled(){tails.push(crate::vfx::MagicTail::from_shot(s,age,now,point));return;}}s.visual.release(now,detached);}
pub fn can_cast(a:&crate::core::Actor)->bool{(a.magic||!a.status.extra.stolen.is_empty())&&enchant::magic(enchant::cast_magic_id(a)).is_some()}
fn ready_boss(p:&enchant::Effect,a:&crate::core::Actor,b:&crate::core::Actor)->bool{p.kind==enchant::Kind::BossAbility&&a.status.extra.boss_wait.get(&p.id)==Some(&0)&&boss_spec(&p.id).is_some()&&crate::boss::eligible(a,&p.id)&&crate::boss::range(&p.id,a,b)&&(p.id!="PERK_ABILITY_KIBO_THOUSANDS_CUT"||crate::boss191::kibo_range(a,b))&&(!matches!(p.id.as_str(),"PERK_HOAXEN_TENTACLES"|"PERK_DIRECTOR_HOAXEN_TENTACLES")||(a.x-b.x).abs()>=400.)}
pub fn can_boss(a:&crate::core::Actor,b:&crate::core::Actor)->bool{a.enchants.iter().any(|p|ready_boss(p,a,b))}
pub fn tick(f:&mut Fight,c:&mut Controls,_lib:&crate::assets::Library){use crate::ai::Special;let intent=std::mem::take(&mut f.ai.pending);for i in 0..2{let other=1-i;let target=f.actors[other].x;let (throw,cast,boss)=if i==0{let cast=std::mem::take(&mut c.magic);(std::mem::take(&mut c.ranged),cast,cast)}else{(intent==Special::Ranged,intent==Special::Magic,intent==Special::Boss)};let ability=if boss{f.actors[i].enchants.iter().find(|p|ready_boss(p,&f.actors[i],&f.actors[other])&&(!matches!(p.id.as_str(),"PERK_ASSISTANTS"|"PERK_ASSISTANT_TITAN")||crate::boss191::can_summon(f,i))).cloned()}else{None};let a=&mut f.actors[i];a.cooldown=a.cooldown.saturating_sub(1);if a.hp>0.&&can_cast(a)&&a.damage_stats.is_none(){a.charge=(a.charge+1).min(360);}crate::mythic_extra::observe_charge(a);if a.hp<=0.||a.dummy||a.cooldown>0||a.status.stun>0||a.motion.ragdoll.is_some()||crate::physics::recovering(a)||!a.anim.action.free(){continue}
 let normal=cast&&can_cast(a)&&a.charge>=360;
 let ability=if normal{None}else{ability};
 let ranged=throw&&a.ranged&&a.ammo>0;let magic=normal||ability.is_some();if !magic&&!ranged{continue}
 if let Some(sub)=ability.as_ref().and_then(|p|crate::boss::flight_variant(a,&p.id)){let p=ability.as_ref().unwrap();crate::boss::prepare_flight(a,sub);a.status.extra.boss_wait.insert(p.id.clone(),crate::boss::cooldown(p));a.status.extra.cast_subtype=sub.into();a.cooldown=60;a.anim.set(Move::Cast);continue;}
 if let Some(p)=ability.as_ref(){if matches!(p.id.as_str(),"PERK_HOAXEN_TENTACLES"|"PERK_DIRECTOR_HOAXEN_TENTACLES"){a.status.extra.boss_wait.insert(p.id.clone(),crate::boss::cooldown(p));a.cooldown=60;crate::boss191::start_tentacles(a,&p.id);continue;}if matches!(p.id.as_str(),"PERK_ASSISTANTS"|"PERK_ASSISTANT_TITAN"|"PERK_ABILITY_KIBO_THOUSANDS_CUT"){a.status.extra.boss_wait.insert(p.id.clone(),crate::boss::cooldown(p));a.cooldown=60;if matches!(p.id.as_str(),"PERK_ASSISTANTS"|"PERK_ASSISTANT_TITAN"){crate::boss191::start_summon_kind(f,i,p.id=="PERK_ASSISTANT_TITAN");}else{crate::boss191::start_kibo(a);}continue;}}
 let spec=ability.as_ref().and_then(|p|boss_spec(&p.id));let mut projectile=shot(i,a,target,magic,spec);if let Some(p)=&ability{if p.id=="BOSS_PERK_ADMIRAL_CANNONS"{projectile.waves=p.n("Waves",4.).clamp(1.,8.) as u32;projectile.wave_delay=crate::boss::ticks(p,"WaveDelay",80.);}}
 if magic{if let Some(p)=ability{a.status.extra.boss_wait.insert(p.id.clone(),crate::boss::cooldown(&p));}else{a.charge=0;crate::damage::clear_charge_fraction(a);}a.status.extra.cast_subtype=projectile.subtype.clone();}else{a.ammo-=1;}
 a.cooldown=60;a.anim.set(if magic{Move::Cast}else{Move::Ranged});a.anim.connected=true;
 if projectile.subtype=="MagicThorns"{if let Some(t)=crate::magic_casts::timing("MagicThorns"){
  let mut dot=projectile.clone();dot.style="thorn_dot".into();dot.damage=param("PERK_MAGIC_THORNS","Base",-1000.).abs()/10000.;dot.delay=t.delay;dot.initial_delay=t.delay;dot.ttl=t.ttl;dot.interval=t.interval;dot.radius=param("PERK_MAGIC_THORNS","Distance",250.);f.shots.push(dot);
 }}f.shots.push(projectile);}
 // Source PERK_MAGIC_THORNS: EveryFrame, horizontal distance between pivots,
 // RegenerationRate on the enemy for one gameplay frame. No hit/proc/audio spam.
 for s in &f.shots{if s.style=="thorn_dot"&&s.delay==0&&s.ttl>0&&s.age%s.interval.max(1)==0{let target=1-s.owner;if f.actors[s.owner].hp>0.&&f.actors[target].hp>0.&&(f.actors[target].x-f.actors[s.owner].x).abs()<=s.radius{f.actors[target].hp=(f.actors[target].hp-s.damage.max(0.)).max(0.);}}}
 let actors=&f.actors;let mut teleport=Vec::new();let mut launch=Vec::new();let mut expired=Vec::new();let mut cloak=Vec::new();let mut waves=Vec::new();let mut detached_fx=Vec::new();let mut visual_tails=Vec::new();let visual_now=f.physics_ticks;f.shots.retain_mut(|s|{if s.delay>0{if actors[s.owner].hp<=0.||(!s.detached&&!matches!(actors[s.owner].anim.action,Move::Cast|Move::Ranged)){return false;}s.delay=if s.detached{s.delay.saturating_sub(1)}else{s.initial_delay.saturating_sub(actors[s.owner].anim.tick.saturating_add(1))};if s.delay==0{if s.style=="mine"{s.detached=true;}if s.style=="cloak"{cloak.push(s.owner);return false;}if s.style!="thorn_dot"{launch.push((s.magic,s.subtype.clone(),s.ranged_id.clone()));}if s.waves>1{let mut next=s.clone();next.waves-=1;next.detached=true;next.delay=s.wave_delay;next.initial_delay=next.delay;next.age=0;next.visual=Default::default();next.last_pulse=None;next.x=actors[1-s.owner].x;next.previous_x=next.x;waves.push(next);s.waves=1;}}if s.delay==0&&s.style=="teleport"{teleport.push(s.owner);return false;}return true;}if s.style=="thorn_dot"&&actors[s.owner].hp<=0.{return false;}s.ttl=s.ttl.saturating_sub(1);s.age=s.age.saturating_add(1);if s.ttl==0&&s.magic&&s.style!="thorn_dot"&&s.last_pulse.is_none()&&crate::magic_vfx_controller::finite_duration(&s.subtype).is_none(){expired.push((s.subtype.clone(),s.x,s.radius,s.facing,s.style.clone()));}let keep=s.ttl>0&&s.x.abs()<700.;if !keep{let point=Vec2::new(s.x,s.y.unwrap_or_else(||crate::vfx::shot_y(&s.style)));release_visual(s,visual_now,point,&mut detached_fx,&mut visual_tails);}keep});
 f.vfx.append_detached(detached_fx);f.vfx.append_magic_tails(visual_tails);f.shots.extend(waves);for i in cloak{crate::boss::cloak(&mut f.actors[i]);}
 for (magic,subtype,ranged) in launch{f.audio.shot_launch(magic,&subtype,&ranged);}
 let now=f.physics_ticks;for (sub,x,r,dir,style) in expired{let y=if matches!(style.as_str(),"ground"|"trap"|"root"){24.}else{124.};f.vfx.expire(now,&sub,Vec2::new(x,y),(r*1.6).clamp(48.,180.),dir);}
 for i in teleport{let old_x=f.actors[i].x;let target=f.actors[1-i].x;let facing=f.actors[1-i].facing;let a=&mut f.actors[i];a.x=(target-facing*75.).clamp(-420.,420.);a.facing=if target>=a.x{1.}else{-1.};a.push=0.;let new_x=a.x;f.vfx.teleport(now,Vec2::new(old_x,124.));f.vfx.teleport(now,Vec2::new(new_x,124.));}
}
/// Use the same projected body hurtboxes and continuous solver as melee. The
/// dimensions of visible ranged weapons come from their actual rendered sprites.
fn shape(s:&Shot,x:f32)->crate::combat_ccd::Segment{
 use crate::combat_ccd::Segment;
 let center=Vec2::new(x,s.y.unwrap_or(124.));
 if !s.magic{if let Some(m)=crate::equipment::missile(&s.ranged_id){let size=Vec2::from_array(m.size);let size=size*(40./size.max_element().max(1.));let radius=size.min_element()*0.5;let delta=if size.x>=size.y{Vec2::X*(size.x*0.5-radius)}else{Vec2::Y*(size.y*0.5-radius)};return Segment{a:center-delta,b:center+delta,radius};}}
 // Area and ground effect thickness is a reconstruction, not decoded effect physics.
 match s.style.as_str(){
  "mine"=>crate::boss_geometry::mine_edge(x,s.facing,s.age as f32),
  "ground"|"root"=>Segment{a:Vec2::new(x-s.radius,0.),b:Vec2::new(x+s.radius,0.),radius:8.},
  "target"|"mind"=>Segment{a:Vec2::new(x,0.),b:Vec2::new(x,400.),radius:s.radius},
  "beam"=>Segment{a:center-Vec2::X*s.radius,b:center+Vec2::X*s.radius,radius:24.},
  _=>Segment{a:center,b:center,radius:s.radius},
 }
}
#[derive(Clone)]pub struct ShotHit{pub(crate) visual_strike:bool,pub owner:usize,damage:f32,rule:Option<&'static crate::physics::Attack>,pub(crate) magic:bool,style:String,pub(crate) subtype:String,pub(crate) point:Vec2,pub time:f32,pub(crate) head:bool,pub(crate) allow_critical:bool,pub(crate) critical:bool,pub(crate) blocked:bool,pub(crate) direction:f32}
pub fn collect_shots(f:&mut Fight,old:[&crate::combat::Snapshot;2],new:[&crate::combat::Snapshot;2],first:bool,lib:&crate::assets::Library)->Vec<ShotHit>{
 let mut hits=vec![];let actors=&f.actors;let now=f.physics_ticks;let mut detached_fx=Vec::new();let mut visual_tails=Vec::new();
 f.shots.retain_mut(|s|{if s.delay>0{return true;}if s.style=="thorn_dot"{return s.ttl>0;}if s.ttl==0||s.x.abs()>=700.{let point=Vec2::new(s.x,s.y.unwrap_or_else(||crate::vfx::shot_y(&s.style)));release_visual(s,now,point,&mut detached_fx,&mut visual_tails);return false;}if s.style=="mine"&&s.age<44{return true;}let target=1-s.owner;let victim=&actors[target];
  let phase=if s.magic{crate::combat_fidelity::stage(&s.subtype,s.age)}else{None};
  if phase.is_some_and(|(p,age)|age<p.active_from||age>=p.active_until){return true;}
  let authored=phase.and_then(|(p,_)|crate::combat_fidelity::attack(p)).or_else(||if s.magic{crate::magic_casts::attack(&s.subtype).and_then(|r|crate::physics::named_attack(&r.child,&r.attack_id))}else{None});if !s.magic&&victim.status.boss.gatekeeper>0&&(s.x-victim.x).abs()<=250.{return false;}if victim.hp<=0.||crate::physics::protected(victim){return true;}
  // TTL is constant across the two physics half-steps; a pulse can only register once.
  let cycle=if s.subtype=="Mushroom"{s.age/s.interval.max(1)}else{s.age};let pulse=s.interval==0||(s.age%s.interval<(if s.subtype=="Mushroom"{36}else{1})&&s.last_pulse!=Some(cycle));if !pulse{return true;}
  let (a,b)=(shape(s,s.previous_x),shape(s,s.x));let mut best:Option<(crate::combat_ccd::Contact,bool)>=None;
  for (p,q) in old[target].targets.iter().zip(&new[target].targets){if let Some(h)=crate::combat_ccd::sweep(a,b,p.shape,q.shape){if best.is_none_or(|(c,_)|h.t<c.t){best=Some((h,q.head));}}}
  let Some((contact,head))=best else{return true;};let origin=s.previous_x+(s.x-s.previous_x)*contact.t;let vx=old[target].x+(new[target].x-old[target].x)*contact.t;
  let frame=crate::combat::frame_at_contact(victim,first,contact.t);let blocked=!authored.map(|r|r.ignores_block).unwrap_or(s.unblockable)&&crate::physics::guard_at(victim,if (origin-vx).abs()<0.001{actors[s.owner].x}else{origin},vx,frame);
  let visual_strike=if s.magic&&!blocked{let age=visual_age(s).unwrap_or(s.age);let ctx=crate::magic_vfx_controller::Context::projectile_at(&s.subtype,age,(if first{0.}else{0.5})+contact.t*0.5,Vec2::new(origin,s.y.unwrap_or_else(||crate::vfx::shot_y(&s.style))),s.facing,crate::vfx::shot_size(s));let ctx=if crate::magic_vfx_controller::extended_graph(&s.subtype){ctx.with_actors(&actors[s.owner],&actors[target],lib,None)}else{ctx};s.visual.event("Strike",now,&ctx)}else{false};
  hits.push(ShotHit{visual_strike,owner:s.owner,damage:authored.map(|r|r.damage).unwrap_or(s.damage),rule:authored,magic:s.magic,style:s.style.clone(),subtype:s.subtype.clone(),point:contact.point,time:contact.t,head:s.style!="mine"&&match authored.map(|r|r.body_part.as_str()){Some("Body")=>false,Some("Head")=>true,_=>head},allow_critical:s.style!="mine"&&!authored.is_some_and(|r|r.no_critical),critical:false,blocked,direction:s.facing});s.last_pulse=Some(cycle);let keep=s.interval!=0;if !keep{let point=Vec2::new(origin,s.y.unwrap_or_else(||crate::vfx::shot_y(&s.style)));release_visual(s,now,point,&mut detached_fx,&mut visual_tails);}keep
 });
 f.vfx.append_detached(detached_fx);f.vfx.append_magic_tails(visual_tails);hits
}
/// A previously confirmed projectile contact is committed with melee contacts
/// in chronological order, so hit reactions do not delete the other direction.
pub fn apply_hit(attacker:&mut crate::core::Actor,victim:&mut crate::core::Actor,h:ShotHit,seed:&mut u64,lib:&crate::assets::Library)->String{
 let block=h.blocked;let authored=h.rule;let actual=crate::damage::resolve_contact(attacker,victim,h.damage,if h.magic&&h.style!="mine"&&h.subtype!="RifleShot"{Source::Magic}else{Source::Ranged},block,h.head,false,authored,h.allow_critical,seed);
 let block=attacker.damage_state.last_blocked;
 if actual>0.&&!block{if h.style=="root"{victim.status.stun=victim.status.stun.max(120);}if h.style=="mind"||h.style=="ground"{victim.push=h.direction*250.;}if matches!(h.subtype.as_str(),"IceBall"|"MagicColdAura"|"MagicSnowCloud"){victim.status.stun=victim.status.stun.max(45);}if h.subtype=="MagicAcidCloud"{victim.status.poison=180;victim.status.poison_rate=0.05;}
  let rule=authored;let imp=if let Some(r)=rule{r.impulse}else if h.style=="mine"{[0.,-1000.,0.]}else if h.style=="mind"||h.style=="ground"{[500.,120.,0.]}else if h.subtype=="BossPowerField"{[175.,350.,0.]}else if h.subtype=="WarWhirl"{[150.,-600.,0.]}else if h.subtype=="SporeOfDecay"{[500.,0.,0.]}else if h.subtype=="RifleShot"{[500.,0.,0.]}else if h.magic{[250.,50.,0.]}else{[150.,0.,0.]};
  if !crate::physics::physical_hit(victim,lib,h.direction,imp,Some(h.point),if h.style=="mine"{"Physycal"}else{rule.map(|r|r.reaction.as_str()).unwrap_or("")},false)&&victim.anim.action!=Move::Thrown{victim.react(if victim.hp<=0.{Move::Fall}else{Move::Hit},None);}
 }else if actual>0.&&victim.hp<=0.{if !crate::physics::physical_hit(victim,lib,h.direction,[150.,0.,0.],Some(h.point),"",true)&&victim.anim.action!=Move::Thrown{victim.react(Move::Fall,None);}}
 if block{"BLOCK".into()}else if actual>0.&&attacker.damage_state.last_critical{"CRITICAL HIT".into()}else if h.head{"HEAD HIT".into()}else if h.magic{format!("{} HIT",h.subtype)}else{"RANGED HIT".into()}
}
pub(crate) fn fx()->&'static BTreeMap<String,String>{static FX:OnceLock<BTreeMap<String,String>>=OnceLock::new();FX.get_or_init(||serde_json::from_str(include_str!("../assets/data/magic_fx.json")).expect("fx database"))}

// Source event frames; projectile geometry is an explicit port approximation.
pub fn rifle_shot(owner:usize,a:&crate::core::Actor,lib:&crate::assets::Library)->Shot{let f=crate::physics::pose(a,lib);let local=crate::equipment::weapon_model(a).and_then(|g|g.edge("RIFLE_Edge1",&f)).map(|(_,q)|q).unwrap_or(Vec2::new(35.,124.));let x=a.x+a.facing*local.x;Shot{visual:Default::default(),owner,y:Some(local.y+a.motion.elevation-5.),x,previous_x:x,last_pulse:None,speed:30.*a.facing,damage:6.,magic:true,ttl:100,age:0,delay:0,initial_delay:0,radius:8.,subtype:"RifleShot".into(),style:"projectile".into(),facing:a.facing,interval:0,ranged_id:String::new(),unblockable:false,detached:true,waves:1,wave_delay:0}}
