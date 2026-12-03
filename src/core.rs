use bevy::prelude::*;
use crate::{animation::{Move,Animator},inventory::Weapon,assets::Library,input::Controls,ai,combat,physics,save_system};
#[derive(Clone,Debug)]pub struct Actor{pub damage_stats:Option<crate::damage::Stats>,pub damage_state:crate::damage::State,pub x:f32,pub hp:f32,pub facing:f32,pub weapon:Weapon,pub weapon_id:String,pub voice:String,pub helm_id:String,pub armor_id:String,pub ranged_id:String,pub anim:Animator,pub push:f32,pub motion:crate::physics::MotionState,pub reaction:Option<(Move,&'static str,&'static str)>,pub power:f32,pub armor:f32,pub head_armor:f32,pub precision:bool,pub ranged:bool,pub magic:bool,pub dummy:bool,pub ranged_power:f32,pub magic_power:f32,pub ammo:u32,pub charge:u32,pub cooldown:u32,pub magic_id:String,pub enchants:Vec<crate::enchant::Effect>,pub mythic_slots:Option<[String;5]>,pub status:crate::enchant::Status}
impl Actor{pub fn clip(&self)->&'static str{if let Some((action,clip,_))=self.reaction{if self.anim.action==action{return clip}}if self.anim.action==Move::Cast{if let Some(c)=crate::magic_casts::cast(&self.status.extra.cast_subtype){return &c.clip;}}if let Some(m)=crate::equipment::motion(self,self.anim.action){return &m.clip}if self.anim.action==Move::Cast{let subtype=if self.status.extra.cast_subtype.is_empty(){crate::enchant::magic(crate::enchant::cast_magic_id(self)).map(|m|m.subtype.as_str()).unwrap_or("")}else{self.status.extra.cast_subtype.as_str()};if let Some(c)=crate::magic_casts::cast(subtype){return &c.clip;}match (subtype,self.weapon.armed()){("FireBall",false)=>"fireball_player",("FireBall",true)=>"armed_fireball_player",("FireSplash",false)=>"magic_fire_splash_player",("FireSplash",true)=>"armed_magic_fire_splash_player",_=>self.anim.action.clip(crate::equipment::base_weapon(self))}}else{self.anim.action.clip(crate::equipment::base_weapon(self))}} pub fn react(&mut self,action:Move,source:Option<(&'static str,&'static str)>){if self.motion.ragdoll.is_some(){return;}self.reaction=source.map(|(clip,name)|(action,clip,name));self.anim=Animator{action,tick:0,connected:false,hit_mask:0,clock:None};} pub(crate) fn new(x:f32,facing:f32,w:Weapon)->Self{Self{damage_stats:None,damage_state:Default::default(),x,hp:100.,facing,weapon:w,weapon_id:String::new(),voice:"Male".into(),helm_id:String::new(),armor_id:String::new(),ranged_id:String::new(),anim:Animator::default(),push:0.,motion:default(),reaction:None,power:1.,armor:0.,head_armor:0.,precision:false,ranged:false,magic:false,dummy:false,ranged_power:1.,magic_power:1.,ammo:3,charge:0,cooldown:0,magic_id:String::new(),enchants:vec![],mythic_slots:None,status:default()}}}
#[derive(Resource)]pub struct Fight{pub drops:[Option<crate::damage::Dropped>;2],pub announcement_until:u64,pub cinematic:crate::cinematic::Stage,pub actors:[Actor;2],pub boss191:crate::boss191::State,pub ticks:u64,pub physics_ticks:u64,pub remaining:u32,pub ended:bool,pub result_delay:u32,pub message:String,pub wins:u32,pub ready:bool,pub rng:u64,pub shots:Vec<crate::special::Shot>,pub ai:ai::State,pub audio:crate::audio::AudioState,pub vfx:crate::vfx::State}
impl Default for Fight{fn default()->Self{Self{drops:Default::default(),announcement_until:0,cinematic:Default::default(),boss191:Default::default(),actors:[Actor::new(-145.,1.,Weapon::Katana),Actor::new(145.,-1.,Weapon::Fists)],ticks:0,physics_ticks:0,remaining:60*60,ended:false,result_delay:0,message:String::new(),wins:save_system::load(),ready:false,rng:0x48291a,shots:vec![],ai:ai::State::default(),audio:default(),vfx:default()}}}
fn animate(a:&mut Actor,desired:Move,lib:&Library){
 if a.motion.ragdoll.is_some()||physics::recovering(a){return;}
 if a.anim.action==Move::Thrown{let last=((lib.len(a.clip())-1)*2) as u32;a.anim.tick=(a.anim.tick+1).min(last);return;}
 if a.hp<=0.{a.anim.set(Move::Fall);a.anim.tick=(a.anim.tick+1).min(((lib.len(a.clip())-1)*2) as u32);return;}
 let desired=crate::equipment::resolve(a,desired);
 if a.status.stun>0&&a.anim.action.free(){
  if a.status.stun_factor>0.{a.react(Move::Hit,Some(("status7_stun_transition_from_idle","StunTransitionFromIdle")));}
  else{a.react(Move::Hit,None);}
 }else if a.anim.action.free(){a.anim.set(desired);}
 let length=lib.len(a.clip());let run=a.status.slow==0||a.status.mythic.age%10==0;
 let finished=if let Some(w)=crate::combat_timing::window(a,lib){
  if !a.anim.clock.is_some_and(|c|c.matches(w,a.anim.tick)){a.anim.begin_source(w);}
  let c=a.anim.clock.as_mut().expect("source clock");
  if c.done(){true}else{c.advance(run);a.anim.tick=c.tick();false}
 }else{a.anim.clock=None;if run{a.anim.tick+=1;}a.anim.frame()>=length};
 if finished {
  if matches!(a.reaction,Some((Move::Hit,_,"StunTransitionFromIdle")))&&a.status.stun>0&&a.status.stun_factor>0.{
   a.status.stun=150;a.react(Move::Hit,Some(("status7_stun","Stun")));return;
  }
  if matches!(a.reaction,Some((Move::Hit,_,"Stun"))){a.status.stun=0;a.status.stun_factor=0.;}
  let action=if a.anim.action.free(){desired}else{Move::Idle};a.anim=Animator{action,tick:0,connected:false,hit_mask:0,clock:None};a.reaction=None;if let Some(w)=crate::combat_timing::window(a,lib){a.anim.begin_source(w);}
 }
}
fn ensure_ko(a:&mut Actor,lib:&Library){
 if a.hp<=0.&&a.motion.ragdoll.is_none()&&a.anim.action!=Move::Thrown{
  let dir=-a.facing;if !physics::start_ragdoll(a,lib,dir,[0.,0.,0.],None)&&a.anim.action!=Move::Fall{a.react(Move::Fall,None);}
 }
}
/// Shared grab eligibility, positioning and damage for both combatants.
fn begin_throw(a:&mut Actor,b:&mut Actor){a.anim.set(Move::Throw);b.anim.set(Move::Thrown);b.facing=-a.facing;b.x=(a.x+a.facing*45.).clamp(-crate::ragdoll::WALL,crate::ragdoll::WALL);}
fn throw_damage(a:&mut Actor,b:&mut Actor,seed:&mut u64){if a.hp>0.&&b.hp>0.&&a.anim.action==Move::Throw&&a.anim.frame()>=20&&!a.anim.connected&&b.anim.action==Move::Thrown{a.anim.connected=true;crate::damage::resolve(a,b,18.,crate::enchant::Source::Unarmed,false,false,false,false,seed);}}
/// One fixed 120 Hz step. Gameplay decisions and events stay at 60 Hz,
/// bracketing the two half-steps so legacy tick counters retain their meaning.
pub fn tick(mut f:ResMut<Fight>,mut c:ResMut<Controls>,lib:Option<Res<Library>>,server:Res<AssetServer>,session:Res<crate::campaign::Session>,mut profile:ResMut<crate::profile::Profile>){
 let Some(lib)=lib else{return};
 if !f.ready {f.ready=lib.pages.iter().all(|h|server.is_loaded_with_dependencies(h.id()))&&server.is_loaded_with_dependencies(lib.bg.id())&&server.is_loaded_with_dependencies(lib.front.id());if !f.ready{return}}
 if !session.active(){return}
 if crate::cinematic::intro_step(&mut f){c.grab=false;c.ranged=false;c.magic=false;c.double=false;c.super_attack=false;c.switch=false;c.restart=false;return;}
 f.physics_ticks+=1;for d in f.drops.iter_mut().flatten(){d.step();}let now=f.physics_ticks;f.vfx.prune(now);let first=f.physics_ticks%2==1;
 if f.ended{
  f.boss191=Default::default();
  if first{f.ticks+=1;}
  let mut pending=false;let mut all_settled=true;
  for a in &mut f.actors{
   if first{ensure_ko(a,&lib);animate(a,Move::Idle,&lib);}
   physics::advance(a,first,&lib);
   if !first{physics::finish_throw(a,&lib);}
   if let Some(r)=&a.motion.ragdoll{pending=true;all_settled&=r.settled()&&r.age>=crate::transition::HZ;}
   if a.hp<=0.&&a.anim.action==Move::Thrown{pending=true;all_settled=false;}
   physics::advance_flex(a,&lib);physics::capture(a,&lib);
  }
  crate::audio::capture(&mut f,&lib);
  if !first{if pending&&all_settled{f.result_delay=f.result_delay.min(30);}f.result_delay=f.result_delay.saturating_sub(1);}
  crate::cinematic::victory_step(&mut f);
  return;
 }
 if first{
  if c.restart{c.restart=false;}
  if c.switch {c.switch=false;let a=&mut f.actors[0];if a.anim.action.free()&&!a.damage_state.disarmed{a.weapon=if a.weapon.armed(){Weapon::Fists}else if a.weapon_id.is_empty(){Weapon::Katana}else{Weapon::Other};a.anim=Animator::default();}}
  f.ticks+=1;f.remaining=f.remaining.saturating_sub(1);
  let t=f.ticks;let mut seed=f.rng;
  for i in 0..2{let a=&mut f.actors[i];let bomb=a.hp>0.&&a.status.bomb==1;let x=a.x;crate::enchant::tick(a);ensure_ko(a,&lib);let drop=if crate::damage::tick(a){Some(crate::damage::release(a,&lib))}else{None};if let Some(d)=drop{f.drops[i]=d;f.cinematic.record(now,crate::cinematic::Impact::Shock);f.message="SHOCK".into();f.announcement_until=t+u64::from(crate::damage::announcement());}if bomb{f.vfx.bomb(now,Vec2::new(x,124.));}}
  let ff=&mut *f;let [a,b]=&mut ff.actors;
  crate::mythic_extra::pair_tick(a,b);
  if a.anim.action.free(){a.facing=if b.x>=a.x{1.}else{-1.}}if b.anim.action.free(){b.facing=if a.x>=b.x{1.}else{-1.}}
  let decision=ai::choose(&mut ff.ai,b,a,&ff.shots,t,&lib);
  let ga=std::mem::take(&mut c.grab)&&ai::can_grab(a,b);let gb=decision.action==Move::Throw&&ai::can_grab(b,a);
  let grab=if ga&&(!gb||t%2==0){Some(0)}else if gb{Some(1)}else{None};
  if let Some(i)=grab{let (x,y)=if i==0{(&mut *a,&mut *b)}else{(&mut *b,&mut *a)};if !crate::boss191::titan(x){begin_throw(x,y);}}
  if ff.boss191.pair.is_none(){throw_damage(a,b,&mut seed);throw_damage(b,a,&mut seed);}
  let kibo_key=c.punch&&c.up;let kibo_pressed=kibo_key&&!ff.boss191.kibo_input_held;ff.boss191.kibo_input_held=kibo_key;
  let kibo_cast=kibo_pressed&&a.anim.action.free()&&a.hp>0.&&a.cooldown==0&&a.status.stun==0&&a.motion.ragdoll.is_none()&&!physics::recovering(a)&&crate::boss191::kibo_range(a,b)&&a.status.extra.boss_wait.get("PERK_ABILITY_KIBO_THOUSANDS_CUT")==Some(&0)&&grab.is_none();
  if kibo_cast{if let Some(p)=a.enchants.iter().find(|e|e.id=="PERK_ABILITY_KIBO_THOUSANDS_CUT"){a.status.extra.boss_wait.insert(p.id.clone(),crate::boss::cooldown(p));a.cooldown=60;crate::boss191::start_kibo(a);}}
  let pa=if kibo_cast{Move::Idle}else{c.action(a.facing)};if a.anim.action.free(){c.double=false;c.super_attack=false;}
  let pb=if decision.action==Move::Throw{Move::Idle}else{decision.action};animate(a,pa,&lib);animate(b,pb,&lib);
  ff.rng=seed;
  if let Some(i)=grab{if crate::boss191::titan(&ff.actors[i]){crate::boss191::start_titan(ff,i);}}
  crate::boss191::pair_tick(ff,&lib);
 }
 crate::audio::capture(&mut f,&lib);
 let mut seed=f.rng;let tie=f.physics_ticks%2;
 let [a,b]=&mut f.actors;
 crate::mythic_extra::observe_magma_intervals(a,first);crate::mythic_extra::observe_magma_intervals(b,first);
 let aw=combat::windows(a,first);let bw=combat::windows(b,first);
 let a0=combat::snapshot(a,&lib,&aw);let b0=combat::snapshot(b,&lib,&bw);
 physics::advance(a,first,&lib);physics::advance(b,first,&lib);
 if !first&&!matches!(a.reaction,Some((Move::Thrown,c,_)) if c.starts_with("boss191_")){physics::finish_throw(a,&lib);}
 if !first&&!matches!(b.reaction,Some((Move::Thrown,c,_)) if c.starts_with("boss191_")){physics::finish_throw(b,&lib);}
 // Preserve contact before separation can move the bodies apart. Flex updates
 // after the separation, so we additionally sweep the final rendered shape.
 let ap=combat::snapshot(a,&lib,&aw);let bp=combat::snapshot(b,&lib,&bw);
 if !matches!(a.anim.action,Move::Throw|Move::Thrown)&&!matches!(b.anim.action,Move::Throw|Move::Thrown){physics::separate(a,b,&lib);}
 physics::advance_flex(a,&lib);physics::advance_flex(b,&lib);
 let a1=combat::snapshot(a,&lib,&aw);let b1=combat::snapshot(b,&lib,&bw);
 let ab=combat::detect(a,b,&aw,&a0,&ap,&a1,&b0,&bp,&b1,first);
 let ba=combat::detect(b,a,&bw,&b0,&bp,&b1,&a0,&ap,&a1,first);
 // Both directions use exactly the same geometry/rules and are detected before
 // damage or hit reactions mutate either actor. Commit all interval masks first.
 let counter_ab:std::collections::BTreeSet<_>=ab.iter().filter(|h|matches!(crate::combat_fidelity::counter_phase(b,combat::frame_at_contact(b,first,h.time)),crate::combat_fidelity::CounterPhase::Windup|crate::combat_fidelity::CounterPhase::Active)&&!ba.iter().any(|r|r.time<=h.time+1e-5)).map(|h|h.interval).collect();
 let counter_ba:std::collections::BTreeSet<_>=ba.iter().filter(|h|matches!(crate::combat_fidelity::counter_phase(a,combat::frame_at_contact(a,first,h.time)),crate::combat_fidelity::CounterPhase::Windup|crate::combat_fidelity::CounterPhase::Active)&&!ab.iter().any(|r|r.time<=h.time+1e-5)).map(|h|h.interval).collect();
 for h in &ab{combat::register(a,h);}for h in &ba{combat::register(b,h);}
 let tips=[a1.trail_tip(physics::current_world(a,&lib)[9].truncate()),b1.trail_tip(physics::current_world(b,&lib)[9].truncate())];
 let _=(a,b);for (i,tip) in tips.into_iter().enumerate(){f.vfx.track_tip(i,now,tip);}
 {let ff=&mut *f;ff.vfx.sync_controllers(&ff.actors,&lib,now);}
 crate::special::advance_shots(&mut f,first,&lib);
 let shots=crate::special::collect_shots(&mut f,[&a0,&b0],[&a1,&b1],first,&lib);
 enum Event{Melee(combat::Hit),Shot(crate::special::ShotHit)}
 let mut contacts:Vec<_>=ab.into_iter().map(|h|(0usize,h.time,Event::Melee(h))).chain(ba.into_iter().map(|h|(1usize,h.time,Event::Melee(h)))).chain(shots.into_iter().map(|h|(h.owner,h.time,Event::Shot(h)))).collect();
 // All melee and projectile contacts were gathered before either actor took
 // damage. Process by time, with an alternating exact-tie order.
 contacts.sort_by(|(i,a,_),(j,b,_)|a.total_cmp(b).then_with(||((*i as u64+tie)%2).cmp(&((*j as u64+tie)%2))));
 let mut msg:Option<String>=None;let mut kibo_owner=None;let mut impact=None;
 // Resolve the independent critical roll at commit time, never in the CCD sweep.
 let ff=&mut *f;let [a,b]=&mut ff.actors;
 for (owner,_,event) in contacts{let (attacker,victim)=if owner==0{(&mut *a,&mut *b)}else{(&mut *b,&mut *a)};match event{
   Event::Melee(mut h)=>{let kibo=crate::boss191::kibo_start(attacker);let counter=if owner==0{counter_ab.contains(&h.interval)}else{counter_ba.contains(&h.interval)};let hp=victim.hp;combat::apply(victim,attacker,h,&mut seed,&lib);h.critical=attacker.damage_state.last_critical&&victim.hp<hp;h.blocked=attacker.damage_state.last_blocked;ff.audio.strike(attacker,owner,h.blocked,h.critical);ff.vfx.impact(now,h.point,h.blocked,h.critical,None,false,h.direction);ff.vfx.controller_contact(owner,attacker,victim,&lib,now,!h.blocked,victim.hp<hp&&!h.blocked);if victim.hp<hp&&!h.blocked&&(h.head||h.critical){let kind=if h.critical{crate::cinematic::Impact::Critical}else{crate::cinematic::Impact::Head};impact=Some(impact.map_or(kind,|old:crate::cinematic::Impact|old.max(kind)));}if kibo&&!h.blocked&&victim.hp<hp&&victim.hp>0.{kibo_owner=Some(owner);}msg=Some((if h.blocked{"BLOCK"}else if h.critical{"CRITICAL HIT"}else if h.head{"HEAD HIT"}else if counter&&victim.hp<hp{"COUNTER HIT"}else if owner==0{"HIT"}else{"ENEMY HIT"}).into());},
   Event::Shot(h)=>{let authored_visual=h.visual_strike;let hp=victim.hp;let head=h.head;let (magic,subtype,point,direction)=(h.magic,h.subtype.clone(),h.point,h.direction);msg=Some(crate::special::apply_hit(attacker,victim,h,&mut seed,&lib));let blocked=attacker.damage_state.last_blocked;let head=head&&!blocked;let critical=attacker.damage_state.last_critical&&victim.hp<hp;ff.audio.shot_hit(magic,&subtype,blocked,critical);if !authored_visual||blocked{ff.vfx.impact(now,point,blocked,critical,magic.then_some(subtype.as_str()),!magic,direction);}ff.vfx.controller_contact(owner,attacker,victim,&lib,now,!blocked,victim.hp<hp&&!blocked);if victim.hp<hp&&(head||critical){let kind=if critical{crate::cinematic::Impact::Critical}else{crate::cinematic::Impact::Head};impact=Some(impact.map_or(kind,|old:crate::cinematic::Impact|old.max(kind)));}}
 }}
 let _=(a,b);if let Some(kind)=impact{f.cinematic.record(now,kind);}f.rng=seed;if let Some(i)=kibo_owner{crate::boss191::start_kibo_pair(&mut f,i);}
 // Physical weapon contacts are resolved separately from combat damage/proc events.
 {let ff=&mut *f;let actors=&mut ff.actors;for (owner,drop) in ff.drops.iter_mut().enumerate(){if let Some(d)=drop{d.interact(owner,actors,[&a0,&b0],[&a1,&b1]);}}}
 crate::boss191::step_children(&mut f,&lib,first,[&a0,&b0],[&a1,&b1]);
 if !first{crate::special::tick(&mut f,&mut c,&lib);}
 {let ff=&mut *f;ff.vfx.sync_controllers(&ff.actors,&lib,now);}
 for i in 0..2{let a=&mut f.actors[i];ensure_ko(a,&lib);physics::capture(a,&lib);let pose=physics::current_world(a,&lib);let flags=[a.status.regen>0,a.status.poison>0,a.status.overheat>0,a.status.frenzy>0];let facing=a.facing;f.vfx.observe(i,now,flags,pose[28].truncate(),pose[9].truncate(),facing);}
 crate::audio::capture(&mut f,&lib);
 let ah=f.actors[0].hp;let bh=f.actors[1].hp;if let Some(m)=msg{if f.message!="SHOCK"||f.ticks>=f.announcement_until{f.message=m;f.announcement_until=f.ticks+u64::from(crate::damage::announcement());}}else if f.ticks>=f.announcement_until{f.message.clear();}
 if ((ah<=0.||bh<=0.)&&f.boss191.pair.is_none())||f.remaining==0{f.ended=true;for a in &mut f.actors{crate::enchant::end_round(a);}if ah<=0.||bh<=0.{f.cinematic.record(now,crate::cinematic::Impact::Final);}f.audio.result(ah>bh,ah==bh);let mut delay=45;for a in &mut f.actors{if a.motion.ragdoll.is_some()||a.anim.action==Move::Thrown{delay=delay.max(360);}else if a.hp<=0.{delay=delay.max(((lib.len(a.clip())-1)*2) as u32+15);}}f.result_delay=delay.min(360);if ah>bh{f.wins=f.wins.saturating_add(1);profile.total_round_wins=Some(f.wins);if let Err(e)=profile.save(){warn!("Round save failed: {e}");}f.message="YOU WIN".into();}else if bh>ah{f.message="YOU LOSE".into();}else{f.message="DRAW".into();}}
}

#[cfg(test)]mod timing_tests{
 use super::*;
 #[test]fn one_simulated_second_preserves_game_clock(){
  use crate::assets::{ClipDb,Library};use crate::campaign::{Session,Screen};
  let mut db:ClipDb=serde_json::from_str(include_str!("../assets/fight/clips.json")).unwrap();crate::equipment::add_clips(&mut db);crate::ragdoll::add_clips(&mut db);crate::magic_casts::add_clips(&mut db);
  let mut f=Fight::default();f.ready=true;f.actors[1].dummy=true;f.actors[0].weapon=Weapon::Fists;let mut session=Session::default();session.screen=Screen::Fight;
  let mut app=App::new();app.add_plugins(MinimalPlugins).add_plugins(AssetPlugin::default()).insert_resource(Library{db,pages:vec![],bg:Handle::default(),front:Handle::default()}).insert_resource(f).insert_resource(session).init_resource::<crate::profile::Profile>().init_resource::<Controls>().add_systems(FixedUpdate,tick);
  for _ in 0..crate::transition::HZ{app.world_mut().run_schedule(FixedUpdate);}
  let f=app.world().resource::<Fight>();assert_eq!(f.physics_ticks,120);assert_eq!(f.ticks,60);assert_eq!(f.remaining,3600-60);assert!(!f.ended);
 }
}
