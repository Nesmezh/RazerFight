#!/usr/bin/env python3
"""Home target toggle with real existing combat/AI; no hidden second actor.

Experimental adapter: original bag/silhouette models and authored weapon
IDs are used. Native RNG arithmetic is recovered; exact inventory filter,
source RNG stream ownership and target constructor remain unresolved.
"""
import os,sys,ast,json
from pathlib import Path
from apply_original_training_home import rep
from original_training_toggle import write as write_toggle

def core(s):
 s=rep(s,"pub training_immortal:bool,","pub training_immortal:bool,pub training_move_perks:Vec<String>,pub source_move_perks:Vec<String>,pub(crate) source_registration_perks:SourceRegistrationPerks,pub(crate) source_registration_filter:SourceRegistrationFilter,pub source_skeleton_compatible:Option<bool>,pub source_lock_skeleton:Option<(String,String,Option<String>)>,")
 s=rep(s,"training_immortal:false,","training_immortal:false,training_move_perks:vec![],source_move_perks:vec![],source_registration_perks:Default::default(),source_registration_filter:SourceRegistrationFilter::new_actor_model(),source_skeleton_compatible:None,source_lock_skeleton:None,")
 s=rep(s,"pub home_player_active:bool,","pub home_player_active:bool,pub home_target:crate::original_training_tick::HomeTarget,pub home_toggle_requested:bool,pub home_last_weapon:String,pub home_equipment_rng:Option<crate::original_training_tick::NativeTrainingRng>,")
 s=rep(s,"home_player_active:false,","home_player_active:false,home_target:Default::default(),home_toggle_requested:false,home_last_weapon:String::new(),home_equipment_rng:None,")
 start=" if session.screen==crate::campaign::Screen::Home{\n"
 end=" let endless=f.actors.iter().all(|a|a.training_immortal);"
 if s.count(start)!=1 or s.count(end)!=1:raise RuntimeError("Home fixed dispatch anchor missing")
 a=s.index(start);b=s.index(end,a)
 s=s[:a]+''' let home=session.screen==crate::campaign::Screen::Home;
 if home{
  let Some(content)=content.as_ref() else{return;};
  update_home_target(&mut f,&mut c,&profile,content,&lib);
  if session.menu_open{*c=default();return;}
  if f.home_target==crate::original_training_tick::HomeTarget::Bag{
   c.discard_blocked_host_commands();
   tick_home_player(&mut f,&mut c,&lib);return;
  }
  // Opponent mode shares the ordinary live two-participant simulation
  // below. Both actors are immortal and no round result is generated.
 }else{
  f.home_player_active=false;f.home_bag=None;
  // The native Disciple preference survives a scene change. Keep the
  // selected mode in memory; do not retain the old opponent or toggle event.
  f.home_toggle_requested=false;
  if !session.active(){return}
 }
 // Before any new player throw, spell or other gameplay command is read.
 if !home&&!f.ended&&f.ready&&f.vs_left==0&&f.cinematic.intro_age.is_none(){c.begin_native_fight_capture();}
 c.discard_blocked_host_commands();
'''+s[b:]
 # Both live fighters and the practice bag use the same facing resolver.
 # The one-unit dead zone is a host policy, not a native measurement.
 s=rep(s,"if a.anim.action.free(){a.facing=if b.x>=a.x{1.}else{-1.}}if b.anim.action.free(){b.facing=if a.x>=b.x{1.}else{-1.}}",
       "if a.anim.action.free()&&a.hp>0.&&a.status.stun==0&&a.motion.ragdoll.is_none()&&!physics::recovering(a){a.facing=crate::original_training_tick::facing_toward(a.x,b.x,a.facing);}if b.anim.action.free()&&b.hp>0.&&b.status.stun==0&&b.motion.ragdoll.is_none()&&!physics::recovering(b){b.facing=crate::original_training_tick::facing_toward(b.x,a.x,b.facing);}")
 # Stop new host gameplay commands at the existing committed result.
 # Do not fabricate the unresolved native descriptor/timeout context.
 s=rep(s,"if !endless&&(((ah<=0.||bh<=0.)&&f.boss191.pair.is_none())||f.remaining==0){f.ended=true;",
       "if !endless&&(((ah<=0.||bh<=0.)&&f.boss191.pair.is_none())||f.remaining==0){f.ended=true;c.end_round_capture();")
 # Bag practice advances its own target contacts on the normal fixed clock.
 s=rep(s," c.grab=false;c.ranged=false;c.magic=false;c.switch=false;c.restart=false;c.exit=false;",
       " c.grab=false;c.switch=false;c.restart=false;c.exit=false;")
 s=rep(s," let a=&mut f.actors[0];a.keep_training_alive();\n let desired=c.action(a.facing);",
       """ let a=&mut f.actors[0];a.keep_training_alive();
 if a.anim.action.free(){
  if let Some(bag)=f.home_bag.as_ref(){
   a.facing=crate::original_training_tick::facing_toward(a.x,bag.live_pivot()[0],a.facing);
  }
 }
 let desired=c.action(a.facing);
 // Consume the lower-diagonal tap on exactly one simulation tick,
 // just like the normal two-fighter dispatcher.
 c.roll_tap=None;""")
 s=rep(s,"if a.anim.action.free(){c.double=false;c.super_attack=false;}\n animate(a,desired,lib);", "if a.anim.action.free(){c.double=false;c.super_attack=false;}\n let ordinary_selected=c.native_selected_ordinary_attack==Some(desired);\n let entry=c.native_selected_attack_entry.take().filter(|(action,_)|ordinary_selected&&*action==desired);\n animate_player_with_movement_ack(c,a,desired,lib,None,ordinary_selected,entry);")
 s=rep(s," physics::advance(a,true,lib);\n physics::advance_flex(a,lib);\n if let Some(bag)=f.home_bag.as_mut(){combat::training_bag_contacts(a,bag,lib);let _=bag.step();}\n physics::capture(a,lib);",
       """ let windows=combat::windows(a,true);
 let before=(!windows.is_empty()).then(||combat::snapshot(a,lib,&windows));
 physics::advance(a,true,lib);
 physics::advance_flex(a,lib);
 if let (Some(bag),Some(before))=(f.home_bag.as_mut(),before){
  let after=combat::snapshot(a,lib,&windows);
  if combat::training_bag_contacts(a,bag,&windows,&before,&after){f.audio.strike(a,0,false,false);}
 }
 physics::capture(a,lib);
 crate::audio::capture_home_bag(f,lib);
 crate::special::tick_home_bag(f,c,lib);
 if let Some(bag)=f.home_bag.as_mut(){let _=bag.step();}""")
 # The normal pair dispatcher runs first so a valid release wins over cleanup.
 s=rep(s,"throw_damage(a,b,&mut seed);a.keep_training_alive();",
       """if home{release_orphaned_home_throw_wait(a,b);release_orphaned_home_throw_wait(b,a);}
   throw_damage(a,b,&mut seed);a.keep_training_alive();""")
 return s+r'''
/// Unpark a training victim if its throw partner can no longer release it.
fn release_orphaned_home_throw_wait(victim:&mut Actor,attacker:&Actor){
 if victim.anim.action!=Move::Thrown||
  !victim.reaction.is_some_and(|(action,_,name)|action==Move::Thrown&&name=="ThrowWait"){return;}
 let pending=attacker.anim.action==Move::Throw&&source_throw_pair(attacker.clip()).is_some_and(|pair|
  pair.victim_clip==victim.clip()&&attacker.anim.frame()+1<=pair.event_frame);
 if pending{return;}
 victim.react(Move::Idle,None);
 victim.motion.pair_alignment=None;
}

#[cfg(test)]mod home_throw_handoff_tests{
 use super::*;
 fn stage_forward_wait(f:&mut Fight){
  let [a,b]=&mut f.actors;
  a.training_immortal=true;b.training_immortal=true;
  a.weapon=Weapon::Fists;b.weapon=Weapon::Fists;
  a.react(Move::Throw,Some(("throw_forward_a","ThrowForward")));
  b.react(Move::Thrown,Some(("throw_forward_v","ThrowWait")));
  b.motion.pair_alignment=Some(Default::default());
 }

 fn recovery_library()->Library{
  use crate::assets::{Clip,ClipDb,Frame};
  let mut db:ClipDb=serde_json::from_str(include_str!("../assets/fight/clips.json")).unwrap();
  crate::equipment::add_clips(&mut db);crate::ragdoll::add_clips(&mut db);
  #[derive(serde::Deserialize)]struct Reactions{clips:std::collections::BTreeMap<String,Vec<Vec<[f32;2]>>>}
  let reactions:Reactions=serde_json::from_str(include_str!("../assets/equipment/reactions.json")).unwrap();
  for (name,frames) in reactions.clips{
   let frames=frames.into_iter().map(|points|Frame{page:0,rect:[0.;4],offset:[0.;2],size:[0.;2],points}).collect();
   db.clips.insert(name,Clip{fps:30.,frames});
  }
  Library{db,pages:vec![],bg:Handle::default(),front:Handle::default()}
 }

 #[test]fn a_valid_release_keeps_the_fall_and_training_health(){
  let mut f=Fight::default();stage_forward_wait(&mut f);
  let [a,b]=&mut f.actors;
  release_orphaned_home_throw_wait(b,a);
  assert_eq!(b.reaction.unwrap().2,"ThrowWait");
  let pair=source_throw_pair(a.clip()).unwrap();
  a.anim.tick=((pair.event_frame-1)*2) as u32;
  throw_pair_trigger(a,b);
  assert_eq!(b.reaction.unwrap().2,pair.victim_name);
  a.react(Move::Idle,None);
  b.hp=0.;b.keep_training_alive();
  release_orphaned_home_throw_wait(b,a);
  assert_eq!(b.hp,1.);
  assert_eq!(b.anim.action,Move::Thrown);
  assert_eq!(b.reaction.unwrap().2,pair.victim_name);

  let lib=recovery_library();
  assert!(lib.db.clips.contains_key(pair.victim_clip));
  b.anim.tick=((lib.len(b.clip())-1)*2) as u32;
  physics::advance(b,false,&lib);physics::capture(b,&lib);
  let pose=physics::current_world(b,&lib);
  physics::finish_throw(b,&lib,false);
  assert_eq!(b.reaction.unwrap().2,"StandupAfterThrowFall");
  assert_eq!(b.anim.action,Move::Hit);
  assert_eq!(b.hp,1.);
  assert_eq!(physics::current_world(b,&lib),pose);
 }

 #[test]fn an_interrupted_or_missed_release_unparks_the_victim(){
  for interrupted in [true,false]{
   let mut f=Fight::default();stage_forward_wait(&mut f);
   let [a,b]=&mut f.actors;
   if interrupted{a.react(Move::Hit,None);}else{
    a.anim.tick=(source_throw_pair(a.clip()).unwrap().event_frame*2) as u32;
   }
   release_orphaned_home_throw_wait(b,a);
   assert_eq!(b.anim.action,Move::Idle);
   assert!(b.reaction.is_none());
   assert!(b.motion.pair_alignment.is_none());
  }
 }
}

pub(crate) fn update_home_target(f:&mut Fight,c:&mut Controls,p:&crate::profile::Profile,
 content:&crate::content::Content,lib:&Library){
 let switch=std::mem::take(&mut f.home_toggle_requested);
 if !f.home_player_active||switch{
  let target=if switch{f.home_target.toggled()}else{f.home_target};
  reset_home_target(f,c,p,content,lib,target);
 }
}

fn reset_home_target(f:&mut Fight,c:&mut Controls,p:&crate::profile::Profile,
 content:&crate::content::Content,lib:&Library,mut target:crate::original_training_tick::HomeTarget){
 use crate::original_training_tick::{HomeTarget,NativeTrainingRng,next_weapon};
 let rng=f.rng;
 let mut equipment_rng=f.home_equipment_rng;
 let mut last=std::mem::take(&mut f.home_last_weapon);
 let player_x=if f.home_player_active{f.actors[0].x}else{crate::original_dojo::home_spawn_x()};
 let gear=if target==HomeTarget::Rival{
  use crate::original_training_descriptors::{disciple_equipment,acquired_pool,supported_acquired_result};
  disciple_equipment(|id|match content.item(id)?.kind.as_str(){
    "Weapon"=>Some("Weapon"),"Armor"=>Some("Armor"),"Helm"=>Some("Helm"),
    "Ranged"=>Some("Ranged"),"Magic"=>Some("Magic"),_=>None
   },|kind|{
    // Persisted acquisition order; legacy profiles have deterministic
    // migration order. Missing descriptors are skipped by the source filter.
    let ordered=p.acquired_inventory_ids(content);
    let pool=acquired_pool(kind,ordered.iter().filter_map(|id|{
     let item=content.item(id)?;
     Some((item.id.as_str(),item.kind.as_str(),true,true))
    }));
    if pool.is_empty(){return None;}
    let selected=next_weapon(&pool,"",equipment_rng.get_or_insert_with(NativeTrainingRng::from_clock));
    // Port-only safety fallback after sampling, without another RNG draw.
    supported_acquired_result(selected,|id|match kind{
      "Magic"=>crate::enchant::magic(id).is_some(),
      "Weapon"|"Ranged"=>crate::equipment::item(id).is_some_and(|e|e.renderable),
      _=>false,
    }).map(str::to_owned)
   })
 }else{None};
 let template=if target==HomeTarget::Rival{crate::original_training_descriptors::disciple_template()}else{None};
 let final_items=gear.as_ref().zip(template.as_ref()).and_then(|(g,t)|{
  crate::original_training_descriptors::final_disciple_items(t,g,|id|match content.item(id)?.kind.as_str(){
   "Weapon"=>Some("Weapon"),"Armor"=>Some("Armor"),"Helm"=>Some("Helm"),
   "Ranged"=>Some("Ranged"),"Magic"=>Some("Magic"),"Skeleton"=>Some("Skeleton"),_=>None
  })
 });
 if target==HomeTarget::Rival&&final_items.is_none(){target=HomeTarget::Bag;}
 // Reset transient attack/throw/projectile state with the same round
 // initializer, but only on a temporary session: never save a win or
 // navigate out of Home. Preserve the player's horizontal position.
 let mut local=crate::campaign::Session::default();
 local.mode="Training".into();local.stage=None;local.training=true;
 crate::campaign::prepare_home_round(&mut local,p,content,f,c);
 f.rng=rng;f.home_equipment_rng=equipment_rng;f.home_player_active=true;f.home_target=target;
 let x=crate::original_dojo::home_bag_spawn_x();
 f.actors[0].x=if player_x.is_finite(){player_x}else{crate::original_dojo::home_spawn_x()};
 f.actors[0].facing=if x>=f.actors[0].x{1.}else{-1.};
 f.actors[1].x=x;f.actors[1].facing=-f.actors[0].facing;
 f.actors[1].dummy=target==HomeTarget::Bag;
 if target==HomeTarget::Rival{
  if let (Some(gear),Some(template),Some(items))=(gear,template,final_items){
   last=gear.weapon.clone();
   // BODY_KENJI and ARMOR_KENDO are both Armor in list.xml; the
   // final EquipItem replaces the slot with ARMOR_SENSEI_KENDO.
   // Preserve the template skeleton; no duplicate body/head mesh.
   let warrior=crate::content::Warrior{attrs:template.attrs,items};
   if let Some(tactic)=warrior.attrs.get("Tactic"){f.ai.configure(tactic,rng);}
   let a=&mut f.actors[1];
   a.training_move_perks=template.perks;
   if let Some(voice)=warrior.attrs.get("Voice"){a.voice=voice.clone();}
   crate::equipment::equip(a,gear.weapon,gear.armor,gear.helm,gear.ranged);
   a.ranged=!matches!(a.ranged_id.as_str(),""|"NoRanged");
   a.magic_id=gear.magic;
   a.magic=crate::enchant::magic(&a.magic_id).is_some();
   a.damage_stats=crate::damage::enemy(&warrior,content);
   // Confirm fixed source visual slots use the original item/model mapping.
   crate::equipment::audit_disciple_visual_slots(a);
   for id in [&a.weapon_id,&a.armor_id,&a.helm_id,&a.ranged_id,&a.magic_id]{
    a.enchants.extend(crate::enchant::for_item(id,None,false));
   }
  }
 }
 for a in &mut f.actors{
  crate::enchant::init_dojo_round(a,target==HomeTarget::Rival);
  crate::damage::start(a);
 }
 // Bind the existing recovered alignment context using the real source
 // training stage, not a synthetic multiplier or a global damage change.
 if target==HomeTarget::Rival{
  crate::damage::bind_home_disciple(&mut f.actors,content);
 }
 f.home_last_weapon=last;
 for a in &mut f.actors{
  a.training_immortal=true;a.keep_training_alive();
  physics::set_physical_arena(a,"autumn");physics::capture(a,lib);
 }
 if target==HomeTarget::Bag{
  f.home_bag=crate::original_physical_arena::bounds("autumn").and_then(|bounds|crate::original_training_bag::Bag::new_live(x,bounds,0.4,0.2,2));
 }
}
'''
def special_projectile_handoff(s):
 # The selected normal XML row is a one-tick authorization, not a
 # new boolean request to re-run the legacy magic/boss priority.
 s=rep(s,"let intent=std::mem::take(&mut f.ai.pending);for i in 0..2{",
       "let intent=std::mem::take(&mut f.ai.pending);let selected=c.native_selected_projectile.take();for i in 0..2{")
 s=rep(s,"(std::mem::take(&mut c.ranged),cast,cast)",
       "(std::mem::take(&mut c.ranged),cast,cast&&selected.is_none())")
 # Only the selected player's exact perk may enter the existing
 # controller. AI and unbound compatibility requests keep their path.
 s=rep(s,"let ability=if boss{",
       """let selected_boss=if i==0{selected.as_ref().and_then(crate::core::source_selected_boss_id)}else{None};
 let ability=if let Some(id)=selected_boss{
  f.actors[i].enchants.iter().find(|p|p.id==id&&ready_boss(p,&f.actors[i],&f.actors[other])&&
   (!matches!(p.id.as_str(),"PERK_ASSISTANTS"|"PERK_ASSISTANT_TITAN")||crate::boss191::can_summon(f,i))).cloned()
 }else if boss{""")
 # Input stop blocks only the controlled actor, after passive timer updates.
 s=rep(s,"crate::mythic_extra::observe_charge(a);if a.hp<=0.",
       "crate::mythic_extra::observe_charge(a);if i==0&&!c.native_physical_commands_allowed(){continue}if a.hp<=0.")
 s=rep(s,"let normal=cast&&can_cast(a)&&a.charge>=360;",
       "let normal=selected_boss.is_none()&&cast&&can_cast(a)&&a.charge>=360;")
 s=rep(s,"let ranged=throw&&a.ranged&&a.ammo>0;",
       "let ranged=selected_boss.is_none()&&throw&&a.ranged&&a.ammo>0;")
 s=rep(s,"let ranged=selected_boss.is_none()&&throw&&a.ranged&&a.ammo>0;let magic=normal||ability.is_some();",
       "let ranged=selected_boss.is_none()&&throw&&a.ranged&&a.ammo>0;if i==0{if let Some(row)=selected.as_ref(){if !crate::core::source_projectile_selection_matches(row,a,normal,ranged,ability.as_ref().map(|p|p.id.as_str())){continue}}}let magic=normal||ability.is_some();")
 # A selected assistant row is an exact variant, not a request for the
 # legacy host's random assistant. Commit resources only on actual start.
 s=rep(s,"if let Some(p)=ability.as_ref(){if matches!(p.id.as_str(),",
       """if let Some(p)=ability.as_ref(){
  if i==0&&matches!(p.id.as_str(),"PERK_ASSISTANTS"|"PERK_ASSISTANT_TITAN"){
   if let Some(row)=selected.as_ref(){
    let name=crate::core::source_selected_boss_move(row);
    if crate::boss191::start_summon_named(f,i,&p.id,name){
     let a=&mut f.actors[i];a.status.extra.boss_wait.insert(p.id.clone(),crate::boss::cooldown(p));a.cooldown=60;
    }
    continue
   }
  }
  if matches!(p.id.as_str(),""")
 return s

def assistant_variant_boss(s):
 # Reuse the production Variant::moves records, never synthesize aliases.
 # Keep AI/legacy random selection, but exact XML handoff does not draw.
 anchor="let (name,_,_,_,frame,_,_)=v.moves();play(&mut f.actors[owner],Move::Cast,name);f.boss191.pending[owner]=Some(Pending{variant:v,remaining:frame.saturating_sub(1)*2+1});}"
 s=rep(s,anchor,"let _=start_summon_variant(f,owner,v);}")
 return s+r'''
pub(crate) fn assistant_variant(id:&str,name:&str)->Option<Variant>{
 let variants=[Variant::Katana,Variant::Naginata,Variant::Yari,Variant::Glaive,Variant::TitanRifle];
 variants.into_iter().find(|&v|{
  let perk=if matches!(v,Variant::TitanRifle){"PERK_ASSISTANT_TITAN"}else{"PERK_ASSISTANTS"};
  perk==id&&v.moves().0==name
 })
}
pub(crate) fn start_summon_named(f:&mut Fight,owner:usize,id:&str,name:&str)->bool{
 let Some(v)=assistant_variant(id,name)else{return false};
 start_summon_variant(f,owner,v)
}
fn start_summon_variant(f:&mut Fight,owner:usize,v:Variant)->bool{
 if owner>=f.actors.len()||!can_summon(f,owner){return false}
 let (name,_,_,_,frame,_,_)=v.moves();
 play(&mut f.actors[owner],Move::Cast,name);
 f.boss191.pending[owner]=Some(Pending{variant:v,remaining:frame.saturating_sub(1)*2+1});
 true
}
#[cfg(test)]
mod selected_assistant_variant_tests{
 use super::*;
 #[test]fn named_assistants_match_their_exact_perk_and_controller(){
  for name in ["AssistantLongKatanaPlayer","AssistantBigNaginataPlayer","AssistantBigMagariYariPlayer","AssistantUniqGlaivePlayer"]{
   assert_eq!(assistant_variant("PERK_ASSISTANTS",name).map(|v|v.moves().0),Some(name));
   assert!(assistant_variant("PERK_ASSISTANT_TITAN",name).is_none());
  }
  assert!(assistant_variant("PERK_ASSISTANTS","AssistantTitanRiflePlayer").is_none());
  assert_eq!(assistant_variant("PERK_ASSISTANT_TITAN","AssistantTitanRiflePlayer").map(|v|v.moves().0),Some("AssistantTitanRiflePlayer"));
  assert!(assistant_variant("PERK_ASSISTANTS","AssistantLongKatanaStart").is_none());
 }
}
'''

def special(s):
 s=special_projectile_handoff(s)
 # Reuse the production boss ability admission for the early Kibo chord.
 s=rep(s,"fn ready_boss(","pub(crate) fn ready_boss(")
 # boss_spec is already public in the physics60 source; do not add a second pub.
 if s.count("pub fn boss_spec(")!=1:raise RuntimeError("boss_spec visibility anchor missing")
 # Per-instance resolved contacts travel with the actual Shot. Ordinary
 # shots have None and retain the existing combat path.
 s=rep(s,"pub wave_delay:u32}","pub wave_delay:u32,pub(crate) home_contact:Option<HomeShotContact>,pub(crate) home_native_interval:Option<HomeNativeProjectileInterval>,pub(crate) home_named_projectile_entry:Option<HomeNamedProjectileEntry>,pub(crate) home_training_projectile:bool}")
 if s.count("Shot{visual:Default::default(),")!=2:raise RuntimeError("Unexpected shot constructor count")
 s=s.replace("Shot{visual:Default::default(),","Shot{home_contact:None,home_native_interval:None,home_named_projectile_entry:None,home_training_projectile:false,visual:Default::default(),")
 s=rep(s,"next.visual=Default::default();next.last_pulse=None;","next.visual=Default::default();next.last_pulse=None;next.home_contact=None;next.home_native_interval=None;next.home_named_projectile_entry=None;next.home_training_projectile=s.home_training_projectile;")
 # Share the ordinary straight-shot offset; use the live caster pose at release in Home.
 s=rep(s,"fn shot(i:usize,", "fn straight_projectile_launch_x(a:&crate::core::Actor)->f32{a.x+a.facing*30.}\nfn shot(i:usize,")
 s=rep(s,"_=>(a.x+a.facing*30.,if magic", "_=>(straight_projectile_launch_x(a),if magic")
 s=rep(s,'if s.delay==0{if s.style=="mine"', '''if s.delay==0{
  if bag_target.is_some()&&(!s.magic||s.home_training_projectile)&&!s.detached&&s.style=="projectile"{
   let owner=&actors[s.owner];
   s.x=straight_projectile_launch_x(owner);s.previous_x=s.x;
   s.facing=owner.facing;s.speed=s.speed.abs()*owner.facing;
  }
  if s.style=="mine"''')
 # Anchors from exact special.rs emitted by host run 47511027915.
 # Reuse the production launch and lifetime code; do not invent a
 # second speed/radius/delay table or run damage on the hidden actor.
 # Factor shared projectile lifecycle from normal combat, leaving its
 # existing caller ordering and ordinary behavior unchanged.
 s=rep(s," let actors=&f.actors;let mut teleport=Vec::new();let mut launch=Vec::new();",
       " finish_shot_tick(f,None);\n}\nfn finish_shot_tick(f:&mut Fight,bag_target:Option<f32>){\n let actors=&f.actors;let mut teleport=Vec::new();let mut launch=Vec::new();")
 s=rep(s,"next.x=actors[1-s.owner].x;next.previous_x=next.x;",
       "next.x=bag_target.unwrap_or(actors[1-s.owner].x);next.previous_x=next.x;")
 s=rep(s,"if s.delay==0&&s.style==\"teleport\"{teleport.push(s.owner);return false;}",
       "if s.delay==0&&s.style==\"teleport\"{if bag_target.is_none(){teleport.push(s.owner);}return false;}")
 s=rep(s,'if s.ttl==0&&s.magic&&s.style!="thorn_dot"&&s.last_pulse.is_none()&&crate::magic_vfx_controller::finite_duration(&s.subtype).is_none()',r'''if s.ttl==0&&s.magic&&s.style!="thorn_dot"&&
  (if bag_target.is_some()&&s.home_training_projectile{s.interval!=0&&s.last_pulse.is_some()}
   else{s.last_pulse.is_none()&&crate::magic_vfx_controller::finite_duration(&s.subtype).is_none()})''')
 # No extended controller may read a hidden Actor's position in Bag mode.
 # Keep the existing visual sync for ordinary combat; for the isolated
 # bag phase only non-extended graphs are eligible for this shared path.
 s=rep(s,"pub fn advance_shots(f:&mut Fight,_first:bool,lib:&crate::assets::Library){let now=f.physics_ticks;",
       "pub fn advance_shots(f:&mut Fight,_first:bool,lib:&crate::assets::Library){advance_shots_inner(f,lib,false)}\nfn advance_shots_inner(f:&mut Fight,lib:&crate::assets::Library,bag:bool){let now=f.physics_ticks;")
 s=rep(s,"if s.magic{if let Some(global_age)=visual_age(s)", "if s.magic&&(!bag||!crate::magic_vfx_controller::extended_graph(&s.subtype)){if let Some(global_age)=visual_age(s)")
 s=rep(s,'let cycle=if s.subtype=="Mushroom"{s.age/s.interval.max(1)}else{s.age};let pulse=s.interval==0||(s.age%s.interval<(if s.subtype=="Mushroom"{36}else{1})&&s.last_pulse!=Some(cycle));if !pulse{return true;}','let Some(cycle)=shot_hit_cycle(s)else{return true;};')
 s=rep(s,'if h.magic&&h.style!="mine"&&h.subtype!="RifleShot"{Source::Magic}else{Source::Ranged}',
       'projectile_enchant_source(h.magic,&h.style,&h.subtype)')
 return s+r'''
pub(crate) fn projectile_enchant_source(magic:bool,style:&str,subtype:&str)->Source{
 if magic&&style!="mine"&&subtype!="RifleShot"{Source::Magic}else{Source::Ranged}
}

fn shot_hit_cycle(s:&Shot)->Option<u32>{
 let mushroom=s.subtype=="Mushroom";
 let cycle=if mushroom{s.age/s.interval.max(1)}else{s.age};
 if s.last_pulse==Some(cycle){return None;}
 if s.interval==0||s.age%s.interval<(if mushroom{36}else{1}){Some(cycle)}else{None}
}

/// Source geometry catalogue: exact decoded XML edges and raw frame bytes.
 /// Model selection and node order are supplied by the native model
 /// constructor; shared edge names do not prove which model was selected.
#[derive(serde::Deserialize)]struct SourceProjectileAttack{
 clip:String,edges:Vec<String>,impulse:[f32;3],
}
#[derive(serde::Deserialize)]struct SourceProjectileEdge{
 name:String,endpoints:[String;2],radius:f32,margins:[f32;2],
}
#[derive(serde::Deserialize)]struct SourceProjectileNode{
 name:String,attributes:BTreeMap<String,String>,
}
#[derive(serde::Deserialize)]struct SourceProjectileModel{
 name:String,nodes:Vec<SourceProjectileNode>,edges:Vec<SourceProjectileEdge>,
}
#[derive(serde::Deserialize)]struct SourceProjectileItem{
 kind:String,model:String,
}
#[derive(serde::Deserialize)]struct SourceProjectileCreator{
 attributes:BTreeMap<String,String>,items:Vec<BTreeMap<String,String>>,
}
#[derive(serde::Deserialize)]struct SourceMagicCreateBinding{
 creator:String,child:String,attack_id:String,frame:i32,action_index:usize,
}
#[derive(serde::Deserialize)]struct SourceProjectileClip{
 base:usize,frames:Vec<[usize;3]>,
}
#[derive(serde::Deserialize)]struct SourceProjectileGeometry{
 attacks:BTreeMap<String,SourceProjectileAttack>,
 models:BTreeMap<String,SourceProjectileModel>,
 clips:BTreeMap<String,SourceProjectileClip>,
 item_models:BTreeMap<String,SourceProjectileItem>,
 wind_item_candidates:BTreeMap<String,Vec<[String;2]>>,
 creators:BTreeMap<String,Vec<SourceProjectileCreator>>,
 creator_move_attributes:BTreeMap<String,BTreeMap<String,String>>,
 magic_create_bindings:BTreeMap<String,SourceMagicCreateBinding>,
}
fn source_projectile_geometry()->&'static SourceProjectileGeometry{
 static DATA:OnceLock<SourceProjectileGeometry>=OnceLock::new();
 DATA.get_or_init(||serde_json::from_str(include_str!("../assets/data/home_projectile_geometry.json")).expect("original projectile source catalogue"))
}
/// Resolve only a unique model identity from the original item mapping.
 /// Multiple decoded variants with different hashes remain unsupported.
fn projectile_item_model(item:&str,kind:&str)->Option<&'static str>{
 let db=source_projectile_geometry();
 let item=db.item_models.get(item)?;
 if item.kind!=kind{return None;}
 let mut matches=db.models.iter().filter(|(_,m)|m.name==item.model);
 let (key,_)=matches.next()?;
 if matches.next().is_some(){return None;}
 Some(key)
}
/// Wind birth has an explicit two-item action and an exact selected ID.
 /// Preserve all source item candidates and reject conflicting model names.
 /// The model payloads must be the exact APK-verified identities.
fn wind_create_model_identities()->bool{
 let db=source_projectile_geometry();
 for (item,model,key) in [
  ("SkeletonMissile","mdl_skeleton_missile","mdl_skeleton_missile|0c1ee6674b041a2ad3ab1a9e12dda16e17cf12af4ee4c5491639fcb2ea624f06"),
  ("RANGED_KUNAI_OF_WIND","mdl_ranged_kunai_of_wind","mdl_ranged_kunai_of_wind|2c7430a4976a3683ec22e13c0faff08a40f0dc2230c5dfb19dc8087f8e9b6b9e")
 ]{
  let Some(candidates)=db.wind_item_candidates.get(item)else{return false;};
  if candidates.is_empty()||candidates.iter().any(|entry|entry[1]!=model)||
   !db.models.get(key).is_some_and(|entry|entry.name==model){return false;}
 }
 true
}
/// The dispatcher supplies the reported authored frame, not physics age
/// or the interpolated buffer index. Ambiguous events fail closed.
fn source_projectile_create_action(creator:&str,authored_frame:i32)
 ->Option<(usize,&'static SourceProjectileCreator)>{
 let db=source_projectile_geometry();
 db.creator_move_attributes.get(creator)?;
 let mut matches=db.creators.get(creator)?.iter().enumerate().filter(|(_,action)|
  action.attributes.get("Frame").and_then(|v|v.parse::<i32>().ok())==Some(authored_frame));
 let result=matches.next()?;
 if matches.next().is_some(){return None;}
 Some(result)
}
fn source_magic_create_action(subtype:&str,creator:&str,authored_frame:i32,
 child:&str,attack_id:&str)->Option<usize>{
 let binding=source_projectile_geometry().magic_create_bindings.get(subtype)?;
 if binding.creator!=creator||binding.child!=child||binding.attack_id!=attack_id||
  binding.frame!=authored_frame{return None;}
 let (index,_)=source_projectile_create_action(creator,authored_frame)?;
 (index==binding.action_index).then_some(index)
}
/// Materialize the explicit CreatePlayer item bindings in XML order.
 /// Frame/event scheduling and template-derived actions are not inferred.
 /// Caller provides the parent's current equipped item by source slot.
pub(crate) fn source_projectile_child_models(
 creator:&str,action_index:usize,
 mut parent_item:impl FnMut(&str)->Option<String>,
)->Option<Vec<(&'static str,&'static str)>>{
 let db=source_projectile_geometry();
 let action=db.creators.get(creator)?.get(action_index)?;
 if action.items.is_empty(){return None;}
 action.items.iter().map(|item|{
  let slot=item.get("Type")?;
  // CopyParentType can map Ranged or Magic to the child's Weapon slot.
  // Lookup type remains the parent's actual item type.
  let (id,kind)=if let Some(source)=item.get("CopyParentType"){
   (parent_item(source)?,source.as_str())
  }else{
   let id=item.get("Name")?;
   // Some internal child weapons use a different list type. Do not
   // force them into the parent slot; require the explicit item record.
   (id.clone(),db.item_models.get(id)?.kind.as_str())
  };
  let key=projectile_item_model(&id,kind)?;
  Some((slot.as_str(),key))
 }).collect()
}
/// 0x33efdc0: load raw XYZ, negate Y only. No pivot-relative normalization
/// or player-node count assumption. Exact source payload key is required.
pub(crate) fn source_projectile_frame(key:&str,frame:usize)->Option<Vec<[f32;3]>>{
 const RAW:&[u8]=include_bytes!("../assets/data/home_projectile_frames.bin");
 let c=source_projectile_geometry().clips.get(key)?;
 let [off,count,marker]=*c.frames.get(frame)?;
 // The original frame record has a one-byte marker (discarded by
 // the native loader) followed by the little-endian node count.
 // Verify the raw record rather than trusting catalogue offsets alone.
 if off<5||count==0{return None;}
 let pos=c.base.checked_add(off)?;
 let header=RAW.get(pos.checked_sub(5)?..pos)?;
 if usize::from(header[0])!=marker||
  usize::try_from(u32::from_le_bytes(header[1..5].try_into().ok()?)).ok()?!=count{return None;}
 let bytes=RAW.get(pos..pos.checked_add(count.checked_mul(12)?)?)?;
 let mut nodes=Vec::with_capacity(count);
 for row in bytes.chunks_exact(12){
  let x=f32::from_le_bytes(row[0..4].try_into().ok()?);
  let y=-f32::from_le_bytes(row[4..8].try_into().ok()?);
  let z=f32::from_le_bytes(row[8..12].try_into().ok()?);
  if ![x,y,z].iter().all(|v|v.is_finite()){return None;}
  nodes.push([x,y,z]);
 }
 Some(nodes)
}
/// Build the child animation's native working buffer from its exact APK
/// payload, using the same FAMNIOOBAKP.GFKAPLJJLMN list construction as
/// the fighter controller (0x349b5d0, calls at 0x349b664/67c/6a4).
/// The caller must resolve native range and flags from the child controller.
/// This is the working list, NOT the interpolated live consumption sample.
/// 0x349b0bc mirrors X after skipping the two entry seeds when flag18 is set.
pub(crate) fn source_projectile_working_frames(
 key:&str,start:usize,end:usize,flag18:bool,mirror:bool,
)->Option<Vec<Vec<Vec3>>>{
 use crate::original_transition_state::{slots,Slot};
 let len=source_projectile_geometry().clips.get(key)?.frames.len();
 let mut frames=slots(len,start,end,flag18)?.into_iter().map(|slot|{
  let index=match slot{Slot::EntrySeed(i)|Slot::Authored(i)=>i};
  Some(source_projectile_frame(key,index)?.into_iter().map(Vec3::from_array).collect::<Vec<_>>())
 }).collect::<Option<Vec<_>>>()?;
 if mirror{crate::original_absolute_pose::mirror_working(&mut frames,flag18);}
 Some(frames)
}
/// Exact interval input selection at FOEDLNHCMNF 0x347cf8c..0x347d060
/// (APK audit 47519440163). If either requested endpoint is -1,
/// both endpoints are replaced by current70 and current70+1.
/// Working list indices are start, end, end+1, in that order.
/// This prepares the producer inputs, not its yet-unported interpolation.
#[derive(Clone,Copy,Debug,PartialEq,Eq)]
pub(crate) struct ProjectileIntervalInput{
 pub frames:[usize;3],pub limit144:i32,pub capacity:usize,
}
impl ProjectileIntervalInput{
 pub(crate) fn resolve(start:i32,end:i32,current70:i32,working_len:usize,
  divisor:i32,interpolation_count:i32)->Option<Self>{
  let (start,end)=if start == -1 || end == -1{
   (current70,current70.checked_add(1)?)
  }else{(start,end)};
  if divisor<=0||interpolation_count<0{return None;}
  let frames=[usize::try_from(start).ok()?,usize::try_from(end).ok()?,
   usize::try_from(end.checked_add(1)?).ok()?];
  if frames.iter().any(|&i|i>=working_len){return None;}
  let capacity=usize::try_from(divisor.checked_mul(interpolation_count.checked_add(1)?)?).ok()?;
  Some(Self{frames,limit144:divisor,capacity})
 }
 pub(crate) fn select<'a>(&self,working:&'a [Vec<Vec3>])->Option<[&'a [Vec3];3]>{
  let a=working.get(self.frames[0])?.as_slice();
  let b=working.get(self.frames[1])?.as_slice();
  let c=working.get(self.frames[2])?.as_slice();
  if a.is_empty()||a.len()!=b.len()||a.len()!=c.len()||
   [a,b,c].into_iter().flatten().any(|p|!p.is_finite()){return None;}
  Some([a,b,c])
 }
 /// Original 0x2fd6428 -> 0x2fd63bc -> 0x2fd6198, verified in
 /// APK audit 47519920126. Each node gets its own sample row.
 /// The two outer control points are midpoints of adjacent authored
 /// frames (0x2fa7210); coefficients use the native float32 recurrence
 /// rather than an algebraically simplified curve or generic lerp.
 pub(crate) fn produce(&self,working:&[Vec<Vec3>])->Option<Vec<Vec<Vec3>>>{
  if self.limit144<=0||self.capacity==0||self.capacity>i32::MAX as usize||
   self.capacity%(self.limit144 as usize)!=0{return None;}
  let [start,end,next]=self.select(working)?;
  let n=self.capacity as f32;
  // 0x2fd6428: fields +0x20, +0x24 and +0x28.
  let inv=1.0_f32/n;
  let initial=-inv/n;
  let increment=-initial-initial;
  let twice=inv+inv;
  let mut rows=Vec::new();rows.try_reserve_exact(start.len()).ok()?;
  for ((&a,&b),&c) in start.iter().zip(end).zip(next){
   let left=a+(b-a)*0.5;
   let right=b+(c-b)*0.5;
   let mut delta=initial;
   let (mut w0,mut w1,mut w2)=(1.0_f32,0.0_f32,0.0_f32);
   let mut row=Vec::new();row.try_reserve_exact(self.capacity).ok()?;
   for _ in 0..self.capacity{
    // 0x2fd6320..0x2fd6348: ordered, non-fused additions.
    delta+=increment;
    let d=twice-delta;
    w0-=d;
    w1+=d-delta;
    w2+=delta;
    let p=(left*w0+b*w1)+right*w2;
    if !p.is_finite(){return None;}
    row.push(p);
   }
   rows.push(row);
  }
  Some(rows)
 }
}
/// Native node-major sample cursor (FOEDLNHCMNF.AAIAGBNNNKK,
/// 0x3480898..0x348091c, verified by training audit 47516362924).
/// The rows are the producer's interpolated buffer at +0x138, NOT
/// the authored/working frames returned by source_projectile_working_frames.
/// limit144 is the original controller field, not the row length.
#[derive(Clone,Copy,Debug,PartialEq,Eq)]
pub(crate) struct ProjectileSampleCursor{
 pub index140:i32,pub limit144:i32,pub complete33:bool,
}
impl ProjectileSampleCursor{
 pub(crate) fn after_consume(self,count:usize,divisor:i32)->Option<Self>{
  let last=i32::try_from(count).ok()?.checked_sub(1)?;
  if last<0||self.index140<0||self.index140>last||self.limit144<0||divisor<=0{return None;}
  let next=if self.index140==last{
   self.index140.checked_add(1)?
  }else{
   let step=if self.limit144<2{1}else{self.limit144/divisor};
   self.index140.checked_add(step)?.min(last)
  };
  Some(Self{index140:next,limit144:self.limit144,complete33:next>=self.limit144})
 }
 /// Transpose exactly one column from the native per-node sample lists.
 /// A ragged or exhausted buffer is rejected before any pose mutation.
 pub(crate) fn select(self,rows:&[Vec<Vec3>])->Option<Vec<Vec3>>{
  let count=rows.first()?.len();
  let i=usize::try_from(self.index140).ok()?;
  if i>=count||rows.iter().any(|r|r.len()!=count){return None;}
  rows.iter().map(|r|{let p=*r.get(i)?;p.is_finite().then_some(p)}).collect()
 }
}
/// Resolve a node using the native ordered LCC child accumulation. The
/// caller supplies the named live skeleton coordinates after animation
/// mirroring/offset, not raw frame indices inferred from the node count.
fn projectile_world_node(model:&SourceProjectileModel,name:&str,
 live:&BTreeMap<String,[f32;3]>)->Option<[f32;3]>{
 let node=model.nodes.iter().find(|n|n.name==name)?;
 if node.attributes.get("Type")?.as_str()=="Node"{return live.get(name).copied();}
 if node.attributes.get("Type")?.as_str()!="MacroNode"{return None;}
 let count:usize=node.attributes.get("NodesCount")?.parse().ok()?;
 if count==0||count>node.attributes.len(){return None;}
 let mut p=[0.;3];
 for i in 1..=count{
  let child=node.attributes.get(&format!("ChildNode{i}"))?;
  let weight:f32=node.attributes.get(&format!("LCC{i}"))?.parse().ok()?;
  let q=live.get(child)?;
  if !weight.is_finite()||!q.iter().all(|v|v.is_finite()){return None;}
  for axis in 0..3{p[axis]+=q[axis]*weight;}
 }
 p.iter().all(|v|v.is_finite()).then_some(p)
}
/// Build a named node buffer only with an explicitly resolved native
/// node order. The caller supplies the animation's actual offset and
/// mirror sign; the source loader has already negated Y.
pub(crate) fn projectile_frame_world(key:&str,frame:usize,order:&[&str],
 offset:[f32;3],facing:f32)->Option<BTreeMap<String,[f32;3]>>{
 let points=source_projectile_frame(key,frame)?;
 if points.len()!=order.len()||!matches!(facing,1.|-1.)||!offset.iter().all(|v|v.is_finite()){return None;}
 let mut out=BTreeMap::new();
 for (name,p) in order.iter().zip(points){
  let q=[p[0]*facing+offset[0],p[1]+offset[1],p[2]+offset[2]];
  if name.is_empty()||!q.iter().all(|v|v.is_finite())||out.insert((*name).to_owned(),q).is_some(){return None;}
 }
 Some(out)
}
/// Reconstruct the verified parser order for a single concrete node list.
/// 0x31fda78 walks XML children forward; 0x31fde38 stores Count at
/// node+0x54 before appending, and 0x34806ec reads that list by index.
/// Additional macro-only models do not supply authored animation nodes.
/// Cross-model concrete-node assembly is not recovered: reject it rather
/// than concatenate item slots or guess an order from frame length.
/// The caller still has to resolve the actual CreatePlayer model selection.
fn projectile_single_node_order(model_keys:&[&str])->Option<Vec<&'static str>>{
 let db=source_projectile_geometry();
 let mut selected=None;
 let mut seen=BTreeMap::new();
 for &key in model_keys{
  if seen.insert(key,()).is_some(){return None;}
  let model=db.models.get(key)?;
  let mut order=Vec::new();
  let mut names=BTreeMap::new();
  for node in &model.nodes{
   match node.attributes.get("Type")?.as_str(){
    "Node"=>{
     if node.name.is_empty()||names.insert(node.name.as_str(),()).is_some(){return None;}
     order.push(node.name.as_str());
    }
    "MacroNode"=>{},
    _=>return None,
   }
  }
  if !order.is_empty(){
   if selected.is_some(){return None;}
   selected=Some(order);
  }
 }
 selected
}
/// Bridge the original 0x34806ec node-consumption kernel to the
/// selected child models. The producer supplies the actual model selection,
/// resolved working sample, flags and offsets. The one-concrete-list case
/// is checked against the APK-verified parser order, not a set of names.
fn projectile_controller_world(model_keys:&[&str],order:&[&str],
 nodes:&mut [crate::original_absolute_pose::Node],sample:&[Vec3],
 model_flag3c:bool,accumulated:&mut Vec3,offset100:Vec3,multiplier:i32)
 ->Option<BTreeMap<String,[f32;3]>>{
 if model_keys.is_empty()||order.is_empty()||order.len()!=nodes.len()||
  order.len()!=sample.len()||multiplier<=0||!accumulated.is_finite()||
  !offset100.is_finite()||sample.iter().any(|p|!p.is_finite())||
  nodes.iter().any(|n|!n.current.is_finite()||!n.previous.is_finite()){return None;}
 let native_order=projectile_single_node_order(model_keys)?;
 if native_order.as_slice()!=order{return None;}
 // Consume a copy first so rejection never partially updates the pose.
 let mut next=nodes.to_vec();let mut offset=*accumulated;
 crate::original_absolute_pose::consume(&mut next,sample,model_flag3c,
  &mut offset,offset100,multiplier)?;
 if !offset.is_finite()||next.iter().any(|n|!n.current.is_finite()){return None;}
 let live=order.iter().zip(&next).map(|(name,node)|
  ((*name).to_owned(),node.current.to_array())).collect();
 nodes.copy_from_slice(&next);*accumulated=offset;
 Some(live)
}
pub(crate) fn source_projectile_live_segments(move_name:&str,attack_id:&str,clip:&str,
 raw_impulse:[f32;3],model_keys:&[&str],live:&BTreeMap<String,[f32;3]>)
 ->Option<Vec<crate::original_training_contact::Segment>>{
 source_projectile_segments(move_name,attack_id,clip,raw_impulse,model_keys,|key,name|{
  projectile_world_node(source_projectile_geometry().models.get(key)?,name,live)
 })
}
/// Materialize the exact ordered edge list of one attack from the
/// actual named world node buffer. Caller must supply the original
/// selected model keys, never all candidates sharing the edge name.
pub(crate) fn source_projectile_segments(
 move_name:&str,attack_id:&str,clip:&str,raw_impulse:[f32;3],
 model_keys:&[&str],mut world_node:impl FnMut(&str,&str)->Option<[f32;3]>,
)->Option<Vec<crate::original_training_contact::Segment>>{
 use crate::original_training_contact::Segment;
 let db=source_projectile_geometry();
 let attack=db.attacks.get(&format!("{move_name}|{attack_id}"))?;
 if attack.clip!=clip||attack.impulse!=raw_impulse||model_keys.is_empty(){return None;}
 let models=model_keys.iter().map(|k|Some((*k,db.models.get(*k)?))).collect::<Option<Vec<_>>>()?;
 attack.edges.iter().map(|name|{
  let mut matches=models.iter().flat_map(|(key,m)|m.edges.iter().filter(|e|&e.name==name).map(move |e|(*key,e)));
  let (key,edge)=matches.next()?;
  if matches.next().is_some(){return None;}
  let p=Vec3::from_array(world_node(key,&edge.endpoints[0])?);
  let q=Vec3::from_array(world_node(key,&edge.endpoints[1])?);
  if !p.is_finite()||!q.is_finite(){return None;}
  let (a,b)=crate::original_edge_contact::margin_points(p.truncate(),q.truncate(),edge.margins[0],edge.margins[1]);
  Some(Segment{a:a.to_array(),b:b.to_array(),radius:edge.radius})
 }).collect()
}
#[cfg(test)]
mod projectile_source_geometry_tests{
 use super::*;
 #[test]fn authored_attack_identity_and_named_edges_are_not_sprite_geometry(){
  let db=source_projectile_geometry();
  let fire=&db.attacks["FireballStart|455"];
  assert_eq!(fire.clip,"fireball_start");
  assert_eq!(fire.edges,["Fireball-Edge1"]);
  assert_eq!(fire.impulse,[500.,0.,0.]);
  let ranged=&db.attacks["RangedShurikenWeapon|432"];
  assert_eq!(ranged.edges,["RANGED-Edge1","RANGED-Edge2"]);
  assert_eq!(ranged.impulse,[400.,0.,0.]);
  assert!(source_projectile_segments("FireballStart","455","fireball_start",[500.,0.,0.],&[],|_,_|None).is_none());
  for (key,model) in &db.models{
   if model.edges.iter().filter(|e|e.name=="Fireball-Edge1").count()!=1{continue;}
   let edge=model.edges.iter().find(|e|e.name=="Fireball-Edge1").unwrap();
   let out=source_projectile_segments("FireballStart","455","fireball_start",[500.,0.,0.],&[key.as_str()],|_,name|{
    if name==edge.endpoints[0]{Some([10.,20.,0.])}
    else if name==edge.endpoints[1]{Some([30.,40.,0.])}else{None}
   }).unwrap();
   assert_eq!(out.len(),1);assert_eq!(out[0].radius,edge.radius);
   assert!(source_projectile_segments("FireballStart","455","fireball_start",[499.,0.,0.],&[key.as_str()],|_,_|Some([0.;3])).is_none());
   break;
  }
 }
 #[test]fn original_fireball_macro_geometry_is_rebuilt_from_four_skeleton_nodes(){
  let db=source_projectile_geometry();
  let skeleton="mdl_skeleton_magic|5a2d04bc5005b4620040d931526e0a740843927c7f71afaf8a602c35508a663d";
  let weapon="mdl_magic_fireball|539e85c4e722a0e8f0a1b66f723a8d555d497ad02a20c2dd0a5ed302261d3ab6";
  let model=&db.models[skeleton];assert_eq!(model.nodes.len(),4);
  let live=model.nodes.iter().map(|n|{
   let p=["X","Y","Z"].map(|k|n.attributes[k].parse::<f32>().unwrap());
   (n.name.clone(),p)
  }).collect::<BTreeMap<_,_>>();
  let segments=source_projectile_live_segments("FireballStart","455","fireball_start",[500.,0.,0.],&[skeleton,weapon],&live).unwrap();
  assert_eq!(segments.len(),1);
  assert!((segments[0].a[0]+100.).abs()<0.001);
  assert!((segments[0].b[0]+200.).abs()<0.001);
  assert!((segments[0].a[1]-152.).abs()<0.001);
  assert!((segments[0].b[1]-152.).abs()<0.001);
  assert_eq!(segments[0].radius,0.);
  let key="fireball_start|70e13d8fccc8bd5a52a7d9b83e34b9a69462148317e11a01b173c7d35a639216";
  assert_eq!(db.clips[key].frames.len(),16);
  assert!(projectile_frame_world(key,0,&["x","x","y","z"],[0.;3],1.).is_none());
 }
 #[test]fn controller_sample_uses_original_consumption_and_rejects_bad_order(){
  use crate::original_absolute_pose::Node;
  let db=source_projectile_geometry();
  let skeleton="mdl_skeleton_magic|5a2d04bc5005b4620040d931526e0a740843927c7f71afaf8a602c35508a663d";
  let order=projectile_single_node_order(&[skeleton]).unwrap();
  assert_eq!(order,db.models[skeleton].nodes.iter().map(|n|n.name.as_str()).collect::<Vec<_>>());
  assert!(projectile_single_node_order(&[]).is_none());
  assert!(projectile_single_node_order(&[skeleton,skeleton]).is_none());
  assert!(projectile_single_node_order(&["unknown-model"]).is_none());
  let key="fireball_start|70e13d8fccc8bd5a52a7d9b83e34b9a69462148317e11a01b173c7d35a639216";
  let sample=source_projectile_frame(key,0).unwrap().into_iter().map(Vec3::from_array).collect::<Vec<_>>();
  let mut nodes=vec![Node{current:Vec3::ZERO,previous:Vec3::ZERO,flag_a9:false,applied:false};order.len()];
  nodes[0].flag_a9=true;
  let old=nodes.clone();let mut offset=Vec3::ZERO;
  let mut bad=order.clone();bad[1]=bad[0];
  assert!(projectile_controller_world(&[skeleton],&bad,&mut nodes,&sample,true,&mut offset,Vec3::X,2).is_none());
  assert_eq!(nodes,old);assert_eq!(offset,Vec3::ZERO);
  // A permutation has the same members and length, but would apply
  // native animation samples to the wrong nodes. Reject transactionally.
  let mut permuted=order.clone();permuted.swap(0,1);
  assert!(projectile_controller_world(&[skeleton],&permuted,&mut nodes,&sample,true,&mut offset,Vec3::X,2).is_none());
  assert_eq!(nodes,old);assert_eq!(offset,Vec3::ZERO);
  let live=projectile_controller_world(&[skeleton],&order,&mut nodes,&sample,true,&mut offset,Vec3::X,2).unwrap();
  assert_eq!(offset,Vec3::X*0.5);assert_eq!(nodes[0],old[0]);
  for i in 1..order.len(){
   assert_eq!(nodes[i].current,sample[i]+offset);
   assert_eq!(live[order[i]],nodes[i].current.to_array());
   assert!(nodes[i].applied);
  }
 }
 #[test]fn source_create_player_matches_reported_frame_and_exact_magic_identity(){
  let (index,action)=source_projectile_create_action("FireballPlayer",2).unwrap();
  assert_eq!(index,0);assert_eq!(action.attributes.get("Name").map(String::as_str),Some("Fireball"));
  assert_eq!(source_magic_create_action("FireBall","FireballPlayer",2,"FireballStart","455"),Some(0));
  assert_eq!(source_magic_create_action("EnergyBall","FireballPlayer",2,"FireballStart","455"),Some(0));
  assert!(source_magic_create_action("FireBall","FireballPlayer",1,"FireballStart","455").is_none());
  assert!(source_magic_create_action("FireBall","FireballPlayer",2,"FireballStart","456").is_none());
  assert!(source_projectile_create_action("RangedShurikenPlayer",4).is_none());
  assert_eq!(source_projectile_create_action("RangedShurikenPlayer",5).unwrap().0,0);
  let (_,action)=source_projectile_create_action("WaterWavePlayer",18).unwrap();
  assert_eq!(action.attributes.get("StartAnimation").map(String::as_str),Some("WaterWaveStart"));
  assert_eq!(source_magic_create_action("WaterWave","WaterWavePlayer",18,"WaterWaveMiddle","623"),Some(0));
 }
 #[test]fn source_create_player_preserves_copy_parent_slots(){
  let db=source_projectile_geometry();
  let action=&db.creators["RangedShurikenPlayer"][0];
  assert_eq!(action.attributes.get("Frame").map(String::as_str),Some("5"));
  assert_eq!(action.items[0].get("Name").map(String::as_str),Some("SkeletonMissile"));
  assert_eq!(action.items[1].get("CopyParentType").map(String::as_str),Some("Ranged"));
  assert_eq!(action.items[1].get("Type").map(String::as_str),Some("Weapon"));
  let mut called=false;
  let _=source_projectile_child_models("RangedShurikenPlayer",0,|slot|{
   called=true;assert_eq!(slot,"Ranged");None
  });
  assert!(source_projectile_child_models("RangedShurikenPlayer",999,|_|None).is_none());
  // A missing parent item must never fall back to another weapon.
  assert!(source_projectile_child_models("RangedShurikenPlayer",0,|_|None).is_none());
  let _=called;
 }
 #[test]fn projectile_native_interval_selects_original_three_working_frames(){
  let input=ProjectileIntervalInput::resolve(-1,4,1,6,3,2).unwrap();
  assert_eq!(input,ProjectileIntervalInput{frames:[1,2,3],limit144:3,capacity:9});
  assert_eq!(ProjectileIntervalInput::resolve(4,-1,1,6,3,2),Some(input));
  assert_eq!(ProjectileIntervalInput::resolve(0,4,1,6,3,0).unwrap().frames,[0,4,5]);
  let working=(0..6).map(|i|vec![Vec3::splat(i as f32)]).collect::<Vec<_>>();
  assert_eq!(input.select(&working).unwrap().map(|f|f[0]),[Vec3::ONE,Vec3::splat(2.),Vec3::splat(3.)]);
  assert!(ProjectileIntervalInput::resolve(0,5,1,6,3,2).is_none());
  assert!(ProjectileIntervalInput::resolve(-2,1,0,6,3,2).is_none());
  assert!(ProjectileIntervalInput::resolve(0,1,0,6,0,2).is_none());
  assert!(ProjectileIntervalInput::resolve(0,1,0,6,i32::MAX,1).is_none());
  let mut ragged=working.clone();ragged[2].clear();
  assert!(input.select(&ragged).is_none());
 }
 #[test]fn projectile_native_interpolator_uses_midpoints_and_node_major_rows(){
  let input=ProjectileIntervalInput::resolve(0,1,0,3,2,1).unwrap();
  let frames=vec![vec![Vec3::ZERO,Vec3::new(0.,2.,4.)],
   vec![Vec3::splat(8.),Vec3::new(8.,10.,12.)],
   vec![Vec3::ZERO,Vec3::new(16.,18.,20.)]];
  let rows=input.produce(&frames).unwrap();
  assert_eq!(rows.len(),2);
  assert_eq!(rows[0],vec![Vec3::splat(5.5),Vec3::splat(6.),
   Vec3::splat(5.5),Vec3::splat(4.)]);
  assert_eq!(rows[1],vec![Vec3::new(6.,8.,10.),Vec3::new(8.,10.,12.),
   Vec3::new(10.,12.,14.),Vec3::new(12.,14.,16.)]);
  let cursor=ProjectileSampleCursor{index140:1,limit144:input.limit144,complete33:false};
  assert_eq!(cursor.select(&rows).unwrap(),vec![rows[0][1],rows[1][1]]);
  let one=ProjectileIntervalInput::resolve(0,1,0,3,1,0).unwrap();
  assert_eq!(one.produce(&frames).unwrap()[0],vec![Vec3::splat(4.)]);
  let mut invalid=frames.clone();invalid[2][0].x=f32::NAN;
  assert!(input.produce(&invalid).is_none());
  invalid[2].clear();assert!(input.produce(&invalid).is_none());
  assert!(ProjectileIntervalInput{capacity:3,..input}.produce(&frames).is_none());
 }
 #[test]fn projectile_native_cursor_preserves_integer_stride_and_completion(){
  let c=|i,l|ProjectileSampleCursor{index140:i,limit144:l,complete33:false};
  assert_eq!(c(0,1).after_consume(5,2),Some(ProjectileSampleCursor{index140:1,limit144:1,complete33:true}));
  assert_eq!(c(0,5).after_consume(9,2),Some(c(2,5)));
  assert_eq!(c(2,5).after_consume(4,2),Some(c(3,5)));
  assert_eq!(c(3,5).after_consume(4,2),Some(c(4,5)));
  assert_eq!(c(1,2).after_consume(4,3),Some(c(1,2)));
  assert_eq!(c(2,2).after_consume(4,1),Some(ProjectileSampleCursor{index140:3,limit144:2,complete33:true}));
  assert!(c(4,5).after_consume(4,2).is_none());
  assert!(c(0,5).after_consume(0,2).is_none());
  assert!(c(0,5).after_consume(4,0).is_none());
 }
 #[test]fn projectile_native_cursor_reads_node_major_sample_column(){
  let rows=vec![vec![Vec3::X,Vec3::Y],vec![Vec3::Z,Vec3::ONE]];
  let c=ProjectileSampleCursor{index140:1,limit144:2,complete33:false};
  assert_eq!(c.select(&rows),Some(vec![Vec3::Y,Vec3::ONE]));
  assert!(c.select(&[rows[0].clone(),vec![Vec3::ZERO]]).is_none());
  assert!(c.select(&[vec![Vec3::ZERO,Vec3::splat(f32::NAN)]]).is_none());
  assert!(ProjectileSampleCursor{index140:2,..c}.select(&rows).is_none());
 }
 #[test]fn projectile_native_working_buffer_matches_original_seed_and_mirror(){
  let key="fireball_start|70e13d8fccc8bd5a52a7d9b83e34b9a69462148317e11a01b173c7d35a639216";
  let raw=|i|source_projectile_frame(key,i).unwrap().into_iter().map(Vec3::from_array).collect::<Vec<_>>();
  let a=raw(3);let b=raw(1);
  let plain=source_projectile_working_frames(key,1,3,true,false).unwrap();
  assert_eq!(plain,vec![a.clone(),a.clone(),b,raw(2),a]);
  let mirrored=source_projectile_working_frames(key,1,3,true,true).unwrap();
  assert_eq!(&mirrored[..2],&plain[..2]);
  for (m,p) in mirrored[2..].iter().zip(&plain[2..]){
   for (x,y) in m.iter().zip(p){
    assert_eq!(x.x.to_bits(),y.x.to_bits()^0x80000000);
    assert_eq!(x.y.to_bits(),y.y.to_bits());assert_eq!(x.z.to_bits(),y.z.to_bits());
   }
  }
  let end=raw(15);
  assert_eq!(source_projectile_working_frames(key,15,15,true,false).unwrap(),vec![end.clone(),end.clone(),end]);
  let no_seed=source_projectile_working_frames(key,1,1,false,true).unwrap();
  assert_eq!(no_seed.len(),1);
  for (p,q) in no_seed[0].iter().zip(raw(1)){
   assert_eq!(p.x.to_bits(),q.x.to_bits()^0x80000000);
   assert_eq!(p.y.to_bits(),q.y.to_bits());assert_eq!(p.z.to_bits(),q.z.to_bits());
  }
  assert!(source_projectile_working_frames(key,3,1,true,false).is_none());
  assert!(source_projectile_working_frames(key,0,16,false,false).is_none());
  assert!(source_projectile_working_frames("fireball_start",0,0,false,false).is_none());
 }
 #[test]fn child_raw_frames_keep_their_own_node_count(){
  for (key,clip) in &source_projectile_geometry().clips{
   for (index,frame) in clip.frames.iter().enumerate(){
    assert_eq!(source_projectile_frame(key,index).unwrap().len(),frame[1]);
   }
   assert!(source_projectile_frame(key,clip.frames.len()).is_none());
  }
 }
}
/// The decoded producer must supply a fresh frame of actual world-space
/// edges and impulse. The existing approximate shape() is NEVER used here.
#[derive(Clone,Debug)]
pub(crate) enum HomeShotIdentity{
 Magic{child:String,attack_id:String,raw_impulse:[f32;3]},
 Ranged{item:String},
}
#[derive(Clone,Debug)]
pub(crate) struct HomeShotFrame{
 pub age:u32,pub world_x:f32,pub identity:HomeShotIdentity,
 pub segments:Vec<crate::original_training_contact::Segment>,
 pub impulse:[f32;3],pub damping_nodes:Vec<usize>,
}
#[derive(Clone,Debug)]
pub(crate) struct HomeShotContact{
 pub gate:crate::original_training_contact::ContactObjectGate<u8>,
 pub pending:Option<HomeShotFrame>,
}
/// One interval of the original child controller. All flags, ranges,
/// offsets and cursor fields must come from the resolved CreatePlayer
/// controller, never from the sprite's age, speed or approximate shape.
#[derive(Clone,Debug)]
pub(crate) struct HomeNativeProjectileSetup{
 pub identity:HomeShotIdentity,
 pub move_name:String,pub attack_id:String,pub clip_key:String,
 pub range:[usize;2],pub flag18:bool,pub mirror:bool,
 pub input:ProjectileIntervalInput,pub cursor:ProjectileSampleCursor,
 pub nodes:Vec<crate::original_absolute_pose::Node>,
 pub model_flag3c:bool,pub accumulated:Vec3,pub offset100:Vec3,pub offset108:Vec3,
 pub multiplier:i32,pub divisor:i32,pub special_offset_active:bool,
 pub impulse:[f32;3],pub damping_nodes:Vec<usize>,pub suppress_same:bool,
}
#[derive(Clone,Debug)]
pub(crate) struct HomeNativeProjectileInterval{
 setup:HomeNativeProjectileSetup,model_keys:Vec<&'static str>,
 order:Vec<&'static str>,rows:Vec<Vec<Vec3>>,raw_impulse:[f32;3],clip:&'static str,
}
impl HomeNativeProjectileInterval{
 fn prepare(setup:HomeNativeProjectileSetup,model_keys:Vec<&'static str>)->Option<Self>{
  let db=source_projectile_geometry();
  let attack=db.attacks.get(&format!("{}|{}",setup.move_name,setup.attack_id))?;
  if setup.clip_key.split_once('|')?.0!=attack.clip.as_str()||
   setup.special_offset_active||setup.cursor.complete33||
   setup.cursor.limit144!=setup.input.limit144||setup.divisor<=0||
   setup.multiplier<=0||!setup.accumulated.is_finite()||
   !setup.offset100.is_finite()||!setup.offset108.is_finite()||
   !setup.impulse.iter().all(|v|v.is_finite()){return None;}
  if let HomeShotIdentity::Magic{child,attack_id,raw_impulse}=&setup.identity{
   if child!=&setup.move_name||attack_id!=&setup.attack_id||*raw_impulse!=attack.impulse{return None;}
  }
  let order=projectile_single_node_order(&model_keys)?;
  if setup.nodes.len()!=order.len()||
   setup.nodes.iter().any(|n|!n.current.is_finite()||!n.previous.is_finite()){return None;}
  let working=source_projectile_working_frames(&setup.clip_key,setup.range[0],setup.range[1],setup.flag18,setup.mirror)?;
  if working.iter().any(|frame|frame.len()!=order.len()){return None;}
  let rows=setup.input.produce(&working)?;
  setup.cursor.select(&rows)?;
  setup.cursor.after_consume(rows.first()?.len(),setup.divisor)?;
  Some(Self{setup,model_keys,order,rows,raw_impulse:attack.impulse,clip:attack.clip.as_str()})
 }
 /// Preserve the last consumed pose and cursor for the native dispatcher.
 pub(crate) fn state(&self)->&HomeNativeProjectileSetup{&self.setup}
}
/// Pending original child-entry working list. It belongs to the individual
/// shot, not the parent animation, and is not an active contact interval.
/// The two named differences are retained separately until the original
/// downstream delta consumer is recovered.
#[derive(Clone,Debug)]
pub(crate) struct HomeNamedProjectileEntry{
 pub(crate) frames:Vec<Vec<Vec3>>,
 pub(crate) seed:crate::original_transition_xml::ChildEntry,
 pub(crate) flag18:bool,
}
impl Shot{
 /// Read the four independently matched physical channels of the staged
 /// entry only. The 65 macro channels are deliberately not exposed as
 /// named geometry while their original serialization remains unresolved.
 pub(crate) fn wind_entry_physical_xyz(&self,working_index:usize)->Option<[Vec3;4]>{
  let entry=self.home_named_projectile_entry.as_ref()?;
  let row=entry.frames.get(working_index)?;
  if row.len()!=69||entry.seed.node!=1{return None;}
  let physical:[Vec3;4]=row.get(..4)?.try_into().ok()?;
  physical.iter().all(|p|p.is_finite()).then_some(physical)
 }
 /// Dispatch the original wind-kunai CreatePlayer action to this child.
 /// The caller must pass the controller's actual authored frame, resolved
 /// working range and XYZ state, never derive them from the shot's age.
 pub(crate) fn dispatch_wind_create_player(&mut self,creator:&str,authored_frame:i32,
  parent_ranged:&str,range:[usize;2],flag18:bool,mirror:bool,
  parent_animation:Vec3,position38:Vec3,position40:Vec3)->bool{
  if !matches!(creator,"RangedKunaiPlayer"|"ShopRangedTryOnKunaiPlayer")||
   parent_ranged!="RANGED_KUNAI_OF_WIND"||self.ranged_id!=parent_ranged{return false;}
  let Some((_,action))=source_projectile_create_action(creator,authored_frame)else{return false;};
  if action.items.len()!=2{return false;}
  let skeleton=&action.items[0];let weapon=&action.items[1];
  if skeleton.len()!=2||skeleton.get("Type").map(String::as_str)!=Some("Skeleton")||
   skeleton.get("Name").map(String::as_str)!=Some("SkeletonMissile")||
   weapon.len()!=2||weapon.get("Type").map(String::as_str)!=Some("Weapon")||
   weapon.get("CopyParentType").map(String::as_str)!=Some("Ranged"){return false;}
  // CreatePlayer explicitly specifies the destination slot. Resolve
  // the source item and its unique model independently of that slot:
  // a generic Type equality must not stand in for CopyParentType.
  if !wind_create_model_identities(){return false;}
  self.stage_wind_native_birth(range,flag18,mirror,parent_animation,position38,position40)
 }
 /// Construct the named Birth working list from the verified original clip.
 /// The controller supplies range, flags and all three native XYZ positions;
 /// neither the sprite position nor the uncertain strip order is consulted.
 pub(crate) fn stage_wind_native_birth(&mut self,range:[usize;2],flag18:bool,mirror:bool,
  parent_animation:Vec3,position38:Vec3,position40:Vec3)->bool{
  const KEY:&str="kunai_of_wind_start|8c966ae4a363569419432f21fac0faad9388de4f99330961958d2f2614b3aa0c";
  let Some(frames)=source_projectile_working_frames(KEY,range[0],range[1],flag18,mirror)
   else{return false;};
  self.stage_wind_named_entry(frames,flag18,parent_animation,position38,position40)
 }
 /// Stage a wind-kunai Birth entry from the actual controller working list.
 /// Physical channels 0..4 and Ranged-Node2_1 at index 1 are independently
 /// matched in the flight audit. Translation is uniform across all 69
 /// channels, so the unresolved strip order is NOT used for deformation.
 /// Parent Animation and +0x38/+0x40 must be supplied in native XYZ space;
 /// the approximate Shot x/y fields must never stand in for these values.
 pub(crate) fn stage_wind_named_entry(&mut self,mut frames:Vec<Vec<Vec3>>,
  flag18:bool,parent_animation:Vec3,position38:Vec3,position40:Vec3)->bool{
  if self.magic||self.ranged_id!="RANGED_KUNAI_OF_WIND"||self.ttl==0||
   self.home_named_projectile_entry.is_some()||self.age!=0||
   !matches!(self.facing,-1.0|1.0){return false;}
  let Some(names)=crate::original_transition_xml::model_rig("mdl_ranged_kunai_of_wind")else{return false;};
  let Some(row)=crate::original_transition_xml::direct_row("RangedKunaiOfWindWeapon","kunai_of_wind_start")
   .and_then(crate::original_transition_xml::row)else{return false;};
  if names.len()!=69||row.shift_node_in(names)!=Some(1){return false;}
  let Some(seed)=crate::original_transition_xml::prepare_child_named_entry(
   row,names,&mut frames,flag18,self.facing as i32,parent_animation,position38,position40)
   else{return false;};
  self.home_named_projectile_entry=Some(HomeNamedProjectileEntry{frames,seed,flag18});true
 }
 /// Attach a source-resolved interval to the newly created child.
 /// The original CreatePlayer scheduler must supply the actual action
 /// index and controller state. Unresolved actions stay disabled.
 pub(crate) fn install_home_native_interval(&mut self,creator:&str,authored_frame:i32,
  mut parent_item:impl FnMut(&str)->Option<String>,setup:HomeNativeProjectileSetup)->bool{
  if self.owner!=0||self.ttl==0||
   self.home_native_interval.as_ref().is_some_and(|s|!s.setup.cursor.complete33)||
   !self.home_identity_matches(&setup.identity){return false;}
  let Some((action_index,action))=source_projectile_create_action(creator,authored_frame)else{return false;};
  let source_slot=match &setup.identity{
   HomeShotIdentity::Magic{child,attack_id,..}=>{
    if source_magic_create_action(&self.subtype,creator,authored_frame,child,attack_id)!=Some(action_index){return false;}
    "Magic"
   },
   HomeShotIdentity::Ranged{..}=>"Ranged",
  };
  if action.items.iter().filter(|item|
   item.get("CopyParentType").map(String::as_str)==Some(source_slot)&&
   item.get("Type").map(String::as_str)==Some("Weapon")).count()!=1{return false;}
  let Some(equipped)=parent_item(source_slot)else{return false;};
  if let HomeShotIdentity::Ranged{item}=&setup.identity{
   if &equipped!=item{return false;}
  }
  let Some(items)=source_projectile_child_models(creator,action_index,|slot|{
   if slot==source_slot{Some(equipped.clone())}else{parent_item(slot)}
  })else{return false;};
  let keys=items.into_iter().map(|(_,key)|key).collect();
  let Some(interval)=HomeNativeProjectileInterval::prepare(setup,keys)else{return false;};
  self.home_native_interval=Some(interval);true
 }
 /// Consume only after actual shot movement and before bag contact.
 /// Completed intervals retain state but are not restarted or extrapolated.
 /// The native event dispatcher must install the next interval explicitly.
 fn advance_home_native_interval(&mut self){
  if self.delay>0||self.ttl==0{return;}
  let Some(mut interval)=self.home_native_interval.take()else{return;};
  if interval.setup.cursor.complete33{self.home_native_interval=Some(interval);return;}
  let cfg=&mut interval.setup;
  let ok=self.bind_home_native_buffer(cfg.identity.clone(),&cfg.move_name,&cfg.attack_id,
   interval.clip,interval.raw_impulse,&interval.model_keys,&interval.order,&mut cfg.nodes,
   &interval.rows,&mut cfg.cursor,cfg.model_flag3c,&mut cfg.accumulated,
   &mut cfg.offset100,cfg.offset108,cfg.multiplier,cfg.divisor,cfg.special_offset_active,
   cfg.impulse,cfg.damping_nodes.clone(),cfg.suppress_same);
  if ok{self.home_native_interval=Some(interval);}
  else if let Some(contact)=self.home_contact.as_mut(){contact.pending=None;}
 }
 /// Consume the native child animation sample and bind its actual contact
 /// edges to this shot after movement, before collect_home_bag_shots.
 /// This entry point does NOT select a clip, advance its clock or infer
 /// an attack interval: only the verified original producer may call it.
 #[allow(clippy::too_many_arguments)]
 pub(crate) fn bind_home_native_sample(&mut self,identity:HomeShotIdentity,
  move_name:&str,attack_id:&str,clip:&str,raw_impulse:[f32;3],
  model_keys:&[&str],order:&[&str],
  nodes:&mut [crate::original_absolute_pose::Node],sample:&[Vec3],
  model_flag3c:bool,accumulated:&mut Vec3,offset100:Vec3,multiplier:i32,
  impulse:[f32;3],damping_nodes:Vec<usize>,suppress_same:bool)->bool{
  if self.owner!=0||self.delay>0||self.ttl==0{return false;}
  if let HomeShotIdentity::Magic{child,attack_id:id,raw_impulse:raw}=&identity{
   if child!=move_name||id!=attack_id||*raw!=raw_impulse{return false;}
  }
  let mut next=nodes.to_vec();let mut offset=*accumulated;
  let Some(live)=projectile_controller_world(model_keys,order,&mut next,sample,
   model_flag3c,&mut offset,offset100,multiplier)else{return false;};
  let Some(segments)=source_projectile_live_segments(move_name,attack_id,clip,
   raw_impulse,model_keys,&live)else{return false;};
  if !self.bind_home_contact(HomeShotFrame{age:self.age,world_x:self.x,identity,
   segments,impulse,damping_nodes},suppress_same){return false;}
  nodes.copy_from_slice(&next);*accumulated=offset;true
 }
 /// Advance one verified native interpolated sample and contact frame
 /// transactionally. The caller must provide actual model list order,
 /// controller +0x144, +0x100/+0x108, divisor and resolved interval.
 /// The nonzero 0x33f096c branch (0x348092c) is not decoded here.
 #[allow(clippy::too_many_arguments)]
 pub(crate) fn bind_home_native_buffer(&mut self,identity:HomeShotIdentity,
  move_name:&str,attack_id:&str,clip:&str,raw_impulse:[f32;3],
  model_keys:&[&str],order:&[&str],nodes:&mut [crate::original_absolute_pose::Node],
  rows:&[Vec<Vec3>],cursor:&mut ProjectileSampleCursor,model_flag3c:bool,
  accumulated:&mut Vec3,offset100:&mut Vec3,offset108:Vec3,multiplier:i32,
  divisor:i32,special_offset_active:bool,impulse:[f32;3],
  damping_nodes:Vec<usize>,suppress_same:bool)->bool{
  if special_offset_active||rows.len()!=order.len(){return false;}
  let Some(sample)=cursor.select(rows)else{return false;};
  let Some(next)=cursor.after_consume(rows[0].len(),divisor)else{return false;};
  let Some(offset)=crate::original_absolute_pose::next_offset(*offset100,offset108,multiplier)
   else{return false;};
  if !offset.is_finite(){return false;}
  if !self.bind_home_native_sample(identity,move_name,attack_id,clip,raw_impulse,
   model_keys,order,nodes,&sample,model_flag3c,accumulated,*offset100,multiplier,
   impulse,damping_nodes,suppress_same){return false;}
  *cursor=next;*offset100=offset;true
 }
 fn home_identity_matches(&self,identity:&HomeShotIdentity)->bool{
  match identity{
   HomeShotIdentity::Magic{child,attack_id,raw_impulse}=>self.magic&&
    crate::magic_casts::attack(&self.subtype).is_some_and(|r|
     crate::original_training_contact::magic_identity_matches(
      (&r.child,&r.attack_id,r.impulse),(child,attack_id,*raw_impulse))),
   HomeShotIdentity::Ranged{item}=>!self.magic&&!item.is_empty()&&*item==self.ranged_id,
  }
 }
 /// Attach a source-resolved frame to this specific shot; the native
 /// object's suppression flag is provided by its producer on creation.
 pub(crate) fn bind_home_contact(&mut self,frame:HomeShotFrame,suppress_same:bool)->bool{
  if self.owner!=0||!self.home_identity_matches(&frame.identity)||frame.age!=self.age||!frame.world_x.is_finite()||
   frame.segments.is_empty()||!frame.impulse.iter().all(|v|v.is_finite()){return false;}
  let contact=self.home_contact.get_or_insert_with(||HomeShotContact{
   gate:crate::original_training_contact::ContactObjectGate::new(suppress_same),pending:None});
  contact.gate.suppress_same=suppress_same;
  contact.pending=Some(frame);true
 }
}
/// The same active windows and pulse spacing as an ordinary cast.
fn home_magic_pulse(s:&Shot)->Option<u32>{
 if !s.magic{return shot_hit_cycle(s);}
 if s.style=="mine"&&s.age<44{return None;}
 if crate::combat_fidelity::stage(&s.subtype,s.age).is_some_and(|(p,age)|
  age<p.active_from||age>=p.active_until){return None;}
 shot_hit_cycle(s)
}
/// Sweep a RazerFight projectile against the bag's current collidable links.
fn sweep_home_projectile(s:&Shot,bag:&mut crate::original_training_bag::Bag)->Option<Vec2>{
 use crate::combat_ccd::{Segment,sweep};
 use crate::original_training_contact as tr;
 let start=shape(s,s.previous_x);
 let end=shape(s,s.x);
 let segment=tr::Segment{a:start.a.to_array(),b:start.b.to_array(),radius:start.radius};
 let impulse=if s.magic{
  crate::magic_casts::attack(&s.subtype)
   .map(|r|crate::original_edge_contact::impulse(r.impulse,s.facing,Vec3::ONE).to_array())
   .unwrap_or([s.speed,0.,0.])
 }else{[s.speed,0.,0.]};
 let hit=bag.contact_special(&[segment],impulse,&[],|_,target|{
  let target=Segment{a:Vec2::from_array(target.a),b:Vec2::from_array(target.b),radius:target.radius};
  let Some(contact)=sweep(start,end,target,target)else{return tr::PairResult::Miss;};
  let edge=target.b-target.a;
  let length_squared=edge.length_squared();
  let point=if length_squared>0.{
   target.a+edge*((contact.point-target.a).dot(edge)/length_squared).clamp(0.,1.)
  }else{target.a};
  tr::PairResult::Hit{first:contact.point.to_array(),second:point.to_array()}
 });
 hit.ok().flatten().map(|hit|Vec2::from_array(hit.contact))
}
/// Consume contact samples only at the projectile position they describe.
fn collect_home_bag_shots(f:&mut Fight){
 let Some(bag)=f.home_bag.as_mut()else{return;};
 let now=f.physics_ticks;let mut detached=Vec::new();let mut tails=Vec::new();
 let vfx=&mut f.vfx;
 let audio=&mut f.audio;
 f.shots.retain_mut(|s|{
  if s.owner!=0||s.delay>0||s.ttl==0{
   if let Some(contact)=s.home_contact.as_mut(){contact.pending=None;}
   return true;
  }
  let mut cycle=s.age;
  let contact_point=if let Some(contact)=s.home_contact.as_mut(){
   let Some(frame)=contact.pending.take()else{return true;};
   if frame.age!=s.age||frame.world_x!=s.x||s.last_pulse==Some(frame.age){return true;}
   // Home resets all shots on target change, so 0 names the current bag.
   let hit=match &frame.identity{
    HomeShotIdentity::Magic{child,attack_id,raw_impulse}=>crate::combat::training_bag_magic(
     bag,&mut contact.gate,Some(0),&s.subtype,child,attack_id,*raw_impulse,&frame.segments,frame.impulse,&frame.damping_nodes),
    HomeShotIdentity::Ranged{..}=>crate::combat::training_bag_special(
     bag,&mut contact.gate,Some(0),&frame.segments,frame.impulse,&frame.damping_nodes),
   };
   hit.ok().flatten().map(|hit|Vec2::from_array(hit.contact))
  }else if s.home_training_projectile&&s.home_native_interval.is_none(){
   let Some(pulse)=home_magic_pulse(s)else{return true;};
   cycle=pulse;
   sweep_home_projectile(s,bag)
  }else{None};
  let Some(contact_point)=contact_point else{return true;};
  s.last_pulse=Some(cycle);
  audio.shot_hit(s.magic,&s.subtype,&s.ranged_id,false,false);
  if s.interval!=0{return true;}
  if s.home_training_projectile&&s.magic{
   vfx.impact(now,contact_point,false,false,Some(&s.subtype),false,s.facing);
  }
  let point=Vec2::new(s.x,s.y.unwrap_or_else(||crate::vfx::shot_y(&s.style)));
  release_visual(s,now,point,&mut detached,&mut tails);
  false
 });
 f.vfx.append_detached(detached);f.vfx.append_magic_tails(tails);
}
/// Stage a training projectile on the shared shot clock and spend resources once.
fn begin_home_bag_attack(f:&mut Fight,ranged:bool,cast:bool,target:f32){
 let actor=&mut f.actors[0];
 actor.cooldown=actor.cooldown.saturating_sub(1);
 let supports_magic=can_cast(actor);
 if actor.hp>0.&&supports_magic{actor.charge=(actor.charge+1).min(360);}
 if actor.cooldown>0||actor.hp<=0.||actor.dummy||actor.status.stun>0||
  actor.motion.ragdoll.is_some()||crate::physics::recovering(actor)||!actor.anim.action.free(){return;}
 let magic=cast&&supports_magic&&actor.charge>=360;
 if !magic&&!(ranged&&actor.ranged&&actor.ammo>0){return;}
 let mut projectile=shot(0,actor,target,magic,None);
 projectile.home_training_projectile=true;
 if magic{
  actor.charge=0;
  crate::damage::clear_charge_fraction(actor);
  actor.status.extra.cast_subtype=projectile.subtype.clone();
 }else{actor.ammo-=1;}
 actor.cooldown=60;
 actor.anim.set(if magic{Move::Cast}else{Move::Ranged});
 actor.anim.connected=true;
 f.shots.push(projectile);
}
/// Advance only player projectiles in the bag simulation.
pub(crate) fn tick_home_bag(f:&mut Fight,c:&mut Controls,lib:&crate::assets::Library){
 c.discard_blocked_host_commands();
 let ranged=std::mem::take(&mut c.ranged);
 let cast=std::mem::take(&mut c.magic);
 let Some(bag)=f.home_bag.as_ref()else{return;};
 let target=bag.live_pivot()[0];
 // No projectile from the inactive actor can enter the bag simulation.
 f.shots.retain(|s|s.owner==0);
 f.vfx.prune(f.physics_ticks);
 begin_home_bag_attack(f,ranged,cast,target);
 advance_shots_inner(f,lib,true);
 for shot in &mut f.shots{shot.advance_home_native_interval();}
 collect_home_bag_shots(f);
 finish_shot_tick(f,Some(target));
}
#[cfg(test)]
mod home_bag_shot_clock_tests{
 use super::*;
 #[test]fn actual_shot_frame_reaches_bag_and_expires_on_contact(){
  use crate::assets::{ClipDb,Library};
  use crate::original_training_contact::Segment;
  let db:ClipDb=serde_json::from_str(include_str!("../assets/fight/clips.json")).unwrap();
  let lib=Library{db,pages:vec![],bg:Handle::default(),front:Handle::default()};
  let mut f=Fight::default();
  f.home_bag=crate::original_training_bag::Bag::new_live(100.,[-900.,900.],0.4,0.2,2);
  let b=f.home_bag.as_ref().unwrap();
  let links=crate::original_training_physics::source_links(b.skeleton()).unwrap();
  let target=b.targets.as_ref().unwrap().iter().find(|t|{
   let [i,j]=links[t.link_index].endpoints;
   !b.nodes[i].flag_a5&&!b.nodes[j].flag_a5
  }).unwrap();
  let [i,j]=links[target.link_index].endpoints;
  let a=b.body.current[i];let z=b.body.current[j];
  // Fixture only: a non-degenerate segment over the actual target edge.
  // This is NOT a claimed original projectile geometry.
  let segment=Segment{a:[a[0],a[1]],b:[z[0],z[1]],radius:1.};
  let before=b.body.current.clone();
  let hp=f.actors[1].hp;
  let mut s=shot(0,&f.actors[0],100.,false,None);
  s.ranged_id="test-fixture".into();s.delay=0;s.initial_delay=0;s.x=0.;s.previous_x=0.;
  let frame=HomeShotFrame{age:0,world_x:s.speed,identity:HomeShotIdentity::Ranged{item:s.ranged_id.clone()},
   segments:vec![segment],impulse:[5.,0.,0.],damping_nodes:vec![]};
  assert!(s.bind_home_contact(frame,true));
  f.shots.push(s);
  tick_home_bag(&mut f,&mut Controls::default(),&lib);
  assert!(f.shots.is_empty());
  assert_ne!(f.home_bag.as_ref().unwrap().body.current,before);
  assert_eq!(f.actors[1].hp,hp);
 }
 #[test]fn wind_named_entry_is_owned_by_the_exact_shot_and_rejects_bad_state(){
  let f=Fight::default();
  let mut s=shot(0,&f.actors[0],100.,false,None);
  s.ranged_id="RANGED_KUNAI_OF_WIND".into();s.facing=1.;s.age=0;
  let frames=vec![vec![Vec3::new(1.,2.,3.);69];4];
  let parent=Vec3::new(10.,20.,30.);
  assert!(!s.stage_wind_named_entry(frames.clone(),true,parent,Vec3::splat(f32::NAN),Vec3::Y));
  assert!(s.home_named_projectile_entry.is_none());
  assert!(!s.stage_wind_named_entry(vec![vec![Vec3::ONE;4];4],true,parent,Vec3::X,Vec3::Y));
  assert!(s.home_named_projectile_entry.is_none());
  let mut other=s.clone();other.ranged_id="RANGED_KUNAI".into();
  assert!(!other.stage_wind_named_entry(frames.clone(),true,parent,Vec3::X,Vec3::Y));
  assert!(s.stage_wind_named_entry(frames.clone(),true,parent,Vec3::X,Vec3::Y));
  let entry=s.home_named_projectile_entry.as_ref().unwrap();
  assert!(entry.flag18);assert_eq!(entry.seed.node,1);
  assert_eq!(entry.seed.delta38,Vec3::new(10.,2.,33.));
  assert_eq!(entry.seed.delta40,Vec3::new(11.,1.,33.));
  assert_eq!(entry.frames[..2],frames[..2]);
  assert_eq!(entry.frames[2][68],Vec3::new(11.,2.,33.));
  assert!(s.home_native_interval.is_none());
  assert!(!s.stage_wind_named_entry(frames,true,parent,Vec3::ZERO,Vec3::ZERO));
  assert_eq!(s.home_named_projectile_entry.as_ref().unwrap().seed.delta38,Vec3::new(10.,2.,33.));
  assert!(other.home_named_projectile_entry.is_none());
 }
 #[test]fn wind_create_player_dispatch_requires_source_frame_and_parent_item(){
  let f=Fight::default();
  let mut s=shot(0,&f.actors[0],100.,false,None);
  s.ranged_id="RANGED_KUNAI_OF_WIND".into();s.facing=1.;s.age=0;
  let parent=Vec3::new(10.,20.,30.);let p38=Vec3::X;let p40=Vec3::Y;
  assert!(wind_create_model_identities(),"wind source item candidates: {:?}; matching model keys: {:?}",source_projectile_geometry().wind_item_candidates,source_projectile_geometry().models.keys().filter(|key|key.starts_with("mdl_skeleton_missile|")||key.starts_with("mdl_ranged_kunai_of_wind|")).collect::<Vec<_>>());
  for creator in ["RangedKunaiPlayer","ShopRangedTryOnKunaiPlayer"]{
   let mut child=s.clone();
   assert!(!child.dispatch_wind_create_player(creator,3,"RANGED_KUNAI_OF_WIND",[5,6],true,false,parent,p38,p40));
   assert!(!child.dispatch_wind_create_player(creator,4,"RANGED_KUNAI",[5,6],true,false,parent,p38,p40));
   assert!(child.home_named_projectile_entry.is_none());
   assert!(child.dispatch_wind_create_player(creator,4,"RANGED_KUNAI_OF_WIND",[5,6],true,false,parent,p38,p40));
   assert_eq!(child.home_named_projectile_entry.as_ref().unwrap().seed.node,1);
   let entry=child.home_named_projectile_entry.as_ref().unwrap();
   for (i,row) in entry.frames.iter().enumerate(){
    let physical=child.wind_entry_physical_xyz(i).unwrap();
    assert_eq!(physical.as_slice(),&row[..4]);
    assert_eq!(physical[1],row[entry.seed.node]);
   }
   assert!(child.wind_entry_physical_xyz(entry.frames.len()).is_none());
   assert!(!child.dispatch_wind_create_player(creator,4,"RANGED_KUNAI_OF_WIND",[5,6],true,false,parent,p38,p40));
   assert!(child.home_native_interval.is_none());
  }
  assert!(!s.dispatch_wind_create_player("RangedShurikenPlayer",5,"RANGED_KUNAI_OF_WIND",[5,6],true,false,parent,p38,p40));
  assert!(s.home_named_projectile_entry.is_none());
 }
 #[test]fn wind_native_birth_loads_exact_xyz_source_working_list(){
  let f=Fight::default();
  let mut s=shot(0,&f.actors[0],100.,false,None);
  s.ranged_id="RANGED_KUNAI_OF_WIND".into();s.facing=1.;s.age=0;
  let key="kunai_of_wind_start|8c966ae4a363569419432f21fac0faad9388de4f99330961958d2f2614b3aa0c";
  let parent=Vec3::new(10.,20.,30.);
  let p38=Vec3::new(1.,2.,3.);let p40=Vec3::new(4.,5.,6.);
  assert!(!s.stage_wind_native_birth([6,5],true,false,parent,p38,p40));
  assert!(s.home_named_projectile_entry.is_none());
  for mirror in [false,true]{
   let raw=source_projectile_working_frames(key,5,6,true,mirror).unwrap();
   assert!(raw.iter().all(|r|r.len()==69));
   let mut expected=s.clone();let mut actual=s.clone();
   assert!(expected.stage_wind_named_entry(raw.clone(),true,parent,p38,p40));
   assert!(actual.stage_wind_native_birth([5,6],true,mirror,parent,p38,p40));
   let a=actual.home_named_projectile_entry.as_ref().unwrap();
   let b=expected.home_named_projectile_entry.as_ref().unwrap();
   assert_eq!(a.frames,b.frames);
   assert_eq!(a.frames[..2],raw[..2]);
   assert_eq!(a.seed.node,1);
   assert_eq!(a.seed.delta38,b.seed.delta38);
   assert_eq!(a.seed.delta40,b.seed.delta40);
   assert!(actual.home_native_interval.is_none());
  }
 }
 #[test]fn native_interval_prepares_verified_child_order_and_samples(){
  use crate::original_absolute_pose::Node;
  let skeleton="mdl_skeleton_magic|5a2d04bc5005b4620040d931526e0a740843927c7f71afaf8a602c35508a663d";
  let weapon="mdl_magic_fireball|539e85c4e722a0e8f0a1b66f723a8d555d497ad02a20c2dd0a5ed302261d3ab6";
  // Explicit controller fixture values, not recovered spawn defaults.
  let setup=HomeNativeProjectileSetup{
   identity:HomeShotIdentity::Magic{child:"FireballStart".into(),attack_id:"455".into(),raw_impulse:[500.,0.,0.]},
   move_name:"FireballStart".into(),attack_id:"455".into(),
   clip_key:"fireball_start|70e13d8fccc8bd5a52a7d9b83e34b9a69462148317e11a01b173c7d35a639216".into(),
   range:[0,2],flag18:false,mirror:false,
   input:ProjectileIntervalInput::resolve(0,1,0,3,2,0).unwrap(),
   cursor:ProjectileSampleCursor{index140:0,limit144:2,complete33:false},
   nodes:vec![Node{current:Vec3::ZERO,previous:Vec3::ZERO,flag_a9:false,applied:false};4],
   model_flag3c:true,accumulated:Vec3::ZERO,offset100:Vec3::ZERO,offset108:Vec3::ZERO,
   multiplier:1,divisor:1,special_offset_active:false,impulse:[500.,0.,0.],
   damping_nodes:vec![],suppress_same:true,
  };
  let keys=vec![skeleton,weapon];
  let interval=HomeNativeProjectileInterval::prepare(setup.clone(),keys.clone()).unwrap();
  assert_eq!(interval.order,projectile_single_node_order(&keys).unwrap());
  assert_eq!(interval.rows.len(),4);assert!(interval.rows.iter().all(|r|r.len()==2));
  assert_eq!(interval.state().cursor,setup.cursor);
  let mut unsupported=setup.clone();unsupported.special_offset_active=true;
  assert!(HomeNativeProjectileInterval::prepare(unsupported,keys.clone()).is_none());
  let mut wrong=setup.clone();wrong.nodes.pop();
  assert!(HomeNativeProjectileInterval::prepare(wrong,keys.clone()).is_none());
  let mut wrong=setup.clone();wrong.cursor.index140=2;
  assert!(HomeNativeProjectileInterval::prepare(wrong,keys.clone()).is_none());
  assert!(HomeNativeProjectileInterval::prepare(setup,vec![skeleton,skeleton]).is_none());
 }
 #[test]fn rival_bag_rival_clears_the_previous_combat_at_each_switch(){
  use crate::assets::{ClipDb,Library};
  use crate::original_training_tick::{HomeTarget,NativeTrainingRng};
  let mut db:ClipDb=serde_json::from_str(include_str!("../assets/fight/clips.json")).unwrap();
  crate::equipment::add_clips(&mut db);crate::ragdoll::add_clips(&mut db);
  let lib=Library{db,pages:vec![],bg:Handle::default(),front:Handle::default()};
  let content=crate::content::Content::load();
  let profile=crate::profile::Profile::default();
  let mut f=Fight::default();
  f.home_target=HomeTarget::Rival;
  f.home_equipment_rng=Some(NativeTrainingRng::new(1));
  let mut controls=Controls::default();
  crate::core::update_home_target(&mut f,&mut controls,&profile,&content,&lib);
  assert_eq!(f.home_target,HomeTarget::Rival);
  assert!(!f.actors[1].dummy);
  f.actors[0].x=42.;

  let id="PERK_ITEM_SPECIAL_TIME_BOMB_RANGED";
  let mut bomb=enchant::for_item("Fists",Some(id),true).into_iter().find(|e|e.id==id).unwrap();
  for (name,value) in [("Chance","1"),("ChanceFactor","100000"),("Aspect","1000")]{
   bomb.params.insert(name.into(),value.into());
  }
  let [attacker,victim]=&mut f.actors;
  attacker.enchants=vec![bomb];victim.enchants.clear();
  enchant::init_dojo_round(attacker,true);enchant::init_dojo_round(victim,true);
  attacker.hp=100.;victim.hp=100.;
  attacker.damage_stats=None;victim.damage_stats=None;
  let hit=ShotHit{visual_strike:false,source_animation:None,owner:0,damage:10.,rule:None,
   magic:false,style:"projectile".into(),subtype:String::new(),ranged_id:String::new(),point:Vec2::new(victim.x,124.),
   time:0.5,head:false,allow_critical:false,critical:false,blocked:false,direction:1.};
  apply_hit(attacker,victim,hit,&mut f.rng,&lib);
  assert!(victim.status.bomb>0);
  f.shots.push(shot(0,attacker,victim.x,false,None));
  victim.react(Move::Thrown,Some(("throw_forward_v","ThrowWait")));
  victim.motion.pair_alignment=Some(Default::default());
  controls.grab=true;controls.ranged=true;controls.magic=true;
  crate::core::update_home_target(&mut f,&mut controls,&profile,&content,&lib);
  assert_eq!(f.home_target,HomeTarget::Rival);
  assert_eq!(f.shots.len(),1);
  assert!(f.actors[1].status.bomb>0);
  assert_eq!(f.actors[1].anim.action,Move::Thrown);

  for (target,dummy) in [(HomeTarget::Bag,true),(HomeTarget::Rival,false)]{
   f.home_toggle_requested=true;
   crate::core::update_home_target(&mut f,&mut controls,&profile,&content,&lib);
   assert_eq!(f.home_target,target);
   assert!(!f.home_toggle_requested);
   assert!(f.home_player_active);
   assert_eq!(f.actors[0].x,42.);
   assert_eq!(f.actors[1].dummy,dummy);
   assert_eq!(f.home_bag.is_some(),dummy);
   assert!(f.shots.is_empty());
   assert!(f.actors.iter().all(|actor|actor.training_immortal&&actor.hp>0.&&
    actor.anim.action!=Move::Thrown&&actor.motion.pair_alignment.is_none()&&
    actor.status.bomb==0&&actor.status.poison==0&&actor.status.bleed==0));
   assert!(!controls.grab&&!controls.ranged&&!controls.magic);
   assert!(!f.ended);

   if target==HomeTarget::Bag{
    let [a,b]=&mut f.actors;
    a.status.poison=10;
    f.shots.push(shot(0,a,b.x,true,None));
   }
  }
 }
 #[test]fn detached_wave_retains_bag_dispatch_and_resets_contact_state(){
  let mut f=Fight::default();
  f.home_bag=crate::original_training_bag::Bag::new_live(100.,[-900.,900.],0.4,0.2,2);
  let b=f.home_bag.as_ref().unwrap();
  let links=crate::original_training_physics::source_links(b.skeleton()).unwrap();
  let target=b.targets.as_ref().unwrap().iter().find(|t|{
   let [i,j]=links[t.link_index].endpoints;
   !b.nodes[i].flag_a5&&!b.nodes[j].flag_a5
  }).unwrap();
  let [i,j]=links[target.link_index].endpoints;
  let before=b.body.current.clone();
  let pivot=b.live_pivot()[0];
  let hp=[f.actors[0].hp,f.actors[1].hp];
  // Exercise the real wave cloning path with a controlled two-wave fixture.
  // This is not a claim that FireBall has two waves in the APK.
  let a=&mut f.actors[0];
  a.magic=true;a.magic_id="MAGIC_FIRE_BALL".into();a.anim.set(Move::Cast);
  let mut parent=shot(0,a,pivot,true,None);
  parent.home_training_projectile=true;
  parent.delay=1;parent.initial_delay=1;parent.waves=2;parent.wave_delay=1;
  parent.last_pulse=Some(0);
  f.shots.push(parent);
  finish_shot_tick(&mut f,Some(pivot));
  assert_eq!(f.shots.len(),2);
  let mut next=f.shots.pop().unwrap();
  assert!(next.detached&&next.home_training_projectile);
  assert_eq!(next.waves,1);
  assert_eq!(next.x,pivot);
  assert_eq!(next.last_pulse,None);
  assert!(next.home_contact.is_none()&&next.home_native_interval.is_none());
  f.shots.clear();
  next.delay=0;next.interval=0;
  next.age=crate::combat_fidelity::stages("FireBall").unwrap().stages[0].active_from;
  next.y=Some((before[i][1]+before[j][1])*0.5);
  next.previous_x=before.iter().map(|p|p[0]).fold(f32::INFINITY,f32::min)-next.radius-1.;
  next.x=before.iter().map(|p|p[0]).fold(f32::NEG_INFINITY,f32::max)+next.radius+1.;
  f.shots.push(next);
  collect_home_bag_shots(&mut f);
  assert!(f.shots.is_empty());
  assert_ne!(f.home_bag.as_ref().unwrap().body.current,before);
  assert_eq!([f.actors[0].hp,f.actors[1].hp],hp);
 }
 #[test]fn detached_ordinary_wave_does_not_enter_bag_dispatch(){
  let mut f=Fight::default();
  let a=&mut f.actors[0];
  a.magic=true;a.magic_id="MAGIC_FIRE_BALL".into();a.anim.set(Move::Cast);
  let mut parent=shot(0,a,100.,true,None);
  parent.delay=1;parent.initial_delay=1;parent.waves=2;parent.wave_delay=1;
  f.shots.push(parent);
  finish_shot_tick(&mut f,None);
  assert_eq!(f.shots.len(),2);
  assert!(f.shots.iter().all(|s|!s.home_training_projectile));
 }
 #[test]fn ordinary_magic_catalog_dispatches_in_training(){
  for (id,subtype) in [("MAGIC_ENERGY_BALL","EnergyBall"),("MAGIC_FIRE_PILLAR","FirePillar"),
   ("MAGIC_NY2024_AMULET","MagicColdAura"),("MAGIC_VERTICAL_TRIGGER","VerticalTrigger")]{
   let mut f=Fight::default();
   let actor=&mut f.actors[0];
   actor.hp=100.;actor.dummy=false;actor.magic=true;actor.magic_id=id.into();actor.charge=360;
   begin_home_bag_attack(&mut f,false,true,100.);
   assert_eq!(f.shots.len(),1,"{id}");
   assert_eq!(f.shots[0].subtype,subtype);
   assert!(f.shots[0].magic&&f.shots[0].home_training_projectile);
   assert_eq!(f.actors[0].charge,0);
  }
 }
 #[test]fn a_single_shot_cannot_repeat_a_consumed_contact(){
  let mut p=shot(0,&Fight::default().actors[0],100.,false,None);
  p.interval=0;p.age=7;
  assert_eq!(shot_hit_cycle(&p),Some(7));
  p.last_pulse=Some(7);
  assert_eq!(shot_hit_cycle(&p),None);
 }
 #[test]fn sustained_magic_contacts_once_per_pulse(){
  let mut p=shot(0,&Fight::default().actors[0],100.,false,None);
  p.magic=true;p.subtype="Mushroom".into();p.interval=60;
  p.age=0;assert_eq!(shot_hit_cycle(&p),Some(0));
  p.last_pulse=Some(0);p.age=1;assert_eq!(shot_hit_cycle(&p),None);
  p.age=60;assert_eq!(shot_hit_cycle(&p),Some(1));
 }
 #[test]fn training_fireball_charges_and_spends_only_one_cast(){
  let mut f=Fight::default();
  let actor=&mut f.actors[0];
  actor.hp=100.;actor.dummy=false;actor.magic=true;actor.magic_id="MAGIC_FIRE_BALL".into();
  actor.charge=358;
  begin_home_bag_attack(&mut f,false,true,100.);
  assert_eq!(f.actors[0].charge,359);
  assert!(f.shots.is_empty());
  begin_home_bag_attack(&mut f,false,true,100.);
  assert_eq!(f.actors[0].charge,0);
  assert_eq!(f.shots.len(),1);
  let p=&f.shots[0];
  assert!(p.magic&&p.home_training_projectile&&p.delay>0);
  assert_eq!(p.subtype,"FireBall");
  begin_home_bag_attack(&mut f,false,true,100.);
  assert_eq!(f.actors[0].charge,1);
  assert_eq!(f.shots.len(),1);

  let bag=crate::original_training_bag::Bag::new_live(100.,[-900.,900.],0.4,0.2,2).unwrap();
  let links=crate::original_training_physics::source_links(bag.skeleton()).unwrap();
  let target=bag.targets.as_ref().unwrap().iter().find(|t|{
   let [i,j]=links[t.link_index].endpoints;
   !bag.nodes[i].flag_a5&&!bag.nodes[j].flag_a5
  }).unwrap();
  let [i,j]=links[target.link_index].endpoints;
  let before=bag.body.current.clone();
  f.home_bag=Some(bag);
  let mut miss=f.shots[0].clone();
  miss.delay=0;miss.ttl=1;miss.x=100.;miss.previous_x=100.;miss.y=Some(2000.);
  f.shots.push(miss);
  collect_home_bag_shots(&mut f);
  finish_shot_tick(&mut f,Some(100.));
  assert_eq!(f.shots.len(),1);
  assert_eq!(f.vfx.home_magic_impacts(f.physics_ticks,0.).count(),0);

  let p=&mut f.shots[0];
  p.delay=0;p.y=Some((before[i][1]+before[j][1])*0.5);
  p.previous_x=before.iter().map(|p|p[0]).fold(f32::INFINITY,f32::min)-p.radius-1.;
  p.x=before.iter().map(|p|p[0]).fold(f32::NEG_INFINITY,f32::max)+p.radius+1.;
  let hp=[f.actors[0].hp,f.actors[1].hp];
  assert_eq!(f.vfx.home_magic_impacts(f.physics_ticks,0.).count(),0);
  collect_home_bag_shots(&mut f);
  assert_eq!(f.shots.len(),1,"preparing spell must not affect the bag");
  assert_eq!(f.home_bag.as_ref().unwrap().body.current,before);
  assert_eq!(f.vfx.home_magic_impacts(f.physics_ticks,0.).count(),0);

  let startup=&crate::combat_fidelity::stages("FireBall").unwrap().stages[0];
  f.shots[0].age=startup.active_from;
  collect_home_bag_shots(&mut f);
  assert!(f.shots.is_empty());
  assert_ne!(f.home_bag.as_ref().unwrap().body.current,before);
  assert_eq!([f.actors[0].hp,f.actors[1].hp],hp);
  assert_eq!(f.vfx.home_magic_impacts(f.physics_ticks,0.).count(),1);
  collect_home_bag_shots(&mut f);
  assert_eq!(f.vfx.home_magic_impacts(f.physics_ticks,0.).count(),1);
 }
 #[test]fn bag_ranged_input_releases_once_from_the_live_pose(){
  use crate::assets::{ClipDb,Library};
  let db:ClipDb=serde_json::from_str(include_str!("../assets/fight/clips.json")).unwrap();
  let lib=Library{db,pages:vec![],bg:Handle::default(),front:Handle::default()};
  let mut f=Fight::default();
  f.home_bag=crate::original_training_bag::Bag::new_live(100.,[-900.,900.],0.4,0.2,2);
  assert!(f.home_bag.is_some());
  let actor=&mut f.actors[0];
  actor.hp=100.;actor.dummy=false;actor.ranged=true;actor.ammo=2;actor.x=0.;actor.facing=1.;
  let mut c=Controls::default();c.ranged=true;
  tick_home_bag(&mut f,&mut c,&lib);
  assert!(!c.ranged);
  assert_eq!(f.shots.len(),1);
  assert_eq!(f.actors[0].ammo,1);
  let launch_frame=f.shots[0].initial_delay-1;
  assert!(f.shots[0].delay>0);

  f.actors[0].x=16.;f.actors[0].facing=-1.;
  f.actors[0].anim.tick=launch_frame;
  c.ranged=true;
  tick_home_bag(&mut f,&mut c,&lib);
  assert!(!c.ranged);
  assert_eq!(f.shots.len(),1);
  assert_eq!(f.actors[0].ammo,1);
  let start=straight_projectile_launch_x(&f.actors[0]);
  let s=&f.shots[0];
  assert_eq!((s.delay,s.age,s.x,s.previous_x,s.facing),(0,0,start,start,-1.));
  let speed=s.speed;
  assert!(speed<0.);

  tick_home_bag(&mut f,&mut c,&lib);
  assert_eq!(f.shots.len(),1);
  let s=&f.shots[0];
  assert_eq!((s.age,s.previous_x,s.x),(1,start,start+speed));
 }
 #[test]fn bag_ranged_sweep_hits_between_ticks_without_damaging_actors(){
  use crate::assets::{ClipDb,Library};
  let db:ClipDb=serde_json::from_str(include_str!("../assets/fight/clips.json")).unwrap();
  let lib=Library{db,pages:vec![],bg:Handle::default(),front:Handle::default()};
  let mut f=Fight::default();
  f.home_bag=crate::original_training_bag::Bag::new_live(100.,[-900.,900.],0.4,0.2,2);
  let b=f.home_bag.as_ref().unwrap();
  let links=crate::original_training_physics::source_links(b.skeleton()).unwrap();
  let target=b.targets.as_ref().unwrap().iter().find(|t|{
   let [i,j]=links[t.link_index].endpoints;
   !b.nodes[i].flag_a5&&!b.nodes[j].flag_a5
  }).unwrap();
  let [i,j]=links[target.link_index].endpoints;
  let before=b.body.current.clone();
  let y=(before[i][1]+before[j][1])*0.5;
  let left=before.iter().map(|p|p[0]).fold(f32::INFINITY,f32::min)-20.;
  let right=before.iter().map(|p|p[0]).fold(f32::NEG_INFINITY,f32::max)+20.;
  let hp=[f.actors[0].hp,f.actors[1].hp];
  let mut projectile=shot(0,&f.actors[0],100.,false,None);
  projectile.home_training_projectile=true;
  projectile.ranged_id="test-fixture".into();
  projectile.delay=0;projectile.x=left;projectile.previous_x=left;
  projectile.y=Some(y+1000.);projectile.radius=2.;projectile.speed=right-left;
  f.shots.push(projectile);

  tick_home_bag(&mut f,&mut Controls::default(),&lib);
  assert_eq!(f.shots.len(),1);
  assert_eq!(f.home_bag.as_ref().unwrap().body.current,before);
  let s=&mut f.shots[0];
  s.x=left;s.previous_x=left;s.y=Some(y);
  tick_home_bag(&mut f,&mut Controls::default(),&lib);
  assert!(f.shots.is_empty());
  assert_ne!(f.home_bag.as_ref().unwrap().body.current,before);
  assert_eq!([f.actors[0].hp,f.actors[1].hp],hp);
 }
 #[test]fn ranged_release_preserves_the_first_active_tick(){
  use crate::assets::{ClipDb,Library};
  let db:ClipDb=serde_json::from_str(include_str!("../assets/fight/clips.json")).unwrap();
  let lib=Library{db,pages:vec![],bg:Handle::default(),front:Handle::default()};
  let mut f=Fight::default();
  f.home_bag=crate::original_training_bag::Bag::new_live(100.,[-900.,900.],0.4,0.2,2);
  assert!(f.home_bag.is_some());
  f.actors[0].hp=100.;f.actors[0].facing=1.;
  f.actors[0].anim.set(Move::Ranged);
  f.actors[0].anim.tick=0;
  let mut projectile=shot(0,&f.actors[0],100.,false,None);
  let start=projectile.x;
  projectile.delay=2;projectile.initial_delay=2;projectile.ttl=2;
  let speed=projectile.speed;
  assert_ne!(speed,0.);
  f.shots.push(projectile);
  let mut c=Controls::default();

  tick_home_bag(&mut f,&mut c,&lib);
  assert_eq!(f.shots.len(),1);
  let s=&f.shots[0];
  assert_eq!((s.delay,s.age,s.ttl,s.x),(1,0,2,start));

  f.actors[0].anim.tick=1;
  tick_home_bag(&mut f,&mut c,&lib);
  assert_eq!(f.shots.len(),1);
  let s=&f.shots[0];
  assert_eq!((s.delay,s.age,s.ttl,s.x),(0,0,2,start));

  tick_home_bag(&mut f,&mut c,&lib);
  assert_eq!(f.shots.len(),1);
  let s=&f.shots[0];
  assert_eq!((s.age,s.ttl,s.previous_x,s.x),(1,1,start,start+speed));
  tick_home_bag(&mut f,&mut c,&lib);
  assert!(f.shots.is_empty());
 }
 #[test]fn isolated_shot_lifetime_advances_without_actor_damage(){
  use crate::assets::{ClipDb,Library};
  let db:ClipDb=serde_json::from_str(include_str!("../assets/fight/clips.json")).unwrap();
  let lib=Library{db,pages:vec![],bg:Handle::default(),front:Handle::default()};
  let mut f=Fight::default();
  f.home_bag=crate::original_training_bag::Bag::new_live(100.,[-900.,900.],0.4,0.2,2);
  assert!(f.home_bag.is_some());
  f.actors[0].ranged=false;
  let mut c=Controls::default();c.magic=true;c.ranged=true;
  let mut projectile=shot(0,&f.actors[0],100.,false,None);
  projectile.delay=0;projectile.initial_delay=0;projectile.ttl=3;
  projectile.x=0.;projectile.previous_x=0.;
  let speed=projectile.speed;
  f.shots.push(projectile);
  let hp=f.actors[1].hp;
  tick_home_bag(&mut f,&mut c,&lib);
  assert!(!c.magic&&!c.ranged);
  assert_eq!(f.shots.len(),1);
  assert_eq!(f.shots[0].previous_x,0.);
  assert_eq!(f.shots[0].x,speed);
  assert_eq!(f.shots[0].ttl,2);
  assert_eq!(f.shots[0].age,1);
  tick_home_bag(&mut f,&mut c,&lib);
  tick_home_bag(&mut f,&mut c,&lib);
  assert!(f.shots.is_empty());
  assert_eq!(f.actors[1].hp,hp);
 }
}
'''
def profile(s):
 # Anchors from actual offline src/profile.rs (integration 47509125654).
 s=rep(s,"pub owned:BTreeMap<String,i64>,","pub owned:BTreeMap<String,i64>,pub acquired_order:Vec<String>,pub owned_source_move_perks:Vec<String>,pub source_perk_choices:Vec<(String,i32)>,")
 s=rep(s,"owned:default(),equipped:default(),","owned:default(),acquired_order:default(),owned_source_move_perks:default(),source_perk_choices:default(),equipped:default(),")
 s=rep(s,'}Self{money:val(&c.profile.attrs,"Money"),','}let mut p=Self{money:val(&c.profile.attrs,"Money"),')
 s=rep(s,"owned:c.profile.owned.clone(),equipped:c.profile.equipped.clone(),..default()}}",
       "owned:c.profile.owned.clone(),equipped:c.profile.equipped.clone(),..default()};p.sync_acquired_order(c);p}")
 s=rep(s,"p.control_layout=p.control_layout.normalized();","p.sync_acquired_order(c);p.control_layout=p.control_layout.normalized();")
 s=rep(s,'self.owned.insert(i.id.clone(),val(&i.attrs,"UpgradeLevel"));Ok(())',
       'self.record_acquired(&i.id,val(&i.attrs,"UpgradeLevel"));Ok(())')
 s=rep(s,'self.owned.entry(id.clone()).or_insert(val(&i.attrs,"UpgradeLevel"));',
       'if !self.owned.contains_key(id){self.record_acquired(id,val(&i.attrs,"UpgradeLevel"));}')
 # Upgrade is intentionally left alone: an owned record's level changes,
 # never its position. Unknown old orders cannot be reconstructed.
 return s+r'''
impl Profile{
 /// Persist only explicitly acquired original move perk identities.
 /// Do not infer ownership from character level or the Disciple template.
 /// The producer of acquisition events is not yet reconstructed.
 pub(crate) fn record_source_move_perk(&mut self,id:&str)->bool{
  if crate::original_training_descriptors::disciple_perk_move(id).is_none()||
     self.owned_source_move_perks.iter().any(|p|p==id){return false}
  self.owned_source_move_perks.push(id.to_owned());true
 }
 /// Apply the recovered 0x332dcf8 / 0x332de50 lookup and append
 /// against this profile's actual records. The event producer must
 /// supply the original name and index, not an inferred character level.
 pub(crate) fn record_source_perk_choice(&mut self,name:&str,source_index:i32)->bool{
  let Some(record)=crate::original_training_descriptors::source_new_perk_choice(&self.source_perk_choices,name,source_index)else{return false};
  self.source_perk_choices.push(record);true
 }
 /// Native 0x307abdc reads EFPINIIBPLJ.HEJCJGECODL (+0x1f8).
 /// Audit 47566222164: 0x307ce78 loads XML attribute Level via
 /// 0x3036500 (default 0), then calls 0x307a98c; the latter writes
 /// the ObscuredInt and persists the same Level key (slot 0x40b47d8).
 /// The Rust profile stores the decoded level, not the obscured bytes.
 /// An explicit override wins even when it is zero or negative.
 pub(crate) fn source_profile_perk_threshold(&self,override_value:Option<i32>)->i32{
  crate::original_training_descriptors::source_perk_threshold(
   override_value,i32::try_from(self.level).ok())
 }
 /// Profile-side commit for an explicit selected Level-group perk.
 /// The UI/controller must supply its real selected row state and
 /// coroutine status; this function never manufactures either one.
 /// 0x30506a4 reads the selected row's +0x1c index, not profile.level.
 /// No implicit grant and no fabricated selection of non-Level groups.
 pub(crate) fn try_improve_source_level_perk(&mut self,name:&str,source_index:i32,
  row_state:i32,coroutine_active:bool,override_value:Option<i32>)->bool{
  use crate::original_training_descriptors as source;
  if !source::source_can_start_perk_improve(!name.is_empty(),coroutine_active)||
     !source::source_player_level_declares_perk(source_index,name)||
     !source::source_has_available_perk(&[(row_state,source_index)],
       self.source_profile_perk_threshold(override_value)){return false}
  self.record_source_perk_choice(name,source_index)
 }
 /// Narrow catalog adapter for the first authored Level group. Do
 /// not expose later groups until the original group/Upgrade replay is
 /// implemented. Read the actual first group and require its exact
 /// singleton DoubleSweep row rather than infer an arbitrary unlock.
 pub(crate) fn source_first_perk_row_state(&self,name:&str)->Option<i32>{
  use crate::original_training_descriptors as source;
  let group=source::SOURCE_PLAYER_PERK_LEVELS.first()?;
  if group.attr("Value")!=Some("2")||name!="PERK_DOUBLE_SWEEP"||
     !source::source_player_level_declares_perk(2,name){return None}
  let mut names=group.children.iter().filter(|r|r.tag=="Perk");
  if names.next()?.attr("Name")!=Some(name)||names.next().is_some(){return None}
  if let Some((selected,_))=source::source_perk_choice_at(&self.source_perk_choices,2){
   return Some(if selected==name{2}else{1})
  }
  // An old explicitly recorded move is already owned; do not grant it
  // twice merely because its historical index was not migrated.
  if self.source_perk_is_recorded(name){return Some(2)}
  Some(0)
 }
 /// Synchronous catalog adapter: no in-flight coroutine is retained.
 /// Original button 0x3373a00 hides states 1..3 and blocked rows;
 /// the temporary catalog additionally requires threshold availability.
 pub(crate) fn source_first_perk_can_improve(&self,name:&str)->bool{
  self.source_first_perk_row_state(name).is_some_and(|state|
   crate::original_training_descriptors::source_has_available_perk(
    &[(state,2)],self.source_profile_perk_threshold(None)))
 }
 pub(crate) fn source_click_first_perk(&mut self,name:&str)->bool{
  if !self.source_first_perk_can_improve(name){return false}
  let Some(state)=self.source_first_perk_row_state(name)else{return false};
  self.try_improve_source_level_perk(name,2,state,false,None)
 }
 /// Current catalog projection only: explicit saved choices, not level.
 pub(crate) fn source_perk_is_recorded(&self,name:&str)->bool{
  self.source_perk_choices.iter().any(|(id,_)|id==name)||
   (crate::original_training_descriptors::disciple_perk_move(name).is_some()&&
    self.owned_source_move_perks.iter().any(|id|id==name))
 }
 pub(crate) fn verified_source_move_perks(&self)->Vec<String>{
  let mut out=Vec::new();
  for id in self.owned_source_move_perks.iter().chain(self.source_perk_choices.iter().map(|(name,_)|name)){
   if crate::original_training_descriptors::disciple_perk_move(id).is_some()&&!out.contains(id){
    out.push(id.clone());
   }
  }
  out
 }
 /// Source item type and subtype, not the presence of a rendered mesh.
 /// Unknown or absent slot remains None.
 pub(crate) fn source_lock_skeleton(&self,c:&Content)->Option<(String,String,Option<String>)>{
  let id=self.equipped.get("Skeleton").or_else(||c.profile.equipped.get("Skeleton"))?;
  let item=c.item(id)?;
  Some((id.clone(),item.kind.clone(),item.attrs.get("SubType").cloned()))
 }
 pub(crate) fn source_skeleton_compatible(&self,c:&Content)->Option<bool>{
  let (_,kind,subtype)=self.source_lock_skeleton(c)?;
  Some(kind=="Skeleton"&&subtype.as_deref()==Some("Skeleton"))
 }
 pub(crate) fn acquired_inventory_ids(&self,c:&Content)->Vec<String>{
  let mut order=self.acquired_order.clone();
  // Deterministic migration fallback for legacy BTreeMap-only profiles.
  // Catalog order is not represented as historical acquisition order.
  let ids=c.items.iter().filter(|i|self.owned.contains_key(&i.id)).map(|i|i.id.clone())
   .chain(self.owned.keys().cloned());
  crate::original_training_descriptors::reconcile_acquired_order(&mut order,ids);
  order
 }
 pub(crate) fn sync_acquired_order(&mut self,c:&Content){self.acquired_order=self.acquired_inventory_ids(c);}
 fn record_acquired(&mut self,id:&str,level:i64){
  if !self.owned.contains_key(id){
   crate::original_training_descriptors::acquired_inventory_insert(&mut self.acquired_order,id.to_owned(),true,|s|s.as_str());
  }
  self.owned.insert(id.to_owned(),level);
 }
}
#[cfg(test)]
mod acquired_profile_order_tests{
 use super::*;
 #[test]fn original_move_perks_are_explicit_persistent_and_not_granted_by_level(){
  let mut p:Profile=serde_json::from_str(r#"{"owned":{}}"#).unwrap();
  p.level=99;
  assert!(p.verified_source_move_perks().is_empty());
  assert!(p.record_source_move_perk("PERK_DOUBLE_SWEEP"));
  assert!(!p.record_source_move_perk("PERK_DOUBLE_SWEEP"));
  assert!(!p.record_source_move_perk("DoubleSweep"));
  p.owned_source_move_perks.push("UNKNOWN".into());
  let restored:Profile=serde_json::from_slice(&serde_json::to_vec(&p).unwrap()).unwrap();
  assert_eq!(restored.verified_source_move_perks(),["PERK_DOUBLE_SWEEP"]);
 }
 #[test]fn native_level_threshold_and_explicit_improve_commit(){
  let mut p:Profile=serde_json::from_str(r#"{"owned":{}}"#).unwrap();
  p.level=1;
  assert_eq!(p.source_profile_perk_threshold(None),1);
  assert!(!p.try_improve_source_level_perk("PERK_DOUBLE_SWEEP",2,0,false,None));
  p.level=2;
  assert_eq!(p.source_profile_perk_threshold(None),2);
  assert_eq!(p.source_profile_perk_threshold(Some(0)),0);
  assert_eq!(p.source_profile_perk_threshold(Some(-1)),-1);
  assert!(p.verified_source_move_perks().is_empty());
  assert!(!p.try_improve_source_level_perk("PERK_DOUBLE_SWEEP",2,0,false,Some(0)));
  assert!(!p.try_improve_source_level_perk("PERK_DOUBLE_SWEEP",2,0,true,None));
  assert!(!p.try_improve_source_level_perk("PERK_DOUBLE_SWEEP",2,1,false,None));
  assert!(!p.try_improve_source_level_perk("PERK_DOUBLE_SWEEP",2,2,false,None));
  assert!(!p.try_improve_source_level_perk("PERK_ELBOW_STRIKE",2,0,false,None));
  assert!(!p.try_improve_source_level_perk("PERK_DOUBLE_SWEEP",1,0,false,None));
  assert!(p.try_improve_source_level_perk("PERK_DOUBLE_SWEEP",2,0,false,None));
  assert!(!p.try_improve_source_level_perk("PERK_DOUBLE_SWEEP",2,0,false,None));
  let restored:Profile=serde_json::from_slice(&serde_json::to_vec(&p).unwrap()).unwrap();
  assert_eq!(restored.source_perk_choices,vec![("PERK_DOUBLE_SWEEP".into(),2)]);
  assert_eq!(restored.verified_source_move_perks(),["PERK_DOUBLE_SWEEP"]);
 }
 #[test]fn first_catalog_perk_click_requires_level_and_rejects_repeated_or_other_choices(){
  let mut p:Profile=serde_json::from_str(r#"{"owned":{}}"#).unwrap();
  p.level=1;
  assert_eq!(p.source_first_perk_row_state("PERK_DOUBLE_SWEEP"),Some(0));
  assert!(!p.source_first_perk_can_improve("PERK_DOUBLE_SWEEP"));
  assert!(!p.source_click_first_perk("PERK_DOUBLE_SWEEP"));
  p.level=2;
  assert!(p.source_first_perk_can_improve("PERK_DOUBLE_SWEEP"));
  assert!(!p.source_click_first_perk("PERK_ELBOW_STRIKE"));
  assert!(p.source_click_first_perk("PERK_DOUBLE_SWEEP"));
  assert_eq!(p.source_first_perk_row_state("PERK_DOUBLE_SWEEP"),Some(2));
  assert!(!p.source_click_first_perk("PERK_DOUBLE_SWEEP"));
  let restored:Profile=serde_json::from_slice(&serde_json::to_vec(&p).unwrap()).unwrap();
  assert_eq!(restored.source_first_perk_row_state("PERK_DOUBLE_SWEEP"),Some(2));
  assert!(!restored.source_first_perk_can_improve("PERK_DOUBLE_SWEEP"));
  let mut other:Profile=serde_json::from_str(r#"{"owned":{}}"#).unwrap();
  other.level=99;
  assert!(other.record_source_perk_choice("OTHER",2));
  assert_eq!(other.source_first_perk_row_state("PERK_DOUBLE_SWEEP"),Some(1));
  assert!(!other.source_click_first_perk("PERK_DOUBLE_SWEEP"));
 }
 #[test]fn native_choice_records_roundtrip_and_expose_only_known_move_perks(){
  let mut p:Profile=serde_json::from_str(r#"{"owned":{}}"#).unwrap();
  assert!(p.source_perk_choices.is_empty());
  assert!(!p.record_source_perk_choice("",2));
  assert!(p.verified_source_move_perks().is_empty());
  assert!(p.record_source_perk_choice("PERK_DOUBLE_SWEEP",2));
  assert!(!p.record_source_perk_choice("PERK_DOUBLE_SWEEP",2));
  assert!(!p.record_source_perk_choice("PERK_ELBOW_STRIKE",2));
  assert!(p.record_source_perk_choice("OTHER",9));
  let mut restored:Profile=serde_json::from_slice(&serde_json::to_vec(&p).unwrap()).unwrap();
  assert_eq!(restored.source_perk_choices,vec![("PERK_DOUBLE_SWEEP".into(),2),("OTHER".into(),9)]);
  assert!(!restored.record_source_perk_choice("PERK_BACK_FLIP_KICK",9));
  assert!(restored.source_perk_is_recorded("PERK_DOUBLE_SWEEP"));
  assert!(restored.source_perk_is_recorded("OTHER"));
  assert!(!restored.source_perk_is_recorded("PERK_BACK_FLIP_KICK"));
  assert_eq!(restored.verified_source_move_perks(),["PERK_DOUBLE_SWEEP"]);
 }
 #[test]fn ordered_profile_roundtrip_and_existing_item_replacement(){
  let c=Content::load();
  let mut p=Profile::default();
  p.record_acquired("z",1);p.record_acquired("a",2);p.record_acquired("z",5);
  assert_eq!(p.acquired_order,["z","a"]);
  assert_eq!(p.owned["z"],5);
  let mut restored:Profile=serde_json::from_slice(&serde_json::to_vec(&p).unwrap()).unwrap();
  restored.sync_acquired_order(&c);
  assert_eq!(restored.acquired_order,["z","a"]);
  assert_eq!(restored.acquired_inventory_ids(&c),["z","a"]);
 }
 #[test]fn legacy_profile_migration_and_new_shop_purchase(){
  let c=Content::load();
  let mut p:Profile=serde_json::from_str(r#"{"owned":{"legacy_z":1,"legacy_a":2}}"#).unwrap();
  p.sync_acquired_order(&c);
  assert_eq!(p.acquired_order,["legacy_a","legacy_z"]);
  p.money=i64::MAX;p.gems=i64::MAX;p.level=i64::MAX;
  let candidates:Vec<_>=c.items.iter().filter(|i|val(&i.attrs,"ShopHide")==0&&
   (val(&i.attrs,"Price")>0||val(&i.attrs,"BonusPrice")>0)).take(2).collect();
  assert_eq!(candidates.len(),2);
  for i in candidates.iter().rev(){p.buy(i).unwrap();}
  let mut expected=vec!["legacy_a".to_owned(),"legacy_z".to_owned()];
  expected.extend(candidates.iter().rev().map(|i|i.id.clone()));
  assert_eq!(p.acquired_order,expected);
  assert!(p.buy(candidates[0]).is_err());assert_eq!(p.acquired_order,expected);
  let snapshot=serde_json::to_vec(&p).unwrap();
  let mut loaded:Profile=serde_json::from_slice(&snapshot).unwrap();
  loaded.sync_acquired_order(&c);
  assert_eq!(loaded.acquired_order,expected);
 }
 #[test]fn reward_appends_new_items_once_in_stage_order(){
  let c=Content::load();
  let stage=c.fights.iter().find(|s|s.reward_items.iter().any(|id|c.item(id).is_some()));
  if let Some(stage)=stage{
   let mut p=Profile::default();p.reward(&c,stage);
   let mut expected=Vec::new();
   for id in &stage.reward_items{
    if c.item(id).is_some()&&!expected.contains(id){expected.push(id.clone());}
   }
   assert_eq!(p.acquired_order,expected);
   p.reward(&c,stage);assert_eq!(p.acquired_order,expected);
  }
 }
}
'''
def campaign(s):
 s=rep(s,"pub fn round(s:&mut Session,p:&Profile,c:&Content,f:&mut Fight,controls:&mut Controls){",
       """pub fn round(s:&mut Session,p:&Profile,c:&Content,f:&mut Fight,controls:&mut Controls){
 round_impl(s,p,c,f,controls,true);
 controls.initialize_native_actor_input();
}
pub(crate) fn prepare_home_round(s:&mut Session,p:&Profile,c:&Content,f:&mut Fight,controls:&mut Controls){
 round_impl(s,p,c,f,controls,false);
}
fn round_impl(s:&mut Session,p:&Profile,c:&Content,f:&mut Fight,controls:&mut Controls,initialize_actors:bool){""")
 s=rep(s,"for a in &mut f.actors{crate::enchant::init_round(a);crate::damage::start(a); }",
       "f.actors[0].source_move_perks=player_runtime_move_perks(p);f.actors[0].source_skeleton_compatible=p.source_skeleton_compatible(c);f.actors[0].source_lock_skeleton=p.source_lock_skeleton(c);if initialize_actors{for a in &mut f.actors{crate::enchant::init_round(a);crate::damage::start(a);}}")
 # Native toggle 0x31db134 writes Disciple before requesting scene 3.
 # Preserve selection through the existing round reconstruction. This is
 # only session lifetime: persistent profile storage is not yet bound.
 s=rep(s,"*f=Fight{ready,wins,..default()};",
       "let home_target=f.home_target;let home_equipment_rng=f.home_equipment_rng;*f=Fight{ready,wins,home_target,home_equipment_rng,..default()};")
 return s+r'''
/// RazerFight gameplay policy: both vertical double kicks are available
/// from the first round, including Home. Do not write free unlocks into
/// the save or grant unrelated perks to the player or opponent.
pub(crate) fn player_runtime_move_perks(p:&Profile)->Vec<String>{
 let mut perks=p.verified_source_move_perks();
 for id in ["PERK_DOUBLE_SWEEP","PERK_DOUBLE_JUMP_KICK"]{
  if !perks.iter().any(|owned|owned==id){perks.push(id.into());}
 }
 perks
}
#[cfg(test)]
mod home_target_lifetime_tests{
 use super::*;
 #[test]fn source_move_perks_follow_player_through_both_round_initializers(){
  let content=Content::load();let mut profile=Profile::default();
  profile.level=2;
  assert!(profile.source_click_first_perk("PERK_DOUBLE_SWEEP"));
  let mut session=Session::default();session.mode="Duel".into();
  let mut f=Fight::default();let mut controls=crate::input::Controls::default();
  round(&mut session,&profile,&content,&mut f,&mut controls);
  assert!(!controls.native_input_gate.unwrap().enabled());
  assert!(!controls.native_fight_start_sent);
  assert_eq!(f.actors[0].source_move_perks,["PERK_DOUBLE_SWEEP","PERK_DOUBLE_JUMP_KICK"]);
  assert!(f.actors[1].source_move_perks.is_empty());
  assert_eq!(f.actors[0].source_skeleton_compatible,profile.source_skeleton_compatible(&content));
   assert_eq!(f.actors[0].source_lock_skeleton,profile.source_lock_skeleton(&content));
  prepare_home_round(&mut session,&profile,&content,&mut f,&mut controls);
  assert_eq!(f.actors[0].source_move_perks,["PERK_DOUBLE_SWEEP","PERK_DOUBLE_JUMP_KICK"]);
  assert!(f.actors[1].source_move_perks.is_empty());
  profile.source_perk_choices.clear();
  round(&mut session,&profile,&content,&mut f,&mut controls);
  assert_eq!(f.actors[0].source_move_perks,["PERK_DOUBLE_SWEEP","PERK_DOUBLE_JUMP_KICK"]);
  assert!(profile.verified_source_move_perks().is_empty());
  assert!(f.actors[1].source_move_perks.is_empty());
 }
 #[test]fn fresh_profile_has_both_vertical_double_kicks_without_purchase(){
  let profile=Profile::default();let content=Content::load();
  assert!(profile.verified_source_move_perks().is_empty());
  let mut session=Session::default();session.mode="Duel".into();
  let mut f=Fight::default();let mut controls=crate::input::Controls::default();
  for home in [false,true]{
   if home{prepare_home_round(&mut session,&profile,&content,&mut f,&mut controls)}else{round(&mut session,&profile,&content,&mut f,&mut controls)}
   assert_eq!(f.actors[0].source_move_perks,["PERK_DOUBLE_SWEEP","PERK_DOUBLE_JUMP_KICK"]);
   assert!(f.actors[1].source_move_perks.is_empty());
   assert!(profile.verified_source_move_perks().is_empty());
  }
 }
 #[test]fn ordinary_round_preserves_home_selection_without_immortality(){
  use crate::original_training_tick::HomeTarget;
  let content=Content::load();
  let profile=Profile::default();
  let mut session=Session::default();
  session.mode="Duel".into();session.training=false;
  let mut f=Fight::default();
  let mut controls=crate::input::Controls::default();
  assert_eq!(f.home_target,HomeTarget::Bag);
  let mut rng=crate::original_training_tick::NativeTrainingRng::new(1);rng.next_u31();
  f.home_equipment_rng=Some(rng);
  for target in [HomeTarget::Rival,HomeTarget::Bag]{
   f.home_target=target;f.home_player_active=true;f.home_toggle_requested=true;
   for a in &mut f.actors{a.training_immortal=true;}
   round(&mut session,&profile,&content,&mut f,&mut controls);
   assert_eq!(f.home_target,target);
   assert_eq!(f.home_equipment_rng,Some(rng));
   assert!(!f.home_player_active&&!f.home_toggle_requested);
   assert!(f.home_bag.is_none());
   assert!(f.actors.iter().all(|a|!a.training_immortal));
  }
 }
}
'''
def menu(s):
 # Existing catalog is a temporary event adapter, not the original
 # ProfileScene layout. Use its own text label and Bevy button action.
 s=rep(s,'enum Act{Go(Screen),','enum Act{ImproveSourceLevelPerk(usize),Go(Screen),')
 s=rep(s,'for x in c.perks.iter().skip(s.page*7).take(7){label(&mut cmd,root,c.tr(&x.id),16.);}',
       '''for (index,x) in c.perks.iter().enumerate().skip(s.page*7).take(7){
        let name=c.tr(&x.id);
        let name=if p.source_perk_is_recorded(&x.id){format!("{name} · Изучено")}else{name.to_string()};
        if p.source_first_perk_can_improve(&x.id){
         let button=cmd.spawn((Button,Act::ImproveSourceLevelPerk(index),Node{min_height:Val::Px(36.),..default()})).id();
         cmd.entity(root).add_child(button);
         label(&mut cmd,button,format!("{name} · Изучить"),16.);
        }else{label(&mut cmd,root,name,16.);}
       }''')
 s=rep(s,'Act::Practice(m)=>campaign::begin(&mut s,&p,&c,&mut f,&mut ctr,None,m),',
       '''Act::ImproveSourceLevelPerk(index)=>{
        if s.screen==Screen::Perks{
         if let Some(row)=c.perks.get(index){
          if p.source_click_first_perk(&row.id){
           if let Err(e)=p.save(){
            p.source_perk_choices.pop();
            warn!("Perk save failed: {e}");
           }
          }
         }
        }
       },
       Act::Practice(m)=>campaign::begin(&mut s,&p,&c,&mut f,&mut ctr,None,m),''')
 return rep(s,'Act::Practice(m)=>campaign::begin(&mut s,&p,&c,&mut f,&mut ctr,None,m),',
 '''Act::Practice(m)=>{
    if s.screen==Screen::Home&&m=="Training"{f.home_toggle_requested=true;}
    else{campaign::begin(&mut s,&p,&c,&mut f,&mut ctr,None,m);}
 },''')
def input_(s):
 s=rep(s,"if home&&!matches!(id,Id::Joystick|Id::Punch|Id::Kick){continue;}",
 '''if home&&!matches!(id,Id::Joystick|Id::Punch|Id::Kick|Id::Ranged)&&
          !(id==Id::Magic&&(fight.home_target==crate::original_training_tick::HomeTarget::Rival||
            crate::special::can_cast(&fight.actors[0]))){continue;}''')
 return s
def flip_input(s):
 # Bevy 0.16.1 TouchInput preserves individual Moved events; Touches
 # exposes only their last position. Read even during inactive screens
 # so stale motion is not delivered when the fight resumes.
 s=rep(s,"touches:Res<Touches>,windows:Query<&Window,With<PrimaryWindow>>",
       "touches:Res<Touches>,mut raw_touch_input:EventReader<bevy::input::touch::TouchInput>,windows:Query<(Entity,&Window),With<PrimaryWindow>>")
 s=rep(s,"if let Ok(w)=windows.single(){let scale=","if let Ok((_,w))=windows.single(){let scale=")
 s=rep(s,"    use crate::original_stick::{self as stick,Sector};",
       "    use crate::original_stick::{self as stick,Sector};\n    let raw_touch_events:Vec<_>=raw_touch_input.read().copied().collect();")
 # Existing port's active-input boundary is after VS and intro. Bind the
 # confirmed FightStart actor broadcast there once, without equating
 # Home or every frame of STAGE_FIGHT with a native broadcast.
 s=rep(s,"if !(session.active()||home)||!fight.ready||fight.vs_left>0||fight.cinematic.intro_age.is_some()||(home&&session.menu_open){*c=default();return;}",'''if session.screen==crate::campaign::Screen::Pause{
      c.suspend_host_round_capture();return;
    }
    if !(session.active()||home)||!fight.ready||fight.vs_left>0||fight.cinematic.intro_age.is_some()||(home&&session.menu_open){
      *c=default();return;
    }
    c.resume_host_round_capture();
    if !home{
      if fight.ended{c.end_round_capture();}else{c.begin_native_fight_capture();}
    }
    let previous_projectile_requests=(c.ranged,c.magic);''')
 # Native Stick callbacks emit End(old) then Change(new), rather than a
 # repeated new tap while a direction stays held. Bevy's current Touches
 # adapter is sampled per update; sub-update raw events and the native
 # key-buffer clock remain separate tasks.
 s=rep(s,"pub stick_sector:crate::original_stick::Sector,","pub stick_sector:crate::original_stick::Sector,pub stick_signals:crate::original_stick::Signals,pub stick_history:crate::original_key_buffer::NativeKeyHistory,pub combat_button_edges:crate::original_key_buffer::CombatButtonEdges,pub(crate) native_melee_combo_input:bool,pub native_input_gate:Option<crate::original_key_buffer::NativePhysicalInputGate>,pub native_alternate_key_gate:crate::original_key_buffer::NativeAlternateKeyGate,pub(crate) native_fight_start_sent:bool,pub(crate) host_round_capture_ended:bool,pub(crate) host_round_capture_suspended:bool,pub native_punch_sequence:Option<crate::original_key_buffer::PunchSequence>,pub native_directional_attack:Option<Move>,pub(crate) native_owned_attack_holds:[bool;2],pub(crate) native_selected_ordinary_attack:Option<Move>,pub(crate) native_selected_attack_entry:Option<(Move,Option<crate::combat_timing::Window>)>,pub(crate) native_selected_attack_priority:Option<i32>,pub(crate) native_special_tie_choice:Option<((usize,crate::core::SourceJointAttack),i32)>,pub(crate) native_special_tie_blocked:bool,pub(crate) native_selected_projectile:Option<crate::core::SourceProjectileSelection>,pub(crate) native_side_slot:crate::original_key_buffer::NativeSideSelectionSlot,pub(crate) native_advanced_events:NativePhysicalEventQueue,pub(crate) native_physical_batch:Vec<NativePhysicalSelectorEvent>,pub(crate) native_advanced_candidates:Vec<(crate::original_key_buffer::KeyEvent,Option<Vec<crate::original_key_buffer::AdvancedAttack>>)>,pub(crate) native_weapon_priority_candidates:Vec<(crate::original_key_buffer::KeyEvent,Vec<(Move,Option<(String,i32)>,Option<Vec<crate::core::SourceWeaponTemplateProbe>>)>,crate::core::WeaponCandidateRanking)>,pub(crate) source_lock_registry:Option<crate::core::SourceLockRegistry>,pub(crate) wall_tap:Option<(crate::original_stick::Sector,bool)>,pub(crate) native_stick_gesture:Option<(crate::original_stick::Sector,crate::original_key_buffer::Snapshot)>,pub(crate) native_upward_wait:Option<(crate::original_stick::Sector,Option<crate::original_key_buffer::Snapshot>,u8)>,pub(crate) native_dash_retry:Option<(Move,f32,u8)>,pub(crate) native_directional_attack_wait:Option<(crate::original_key_buffer::KeyEvent,u8,u8)>,pub(crate) native_vertical_double_ready:Option<u8>,pub(crate) native_roll_followup:Option<(crate::original_key_buffer::KeyEvent,u8)>,pub(crate) native_touch_double_history:Option<(u8,u8,u8)>,pub(crate) native_deferred_double:Option<(crate::original_key_buffer::KeyEvent,i32,u8)>,pub(crate) native_dash_attack_probe:bool,")
 s=rep(s,"let previous_sector=c.stick_sector;","let previous_touch=c.joystick_touch;let previous_offset=c.stick_offset;let previous_sector=c.stick_sector;let previous_position=c.joystick;let mut raw_combat_capture=c.touch_targets.clone();raw_combat_capture.retain(|_,id|combat_slot(*id).is_some());")
 # Active touches exclude ended/canceled fingers. A fresh press with a
 # reused OS id must also lose the stale control assignment before pick.
 s=rep(s,"c.touch_targets.retain(|id,_|touches.iter().any(|t|t.id()==*id));",
       "c.touch_targets.retain(|id,_|touches.iter().any(|t|t.id()==*id)&&!touches.iter_just_pressed().any(|t|t.id()==*id));")
 old='''      if sector.lower_diagonal()&&(sector!=previous_sector||new_touch)&&!c.punch&&!c.kick{
        let back=(sector==Sector::DownLeft&&fight.actors[0].facing>0.)||(sector==Sector::DownRight&&fight.actors[0].facing<0.);
        c.roll_tap=Some(if back{Move::BackRoll}else{Move::Roll});
      }'''
 new='''      // The physical callbacks are replayed once below, after the
      // host has gathered its final touch/button presentation state.'''
 s=rep(s,old,new)
 # Replace the earlier touch throw shortcut with the native Keys gate
 # below, after accepted physical button events have populated history.
 # apply_native_complete_throw_controller runs after the Stick overlay
 # and extends this exact anchor with the throw direction. Remove that
 # complete shortcut, then preserve its direction latch in the new gate.
 s=rep(s,"if sector.horizontal()&&c.punch&&!c.last_punch&&crate::ai::can_grab(&fight.actors[0],&fight.actors[1]){c.grab=true;let (left,right,_,_)=sector.directions();let forward=(right&&fight.actors[0].facing>0.)||(left&&fight.actors[0].facing<0.);c.grab_direction=Some(if forward{Move::Forward}else{Move::Back});}","// Source throw key gate is evaluated on the accepted Punch event below.")
 s=rep(s,"}else{c.stick_sector=Sector::Neutral;c.stick_offset=Vec2::ZERO;}",''' }else{c.stick_sector=Sector::Neutral;c.stick_offset=Vec2::ZERO;}
    let facing=fight.actors[0].facing;
    let gatekeeper=fight.actors[0].armor_id=="BODY_GATEKEEPER";
    let mut raw_capture=None;
    let mut combat_events=Vec::new();
    let keyboard_combat=[keys.pressed(KeyCode::KeyJ),keys.pressed(KeyCode::KeyK),
      keys.pressed(KeyCode::KeyU),keys.pressed(KeyCode::KeyI)];
    let allow_magic=!home||fight.home_target==crate::original_training_tick::HomeTarget::Rival||
      crate::special::can_cast(&fight.actors[0]);
    if let Ok((window,w))=windows.single(){
      let scale=Vec2::new(w.width(),w.height());
      if scale.min_element()>0.{
        let rect=profile.control_layout.rect_for(Id::Joystick,scale.x/scale.y);
        // Reconcile unreported releases before new fingers are replayed.
        // Otherwise a stale owner of the same button masks the new Tap.
        let active:Vec<_>=touches.iter().map(|t|t.id()).collect();
        reconcile_missing_combat_releases(&mut c,&mut raw_combat_capture,&active,&raw_touch_events,window,keyboard_combat,&mut combat_events);
        let mut seed=RawStickCapture{owner:previous_touch,offset:previous_offset,sector:previous_sector,position:previous_position};
      // If the OS supplied only combat callbacks, do not overwrite a
      // newer sampled stick owner/sector with yesterday's raw seed.
      // Raw stick callbacks, when present, still own chronological order.
      let sampled_owner=c.joystick_touch;
      let raw_stick=raw_touch_events.iter().any(|e|e.window==window&&
       (Some(e.id)==previous_touch||Some(e.id)==sampled_owner));
      let sampled_reconciled=!raw_touch_events.is_empty()&&!raw_stick&&
       (sampled_owner!=previous_touch||c.stick_sector!=previous_sector);
      if sampled_reconciled{
       seed=RawStickCapture{owner:sampled_owner,offset:c.stick_offset,sector:c.stick_sector,position:c.joystick};
       let (signals,events)=update_sampled_stick_capture(&mut c,previous_touch,seed.owner,false,seed.sector);
       retain_sampled_stick_gesture(&mut c,signals,events,facing,gatekeeper);
      }
      raw_capture=replay_raw_physical_lifecycle(&mut c,&raw_touch_events,window,
          seed,
          scale,rect,|p|profile.control_layout.pick_for(p,scale.x/scale.y)
            .filter(|id|*id!=Id::Magic||allow_magic),facing,gatekeeper,
          &mut raw_combat_capture,keyboard_combat,&mut combat_events)
          .or_else(||sampled_reconciled.then_some(seed));
      }
    }
    if let Some(mut raw)=raw_capture{
      // The raw chronological owner wins over the unordered Touches
      // snapshot. Reconcile a missing owner without fabricating a tap.
      if raw.owner.is_some_and(|id|!touches.iter().any(|t|t.id()==id)){
        let _=update_sampled_stick_capture(&mut c,raw.owner,None,false,Sector::Neutral);
        raw=RawStickCapture::default();
      }
      raw_combat_capture.retain(|id,_|touches.iter().any(|t|t.id()==*id));
      // A raw callback for the stick must not erase a sampled button
      // whose OS start callback was missing. Do not replay observed IDs.
      for (&id,&control) in &c.touch_targets{
        if combat_slot(control).is_some()&&touches.iter().any(|t|t.id()==id)&&
           !raw_touch_events.iter().any(|e|e.id==id){raw_combat_capture.entry(id).or_insert(control);}
      }
      c.touch_targets.retain(|_,id|*id!=Id::Joystick&&combat_slot(*id).is_none());
      c.touch_targets.extend(raw_combat_capture.iter().map(|(id,control)|(*id,*control)));
      if let Some(id)=raw.owner{c.touch_targets.insert(id,Id::Joystick);}
      let held=combat_capture_down(&raw_combat_capture,keyboard_combat);
      c.punch=held[0];c.kick=held[1];
      c.joystick_touch=raw.owner;c.stick_offset=raw.offset;
      c.stick_sector=raw.sector;c.joystick=raw.position;
      let (left,right,up,down)=raw.sector.directions();
      c.left=left||keys.pressed(KeyCode::KeyA)||keys.pressed(KeyCode::ArrowLeft);
      c.right=right||keys.pressed(KeyCode::KeyD)||keys.pressed(KeyCode::ArrowRight);
      c.up=up||keys.pressed(KeyCode::KeyW)||keys.pressed(KeyCode::ArrowUp);
      c.down=down||keys.pressed(KeyCode::KeyS)||keys.pressed(KeyCode::ArrowDown);
    }else{
      let owner=c.joystick_touch;let sector=c.stick_sector;
      let fresh=owner.is_some_and(|id|touches.iter_just_pressed().any(|t|t.id()==id));
      let (signals,events)=update_sampled_stick_capture(&mut c,previous_touch,owner,fresh,sector);
      retain_sampled_stick_gesture(&mut c,signals,events,facing,gatekeeper);
    }''')
 # Ranged/Magic are one-shot gameplay latches in Controls; do not
 # translate their consumed flags into physical releases. Sample actual
 # held keyboard keys and the existing per-touch control captures.
 s=rep(s,"    c.since_punch=(c.since_punch+real.delta_secs()).min(1.);",'''    let combat_down=[
      keys.pressed(KeyCode::KeyJ)||c.touch_targets.values().any(|id|*id==Id::Punch),
      keys.pressed(KeyCode::KeyK)||c.touch_targets.values().any(|id|*id==Id::Kick),
      keys.pressed(KeyCode::KeyU)||c.touch_targets.values().any(|id|*id==Id::Ranged),
      keys.pressed(KeyCode::KeyI)||c.touch_targets.values().any(|id|*id==Id::Magic),
    ];
    // Final host sample reconciles missing releases and keyboard state.
    // Already-replayed raw touch edges are deduplicated by CombatButtonEdges.
    let sampled_combat_events=feed_combat_history(&mut c,combat_down);
    retain_source_advanced_events(&mut c,&sampled_combat_events);
    combat_events.extend(sampled_combat_events);
    // Undo the legacy keyboard/touch writes. Only the accepted native
    // event batch projects new projectile requests at the fixed tick.
    // Preserve independent programmatic requests already pending.
    c.ranged=previous_projectile_requests.0;
    c.magic=previous_projectile_requests.1;
    // Physical throw Keys remain in the main queue until the fixed
    // tick updates actor facing and runs the existing throw arbitration.
    // Cardinal attacks and physical Punch sequences are resolved by the
    // fixed-tick queue consumer. Keep the explicit keyboard L shortcut
    // independent of a previously consumed physical sequence.
    if !c.double||keys.just_pressed(KeyCode::KeyL){c.native_punch_sequence=None;}
    c.discard_blocked_host_commands();
    c.since_punch=(c.since_punch+real.delta_secs()).min(1.);''')
 # Keep legacy keyboard L/O shortcuts, but remove the approximate timer
 # as a source of physical Punch double commands.
 s=rep(s,"if c.punch&&!c.last_punch{if c.has_punched&&c.since_punch<0.3{c.double=true;}c.has_punched=true;c.since_punch=0.;}","if c.punch&&!c.last_punch{c.has_punched=true;c.since_punch=0.;}")
 s=rep(s,"else if self.double{if forward{Move::Super}else{Move::Double}}","else if self.double{match self.native_punch_sequence{Some(crate::original_key_buffer::PunchSequence::ForwardSuper)=>Move::Super,Some(crate::original_key_buffer::PunchSequence::Double)=>Move::Double,None=>if forward{Move::Super}else{Move::Double}}}")
 # Apply the verified event-time directional choice only to its own
 # existing button branch. The still-held fallback remains until the
 # complete actor-specific selector and command queue are recovered.
 s=rep(s,"else if self.punch {if self.up","else if self.punch {if let Some(action)=self.native_directional_attack.filter(|m|matches!(m,Move::Punch|Move::Upper|Move::Low|Move::Spin|Move::Heavy)){action}else if self.up")
 # A verified event-time directional Tap is still valid when its button
 # was released before the next simulation tick. Keep special and
 # explicit double/super precedence; do not infer missing XML rows.
 s=rep(s,"else if self.punch {if let Some(action)=self.native_directional_attack",
       "else if !self.punch&&!self.kick&&!self.grab&&!self.magic&&!self.ranged&&self.native_directional_attack.is_some(){self.native_directional_attack.unwrap()}else if self.punch {if let Some(action)=self.native_directional_attack")
 s=rep(s,"else if self.kick{if self.up","else if self.kick{if let Some(action)=self.native_directional_attack.filter(|m|matches!(m,Move::Kick|Move::JumpKick|Move::HighKick|Move::ShortJumpKick|Move::BackKick|Move::LowKick)){action}else if self.down&&!self.up&&!self.left&&!self.right{Move::LowKick}else if !self.left&&!self.right&&!self.up&&!self.down{Move::HighKick}else if self.up&&!self.down&&!self.left&&!self.right{Move::ShortJumpKick}else if !self.up&&!self.down&&self.left!=self.right&&!forward{Move::BackKick}else if self.up")
 s=rep(s,"else if self.down{Move::Block}","else if self.down&&!self.up&&!self.left&&!self.right{Move::Idle}else if self.down{Move::Block}")
 return s+r'''
/// Direction only, not a reconstruction of native throw arbitration.
 /// Reject conflicting directions, including distinct eligible presses in
 /// one batch, until the source selector's priority policy is available.
 fn unique_source_throw_direction<'a>(events:impl IntoIterator<Item=&'a crate::original_key_buffer::KeyEvent>,facing:f32)->Option<bool>{
  use crate::original_key_buffer::KeyCondition;
  if !matches!(facing,1.0|-1.0){return None}
  let mut chosen=None;
  for e in events.into_iter().filter(|e|crate::original_key_buffer::source_throw_key_gate(e,facing as i32)){
   let held=|direction|KeyCondition::from_xml_keys(&[("Punch","Tap"),(direction,"Hold")],false)
    .matches_context(&e.snapshot,false,facing as i32,true);
   let forward=match (held("Forward"),held("Back")){
    (true,false)=>true,(false,true)=>false,_=>return None,
   };
   if chosen.is_some_and(|old|old!=forward){return None}
   chosen=Some(forward);
  }
  chosen
 }
/// Existing cardinal move mapping; no approximate diagonal clip aliases.
pub(crate) fn source_directional_move(event:&crate::original_key_buffer::KeyEvent,facing:i32)->Option<Move>{
 use crate::original_key_buffer::DirectionalAttack::*;
 Some(match crate::original_key_buffer::source_directional_attack(event,facing)?{
   Upper=>Move::Upper,Low=>Move::Low,Spin=>Move::Spin,Heavy=>Move::Heavy,FrontKick=>Move::Kick,
 })
}
/// Compatibility projection of existing host attack bindings for short
/// physical taps not covered by the verified cardinal XML subset.
/// This is not a new native movement or priority rule. In particular
/// straight-down Kick belongs to the dedicated five-row selector.
pub(crate) fn host_short_attack(event:&crate::original_key_buffer::KeyEvent,facing:i32)->Option<Move>{
 use crate::original_key_buffer::{KeyEventKind,snapshot_direction};
 if event.kind!=KeyEventKind::Pressed||!matches!(facing,1|-1)||
    !event.snapshot.recent.contains(&event.key){return None}
 let mut directions=event.snapshot.held.iter().copied().filter(|key|(1..=8).contains(key));
 let direction=directions.next().map(|key|snapshot_direction(key,facing<0));
 if directions.next().is_some(){return None}
 match (event.key,direction){
  (9,None)=>Some(Move::Punch),
  // Neutral, Up and Back are distinct authored skeleton moves. The
  // live XML selector still owns distance-dependent variants and perks.
  (10,None)=>Some(Move::HighKick),
  (10,Some(1))=>Some(Move::ShortJumpKick),
  (10,Some(7))=>Some(Move::BackKick),
  // Compatibility only: the live selector still resolves all five Down rows.
  (10,Some(5))=>Some(Move::LowKick),
  _=>None,
 }
}
/// Shared single-Tap Keys gate from original moves.xml (audit 47674939467):
/// RangedPlayer and MagicPlayer. Directional Ranged/BossAbility rows
/// still require their own XML locks, equipment and priority selection.
fn source_projectile_key_gate(event:&crate::original_key_buffer::KeyEvent,facing:i32)->Option<u8>{
 use crate::original_key_buffer::{KeyCondition,KeyEventKind};
 if event.kind!=KeyEventKind::Pressed||!matches!(facing,1|-1){return None}
 let button=match event.key{11=>"Ranged",12=>"Magic",_=>return None};
 KeyCondition::from_xml_keys(&[(button,"Tap")],false)
  .matches_context(&event.snapshot,false,facing,true).then_some(event.key)
}
/// Physical subset of the native main event queue (+0x30).
/// The physical dispatcher (audit 47587656647) invokes distinct actor
/// delegates. The normal selector producer uses event codes 2 and 3;
/// neither uses the alternative flag or the deferred IntervalEnd queue.
/// Keep the port's owned event-time snapshot until the native condition
/// context is fully restored; it is not the native descriptor payload.
#[derive(Clone,Debug)]
pub(crate) struct NativePhysicalSelectorEvent{
 pub(crate) route:crate::original_key_buffer::NativeEventRoute,
 pub(crate) edge:crate::original_key_buffer::KeyEvent,
}
#[derive(Clone,Debug,Default)]
pub(crate) struct NativePhysicalEventQueue{
 main:Vec<NativePhysicalSelectorEvent>,
}
impl NativePhysicalEventQueue{
 pub(crate) fn push(&mut self,edge:crate::original_key_buffer::KeyEvent){
  use crate::original_key_buffer::{KeyEventKind,NativeEventProducerPath};
  let path=match edge.kind{
   KeyEventKind::Pressed=>NativeEventProducerPath::KeyPressedDefault,
   KeyEventKind::Released=>NativeEventProducerPath::KeyReleased,
  };
  self.main.push(NativePhysicalSelectorEvent{route:path.route(),edge});
 }
 pub(crate) fn clear(&mut self){self.main.clear();}
 pub(crate) fn vertical_double_kick(&self,facing:i32)->bool{
  use crate::original_key_buffer::{AdvancedAttack,source_advanced_attack_candidates};
  let mut found=false;
  for e in self.main.iter().filter(|e|e.route.code==2&&!e.route.event_flag&&matches!(e.edge.key,9..=12)){
   if e.edge.key!=10{return false}
   let rows=source_advanced_attack_candidates(&e.edge,facing);
   if rows.iter().any(|r|matches!(r,AdvancedAttack::DoubleSweep|AdvancedAttack::DoubleJumpKick)){found=true;}
  }
  found
 }
 pub(crate) fn has_combat_press(&self)->bool{
  self.main.iter().any(|e|e.route.code==2&&!e.route.event_flag&&matches!(e.edge.key,9..=12))
 }
 /// The unconsumed physical input queue, before selector batch capture.
 pub(crate) fn has_punch_press(&self)->bool{
  self.main.iter().any(|e|e.route.code==2&&!e.route.event_flag&&e.edge.key==9&&
   e.edge.kind==crate::original_key_buffer::KeyEventKind::Pressed)
 }
 #[cfg(test)] pub(crate) fn is_empty(&self)->bool{self.main.is_empty()}
 #[cfg(test)] pub(crate) fn pending(&self)->&[NativePhysicalSelectorEvent]{&self.main}
 /// Read the verified cardinal key subset and existing short-tap host bindings before draining.
 /// The Punch-before-Kick precedence is the existing port policy, not
 /// a recovered global XML priority or native equal-priority RNG.
 pub(crate) fn directional_action(&self,facing:f32)->Option<Move>{
  if !matches!(facing,1.0|-1.0){return None}
  self.main.iter().filter(|e|e.route.code==2&&!e.route.event_flag)
   .filter_map(|e|source_directional_move(&e.edge,facing as i32).or_else(||host_short_attack(&e.edge,facing as i32)))
   .min_by_key(|m|if matches!(m,Move::Kick|Move::JumpKick|Move::HighKick|Move::ShortJumpKick|Move::BackKick|Move::LowKick){1}else{0})
 }
 /// Resolve the verified two-Punch key subset using the live tick facing.
 /// Last matching press preserves the port's previous ordering policy;
 /// the original cross-family priority and tie arbitration are unverified.
 pub(crate) fn punch_sequence(&self,facing:f32)->Option<crate::original_key_buffer::PunchSequence>{
  if !matches!(facing,1.0|-1.0){return None}
  self.main.iter().filter(|e|e.route.code==2&&!e.route.event_flag)
   .filter_map(|e|crate::original_key_buffer::source_punch_sequence(&e.edge,facing as i32))
   .last()
 }
 pub(crate) fn throw_direction(&self,facing:f32)->Option<bool>{
  unique_source_throw_direction(self.main.iter()
   .filter(|e|e.route.code==2&&!e.route.event_flag).map(|e|&e.edge),facing)
 }
 /// Resolve the shared projectile key subset without consuming the batch;
 /// the ordinary/special dispatcher remains its sole owner.
 pub(crate) fn projectile_requests(&self,facing:f32)->(bool,bool){
  if !matches!(facing,1.0|-1.0){return (false,false)}
  let mut requests=(false,false);
  for e in self.main.iter().filter(|e|e.route.code==2&&!e.route.event_flag){
   match source_projectile_key_gate(&e.edge,facing as i32){
    Some(11)=>requests.0=true,
    Some(12)=>requests.1=true,
    _=>{},
   }
  }
  requests
 }
 pub(crate) fn take_main(&mut self)->Vec<NativePhysicalSelectorEvent>{std::mem::take(&mut self.main)}
}
pub(crate) fn retain_source_advanced_events(c:&mut Controls,events:&[crate::original_key_buffer::KeyEvent]){
 for event in events{c.native_advanced_events.push(event.clone());}
}
impl Controls{
 /// Physical gesture identity and its snapshot are captured in render
 /// input; relative movement and equipment locks use the live fixed tick.
 /// Dispatch the physical direction in the current fixed tick. A combat
 /// press in the same batch still takes precedence; no host settle wait.
 /// Native key records and their 15-tick sequence window are unchanged.
 pub(crate) fn settle_upper_touch(&mut self)->bool{
  use crate::original_stick::Sector;
  const CARDINAL_SETTLE_TICKS:u8=0;
  const DIAGONAL_SETTLE_TICKS:u8=0;
  let upper=|s|matches!(s,Sector::Up|Sector::UpRight|Sector::UpLeft);
  let combat=self.punch||self.kick||self.grab||self.magic||self.ranged||self.super_attack||self.double||self.native_directional_attack_wait.is_some()||
   self.native_advanced_events.main.iter().any(|e|e.route.code==2&&!e.route.event_flag&&matches!(e.edge.key,9..=12));
  if combat{
   self.native_upward_wait=None;
   if self.native_stick_gesture.as_ref().is_some_and(|(s,_)|upper(*s)){self.native_stick_gesture=None;}
   if self.wall_tap.is_some_and(|(s,_)|upper(s)){self.wall_tap=None;}
   return false
  }
  let direction=self.native_advanced_events.main.iter().rev()
   .find(|e|e.route.code==2&&!e.route.event_flag&&matches!(e.edge.key,1..=8)).map(|e|e.edge.key);
  let fresh=match direction{
   Some(1)=>Some(Sector::Up),Some(2)=>Some(Sector::UpRight),Some(8)=>Some(Sector::UpLeft),Some(5)=>Some(Sector::Down),
   _=>None,
  };
  if direction.is_some()&&fresh.is_none(){
   self.native_upward_wait=None;
   if self.native_stick_gesture.as_ref().is_some_and(|(s,_)|upper(*s)){self.native_stick_gesture=None;}
   if self.wall_tap.is_some_and(|(s,_)|upper(s)){self.wall_tap=None;}
  }
  if let Some(sector)=fresh{
   // Use only an actually accepted diagonal gesture, not a held-sector
   // reconstruction. A quick lift may precede the fixed tick.
   let keys=self.native_stick_gesture.take().and_then(|(s,k)|(s==sector).then_some(k));
   let ticks=if matches!(sector,Sector::Up|Sector::Down){CARDINAL_SETTLE_TICKS}else{DIAGONAL_SETTLE_TICKS};
   self.native_upward_wait=Some((sector,keys,ticks));
   if self.wall_tap.is_some_and(|(s,_)|upper(s)){self.wall_tap=None;}
  }
  if let Some((sector,keys,left))=self.native_upward_wait.take(){
   if left>1{self.native_upward_wait=Some((sector,keys,left-1));return true}
   if let Some(keys)=keys{
    self.native_stick_gesture=Some((sector,keys));
    self.wall_tap=Some((sector,false));
   }else if sector==Sector::Up{
    // Preserve a quick Up tap even if the finger was lifted while
    // waiting. This is a one-shot intent, not a held button replay.
    self.roll_tap=Some(Move::Jump);
   }else if sector==Sector::Down{
    self.roll_tap=Some(Move::Duck);
   }
  }
  false
 }
 /// Host touch accommodation: keep the first directional attack until
 /// a second accepted physical press or the native sequence deadline.
 /// Only directions with a known double-kick row are buffered for Kick.
 /// Movement-only horizontal taps never enter this buffer.
 pub(crate) fn buffer_directional_touch_attacks(&mut self,facing:i32){
  use crate::original_key_buffer::{KeyEventKind,SequenceMode,source_advanced_attack_candidates};
  // File tuning affects host input only, not the native sequence clock.
  self.native_touch_double_history=self.native_touch_double_history.and_then(|(key,dir,left)|(left>1).then_some((key,dir,left-1)));
  self.native_vertical_double_ready=None;
  // Use the accepted edge's direction even after the touch is lifted.
  // Neutral Punch is also an authored double-tap combination.
  let edges=self.native_advanced_events.take_main();
  let conflict=edges.iter().any(|e|e.route.code==2&&!e.route.event_flag&&matches!(e.edge.key,11|12))||
   (self.punch&&self.kick)||self.grab||self.magic||self.ranged||self.super_attack||(self.double&&self.native_punch_sequence.is_none());
  if conflict{
   self.native_directional_attack_wait=None;self.native_touch_double_history=None;
   self.native_advanced_events.main=edges;return
  }
  for mut event in edges{
   if event.edge.kind==KeyEventKind::Pressed&&matches!(event.edge.key,9|10){
    let key=event.edge.key;
    let directions:Vec<u8>=event.edge.snapshot.held.iter().copied().filter(|k|matches!(k,1..=8)).collect();
    if directions.len()<=1{
     let direction=directions.first().copied().unwrap_or(0);
     // Probe the authored double conditions without emitting a new edge.
     let mut probe=event.edge.clone();
     probe.snapshot.recent=vec![key,key];
     let supports_double=key==9||!source_advanced_attack_candidates(&probe,facing).is_empty();
     let (wait,history)=crate::physics::configured_melee_ticks(key,direction,facing);
     if supports_double{
      let remembered=self.native_touch_double_history.take().is_some_and(|(old,dir,_)|old==key&&dir==direction);
      self.native_touch_double_history=(history>0).then_some((key,direction,history));
      if let Some((first,previous,_))=self.native_directional_attack_wait.take(){
       if previous==direction&&first.key==key{
        event.edge.snapshot.recent=vec![key,key];
        event.edge.snapshot.mode=SequenceMode::Both;
        if key==10&&matches!(direction,1|5){self.native_vertical_double_ready=Some(direction);}
        self.native_advanced_events.main.push(event);
        continue
       }
       // A direction/button change is not a double. Preserve the earlier
       // physical event rather than silently dropping it.
       self.native_advanced_events.push(first);
       self.native_advanced_events.main.push(event);
       continue
      }
      if remembered||event.edge.snapshot.has_double_recent(key){
       // The earlier physical press may have been dispatched immediately.
       // Do not wait again; expose both real presses to the existing selector.
       if remembered{event.edge.snapshot.recent=vec![key,key];event.edge.snapshot.mode=SequenceMode::Both;}
       if key==10&&matches!(direction,1|5){self.native_vertical_double_ready=Some(direction);}
       self.native_advanced_events.main.push(event);
       continue
      }
      if wait>0{
       self.native_directional_attack_wait=Some((event.edge,direction,wait));
       continue
      }
      // Zero wait means immediate single dispatch, not loss of the
      // independently configured second-press history.
      self.native_advanced_events.main.push(event);
      continue
     }
     // A single-only kick can also be tuned, but never manufacture a
     // double move for a direction without an authored double rule.
     if wait>0{
      self.native_touch_double_history=None;
      if let Some((first,_,_))=self.native_directional_attack_wait.take(){self.native_advanced_events.push(first);}
      self.native_directional_attack_wait=Some((event.edge,direction,wait));
      continue
     }
    }
    self.native_touch_double_history=None;
    if let Some((first,_,_))=self.native_directional_attack_wait.take(){self.native_advanced_events.push(first);}
   }
   self.native_advanced_events.main.push(event);
  }
  if let Some((edge,direction,left))=self.native_directional_attack_wait.take(){
   if left>1{self.native_directional_attack_wait=Some((edge,direction,left-1));}
   else{self.native_advanced_events.push(edge);}
  }
 }
 /// Gameplay dispatch: arbitrate real presses in this fixed-tick batch,
 /// then immediately release a single press in every direction.
 /// Keep the independent touch double history for the next physical edge.
 pub(crate) fn dispatch_touch_attacks_immediately(&mut self,facing:i32){
  self.buffer_directional_touch_attacks(facing);
  self.flush_movement_followup_attack();
 }
 /// Real input gets the configured bounded first-press window,
 /// including horizontal dash handoffs. Zero wait remains immediate.
 /// Non-host selector probes and other immediate handoffs keep their path.
 pub(crate) fn dispatch_live_melee_combo(&mut self,facing:i32,immediate:bool){
  let physical=std::mem::take(&mut self.native_melee_combo_input);
  if !immediate&&(physical||self.native_directional_attack_wait.is_some()){
   self.buffer_directional_touch_attacks(facing);
  }else{
   self.dispatch_touch_attacks_immediately(facing);
  }
 }
 /// Preserve the original real press and its event-time direction.
 /// The normal double detection has already run, so a recognized
 /// double is not replaced by a single attack.
 /// The horizontal single strike must not wait for a possible second
 /// strike even if the actor already entered a step or an idle loop.
 /// The real first edge is still remembered for double recognition.
 pub(crate) fn flush_horizontal_attack_wait(&mut self){
  if self.native_directional_attack_wait.as_ref().is_some_and(|(_,dir,_)|matches!(dir,3|7)){
   self.flush_movement_followup_attack();
  }
 }
 pub(crate) fn flush_movement_followup_attack(&mut self){
  if let Some((edge,_,_))=self.native_directional_attack_wait.take(){
   self.native_advanced_events.push(edge);
  }
 }
 /// Buffer only an isolated real melee press while a roll is active.
 /// Releases still reach the selector. A fresh press/special always wins.
 /// The short lifetime prevents replay of an old attack after a long fall.
 pub(crate) fn retain_roll_followup(&mut self,rolling:bool,ready:bool,blocked:bool,facing:i32){
  self.retain_movement_followup(rolling,ready,false,blocked,facing);
 }
 /// Keep the real press through dash playback, including a press and
 /// release before the last pose. The gameplay dispatcher rearms a
 /// rejected probe for the next eligible tick without changing history.
 pub(crate) fn retain_movement_followup(&mut self,moving:bool,ready:bool,early:bool,blocked:bool,facing:i32){
  let special=self.grab||self.magic||self.ranged||self.super_attack||
   (self.punch&&self.kick)||self.native_advanced_events.main.iter().any(|e|e.route.code==2&&!e.route.event_flag&&matches!(e.edge.key,11|12));
  if blocked||special{self.native_roll_followup=None;self.native_dash_attack_probe=false;return}
  let mut presses=self.native_advanced_events.main.iter().filter(|e|e.route.code==2&&!e.route.event_flag&&matches!(e.edge.key,9|10));
  let mut fresh=presses.next().map(|e|e.edge.clone());
  // Keep the latest real same-button press during movement. The full
  // current batch still reaches native arbitration, with its snapshots.
  for press in presses{
   if !(moving||ready)||fresh.as_ref().is_none_or(|old|old.key!=press.edge.key){
    self.native_roll_followup=None;self.native_dash_attack_probe=false;return
   }
   fresh=Some(press.edge.clone());
  }
  if moving{
   if let Some(edge)=fresh{
    let ticks=crate::physics::configured_movement_attack_buffer_ticks();
    self.native_roll_followup=(ticks>0).then_some((edge,ticks));
    self.native_dash_attack_probe=early;
    return
   }
   self.native_roll_followup=self.native_roll_followup.take().and_then(|(edge,left)|(left>1).then_some((edge,left-1)));
   if early&&!self.native_dash_attack_probe{
    if let Some((edge,_))=self.native_roll_followup.as_ref(){
     self.native_advanced_events.push(edge.clone());
     self.native_dash_attack_probe=true;
    }
   }
   return
  }
  self.native_dash_attack_probe=false;
  let saved=self.native_roll_followup.take();
  if !ready{return}
  if let Some(edge)=fresh{
   // A real press may be rejected by the animator even on a free Move.
   // Preserve it until the dispatcher acknowledges the actual entry.
   let ticks=crate::physics::configured_movement_attack_retry_ticks();
   self.native_roll_followup=(ticks>0).then_some((edge,ticks));
   return
  }
  if let Some((edge,left))=saved{
   let retry=crate::physics::configured_movement_attack_retry_ticks();
   if left>1&&retry>0{self.native_roll_followup=Some((edge.clone(),(left-1).min(retry)));}
   use crate::original_key_buffer::{AdvancedAttack,source_advanced_attack_candidates};
   let rows=source_advanced_attack_candidates(&edge,facing);
   if rows.contains(&AdvancedAttack::DoubleJumpKick){self.native_vertical_double_ready=Some(1);}
   else if rows.contains(&AdvancedAttack::DoubleSweep){self.native_vertical_double_ready=Some(5);}
   self.native_advanced_events.push(edge);
  }
 }
 /// Only the gameplay dispatcher acknowledges a rejected dash probe.
 /// Called by the gameplay animation dispatcher only after actual entry.
 pub(crate) fn acknowledge_movement_followup(&mut self){
  self.native_roll_followup=None;self.native_dash_attack_probe=false;
 }
 pub(crate) fn retry_unadmitted_dash_attack(&mut self){
  if self.native_roll_followup.is_some(){self.native_dash_attack_probe=false;}
 }
 /// Host queue for an already recognized second physical press.
 /// Do not change the native key clock, invent a press or bypass a lock.
 pub(crate) fn remember_deferred_double(&mut self,facing:i32){
  use crate::original_key_buffer::{AdvancedAttack,KeyEventKind,source_advanced_attack_candidates,source_punch_sequence};
  let mut presses=self.native_physical_batch.iter().filter(|e|e.route.code==2&&!e.route.event_flag&&matches!(e.edge.key,9..=12));
  let Some(first)=presses.next()else{return};
  if first.edge.kind!=KeyEventKind::Pressed||!matches!(first.edge.key,9|10){return}
  // Two real same-button presses can arrive in one render update.
  // Keep the latest accepted snapshot; mixed combat buttons remain a conflict.
  let mut edge=&first.edge;
  for press in presses{
   if press.edge.kind!=KeyEventKind::Pressed||press.edge.key!=edge.key{return}
   edge=&press.edge;
  }
  let double=source_punch_sequence(edge,facing).is_some()||
   (edge.key==10&&source_advanced_attack_candidates(edge,facing).iter().any(|r|matches!(r,AdvancedAttack::DoubleJumpKick|AdvancedAttack::DoubleSweep)));
  let ticks=crate::physics::configured_deferred_double_ticks();
  if double&&ticks>0{self.native_deferred_double=Some((edge.clone(),facing,ticks));}
 }
 /// A new real attack or a hard state change cancels the queued intent.
 /// Dispatch once on the first free simulation tick, after touch buffering.
 pub(crate) fn resume_deferred_double(&mut self,ready:bool,cancel:bool,facing:i32){
  let Some((edge,old_facing,left))=self.native_deferred_double.take()else{return};
  if cancel||old_facing!=facing||self.native_advanced_events.has_combat_press()||
   self.native_directional_attack_wait.is_some(){return}
  if !ready{
   if left>1{self.native_deferred_double=Some((edge,old_facing,left-1));}
   return
  }
  use crate::original_key_buffer::{AdvancedAttack,source_advanced_attack_candidates};
  let rows=source_advanced_attack_candidates(&edge,facing);
  if rows.contains(&AdvancedAttack::DoubleJumpKick){self.native_vertical_double_ready=Some(1);}
  else if rows.contains(&AdvancedAttack::DoubleSweep){self.native_vertical_double_ready=Some(5);}
  self.native_advanced_events.push(edge);
 }
 pub(crate) fn resolve_fixed_tick_stick_gesture(&mut self,facing:f32,gatekeeper:bool){
  let Some((sector,keys))=self.native_stick_gesture.take()else{return};
  if !self.native_physical_commands_allowed(){return}
  let action=source_horizontal_double(&keys,sector,facing,gatekeeper)
   .or_else(||source_diagonal_tap(sector,facing));
  self.roll_tap=action.filter(|action|!gatekeeper||!matches!(action,Move::FrontFlip|Move::BackFlip));
 }
 /// Project the queued physical Keys before the existing paired-throw
 /// arbitration. Do not invent a priority versus Double/Super or change
 /// the native throw controller's eligibility/animation selection.
 pub(crate) fn resolve_fixed_tick_throw(&mut self,facing:f32,eligible:bool){
  if !eligible||!self.native_physical_commands_allowed(){return}
  if let Some(forward)=self.native_advanced_events.throw_direction(facing){
   self.grab=true;
   self.grab_direction=Some(if forward{Move::Forward}else{Move::Back});
  }
 }
 /// Project the physical spell/missile commands from the same event-time
 /// snapshots as ordinary attacks. Actual admission and resources are
 /// still handled by special::tick or tick_home_bag.
 pub(crate) fn resolve_fixed_tick_projectiles(&mut self,facing:f32){
  if !self.native_physical_commands_allowed(){return}
  let (ranged,magic)=self.native_advanced_events.projectile_requests(facing);
  self.ranged|=ranged;self.magic|=magic;
 }
 /// Actor initialization / virtual reset flag stores are separate from
 /// host touch capture and the unported remainder of actor reset.
 pub(crate) fn initialize_native_actor_input(&mut self){
  self.native_input_gate=Some(crate::original_key_buffer::NativePhysicalInputGate::new_actor());
  self.native_fight_start_sent=false;
  self.native_side_slot=crate::original_key_buffer::NativeSideSelectionSlot::default();
  self.native_owned_attack_holds=[false;2];
  self.host_round_capture_ended=false;
  self.host_round_capture_suspended=false;
 }
 /// Migration boundary: the existing ordinary-fight input system has
 /// passed its VS/intro guards. This is not a recovered Unity callback
 /// schedule. A later conditional stop must not be undone each update.
 pub(crate) fn begin_native_fight_capture(&mut self)->bool{
  if self.native_fight_start_sent||self.host_round_capture_ended||self.host_round_capture_suspended{return false}
  if self.native_input_gate.is_none(){self.initialize_native_actor_input();}
  let applied=self.apply_native_input_route(crate::original_key_buffer::NativePhysicalEnableRoute::FightStart,None);
  self.native_fight_start_sent=applied;
  applied
 }
 /// Unresolved modes retain their existing port behavior. A resolved
 /// disabled actor may not bypass the gate via legacy held flags.
 pub(crate) fn native_physical_commands_allowed(&self)->bool{
  !self.host_round_capture_ended&&!self.host_round_capture_suspended&&self.native_input_gate.map_or(true,|gate|gate.enabled())
 }
 /// Host pause is not a new actor, FightStart or native stop. Retain the
 /// input record buffer and prior touch/button capture so the first
 /// resumed sample can reconcile actual releases with its old state.
 /// No synthetic release or press is generated by entering pause.
 pub(crate) fn suspend_host_round_capture(&mut self){
  self.host_round_capture_suspended=true;
  self.clear_host_gameplay_latches();self.clear_host_selector_snapshots();
  self.exit=false;self.restart=false;self.switch=false;
 }
 pub(crate) fn resume_host_round_capture(&mut self){
  self.host_round_capture_suspended=false;
 }
 /// Port result boundary, not the native ConditionalStop broadcast.
 /// Discard port gameplay latches only; retain native actor records and
 /// navigation controls. In-flight projectiles and physics are untouched.
 pub(crate) fn end_round_capture(&mut self){
  self.host_round_capture_ended=true;
  self.native_side_slot=crate::original_key_buffer::NativeSideSelectionSlot::default();
  self.discard_blocked_host_commands();
 }
 /// Host latches are not the native actor key records. Drop rejected
 /// gameplay requests before the fixed tick, without advancing or
 /// clearing the native key history, and without touching navigation.
 pub(crate) fn discard_blocked_host_commands(&mut self){
  if self.native_physical_commands_allowed(){return}
  self.clear_host_gameplay_latches();
  if self.host_round_capture_ended{self.clear_host_selector_snapshots();}
 }
 /// Clear only derived port requests, never the source record buffer,
 /// physical touch ownership, combat capture or navigation flags.
 fn clear_host_gameplay_latches(&mut self){
  self.left=false;self.right=false;self.up=false;self.down=false;
  self.punch=false;self.kick=false;self.roll=false;self.grab=false;self.grab_direction=None;
  self.ranged=false;self.magic=false;self.double=false;self.super_attack=false;
  self.native_melee_combo_input=false;self.roll_tap=None;self.wall_tap=None;self.native_stick_gesture=None;self.native_upward_wait=None;self.native_dash_retry=None;self.native_punch_sequence=None;self.native_directional_attack_wait=None;self.native_vertical_double_ready=None;self.native_roll_followup=None;self.native_touch_double_history=None;self.native_deferred_double=None;self.native_dash_attack_probe=false;
  self.native_directional_attack=None;
  self.native_selected_ordinary_attack=None;self.native_selected_attack_entry=None;self.native_selected_attack_priority=None;self.native_special_tie_choice=None;self.native_special_tie_blocked=false;self.native_selected_projectile=None;
  self.native_owned_attack_holds=[false;2];
 }
 fn clear_host_selector_snapshots(&mut self){
  self.native_advanced_events.clear();
  self.native_physical_batch.clear();self.native_advanced_candidates.clear();self.native_weapon_priority_candidates.clear();
 }
 pub(crate) fn reset_native_actor_input_flag(&mut self)->bool{
  let Some(gate)=self.native_input_gate.as_mut()else{return false};
  gate.reset_actor_flag();
  true
 }
 /// Controller call-site adapter. An unresolved actor is never silently
 /// constructed or enabled; caller must resolve actor lifecycle first.
 /// All live physical callbacks share this actual history and gate.
 pub(crate) fn apply_native_input_route(&mut self,
  route:crate::original_key_buffer::NativePhysicalEnableRoute,
  stop:Option<crate::original_key_buffer::NativePhysicalStopContext>)->bool{
  let Some(gate)=self.native_input_gate.as_mut()else{return false};
  let applied=crate::original_key_buffer::apply_native_physical_enable_route(
   route,stop,gate,&mut self.stick_history,&mut self.native_alternate_key_gate);
  // The recovered enable call clears native key records even on repeated
  // enable. Old owned port snapshots must not restore cleared commands.
  // This invalidation concerns our adapter, not the native descriptor queue.
  if applied&&gate.enabled(){
   self.clear_host_gameplay_latches();
   self.clear_host_selector_snapshots();
  }
  applied
 }
}
/// Host-side chronological joystick capture. TouchInput does not
/// include native Unity callback timestamps; all events retain the
/// current fixed-tick clock. Keyboard sampling is still separate.
#[derive(Clone,Copy,Debug,Default)]
struct RawStickCapture{
 owner:Option<u64>,offset:Vec2,sector:crate::original_stick::Sector,position:Vec2,
}
type CombatTouchCapture=std::collections::BTreeMap<u64,crate::control_layout::ControlId>;
fn combat_slot(id:crate::control_layout::ControlId)->Option<usize>{
 use crate::control_layout::ControlId::*;
 match id{Punch=>Some(0),Kick=>Some(1),Ranged=>Some(2),Magic=>Some(3),_=>None}
}
fn combat_capture_down(capture:&CombatTouchCapture,keyboard:[bool;4])->[bool;4]{
 let mut down=keyboard;
 for &id in capture.values(){if let Some(slot)=combat_slot(id){down[slot]=true;}}
 down
}
fn replay_raw_combat_capture(c:&mut Controls,capture:&CombatTouchCapture,
 keyboard:[bool;4],out:&mut Vec<crate::original_key_buffer::KeyEvent>){
 let down=combat_capture_down(capture,keyboard);
 let events=feed_combat_history(c,down);
 retain_source_advanced_events(c,&events);out.extend(events);
 c.punch=down[0];c.kick=down[1];
}
/// Reconcile only missing release callbacks. An ID with chronological
/// raw evidence remains owned until its actual End/Cancel/Start event.
fn reconcile_missing_combat_releases(c:&mut Controls,capture:&mut CombatTouchCapture,active:&[u64],
 events:&[bevy::input::touch::TouchInput],window:Entity,keyboard:[bool;4],out:&mut Vec<crate::original_key_buffer::KeyEvent>){
 let count=capture.len();
 capture.retain(|id,_|active.contains(id)||events.iter().any(|e|e.window==window&&e.id==*id));
 if capture.len()!=count{replay_raw_combat_capture(c,capture,keyboard,out);}
}
fn replay_raw_physical_lifecycle(c:&mut Controls,events:&[bevy::input::touch::TouchInput],
 window:Entity,mut capture:RawStickCapture,scale:Vec2,rect:[f32;4],
 pick:impl Fn(Vec2)->Option<crate::control_layout::ControlId>,facing:f32,gatekeeper:bool,
 combat:&mut CombatTouchCapture,keyboard:[bool;4],combat_events:&mut Vec<crate::original_key_buffer::KeyEvent>)->Option<RawStickCapture>{
 use bevy::input::touch::TouchPhase;
 use crate::control_layout::ControlId as Id;
 use crate::original_stick::{self as stick,Sector};
 let local=|p:Vec2|(p/scale-crate::control_layout::center(rect))/Vec2::new(rect[2]*0.5,rect[3]*0.5);
 let mut handled=false;
 // The snapshot used for gesture admission must reflect the owner state
 // at this event, not the final held buttons of the render update.
 // Native enable clears key records, but the touch owner can remain
 // down. A combat-only raw batch previously skipped the sampled Stick
 // callback entirely, leaving the held direction absent from its press.
 // Reconcile the already captured sector before processing combat edges.
 // The native gate deduplicates an already registered direction.
 if capture.owner.is_some()&&capture.sector!=Sector::Neutral&&
    !c.stick_history.is_pressed(capture.sector as u8){
  let signals=c.stick_signals.drag(capture.sector);
  let keys=feed_live_stick_history(c,signals);
  retain_source_advanced_events(c,&keys);
 }
 let initial=combat_capture_down(combat,keyboard);
 let final_sample=(c.punch,c.kick);
 c.punch=initial[0];c.kick=initial[1];
 for event in events.iter().filter(|e|e.window==window){
  let previous=capture.owner;
  match event.phase{
   TouchPhase::Started=>{
    if combat.remove(&event.id).is_some(){
     replay_raw_combat_capture(c,combat,keyboard,combat_events);handled=true;
    }
    if previous==Some(event.id){
     let _=update_sampled_stick_capture(c,previous,None,false,Sector::Neutral);
     capture=RawStickCapture::default();handled=true;
    }
    let Some(id)=pick(event.position/scale)else{continue};
    if combat_slot(id).is_some(){
     combat.insert(event.id,id);
     replay_raw_combat_capture(c,combat,keyboard,combat_events);handled=true;continue;
    }
    if capture.owner.is_some()||id!=Id::Joystick{continue}
    let d=local(event.position);let offset=stick::begin(d);let d=d-offset;
    capture=RawStickCapture{owner:Some(event.id),offset,sector:stick::sector(d),position:d.clamp_length_max(1.)};
    let (signals,keys)=update_sampled_stick_capture(c,None,capture.owner,true,capture.sector);
    retain_sampled_stick_gesture(c,signals,keys,facing,gatekeeper);
    handled=true;
   }
   TouchPhase::Moved if previous==Some(event.id)=>{
    let d=local(event.position)-capture.offset;
    capture.sector=stick::sector(d);capture.position=d.clamp_length_max(1.);
    let (signals,keys)=update_sampled_stick_capture(c,previous,previous,false,capture.sector);
    retain_sampled_stick_gesture(c,signals,keys,facing,gatekeeper);
    handled=true;
   }
   TouchPhase::Ended|TouchPhase::Canceled=>{
    if combat.remove(&event.id).is_some(){
     replay_raw_combat_capture(c,combat,keyboard,combat_events);handled=true;
    }
    if previous==Some(event.id){
     let _=update_sampled_stick_capture(c,previous,None,false,Sector::Neutral);
     capture=RawStickCapture::default();handled=true;
    }
   }
   _=>{}
  }
 }
 c.punch=final_sample.0;c.kick=final_sample.1;
 handled.then_some(capture)
}
#[cfg(test)]
pub(crate) fn test_raw_horizontal_tap(c:&mut Controls,right:bool,button:Option<u8>,facing:f32){
 use bevy::input::touch::{TouchInput,TouchPhase};
 use crate::control_layout::ControlId as Id;
 let window=Entity::from_raw(1);
 let sample=|id,phase,x,y|TouchInput{id,window,phase,position:Vec2::new(x,y),force:None};
 let x=if right{90.}else{10.};
 let events=if button.is_some(){
  vec![sample(15,TouchPhase::Started,95.,10.),sample(15,TouchPhase::Ended,95.,10.)]
 }else{
  vec![sample(12,TouchPhase::Started,50.,50.),sample(12,TouchPhase::Moved,x,50.),sample(12,TouchPhase::Ended,x,50.)]
 };
 let _=replay_raw_physical_lifecycle(c,&events,window,RawStickCapture::default(),
  Vec2::splat(100.),[0.,0.,1.,1.],|p|if p.y<0.2{Some(if button==Some(10){Id::Kick}else{Id::Punch})}else{Some(Id::Joystick)},
  facing,false,&mut CombatTouchCapture::new(),[false;4],&mut vec![]);
 c.joystick_touch=None;c.punch=false;c.kick=false;c.left=false;c.right=false;
}
fn retain_sampled_stick_gesture(c:&mut Controls,
 signals:[Option<crate::original_stick::Signal>;2],
 key_events:Vec<crate::original_key_buffer::KeyEvent>,_facing:f32,_gatekeeper:bool){
 use crate::original_stick::Sector;
      // A fresh direction cancels an incompatible queued movement, but
      // the first tap of another same-direction pair must not erase a
      // repeat that has already been accepted by the fixed tick.
      if let Some((queued,facing,_))=c.native_dash_retry{
       let compatible=|key:u8|{
        use crate::original_stick::Sector::*;
        let relative=crate::original_key_buffer::snapshot_direction(key,facing<0.);
        match queued{
         Move::DoubleStepForward=>relative==Right as u8,
         Move::BackHandflip|Move::DashBackwards=>relative==Left as u8,
         Move::BackRoll=>relative==DownLeft as u8,
         Move::BackFlip=>relative==UpLeft as u8,
         _=>false,
        }
       };
       if key_events.iter().any(|e|e.kind==crate::original_key_buffer::KeyEventKind::Pressed&&matches!(e.key,1..=8)&&!compatible(e.key)){
        c.native_dash_retry=None;
       }
      }
       if let Some((entry,keys))=crate::original_stick::entered(signals)
        .filter(|_|!c.punch&&!c.kick)
        .and_then(|entry|key_events.into_iter().find(|e|e.kind==crate::original_key_buffer::KeyEventKind::Pressed&&e.key==entry as u8).map(|e|(entry,e.snapshot))){
        // Keep the physical sector and sequence evidence until the fixed
        // tick, where the actual fighter facing and wall position are known.
        // The accepted native event carries the original condition snapshot.
        // Do not turn a repeated Change or invalid key into a fresh Tap.
        let double=entry.horizontal()&&keys.has_double_recent(entry as u8);
        if matches!(entry,Sector::UpLeft|Sector::UpRight)||double{
          c.wall_tap=Some((entry,double));
        }
        if double||matches!(entry,Sector::UpLeft|Sector::UpRight|Sector::DownLeft|Sector::DownRight){
          c.native_stick_gesture=Some((entry,keys));
        }
      }
}
/// Reconcile the host's sampled touch owner with native Stick signals.
 /// This is a host adapter, not a reconstruction of Unity cancellation
 /// callbacks or sub-update OS event ordering. End the old capture first,
 /// including same-id reuse, and do not let an absent owner emit a tap.
 fn update_sampled_stick_capture(c:&mut Controls,previous:Option<u64>,
  current:Option<u64>,fresh:bool,sector:crate::original_stick::Sector)
  ->([Option<crate::original_stick::Signal>;2],Vec<crate::original_key_buffer::KeyEvent>){
  let signals=if current.is_none(){
   c.stick_signals.end()
  }else if fresh||previous!=current{
   let end=c.stick_signals.end();
   let released=feed_live_stick_history(c,end);
   retain_source_advanced_events(c,&released);
   c.stick_signals.begin(sector)
  }else{
   c.stick_signals.drag(sector)
  };
  let events=feed_live_stick_history(c,signals);
  retain_source_advanced_events(c,&events);
  (signals,events)
 }
/// Feed physical combat-button edges into the same history as Stick.
fn feed_combat_history(c:&mut Controls,down:[bool;4])->Vec<crate::original_key_buffer::KeyEvent>{
 // Until the controller lifecycle is mapped, None preserves the port's
 // current behavior. A resolved actor gate is shared by both adapters.
 let gate=crate::original_key_buffer::NativePhysicalInputGate::from_resolved_flag(c.native_physical_commands_allowed());
 let events=c.combat_button_edges.sample_gated(&mut c.stick_history,&gate,down,|_|true);
 c.native_melee_combo_input|=events.iter().any(|e|e.kind==crate::original_key_buffer::KeyEventKind::Pressed&&matches!(e.key,9|10));
 events
}
/// Translate source Stick callbacks to physical key-record identities.
 // The native release list is populated by End; this is not yet a
 // full KeyPressed/KeyReleased condition evaluator.
fn feed_stick_history(history:&mut crate::original_key_buffer::NativeKeyHistory,signals:[Option<crate::original_stick::Signal>;2])->Vec<crate::original_key_buffer::KeyEvent>{
 feed_stick_history_gated(history,&crate::original_key_buffer::NativePhysicalInputGate::from_resolved_flag(true),signals)
}
fn feed_stick_history_gated(history:&mut crate::original_key_buffer::NativeKeyHistory,gate:&crate::original_key_buffer::NativePhysicalInputGate,signals:[Option<crate::original_stick::Signal>;2])->Vec<crate::original_key_buffer::KeyEvent>{
 use crate::original_stick::Signal::*;
 signals.into_iter().flatten().filter_map(|signal|match signal{
   Begin(s)|Change(s)=>gate.press_event(history,s as u8,true),
   End(s)=>gate.release_event(history,s as u8),
 }).collect()
}
fn feed_live_stick_history(c:&mut Controls,signals:[Option<crate::original_stick::Signal>;2])->Vec<crate::original_key_buffer::KeyEvent>{
 let gate=crate::original_key_buffer::NativePhysicalInputGate::from_resolved_flag(c.native_physical_commands_allowed());
 feed_stick_history_gated(&mut c.stick_history,&gate,signals)
}
/// Restricted horizontal subset of original 2key conditions. Require
/// two newly accepted equal physical keys; a repeated Change is never
/// a new entry. The full native snapshot matcher (including release
/// and button combinations) is not claimed to be implemented here.
fn source_horizontal_double(history:&crate::original_key_buffer::Snapshot,
 sector:crate::original_stick::Sector,facing:f32,gatekeeper:bool)->Option<Move>{
 if !sector.horizontal()||!matches!(facing,1.0|-1.0){return None}
 // Match source conditions with their normal/mirrored required
 // snapshots instead of rotating the live input. The existing port
 // supplies fighter facing as the context sign; it does not yet
 // implement the original snapshot +0x2c flag or all XML conditions.
 use crate::original_key_buffer::KeyCondition;
 use crate::original_stick::Sector::{Right,Left};
 // Original XML Type/PressType strings resolved in audit 47560668168.
 let pair=|key:&str|KeyCondition::from_xml_keys(&[(key,"Tap"),(key,"Tap")],false);
 let forward=pair("Forward").matches_context(history,false,facing as i32,true);
 let backward=pair("Back").matches_context(history,false,facing as i32,true);
 let relative=crate::original_key_buffer::snapshot_direction(sector as u8,facing<0.);
 if !(forward&&relative==Right as u8||backward&&relative==Left as u8){return None}
 Some(if forward{Move::DoubleStepForward}else if gatekeeper{Move::DashBackwards}else{Move::BackHandflip})
}
/// Original moves.xml defines four distinct single diagonal Tap gestures.
/// Convert the physical sector relative to the fighter, never the screen.
/// The existing fixed-tick latch consumes each event exactly once.
fn source_diagonal_tap(sector:crate::original_stick::Sector,facing:f32)->Option<Move>{
 use crate::original_stick::Sector::*;
 if !facing.is_finite()||facing==0.{return None;}
 match sector{
  UpRight=>Some(if facing>0.{Move::FrontFlip}else{Move::BackFlip}),
  UpLeft=>Some(if facing>0.{Move::BackFlip}else{Move::FrontFlip}),
  DownRight=>Some(if facing>0.{Move::Roll}else{Move::BackRoll}),
  DownLeft=>Some(if facing>0.{Move::BackRoll}else{Move::Roll}),
  _=>None,
 }
}
#[cfg(test)]mod source_diagonal_tap_tests{
 use super::*;
 use crate::original_stick::Sector::*;
 #[test]fn throw_direction_uses_the_accepted_press_snapshot_not_final_stick_sector(){
  use crate::original_key_buffer::NativeKeyHistory;
  let mut h=NativeKeyHistory::default();
  let _=h.press_event(3);
  let forward=h.press_event(9).unwrap();
  let _=h.release_event(9);let _=h.release_event(3);
  let _=h.press_event(7);
  assert!(!h.is_pressed(3)&&h.is_pressed(7)&&!h.is_pressed(9));
  assert_eq!(unique_source_throw_direction(&[forward.clone()],1.),Some(true));
  assert_eq!(unique_source_throw_direction(&[forward.clone()],-1.),Some(false));
  let back=h.press_event(9).unwrap();
  assert_eq!(unique_source_throw_direction(&[back.clone()],1.),Some(false));
  assert_eq!(unique_source_throw_direction(&[forward.clone(),back],1.),None);
  assert_eq!(unique_source_throw_direction(&[forward],0.),None);
  assert_eq!(unique_source_throw_direction(&[],1.),None);
 }
 #[test]fn projectile_requests_use_accepted_tap_snapshots_and_one_fixed_batch(){
  use crate::original_key_buffer::{NativeKeyHistory,KeyEvent,KeyEventKind,Snapshot};
  let mut c=Controls::default();
  let mut h=NativeKeyHistory::default();
  let _=h.press_event(3);
  let ranged=h.press_event(11).unwrap();
  let _=h.release_event(11);
  let _=h.release_event(3);
  let magic=h.press_event(12).unwrap();
  let _=h.release_event(12);
  for facing in [1,-1]{
   assert_eq!(source_projectile_key_gate(&ranged,facing),Some(11));
   assert_eq!(source_projectile_key_gate(&magic,facing),Some(12));
   assert_eq!(source_projectile_key_gate(&KeyEvent{kind:KeyEventKind::Released,..ranged.clone()},facing),None);
   assert_eq!(source_projectile_key_gate(&KeyEvent{kind:KeyEventKind::Pressed,key:11,snapshot:Snapshot::default()},facing),None);
   assert_eq!(source_projectile_key_gate(&KeyEvent{kind:KeyEventKind::Pressed,key:9,snapshot:magic.snapshot.clone()},facing),None);
  }
  assert_eq!(source_projectile_key_gate(&magic,0),None);
  c.native_advanced_events.push(ranged);
  c.native_advanced_events.push(magic);
  assert!(!c.ranged&&!c.magic);
  c.resolve_fixed_tick_projectiles(0.);
  assert!(!c.ranged&&!c.magic);
  c.resolve_fixed_tick_projectiles(-1.);
  assert!(std::mem::take(&mut c.ranged)&&std::mem::take(&mut c.magic));
  assert_eq!(c.native_advanced_events.take_main().len(),2);
  c.resolve_fixed_tick_projectiles(-1.);
  assert!(!c.ranged&&!c.magic);
  let mut h=NativeKeyHistory::default();
  c.native_advanced_events.push(h.press_event(11).unwrap());
  c.suspend_host_round_capture();
  c.resolve_fixed_tick_projectiles(1.);
  assert!(!c.ranged&&!c.magic);
 }
 #[test]fn queued_throw_resolves_live_facing_and_preserves_existing_arbitration(){
  use crate::original_key_buffer::{NativeKeyHistory,KeyEventKind,PunchSequence};
  let mut h=NativeKeyHistory::default();
  h.press_event(3);
  let first=h.press_event(9).unwrap();
  h.release_event(9);
  let second=h.press_event(9).unwrap();
  h.release_event(9);h.release_event(3);
  let mut c=Controls::default();
  c.native_advanced_events.push(first.clone());
  c.native_advanced_events.push(second.clone());
  assert!(!c.grab);
  c.resolve_fixed_tick_throw(-1.,false);
  assert!(!c.grab);
  c.resolve_fixed_tick_throw(-1.,true);
  assert!(c.grab);
  assert_eq!(c.grab_direction,Some(Move::Back));
  // Existing port arbitration consumes grab before ordinary attacks.
  // Both projections read the same batch, without inventing XML priority.
  assert_eq!(c.native_advanced_events.punch_sequence(-1.),Some(PunchSequence::Double));
  assert!(std::mem::take(&mut c.grab));
  assert_eq!(c.grab_direction.take(),Some(Move::Back));
  let _=c.native_advanced_events.take_main();
  c.resolve_fixed_tick_throw(1.,true);
  assert!(!c.grab&&c.grab_direction.is_none());
  c.native_advanced_events.push(crate::original_key_buffer::KeyEvent{
   kind:KeyEventKind::Released,..second
  });
  c.resolve_fixed_tick_throw(1.,true);
  assert!(!c.grab);
  c.native_advanced_events.push(first);
  c.suspend_host_round_capture();
  c.resolve_fixed_tick_throw(1.,true);
  assert!(!c.grab&&c.grab_direction.is_none());
 }
 #[test]fn rapid_taps_and_missing_release_are_reconciled_for_all_four_buttons(){
  use bevy::input::touch::{TouchInput,TouchPhase};
  use crate::control_layout::ControlId as Id;
  use crate::original_key_buffer::KeyEventKind;
  let window=Entity::from_raw(1);
  let sample=|id,phase|TouchInput{id,window,phase,position:Vec2::new(95.,10.),force:None};
  for (slot,button) in [Id::Punch,Id::Kick,Id::Ranged,Id::Magic].into_iter().enumerate(){
   let key=9+slot as u8;
   let mut c=Controls::default();let mut buttons=CombatTouchCapture::new();let mut combat=vec![];
   let _=replay_raw_physical_lifecycle(&mut c,&[sample(10,TouchPhase::Started)],window,RawStickCapture::default(),
    Vec2::splat(100.),[0.,0.,1.,1.],|_|Some(button),1.,false,&mut buttons,[false;4],&mut combat);
   // Finger 10 vanished without its End event. New finger 11 taps
   // before the next fixed tick, then the same ID is used again.
   let events=[sample(11,TouchPhase::Started),sample(11,TouchPhase::Ended),sample(11,TouchPhase::Started),sample(11,TouchPhase::Canceled)];
   reconcile_missing_combat_releases(&mut c,&mut buttons,&[],&events,window,[false;4],&mut combat);
   let _=replay_raw_physical_lifecycle(&mut c,&events,window,RawStickCapture::default(),
    Vec2::splat(100.),[0.,0.,1.,1.],|_|Some(button),1.,false,&mut buttons,[false;4],&mut combat);
   let presses:Vec<_>=combat.iter().filter(|e|e.kind==KeyEventKind::Pressed).collect();
   assert_eq!(presses.len(),3,"button {key}");
   assert!(presses.iter().all(|e|e.key==key));
   assert!(presses[1].snapshot.has_double_recent(key));
   assert!(buttons.is_empty()&&!c.stick_history.is_pressed(key));
   assert!(feed_combat_history(&mut c,[false;4]).is_empty());
  }
 }
 #[test]fn raw_combat_and_stick_edges_keep_actual_touch_order(){
  use bevy::input::touch::{TouchInput,TouchPhase};
  use crate::control_layout::ControlId as Id;
  let window=Entity::from_raw(1);
  let sample=|id,phase,x,y|TouchInput{id,window,phase,position:Vec2::new(x,y),force:None};
  let events=[
   sample(12,TouchPhase::Started,50.,50.),
   sample(12,TouchPhase::Moved,90.,50.),
   sample(15,TouchPhase::Started,95.,10.),
   sample(12,TouchPhase::Moved,10.,50.),
   sample(15,TouchPhase::Ended,95.,10.),
   sample(16,TouchPhase::Started,95.,10.),
   sample(16,TouchPhase::Ended,95.,10.),
   sample(12,TouchPhase::Ended,10.,50.),
  ];
  let mut c=Controls::default();let mut buttons=CombatTouchCapture::new();let mut combat=vec![];
  let raw=replay_raw_physical_lifecycle(&mut c,&events,window,RawStickCapture::default(),
   Vec2::splat(100.),[0.,0.,1.,1.],|p|Some(if p.y<0.2{Id::Punch}else{Id::Joystick}),
   1.,false,&mut buttons,[false;4],&mut combat).unwrap();
  assert!(raw.owner.is_none()&&buttons.is_empty());
  let presses=c.native_advanced_events.pending().iter().filter(|e|e.route.code==2).map(|e|e.edge.key).collect::<Vec<_>>();
  assert_eq!(presses,vec![3,9,7,9]);
  assert_eq!(combat.iter().filter(|e|e.kind==crate::original_key_buffer::KeyEventKind::Pressed).count(),2);
  assert!(!c.stick_history.is_pressed(3)&&!c.stick_history.is_pressed(7)&&!c.stick_history.is_pressed(9));
  assert!(feed_combat_history(&mut c,[false;4]).is_empty());
 }
 #[test]fn raw_touch_lifecycle_retains_short_gesture_and_ignores_other_fingers(){
  use bevy::input::touch::{TouchInput,TouchPhase};
  let window=Entity::from_raw(1);let other=Entity::from_raw(2);
  let sample=|id,window,phase,x,y|TouchInput{id,window,phase,position:Vec2::new(x,y),force:None};
  let events=[
   sample(12,window,TouchPhase::Started,50.,50.),
   sample(99,window,TouchPhase::Started,50.,50.),
   sample(12,window,TouchPhase::Moved,90.,50.),
   sample(99,window,TouchPhase::Moved,50.,10.),
   sample(12,other,TouchPhase::Moved,50.,10.),
   sample(12,window,TouchPhase::Moved,10.,50.),
   sample(12,window,TouchPhase::Moved,90.,50.),
   sample(12,window,TouchPhase::Ended,90.,50.),
   sample(99,window,TouchPhase::Moved,50.,10.),
  ];
  let mut c=Controls::default();
  let final_capture=replay_raw_physical_lifecycle(&mut c,&events,window,RawStickCapture::default(),
   Vec2::splat(100.),[0.,0.,1.,1.],|_|Some(crate::control_layout::ControlId::Joystick),1.,false,
   &mut CombatTouchCapture::new(),[false;4],&mut vec![]).unwrap();
  assert!(final_capture.owner.is_none());
  assert_eq!(final_capture.sector,Neutral);
  assert_eq!(c.native_advanced_events.pending().iter().map(|e|e.edge.key).collect::<Vec<_>>(),vec![3,7,3]);
  assert!(!c.stick_history.is_pressed(3)&&!c.stick_history.is_pressed(7));
 }
 #[test]fn raw_cancel_then_reused_id_has_a_fresh_offset_and_no_stale_owner(){
  use bevy::input::touch::{TouchInput,TouchPhase};
  let window=Entity::from_raw(1);
  let sample=|phase,x,y|TouchInput{id:12,window,phase,position:Vec2::new(x,y),force:None};
  let events=[
   sample(TouchPhase::Started,50.,50.),sample(TouchPhase::Moved,90.,50.),
   sample(TouchPhase::Canceled,90.,50.),
   sample(TouchPhase::Started,50.,50.),sample(TouchPhase::Moved,10.,50.),
  ];
  let mut c=Controls::default();
  let final_capture=replay_raw_physical_lifecycle(&mut c,&events,window,RawStickCapture::default(),
   Vec2::splat(100.),[0.,0.,1.,1.],|_|Some(crate::control_layout::ControlId::Joystick),1.,false,
   &mut CombatTouchCapture::new(),[false;4],&mut vec![]).unwrap();
  assert_eq!(final_capture.owner,Some(12));assert_eq!(final_capture.sector,Left);
  assert!(!c.stick_history.is_pressed(3)&&c.stick_history.is_pressed(7));
  assert_eq!(c.native_advanced_events.pending().iter().map(|e|e.edge.key).collect::<Vec<_>>(),vec![3,7]);
 }
 #[test]fn sampled_touch_disappearance_ends_once_without_a_new_tap(){
  use crate::original_stick::{Signal,entered};
  let mut c=Controls::default();
  let (signals,events)=update_sampled_stick_capture(&mut c,None,Some(12),true,Right);
  assert_eq!(entered(signals),Some(Right));assert_eq!(events.len(),1);
  let (signals,events)=update_sampled_stick_capture(&mut c,Some(12),None,false,Neutral);
  assert_eq!(signals,[Some(Signal::End(Right)),None]);assert!(events.is_empty());
  assert!(!c.stick_history.is_pressed(3));
  let (signals,events)=update_sampled_stick_capture(&mut c,None,None,false,Neutral);
  assert_eq!(signals,[None,None]);assert!(events.is_empty());
  assert_eq!(c.native_advanced_events.pending().len(),1);
 }
 #[test]fn sampled_owner_replacement_and_same_id_reuse_end_before_begin(){
  use crate::original_stick::{Signal,entered};
  let mut c=Controls::default();
  let _=update_sampled_stick_capture(&mut c,None,Some(12),true,Right);
  for _ in 0..16{let _=c.stick_history.advance();}
  let (signals,events)=update_sampled_stick_capture(&mut c,Some(12),Some(18),true,Left);
  assert_eq!(signals,[Some(Signal::Begin(Left)),None]);
  assert_eq!(events.len(),1);assert!(!c.stick_history.is_pressed(3));
  assert_eq!(c.native_advanced_events.pending().iter().map(|e|(e.route.code,e.edge.key)).collect::<Vec<_>>(),vec![(2,3),(3,3),(2,7)]);
  let (signals,events)=update_sampled_stick_capture(&mut c,Some(18),Some(18),false,Left);
  assert!(entered(signals).is_none());assert!(events.is_empty());
  let (signals,events)=update_sampled_stick_capture(&mut c,Some(18),Some(18),true,Up);
  assert_eq!(entered(signals),Some(Up));assert_eq!(events.len(),1);
  assert!(!c.stick_history.is_pressed(7));assert!(c.stick_history.is_pressed(1));
 }
 #[test]fn pause_resume_preserves_actor_gate_and_reconciles_real_release(){
  let mut c=Controls::default();c.initialize_native_actor_input();
  assert!(c.begin_native_fight_capture());
  let first=c.stick_signals.begin(Right);
  let events=feed_live_stick_history(&mut c,first);
  retain_source_advanced_events(&mut c,&events);
  let events=feed_combat_history(&mut c,[true,false,false,false]);
  retain_source_advanced_events(&mut c,&events);
  c.right=true;c.punch=true;c.exit=true;
  let before=c.stick_history.snapshot().clone();
  let ages=c.stick_history.ages();
  c.suspend_host_round_capture();c.suspend_host_round_capture();
  assert!(!c.native_physical_commands_allowed());
  assert!(c.native_input_gate.unwrap().enabled()&&c.native_fight_start_sent);
  assert_eq!(c.stick_history.snapshot(),&before);
  assert_eq!(c.stick_history.ages(),ages);
  assert!(c.native_advanced_events.is_empty());
  assert!(!c.right&&!c.punch&&!c.exit);
  assert!(!c.begin_native_fight_capture());
  c.resume_host_round_capture();
  assert!(c.native_physical_commands_allowed());
  assert!(!c.begin_native_fight_capture());
  assert!(feed_combat_history(&mut c,[true,false,false,false]).is_empty());
  let held=c.stick_signals.drag(Right);
  assert!(feed_live_stick_history(&mut c,held).is_empty());
  let end=c.stick_signals.end();
  let _=feed_live_stick_history(&mut c,end);
  let _=feed_combat_history(&mut c,[false;4]);
  assert!(!c.stick_history.is_pressed(3)&&!c.stick_history.is_pressed(9));
  assert_eq!(feed_combat_history(&mut c,[true,false,false,false]).len(),1);
  c.end_round_capture();c.suspend_host_round_capture();c.resume_host_round_capture();
  assert!(!c.native_physical_commands_allowed());
 }
 #[test]fn repeated_native_enable_invalidates_old_host_commands_but_not_touch_capture(){
  use crate::original_key_buffer::NativePhysicalEnableRoute::*;
  let mut c=Controls::default();c.initialize_native_actor_input();
  assert!(c.begin_native_fight_capture());
  let first=c.stick_signals.begin(Right);
  let events=feed_live_stick_history(&mut c,first);
  retain_source_advanced_events(&mut c,&events);
  let events=feed_combat_history(&mut c,[true,false,false,false]);
  retain_source_advanced_events(&mut c,&events);
  c.native_physical_batch=c.native_advanced_events.pending().to_vec();
  c.native_advanced_candidates.push((events[0].clone(),None));
  c.right=true;c.punch=true;c.magic=true;c.roll_tap=Some(Move::Roll);c.exit=true;
  assert_eq!(c.native_advanced_events.pending().len(),2);
  assert!(c.apply_native_input_route(ControllerEnable,None));
  assert!(c.native_advanced_events.is_empty());
  assert!(c.native_physical_batch.is_empty()&&c.native_advanced_candidates.is_empty());
  assert!(!c.right&&!c.punch&&!c.magic&&c.roll_tap.is_none()&&c.exit);
  assert!(!c.stick_history.is_pressed(3)&&!c.stick_history.is_pressed(9));
  assert!(feed_combat_history(&mut c,[true,false,false,false]).is_empty());
  let next=c.stick_signals.drag(Right);
  let events=feed_live_stick_history(&mut c,next);
  assert_eq!(events.len(),1);assert_eq!(events[0].key,3);
  assert!(feed_combat_history(&mut c,[false;4]).is_empty());
  assert_eq!(feed_combat_history(&mut c,[true,false,false,false]).len(),1);
 }
 #[test]fn blocked_host_special_requests_are_discarded_without_replaying_or_clearing_native_history(){
  let mut c=Controls::default();c.initialize_native_actor_input();
  assert!(c.begin_native_fight_capture());
  let first=c.stick_signals.begin(Right);
  let events=feed_live_stick_history(&mut c,first);
  retain_source_advanced_events(&mut c,&events);
  c.magic=true;c.ranged=true;c.grab=true;c.grab_direction=Some(Move::Forward);
  c.discard_blocked_host_commands();
  assert!(c.magic&&c.ranged&&c.grab);
  assert!(c.reset_native_actor_input_flag());
  c.exit=true;c.restart=true;
  c.discard_blocked_host_commands();
  assert!(!c.magic&&!c.ranged&&!c.grab&&c.grab_direction.is_none());
  assert!(c.exit&&c.restart);
  assert!(c.stick_history.is_pressed(3));
  assert_eq!(c.native_advanced_events.pending().len(),1);
  c.end_round_capture();
  assert!(c.native_advanced_events.is_empty());
 }
 #[test]fn committed_round_result_stops_host_commands_without_inventing_native_stop(){
  let mut c=Controls::default();c.initialize_native_actor_input();
  assert!(c.begin_native_fight_capture());
  let first=c.stick_signals.begin(Right);
  assert_eq!(feed_live_stick_history(&mut c,first).len(),1);
  c.right=true;c.punch=true;c.magic=true;c.ranged=true;c.grab=true;c.exit=true;
  c.end_round_capture();
  assert!(!c.native_physical_commands_allowed());
  assert!(c.native_input_gate.unwrap().enabled());
  assert!(c.stick_history.is_pressed(3));
  assert!(!c.right&&!c.punch&&!c.magic&&!c.ranged&&!c.grab&&c.exit);
  assert!(!c.begin_native_fight_capture());
  let change=c.stick_signals.drag(Left);
  assert!(feed_live_stick_history(&mut c,change).is_empty());
  assert!(feed_combat_history(&mut c,[true,false,false,false]).is_empty());
  c.initialize_native_actor_input();
  assert!(c.begin_native_fight_capture());
  assert!(!c.stick_history.is_pressed(3));
 }
 #[test]fn resolved_gate_blocks_legacy_command_admission_without_resetting_records(){
  let mut c=Controls::default();
  assert!(c.native_physical_commands_allowed());
  c.initialize_native_actor_input();
  assert!(!c.native_physical_commands_allowed());
  assert!(c.begin_native_fight_capture());
  assert!(c.native_physical_commands_allowed());
  let first=c.stick_signals.begin(Right);
  assert_eq!(feed_live_stick_history(&mut c,first).len(),1);
  c.right=true;c.punch=true;
  assert!(c.reset_native_actor_input_flag());
  assert!(!c.native_physical_commands_allowed());
  assert!(c.stick_history.is_pressed(3));
  assert!(c.right&&c.punch);
 }
 #[test]fn fight_capture_boundary_broadcasts_once_and_preserves_a_later_stop(){
  use crate::original_key_buffer::NativePhysicalEnableRoute::*;
  let mut c=Controls::default();
  c.initialize_native_actor_input();
  assert!(!c.native_input_gate.unwrap().enabled());
  assert!(c.begin_native_fight_capture());
  let first=c.stick_signals.begin(Right);
  assert_eq!(feed_live_stick_history(&mut c,first).len(),1);
  assert!(!c.begin_native_fight_capture());
  assert!(c.stick_history.is_pressed(3));
  assert!(c.reset_native_actor_input_flag());
  assert!(!c.begin_native_fight_capture());
  assert!(!c.native_input_gate.unwrap().enabled());
  c.initialize_native_actor_input();
  assert!(c.begin_native_fight_capture());
  assert!(!c.stick_history.is_pressed(3));
  assert!(c.native_input_gate.unwrap().enabled());
  assert!(c.apply_native_input_route(ControllerEnable,None));
  let mut fresh=Controls::default();
  assert!(fresh.begin_native_fight_capture());
 }
 #[test]fn resolved_controller_route_updates_the_live_capture_history(){
  use crate::original_key_buffer::{NativePhysicalEnableRoute::*,NativePhysicalStopContext};
  let mut c=Controls::default();
  assert!(!c.apply_native_input_route(FightStart,None));
  assert!(c.native_input_gate.is_none());
  c.initialize_native_actor_input();
  let first=c.stick_signals.begin(Right);
  assert!(feed_live_stick_history(&mut c,first).is_empty());
  assert!(feed_combat_history(&mut c,[true,false,false,false]).is_empty());
  assert!(c.apply_native_input_route(FightStart,None));
  let drag=c.stick_signals.drag(Right);
  assert_eq!(feed_live_stick_history(&mut c,drag).len(),1);
  assert!(feed_combat_history(&mut c,[true,false,false,false]).is_empty());
  assert!(!c.apply_native_input_route(ConditionalStop,None));
  assert!(c.stick_history.is_pressed(3));
  assert!(c.apply_native_input_route(ControllerEnable,None));
  assert!(!c.stick_history.is_pressed(3));
  let drag=c.stick_signals.drag(Left);
  assert_eq!(feed_live_stick_history(&mut c,drag).len(),1);
  let stop=NativePhysicalStopContext{
   controller_8a:false,field_30_value_18_nonzero:true,field_58_flag_20:true,
   descriptor_98_flag_10e:false,descriptor_a0_flag_10e:false,
   auxiliary_d0_present:false,prefight_unity_present:true,prefight_timeout:true,
  };
  assert!(c.apply_native_input_route(ConditionalStop,Some(stop)));
  assert!(c.stick_history.is_pressed(7));
  let end=c.stick_signals.end();
  assert!(feed_live_stick_history(&mut c,end).is_empty());
  assert!(c.reset_native_actor_input_flag());
  assert!(c.apply_native_input_route(FightStart,None));
  assert!(!c.stick_history.is_pressed(7));
  assert!(feed_combat_history(&mut c,[true,false,false,false]).is_empty());
  assert!(feed_combat_history(&mut c,[false;4]).is_empty());
  assert_eq!(feed_combat_history(&mut c,[true,false,false,false]).len(),1);
 }
 #[test]fn resolved_actor_gate_is_shared_by_live_stick_and_combat_capture(){
  use crate::original_key_buffer::{NativePhysicalInputGate,NativeAlternateKeyGate,KeyEventKind};
  let mut c=Controls::default();
  let mut gate=NativePhysicalInputGate::from_resolved_flag(false);
  let mut alternate=NativeAlternateKeyGate::default();
  c.native_input_gate=Some(gate);
  let first=c.stick_signals.begin(Right);
  assert!(feed_live_stick_history(&mut c,first).is_empty());
  assert!(feed_combat_history(&mut c,[true,false,false,false]).is_empty());
  assert!(c.stick_history.recent().is_empty());
  gate.set_enabled(true,&mut c.stick_history,&mut alternate);
  c.native_input_gate=Some(gate);
  // Stick.OnDrag emits Change even in the same sector. The actor
  // buffer cleared on enable accepts the next real callback once.
  // This is distinct from a synthetic press on enable or a held button.
  assert!(c.stick_history.recent().is_empty());
  let held=c.stick_signals.drag(Right);
  let events=feed_live_stick_history(&mut c,held);
  assert_eq!(events.len(),1);
  assert_eq!((events[0].kind,events[0].key),(KeyEventKind::Pressed,3));
  assert_eq!(events[0].snapshot.held,vec![3]);
  let repeated=c.stick_signals.drag(Right);
  assert!(feed_live_stick_history(&mut c,repeated).is_empty());
  assert!(feed_combat_history(&mut c,[true,false,false,false]).is_empty());
  let change=c.stick_signals.drag(Left);
  let events=feed_live_stick_history(&mut c,change);
  assert_eq!(events.len(),1);
  assert_eq!((events[0].kind,events[0].key),(KeyEventKind::Pressed,7));
  assert_eq!(events[0].snapshot.held,vec![7]);
  assert!(!c.stick_history.is_pressed(3));
  feed_combat_history(&mut c,[false;4]);
  let events=feed_combat_history(&mut c,[true,false,false,false]);
  assert_eq!(events.len(),1);
  assert_eq!(events[0].snapshot.held,vec![7,9]);
  gate.set_enabled(false,&mut c.stick_history,&mut alternate);
  c.native_input_gate=Some(gate);
  let end=c.stick_signals.end();
  assert!(feed_live_stick_history(&mut c,end).is_empty());
  assert!(feed_combat_history(&mut c,[false;4]).is_empty());
  assert!(c.stick_history.is_pressed(7)&&c.stick_history.is_pressed(9));
 }
 #[test]fn combat_buttons_and_live_stick_callbacks_share_one_history(){
  use crate::original_key_buffer::{KeyCondition,KeyEventKind};
  let mut c=Controls::default();
  let first=c.stick_signals.begin(Right);feed_stick_history(&mut c.stick_history,first);
  for _ in 0..16{c.stick_history.advance();}
  let events=feed_combat_history(&mut c,[true,false,false,false]);
  assert_eq!(events.len(),1);
  assert_eq!((events[0].kind,events[0].key),(KeyEventKind::Pressed,9));
  let rule=KeyCondition::from_xml_keys(&[("Forward","Hold"),("Punch","Tap")],false);
  assert!(rule.matches_context(&events[0].snapshot,false,1,true));
  assert!(crate::original_key_buffer::source_throw_key_gate(&events[0],1));
  assert!(feed_combat_history(&mut c,[true,false,false,false]).is_empty());
  // One-shot gameplay flags can clear while the physical button is held.
  c.ranged=true;
  let ranged=feed_combat_history(&mut c,[true,false,true,false]);
  assert_eq!(ranged[0].key,11);
  c.ranged=false;
  assert!(feed_combat_history(&mut c,[true,false,true,false]).is_empty());
  assert!(c.stick_history.is_pressed(11));
  for _ in 0..16{c.stick_history.advance();}
  let released=feed_combat_history(&mut c,[true,false,false,false]);
  assert_eq!((released[0].kind,released[0].key),(KeyEventKind::Released,11));
  assert!(!c.stick_history.is_pressed(11));
 }
 #[test]fn live_touch_signals_feed_original_key_history_without_duplicate_press(){
  let mut c=Controls::default();
  let first=c.stick_signals.begin(Right);feed_stick_history(&mut c.stick_history,first);
  c.stick_history.advance();
  let held=c.stick_signals.drag(Right);feed_stick_history(&mut c.stick_history,held);
  assert_eq!(c.stick_history.recent(),&[3]);
  let center=c.stick_signals.drag(Neutral);feed_stick_history(&mut c.stick_history,center);
  assert!(!c.stick_history.is_pressed(3));
  let second=c.stick_signals.drag(Right);feed_stick_history(&mut c.stick_history,second);
  assert_eq!(c.stick_history.recent(),&[3,3]);
  let end=c.stick_signals.end();feed_stick_history(&mut c.stick_history,end);
  assert!(!c.stick_history.is_pressed(3));
  for _ in 0..16{c.stick_history.advance();}
  assert!(c.stick_history.recent().is_empty());
 }
 #[test]fn native_stick_dispatch_preserves_end_before_new_press(){
  use crate::original_key_buffer::KeyEventKind::*;
  let mut c=Controls::default();
  let first=c.stick_signals.begin(Right);
  let events=feed_stick_history(&mut c.stick_history,first);
  assert_eq!(events.len(),1);assert_eq!(events[0].kind,Pressed);
  for _ in 0..16{c.stick_history.advance();}
  let held=c.stick_signals.drag(Right);
  assert!(feed_stick_history(&mut c.stick_history,held).is_empty());
  let changed=c.stick_signals.drag(Left);
  let events=feed_stick_history(&mut c.stick_history,changed);
  assert_eq!(events.len(),2);
  assert_eq!((events[0].kind,events[0].key),(Released,3));
  assert_eq!(events[0].snapshot.released,&[3]);
  assert_eq!((events[1].kind,events[1].key),(Pressed,7));
  assert_eq!(events[1].snapshot.recent,&[7]);
  assert!(events[1].snapshot.released.is_empty());
 }
 #[test]fn native_stick_end_after_sequence_expiry_records_held_release(){
  let mut c=Controls::default();
  let first=c.stick_signals.begin(Right);feed_stick_history(&mut c.stick_history,first);
  for _ in 0..16{c.stick_history.advance();}
  assert!(c.stick_history.recent().is_empty());
  assert_eq!(c.stick_history.snapshot().held,&[3]);
  let end=c.stick_signals.end();feed_stick_history(&mut c.stick_history,end);
  let snapshot=c.stick_history.read_snapshot();
  assert_eq!(snapshot.released,&[3]);
  assert!(snapshot.held.is_empty());
  assert!(!c.stick_history.is_pressed(3));
  let repeated=c.stick_signals.end();feed_stick_history(&mut c.stick_history,repeated);
  assert_eq!(c.stick_history.snapshot().released,&[3]);
  let next=c.stick_signals.begin(Left);feed_stick_history(&mut c.stick_history,next);
  assert!(c.stick_history.snapshot().released.is_empty());
  assert_eq!(snapshot.released,&[3]);
 }
 #[test]fn physical_gestures_resolve_facing_and_equipment_on_fixed_tick(){
  for (sector,expected) in [(UpRight,Move::BackFlip),(UpLeft,Move::FrontFlip),
    (DownRight,Move::BackRoll),(DownLeft,Move::Roll)]{
   let mut c=Controls::default();
   let (signals,events)=update_sampled_stick_capture(&mut c,None,Some(7),true,sector);
   retain_sampled_stick_gesture(&mut c,signals,events,1.,false);
   assert!(c.roll_tap.is_none()&&c.native_stick_gesture.is_some());
   let _=update_sampled_stick_capture(&mut c,Some(7),None,false,Neutral);
   c.resolve_fixed_tick_stick_gesture(-1.,false);
   assert_eq!(c.roll_tap,Some(expected));
   assert!(c.native_stick_gesture.is_none());
   c.roll_tap=None;
   c.resolve_fixed_tick_stick_gesture(1.,false);
   assert!(c.roll_tap.is_none());
  }
  for (sector,facing,gatekeeper,expected) in [(Right,-1.,false,Move::BackHandflip),
    (Right,-1.,true,Move::DashBackwards),(Left,-1.,true,Move::DoubleStepForward)]{
   let mut c=Controls::default();
   for id in [7,8]{
    let (signals,events)=update_sampled_stick_capture(&mut c,None,Some(id),true,sector);
    retain_sampled_stick_gesture(&mut c,signals,events,1.,false);
    let _=update_sampled_stick_capture(&mut c,Some(id),None,false,Neutral);
   }
   assert!(c.native_stick_gesture.is_some()&&c.roll_tap.is_none());
   c.resolve_fixed_tick_stick_gesture(facing,gatekeeper);
   assert_eq!(c.roll_tap,Some(expected));
  }
  let mut c=Controls::default();
  let (signals,events)=update_sampled_stick_capture(&mut c,None,Some(7),true,UpRight);
  retain_sampled_stick_gesture(&mut c,signals,events,1.,false);
  c.resolve_fixed_tick_stick_gesture(1.,true);
  assert!(c.roll_tap.is_none());
  let (signals,events)=update_sampled_stick_capture(&mut c,Some(7),Some(7),false,DownRight);
  retain_sampled_stick_gesture(&mut c,signals,events,1.,false);
  assert!(c.native_stick_gesture.is_some());
  c.suspend_host_round_capture();
  c.resume_host_round_capture();
  c.resolve_fixed_tick_stick_gesture(1.,false);
  assert!(c.roll_tap.is_none()&&c.native_stick_gesture.is_none());
 }
 #[test]fn touch_vertical_double_kicks_keep_two_real_presses(){
  use crate::original_key_buffer::{NativeKeyHistory,AdvancedAttack,source_advanced_attack_candidates};
  for (direction,winner) in [(1,AdvancedAttack::DoubleJumpKick),(5,AdvancedAttack::DoubleSweep)]{
   let mut c=Controls::default();c.joystick_touch=Some(7);
   let mut h=NativeKeyHistory::default();h.press_event(direction);
   c.native_advanced_events.push(h.press_event(10).unwrap());
   c.buffer_directional_touch_attacks(1);
   assert!(c.native_directional_attack_wait.is_some());assert!(!c.native_advanced_events.has_combat_press());
   h.release_event(10);
   for _ in 0..8{h.advance();c.buffer_directional_touch_attacks(1);}
   for _ in 0..16{h.advance();}
   c.native_advanced_events.push(h.press_event(10).unwrap());
   c.buffer_directional_touch_attacks(1);
   assert_eq!(c.native_vertical_double_ready,Some(direction));
   assert!(c.native_directional_attack_wait.is_none());
   let event=&c.native_advanced_events.pending()[0].edge;
   for facing in [1,-1]{assert!(source_advanced_attack_candidates(event,facing).contains(&winner));}
  }
 }
 #[test]fn touch_cardinal_dispatches_immediately_without_repeating(){
  for sector in [Up,Down]{
   let mut c=Controls::default();c.joystick_touch=Some(7);
   let (signals,events)=update_sampled_stick_capture(&mut c,None,Some(7),true,sector);
   retain_sampled_stick_gesture(&mut c,signals,events,1.,false);
   assert!(!c.settle_upper_touch());c.native_advanced_events.clear();
   assert!(c.native_upward_wait.is_none());
   assert_eq!(c.roll_tap,match sector{Up=>Some(Move::Jump),Down=>Some(Move::Duck),_=>None});
   c.roll_tap=None;assert!(!c.settle_upper_touch());assert!(c.roll_tap.is_none());
  }
 }
 #[test]fn horizontal_touch_does_not_wait_and_double_dash_is_immediate(){
  for (sector,expected) in [(Right,Move::DoubleStepForward),(Left,Move::BackHandflip)]{
   let mut c=Controls::default();c.joystick_touch=Some(7);
   for id in [7,8]{
    let (signals,events)=update_sampled_stick_capture(&mut c,None,Some(id),true,sector);
    retain_sampled_stick_gesture(&mut c,signals,events,1.,false);
    assert!(!c.settle_upper_touch());
    assert!(c.native_upward_wait.is_none());
    c.resolve_fixed_tick_stick_gesture(1.,false);
    if id==7{assert!(c.roll_tap.is_none());}else{assert_eq!(c.roll_tap,Some(expected));}
    c.native_advanced_events.clear();
    let _=update_sampled_stick_capture(&mut c,Some(id),None,false,Neutral);
   }
  }
 }
 #[test]fn post_movement_dispatch_releases_real_directional_press_without_wait(){
  use crate::original_key_buffer::NativeKeyHistory;
  for key in [9,10]{
   let mut c=Controls::default();c.joystick_touch=Some(7);
   let mut h=NativeKeyHistory::default();h.press_event(1);
   let edge=h.press_event(key).unwrap();
   c.native_advanced_events.push(edge.clone());
   c.buffer_directional_touch_attacks(1);
   assert!(c.native_directional_attack_wait.is_some());
   c.flush_movement_followup_attack();
   assert!(c.native_directional_attack_wait.is_none());
   assert_eq!(c.native_advanced_events.pending()[0].edge,edge);
   c.native_advanced_events.clear();
   c.flush_movement_followup_attack();
   assert!(c.native_advanced_events.is_empty());
  }
 }
 #[test]fn gameplay_single_attack_dispatch_is_immediate_in_all_sectors(){
  use crate::original_key_buffer::NativeKeyHistory;
  for facing in [1,-1]{
   for direction in 0..=8{
    for key in [9,10]{
     let mut c=Controls::default();c.joystick_touch=Some(7);
     let mut h=NativeKeyHistory::default();
     if direction!=0{h.press_event(direction);}
     let edge=h.press_event(key).unwrap();
     c.native_advanced_events.push(edge.clone());
     c.dispatch_touch_attacks_immediately(facing);
     assert!(c.native_directional_attack_wait.is_none());
     assert_eq!(c.native_advanced_events.pending().len(),1);
     assert_eq!(c.native_advanced_events.pending()[0].edge,edge);
     c.native_advanced_events.clear();
     c.dispatch_touch_attacks_immediately(facing);
     assert!(c.native_advanced_events.is_empty(),"no synthetic repeat");
    }
   }
  }
 }
 #[test]fn live_melee_waits_for_real_second_press_before_single_dispatch(){
  use crate::original_key_buffer::{NativeKeyHistory,source_punch_sequence,source_advanced_attack_candidates};
  for facing in [1,-1]{
   for direction in 0..=8{
    for key in [9,10]{
     let mut c=Controls::default();
     if direction!=0{c.stick_history.press_event(direction);}
     let mut down=[false;4];down[(key-9) as usize]=true;
     let events=feed_combat_history(&mut c,down);
     let mut probe=events[0].clone();probe.snapshot.recent=vec![key,key];
     let supports=key==9||!source_advanced_attack_candidates(&probe,facing).is_empty();
     retain_source_advanced_events(&mut c,&events);
     c.dispatch_live_melee_combo(facing,false);
     assert_eq!(c.native_directional_attack_wait.is_some(),supports);
     if !supports{assert!(c.native_advanced_events.has_combat_press());continue}
     assert!(!c.native_advanced_events.has_combat_press());
     let events=feed_combat_history(&mut c,[false;4]);retain_source_advanced_events(&mut c,&events);
     for _ in 0..6{c.stick_history.advance();c.dispatch_live_melee_combo(facing,false);}
     assert!(c.native_directional_attack_wait.is_some());
     let events=feed_combat_history(&mut c,down);retain_source_advanced_events(&mut c,&events);
     c.dispatch_live_melee_combo(facing,false);
     assert!(c.native_directional_attack_wait.is_none());
     let presses:Vec<_>=c.native_advanced_events.pending().iter().filter(|e|e.edge.kind==crate::original_key_buffer::KeyEventKind::Pressed&&e.edge.key==key).collect();
     assert_eq!(presses.len(),1);
     let edge=&presses[0].edge;
     assert!(edge.snapshot.has_double_recent(key));
     if key==9{assert!(source_punch_sequence(edge,facing).is_some());}
     else{assert!(!source_advanced_attack_candidates(edge,facing).is_empty());}
    }
   }
  }
 }
 #[test]fn live_melee_single_times_out_and_dash_bypasses_wait(){
  for immediate in [false,true]{
   let mut c=Controls::default();
   let events=feed_combat_history(&mut c,[true,false,false,false]);
   let first=events[0].clone();retain_source_advanced_events(&mut c,&events);
   c.dispatch_live_melee_combo(1,immediate);
   if !immediate{
    assert!(!c.native_advanced_events.has_combat_press());
    for _ in 0..8{c.stick_history.advance();c.dispatch_live_melee_combo(1,false);assert!(!c.native_advanced_events.has_combat_press());}
    c.stick_history.advance();c.dispatch_live_melee_combo(1,false);
   }
   assert!(c.native_directional_attack_wait.is_none());
   assert_eq!(c.native_advanced_events.pending()[0].edge,first);
   c.native_advanced_events.clear();
   c.dispatch_live_melee_combo(1,false);
   assert!(c.native_advanced_events.is_empty());
  }
 }
 #[test]fn released_stick_double_burst_preserves_event_time_direction(){
  use crate::original_key_buffer::{NativeKeyHistory,source_punch_sequence,source_advanced_attack_candidates};
  for facing in [1,-1]{
   for (key,direction) in (1..=8).map(|d|(9,d)).chain([(10,1),(10,5)]){
    let mut c=Controls::default();
    let mut h=NativeKeyHistory::default();h.press_event(direction);
    c.native_advanced_events.push(h.press_event(key).unwrap());
    h.release_event(key);
    c.native_advanced_events.push(h.press_event(key).unwrap());
    h.release_event(key);h.release_event(direction);
    c.dispatch_touch_attacks_immediately(facing);
    let edges=c.native_advanced_events.pending();
    assert_eq!(edges.len(),1);
    let e=&edges[0].edge;
    assert!(e.snapshot.held.contains(&direction)&&e.snapshot.has_double_recent(key));
    if key==9{assert!(source_punch_sequence(e,facing).is_some());}
    else{assert!(!source_advanced_attack_candidates(e,facing).is_empty());}
   }
  }
 }
 #[test]fn combat_only_raw_batch_restores_held_sector_after_native_clear(){
  use bevy::input::touch::{TouchInput,TouchPhase};
  use crate::control_layout::ControlId as Id;
  use crate::original_key_buffer::NativePhysicalEnableRoute;
  for (button,key) in [(Id::Punch,9),(Id::Kick,10)]{
  for sector in [Up,UpRight,Right,DownRight,Down,DownLeft,Left,UpLeft]{
   let mut c=Controls::default();c.initialize_native_actor_input();assert!(c.begin_native_fight_capture());
   let signals=c.stick_signals.begin(sector);let _=feed_live_stick_history(&mut c,signals);
   assert!(c.apply_native_input_route(NativePhysicalEnableRoute::ControllerEnable,None));
   let window=Entity::from_raw(1);
   let event=|phase|TouchInput{id:15,window,phase,position:Vec2::new(95.,10.),force:None};
   let mut edges=vec![];
   let _=replay_raw_physical_lifecycle(&mut c,&[event(TouchPhase::Started),event(TouchPhase::Ended),event(TouchPhase::Started),event(TouchPhase::Ended)],
    window,RawStickCapture{owner:Some(7),sector,..default()},Vec2::splat(100.),[0.,0.,1.,1.],|_|Some(button),1.,false,&mut CombatTouchCapture::new(),[false;4],&mut edges);
   let presses:Vec<_>=edges.iter().filter(|e|e.kind==crate::original_key_buffer::KeyEventKind::Pressed).collect();
   assert_eq!(presses.len(),2);
   assert!(presses.iter().all(|e|e.snapshot.held.contains(&(sector as u8))));
   assert!(presses.iter().all(|e|e.key==key));
   assert!(presses[1].snapshot.has_double_recent(key));
  }
  }
 }
 #[test]fn immediate_gameplay_dispatch_keeps_later_real_double(){
  use crate::original_key_buffer::{NativeKeyHistory,source_punch_sequence};
  for facing in [1,-1]{
   for (key,direction) in (1..=8).map(|d|(9,d)).chain([(10,1),(10,5)]){
    let mut c=Controls::default();c.joystick_touch=Some(7);
    let mut h=NativeKeyHistory::default();h.press_event(direction);
    c.native_advanced_events.push(h.press_event(key).unwrap());
    c.dispatch_touch_attacks_immediately(facing);
    assert_eq!(c.native_advanced_events.pending().len(),1);
    c.native_advanced_events.clear();h.release_event(key);
    for _ in 0..17{h.advance();c.dispatch_touch_attacks_immediately(facing);}
    c.native_advanced_events.push(h.press_event(key).unwrap());
    c.dispatch_touch_attacks_immediately(facing);
    assert!(c.native_directional_attack_wait.is_none());
    assert_eq!(c.native_advanced_events.pending().len(),1);
    let edge=&c.native_advanced_events.pending()[0].edge;
    assert!(edge.snapshot.has_double_recent(key));
    if key==9{assert!(source_punch_sequence(edge,facing).is_some());}
    else{assert_eq!(c.native_vertical_double_ready,Some(direction));}
   }
  }
 }
 #[test]fn directional_single_attack_is_dispatched_within_ten_ticks(){
  use crate::original_key_buffer::NativeKeyHistory;
  for key in [9,10]{
   let mut c=Controls::default();c.joystick_touch=Some(7);
   let mut h=NativeKeyHistory::default();h.press_event(1);
   c.native_advanced_events.push(h.press_event(key).unwrap());
   c.buffer_directional_touch_attacks(1);
   assert!(c.native_directional_attack_wait.is_some());
   for _ in 0..8{
    h.advance();c.buffer_directional_touch_attacks(1);
    assert!(c.native_directional_attack_wait.is_some());
    assert!(!c.native_advanced_events.has_combat_press());
   }
   h.advance();c.buffer_directional_touch_attacks(1);
   assert!(c.native_directional_attack_wait.is_none());
   assert!(c.native_advanced_events.has_combat_press());
   assert_eq!(c.native_advanced_events.pending()[0].edge.key,key);
   c.native_advanced_events.clear();
   c.buffer_directional_touch_attacks(1);
   assert!(!c.native_advanced_events.has_combat_press());
  }
 }
 #[test]fn late_second_real_press_does_not_restart_the_single_wait(){
  use crate::original_key_buffer::{NativeKeyHistory,source_punch_sequence};
  for key in [9,10]{
   let mut c=Controls::default();c.joystick_touch=Some(7);
   let mut h=NativeKeyHistory::default();h.press_event(1);
   c.native_advanced_events.push(h.press_event(key).unwrap());
   c.buffer_directional_touch_attacks(1);c.flush_movement_followup_attack();
   c.native_advanced_events.clear();h.release_event(key);
   for _ in 0..17{h.advance();c.buffer_directional_touch_attacks(1);}
   c.native_advanced_events.push(h.press_event(key).unwrap());
   c.buffer_directional_touch_attacks(1);
   assert!(c.native_directional_attack_wait.is_none());
   let event=&c.native_advanced_events.pending()[0].edge;
   assert!(event.snapshot.has_double_recent(key));
   if key==9{assert!(source_punch_sequence(event,1).is_some());}
   else{assert_eq!(c.native_vertical_double_ready,Some(1));}
  }
 }
 #[test]fn roll_buffer_preserves_a_real_press_once_and_cancels_on_lock(){
  use crate::original_key_buffer::NativeKeyHistory;
  let mut h=NativeKeyHistory::default();h.press_event(3);
  let edge=h.press_event(9).unwrap();
  for blocked in [false,true]{
   let mut c=Controls::default();c.native_advanced_events.push(edge.clone());
   c.retain_roll_followup(true,false,false,1);
   c.native_advanced_events.clear();
   c.retain_roll_followup(false,true,blocked,1);
   assert_eq!(c.native_advanced_events.pending().first().map(|e|&e.edge),if blocked{None}else{Some(&edge)});
   // The consumer confirms the actual attack start before the next tick.
   c.acknowledge_movement_followup();
   c.native_advanced_events.clear();c.retain_roll_followup(false,true,false,1);
   assert!(c.native_advanced_events.is_empty());
  }
 }
 #[test]fn horizontal_single_dispatch_is_immediate_without_losing_real_double(){
  use crate::original_key_buffer::{NativeKeyHistory,source_punch_sequence};
  for direction in [3,7]{
   for facing in [1,-1]{
    let mut c=Controls::default();c.joystick_touch=Some(7);
    let mut h=NativeKeyHistory::default();h.press_event(direction);
    let first=h.press_event(9).unwrap();
    c.native_advanced_events.push(first.clone());
    c.buffer_directional_touch_attacks(facing);
    c.flush_horizontal_attack_wait();
    assert!(c.native_directional_attack_wait.is_none());
    assert_eq!(c.native_advanced_events.pending()[0].edge,first);
    c.native_advanced_events.clear();
    h.release_event(9);
    for _ in 0..17{h.advance();c.buffer_directional_touch_attacks(facing);c.flush_horizontal_attack_wait();}
    c.native_advanced_events.push(h.press_event(9).unwrap());
    c.buffer_directional_touch_attacks(facing);c.flush_horizontal_attack_wait();
    assert!(c.native_directional_attack_wait.is_none());
    assert!(source_punch_sequence(&c.native_advanced_events.pending()[0].edge,facing).is_some());
   }
  }
 }
 #[test]fn horizontal_movement_keeps_attack_through_release_and_tries_unlocked_tail_once(){
  use crate::original_key_buffer::NativeKeyHistory;
  for key in [9,10]{
   for facing in [1,-1]{
    let mut c=Controls::default();c.joystick_touch=Some(7);
    let mut h=NativeKeyHistory::default();h.press_event(3);
    let edge=h.press_event(key).unwrap();
    c.native_advanced_events.push(edge.clone());
    c.buffer_directional_touch_attacks(facing);c.flush_movement_followup_attack();
    c.retain_movement_followup(true,false,false,false,facing);
    c.native_advanced_events.clear();
    // Native release clears the held bit but may suppress KeyReleased
    // while the physical press is still in the recent sequence window.
    let release=h.release_event(key);
    assert!(!h.is_pressed(key));
    assert!(release.is_none(),"recent physical release must not fabricate a route");
    c.retain_movement_followup(true,false,false,false,facing);
    c.native_advanced_events.clear();
    for _ in 0..15{c.retain_movement_followup(true,false,false,false,facing);}
    assert!(c.native_advanced_events.is_empty());
    c.retain_movement_followup(true,false,true,false,facing);
    assert_eq!(c.native_advanced_events.pending()[0].edge,edge);
    c.native_advanced_events.clear();
    c.retain_movement_followup(true,false,true,false,facing);
    assert!(c.native_advanced_events.is_empty());
    c.retain_movement_followup(false,true,false,false,facing);
    assert_eq!(c.native_advanced_events.pending()[0].edge,edge);
    c.acknowledge_movement_followup();
    c.native_advanced_events.clear();
    c.retain_movement_followup(false,true,false,false,facing);
    assert!(c.native_advanced_events.is_empty());
   }
  }
 }
 #[test]fn horizontal_movement_retries_rejected_probe_and_keeps_latest_rapid_press(){
  use crate::original_key_buffer::NativeKeyHistory;
  let mut c=Controls::default();let mut h=NativeKeyHistory::default();
  h.press_event(3);
  c.native_advanced_events.push(h.press_event(9).unwrap());
  h.release_event(9);
  let latest=h.press_event(9).unwrap();
  c.native_advanced_events.push(latest.clone());
  c.retain_movement_followup(true,false,false,false,1);
  assert_eq!(c.native_roll_followup.as_ref().unwrap().0,latest);
  assert_eq!(c.native_advanced_events.pending().len(),2);
  c.native_advanced_events.clear();
  for _ in 0..35{c.retain_movement_followup(true,false,false,false,1);}
  c.retain_movement_followup(true,false,true,false,1);
  assert_eq!(c.native_advanced_events.pending()[0].edge,latest);
  c.native_advanced_events.clear();
  c.retry_unadmitted_dash_attack();
  c.retain_movement_followup(true,false,true,false,1);
  assert_eq!(c.native_advanced_events.pending()[0].edge,latest);
  c.native_advanced_events.clear();
  c.native_roll_followup=None;c.native_dash_attack_probe=false;
  c.retain_movement_followup(true,false,true,false,1);
  assert!(c.native_advanced_events.is_empty(),"admitted press must not repeat");
 }
 #[test]fn recognized_double_survives_busy_ticks_and_dispatches_once(){
  use crate::original_key_buffer::{NativeKeyHistory,source_punch_sequence};
  for facing in [1,-1]{
   for (key,direction) in (1..=8).map(|d|(9,d)).chain([(10,1),(10,5)]){
    let mut c=Controls::default();c.joystick_touch=Some(7);
    let mut h=NativeKeyHistory::default();h.press_event(direction);
    c.native_advanced_events.push(h.press_event(key).unwrap());
    c.buffer_directional_touch_attacks(facing);h.release_event(key);
    c.native_advanced_events.push(h.press_event(key).unwrap());
    c.buffer_directional_touch_attacks(facing);
    c.native_physical_batch=c.native_advanced_events.take_main();
    c.remember_deferred_double(facing);
    let original=c.native_deferred_double.as_ref().unwrap().0.clone();
    c.native_vertical_double_ready=None;
    for _ in 0..25{
     c.resume_deferred_double(false,false,facing);
     assert!(c.native_advanced_events.is_empty());
    }
    c.resume_deferred_double(true,false,facing);
    assert_eq!(c.native_advanced_events.pending()[0].edge,original);
    assert!(c.native_deferred_double.is_none());
    if key==9{assert!(source_punch_sequence(&original,facing).is_some());}
    else{assert_eq!(c.native_vertical_double_ready,Some(direction));}
    c.native_advanced_events.clear();
    c.resume_deferred_double(true,false,facing);
    assert!(c.native_advanced_events.is_empty());
   }
  }
 }
 #[test]fn deferred_double_accepts_two_real_presses_in_one_batch(){
  use crate::original_key_buffer::NativeKeyHistory;
  for direction in 1..=8{
   for facing in [1,-1]{
    let mut c=Controls::default();let mut h=NativeKeyHistory::default();
    h.press_event(direction);
    c.native_advanced_events.push(h.press_event(9).unwrap());
    h.release_event(9);
    let second=h.press_event(9).unwrap();
    c.native_advanced_events.push(second.clone());
    c.native_physical_batch=c.native_advanced_events.take_main();
    c.remember_deferred_double(facing);
    assert_eq!(c.native_deferred_double.as_ref().map(|(e,_,_)|e),Some(&second));
   }
  }
 }
 #[test]fn deferred_double_is_cancelled_by_new_press_facing_change_or_timeout(){
  use crate::original_key_buffer::NativeKeyHistory;
  let mut h=NativeKeyHistory::default();h.press_event(3);
  h.press_event(9);h.release_event(9);
  let edge=h.press_event(9).unwrap();
  for reason in 0..4{
   let mut c=Controls::default();c.native_deferred_double=Some((edge.clone(),1,2));
   match reason{
    0=>c.resume_deferred_double(true,true,1),
    1=>c.resume_deferred_double(true,false,-1),
    2=>{c.native_advanced_events.push(edge.clone());c.resume_deferred_double(true,false,1);assert_eq!(c.native_advanced_events.pending().len(),1);c.native_advanced_events.clear();},
    _=>{c.resume_deferred_double(false,false,1);c.resume_deferred_double(false,false,1);c.resume_deferred_double(true,false,1);}
   }
   assert!(c.native_deferred_double.is_none()&&c.native_advanced_events.is_empty());
  }
 }
 #[test]fn directional_double_punch_requires_two_real_presses_in_all_sectors(){
  use crate::original_key_buffer::{NativeKeyHistory,source_punch_sequence,PunchSequence};
  for facing in [1,-1]{
   for direction in 1..=8{
    let mut c=Controls::default();c.joystick_touch=Some(7);
    let mut h=NativeKeyHistory::default();h.press_event(direction);
    c.native_advanced_events.push(h.press_event(9).unwrap());
    c.buffer_directional_touch_attacks(facing);
    assert!(c.native_directional_attack_wait.is_some());
    assert!(!c.native_advanced_events.has_combat_press());
    assert!(h.press_event(9).is_none());
    for _ in 0..3{h.advance();c.buffer_directional_touch_attacks(facing);}
    h.release_event(9);
    c.native_advanced_events.push(h.press_event(9).unwrap());
    c.buffer_directional_touch_attacks(facing);
    assert!(c.native_directional_attack_wait.is_none());
    let event=&c.native_advanced_events.pending()[0].edge;
    assert_eq!(source_punch_sequence(event,facing),Some(if (direction==3&&facing==1)||(direction==7&&facing==-1){PunchSequence::ForwardSuper}else{PunchSequence::Double}));
   }
  }
 }
 #[test]fn upper_touch_quick_tap_is_not_lost_or_replayed(){
  let mut c=Controls::default();
  let (signals,events)=update_sampled_stick_capture(&mut c,None,Some(7),true,Up);
  retain_sampled_stick_gesture(&mut c,signals,events,1.,false);
  let _=update_sampled_stick_capture(&mut c,Some(7),None,false,Neutral);
  assert!(!c.settle_upper_touch());c.native_advanced_events.clear();
  c.resolve_fixed_tick_stick_gesture(1.,false);
  assert_eq!(c.roll_tap,Some(Move::Jump));
  c.roll_tap=None;
  assert!(!c.settle_upper_touch());assert!(c.roll_tap.is_none());
 }
 #[test]fn upper_diagonal_dispatches_now_and_same_batch_kick_wins(){
  use crate::original_key_buffer::KeyCondition;
  for (sector,expected) in [(UpRight,Move::FrontFlip),(UpLeft,Move::BackFlip)]{
   let mut c=Controls::default();
   let (signals,events)=update_sampled_stick_capture(&mut c,None,Some(7),true,sector);
   retain_sampled_stick_gesture(&mut c,signals,events,1.,false);
   assert!(!c.settle_upper_touch());c.native_advanced_events.clear();
   c.resolve_fixed_tick_stick_gesture(1.,false);
   assert_eq!(c.roll_tap,Some(expected));
   assert!(c.native_upward_wait.is_none());
   c.roll_tap=None;c.wall_tap=None;
   c.resolve_fixed_tick_stick_gesture(1.,false);
   assert!(c.roll_tap.is_none());
  }
  for (sector,xml) in [(Up,"Up"),(UpRight,"Up-Forward"),(UpLeft,"Up-Back")]{
   let mut c=Controls::default();
   let (signals,events)=update_sampled_stick_capture(&mut c,None,Some(8),true,sector);
   retain_sampled_stick_gesture(&mut c,signals,events,1.,false);
   let events=feed_combat_history(&mut c,[false,true,false,false]);
   let kick=events.iter().find(|e|e.key==10).unwrap();
   assert!(KeyCondition::from_xml_keys(&[("Kick","Tap"),(xml,"Hold")],false).matches_context(&kick.snapshot,false,1,true));
   retain_source_advanced_events(&mut c,&events);
   assert!(!c.settle_upper_touch());
   assert!(c.native_upward_wait.is_none()&&c.wall_tap.is_none()&&c.native_stick_gesture.is_none());
   c.resolve_fixed_tick_stick_gesture(1.,false);
   assert!(c.roll_tap.is_none());
   assert!(c.native_advanced_events.pending().iter().any(|e|e.edge.key==10));
  }
 }
 #[test]fn horizontal_double_raw_drag_both_directions_and_facing(){
  use bevy::input::touch::{TouchInput,TouchPhase};
  let window=Entity::from_raw(1);
  for (x,sector) in [(90.,Right),(10.,Left)]{
   for facing in [1.,-1.]{
    let sample=|phase,x|TouchInput{id:12,window,phase,position:Vec2::new(x,50.),force:None};
    let events=[sample(TouchPhase::Started,50.),sample(TouchPhase::Moved,x),
     sample(TouchPhase::Moved,50.),sample(TouchPhase::Moved,x),sample(TouchPhase::Ended,x)];
    let mut c=Controls::default();
    let capture=replay_raw_physical_lifecycle(&mut c,&events,window,RawStickCapture::default(),
     Vec2::splat(100.),[0.,0.,1.,1.],|_|Some(crate::control_layout::ControlId::Joystick),
     facing,false,&mut CombatTouchCapture::new(),[false;4],&mut vec![]).unwrap();
    assert!(capture.owner.is_none());
    assert_eq!(c.stick_history.recent(),&[sector as u8,sector as u8]);
    c.resolve_fixed_tick_stick_gesture(facing,false);
    let forward=(sector==Right)==(facing>0.);
    assert_eq!(c.roll_tap,Some(if forward{Move::DoubleStepForward}else{Move::BackHandflip}));
    c.roll_tap=None;c.resolve_fixed_tick_stick_gesture(facing,false);
    assert!(c.roll_tap.is_none());
   }
  }
 }
 #[test]fn repeated_matching_direction_preserves_already_recognized_movement(){
  use crate::original_stick::Sector::*;
  for (action,facing,sector) in [
   (Move::DoubleStepForward,1.,Right),(Move::DoubleStepForward,-1.,Left),
   (Move::BackHandflip,1.,Left),(Move::BackHandflip,-1.,Right),
   (Move::BackRoll,1.,DownLeft),(Move::BackRoll,-1.,DownRight),
   (Move::BackFlip,1.,UpLeft),(Move::BackFlip,-1.,UpRight)]{
   let mut c=Controls::default();c.native_dash_retry=Some((action,facing,4));
   let (signals,events)=update_sampled_stick_capture(&mut c,None,Some(7),true,sector);
   retain_sampled_stick_gesture(&mut c,signals,events,facing,false);
   assert_eq!(c.native_dash_retry,Some((action,facing,4)));
  }
 }
 #[test]fn new_physical_direction_cancels_pending_horizontal_dash(){
  let mut c=Controls::default();
  c.native_dash_retry=Some((Move::DoubleStepForward,1.,4));
  let (signals,events)=update_sampled_stick_capture(&mut c,None,Some(7),true,Left);
  retain_sampled_stick_gesture(&mut c,signals,events,1.,false);
  assert!(c.native_dash_retry.is_none());
  c.native_dash_retry=Some((Move::BackHandflip,1.,4));
  c.suspend_host_round_capture();
  assert!(c.native_dash_retry.is_none());
 }
 #[test]fn horizontal_double_requires_two_equal_entries_and_selects_source_variant(){
  let mut h=crate::original_key_buffer::NativeKeyHistory::default();
  h.press(3);
  assert_eq!(source_horizontal_double(h.snapshot(),Right,1.,false),None);
  assert!(!h.press(3));
  assert_eq!(source_horizontal_double(h.snapshot(),Right,1.,false),None);
  h.release(3);h.press(3);
  assert_eq!(source_horizontal_double(h.snapshot(),Right,1.,false),Some(Move::DoubleStepForward));
  assert_eq!(source_horizontal_double(h.snapshot(),Right,-1.,false),Some(Move::BackHandflip));
  assert_eq!(source_horizontal_double(h.snapshot(),Right,-1.,true),Some(Move::DashBackwards));
  assert_eq!(source_horizontal_double(h.snapshot(),Right,0.,false),None);
  h.release(3);h.press(7);
  assert_eq!(source_horizontal_double(h.snapshot(),Left,1.,false),None);
  h.release(7);h.press(7);
  assert_eq!(source_horizontal_double(h.snapshot(),Left,-1.,true),Some(Move::DoubleStepForward));
  assert_eq!(source_horizontal_double(h.snapshot(),Left,1.,false),Some(Move::BackHandflip));
  for _ in 0..16{h.advance();}
  assert_eq!(source_horizontal_double(h.snapshot(),Left,1.,false),None);
 }
 #[test]fn all_four_diagonals_follow_fighter_orientation(){
  for (sector,right,left) in [(UpRight,Move::FrontFlip,Move::BackFlip),(UpLeft,Move::BackFlip,Move::FrontFlip),(DownRight,Move::Roll,Move::BackRoll),(DownLeft,Move::BackRoll,Move::Roll)]{
   assert_eq!(source_diagonal_tap(sector,1.),Some(right));
   assert_eq!(source_diagonal_tap(sector,-1.),Some(left));
  }
  for sector in [Neutral,Up,Down,Left,Right]{assert_eq!(source_diagonal_tap(sector,1.),None);}
  assert_eq!(source_diagonal_tap(UpRight,0.),None);
 }
 #[test]fn source_directional_latch_preserves_attack_on_first_tick(){
  let mut c=Controls::default();let mut h=crate::original_key_buffer::NativeKeyHistory::default();
  h.press_event(3);
  let e=h.press_event(9).unwrap();
  c.native_directional_attack=source_directional_move(&e,1);c.punch=true;c.up=true;
  assert_eq!(c.action(1.),Move::Heavy);
  c.native_directional_attack=None;
  assert_eq!(c.action(1.),Move::Upper);
  c.punch=false;c.kick=true;
  let e=h.press_event(10).unwrap();
  c.native_directional_attack=source_directional_move(&e,1);
  assert_eq!(c.action(1.),Move::Kick);
 }
 #[test]fn native_punch_sequence_latch_does_not_reinterpret_later_direction(){
  use crate::original_key_buffer::PunchSequence;
  let mut c=Controls::default();c.double=true;
  c.native_punch_sequence=Some(PunchSequence::Double);
  c.right=true;
  assert_eq!(c.action(1.),Move::Double);
  c.native_punch_sequence=Some(PunchSequence::ForwardSuper);
  c.right=false;
  assert_eq!(c.action(1.),Move::Super);
  c.double=false;
  assert_eq!(c.action(1.),Move::Idle);
  c.double=true;c.native_punch_sequence=None;c.right=true;
  assert_eq!(c.action(1.),Move::Super); // explicit legacy shortcut
 }
 #[test]fn diagonal_tap_dispatch_preserves_original_attack_priority(){
  let mut c=Controls::default();c.roll_tap=Some(Move::FrontFlip);
  assert_eq!(c.action(1.),Move::FrontFlip);
  c.punch=true;c.up=true;c.right=true;
  assert_eq!(c.action(1.),Move::Upper);
  c.punch=false;c.roll_tap=None;
  assert_eq!(c.action(1.),Move::Jump);
 }
}
'''
def flip_timing(s):
 return rep(s,"matches!(a.anim.action,Move::Jump|Move::Roll|Move::BackRoll)","matches!(a.anim.action,Move::Jump|Move::Roll|Move::BackRoll|Move::FrontFlip|Move::BackFlip)")
def flip_physics(s):
 return rep(s,"matches!(a.anim.action,Move::Roll|Move::BackRoll)","matches!(a.anim.action,Move::Roll|Move::BackRoll|Move::FrontFlip|Move::BackFlip)")
def ui(s):
 return rep(s,"let home_control=stick.is_some()||control.is_some_and(|p|matches!(p.0,ControlId::Joystick|ControlId::Punch|ControlId::Kick)&&!p.1);",
 '''let home_control=stick.is_some()||control.is_some_and(|p|
    !p.1&&(matches!(p.0,ControlId::Joystick|ControlId::Punch|ControlId::Kick|ControlId::Ranged)||
    matches!(p.0,ControlId::Magic)&&(f.home_target==crate::original_training_tick::HomeTarget::Rival||
    crate::special::can_cast(&f.actors[0]))));''')
def itu_physics(s):
 # Do not change the standard rig length used by ragdoll, cloth or throws.
 s=rep(s,"pub struct MotionState{","pub struct MotionState{itu_last:Option<[Vec3;8]>,itu_previous:Option<[Vec3;8]>,itu_uncaptured_seed:Option<([Vec3;8],Vec3)>,")
 s=rep(s,"let p=current_world(a,lib);a.motion.previous_world=a.motion.last_world.replace(p);",
  """let p=current_world(a,lib);let itu=current_itu_nodes(a,lib,&p);
 a.motion.itu_previous=std::mem::replace(&mut a.motion.itu_last,itu);
 a.motion.itu_uncaptured_seed=None;
 a.motion.previous_world=a.motion.last_world.replace(p);""")
 s=rep(s,"(ragdoll::frame(&p,x,a.facing),x)",
  """{let mut frame=ragdoll::frame(&p,x,a.facing);
 if let Some(extra)=presented_itu_nodes(a,alpha){append_itu_frame(&mut frame,&extra,x,a.facing);}
 (frame,x)}""")
 return s+r'''
/// Extend only the already verified 75-point Ito weapon animation.
/// The legacy source sample uses linear interpolation in authored-frame units.
/// Do not attach this sample to an unresolved native transition or ragdoll.
fn current_itu_nodes(a:&Actor,lib:&Library,pose:&crate::transition::Pose)->Option<[Vec3;8]>{
 let state=&a.motion;
 if a.weapon_id!="WPN_ITU_IPRAXHIM_MADE"||!a.weapon.armed()||
 state.ragdoll.is_some()||state.blend.is_some()||state.native_regular.is_some()||
 state.native_sample_root.is_some()||state.kinematic.is_none()||
 !state.sample_tick.is_finite()||state.sample_tick<0.||
 !state.clip.starts_with("laido_katana_"){return None}
 let clip=&state.clip;
 let count=crate::original_absolute_pose::frame_count(clip)?;
 let q=state.sample_tick*0.5;
 let lo=(q.floor() as usize).min(count.checked_sub(1)?);
 let hi=lo.saturating_add(1).min(count-1);
 let fraction=(q-q.floor()).clamp(0.,1.);
 let (_,left)=crate::original_absolute_pose::raw_frame(clip,lo)?;
 let (_,right)=crate::original_absolute_pose::raw_frame(clip,hi)?;
 if left.len()!=75||right.len()!=75{return None;}
 let f=lib.sample_at(clip,state.sample_tick);
 if f.points.len()!=75{return None;}
 let origin=pose[18];
 let z=|i:usize| (left[i].z-left[18].z)+(right[i].z-right[18].z-left[i].z+left[18].z)*fraction;
 let result=std::array::from_fn(|i|{let j=67+i;
  Vec3::new(origin.x+(f.points[j][0]-f.points[18][0])*a.facing,
   origin.y+f.points[j][1]-f.points[18][1],origin.z+z(j))
 });
 result.iter().all(|v|v.is_finite()).then_some(result)
}
pub(crate) fn presented_itu_nodes(a:&Actor,alpha:f32)->Option<[Vec3;8]>{
 if a.weapon_id!="WPN_ITU_IPRAXHIM_MADE"||!a.weapon.armed()||a.motion.ragdoll.is_some(){return None;}
 let current=a.motion.itu_last?;
 // At the first extended capture after a standard-rig move, the
 // previous endpoint is the same original macro model used for entry.
 let previous=a.motion.itu_previous.or_else(||a.motion.previous_world.as_ref().and_then(itu_macro_nodes)).unwrap_or(current);
 Some(std::array::from_fn(|i|previous[i].lerp(current[i],alpha.clamp(0.,1.))))
}
fn append_itu_frame(frame:&mut Frame,extra:&[Vec3;8],x:f32,facing:f32){
 debug_assert_eq!(frame.points.len(),67);
 frame.points.extend(extra.iter().map(|p|[(p.x-x)*facing,p.y]));
}
pub(crate) fn itu_contact_frame(a:&Actor,lib:&Library,pose:&crate::transition::Pose)->Option<Frame>{
 let extra=current_itu_nodes(a,lib,pose)?;
 let x=pose[18].x;let mut f=ragdoll::frame(pose,x,a.facing);
 append_itu_frame(&mut f,&extra,x,a.facing);Some(f)
}
#[cfg(test)]mod itu_live_pose_tests{
 use super::*;
 #[test]fn authored_extra_points_are_captured_and_presented_without_changing_body_rig(){
  use crate::assets::{ClipDb,Library};
  let mut db:ClipDb=serde_json::from_str(include_str!("../assets/fight/clips.json")).unwrap();
  crate::equipment::add_clips(&mut db);crate::ragdoll::add_clips(&mut db);
  let lib=Library{db,pages:vec![],bg:Handle::default(),front:Handle::default()};
  let clip="laido_katana_basic_slash_1";
  for facing in [1.,-1.]{
   let mut a=Actor::new(12.,facing,crate::inventory::Weapon::Other);
   a.weapon_id="WPN_ITU_IPRAXHIM_MADE".into();a.motion.clip=clip.into();
   a.motion.sample_tick=20.;a.motion.facing=facing;
   let f=lib.sample_at(clip,20.);
   let pose=ragdoll::world_points_at(&f,clip,20.,12.,facing,0.);
   a.motion.kinematic=Some(pose);a.motion.anchor_x=a.x;a.motion.anchor_y=0.;
   capture(&mut a,&lib);
   let (frame,x)=render_pose(&a,&lib,1.);
   assert_eq!(frame.points.len(),75);
   let (_,raw)=crate::original_absolute_pose::raw_frame(clip,10).unwrap();
   let extra=presented_itu_nodes(&a,1.).unwrap();
   for i in 0..8{
    let j=67+i;
    assert!((frame.points[j][0]-(f.points[j][0]-f.points[18][0])).abs()<0.001);
    assert!((frame.points[j][1]-f.points[j][1]).abs()<0.001);
    assert!((extra[i].z-pose[18].z-raw[j].z+raw[18].z).abs()<0.001);
   }
   assert_eq!(x,pose[18].x);
   assert_eq!(current_world(&a,&lib).len(),67);
   a.weapon_id.clear();
   assert_eq!(render_pose(&a,&lib,1.).0.points.len(),67);
  }
 }
}
'''
def itu_regular(s):
 # The shared entry kernel is already generic in the base overlay.
 # Keep the Itu overlay compatible without rewriting it a second time.
 assert s.count("pub(crate) fn entry_seeds<const C:usize>")==1
 s=rep(s,"#[derive(Clone,Debug)]\npub(crate) struct Regular{",r'''#[derive(Clone,Debug)]
struct ItuEntry{frames:Arc<Vec<[Vec3;8]>>,initial:[Vec3;8]}
#[derive(Clone,Debug)]
pub(crate) struct Regular{
 itu:Option<ItuEntry>,''')
 # The complete throw-controller overlay runs before this one and adds
 # a pair plan. Keep its signature and the ordinary no-interpolation path.
 s=rep(s," facing:i32,selector:crate::original_orientation_loop::Selector,pair:Option<crate::original_throw_alignment::Plan>)->Option<Self>{\n  if anchor>=N{return None}",r''' facing:i32,selector:crate::original_orientation_loop::Selector,pair:Option<crate::original_throw_alignment::Plan>)->Option<Self>{
  Self::prepare_inner(clip,s,anchor,current,previous,facing,selector,pair,None)
 }
 pub(crate) fn prepare_itu(clip:&str,s:Spec,anchor:usize,current:Pose,previous:Pose,
 facing:i32,selector:crate::original_orientation_loop::Selector,extra_current:[Vec3;8],extra_previous:[Vec3;8])->Option<Self>{
  if s.no_interpolation||!clip.starts_with("laido_katana_")||extra_current.iter().chain(&extra_previous).any(|p|!p.is_finite()){return None}
  Self::prepare_inner(clip,s,anchor,current,previous,facing,selector,None,Some((extra_current,extra_previous)))
 }
 fn prepare_inner(clip:&str,s:Spec,anchor:usize,current:Pose,previous:Pose,
 facing:i32,selector:crate::original_orientation_loop::Selector,pair:Option<crate::original_throw_alignment::Plan>,itu:Option<([Vec3;8],[Vec3;8])>)->Option<Self>{
  if anchor>=N{return None}''')
 s=rep(s,"let mut authored=Vec::with_capacity(end-first+1);","let mut authored=Vec::with_capacity(end-first+1);\n  let mut extra_authored:Vec<[Vec3;8]>=Vec::new();")
 # Only the main authored-frame loop is extended. The later
 # NoInterpolationFrames duplicate seed keeps its 67-node contract.
 s=rep(s,"for i in first..=end{\n   let (_,p)=crate::original_absolute_pose::raw_frame(clip,i)?;\n   if p.len()!=N{return None}\n   authored.push",r'''for i in first..=end{
   let (_,p)=crate::original_absolute_pose::raw_frame(clip,i)?;
   if p.len()!=N+(if itu.is_some(){8}else{0}){return None}
   if itu.is_some(){
    extra_authored.push(std::array::from_fn(|j|{let v=p[N+j];Vec3::new(v.x*facing as f32,-v.y,v.z)}));
   }
   authored.push''')
 s=rep(s,"let swapped=crate::original_orientation_loop::orient(&mut authored,&current,facing,selector)?;",
 """let swapped=crate::original_orientation_loop::orient(&mut authored,&current,facing,selector)?;
  // MKOAKJBABIJ.IBDHACHOPIC pairs only the "_1"/"_2" suffix.
  // The importer checks that adding the original kNode1..4 and sNode1..4
  // names does not add any pair. Reflect their X coordinates, but do
  // not reorder them when the standard skeleton needs a pair swap.""")
 s=rep(s,"let last_world_root=current[18].x;",r'''let itu=if let Some((c,p))=itu{
   let (a,b)=entry_seeds(&c,&p,s.midframes)?;
   let mut extended=vec![a,b];
   for mut frame in extra_authored{
    for v in &mut frame{*v+=shift;}
    extended.push(frame);
   }
   if extended.len()!=frames.len(){return None}
   Some(ItuEntry{frames:Arc::new(extended),initial:c})
  }else{None};
  let last_world_root=current[18].x;''')
 s=rep(s,"Some(Self{frames:Arc::new(frames),initial:current,","Some(Self{itu,frames:Arc::new(frames),initial:current,")
 s=rep(s,"pub(crate) fn with_clock(mut self,clock:crate::combat_timing::Clock)->Option<Self>{",r'''/// Sample the additional nodes from the very same buffer triple, step
 /// and interval as the ordinary 67 nodes, including a live time shift.
 pub(crate) fn sample_itu(&self,age:u32)->Option<[Vec3;8]>{
  let extra=self.itu.as_ref()?;
  if age==0{return Some(extra.initial)}
  let (buffer,step,interval)=self.phase(age)?;
  let w=crate::original_animation_playback::SampleWeights::at(interval,step)?;
  let a=extra.frames.get(buffer.previous)?;
  let b=extra.frames.get(buffer.center)?;
  let c=extra.frames.get(buffer.next)?;
  Some(std::array::from_fn(|i|w.vector(a[i],b[i],c[i])))
 }
 #[cfg(test)]
 pub(crate) fn assert_itu_chain_seeds(&self,current:Pose,previous:Pose,c:[Vec3;8],p:[Vec3;8],mid:u32){
  let (a,b)=entry_seeds(&current,&previous,mid).expect("body seed");
  let (x,y)=entry_seeds(&c,&p,mid).expect("extended seed");
  assert_eq!(self.sample(0).unwrap().0,current);
  assert_eq!(self.sample_itu(0),Some(c));
  assert_eq!(self.frames[0],a);
  assert_eq!(self.frames[1],b);
  let extra=self.itu.as_ref().expect("extended Regular entry");
  assert_eq!(extra.frames[0],x);
  assert_eq!(extra.frames[1],y);
  // Compare the first two generated native buffers (all 75 XYZ
  // trajectories) with the independent APK recurrence. At a join,
  // position and analytic velocity agree; the original second
  // derivative may differ and must not be artificially clamped.
  let n=self.interval;
  for i in 0..75{
   let frame=|j:usize|if i<N{self.frames[j][i]}else{extra.frames[j][i-N]};
   let mut observed=if i<N{current[i]}else{c[i-N]};
   let mut velocity=None;
   for block in 0..2{
    let (a,b,c)=(frame(block),frame(block+1),frame(block+2));
    let samples=crate::original_animation_playback::quadratic_samples(a.to_array(),b.to_array(),c.to_array(),n).unwrap();
    let left=(b-a)/n as f32;
    let right=(c-b)/n as f32;
    if let Some(old)=velocity{assert_eq!(old,left);}
    velocity=Some(right);
    let mut previous_delta:Option<Vec3>=None;
    for (k,expected) in samples.into_iter().enumerate(){
     let age=block as u32*n+k as u32+1;
     let actual=if i<N{self.sample(age).unwrap().0[i]}else{self.sample_itu(age).unwrap()[i-N]};
     let expected=Vec3::from_array(expected);
     assert!(actual.distance(expected)<0.002,"native sample node {i} age {age}");
     let delta=actual-observed;
     if let Some(last)=previous_delta{
      let acceleration=(c-2.*b+a)/(n*n) as f32;
      assert!((delta-last-acceleration).length()<0.004,"native acceleration node {i} age {age}");
     }
     previous_delta=Some(delta);observed=actual;
    }
   }
  }
 }
 pub(crate) fn with_clock(mut self,clock:crate::combat_timing::Clock)->Option<Self>{''')
 return s+r'''
#[cfg(test)]mod itu_native_entry_tests{
 use super::*;
 #[test]fn itu_mirror_uses_original_selector_without_reordering_extra_nodes(){
  let clip="laido_katana_basic_slash_1";
  let spec=spec("LaidoKatanaSlash",clip).unwrap();
  let selector=crate::original_orientation_loop::selector("LaidoKatanaSlash",clip).unwrap();
  assert!(!selector.disabled);
  let [named,other]=selector.indices.unwrap();
  assert_eq!(crate::original_orientation_loop::counterpart(named),Some(other));
  let (_,raw)=crate::original_absolute_pose::raw_frame(clip,spec.first).unwrap();
  assert_eq!(raw.len(),75);
  for facing in [1,-1]{
   let at=|i:usize|Vec3::new(raw[i].x*facing as f32,-raw[i].y,raw[i].z);
   let mut current:Pose=std::array::from_fn(at);
   // Force the opposite of the authored heel ordering. This exercises
   // the actual XML selector, including its equality branch.
   let ordered=at(other).x>=at(named).x;
   current[other].x=current[named].x+if ordered{-10.}else{10.};
   assert!(crate::original_orientation_loop::swap_needed(
    current[other].x,current[named].x,at(other).x,at(named).x));
   let previous=current.map(|p|p-Vec3::new(1.,2.,3.));
   let c:[Vec3;8]=std::array::from_fn(|i|at(N+i)+Vec3::new(2.,3.,4.));
   let p=c.map(|v|v-Vec3::new(1.,2.,3.));
   let r=Regular::prepare_itu(clip,spec,named,current,previous,facing,selector,c,p).unwrap();
   let diff=current[other]-at(named);
   let shift=Vec3::new(diff.x,0.,diff.z);
   assert!((r.frames[2][other]-at(named)-shift).length()<0.001);
   for j in 0..N{
    let source=crate::original_orientation_loop::counterpart(j).unwrap_or(j);
    assert!((r.frames[2][j]-at(source)-shift).length()<0.001);
   }
   let extended=r.itu.as_ref().unwrap();
   for i in 0..8{
    assert!((extended.frames[2][i]-at(N+i)-shift).length()<0.001);
   }
   let (seed0,seed1)=entry_seeds(&c,&p,spec.midframes).unwrap();
   assert_eq!(extended.frames[0],seed0);
   assert_eq!(extended.frames[1],seed1);
   assert_eq!(r.sample_itu(0),Some(c));
   let w=crate::original_animation_playback::SampleWeights::at(spec.midframes+1,0).unwrap();
   let sample=r.sample_itu(1).unwrap();
   for i in 0..8{
    assert!((sample[i]-w.vector(seed0[i],seed1[i],at(N+i)+shift)).length()<0.001);
   }
  }
 }

 #[test]fn itu_original_entry_keeps_eight_nodes_in_the_same_native_cursor(){
  let clip="laido_katana_basic_slash_1";
  let spec=spec("LaidoKatanaSlash",clip).unwrap();
  let (_,raw)=crate::original_absolute_pose::raw_frame(clip,spec.first).unwrap();
  assert_eq!(raw.len(),75);
  for facing in [1,-1]{
   let shift=Vec3::new(17.,0.,6.);
   let at=|i:usize|Vec3::new(raw[i].x*facing as f32,-raw[i].y,raw[i].z)+shift;
   let current:Pose=std::array::from_fn(at);
   let previous=current.map(|v|v-Vec3::new(1.,2.,3.));
   let c:[Vec3;8]=std::array::from_fn(|i|at(N+i)+Vec3::new(2.,3.,4.));
   let p=c.map(|v|v-Vec3::new(1.,2.,3.));
   // Disabled pairing is an explicit no-remap test fixture, not a claim
   // that the XML's MirrorNode is always disabled.
   let selector=crate::original_orientation_loop::Selector{disabled:true,indices:None};
   let r=Regular::prepare_itu(clip,spec,30,current,previous,facing,selector,c,p).unwrap();
   assert_eq!(r.sample_itu(0),Some(c));
   assert_eq!(r.sample(0).unwrap().0,current);
   let (a,b)=entry_seeds(&c,&p,spec.midframes).unwrap();
   let w=crate::original_animation_playback::SampleWeights::at(spec.midframes+1,0).unwrap();
   for (i,v) in r.sample_itu(1).unwrap().iter().enumerate(){
    assert!((*v-w.vector(a[i],b[i],at(N+i))).length()<0.001);
   }
   for age in 1..=r.duration(){
    let (b,k,n)=r.phase(age).unwrap();
    let w=crate::original_animation_playback::SampleWeights::at(n,k).unwrap();
    let e=r.itu.as_ref().unwrap();
    let v=r.sample_itu(age).unwrap();
    assert_eq!(e.frames.len(),r.frames.len());
    for i in 0..8{assert_eq!(v[i],w.vector(e.frames[b.previous][i],e.frames[b.center][i],e.frames[b.next][i]));}
   }
   if !spec.looped{assert!(r.sample_itu(r.duration()+1).is_none());}
  }
 }
}
'''
def itu_regular_physics(s):
 s=rep(s,"crate::original_regular_transition::Regular::prepare_oriented(source_data_clip(a),spec,anchor,old,prev,a.facing as i32,selector,pair)?.with_clock(clock)",r'''if pair.is_none()&&a.weapon_id=="WPN_ITU_IPRAXHIM_MADE"&&a.weapon.armed()&&source_data_clip(a).starts_with("laido_katana_"){
  let sampled=if a.motion.advanced_since_capture{current_itu_nodes(a,lib,&old)}else{None};
  let (c,p)=itu_entry_history(a,&old,&prev,sampled)?;
  crate::original_regular_transition::Regular::prepare_itu(source_data_clip(a),spec,anchor,old,prev,a.facing as i32,selector,c,p)?.with_clock(clock)
 }else{
  crate::original_regular_transition::Regular::prepare_oriented(source_data_clip(a),spec,anchor,old,prev,a.facing as i32,selector,pair)?.with_clock(clock)
 }''')
 s=rep(s,"state.ragdoll.is_some()||state.blend.is_some()||state.native_regular.is_some()||\n state.native_sample_root.is_some()||state.kinematic.is_none()||", "state.ragdoll.is_some()||state.kinematic.is_none()||")
 s=rep(s,' !state.clip.starts_with("laido_katana_"){return None}\n let clip=&state.clip;',r''' !state.clip.starts_with("laido_katana_"){return None}
 // A captured body and weapon pose is the authoritative consumed
 // endpoint. A planned/new Regular cursor cannot replace that endpoint.
 if !state.advanced_since_capture{
  if let (Some(extra),Some(body))=(state.itu_last,state.last_world){
   return corrected_itu_nodes(extra,body[18],pose[18])
  }
 }
 if let Some(r)=&state.native_regular{
  let extra=r.sample_itu(r.age)?;
  let (body,_)=r.sample(r.age)?;
  return corrected_itu_nodes(extra,body[18],pose[18])
 }
 if state.advanced_since_capture{
  if let Some((extra,pivot))=state.itu_uncaptured_seed{
   return corrected_itu_nodes(extra,pivot,pose[18])
  }
 }
 // Authored local coordinates require the consumed facing. Native
 // and captured samples above are already world coordinates and
 // remain authoritative if logical facing changes before advance.
 if state.facing!=a.facing||state.blend.is_some()||state.native_sample_root.is_some(){return None}
 let clip=&state.clip;''')
 return s+r'''
/// If entering from a 67-node move, evaluate the exact original model's
/// macro anchors. Otherwise preserve the physical extended capture.
/// Both sources use the actual standard-rig positions, not raw idle poses.
fn corrected_itu_nodes(nodes:[Vec3;8],old_pivot:Vec3,new_pivot:Vec3)->Option<[Vec3;8]>{
 // Compute the shared world correction first, exactly as for the
 // standard rig. (node + new_pivot) - old_pivot rounds differently
 // and can inject a false displacement even with an unchanged root.
 let delta=new_pivot-old_pivot;
 let result=nodes.map(|p|p+delta);
 result.iter().all(|p|p.is_finite()).then_some(result)
}
pub(crate) fn itu_macro_nodes(pose:&crate::transition::Pose)->Option<[Vec3;8]>{
 use std::sync::OnceLock;
 static W:OnceLock<[[(usize,f32);4];8]>=OnceLock::new();
 let weights=W.get_or_init(||serde_json::from_str(include_str!("../assets/data/itu_entry_weights.json")).expect("original Itu model LCC"));
 let mut out=[Vec3::ZERO;8];
 for (v,w) in out.iter_mut().zip(weights){
  for &(j,k) in w{*v+=*pose.get(j)?*k;}
 }
 out.iter().all(|p|p.is_finite()).then_some(out)
}
/// Save the exact consumed extended sample before an admitted action
/// retires its controller. Keep its original pivot for later corrections.
pub(crate) fn retire_itu_locomotion_cycle(a:&mut Actor,next:Move){
 // The original idle and both 23-frame steps are AnimationEnd
 // entries, not Looped=1. A held direction starts a fresh authored
 // step only on completion; no gameplay lock or render-time clock.
 let (name,clip)=match next{
  Move::Idle=>("LaidoKatanaIdle","laido_katana_idle"),
  Move::Forward=>("LaidoKatanaStepForward","laido_katana_step_forward"),
  Move::Back=>("LaidoKatanaStepBack","laido_katana_step_back"),
  _=>return,
 };
 if next==a.anim.action&&
    a.weapon_id=="WPN_ITU_IPRAXHIM_MADE"&&a.weapon.armed()&&
    a.reaction.is_none()&&a.motion.ragdoll.is_none()&&
    source_move(a)==Some(name)&&source_data_clip(a)==clip&&
    a.motion.sampled_action==Some(next)&&a.motion.sampled_source==Some(name)&&
    native_regular_finished(a){
  // Keeps both consumed body poses and the extended capture, even
  // if the new logical clock is installed before physical capture.
  invalidate_weapon_restart(a);
 }
}
fn preserve_uncaptured_itu_seed(a:&mut Actor){
 if a.weapon_id!="WPN_ITU_IPRAXHIM_MADE"||!a.weapon.armed()||
    !a.motion.advanced_since_capture||a.motion.ragdoll.is_some()||
    !a.motion.clip.starts_with("laido_katana_"){return}
 if let Some((extra,pivot))=a.motion.native_regular.as_ref().and_then(|r|
    Some((r.sample_itu(r.age)?,r.sample(r.age)?.0[18]))){
  a.motion.itu_uncaptured_seed=Some((extra,pivot));
 }
}
fn itu_entry_history(a:&Actor,current:&crate::transition::Pose,previous:&crate::transition::Pose,sampled:Option<[Vec3;8]>)->Option<([Vec3;8],[Vec3;8])>{
 let m=&a.motion;
 // Match the exact body history selected by regular_entry_previous.
 // If advance has consumed a pose without capture, the last extended
 // capture belongs to the previous body, not the current body.
 let c=if m.advanced_since_capture{
  if let Some(extra)=sampled{extra}
  else if let Some((extra,pivot))=m.native_regular.as_ref().and_then(|r|Some((r.sample_itu(r.age)?,r.sample(r.age)?.0[18])))
   .or(m.itu_uncaptured_seed){
   corrected_itu_nodes(extra,pivot,current[18])?
  }else{itu_macro_nodes(current)?}
 }else if let (Some(extra),Some(body))=(m.itu_last,m.last_world){
  // Current world may include post-capture root/arena corrections.
  corrected_itu_nodes(extra,body[18],current[18])?
 }else{itu_macro_nodes(current)?};
 let p=if m.advanced_since_capture{m.itu_last}else{m.itu_previous};
 let previous=match p{Some(nodes)=>nodes,None=>itu_macro_nodes(previous)?};
 Some((c,previous))
}
#[cfg(test)]
pub(crate) fn assert_itu_selected_chain_history(old:&Actor,next:&Actor,lib:&Library){
 // The real selector admitted the next XML row; test the same prepared
 // controller the next physics tick will consume, not a synthetic clip.
 let current=current_world(old,lib);
 let previous=regular_entry_previous(&old.motion).expect("old consumed body history");
 let (c,p)=itu_entry_history(old,&current,&previous,
  if old.motion.advanced_since_capture{current_itu_nodes(old,lib,&current)}else{None})
  .expect("old consumed Itu history");
 assert_eq!(current_world(next,lib),current);
 assert_eq!(regular_entry_previous(&next.motion),Some(previous));
 let (spec,_)=regular_entry_spec(next,lib).expect("selected Itu source spec");
 let r=regular_for_step(next,lib,current).expect("selected Itu Regular must prepare");
 r.assert_itu_chain_seeds(current,previous,c,p,spec.midframes);
}
#[cfg(test)]mod itu_native_capture_tests{
 use super::*;
 #[test]fn itu_world_correction_preserves_zero_displacement_and_relative_velocity(){
  // Non-binary fractional nodes plus a large pivot expose cancellation
  // from the old add-then-subtract expression without changing units.
  let nodes=std::array::from_fn(|i|Vec3::new(i as f32+0.125,-0.375,0.0625));
  let pivot=Vec3::splat(1_048_576.);
  assert_eq!(corrected_itu_nodes(nodes,pivot,pivot),Some(nodes));
  let delta=Vec3::new(0.5,-0.25,0.125);
  let translated=corrected_itu_nodes(nodes,pivot,pivot+delta).unwrap();
  for i in 0..8{assert_eq!(translated[i]-nodes[i],delta);}
  assert!(corrected_itu_nodes(nodes,pivot,Vec3::splat(f32::NAN)).is_none());
 }
 #[test]fn itu_uncaptured_entry_uses_last_extended_pose_as_previous(){
  let mut a=Actor::new(0.,1.,crate::inventory::Weapon::Fists);
  let body:crate::transition::Pose=std::array::from_fn(|i|Vec3::new(i as f32,2.,3.));
  let prev=body.map(|v|v-Vec3::X);
  let older=[Vec3::splat(1.);8];
  let last=[Vec3::splat(2.);8];
  a.motion.itu_previous=Some(older);
  a.motion.itu_last=Some(last);
  a.motion.last_world=Some(prev);
  a.motion.advanced_since_capture=true;
  let (current,previous)=itu_entry_history(&a,&body,&prev,None).unwrap();
  assert_eq!(current,itu_macro_nodes(&body).unwrap());
  assert_eq!(previous,last);
  a.motion.advanced_since_capture=false;
  let (current,previous)=itu_entry_history(&a,&body,&prev,None).unwrap();
  assert_eq!(current,last.map(|p|p+Vec3::X));
  assert_eq!(previous,older);
 }

 #[test]fn native_extended_sample_receives_the_same_world_correction_as_body(){
  use crate::assets::{ClipDb,Library};
  let mut db:ClipDb=serde_json::from_str(include_str!("../assets/fight/clips.json")).unwrap();
  crate::equipment::add_clips(&mut db);crate::ragdoll::add_clips(&mut db);
  let lib=Library{db,pages:vec![],bg:Handle::default(),front:Handle::default()};
  let clip="laido_katana_basic_slash_1";
  let spec=crate::original_regular_transition::spec("LaidoKatanaSlash",clip).unwrap();
  let (_,raw)=crate::original_absolute_pose::raw_frame(clip,spec.first).unwrap();
  let at=|i:usize|Vec3::new(raw[i].x,-raw[i].y,raw[i].z);
  let current:crate::transition::Pose=std::array::from_fn(at);
  let prev=current.map(|v|v-Vec3::new(1.,0.,0.));
  let c=itu_macro_nodes(&current).unwrap();
  let p=itu_macro_nodes(&prev).unwrap();
  let selector=crate::original_orientation_loop::Selector{disabled:true,indices:None};
  let mut r=crate::original_regular_transition::Regular::prepare_itu(clip,spec,30,current,prev,1,selector,c,p).unwrap();
  r.age=3;
  let (body,_)=r.sample(r.age).unwrap();
  let extra=r.sample_itu(r.age).unwrap();
  let correction=Vec3::new(27.,4.,8.);
  let corrected=body.map(|v|v+correction);
  let mut a=Actor::new(corrected[18].x,1.,crate::inventory::Weapon::Other);
  a.weapon_id="WPN_ITU_IPRAXHIM_MADE".into();a.motion.clip=clip.into();
  a.motion.facing=1.;a.motion.sample_tick=6.;a.motion.kinematic=Some(corrected);
  a.motion.anchor_x=a.x;a.motion.anchor_y=0.;a.motion.native_regular=Some(r);
  // A new input can retire the old buffer between advance and capture.
  // Both entry and capture must retain the eight consumed native nodes.
  a.motion.advanced_since_capture=true;
  invalidate_weapon_restart(&mut a);
  assert!(a.motion.native_regular.is_none());
  let cached=current_itu_nodes(&a,&lib,&corrected).unwrap();
  let (entry,_)=itu_entry_history(&a,&corrected,&prev,None).unwrap();
  for i in 0..8{
   assert!((cached[i]-extra[i]-correction).length()<0.001);
   assert!((entry[i]-cached[i]).length()<0.001);
  }
  capture(&mut a,&lib);
  assert!(a.motion.itu_uncaptured_seed.is_none());
  let captured=presented_itu_nodes(&a,1.).unwrap();
  for i in 0..8{assert!((captured[i]-extra[i]-correction).length()<0.001);}
  // Even after the capture, a retired controller can still leave
  // a native root sample. The already consumed extended geometry
  // is authoritative for contacts, not an unrelated linear clip.
  a.motion.native_sample_root=Some(0.);
  invalidate_weapon_restart(&mut a);
  let frame=itu_contact_frame(&a,&lib,&corrected).unwrap();
  assert_eq!(frame.points.len(),75);
  let (render,x)=render_pose(&a,&lib,1.);
  for i in 67..75{
   assert!((frame.points[i][0]-render.points[i][0]).abs()<0.001);
   assert!((frame.points[i][1]-render.points[i][1]).abs()<0.001);
  }
  assert_eq!(x,corrected[18].x);
  // A post-capture arena correction translates both the body and
  // the extended sample once, without reintroducing the old cursor.
  let shift=Vec3::new(13.,-2.,5.);
  let moved=corrected.map(|v|v+shift);
  let nodes=current_itu_nodes(&a,&lib,&moved).unwrap();
  for i in 0..8{assert!((nodes[i]-captured[i]-shift).length()<0.001);}
  assert_eq!(current_world(&a,&lib).len(),67);
  // A logical direction change is not a new physical sample. Retain
  // all 75 world points until advance consumes the new direction.
  a.facing=-a.facing;
  let turned=current_itu_nodes(&a,&lib,&moved).unwrap();
  assert_eq!(turned,nodes);
  assert_eq!(itu_contact_frame(&a,&lib,&moved).unwrap().points.len(),75);
 }
}
'''

def itu_spin_core(s):
 # Snapshot both original reaction identities before either actor advances.
 # Training with a bag and other single-actor callers have no enemy reaction.
 s=rep(s,"fn animate(a:&mut Actor,desired:Move,lib:&Library){",
 """fn animate(a:&mut Actor,desired:Move,lib:&Library){
 animate_with_enemy_reaction(a,desired,lib,None,false);
}
fn animate_with_enemy_reaction(a:&mut Actor,desired:Move,lib:&Library,enemy_reaction:Option<&'static str>,ordinary_selected:bool){
 animate_with_transition_context(a,desired,lib,enemy_reaction,ordinary_selected,None);
}
fn animate_with_transition_context(a:&mut Actor,desired:Move,lib:&Library,enemy_reaction:Option<&'static str>,ordinary_selected:bool,selected_entry:Option<(Move,Option<crate::combat_timing::Window>)>){""")
 s=rep(s,"animate(a,pa,&lib);animate(b,pb,&lib);",
 """let reaction_a=itu_live_enemy_reaction(a);let reaction_b=itu_live_enemy_reaction(b);
  // The chosen action already passed admission and owns this tick.
  // Never run the selector again to authorize an animation transition.
  let ordinary_selected=c.native_selected_ordinary_attack==Some(pa);
  let selected_entry=c.native_selected_attack_entry.take().filter(|(action,_)|ordinary_selected&&*action==pa);
  animate_player_with_movement_ack(&mut c,a,pa,&lib,reaction_b,ordinary_selected,selected_entry);animate_with_enemy_reaction(b,pb,&lib,reaction_a,false);""")
 s=rep(s,"let action=if a.anim.action.free(){desired}else{Move::Idle};",
 "let action=if let Some(next)=itu_spin_animation_end(a,enemy_reaction){physics::invalidate_weapon_restart(a);next}else if a.anim.action.free(){desired}else{Move::Idle};")
 return s+r'''
/// Original AnimationEnd transition from the first rotating strike.
/// The higher-priority SpinningSlash2 requires the exact enemy reaction;
/// it is deliberately not inferred from generic connected/hit_mask.
fn itu_live_enemy_reaction(a:&Actor)->Option<&'static str>{
 if a.hp<=0.||a.motion.ragdoll.is_some()||physics::recovering(a){return None}
 let (action,clip,name)=a.reaction?;
 if action!=Move::Hit||a.anim.action!=action||a.clip()!=clip{return None}
 Some(name)
}
fn itu_spin_animation_end(a:&Actor,enemy_reaction:Option<&str>)->Option<Move>{
 if a.weapon_id!="WPN_ITU_IPRAXHIM_MADE"||!a.weapon.armed()||a.anim.action!=Move::Spin||
 a.reaction.is_some()||a.hp<=0.{return None;}
 #[derive(serde::Deserialize)]struct Chain{cooldown_current:String,cooldown:String,follow:String,follow_enemy:String}
 static CHAIN:std::sync::OnceLock<Chain>=std::sync::OnceLock::new();
 let chain=CHAIN.get_or_init(||serde_json::from_str(include_str!("../assets/data/itu_spin_chain.json")).expect("original Itu spin chain"));
 if physics::source_move(a)!=Some(chain.cooldown_current.as_str()){return None}
 let (next,name)=if enemy_reaction==Some(chain.follow_enemy.as_str()){
  (Move::ItuSpinFollow,chain.follow.as_str())
 }else{(Move::ItuSpinCooldown,chain.cooldown.as_str())};
 (crate::equipment::motion(a,next)?.name==name).then_some(next)
}
#[cfg(test)]mod itu_spin_end_tests{
 use super::*;
 #[test]fn first_spin_ends_in_original_cooldown_without_generic_hit_continuation(){
  let mut a=Actor::new(0.,1.,Weapon::Other);
  a.weapon_id="WPN_ITU_IPRAXHIM_MADE".into();a.anim.set(Move::Spin);
  for hit in [false,true]{
   a.anim.connected=hit;
   assert_eq!(itu_spin_animation_end(&a,None),Some(Move::ItuSpinCooldown));
  }
  a.anim.set(Move::ItuSpinCooldown);
  assert_eq!(a.clip(),"laido_katana_spinning_slash_1");
  assert_eq!(physics::source_move(&a),Some("LaidoKatanaSpinningSlashCoolDown1"));
  assert!(!a.anim.action.free()&&!a.anim.action.attack());
  assert!(crate::equipment::motion(&a,a.anim.action).unwrap().intervals.is_empty());
  assert_eq!(itu_spin_animation_end(&a,None),None);
  a.anim.set(Move::Spin);a.weapon_id.clear();
  assert_eq!(itu_spin_animation_end(&a,None),None);
 }
 #[test]fn exact_enemy_reaction_selects_higher_priority_original_second_phase(){
  let mut a=Actor::new(0.,1.,Weapon::Other);
  a.weapon_id="WPN_ITU_IPRAXHIM_MADE".into();a.anim.set(Move::Spin);
  let mut b=Actor::new(150.,-1.,Weapon::Fists);
  a.anim.connected=true;
  b.react(Move::Hit,Some(("middle_hit","MiddleHit")));
  assert_eq!(itu_spin_animation_end(&a,itu_live_enemy_reaction(&b)),Some(Move::ItuSpinCooldown));
  // Explicit fixture for the named reaction, not a claim that the
  // original enemy-pivot entry controller has already been migrated.
  b.react(Move::Hit,Some(("laido_katana_spinnish_slash_hit_sf3","LaidoKatanaSpinningSlashHit")));
  assert_eq!(itu_spin_animation_end(&a,itu_live_enemy_reaction(&b)),Some(Move::ItuSpinFollow));
  a.anim.set(Move::ItuSpinFollow);
  assert_eq!(a.clip(),"laido_katana_spinning_slash_2");
  assert!(a.anim.action.weapon_attack()&&!a.anim.action.free());
  assert_eq!(physics::source_move(&a),Some("LaidoKatanaSpinningSlash2"));
  let attacks=physics::attacks(&a);
  assert_eq!(attacks.len(),2);
  assert_eq!((attacks[0].attack_id.as_str(),attacks[0].start,attacks[0].end,attacks[0].reaction.as_str()),("914",32,34,"NoReaction"));
  assert_eq!((attacks[1].attack_id.as_str(),attacks[1].start,attacks[1].end,attacks[1].reaction.as_str()),("915",61,63,"Spinning"));
  a.anim.set(Move::Spin);
  b.react(Move::Idle,None);
  assert_eq!(itu_spin_animation_end(&a,itu_live_enemy_reaction(&b)),Some(Move::ItuSpinCooldown));
 }
 #[test]fn itu_idle_reenters_exact_source_clock_with_extended_pose(){
  use crate::assets::{ClipDb,Library};
  let mut db:ClipDb=serde_json::from_str(include_str!("../assets/fight/clips.json")).unwrap();
  crate::equipment::add_clips(&mut db);crate::ragdoll::add_clips(&mut db);
  let lib=Library{db,pages:vec![],bg:Handle::default(),front:Handle::default()};
  let spec=crate::original_regular_transition::spec("LaidoKatanaIdle","laido_katana_idle").unwrap();
  assert_eq!((spec.first,spec.midframes,spec.looped),(3,1,false));
  for facing in [1.,-1.]{
   let mut a=Actor::new(0.,facing,Weapon::Other);
   a.weapon_id="WPN_ITU_IPRAXHIM_MADE".into();
   for _ in 0..2{physics::advance(&mut a,true,&lib);physics::capture(&mut a,&lib);}
   a.anim.set(Move::Punch);
   let mut cycles=0;
   for _ in 0..800{
    let completed=a.anim.action==Move::Idle&&physics::native_regular_finished(&a);
    let prior=physics::presented_itu_nodes(&a,1.);
    animate(&mut a,Move::Idle,&lib);
    physics::prepare_event_step(&mut a,&lib);
    physics::advance(&mut a,true,&lib);physics::capture(&mut a,&lib);
    if completed{
     let clock=a.anim.source_clock().expect("idle re-entry owns a fresh clock");
     assert_eq!(a.anim.action,Move::Idle);
     assert_eq!(physics::source_move(&a),Some("LaidoKatanaIdle"));
     assert_eq!(clock.age(),0);
     assert_eq!(physics::render_pose(&a,&lib,1.).0.points.len(),75);
     let next=physics::presented_itu_nodes(&a,1.).unwrap();
     if let Some(prior)=prior{
      for i in 0..8{assert!((next[i]-prior[i]).length()<0.01);}
     }
     cycles+=1;
     if cycles>=2{break}
    }
   }
   assert_eq!(cycles,2,"two actual Regular idle completions on facing {facing}");
   animate(&mut a,Move::Punch,&lib);
   assert_eq!(a.anim.action,Move::Punch,"idle re-entry must not lock input");
  }
 }
 #[test]fn itu_held_steps_reenter_and_connect_idle_walk_attack_on_both_facings(){
  use crate::assets::{ClipDb,Library};
  let mut db:ClipDb=serde_json::from_str(include_str!("../assets/fight/clips.json")).unwrap();
  crate::equipment::add_clips(&mut db);crate::ragdoll::add_clips(&mut db);
  let lib=Library{db,pages:vec![],bg:Handle::default(),front:Handle::default()};
  for (name,clip) in [("LaidoKatanaStepForward","laido_katana_step_forward"),("LaidoKatanaStepBack","laido_katana_step_back")]{
   let spec=crate::original_regular_transition::spec(name,clip).unwrap();
   assert_eq!((spec.first,spec.midframes,spec.looped),(3,1,false));
   assert_eq!(crate::original_absolute_pose::frame_count(clip),Some(23));
  }
  for facing in [1.,-1.]{
   let mut a=Actor::new(0.,facing,Weapon::Other);
   a.weapon_id="WPN_ITU_IPRAXHIM_MADE".into();
   for _ in 0..2{physics::advance(&mut a,true,&lib);physics::capture(&mut a,&lib);}
   // Reach an authored idle entry from another logical move.
   a.anim.set(Move::Punch);
   for _ in 0..800{
    animate(&mut a,Move::Idle,&lib);
    physics::prepare_event_step(&mut a,&lib);
    physics::advance(&mut a,true,&lib);physics::capture(&mut a,&lib);
    if a.anim.action==Move::Idle&&physics::native_regular_finished(&a){break}
   }
   assert!(physics::native_regular_finished(&a));
   for (desired,name) in [(Move::Forward,"LaidoKatanaStepForward"),(Move::Back,"LaidoKatanaStepBack")]{
    let mut completed_cycles=0;
    for _ in 0..800{
     let completed=a.anim.action==desired&&physics::native_regular_finished(&a);
     let (prior,_)=physics::render_pose(&a,&lib,1.);
     animate(&mut a,desired,&lib);
     physics::prepare_event_step(&mut a,&lib);
     physics::advance(&mut a,true,&lib);physics::capture(&mut a,&lib);
     if a.anim.action==desired{
      assert_eq!(physics::source_move(&a),Some(name));
      let (next,_)=physics::render_pose(&a,&lib,1.);
      assert_eq!(next.points.len(),75);
      if completed{
       assert_eq!(a.anim.source_clock().unwrap().age(),0);
       assert_eq!(prior.points.len(),75);
       // Relative to the live pivot, a new Regular entry's age zero
       // must be the consumed pose, including weapon and sheath nodes.
       for i in 0..75{
        let dx=next.points[i][0]-next.points[18][0]-prior.points[i][0]+prior.points[18][0];
        let dy=next.points[i][1]-next.points[18][1]-prior.points[i][1]+prior.points[18][1];
        assert!(dx.abs()<0.02&&dy.abs()<0.02,"step re-entry node {i} facing {facing}");
       }
       completed_cycles+=1;
       if completed_cycles==2{break}
      }
     }
    }
    assert_eq!(completed_cycles,2,"held {name}, facing {facing}");
   }
   // Step-to-attack and attack-to-idle must still attach the extended
   // source rig; do not change the selector or its timing to do so.
   for desired in [Move::Punch,Move::Idle]{
    let mut entered=false;
    for _ in 0..800{
     animate(&mut a,desired,&lib);
     physics::prepare_event_step(&mut a,&lib);
     physics::advance(&mut a,true,&lib);physics::capture(&mut a,&lib);
     if a.anim.action==desired{
      assert_eq!(physics::render_pose(&a,&lib,1.).0.points.len(),75);
      assert!(physics::presented_itu_nodes(&a,1.).unwrap().iter().all(|v|v.is_finite()));
      entered=true;break
     }
    }
    assert!(entered,"failed to enter requested Itu move");
   }
  }
 }
 #[test]fn itu_render_cadences_sample_identical_75_node_physics(){
  use crate::assets::{ClipDb,Library};
  let mut db:ClipDb=serde_json::from_str(include_str!("../assets/fight/clips.json")).unwrap();
  crate::equipment::add_clips(&mut db);crate::ragdoll::add_clips(&mut db);
  let lib=Library{db,pages:vec![],bg:Handle::default(),front:Handle::default()};
  for facing in [1.,-1.]{
   let mut a=Actor::new(0.,facing,Weapon::Other);
   a.weapon_id="WPN_ITU_IPRAXHIM_MADE".into();
   for _ in 0..2{physics::advance(&mut a,true,&lib);physics::capture(&mut a,&lib);}
   a.anim.set(Move::Punch);
   for _ in 0..800{
    animate(&mut a,Move::Idle,&lib);
    physics::prepare_event_step(&mut a,&lib);
    physics::advance(&mut a,true,&lib);physics::capture(&mut a,&lib);
    if a.anim.action==Move::Idle&&physics::native_regular_finished(&a){break}
   }
   assert!(physics::native_regular_finished(&a));
   // Render-only observation: use 120 time units per second,
   // one actual physics advance per two units regardless of FPS.
   let mut reference=Vec::new();
   for fps in [120,60,30]{
    let mut actor=a.clone();
    let mut physics_steps=0;
    for t in 0..480{
     if t%2==0{
      let desired=match t{0..=95=>Move::Forward,96..=191=>Move::Back,192..=287=>Move::Punch,288..=383=>Move::Idle,_=>Move::Forward};
      animate(&mut actor,desired,&lib);
      physics::prepare_event_step(&mut actor,&lib);
      physics::advance(&mut actor,true,&lib);physics::capture(&mut actor,&lib);
      physics_steps+=1;
     }
     if t%(120/fps)!=0{continue}
     let alpha=(t%2) as f32*0.5;
     let body=physics::presented(&actor,&lib,alpha);
     let extra=physics::presented_itu_nodes(&actor,alpha).expect("extended render history");
     let (frame,x)=physics::render_pose(&actor,&lib,alpha);
     assert_eq!(frame.points.len(),75);
     let mut world=body.to_vec();world.extend_from_slice(&extra);
     for (i,p) in world.iter().enumerate(){
      assert!(p.is_finite());
      assert!((frame.points[i][0]-(p.x-x)*actor.facing).abs()<0.001);
      assert!((frame.points[i][1]-p.y).abs()<0.001);
     }
     if fps==120{reference.push(world);}else{assert_eq!(world,reference[t]);}
    }
    assert_eq!(physics_steps,240);
   }
  }
 }
 #[test]fn animation_end_starts_cooldown_clock_then_returns_to_idle(){
  use crate::assets::{ClipDb,Library};
  let mut db:ClipDb=serde_json::from_str(include_str!("../assets/fight/clips.json")).unwrap();
  crate::equipment::add_clips(&mut db);crate::ragdoll::add_clips(&mut db);
  let lib=Library{db,pages:vec![],bg:Handle::default(),front:Handle::default()};
  let mut a=Actor::new(0.,1.,Weapon::Other);
  a.weapon_id="WPN_ITU_IPRAXHIM_MADE".into();
  a.anim.set(Move::Spin);
  let mut saw_cooldown=false;
  for _ in 0..250{
   animate(&mut a,Move::Idle,&lib);
   if a.anim.action==Move::ItuSpinCooldown{
    saw_cooldown=true;
    assert!(a.anim.source_clock().is_some(),"cooldown must use source timing");
    assert_eq!(physics::source_move(&a),Some("LaidoKatanaSpinningSlashCoolDown1"));
    assert!(!a.anim.connected);
   }
   if saw_cooldown&&a.anim.action==Move::Idle{break;}
  }
  assert!(saw_cooldown);
  assert_eq!(a.anim.action,Move::Idle);
 }
}
'''
def itu_spin_timing(s):
 return rep(s,"Move::Jump|Move::Roll|Move::BackRoll|Move::FrontFlip|Move::BackFlip)",
 "Move::Jump|Move::Roll|Move::BackRoll|Move::FrontFlip|Move::BackFlip|Move::ItuSpinCooldown|Move::DoubleStepForward|Move::BackHandflip|Move::DashBackwards)")
def itu_spin_physics(s):
 return rep(s,"Move::Roll|Move::BackRoll|Move::FrontFlip|Move::BackFlip)",
 "Move::Roll|Move::BackRoll|Move::FrontFlip|Move::BackFlip|Move::ItuSpinCooldown|Move::DoubleStepForward|Move::BackHandflip|Move::DashBackwards)")


def wall_regular(s):
 # The final native constructor has the paired-throw argument added by
 # the complete throw overlay. The new shifted test uses no pair.
 s=rep(s,"Regular::prepare_oriented(clip,shifted,30,current,previous,facing,selector)","Regular::prepare_oriented(clip,shifted,30,current,previous,facing,selector,None)")
 # Reuse the composed native entry constructor, orientation, seeds and
 # clock. Wall Align REPLACES ordinary root anchoring; pair/Itu paths
 # retain their existing calculation.
 s=rep(s,"selector,pair,None)\n }","selector,pair,None,None)\n }")
 s=rep(s,"selector,None,Some((extra_current,extra_previous)))","selector,None,Some((extra_current,extra_previous)),None)")
 s=rep(s,"itu:Option<([Vec3;8],[Vec3;8])>)->Option<Self>{",r'''itu:Option<([Vec3;8],[Vec3;8])>,wall:Option<(&crate::original_wall_moves::Rule,f32,f32)>)->Option<Self>{''')
 s=rep(s,"let mut shift=Vec3::new(diff.x,0.,diff.z);if let Some(plan)=pair{shift+=plan.translation;}",r'''let mut shift=if let Some((rule,left,right))=wall{
   let source_node=crate::original_transition_xml::standard_node("NHeel_2")?;
   let source_node=if swapped{crate::original_orientation_loop::counterpart(source_node)?}else{source_node};
   crate::original_wall_moves::entry_alignment(rule,authored.first()?,Some(source_node),
     Some(current[18]),facing,left,right)?.translation
  }else{Vec3::new(diff.x,0.,diff.z)};
  if let Some(plan)=pair{shift+=plan.translation;}''')
 s=rep(s,"pub(crate) seed_flag18:bool,", "pub(crate) seed_flag18:bool,\n wall_no_repulsion:bool,")
 s=rep(s,"initial:current,interval,first,seed_flag18,shift_x:","initial:current,interval,first,seed_flag18,wall_no_repulsion:wall.is_some_and(|(rule,_,_)|rule.no_wall_repulsion),shift_x:")
 return s+r'''
impl Regular{
 /// Explicit original Move identity is required (wall dashes share a
 /// clip with DoubleStepForward). Never infer a wall entry from a clip.
 pub(crate) fn prepare_wall(rule:&crate::original_wall_moves::Rule,current:Pose,previous:Pose,
   facing:i32,left:f32,right:f32)->Option<Self>{
  let s=spec(&rule.name,&rule.clip)?;
  let selector=crate::original_orientation_loop::selector(&rule.name,&rule.clip)?;
  if s.first!=rule.first as usize||s.midframes!=rule.midframes||s.looped{return None}
  let anchor=crate::original_transition_xml::standard_node("NHeel_2")?;
  Self::prepare_inner(&rule.clip,s,anchor,current,previous,facing,selector,None,None,Some((rule,left,right)))
 }
 /// Carried with the prepared movement only, not a persistent actor flag.
 pub(crate) fn wall_no_repulsion(&self)->bool{self.wall_no_repulsion}
}
#[cfg(test)]mod source_wall_working_buffer_tests{
 use super::*;
 #[test]fn wall_entries_apply_source_align_once_after_orientation(){
  for rule in crate::original_wall_moves::rules(){
   let s=spec(&rule.name,&rule.clip).unwrap();
   let (_,raw)=crate::original_absolute_pose::raw_frame(&rule.clip,s.first).unwrap();
   assert_eq!(raw.len(),N);
   for facing in [1,-1]{
    let authored:Pose=std::array::from_fn(|i|Vec3::new(raw[i].x,-raw[i].y,raw[i].z));
    let current:Pose=std::array::from_fn(|i|Vec3::new(authored[i].x*facing as f32+37.,authored[i].y+8.,authored[i].z+15.));
    let previous=current.map(|p|p-Vec3::new(1.,2.,3.));
    let selector=crate::original_orientation_loop::selector(&rule.name,&rule.clip).unwrap();
    let mut oriented=[authored];
    let swapped=crate::original_orientation_loop::orient(&mut oriented,&current,facing,selector).unwrap();
    let heel=crate::original_transition_xml::standard_node("NHeel_2").unwrap();
    let heel=if swapped{crate::original_orientation_loop::counterpart(heel).unwrap()}else{heel};
    let plan=crate::original_wall_moves::entry_alignment(rule,&oriented[0],Some(heel),Some(current[18]),facing,-500.,650.).unwrap();
    let r=Regular::prepare_wall(rule,current,previous,facing,-500.,650.).unwrap();
    assert!(r.wall_no_repulsion());
    assert_eq!(r.seed_flag18,!s.no_interpolation);
    for i in 0..N{
     assert!((r.frames[2][i]-oriented[0][i]-plan.translation).length()<0.001);
    }
    if r.seed_flag18{
     let (a,b)=entry_seeds(&current,&previous,s.midframes).unwrap();
     assert_eq!(r.frames[0],a);assert_eq!(r.frames[1],b);
    }
    assert_eq!(r.sample(0).unwrap().0,current);
    let sample=r.sample(1).unwrap().0;
    assert!(sample.iter().all(|p|p.is_finite()));
   }
  }
 }
}
'''


def horizontal_dash_physics(s):
 # WallDash variants share a clip; never resolve these three named
 # movements through the generic by-clip alias.
 s=rep(s,"pub fn source_move(a:&Actor)->Option<&'static str>{",
 "pub fn source_move(a:&Actor)->Option<&'static str>{if let Some(name)=a.anim.action.horizontal_dash_name(){return Some(name);}")
 s=rep(s,"fn motion(a:&Actor)->Option<&'static Motion>{",
 "fn motion(a:&Actor)->Option<&'static Motion>{if let Some(name)=a.anim.action.horizontal_dash_name(){return data().moves.get(name);}")
 return s


def wall_runtime_animation(s):
 s=rep(s,"DashBackwards }","DashBackwards, WallJump50, WallJump100, WallJump200, WallJump250, WallDashForward50, WallDashForward100, WallJump50Pvp, WallJump100Pvp, WallJump200Pvp, WallJump250Pvp, HighKneeUp, BackKick, ReverseJumpKick, ShortJumpKick, AxeKick, DodgeReverseKick, DodgeKick }")
 s=rep(s,'(DashBackwards,_)=>"dash_backwards",','(DashBackwards,_)=>"dash_backwards",(WallJump50,_)=>"wall_jump_4",(WallJump100,_)=>"wall_jump_2",(WallJump200,_)=>"wall_jump",(WallJump250,_)=>"wall_jump_3",(WallDashForward50,_)=>"double_step_forward",(WallDashForward100,_)=>"double_step_forward",(WallJump50Pvp,_)=>"wall_jump_4",(WallJump100Pvp,_)=>"wall_jump_2",(WallJump200Pvp,_)=>"wall_jump",(WallJump250Pvp,_)=>"wall_jump_3",(HighKneeUp,_)=>"high_knee_up",(BackKick,_)=>"back_kick",(ReverseJumpKick,_)=>"reverse_jump_kick",(ShortJumpKick,_)=>"short_jump_kick",(AxeKick,_)=>"air_axe_kick",(DodgeReverseKick,_)=>"dodge_reverse_kick",(DodgeKick,_)=>"dodge_kick",')
 return s+r'''
impl Move{
 pub(crate) const WALL_MOVES:[Self;10]=[Self::WallJump50,Self::WallJump100,Self::WallJump200,Self::WallJump250,Self::WallDashForward50,Self::WallDashForward100,Self::WallJump50Pvp,Self::WallJump100Pvp,Self::WallJump200Pvp,Self::WallJump250Pvp];
 pub(crate) fn wall_name(self)->Option<&'static str>{
  match self{
   Self::WallJump50=>Some("WallJump_50"),
   Self::WallJump100=>Some("WallJump_100"),
   Self::WallJump200=>Some("WallJump_200"),
   Self::WallJump250=>Some("WallJump_250"),
   Self::WallDashForward50=>Some("WallDashForward_50"),
   Self::WallDashForward100=>Some("WallDashForward_100"),
   Self::WallJump50Pvp=>Some("WallJump_50_PVP"),
   Self::WallJump100Pvp=>Some("WallJump_100_PVP"),
   Self::WallJump200Pvp=>Some("WallJump_200_PVP"),
   Self::WallJump250Pvp=>Some("WallJump_250_PVP"),
   _=>None,
  }
 }
 pub(crate) fn wall_rule(self)->Option<&'static crate::original_wall_moves::Rule>{
  let name=self.wall_name()?;
  crate::original_wall_moves::rules().iter().find(|r|r.name==name)
 }
}
'''

def wall_runtime_physics(s):
 # Direct source identity is required: WallDashForward and
 # DoubleStepForward must never share a Move row just because they share
 # an authored animation. Input admission is still a separate stage.
 s=rep(s,"if let Some(name)=a.anim.action.horizontal_dash_name(){return Some(name);}",
 "if let Some(name)=a.anim.action.ordinary_kick_name(){return Some(name);}if a.anim.action==Move::Sweep{return Some(\"Sweep\");}if a.anim.action==Move::SourceLowKick{return Some(\"LowKick\");}if a.anim.action==Move::TitanLowKick{return Some(\"TitanLowKick\");}if a.anim.action==Move::SuckerKick{return Some(\"SuckerKick\");}if let Some(name)=a.anim.action.wall_name().or_else(||a.anim.action.horizontal_dash_name()){return Some(name);}")
 s=rep(s,"if let Some(name)=a.anim.action.horizontal_dash_name(){return data().moves.get(name);}",
 "if let Some(name)=a.anim.action.ordinary_kick_name(){return data().moves.get(name);}if a.anim.action==Move::Sweep{return data().moves.get(\"Sweep\");}if a.anim.action==Move::SourceLowKick{return data().moves.get(\"LowKick\");}if a.anim.action==Move::TitanLowKick{return data().moves.get(\"TitanLowKick\");}if a.anim.action==Move::SuckerKick{return data().moves.get(\"SuckerKick\");}if let Some(name)=a.anim.action.wall_name().or_else(||a.anim.action.horizontal_dash_name()){return data().moves.get(name);}")
 s=rep(s,"Move::Roll|Move::BackRoll|Move::FrontFlip|Move::BackFlip|Move::ItuSpinCooldown|Move::DoubleStepForward|Move::BackHandflip|Move::DashBackwards)","Move::Roll|Move::BackRoll|Move::FrontFlip|Move::BackFlip|Move::ItuSpinCooldown|Move::DoubleStepForward|Move::BackHandflip|Move::DashBackwards|Move::WallJump50|Move::WallJump100|Move::WallJump200|Move::WallJump250|Move::WallDashForward50|Move::WallDashForward100|Move::WallJump50Pvp|Move::WallJump100Pvp|Move::WallJump200Pvp|Move::WallJump250Pvp)")
 s=rep(s,"  let anchor=if pair{",r'''  let anchor=if let Some(rule)=a.anim.action.wall_rule(){
   if rule.name!=name||rule.clip!=clip||spec.first!=rule.first as usize||spec.midframes!=rule.midframes{return None}
   crate::original_orientation_loop::selector(name,clip)?;
   crate::original_transition_xml::standard_node("NHeel_2")?
  }else if pair{''')
 s=rep(s,'if pair.is_none()&&a.weapon_id=="WPN_ITU_IPRAXHIM_MADE"&&a.weapon.armed()&&source_data_clip(a).starts_with("laido_katana_"){',r'''if let Some(rule)=a.anim.action.wall_rule(){
  let (left,right)=native_pair_alignment_bounds(a);
  crate::original_regular_transition::Regular::prepare_wall(rule,old,prev,a.facing as i32,left,right)?.with_clock(clock)
 }else if pair.is_none()&&a.weapon_id=="WPN_ITU_IPRAXHIM_MADE"&&a.weapon.armed()&&source_data_clip(a).starts_with("laido_katana_"){''')
 # Regular samples are already world-oriented. Convert their root
 # displacement to the local sign expected by the legacy integrator.
 # Keep separate paired/physical entry policies untouched.
 s=rep(s,"delta=p[18].x-r.last_world_root;",r'''delta=p[18].x-r.last_world_root;
  if r.wall_no_repulsion()||action.free()||action.attack()||matches!(action,Move::Roll|Move::BackRoll|Move::FrontFlip|Move::BackFlip|Move::DoubleStepForward|Move::BackHandflip|Move::DashBackwards|Move::ItuSpinCooldown){
   delta=regular_local_root_delta(delta,a.facing);
  }''')
 # Only the successfully prepared wall sample may bypass the ordinary
 # root repulsion. Preserve damping and physical ragdoll collision code.
 import re
 pattern=r"a\.x=\(a\.x\+delta\*a\.facing\+a\.push\*DT\+shift\)\.clamp\(([^;\n]+)\);"
 found=list(re.finditer(pattern,s))
 assert len(found)==1,("wall root integration anchor",len(found))
 m=found[0]
 replacement=r'''let root_next=a.x+delta*a.facing+a.push*DT+shift;
 let no_wall_repulsion=regular_sample.is_some()&&regular.as_ref().is_some_and(|r|r.wall_no_repulsion());
 a.x=if no_wall_repulsion{root_next}else{root_next.clamp('''+m.group(1)+''')};'''
 s=s[:m.start()]+replacement+s[m.end():]
 return s+r'''
/// Convert an already oriented native world displacement back into
/// the local coordinate convention of root_next. Reflection is applied
/// exactly once in the final world result, for either facing.
fn regular_local_root_delta(world_delta:f32,facing:f32)->f32{
 world_delta*facing
}
#[cfg(test)]mod source_wall_runtime_tests{
 use super::*;
 #[test]fn ordinary_regular_root_displacement_preserves_world_direction(){
  for facing in [1.,-1.]{
   for dx in [-17.5,0.,23.25]{
    assert_eq!(regular_local_root_delta(dx,facing)*facing,dx);
   }
  }
 }
 #[test]fn real_regular_punch_root_follows_prepared_world_pose_on_both_sides(){
  use crate::assets::{ClipDb,Library};
  let mut db:ClipDb=serde_json::from_str(include_str!("../assets/fight/clips.json")).unwrap();
  crate::equipment::add_clips(&mut db);crate::ragdoll::add_clips(&mut db);
  let lib=Library{db,pages:vec![],bg:Handle::default(),front:Handle::default()};
  for facing in [1.,-1.]{
   let mut a=Actor::new(0.,facing,crate::inventory::Weapon::Fists);
   for _ in 0..2{advance(&mut a,true,&lib);capture(&mut a,&lib);}
   a.anim.set(Move::Punch);
   let w=crate::combat_timing::window(&a,&lib).expect("exact punch clock");
   a.anim.begin_source(w);
   let mut moved=false;
   for _ in 0..8{
    let before=a.x;
    let previous=a.motion.native_regular.as_ref().map(|r|r.last_world_root)
     .unwrap_or_else(||current_world(&a,&lib)[18].x);
    let c=a.anim.clock.as_mut().unwrap();
    if c.done(){break}
    c.advance(true);a.anim.tick=c.tick();
    advance(&mut a,true,&lib);
    let r=a.motion.native_regular.as_ref().expect("native punch sample");
    let dx=r.last_world_root-previous;
    assert!((a.x-before-dx).abs()<0.01,"facing {facing}, world delta {dx}, applied {}",a.x-before);
    moved|=dx.abs()>0.001;
    assert!(a.motion.blend.is_none());
    capture(&mut a,&lib);
   }
   assert!(moved,"punch fixture must exercise actual root displacement");
  }
 }

 #[test]fn itu_spin_cooldown_keeps_world_root_on_both_facings(){
  use crate::assets::{ClipDb,Library};
  let mut db:ClipDb=serde_json::from_str(include_str!("../assets/fight/clips.json")).unwrap();
  crate::equipment::add_clips(&mut db);crate::ragdoll::add_clips(&mut db);
  let lib=Library{db,pages:vec![],bg:Handle::default(),front:Handle::default()};
  for facing in [1.,-1.]{
   let mut a=Actor::new(0.,facing,crate::inventory::Weapon::Other);
   a.weapon_id="WPN_ITU_IPRAXHIM_MADE".into();
   for _ in 0..3{advance(&mut a,true,&lib);capture(&mut a,&lib);}
   a.anim.set(Move::ItuSpinCooldown);
   let w=crate::combat_timing::window(&a,&lib).expect("original cooldown clock");
   a.anim.begin_source(w);
   let mut count=0;
   for _ in 0..8{
    let before=a.x;
    let previous=a.motion.native_regular.as_ref().map(|r|r.last_world_root)
     .unwrap_or_else(||current_world(&a,&lib)[18].x);
    let c=a.anim.clock.as_mut().unwrap();
    if c.done(){break}
    c.advance(true);a.anim.tick=c.tick();
    advance(&mut a,true,&lib);
    let r=a.motion.native_regular.as_ref().expect("native cooldown sample");
    let dx=r.last_world_root-previous;
    assert!((a.x-before-dx).abs()<0.01,"cooldown facing {facing}");
    assert!(a.motion.blend.is_none());
    count+=1;
    capture(&mut a,&lib);
   }
   assert!(count>0);
  }
 }
 #[test]fn explicit_wall_moves_reach_the_native_physics_buffer(){
  use crate::assets::{ClipDb,Library};
  let mut db:ClipDb=serde_json::from_str(include_str!("../assets/fight/clips.json")).unwrap();
  crate::equipment::add_clips(&mut db);crate::ragdoll::add_clips(&mut db);
  let lib=Library{db,pages:vec![],bg:Handle::default(),front:Handle::default()};
  for action in Move::WALL_MOVES{
   let rule=action.wall_rule().unwrap();
   for facing in [1.,-1.]{
    let mut a=Actor::new(0.,facing,crate::inventory::Weapon::Fists);
    for _ in 0..2{advance(&mut a,true,&lib);capture(&mut a,&lib);}
    a.anim.set(action);
    assert_eq!(a.clip(),rule.clip.as_str());
    assert_eq!(source_move(&a),Some(rule.name.as_str()));
    assert!(attacks(&a).is_empty());
    let w=crate::combat_timing::window(&a,&lib).expect("exact wall movement clock");
    a.anim.begin_source(w);
    let c=a.anim.clock.as_mut().unwrap();c.advance(true);a.anim.tick=c.tick();
    advance(&mut a,true,&lib);
    let r=a.motion.native_regular.as_ref().expect("live wall native entry");
    assert!(r.wall_no_repulsion());
    assert!(a.motion.blend.is_none());
    assert_eq!(r.age,1);
    let p=r.sample(1).unwrap().0;
    assert!((a.x-p[18].x).abs()<0.01);
   }
  }
 }
}
'''

def wall_runtime_timing(s):
 return rep(s,"Move::Roll|Move::BackRoll|Move::FrontFlip|Move::BackFlip|Move::ItuSpinCooldown|Move::DoubleStepForward|Move::BackHandflip|Move::DashBackwards)","Move::Roll|Move::BackRoll|Move::FrontFlip|Move::BackFlip|Move::ItuSpinCooldown|Move::DoubleStepForward|Move::BackHandflip|Move::DashBackwards|Move::WallJump50|Move::WallJump100|Move::WallJump200|Move::WallJump250|Move::WallDashForward50|Move::WallDashForward100|Move::WallJump50Pvp|Move::WallJump100Pvp|Move::WallJump200Pvp|Move::WallJump250Pvp)")

def wall_runtime_core(s):
 # Bypass equipment clip selection for these source-defined moves.
 return rep(s,"pub fn clip(&self)->&'static str{",
 "pub fn clip(&self)->&'static str{if self.anim.action.wall_name().is_some()||self.anim.action.ordinary_kick_name().is_some()||matches!(self.anim.action,Move::Sweep|Move::SourceLowKick|Move::TitanLowKick|Move::SuckerKick){return self.anim.action.clip(self.weapon);}")



def wall_intervals_physics(s):
 # Direct source rows are authoritative for wall actions, including the
 # two different wall-dash moves sharing double_step_forward.
 s=rep(s,"pub fn guard(a:&Actor,attacker:&Actor)->bool{",r'''/// Current interval of an explicitly selected wall action. A planned
/// event index or matching consumed buffer is required; never fall back
/// to the render clock or a different move sharing the same clip.
pub(crate) fn wall_interval(a:&Actor,key:&str)->Option<bool>{
 let rule=a.anim.action.wall_rule()?;
 Some(wall_frame_bounds(a).is_some_and(|(index,last)|rule.interval_at(key,index,last)))
}
/// Unlike the legacy wall_interval compatibility adapter, missing
/// frame evidence is not an inactive interval in XML candidate probes.
pub(crate) fn source_weapon_interval_probe(a:&Actor,name:&str)->Option<bool>{
 if let Some(rule)=a.anim.action.wall_rule(){
  let (index,last)=wall_frame_bounds(a)?;
  return Some(rule.interval_at(name,index,last))
 }
 match name{
  "SemiUninterrupt"=>Some(source_live_local_animation(a)?.semi_uninterrupt),
  "Uninterrupt"=>Some(source_live_local_animation(a)?.uninterrupt),
  _=>{
   // Explicit named intervals must use the same reported source frame
   // as the local lock reader. Step compatibility is restricted to the
   // recovered SelfUninterrupt predicate, not a new movement lock.
   let (index,first,last)=source_live_regular_bounds(a)
    .or_else(||horizontal_dash_sampled_bounds(a))
    .or_else(||if name=="SelfUninterrupt"{source_step_self_interval_bounds(a)}else{None})?;
   crate::original_training_descriptors::source_explicit_animation_interval(source_move(a)?,source_data_clip(a),name,index,first,last)
  },
 }
}
fn wall_last_index(rule:&crate::original_wall_moves::Rule)->Option<i32>{
 let spec=crate::original_regular_transition::spec(&rule.name,&rule.clip)?;
 let last=if spec.end==0{crate::original_absolute_pose::frame_count(&rule.clip)?.checked_sub(1)?}else{spec.end};
 i32::try_from(last).ok()
}
fn wall_frame_bounds(a:&Actor)->Option<(i32,i32)>{
 let rule=a.anim.action.wall_rule()?;
 if a.motion.ragdoll.is_some()||a.hp<=0.{return None}
 let last=wall_last_index(rule)?;
 let index=native_event_index(a).or_else(||{
   let clock=a.anim.source_clock()?;
   if a.motion.sampled_action!=Some(a.anim.action)||a.motion.sampled_source!=Some(rule.name.as_str()){return None}
   let r=a.motion.native_regular.as_ref()?;
   if r.age!=clock.age(){return None}
   Some(r.reported_index(r.age))
 })?;
 Some((index,last))
}
/// Read actual actor animation identity and reported source frame.
 /// Unknown rows and stale render samples cannot become an unlocked
 /// condition. This exposes direct tags/intervals only; inherited
 /// membership and player perk ownership still require their own bridge.
 pub(crate) fn source_live_local_animation(a:&Actor)->Option<crate::original_training_descriptors::SourceLocalAnimationState>{
  let name=source_move(a)?;
  let clip=source_data_clip(a);
  // A sampled idle loop need not own a native Regular entry cursor.
  // Read only a unique, exact original XML row whose local lock
  // predicates are frame-invariant; never infer unlocked from Move::Idle.
  if a.anim.action==Move::Idle&&a.reaction.is_none()&&a.motion.ragdoll.is_none()&&
     a.motion.kinematic.is_some()&&((state_clip_same(a,a.clip())&&
     a.motion.sampled_action==Some(a.anim.action)&&a.motion.sampled_source==Some(name))||discrete_idle_handoff(a)||completed_attack_idle_handoff(a)){
   if let Some(state)=crate::original_training_descriptors::source_local_animation_without_locks(name,clip){
    return Some(state)
   }
  }
  let (index,first,last)=source_live_regular_bounds(a).or_else(||horizontal_dash_sampled_bounds(a))?;
  crate::original_training_descriptors::source_local_animation_state(name,clip,index,first,last)
 }
 /// The original interval predicates share the consumed Regular cursor.
 /// Never derive an interval from elapsed render time or a stale pose.
 fn source_live_regular_bounds(a:&Actor)->Option<(i32,i32,i32)>{
  let name=source_move(a)?;
  let clip=source_data_clip(a);
  let spec=crate::original_regular_transition::spec(name,clip)?;
  let base_first=i32::try_from(spec.first).ok()?;
  let last=i32::try_from(if spec.end==0{crate::original_absolute_pose::frame_count(clip)?.checked_sub(1)?}else{spec.end}).ok()?;
  // A relative or absolute transition can start before or after the
  // default FirstFrame. Read the actual prepared entry only when its
  // sampled identity and age match; never borrow the previous buffer.
  let consumed=(||{
    if a.motion.ragdoll.is_some()||a.motion.sampled_action!=Some(a.anim.action)||a.motion.sampled_source!=Some(name)||
       !state_clip_same(a,a.clip()){return None}
    let clock=a.anim.source_clock()?;
    let r=a.motion.native_regular.as_ref()?;
    if r.age!=clock.age(){return None}
    Some((r.reported_index(r.age),r.entry_first_frame()?))
  })();
  let first=consumed.map_or(base_first,|(_,first)|first);
  let index=native_event_index(a).or_else(||consumed.map(|(index,_)|index))?;
  source_checked_interval_bounds(index,first,last)
 }
 fn source_checked_interval_bounds(index:i32,first:i32,last:i32)->Option<(i32,i32,i32)>{
  (first<=index&&index<=last).then_some((index,first,last))
 }
 /// Compatibility playback consumes a source pose even without Regular.
 /// Use only the exact sampled identity of the three ordinary horizontal
 /// dashes; never invent an unlocked state or extrapolate wall time.
 fn horizontal_dash_sampled_bounds(a:&Actor)->Option<(i32,i32,i32)>{
  let name=a.anim.action.horizontal_dash_name()?;
  if source_move(a)!=Some(name)||a.motion.sampled_source!=Some(name)||
   a.motion.sampled_action!=Some(a.anim.action)||!state_clip_same(a,a.clip())||
   a.motion.kinematic.is_none()||a.motion.ragdoll.is_some()||a.reaction.is_some()||
   a.status.slow!=0||a.status.stun!=0||a.hp<=0.{return None}
  let clip=source_data_clip(a);
  let spec=crate::original_regular_transition::spec(name,clip)?;
  if spec.looped||spec.no_interpolation{return None}
  let first=i32::try_from(spec.first).ok()?;
  let last=i32::try_from(if spec.end==0{crate::original_absolute_pose::frame_count(clip)?.checked_sub(1)?}else{spec.end}).ok()?;
  let clock=a.anim.source_clock()?;
  if clock.age()==0||clock.native_cursor().is_some(){return None}
  // The actual compatibility sample is stored in zero-based half-frame
  // ticks. XML intervals use one-based authored pose indices.
  let index=horizontal_dash_compat_index(a.motion.sample_tick*0.5,first,last)?;
  Some((index,first,last))
 }
 /// A grounded, unblended ordinary step may have no Regular buffer.
 /// Read the actual consumed compatibility pose only when its original
 /// identity and source clock are still current. Do not infer a lock
 /// from a missing direct XML interval or modify free-step admission.
 fn source_step_self_interval_bounds(a:&Actor)->Option<(i32,i32,i32)>{
  if !matches!(a.anim.action,Move::Forward|Move::Back)||
     a.motion.sampled_action!=Some(a.anim.action)||a.motion.sampled_source!=source_move(a)||
     !state_clip_same(a,a.clip())||a.motion.facing!=a.facing||
     a.motion.kinematic.is_none()||a.motion.native_regular.is_some()||
     a.motion.blend.is_some()||a.motion.turn_handoff.is_some()||
     a.motion.ragdoll.is_some()||a.reaction.is_some()||a.status.slow!=0||
     a.status.stun!=0||a.hp<=0.||a.motion.elevation!=0.||a.motion.vertical_speed!=0.{return None}
  let clock=a.anim.source_clock()?;
  if clock.age()==0||clock.native_cursor().is_some(){return None}
  let clip=source_data_clip(a);
  let spec=crate::original_regular_transition::spec(source_move(a)?,clip)?;
  let first=i32::try_from(spec.first).ok()?;
  let last=i32::try_from(if spec.end==0{crate::original_absolute_pose::frame_count(clip)?.checked_sub(1)?}else{spec.end}).ok()?;
  let index=horizontal_dash_compat_index(a.motion.sample_tick*0.5,first,last)?;
  Some((index,first,last))
 }
 fn horizontal_dash_compat_index(frame:f32,first:i32,last:i32)->Option<i32>{
  if !frame.is_finite()||frame<0.||first<1||last<first||frame>last as f32{return None}
  // The final raw pose has zero-based index EndFrame (the native loader
  // resolves zero to clip length - 1). Its authored lock range ends at
  // EndFrame, not EndFrame + 1. Accept that exact terminal sample only;
  // never turn a stale or out-of-range position into an unlocked pose.
  let index=(frame.floor() as i32).checked_add(1)?.min(last);
  (first<=index&&index<=last).then_some(index)
 }
 /// CurrentAnimation membership does not need a Regular transition
 /// cursor. Reaction clocks sample through the compatibility geometry
 /// path; require the consumed pose's exact Move and clip, never just
 /// the coarse action enum or an unconsumed reaction request.
 pub(crate) fn source_sampled_animation_membership(a:&Actor,wanted:&str)->Option<bool>{
  let name=source_move(a)?;
  let clip=source_data_clip(a);
  // Only a committed logical retirement may use the exact lock-free
  // Idle row before its first physical sample. Retain the old pose.
  if completed_attack_idle_handoff(a)&&crate::original_training_descriptors::source_local_animation_without_locks(name,clip).is_some(){
   return crate::original_training_descriptors::source_animation_identity_membership(name,clip,wanted)
  }
  if a.motion.ragdoll.is_some()||a.motion.kinematic.is_none()||
     !state_clip_same(a,a.clip())||a.motion.sampled_action!=Some(a.anim.action)||
     a.motion.sampled_source!=Some(name){return None}
  if let Some((action,reaction_clip,reaction_name))=a.reaction{
   if action!=a.anim.action||reaction_clip!=clip||reaction_name!=name||
      a.anim.source_clock().is_none(){return None}
  }
  crate::original_training_descriptors::source_animation_identity_membership(name,clip,wanted)
 }
 /// Source KeyPressed conditions explicitly exclude both lock intervals.
/// Unknown native pose is not an unlocked interval.
pub(crate) fn wall_key_ready(a:&Actor)->bool{
 let Some(rule)=a.anim.action.wall_rule()else{return false};
 let Some((index,last))=wall_frame_bounds(a)else{return false};
 !rule.interval_at("SemiUninterrupt",index,last)&&!rule.interval_at("Uninterrupt",index,last)
}
/// The exact native IntervalEnd event for this scheduled frame. Consumers
/// must not infer the original action from the event alone.
pub(crate) fn wall_uninterrupt_end(a:&Actor)->bool{
 let Some((action,age,index))=a.motion.wall_end_event else{return false};
 a.anim.action==action&&a.anim.source_clock().is_some_and(|c|c.age()==age)&&native_event_index(a)==Some(index)
}
pub fn guard(a:&Actor,attacker:&Actor)->bool{''')
 s=rep(s,"if a.anim.action==Move::Block{return true}let f=a.anim.frame();","if a.anim.action==Move::Block{return true}if let Some(active)=wall_interval(a,\"Block\"){return active}let f=a.anim.frame();")
 s=rep(s,"if a.anim.action==Move::Block{return true;}motion(a).is_some_and","if a.anim.action==Move::Block{return true;}if let Some(active)=wall_interval(a,\"Block\"){return active;}motion(a).is_some_and")
 s=rep(s,"pub fn unstable(a:&Actor)->bool{","pub fn unstable(a:&Actor)->bool{\n if let Some(active)=wall_interval(a,\"Unstable\"){return a.motion.ragdoll.is_some()||active;}")
 s=rep(s,"planned_event:Option<(&'static str,Move,&'static str,u32,i32)>,","planned_event:Option<(&'static str,Move,&'static str,u32,i32)>,wall_end_event:Option<(Move,u32,i32)>,")
 s=rep(s,"  a.motion.planned_event=plan;",r'''  // Compare the actual reported indices, not elapsed fixed ticks.
  // Repeated samples of the same index do not repeat IntervalEnd.
  let previous=a.motion.planned_event;
  a.motion.wall_end_event=plan.and_then(|(source,action,clip,age,index)|{
   let rule=action.wall_rule()?;
   let prior=previous.filter(|(s,m,c,t,_)|*s==source&&*m==action&&*c==clip&&*t<=age).map(|(_,_,_,_,i)|i);
   rule.interval_end_event("Uninterrupt",prior,index,wall_last_index(rule)?).then_some((action,age,index))
  });
  a.motion.planned_event=plan;''')
 return s+r'''
#[cfg(test)]mod source_wall_interval_live_tests{
 use super::*;
 #[test]fn wall_intervals_follow_native_reported_frame_not_tick(){
  use crate::assets::{ClipDb,Library};
  let mut db:ClipDb=serde_json::from_str(include_str!("../assets/fight/clips.json")).unwrap();
  crate::equipment::add_clips(&mut db);crate::ragdoll::add_clips(&mut db);
  let lib=Library{db,pages:vec![],bg:Handle::default(),front:Handle::default()};
  for action in Move::WALL_MOVES{
   let rule=action.wall_rule().unwrap();
   let mut a=Actor::new(0.,1.,crate::inventory::Weapon::Fists);
   for _ in 0..2{advance(&mut a,true,&lib);capture(&mut a,&lib);}
   a.anim.set(action);
   let w=crate::combat_timing::window(&a,&lib).unwrap();
   a.anim.begin_source(w);
   let spec=crate::original_regular_transition::spec(&rule.name,&rule.clip).unwrap();
   let last=if spec.end==0{crate::original_absolute_pose::frame_count(&rule.clip).unwrap()-1}else{spec.end} as i32;
   let mut frames=0;
   let mut previous=None;
   for _ in 0..300{
    let c=a.anim.clock.as_mut().unwrap();if c.done(){break}
    c.advance(true);a.anim.tick=c.tick();
    prepare_event_step(&mut a,&lib);
    let frame=native_event_index(&a).expect("planned wall interval index");
    assert_eq!(wall_uninterrupt_end(&a),rule.interval_end_event("Uninterrupt",previous,frame,last));
    // The new general source-context reader must agree with the
    // previously validated live wall interval implementation.
    if frame>=rule.first as i32&&frame<=last{
     let state=source_live_local_animation(&a).expect("exact live source context");
     assert_eq!(state.name,rule.name.as_str());
     assert_eq!(state.clip,rule.clip.as_str());
     assert_eq!(state.semi_uninterrupt,rule.interval_at("SemiUninterrupt",frame,last));
     assert_eq!(state.uninterrupt,rule.interval_at("Uninterrupt",frame,last));
    }
    assert_eq!(wall_key_ready(&a),!rule.interval_at("SemiUninterrupt",frame,last)&&!rule.interval_at("Uninterrupt",frame,last));
    previous=Some(frame);
    for name in ["Invulnerable","Evade","Unstable","SemiUninterrupt","Uninterrupt","Block","Throwable","WaspSplit"]{
     assert_eq!(wall_interval(&a,name),Some(rule.interval_at(name,frame,last)));
    }
    advance(&mut a,true,&lib);capture(&mut a,&lib);
    frames+=1;
    if native_regular_finished(&a){break}
   }
   assert!(frames>0);
   a.anim.set(Move::Idle);
   assert_eq!(wall_interval(&a,"Evade"),None);
   assert!(source_live_local_animation(&a).is_none());
  }
 }
}
'''

def wall_intervals_core(s):
 # Only a fresh source-selected, different wall movement may interrupt
 # another wall move after both locks. Ordinary actions are unchanged.
 s=rep(s,"let desired=crate::equipment::resolve(a,desired);","let desired=if (ordinary_selected&&selected_entry.as_ref().is_some_and(|(action,_)|*action==desired))||desired.wall_name().is_some()||desired.ordinary_kick_name().is_some()||matches!(desired,Move::Sweep|Move::SourceLowKick|Move::DoubleSweep|Move::TitanLowKick|Move::SuckerKick)||desired.disciple_name().is_some(){desired}else{crate::equipment::resolve(a,desired)};")
 s=rep(s,"}else if a.anim.action.free()&&crate::combat_timing::may_change_free_move(a,desired){a.anim.set(desired);}",
 r'''}else if let Some((_,entry))=selected_entry.filter(|(action,_)|ordinary_selected&&*action==desired){
  // The selector owns the exact entry; never evaluate XML or shift the cursor again.
  source_start_armed_entry(a,desired,entry);
  }else if !ordinary_selected&&source_rapid_movement(desired)&&queued_movement_allowed(a,desired,lib){
  a.anim.set(desired);
 }else if !ordinary_selected&&(a.anim.action.free()||(desired.wall_name().is_some()&&desired!=a.anim.action&&physics::wall_key_ready(a))||source_other_advanced_interruptible(a,desired))&&crate::combat_timing::may_change_free_move(a,desired){
  // A logical Idle retirement may leave the preceding attack as the
  // consumed physical identity. A fresh same-identity entry must not
  // inherit its old Regular cursor or events, even when the new age
  // equals the old age. Keep kinematic pose and captured history intact.
  if a.anim.action!=desired{physics::reset_consumed_attack_restart(a,desired);}
  a.anim.set(desired);
 }''')
 # Reject melee contacts before consuming the attack interval's hit mask.
 # Projectile producers have separate lifecycle semantics; do not destroy
 # a projectile merely because a target is currently evading.
 import re
 for key,victim in [("ab","b"),("ba","a")]:
  pattern=r"let "+key+r"=(combat::detect\([^;\n]+\));"
  found=list(re.finditer(pattern,s))
  assert len(found)==1,("wall melee interval anchor",key,len(found))
  m=found[0]
  replacement="let "+key+"=if physics::wall_interval("+victim+',\"Invulnerable\")==Some(true){vec![]}else{'+m.group(1)+"};"
  s=s[:m.start()]+replacement+s[m.end():]
 return s

def wall_intervals_timing(s):
 # Ordinary movement admission stays immediate. Only wall moves retain
 # their source interval locks; the upstream pacing gate is now unconditional.
 return rep(s,"pub(crate) fn may_change_free_move(_a:&Actor,_desired:Move)->bool{\n true\n}",
 r'''pub(crate) fn may_change_free_move(a:&Actor,desired:Move)->bool{
 if a.anim.action==desired{return true;}
 if a.anim.action.wall_name().is_some(){
  return crate::physics::wall_interval(a,"Uninterrupt")==Some(false)&&
         crate::physics::wall_interval(a,"SemiUninterrupt")==Some(false);
 }
 true
}''')

def frame_shift_timing(s):
 s=rep(s,"pub(crate) fn window(a:&Actor,lib:&Library)->Option<Window>{","fn source_base_window(a:&Actor,lib:&Library)->Option<Window>{")
 return s+r'''
/// The shifted entry belongs to the current Animator clock. A new action
/// resets that clock, so no sticky offset can leak into the next move.
/// Preserve the established Window coordinate convention: add the
/// source-frame delta to its ordinary entry, not a guessed absolute index.
pub(crate) fn double_sweep_clock_entry(a:&Actor,lib:&Library)->Option<usize>{
 if a.anim.action!=Move::DoubleSweep{return None}
 let base=source_base_window(a,lib)?;
 let clock=a.anim.source_clock()?;
 let delta=(clock.window.first as usize).checked_sub(base.first as usize)?;
 crate::original_regular_transition::spec("DoubleSweep","double_sweep")?.first.checked_add(delta)
}
pub(crate) fn double_sweep_shifted_window(a:&Actor,lib:&Library,first:usize)->Option<Window>{
 if a.anim.action!=Move::DoubleSweep{return None}
 let mut w=source_base_window(a,lib)?;
 let base=crate::original_regular_transition::spec("DoubleSweep","double_sweep")?;
 let delta=first.checked_sub(base.first)?;
 if delta==0{return None}
 let shifted=(w.first as usize).checked_add(delta)?;
 if shifted>=w.end as usize{return None}
 w.first=shifted as _;
 Some(w)
}
/// AxeKick uses the same source clock ownership as DoubleSweep.
/// The original frame is a relative cursor, not a render tick.
pub(crate) fn axe_kick_clock_entry(a:&Actor,lib:&Library)->Option<usize>{
 if a.anim.action!=Move::AxeKick{return None}
 let base=source_base_window(a,lib)?;
 let clock=a.anim.source_clock()?;
 let delta=(clock.window.first as i64)-(base.first as i64);
 let first=crate::original_regular_transition::spec("AxeKick","air_axe_kick")?.first as i64;
 usize::try_from(first.checked_add(delta)?).ok()
}
pub(crate) fn axe_kick_shifted_window(a:&Actor,lib:&Library,first:usize)->Option<Window>{
 if a.anim.action!=Move::AxeKick{return None}
 let mut w=source_base_window(a,lib)?;
 let base=crate::original_regular_transition::spec("AxeKick","air_axe_kick")?;
 let delta=i64::try_from(first).ok()?.checked_sub(i64::try_from(base.first).ok()?)?;
 let shifted=(w.first as i64).checked_add(delta)?;
 if shifted<0||shifted>=w.end as i64{return None}
 w.first=shifted as _;
 Some(w)
}
/// Only explicitly mapped ordinary or equipped attacks share this clock.
fn source_mapped_shift_action(a:&Actor)->bool{
 if matches!(a.anim.action,Move::DoubleJumpKick|Move::TwoFootJumpKick|Move::ElbowStrike|Move::BackFlipKick|
  Move::Sweep|Move::SourceLowKick|Move::TitanLowKick|Move::SuckerKick){return true}
 if a.anim.action==Move::LowKick&&!a.weapon.armed(){return true}
 if a.weapon.armed(){
  matches!(a.anim.action,Move::Punch|Move::Heavy|Move::Double|Move::Spin|Move::Upper|Move::Low|Move::Super)
 }else{
  matches!(a.anim.action,Move::Punch|Move::Heavy|Move::Double|Move::Spin|Move::Upper|Move::Low|
   Move::HighKick|Move::HighKneeUp|Move::Kick|Move::BackKick|Move::ReverseJumpKick|Move::ShortJumpKick|
   Move::JumpKick|Move::DodgeReverseKick|Move::DodgeKick)
 }
}
/// Map an authored ordinary or equipped frame into existing Window coordinates.
pub(crate) fn weapon_shifted_window(a:&Actor,lib:&Library,first:usize)->Option<Window>{
 if !source_mapped_shift_action(a){return None}
 let mut w=source_base_window(a,lib)?;
 let spec=crate::original_regular_transition::spec(crate::physics::source_move(a)?,a.clip())?;
 let delta=i64::try_from(first).ok()?.checked_sub(i64::try_from(spec.first).ok()?)?;
 let shifted=(w.first as i64).checked_add(delta)?;
 if shifted<0||shifted>=w.end as i64{return None}
 w.first=shifted.try_into().ok()?;
 Some(w)
}
/// Compatibility pose bridges may only use an actual unshifted clock.
pub(crate) fn unshifted_source_clock(a:&Actor,lib:&Library)->bool{
 let Some(clock)=a.anim.source_clock()else{return false};
 source_base_window(a,lib).is_some_and(|w|w.first==clock.window.first&&w.end==clock.window.end)
}
pub(crate) fn weapon_clock_entry(a:&Actor,lib:&Library)->Option<usize>{
 if !source_mapped_shift_action(a){return None}
 let spec=crate::original_regular_transition::spec(crate::physics::source_move(a)?,a.clip())?;
 let base=source_base_window(a,lib)?;
 let clock=a.anim.source_clock()?;
 let delta=(clock.window.first as i64).checked_sub(base.first as i64)?;
 usize::try_from(i64::try_from(spec.first).ok()?.checked_add(delta)?).ok()
}
pub(crate) fn window(a:&Actor,lib:&Library)->Option<Window>{
 let w=source_base_window(a,lib)?;
 if let Some(first)=weapon_clock_entry(a,lib){
  let spec=crate::original_regular_transition::spec(crate::physics::source_move(a)?,a.clip())?;
  if first!=spec.first{return weapon_shifted_window(a,lib,first)}
 }
 if a.anim.action==Move::AxeKick{
  if let Some(first)=axe_kick_clock_entry(a,lib){
   let base=crate::original_regular_transition::spec("AxeKick","air_axe_kick")?;
   if first!=base.first{return axe_kick_shifted_window(a,lib,first)}
  }
 }
 if a.anim.action==Move::DoubleSweep{
  if let Some(first)=double_sweep_clock_entry(a,lib){
   let base=crate::original_regular_transition::spec("DoubleSweep","double_sweep")?;
   if first>base.first{return double_sweep_shifted_window(a,lib,first)}
  }
 }
 Some(w)
}
'''

def frame_shift_physics(s):
 s=rep(s,"fn regular_entry_spec(a:&Actor,lib:&Library)->Option<(crate::original_regular_transition::Spec,usize)>{","fn base_regular_entry_spec(a:&Actor,lib:&Library)->Option<(crate::original_regular_transition::Spec,usize)>{")
 return s+r'''
fn regular_entry_spec(a:&Actor,lib:&Library)->Option<(crate::original_regular_transition::Spec,usize)>{
 let (spec,anchor)=base_regular_entry_spec(a,lib)?;
 let first=match a.anim.action{
  Move::DoubleSweep=>crate::combat_timing::double_sweep_clock_entry(a,lib)?,
  Move::AxeKick=>crate::combat_timing::axe_kick_clock_entry(a,lib).unwrap_or(spec.first),
  _=>crate::combat_timing::weapon_clock_entry(a,lib).unwrap_or(spec.first),
 };
 if first==spec.first{return Some((spec,anchor))}
 let first=i32::try_from(first).ok()?;
 Some((spec.with_transition_entry(source_data_clip(a),first,first)?,anchor))
}
/// Match the actual consumed native frame of the old action. Do not use
/// presentation ticks or a sample left over from a different movement.
pub(crate) fn double_sweep_shift_source_frame(a:&Actor)->Option<i32>{
 if a.anim.action!=Move::Sweep||source_move(a)!=Some("Sweep")||
  a.motion.sampled_action!=Some(Move::Sweep)||a.motion.sampled_source!=Some("Sweep")||
  !state_clip_same(a,a.clip()){return None}
 let clock=a.anim.source_clock()?;
 let r=a.motion.native_regular.as_ref()?;
 if r.age!=clock.age(){return None}
 Some(r.reported_index(r.age))
}
/// Require the consumed source pose and clock to agree on the old frame.
pub(crate) fn axe_kick_shift_source_frame(a:&Actor)->Option<i32>{
 let name=source_move(a)?;
 if a.motion.ragdoll.is_some()||a.motion.sampled_action!=Some(a.anim.action)||
  a.motion.sampled_source!=Some(name)||!state_clip_same(a,a.clip()){return None}
 let clock=a.anim.source_clock()?;
 let r=a.motion.native_regular.as_ref()?;
 if r.age!=clock.age(){return None}
 Some(r.reported_index(r.age))
}
/// A newly admitted entry must not reuse the previous Regular buffer
/// or its pending event, even when both clocks have the same age or
/// a chain returns to a previous identity before a new pose is consumed.
/// Keep the consumed pose and previous world history for alignment.
pub(crate) fn invalidate_weapon_restart(a:&mut Actor){
 preserve_uncaptured_itu_seed(a);
 a.motion.completed_attack_handoff=false;
 // A new admitted entry also owns a fresh compatibility seed bridge.
 // Preserve the actual consumed poses, never a former target pose.
 a.motion.turn_handoff=None;
 a.motion.turn_pair_swap=false;
 a.motion.native_regular=None;
 a.motion.planned_event=None;
 a.motion.wall_end_event=None;
}
/// Compatibility admission after logical Idle retirement. The consumed
/// pose is still the old attack; reset only the controller, not the pose.
pub(crate) fn reset_consumed_attack_restart(a:&mut Actor,desired:Move){
 if desired.attack()&&a.motion.sampled_action==Some(desired){
  invalidate_weapon_restart(a);
 }
}
#[cfg(test)]mod source_repeat_event_reset_tests{
 use super::*;
 #[test]fn repeated_identity_discards_pending_events_but_keeps_sample_identity(){
  let mut a=Actor::new(0.,1.,crate::inventory::Weapon::Fists);
  a.anim.set(Move::Punch);
  a.motion.sampled_action=Some(Move::Punch);
  a.motion.sampled_source=Some("Punch");
  // Deliberately dirty synthetic event records from the prior attack.
  a.motion.planned_event=Some(("Punch",Move::Punch,"punch",9,12));
  a.motion.wall_end_event=Some((Move::Punch,9,12));
  invalidate_weapon_restart(&mut a);
  assert!(a.motion.planned_event.is_none());
  assert!(a.motion.wall_end_event.is_none());
  assert!(a.motion.native_regular.is_none());
  assert_eq!(a.motion.sampled_action,Some(Move::Punch));
  assert_eq!(a.motion.sampled_source,Some("Punch"));
 }
 #[test]fn compatibility_repeat_after_logical_idle_retires_old_events_without_losing_history(){
  let mut a=Actor::new(0.,1.,crate::inventory::Weapon::Fists);
  a.motion.sampled_action=Some(Move::Punch);
  let p=[Vec3::splat(1.);crate::transition::N];
  let q=[Vec3::splat(2.);crate::transition::N];
  a.motion.previous_world=Some(p);a.motion.last_world=Some(q);
  a.motion.planned_event=Some(("HighPunch",Move::Punch,"high_punch",1,1));
  a.motion.wall_end_event=Some((Move::Punch,1,1));
  reset_consumed_attack_restart(&mut a,Move::Kick);
  assert!(a.motion.planned_event.is_some());
  reset_consumed_attack_restart(&mut a,Move::Punch);
  assert!(a.motion.planned_event.is_none()&&a.motion.wall_end_event.is_none());
  assert_eq!(a.motion.previous_world,Some(p));
  assert_eq!(a.motion.last_world,Some(q));
  assert_eq!(a.motion.sampled_action,Some(Move::Punch));
 }
 #[test]fn selected_mixed_chain_discards_old_events_even_when_returning_to_prior_identity(){
  use crate::assets::{ClipDb,Library};
  let mut db:ClipDb=serde_json::from_str(include_str!("../assets/fight/clips.json")).unwrap();
  crate::equipment::add_clips(&mut db);crate::ragdoll::add_clips(&mut db);
  let lib=Library{db,pages:vec![],bg:Handle::default(),front:Handle::default()};
  for sign in [1.,-1.]{
   let mut a=Actor::new(0.,sign,crate::inventory::Weapon::Fists);
   a.anim.set(Move::Punch);
   a.motion.sampled_action=Some(Move::Punch);
   a.motion.sampled_source=Some("HighPunch");
   let chain=[Move::Punch,Move::HighKick,Move::Sweep,Move::DoubleSweep,Move::ElbowStrike,
    Move::Punch,Move::BackFlipKick,Move::LowKick];
   // Post-admission contract only: no claim that these arbitrary
   // links satisfy the original selector at every source frame.
   for i in 0..32{
    let desired=chain[i%chain.len()];
    let previous=a.anim.action;
    let mut target=a.clone();target.anim.set(Move::Idle);target.anim.set(desired);
    let w=crate::combat_timing::window(&target,&lib).expect("mapped chain window");
    a.anim.tick=9;a.anim.hit_mask=3;a.anim.connected=true;
    a.motion.planned_event=Some(("HighPunch",previous,"punch",9,12));
    a.motion.wall_end_event=Some((previous,9,12));
    // Exercise both ordinary and explicit-clock handoffs. A repeat
    // must carry a clock; a different action may have ordinary entry.
    let entry=if previous==desired||i%2==0{Some(w)}else{None};
    // The animation tick starts at the source Window coordinate,
    // not necessarily zero. Compare with a fresh identical entry.
    if let Some(w)=entry{target.anim.begin_source(w);}
    crate::core::source_start_armed_entry(&mut a,desired,entry);
    assert_eq!(a.anim.action,desired);
    assert_eq!(a.anim.tick,target.anim.tick);
    assert_eq!(a.anim.hit_mask,0);
    assert!(!a.anim.connected);
    assert!(a.motion.planned_event.is_none());
    assert!(a.motion.wall_end_event.is_none());
    assert!(a.motion.native_regular.is_none());
    assert_eq!(a.motion.sampled_action,Some(Move::Punch));
    assert_eq!(a.motion.sampled_source,Some("HighPunch"));
    assert_eq!(a.anim.source_clock().map(|c|c.age()),target.anim.source_clock().map(|c|c.age()));
   }
  }
 }
}
pub(crate) fn weapon_shift_ready(a:&Actor,lib:&Library)->bool{
 if a.status.slow!=0||a.status.native_clock.multiplier()!=1{return false}
 let Some((spec,_))=regular_entry_spec(a,lib)else{return false};
 crate::combat_timing::weapon_clock_entry(a,lib)==Some(spec.first)&&can_start_native_clock(a,lib)
}
pub(crate) fn axe_kick_shift_ready(a:&Actor,lib:&Library)->bool{
 if a.status.slow!=0||a.status.native_clock.multiplier()!=1{return false}
 let Some((spec,_))=regular_entry_spec(a,lib)else{return false};
 crate::combat_timing::axe_kick_clock_entry(a,lib)==Some(spec.first)&&can_start_native_clock(a,lib)
}
pub(crate) fn double_sweep_shift_ready(a:&Actor,lib:&Library)->bool{
 if a.status.slow!=0||a.status.native_clock.multiplier()!=1{return false}
 let Some((spec,_))=regular_entry_spec(a,lib)else{return false};
 crate::combat_timing::double_sweep_clock_entry(a,lib)==Some(spec.first)&&can_start_native_clock(a,lib)
}
'''

def wall_intervals_throw(s):
 # The generic throw adapter currently reads closed numeric ranges. Wall
 # rows have open-ended Throwable and require the native index instead.
 s=rep(s,'let name=get("Name").or(get("ID"))?;let movement=crate::physics::source_move(actor)?;',
 'let name=get("Name").or(get("ID"))?;if let Some(active)=crate::physics::wall_interval(actor,name){return Some(not(active));}let movement=crate::physics::source_move(actor)?;')
 s=rep(s," let titan=crate::original_mod_namespace::titan_flag(a,b);"," if crate::physics::wall_interval(b,\"Throwable\")==Some(false){return None}\n let titan=crate::original_mod_namespace::titan_flag(a,b);")
 return s


def horizontal_dash_core(s):
 # The existing ga/gb arbitration is earlier than the general player
 # selector. Resolve throw Keys here, before ga consumes the request.
 s=rep(s,"let ga=","finish_discrete_movement_before_input(a,&lib);let mut paired_throw_started=false;c.native_special_tie_choice=None;c.native_special_tie_blocked=false;c.resolve_fixed_tick_projectiles(a.facing);c.resolve_fixed_tick_throw(a.facing,ai::can_grab(a,b));let ga=")
 # A physical throw may not preempt a strictly higher resolved XML attack.
 s=rep(s,"let ga=std::mem::take(&mut c.grab)&&ai::can_grab(a,b);",
       "let ga=std::mem::take(&mut c.grab)&&c.native_physical_commands_allowed()&&ai::can_grab(a,b)&&(home||!source_physical_throw_preempted(&mut c,a,b,&lib,!ff.boss191.kibo_input_held));")
 # The complete throw overlay reports actual pair admission. A rejected
 # pair must not suppress the ordinary selector; a started pair owns the tick.
 s=rep(s,"let _=begin_throw(x,y,if i==0{grab_direction}else{None},i==0,i+1);",
       "paired_throw_started=begin_throw(x,y,if i==0{grab_direction}else{None},i==0,i+1);")
 # Titan used to start after ordinary animation selection. Move actual
 # pair admission to the same point as ordinary throws, before the selector.
 titan_dispatch="if let Some(i)=grab{if crate::boss191::titan(&ff.actors[i]){crate::boss191::start_titan(ff,i,if i==0{grab_direction}else{None},i==0,i+1);}}"
 s=rep(s,titan_dispatch,"")
 s=rep(s,"let kibo_key=", "if let Some(i)=grab{if crate::boss191::titan(&ff.actors[i]){let empty=ff.boss191.pair.is_none();crate::boss191::start_titan(ff,i,if i==0{grab_direction}else{None},i==0,i+1);paired_throw_started|=empty&&ff.boss191.pair.is_some();}}let [a,b]=&mut ff.actors;let kibo_key=")
 # A cooldown entry is not ownership. Report actual admission, not
 # merely the requested Kibo chord. Failed pair requests do not win.
 s=rep(s,"let kibo_cast=kibo_pressed&&","let kibo_requested=kibo_pressed&&")
 s=rep(s,"&&grab.is_none();","&&!paired_throw_started;")
 s=rep(s,'if kibo_cast{if let Some(p)=a.enchants.iter().find(|e|e.id=="PERK_ABILITY_KIBO_THOUSANDS_CUT"){a.status.extra.boss_wait.insert(p.id.clone(),crate::boss::cooldown(p));a.cooldown=60;crate::boss191::start_kibo(a);}}',
       'let kibo_cast=kibo_requested&&c.native_physical_commands_allowed()&&source_kibo_ready(a,b)&&(home||!source_special_preempted(&mut c,a,b,&lib,"KiboAbilityStartPlayer",false))&&source_try_kibo(a,b);')
 # Only the existing single-tick input consumer selects a new move.
 # Keep the port's current free-action gate and source step locks.
 s=rep(s,"let desired=c.action(a.facing);\n // Consume the lower-diagonal tap",
 "finish_discrete_movement_before_input(a,lib);c.resolve_fixed_tick_projectiles(a.facing);let desired=player_control_gameplay(c,a,None,lib);\n // Consume the lower-diagonal tap")
 s=rep(s,"let pa=if kibo_cast{Move::Idle}else{c.action(a.facing)};",
 "let pa=if kibo_cast||paired_throw_started{source_consume_special_attack_batch(&mut c,true);Move::Idle}else{player_control_gameplay(&mut c,a,Some(b),&lib)};")
 return s+r'''
/// Bind the recovered advanced Keys interpreter to actual actor state.
 /// The caller must pass explicit ownership and the verified source
 /// skeleton / round predicates. Do not equate imported clips, player
 /// level or the Disciple template with the current player's ownership.
 /// This is a candidate probe until inherited tags and player progression
 /// are connected; it does not bypass the ordinary gameplay admission gate.
 pub(crate) fn source_live_advanced_candidates(
   event:&crate::original_key_buffer::KeyEvent,a:&Actor,b:Option<&Actor>,
   owned_perks:&[&str],skeleton_is_source_type:Option<bool>,round_is_fight:Option<bool>,
 )->Option<Vec<crate::original_key_buffer::AdvancedAttack>>{
   use crate::original_key_buffer::{AdvancedAttackContext,source_advanced_eligible};
   if !matches!(a.facing,1.0|-1.0){return None}
   let state=physics::source_live_local_animation(a)?;
   let titan=if let Some(b)=b{crate::original_mod_namespace::titan_flag(a,b)}
     else{a.status.native_mod_namespace.exists(crate::original_mod_namespace::TITAN_NAMESPACE,crate::original_mod_namespace::TITAN_FLAG)};
   let no_move=a.status.native_mod_namespace.exists(crate::original_mod_namespace::NO_MOVE_NAMESPACE,crate::original_mod_namespace::NO_MOVE_FLAG);
   let context=AdvancedAttackContext::from_verified_state(
     owned_perks,skeleton_is_source_type,a.armor_id=="BODY_GATEKEEPER",
     &state.tags,state.name,Some((state.semi_uninterrupt,state.uninterrupt)),
     round_is_fight,titan,no_move)?;
   Some(source_advanced_eligible(event,a.facing as i32,&context))
 }
/// Player-facing adapter: use the round-bound, persisted ownership and
 /// actual Skeleton slot. No implicit grant and no opponent perks.
 pub(crate) fn source_player_advanced_candidates(
   event:&crate::original_key_buffer::KeyEvent,a:&Actor,b:Option<&Actor>,round_is_fight:Option<bool>,
 )->Option<Vec<crate::original_key_buffer::AdvancedAttack>>{
   let owned:Vec<&str>=a.source_move_perks.iter().map(String::as_str).collect();
   source_live_advanced_candidates(event,a,b,&owned,a.source_skeleton_compatible,round_is_fight)
 }
/// Fixed-tick candidate stage of the live player selector. No event is
/// re-read from the mutable history or replayed on the next simulation tick.
/// The five advanced attacks have explicit entry bridges below; the
/// global native selector and inherited membership remain separate work.
fn refresh_player_advanced_candidates(c:&mut Controls,a:&Actor,b:Option<&Actor>,round_is_fight:Option<bool>,lib:Option<&Library>){
 // Resolve the original key snapshot against the fighter on this tick.
 // Clear the latch on an empty batch; a release is never a new attack.
 c.native_directional_attack=c.native_advanced_events.directional_action(a.facing);
 // A physical double is a one-tick request, not a held button.
 // Preserve an independent explicit keyboard shortcut on an empty batch.
 let previous_sequence=c.native_punch_sequence.take();
 if previous_sequence.is_some(){c.double=false;}
 if let Some(sequence)=c.native_advanced_events.punch_sequence(a.facing){
  c.native_punch_sequence=Some(sequence);c.double=true;
 }
 // Retain every main-queue route for this fixed tick, including release
 // and non-attack presses. Only the verified Punch/Kick projection below
 // may admit an attack; an unresolved release is not a new press.
 c.native_physical_batch=c.native_advanced_events.take_main();
 // Record weapon-bound XML priorities per accepted press, independently
 // of legacy winner latches. Full template eligibility is still required.
 let scene=if round_is_fight==Some(true)&&b.is_some(){Some(10)}else{None};
 let registration_enemy=if scene==Some(10){b}else{None};
 // Refresh separately from physical event dispatch. The first fixed tick
 // initializes the registry; later changes replace it without replaying input.
 SourceLockRegistry::refresh(&mut c.source_lock_registry,source_weapon_template_table(),a,registration_enemy,scene);
 let registry=c.source_lock_registry.as_ref();
 c.native_weapon_priority_candidates=c.native_physical_batch.iter()
  .filter(|e|e.route.code==2&&!e.route.event_flag&&matches!(e.edge.key,9|10))
  .map(|e|{
   let mut rows=source_weapon_priority_candidates(&e.edge,a,b,round_is_fight,lib);
   if let Some(registry)=registry{
    for (_,_,probes) in &mut rows{
     if let Some(probes)=probes{
      for probe in probes{
       probe.merged_locks=registry.probe(probe.direct_order);
       probe.registration_admission=registry.admission(probe.direct_order);
       probe.registration_event_membership=registry.event_membership(probe.direct_order,e.route.code as i32);
      }
     }
    }
   }
   let ranking=rank_weapon_candidate_rows(&rows);
   (e.edge.clone(),rows,ranking)
  }).collect();
 // Dispatch by selector event code, not the physical buffer enum.
 // Original moves.xml audit 47615698186 found no direct or inherited
 // KeyReleased declarations in 1548 moves / 164 templates. Preserve the
 // route and its snapshot without inventing a release-triggered action.
 // Other event sources and actor +0x160 lifecycle remain unverified.
 c.native_advanced_candidates=c.native_physical_batch.iter().filter_map(|event|{
  match event.route.code{
   2 if !event.route.event_flag&&matches!(event.edge.key,9|10)=>{
    let candidates=source_player_advanced_candidates(&event.edge,a,b,round_is_fight).map(|mut candidates|{
     candidates.retain(|candidate|!source_name_excluded(source_weapon_template_table(),&a.source_registration_filter,candidate.source_name()));
     candidates
    });
    Some((event.edge.clone(),candidates))
   },
   3=>None,
   _=>None,
  }
 }).collect();
}
/// Exact original movement-name priority lookup. Repeated XML names
/// with different/missing Priority are unresolved, not a default value.
fn unique_explicit_weapon_priority(rows:&[Option<i32>])->Option<i32>{
 let first=rows.first().copied().flatten()?;
 rows.iter().all(|v|*v==Some(first)).then_some(first)
}
fn source_weapon_motion_name(a:&Actor,action:Move)->Option<String>{
 if !a.weapon.armed()||a.weapon_id.is_empty()||crate::equipment::item(&a.weapon_id).is_none(){return None}
 Some(crate::equipment::motion(a,action)?.name.clone())
}
fn source_weapon_move_priority(a:&Actor,action:Move)->Option<(String,i32)>{
 source_named_move_priority(&source_weapon_motion_name(a,action)?)
}
fn source_named_move_priority(name:&str)->Option<(String,i32)>{
 static PRIORITIES:std::sync::OnceLock<std::collections::BTreeMap<String,Vec<Option<i32>>>>=std::sync::OnceLock::new();
 let rows=PRIORITIES.get_or_init(||serde_json::from_str(include_str!("../assets/data/original_explicit_move_priorities.json"))
  .expect("verified original XML movement priorities"));
 let priority=unique_explicit_weapon_priority(rows.get(name)?)?;
 Some((name.to_owned(),priority))
}
/// Source XML nodes retain attributes and child order; no flattening of
/// Operator/Keys, Locks or Events. The direct and inherited declarations
/// remain separate because native template merge semantics are incomplete.
#[derive(Debug,Clone,PartialEq,Eq,serde::Deserialize)]
struct WeaponXmlNode{
 tag:String,attrs:std::collections::BTreeMap<String,String>,children:Vec<WeaponXmlNode>,
}
#[derive(Debug,serde::Deserialize)]
struct WeaponXmlDeclaration{
 order:usize,name:String,templates:Vec<String>,blocks:Vec<WeaponXmlNode>,
 #[serde(default)] priority:Option<i32>,
 #[serde(default)] no_animation:Option<String>,
 // Full authored attributes and direct child tags, not just the
 // Conditions/Locks/Events projection. Unknown content is not inert.
 #[serde(default)] attrs:Option<std::collections::BTreeMap<String,String>>,
 #[serde(default)] child_tags:Option<Vec<String>>,
 #[serde(default)] transitions:Option<Vec<WeaponXmlNode>>,
}
#[derive(Debug,serde::Deserialize)]
struct WeaponTemplateTable{
 moves:std::collections::BTreeMap<String,Vec<WeaponXmlDeclaration>>,
 templates:std::collections::BTreeMap<String,Vec<WeaponXmlDeclaration>>,
}
#[derive(Debug)]
pub(crate) struct SourceWeaponTemplateProbe{
 pub(crate) direct_order:usize,
 // name, order, local Conditions probe, Locks present, Events present, local Locks probe.
 pub(crate) declarations:Vec<(String,usize,Option<bool>,bool,bool,Option<bool>)>,
 pub(crate) unresolved_templates:Vec<String>,
 pub(crate) priority:Option<i32>,
 pub(crate) no_animation:Option<bool>,
 pub(crate) direct_admission:Option<bool>,
 // Native reader input lists, separate from runtime admission.
 merged_blocks:Option<WeaponMergedBlocks>,
 pub(crate) merged_conditions:Option<bool>,
 // Diagnostic only until original lock registration/execution is bound.
 pub(crate) merged_locks:Option<bool>,
 pub(crate) lock_registration_pending:bool,
 // Locks followed by the post-Locks exclusion predicate; diagnostic until source producers are complete.
 pub(crate) registration_admission:Option<bool>,
 // Actual source bucket membership, separate from XML event predicates.
 pub(crate) registration_event_membership:Option<bool>,
 pub(crate) merged_key_event:Option<bool>,
 pub(crate) inheritance_pending:bool,
}
/// Only the audited Keys subset and explicit Boolean operators are
/// interpreted. Unknown actor predicates remain unknown, including
/// under negation. This is not a full movement eligibility decision.
fn weapon_key_condition_probe(node:&WeaponXmlNode,event:&crate::original_key_buffer::KeyEvent,facing:i32,leaf:&impl Fn(&WeaponXmlNode)->Option<bool>)->Option<bool>{
 use crate::original_key_buffer::KeyCondition;
 let not=match node.attrs.get("Not").map(String::as_str){None|Some("0")=>false,Some("1")=>true,_=>return None};
 if !matches!(facing,1|-1){return None}
 let value=match node.tag.as_str(){
  "Keys"=>{
   if node.attrs.keys().any(|k|k!="Not"){return None}
   let mut keys=Vec::new();
   for child in &node.children{
    if child.tag!="Key"||!child.children.is_empty()||child.attrs.keys().any(|k|k!="Type"&&k!="PressType"){return None}
    keys.push((child.attrs.get("Type").map_or("",String::as_str),child.attrs.get("PressType").map_or("",String::as_str)));
   }
   Some(KeyCondition::from_xml_keys(&keys,false).matches_context(&event.snapshot,false,facing,true))
  },
  "Conditions"|"Locks"|"Operator"=>{
   let and=if matches!(node.tag.as_str(),"Conditions"|"Locks"){
    if node.attrs.keys().any(|k|k!="Not"){return None} true
   }else{
    if node.attrs.keys().any(|k|k!="Not"&&k!="Type"){return None}
    match node.attrs.get("Type").map(String::as_str){Some("And")=>true,Some("Or")=>false,_=>return None}
   };
   let mut unknown=false;
   for child in &node.children{
    match weapon_key_condition_probe(child,event,facing,leaf){
     Some(v) if v!=and=>return Some(v^not),
     None=>unknown=true,
     _=>{},
    }
   }
   if unknown{None}else{Some(and)}
  },
  _=>leaf(node),
 };
 value.map(|v|v^not)
}
/// Read only already source-bound actor state, never infer from host
/// action or wall-clock time. Unsupported attributes remain unresolved.
/// XML distance subset shared with the verified down-kick competitors.
/// Only Me/Pivot -> Enemy/Nodes on X is bound here. Do not silently
/// reinterpret another axis, endpoint, or additional attribute.
fn weapon_distance_probe(node:&WeaponXmlNode,enemy_distance:impl FnOnce(&str)->Option<f32>)->Option<bool>{
 if node.tag!="Distance"||node.attrs.keys().any(|k|!matches!(k.as_str(),"Axis"|"Min"|"Max"|"Not"))||
    node.attrs.get("Axis").map(String::as_str)!=Some("X"){return None}
 let [from,to]=node.children.as_slice()else{return None};
 if from.tag!="From"||!from.children.is_empty()||from.attrs.len()!=2||
    from.attrs.get("Player").map(String::as_str)!=Some("Me")||
    from.attrs.get("Object").map(String::as_str)!=Some("Pivot"){return None}
 if to.tag!="To"||!to.children.is_empty()||to.attrs.len()!=3||
    to.attrs.get("Player").map(String::as_str)!=Some("Enemy")||
    to.attrs.get("Object").map(String::as_str)!=Some("Nodes"){return None}
 let part=to.attrs.get("Part")?.as_str();
 if !matches!(part,"NPivot"|"NTop"|"NKnee_1"|"NKnee_2"|"NHeel_1"|"NHeel_2"){return None}
 let lo=match node.attrs.get("Min"){Some(v)=>v.parse::<f32>().ok()?,None=>0.};
 let hi=match node.attrs.get("Max"){Some(v)=>v.parse::<f32>().ok()?,None=>return None};
 if !lo.is_finite()||!hi.is_finite()||lo<0.||hi<lo{return None}
 let d=enemy_distance(part)?;
 if !d.is_finite()||d<0.{return None}
 Some(d>=lo&&d<=hi)
}
/// Read a source-bound opponent identity, not a coarse host Move::Fall.
fn weapon_animation_membership(actor:&Actor,wanted:&str)->Option<bool>{
 if let Some(r)=&actor.motion.ragdoll{
  let actual=r.source_physical_move()?;
  if !matches!(actual,"PhysicalFall"|"PhysicalGroundHit"|"PhysicalLying"){return None}
  if wanted=="Physical"||wanted==actual{return Some(true)}
  // Other tags on these physical entries have not been established here.
  return None
 }
 physics::source_sampled_animation_membership(actor,wanted)
}
fn weapon_actor_condition(node:&WeaponXmlNode,a:&Actor,b:Option<&Actor>,round:Option<bool>,movement:&str,lib:Option<&Library>)->Option<bool>{
 if node.tag=="Distance"{
  return weapon_distance_probe(node,|part|{
   let enemy=b?;
   let lib=lib?;
   let i=crate::original_transition_xml::standard_node(part)?;
   let ep=physics::current_world(enemy,lib);
   Some((a.x-ep.get(i)?.x).abs())
  })
 }
 if !node.children.is_empty()||node.attrs.keys().any(|k|k!="Name"&&k!="Not"&&k!="Player"){return None}
 let name=node.attrs.get("Name")?.as_str();
 let player=node.attrs.get("Player").map(String::as_str);
 match node.tag.as_str(){
  "CurrentAnimation"=>{
   let actor=match player{None|Some("Me")=>a,Some("Enemy")=>b?,_=>return None};
   let wanted=if name=="$Move"{movement}else{name};
   if wanted.is_empty()||wanted.starts_with('$'){return None}
   weapon_animation_membership(actor,wanted)
  },
  "CurrentInterval"=>{
   let actor=match player{None|Some("Me")=>a,Some("Enemy")=>b?,_=>return None};
   physics::source_weapon_interval_probe(actor,name)
  },
  "RoundStage" if name=="Fight"&&player.is_none()=>round,
  "ModExists" if matches!(player,None|Some("Me"))=>{
   use crate::original_mod_namespace as mods;
   match name{
    "MOD_TITAN"=>b.map(|enemy|mods::titan_flag(a,enemy)),
    "MOD_NO_MOVE"=>Some(a.status.native_mod_namespace.exists(mods::NO_MOVE_NAMESPACE,mods::NO_MOVE_FLAG)),
    _=>None,
   }
  },
  _=>None,
 }
}
/// Native Item evaluator 0x2fb7398 (audit 47633994068):
/// every nonempty Type/SubType/Name constraint must match the SAME
/// item, and one matching row suffices. Missing host data is not a
/// native empty string. A negative list result requires completeness.
fn weapon_item_list_probe(node:&WeaponXmlNode,items:&[(Option<&str>,Option<&str>,Option<&str>)],complete:bool)->Option<bool>{
 if node.tag!="Item"||!node.children.is_empty()||
    node.attrs.keys().any(|k|!matches!(k.as_str(),"Type"|"SubType"|"Name"|"Not")){return None}
 let fields=["Type","SubType","Name"].map(|k|node.attrs.get(k).map(String::as_str).filter(|v|!v.is_empty()));
 let mut unknown=!complete;
 for &(kind,subtype,name) in items{
  let mut row_unknown=false;
  let mut mismatch=false;
  for (wanted,actual) in fields.into_iter().zip([kind,subtype,name]){
   if let Some(wanted)=wanted{
    match actual{Some(actual) if actual!=wanted=>{mismatch=true;break},None=>row_unknown=true,_=>{}}
   }
  }
  if mismatch{continue}
  if !row_unknown{return Some(true)}
  unknown=true;
 }
 if unknown{None}else{Some(false)}
}
/// Partial host equipment projection: these are the exact equipped IDs,
/// not an assertion that the native registration list is complete.
/// Disabled ranged/magic slots must not become positive Item evidence.
fn weapon_bound_item_slots(a:&Actor)->[(&'static str,Option<&String>);5]{
 [("Weapon",(a.weapon.armed()||a.weapon_id=="Fists").then_some(&a.weapon_id)),
  ("Armor",Some(&a.armor_id)),("Helm",Some(&a.helm_id)),
  ("Ranged",a.ranged.then_some(&a.ranged_id)),
  ("Magic",a.magic.then_some(&a.magic_id))]
}
/// Screen evaluates the registered scene enum, not RoundStage. The
/// BICIDADPEHA declaration and equality at 0x3315f98 were recovered in
/// audit 47637065535. Audit 47637388028 resolves all ten constructor
/// literals and the default zero return at 0x3315f88. Unknown XML names
/// are native SceneNone; missing actual registration context is not.
/// This is a local diagnostic, not native registration admission.
fn weapon_screen_lock_probe(node:&WeaponXmlNode,scene:Option<i32>)->Option<bool>{
 if node.tag!="Screen"||!node.children.is_empty()||
    node.attrs.keys().any(|k|k!="Name"&&k!="Not"){return None}
 let expected=match node.attrs.get("Name")?.as_str(){
  "ShopArmor"=>1,"ShopWeapon"=>2,"ShopHelm"=>3,"ShopMissile"=>4,
  "ShopMagic"=>5,"ShopRuby"=>6,"ShopFree"=>7,"ShopRaidItemPack"=>8,
  "Profile"=>9,"Fight"=>10,_=>0,
 };
 let actual=scene?;
 if !(0..=11).contains(&actual){return None}
 Some(actual==expected)
}
/// Native Perk route switch (0x346bd54, table 0xd0d9b4), confirmed
/// by audit 47637065535. Route 5 checks +0xf8 then +0x100, short
/// circuiting on failure. Other routes use distinct actor/list producers.
/// This helper takes the already-resolved raw native route; the XML Player
/// converter is verified; complete live list bindings must not be guessed.
#[derive(Clone,Copy,Debug,PartialEq,Eq)]
enum WeaponPerkListRoute{
 ContextF8,Context100,Actor270,Actor339aa60,Actor130,Actor339acc0,
}
/// Distinguish an unavailable source list from a verified empty list.
#[derive(Clone,Debug,Default,PartialEq,Eq)]
pub(crate) struct SourceRegistrationPerks{
 pub(crate) me:Option<Vec<String>>,pub(crate) enemy:Option<Vec<String>>,
 pub(crate) parent:Option<Vec<String>>,pub(crate) child:Option<Vec<String>>,
 pub(crate) enemy_child:Option<Vec<String>>,pub(crate) super_parent:Option<Vec<String>>,
}
impl SourceRegistrationPerks{
 fn list(&self,route:WeaponPerkListRoute)->Option<&[String]>{
  use WeaponPerkListRoute::*;
  match route{
   ContextF8=>&self.me,Context100=>&self.enemy,Actor270=>&self.parent,
   Actor339aa60=>&self.child,Actor130=>&self.enemy_child,Actor339acc0=>&self.super_parent,
  }.as_deref()
 }
}
fn weapon_perk_route_probe(route:i32,lookup:impl Fn(WeaponPerkListRoute)->Option<bool>)->Option<bool>{
 use WeaponPerkListRoute::*;
 match route{
  1=>lookup(ContextF8),
  2=>lookup(Context100),
  3=>lookup(Actor270),
  4=>lookup(Actor339aa60),
  5=>if !lookup(ContextF8)?{Some(false)}else{lookup(Context100)},
  6=>lookup(Actor130),
  7=>lookup(Actor339acc0),
  _=>Some(false),
 }
}
/// Base XML parser 0x3387508 defaults absent Player to "Me".
/// Audit 47638216355 resolves every literal through both metadata
/// readers. Converter 0x32426c0 returns zero for Null and for unknown
/// names (0x3242930 logs the invalid name, then 0x3242974 returns 0).
/// The predicate switch subsequently evaluates route zero as false.
fn weapon_perk_xml_route(node:&WeaponXmlNode)->Option<i32>{
 if node.tag!="Perk"||!node.children.is_empty()||
    node.attrs.keys().any(|k|!matches!(k.as_str(),"Name"|"Not"|"Player")){return None}
 match node.attrs.get("Player").map(String::as_str).unwrap_or("Me"){
  "Me"=>Some(1),"Enemy"=>Some(2),"Parent"=>Some(3),"Child"=>Some(4),
  "Both"=>Some(5),"EnemyChild"=>Some(6),"SuperParent"=>Some(7),"Null"=>Some(0),_=>Some(0),
 }
}
/// Exact name membership at 0x346baf8. A partial port list is not
/// equivalent to an empty native list; only a proven complete list
/// can establish absence.
fn weapon_perk_name_probe<'a>(name:&str,names:impl IntoIterator<Item=&'a str>,complete:bool)->Option<bool>{
 if names.into_iter().any(|actual|actual==name){Some(true)}
 else if complete{Some(false)}else{None}
}
/// Exact known equipment/ownership predicates; do not turn an absent
/// source binding or unported perk into a false result under Not.
fn weapon_lock_condition(node:&WeaponXmlNode,a:&Actor)->Option<bool>{
 weapon_lock_condition_with_enemy(node,a,None)
}
fn weapon_lock_condition_with_enemy(node:&WeaponXmlNode,a:&Actor,enemy:Option<&Actor>)->Option<bool>{
 if !node.children.is_empty(){return None}
 match node.tag.as_str(){
  "Perk"=>{
   let route=weapon_perk_xml_route(node)?;
   let name=node.attrs.get("Name")?.as_str();
   weapon_perk_route_probe(route,|list|{
    // A caller-supplied complete source registration list takes priority.
    // No implicit copy of Me into Parent, Child or SuperParent.
    if let Some(names)=a.source_registration_perks.list(list){
     return weapon_perk_name_probe(name,names.iter().map(String::as_str),true)
    }
    // A known opponent in the Fight context can supply positive ownership
    // evidence only. Its incomplete Rust profile cannot prove absence.
    if list==WeaponPerkListRoute::Context100{
     return weapon_perk_name_probe(name,enemy?.source_move_perks.iter().map(String::as_str),false)
    }
    if list!=WeaponPerkListRoute::ContextF8{return None}
    if weapon_perk_name_probe(name,a.source_move_perks.iter().map(String::as_str),false)==Some(true){return Some(true)}
    // Positive ownership of a production-bound boss ability only. No
    // absence inference from this incomplete effect list.
    if a.enchants.iter().any(|p|p.id==name&&p.kind==crate::enchant::Kind::BossAbility&&crate::special::boss_spec(&p.id).is_some()){return Some(true)}
    // Only the already migrated persisted ownership families have a
    // verified negative result. Do not equate imported clips with perks.
    use crate::original_key_buffer::AdvancedAttack::*;
    [DoubleSweep,DoubleJumpKick,TwoFootJumpKick,ElbowStrike,BackFlipKick]
     .iter().any(|p|p.source_perk()==name).then_some(false)
   })
  },
  "Item"=>{
   if node.attrs.keys().any(|k|!matches!(k.as_str(),"Type"|"Name"|"SubType"|"Not")){return None}
   let kind=node.attrs.get("Type").map(String::as_str).filter(|v|!v.is_empty());
   let name=node.attrs.get("Name").map(String::as_str).filter(|v|!v.is_empty());
   let subtype=node.attrs.get("SubType").map(String::as_str).filter(|v|!v.is_empty());
   // A legacy compatibility flag is sufficient only for this exact
   // predicate. Full source identity supports Name and other subtypes.
   if kind==Some("Skeleton")&&a.source_lock_skeleton.is_none(){
    return if name.is_none()&&subtype==Some("Skeleton"){a.source_skeleton_compatible}else{None};
   }
   // Bridge the exact original ordinary-skeleton Gatekeeper exclusion
   // through the equipped Armor slot. The port already uses this same
   // identity for the source advanced and wall selectors. Do not treat
   // the entire native +0x20 list as complete: this one predicate is a
   // scoped host slot binding, not general Item negative evidence.
   if kind==Some("Armor")&&name==Some("BODY_GATEKEEPER")&&subtype.is_none(){
    if a.armor_id=="BODY_GATEKEEPER"{return Some(true)}
    if a.armor_id.is_empty()||crate::equipment::item(&a.armor_id).is_none(){return None}
    return Some(false)
   }
   // Only already bound equipment identities are available here.
   // Native context +0x20 is a list; we cannot infer that it contains
   // just these slots or that its absence proves a negative.
   let mut items=Vec::new();
   if let Some((id,item_kind,item_subtype))=&a.source_lock_skeleton{
    items.push((Some(item_kind.as_str()),item_subtype.as_deref(),Some(id.as_str())));
   }
   for (slot,id) in weapon_bound_item_slots(a){
    if kind.is_some_and(|v|v!=slot){continue}
    let Some(id)=id.filter(|v|!v.is_empty())else{continue};
    let Some(item)=crate::equipment::item(id)else{continue};
    items.push((Some(slot),(!item.subtype.is_empty()).then_some(item.subtype.as_str()),Some(id.as_str())));
   }
   // The actual native registration list is not yet materialized.
   // Keep unknown negatives conservative, including negated Item.
   weapon_item_list_probe(node,&items,false)
  },
  _=>None,
 }
}
fn weapon_declaration_probe(row:&WeaponXmlDeclaration,event:&crate::original_key_buffer::KeyEvent,facing:i32,leaf:&impl Fn(&WeaponXmlNode)->Option<bool>,lock:&impl Fn(&WeaponXmlNode)->Option<bool>)
 ->(String,usize,Option<bool>,bool,bool,Option<bool>){
 let mut conditions=row.blocks.iter().filter(|n|n.tag=="Conditions");
 let probe=conditions.next().and_then(|n|weapon_key_condition_probe(n,event,facing,leaf));
 let probe=if conditions.next().is_some(){None}else{probe};
 let mut locks=row.blocks.iter().filter(|n|n.tag=="Locks");
 let lock_probe=locks.next().and_then(|n|{
  if !n.attrs.is_empty(){return None}
  weapon_registration_locks_probe(&n.children,lock)
 });
 let lock_probe=if locks.next().is_some(){None}else{lock_probe};
 (row.name.clone(),row.order,probe,row.blocks.iter().any(|n|n.tag=="Locks"),row.blocks.iter().any(|n|n.tag=="Events"),lock_probe)
}
/// Evaluate a declaration's own predicates only. A missing Locks block
/// adds no local restriction; absent or ambiguous event/condition evidence
/// is not enough to admit a physical press.
fn weapon_direct_admission(row:&WeaponXmlDeclaration,probe:&(String,usize,Option<bool>,bool,bool,Option<bool>),edge:&crate::original_key_buffer::KeyEvent)->Option<bool>{
 // This legacy local admission is for physical press only. The actual
 // native candidate producer checks the event before Conditions
 // (0x346cb10 -> 0x346cb14; condition call at 0x346cc40).
 // Do not admit a release based solely on a KeyPressed descriptor.
 if edge.kind!=crate::original_key_buffer::KeyEventKind::Pressed{return None}
 let mut events=row.blocks.iter().filter(|n|n.tag=="Events");
 let event=events.next()?;
 if events.next().is_some()||!event.attrs.is_empty(){return None}
 let pressed=event.children.iter().any(|n|n.tag=="KeyPressed"&&n.attrs.is_empty()&&n.children.is_empty());
 if !pressed{return None}
 match (probe.2,if probe.3{probe.5}else{Some(true)}){
  (Some(false),_)|(_,Some(false))=>Some(false),
  (Some(true),Some(true))=>Some(true),
  _=>None,
 }
}
/// Original ARM64 loader audit 47630875603:
/// 0x3346328 splits Template on '|', checks the already collected names,
/// appends a resolved template, calls 0x3346688, then recurses before
/// the next sibling. 0x3346688 copies only missing attributes
/// (0x334684c skips an existing attribute, 0x334685c adds a missing one).
/// The original root attributes always win; earlier visits win ties.
/// Reject ambiguous/missing declarations rather than choose a dictionary
/// policy that has not been recovered.
fn weapon_native_template_order<'a>(table:&'a WeaponTemplateTable,row:&WeaponXmlDeclaration)
 ->Option<Vec<&'a WeaponXmlDeclaration>>{
 use std::collections::BTreeSet;
 fn visit<'a>(table:&'a WeaponTemplateTable,name:&str,seen:&mut BTreeSet<String>,
  order:&mut Vec<&'a WeaponXmlDeclaration>)->Option<()>{
  if !seen.insert(name.to_owned()){return Some(())}
  let [template]=table.templates.get(name)?.as_slice()else{return None};
  order.push(template);
  for next in &template.templates{visit(table,next,seen,order)?;}
  Some(())
 }
 let mut seen=BTreeSet::new();
 let mut order=Vec::new();
 for name in &row.templates{visit(table,name,&mut seen,&mut order)?;}
 Some(order)
}
fn weapon_merged_attributes(table:&WeaponTemplateTable,row:&WeaponXmlDeclaration)
 ->Option<(std::collections::BTreeMap<String,String>,Vec<String>,bool)>{
 let mut attrs=row.attrs.clone()?;
 let mut order=Vec::new();
 let mut only_attrs=true;
 for template in weapon_native_template_order(table,row)?{
  let source=template.attrs.as_ref()?;
  order.push(template.name.clone());
  // Block readers are separate native functions. Traversal alone does
  // not establish their merge or predicate evaluation semantics.
  only_attrs &= template.child_tags.as_ref()?.is_empty() &&
   source.keys().all(|k|matches!(k.as_str(),"Name"|"Template"|"Priority"|"NoAnimation"));
  for (key,value) in source{
   attrs.entry(key.clone()).or_insert_with(||value.clone());
  }
 }
 Some((attrs,order,only_attrs))
}
/// ARM64 audit 47631520491 / 47631669836:
/// 0x334a510 (Events) and 0x334b5a8 (Conditions/Locks) allocate
/// a list, read the root named child, then iterate the template list
/// from index zero. 0x3345f3c / 0x334a830 enumerate children and
/// append each successfully constructed object; no deduplication.
/// Keep raw XML nodes here: unsupported factories, wrapper attributes
/// and ambiguous repeated containers are not confirmed runtime objects.
/// Do not flatten nested Operator or Keys nodes.
#[derive(Debug,PartialEq,Eq)]
struct WeaponMergedBlocks{
 conditions:Vec<WeaponXmlNode>,
 locks:Vec<WeaponXmlNode>,
 events:Vec<WeaponXmlNode>,
}
fn weapon_merged_blocks(table:&WeaponTemplateTable,row:&WeaponXmlDeclaration)->Option<WeaponMergedBlocks>{
 let mut merged=WeaponMergedBlocks{conditions:vec![],locks:vec![],events:vec![]};
 let ordered=weapon_native_template_order(table,row)?;
 for declaration in std::iter::once(row).chain(ordered){
  for (tag,dest) in [("Conditions",&mut merged.conditions),("Locks",&mut merged.locks),("Events",&mut merged.events)]{
   let mut blocks=declaration.blocks.iter().filter(|n|n.tag==tag);
   if let Some(block)=blocks.next(){
    if blocks.next().is_some()||!block.attrs.is_empty(){return None}
    dest.extend(block.children.iter().cloned());
   }
  }
 }
 Some(merged)
}
/// Original IADCIOMJMEI.NJMBNMJNEKN (0x33eebc8):
/// default Conditions list at move+0x78 -> +0x18; empty list succeeds
/// (0x33eec44 -> 0x33eed68), each entry must succeed (0x33eed54),
/// traversal increments by one (0x33eed5c). A missing binding cannot
/// be executed in native order: stop with unknown, rather than evaluating
/// subsequent entries or turning it into a negative.
fn weapon_native_predicate_list(nodes:&[WeaponXmlNode],eval:impl Fn(&WeaponXmlNode)->Option<bool>)->Option<bool>{
 for node in nodes{
  if !eval(node)?{return Some(false)}
 }
 Some(true)
}
fn weapon_merged_condition_probe(nodes:&[WeaponXmlNode],event:&crate::original_key_buffer::KeyEvent,facing:i32,leaf:&impl Fn(&WeaponXmlNode)->Option<bool>)->Option<bool>{
 weapon_native_predicate_list(nodes,|node|weapon_key_condition_probe(node,event,facing,leaf))
}
/// Eligibility upper bound, not an execution of the native predicate
/// list. Each merged top-level Conditions entry is necessary (AND).
/// If an authored Keys/Boolean subtree is definitely false using only
/// the immutable press snapshot, this animated candidate cannot win,
/// even if an earlier native predicate is not yet bound on the host.
/// Never infer admission from this projection, evaluate actor predicates
/// out of order, or apply it to NoAnimation/unknown dispatch.
fn source_animated_key_excluded(nodes:&[WeaponXmlNode],event:&crate::original_key_buffer::KeyEvent,facing:i32)->bool{
 if event.kind!=crate::original_key_buffer::KeyEventKind::Pressed{return false}
 nodes.iter().any(|node|weapon_key_condition_probe(node,event,facing,&|_|None)==Some(false))
}
/// Audit 47633441066: 0x33ee010 receives an explicit list via x2,
/// evaluates each virtual predicate with its supplied context, and returns
/// false immediately at 0x33ee114; empty list returns true.
/// The three Locks callers pass x3=null. Do not synthesize a physical
/// key snapshot for this registration diagnostic. Audit 47634701491
/// resolves the constructor comparison literal Or and confirms ordered
/// child evaluation in 0x303c528, including the empty-list identities.
/// Unknown is a port-side evidence gap: stop rather than speculate
/// about later predicates that native execution might not reach.
/// Perk/Item/Screen diagnostics use only supplied context; native
/// registration membership remains unresolved.
fn weapon_registration_lock_node(node:&WeaponXmlNode,leaf:&impl Fn(&WeaponXmlNode)->Option<bool>)->Option<bool>{
 let not=match node.attrs.get("Not").map(String::as_str){None|Some("0")=>false,Some("1")=>true,_=>return None};
 let value=match node.tag.as_str(){
  "Operator"=>{
   if node.attrs.keys().any(|k|k!="Type"&&k!="Not"){return None}
   let and=match node.attrs.get("Type").map(String::as_str){Some("And")=>true,Some("Or")=>false,_=>return None};
   for child in &node.children{
    let value=weapon_registration_lock_node(child,leaf)?;
    if value!=and{return Some(value^not)}
   }
   Some(and)
  },
  "Perk"|"Item"|"Screen" if node.children.is_empty()=>leaf(node),
  _=>None,
 };
 value.map(|v|v^not)
}
fn weapon_registration_locks_probe(nodes:&[WeaponXmlNode],leaf:&impl Fn(&WeaponXmlNode)->Option<bool>)->Option<bool>{
 weapon_native_predicate_list(nodes,|node|weapon_registration_lock_node(node,leaf))
}
/// Original event enum: KEY_PRESSED=2, KEY_RELEASED=3. Only the exact
/// empty key-event descriptors are supported. This reports matching
/// descriptor presence, not the native virtual event admission check.
fn weapon_merged_key_event_probe(nodes:&[WeaponXmlNode],event:&crate::original_key_buffer::KeyEvent)->Option<bool>{
 use crate::original_key_buffer::KeyEventKind;
 let mut unknown=false;
 for node in nodes{
  let expected=match node.tag.as_str(){
   "KeyPressed"=>KeyEventKind::Pressed,
   "KeyReleased"=>KeyEventKind::Released,
   _=>{unknown=true;continue},
  };
  if !node.attrs.is_empty()||!node.children.is_empty(){unknown=true;continue}
  if expected==event.kind{return Some(true)}
 }
 if unknown{None}else{Some(false)}
}
fn source_weapon_template_probes(table:&WeaponTemplateTable,name:&str,event:&crate::original_key_buffer::KeyEvent,facing:i32,leaf:&impl Fn(&WeaponXmlNode)->Option<bool>,lock:&impl Fn(&WeaponXmlNode)->Option<bool>)->Option<Vec<SourceWeaponTemplateProbe>>{
 let rows=table.moves.get(name)?;
 Some(rows.iter().map(|row|{
  let mut declarations=vec![weapon_declaration_probe(row,event,facing,leaf,lock)];
  let mut unresolved_templates=Vec::new();
  if let Some(ordered)=weapon_native_template_order(table,row){
   // Share the audited depth-first, first-visit template list with the
   // attribute merge. Keep each block local until its reader is recovered.
   declarations.extend(ordered.into_iter().map(|t|weapon_declaration_probe(t,event,facing,leaf,lock)));
  }else{
   // Ambiguous/missing declarations are diagnostic only. Preserve every
   // authored row and missing name; do not promote this fallback to native order.
   let mut pending:std::collections::VecDeque<String>=row.templates.iter().cloned().collect();
   let mut seen=std::collections::BTreeSet::new();
   while let Some(name)=pending.pop_front(){
    if !seen.insert(name.clone()){continue}
    let Some(templates)=table.templates.get(&name)else{unresolved_templates.push(name);continue};
    // Keep duplicate declarations and their source order. The closure
    // visits each template name once; it is not native execution order.
    for template in templates{
     declarations.push(weapon_declaration_probe(template,event,facing,leaf,lock));
     pending.extend(template.templates.iter().cloned());
    }
   }
  }
  let direct_admission=weapon_direct_admission(row,&declarations[0],event);
  let merged=weapon_merged_attributes(table,row);
  // Missing values default to 0/false in the native XML loader only
  // after a complete attribute merge. Incomplete inheritance cannot
  // supply a default or a confirmed negative.
  let (priority,no_animation,inheritance_pending)=match merged{
   Some((attrs,_,only_attrs))=>{
    let priority=match attrs.get("Priority"){Some(v)=>v.parse::<i32>().ok(),None=>Some(0)};
    let no_animation=match attrs.get("NoAnimation").map(String::as_str){None|Some("0")=>Some(false),Some("1")=>Some(true),_=>None};
    (priority,no_animation,!only_attrs)
   },
   None=>(row.priority,match row.no_animation.as_deref(){Some("0")=>Some(false),Some("1")=>Some(true),_=>None},true),
  };
  let merged_blocks=weapon_merged_blocks(table,row);
  let merged_conditions=merged_blocks.as_ref().and_then(|b|{
   let ordered=weapon_merged_condition_probe(&b.conditions,event,facing,leaf);
   if ordered.is_none()&&no_animation==Some(false)&&source_animated_key_excluded(&b.conditions,event,facing){Some(false)}else{ordered}
  });
  let merged_locks=merged_blocks.as_ref().and_then(|b|weapon_registration_locks_probe(&b.locks,lock));
  // Three native callers pass the explicit Locks list to 0x33ee010.
  // Registration timing and virtual predicate context remain unresolved;
  // this diagnostic must not turn into per-key verified admission.
  let lock_registration_pending=merged_blocks.as_ref().map_or(true,|b|!b.locks.is_empty());
  let merged_key_event=merged_blocks.as_ref().and_then(|b|weapon_merged_key_event_probe(&b.events,event));
  // Keep the original ranking admission conservative until the lock
  // registration path, event virtual checks and other templates are bound.
  SourceWeaponTemplateProbe{direct_order:row.order,declarations,unresolved_templates,
   priority,no_animation,direct_admission,merged_blocks,merged_conditions,merged_locks,lock_registration_pending,registration_admission:None,registration_event_membership:None,merged_key_event,inheritance_pending}
 }).collect())
}
/// Entry cinematics use the same source declaration merge and registration
/// predicates as ordinary combat. No fabricated key event is supplied.
/// A false result means every exact matching declaration was rejected;
/// unknown is not a negative result and is never promoted to admission.
pub(crate) fn source_intro_registration(a:&Actor,b:&Actor,name:&str,clip:&str,side:&str)->Option<bool>{
 let table=source_weapon_template_table();
 let rows=table.moves.get(name)?;
 let mut matched=false;let mut unknown=false;
 for row in rows{
  let Some(attrs)=row.attrs.as_ref()else{unknown=true;continue};
  if !attrs.get("FileName").is_some_and(|v|v.strip_suffix(".bytes").unwrap_or(v).eq_ignore_ascii_case(clip)){continue}
  if !row.templates.iter().any(|t|t==side){continue}
  matched=true;
  let result=weapon_merged_blocks(table,row).and_then(|blocks|{
   let locks=weapon_registration_locks_probe(&blocks.locks,&|node|{
    if node.tag=="Screen"{weapon_screen_lock_probe(node,Some(10))}
    else{weapon_lock_condition_with_enemy(node,a,Some(b))}
   });
   let admitted=weapon_registration_admission(locks,||weapon_registration_excluded_with_primary(
    a.source_registration_filter.aliases.get(&row.order).map(Vec::as_slice),
    source_primary_move_alias(row),&a.source_registration_filter.exclusions))?;
   if !admitted{return Some(false)}
   // Stage-specific conditions/events still need the native intro context.
   // An empty Conditions list is the only proven unconditional case.
   if blocks.conditions.is_empty(){Some(true)}else{None}
  });
  match result{Some(true)=>return Some(true),Some(false)=>{},None=>unknown=true}
 }
 if matched&&!unknown{Some(false)}else{None}
}
fn source_weapon_template_table()->&'static WeaponTemplateTable{
 static TABLE:std::sync::OnceLock<WeaponTemplateTable>=std::sync::OnceLock::new();
 TABLE.get_or_init(||serde_json::from_str(include_str!("../assets/data/original_weapon_template_declarations.json"))
  .expect("verified original XML template declarations"))
}
/// Native caller 0x333faa0 skips 0x33f1490 only for a NULL +0x40
/// list. Do not equate an unbound host list with that native null.
#[derive(Clone,Debug,Default,PartialEq,Eq)]
pub(crate) enum SourceExclusionList{
 #[default] Unbound,
 Absent,
 Present(Vec<String>),
}
#[derive(Clone,Debug,Default,PartialEq,Eq)]
pub(crate) struct SourceRegistrationFilter{
 pub(crate) exclusions:SourceExclusionList,
 // Native move+0x168 list, keyed by source declaration identity rather
 // than name. Populate only from a confirmed native producer.
 pub(crate) aliases:std::collections::BTreeMap<usize,Vec<String>>,
 // Exact enum codes produced by the source event descriptor decoder.
 pub(crate) event_bindings:std::collections::BTreeMap<usize,SourceEventBinding>,
}
impl SourceRegistrationFilter{
 /// EFPINIIBPLJ::.ctor allocates the empty List<string> at +0x40
 /// (0x316fb48..0x316fb68). A newly constructed host Actor owns
 /// this list. Keep Default::Unbound for detached/unknown source data.
 /// Later original model-specific list writers still need binding;
 /// this represents the constructor state, not a proof of every model.
 fn new_actor_model()->Self{
  Self{exclusions:SourceExclusionList::Present(Vec::new()),..Self::default()}
 }
}
/// 0x33a9504 obtains the native event enum before selecting a bucket.
/// Only fully decoded rows can enter the reconstructed bucket lists.
#[derive(Clone,Debug,PartialEq,Eq)]
pub(crate) struct SourceEventBinding{
 pub(crate) codes:Vec<i32>,
 pub(crate) extra:bool,
}
/// Native 16-case jump table at 0xd0d898, audited in run 47639338617.
const SOURCE_EVENT_CODE_OFFSETS:[u8;16]=[
 0x18,0x20,0x28,0x10,0x10,0x58,0x60,0x10,0x30,0x40,0x10,0x48,0x50,0x68,0x70,0x78,
];
fn source_event_bucket_offset(code:i32)->u8{
 code.checked_sub(1).and_then(|index|SOURCE_EVENT_CODE_OFFSETS.get(index as usize)).copied().unwrap_or(0x10)
}
/// Original factory 0x30cde28: exact string comparison branches and
/// enum metadata, audited in run 47639937193. KeyLongPressed and
/// KeyShortPressed have no confirmed native factory branch. Keep them
/// unresolved instead of mapping them to ordinary KeyPressed.
fn source_xml_event_code(node:&WeaponXmlNode)->Option<i32>{
 if !node.children.is_empty(){return None}
 let allowed:&[&str]=match node.tag.as_str(){
  "RoundStageStart"=>&["Name"],
  "KeyPressed"|"Birth"|"Strike"=>&[],
  "Hit"=>&["Name"],
  "AnimationStart"|"AnimationEnd"|"IntervalStart"|"ModExpires"=>&["Name","Player"],
  "IntervalEnd"=>&["Name","Start"],
  "EveryFrame"=>&["Step"],
  _=>return None,
 };
 if node.attrs.keys().any(|key|!allowed.contains(&key.as_str())){return None}
 Some(match node.tag.as_str(){
  "RoundStageStart"=>1,"KeyPressed"=>2,"Hit"=>6,"Strike"=>7,
  "AnimationStart"=>9,"AnimationEnd"=>10,"IntervalStart"=>12,
  "IntervalEnd"=>13,"EveryFrame"=>14,"Birth"=>15,"ModExpires"=>16,
  _=>return None,
 })
}
/// Derive only event-code membership; extra +0x80 requires its own
/// source flag and is populated only by an explicitly supplied binding.
fn source_xml_event_binding(nodes:&[WeaponXmlNode])->Option<SourceEventBinding>{
 let codes=nodes.iter().map(source_xml_event_code).collect::<Option<Vec<_>>>()?;
 Some(SourceEventBinding{codes,extra:false})
}
/// The 14 lists explicitly cleared by 0x33a9834. +0x38 is not among
/// them; +0x88 is cleared but is not populated by 0x33a9504.
const SOURCE_EVENT_BUCKET_OFFSETS:[u8;14]=[
 0x10,0x18,0x20,0x30,0x40,0x48,0x50,0x58,0x60,0x68,0x70,0x78,0x80,0x88,
];
#[derive(Clone,Debug,Default)]
struct SourceEventBuckets{
 // +0x28 is a possible getter target but not cleared by the recovered
 // clear routine. Track it separately and do not claim its lifecycle.
 lists:std::collections::BTreeMap<u8,Vec<usize>>,
 pending:Vec<usize>,
}
impl SourceEventBuckets{
 fn rebuild(admitted:&[(usize,Option<bool>)],bindings:&std::collections::BTreeMap<usize,SourceEventBinding>)->Self{
  let mut out=Self::default();
  for offset in SOURCE_EVENT_BUCKET_OFFSETS{out.lists.insert(offset,vec![]);}
  for &(order,admission) in admitted{
   match admission{Some(false)=>continue,None=>{out.pending.push(order);continue},Some(true)=>{}}
   // Unresolved descriptor construction must not produce a fake event
   // list; the all-moves append is unconditional for an admitted row.
   if let Some(binding)=bindings.get(&order){
    if binding.extra{out.lists.entry(0x80).or_default().push(order);}
    for &code in &binding.codes{
     let list=out.lists.entry(source_event_bucket_offset(code)).or_default();
     // Native reference comparison against the last list element only.
     if list.last()!=Some(&order){list.push(order);}
    }
   }else{out.pending.push(order);}
   out.lists.entry(0x10).or_default().push(order);
  }
  out
 }
 fn list(&self,offset:u8)->Option<&[usize]>{self.lists.get(&offset).map(Vec::as_slice)}
}
/// 0x33f1490 compares each move+0x168 entry against each actor-model
/// +0x40 entry using String.op_Equality. True means EXCLUDE, not admit.
/// The caller skips the predicate for an explicitly null exclusion list.
fn weapon_registration_excluded(aliases:Option<&[String]>,exclusions:&SourceExclusionList)->Option<bool>{
 match exclusions{
  SourceExclusionList::Unbound=>None,
  SourceExclusionList::Absent=>Some(false),
  SourceExclusionList::Present(blocked)=>{
   if blocked.is_empty(){return Some(false)}
   let aliases=aliases?;
   Some(aliases.iter().any(|alias|blocked.iter().any(|name|name==alias)))
  }
 }
}
// The original loader reads Name (literal slot 0x4091f28), stores
// it at move+0x68 (0x3347430), then passes that field at 0x334791c
// to 0x33f1a08, which appends it to the initialized +0x168 list.
// This proves the primary alias, not completeness of other producers.
fn source_primary_move_alias(row:&WeaponXmlDeclaration)->Option<&str>{
 row.attrs.as_ref()?.get("Name").map(String::as_str).filter(|name|!name.is_empty())
}
fn weapon_registration_excluded_with_primary(aliases:Option<&[String]>,primary:Option<&str>,exclusions:&SourceExclusionList)->Option<bool>{
 if aliases.is_some(){return weapon_registration_excluded(aliases,exclusions)}
 match exclusions{
  SourceExclusionList::Absent=>Some(false),
  SourceExclusionList::Present(blocked)=>{
   if blocked.is_empty(){return Some(false)}
   let primary=primary?;
   if blocked.iter().any(|name|name==primary){Some(true)}
   else{None}
  },
  SourceExclusionList::Unbound=>None,
 }
}
/// Specialized selectors already evaluate their own direct Conditions/Locks.
/// Reject only when every declaration with this exact source name is
/// demonstrably excluded. Unbound data is not a fabricated rejection.
fn source_name_excluded(table:&WeaponTemplateTable,filter:&SourceRegistrationFilter,name:&str)->bool{
 table.moves.get(name).is_some_and(|rows|!rows.is_empty()&&rows.iter().all(|row|
  weapon_registration_excluded_with_primary(filter.aliases.get(&row.order).map(Vec::as_slice),
   source_primary_move_alias(row),&filter.exclusions)==Some(true)))
}
fn weapon_registration_admission(locks:Option<bool>,exclusion:impl FnOnce()->Option<bool>)->Option<bool>{
 if !locks?{return Some(false)}
 exclusion().map(|excluded|!excluded)
}
/// Registry of the two recovered registration predicates. The complete
/// source list producers, event buckets and controller refresh still
/// require a separate binding. Preserve unknown declaration membership.
#[derive(Clone,Debug,PartialEq,Eq)]
struct SourceLockSnapshot{
 equipment:[Option<String>;5],skeleton:Option<(String,String,Option<String>)>,
 skeleton_compatible:Option<bool>,owned:Vec<String>,lists:SourceRegistrationPerks,
 enemy_owned:Option<Vec<String>>,boss_owned:Vec<String>,scene:Option<i32>,filter:SourceRegistrationFilter,
}
#[derive(Clone,Debug)]
pub(crate) struct SourceLockRegistry{
 snapshot:SourceLockSnapshot,
 rows:Vec<(usize,Option<bool>)>,
 admitted:Vec<(usize,Option<bool>)>,
 event_buckets:SourceEventBuckets,
 effective_event_bindings:std::collections::BTreeMap<usize,SourceEventBinding>,
}
impl SourceLockRegistry{
 fn snapshot(a:&Actor,enemy:Option<&Actor>,scene:Option<i32>)->SourceLockSnapshot{
  SourceLockSnapshot{
   equipment:weapon_bound_item_slots(a).map(|(_,id)|id.cloned()),
   skeleton:a.source_lock_skeleton.clone(),skeleton_compatible:a.source_skeleton_compatible,
   owned:a.source_move_perks.clone(),lists:a.source_registration_perks.clone(),
   enemy_owned:enemy.map(|b|b.source_move_perks.clone()),boss_owned:a.enchants.iter().filter(|p|p.kind==crate::enchant::Kind::BossAbility).map(|p|p.id.clone()).collect(),scene,filter:a.source_registration_filter.clone(),
  }
 }
 fn refresh(cache:&mut Option<Self>,table:&WeaponTemplateTable,a:&Actor,enemy:Option<&Actor>,scene:Option<i32>){
  let snapshot=Self::snapshot(a,enemy,scene);
  if cache.as_ref().is_some_and(|old|old.snapshot==snapshot){return}
  let mut declarations:Vec<_>=table.moves.values().flatten().collect();
  declarations.sort_by_key(|row|row.order);
  let mut effective_event_bindings=snapshot.filter.event_bindings.clone();
  let mut primary_aliases=std::collections::BTreeMap::new();
  let rows=declarations.into_iter().map(|row|{
   if let Some(name)=source_primary_move_alias(row){primary_aliases.insert(row.order,name);}
   let blocks=weapon_merged_blocks(table,row);
   if let Some(binding)=blocks.as_ref().and_then(|blocks|source_xml_event_binding(&blocks.events)){
    effective_event_bindings.entry(row.order).or_insert(binding);
   }
   let value=blocks.and_then(|blocks|
    weapon_registration_locks_probe(&blocks.locks,&|node|{
     if node.tag=="Screen"{weapon_screen_lock_probe(node,scene)}
     else{weapon_lock_condition_with_enemy(node,a,enemy)}
    }));
   (row.order,value)
  }).collect::<Vec<_>>();
  let admitted:Vec<_>=rows.iter().map(|(order,locks)|(*order,weapon_registration_admission(*locks,||
   weapon_registration_excluded_with_primary(snapshot.filter.aliases.get(order).map(Vec::as_slice),primary_aliases.get(order).copied(),&snapshot.filter.exclusions)))).collect();
  let event_buckets=SourceEventBuckets::rebuild(&admitted,&effective_event_bindings);
  // Replacing the complete snapshot also removes obsolete entries.
  *cache=Some(Self{snapshot,rows,admitted,event_buckets,effective_event_bindings});
 }
 fn probe(&self,order:usize)->Option<bool>{
  self.rows.binary_search_by_key(&order,|row|row.0).ok().and_then(|i|self.rows[i].1)
 }
 fn admission(&self,order:usize)->Option<bool>{
  self.admitted.binary_search_by_key(&order,|row|row.0).ok().and_then(|i|self.admitted[i].1)
 }
 // An unbound descriptor is not evidence that a movement is absent.
 // +0x28 clear/retention is unresolved; never report a negative from it.
 fn event_membership(&self,order:usize,code:i32)->Option<bool>{
  let admission=self.admission(order);
  if admission==Some(false){return Some(false)}
  let offset=source_event_bucket_offset(code);
  // Dedicated lists can reject an absent descriptor even when the
  // separate actor admission source is unbound. The shared all-moves
  // list and unresolved retained +0x28 list are not such lists.
  if !matches!(offset,0x10|0x28)&&self.effective_event_bindings.get(&order)
   .is_some_and(|binding|!binding.codes.iter().any(|&code|source_event_bucket_offset(code)==offset)){
   return Some(false)
  }
  if admission!=Some(true){return None}
  if self.event_buckets.list(offset).is_some_and(|rows|rows.contains(&order)){return Some(true)}
  if offset==0x28||self.event_buckets.pending.contains(&order){return None}
  Some(false)
 }
}
fn source_weapon_templates(a:&Actor,b:Option<&Actor>,round:Option<bool>,action:Move,event:&crate::original_key_buffer::KeyEvent,lib:Option<&Library>)->Option<Vec<SourceWeaponTemplateProbe>>{
 let name=source_weapon_motion_name(a,action)?;
 source_named_attack_templates(a,b,round,&name,event,lib)
}
fn source_named_attack_templates(a:&Actor,b:Option<&Actor>,round:Option<bool>,name:&str,event:&crate::original_key_buffer::KeyEvent,lib:Option<&Library>)->Option<Vec<SourceWeaponTemplateProbe>>{
 let table=source_weapon_template_table();
 // The non-Home combat call site explicitly supplies an opponent and
 // Some(true). Only this observed Fight scene is bound for diagnostics;
 // never derive a shop/Home scene or registration membership from it.
 let screen=if round==Some(true)&&b.is_some(){Some(10)}else{None};
 source_weapon_template_probes(table,name,event,a.facing as i32,&|node|weapon_actor_condition(node,a,b,round,name,lib),&|node|{
  if node.tag=="Screen"{weapon_screen_lock_probe(node,screen)}
  else{weapon_lock_condition_with_enemy(node,a,if screen==Some(10){b}else{None})}
 })
}
/// Exact ordinary skeleton attack names from the original moves.xml.
/// Every ordinary kick has its own source animation identity.
/// Down-kick and perk moves retain their existing specialized selectors.
fn source_ordinary_attack_names(key:u8)->&'static [(Move,&'static str)]{
 match key{
  9=>&[(Move::Punch,"HighPunch"),(Move::Heavy,"HeavyPunch"),(Move::Double,"DoublePunch"),
       (Move::Spin,"SpinningPunch"),(Move::Upper,"UpperCut"),(Move::Low,"LowPunch")],
  10=>&[(Move::HighKick,"HighKick"),(Move::HighKneeUp,"HighKneeUp"),(Move::Kick,"FrontKick"),
        (Move::BackKick,"BackKick"),(Move::ReverseJumpKick,"ReverseJumpKick"),(Move::ShortJumpKick,"ShortJumpKick"),
        (Move::JumpKick,"FrontJumpKick"),(Move::AxeKick,"AxeKick"),
        (Move::DodgeReverseKick,"DodgeReverseKick"),(Move::DodgeKick,"DodgeKick")],
  _=>&[],
 }
}
fn source_ordinary_attack_candidates(event:&crate::original_key_buffer::KeyEvent,a:&Actor,b:Option<&Actor>,round:Option<bool>,lib:Option<&Library>)->Vec<(Move,Option<(String,i32)>,Option<Vec<SourceWeaponTemplateProbe>>)>{
 // The already integrated five-row Down selector owns this key family.
 if !crate::original_key_buffer::source_down_kick_candidates(event,a.facing as i32).is_empty(){return vec![]}
 source_ordinary_attack_names(event.key).iter().map(|&(action,name)|
  (action,source_named_move_priority(name),source_named_attack_templates(a,b,round,name,event,lib))).collect()
}
/// These are mapped key candidates only. Weapon motion name is resolved
/// from the equipped item, not inferred from a generic attack name.
/// Do not use this partial list to eliminate unported source contenders.
fn source_weapon_priority_candidates(event:&crate::original_key_buffer::KeyEvent,a:&Actor,b:Option<&Actor>,round:Option<bool>,lib:Option<&Library>)->Vec<(Move,Option<(String,i32)>,Option<Vec<SourceWeaponTemplateProbe>>)> {
 use crate::original_key_buffer::PunchSequence;
 if !matches!(a.facing,1.0|-1.0){return vec![]}
 // Kicks are authored skeleton actions even with an equipped weapon.
 // Preserve the five-row Down selector (including the Titan item
 // predicate) and evaluate the full ordinary Kick family, not the
 // single legacy directional projection from equipment::motion.
 if !a.weapon.armed()||event.key==10{return source_ordinary_attack_candidates(event,a,b,round,lib)}
 let mut actions=Vec::new();
 if let Some(action)=crate::input::source_directional_move(event,a.facing as i32)
  .or_else(||crate::input::host_short_attack(event,a.facing as i32)){
  actions.push(action);
 }
 if let Some(sequence)=crate::original_key_buffer::source_punch_sequence(event,a.facing as i32){
  actions.push(match sequence{PunchSequence::Double=>Move::Double,PunchSequence::ForwardSuper=>Move::Super});
 }
 let mut rows:Vec<_>=actions.into_iter().map(|action|(action,source_weapon_move_priority(a,action),source_weapon_templates(a,b,round,action,event,lib))).collect();
 // For physical punches, also admit equipped authored declarations
 // whose original Keys match this snapshot, independently of the
 // legacy directional shortcut. Preserve that shortcut as compatibility
 // for unsupported weapon data; do not invent missing XML identities.
 if event.key==9{
  for action in [Move::Punch,Move::Heavy,Move::Double,Move::Spin,Move::Upper,Move::Low,Move::Super]{
   if rows.iter().any(|(m,_,_)|*m==action){continue}
   let Some(name)=source_weapon_motion_name(a,action)else{continue};
   // Equipment may alias multiple host buttons to one authored move.
   if rows.iter().any(|(m,_,_)|source_weapon_motion_name(a,*m).as_deref()==Some(name.as_str())){continue}
   let Some(probes)=source_named_attack_templates(a,b,round,&name,event,lib)else{continue};
   if !probes.iter().any(|p|p.merged_key_event==Some(true)){continue}
   rows.push((action,source_named_move_priority(&name),Some(probes)));
  }
 }
 rows
}
/// Per-event ranking for the mapped subset. Local observations are
/// separate from fully admitted candidates: a template-bearing row is
/// unresolved until native merge order is established. Unknown competitors
/// are never discarded because a known row happened to rank higher.
#[derive(Debug)]
pub(crate) struct WeaponCandidateRanking{
 pub(crate) local_maxima:[Vec<((Move,usize),i32)>;2],
 pub(crate) verified_maxima:[Vec<((Move,usize),i32)>;2],
 pub(crate) unresolved:Vec<(Move,Option<usize>,Option<i32>)>,
 // The native selector 0x346e20c fetches an event list at 0x346e418
 // before handing it to 0x346c978. Keep this preselection separate
 // from local XML ranking and the incomplete host action projection.
 pub(crate) registered_candidates:Vec<(Move,usize)>,
 pub(crate) registration_pending:Vec<(Move,usize)>,
 pub(crate) registration_rejected:Vec<(Move,usize)>,
}
fn rank_weapon_candidate_rows(rows:&[(Move,Option<(String,i32)>,Option<Vec<SourceWeaponTemplateProbe>>)]) ->WeaponCandidateRanking{
 use crate::original_key_buffer::NativeCandidateGroups;
 let mut local=NativeCandidateGroups::new();
 let mut verified=NativeCandidateGroups::new();
 let mut unresolved=Vec::new();
 let mut registered_candidates=Vec::new();
 let mut registration_pending=Vec::new();
 let mut registration_rejected=Vec::new();
 for (action,_,probes) in rows{
  let Some(probes)=probes else{unresolved.push((*action,None,None));continue};
  if probes.is_empty(){unresolved.push((*action,None,None));continue}
  for probe in probes{
   let id=(*action,probe.direct_order);
   match (probe.registration_admission,probe.registration_event_membership){
    (Some(false),_)|(_,Some(false))=>registration_rejected.push(id),
    (Some(true),Some(true))=>registered_candidates.push(id),
    _=>registration_pending.push(id),
   }
   if let (Some(true),Some(priority),Some(no_animation))=(probe.direct_admission,probe.priority,probe.no_animation){
    local.insert(id,priority,no_animation,Some(false),false);
    if !probe.inheritance_pending&&probe.unresolved_templates.is_empty()&&!probe.lock_registration_pending{
     verified.insert(id,priority,no_animation,Some(false),false);
     continue
    }
   }
   if probe.direct_admission==Some(false)&&!probe.inheritance_pending&&probe.unresolved_templates.is_empty()&&!probe.lock_registration_pending{continue}
   unresolved.push((*action,Some(probe.direct_order),probe.priority));
  }
 }
 WeaponCandidateRanking{local_maxima:local.maxima,verified_maxima:verified.maxima,unresolved,
  registered_candidates,registration_pending,registration_rejected}
}
/// Live arbitration for the existing mapped weapon-action subset.
/// Registration and the merged event/conditions must agree before a
/// candidate is eligible. A confirmed rejection is distinct from an
/// unbound predicate. Do not select among unknown or NoAnimation rows.
fn source_mapped_weapon_maxima(rows:&[(Move,Option<(String,i32)>,Option<Vec<SourceWeaponTemplateProbe>>)])
 ->Option<Vec<((Move,usize),i32)>>{
 let [animated,side]=source_mapped_weapon_partitions(rows)?;
 // Compatibility callers do not implement side effects. Keep this
 // boundary explicit rather than dispatching a non-animated Move.
 if !side.is_empty(){return None}
 Some(animated)
}
/// Original independent +0x34 maxima for both +0x9d partitions.
/// Unknown contenders are compared only within their own partition.
/// Unknown classification or priority invalidates the batch.
fn source_mapped_weapon_partitions(rows:&[(Move,Option<(String,i32)>,Option<Vec<SourceWeaponTemplateProbe>>)])
 ->Option<[Vec<((Move,usize),i32)>;2]>{
 let (maxima,pending_max)=source_mapped_weapon_partition_bounds(rows)?;
 for (group,pending) in maxima.iter().zip(pending_max){
  if let Some(pending)=pending{
   if group.first().is_none_or(|(_,priority)|*priority<=pending){return None}
  }
 }
 Some(maxima)
}
/// Keep unresolved contenders' verified upper bounds until the entire
/// ordered actor batch is compared. Never assume a predicate succeeded.
fn source_mapped_weapon_partition_bounds(rows:&[(Move,Option<(String,i32)>,Option<Vec<SourceWeaponTemplateProbe>>)])
 ->Option<([Vec<((Move,usize),i32)>;2],[Option<i32>;2])>{
 let mut groups=crate::original_key_buffer::NativeCandidateGroups::new();
 let mut pending_max:[Option<i32>;2]=[None,None];
 for (action,_,probes) in rows{
  let probes=probes.as_ref()?;
  if probes.is_empty(){return None}
  for probe in probes{
   if source_mapped_probe_rejected(probe){continue}
   let no_animation=probe.no_animation?;
   let slot=usize::from(no_animation);
   let priority=probe.priority?;
   if probe.registration_admission!=Some(true)||probe.registration_event_membership!=Some(true)||
      probe.merged_conditions!=Some(true)||probe.merged_key_event!=Some(true)||
      probe.merged_blocks.is_none()||!probe.unresolved_templates.is_empty(){
    pending_max[slot]=Some(pending_max[slot].map_or(priority,|old|old.max(priority)));
    continue
   }
   groups.insert((*action,probe.direct_order),priority,no_animation,Some(false),false);
  }
 }
 Some((groups.maxima,pending_max))
}
/// Use the same hard rejection as the live priority comparison.
fn source_mapped_probe_rejected(probe:&SourceWeaponTemplateProbe)->bool{
 [probe.registration_admission,probe.registration_event_membership,probe.merged_conditions,probe.merged_key_event].contains(&Some(false))
}
/// Compatibility cannot revive an explicitly rejected mapped attack,
/// even if a different contender is still unresolved. All authored
/// declarations for this host action must be rejected; absence is unknown.
fn source_mapped_attack_rejected(rows:&[(Move,Option<(String,i32)>,Option<Vec<SourceWeaponTemplateProbe>>)],desired:Move)->bool{
 let mut found=false;
 for (action,_,probes) in rows{
  if *action!=desired{continue}
  found=true;
  let Some(probes)=probes else{return false};
  if probes.is_empty()||!probes.iter().all(source_mapped_probe_rejected){return false}
 }
 found
}
fn source_mapped_weapon_selection(rows:&[(Move,Option<(String,i32)>,Option<Vec<SourceWeaponTemplateProbe>>)],desired:Move)->Option<Move>{
 if !rows.iter().any(|(action,_,_)|*action==desired){return None}
 let maxima=source_mapped_weapon_maxima(rows)?;
 if maxima.is_empty(){return Some(Move::Idle)}
 let [((action,_),_)]=maxima.as_slice()else{return None};
 Some(*action)
}
/// The same native animated priority group compares the two mapped
/// families. A tie between distinct families is not a resolved winner.
/// Unknown weapon registration or non-animation side effects still
/// require the original dispatcher rather than a guessed priority.
fn source_advanced_precedes_mapped_weapons(rows:&[(Move,Option<(String,i32)>,Option<Vec<SourceWeaponTemplateProbe>>)],priority:i32)->bool{
 // A lower-priority animated row cannot beat this perk, even if its
 // admission is unknown. A tied/higher or non-animation row still
 // requires the native dispatcher; absent probe data stays unresolved.
 rows.iter().all(|(_,_,probes)|probes.as_ref().is_some_and(|probes|
  !probes.is_empty()&&probes.iter().all(|probe|{
   if source_mapped_probe_rejected(probe){return true}
   probe.no_animation==Some(false)&&probe.priority.is_some_and(|p|p<priority)
  })))
}
/// Only arbitrate a single fresh mapped physical attack, not a held
/// button, keyboard shortcut, throw, spell, or a mixed attack batch.
/// The port's existing action and animation entry gate remain in charge
/// for unresolved source data and all other movement families.
/// A fresh physical unarmed attack uses the same registered candidate
/// maximum as weapons. Never project a missing original clip or an
/// unresolved/tied winner into an unrelated existing host action.
/// Allow ordinary interruption only for an exact regular target with
/// no direct or inherited transition override.
fn source_ordinary_regular_target(table:&WeaponTemplateTable,name:&str,clip:&str)->bool{
 let Some(rows)=table.moves.get(name)else{return false};
 let [row]=rows.as_slice()else{return false};
 if row.attrs.as_ref().and_then(|v|v.get("FileName")).and_then(|v|v.strip_suffix(".bytes"))!=Some(clip){return false}
 let Some(templates)=weapon_native_template_order(table,row)else{return false};
 std::iter::once(row).chain(templates).all(|row|
  row.child_tags.as_ref().is_some_and(|tags|!tags.iter().any(|tag|tag=="Transitions"||tag=="Transition"))&&
  row.transitions.as_ref().is_some_and(|nodes|nodes.is_empty()))
}
/// The selected direct declaration may be one of several rows with
/// the same name. The transition reader already resolved its own
/// ordered overrides; an ordinary result is usable only if the
/// template traversal is known and carries no unverified override.
/// Do not extend the exception to an unknown/shifted result.
fn source_selected_ordinary_transition_target(table:&WeaponTemplateTable,name:&str,clip:&str,order:usize)->bool{
 let Some(rows)=table.moves.get(name)else{return false};
 let mut candidates=rows.iter().filter(|row|row.order==order);
 let Some(row)=candidates.next()else{return false};
 if candidates.next().is_some()||row.attrs.as_ref().and_then(|v|v.get("FileName")).and_then(|v|v.strip_suffix(".bytes"))!=Some(clip){return false}
 let Some(templates)=weapon_native_template_order(table,row)else{return false};
 templates.iter().all(|row|
  row.child_tags.as_ref().is_some_and(|tags|!tags.iter().any(|tag|tag=="Transitions"||tag=="Transition"))&&
  row.transitions.as_ref().is_some_and(|nodes|nodes.is_empty()))
}
/// The native transition loop (0x34707f4) uses the first matching row.
/// Preserve explicit XML order and the actual actor/opponent context.
/// Unknown nodes or absent context stop the decision.
fn source_transition_condition(node:&WeaponXmlNode,a:&Actor,movement:&str,b:Option<&Actor>,round:Option<bool>,lib:Option<&Library>)->Option<bool>{
 let not=match node.attrs.get("Not").map(String::as_str){None|Some("0")=>false,Some("1")=>true,_=>return None};
 let value=match node.tag.as_str(){
  "Conditions"|"Operator"=>{
   let and=if node.tag=="Conditions"{
    if node.attrs.keys().any(|k|k!="Not"){return None} true
   }else{
    if node.attrs.keys().any(|k|k!="Not"&&k!="Type"){return None}
    match node.attrs.get("Type").map(String::as_str){Some("And")=>true,Some("Or")=>false,_=>return None}
   };
   for child in &node.children{
    if source_transition_condition(child,a,movement,b,round,lib)?!=and{return Some(!and^not)}
   }
   and
  },
  "CurrentAnimation"|"CurrentInterval"|"Distance"|"RoundStage"|"ModExists"=>weapon_actor_condition(node,a,b,round,movement,lib)?,
  _=>return None,
 };
 Some(value^not)
}
/// Loader evidence: ARM64 audit 47631520491 / 47631669836.
/// 0x33488e8 receives the root node in x21 and templates in x20.
/// 0x3348a6c..0x3348a80 reads Transitions on x21 alone.
/// 0x3348a9c..0x3348aac calls the single-node reader 0x334b714
/// and stores its result at descriptor+0x38. Unlike Conditions,
/// Locks and Events this call does not receive the template list.
/// 0x3346688 copies attributes, not XML child blocks. Do not concatenate
/// inherited Transitions into this initial descriptor reader.
/// The subsequent descriptor finalizers still need a separate audit.
fn source_unshifted_transition_target(table:&WeaponTemplateTable,a:&Actor,name:&str,clip:&str)->bool{
 source_weapon_transition_entry(table,a,name,clip)==Some(None)
}
/// Keep the relative-only projection for existing diagnostic tests.
fn source_weapon_transition_shift(table:&WeaponTemplateTable,a:&Actor,name:&str,clip:&str)->Option<Option<i32>>{
 match source_weapon_transition_entry(table,a,name,clip)?{
  None=>Some(None),
  Some(entry) if entry.relative=>Some(Some(entry.frame)),
  _=>None,
 }
}
fn source_weapon_transition_entry(table:&WeaponTemplateTable,a:&Actor,name:&str,clip:&str)->Option<Option<crate::original_training_descriptors::SourceTransitionEntry>>{
 source_weapon_transition_entry_with_context(table,a,name,clip,None,None,None)
}
fn source_weapon_transition_entry_with_context(table:&WeaponTemplateTable,a:&Actor,name:&str,clip:&str,b:Option<&Actor>,round:Option<bool>,lib:Option<&Library>)->Option<Option<crate::original_training_descriptors::SourceTransitionEntry>>{
 source_weapon_transition_entry_for_order(table,a,name,clip,b,round,lib,None)
}
/// Use the exact winning direct declaration when the physical selector
/// already established its identity. Name-only diagnostics stay strict.
fn source_weapon_transition_entry_for_order(table:&WeaponTemplateTable,a:&Actor,name:&str,clip:&str,b:Option<&Actor>,round:Option<bool>,lib:Option<&Library>,order:Option<usize>)->Option<Option<crate::original_training_descriptors::SourceTransitionEntry>>{
 let rows=table.moves.get(name)?;
 let row=if let Some(order)=order{
  let mut matches=rows.iter().filter(|row|row.order==order);
  let row=matches.next()?;
  if matches.next().is_some(){return None}
  row
 }else{
  let [row]=rows.as_slice()else{return None};
  row
 };
 if row.attrs.as_ref()?.get("FileName")?.strip_suffix(".bytes")?!=clip{return None}
 if source_ordinary_regular_target(table,name,clip){return Some(None)}
 let nodes=row.transitions.as_ref()?;
 let tags=row.child_tags.as_ref()?;
 if tags.iter().filter(|tag|matches!(tag.as_str(),"Transitions"|"Transition")).count()!=nodes.len(){return None}
 // The native reader selects one named child. Multiple containers
 // or an unexpected direct Transition are not verified here.
 if nodes.len()>1{return None}
 source_transition_list_shift(nodes,a,name,b,round,lib)
}
fn source_transition_list_shift(nodes:&[WeaponXmlNode],a:&Actor,name:&str,b:Option<&Actor>,round:Option<bool>,lib:Option<&Library>)->Option<Option<crate::original_training_descriptors::SourceTransitionEntry>>{
 use crate::original_training_descriptors::SourceTransitionEntry;
 for container in nodes.iter(){
  if container.tag!="Transitions"||!container.attrs.is_empty(){return None}
  for transition in &container.children{
   if transition.tag!="Transition"||transition.attrs.keys().any(|k|k!="FirstFrame"&&k!="FrameShift"){return None}
   // 0x334b714 initializes (absolute,0), writes FirstFrame if present,
   // then overwrites both fields with FrameShift when authored.
   let mut entry=SourceTransitionEntry{relative:false,frame:0};
   if let Some(value)=transition.attrs.get("FirstFrame"){entry.frame=value.parse().ok()?;}
   if let Some(value)=transition.attrs.get("FrameShift"){entry=SourceTransitionEntry{relative:true,frame:value.parse().ok()?};}
   let matches=match transition.children.as_slice(){
    []=>true,
    [condition] if condition.tag=="Conditions"=>source_transition_condition(condition,a,name,b,round,lib)?,
    _=>return None,
   };
   if matches{return Some(Some(entry))}
  }
 }
 Some(None)
}
/// ARM64 0x347e5c4..0x347e5d0: raw = reported old index + shift + 1.
/// The native stored index can clamp at the end; the working list gets
/// the raw value. This bridge only accepts equal, in-range cursors.
fn source_axe_relative_frame(old:i32,shift:i32,last:i32)->Option<i32>{
 // Check the complete signed expression before converting to the host index.
 if old<0||last<=0{return None}
 let raw=i32::try_from(i64::from(old)+i64::from(shift)+1).ok()?;
 (raw>=0&&raw<last).then_some(raw)
}
fn source_axe_transition_shift(table:&WeaponTemplateTable,a:&Actor)->Option<Option<i32>>{
 source_weapon_transition_shift(table,a,"AxeKick","air_axe_kick")
}
/// None is unresolved/blocked; Some(None) is the original unshifted
/// entry. Some(Some(window)) owns a verified shifted native entry.
fn source_axe_entry(a:&Actor,lib:&Library)->Option<Option<crate::combat_timing::Window>>{
 source_axe_entry_for_order(a,lib,None,None,None)
}
fn source_axe_entry_for_order(a:&Actor,lib:&Library,b:Option<&Actor>,round:Option<bool>,order:Option<usize>)->Option<Option<crate::combat_timing::Window>>{
 if a.weapon.armed()||a.anim.action==Move::AxeKick||a.hp<=0.||a.status.stun!=0||
  a.motion.ragdoll.is_some()||physics::recovering(a)||a.reaction.is_some(){return None}
 let state=physics::source_live_local_animation(a)?;
 if state.uninterrupt||state.tags.contains(&"Physical"){return None}
 let entry=source_weapon_transition_entry_for_order(source_weapon_template_table(),a,"AxeKick","air_axe_kick",b,round,Some(lib),order)?;
 if !source_weapon_entry_allowed(a.anim.action.free(),false,Some((state.uninterrupt,state.semi_uninterrupt,state.tags.contains(&"Physical"))),entry.is_some()){return None}
 let Some(entry)=entry else{return Some(None)};
 let old=if entry.relative{Some(physics::axe_kick_shift_source_frame(a)?)}else{None};
 let spec=crate::original_regular_transition::spec("AxeKick","air_axe_kick")?;
 let end=if spec.end==0{crate::original_absolute_pose::frame_count("air_axe_kick")?.checked_sub(1)?}else{spec.end};
 let resolved=entry.resolve_frame(old,i32::try_from(spec.first).ok()?,i32::try_from(end).ok()?)?;
 let shifted=spec.with_transition_entry("air_axe_kick",resolved.raw,resolved.stored)?;
 let mut probe=a.clone();probe.anim.set(Move::AxeKick);
 let w=crate::combat_timing::axe_kick_shifted_window(&probe,lib,shifted.first)?;
 probe.anim.begin_source(w);
 physics::axe_kick_shift_ready(&probe,lib).then_some(Some(w))
}
fn source_ordinary_interruptible(a:&Actor,desired:Move,lib:&Library)->bool{
 if desired==Move::AxeKick{return source_axe_entry(a,lib).is_some()}
 if a.weapon.armed()||desired==a.anim.action||
    a.hp<=0.||a.status.stun!=0||a.motion.ragdoll.is_some()||physics::recovering(a)||a.reaction.is_some(){return false}
 // A source-selected ordinary kick may leave an unlocked, nonphysical
 // movement as well as an attack. Do not extend this to legacy input
 // or to other ordinary attacks without their own verified admission.
 if !a.anim.action.attack()&&desired.ordinary_kick_name().is_none(){return false}
 let Some((_,name))=source_ordinary_attack_names(9).iter().chain(source_ordinary_attack_names(10))
  .find(|(action,_)|*action==desired)else{return false};
 let Some(state)=physics::source_live_local_animation(a)else{return false};
 if state.uninterrupt||state.semi_uninterrupt||state.tags.contains(&"Physical"){return false}
 let mut target=a.clone();target.anim.set(desired);
 source_unshifted_transition_target(source_weapon_template_table(),a,name,target.clip())
}
/// A fully resolved physical attack batch owns its result, including
/// rejection and ties. Unresolved data retains compatibility behavior.
/// A physical event can be omitted from this *mapped* selection view
/// only when every known ordinary/weapon row is explicitly rejected,
/// its advanced projection is proven empty, and it is not a Down event.
/// Keep the original ordered batches for history, release and diagnostics.
/// Unknown rows, missing projections and additional live contenders
/// remain in the batch; no cross-event priority or RNG is invented.
fn source_inert_attack_event(c:&Controls,index:usize,facing:i32)->bool{
 let Some((event,rows,_))=c.native_weapon_priority_candidates.get(index)else{return false};
 let Some((advanced_event,advanced))=c.native_advanced_candidates.get(index)else{return false};
 event==advanced_event&&matches!(facing,1|-1)&&
 crate::original_key_buffer::source_down_kick_candidates(event,facing).is_empty()&&
 advanced.as_ref().is_some_and(|v|v.is_empty())&&!rows.is_empty()&&
 rows.iter().all(|(_,_,probes)|probes.as_ref().is_some_and(|p|
  !p.is_empty()&&p.iter().all(source_mapped_probe_rejected)))
}
fn source_effective_attack_index(c:&Controls,facing:i32)->Option<usize>{
 let mapped=&c.native_weapon_priority_candidates;
 if mapped.len()==1{return Some(0)}
 if !matches!(facing,1|-1)||mapped.len()!=c.native_advanced_candidates.len(){return None}
 let mut active=None;
 for (i,(event,_,_)) in mapped.iter().enumerate(){
  if event!=&c.native_advanced_candidates[i].0||
   !crate::original_key_buffer::source_down_kick_candidates(event,facing).is_empty(){return None}
  if source_inert_attack_event(c,i,facing){continue}
  if active.replace(i).is_some(){return None}
 }
 active
}
/// 0x346e20c enumerates events then actors and appends candidates to
/// the same per-actor list; 0x346cea4 compares an already accepted
/// movement pointer. Keep the known animated contenders in one group.
/// This is still a mapped subset: Down, NoAnimation and unknown rows
/// require their own dispatcher. Do not invent Unity Random state.
#[derive(Clone,Copy,Debug,PartialEq,Eq)]
pub(crate) enum SourceJointAttack{
 EarlySpecial(usize),
 Mapped(Move,usize),
 Perk(crate::original_key_buffer::AdvancedAttack),
 Down(crate::original_key_buffer::DownKickCandidate),
 Projectile(usize,&'static str,usize),
}
/// The specialized selectors and equipped projection may refer to the
/// same original declaration. Match only a uniquely authored XML row;
/// the host Move enum alone is never a movement identity.
fn source_joint_special_order(candidate:SourceJointAttack)->Option<usize>{
 let (name,priority)=match candidate{
  SourceJointAttack::Down(row)=>(row.source_name(),row.source_priority()),
  SourceJointAttack::Perk(row)=>(row.source_name(),row.source_priority()),
  SourceJointAttack::Mapped(_,order)|SourceJointAttack::Projectile(_,_,order)|SourceJointAttack::EarlySpecial(order)=>return Some(order),
 };
 let [row]=source_weapon_template_table().moves.get(name)?.as_slice()else{return None};
 if source_named_move_priority(name)?.1!=priority{return None}
 Some(row.order)
}
fn source_joint_same_identity(old:SourceJointAttack,candidate:SourceJointAttack)->bool{
 if old==candidate{return true}
 match (old,candidate){
  (SourceJointAttack::Mapped(_,a),SourceJointAttack::Mapped(_,b))=>a==b,
  _=>source_joint_special_order(old).zip(source_joint_special_order(candidate)).is_some_and(|(a,b)|a==b),
 }
}
fn source_joint_attack_maxima(c:&Controls,facing:i32)->Option<Vec<((usize,SourceJointAttack),i32)>>{
 source_joint_attack_maxima_with_down(c,facing,|_|None)
}
fn source_joint_attack_maxima_with_down(c:&Controls,facing:i32,
 down:impl FnMut(&crate::original_key_buffer::KeyEvent)->Option<Vec<(crate::original_key_buffer::DownKickCandidate,i32)>>)
 ->Option<Vec<((usize,SourceJointAttack),i32)>>{
 let [animated,side]=source_joint_attack_partitions_with_down(c,facing,down)?;
 if !side.is_empty(){return None}
 Some(animated)
}
/// Keep both independent partitions through the joint candidate batch.
/// The old Move-returning adapter cannot execute side effects and
/// therefore only admits an empty second partition.
fn source_joint_attack_partitions_with_down(c:&Controls,facing:i32,
 mut down:impl FnMut(&crate::original_key_buffer::KeyEvent)->Option<Vec<(crate::original_key_buffer::DownKickCandidate,i32)>>)
 ->Option<[Vec<((usize,SourceJointAttack),i32)>;2]>{
 source_joint_attack_partitions_with_down_bounds(c,facing,|event|Some((down(event)?,None)))
}
fn source_joint_attack_partitions_with_down_bounds(c:&Controls,facing:i32,
 mut down:impl FnMut(&crate::original_key_buffer::KeyEvent)->Option<(Vec<(crate::original_key_buffer::DownKickCandidate,i32)>,Option<i32>)>)
 ->Option<[Vec<((usize,SourceJointAttack),i32)>;2]>{
 let mapped=&c.native_weapon_priority_candidates;
 if mapped.is_empty()||!matches!(facing,1|-1)||mapped.len()!=c.native_advanced_candidates.len(){return None}
 let mut accepted:Vec<((usize,SourceJointAttack),i32,bool)>=Vec::new();
 let mut pending_max:[Option<i32>;2]=[None,None];
 for (i,(event,rows,_)) in mapped.iter().enumerate(){
  let (advanced_event,advanced)=&c.native_advanced_candidates[i];
  if event!=advanced_event||!matches!(event.key,9|10){return None}
  let perks=advanced.as_ref()?;
  let is_down=!crate::original_key_buffer::source_down_kick_candidates(event,facing).is_empty();
  let [animated_rows,side_rows]=if is_down{
   // Down aliases still require an exact per-event comparison.
   source_mapped_weapon_partitions(rows)?
  }else{
   let (maxima,pending)=source_mapped_weapon_partition_bounds(rows)?;
   for (slot,value) in pending.into_iter().enumerate(){
    if let Some(value)=value{
     pending_max[slot]=Some(pending_max[slot].map_or(value,|old|old.max(value)));
    }
   }
   maxima
  };
  let mut candidates:Vec<(SourceJointAttack,i32)>=if is_down{
   // The five XML rows are present independently of equipment. Merge
   // the equipped projection only after verifying its registration.
   if perks.iter().any(|p|*p!=crate::original_key_buffer::AdvancedAttack::DoubleSweep){return None}
   let (down_group,pending)=down(event)?;
   if let Some(value)=pending{
    pending_max[0]=Some(pending_max[0].map_or(value,|old|old.max(value)));
   }
   let mut group:Vec<_>=down_group.iter().map(|&(row,p)|(SourceJointAttack::Down(row),p)).collect();
   if !rows.is_empty(){
    for ((action,order),priority) in animated_rows{
     let name=rows.iter().find(|(m,_,probes)|*m==action&&probes.as_ref().is_some_and(|p|p.iter().any(|v|v.direct_order==order)))?.1.as_ref()?.0.as_str();
     let table=source_weapon_template_table();
     // Alias only an exact, uniquely authored XML declaration.
     let aliases=crate::original_key_buffer::source_down_kick_candidates(event,facing);
     if let Some(alias)=aliases.into_iter().find(|row|row.source_name()==name){
      let declarations=table.moves.get(name)?;
      let [decl]=declarations.as_slice()else{return None};
      if decl.order!=order||alias.source_priority()!=priority{return None}
      // A lower alias cannot affect this event's maximum. At equal
      // priority the two projections must agree; disagreement is unknown.
      if down_group.first().is_none_or(|(_,p)|priority>*p)||
       (down_group.first().is_some_and(|(_,p)|priority==*p)&&
        !down_group.iter().any(|&(row,p)|row==alias&&p==priority)){return None}
      continue
     }
     group.push((SourceJointAttack::Mapped(action,order),priority));
    }
   }
   group
  }else{
   if rows.is_empty(){return None}
   animated_rows.into_iter()
    .map(|((action,order),priority)|(SourceJointAttack::Mapped(action,order),priority)).collect()
  };
  if !is_down{candidates.extend(perks.iter().map(|&perk|(SourceJointAttack::Perk(perk),perk.source_priority())));}
  let partitioned=candidates.into_iter().map(|(row,p)|(row,p,false))
    .chain(side_rows.into_iter().map(|((action,order),p)|(SourceJointAttack::Mapped(action,order),p,true)));
  for (candidate,priority,no_animation) in partitioned{
   // A repeated declaration refers to the same admitted movement.
   // Preserve the first event; contradictory priorities or partition
   // classifications are unknown, even when the host action agrees.
   if let Some(((_,old),p,side))=accepted.iter().find(|((_,old),_,_)|source_joint_same_identity(*old,candidate)){
    if *p!=priority||*side!=no_animation{return None}
    // Contradictory host mappings for a single XML row remain unknown.
    if matches!((*old,candidate),(SourceJointAttack::Mapped(a,_),SourceJointAttack::Mapped(b,_)) if a!=b){return None}
    // Different adapters for an exact XML identity are one candidate.
    // Keep the first admitted event and the original list position.
    continue
   }
   accepted.push(((i,candidate),priority,no_animation));
  }
 }
 let mut groups=crate::original_key_buffer::NativeCandidateGroups::new();
 for (row,priority,no_animation) in accepted{
  groups.insert(row,priority,no_animation,Some(false),false);
 }
 // The entire actor batch shares a maximum per native partition.
 // A strictly lower unresolved contender cannot change that maximum.
 for (group,pending) in groups.maxima.iter().zip(pending_max){
  if let Some(pending)=pending{
   if group.first().is_none_or(|(_,priority)|*priority<=pending){return None}
  }
 }
 Some(groups.maxima)
}
fn source_multi_mapped_winner_index(c:&Controls,facing:i32)->Option<usize>{
 if c.native_weapon_priority_candidates.len()<2{return None}
 let maxima=source_joint_attack_maxima(c,facing)?;
 let [((i,SourceJointAttack::Mapped(_, _)),_)]=maxima.as_slice()else{return None};
 Some(*i)
}
fn source_joint_owns_batch(c:&Controls,facing:i32)->bool{
 !c.grab&&!c.magic&&!c.ranged&&!c.super_attack&&c.wall_tap.is_none()&&
 (!c.double||c.native_punch_sequence.is_some())&&
 source_joint_attack_maxima(c,facing).is_some()
}
fn source_ordinary_attack_index(c:&Controls,facing:i32)->Option<usize>{
 source_effective_attack_index(c,facing).or_else(||source_multi_mapped_winner_index(c,facing))
}
fn source_ordinary_owns_legacy_fallback(c:&Controls,a:&Actor)->bool{
 if c.grab||c.magic||c.ranged||c.super_attack||c.wall_tap.is_some()||
  (c.double&&c.native_punch_sequence.is_none()){return false}
 let Some(i)=source_ordinary_attack_index(c,a.facing as i32)else{return false};
 let (event,rows,_)=&c.native_weapon_priority_candidates[i];
 (!a.weapon.armed()||event.key==10)&&matches!(event.key,9|10)&&!rows.is_empty()&&source_mapped_weapon_maxima(rows).is_some()&&
  source_advanced_maxima(&c.native_advanced_candidates).is_some()
}
/// Ownership lasts only for the physical press that the original
/// selector fully resolved. Release or a new unresolved press drops it.
/// The two buttons have independent state; no render-time repeat.
fn source_owned_attack_edge(holds:&mut [bool;2],key:u8,pressed:bool,resolved:bool){
 if matches!(key,9|10){holds[(key-9) as usize]=pressed&&resolved;}
}
/// A mapped armed attack owns its host projection only if the physical
/// batch and both mapped priority groups are resolved. Unmapped actions
/// remain in compatibility mode; this is not the complete source table.
/// A legacy weapon projection may refer to a lower-priority event.
/// For a fully resolved multi-press group, require it to be mapped
/// somewhere in that same group, not necessarily in the winner's row.
/// Preserve the existing single-event compatibility boundary.
fn source_armed_attack_index(c:&Controls,facing:i32,desired:Move)->Option<usize>{
 if let Some(i)=source_multi_mapped_winner_index(c,facing){
  if c.native_weapon_priority_candidates.iter().any(|(_,rows,_)|
   rows.iter().any(|(action,_,_)|*action==desired)){return Some(i)}
 }
 let i=source_effective_attack_index(c,facing)?;
 c.native_weapon_priority_candidates[i].1.iter()
  .any(|(action,_,_)|*action==desired).then_some(i)
}
fn source_armed_mapped_choice(c:&Controls,facing:i32,desired:Move)->Option<(Move,usize)>{
 let i=source_armed_attack_index(c,facing,desired)?;
 let (_,rows,_)=&c.native_weapon_priority_candidates[i];
 if source_multi_mapped_winner_index(c,facing)==Some(i){
  let maxima=source_mapped_weapon_maxima(rows)?;
  let [((action,_),_)]=maxima.as_slice()else{return None};
  return Some((*action,i))
 }
 Some((source_mapped_weapon_selection(rows,desired)?,i))
}
fn source_armed_owns_legacy_fallback(c:&Controls,a:&Actor,desired:Move)->bool{
 if !a.weapon.armed()||c.grab||c.magic||c.ranged||c.super_attack||c.wall_tap.is_some()||
  (c.double&&c.native_punch_sequence.is_none()){return false}
 let Some(i)=source_armed_attack_index(c,a.facing as i32,desired)else{return false};
 let (event,rows,_)=&c.native_weapon_priority_candidates[i];
 matches!(event.key,9|10)&&
 source_mapped_weapon_maxima(rows).is_some()&&source_advanced_maxima(&c.native_advanced_candidates).is_some()
}
/// A rejected single physical attack also owns its legacy projection:
/// holding the button must not retry the same rejected press next tick.
/// Do not claim keyboard shortcuts, mixed batches or unrelated controls.
fn source_rejected_legacy_projection(c:&Controls,desired:Move)->bool{
 if c.grab||c.magic||c.ranged||c.super_attack||c.wall_tap.is_some()||
  (c.double&&c.native_punch_sequence.is_none()){return false}
 let [(event,rows,_)]=c.native_weapon_priority_candidates.as_slice()else{return false};
 matches!(event.key,9|10)&&source_mapped_attack_rejected(rows,desired)
}
/// A simultaneous physical Punch/Kick batch must not fall through
/// to the host's fixed button order when its native maximum is unknown.
fn source_mixed_attack_conflict(c:&Controls)->bool{
 if c.grab||c.magic||c.ranged||c.super_attack||c.wall_tap.is_some()||
  (c.double&&c.native_punch_sequence.is_none()){return false}
 let mut keys=[false;2];
 for (event,_,_) in &c.native_weapon_priority_candidates{
  if matches!(event.key,9|10){keys[(event.key-9) as usize]=true;}
 }
 keys[0]&&keys[1]
}
/// Two or more active presses of one attack button can carry different
/// direction/sequence snapshots. An unresolved batch is not permission
/// to reinterpret its final held state as a new compatibility attack.
/// A single effective event (all other events proven inert) keeps its
/// existing compatibility path; resolved native groups never use this guard.
fn source_repeated_attack_conflict(c:&Controls,facing:i32)->bool{
 if c.grab||c.magic||c.ranged||c.super_attack||c.wall_tap.is_some()||
  (c.double&&c.native_punch_sequence.is_none()){return false}
 let mut count=[0usize;2];
 for (event,_,_) in &c.native_weapon_priority_candidates{
  if matches!(event.key,9|10){count[(event.key-9) as usize]+=1;}
 }
 count.iter().any(|&n|n>1)&&source_effective_attack_index(c,facing).is_none()
}
/// A known NoAnimation declaration occupies a separate native partition.
/// Until that partition has an executor, never downgrade it into the
/// compatibility animated selector. Explicitly rejected rows do not own
/// the batch; unresolved predicates on an identified side row still do.
fn source_side_partition_conflict(c:&Controls)->bool{
 if c.grab||c.magic||c.ranged||c.super_attack||c.wall_tap.is_some()||
  (c.double&&c.native_punch_sequence.is_none()){return false}
 c.native_weapon_priority_candidates.iter().any(|(event,rows,_)|
  matches!(event.key,9|10)&&rows.iter().any(|(_,_,probes)|
   probes.as_ref().is_some_and(|p|p.iter().any(|probe|
    probe.no_animation==Some(true)&&!source_mapped_probe_rejected(probe)))))
}
fn source_update_owned_attack_holds(c:&mut Controls,a:&Actor,live:bool,mixed_resolved:bool){
 if !live{c.native_owned_attack_holds=[false;2];return}
 let desired=c.action(a.facing);
 let facing=a.facing as i32;
 let ordinary_owner=!mixed_resolved&&source_ordinary_owns_legacy_fallback(c,a);
 let armed_owner=!mixed_resolved&&source_armed_owns_legacy_fallback(c,a,desired);
 let owner=if ordinary_owner{
  source_ordinary_attack_index(c,facing)
 }else if armed_owner{
  source_armed_attack_index(c,facing,desired)
 }else if !mixed_resolved&&source_rejected_legacy_projection(c,desired){
  source_effective_attack_index(c,facing)
 }else{None};
 let ordinary_batch=!c.grab&&!c.magic&&!c.ranged&&!c.super_attack&&c.wall_tap.is_none()&&
  (!c.double||c.native_punch_sequence.is_some());
 // Per-press ownership follows the same filtered event order as the
 // candidate builder. A later press/release of the same key is distinct.
 // All presses in a resolved mapped maximum group were consumed,
 // including lower-priority contenders and duplicate identities.
 let consumed_group=mixed_resolved||source_joint_owns_batch(c,facing)||
  ((ordinary_owner||armed_owner)&&source_multi_mapped_winner_index(c,facing).is_some());
 let owned:Vec<bool>=c.native_weapon_priority_candidates.iter().enumerate()
  .map(|(i,_)|consumed_group||owner==Some(i)||(ordinary_batch&&source_inert_attack_event(c,i,facing))).collect();
 let mut index=0;
 for event in &c.native_physical_batch{
  if !matches!(event.edge.key,9|10){continue}
  match event.route.code{
   2 if !event.route.event_flag=>{
    let resolved=owned.get(index).copied().unwrap_or(false)&&
     c.native_weapon_priority_candidates.get(index).is_some_and(|(key,_,_)|key==&event.edge);
    index+=1;
    source_owned_attack_edge(&mut c.native_owned_attack_holds,event.edge.key,true,resolved);
   },
   3=>source_owned_attack_edge(&mut c.native_owned_attack_holds,event.edge.key,false,false),
   _=>{},
  }
 }
}
/// The earlier paired throw / Kibo dispatcher has already admitted a
/// special move. Consume its physical batch once, without a second
/// selector or RNG draw. Preserve release order and the actual key history.
fn source_consume_special_attack_batch(c:&mut Controls,live:bool){
 if !live{c.native_owned_attack_holds=[false;2];}
 for event in c.native_advanced_events.take_main(){
  if !live||!matches!(event.edge.key,9|10){continue}
  match event.route.code{
   2 if !event.route.event_flag=>source_owned_attack_edge(&mut c.native_owned_attack_holds,event.edge.key,true,true),
   3=>source_owned_attack_edge(&mut c.native_owned_attack_holds,event.edge.key,false,false),
   _=>{},
  }
 }
 c.native_physical_batch.clear();
 c.native_advanced_candidates.clear();
 c.native_weapon_priority_candidates.clear();
 c.native_directional_attack=None;
 if c.native_punch_sequence.take().is_some(){c.double=false;}
 c.native_selected_ordinary_attack=None;
 c.native_selected_attack_entry=None;
 c.native_selected_attack_priority=None;
 c.native_special_tie_choice=None;
 c.native_special_tie_blocked=false;
 c.native_selected_projectile=None;
 // An admitted pair or boss action owns the entire fixed-tick batch.
 // Do not let special::tick or a held legacy super replay a loser.
 c.magic=false;c.ranged=false;c.super_attack=false;c.double=false;
 c.grab=false;c.grab_direction=None;c.roll_tap=None;c.wall_tap=None;c.native_stick_gesture=None;
 c.native_upward_wait=None;c.native_dash_retry=None;c.native_directional_attack_wait=None;c.native_vertical_double_ready=None;c.native_roll_followup=None;c.native_touch_double_history=None;c.native_deferred_double=None;c.native_dash_attack_probe=false;
}
/// Block the compatibility action, not movement or special controls.
fn source_owned_legacy_attack(c:&Controls,desired:Move)->bool{
 if c.grab||c.magic||c.ranged||c.super_attack||c.wall_tap.is_some()||
  (c.double&&c.native_punch_sequence.is_none()){return false}
 let punch=source_ordinary_attack_names(9).iter().any(|(m,_)|*m==desired)||desired==Move::Super;
 let kick=source_ordinary_attack_names(10).iter().any(|(m,_)|*m==desired)||desired==Move::LowKick;
 (punch&&c.native_owned_attack_holds[0])||(kick&&c.native_owned_attack_holds[1])
}
fn source_live_ordinary_attack(c:&mut Controls,a:&Actor,lib:&Library,b:Option<&Actor>,round:Option<bool>)->Option<Move>{
 // The physical press is authoritative even when a diagonal tap has
 // no legacy host projection or was released before the fixed tick.
 if a.hp<=0.||a.status.stun!=0||
  a.motion.ragdoll.is_some()||physics::recovering(a)||a.reaction.is_some()||
  c.grab||c.magic||c.ranged||c.super_attack||c.wall_tap.is_some()||
  (c.double&&c.native_punch_sequence.is_none()){return None}
 let i=source_ordinary_attack_index(c,a.facing as i32)?;
 let (event,rows,_)=&c.native_weapon_priority_candidates[i];
 if (a.weapon.armed()&&event.key!=10)||!matches!(event.key,9|10)||rows.is_empty(){return None}
 let maxima=source_mapped_weapon_maxima(rows)?;
 let [((action,order),priority)]=maxima.as_slice()else{return None};
 // Unknown perk context and ties are not proof of an ordinary winner.
 let advanced=source_advanced_maxima(&c.native_advanced_candidates)?;
 if advanced.first().is_some_and(|(_,p)|p>=priority){return None}
 source_live_ordinary_attack_at(c,a,lib,i,*action,*order,b,round)
}
fn source_live_ordinary_attack_at(c:&mut Controls,a:&Actor,lib:&Library,i:usize,action:Move,order:usize,b:Option<&Actor>,round:Option<bool>)->Option<Move>{
 if a.hp<=0.||a.status.stun!=0||a.motion.ragdoll.is_some()||
  physics::recovering(a)||a.reaction.is_some()||c.grab||c.magic||c.ranged||
  c.super_attack||c.wall_tap.is_some()||(c.double&&c.native_punch_sequence.is_none())||action==Move::Idle{return None}
 let (event,rows,_)=c.native_weapon_priority_candidates.get(i)?;
 if a.weapon.armed()&&event.key!=10{return None}
 let (name,_)=source_ordinary_attack_names(event.key).iter().find_map(|&(m,name)|
  (m==action&&source_weapon_template_table().moves.get(name)
   .is_some_and(|rows|rows.iter().any(|row|row.order==order))).then_some((name,m)))?;
 let row=source_weapon_template_table().moves.get(name)?.iter().find(|row|row.order==order)?;
 let filename=row.attrs.as_ref()?.get("FileName")?;
 let clip=filename.strip_suffix(".bytes")?;
 let mut actor=a.clone();
 if action==a.anim.action{actor.anim.set(Move::Idle);}
 actor.anim.set(action);
 if actor.clip()!=clip||!lib.db.clips.contains_key(clip)||
  crate::original_regular_transition::spec(name,clip).is_none()||
  physics::source_move(&actor)!=Some(name)||physics::attacks(&actor).is_empty()||
  crate::combat_timing::window(&actor,lib).is_none()||
  !crate::combat_timing::may_change_free_move(a,action){return None}
 // Apply the same exact-row admission contract as equipped attacks.
 // A selected ordinary punch/kick must not be rejected merely because
 // the host already uses that animation identity. AxeKick has its own
 // authored bridge and stays outside this ordinary-entry exception.
 let proof=rows.iter().filter(|(m,_,_)|*m==action)
  .filter_map(|(_,_,probes)|probes.as_ref()).flatten()
  .find(|r|source_selected_animated_probe(r,order));
 let verified=event.kind==crate::original_key_buffer::KeyEventKind::Pressed&&
  matches!(event.key,9|10)&&proof.is_some()&&round==Some(true)&&b.is_some();
 let state=physics::source_live_local_animation(a);
 let locks=state.as_ref().map(|s|(s.uninterrupt,s.semi_uninterrupt,s.tags.contains(&"Physical")));
 let repeated=action==a.anim.action;
 let same_source=repeated||state.as_ref().is_some_and(|s|s.name==name);
 let local_semi=proof.and_then(|r|r.merged_blocks.as_ref()).is_some_and(|blocks|
  blocks.conditions.iter().any(source_condition_has_local_semi));
 let regular=verified&&action!=Move::AxeKick&&
  source_selected_ordinary_transition_target(source_weapon_template_table(),name,clip,order)&&
  source_weapon_transition_entry_for_order(source_weapon_template_table(),a,name,clip,b,round,Some(lib),Some(order))==Some(None);
 let selected_regular=source_selected_weapon_regular_repeat(verified,regular,repeated,locks)||
  source_selected_weapon_regular_chain(verified,regular,same_source,local_semi,locks);
 let entry=if action==Move::AxeKick{
  source_axe_entry_for_order(a,lib,b,round,Some(order))?
 }else if selected_regular{
  let w=crate::combat_timing::window(&actor,lib)?;
  actor.anim.begin_source(w);
  if !physics::weapon_shift_ready(&actor,lib){return None}
  Some(w)
 }else{
  source_ordinary_entry_for_order(a,&mut actor,lib,name,clip,b,round,order)?
 };
 c.native_selected_attack_entry=Some((action,entry));
 Some(action)
}
/// Read the exact selected ordinary row, including authored FirstFrame or
/// FrameShift. Keep the previous nonattack-to-punch restriction unless
/// an explicit transition proves admission.
fn source_ordinary_entry_for_order(a:&Actor,target:&mut Actor,lib:&Library,name:&str,clip:&str,b:Option<&Actor>,round:Option<bool>,order:usize)->Option<Option<crate::combat_timing::Window>>{
 let desired=target.anim.action;
 let state=physics::source_live_local_animation(a);
 let locks=state.as_ref().map(|state|(state.uninterrupt,state.semi_uninterrupt,state.tags.contains(&"Physical")));
 let entry=source_weapon_transition_entry_for_order(source_weapon_template_table(),a,name,clip,b,round,Some(lib),Some(order))?;
 let repeated=desired==a.anim.action;
 if !source_weapon_entry_allowed(a.anim.action.free(),repeated,locks,entry.is_some()){return None}
 let Some(entry)=entry else{
  if !a.anim.action.free()&&!a.anim.action.attack()&&!source_dash_attack_ready(a)&&desired.ordinary_kick_name().is_none(){return None}
  return Some(None)
 };
 let old=if entry.relative{Some(physics::axe_kick_shift_source_frame(a)?)}else{None};
 let spec=crate::original_regular_transition::spec(name,clip)?;
 let end=if spec.end==0{crate::original_absolute_pose::frame_count(clip)?.checked_sub(1)?}else{spec.end};
 let resolved=entry.resolve_frame(old,i32::try_from(spec.first).ok()?,i32::try_from(end).ok()?)?;
 let shifted=spec.with_transition_entry(clip,resolved.raw,resolved.stored)?;
 let w=crate::combat_timing::weapon_shifted_window(target,lib,shifted.first)?;
 target.anim.begin_source(w);
 physics::weapon_shift_ready(target,lib).then_some(Some(w))
}
fn source_live_mapped_weapon_action(c:&mut Controls,a:&Actor,desired:Move,lib:&Library,b:Option<&Actor>,round:Option<bool>)->Option<Move>{
 if !a.weapon.armed()||a.hp<=0.||a.status.stun!=0||
  a.motion.ragdoll.is_some()||physics::recovering(a)||a.reaction.is_some()||
  c.grab||c.magic||c.ranged||c.super_attack||c.wall_tap.is_some()||
  (c.double&&c.native_punch_sequence.is_none()){return None}
 let (action,i)=source_armed_mapped_choice(c,a.facing as i32,desired)?;
 let (_,rows,_)=&c.native_weapon_priority_candidates[i];
 // Compare against the entire known advanced maximum group, even
 // when several perks tie. An unknown group cannot prove a winner.
 let advanced=source_advanced_maxima(&c.native_advanced_candidates)?;
 if let Some((_,perk_priority))=advanced.first(){
  let maxima=source_mapped_weapon_maxima(rows)?;
  let [(_,priority)]=maxima.as_slice()else{return None};
  if *priority<=*perk_priority{return None}
 }
 if action==Move::Idle{return Some(action)}
 let maxima=source_mapped_weapon_maxima(rows)?;
 let [((selected,order),_)]=maxima.as_slice()else{return None};
 if *selected!=action{return None}
 // Reuse the exact same authored declaration and runtime entry gate
 // as the main joint dispatcher. Never authorize a legacy action
 // merely because the equipped host clip exists.
 source_live_mapped_weapon_action_at(c,a,lib,i,action,*order,b,round)
}
/// An authored matching transition can enter during SemiUninterrupt,
/// but never during Uninterrupt or Physical. Ordinary entry stays locked.
fn source_armed_regular_interruptible(a:&Actor,desired:Move,lib:&Library)->bool{
 source_armed_entry(a,desired,lib).is_some()
}
fn source_armed_entry(a:&Actor,desired:Move,lib:&Library)->Option<Option<crate::combat_timing::Window>>{
 source_armed_entry_with_context(a,desired,lib,None,None)
}
fn source_armed_entry_with_context(a:&Actor,desired:Move,lib:&Library,b:Option<&Actor>,round:Option<bool>)->Option<Option<crate::combat_timing::Window>>{
 source_armed_entry_for_order(a,desired,lib,b,round,None,false,false)
}
fn source_weapon_transition_action(desired:Move)->bool{
 matches!(desired,Move::Punch|Move::Heavy|Move::Double|Move::Spin|Move::Upper|Move::Low|Move::Super)
}
/// The host free classification is not a native interval. An explicit
/// Uninterrupt/Physical blocks all entries, SemiUninterrupt and repeated
/// identity require an authored transition, and unknown sampled state
/// is safe only for an unshifted free entry (existing initialization).
fn source_weapon_entry_allowed(free:bool,repeated:bool,locks:Option<(bool,bool,bool)>,authored:bool)->bool{
 match locks{
  Some((true,_,_))|Some((_,_,true))=>false,
  Some((false,semi,false))=>authored||(!semi&&!repeated),
  None=>free&&!repeated&&!authored,
 }
}
/// Unshifted ordinary/perk entries use the same local interval rule
/// as equipped attacks, even when the host classifies the motion as free.
fn source_unshifted_attack_entry_allowed(a:&Actor,desired:Move)->bool{
 let state=physics::source_live_local_animation(a);
 let locks=state.as_ref().map(|state|(state.uninterrupt,state.semi_uninterrupt,state.tags.contains(&"Physical")));
 source_weapon_entry_allowed(a.anim.action.free(),desired==a.anim.action,locks,false)
}
/// An unlocked repeat needs either an authored transition or the
/// fully admitted exact animated XML row for a fresh physical press.
/// A compatibility request, unresolved registration, or unknown
/// sampled interval cannot manufacture that authorization.
fn source_selected_weapon_regular_repeat(selected:bool,regular:bool,repeated:bool,locks:Option<(bool,bool,bool)>)->bool{
 selected&&regular&&repeated&&locks==Some((false,false,false))
}
/// A regular semi-interval chain needs an explicit local interval
/// predicate in the fully admitted original Conditions. A row that
/// never considers SemiUninterrupt does not prove a chain exception.
/// Only traverse the Boolean nodes understood by the condition reader.
fn source_condition_has_local_semi(node:&WeaponXmlNode)->bool{
 match node.tag.as_str(){
  "Conditions"|"Operator"=>node.children.iter().any(source_condition_has_local_semi),
  "CurrentInterval"=>node.children.is_empty()&&
   node.attrs.get("Name").map(String::as_str)==Some("SemiUninterrupt")&&
   matches!(node.attrs.get("Player").map(String::as_str),None|Some("Me"))&&
   node.attrs.keys().all(|k|matches!(k.as_str(),"Name"|"Player"|"Not")),
  _=>false,
 }
}
fn source_selected_weapon_regular_chain(selected:bool,regular:bool,repeated:bool,local_semi:bool,locks:Option<(bool,bool,bool)>)->bool{
 selected&&regular&&!repeated&&local_semi&&locks==Some((false,true,false))
}
fn source_selected_animated_probe(probe:&SourceWeaponTemplateProbe,order:usize)->bool{
 probe.direct_order==order&&probe.no_animation==Some(false)&&probe.priority.is_some()&&
 probe.registration_admission==Some(true)&&probe.registration_event_membership==Some(true)&&
 probe.merged_conditions==Some(true)&&probe.merged_key_event==Some(true)&&
 probe.merged_blocks.is_some()&&probe.unresolved_templates.is_empty()
}
fn source_armed_entry_for_order(a:&Actor,desired:Move,lib:&Library,b:Option<&Actor>,round:Option<bool>,order:Option<usize>,selected:bool,local_semi:bool)->Option<Option<crate::combat_timing::Window>>{
 if !a.weapon.armed()||!(a.anim.action.attack()||a.anim.action.free()||source_dash_attack_ready(a))||
  !source_weapon_transition_action(desired)||
  a.hp<=0.||a.status.stun!=0||a.motion.ragdoll.is_some()||physics::recovering(a)||a.reaction.is_some(){return None}
 let state=physics::source_live_local_animation(a);
 let locks=state.as_ref().map(|state|(state.uninterrupt,state.semi_uninterrupt,state.tags.contains(&"Physical")));
 if matches!(locks,Some((true,_,_))|Some((_,_,true))){return None}
 if crate::equipment::resolve(a,desired)!=desired{return None}
 let name=source_weapon_motion_name(a,desired)?;
 let repeated=desired==a.anim.action;
 let mut target=a.clone();
 // Animator::set may preserve a same-identity clock. Build the target
 // probe with a fresh clock, without changing the live actor.
 if repeated{target.anim.set(Move::Idle);}
 target.anim.set(desired);
 let clip=target.clip();
 if !lib.db.clips.contains_key(clip)||physics::source_move(&target)!=Some(name.as_str())||
  physics::attacks(&target).is_empty()||crate::combat_timing::window(&target,lib).is_none(){return None}
 let spec=crate::original_regular_transition::spec(&name,clip)?;
 let entry=source_weapon_transition_entry_for_order(source_weapon_template_table(),a,&name,clip,b,round,Some(lib),order)?;
 // An exact selected regular declaration has already passed its
 // merged Conditions, Keys, registration and event membership.
 // Use its normal first frame rather than inventing a FrameShift.
 let verified=selected&&order.is_some()&&round==Some(true)&&b.is_some();
 // An inactive direct override still permits the original ordinary
 // first frame. Use the exact winning order, never another same-name
 // row, and keep inherited/unknown overrides out of this bridge.
 let regular=entry.is_none()&&order.is_some_and(|order|
  source_selected_ordinary_transition_target(source_weapon_template_table(),&name,clip,order));
 let same_source=repeated||state.as_ref().is_some_and(|state|state.name==name.as_str());
 if entry.is_none()&&(source_selected_weapon_regular_repeat(verified,regular,repeated,locks)||
  source_selected_weapon_regular_chain(verified,regular,same_source,local_semi,locks)){
  let w=crate::combat_timing::window(&target,lib)?;
  target.anim.begin_source(w);
  return physics::weapon_shift_ready(&target,lib).then_some(Some(w))
 }
 if !source_weapon_entry_allowed(a.anim.action.free(),repeated,locks,entry.is_some()){return None}
 let Some(entry)=entry else{return Some(None)};
 let old=if entry.relative{Some(physics::axe_kick_shift_source_frame(a)?)}else{None};
 let end=if spec.end==0{crate::original_absolute_pose::frame_count(clip)?.checked_sub(1)?}else{spec.end};
 let resolved=entry.resolve_frame(old,i32::try_from(spec.first).ok()?,i32::try_from(end).ok()?)?;
 let shifted=spec.with_transition_entry(clip,resolved.raw,resolved.stored)?;
 let w=crate::combat_timing::weapon_shifted_window(&target,lib,shifted.first)?;
 target.anim.begin_source(w);
 physics::weapon_shift_ready(&target,lib).then_some(Some(w))
}
/// Called only after a fresh physical press selected this exact move.
/// Reset the Animator and native entry together, not the current pose.
pub(crate) fn source_start_armed_entry(a:&mut Actor,desired:Move,entry:Option<crate::combat_timing::Window>){
 if desired==a.anim.action&&entry.is_none(){return}
 // Retire while the old logical identity still owns the consumed pose.
 // In particular, preserve the uncaptured Itu weapon/sheath sample
 // before changing its source clock. No temporary Idle identity is
 // needed, even for an admitted same-attack restart.
 physics::invalidate_weapon_restart(a);
 a.anim=Animator{action:desired,tick:0,connected:false,hit_mask:0,clock:None};
 if let Some(w)=entry{a.anim.begin_source(w);}
}
/// Direct admission of an already selected equipped declaration, without
/// re-running a separate per-family maximum or a legacy button projection.
fn source_live_mapped_weapon_action_at(c:&mut Controls,a:&Actor,lib:&Library,i:usize,action:Move,order:usize,b:Option<&Actor>,round:Option<bool>)->Option<Move>{
 if !a.weapon.armed()||a.hp<=0.||a.status.stun!=0||
  a.motion.ragdoll.is_some()||physics::recovering(a)||a.reaction.is_some()||
  c.grab||c.magic||c.ranged||c.super_attack||c.wall_tap.is_some()||
  (c.double&&c.native_punch_sequence.is_none())||action==Move::Idle{return None}
 let (event,rows,_)=c.native_weapon_priority_candidates.get(i)?;
 // A Kick event has its own exact skeleton-row handoff, even while armed.
 // Never retry it through the equipment-specific Punch bridge.
 if event.key==10{return None}
 let name=source_weapon_motion_name(a,action)?;
 let declared=source_weapon_template_table().moves.get(&name)?.iter().any(|r|r.order==order);
 if !declared||!rows.iter().any(|(m,_,probes)|*m==action&&probes.as_ref().is_some_and(|p|p.iter().any(|r|r.direct_order==order))){return None}
 let proof=rows.iter().filter(|(m,_,_)|*m==action)
  .filter_map(|(_,_,probes)|probes.as_ref()).flatten()
  .find(|r|source_selected_animated_probe(r,order));
 let selected=event.kind==crate::original_key_buffer::KeyEventKind::Pressed&&matches!(event.key,9|10)&&proof.is_some();
 let local_semi=proof.and_then(|r|r.merged_blocks.as_ref()).is_some_and(|blocks|
  blocks.conditions.iter().any(source_condition_has_local_semi));
 if !crate::combat_timing::may_change_free_move(a,action){return None}
 crate::equipment::motion(a,action)?;
 // Resolve after the exact declaration wins. An outer Some preserves a
 // verified unshifted entry as well as a shifted one; None means no handoff.
 let entry=if source_weapon_transition_action(action)||!a.anim.action.free(){
  source_armed_entry_for_order(a,action,lib,b,round,Some(order),selected,local_semi)?
 }else{None};
 c.native_selected_attack_entry=Some((action,entry));
 Some(action)
}
/// Rank only the already verified eligible animated candidates, using
/// the shared native +0x34 insertion routine (audit 47628122622).
/// Preserve equal-priority rows and their order. This does not implement
/// native RNG, NoAnimation/additional-list dispatch or unknown contenders.
fn physical_animated_maxima<T:Copy>(rows:impl IntoIterator<Item=(T,i32)>)->Vec<(T,i32)>{
 let mut groups=crate::original_key_buffer::NativeCandidateGroups::new();
 for (candidate,priority) in rows{
  groups.insert(candidate,priority,false,Some(false),false);
 }
 let [animated,_]=groups.maxima;
 animated
}
/// The advanced adapter may project repeated snapshots to one existing
/// action identity, but must not choose between different tied moves.
fn source_advanced_maxima(batch:&[(crate::original_key_buffer::KeyEvent,Option<Vec<crate::original_key_buffer::AdvancedAttack>>)])
 ->Option<Vec<(crate::original_key_buffer::AdvancedAttack,i32)>>{
 let mut rows=Vec::new();
 for (_,candidates) in batch{
  for &candidate in candidates.as_ref()?{
   rows.push((candidate,candidate.source_priority()));
  }
 }
 Some(physical_animated_maxima(rows))
}
fn unique_advanced_winner(batch:&[(crate::original_key_buffer::KeyEvent,Option<Vec<crate::original_key_buffer::AdvancedAttack>>)])
 ->Option<crate::original_key_buffer::AdvancedAttack>{
 let maxima=source_advanced_maxima(batch)?;
 let first=maxima.first()?.0;
 maxima.iter().all(|(candidate,_)|*candidate==first).then_some(first)
}
/// Inspect the authored transition separately from ordinary entry.
/// The relative branch requires a valid shifted clock and pose buffer;
/// ordinary entry remains locked until the original intervals allow it.
fn source_double_sweep_regular_entry(state:&crate::original_training_descriptors::SourceLocalAnimationState)->bool{
 if !matches!(state.name,"Sweep"|"LowKick")||state.uninterrupt||state.tags.contains(&"Physical"){return false}
 match crate::original_training_descriptors::double_sweep_transition_shift(state){
  Some(Some(0))=>return state.name=="Sweep"&&state.semi_uninterrupt,
  Some(None)=>{},
  _=>return false,
 }
 !state.semi_uninterrupt||((state.tags.contains(&"1key")||state.tags.contains(&"2key"))&&state.tags.contains(&"Down"))
}
fn source_double_sweep_early_window(a:&Actor,lib:&Library)->Option<crate::combat_timing::Window>{
 let state=physics::source_live_local_animation(a)?;
 if state.name!="Sweep"||!state.semi_uninterrupt||state.uninterrupt{return None}
 let old=physics::double_sweep_shift_source_frame(a)?;
 if !(2..=5).contains(&old){return None}
 let entry=crate::original_training_descriptors::double_sweep_transition_entry(&state)?;
 if !entry.relative||entry.frame!=0{return None}
 let spec=crate::original_regular_transition::spec("DoubleSweep","double_sweep")?;
 let end=if spec.end==0{crate::original_absolute_pose::frame_count("double_sweep")?.checked_sub(1)?}else{spec.end};
 let resolved=entry.resolve_frame(Some(old),i32::try_from(spec.first).ok()?,i32::try_from(end).ok()?)?;
 let shifted=spec.with_transition_entry("double_sweep",resolved.raw,resolved.stored)?;
 let mut probe=a.clone();
 probe.anim.set(Move::DoubleSweep);
 let w=crate::combat_timing::double_sweep_shifted_window(&probe,lib,shifted.first)?;
 probe.anim.begin_source(w);
 physics::double_sweep_shift_ready(&probe,lib).then_some(w)
}
fn source_double_sweep_interruptible(a:&Actor)->bool{
 if !matches!(a.anim.action,Move::Sweep|Move::LowKick|Move::SourceLowKick)||!a.source_move_perks.iter().any(|id|id=="PERK_DOUBLE_SWEEP")||
  a.source_skeleton_compatible!=Some(true)||a.armor_id=="BODY_GATEKEEPER"||
  a.hp<=0.||a.status.stun!=0||a.motion.ragdoll.is_some()||physics::recovering(a)||a.reaction.is_some(){return false}
 let Some(state)=physics::source_live_local_animation(a)else{return false};
 if (a.anim.action==Move::Sweep&&state.name!="Sweep")||(matches!(a.anim.action,Move::LowKick|Move::SourceLowKick)&&state.name!="LowKick"){return false}
 source_double_sweep_regular_entry(&state)
}
fn source_player_double_sweep(c:&mut Controls,a:&Actor,lib:&Library)->Option<Move>{
 let winner=unique_advanced_winner(&c.native_advanced_candidates)?;
 if winner!=crate::original_key_buffer::AdvancedAttack::DoubleSweep{return None}
 source_player_double_sweep_selected(c,a,lib,false)
}
/// Host-level button flags are only compatibility gates. A selected
/// native physical event already passed its own exact Keys predicate.
fn source_down_host_conflict(c:&Controls,joint_selected:bool)->bool{
 c.super_attack||c.grab||c.magic||c.ranged||c.wall_tap.is_some()||
 (!joint_selected&&(c.punch||c.double))||
 (joint_selected&&c.double&&c.native_punch_sequence.is_none())
}
/// A joint-selected DoubleSweep can start at its ordinary entry from
/// any source state permitted by its actual XML predicates. The only
/// authored shifted branch is Sweep inside SemiUninterrupt; leave it
/// to the existing native cursor bridge. No legacy fallback expansion.
fn source_selected_double_sweep_regular(state:&crate::original_training_descriptors::SourceLocalAnimationState)->bool{
 if state.uninterrupt||state.tags.contains(&"Physical"){return false}
 if state.semi_uninterrupt&&(state.name=="DoubleSweep"||
  !(state.tags.contains(&"1key")||state.tags.contains(&"2key"))||
  !state.tags.contains(&"Down")){return false}
 crate::original_training_descriptors::double_sweep_transition_shift(state)==Some(None)
}
fn source_player_double_sweep_selected(c:&mut Controls,a:&Actor,lib:&Library,joint_selected:bool)->Option<Move>{
 use crate::original_key_buffer::AdvancedAttack;
 let regular_busy=joint_selected&&!a.anim.action.free()&&
  c.native_advanced_candidates.iter().any(|(_,rows)|rows.as_ref().is_some_and(|rows|rows.contains(&AdvancedAttack::DoubleSweep)))&&
  physics::source_live_local_animation(a).is_some_and(|state|source_selected_double_sweep_regular(&state));
 if source_down_host_conflict(c,joint_selected)||
  !(regular_busy||if a.anim.action.free(){source_unshifted_attack_entry_allowed(a,Move::DoubleSweep)}else{source_double_sweep_interruptible(a)})||
  a.hp<=0.||a.status.stun!=0||a.motion.ragdoll.is_some()||physics::recovering(a)||a.reaction.is_some()||
  crate::boss191::titan(a)||!crate::combat_timing::may_change_free_move(a,Move::DoubleSweep){return None}
 let winner=AdvancedAttack::DoubleSweep;
 if winner.source_priority()!=130||
  crate::original_training_descriptors::owned_source_move_priority(&a.source_move_perks,winner.source_name())!=Some(130){return None}
 // Existing source clip and regular clock are mandatory, not a fallback
 // to an ordinary kick or an animation synthesized by the port.
 if !lib.db.clips.contains_key("double_sweep")||
  crate::original_regular_transition::spec("DoubleSweep","double_sweep").is_none(){return None}
 let entry=if a.anim.action==Move::Sweep&&physics::source_live_local_animation(a).is_some_and(|s|s.semi_uninterrupt){
  Some(source_double_sweep_early_window(a,lib)?)
 }else if regular_busy{
  let mut target=a.clone();
  if target.anim.action==Move::DoubleSweep{target.anim.set(Move::Idle);}
  target.anim.set(Move::DoubleSweep);
  if target.clip()!="double_sweep"||physics::source_move(&target)!=Some("DoubleSweep"){return None}
  let w=crate::combat_timing::window(&target,lib)?;
  target.anim.begin_source(w);
  if !physics::double_sweep_shift_ready(&target,lib){return None}
  Some(w)
 }else{None};
 c.native_selected_attack_entry=Some((Move::DoubleSweep,entry));
 c.native_selected_ordinary_attack=Some(Move::DoubleSweep);
 Some(Move::DoubleSweep)
}
/// A regular entry is safe only when the exact original row and all
/// resolved templates contain no special Transitions block. Do not
/// reuse the DoubleSweep shifted entry for unrelated attacks.
fn source_other_advanced_regular_target(table:&WeaponTemplateTable,name:&str,clip:&str)->bool{
 let Some(rows)=table.moves.get(name)else{return false};
 let [row]=rows.as_slice()else{return false};
 if row.attrs.as_ref().and_then(|attrs|attrs.get("FileName")).and_then(|v|v.strip_suffix(".bytes"))!=Some(clip){return false}
 let Some(templates)=weapon_native_template_order(table,row)else{return false};
 std::iter::once(row).chain(templates).all(|row|row.child_tags.as_ref()
   .is_some_and(|tags|!tags.iter().any(|tag|tag=="Transitions"||tag=="Transition")))
}
/// Share the same original local-state admission in the selector and
/// animation entry. No same-move restart, unknown state, physical
/// recovery or locked frame is made interruptible. The selector still
/// validates the real round and opponent, event and candidate group.
fn source_other_advanced_interruptible(a:&Actor,desired:Move)->bool{
 use crate::original_key_buffer::{AdvancedAttack,AdvancedAttackContext};
 let (winner,clip)=match desired{
  Move::DoubleJumpKick=>(AdvancedAttack::DoubleJumpKick,"double_jump_kick"),
  Move::TwoFootJumpKick=>(AdvancedAttack::TwoFootJumpKick,"two_foot_jump_kick"),
  Move::ElbowStrike=>(AdvancedAttack::ElbowStrike,"elbow_strike"),
  Move::BackFlipKick=>(AdvancedAttack::BackFlipKick,"back_flip_kick"),
  _=>return false,
 };
 if desired==a.anim.action||!a.anim.action.attack()||a.hp<=0.||a.status.stun!=0||
    a.motion.ragdoll.is_some()||physics::recovering(a)||a.reaction.is_some()||
    crate::boss191::titan(a)||a.source_skeleton_compatible!=Some(true)||
    !source_other_advanced_regular_target(source_weapon_template_table(),winner.source_name(),clip){return false}
 let Some(state)=physics::source_live_local_animation(a)else{return false};
 // Until nontrivial inherited intervals and target-specific shifted
 // transitions are recovered, enable only the fully unlocked tail.
 if state.semi_uninterrupt||state.uninterrupt||state.tags.contains(&"Physical"){return false}
 let owned:Vec<&str>=a.source_move_perks.iter().map(String::as_str).collect();
 let mods=&a.status.native_mod_namespace;
 let Some(context)=AdvancedAttackContext::from_verified_state(&owned,a.source_skeleton_compatible,
   a.armor_id=="BODY_GATEKEEPER",&state.tags,state.name,Some((state.semi_uninterrupt,state.uninterrupt)),
   Some(true),mods.exists(crate::original_mod_namespace::TITAN_NAMESPACE,crate::original_mod_namespace::TITAN_FLAG),
   mods.exists(crate::original_mod_namespace::NO_MOVE_NAMESPACE,crate::original_mod_namespace::NO_MOVE_FLAG))else{return false};
 winner.admits(&context)
}
/// The recovered perk predicates explicitly reject a same-name move
/// only inside SemiUninterrupt (see AdvancedAttack::admits). A selected
/// regular row can restart at its original first frame once unlocked.
/// Do not extend this exception to generic weapon rows, unknown states,
/// or a compatibility projection without a proven physical winner.
fn source_selected_perk_restart_allowed(selected:bool,regular:bool,admitted:bool,locks:Option<(bool,bool,bool)>)->bool{
 selected&&regular&&admitted&&locks==Some((false,false,false))
}
/// A different selected perk can enter the original semi interval if
/// the current movement carries the required key-count and direction.
/// The recovered candidate list already proves ownership, round and
/// modifiers; recheck the local interval, not host animation duration.
fn source_selected_perk_regular_allowed(selected:bool,regular:bool,admitted:bool,
 winner:crate::original_key_buffer::AdvancedAttack,state:&crate::original_training_descriptors::SourceLocalAnimationState)->bool{
 if state.name==winner.source_name(){
  return source_selected_perk_restart_allowed(selected,regular,admitted,
   Some((state.uninterrupt,state.semi_uninterrupt,state.tags.contains(&"Physical"))))
 }
 selected&&regular&&admitted&&!state.uninterrupt&&!state.tags.contains(&"Physical")&&
  (!state.semi_uninterrupt||
   ((state.tags.contains(&"1key")||(winner!=crate::original_key_buffer::AdvancedAttack::ElbowStrike&&state.tags.contains(&"2key")))&&
    state.tags.contains(&winner.direction_template())))
}
/// Admit the other four source perk attacks on a single fresh physical
/// attack event, using the existing source clips and verified entry.
/// Do not arbitrate a mixed batch. Compare the mapped weapon subset
/// only when its eligibility and priorities are fully resolved.
fn source_player_other_advanced(c:&mut Controls,a:&Actor,lib:&Library,selected:Option<(usize,crate::original_key_buffer::AdvancedAttack)>,b:Option<&Actor>,round:Option<bool>)->Option<Move>{
 use crate::original_key_buffer::AdvancedAttack::*;
 if a.hp<=0.||a.status.stun!=0||
    a.motion.ragdoll.is_some()||physics::recovering(a)||a.reaction.is_some()||
    crate::boss191::titan(a)||c.super_attack||c.grab||c.magic||c.ranged||
    c.wall_tap.is_some()||(c.double&&(selected.is_none()||c.native_punch_sequence.is_none())){return None}
 let joint=if selected.is_none(){source_joint_attack_maxima(c,a.facing as i32)}else{None};
 let (event,winner)=if let Some((i,winner))=selected{
  (&c.native_advanced_candidates.get(i)?.0,winner)
 }else if let Some(maxima)=joint.as_ref(){
  let [((i,SourceJointAttack::Perk(winner)),_)]=maxima.as_slice()else{return None};
  (&c.native_advanced_candidates.get(*i)?.0,*winner)
 }else{
  let event=if let [(event,_)]=c.native_advanced_candidates.as_slice(){event}else{
   &c.native_advanced_candidates.get(source_effective_attack_index(c,a.facing as i32)?)?.0
  };
  let winner=unique_advanced_winner(&c.native_advanced_candidates)?;
  if c.native_weapon_priority_candidates.iter().any(|(_,rows,_)|
   !source_advanced_precedes_mapped_weapons(rows,winner.source_priority())){return None}
  (event,winner)
 };
 if !crate::original_key_buffer::source_down_kick_candidates(event,a.facing as i32).is_empty(){return None}
 let (action,clip)=match winner{
  DoubleJumpKick if event.key==10&&(selected.is_some()||!c.punch)=>(Move::DoubleJumpKick,"double_jump_kick"),
  TwoFootJumpKick if event.key==10&&(selected.is_some()||!c.punch)=>(Move::TwoFootJumpKick,"two_foot_jump_kick"),
  ElbowStrike if event.key==9&&(selected.is_some()||!c.kick)=>(Move::ElbowStrike,"elbow_strike"),
  BackFlipKick if event.key==10&&(selected.is_some()||!c.punch)=>(Move::BackFlipKick,"back_flip_kick"),
  _=>return None,
 };
 if crate::original_training_descriptors::owned_source_move_priority(&a.source_move_perks,winner.source_name())!=Some(winner.source_priority())||
    !lib.db.clips.contains_key(clip)||
    crate::original_regular_transition::spec(winner.source_name(),clip).is_none()||
    !crate::combat_timing::may_change_free_move(a,action){return None}
 // The physical perk projection must still identify this exact candidate.
 // Unknown or duplicate source declarations cannot authorize a cursor.
 let name=winner.source_name();
 let [row]=source_weapon_template_table().moves.get(name)?.as_slice()else{return None};
 if row.attrs.as_ref()?.get("FileName")?.strip_suffix(".bytes")?!=clip{return None}
 let mut target=a.clone();
 if action==a.anim.action{target.anim.set(Move::Idle);}
 target.anim.set(action);
 if target.clip()!=clip||physics::source_move(&target)!=Some(name){return None}
 let selected_admitted=selected.and_then(|(i,_)|c.native_advanced_candidates.get(i))
  .and_then(|(_,candidates)|candidates.as_ref()).is_some_and(|candidates|candidates.contains(&winner));
 let regular=source_ordinary_regular_target(source_weapon_template_table(),name,clip);
 let regular_busy=(!a.anim.action.free()||action==a.anim.action)&&
  physics::source_live_local_animation(a).is_some_and(|state|
   source_selected_perk_regular_allowed(selected.is_some()&&round==Some(true)&&b.is_some(),
    regular,selected_admitted,winner,&state));
 let entry=if regular_busy{
  // Carry the ordinary first frame explicitly for a verified busy-state
  // transition or restart. The generic fallback still requires its
  // previous admission, and authored FrameShift entries are unchanged.
  let w=crate::combat_timing::window(&target,lib)?;
  target.anim.begin_source(w);
  if !physics::weapon_shift_ready(&target,lib){return None}
  Some(w)
 }else{
  source_ordinary_entry_for_order(a,&mut target,lib,name,clip,b,round,row.order)?
 };
 if entry.is_none()&&!a.anim.action.free()&&!source_other_advanced_interruptible(a,action){return None}
 c.native_selected_attack_entry=Some((action,entry));
 c.native_selected_ordinary_attack=Some(action);
 Some(action)
}
/// Final runtime admission for an already uniquely selected Sweep.
/// Competitor distances and Tap sequence eligibility belong exclusively
/// to the five-row selector; they are not additional Sweep predicates.
fn source_player_sweep(c:&Controls,a:&Actor,b:Option<&Actor>,round:Option<bool>,lib:&Library,joint_selected:bool,transition_verified:bool)->Option<Move>{
 if round!=Some(true)||(!a.anim.action.free()&&!transition_verified)||a.source_skeleton_compatible!=Some(true)||
    a.armor_id=="BODY_GATEKEEPER"||a.hp<=0.||a.status.stun!=0||
    a.motion.ragdoll.is_some()||physics::recovering(a)||a.reaction.is_some()||
    source_down_host_conflict(c,joint_selected){return None}
 let b=b?;
 if crate::boss191::titan(a)||crate::original_mod_namespace::titan_flag(a,b)||
    a.status.native_mod_namespace.exists(crate::original_mod_namespace::NO_MOVE_NAMESPACE,crate::original_mod_namespace::NO_MOVE_FLAG){return None}
 // Caller has already established the winning source row.
 let state=physics::source_live_local_animation(a)?;
 if state.uninterrupt||state.tags.contains(&"Physical")||
    (!transition_verified&&state.semi_uninterrupt&&(!state.tags.contains(&"1key")||!state.tags.contains(&"Down")||state.name=="Sweep")){return None}
 if !lib.db.clips.contains_key("sweep")||
    crate::original_regular_transition::spec("Sweep","sweep").is_none()||
    !crate::combat_timing::may_change_free_move(a,Move::Sweep){return None}
 Some(Move::Sweep)
}
/// Ordinary LowKick already has a port movement identity. Admit it only
/// after the five-row selector establishes it as the unique winner.
/// Keep the existing free-movement admission boundary until inherited
/// interruption rules and same-identity restarts have been recovered.
fn source_player_low_kick(c:&Controls,a:&Actor,lib:&Library,joint_selected:bool,transition_verified:bool)->Option<Move>{
 if (!a.anim.action.free()&&!transition_verified)||a.hp<=0.||a.status.stun!=0||
    a.motion.ragdoll.is_some()||physics::recovering(a)||a.reaction.is_some()||
    source_down_host_conflict(c,joint_selected){return None}
 // The old LowKick may resolve to an equipment-specific clip. Preserve
 // the explicit XML row for an armed player without changing legacy
 // no-opponent and AI entry paths. The original unarmed path is unchanged.
 let action=if a.weapon.armed(){Move::SourceLowKick}else{Move::LowKick};
 if (!transition_verified&&!source_unshifted_attack_entry_allowed(a,action))||
    !lib.db.clips.contains_key("low_kick")||
    crate::original_regular_transition::spec("LowKick","low_kick").is_none()||
    !crate::combat_timing::may_change_free_move(a,action){return None}
 Some(action)
}
/// TitanLowKick has its own original clip and equipment lock. No
/// fallback to LowKick, and no distance from the AI Tactics predicate.
fn source_player_titan_low_kick(c:&Controls,a:&Actor,lib:&Library,joint_selected:bool,transition_verified:bool)->Option<Move>{
 if (!a.anim.action.free()&&!transition_verified)||a.hp<=0.||a.status.stun!=0||
    a.motion.ragdoll.is_some()||physics::recovering(a)||a.reaction.is_some()||
    a.source_skeleton_compatible!=Some(true)||source_titan_giant_sword(a)!=Some(true)||
    source_down_host_conflict(c,joint_selected){return None}
 if !lib.db.clips.contains_key("titan_low_kick")||
    crate::original_regular_transition::spec("TitanLowKick","titan_low_kick").is_none()||
    !crate::combat_timing::may_change_free_move(a,Move::TitanLowKick){return None}
 Some(Move::TitanLowKick)
}
/// SuckerKick is admitted only after the five-row selector proves the
/// enemy membership and distance predicates, not from a coarse Fall enum.
/// As with LowKick and TitanLowKick, the live entry is limited to free
/// states pending the complete inherited interruption controller.
fn source_player_sucker_kick(c:&Controls,a:&Actor,b:&Actor,lib:&Library,joint_selected:bool,transition_verified:bool)->Option<Move>{
 if (!a.anim.action.free()&&!transition_verified)||a.hp<=0.||a.status.stun!=0||
    a.motion.ragdoll.is_some()||physics::recovering(a)||a.reaction.is_some()||
    a.source_skeleton_compatible!=Some(true)||a.armor_id=="BODY_GATEKEEPER"||
    source_enemy_fall_or_physical(b)!=Some(true)||
    source_down_host_conflict(c,joint_selected){return None}
 if !lib.db.clips.contains_key("sucker_kick")||
    crate::original_regular_transition::spec("SuckerKick","sucker_kick").is_none()||
    !crate::combat_timing::may_change_free_move(a,Move::SuckerKick){return None}
 Some(Move::SuckerKick)
}
/// The four ordinary Down rows share the recovered direct interval
/// predicate (DownKickCandidate::eligibility). A different movement
/// may enter the 1key/Down semi interval; the same movement may only
/// restart in an unlocked interval. This is not a general unlock:
/// the joint selector must already have admitted the exact row, and
/// a regular entry must be proven from its original declaration.
fn source_selected_down_regular_allowed(joint:bool,regular:bool,same:bool,locks:Option<(bool,bool,bool)>,one_key_down:bool)->bool{
 if !joint||!regular{return false}
 match locks{
  Some((false,semi,false))=>!semi||(!same&&one_key_down),
  _=>false,
 }
}
/// Transfer the exact admitted Down row into the animation handoff.
fn source_down_selected(c:&mut Controls,a:&Actor,b:Option<&Actor>,round:Option<bool>,lib:&Library,winner:crate::original_key_buffer::DownKickCandidate,joint_selected:bool)->Option<Move>{
 use crate::original_key_buffer::DownKickCandidate::*;
 if winner==DoubleSweep{return source_player_double_sweep_selected(c,a,lib,joint_selected&&round==Some(true)&&b.is_some())}
 let action=match winner{
  Sweep=>Move::Sweep,
  LowKick=>if a.weapon.armed(){Move::SourceLowKick}else{Move::LowKick},
  TitanLowKick=>Move::TitanLowKick,
  SuckerKick=>Move::SuckerKick,
  DoubleSweep=>return None,
 };
 let name=winner.source_name();
 let [row]=source_weapon_template_table().moves.get(name)?.as_slice()else{return None};
 let clip=row.attrs.as_ref()?.get("FileName")?.strip_suffix(".bytes")?;
 let mut target=a.clone();
 if action==a.anim.action{target.anim.set(Move::Idle);}
 target.anim.set(action);
 if target.clip()!=clip||physics::source_move(&target)!=Some(name){return None}
 let state=physics::source_live_local_animation(a);
 let same=action==a.anim.action||state.as_ref().is_some_and(|state|state.name==name);
 let locks=state.as_ref().map(|state|(state.uninterrupt,state.semi_uninterrupt,state.tags.contains(&"Physical")));
 let one_key_down=state.as_ref().is_some_and(|state|state.tags.contains(&"1key")&&state.tags.contains(&"Down"));
 // Only the joint selector can authorize a regular busy-state entry;
 // all equipment, distance, round and enemy predicates have already
 // been evaluated for this exact winner. Preserve explicit shifts.
 let regular_busy=(!a.anim.action.free()||same)&&source_selected_down_regular_allowed(
  joint_selected&&round==Some(true)&&b.is_some(),
  source_ordinary_regular_target(source_weapon_template_table(),name,clip),
  same,locks,one_key_down);
 let sweep_semi=winner==Sweep&&!same&&locks==Some((false,true,false))&&one_key_down;
 let entry=if regular_busy{
  // Use the ordinary original first frame as an explicit handoff.
  // This resets a repeated identity without inventing FrameShift.
  let w=crate::combat_timing::window(&target,lib)?;
  target.anim.begin_source(w);
  if !physics::weapon_shift_ready(&target,lib){return None}
  Some(w)
 }else if sweep_semi&&source_weapon_transition_entry_for_order(source_weapon_template_table(),a,name,clip,b,round,Some(lib),Some(row.order))==Some(None){
  None
 }else{
  source_ordinary_entry_for_order(a,&mut target,lib,name,clip,b,round,row.order)?
 };
 // A verified original clock entry may lift the host free-state
 // restriction; the specific equipment and enemy checks still run.
 let transition_verified=entry.is_some()&&round==Some(true)&&b.is_some();
 let admitted=match winner{
  Sweep=>source_player_sweep(c,a,b,round,lib,joint_selected,transition_verified),
  LowKick=>source_player_low_kick(c,a,lib,joint_selected,transition_verified),
  TitanLowKick=>source_player_titan_low_kick(c,a,lib,joint_selected,transition_verified),
  SuckerKick=>source_player_sucker_kick(c,a,b?,lib,joint_selected,transition_verified),
  DoubleSweep=>None,
 }?;
 if admitted!=action{return None}
 c.native_selected_attack_entry=Some((action,entry));
 c.native_selected_ordinary_attack=Some(action);
 Some(action)
}
/// The original TitanLowKick lock requires exact Weapon/SubType.
fn source_titan_giant_sword(a:&Actor)->Option<bool>{
 if !a.weapon.armed(){return Some(false)}
 if a.weapon_id.is_empty(){return None}
 let item=crate::equipment::item(&a.weapon_id)?;
 if item.subtype.is_empty(){return None}
 Some(item.subtype=="TitanGiantSword")
}
/// Preserve the original Or predicate's three-valued result. Only a
/// matching live source animation can establish membership; coarse
/// Move::Fall and ragdoll presence do not prove CurrentAnimation.
fn source_enemy_fall_or_physical(b:&Actor)->Option<bool>{
 // The verified PhysicalFall entry and its source-bound EveryFrame
 // landing states all declare the Physical template. An active but
 // unclassified ragdoll must not fall through to a stale clip sample.
 if let Some(r)=&b.motion.ragdoll{
  return match r.source_physical_move(){
   Some("PhysicalFall"|"PhysicalGroundHit"|"PhysicalLying")=>Some(true),
   _=>None,
  };
 }
 // Only membership is requested here, not the opponent's interval
 // locks. Read the actual consumed animation even on the separate
 // reaction clock path, without requiring a Regular cursor.
 match (physics::source_sampled_animation_membership(b,"Fall"),
        physics::source_sampled_animation_membership(b,"Physical")){
  (Some(true),_)|(_,Some(true))=>Some(true),
  (Some(false),Some(false))=>Some(false),
  _=>None,
 }
}
/// Evaluate the original down-kick competitors from an ordered batch
/// of homogeneous physical events before admitting migrated live moves.
/// The weapon lock is evaluated against the current active equipment,
/// not the broad Rust weapon enum or the player's saved inventory.
/// Enemy membership uses the exact sampled original row and flat source templates.
fn source_live_down_kick_selection(c:&Controls,a:&Actor,b:&Actor,round:Option<bool>,lib:&Library)
 ->crate::original_key_buffer::DownKickSelection{
 use crate::original_key_buffer::{AdvancedAttackContext,DownKickContext,DownKickSelection,source_down_kick_candidates,source_down_kick_selection};
 // The native main queue can supply several events in one fixed tick.
 // Keep all matched rows in event order (including repeated identities).
 // A mixed batch still needs the other movement families' candidate tables.
 let batch=&c.native_advanced_candidates;
 if batch.is_empty(){return DownKickSelection::Unresolved}
 let mut rows=Vec::new();
 for (event,known) in batch{
  if known.is_none(){return DownKickSelection::Unresolved}
  let matched=source_down_kick_candidates(event,a.facing as i32);
  if matched.is_empty(){
   return if batch.len()==1{DownKickSelection::None}else{DownKickSelection::Unresolved}
  }
  rows.extend(matched);
 }
 let Some(evaluated)=source_evaluate_down_rows(rows,a,b,round,lib)else{return DownKickSelection::Unresolved};
 source_down_kick_selection(&evaluated)
}
fn source_evaluate_down_rows(rows:Vec<crate::original_key_buffer::DownKickCandidate>,a:&Actor,b:&Actor,round:Option<bool>,lib:&Library)
 ->Option<Vec<(crate::original_key_buffer::DownKickCandidate,Option<bool>)>>{
 use crate::original_key_buffer::{AdvancedAttackContext,DownKickContext};
 let state=physics::source_live_local_animation(a)?;
 let owned:Vec<&str>=a.source_move_perks.iter().map(String::as_str).collect();
 let local=AdvancedAttackContext::from_verified_state(
  &owned,a.source_skeleton_compatible,a.armor_id=="BODY_GATEKEEPER",
  &state.tags,state.name,Some((state.semi_uninterrupt,state.uninterrupt)),round,
  crate::original_mod_namespace::titan_flag(a,b),
  a.status.native_mod_namespace.exists(crate::original_mod_namespace::NO_MOVE_NAMESPACE,crate::original_mod_namespace::NO_MOVE_FLAG)
 )?;
 let ep=physics::current_world(b,lib);
 let distance=|name:&str|->Option<f32>{
  let i=crate::original_transition_xml::standard_node(name)?;
  let d=(a.x-ep.get(i)?.x).abs();
  d.is_finite().then_some(d)
 };
 let enemy_nodes_x=["NPivot","NTop","NKnee_1","NKnee_2","NHeel_1","NHeel_2"].map(distance);
 let enemy_fall_or_physical=source_enemy_fall_or_physical(b);
 let context=DownKickContext{
  local,titan_giant_sword:source_titan_giant_sword(a),
  enemy_pivot_x:enemy_nodes_x[0],enemy_nodes_x,enemy_fall_or_physical
 };
 Some(rows.into_iter().map(|row|{
  let eligible=if source_name_excluded(source_weapon_template_table(),&a.source_registration_filter,row.source_name()){
   Some(false)
  }else{row.eligibility(&context)};
  (row,eligible)
 }).collect())
}
/// Mixed batches have an explicit Down-family projection and a regular
/// mapped projection. Armed aliases must agree on exact XML identity.
fn source_live_mixed_joint_maxima(c:&Controls,a:&Actor,b:&Actor,round:Option<bool>,lib:&Library)
 ->Option<Vec<((usize,SourceJointAttack),i32)>>{
 source_live_joint_maxima_with_down(c,a,b,round,lib,true)
}
fn source_live_joint_maxima_with_down(c:&Controls,a:&Actor,b:&Actor,round:Option<bool>,lib:&Library,mixed_only:bool)
 ->Option<Vec<((usize,SourceJointAttack),i32)>>{
 use crate::original_key_buffer::{source_down_kick_candidates,source_down_kick_bounds};
 if round!=Some(true)||c.grab||c.magic||c.ranged||c.super_attack||
  c.wall_tap.is_some()||(c.double&&c.native_punch_sequence.is_none()){return None}
 let facing=a.facing as i32;
 let is_down=|event:&crate::original_key_buffer::KeyEvent|!source_down_kick_candidates(event,facing).is_empty();
 if mixed_only&&(!c.native_advanced_candidates.iter().any(|(e,_)|is_down(e))||
  !c.native_advanced_candidates.iter().any(|(e,_)|!is_down(e))){return None}
 let [animated,side]=source_joint_attack_partitions_with_down_bounds(c,facing,|event|{
  let evaluated=source_evaluate_down_rows(source_down_kick_candidates(event,facing),a,b,round,lib)?;
  source_down_kick_bounds(&evaluated)
 })?;
 if !side.is_empty(){return None}
 Some(animated)
}
/// Ordinary skeleton horizontal gestures. Wall-specific variants and
/// full original template interruption predicates are separate stages.
fn source_dispatch_joint_winner(c:&mut Controls,a:&Actor,b:Option<&Actor>,round_is_fight:Option<bool>,lib:&Library,i:usize,winner:SourceJointAttack)->Move{
 use crate::original_key_buffer::DownKickCandidate::*;
 let action=match winner{
   SourceJointAttack::EarlySpecial(_)=>None,
   SourceJointAttack::Mapped(action,order)=>if a.weapon.armed()&&
    c.native_weapon_priority_candidates.get(i).is_some_and(|(event,_,_)|event.key==9){
    source_live_mapped_weapon_action_at(c,a,lib,i,action,order,b,round_is_fight)
   }else{source_live_ordinary_attack_at(c,a,lib,i,action,order,b,round_is_fight)},
   SourceJointAttack::Perk(perk)=>source_player_other_advanced(c,a,lib,Some((i,perk)),b,round_is_fight),
   SourceJointAttack::Down(down)=>source_down_selected(c,a,b,round_is_fight,lib,down,true),
   SourceJointAttack::Projectile(slot,name,order)=>{c.native_selected_projectile=source_projectile_selection(a,slot==0,name,order,lib);None},
  };

 // Existing one-tick authorization latch also carries exact equipped winners.
 if matches!(winner,SourceJointAttack::Mapped(_, _)){
  c.native_selected_ordinary_attack=action;
 }
 action.unwrap_or(Move::Idle)
}
/// Choose once from the already resolved, deduplicated animated maximum.
fn source_choose_resolved_attack(group:&[((usize,SourceJointAttack),i32)],
 range:Option<&mut dyn FnMut(i32,i32)->Option<i32>>)->Option<(usize,SourceJointAttack)>{
 if let Some(range)=range{
  return crate::original_key_buffer::native_dispatch_partition_maxima(group,&[],range,|_|None).flatten()
 }
 let [(winner,_)]=group else{return None};
 Some(*winner)
}
/// The current campaign / AI / Home control adapter has no FightPVP
/// session. Reject the four original PvP-only rows in that context,
/// even on their registered physical event codes. A future PvP caller
/// must supply its real event-time context, not derive it from a rival.
fn source_offline_side_maxima(c:&Controls)->Option<Vec<(crate::original_key_buffer::NativeSideMove,i32)>>{
 let context=crate::original_key_buffer::NativeSideContext{fight_pvp:Some(false),..Default::default()};
 crate::original_key_buffer::native_side_batch_maxima(c.native_physical_batch.iter()
  .map(|event|(&context,event.route.code,None)))
}
/// Shared typed dispatch for the live controller. Store the side
/// selection before passing the animated winner to its existing handoff.
fn source_choose_live_attack(c:&mut Controls,group:&[((usize,SourceJointAttack),i32)],
 side:&[(crate::original_key_buffer::NativeSideMove,i32)],
 range:Option<&mut dyn FnMut(i32,i32)->Option<i32>>)->Option<(usize,SourceJointAttack)>{
 if let Some(range)=range{
  return crate::original_key_buffer::native_dispatch_side_batch(group,side,range,&mut c.native_side_slot).flatten()
 }
 if !side.is_empty(){return None}
 let [(winner,_)]=group else{return None};
 Some(*winner)
}
/// Compare the exact selected pair against a resolved higher animated
/// maximum before either fighter is mutated. No extra RNG draw; the
/// later joint selector still owns the original physical batch.
fn source_physical_throw_preempted(c:&mut Controls,a:&Actor,b:&Actor,lib:&Library,kibo_edge:bool)->bool{
 if c.native_advanced_events.throw_direction(a.facing).is_none(){return false}
 let Some(pair)=crate::original_throw_controller::select(a,b,c.grab_direction,true,1)else{return false};
 source_special_preempted(c,a,b,lib,pair.attacker_name,kibo_edge)
}
fn source_special_has_higher_maximum(priority:i32,group:Option<&[((usize,SourceJointAttack),i32)]>)->bool{
 group.and_then(|rows|rows.first()).is_some_and(|(_,other)|*other>priority)
}
/// A tied special must be an exact registered animated XML row, not
/// just a matching legacy chord. Preserve first physical event order.
fn source_early_special_row(probe:&Controls,a:&Actor,b:&Actor,lib:&Library,name:&str,priority:i32)->Option<(usize,usize)>{
 let [row]=source_weapon_template_table().moves.get(name)?.as_slice()else{return None};
 let registry=probe.source_lock_registry.as_ref()?;
 for (index,event) in probe.native_physical_batch.iter().enumerate(){
  if event.route.code!=2||event.route.event_flag||event.edge.key!=9{continue}
  let rows=source_named_attack_templates(a,Some(b),Some(true),name,&event.edge,Some(lib))?;
  let p=rows.iter().find(|p|p.direct_order==row.order)?;
  if registry.admission(row.order)==Some(true)&&registry.event_membership(row.order,event.route.code as i32)==Some(true)&&
   p.merged_conditions==Some(true)&&p.merged_key_event==Some(true)&&p.no_animation==Some(false)&&
   p.priority==Some(priority)&&p.merged_blocks.is_some()&&p.unresolved_templates.is_empty(){
   return Some((index,row.order))
  }
 }
 None
}
fn source_choose_early_special_tie(mut group:Vec<((usize,SourceJointAttack),i32)>,special:(usize,usize),priority:i32,
 melee_events:&[usize],range:&mut dyn FnMut(i32,i32)->Option<i32>)->Option<((usize,SourceJointAttack),i32)>{
 let (event,order)=special;
 if group.iter().any(|((_,candidate),_)|source_joint_special_order(*candidate)==Some(order)){return None}
 group.push(((event,SourceJointAttack::EarlySpecial(order)),priority));
 group.sort_by_key(|((index,candidate),_)|{
  let physical=match candidate{
   SourceJointAttack::EarlySpecial(_)|SourceJointAttack::Projectile(_,_,_)=>Some(*index),
   _=>melee_events.get(*index).copied(),
  };
  (physical.unwrap_or(usize::MAX),source_joint_special_order(*candidate).unwrap_or(usize::MAX))
 });
 source_choose_resolved_attack(&group,Some(range)).map(|winner|(winner,priority))
}
fn source_merge_two_early_specials(mut group:Vec<((usize,SourceJointAttack),i32)>,
 specials:[((usize,usize),i32);2],melee_events:&[usize])->Option<Vec<((usize,SourceJointAttack),i32)>>{
 for ((event,order),priority) in specials{
  if group.iter().any(|((_,candidate),_)|source_joint_special_order(*candidate)==Some(order)){return None}
  group.push(((event,SourceJointAttack::EarlySpecial(order)),priority));
 }
 let maximum=group.iter().map(|(_,priority)|*priority).max()?;
 group.retain(|(_,priority)|*priority==maximum);
 group.sort_by_key(|((index,candidate),_)|{
  let physical=match candidate{
   SourceJointAttack::EarlySpecial(_)|SourceJointAttack::Projectile(_,_,_)=>Some(*index),
   _=>melee_events.get(*index).copied(),
  };
  (physical.unwrap_or(usize::MAX),source_joint_special_order(*candidate).unwrap_or(usize::MAX))
 });
 Some(group)
}
fn source_live_early_tie_rng_ready()->bool{
 #[cfg(not(test))]
 {crate::original_key_buffer::ensure_native_unity_rng()}
 #[cfg(test)]
 {crate::original_key_buffer::native_unity_rng_state().is_some()}
}
fn source_special_preempted(c:&mut Controls,a:&Actor,b:&Actor,lib:&Library,name:&str,kibo_edge:bool)->bool{
 if !c.native_physical_commands_allowed(){return false}
 if c.native_special_tie_blocked{return true}
 // A previous selection may authorize only the identical early row.
 if let Some(((_,winner),_))=c.native_special_tie_choice{
  return !matches!(winner,SourceJointAttack::EarlySpecial(order) if source_weapon_template_table().moves.get(name).is_some_and(|rows|rows.iter().any(|row|row.order==order)))
 }
 let Some((_,priority))=source_named_move_priority(name)else{return false};
 // Snapshot only the queued physical events, not held host shortcuts.
 // Reuse registration cache; never drain or rewrite the real key queue.
 let mut probe=Controls::default();
 probe.native_advanced_events=c.native_advanced_events.clone();
 probe.source_lock_registry=c.source_lock_registry.take();
 refresh_player_advanced_candidates(&mut probe,a,Some(b),Some(true),Some(lib));
 let pending=(c.magic,c.ranged);
 let mut group=source_live_joint_maxima_with_down(&probe,a,b,Some(true),lib,false);
 if pending.0||pending.1{
  let magic=pending.0.then(||source_projectile_priority_ceiling(&probe,a,b,lib,0)).flatten();
  let ranged=pending.1.then(||source_projectile_priority_ceiling(&probe,a,b,lib,1)).flatten();
  let base=group.or_else(||probe.native_weapon_priority_candidates.is_empty().then(Vec::new));
  let melee_events:Vec<_>=probe.native_physical_batch.iter().enumerate()
   .filter(|(_,e)|e.route.code==2&&!e.route.event_flag&&matches!(e.edge.key,9|10)).map(|(i,_)|i).collect();
  group=base.and_then(|rows|source_joint_projectile_maxima(rows,[magic.as_ref(),ranged.as_ref()],pending,&melee_events));
 }
 // A physical projectile conflict without a proven maximum cannot
 // authorize an early throw/Kibo before the common selector sees it.
 if group.is_none()&&source_unresolved_projectile_conflict(&probe,pending){
  c.native_special_tie_blocked=true;
  c.source_lock_registry=probe.source_lock_registry.take();
  return true
 }
 // A fresh admitted Kibo chord can compete with the exact throw row.
 // Resolve both before either animation or cooldown is changed.
 if name!="KiboAbilityStartPlayer"&&kibo_edge&&c.punch&&c.up&&source_kibo_ready(a,b){
  if let (Some((_,kp)),Some(base))=(source_named_move_priority("KiboAbilityStartPlayer"),group.as_ref()){
   if let (Some(pair),Some(kibo))=(source_early_special_row(&probe,a,b,lib,name,priority),source_early_special_row(&probe,a,b,lib,"KiboAbilityStartPlayer",kp)){
    let events:Vec<_>=probe.native_physical_batch.iter().enumerate()
     .filter(|(_,e)|e.route.code==2&&!e.route.event_flag&&matches!(e.edge.key,9|10)).map(|(i,_)|i).collect();
    if let Some(maxima)=source_merge_two_early_specials(base.clone(),[(pair,priority),(kibo,kp)],&events){
     let mut range=crate::original_key_buffer::native_unity_integer_range;
     let chosen=if maxima.len()==1{source_choose_resolved_attack(&maxima,None)}else if source_live_early_tie_rng_ready(){source_choose_resolved_attack(&maxima,Some(&mut range))}else{None};
     if let Some(winner)=chosen{
      c.native_special_tie_choice=Some((winner,maxima[0].1));
      c.source_lock_registry=probe.source_lock_registry.take();
      return winner.1!=SourceJointAttack::EarlySpecial(pair.1)
     }
     // The complete maximum was known but its tie could not be drawn.
     // Neither early special nor a later melee retry owns this tick.
     c.native_special_tie_blocked=true;
     c.source_lock_registry=probe.source_lock_registry.take();
     return true
    }
   }
  }
 }
 let higher=source_special_has_higher_maximum(priority,group.as_deref());
 // Do not guess the ordering of unresolved simultaneous early special routes.
 let multiple_early=c.punch&&c.up&&probe.native_physical_batch.iter().any(|event|
  event.route.code==2&&!event.route.event_flag&&crate::original_key_buffer::source_throw_key_gate(&event.edge,a.facing as i32));
 if !higher&&!multiple_early&&group.as_ref().and_then(|rows|rows.first()).is_some_and(|(_,p)|*p==priority){
  if let Some(special)=source_early_special_row(&probe,a,b,lib,name,priority){
   if source_live_early_tie_rng_ready(){
    let melee_events:Vec<_>=probe.native_physical_batch.iter().enumerate()
     .filter(|(_,e)|e.route.code==2&&!e.route.event_flag&&matches!(e.edge.key,9|10)).map(|(i,_)|i).collect();
    let mut range=crate::original_key_buffer::native_unity_integer_range;
    c.native_special_tie_choice=source_choose_early_special_tie(group.unwrap(),special,priority,&melee_events,&mut range);
   }
   // An exact admitted tie cannot be resolved by host dispatcher order.
   if c.native_special_tie_choice.is_none(){c.native_special_tie_blocked=true;}
  }
 }
 c.source_lock_registry=probe.source_lock_registry.take();
 higher||c.native_special_tie_blocked||c.native_special_tie_choice.is_some_and(|((_,winner),_)|!matches!(winner,SourceJointAttack::EarlySpecial(_)))
}
/// The early compatibility chord and late boss-magic path share ability
/// admission. Do not spend cooldown or claim the input for a stale wait ID.
fn source_kibo_ready(a:&Actor,b:&Actor)->bool{
 !a.dummy&&a.hp>0.&&a.cooldown==0&&a.status.stun==0&&
 a.motion.ragdoll.is_none()&&!physics::recovering(a)&&a.anim.action.free()&&
 a.enchants.iter().any(|p|p.id=="PERK_ABILITY_KIBO_THOUSANDS_CUT"&&crate::special::ready_boss(p,a,b))
}
fn source_try_kibo(a:&mut Actor,b:&Actor)->bool{
 if !source_kibo_ready(a,b){return false}
 let Some(p)=a.enchants.iter().find(|p|p.id=="PERK_ABILITY_KIBO_THOUSANDS_CUT"&&crate::special::ready_boss(p,a,b))else{return false};
 let (id,wait)=(p.id.clone(),crate::boss::cooldown(p));
 a.status.extra.boss_wait.insert(id,wait);
 a.cooldown=60;
 crate::boss191::start_kibo(a);
 true
}
/// Index every authored projectile-key declaration by exact row identity.
/// Inherited Conditions are included. A missing merge is a possible
/// contender in both lists, not evidence that the row uses neither key.
fn source_projectile_candidate_index(table:&WeaponTemplateTable)->[Vec<(&str,usize)>;2]{
 fn mentions(node:&WeaponXmlNode,button:&str)->bool{
  (node.tag=="Key"&&node.attrs.get("Type").is_some_and(|v|v==button))||
   node.children.iter().any(|child|mentions(child,button))
 }
 let mut out:[Vec<(&str,usize)>;2]=[vec![],vec![]];
 for (name,rows) in &table.moves{
  for row in rows{
   let blocks=weapon_merged_blocks(table,row);
   for (slot,button) in ["Magic","Ranged"].into_iter().enumerate(){
    if blocks.as_ref().is_none_or(|b|b.conditions.iter().any(|n|mentions(n,button))){
     out[slot].push((name.as_str(),row.order));
    }
   }
  }
 }
 for rows in &mut out{rows.sort_by_key(|(_,order)|*order);}
 out
}
fn source_projectile_candidate_orders()->&'static [Vec<(&'static str,usize)>;2]{
 static INDEX:std::sync::OnceLock<[Vec<(&'static str,usize)>;2]>=std::sync::OnceLock::new();
 INDEX.get_or_init(||source_projectile_candidate_index(source_weapon_template_table()))
}
/// None = missing evidence, Some(None) = all rows definitively rejected,
/// Some(Some(p)) = ceiling, including unresolved animated contenders.
/// An unresolved side-effect partition is never discarded by comparison
/// with an animated melee move.
#[derive(Clone,Debug,Default)]
struct SourceProjectileBounds{
 ceiling:Option<i32>,
 admitted:Vec<(&'static str,usize,i32)>,
 unresolved:Option<i32>,
 first_event:std::collections::BTreeMap<usize,usize>,
}
fn source_projectile_priority_ceiling(c:&Controls,a:&Actor,b:&Actor,lib:&Library,slot:usize)->Option<SourceProjectileBounds>{
 let key=[12,11].get(slot).copied()?;
 let orders=source_projectile_candidate_orders().get(slot)?;
 if orders.is_empty(){return None}
 let registry=c.source_lock_registry.as_ref()?;
 let mut found=false;
 let mut bounds=SourceProjectileBounds::default();
 for (event_index,event) in c.native_physical_batch.iter().enumerate().filter(|(_,e)|e.route.code==2&&!e.route.event_flag&&e.edge.key==key){
  found=true;
  let mut by_name=std::collections::BTreeMap::new();
  for &(name,order) in orders{
   let probes=by_name.entry(name).or_insert_with(||source_named_attack_templates(a,Some(b),Some(true),name,&event.edge,Some(lib)));
   let probe=probes.as_mut()?.iter_mut().find(|p|p.direct_order==order)?;
   probe.merged_locks=registry.probe(order);
   probe.registration_admission=registry.admission(order);
   probe.registration_event_membership=registry.event_membership(order,event.route.code as i32);
   if source_mapped_probe_rejected(probe){continue}
   if probe.no_animation!=Some(false){return None}
   let priority=probe.priority?;
   bounds.ceiling=Some(bounds.ceiling.map_or(priority,|old|old.max(priority)));
   if probe.registration_admission==Some(true)&&probe.registration_event_membership==Some(true)&&
      probe.merged_conditions==Some(true)&&probe.merged_key_event==Some(true)&&
      probe.merged_blocks.is_some()&&probe.unresolved_templates.is_empty(){
    if !bounds.admitted.iter().any(|(_,id,_)|*id==order){bounds.admitted.push((name,order,priority));bounds.first_event.insert(order,event_index);}
   }else{bounds.unresolved=Some(bounds.unresolved.map_or(priority,|old|old.max(priority)));}
  }
 }
 if found{Some(bounds)}else{None}
}
/// An unresolved simultaneous physical projectile/melee batch must not
/// be replayed by the early throw/Kibo or late legacy projectile route.
/// Keep isolated projectile requests and nonphysical compatibility intact.
fn source_unresolved_projectile_conflict(c:&Controls,pending:(bool,bool))->bool{
 if !pending.0&&!pending.1{return false}
 let pressed=|key|c.native_physical_batch.iter().any(|e|
  e.route.code==2&&!e.route.event_flag&&e.edge.key==key);
 let projectile=(pending.0&&pressed(12))||(pending.1&&pressed(11));
 projectile&&(pressed(9)||pressed(10)||(pending.0&&pending.1))
}
/// The original combined group owns the tick only after a successful
/// merge. A failed merge is not permission to promote a melee-only
/// maximum over an unresolved simultaneous physical projectile.
fn source_unmerged_projectile_blocks(c:&Controls,pending:(bool,bool),combined:bool)->bool{
 !combined&&source_unresolved_projectile_conflict(c,pending)
}
/// Preserve compatibility on unknown/tied/higher rows. Only an exact
/// admitted joint melee winner can eliminate a lower projectile ceiling.
fn source_projectile_request_survives(ceiling:Option<Option<i32>>,melee:Option<i32>)->bool{
 match ceiling{
  None=>true,
  Some(None)=>false,
  Some(Some(priority))=>melee.is_none_or(|m|m<=priority),
 }
}
/// Exact row identity survives from XML selection to the production
/// shot controller. Only ordinary supported cast/ranged clips are mapped.
/// Directional boss abilities still require their own explicit bridge.
#[derive(Clone,Debug)]
pub(crate) struct SourceProjectileSelection{
 magic:bool,name:&'static str,order:usize,clip:String,item:String,boss:Option<String>,
}
fn source_projectile_target(a:&Actor,magic:bool)->Option<(String,String)>{
 let mut target=a.clone();
 if magic{
  let id=crate::enchant::cast_magic_id(a);
  let spec=crate::enchant::magic(id)?;
  target.status.extra.cast_subtype=spec.subtype.clone();
  target.anim.set(Move::Cast);
  Some((id.to_owned(),target.clip().to_owned()))
 }else{
  if a.ranged_id.is_empty(){return None}
  target.anim.set(Move::Ranged);
  Some((a.ranged_id.clone(),target.clip().to_owned()))
 }
}
/// Use only the exact existing controller name, never a similar name,
/// guessed directional alias, or the first available boss effect.
/// Assistant variants are bound to their exact production controller.
fn source_boss_projectile_target(a:&Actor,id:&str,name:&str)->Option<String>{
 let (source,style)=crate::special::boss_spec(id)?;
 // The production controller dispatches a flight variant before the
 // base cast. Match that actual entry, never the default name first.
 let source=crate::boss::flight_variant(a,id).unwrap_or(source);
 if matches!(id,"PERK_ASSISTANTS"|"PERK_ASSISTANT_TITAN"){
  crate::boss191::assistant_variant(id,name)?;
 }else if source!=name||style=="summon"{return None}
 let cast=crate::magic_casts::cast(name)?;
 Some(cast.clip.to_owned())
}
pub(crate) fn source_selected_boss_id(row:&SourceProjectileSelection)->Option<&str>{row.boss.as_deref()}
pub(crate) fn source_selected_boss_move(row:&SourceProjectileSelection)->&'static str{row.name}
fn source_projectile_selection(a:&Actor,magic:bool,name:&'static str,order:usize,lib:&Library)->Option<SourceProjectileSelection>{
 let table=source_weapon_template_table();
 let row=table.moves.get(name)?.iter().find(|row|row.order==order)?;
 let templates=weapon_native_template_order(table,row)?;
 if templates.iter().any(|t|t.name=="BossAbility"){
  let mut matches=a.enchants.iter().filter(|p|p.kind==crate::enchant::Kind::BossAbility)
   .filter_map(|p|source_boss_projectile_target(a,&p.id,name).map(|clip|(&p.id,clip)));
  let (id,clip)=matches.next()?;
  if matches.any(|(other,_)|other!=id)||!lib.db.clips.contains_key(clip.as_str()){return None}
  return Some(SourceProjectileSelection{magic,name,order,clip,item:id.clone(),boss:Some(id.clone())})
 }
 let family=if magic{"MagicPlayer"}else{"RangedPlayer"};
 if !templates.iter().any(|t|t.name==family){return None}
 let (attrs,_,_)=weapon_merged_attributes(table,row)?;
 let filename=attrs.get("FileName")?;
 let clip=std::path::Path::new(filename).file_stem()?.to_str()?;
 let (item,actual)=source_projectile_target(a,magic)?;
 if !actual.eq_ignore_ascii_case(clip)||!lib.db.clips.contains_key(actual.as_str()){return None}
 Some(SourceProjectileSelection{magic,name,order,clip:actual,item,boss:None})
}
/// Resource availability is checked by special::tick after its passive
/// cooldown/charge advance. Never fall through to a different move.
pub(crate) fn source_projectile_selection_matches(row:&SourceProjectileSelection,a:&Actor,normal:bool,ranged:bool,ability:Option<&str>)->bool{
 if !source_weapon_template_table().moves.get(row.name).is_some_and(|rows|rows.iter().any(|r|r.order==row.order)){return false}
 if let Some(id)=source_selected_boss_id(row){
  return !normal&&!ranged&&ability==Some(id)&&row.item==id&&
   source_boss_projectile_target(a,id,row.name).is_some_and(|clip|clip==row.clip)
 }
 if ability.is_some()||(normal,ranged)!=(row.magic,!row.magic){return false}
 source_projectile_target(a,row.magic).is_some_and(|(item,clip)|item==row.item&&clip==row.clip)
}
/// Select only a unique fully admitted maximum. Unknown/tied or absent
/// physical evidence keeps the compatibility route; never promote an
/// unresolved row or invent a source RNG draw after melee arbitration.
fn source_unique_projectile_winner(bounds:[Option<&SourceProjectileBounds>;2],pending:(bool,bool))->Option<(usize,&'static str,usize)>{
 let mut winner=None;
 let mut max=None;
 let mut unknown:Option<i32>=None;
 let mut tied=false;
 for (slot,active) in [pending.0,pending.1].into_iter().enumerate(){
  if !active{continue}
  let b=bounds[slot]?;
  if let Some(p)=b.unresolved{unknown=Some(unknown.map_or(p,|old|old.max(p)));}
  for &(name,order,p) in &b.admitted{
   if max.is_none_or(|old|p>old){max=Some(p);winner=Some((slot,name,order));tied=false;}
   else if max==Some(p)&&winner.is_some_and(|(_,_,id)|id!=order){tied=true;}
  }
 }
 let max=max?;
 if tied||unknown.is_some_and(|p|p>=max){None}else{winner}
}
/// Merge both families before the single native random draw. Unknown
/// projectile maxima and unsupported side partitions cannot be guessed.
/// The caller keeps the existing compatibility path for an incomplete
/// batch; the resolved group never retries a lower candidate.
fn source_joint_projectile_maxima(
 mut group:Vec<((usize,SourceJointAttack),i32)>,
 bounds:[Option<&SourceProjectileBounds>;2],pending:(bool,bool),
 melee_events:&[usize],
)->Option<Vec<((usize,SourceJointAttack),i32)>>{
 let mut unknown:Option<i32>=None;
 let mut projectile_events=std::collections::BTreeMap::new();
 for (slot,active) in [pending.0,pending.1].into_iter().enumerate(){
  if !active{continue}
  let b=bounds[slot]?;
  if let Some(p)=b.unresolved{unknown=Some(unknown.map_or(p,|old|old.max(p)));}
  for &(name,order,p) in &b.admitted{
   let candidate=SourceJointAttack::Projectile(slot,name,order);
   if group.iter().any(|((_,old),_)|source_joint_same_identity(*old,candidate)){continue}
   let index=*b.first_event.get(&order)?;
   projectile_events.insert(order,index);
   group.push(((index,candidate),p));
  }
 }
 if let Some(max)=group.iter().map(|(_,p)|*p).max(){
  if unknown.is_some_and(|p|p>=max){return None}
  group.retain(|(_,p)|*p==max);
 }else if unknown.is_some(){return None}
 // The captured main queue is chronological. Use the authored row
 // order within the same event, not Magic-before-Ranged host order.
 group.sort_by_key(|((index,candidate),_)|{
  let physical=match candidate{
   SourceJointAttack::Projectile(_,_,order)=>projectile_events.get(order).copied(),
   _=>melee_events.get(*index).copied(),
  };
  (physical.unwrap_or(usize::MAX),source_joint_special_order(*candidate).unwrap_or(usize::MAX))
 });
 Some(group)
}
/// Projectile requests are admitted by the later special::tick, not by
/// this melee selector. Preserve existing melee-before-projectile ordering
/// while preventing pending (including rejected) requests from disabling
/// native melee priority and physical ownership.
fn player_control_with_pending_projectiles(c:&mut Controls,a:&Actor,b:&Actor,round:Option<bool>,lib:&Library)->Move{
 let mut pending=source_take_projectile_requests(c);
 if !c.native_physical_commands_allowed(){
  source_consume_special_attack_batch(c,false);
  return Move::Idle
 }
 let mut range=crate::original_key_buffer::native_unity_integer_range;
 let live=round==Some(true);
 #[cfg(not(test))]
 let bound=live&&crate::original_key_buffer::ensure_native_unity_rng();
 #[cfg(test)]
 let bound=live&&crate::original_key_buffer::native_unity_rng_state().is_some();
 let action=player_control_action_with_projectiles(c,a,Some(b),round,lib,if bound{Some(&mut range)}else{None},&mut pending);
 // Incomplete source groups keep compatibility, but a resolved group
 // has already consumed or authorized exactly one projectile request.
 if c.native_selected_projectile.is_none()&&round==Some(true)&&c.native_physical_commands_allowed(){
  let melee=c.native_selected_attack_priority;
  pending=(pending.0&&source_projectile_request_survives(source_projectile_priority_ceiling(c,a,b,lib,0).as_ref().map(|b|b.ceiling),melee),
           pending.1&&source_projectile_request_survives(source_projectile_priority_ceiling(c,a,b,lib,1).as_ref().map(|b|b.ceiling),melee));
 }
 source_restore_projectile_requests(c,pending);
 action
}
/// No lower-priority or unresolved compatibility request can survive
/// a consumed maximum. Authorize only the selected mapped projectile.
fn source_selected_projectile_requests(combined:bool,winner:SourceJointAttack,mapped:bool)->(bool,bool){
 if combined&&mapped{
  if let SourceJointAttack::Projectile(slot,_,_)=winner{return (slot==0,slot==1)}
 }
 (false,false)
}
fn source_take_projectile_requests(c:&mut Controls)->(bool,bool){
 (std::mem::take(&mut c.magic),std::mem::take(&mut c.ranged))
}
fn source_restore_projectile_requests(c:&mut Controls,(magic,ranged):(bool,bool)){
 c.magic|=magic;c.ranged|=ranged;
}
/// Single gameplay entry for bag, training rival and campaign fights.
 /// The native selector is preferred. For an isolated ordinary physical
 /// press only, a free fighter may use the same host binding as practice
 /// when the incomplete native selector does not produce an animation.
 /// This is a port compatibility policy, not recovered native priority.
fn player_control_gameplay(c:&mut Controls,a:&Actor,b:Option<&Actor>,lib:&Library)->Move{
 let special=c.grab||c.magic||c.ranged||c.super_attack||c.native_special_tie_blocked||
  c.native_special_tie_choice.is_some()||(c.double&&c.native_punch_sequence.is_none())||
  c.native_advanced_events.projectile_requests(a.facing)!=(false,false);
 let saved_followup=c.native_roll_followup.clone();
 let action=if let Some(enemy)=b{
  player_control_with_pending_projectiles(c,a,enemy,Some(true),lib)
 }else{
  player_control_action(c,a,None,Some(true),lib)
 };
 // A legacy desired attack is not proof of admission: animate()
 // rejects nonfree moves unless it receives an explicit entry.
 // On an unlocked dash tail OR the completed movement's first idle
 // handoff, carry the resolved first-frame window directly into the
 // animator. Do not initialize a separate recovery pose before attack.
 let mut action=action;
 let dash_tail=source_dash_attack_ready(a);
 let completed_handoff=(physics::discrete_idle_handoff(a)||physics::horizontal_dash_handoff(a))&&!source_movement_state_blocked(a);
 let post_dash_step=physics::post_dash_step(a)&&!source_movement_state_blocked(a);
 if (dash_tail||completed_handoff||post_dash_step)&&!special&&c.native_physical_commands_allowed()&&
  c.native_selected_attack_entry.is_none()&&c.native_selected_ordinary_attack.is_none()&&
  c.native_selected_projectile.is_none()&&!c.native_special_tie_blocked&&
  c.native_special_tie_choice.is_none(){
  if let Some((desired,window))=source_dash_host_attack_entry(c,a,lib){
   // During the free handoff, do not replace a different attack or a
   // special action already chosen by the original selector.
   if dash_tail||matches!(action,Move::Idle|Move::Forward|Move::Back)||
      action.attack()&&resolve_shared_physical_attack(a,action)==desired{
    action=desired;
    c.native_selected_ordinary_attack=Some(desired);
    c.native_selected_attack_entry=Some((desired,Some(window)));
    c.native_selected_attack_priority=None;
   }
  }
 }
 let admitted=action.attack()&&(a.anim.action.free()||
  c.native_selected_attack_entry.is_some()||source_other_advanced_interruptible(a,action));
 if admitted{c.native_deferred_double=None;/* movement press is acknowledged only by the actual animator below */}
 else if source_horizontal_followup(a.anim.action)&&!source_movement_state_blocked(a)&&!special&&c.native_physical_commands_allowed()&&c.native_selected_projectile.is_none()&&!c.native_special_tie_blocked{
  // A real press rejected on an unlocked pose is not consumed: retry
  // on the next eligible fixed tick instead of waiting for AnimationEnd.
  c.retry_unadmitted_dash_attack();
 }
 else if a.anim.action.attack()&&!a.anim.action.free()&&!special&&
  !source_movement_state_blocked(a)&&c.native_physical_commands_allowed()&&c.native_selected_projectile.is_none(){
  c.remember_deferred_double(a.facing as i32);
 }
 // A held horizontal direction must not win over an isolated fresh
 // strike merely because the previous movement ended into a step.
 let movement_competes=a.anim.action.free()&&matches!(action,Move::Forward|Move::Back)&&
  c.native_physical_batch.iter().any(|e|e.route.code==2&&!e.route.event_flag&&matches!(e.edge.key,9|10));
 if (action!=Move::Idle&&!movement_competes)||special||c.native_selected_ordinary_attack.is_some()||
  c.native_selected_projectile.is_some()||!c.native_physical_commands_allowed()||
  c.native_directional_attack_wait.is_some()||c.native_upward_wait.is_some(){return action}
 let Some(desired)=shared_practice_attack_binding(c,a,lib)else{
  // Preserve a previously buffered real press if admission failed on
  // the completed handoff, with a decreasing bounded retry budget.
  // Never replay a different button, a special request or an old hold.
  if physics::movement_followup_ready(a)&&!source_movement_state_blocked(a)&&
     (physics::horizontal_dash_handoff(a)||saved_followup.as_ref().is_some_and(|(_,left)|*left<=3)){
   if let Some((edge,left))=saved_followup{
    let same=c.native_physical_batch.iter().filter(|e|e.route.code==2&&!e.route.event_flag&&matches!(e.edge.key,9..=12)).all(|e|e.edge.key==edge.key);
    let retry=physics::configured_movement_attack_retry_ticks();
    if left>1&&retry>0&&same&&c.native_roll_followup.is_none(){c.native_roll_followup=Some((edge,(left-1).min(retry)));}
   }
  }
  return action
 };
 c.native_deferred_double=None;
 // Do not fabricate an XML-selected cursor. Use the existing animation
 // controller's checked free-action entry, just as the training fallback.
 c.native_selected_attack_entry=None;
 c.native_selected_attack_priority=None;
 c.native_owned_attack_holds[usize::from(matches!(c.native_physical_batch.iter().find(|e|e.route.code==2&&!e.route.event_flag&&matches!(e.edge.key,9|10)).map(|e|e.edge.key),Some(10)))]=true;
 desired
}
/// A selection result is not an animation-entry acknowledgement. Preserve
/// the last real movement press through a rejected handoff and release it
/// only when the actual animation controller has started an attack.
/// This does not bypass native hard locks or synthesize new key history.
fn animate_player_with_movement_ack(c:&mut Controls,a:&mut Actor,desired:Move,lib:&Library,enemy_reaction:Option<&'static str>,ordinary_selected:bool,entry:Option<(Move,Option<crate::combat_timing::Window>)>){
 let before=a.anim.action;let before_tick=a.anim.tick;
 // Restart a real queued movement directly from the permitted dash tail.
 // No rendered Idle pose, no synthetic gesture, and no skipped hard lock.
 if !ordinary_selected&&source_rapid_movement(desired)&&!before.free()&&queued_movement_allowed(a,desired,lib){
  physics::finish_source_direction(a);
  physics::reset_rapid_movement_entry(a);
  a.anim.set(Move::Idle);
 }
 // Native selection may produce an explicit weapon entry before the
 // host visual tail. Keep the real press queued instead of cutting the dash.
 let too_early=before.horizontal_dash_name().is_some()&&desired.attack()&&!source_dash_attack_ready(a);
 if too_early{
  animate_with_transition_context(a,Move::Idle,lib,enemy_reaction,false,None);
 }else{
  animate_with_transition_context(a,desired,lib,enemy_reaction,ordinary_selected,entry);
 }
 acknowledge_movement_attack(c,a,before,before_tick);
}
fn acknowledge_movement_attack(c:&mut Controls,a:&Actor,before:Move,before_tick:u32){
 if a.anim.action.attack()&&(a.anim.action!=before||a.anim.tick<before_tick){
  c.acknowledge_movement_followup();
 }else if source_movement_state_blocked(a)||c.native_selected_projectile.is_some(){
  c.acknowledge_movement_followup();
 }else{
  c.retry_unadmitted_dash_attack();
 }
}
fn shared_practice_attack_binding(c:&Controls,a:&Actor,lib:&Library)->Option<Move>{
 shared_physical_attack_binding(c,a,lib,false)
}
/// A checked host bridge, not an asserted native XML winner. The full
/// selector runs first. Accept the unlocked dash tail or the actual
/// completed movement handoff, not arbitrary idle or a stale pose.
fn source_dash_host_attack_entry(c:&Controls,a:&Actor,lib:&Library)->Option<(Move,crate::combat_timing::Window)>{
 let dash=source_dash_attack_ready(a);
 if !dash&&!physics::discrete_idle_handoff(a)&&!physics::horizontal_dash_handoff(a)&&!physics::post_dash_step(a){return None}
 let desired=shared_physical_attack_binding(c,a,lib,dash)?;
 let resolved=resolve_shared_physical_attack(a,desired);
 let mut target=a.clone();target.anim.set(resolved);
 if !resolved.attack()||physics::source_move(&target).is_none()||physics::attacks(&target).is_empty(){return None}
 let w=crate::combat_timing::window(&target,lib)?;
 target.anim.begin_source(w);
 Some((resolved,w))
}
fn resolve_shared_physical_attack(a:&Actor,desired:Move)->Move{
 if desired.ordinary_kick_name().is_some()||matches!(desired,Move::SourceLowKick|Move::DoubleSweep|Move::DoubleJumpKick){desired}else{crate::equipment::resolve(a,desired)}
}
fn shared_physical_attack_binding(c:&Controls,a:&Actor,lib:&Library,dash:bool)->Option<Move>{
 use crate::original_key_buffer::{AdvancedAttack,KeyEventKind,source_advanced_attack_candidates,source_punch_sequence,PunchSequence};
 if !(a.anim.action.free()||dash&&source_dash_attack_ready(a))||source_movement_state_blocked(a)||
  !matches!(a.facing,1.0|-1.0){return None}
 // Never override a current native animation lock, physical state,
 // simultaneous special or unresolved multi-button conflict.
 let post_dash_step=physics::post_dash_step(a);
 // User tuning: a real melee press can replace an ordinary walking
 // stride immediately, not just a stride after a dash. Never override
 // a Physical state or the separately configured active dash window.
 let walking=matches!(a.anim.action,Move::Forward|Move::Back);
 if physics::source_live_local_animation(a).is_some_and(|s|s.tags.contains(&"Physical")||
   (!walking&&!post_dash_step&&(s.uninterrupt||(s.semi_uninterrupt&&!(dash&&physics::horizontal_dash_melee_finish_window(a)))))){return None}
 let mut presses=c.native_physical_batch.iter().filter(|e|e.route.code==2&&!e.route.event_flag&&matches!(e.edge.key,9..=12));
 let mut event=&presses.next()?.edge;
 if event.kind!=KeyEventKind::Pressed||!matches!(event.key,9|10){return None}
 // The native selector has already seen the full chronological batch.
 // A horizontal dash can finish in the same Android update in which
 // the stick is released and the same attack button is tapped again.
 // Rejecting both real presses because their direction snapshots differ
 // loses the attack completely. Keep the latest real snapshot, never
 // merge directions or synthesize another key press. Only neutral /
 // horizontal changes in this exact movement handoff are admitted.
 let horizontal_handoff=dash||physics::horizontal_dash_handoff(a)||post_dash_step;
 let horizontal_or_neutral=|e:&crate::original_key_buffer::KeyEvent|{
  let mut dirs=e.snapshot.held.iter().filter(|k|matches!(**k,1..=8));
  dirs.next().is_none_or(|k|matches!(*k,3|7))&&dirs.next().is_none()
 };
 for press in presses{
  let next=&press.edge;
  let same_direction=event.snapshot.held.iter().filter(|k|matches!(**k,1..=8)).eq(next.snapshot.held.iter().filter(|k|matches!(**k,1..=8)));
  let recognized_double=same_direction&&next.snapshot.has_double_recent(next.key);
  if !(dash||physics::movement_followup_ready(a)||recognized_double)||next.kind!=KeyEventKind::Pressed||next.key!=event.key||
   !(same_direction||horizontal_handoff&&horizontal_or_neutral(event)&&horizontal_or_neutral(next)){return None}
  event=next;
 }
 let facing=a.facing as i32;
 let advanced=source_advanced_attack_candidates(event,facing);
 let desired=match advanced.as_slice(){
  [AdvancedAttack::DoubleJumpKick] if a.source_move_perks.iter().any(|id|id=="PERK_DOUBLE_JUMP_KICK")=>Move::DoubleJumpKick,
  [AdvancedAttack::DoubleSweep] if a.source_move_perks.iter().any(|id|id=="PERK_DOUBLE_SWEEP")=>Move::DoubleSweep,
  []=>match source_punch_sequence(event,facing){
   Some(PunchSequence::Double)=>Move::Double,
   Some(PunchSequence::ForwardSuper)=>Move::Super,
   None=>crate::input::source_directional_move(event,facing).or_else(||crate::input::host_short_attack(event,facing))?,
  },
  _=>return None,
 };
 let desired=if desired==Move::LowKick&&a.weapon.armed(){Move::SourceLowKick}else{desired};
 let resolved=resolve_shared_physical_attack(a,desired);
 if !post_dash_step&&!crate::combat_timing::may_change_free_move(a,resolved){return None}
 let mut target=a.clone();target.anim.set(resolved);
 if !lib.db.clips.contains_key(target.clip()){return None}
 // Preserve the actor's explicit registration exclusions. Unknown
 // native registration alone is not a reason to drop a simple host tap.
 if physics::source_move(&target).is_some_and(|name|source_name_excluded(source_weapon_template_table(),&a.source_registration_filter,name)){return None}
 Some(desired)
}
#[cfg(test)]mod shared_gameplay_controls_tests{
 use super::*;
 use crate::original_key_buffer::NativeKeyHistory;
 #[test]fn shared_practice_fallback_requires_real_tap_and_free_fighter(){
  use crate::assets::ClipDb;
  let mut db:ClipDb=serde_json::from_str(include_str!("../assets/fight/clips.json")).unwrap();
  crate::equipment::add_clips(&mut db);crate::ragdoll::add_clips(&mut db);
  let lib=Library{db,pages:vec![],bg:Handle::default(),front:Handle::default()};
  for facing in [1.,-1.]{
   let mut a=Actor::new(0.,facing,crate::inventory::Weapon::Fists);
   let mut c=Controls::default();let mut h=NativeKeyHistory::default();
   c.native_advanced_events.push(h.press_event(10).unwrap());
   c.native_physical_batch=c.native_advanced_events.take_main();
   assert_eq!(shared_practice_attack_binding(&c,&a,&lib),Some(Move::HighKick));
   a.status.stun=1;assert!(shared_practice_attack_binding(&c,&a,&lib).is_none());
   a.status.stun=0;a.anim.set(Move::Hit);assert!(shared_practice_attack_binding(&c,&a,&lib).is_none());
   a.anim.set(Move::Idle);c.native_physical_batch.clear();c.kick=true;
   assert!(shared_practice_attack_binding(&c,&a,&lib).is_none(),"held button is not a new press");
  }
 }
}
fn player_control_action(c:&mut Controls,a:&Actor,b:Option<&Actor>,round_is_fight:Option<bool>,lib:&Library)->Move{
 let mut range=crate::original_key_buffer::native_unity_integer_range;
 // Initialize once on the real combat path, not in isolated host tests.
 let live=b.is_some()&&round_is_fight==Some(true);
 #[cfg(not(test))]
 let bound=live&&crate::original_key_buffer::ensure_native_unity_rng();
 #[cfg(test)]
 let bound=live&&crate::original_key_buffer::native_unity_rng_state().is_some();
 player_control_action_with_rng(c,a,b,round_is_fight,lib,if bound{Some(&mut range)}else{None})
}
/// The exact live selection path accepts an RNG service. Host tests use
/// isolated snapshots, not the global engine state shared by other tests.
fn player_control_action_with_rng(c:&mut Controls,a:&Actor,b:Option<&Actor>,round_is_fight:Option<bool>,lib:&Library,
 range:Option<&mut dyn FnMut(i32,i32)->Option<i32>>)->Move{
 let mut pending=(false,false);
 player_control_action_with_projectiles(c,a,b,round_is_fight,lib,range,&mut pending)
}
fn player_control_action_with_projectiles(c:&mut Controls,a:&Actor,b:Option<&Actor>,round_is_fight:Option<bool>,lib:&Library,
 range:Option<&mut dyn FnMut(i32,i32)->Option<i32>>,pending:&mut (bool,bool))->Move{
 c.native_selected_ordinary_attack=None;
 c.native_selected_attack_entry=None;
 c.native_selected_attack_priority=None;
 c.native_selected_projectile=None;
 // Normal combat reaches this point after the VS/intro/result gates.
 // Home's native RoundStage mapping remains unverified (None).
 // Gate new player commands before either native candidates or the old
 // held-button fallback. Existing animation/physics continue separately.
 if !c.native_physical_commands_allowed(){
  *pending=(false,false);
  source_consume_special_attack_batch(c,false);
  return Move::Idle
 }
 // The early arbiter already tried to resolve an exact tie. Consume
 // the original queue, including releases, without another RNG draw.
 if c.native_special_tie_blocked{
  *pending=(false,false);
  source_consume_special_attack_batch(c,b.is_some()&&round_is_fight==Some(true));
  return Move::Idle
 }
 // Do not retain a dash across combat input, a facing change or a hard lock.
 if pending.0||pending.1||c.punch||c.kick||c.grab||c.magic||c.ranged||c.double||c.super_attack||c.native_advanced_events.has_combat_press()||
  source_movement_state_blocked(a)||(!a.anim.action.free()&&!source_rapid_movement(a.anim.action))||c.native_dash_retry.is_some_and(|(_,facing,_)|facing!=a.facing){
  c.native_dash_retry=None;
 }
 let cancel_double=pending.0||pending.1||c.grab||c.magic||c.ranged||c.super_attack||
  (c.punch&&c.kick)||source_movement_state_blocked(a)||c.native_advanced_events.has_combat_press();
 let dash_active=source_horizontal_followup(a.anim.action);
 let dash_early=source_dash_attack_ready(a);
 // Real taps during a horizontal dash and its completed handoff use
 // the same per-direction single/double window as ordinary combat.
 // The dash window still controls animation admission, not tap counting.
 let horizontal_combo=dash_active||physics::horizontal_dash_handoff(a)||physics::post_dash_step(a);
 // Itu's ordinary slash can be fully Uninterrupt. Do not flush a
 // real first punch after a roll/flip/jump before its configured
 // double-tap recognition window has expired. Zero wait remains zero.
 let immediate=movement_handoff_immediate(c,a,horizontal_combo);
 c.dispatch_live_melee_combo(a.facing as i32,immediate);
 // A pending first press owns the melee intent. A stale movement retry
 // must not start a single animation while the combo window is open.
 if c.native_directional_attack_wait.is_some(){
  c.native_roll_followup=None;c.native_dash_attack_probe=false;
 }
 let followup_ready=physics::movement_followup_ready(a)&&!source_movement_state_blocked(a);
 c.retain_movement_followup(dash_active||matches!(a.anim.action,Move::Jump|Move::Duck|Move::Roll|Move::BackRoll|Move::FrontFlip|Move::BackFlip),
  followup_ready,dash_early,source_movement_state_blocked(a)||pending.0||pending.1,a.facing as i32);
 let double_ready=a.anim.action.free()&&!physics::source_live_local_animation(a)
  .is_some_and(|s|s.uninterrupt||s.semi_uninterrupt||s.tags.contains(&"Physical"));
 c.resume_deferred_double(double_ready,cancel_double,a.facing as i32);
 // Only the opponent-free Home adapter can infer a fight context from
 // a vertical double. An actual opponent requires the caller's verified round.
 let round_is_fight=if b.is_none()&&c.native_vertical_double_ready.is_some()&&round_is_fight.is_none(){Some(true)}else{round_is_fight};
 let settling_upper=c.settle_upper_touch();
 c.resolve_fixed_tick_stick_gesture(a.facing,a.armor_id=="BODY_GATEKEEPER");
 // Preserve each event's candidate set separately, including unresolved
 // context, instead of selecting among incomplete competing move families.
 refresh_player_advanced_candidates(c,a,b,round_is_fight,Some(lib));
 if source_plain_down_tap(c){c.wall_tap=None;c.native_dash_retry=None;}
 // The buffered double replaces its deferred single, but cannot veto
 // a different uniquely admitted native down-kick row. In particular,
 // the second tap still matches Sweep when DoubleSweep is not owned,
 // and a higher-priority SuckerKick can win against a falling opponent.
 // Preserve the full joint arbiter (including mixed presses and RNG).
 let vertical_double=c.native_vertical_double_ready.take();
 let native_down_wins=vertical_double==Some(5)&&b.is_some_and(|enemy|{
  use crate::original_key_buffer::{DownKickCandidate,DownKickSelection};
  matches!(source_live_down_kick_selection(c,a,enemy,round_is_fight,lib),
   DownKickSelection::Unique(DownKickCandidate::Sweep|DownKickCandidate::LowKick|DownKickCandidate::TitanLowKick|DownKickCandidate::SuckerKick))
 });
 if let Some(direction)=vertical_double.filter(|_|!native_down_wins){
  use crate::original_key_buffer::AdvancedAttack;
  let winner=if direction==1{AdvancedAttack::DoubleJumpKick}else{AdvancedAttack::DoubleSweep};
  if !pending.0&&!pending.1&&!c.punch&&!c.grab&&!c.magic&&!c.ranged&&!c.super_attack{
   if let Some(i)=c.native_advanced_candidates.iter().position(|(_,rows)|rows.as_ref().is_some_and(|rows|rows.contains(&winner))){
    let action=if direction==1{source_player_other_advanced(c,a,lib,Some((i,winner)),b,round_is_fight)}else{source_player_double_sweep_selected(c,a,lib,true)};
    if let Some(action)=action{return action}
   }
   return Move::Idle
  }
 }
 if c.native_directional_attack_wait.is_some()&&!pending.0&&!pending.1&&!c.native_physical_batch.iter().any(|e|e.route.code==2&&!e.route.event_flag&&matches!(e.edge.key,9..=12)){return Move::Idle}
 let live=b.is_some()&&round_is_fight==Some(true);
 // Resolve and consume the physical batch once, including rejected
 // or lower-priority contenders. Never run the ownership pass twice.
 let mut group=b.and_then(|enemy|source_live_joint_maxima_with_down(c,a,enemy,round_is_fight,lib,false));
 let mut combined=false;
 if live&&(pending.0||pending.1)&&!c.grab&&!c.super_attack&&c.wall_tap.is_none()&&
   (!c.double||c.native_punch_sequence.is_some()){
  if let Some(enemy)=b{
   let magic=pending.0.then(||source_projectile_priority_ceiling(c,a,enemy,lib,0)).flatten();
   let ranged=pending.1.then(||source_projectile_priority_ceiling(c,a,enemy,lib,1)).flatten();
   let base=group.clone().or_else(||c.native_weapon_priority_candidates.is_empty().then(Vec::new));
   let melee_events:Vec<_>=c.native_physical_batch.iter().enumerate()
    .filter(|(_,e)|e.route.code==2&&!e.route.event_flag&&matches!(e.edge.key,9|10)).map(|(i,_)|i).collect();
   if let Some(merged)=base.and_then(|rows|source_joint_projectile_maxima(rows,[magic.as_ref(),ranged.as_ref()],*pending,&melee_events)){
    group=Some(merged);combined=true;
    // Even a rejected/tied-without-RNG result owns this batch.
    *pending=(false,false);
   }
  }
 }
 let forced=c.native_special_tie_choice.take();
 // Even a resolved melee-only group is not a resolved joint group
 // when the projectile merge failed. The early special arbiter uses
 // the same conflict guard; do not silently promote the melee maximum.
 let projectile_conflict=source_unmerged_projectile_blocks(c,*pending,combined);
 let mixed_conflict=live&&(projectile_conflict||(group.is_none()&&(forced.is_some()||source_mixed_attack_conflict(c)||source_repeated_attack_conflict(c,a.facing as i32)||source_side_partition_conflict(c))));
 // An unresolved mixed press or independent side partition is consumed
 // without inventing an animated winner or replaying held host input.
 source_update_owned_attack_holds(c,a,live,group.is_some()||mixed_conflict);
 if mixed_conflict{
  // No proven winner: do not hand the same conflicting batch to the
  // later magic/ranged compatibility controller as a second selector.
  *pending=(false,false);
  return Move::Idle
 }
 if let Some(group)=group{
  // A resolved melee group must not pass an unmerged projectile request
  // to a second independent dispatcher. Only an explicitly selected row
  // may restore a projectile below.
  *pending=(false,false);
  // A resolved group owns its result even when empty, tied without RNG,
  // or rejected by final runtime admission. Never retry a lower family.
  let chosen=if let Some(row)=forced{
   // If admission changed after the early draw, do not roll again or
   // execute a different action. Consume the original selection.
   if !group.contains(&row){*pending=(false,false);return Move::Idle}
   Some(row.0)
  }else{
   let Some(side)=source_offline_side_maxima(c)else{return Move::Idle};
   source_choose_live_attack(c,&group,&side,range)
  };
  let Some((i,winner))=chosen else{return Move::Idle};
  let action=source_dispatch_joint_winner(c,a,b,round_is_fight,lib,i,winner);
  *pending=source_selected_projectile_requests(combined,winner,c.native_selected_projectile.is_some());
  if action!=Move::Idle{c.native_selected_attack_priority=group.first().map(|(_,priority)|*priority);}
  return action;
 }
 // Preserve the existing isolated no-opponent probe used by the
 // ordinary-entry tests; live combat has an actual opponent and must
 // evaluate all five contenders before admitting the migrated moves.
 use crate::original_key_buffer::{DownKickCandidate,DownKickSelection};
 let down_winner=b.map(|b|source_live_down_kick_selection(c,a,b,round_is_fight,lib));
 if down_winner.is_none()||down_winner==Some(DownKickSelection::Unique(DownKickCandidate::DoubleSweep)){
  if let Some(action)=source_player_double_sweep(c,a,lib){return action}
 }
 if let Some(DownKickSelection::Unique(down))=down_winner{
  if down!=DownKickCandidate::DoubleSweep{
   if let Some(action)=source_down_selected(c,a,b,round_is_fight,lib,down,false){return action}
  }
 }
 // Unbound global state or unresolved dispatch cannot choose a tie
 // through the old family order or held-button projection.
 if live&&source_joint_owns_batch(c,a.facing as i32)&&
  source_joint_attack_maxima(c,a.facing as i32).is_some_and(|v|v.len()>1){return Move::Idle}
 if let Some(action)=source_player_other_advanced(c,a,lib,None,b,round_is_fight){return action}
 let desired=c.action(a.facing);
 // A live straight-down kick belongs to the five-row native selector.
 // Do not turn a rejected, unresolved or not-yet-migrated winner into
 // legacy LowKick, or replay a held kick without a new physical event.
 // Keep the unverified Home round and isolated probes unchanged.
 let native_down_event=c.native_advanced_candidates.iter().any(|(event,_)|
  !crate::original_key_buffer::source_down_kick_candidates(event,a.facing as i32).is_empty());
 if b.is_some()&&round_is_fight==Some(true)&&desired==Move::LowKick&&
    !c.punch&&!c.double&&!c.super_attack&&!c.grab&&!c.magic&&!c.ranged&&
    (native_down_event||(c.down&&!c.up&&!c.left&&!c.right)){
  return Move::Idle
 }
 if let Some(action)=source_live_ordinary_attack(c,a,lib,b,round_is_fight){
  c.native_selected_ordinary_attack=Some(action);return action
 }
 if let Some(action)=source_live_mapped_weapon_action(c,a,desired,lib,b,round_is_fight){
  if action!=Move::Idle{c.native_selected_ordinary_attack=Some(action);}
  return action
 }
 if live&&(source_joint_owns_batch(c,a.facing as i32)||
  source_ordinary_owns_legacy_fallback(c,a)||source_armed_owns_legacy_fallback(c,a,desired)||
  source_owned_legacy_attack(c,desired)){return Move::Idle}
 if live&&source_rejected_legacy_projection(c,desired){return Move::Idle}
 let tap=c.wall_tap.take();
 if !c.punch&&!c.kick&&!c.double&&!c.super_attack&&!c.grab&&!c.magic&&!c.ranged{
  if let Some((sector,double))=tap{
   if let Some(gesture)=relative_wall_gesture(sector,double,a.facing){
    if let Some(action)=source_wall_action(a,lib,gesture){c.native_dash_retry=None;return action}
   }
  }
 }
 // No-opponent compatibility must not substitute a weapon-specific low kick.
 if !live&&desired==Move::LowKick&&a.weapon.armed()&&(native_down_event||(c.down&&!c.up&&!c.left&&!c.right)){
  return Move::SourceLowKick
 }
 // Plain Down is a one-shot authored Duck, not the held Block alias.
 if !c.punch&&!c.kick&&!c.double&&!c.super_attack&&!c.grab&&!c.magic&&!c.ranged&&
    !c.native_physical_batch.iter().any(|e|e.route.code==2&&!e.route.event_flag&&matches!(e.edge.key,9..=12))&&
    c.roll_tap==Some(Move::Duck)&&a.anim.action.free()&&!source_movement_state_blocked(a)&&
    lib.db.clips.contains_key(Move::Duck.clip(a.weapon))&&crate::combat_timing::may_change_free_move(a,Move::Duck){
  return Move::Duck
 }
 // An upper diagonal is a discrete flip, not a continuous vertical
 // jump. Same-batch combat input wins; no artificial settling delay.
 if desired==Move::Duck{return Move::Idle}
 if settling_upper&&matches!(desired,Move::Jump|Move::Forward|Move::Back){return Move::Idle}
 if desired==Move::Jump&&((c.joystick_touch.is_some()||c.stick_history.is_pressed(1))&&c.roll_tap!=Some(Move::Jump)){
  return Move::Idle
 }
 // Keep the latest recognized horizontal double Tap or backward roll/flip
 // during active movement. No synthetic press or altered Tap recognition.
 // Admit at the safe dash tail or first free tick without an Idle pause.
 let fresh=source_rapid_movement(desired);
 if !fresh&&!matches!(desired,Move::Idle|Move::Forward|Move::Back){
  c.native_dash_retry=None;return desired
 }
 let request=if fresh{
  Some((desired,a.facing,120u8))
 }else{c.native_dash_retry.take()};
 if let Some((dash,facing,left))=request{
  c.native_dash_retry=None;
  if facing==a.facing&&!source_movement_state_blocked(a){
   if queued_movement_allowed(a,dash,lib){return dash}
   if source_rapid_movement(a.anim.action)&&left>1{
    c.native_dash_retry=Some((dash,facing,left-1));
   }
  }
 }
 if !fresh{return desired}
 // Rejected double gesture must not disable ordinary held movement.
 let pending=c.roll_tap.take();let fallback=c.action(a.facing);c.roll_tap=pending;
 fallback
}
/// Physical joystick directions are evaluated relative to the facing on
/// the simulation tick, not to the render-time side of the screen.
fn relative_wall_gesture(sector:crate::original_stick::Sector,double:bool,facing:f32)
 ->Option<crate::original_wall_moves::Gesture>{
 use crate::original_stick::Sector::*;
 use crate::original_wall_moves::Gesture::*;
 if !matches!(facing,1.0|-1.0){return None}
 let key=crate::original_key_buffer::snapshot_direction(sector as u8,facing<0.);
 if key==UpLeft as u8{Some(UpBackTap)}
 else if key==Left as u8&&double{Some(BackBackTap)}
 else{None}
}
fn unique_wall_move(distance:f32,gatekeeper:bool,pvp:bool,gesture:crate::original_wall_moves::Gesture)->Option<Move>{
 let rows=crate::original_wall_moves::candidates(distance,gatekeeper,pvp,gesture);
 // Use the signed native Priority field rather than a separate Rust
 // max/filter policy. Missing conversion is unresolved, not priority 0.
 let ranked:Vec<_>=rows.into_iter().map(|r|Some((r,i32::try_from(r.priority).ok()?))).collect::<Option<Vec<_>>>()?;
 let maxima=physical_animated_maxima(ranked);
 // Retain every equal-priority wall row, including shared endpoints.
 // Do not invent the final player tie choice.
 let [(row,_)]=maxima.as_slice()else{return None};
 Move::WALL_MOVES.into_iter().find(|m|m.wall_name()==Some(row.name.as_str()))
}
/// Active Home simulation is a host training round for these two commands.
/// Keep the existing unknown native Home context for every other batch.
fn source_vertical_home_round(c:&Controls,a:&Actor)->Option<bool>{
 if !c.native_physical_commands_allowed()||!matches!(a.facing,1.0|-1.0){return None}
 c.native_advanced_events.vertical_double_kick(a.facing as i32).then_some(true)
}
/// Latest accepted directional press wins, never a held-sector repeat.
fn source_plain_down_tap(c:&Controls)->bool{
 c.native_physical_batch.iter().rev().find(|e|e.route.code==2&&!e.route.event_flag&&matches!(e.edge.key,1..=8)).is_some_and(|e|e.edge.key==5)
}
/// Use the same authored modifier namespace as the Move XML evaluator.
/// The selector runs before animate(). Retire completed discrete movement
/// before examining input, not one tick after rejecting that input.
fn finish_discrete_movement_before_input(a:&mut Actor,lib:&Library){
 if source_movement_state_blocked(a){return}
 // The first Itu spin has a mandatory AnimationEnd branch. Leave it
 // to the existing reaction-dependent dispatcher, never skip cooldown.
 let itu_spin=a.weapon_id=="WPN_ITU_IPRAXHIM_MADE"&&a.anim.action==Move::Spin;
 let ready=physics::discrete_movement_end_ready(a)||
  (!itu_spin&&physics::ordinary_attack_end_ready(a));
 if !ready{return}
 if physics::discrete_movement_end_ready(a){physics::mark_discrete_followup(a);}
 else{physics::mark_completed_attack_handoff(a);}
 physics::finish_source_direction(a);
 a.anim.set(Move::Idle);
 if let Some(w)=crate::combat_timing::window(a,lib){a.anim.begin_source(w);}
}
fn movement_handoff_immediate(c:&Controls,a:&Actor,horizontal_combo:bool)->bool{
 // At this point refresh_player_advanced_candidates has not drained
 // the current input queue. native_physical_batch is the preceding
 // selection, so consulting it can miss the first tap or reuse a stale one.
 let itu_punch=a.weapon_id=="WPN_ITU_IPRAXHIM_MADE"&&a.weapon.armed()&&c.native_melee_combo_input&&
  c.native_advanced_events.has_punch_press();
 !horizontal_combo&&physics::discrete_idle_handoff(a)&&c.native_directional_attack_wait.is_none()&&!itu_punch
}
fn source_horizontal_followup(action:Move)->bool{
 action.horizontal_dash_name().is_some()||matches!(action,Move::WallDashForward50|Move::WallDashForward100)
}
/// Read the consumed original pose, not wall-clock animation time.
/// A real selected strike can enter only after the original local locks.
fn source_dash_attack_ready(a:&Actor)->bool{
 source_horizontal_followup(a.anim.action)&&!source_movement_state_blocked(a)&&
 (a.anim.action.horizontal_dash_name().is_none()||physics::horizontal_dash_melee_finish_window(a))&&
 physics::source_live_local_animation(a).is_some_and(|s|!s.uninterrupt&&!s.tags.contains(&"Physical")&&
  (!s.semi_uninterrupt||a.anim.action.horizontal_dash_name().is_some()&&physics::horizontal_dash_melee_finish_window(a)))
}
fn source_movement_state_blocked(a:&Actor)->bool{
 use crate::original_mod_namespace as mods;
 a.hp<=0.||a.status.stun!=0||a.motion.ragdoll.is_some()||
 physics::recovering(a)||crate::boss191::titan(a)||a.reaction.is_some()||
 a.status.native_mod_namespace.exists(mods::NO_MOVE_NAMESPACE,mods::NO_MOVE_FLAG)
}
fn source_wall_action(a:&Actor,lib:&Library,gesture:crate::original_wall_moves::Gesture)->Option<Move>{
 // Existing offline free movements plus an explicitly unlocked wall
 // action. Other action/template interruptions remain unverified.
 if !(a.anim.action.free()||physics::wall_key_ready(a))||source_movement_state_blocked(a){
  return None
 }
 let index=crate::original_transition_xml::standard_node("NHeel_1")?;
 let pose=physics::current_world(a,lib);
 let (left,right)=physics::native_pair_alignment_bounds(a);
 let distance=backward_wall_distance(pose.get(index)?.x,left,right,a.facing)?;
 let action=unique_wall_move(distance,a.armor_id=="BODY_GATEKEEPER",false,gesture)?;
 // Same-identity restart needs a separate native clock reset path.
 if action==a.anim.action||!crate::combat_timing::may_change_free_move(a,action){return None}
 // Do not admit a source movement until its real clip is available.
 let rule=action.wall_rule()?;
 if !lib.db.clips.contains_key(rule.clip.as_str()){return None}
 Some(action)
}
fn source_rapid_movement(action:Move)->bool{
 action.horizontal_dash_name().is_some()||matches!(action,Move::BackRoll|Move::BackFlip)
}
fn source_rapid_movement_entry_ready(a:&Actor,desired:Move)->bool{
 if source_movement_state_blocked(a){return false}
 if a.anim.action.free(){return true}
 physics::horizontal_dash_repeat_finish_window(a,desired)&&physics::source_live_local_animation(a)
  .is_some_and(|s|!s.uninterrupt&&!s.tags.contains(&"Physical")&&(!s.semi_uninterrupt||desired.horizontal_dash_name().is_some()||physics::horizontal_dash_early_melee_tail(a)))
}
fn queued_movement_allowed(a:&Actor,desired:Move,lib:&Library)->bool{
 if desired.horizontal_dash_name().is_some(){return horizontal_dash_allowed(a,desired,lib)}
 if !matches!(desired,Move::BackRoll|Move::BackFlip)||!source_rapid_movement_entry_ready(a,desired)||!matches!(a.facing,1.0|-1.0){return false}
 if desired==Move::BackFlip&&a.armor_id=="BODY_GATEKEEPER"{return false}
 let mut target=a.clone();target.anim.set(desired);
 lib.db.clips.contains_key(target.clip())
}
fn horizontal_dash_allowed(a:&Actor,desired:Move,lib:&Library)->bool{
 // Keep exact clip and wall distance gates; remove host recovery wait.
 horizontal_dash_eligible(a,desired,lib)
}
fn horizontal_dash_eligible(a:&Actor,desired:Move,lib:&Library)->bool{
 if !source_rapid_movement_entry_ready(a,desired)||
  !matches!(a.facing,1.0|-1.0){return false}
 // A native gesture must never start a missing or substituted clip.
 let mut target=a.clone();target.anim.set(desired);
 if desired.horizontal_dash_name().is_none()||!lib.db.clips.contains_key(target.clip()){return false}
 if desired==Move::DoubleStepForward{return true}
 if (desired==Move::DashBackwards)!=(a.armor_id=="BODY_GATEKEEPER"){return false}
 let Some(index)=crate::original_transition_xml::standard_node("NHeel_2")else{return false};
 let pose=physics::current_world(a,lib);
 let Some(heel)=pose.get(index)else{return false};
 let (left,right)=physics::native_pair_alignment_bounds(a);
 backward_wall_distance(heel.x,left,right,a.facing).is_some_and(|distance|distance>=51.)
}
fn backward_wall_distance(heel:f32,left:f32,right:f32,facing:f32)->Option<f32>{
 if !heel.is_finite()||!left.is_finite()||!right.is_finite()||left>right{return None}
 match facing{1.0=>Some((heel-left).abs()),-1.0=>Some((right-heel).abs()),_=>None}
}
#[cfg(test)]mod source_horizontal_dash_tests{
 use super::*;
 #[test]fn itu_first_real_punch_after_discrete_handoff_keeps_configured_combo_window(){
  use crate::assets::ClipDb;
  let mut db:ClipDb=serde_json::from_str(include_str!("../assets/fight/clips.json")).unwrap();
  crate::equipment::add_clips(&mut db);crate::ragdoll::add_clips(&mut db);
  let lib=Library{db,pages:vec![],bg:Handle::default(),front:Handle::default()};
  for facing in [1.,-1.]{
   let mut a=Actor::new(0.,facing,Weapon::Other);
   a.weapon_id="WPN_ITU_IPRAXHIM_MADE".into();
   a.anim.set(Move::Roll);
   physics::advance(&mut a,true,&lib);physics::capture(&mut a,&lib);
   physics::mark_discrete_followup(&mut a);
   a.anim.set(Move::Idle);
   assert!(physics::discrete_idle_handoff(&a));
   let mut c=Controls::default();
   crate::input::test_raw_horizontal_tap(&mut c,facing>0.,Some(9),facing);
   assert!(c.native_melee_combo_input);
   assert!(c.native_physical_batch.is_empty(),"selection has not consumed this tick");
   assert!(c.native_advanced_events.has_punch_press());
   let immediate=movement_handoff_immediate(&c,&a,false);
   assert!(!immediate);
   let (wait,_)=physics::configured_melee_ticks(9,0,facing as i32);
   c.dispatch_live_melee_combo(facing as i32,immediate);
   if wait>1{
    assert!(c.native_directional_attack_wait.is_some());
    assert!(!c.native_advanced_events.has_combat_press());
    c.native_physical_batch=c.native_advanced_events.take_main();
    crate::input::test_raw_horizontal_tap(&mut c,facing>0.,Some(9),facing);
    let immediate=movement_handoff_immediate(&c,&a,false);
    c.dispatch_live_melee_combo(facing as i32,immediate);
    assert!(c.native_directional_attack_wait.is_none());
    assert!(c.native_advanced_events.has_punch_press());
    assert!(c.native_advanced_events.pending().iter().any(|e|
     e.edge.key==9&&e.edge.kind==crate::original_key_buffer::KeyEventKind::Pressed&&
     e.edge.snapshot.has_double_recent(9)));
   }
   // A previous selected punch must not make an unrelated real kick
   // use the Itu-specific first-punch accommodation.
   let mut c=Controls::default();
   crate::input::test_raw_horizontal_tap(&mut c,facing>0.,Some(9),facing);
   c.native_physical_batch=c.native_advanced_events.take_main();
   crate::input::test_raw_horizontal_tap(&mut c,facing>0.,Some(10),facing);
   assert!(c.native_melee_combo_input);
   assert!(!c.native_advanced_events.has_punch_press());
   assert!(movement_handoff_immediate(&c,&a,false));
  }
 }
 #[test]fn completed_attack_idle_context_requires_committed_retirement(){
  let mut a=Actor::new(0.,1.,Weapon::Fists);
  // Mere Idle identity must not grant a retirement marker.
  physics::mark_completed_attack_handoff(&mut a);
  assert!(!physics::ordinary_attack_end_ready(&a));
  assert!(physics::source_live_local_animation(&a).is_none());
 }
 #[test]fn completed_ordinary_attack_accepts_next_press_without_host_wait(){
  use crate::assets::ClipDb;
  let mut db:ClipDb=serde_json::from_str(include_str!("../assets/fight/clips.json")).unwrap();
  crate::equipment::add_clips(&mut db);crate::ragdoll::add_clips(&mut db);
  let lib=Library{db,pages:vec![],bg:Handle::default(),front:Handle::default()};
  for facing in [1.,-1.]{
   for (weapon,attack) in [(Weapon::Fists,Move::Punch),(Weapon::Fists,Move::HighKick),
    (Weapon::Fists,Move::Kick),(Weapon::Katana,Move::Punch)]{
    let mut a=Actor::new(0.,facing,weapon);
    physics::advance(&mut a,true,&lib);physics::capture(&mut a,&lib);
    a.anim.set(attack);
    if let Some(w)=crate::combat_timing::window(&a,&lib){a.anim.begin_source(w);}
    finish_discrete_movement_before_input(&mut a,&lib);
    assert_eq!(a.anim.action,attack,"unsampled attack may not end early");
    for _ in 0..600{
     if physics::ordinary_attack_end_ready(&a)||a.anim.action==Move::Idle{break}
     animate(&mut a,Move::Idle,&lib);
     physics::advance(&mut a,true,&lib);physics::capture(&mut a,&lib);
    }
    assert!(physics::ordinary_attack_end_ready(&a)||a.anim.action==Move::Idle,"attack must finish: {attack:?}");
    let final_pose=physics::current_world(&a,&lib);
    finish_discrete_movement_before_input(&mut a,&lib);
    assert_eq!(a.anim.action,Move::Idle);
    assert_eq!(physics::current_world(&a,&lib),final_pose);
    assert!(physics::movement_followup_ready(&a));
    for key in [9,10]{
     let mut c=Controls::default();c.joystick_touch=Some(7);
     let mut h=crate::original_key_buffer::NativeKeyHistory::default();
     h.press_event(3);
     c.native_advanced_events.push(h.press_event(key).unwrap());
     let desired=player_control_gameplay(&mut c,&a,None,&lib);
     assert!(c.native_directional_attack_wait.is_none(),"no host attack wait");
     assert!(desired.attack(),"first follow-up must select an attack: {attack:?}, {key}, {facing}");
    }
   }
  }
 }
 #[test]fn horizontal_dash_early_melee_window_preserves_hard_locks_and_pose(){
  use crate::assets::ClipDb;
  let mut db:ClipDb=serde_json::from_str(include_str!("../assets/fight/clips.json")).unwrap();
  crate::equipment::add_clips(&mut db);crate::ragdoll::add_clips(&mut db);
  let lib=Library{db,pages:vec![],bg:Handle::default(),front:Handle::default()};
  for facing in [1.,-1.]{
   for dash in [Move::DoubleStepForward,Move::BackHandflip,Move::DashBackwards]{
    let mut a=Actor::new(0.,facing,Weapon::Fists);
    for _ in 0..3{animate(&mut a,Move::Idle,&lib);physics::prepare_event_step(&mut a,&lib);physics::advance(&mut a,true,&lib);physics::capture(&mut a,&lib);}
    a.anim.set(dash);if let Some(w)=crate::combat_timing::window(&a,&lib){a.anim.begin_source(w);}
    assert!(!physics::horizontal_dash_early_melee_tail(&a),"unsampled entry is not tail");
    let mut first_ready=None;let mut completed=None;let mut relaxed=0;
    for tick in 0..180{
     if physics::discrete_movement_end_ready(&a)||a.anim.action.free(){completed=Some(tick);break}
     if source_dash_attack_ready(&a)&&first_ready.is_none(){first_ready=Some(tick);}
     if physics::horizontal_dash_early_melee_tail(&a){
      let state=physics::source_live_local_animation(&a).unwrap();
      assert!(!state.uninterrupt&&!state.tags.contains(&"Physical"));
      let mut blocked=a.clone();blocked.status.stun=1;
      assert!(!source_dash_attack_ready(&blocked));
      if state.semi_uninterrupt&&physics::horizontal_dash_melee_finish_window(&a){relaxed+=1;assert!(source_dash_attack_ready(&a));}
     }
     // No input: the original motion and its duration remain untouched.
     animate(&mut a,Move::Idle,&lib);physics::prepare_event_step(&mut a,&lib);physics::advance(&mut a,true,&lib);physics::capture(&mut a,&lib);
    }
    assert!(completed.is_some(),"dash completion");
    if let Some(first)=first_ready{assert!(completed.unwrap()-first<=physics::configured_dash_attack_ticks(),"attack cut the dash too early");}
    println!("RF_DASH_CANCEL_WINDOW {dash:?} facing={facing} first_ready={first_ready:?} completed={completed:?} relaxed_ticks={relaxed}");
   }
  }
 }
 #[test]fn editable_dash_ticks_change_real_attack_admission(){
  use crate::assets::ClipDb;
  let mut db:ClipDb=serde_json::from_str(include_str!("../assets/fight/clips.json")).unwrap();
  crate::equipment::add_clips(&mut db);crate::ragdoll::add_clips(&mut db);
  let lib=Library{db,pages:vec![],bg:Handle::default(),front:Handle::default()};
  for facing in [1.,-1.]{
   for dash in [Move::DoubleStepForward,Move::BackHandflip,Move::DashBackwards]{
    let mut a=Actor::new(0.,facing,Weapon::Fists);
    for _ in 0..3{animate(&mut a,Move::Idle,&lib);physics::prepare_event_step(&mut a,&lib);physics::advance(&mut a,true,&lib);physics::capture(&mut a,&lib);}
    a.anim.set(dash);a.anim.begin_source(crate::combat_timing::window(&a,&lib).unwrap());
    let mut first=[None;3];let mut actual=false;
    for tick in 0..180{
     if physics::discrete_movement_end_ready(&a)||a.anim.action!=dash{break}
     for (i,ticks) in [0,13,30].into_iter().enumerate(){
      if first[i].is_none()&&physics::with_test_dash_attack_ticks(ticks,||source_dash_attack_ready(&a)){first[i]=Some(tick);}
     }
     if !actual&&first[2].is_some()&&first[1].is_none(){
      let attempt=|ticks|{
       physics::with_test_dash_attack_ticks(ticks,||{
        let mut actor=a.clone();let mut c=Controls::default();
        let edge=c.stick_history.press_event(9).unwrap();c.native_advanced_events.push(edge);
        let desired=player_control_gameplay(&mut c,&actor,None,&lib);
        let selected=c.native_selected_ordinary_attack==Some(desired);
        let entry=c.native_selected_attack_entry.take().filter(|(action,_)|selected&&*action==desired);
        animate_player_with_movement_ack(&mut c,&mut actor,desired,&lib,None,selected,entry);
        actor.anim.action.attack()
       })
      };
      assert!(!attempt(0),"zero ticks must reject premature entry");
      actual=attempt(30);
     }
     animate(&mut a,Move::Idle,&lib);physics::prepare_event_step(&mut a,&lib);physics::advance(&mut a,true,&lib);physics::capture(&mut a,&lib);
    }
    assert!(first[0].is_none(),"zero window cannot admit early strike");
    assert!(first[2].is_some()&&first[1].is_some()&&first[2]<first[1],"30 ticks must admit earlier than 13: {dash:?} {facing} {first:?}");
    assert!(actual,"large configured window must start an actual attack: {dash:?} {facing}");
    println!("RF_DASH_FILE_EFFECT {dash:?} facing={facing} first_0_13_30={first:?}");
   }
  }
 }
 #[test]fn horizontal_dash_compatibility_pose_admits_real_attack_before_idle(){
  use crate::assets::ClipDb;
  let mut db:ClipDb=serde_json::from_str(include_str!("../assets/fight/clips.json")).unwrap();
  crate::equipment::add_clips(&mut db);crate::ragdoll::add_clips(&mut db);
  let lib=Library{db,pages:vec![],bg:Handle::default(),front:Handle::default()};
  for facing in [1.,-1.]{
   for weapon in [Weapon::Fists,Weapon::Katana]{
    for dash in [Move::DoubleStepForward,Move::BackHandflip,Move::DashBackwards]{
     let mut a=Actor::new(0.,facing,weapon);
     for _ in 0..3{animate(&mut a,Move::Idle,&lib);physics::prepare_event_step(&mut a,&lib);physics::advance(&mut a,true,&lib);physics::capture(&mut a,&lib);}
     a.anim.set(dash);a.anim.begin_source(crate::combat_timing::window(&a,&lib).unwrap());
     assert!(physics::test_dash_compatibility_pose(&a).is_none());
     let mut observed=0;let mut admitted=false;
     for _ in 0..180{
      // Remove the native buffer BEFORE advancing the actor; after the
      // initial entry ticks regular_for_step cannot attach mid-movement.
      // Keep the real compatibility clock alive through its own tail.
      physics::test_clear_dash_regular(&mut a);
      if a.anim.action!=dash||physics::discrete_movement_end_ready(&a){break}
      animate(&mut a,Move::Idle,&lib);physics::prepare_event_step(&mut a,&lib);physics::advance(&mut a,true,&lib);physics::capture(&mut a,&lib);
      physics::test_clear_dash_regular(&mut a);
      if a.anim.action!=dash||physics::discrete_movement_end_ready(&a){break}
      let Some(probe)=physics::test_dash_compatibility_pose(&a)else{continue};
      let state=physics::source_live_local_animation(&probe).expect("sampled dash must expose XML locks");
      observed+=1;
      if state.uninterrupt||state.tags.contains(&"Physical"){assert!(!source_dash_attack_ready(&probe));continue}
      if !source_dash_attack_ready(&probe){continue}
      let mut actor=probe;let mut c=Controls::default();
      let edge=c.stick_history.press_event(9).unwrap();c.native_advanced_events.push(edge);
      let desired=player_control_gameplay(&mut c,&actor,None,&lib);
      let selected=c.native_selected_ordinary_attack==Some(desired);
      let entry=c.native_selected_attack_entry.take().filter(|(action,_)|selected&&*action==desired);
      animate_player_with_movement_ack(&mut c,&mut actor,desired,&lib,None,selected,entry);
      assert!(actor.anim.action.attack(),"compatibility dash attack must start on this tick: {dash:?} {facing}");
      admitted=true;break
     }
     assert!(observed>0&&admitted,"no active dash handoff: {dash:?} {facing}");
    }
   }
  }
 }
 #[test]fn horizontal_attack_entry_is_consumed_by_animator_in_real_gameplay(){
  use crate::assets::ClipDb;
  let mut db:ClipDb=serde_json::from_str(include_str!("../assets/fight/clips.json")).unwrap();
  crate::equipment::add_clips(&mut db);crate::ragdoll::add_clips(&mut db);
  let lib=Library{db,pages:vec![],bg:Handle::default(),front:Handle::default()};
  for facing in [1.,-1.]{
   for weapon in [Weapon::Fists,Weapon::Katana]{
    for dash in [Move::DoubleStepForward,Move::BackHandflip,Move::DashBackwards]{
     for rival in [false,true]{
      let mut a=Actor::new(0.,facing,weapon);
      let b=Actor::new(180.*facing,-facing,Weapon::Fists);
      physics::advance(&mut a,true,&lib);physics::capture(&mut a,&lib);
      a.anim.set(dash);if let Some(w)=crate::combat_timing::window(&a,&lib){a.anim.begin_source(w);}
      for _ in 0..600{
       if source_dash_attack_ready(&a)||physics::discrete_movement_end_ready(&a)||a.anim.action.free(){break}
       animate(&mut a,Move::Idle,&lib);physics::advance(&mut a,true,&lib);physics::capture(&mut a,&lib);
      }
      finish_discrete_movement_before_input(&mut a,&lib);
      assert!(source_dash_attack_ready(&a)||a.anim.action.free());
      // Reuse the consumed movement pose: each scenario starts at the
      // identical first eligible tick without replaying the long clip.
      for (key,direction,rapid) in [(9,0,false),(10,0,false),(9,3,false),(10,7,false),(9,3,true),(10,7,true)]{
       let mut actor=a.clone();
       let mut c=Controls::default();let mut h=crate::original_key_buffer::NativeKeyHistory::default();
       if direction!=0{h.press_event(direction);c.joystick_touch=Some(7);}
       c.native_advanced_events.push(h.press_event(key).unwrap());
       if rapid{h.release_event(key);c.native_advanced_events.push(h.press_event(key).unwrap());}
       let desired=player_control_gameplay(&mut c,&actor,rival.then_some(&b),&lib);
       assert!(c.native_directional_attack_wait.is_none());
       let selected=c.native_selected_ordinary_attack==Some(desired);
       let entry=c.native_selected_attack_entry.take().filter(|(action,_)|selected&&*action==desired);
       animate_with_transition_context(&mut actor,desired,&lib,None,selected,entry);
       assert!(actor.anim.action.attack(),"dash first eligible tick: {dash:?}, facing {facing}, rival {rival}, key {key}, direction {direction}, rapid {rapid}, desired {desired:?}");
       physics::advance(&mut actor,true,&lib);physics::capture(&mut actor,&lib);
       assert!(actor.anim.action.attack(),"attack must survive first physical pose");
      }
     }
    }
   }
  }
 }
 #[test]fn horizontal_dash_raw_touch_sequence_has_no_lost_attack_handoff(){
  use crate::assets::ClipDb;
  let mut db:ClipDb=serde_json::from_str(include_str!("../assets/fight/clips.json")).unwrap();
  crate::equipment::add_clips(&mut db);crate::ragdoll::add_clips(&mut db);
  let lib=Library{db,pages:vec![],bg:Handle::default(),front:Handle::default()};
  for facing in [1.,-1.]{
   for forward in [true,false]{
    for key in [9u8,10]{
     let mut a=Actor::new(0.,facing,Weapon::Fists);
     crate::equipment::equip(&mut a,"WPN_ITU_IPRAXHIM_MADE".into(),"ARMOR_SENSEI_KENDO".into(),"HEAD_KENJI".into(),"NoRanged".into());
     a.source_skeleton_compatible=Some(true);
     let mut c=Controls::default();let enemy=Actor::new(400.*facing,-facing,Weapon::Fists);
     for _ in 0..3{animate(&mut a,Move::Idle,&lib);physics::prepare_event_step(&mut a,&lib);physics::advance(&mut a,true,&lib);physics::capture(&mut a,&lib);}
     let right=(facing>0.)==forward;
     let tick=|c:&mut Controls,a:&mut Actor|{
      finish_discrete_movement_before_input(a,&lib);
      let desired=player_control_gameplay(c,a,Some(&enemy),&lib);
      let selected=c.native_selected_ordinary_attack==Some(desired);
      let entry=c.native_selected_attack_entry.take().filter(|(action,_)|selected&&*action==desired);
      animate_player_with_movement_ack(c,a,desired,&lib,None,selected,entry);
      physics::prepare_event_step(a,&lib);physics::advance(a,true,&lib);physics::capture(a,&lib);
      // Test fixture cleanup is explicit; do not match production overlay anchors.
      c.roll_tap = None;c.wall_tap=None;c.native_stick_gesture=None;c.native_directional_attack=None;
      c.native_advanced_events.clear();c.native_physical_batch.clear();c.native_advanced_candidates.clear();c.native_weapon_priority_candidates.clear();let _=c.stick_history.advance();
     };
     crate::input::test_raw_horizontal_tap(&mut c,right,None,facing);tick(&mut c,&mut a);
     crate::input::test_raw_horizontal_tap(&mut c,right,None,facing);tick(&mut c,&mut a);
     let dash=if forward{Move::DoubleStepForward}else{Move::BackHandflip};
     for _ in 0..15{if a.anim.action==dash{break}tick(&mut c,&mut a);}
     assert_eq!(a.anim.action,dash,"physical double swipe must start original dash");
     let mut elapsed=0;
     while !physics::discrete_movement_end_ready(&a)&&!source_dash_attack_ready(&a)&&a.anim.action==dash&&elapsed<120{
      tick(&mut c,&mut a);elapsed+=1;
     }
     assert!(elapsed<120,"dash stuck in controller");
     // A real neutral tap after the dash must honor the configured
     // recognition window, not force a single attack on the first tick.
     crate::input::test_raw_horizontal_tap(&mut c,right,Some(key),facing);
     tick(&mut c,&mut a);
     let (wait,_)=physics::configured_melee_ticks(key,0,facing as i32);
     if wait>1{
      assert!(!a.anim.action.attack(),"single began before combo window");
      assert!(c.native_directional_attack_wait.is_some());
     }
     if key==9&&wait>2{
      // The second actual Android press is delivered on a later
      // fixed tick; a same-render burst alone cannot prove this fix.
      tick(&mut c,&mut a);
      assert!(!a.anim.action.attack(),"single began before second tap");
      crate::input::test_raw_horizontal_tap(&mut c,right,Some(key),facing);
      let expected=resolve_shared_physical_attack(&a,Move::Double);
      tick(&mut c,&mut a);
      for _ in 0..120{
       if a.anim.action.attack(){break}
       tick(&mut c,&mut a);
      }
      assert_eq!(a.anim.action,expected,"two real taps after {dash:?}, facing {facing}");
     }else{
      for _ in 0..120{
       if a.anim.action.attack(){break}
       tick(&mut c,&mut a);
      }
      assert!(a.anim.action.attack(),"raw physical swipe -> released tap failed: {dash:?} {key} {facing}");
     }
     assert!(c.native_roll_followup.is_none(),"only actual animation entry acknowledges the press");
     if key==9{assert!(a.clip().starts_with("laido_katana_"));}
    }
   }
  }
 }
 #[test]fn directional_repeat_settings_gate_actual_movement_selection(){
  use crate::assets::ClipDb;
  let mut db:ClipDb=serde_json::from_str(include_str!("../assets/fight/clips.json")).unwrap();
  crate::equipment::add_clips(&mut db);crate::ragdoll::add_clips(&mut db);
  let lib=Library{db,pages:vec![],bg:Handle::default(),front:Handle::default()};
  for facing in [1.,-1.]{
   for dash in [Move::DoubleStepForward,Move::BackHandflip]{
    let mut a=Actor::new(0.,facing,Weapon::Fists);
    for _ in 0..3{animate(&mut a,Move::Idle,&lib);physics::prepare_event_step(&mut a,&lib);physics::advance(&mut a,true,&lib);physics::capture(&mut a,&lib);}
    a.anim.set(dash);a.anim.begin_source(crate::combat_timing::window(&a,&lib).unwrap());
    let mut saw=false;
    for _ in 0..180{
     if physics::discrete_movement_end_ready(&a)||a.anim.action!=dash{break}
     let open=physics::with_test_dash_repeat_ticks(30,30,||source_rapid_movement_entry_ready(&a,dash));
     if open{
      assert!(!physics::with_test_dash_repeat_ticks(0,0,||horizontal_dash_eligible(&a,dash,&lib)));
      let (forward,backward)=if dash==Move::DoubleStepForward{(30,0)}else{(0,30)};
      assert!(physics::with_test_dash_repeat_ticks(forward,backward,||source_rapid_movement_entry_ready(&a,dash)));
      assert!(!physics::with_test_dash_repeat_ticks(backward,forward,||source_rapid_movement_entry_ready(&a,dash)));
      let mut blocked=a.clone();blocked.status.stun=1;
      assert!(!physics::with_test_dash_repeat_ticks(30,30,||source_rapid_movement_entry_ready(&blocked,dash)));
      if physics::with_test_dash_repeat_ticks(forward,backward,||horizontal_dash_eligible(&a,dash,&lib)){saw=true;break}
     }
     animate(&mut a,Move::Idle,&lib);physics::prepare_event_step(&mut a,&lib);physics::advance(&mut a,true,&lib);physics::capture(&mut a,&lib);
    }
    assert!(saw,"directional repeat config must admit an actual movement: {dash:?} {facing}");
   }
  }
 }
 #[test]fn repeated_raw_horizontal_dash_is_buffered_until_first_free_tick(){
  use crate::assets::ClipDb;
  let mut db:ClipDb=serde_json::from_str(include_str!("../assets/fight/clips.json")).unwrap();
  crate::equipment::add_clips(&mut db);crate::ragdoll::add_clips(&mut db);
  let lib=Library{db,pages:vec![],bg:Handle::default(),front:Handle::default()};
  for facing in [1.,-1.]{
   for forward in [true,false]{
    let mut a=Actor::new(if forward{-120.*facing}else{120.*facing},facing,Weapon::Fists);
    let mut c=Controls::default();let right=(facing>0.)==forward;
    let dash=if forward{Move::DoubleStepForward}else{Move::BackHandflip};
    for _ in 0..3{animate(&mut a,Move::Idle,&lib);physics::prepare_event_step(&mut a,&lib);physics::advance(&mut a,true,&lib);physics::capture(&mut a,&lib);}
    let tick=|c:&mut Controls,a:&mut Actor|{
     finish_discrete_movement_before_input(a,&lib);
     let desired=player_control_gameplay(c,a,None,&lib);
     let selected=c.native_selected_ordinary_attack==Some(desired);
     let entry=c.native_selected_attack_entry.take().filter(|(action,_)|selected&&*action==desired);
     animate_player_with_movement_ack(c,a,desired,&lib,None,selected,entry);
     physics::prepare_event_step(a,&lib);physics::advance(a,true,&lib);physics::capture(a,&lib);
     c.roll_tap = None;c.wall_tap=None;c.native_stick_gesture=None;c.native_directional_attack=None;
     c.native_advanced_events.clear();c.native_physical_batch.clear();c.native_advanced_candidates.clear();c.native_weapon_priority_candidates.clear();let _=c.stick_history.advance();
    };
    crate::input::test_raw_horizontal_tap(&mut c,right,None,facing);tick(&mut c,&mut a);
    crate::input::test_raw_horizontal_tap(&mut c,right,None,facing);tick(&mut c,&mut a);
    assert_eq!(a.anim.action,dash,"first raw double tap must not wait for walking stride");
    for _ in 0..5{tick(&mut c,&mut a);}
    crate::input::test_raw_horizontal_tap(&mut c,right,None,facing);tick(&mut c,&mut a);
    crate::input::test_raw_horizontal_tap(&mut c,right,None,facing);tick(&mut c,&mut a);
    assert!(c.native_dash_retry.is_some(),"repeat must survive active dash");
    let mut restarted=false;let mut wall_blocked=false;
    for _ in 0..180{
     let complete=physics::discrete_movement_end_ready(&a);
     let early=source_rapid_movement_entry_ready(&a,dash);
     if complete{
      finish_discrete_movement_before_input(&mut a,&lib);
      if !horizontal_dash_eligible(&a,dash,&lib){wall_blocked=true;break}
     }
     let before_tick=a.anim.tick;
     tick(&mut c,&mut a);
     if a.anim.action==dash&&c.native_dash_retry.is_none()&&(complete||a.anim.tick<before_tick){
      assert!(complete||early,"repeat cut the active movement before its safe tail");
      restarted=true;break
     }
    }
    assert!(restarted||wall_blocked,"queued repeat must start at safe tail or first free tick");
   }
  }
 }
 #[test]fn movement_press_survives_rejected_selection_until_actual_animation(){
  let mut c=Controls::default();let mut a=Actor::new(0.,1.,Weapon::Fists);
  let e=c.stick_history.press_event(9).unwrap();
  c.native_advanced_events.push(e.clone());
  c.retain_movement_followup(false,true,false,false,1);
  assert_eq!(c.native_roll_followup.as_ref().map(|(edge,_)|edge),Some(&e));
  acknowledge_movement_attack(&mut c,&a,Move::Idle,0);
  assert!(c.native_roll_followup.is_some(),"idle is not an attack acknowledgement");
  c.native_advanced_events.clear();
  c.retain_movement_followup(false,true,false,false,1);
  assert!(c.native_advanced_events.has_combat_press(),"rejected real tap must reach next fixed tick");
  a.anim.set(Move::Punch);
  acknowledge_movement_attack(&mut c,&a,Move::Idle,0);
  assert!(c.native_roll_followup.is_none());
 }
 #[test]fn horizontal_dash_itu_real_equipment_followup_latency(){
  use crate::assets::ClipDb;
  use crate::inventory::Weapon;
  let mut db:ClipDb=serde_json::from_str(include_str!("../assets/fight/clips.json")).unwrap();
  crate::equipment::add_clips(&mut db);crate::ragdoll::add_clips(&mut db);
  let lib=Library{db,pages:vec![],bg:Handle::default(),front:Handle::default()};
  // The earlier regression used Weapon::Katana without the Itu item ID.
  // Equip the actual original model, subtype, animation family and weapon nodes.
  // Compare identical ticks on ordinary Katana and the original Itu item.
  let mut failures=Vec::new();
  for itu in [false,true]{
   for facing in [1.,-1.]{
    let mut seed=Actor::new(0.,facing,if itu{Weapon::Fists}else{Weapon::Katana});
    if itu{
     crate::equipment::equip(&mut seed,"WPN_ITU_IPRAXHIM_MADE".into(),"ARMOR_SENSEI_KENDO".into(),"HEAD_KENJI".into(),"NoRanged".into());
     assert_eq!(seed.weapon_id,"WPN_ITU_IPRAXHIM_MADE");
     assert!(seed.weapon.armed());
     assert!(seed.clip().starts_with("laido_katana_"),"actual Itu idle clip");
    }
    seed.source_skeleton_compatible=Some(true);
    let mut enemy=Actor::new(400.*facing,-facing,Weapon::Fists);
    enemy.source_skeleton_compatible=Some(true);
    for actor in [&mut seed,&mut enemy]{
     for _ in 0..3{
      animate(actor,Move::Idle,&lib);
      physics::prepare_event_step(actor,&lib);physics::advance(actor,true,&lib);physics::capture(actor,&lib);
     }
    }
    for dash in [Move::DoubleStepForward,Move::BackHandflip]{
     let mut moved=seed.clone();moved.anim.set(dash);
     if let Some(w)=crate::combat_timing::window(&moved,&lib){moved.anim.begin_source(w);}
     let mut completed=false;
     for _ in 0..600{
      if physics::discrete_movement_end_ready(&moved)||moved.anim.action.free(){completed=true;break}
      animate(&mut moved,Move::Idle,&lib);
      physics::prepare_event_step(&mut moved,&lib);physics::advance(&mut moved,true,&lib);physics::capture(&mut moved,&lib);
     }
     assert!(completed,"dash must finish: itu={itu} facing={facing} {dash:?}");
     for rival in [false,true]{
      // Press on last movement tick, first free tick, or after holding the
      // direction long enough to enter the weapon-specific step animation.
      for (key,held,offset) in [(9,false,0),(10,false,0),(9,true,0),(10,true,0),(9,true,1),(9,true,3),(10,true,3),(9,true,6)]{
       let mut a=moved.clone();let mut c=Controls::default();
       if held{
        let direction=if facing>0.{3}else{7};
        if let Some(e)=c.stick_history.press_event(direction){c.native_advanced_events.push(e);}
        c.joystick_touch=Some(7);c.right=facing>0.;c.left=facing<0.;
       }
       for _ in 0..offset{
        finish_discrete_movement_before_input(&mut a,&lib);
        let desired=player_control_gameplay(&mut c,&a,rival.then_some(&enemy),&lib);
        let selected=c.native_selected_ordinary_attack==Some(desired);
        let entry=c.native_selected_attack_entry.take().filter(|(action,_)|selected&&*action==desired);
        animate_with_transition_context(&mut a,desired,&lib,None,selected,entry);
        physics::prepare_event_step(&mut a,&lib);physics::advance(&mut a,true,&lib);physics::capture(&mut a,&lib);
        c.native_advanced_events.clear();c.native_physical_batch.clear();let _=c.stick_history.advance();
       }
       let before=a.anim.action;let before_clip=a.clip().to_owned();
       let edge=c.stick_history.press_event(key).expect("fresh real attack");
       c.native_advanced_events.push(edge);
       // Real touch hold is visible to legacy and native dispatch, unlike
       // the previous tests that only injected a synthetic selector batch.
       c.punch=key==9;c.kick=key==10;
       finish_discrete_movement_before_input(&mut a,&lib);
       let desired=player_control_gameplay(&mut c,&a,rival.then_some(&enemy),&lib);
       let selected=c.native_selected_ordinary_attack==Some(desired);
       let entry=c.native_selected_attack_entry.take().filter(|(action,_)|selected&&*action==desired);
       let explicit=entry.is_some();
       animate_with_transition_context(&mut a,desired,&lib,None,selected,entry);
       physics::prepare_event_step(&mut a,&lib);physics::advance(&mut a,true,&lib);physics::capture(&mut a,&lib);
       let started=a.anim.action.attack();
       let clip=a.clip().to_owned();
       let extended=physics::presented_itu_nodes(&a,1.).is_some();
       let frame=physics::native_event_index(&a);
       println!("RF_ITU_DASH_LATENCY itu={itu} facing={facing} dash={dash:?} rival={rival} key={key} held={held} offset={offset} before={before:?}/{before_clip} desired={desired:?} started={started} explicit={explicit} clip={clip} frame={frame:?} extended={extended}");
       // The actual user repro continues holding the joystick after
       // the dash. Every tested offset must start the attack on this
       // exact simulation tick, not wait for the next walking stride.
       if !started||(itu&&key==9&&!clip.starts_with("laido_katana_")){
        failures.push(format!("itu={itu} facing={facing} dash={dash:?} rival={rival} key={key} held={held} desired={desired:?} clip={clip}"));
       }
      }
     }
    }
   }
  }
  assert!(failures.is_empty(),"post-dash handoff/step latency failures: {failures:?}");
 }
 #[test]fn itu_horizontal_dash_real_button_burst_with_stick_release(){
  use crate::assets::ClipDb;
  use crate::inventory::Weapon;
  let mut db:ClipDb=serde_json::from_str(include_str!("../assets/fight/clips.json")).unwrap();
  crate::equipment::add_clips(&mut db);crate::ragdoll::add_clips(&mut db);
  let lib=Library{db,pages:vec![],bg:Handle::default(),front:Handle::default()};
  for facing in [1.,-1.]{
   let mut seed=Actor::new(0.,facing,Weapon::Fists);
   crate::equipment::equip(&mut seed,"WPN_ITU_IPRAXHIM_MADE".into(),"ARMOR_SENSEI_KENDO".into(),"HEAD_KENJI".into(),"NoRanged".into());
   seed.source_skeleton_compatible=Some(true);
   for _ in 0..3{animate(&mut seed,Move::Idle,&lib);physics::prepare_event_step(&mut seed,&lib);physics::advance(&mut seed,true,&lib);physics::capture(&mut seed,&lib);}
   for dash in [Move::DoubleStepForward,Move::BackHandflip]{
    let mut moved=seed.clone();moved.anim.set(dash);
    if let Some(w)=crate::combat_timing::window(&moved,&lib){moved.anim.begin_source(w);}
    for _ in 0..600{
     if physics::discrete_movement_end_ready(&moved){break}
     animate(&mut moved,Move::Idle,&lib);physics::prepare_event_step(&mut moved,&lib);physics::advance(&mut moved,true,&lib);physics::capture(&mut moved,&lib);
    }
    assert!(physics::discrete_movement_end_ready(&moved),"exact consumed dash end");
    finish_discrete_movement_before_input(&mut moved,&lib);
    assert!(physics::horizontal_dash_handoff(&moved));
    for key in [9u8,10]{
     for rival in [false,true]{
      let mut a=moved.clone();let mut c=Controls::default();let enemy=Actor::new(400.*facing,-facing,Weapon::Fists);
      let dir=if facing>0.{3}else{7};
      let _=c.stick_history.press_event(dir);
      // Two real button press/release cycles in one render update,
      // with the joystick released between the two callbacks.
      let down=[key==9,key==10,false,false];
      for e in c.combat_button_edges.sample(&mut c.stick_history,down){c.native_advanced_events.push(e);}
      for e in c.combat_button_edges.sample(&mut c.stick_history,[false;4]){c.native_advanced_events.push(e);}
      if let Some(e)=c.stick_history.release_event(dir){c.native_advanced_events.push(e);}
      for e in c.combat_button_edges.sample(&mut c.stick_history,down){c.native_advanced_events.push(e);}
      for e in c.combat_button_edges.sample(&mut c.stick_history,[false;4]){c.native_advanced_events.push(e);}
      let desired=player_control_gameplay(&mut c,&a,rival.then_some(&enemy),&lib);
      assert!(shared_physical_attack_binding(&c,&a,&lib,false).is_some(),"released horizontal tap burst discarded: {dash:?} {key} {facing}");
      let selected=c.native_selected_ordinary_attack==Some(desired);
      let entry=c.native_selected_attack_entry.take().filter(|(action,_)|selected&&*action==desired);
      animate_with_transition_context(&mut a,desired,&lib,None,selected,entry);
      physics::prepare_event_step(&mut a,&lib);physics::advance(&mut a,true,&lib);physics::capture(&mut a,&lib);
      assert!(a.anim.action.attack(),"no extra idle after stick release: {dash:?} key={key} facing={facing} rival={rival}");
      if key==9{assert!(a.clip().starts_with("laido_katana_"));}
     }
    }
   }
  }
 }
 #[test]fn horizontal_dash_real_button_burst_with_stick_release_after_idle_capture(){
  use crate::assets::ClipDb;
  use crate::inventory::Weapon;
  let mut db:ClipDb=serde_json::from_str(include_str!("../assets/fight/clips.json")).unwrap();
  crate::equipment::add_clips(&mut db);crate::ragdoll::add_clips(&mut db);
  let lib=Library{db,pages:vec![],bg:Handle::default(),front:Handle::default()};
  for facing in [1.,-1.]{
   for itu in [false,true]{
   let mut seed=Actor::new(0.,facing,if itu{Weapon::Fists}else{Weapon::Katana});
   if itu{crate::equipment::equip(&mut seed,"WPN_ITU_IPRAXHIM_MADE".into(),"ARMOR_SENSEI_KENDO".into(),"HEAD_KENJI".into(),"NoRanged".into());}
   seed.source_skeleton_compatible=Some(true);
   for _ in 0..3{animate(&mut seed,Move::Idle,&lib);physics::prepare_event_step(&mut seed,&lib);physics::advance(&mut seed,true,&lib);physics::capture(&mut seed,&lib);}
   for dash in [Move::DoubleStepForward,Move::BackHandflip]{
    let mut moved=seed.clone();moved.anim.set(dash);
    if let Some(w)=crate::combat_timing::window(&moved,&lib){moved.anim.begin_source(w);}
    for _ in 0..600{
     if physics::discrete_movement_end_ready(&moved){break}
     animate(&mut moved,Move::Idle,&lib);physics::prepare_event_step(&mut moved,&lib);physics::advance(&mut moved,true,&lib);physics::capture(&mut moved,&lib);
    }
    assert!(physics::discrete_movement_end_ready(&moved),"exact consumed dash end");
    finish_discrete_movement_before_input(&mut moved,&lib);
    assert!(physics::horizontal_dash_handoff(&moved));
    for offset in [0,1,6,12]{
     let mut moved=moved.clone();
     for _ in 0..offset{animate(&mut moved,Move::Idle,&lib);physics::prepare_event_step(&mut moved,&lib);physics::advance(&mut moved,true,&lib);physics::capture(&mut moved,&lib);}
     assert!(physics::horizontal_dash_handoff(&moved),"handoff lost after {offset} captured idle ticks");
    for key in [9u8,10]{
     for rival in [false,true]{
      let mut a=moved.clone();let mut c=Controls::default();let enemy=Actor::new(400.*facing,-facing,Weapon::Fists);
      let dir=if facing>0.{3}else{7};
      let _=c.stick_history.press_event(dir);
      // Two real button press/release cycles in one render update,
      // with the joystick released between the two callbacks.
      let down=[key==9,key==10,false,false];
      for e in c.combat_button_edges.sample(&mut c.stick_history,down){c.native_advanced_events.push(e);}
      for e in c.combat_button_edges.sample(&mut c.stick_history,[false;4]){c.native_advanced_events.push(e);}
      if let Some(e)=c.stick_history.release_event(dir){c.native_advanced_events.push(e);}
      for e in c.combat_button_edges.sample(&mut c.stick_history,down){c.native_advanced_events.push(e);}
      for e in c.combat_button_edges.sample(&mut c.stick_history,[false;4]){c.native_advanced_events.push(e);}
      let desired=player_control_gameplay(&mut c,&a,rival.then_some(&enemy),&lib);
      assert!(shared_physical_attack_binding(&c,&a,&lib,false).is_some(),"released horizontal tap burst discarded: {dash:?} {key} {facing}");
      let selected=c.native_selected_ordinary_attack==Some(desired);
      let entry=c.native_selected_attack_entry.take().filter(|(action,_)|selected&&*action==desired);
      animate_with_transition_context(&mut a,desired,&lib,None,selected,entry);
      physics::prepare_event_step(&mut a,&lib);physics::advance(&mut a,true,&lib);physics::capture(&mut a,&lib);
      assert!(a.anim.action.attack(),"no extra idle after stick release: {dash:?} key={key} facing={facing} rival={rival}");
      if itu&&key==9{assert!(a.clip().starts_with("laido_katana_"));}
     }
    }
    }
   }
   }
  }
 }
 #[test]fn horizontal_dash_press_before_completion_is_delivered_on_first_free_tick(){
  use crate::assets::ClipDb;
  let mut db:ClipDb=serde_json::from_str(include_str!("../assets/fight/clips.json")).unwrap();
  crate::equipment::add_clips(&mut db);crate::ragdoll::add_clips(&mut db);
  let lib=Library{db,pages:vec![],bg:Handle::default(),front:Handle::default()};
  for facing in [1.,-1.]{
   for dash in [Move::DoubleStepForward,Move::BackHandflip,Move::DashBackwards]{
    for key in [9,10]{
     let mut a=Actor::new(0.,facing,Weapon::Fists);
     let mut c=Controls::default();
     let mut h=crate::original_key_buffer::NativeKeyHistory::default();
     physics::advance(&mut a,true,&lib);physics::capture(&mut a,&lib);
     a.anim.set(dash);if let Some(w)=crate::combat_timing::window(&a,&lib){a.anim.begin_source(w);}
     for _ in 0..600{
      if physics::discrete_movement_end_ready(&a)||a.anim.action.free(){break}
      animate(&mut a,Move::Idle,&lib);physics::advance(&mut a,true,&lib);physics::capture(&mut a,&lib);
      if physics::discrete_movement_end_ready(&a){break}
     }
     assert!(physics::discrete_movement_end_ready(&a)||a.anim.action.free());
     // Simulate the real press already captured during the final dash tick,
     // instead of only testing a fresh event after changing to Idle.
     h.press_event(3);c.joystick_touch=Some(7);
     let edge=h.press_event(key).unwrap();
     c.native_advanced_events.push(edge);
     c.buffer_directional_touch_attacks(facing as i32);c.flush_movement_followup_attack();
     c.retain_movement_followup(true,false,false,false,facing as i32);
     c.native_advanced_events.clear();h.release_event(key);
     finish_discrete_movement_before_input(&mut a,&lib);
     assert!(a.anim.action.free());
     let desired=player_control_gameplay(&mut c,&a,None,&lib);
     assert!(desired.attack(),"first free tick lost buffered {key} after {dash:?}, facing {facing}");
     assert!(c.native_directional_attack_wait.is_none());
     // The first pose must be an attack, with no intermediate idle
     // physics sample. Check the explicit entry on the same captured pose.
     if physics::discrete_idle_handoff(&a){
      if let Some((resolved,_))=source_dash_host_attack_entry(&c,&a,&lib){
       assert_eq!(resolve_shared_physical_attack(&a,desired),resolved);
       assert!(c.native_selected_attack_entry.as_ref().is_some_and(|(m,_)|*m==desired),"completed movement lost explicit attack entry");
      }
     }
     let selected=c.native_selected_ordinary_attack==Some(desired);
     let entry=c.native_selected_attack_entry.take().filter(|(action,_)|selected&&*action==desired);
     animate_with_transition_context(&mut a,desired,&lib,None,selected,entry);
     assert!(a.anim.action.attack(),"selected follow-up must actually enter animation");
    }
   }
  }
 }
 #[test]fn completed_discrete_movement_is_actionable_before_next_input_selection(){
  use crate::assets::ClipDb;
  let mut db:ClipDb=serde_json::from_str(include_str!("../assets/fight/clips.json")).unwrap();
  crate::equipment::add_clips(&mut db);crate::ragdoll::add_clips(&mut db);
  let lib=Library{db,pages:vec![],bg:Handle::default(),front:Handle::default()};
  for facing in [1.,-1.]{
   for dash in [Move::DoubleStepForward,Move::BackHandflip,Move::DashBackwards,Move::Jump,Move::Roll,Move::BackRoll,Move::FrontFlip,Move::BackFlip,Move::Duck]{
    let mut a=Actor::new(0.,facing,crate::inventory::Weapon::Fists);
    physics::advance(&mut a,true,&lib);physics::capture(&mut a,&lib);
    a.anim.set(dash);
    let window=crate::combat_timing::window(&a,&lib);
    if let Some(w)=window{a.anim.begin_source(w);}
    finish_discrete_movement_before_input(&mut a,&lib);
    assert_eq!(a.anim.action,dash,"never retire unsampled movement");
    for _ in 0..600{
     if physics::discrete_movement_end_ready(&a)||a.anim.action==Move::Idle{break}
     animate(&mut a,Move::Idle,&lib);
     physics::advance(&mut a,true,&lib);physics::capture(&mut a,&lib);
    }
    assert!(physics::discrete_movement_end_ready(&a)||a.anim.action==Move::Idle,"movement must finish: {dash:?}");
    let final_pose=physics::current_world(&a,&lib);
    if a.anim.action==dash{
     let mut stunned=a.clone();stunned.status.stun=1;
     finish_discrete_movement_before_input(&mut stunned,&lib);
     assert_eq!(stunned.anim.action,dash,"stun cannot be bypassed");
    }
    finish_discrete_movement_before_input(&mut a,&lib);
    assert_eq!(a.anim.action,Move::Idle);
    assert_eq!(physics::current_world(&a,&lib),final_pose,"retain consumed physical pose");
    assert!(physics::movement_followup_ready(&a));
    let mut c=Controls::default();
    let mut h=crate::original_key_buffer::NativeKeyHistory::default();
    h.press_event(1);c.joystick_touch=Some(7);
    c.native_advanced_events.push(h.press_event(10).unwrap());
    let desired=player_control_gameplay(&mut c,&a,None,&lib);
    assert!(c.native_directional_attack_wait.is_none());
    assert!(desired.attack(),"first post-movement physical kick must be actionable: {dash:?} {facing}");
    // The visual stance may settle for much longer than six ticks before
    // the player presses. A completed movement must still accept it.
    for _ in 0..12{animate(&mut a,Move::Idle,&lib);physics::advance(&mut a,true,&lib);physics::capture(&mut a,&lib);}
    assert!(physics::movement_followup_ready(&a),"idle after {dash:?} must not start a new host wait");
    let mut c=Controls::default();let mut h=crate::original_key_buffer::NativeKeyHistory::default();
    h.press_event(3);c.joystick_touch=Some(7);c.native_advanced_events.push(h.press_event(9).unwrap());
    assert!(player_control_gameplay(&mut c,&a,None,&lib).attack());
    assert!(c.native_directional_attack_wait.is_none());
   }
  }
 }
 #[test]fn live_advanced_batch_preserves_event_snapshots_and_consumes_once(){
  use crate::original_key_buffer::{KeyEvent,KeyEventKind,Snapshot};
  let mut c=Controls::default();
  let a=Actor::new(0.,1.,crate::inventory::Weapon::Fists);
  let first=KeyEvent{kind:KeyEventKind::Pressed,key:10,snapshot:Snapshot{recent:vec![10],held:vec![5],..Default::default()}};
  let second=KeyEvent{kind:KeyEventKind::Pressed,key:10,snapshot:Snapshot{recent:vec![10,10],held:vec![5],..Default::default()}};
  let released=KeyEvent{kind:KeyEventKind::Released,..first.clone()};
  let direction=KeyEvent{kind:KeyEventKind::Pressed,key:5,snapshot:Snapshot{recent:vec![5],..Default::default()}};
  crate::input::retain_source_advanced_events(&mut c,&[direction.clone(),first.clone(),released.clone()]);
  crate::input::retain_source_advanced_events(&mut c,&[second.clone()]);
  let pending=c.native_advanced_events.pending();
  assert_eq!(pending.iter().map(|e|e.edge.clone()).collect::<Vec<_>>(),vec![direction.clone(),first.clone(),released.clone(),second.clone()]);
  assert_eq!(pending.iter().map(|e|e.route.code).collect::<Vec<_>>(),vec![2,2,3,2]);
  assert!(pending.iter().all(|e|!e.route.event_flag&&!e.route.interval_end_queue));
  refresh_player_advanced_candidates(&mut c,&a,None,None,None);
  assert!(c.native_advanced_events.is_empty());
  assert_eq!(c.native_advanced_candidates,vec![(first.clone(),None),(second.clone(),None)]);
  assert_eq!(c.native_physical_batch.iter().map(|e|e.edge.clone()).collect::<Vec<_>>(),vec![direction,first,released,second]);
  assert_eq!(c.native_physical_batch.iter().map(|e|e.route.code).collect::<Vec<_>>(),vec![2,2,3,2]);
  refresh_player_advanced_candidates(&mut c,&a,None,None,None);
  assert!(c.native_advanced_candidates.is_empty());
  assert!(c.native_physical_batch.is_empty());
 }
 #[test]fn released_directional_tap_survives_until_one_fixed_tick(){
  use crate::original_key_buffer::NativeKeyHistory;
  let mut h=NativeKeyHistory::default();
  let _=h.press_event(3);
  let punch=h.press_event(9).unwrap();
  let _=h.release_event(9);let _=h.release_event(3);
  let mut c=Controls::default();
  let a=Actor::new(0.,1.,crate::inventory::Weapon::Fists);
  assert!(!c.punch&&!c.kick&&!h.is_pressed(9));
  c.native_advanced_events.push(punch);
  refresh_player_advanced_candidates(&mut c,&a,None,None,None);
  assert_eq!(c.action(a.facing),Move::Heavy);
  refresh_player_advanced_candidates(&mut c,&a,None,None,None);
  assert_eq!(c.action(a.facing),Move::Idle);
  let _=h.press_event(3);
  let kick=h.press_event(10).unwrap();
  let _=h.release_event(10);let _=h.release_event(3);
  c.native_advanced_events.push(kick);
  refresh_player_advanced_candidates(&mut c,&a,None,None,None);
  assert_eq!(c.action(a.facing),Move::Kick);
  refresh_player_advanced_candidates(&mut c,&a,None,None,None);
  assert_eq!(c.action(a.facing),Move::Idle);
 }
 #[test]fn queued_punch_sequence_uses_tick_facing_and_is_consumed_once(){
  use crate::original_key_buffer::{NativeKeyHistory,PunchSequence,KeyEventKind};
  let mut h=NativeKeyHistory::default();
  h.press_event(3);
  let first=h.press_event(9).unwrap();
  h.release_event(9);
  let second=h.press_event(9).unwrap();
  h.release_event(3);h.release_event(9);
  let mut c=Controls::default();
  let mut a=Actor::new(0.,1.,crate::inventory::Weapon::Fists);
  // Two accepted presses can arrive in separate render updates.
  c.native_advanced_events.push(first);
  c.native_advanced_events.push(second.clone());
  assert!(!c.double&&c.native_punch_sequence.is_none());
  a.facing=-1.;
  refresh_player_advanced_candidates(&mut c,&a,None,None,None);
  assert_eq!(c.native_punch_sequence,Some(PunchSequence::Double));
  assert_eq!(c.action(a.facing),Move::Double);
  refresh_player_advanced_candidates(&mut c,&a,None,None,None);
  assert!(!c.double&&c.native_punch_sequence.is_none());
  assert_eq!(c.action(a.facing),Move::Idle);
  a.facing=1.;
  c.native_advanced_events.push(second.clone());
  refresh_player_advanced_candidates(&mut c,&a,None,None,None);
  assert_eq!(c.native_punch_sequence,Some(PunchSequence::ForwardSuper));
  assert_eq!(c.action(a.facing),Move::Super);
  c.native_advanced_events.push(crate::original_key_buffer::KeyEvent{
   kind:KeyEventKind::Released,..second
  });
  refresh_player_advanced_candidates(&mut c,&a,None,None,None);
  assert!(!c.double&&c.native_punch_sequence.is_none());
  assert_eq!(c.native_physical_batch.len(),1);
  assert_eq!(c.native_physical_batch[0].route.code,3);
  c.double=true;c.right=true;
  refresh_player_advanced_candidates(&mut c,&a,None,None,None);
  assert!(c.double&&c.native_punch_sequence.is_none());
  assert_eq!(c.action(a.facing),Move::Super);
 }
 #[test]fn held_kick_neutral_up_and_forward_are_distinct_on_both_sides(){
  for facing in [1.,-1.]{
   let mut c=Controls::default();c.kick=true;
   assert_eq!(c.action(facing),Move::HighKick);
   c.up=true;
   assert_eq!(c.action(facing),Move::ShortJumpKick);
   c.up=false;c.down=true;
    assert_eq!(c.action(facing),Move::LowKick);
    c.down=false;c.right=facing>0.;c.left=facing<0.;
   assert_eq!(c.action(facing),Move::Kick);
   c.right=facing<0.;c.left=facing>0.;
   assert_eq!(c.action(facing),Move::BackKick);
   // The accepted press snapshot wins even if a later touch moves the stick.
   c.native_directional_attack=Some(Move::ShortJumpKick);
   assert_eq!(c.action(facing),Move::ShortJumpKick);
   c.native_directional_attack=Some(Move::HighKick);
   assert_eq!(c.action(facing),Move::HighKick);
  }
 }
 #[test]fn short_neutral_and_cardinal_attack_taps_survive_release_before_tick(){
  use crate::original_key_buffer::NativeKeyHistory;
  for (direction,key,facing,expected) in [
   (None,9,1.,Move::Punch),(None,10,-1.,Move::HighKick),(None,10,1.,Move::HighKick),
   (Some(1),10,1.,Move::ShortJumpKick),(Some(1),10,-1.,Move::ShortJumpKick),
   (Some(7),10,1.,Move::BackKick),(Some(3),10,-1.,Move::BackKick),
   (Some(5),10,1.,Move::LowKick),(Some(5),10,-1.,Move::LowKick),
   (Some(3),10,1.,Move::Kick),(Some(7),10,-1.,Move::Kick),
  ]{
   let mut h=NativeKeyHistory::default();
   if let Some(direction)=direction{h.press_event(direction);}
   let press=h.press_event(key).unwrap();
   h.release_event(key);
   if let Some(direction)=direction{h.release_event(direction);}
   let mut c=Controls::default();
   let a=Actor::new(0.,facing,crate::inventory::Weapon::Fists);
   c.native_advanced_events.push(press);
   assert!(!c.punch&&!c.kick);
   refresh_player_advanced_candidates(&mut c,&a,None,None,None);
   assert_eq!(c.action(a.facing),expected);
   refresh_player_advanced_candidates(&mut c,&a,None,None,None);
   assert_eq!(c.action(a.facing),Move::Idle);
  }
  let mut h=NativeKeyHistory::default();
  h.press_event(5);let kick=h.press_event(10).unwrap();
  let mut c=Controls::default();
  let a=Actor::new(0.,1.,crate::inventory::Weapon::Fists);
  c.native_advanced_events.push(kick);
  refresh_player_advanced_candidates(&mut c,&a,None,None,None);
  assert_eq!(c.native_directional_attack,Some(Move::LowKick));
  assert_eq!(c.action(a.facing),Move::LowKick);
 }
 
 #[test]fn vertical_kick_double_edges_keep_authored_identity_after_release(){
  use crate::original_key_buffer::{NativeKeyHistory,AdvancedAttack,source_advanced_attack_candidates};
  for facing in [1,-1]{
   for (direction,expected,other) in [(1,AdvancedAttack::DoubleJumpKick,AdvancedAttack::DoubleSweep),(5,AdvancedAttack::DoubleSweep,AdvancedAttack::DoubleJumpKick)]{
    let mut h=NativeKeyHistory::default();
    h.press_event(direction);
    let first=h.press_event(10).unwrap();
    assert!(!source_advanced_attack_candidates(&first,facing).contains(&expected));
    h.release_event(10);
    let second=h.press_event(10).unwrap();
    h.release_event(10);h.release_event(direction);
    let rows=source_advanced_attack_candidates(&second,facing);
    assert!(rows.contains(&expected));assert!(!rows.contains(&other));
    let mut c=Controls::default();c.native_advanced_events.push(first);c.native_advanced_events.push(second);
    let a=Actor::new(0.,facing as f32,crate::inventory::Weapon::Fists);
    refresh_player_advanced_candidates(&mut c,&a,None,None,None);
    assert_eq!(c.native_physical_batch.len(),2);
    assert_eq!(c.action(a.facing),if direction==1{Move::ShortJumpKick}else{Move::LowKick});
   }
  }
 }

 #[test]fn home_vertical_double_round_context_requires_real_double_press(){
  use crate::original_key_buffer::NativeKeyHistory;
  for facing in [1.,-1.]{
   for direction in [1,5]{
    let a=Actor::new(0.,facing,crate::inventory::Weapon::Fists);
    let mut c=Controls::default();let mut h=NativeKeyHistory::default();
    h.press_event(direction);c.native_advanced_events.push(h.press_event(10).unwrap());
    assert_eq!(source_vertical_home_round(&c,&a),None);
    h.release_event(10);c.native_advanced_events.push(h.press_event(10).unwrap());
    assert_eq!(source_vertical_home_round(&c,&a),Some(true));
    c.native_advanced_events.push(h.press_event(9).unwrap());
    assert_eq!(source_vertical_home_round(&c,&a),None);
   }
  }
 }
 #[test]fn next_tick_kick_survives_previous_punch_sequence_reset(){
  use crate::original_key_buffer::{NativeKeyHistory,PunchSequence};
  for facing in [1.,-1.]{
   let mut c=Controls::default();
   let a=Actor::new(0.,facing,crate::inventory::Weapon::Fists);
   let mut h=NativeKeyHistory::default();
   h.press_event(9);h.release_event(9);
   c.native_advanced_events.push(h.press_event(9).unwrap());
   refresh_player_advanced_candidates(&mut c,&a,None,None,None);
   assert_eq!(c.native_punch_sequence,Some(PunchSequence::Double));
   assert_eq!(c.action(a.facing),Move::Double);
   let mut next=NativeKeyHistory::default();
   next.press_event(3);let kick=next.press_event(10).unwrap();
   c.native_advanced_events.push(kick.clone());
   refresh_player_advanced_candidates(&mut c,&a,None,None,None);
   assert!(!c.double&&c.native_punch_sequence.is_none());
   assert_eq!(c.native_physical_batch.len(),1);
   assert_eq!(c.native_physical_batch[0].edge,kick);
   assert_eq!(c.native_advanced_candidates.len(),1);
   assert!(c.native_directional_attack.is_some());
   assert_ne!(c.action(a.facing),Move::Idle);
   assert!(c.native_advanced_events.is_empty());
   refresh_player_advanced_candidates(&mut c,&a,None,None,None);
   assert!(c.native_physical_batch.is_empty());
   assert_eq!(c.action(a.facing),Move::Idle);
  }
 }
 #[test]fn queued_directional_attack_uses_fixed_tick_facing_and_is_not_replayed(){
  use crate::original_key_buffer::NativeKeyHistory;
  let mut h=NativeKeyHistory::default();
  h.press_event(3);
  let punch=h.press_event(9).unwrap();
  // The original release handler clears the record flag but does not
  // dispatch while the key is in the recent list.
  assert!(h.release_event(9).is_none());
  assert!(!h.is_pressed(9));
  // A later held release is a real code-3 event after sequence expiry.
  assert!(h.press_event(9).is_some());
  for _ in 0..16{let _=h.advance();}
  let release=h.release_event(9).unwrap();
  assert_eq!(release.snapshot.released,vec![9]);
  assert!(!release.snapshot.held.contains(&9));
  assert!(h.release_event(9).is_none());
  let mut c=Controls::default();c.punch=true;c.up=true;
  let mut a=Actor::new(0.,1.,crate::inventory::Weapon::Fists);
  c.native_advanced_events.push(punch.clone());
  // Facing may change between physical sampling and the simulation tick.
  a.facing=-1.;
  refresh_player_advanced_candidates(&mut c,&a,None,None,None);
  assert_eq!(c.native_directional_attack,Some(Move::Spin));
  assert_eq!(c.action(a.facing),Move::Spin);
  refresh_player_advanced_candidates(&mut c,&a,None,None,None);
  assert_eq!(c.native_directional_attack,None);
  assert_eq!(c.action(a.facing),Move::Upper);
  c.native_advanced_events.push(release.clone());
  refresh_player_advanced_candidates(&mut c,&a,None,None,None);
  assert_eq!(c.native_directional_attack,None);
  assert!(c.native_advanced_candidates.is_empty());
  assert_eq!(c.native_physical_batch.len(),1);
  assert_eq!(c.native_physical_batch[0].route.code,3);
  assert_eq!(c.native_physical_batch[0].edge,release);
  refresh_player_advanced_candidates(&mut c,&a,None,None,None);
  assert!(c.native_physical_batch.is_empty());
  assert!(c.native_advanced_candidates.is_empty());
  assert_eq!(c.native_directional_attack,None);
  // Independent accepted press sequence, not a replay of the consumed event.
  let mut other=NativeKeyHistory::default();
  other.press_event(3);
  let second=other.press_event(9).unwrap();
  assert_eq!(second.snapshot,punch.snapshot);
  c.native_advanced_events.push(second);
  a.facing=1.;
  refresh_player_advanced_candidates(&mut c,&a,None,None,None);
  assert_eq!(c.native_directional_attack,Some(Move::Heavy));
  assert!(c.native_advanced_events.is_empty());
 }
 #[test]fn advanced_live_candidate_probe_rejects_missing_animation_state(){
  use crate::original_key_buffer::{KeyEvent,KeyEventKind,Snapshot};
  let a=Actor::new(0.,1.,crate::inventory::Weapon::Fists);
  let e=KeyEvent{kind:KeyEventKind::Pressed,key:10,
    snapshot:Snapshot{recent:vec![10,10],held:vec![5],..Default::default()}};
  assert!(source_live_advanced_candidates(&e,&a,None,&["PERK_DOUBLE_SWEEP"],Some(true),Some(true)).is_none());
  assert!(source_live_advanced_candidates(&e,&a,None,&[],None,None).is_none());
 }
 #[test]fn weapon_template_closure_keeps_duplicate_declarations_and_unknown_predicates(){
  use crate::original_key_buffer::NativeKeyHistory;
  let table:WeaponTemplateTable=serde_json::from_value(serde_json::json!({
   "moves":{"Test":[{"order":0,"name":"Test","templates":["A"],"blocks":[]}]},
   "templates":{"A":[
    {"order":1,"name":"A","templates":["B"],"blocks":[{"tag":"Conditions","attrs":{},"children":[
     {"tag":"Keys","attrs":{},"children":[{"tag":"Key","attrs":{"Type":"Punch","PressType":"Tap"},"children":[]}]},
     {"tag":"CurrentAnimation","attrs":{"Name":"Physical","Not":"1"},"children":[]}
    ]}]},
    {"order":2,"name":"A","templates":["Missing"],"blocks":[{"tag":"Locks","attrs":{},"children":[]}]}
   ],"B":[{"order":3,"name":"B","templates":["A"],"blocks":[{"tag":"Events","attrs":{},"children":[]}]}]}
  })).unwrap();
  let mut h=NativeKeyHistory::default();
  let event=h.press_event(9).unwrap();
  let rows=source_weapon_template_probes(&table,"Test",&event,1,&|_|None,&|_|None).unwrap();
  assert_eq!(rows.len(),1);
  assert_eq!(rows[0].direct_order,0);
  assert_eq!(rows[0].declarations.iter().map(|d|d.1).collect::<Vec<_>>(),vec![0,1,2,3]);
  assert_eq!(rows[0].declarations[1].2,None);
  assert!(rows[0].declarations[2].3&&rows[0].declarations[3].4);
  assert_eq!(rows[0].unresolved_templates,vec!["Missing".to_string()]);
  assert!(source_weapon_template_probes(&table,"Missing",&event,1,&|_|None,&|_|None).is_none());
 }
 #[test]fn weapon_attribute_merge_preserves_root_and_depth_first_first_writer(){
  let table:WeaponTemplateTable=serde_json::from_value(serde_json::json!({
   "moves":{"Test":[{"order":0,"name":"Test","templates":["A","C"],"blocks":[],"attrs":{"Name":"Test","Priority":"110"},"child_tags":[]}]},
   "templates":{
    "A":[{"order":1,"name":"A","templates":["B"],"blocks":[],"attrs":{"Name":"A","Priority":"120"},"child_tags":[]}],
    "B":[{"order":2,"name":"B","templates":["A"],"blocks":[],"attrs":{"Name":"B","NoAnimation":"1"},"child_tags":[]}],
    "C":[{"order":3,"name":"C","templates":["B"],"blocks":[],"attrs":{"Name":"C","NoAnimation":"0","Priority":"220"},"child_tags":[]}]
   }
  })).unwrap();
  let root=&table.moves["Test"][0];
  let (attrs,order,complete)=weapon_merged_attributes(&table,root).unwrap();
  assert_eq!(order,vec!["A".to_string(),"B".to_string(),"C".to_string()]);
  assert_eq!(attrs.get("Name").map(String::as_str),Some("Test"));
  assert_eq!(attrs.get("Priority").map(String::as_str),Some("110"));
  assert_eq!(attrs.get("NoAnimation").map(String::as_str),Some("1"));
  assert!(complete);
  let mut table=table;
  table.templates.get_mut("B").unwrap()[0].child_tags=Some(vec!["Conditions".into()]);
  assert!(!weapon_merged_attributes(&table,&table.moves["Test"][0]).unwrap().2);
  table.templates.remove("B");
  assert!(weapon_merged_attributes(&table,&table.moves["Test"][0]).is_none());
 }
 #[test]fn weapon_block_probe_order_matches_native_template_visit_without_admitting_inheritance(){
  use crate::original_key_buffer::NativeKeyHistory;
  let table:WeaponTemplateTable=serde_json::from_value(serde_json::json!({
   "moves":{"Test":[{"order":0,"name":"Test","templates":["A","C"],"blocks":[],"attrs":{"Name":"Test"},"child_tags":[]}]},
   "templates":{
    "A":[{"order":1,"name":"A","templates":["B"],"blocks":[{"tag":"Conditions","attrs":{},"children":[]}],"attrs":{"Name":"A"},"child_tags":["Conditions"]}],
    "B":[{"order":2,"name":"B","templates":["A"],"blocks":[{"tag":"Locks","attrs":{},"children":[]}],"attrs":{"Name":"B"},"child_tags":["Locks"]}],
    "C":[{"order":3,"name":"C","templates":["B"],"blocks":[{"tag":"Events","attrs":{},"children":[]}],"attrs":{"Name":"C"},"child_tags":["Events"]}]
   }
  })).unwrap();
  let mut h=NativeKeyHistory::default();
  let event=h.press_event(9).unwrap();
  let probes=source_weapon_template_probes(&table,"Test",&event,1,&|_|None,&|_|None).unwrap();
  let probe=&probes[0];
  assert_eq!(probe.declarations.iter().map(|d|d.1).collect::<Vec<_>>(),vec![0,1,2,3]);
  assert_eq!(probe.declarations[1].2,Some(true));
  assert!(probe.declarations[2].3&&probe.declarations[3].4);
  assert!(probe.unresolved_templates.is_empty());
  assert!(probe.inheritance_pending);
  assert_eq!(probe.direct_admission,None);
 }
 #[test]fn native_block_merge_appends_root_then_depth_first_children_preserving_duplicates(){
  let node=|tag:&str,name:&str|serde_json::json!({"tag":tag,"attrs":{"Name":name},"children":[]});
  let operator=serde_json::json!({"tag":"Operator","attrs":{"Type":"Or"},"children":[node("CurrentAnimation","A"),node("CurrentAnimation","B")]});
  let block=|tag:&str,children:Vec<serde_json::Value>|serde_json::json!({"tag":tag,"attrs":{},"children":children});
  let decl=|order:usize,name:&str,templates:Vec<&str>,blocks:Vec<serde_json::Value>|serde_json::json!({
   "order":order,"name":name,"templates":templates,"blocks":blocks
  });
  let event=node("KeyPressed","same");
  let table:WeaponTemplateTable=serde_json::from_value(serde_json::json!({
   "moves":{"Test":[decl(0,"Test",vec!["A","C"],vec![block("Conditions",vec![node("CurrentAnimation","root")]),block("Events",vec![event.clone()])])]},
   "templates":{
    "A":[decl(1,"A",vec!["B"],vec![block("Conditions",vec![operator.clone()]),block("Events",vec![event.clone()])])],
    "B":[decl(2,"B",vec!["A"],vec![block("Conditions",vec![node("CurrentAnimation","B")]),block("Locks",vec![node("Perk","B")])])],
    "C":[decl(3,"C",vec!["B"],vec![block("Conditions",vec![node("CurrentAnimation","C")]),block("Locks",vec![node("Perk","C")])])]
   }
  })).unwrap();
  let merged=weapon_merged_blocks(&table,&table.moves["Test"][0]).unwrap();
  assert_eq!(merged.conditions,serde_json::from_value::<Vec<WeaponXmlNode>>(serde_json::json!([node("CurrentAnimation","root"),operator,node("CurrentAnimation","B"),node("CurrentAnimation","C")])).unwrap());
  assert_eq!(merged.locks,serde_json::from_value::<Vec<WeaponXmlNode>>(serde_json::json!([node("Perk","B"),node("Perk","C")])).unwrap());
  assert_eq!(merged.events.len(),2);
  assert_eq!(merged.events[0],merged.events[1]);
  let mut table=table;
  let row=&mut table.templates.get_mut("A").unwrap()[0];
  row.blocks.push(row.blocks[0].clone());
  assert!(weapon_merged_blocks(&table,&table.moves["Test"][0]).is_none());
 }
 #[test]fn incompatible_keys_reject_only_animated_candidates_without_inventing_admission(){
  use crate::original_key_buffer::{NativeKeyHistory,KeyEventKind,snapshot_direction};
  let node=|tag:&str,attrs:serde_json::Value,children:serde_json::Value|
   serde_json::from_value::<WeaponXmlNode>(serde_json::json!({"tag":tag,"attrs":attrs,"children":children})).unwrap();
  let unknown=node("CurrentAnimation",serde_json::json!({"Name":"Unknown"}),serde_json::json!([]));
  let keys=node("Keys",serde_json::json!({}),serde_json::json!([
   {"tag":"Key","attrs":{"Type":"Kick","PressType":"Tap"},"children":[]},
   {"tag":"Key","attrs":{"Type":"Back","PressType":"Hold"},"children":[]}
  ]));
  let nodes=vec![unknown.clone(),keys.clone()];
  for sign in [1,-1]{
   let mut h=NativeKeyHistory::default();
   h.press_event(snapshot_direction(3,sign<0));
   let wrong=h.press_event(10).unwrap();
   assert_eq!(weapon_merged_condition_probe(&nodes,&wrong,sign,&|_|None),None);
   assert!(source_animated_key_excluded(&nodes,&wrong,sign));
   let either=WeaponXmlNode{tag:"Operator".into(),attrs:std::collections::BTreeMap::from([("Type".into(),"Or".into())]),children:vec![unknown.clone(),keys.clone()]};
   assert!(!source_animated_key_excluded(&[either],&wrong,sign));
   let mut h=NativeKeyHistory::default();
   h.press_event(snapshot_direction(7,sign<0));
   let right=h.press_event(10).unwrap();
   assert!(!source_animated_key_excluded(&nodes,&right,sign));
   assert_eq!(weapon_merged_condition_probe(&nodes,&right,sign,&|_|None),None);
   let released=crate::original_key_buffer::KeyEvent{kind:KeyEventKind::Released,..wrong};
   assert!(!source_animated_key_excluded(&nodes,&released,sign));
  }
 }
 #[test]fn native_merged_condition_list_short_circuits_in_source_order(){
  use crate::original_key_buffer::NativeKeyHistory;
  let mut h=NativeKeyHistory::default();
  let event=h.press_event(9).unwrap();
  let node=|name:&str|serde_json::from_value::<WeaponXmlNode>(serde_json::json!({"tag":"CurrentAnimation","attrs":{"Name":name},"children":[]})).unwrap();
  let trace=std::cell::RefCell::new(Vec::new());
  let leaf=|n:&WeaponXmlNode|{
   let name=n.attrs.get("Name")?.as_str();
   trace.borrow_mut().push(name.to_owned());
   match name{"true"=>Some(true),"false"=>Some(false),_=>None}
  };
  assert_eq!(weapon_merged_condition_probe(&[],&event,1,&leaf),Some(true));
  assert_eq!(weapon_merged_condition_probe(&[node("true"),node("false"),node("unknown")],&event,1,&leaf),Some(false));
  assert_eq!(*trace.borrow(),vec!["true".to_string(),"false".to_string()]);
  trace.borrow_mut().clear();
  assert_eq!(weapon_merged_condition_probe(&[node("unknown"),node("false")],&event,1,&leaf),None);
  assert_eq!(*trace.borrow(),vec!["unknown".to_string()]);
 }
 #[test]fn registration_lock_list_short_circuits_without_physical_key_context(){
  let node=|tag:&str,name:&str,not:&str|serde_json::from_value::<WeaponXmlNode>(serde_json::json!({"tag":tag,"attrs":{"Name":name,"Not":not},"children":[]})).unwrap();
  let trace=std::cell::RefCell::new(Vec::new());
  let leaf=|n:&WeaponXmlNode|{
   let name=n.attrs.get("Name")?.as_str();
   trace.borrow_mut().push(name.to_owned());
   match name{"owned"=>Some(true),"absent"=>Some(false),_=>None}
  };
  assert_eq!(weapon_registration_locks_probe(&[],&leaf),Some(true));
  assert_eq!(weapon_registration_locks_probe(&[node("Perk","owned","0"),node("Item","absent","0"),node("Perk","unknown","0")],&leaf),Some(false));
  assert_eq!(*trace.borrow(),vec!["owned".to_string(),"absent".to_string()]);
  trace.borrow_mut().clear();
  assert_eq!(weapon_registration_locks_probe(&[node("Perk","unknown","1"),node("Item","absent","0")],&leaf),None);
  assert_eq!(*trace.borrow(),vec!["unknown".to_string()]);
  trace.borrow_mut().clear();
  assert_eq!(weapon_registration_locks_probe(&[node("Keys","owned","0")],&leaf),None);
  assert!(trace.borrow().is_empty());
  assert_eq!(weapon_registration_locks_probe(&[node("Perk","absent","1")],&leaf),Some(true));
 }
 #[test]fn registration_lock_operators_follow_native_order_and_negation(){
  let node=|name:&str|serde_json::json!({"tag":"Perk","attrs":{"Name":name},"children":[]});
  let op=|kind:&str,not:&str,children:Vec<serde_json::Value>|serde_json::json!({"tag":"Operator","attrs":{"Type":kind,"Not":not},"children":children});
  let trace=std::cell::RefCell::new(Vec::new());
  let leaf=|n:&WeaponXmlNode|{
   let name=n.attrs.get("Name")?.as_str();
   trace.borrow_mut().push(name.to_owned());
   match name{"yes"=>Some(true),"no"=>Some(false),_=>None}
  };
  let eval=|value|{let n:WeaponXmlNode=serde_json::from_value(value).unwrap();weapon_registration_locks_probe(&[n],&leaf)};
  assert_eq!(eval(op("And","0",vec![])),Some(true));
  assert_eq!(eval(op("Or","0",vec![])),Some(false));
  assert_eq!(eval(op("Or","0",vec![node("no"),node("yes"),node("unknown")])),Some(true));
  assert_eq!(*trace.borrow(),vec!["no".to_string(),"yes".to_string()]);
  trace.borrow_mut().clear();
  assert_eq!(eval(op("And","1",vec![node("yes"),op("Or","0",vec![node("no"),node("no")]),node("unknown")])),Some(true));
  assert_eq!(*trace.borrow(),vec!["yes".to_string(),"no".to_string(),"no".to_string()]);
  trace.borrow_mut().clear();
  assert_eq!(eval(op("Or","0",vec![node("unknown"),node("yes")])),None);
  assert_eq!(*trace.borrow(),vec!["unknown".to_string()]);
  assert_eq!(eval(op("Xor","0",vec![node("yes")])),None);
 }
 #[test]fn native_merged_key_event_presence_distinguishes_edges_and_unknown_descriptors(){
  use crate::original_key_buffer::{KeyEvent,KeyEventKind,Snapshot};
  let event=KeyEvent{kind:KeyEventKind::Pressed,key:9,snapshot:Snapshot::default()};
  let released=KeyEvent{kind:KeyEventKind::Released,..event.clone()};
  let node=|tag:&str|serde_json::from_value::<WeaponXmlNode>(serde_json::json!({"tag":tag,"attrs":{},"children":[]})).unwrap();
  assert_eq!(weapon_merged_key_event_probe(&[],&event),Some(false));
  assert_eq!(weapon_merged_key_event_probe(&[node("KeyPressed")],&released),Some(false));
  assert_eq!(weapon_merged_key_event_probe(&[node("KeyReleased"),node("KeyPressed")],&event),Some(true));
  assert_eq!(weapon_merged_key_event_probe(&[node("EveryFrame")],&event),None);
  let mut custom=node("KeyPressed");
  custom.attrs.insert("Unverified".into(),"1".into());
  assert_eq!(weapon_merged_key_event_probe(&[custom],&event),None);
 }
 #[test]fn merged_lock_probe_preserves_equipment_and_perk_unknowns_without_promoting_rows(){
  use crate::original_key_buffer::NativeKeyHistory;
  let table:WeaponTemplateTable=serde_json::from_value(serde_json::json!({
   "moves":{"Test":[{"order":0,"name":"Test","templates":["A"],"attrs":{"Name":"Test"},"child_tags":["Events"],"blocks":[{"tag":"Events","attrs":{},"children":[{"tag":"KeyPressed","attrs":{},"children":[]}]}]}]},
   "templates":{"A":[{"order":1,"name":"A","templates":[],"attrs":{"Name":"A"},"child_tags":["Locks"],"blocks":[{"tag":"Locks","attrs":{},"children":[
    {"tag":"Item","attrs":{"Type":"Skeleton","SubType":"Skeleton"},"children":[]},
    {"tag":"Perk","attrs":{"Name":"PERK_DOUBLE_SWEEP"},"children":[]}
   ]}]}]}
  })).unwrap();
  let mut h=NativeKeyHistory::default();
  let event=h.press_event(9).unwrap();
  let mut a=Actor::new(0.,1.,crate::inventory::Weapon::Fists);
  let probe=|actor:&Actor|source_weapon_template_probes(&table,"Test",&event,1,&|_|None,&|n|weapon_lock_condition(n,actor)).unwrap().remove(0);
  assert_eq!(probe(&a).merged_locks,None);
  a.source_skeleton_compatible=Some(true);
  assert_eq!(probe(&a).merged_locks,Some(false));
  a.source_move_perks.push("PERK_DOUBLE_SWEEP".into());
  let p=probe(&a);
  assert_eq!(p.merged_locks,Some(true));
  assert_eq!(p.merged_conditions,Some(true));
  assert_eq!(p.merged_key_event,Some(true));
  assert!(p.inheritance_pending);
  let ranked=rank_weapon_candidate_rows(&[(Move::Double,None,Some(vec![p]))]);
  assert!(ranked.verified_maxima.iter().all(|v|v.is_empty()));
  assert_eq!(ranked.unresolved.len(),1);
 }
 #[test]fn direct_weapon_press_descriptor_cannot_admit_a_released_edge(){
  use crate::original_key_buffer::{KeyEvent,KeyEventKind,Snapshot};
  let row:WeaponXmlDeclaration=serde_json::from_value(serde_json::json!({
   "order":0,"name":"Test","templates":[],"attrs":{"Name":"Test","Priority":"110"},"child_tags":["Conditions","Events"],
   "blocks":[{"tag":"Conditions","attrs":{},"children":[]},{"tag":"Events","attrs":{},"children":[{"tag":"KeyPressed","attrs":{},"children":[]}]}]
  })).unwrap();
  let press=KeyEvent{kind:KeyEventKind::Pressed,key:9,snapshot:Snapshot::default()};
  let release=KeyEvent{kind:KeyEventKind::Released,..press.clone()};
  let probe=weapon_declaration_probe(&row,&press,1,&|_|None,&|_|None);
  assert_eq!(weapon_direct_admission(&row,&probe,&press),Some(true));
  assert_eq!(weapon_direct_admission(&row,&probe,&release),None);
 }
 #[test]fn direct_locks_cannot_verify_or_eliminate_a_candidate_before_registration_is_bound(){
  use crate::original_key_buffer::NativeKeyHistory;
  let table:WeaponTemplateTable=serde_json::from_value(serde_json::json!({
   "moves":{"Test":[{"order":0,"name":"Test","templates":[],"attrs":{"Name":"Test","Priority":"110"},"child_tags":["Conditions","Events","Locks"],
    "blocks":[{"tag":"Conditions","attrs":{},"children":[]},{"tag":"Events","attrs":{},"children":[{"tag":"KeyPressed","attrs":{},"children":[]}]},
    {"tag":"Locks","attrs":{},"children":[{"tag":"Perk","attrs":{"Name":"PERK_DOUBLE_SWEEP"},"children":[]}]}]}]},
   "templates":{}
  })).unwrap();
  let mut h=NativeKeyHistory::default();
  let event=h.press_event(9).unwrap();
  for owned in [false,true]{
   let p=source_weapon_template_probes(&table,"Test",&event,1,&|_|None,&|_|Some(owned)).unwrap().remove(0);
   assert!(!p.inheritance_pending);
   assert!(p.lock_registration_pending);
   assert_eq!(p.direct_admission,Some(owned));
   let ranked=rank_weapon_candidate_rows(&[(Move::Double,None,Some(vec![p]))]);
   assert!(ranked.verified_maxima.iter().all(|v|v.is_empty()));
   assert_eq!(ranked.unresolved.len(),1);
  }
 }
 #[test]fn weapon_candidate_ranking_preserves_rows_and_unresolved_competitors(){
  let probe=|order,priority,admitted,inheritance,no_animation|SourceWeaponTemplateProbe{
   direct_order:order,declarations:vec![],unresolved_templates:vec![],
   priority,no_animation,direct_admission:admitted,merged_blocks:None,merged_conditions:None,merged_locks:None,lock_registration_pending:false,registration_admission:None,registration_event_membership:None,merged_key_event:None,inheritance_pending:inheritance
  };
  let rows=vec![
   (Move::Heavy,None,Some(vec![probe(1,Some(120),Some(true),false,Some(false)),probe(2,Some(130),Some(true),true,Some(false))])),
   (Move::Double,None,Some(vec![probe(3,Some(120),Some(true),false,Some(false))])),
   (Move::Super,None,Some(vec![probe(4,Some(220),None,false,Some(false)),probe(5,Some(400),Some(false),false,Some(false)),probe(6,Some(50),Some(true),false,Some(true))])),
  ];
  let ranked=rank_weapon_candidate_rows(&rows);
  assert_eq!(ranked.local_maxima[0],vec![((Move::Heavy,2),130)]);
  assert_eq!(ranked.verified_maxima[0],vec![((Move::Heavy,1),120),((Move::Double,3),120)]);
  assert_eq!(ranked.verified_maxima[1],vec![((Move::Super,6),50)]);
  assert_eq!(ranked.unresolved,vec![(Move::Heavy,Some(2),Some(130)),(Move::Super,Some(4),Some(220))]);
 }
 #[test]fn native_perk_xml_player_routes_preserve_unbound_registration_lists(){
  let node=|player:Option<&str>|{
   let mut attrs=serde_json::json!({"Name":"PERK_DOUBLE_SWEEP"});
   if let Some(player)=player{attrs["Player"]=serde_json::json!(player);}
   serde_json::from_value::<WeaponXmlNode>(serde_json::json!({"tag":"Perk","attrs":attrs,"children":[]})).unwrap()
  };
  for (player,route) in [(None,1),(Some("Me"),1),(Some("Enemy"),2),(Some("Parent"),3),
   (Some("Child"),4),(Some("Both"),5),(Some("EnemyChild"),6),(Some("SuperParent"),7),(Some("Null"),0)]{
   assert_eq!(weapon_perk_xml_route(&node(player)),Some(route));
  }
  for player in ["me","", "UnknownPlayer","child","enemychild","superparent"]{
   assert_eq!(weapon_perk_xml_route(&node(Some(player))),Some(0));
  }
  let mut a=Actor::new(0.,1.,crate::inventory::Weapon::Fists);
  assert_eq!(weapon_lock_condition(&node(None),&a),Some(false));
  assert_eq!(weapon_lock_condition(&node(Some("Both")),&a),Some(false));
  a.source_move_perks.push("PERK_DOUBLE_SWEEP".into());
  assert_eq!(weapon_lock_condition(&node(Some("Me")),&a),Some(true));
  for player in ["Enemy","Parent","Child","Both","EnemyChild","SuperParent"]{
   assert_eq!(weapon_lock_condition(&node(Some(player)),&a),None);
  }
  for player in ["Null","me","UnknownPlayer",""]{
   assert_eq!(weapon_lock_condition(&node(Some(player)),&a),Some(false));
  }
 }
 #[test]fn native_complete_registration_lists_are_distinct_and_override_partial_ownership(){
  let mut a=Actor::new(0.,1.,crate::inventory::Weapon::Fists);
  let mut b=Actor::new(0.,-1.,crate::inventory::Weapon::Fists);
  let node=|player:&str,name:&str|serde_json::from_value::<WeaponXmlNode>(
   serde_json::json!({"tag":"Perk","attrs":{"Name":name,"Player":player},"children":[]})).unwrap();
  a.source_move_perks.push("PERK_DOUBLE_SWEEP".into());
  b.source_move_perks.push("PERK_ENEMY_FIXTURE".into());
  assert_eq!(weapon_lock_condition_with_enemy(&node("Enemy","PERK_ENEMY_FIXTURE"),&a,Some(&b)),Some(true));
  assert_eq!(weapon_lock_condition_with_enemy(&node("Enemy","missing"),&a,Some(&b)),None);
  a.source_registration_perks=SourceRegistrationPerks{
   me:Some(vec!["me".into()]),enemy:Some(vec!["enemy".into()]),
   parent:Some(vec!["parent".into()]),child:Some(vec!["child".into()]),
   enemy_child:Some(vec!["enemy_child".into()]),super_parent:Some(vec!["root".into()]),
  };
  for (route,name) in [("Me","me"),("Enemy","enemy"),("Parent","parent"),
   ("Child","child"),("EnemyChild","enemy_child"),("SuperParent","root")]{
   assert_eq!(weapon_lock_condition(&node(route,name),&a),Some(true));
   assert_eq!(weapon_lock_condition(&node(route,"missing"),&a),Some(false));
  }
  assert_eq!(weapon_lock_condition(&node("Me","PERK_DOUBLE_SWEEP"),&a),Some(false));
  assert_eq!(weapon_lock_condition(&node("Both","me"),&a),Some(false));
  a.source_registration_perks.enemy=Some(vec!["me".into()]);
  assert_eq!(weapon_lock_condition(&node("Both","me"),&a),Some(true));
  a.source_registration_perks.child=None;
  assert_eq!(weapon_lock_condition(&node("Child","missing"),&a),None);
 }
 #[test]fn source_lock_registry_rebuilds_in_declaration_order_on_live_context_changes(){
  let row=|order:usize,player:&str,name:&str|serde_json::json!({
   "order":order,"name":"Fixture","templates":[],"attrs":{},"child_tags":["Locks"],
   "blocks":[{"tag":"Locks","attrs":{},"children":[{"tag":"Perk",
    "attrs":{"Player":player,"Name":name},"children":[]}]}]
  });
  let table:WeaponTemplateTable=serde_json::from_value(serde_json::json!({
   "moves":{"Z":[row(9,"Child","child")],"A":[row(2,"Me","PERK_DOUBLE_SWEEP"),row(5,"Enemy","enemy")]},
   "templates":{}
  })).unwrap();
  let mut a=Actor::new(0.,1.,crate::inventory::Weapon::Fists);
  let mut b=Actor::new(0.,-1.,crate::inventory::Weapon::Fists);
  let mut cache=None;
  SourceLockRegistry::refresh(&mut cache,&table,&a,Some(&b),Some(10));
  assert_eq!(cache.as_ref().unwrap().rows,vec![(2,Some(false)),(5,None),(9,None)]);
  a.source_move_perks.push("PERK_DOUBLE_SWEEP".into());
  b.source_move_perks.push("enemy".into());
  a.source_registration_perks.child=Some(vec!["child".into()]);
  SourceLockRegistry::refresh(&mut cache,&table,&a,Some(&b),Some(10));
  assert_eq!(cache.as_ref().unwrap().rows,vec![(2,Some(true)),(5,Some(true)),(9,Some(true))]);
  a.source_move_perks.clear();
  a.source_registration_perks.child=Some(vec![]);
  SourceLockRegistry::refresh(&mut cache,&table,&a,None,None);
  assert_eq!(cache.as_ref().unwrap().rows,vec![(2,Some(false)),(5,None),(9,Some(false))]);
  assert_eq!(cache.as_ref().unwrap().probe(777),None);
 }
 #[test]fn native_post_locks_alias_exclusion_has_exact_ordered_membership(){
  use SourceExclusionList::*;
  let aliases=vec!["Forward".to_string(),"2key".to_string()];
  let blocked=|v:&str|Present(vec![v.to_owned()]);
  assert_eq!(weapon_registration_excluded(Some(&aliases),&blocked("Forward")),Some(true));
  assert_eq!(weapon_registration_excluded(Some(&aliases),&blocked("forward")),Some(false));
  assert_eq!(weapon_registration_excluded(Some(&aliases),&blocked("2key")),Some(true));
  assert_eq!(weapon_registration_excluded(Some(&aliases),&Present(vec![])),Some(false));
  assert_eq!(weapon_registration_excluded(Some(&[]),&blocked("Forward")),Some(false));
  assert_eq!(weapon_registration_excluded(None,&blocked("Forward")),None);
  assert_eq!(weapon_registration_excluded(None,&Present(vec![])),Some(false));
  assert_eq!(weapon_registration_excluded_with_primary(None,None,&Present(vec![])),Some(false));
  assert_eq!(weapon_registration_excluded(None,&Absent),Some(false));
  assert_eq!(weapon_registration_excluded(Some(&aliases),&Unbound),None);
  assert_eq!(weapon_registration_admission(Some(false),||panic!("native Locks rejects first")),Some(false));
  assert_eq!(weapon_registration_admission(None,||panic!("unresolved Locks cannot run the second stage")),None);
  assert_eq!(weapon_registration_admission(Some(true),||Some(true)),Some(false));
  assert_eq!(weapon_registration_admission(Some(true),||Some(false)),Some(true));
  assert_eq!(weapon_registration_admission(Some(true),||None),None);
 }
 #[test]fn post_locks_exclusion_change_invalidates_registry_without_aliasing_equal_names(){
  let row=|order:usize|serde_json::json!({"order":order,"name":"Fixture","templates":[],
   "attrs":{},"child_tags":[],"blocks":[]});
  let table:WeaponTemplateTable=serde_json::from_value(serde_json::json!({
   "moves":{"Fixture":[row(1),row(2)]},"templates":{}
  })).unwrap();
  let mut a=Actor::new(0.,1.,crate::inventory::Weapon::Fists);
  let mut cache=None;
  assert_eq!(a.source_registration_filter.exclusions,SourceExclusionList::Present(vec![]));
  SourceLockRegistry::refresh(&mut cache,&table,&a,None,None);
  assert_eq!(cache.as_ref().unwrap().admitted,vec![(1,Some(true)),(2,Some(true))]);
  a.source_registration_filter.exclusions=SourceExclusionList::Unbound;
  SourceLockRegistry::refresh(&mut cache,&table,&a,None,None);
  assert_eq!(cache.as_ref().unwrap().admitted,vec![(1,None),(2,None)]);
  a.source_registration_filter.aliases.insert(1,vec!["A".into()]);
  a.source_registration_filter.aliases.insert(2,vec!["B".into()]);
  a.source_registration_filter.exclusions=SourceExclusionList::Present(vec!["A".into()]);
  SourceLockRegistry::refresh(&mut cache,&table,&a,None,None);
  assert_eq!(cache.as_ref().unwrap().admitted,vec![(1,Some(false)),(2,Some(true))]);
  a.source_registration_filter.exclusions=SourceExclusionList::Present(vec!["B".into()]);
  SourceLockRegistry::refresh(&mut cache,&table,&a,None,None);
  assert_eq!(cache.as_ref().unwrap().admitted,vec![(1,Some(true)),(2,Some(false))]);
  a.source_registration_filter.exclusions=SourceExclusionList::Absent;
  SourceLockRegistry::refresh(&mut cache,&table,&a,None,None);
  assert_eq!(cache.as_ref().unwrap().admitted,vec![(1,Some(true)),(2,Some(true))]);
 }
 #[test]fn original_loader_primary_alias_is_bound_without_assuming_complete_alias_list(){
  let row:WeaponXmlDeclaration=serde_json::from_value(serde_json::json!({"order":1,"name":"OriginalName","templates":[],"attrs":{"Name":"OriginalName"},"child_tags":[],"blocks":[]})).unwrap();
  let primary=source_primary_move_alias(&row);
  assert_eq!(primary,Some("OriginalName"));
  let present=|name:&str|SourceExclusionList::Present(vec![name.to_owned()]);
  assert_eq!(weapon_registration_excluded_with_primary(None,primary,&present("OriginalName")),Some(true));
  assert_eq!(weapon_registration_excluded_with_primary(None,primary,&present("originalname")),None);
  assert_eq!(weapon_registration_excluded_with_primary(None,primary,&SourceExclusionList::Present(vec![])),Some(false));
  assert_eq!(weapon_registration_excluded_with_primary(None,primary,&SourceExclusionList::Unbound),None);
 }
 #[test]fn specialized_attack_exclusion_uses_exact_declaration_identity(){
  let row=|order:usize|serde_json::json!({"order":order,"name":"DoubleSweep","templates":[],
   "attrs":{"Name":"DoubleSweep"},"child_tags":[],"blocks":[]});
  let table:WeaponTemplateTable=serde_json::from_value(serde_json::json!({
   "moves":{"DoubleSweep":[row(1),row(2)]},"templates":{}
  })).unwrap();
  let mut filter=SourceRegistrationFilter::default();
  assert!(!source_name_excluded(&table,&filter,"DoubleSweep"));
  filter.exclusions=SourceExclusionList::Present(vec!["DoubleSweep".into()]);
  assert!(source_name_excluded(&table,&filter,"DoubleSweep"));
  assert!(!source_name_excluded(&table,&filter,"Sweep"));
  filter.exclusions=SourceExclusionList::Present(vec!["Alias".into()]);
  filter.aliases.insert(1,vec!["Alias".into()]);
  assert!(!source_name_excluded(&table,&filter,"DoubleSweep"));
  filter.aliases.insert(2,vec!["Alias".into()]);
  assert!(source_name_excluded(&table,&filter,"DoubleSweep"));
  filter.exclusions=SourceExclusionList::Present(vec![]);
  assert!(!source_name_excluded(&table,&filter,"DoubleSweep"));
 }
 #[test]fn native_xml_event_binding_populates_registry_from_authored_and_inherited_events(){
  let row=|order:usize,events:serde_json::Value,templates:serde_json::Value|serde_json::json!({"order":order,"name":"Fixture","templates":templates,
   "attrs":{},"child_tags":["Events"],"blocks":[{"tag":"Events","attrs":{},"children":events}]});
  let node=|tag:&str|serde_json::json!({"tag":tag,"attrs":{},"children":[]});
  let table:WeaponTemplateTable=serde_json::from_value(serde_json::json!({
   "moves":{"Fixture":[row(1,serde_json::json!([node("KeyPressed")]),serde_json::json!(["T"])),
     row(2,serde_json::json!([node("AnimationEnd")]),serde_json::json!([])),
     row(3,serde_json::json!([node("KeyLongPressed")]),serde_json::json!([]))]},
   "templates":{"T":[row(4,serde_json::json!([node("Birth")]),serde_json::json!([]))]}
  })).unwrap();
  let mut a=Actor::new(0.,1.,crate::inventory::Weapon::Fists);
  let mut cache=None;
  // Actor::new now binds the verified constructor's empty exclusion
  // list. Explicitly exercise detached/unbound evidence separately.
  SourceLockRegistry::refresh(&mut cache,&table,&a,None,None);
  assert_eq!(cache.as_ref().unwrap().event_membership(1,2),Some(true));
  a.source_registration_filter.exclusions=SourceExclusionList::Unbound;
  SourceLockRegistry::refresh(&mut cache,&table,&a,None,None);
  let registry=cache.as_ref().unwrap();
  assert_eq!(registry.effective_event_bindings[&1].codes,vec![2,15]);
  assert_eq!(registry.event_membership(1,2),None);
  assert_eq!(registry.event_membership(2,2),Some(false));
  assert_eq!(registry.event_membership(3,2),None);
  a.source_registration_filter.exclusions=SourceExclusionList::Absent;
  SourceLockRegistry::refresh(&mut cache,&table,&a,None,None);
  let registry=cache.as_ref().unwrap();
  assert_eq!(registry.event_membership(1,2),Some(true));
  assert_eq!(registry.event_membership(1,15),Some(true));
  assert_eq!(registry.event_membership(2,2),Some(false));
  assert_eq!(registry.event_membership(3,2),None);
  assert!(registry.event_buckets.list(0x80).unwrap().is_empty());
 }
 #[test]fn native_registry_preselection_tracks_membership_without_inventing_final_winner(){
  let row=|order:usize|serde_json::json!({"order":order,"name":"Fixture","templates":[],
   "attrs":{},"child_tags":["Events"],"blocks":[{"tag":"Events","attrs":{},"children":[{"tag":"UnknownEvent","attrs":{},"children":[]}]}]});
  let table:WeaponTemplateTable=serde_json::from_value(serde_json::json!({
   "moves":{"Fixture":[row(1),row(2),row(3),row(4)]},"templates":{}
  })).unwrap();
  let mut a=Actor::new(0.,1.,crate::inventory::Weapon::Fists);
  a.source_registration_filter.exclusions=SourceExclusionList::Present(vec!["Excluded".into()]);
  for order in 1..=4{a.source_registration_filter.aliases.insert(order,if order==4{vec!["Excluded".into()]}else{vec![]});}
  a.source_registration_filter.event_bindings.insert(1,SourceEventBinding{codes:vec![2],extra:false});
  a.source_registration_filter.event_bindings.insert(2,SourceEventBinding{codes:vec![9],extra:false});
  let mut cache=None;
  SourceLockRegistry::refresh(&mut cache,&table,&a,None,None);
  let registry=cache.as_ref().unwrap();
  assert_eq!(registry.event_membership(1,2),Some(true));
  assert_eq!(registry.event_membership(2,2),Some(false));
  assert_eq!(registry.event_membership(3,2),None);
  assert_eq!(registry.event_membership(4,2),Some(false));
  let probes=(1..=4).map(|order|SourceWeaponTemplateProbe{
   direct_order:order,declarations:vec![],unresolved_templates:vec![],
   priority:Some(100),no_animation:Some(false),direct_admission:Some(true),merged_blocks:None,
   merged_conditions:None,merged_locks:registry.probe(order),lock_registration_pending:false,
   registration_admission:registry.admission(order),registration_event_membership:registry.event_membership(order,2),
   merged_key_event:None,inheritance_pending:false,
  }).collect();
  let rank=rank_weapon_candidate_rows(&[(Move::Double,None,Some(probes))]);
  assert_eq!(rank.registered_candidates,vec![(Move::Double,1)]);
  assert_eq!(rank.registration_pending,vec![(Move::Double,3)]);
  assert_eq!(rank.registration_rejected,vec![(Move::Double,2),(Move::Double,4)]);
  // Registration is preselection only: legacy/local rankings remain independent.
  assert_eq!(rank.local_maxima[0].len(),4);
 }
 #[test]fn axe_kick_relative_entry_uses_reported_index_and_rejects_unrepresentable_frames(){
  assert_eq!(source_axe_relative_frame(5,0,20),Some(6));
  assert_eq!(source_axe_relative_frame(5,-3,20),Some(3));
  assert_eq!(source_axe_relative_frame(5,4,20),Some(10));
  assert_eq!(source_axe_relative_frame(0,-2,20),None);
  assert_eq!(source_axe_relative_frame(18,1,20),None);
  assert_eq!(source_axe_relative_frame(i32::MAX,0,20),None);
   assert_eq!(source_axe_relative_frame(0,-1,20),Some(0));
   assert_eq!(source_axe_relative_frame(18,0,20),Some(19));
   assert_eq!(source_axe_relative_frame(-1,1,20),None);
   assert_eq!(source_axe_relative_frame(0,0,0),None);
 }
 #[test]fn axe_kick_transition_parser_preserves_first_matching_row(){
  let mut table:WeaponTemplateTable=serde_json::from_value(serde_json::json!({
   "moves":{"AxeKick":[{"order":575,"name":"AxeKick","templates":[],"attrs":{"FileName":"air_axe_kick.bytes"},"child_tags":["Transitions"],"blocks":[],"transitions":[
    {"tag":"Transitions","attrs":{},"children":[
     {"tag":"Transition","attrs":{"FrameShift":"-2"},"children":[]},
     {"tag":"Transition","attrs":{"FrameShift":"8"},"children":[]}
    ]}
   ]}]},"templates":{}
  })).unwrap();
  let a=Actor::new(0.,1.,crate::inventory::Weapon::Fists);
  assert_eq!(source_axe_transition_shift(&table,&a),Some(Some(-2)));
  table.moves.get_mut("AxeKick").unwrap()[0].transitions=None;
  assert_eq!(source_axe_transition_shift(&table,&a),None);
 }
 #[test]fn resolved_attack_group_draws_once_and_never_chooses_an_unseeded_tie(){
  use crate::original_key_buffer::AdvancedAttack;
  let mapped=(0,SourceJointAttack::Mapped(Move::Punch,17));
  let perk=(1,SourceJointAttack::Perk(AdvancedAttack::ElbowStrike));
  let group=[(mapped,100),(perk,100)];
  assert_eq!(source_choose_resolved_attack(&group,None),None);
  assert_eq!(source_choose_resolved_attack(&group[..1],None),Some(mapped));
  assert_eq!(source_choose_resolved_attack(&[],None),None);
  let mut calls=0;
  let mut pick=|lo,hi|{calls+=1;assert_eq!((lo,hi),(0,2));Some(1)};
  assert_eq!(source_choose_resolved_attack(&group,Some(&mut pick)),Some(perk));
  assert_eq!(calls,1);
  let mut reject=|_:i32,_:i32|None;
  assert_eq!(source_choose_resolved_attack(&group,Some(&mut reject)),None);
  let mut empty=|_:i32,_:i32|->Option<i32>{panic!("empty group drew RNG")};
  assert_eq!(source_choose_resolved_attack(&[],Some(&mut empty)),None);
 }
 #[test]fn live_dispatch_uses_persistent_typed_side_slot_without_offline_rng_draw(){
  use crate::original_key_buffer::{KeyEvent,KeyEventKind,Snapshot,NativeSideMove};
  let mut c=Controls::default();
  let event=KeyEvent{kind:KeyEventKind::Pressed,key:9,snapshot:Snapshot::default()};
  c.native_advanced_events.push(event);
  c.native_physical_batch=c.native_advanced_events.take_main();
  let side=source_offline_side_maxima(&c).unwrap();
  assert!(side.is_empty());
  let winner=(0,SourceJointAttack::Mapped(Move::Punch,17));
  let group=[(winner,100)];
  let mut draws=0;
  assert_eq!(source_choose_live_attack(&mut c,&group,&side,Some(&mut |lo,hi|{
   draws+=1;assert_eq!((lo,hi),(0,1));Some(0)
  })),Some(winner));
  assert_eq!(draws,1);
  assert_eq!(c.native_side_slot.selected(),None);
  // Synthetic PvP side winner exercises the adapter, not an offline
  // eligibility assertion or a claim that the actual hint is executed.
  let side=[(NativeSideMove::TeleportOn,110)];
  assert_eq!(source_choose_live_attack(&mut c,&group,&side,Some(&mut |_,_|Some(0))),Some(winner));
  assert_eq!(c.native_side_slot.selected(),Some(NativeSideMove::TeleportOn));
  assert_eq!(source_choose_live_attack(&mut c,&group,&side,None),None);
  c.initialize_native_actor_input();
  assert_eq!(c.native_side_slot.selected(),None);
 }
 #[test]fn mixed_physical_press_conflict_blocks_legacy_button_order(){
  use crate::original_key_buffer::{KeyEvent,KeyEventKind,Snapshot};
  let mut c=Controls::default();
  let actor=Actor::new(0.,1.,crate::inventory::Weapon::Fists);
  for key in [9,10]{
   let event=KeyEvent{kind:KeyEventKind::Pressed,key,snapshot:Snapshot::default()};
   c.native_advanced_events.push(event.clone());
   c.native_weapon_priority_candidates.push((event,vec![],rank_weapon_candidate_rows(&[])));
  }
  c.native_physical_batch=c.native_advanced_events.take_main();
  c.punch=true;c.kick=true;
  assert!(source_mixed_attack_conflict(&c));
  source_update_owned_attack_holds(&mut c,&actor,true,true);
  assert_eq!(c.native_owned_attack_holds,[true,true]);
  assert!(source_owned_legacy_attack(&c,Move::Punch));
  assert!(source_owned_legacy_attack(&c,Move::Kick));
  assert!(!source_owned_legacy_attack(&c,Move::Forward));
  // Once the batch is gone, ownership persists until the physical release.
  c.native_physical_batch.clear();
  let release=KeyEvent{kind:KeyEventKind::Released,key:9,snapshot:Snapshot::default()};
  c.native_advanced_events.push(release);
  c.native_physical_batch=c.native_advanced_events.take_main();
  source_update_owned_attack_holds(&mut c,&actor,true,false);
  assert_eq!(c.native_owned_attack_holds,[false,true]);
  c.native_weapon_priority_candidates.reverse();
  assert!(source_mixed_attack_conflict(&c));
  c.magic=true;
  assert!(!source_mixed_attack_conflict(&c));
  c.magic=false;c.double=true;
  assert!(!source_mixed_attack_conflict(&c));
  c.double=false;
  c.native_weapon_priority_candidates.pop();
  assert!(!source_mixed_attack_conflict(&c));
 }
 #[test]fn unresolved_repeated_attack_batch_cannot_replay_held_button(){
  use crate::original_key_buffer::{KeyEvent,KeyEventKind,Snapshot};
  for key in [9u8,10]{
   for facing in [1.,-1.]{
    let actor=Actor::new(0.,facing,crate::inventory::Weapon::Fists);
    let mut c=Controls::default();
    for i in 0..12{
     let event=KeyEvent{kind:KeyEventKind::Pressed,key,snapshot:Snapshot{held:vec![if i%2==0{3}else{7}],recent:vec![key],..Default::default()}};
     c.native_advanced_events.push(event.clone());
     c.native_advanced_candidates.push((event.clone(),None));
     c.native_weapon_priority_candidates.push((event.clone(),vec![],rank_weapon_candidate_rows(&[])));
     if i<11{c.native_advanced_events.push(KeyEvent{kind:KeyEventKind::Released,..event});}
    }
    c.native_physical_batch=c.native_advanced_events.take_main();
    c.punch=key==9;c.kick=key==10;
    assert!(!source_mixed_attack_conflict(&c));
    assert!(source_repeated_attack_conflict(&c,facing as i32));
    source_update_owned_attack_holds(&mut c,&actor,true,true);
    assert!(c.native_owned_attack_holds[(key-9) as usize]);
    assert!(source_owned_legacy_attack(&c,if key==9{Move::Punch}else{Move::Kick}));
    c.native_weapon_priority_candidates.clear();c.native_advanced_candidates.clear();
    c.native_physical_batch.clear();
    source_update_owned_attack_holds(&mut c,&actor,true,false);
    assert!(c.native_owned_attack_holds[(key-9) as usize]);
    c.native_advanced_events.push(KeyEvent{kind:KeyEventKind::Released,key,snapshot:Snapshot::default()});
    c.native_physical_batch=c.native_advanced_events.take_main();
    source_update_owned_attack_holds(&mut c,&actor,true,false);
    assert_eq!(c.native_owned_attack_holds,[false,false]);
    assert!(!source_repeated_attack_conflict(&c,facing as i32));
   }
  }
 }
 #[test]fn two_early_specials_share_ordinary_maximum_and_event_order(){
  let ordinary=SourceJointAttack::Mapped(Move::Punch,17);
  let group=vec![((0,ordinary),220)];
  let tied=source_merge_two_early_specials(group.clone(),[((1,99),220),((0,98),220)],&[2]).unwrap();
  assert_eq!(tied,vec![((0,SourceJointAttack::EarlySpecial(98)),220),((1,SourceJointAttack::EarlySpecial(99)),220),((0,ordinary),220)]);
  assert_eq!(source_merge_two_early_specials(group.clone(),[((1,99),220),((0,98),230)],&[2]),Some(vec![((0,SourceJointAttack::EarlySpecial(98)),230)]));
  assert!(source_merge_two_early_specials(group,[((1,17),220),((0,98),220)],&[2]).is_none());
 }
 #[test]fn early_special_tie_uses_one_draw_and_preserves_exact_winner(){
  let candidate=SourceJointAttack::Mapped(Move::Punch,17);
  let group=vec![((0,candidate),220)];
  let mut calls=0;
  let mut first=|lo:i32,hi:i32|{calls+=1;assert_eq!((lo,hi),(0,2));Some(0)};
  assert_eq!(source_choose_early_special_tie(group.clone(),(1,99),220,&[0],&mut first),Some(((0,candidate),220)));
  assert_eq!(calls,1);
  let mut last=|lo:i32,hi:i32|{assert_eq!((lo,hi),(0,2));Some(1)};
  assert_eq!(source_choose_early_special_tie(group,(1,99),220,&[0],&mut last),Some(((1,SourceJointAttack::EarlySpecial(99)),220)));
 }
 #[test]fn blocked_early_special_tie_consumes_physical_batch_without_retry(){
  use crate::assets::ClipDb;
  use crate::original_key_buffer::{KeyEvent,KeyEventKind,Snapshot};
  let db:ClipDb=serde_json::from_str(include_str!("../assets/fight/clips.json")).unwrap();
  let lib=Library{db,pages:vec![],bg:Handle::default(),front:Handle::default()};
  for sign in [1.,-1.]{
   let a=Actor::new(0.,sign,crate::inventory::Weapon::Fists);
   let b=Actor::new(sign*50.,-sign,crate::inventory::Weapon::Fists);
   let mut c=Controls::default();
   c.native_special_tie_blocked=true;
   c.punch=true;c.kick=true;c.magic=true;c.ranged=true;
   for (key,kind) in [(9,KeyEventKind::Pressed),(10,KeyEventKind::Pressed),(10,KeyEventKind::Released)]{
    c.native_advanced_events.push(KeyEvent{key,kind,snapshot:Snapshot::default()});
   }
   let mut pending=(true,true);
   let mut draws=0;
   let mut range=|_:i32,_:i32|{draws+=1;Some(0)};
   assert_eq!(player_control_action_with_projectiles(&mut c,&a,Some(&b),Some(true),&lib,Some(&mut range),&mut pending),Move::Idle);
   assert_eq!(draws,0);
   assert_eq!(pending,(false,false));
   assert_eq!(c.native_owned_attack_holds,[true,false]);
   assert!(c.native_advanced_events.is_empty());
   assert!(!c.native_special_tie_blocked&&!c.magic&&!c.ranged);
   assert!(c.native_selected_attack_entry.is_none()&&c.native_selected_projectile.is_none());
   assert!(source_owned_legacy_attack(&c,Move::Punch));
  }
 }
 #[test]fn special_preemption_requires_strictly_higher_resolved_maximum(){
  let candidate=SourceJointAttack::Mapped(Move::Punch,17);
  let group=[((0,candidate),220)];
  assert!(source_special_has_higher_maximum(219,Some(&group)));
  assert!(!source_special_has_higher_maximum(220,Some(&group)));
  assert!(!source_special_has_higher_maximum(221,Some(&group)));
  assert!(!source_special_has_higher_maximum(1,None));
  assert!(!source_special_has_higher_maximum(1,Some(&[])));
 }
 #[test]fn stale_kibo_wait_entry_does_not_claim_ordinary_attack(){
  let mut a=Actor::new(0.,1.,crate::inventory::Weapon::Fists);
  let b=Actor::new(200.,-1.,crate::inventory::Weapon::Fists);
  let id="PERK_ABILITY_KIBO_THOUSANDS_CUT";
  a.enchants.retain(|p|p.id!=id);
  a.status.extra.boss_wait.insert(id.into(),0);
  let before=a.anim.action;
  let cooldown=a.cooldown;
  assert!(!source_try_kibo(&mut a,&b));
  assert_eq!(a.anim.action,before);
  assert_eq!(a.cooldown,cooldown);
  assert_eq!(a.status.extra.boss_wait.get(id),Some(&0));
 }
 #[test]fn selected_boss_route_requires_exact_controller_and_perk(){
  let a=Actor::new(0.,1.,crate::inventory::Weapon::Fists);
  assert!(source_boss_projectile_target(&a,"PERK_ABILITY_KIBO_THOUSANDS_CUT","StellarBladePlayerStart").is_none());
  assert!(source_boss_projectile_target(&a,"PERK_ASSISTANTS","AssistantTitanRiflePlayer").is_none());
  assert!(source_boss_projectile_target(&a,"PERK_ASSISTANT_TITAN","AssistantLongKatanaPlayer").is_none());
  let selected=SourceProjectileSelection{magic:false,name:"StellarBladePlayerStart",order:3,
   clip:"unbound".into(),item:"PERK_ABILITY_KIBO_THOUSANDS_CUT".into(),boss:Some("PERK_ABILITY_KIBO_THOUSANDS_CUT".into())};
  assert_eq!(source_selected_boss_id(&selected),Some("PERK_ABILITY_KIBO_THOUSANDS_CUT"));
  assert!(!source_projectile_selection_matches(&selected,&a,false,false,None));
  assert!(!source_projectile_selection_matches(&selected,&a,false,false,Some("PERK_ASSISTANT_TITAN")));
  assert!(!source_projectile_selection_matches(&selected,&a,false,false,Some("PERK_ABILITY_KIBO_THOUSANDS_CUT")));
 }
 #[test]fn joint_projectile_and_melee_share_one_ordered_maximum_and_rng(){
  let melee=SourceJointAttack::Mapped(Move::Punch,17);
  let spell=SourceJointAttack::Projectile(0,"FireballPlayer",1006);
  let magic=SourceProjectileBounds{ceiling:Some(110),admitted:vec![("FireballPlayer",1006,110)],first_event:std::collections::BTreeMap::from([(1006,0)]),unresolved:None};
  let group=source_joint_projectile_maxima(vec![((0,melee),110)],[Some(&magic),None],(true,false),&[1]).unwrap();
  assert_eq!(group,vec![((0,spell),110),((0,melee),110)]);
  let mut draws=0;
  let mut range=|lo,hi|{draws+=1;assert_eq!((lo,hi),(0,2));Some(0)};
  assert_eq!(source_choose_resolved_attack(&group,Some(&mut range)),Some((0,spell)));
  assert_eq!(draws,1);
  assert_eq!(source_joint_projectile_maxima(vec![((0,melee),130)],[Some(&magic),None],(true,false),&[1]),Some(vec![((0,melee),130)]));
  let unknown=SourceProjectileBounds{unresolved:Some(130),..magic};
  assert!(source_joint_projectile_maxima(vec![((0,melee),130)],[Some(&unknown),None],(true,false),&[1]).is_none());
 }
 #[test]fn projectile_winner_preserves_exact_row_and_rejects_unresolved_maximum(){
  let magic=SourceProjectileBounds{ceiling:Some(110),admitted:vec![("FireballPlayer",1006,110)],unresolved:None,..Default::default()};
  let ranged=SourceProjectileBounds{ceiling:Some(110),admitted:vec![("RangedShurikenPlayer",969,110)],unresolved:None,..Default::default()};
  assert_eq!(source_unique_projectile_winner([Some(&magic),Some(&ranged)],(true,false)),Some((0,"FireballPlayer",1006)));
  assert_eq!(source_unique_projectile_winner([Some(&magic),Some(&ranged)],(true,true)),None);
  assert_eq!(source_unique_projectile_winner([Some(&magic),None],(true,true)),None);
  let directed=SourceProjectileBounds{ceiling:Some(650),admitted:vec![("StellarBladePlayerStart",3,650)],unresolved:Some(110),..Default::default()};
  assert_eq!(source_unique_projectile_winner([Some(&magic),Some(&directed)],(true,true)),Some((1,"StellarBladePlayerStart",3)));
  let unknown=SourceProjectileBounds{unresolved:Some(650),..directed};
  assert_eq!(source_unique_projectile_winner([Some(&magic),Some(&unknown)],(true,true)),None);
 }
 #[test]fn projectile_priority_ceiling_never_promotes_unknown_or_tied_rows(){
  assert!(source_projectile_request_survives(None,Some(6500)));
  assert!(!source_projectile_request_survives(Some(None),None));
  assert!(!source_projectile_request_survives(Some(Some(110)),Some(130)));
  assert!(source_projectile_request_survives(Some(Some(110)),Some(110)));
  assert!(source_projectile_request_survives(Some(Some(650)),Some(130)));
  assert!(source_projectile_request_survives(Some(Some(110)),None));
 }
 #[test]fn projectile_index_retains_direct_and_inherited_exact_rows(){
  let table:WeaponTemplateTable=serde_json::from_value(serde_json::json!({
   "moves":{
    "Plain":[{"order":1,"name":"Plain","templates":[],"blocks":[]}],
    "Same":[{"order":2,"name":"Same","templates":["RangedKeys"],"blocks":[]},
            {"order":3,"name":"Same","templates":[],"blocks":[{"tag":"Conditions","attrs":{},"children":[{"tag":"Keys","attrs":{},"children":[{"tag":"Key","attrs":{"Type":"Magic","PressType":"Tap"},"children":[]}]}]}]}],
    "Unknown":[{"order":4,"name":"Unknown","templates":["Missing"],"blocks":[]}]
   },
   "templates":{"RangedKeys":[{"order":0,"name":"RangedKeys","templates":[],"blocks":[{"tag":"Conditions","attrs":{},"children":[{"tag":"Keys","attrs":{},"children":[{"tag":"Key","attrs":{"Type":"Ranged","PressType":"Tap"},"children":[]}]}]}]}]}
  })).unwrap();
  let index=source_projectile_candidate_index(&table);
  assert_eq!(index[0],vec![("Same",3),("Unknown",4)]);
  assert_eq!(index[1],vec![("Same",2),("Unknown",4)]);
  // Verify the exact named declarations from the original audit as well.
  let index=source_projectile_candidate_orders();
  for (slot,name,order) in [(0,"FireballPlayer",1006),(1,"StellarBladePlayerStart",3),(1,"SpaceTimeSlashPlayerStart",7),(1,"ItuSpaceCuts",22),(1,"RangedShurikenPlayer",969)]{
   assert!(index[slot].contains(&(name,order)),"missing authored projectile declaration {name}");
  }
 }
 #[test]fn resolved_winner_authorizes_only_exact_projectile_request(){
  let magic=SourceJointAttack::Projectile(0,"FireballPlayer",1006);
  let ranged=SourceJointAttack::Projectile(1,"RangedShurikenPlayer",969);
  let melee=SourceJointAttack::Mapped(Move::Punch,17);
  assert_eq!(source_selected_projectile_requests(true,magic,true),(true,false));
  assert_eq!(source_selected_projectile_requests(true,ranged,true),(false,true));
  assert_eq!(source_selected_projectile_requests(true,magic,false),(false,false));
  assert_eq!(source_selected_projectile_requests(false,magic,true),(false,false));
  assert_eq!(source_selected_projectile_requests(true,melee,true),(false,false));
 }
 #[test]fn unresolved_physical_projectile_conflicts_never_replay_a_second_selector(){
  use crate::original_key_buffer::{KeyEvent,KeyEventKind,Snapshot};
  let batch=|keys:&[(u8,KeyEventKind)]|{
   let mut c=Controls::default();
   for &(key,kind) in keys{
    c.native_advanced_events.push(KeyEvent{key,kind,snapshot:Snapshot::default()});
   }
   c.native_physical_batch=c.native_advanced_events.take_main();
   c
  };
  use KeyEventKind::{Pressed,Released};
  for (projectile,pending) in [(12,(true,false)),(11,(false,true))]{
   for melee in [9,10]{
    for keys in [[(projectile,Pressed),(melee,Pressed)],[(melee,Pressed),(projectile,Pressed)]]{
     let c=batch(&keys);
     assert!(source_unresolved_projectile_conflict(&c,pending));
     assert!(source_unmerged_projectile_blocks(&c,pending,false));
     assert!(!source_unmerged_projectile_blocks(&c,pending,true));
     assert!(!source_unresolved_projectile_conflict(&c,(false,false)));
    }
   }
   assert!(!source_unresolved_projectile_conflict(&batch(&[(projectile,Pressed)]),pending));
   assert!(!source_unresolved_projectile_conflict(&batch(&[(projectile,Pressed),(9,Released)]),pending));
   assert!(!source_unresolved_projectile_conflict(&batch(&[(projectile,Released),(9,Pressed)]),pending));
   assert!(!source_unresolved_projectile_conflict(&batch(&[(9,Pressed)]),pending));
  }
  assert!(source_unresolved_projectile_conflict(&batch(&[(11,Pressed),(12,Pressed)]),(true,true)));
  assert!(!source_unresolved_projectile_conflict(&Controls::default(),(true,true)));
 }
 #[test]fn pending_projectile_requests_do_not_disable_native_melee_ownership(){
  use crate::original_key_buffer::{KeyEvent,KeyEventKind,Snapshot};
  let mut c=Controls::default();
  c.magic=true;c.ranged=true;c.punch=true;
  let event=KeyEvent{kind:KeyEventKind::Pressed,key:9,snapshot:Snapshot::default()};
  c.native_advanced_events.push(event.clone());
  c.native_weapon_priority_candidates.push((event,vec![],rank_weapon_candidate_rows(&[])));
  c.native_physical_batch=c.native_advanced_events.take_main();
  let pending=source_take_projectile_requests(&mut c);
  assert_eq!(pending,(true,true));
  assert!(!c.magic&&!c.ranged);
  let a=Actor::new(0.,1.,crate::inventory::Weapon::Fists);
  source_update_owned_attack_holds(&mut c,&a,true,true);
  assert!(source_owned_legacy_attack(&c,Move::Punch));
  source_restore_projectile_requests(&mut c,pending);
  assert!(c.magic&&c.ranged);
  assert_eq!(c.native_owned_attack_holds,[true,false]);
  let pending=source_take_projectile_requests(&mut c);
  assert!(source_owned_legacy_attack(&c,Move::Punch));
  source_restore_projectile_requests(&mut c,pending);
 }
 #[test]fn admitted_special_consumes_physical_press_and_release_without_legacy_replay(){
  use crate::original_key_buffer::{KeyEvent,KeyEventKind,Snapshot,PunchSequence};
  let mut c=Controls::default();
  let edge=|key,kind|KeyEvent{key,kind,snapshot:Snapshot::default()};
  c.punch=true;c.kick=true;c.double=true;
  c.magic=true;c.ranged=true;c.super_attack=true;c.grab=true;c.grab_direction=Some(Move::Forward);c.roll_tap=Some(Move::Roll);
  c.native_punch_sequence=Some(PunchSequence::Double);
  c.native_directional_attack=Some(Move::Heavy);
  c.native_selected_ordinary_attack=Some(Move::Heavy);
  c.native_selected_attack_entry=Some((Move::Heavy,None));
  c.native_advanced_events.push(edge(9,KeyEventKind::Pressed));
  c.native_advanced_events.push(edge(10,KeyEventKind::Pressed));
  c.native_advanced_events.push(edge(10,KeyEventKind::Released));
  source_consume_special_attack_batch(&mut c,true);
  assert_eq!(c.native_owned_attack_holds,[true,false]);
  assert!(source_owned_legacy_attack(&c,Move::Punch));
  assert!(!source_owned_legacy_attack(&c,Move::Kick));
  assert!(c.native_advanced_events.is_empty());
  assert!(c.native_physical_batch.is_empty()&&c.native_advanced_candidates.is_empty()&&c.native_weapon_priority_candidates.is_empty());
  assert!(c.native_directional_attack.is_none()&&c.native_selected_ordinary_attack.is_none()&&c.native_selected_attack_entry.is_none());
  assert!(c.native_punch_sequence.is_none()&&!c.double);
  assert!(!c.magic&&!c.ranged&&!c.super_attack&&!c.grab);
  assert!(c.grab_direction.is_none()&&c.roll_tap.is_none());
  assert_eq!(source_take_projectile_requests(&mut c),(false,false));
  // Legacy double without a native sequence must also be consumed.
  c.double=true;
  source_consume_special_attack_batch(&mut c,true);
  assert!(!c.double);
  assert_eq!(c.native_owned_attack_holds,[true,false]);
  c.native_advanced_events.push(edge(9,KeyEventKind::Released));
  source_consume_special_attack_batch(&mut c,true);
  assert_eq!(c.native_owned_attack_holds,[false,false]);
  assert!(!source_owned_legacy_attack(&c,Move::Punch));
 }
 #[test]fn native_owned_press_cannot_replay_legacy_attack_on_later_ticks(){
  let mut c=Controls::default();
  source_owned_attack_edge(&mut c.native_owned_attack_holds,10,true,true);
  c.kick=true;
  assert!(source_owned_legacy_attack(&c,Move::Kick));
  assert!(source_owned_legacy_attack(&c,Move::HighKick));
  assert!(!source_owned_legacy_attack(&c,Move::Punch));
  assert!(!source_owned_legacy_attack(&c,Move::Forward));
  // A new physical key can be processed while the first stays held.
  source_owned_attack_edge(&mut c.native_owned_attack_holds,9,true,true);
  assert!(source_owned_legacy_attack(&c,Move::Punch));
  source_owned_attack_edge(&mut c.native_owned_attack_holds,10,false,false);
  assert!(!source_owned_legacy_attack(&c,Move::Kick));
  assert!(source_owned_legacy_attack(&c,Move::Punch));
  source_owned_attack_edge(&mut c.native_owned_attack_holds,9,true,false);
  assert!(!source_owned_legacy_attack(&c,Move::Punch));
  source_owned_attack_edge(&mut c.native_owned_attack_holds,9,true,true);
  c.double=true;
  assert!(!source_owned_legacy_attack(&c,Move::Double),"explicit shortcut remains independent");
  c.initialize_native_actor_input();
  assert_eq!(c.native_owned_attack_holds,[false;2]);
 }
 #[test]fn original_axe_kick_transition_is_backflip_semi_uninterrupt_plus_one(){
  let table=source_weapon_template_table();
  let [row]=table.moves["AxeKick"].as_slice()else{panic!("ambiguous AxeKick row")};
  let [container]=row.transitions.as_ref().unwrap().as_slice()else{panic!("missing transition container")};
  let [transition]=container.children.as_slice()else{panic!("unexpected transition count")};
  assert_eq!(transition.attrs.get("FrameShift").map(String::as_str),Some("1"));
  let [conditions]=transition.children.as_slice()else{panic!("missing transition conditions")};
  assert_eq!(conditions.children.iter().map(|n|(n.tag.as_str(),n.attrs.get("Name").map(String::as_str))).collect::<Vec<_>>(),
   vec![("CurrentAnimation",Some("BackFlip")),("CurrentInterval",Some("SemiUninterrupt"))]);
 }
 #[test]fn uploaded_jump_chain_declarations_match_pinned_source(){
  let table=source_weapon_template_table();
  for (name,old,shift) in [("DoubleJumpKick","ReverseJumpKick","3"),("BackFlipKick","AxeKick","1")]{
   let [row]=table.moves[name].as_slice()else{panic!("ambiguous {name}")};
   let [container]=row.transitions.as_ref().unwrap().as_slice()else{panic!("missing {name} transitions")};
   let [transition]=container.children.as_slice()else{panic!("unexpected {name} transitions")};
   assert_eq!(transition.attrs.get("FrameShift").map(String::as_str),Some(shift));
   let [conditions]=transition.children.as_slice()else{panic!("missing conditions")};
   assert_eq!(conditions.children.iter().map(|n|(n.tag.as_str(),n.attrs.get("Name").map(String::as_str))).collect::<Vec<_>>(),
    vec![("CurrentAnimation",Some(old)),("CurrentInterval",Some("SemiUninterrupt"))]);
  }
 }
 #[test]fn axe_kick_shifted_native_entry_from_live_backflip_on_both_sides(){
  use crate::assets::ClipDb;
  let mut db:ClipDb=serde_json::from_str(include_str!("../assets/fight/clips.json")).unwrap();
  crate::equipment::add_clips(&mut db);crate::ragdoll::add_clips(&mut db);
  let lib=Library{db,pages:vec![],bg:Handle::default(),front:Handle::default()};
  for sign in [1.,-1.]{
   let mut a=Actor::new(0.,sign,crate::inventory::Weapon::Fists);
   crate::equipment::equip(&mut a,"Fists".into(),"ARMOR_SENSEI_KENDO".into(),"HEAD_KENJI".into(),"NoRanged".into());
   for _ in 0..3{
    animate(&mut a,Move::Idle,&lib);physics::prepare_event_step(&mut a,&lib);
    physics::advance(&mut a,true,&lib);physics::capture(&mut a,&lib);
   }
   animate(&mut a,Move::BackFlip,&lib);
   assert_eq!(a.anim.action,Move::BackFlip);
   let mut verified=0;
   for _ in 0..180{
    if a.anim.action!=Move::BackFlip{break}
    physics::prepare_event_step(&mut a,&lib);
    physics::advance(&mut a,true,&lib);physics::capture(&mut a,&lib);
    if let Some(state)=physics::source_live_local_animation(&a){
     if state.name=="BackFlip"&&state.semi_uninterrupt&&!state.uninterrupt{
      assert_eq!(source_axe_transition_shift(source_weapon_template_table(),&a),Some(Some(1)));
      if let Some(Some(w))=source_axe_entry(&a,&lib){
       let old=physics::axe_kick_shift_source_frame(&a).unwrap();
       let mut probe=a.clone();
       animate_with_transition_context(&mut probe,Move::AxeKick,&lib,None,true,Some((Move::AxeKick,Some(w))));
       assert_eq!(probe.anim.action,Move::AxeKick);
       assert_eq!(crate::combat_timing::axe_kick_clock_entry(&probe,&lib),Some((old+2) as usize));
       physics::prepare_event_step(&mut probe,&lib);
       assert_eq!(physics::native_event_index(&probe),Some(old+2));
       verified+=1;
      }
     }
    }
    animate(&mut a,Move::Idle,&lib);
   }
   assert!(verified>0,"no verified BackFlip to AxeKick entry facing {sign}");
  }
 }
 #[test]fn ordinary_regular_entry_rejects_direct_inherited_and_unknown_transitions(){
  let mut table:WeaponTemplateTable=serde_json::from_value(serde_json::json!({
   "moves":{"Test":[{"order":1,"name":"Test","templates":["T"],"attrs":{"FileName":"test.bytes"},"child_tags":[],"blocks":[],"transitions":[]}]},
   "templates":{"T":[{"order":2,"name":"T","templates":[],"attrs":{"Name":"T"},"child_tags":[],"blocks":[],"transitions":[]}]}
  })).unwrap();
  assert!(source_ordinary_regular_target(&table,"Test","test"));
  assert!(!source_ordinary_regular_target(&table,"Test","wrong"));
  table.templates.get_mut("T").unwrap()[0].child_tags=Some(vec!["Transitions".into()]);
  assert!(!source_ordinary_regular_target(&table,"Test","test"));
  table.templates.get_mut("T").unwrap()[0].child_tags=Some(vec![]);
  table.moves.get_mut("Test").unwrap()[0].transitions=None;
  assert!(!source_ordinary_regular_target(&table,"Test","test"));
 }
 #[test]fn conditional_transition_fallback_requires_every_override_to_be_false(){
  let a=Actor::new(0.,1.,crate::inventory::Weapon::Fists);
  let mut table:WeaponTemplateTable=serde_json::from_value(serde_json::json!({
   "moves":{"Test":[{"order":1,"name":"Test","templates":["T"],"attrs":{"Name":"Test","FileName":"test.bytes"},"child_tags":["Transitions"],"blocks":[],"transitions":[
    {"tag":"Transitions","attrs":{},"children":[{"tag":"Transition","attrs":{"FrameShift":"2"},"children":[{"tag":"Conditions","attrs":{"Not":"1"},"children":[]}]}]}
   ]}]},
   "templates":{"T":[{"order":2,"name":"T","templates":[],"attrs":{"Name":"T"},"child_tags":[],"blocks":[],"transitions":[]}]}
  })).unwrap();
  assert!(source_unshifted_transition_target(&table,&a,"Test","test"));
  assert!(!source_unshifted_transition_target(&table,&a,"Test","wrong"));
  let condition=&mut table.moves.get_mut("Test").unwrap()[0].transitions.as_mut().unwrap()[0].children[0].children[0];
  condition.attrs.clear();
  assert_eq!(source_weapon_transition_shift(&table,&a,"Test","test"),Some(Some(2)));
  let condition=&mut table.moves.get_mut("Test").unwrap()[0].transitions.as_mut().unwrap()[0].children[0].children[0];
  condition.tag="Unknown".into();
  assert_eq!(source_weapon_transition_shift(&table,&a,"Test","test"),None);
  let transitions=&mut table.moves.get_mut("Test").unwrap()[0].transitions.as_mut().unwrap()[0].children;
  transitions.insert(0,WeaponXmlNode{tag:"Transition".into(),attrs:[("FrameShift".into(),"-3".into())].into_iter().collect(),children:vec![]});
  assert_eq!(source_weapon_transition_shift(&table,&a,"Test","test"),Some(Some(-3)));
 }
 #[test]fn selected_weapon_ordinary_entry_keeps_exact_order_and_inactive_override(){
  use crate::original_training_descriptors::SourceTransitionEntry;
  let a=Actor::new(0.,1.,crate::inventory::Weapon::Fists);
  let row=|order:usize,not:&str|serde_json::json!({"order":order,"name":"Test","templates":["T"],"attrs":{"FileName":"test.bytes"},"child_tags":["Transitions"],"blocks":[],"transitions":[
   {"tag":"Transitions","attrs":{},"children":[{"tag":"Transition","attrs":{"FrameShift":"2"},"children":[{"tag":"Conditions","attrs":{"Not":not},"children":[]}]}]}
  ]});
  let mut table:WeaponTemplateTable=serde_json::from_value(serde_json::json!({
   "moves":{"Test":[row(7,"1"),row(9,"0")]},
   "templates":{"T":[{"order":2,"name":"T","templates":[],"attrs":{"Name":"T"},"child_tags":[],"blocks":[],"transitions":[]}]}
  })).unwrap();
  let resolve=|table:&WeaponTemplateTable,order|source_weapon_transition_entry_for_order(table,&a,"Test","test",None,None,None,Some(order));
  assert_eq!(resolve(&table,7),Some(None));
  assert_eq!(resolve(&table,9),Some(Some(SourceTransitionEntry{relative:true,frame:2})));
  assert!(source_selected_ordinary_transition_target(&table,"Test","test",7));
  assert!(!source_selected_ordinary_transition_target(&table,"Test","test",8));
  assert!(!source_selected_ordinary_transition_target(&table,"Test","wrong",7));
  assert!(!source_ordinary_regular_target(&table,"Test","test"));
  let condition=&mut table.moves.get_mut("Test").unwrap()[0].transitions.as_mut().unwrap()[0].children[0].children[0];
  condition.tag="Unknown".into();
  assert_eq!(resolve(&table,7),None);
  table.templates.get_mut("T").unwrap()[0].child_tags=Some(vec!["Transitions".into()]);
  assert!(!source_selected_ordinary_transition_target(&table,"Test","test",7));
  table.templates.get_mut("T").unwrap()[0].child_tags=Some(vec![]);
  table.templates.get_mut("T").unwrap()[0].transitions=None;
  assert!(!source_selected_ordinary_transition_target(&table,"Test","test",7));
  table.moves.get_mut("Test").unwrap()[1].order=7;
  assert!(!source_selected_ordinary_transition_target(&table,"Test","test",7));
  assert_eq!(resolve(&table,7),None);
 }
 #[test]fn selected_transition_order_disambiguates_same_name_rows(){
  use crate::original_training_descriptors::SourceTransitionEntry;
  let a=Actor::new(0.,1.,crate::inventory::Weapon::Fists);
  let row=|order:usize,shift:&str|serde_json::json!({"order":order,"name":"Test","templates":[],"attrs":{"FileName":"test.bytes"},"child_tags":["Transitions"],"blocks":[],"transitions":[
   {"tag":"Transitions","attrs":{},"children":[{"tag":"Transition","attrs":{"FrameShift":shift},"children":[]}]}
  ]});
  let mut table:WeaponTemplateTable=serde_json::from_value(serde_json::json!({"moves":{"Test":[row(7,"2"),row(9,"-1")]},"templates":{}})).unwrap();
  assert_eq!(source_weapon_transition_entry(&table,&a,"Test","test"),None);
  for (order,frame) in [(7,2),(9,-1)]{
   assert_eq!(source_weapon_transition_entry_for_order(&table,&a,"Test","test",None,None,None,Some(order)),
    Some(Some(SourceTransitionEntry{relative:true,frame})));
  }
  assert_eq!(source_weapon_transition_entry_for_order(&table,&a,"Test","test",None,None,None,Some(8)),None);
  assert_eq!(source_weapon_transition_entry_for_order(&table,&a,"Test","wrong",None,None,None,Some(7)),None);
  table.moves.get_mut("Test").unwrap()[1].order=7;
  assert_eq!(source_weapon_transition_entry_for_order(&table,&a,"Test","test",None,None,None,Some(7)),None);
 }
 #[test]fn native_transition_reader_uses_root_child_not_template_list(){
  let a=Actor::new(0.,1.,crate::inventory::Weapon::Fists);
  let mut table:WeaponTemplateTable=serde_json::from_value(serde_json::json!({
   "moves":{"Test":[{"order":1,"name":"Test","templates":["T"],"attrs":{"Name":"Test","FileName":"test.bytes"},"child_tags":["Transitions"],"blocks":[],"transitions":[
    {"tag":"Transitions","attrs":{},"children":[{"tag":"Transition","attrs":{"FrameShift":"2"},"children":[]}]}
   ]}]},
   "templates":{"T":[{"order":2,"name":"T","templates":[],"attrs":{"Name":"T"},"child_tags":["Transitions"],"blocks":[],"transitions":[
    {"tag":"Transitions","attrs":{},"children":[{"tag":"Transition","attrs":{"FrameShift":"-3"},"children":[]}]}
   ]}]}
  })).unwrap();
  assert_eq!(source_weapon_transition_shift(&table,&a,"Test","test"),Some(Some(2)));
  let direct=&mut table.moves.get_mut("Test").unwrap()[0];
  direct.transitions.as_mut().unwrap()[0].children[0].children.push(WeaponXmlNode{tag:"Conditions".into(),attrs:[("Not".into(),"1".into())].into_iter().collect(),children:vec![]});
  assert_eq!(source_weapon_transition_shift(&table,&a,"Test","test"),Some(None));
  let direct=&mut table.moves.get_mut("Test").unwrap()[0];
  direct.child_tags=Some(vec![]);
  direct.transitions=Some(vec![]);
  assert_eq!(source_weapon_transition_shift(&table,&a,"Test","test"),Some(None));
  table.moves.get_mut("Test").unwrap()[0].transitions=None;
  assert_eq!(source_weapon_transition_shift(&table,&a,"Test","test"),None);
 }
 #[test]fn native_transition_parser_accepts_absolute_and_relative_entry_arguments(){
  use crate::original_training_descriptors::SourceTransitionEntry;
  let a=Actor::new(0.,1.,crate::inventory::Weapon::Fists);
  let mut table:WeaponTemplateTable=serde_json::from_value(serde_json::json!({
   "moves":{"Test":[{"order":1,"name":"Test","templates":[],"attrs":{"FileName":"test.bytes"},"child_tags":["Transitions"],"blocks":[],"transitions":[
    {"tag":"Transitions","attrs":{},"children":[{"tag":"Transition","attrs":{"FirstFrame":"7"},"children":[]}]}
   ]}]},"templates":{}
  })).unwrap();
  let resolve=|t:&WeaponTemplateTable|source_weapon_transition_entry(t,&a,"Test","test");
  assert_eq!(resolve(&table),Some(Some(SourceTransitionEntry{relative:false,frame:7})));
  assert_eq!(resolve(&table).unwrap().unwrap().resolve_frame(None,2,20).unwrap().raw,7);
  let attrs=&mut table.moves.get_mut("Test").unwrap()[0].transitions.as_mut().unwrap()[0].children[0].attrs;
  attrs.insert("FrameShift".into(),"-2".into());
  assert_eq!(resolve(&table),Some(Some(SourceTransitionEntry{relative:true,frame:-2})));
  let attrs=&mut table.moves.get_mut("Test").unwrap()[0].transitions.as_mut().unwrap()[0].children[0].attrs;
  attrs.clear();
  assert_eq!(resolve(&table),Some(Some(SourceTransitionEntry{relative:false,frame:0})));
  let attrs=&mut table.moves.get_mut("Test").unwrap()[0].transitions.as_mut().unwrap()[0].children[0].attrs;
  attrs.insert("FirstFrame".into(),"-1".into());
  assert_eq!(resolve(&table).unwrap().unwrap().resolve_frame(None,2,20).unwrap().raw,2);
  assert!(!source_unshifted_transition_target(&table,&a,"Test","test"));
 }
 #[test]fn transition_context_preserves_unknown_enemy_and_round_predicates(){
  let a=Actor::new(0.,1.,crate::inventory::Weapon::Fists);
  let b=Actor::new(100.,-1.,crate::inventory::Weapon::Fists);
  let node=|tag:&str,attrs:&[(&str,&str)]|WeaponXmlNode{tag:tag.into(),attrs:attrs.iter().map(|(k,v)|(k.to_string(),v.to_string())).collect(),children:vec![]};
  let fight=node("RoundStage",&[("Name","Fight")]);
  assert_eq!(source_transition_condition(&fight,&a,"Test",Some(&b),Some(true),None),Some(true));
  assert_eq!(source_transition_condition(&fight,&a,"Test",Some(&b),Some(false),None),Some(false));
  assert_eq!(source_transition_condition(&fight,&a,"Test",None,None,None),None);
  let enemy=node("CurrentAnimation",&[("Player","Enemy"),("Name","Idle"),("Not","1")]);
  assert_eq!(source_transition_condition(&enemy,&a,"Test",None,Some(true),None),None);
  assert_eq!(source_transition_condition(&enemy,&a,"Test",Some(&b),Some(true),None),None);
  let group=WeaponXmlNode{tag:"Operator".into(),attrs:[("Type".into(),"Or".into())].into_iter().collect(),children:vec![fight,enemy]};
  assert_eq!(source_transition_condition(&group,&a,"Test",None,Some(true),None),Some(true));
  assert_eq!(source_transition_condition(&group,&a,"Test",None,Some(false),None),None);
 }
 #[test]fn ordinary_native_fallback_only_for_resolved_physical_batch(){
  use crate::original_key_buffer::{KeyEvent,KeyEventKind,Snapshot};
  let a=Actor::new(0.,1.,crate::inventory::Weapon::Fists);
  let mut c=Controls::default();
  let event=KeyEvent{kind:KeyEventKind::Pressed,key:10,snapshot:Snapshot::default()};
  let rows=vec![(Move::Kick,None,Some(vec![SourceWeaponTemplateProbe{
   direct_order:1,declarations:vec![],unresolved_templates:vec![],priority:Some(120),no_animation:Some(false),
   direct_admission:Some(false),merged_blocks:None,merged_conditions:Some(false),merged_locks:Some(true),
   lock_registration_pending:false,registration_admission:Some(true),registration_event_membership:Some(true),
   merged_key_event:Some(true),inheritance_pending:false,
  }]))];
  let ranking=rank_weapon_candidate_rows(&rows);
  c.native_weapon_priority_candidates.push((event,rows,ranking));
  assert!(source_ordinary_owns_legacy_fallback(&c,&a));
  c.native_weapon_priority_candidates[0].1[0].2=None;
  assert!(!source_ordinary_owns_legacy_fallback(&c,&a));
  c.native_weapon_priority_candidates.clear();
  assert!(!source_ordinary_owns_legacy_fallback(&c,&a));
 }
 #[test]fn multi_press_keeps_only_proven_inert_competitors_out_of_selection(){
  use crate::original_key_buffer::{KeyEvent,KeyEventKind,Snapshot,NativeKeyHistory,snapshot_direction};
  let mut c=Controls::default();
  let probe=|condition|SourceWeaponTemplateProbe{
   direct_order:1,declarations:vec![],unresolved_templates:vec![],priority:Some(120),no_animation:Some(false),
   direct_admission:condition,merged_blocks:Some(WeaponMergedBlocks{conditions:vec![],locks:vec![],events:vec![]}),
   merged_conditions:condition,merged_locks:Some(true),lock_registration_pending:false,
   registration_admission:Some(true),registration_event_membership:Some(true),
   merged_key_event:Some(true),inheritance_pending:false,
  };
  let event=|key|KeyEvent{kind:KeyEventKind::Pressed,key,snapshot:Snapshot::default()};
  let rows=|action,condition|vec![(action,None,Some(vec![probe(condition)]))];
  for (key,action,condition) in [(9,Move::Punch,Some(false)),(10,Move::Kick,Some(true))]{
   let e=event(key);let r=rows(action,condition);let ranking=rank_weapon_candidate_rows(&r);
   c.native_weapon_priority_candidates.push((e.clone(),r,ranking));
   c.native_advanced_candidates.push((e,Some(vec![])));
  }
  for facing in [1,-1]{
   assert!(source_inert_attack_event(&c,0,facing));
   assert_eq!(source_effective_attack_index(&c,facing),Some(1));
  }
  c.native_weapon_priority_candidates.reverse();c.native_advanced_candidates.reverse();
  assert_eq!(source_effective_attack_index(&c,1),Some(0));
  c.native_advanced_candidates[1].1=None;
  assert_eq!(source_effective_attack_index(&c,1),None);
  c.native_advanced_candidates[1].1=Some(vec![]);
  c.native_weapon_priority_candidates[1].1[0].2=Some(vec![probe(Some(true))]);
  assert_eq!(source_effective_attack_index(&c,1),None);
  c.native_weapon_priority_candidates[1].1[0].2=Some(vec![probe(Some(false))]);
  c.native_weapon_priority_candidates[0].1[0].2=Some(vec![probe(Some(false))]);
  assert_eq!(source_effective_attack_index(&c,1),None);
  c.native_weapon_priority_candidates[0].1[0].2=Some(vec![probe(Some(true))]);
  c.native_advanced_candidates[1].0=event(10);
  assert_eq!(source_effective_attack_index(&c,1),None);
  c.native_advanced_candidates[1].0=event(9);
  let mut h=NativeKeyHistory::default();h.press_event(snapshot_direction(5,false));
  let down=h.press_event(10).unwrap();
  // Find the actual straight-down snapshot via the source predicate,
  // rather than relying on an assumed direction numbering.
  let down=if crate::original_key_buffer::source_down_kick_candidates(&down,1).is_empty(){
   (1..=8).find_map(|d|{let mut h=NativeKeyHistory::default();h.press_event(snapshot_direction(d,false));
    let e=h.press_event(10)?;(!crate::original_key_buffer::source_down_kick_candidates(&e,1).is_empty()).then_some(e)}).unwrap()
  }else{down};
  c.native_weapon_priority_candidates[1].0=down.clone();c.native_advanced_candidates[1].0=down;
  assert_eq!(source_effective_attack_index(&c,1),None);
 }
 #[test]fn ordinary_multi_press_maximum_preserves_first_admitted_identity_and_ties(){
  use crate::original_key_buffer::{KeyEvent,KeyEventKind,Snapshot,AdvancedAttack};
  let mut c=Controls::default();
  let probe=|order,priority,condition|SourceWeaponTemplateProbe{
   direct_order:order,declarations:vec![],unresolved_templates:vec![],priority:Some(priority),no_animation:Some(false),
   direct_admission:condition,merged_blocks:Some(WeaponMergedBlocks{conditions:vec![],locks:vec![],events:vec![]}),
   merged_conditions:condition,merged_locks:Some(true),lock_registration_pending:false,
   registration_admission:Some(true),registration_event_membership:Some(true),
   merged_key_event:Some(true),inheritance_pending:false,
  };
  let event=|key|KeyEvent{kind:KeyEventKind::Pressed,key,snapshot:Snapshot::default()};
  for (key,action,order,priority) in [(9,Move::Punch,1,110),(10,Move::Kick,2,120)]{
   let e=event(key);let rows=vec![(action,None,Some(vec![probe(order,priority,Some(true))]))];
   let ranking=rank_weapon_candidate_rows(&rows);
   c.native_weapon_priority_candidates.push((e.clone(),rows,ranking));
   c.native_advanced_candidates.push((e,Some(vec![])));
  }
  for facing in [1,-1]{
   assert_eq!(source_effective_attack_index(&c,facing),None);
   assert_eq!(source_ordinary_attack_index(&c,facing),Some(1));
   assert_eq!(source_armed_mapped_choice(&c,facing,Move::Punch),Some((Move::Kick,1)));
   assert_eq!(source_armed_mapped_choice(&c,facing,Move::Kick),Some((Move::Kick,1)));
   assert_eq!(source_armed_mapped_choice(&c,facing,Move::Upper),None);
  }
  c.native_weapon_priority_candidates.reverse();c.native_advanced_candidates.reverse();
  assert_eq!(source_ordinary_attack_index(&c,1),Some(0));
  assert_eq!(source_armed_mapped_choice(&c,1,Move::Punch),Some((Move::Kick,0)));
  c.native_weapon_priority_candidates[1].1[0].2=Some(vec![probe(1,120,Some(true))]);
  assert_eq!(source_ordinary_attack_index(&c,1),None);
  assert_eq!(source_armed_mapped_choice(&c,1,Move::Punch),None);
  c.native_weapon_priority_candidates[1].1[0].2=Some(vec![probe(1,110,None)]);
  assert_eq!(source_ordinary_attack_index(&c,1),Some(0));
  assert_eq!(source_joint_attack_maxima(&c,1),Some(vec![((0,SourceJointAttack::Mapped(Move::Kick,2)),120)]));
  for pending in [120,121]{
   c.native_weapon_priority_candidates[1].1[0].2=Some(vec![probe(1,pending,None)]);
   assert!(source_joint_attack_maxima(&c,1).is_none());
  }
  let mut side=probe(1,110,None);side.no_animation=Some(true);
  c.native_weapon_priority_candidates[1].1[0].2=Some(vec![side]);
  assert!(source_joint_attack_maxima(&c,1).is_none(),"animated winner cannot resolve an unknown side effect");
  assert!(source_side_partition_conflict(&c));
  for condition in [Some(true),Some(false),None]{
   let mut isolated=Controls::default();
   let mut row=probe(1,110,condition);row.no_animation=Some(true);
   let rows=vec![(Move::Punch,None,Some(vec![row]))];
   let ranking=rank_weapon_candidate_rows(&rows);
   let e=event(9);
   isolated.native_advanced_events.push(e.clone());
   isolated.native_physical_batch=isolated.native_advanced_events.take_main();
   isolated.native_weapon_priority_candidates.push((e.clone(),rows,ranking));
   isolated.native_advanced_candidates.push((e,Some(vec![])));
   isolated.punch=true;
   let blocked=condition!=Some(false);
   assert_eq!(source_side_partition_conflict(&isolated),blocked);
   if blocked{
    let actor=Actor::new(0.,1.,crate::inventory::Weapon::Fists);
    source_update_owned_attack_holds(&mut isolated,&actor,true,true);
    assert!(source_owned_legacy_attack(&isolated,Move::Punch));
   }
   isolated.magic=true;
   assert!(!source_side_partition_conflict(&isolated),"explicit shortcut stays independent");
  }
  c.native_weapon_priority_candidates[1].1[0].2=Some(vec![probe(1,110,Some(true))]);
  c.native_advanced_candidates[1].1=Some(vec![AdvancedAttack::ElbowStrike]);
  let perk_priority=AdvancedAttack::ElbowStrike.source_priority();
  let maxima=source_joint_attack_maxima(&c,1).unwrap();
  assert_eq!(maxima[0].1,120.max(perk_priority));
  assert_eq!(source_multi_mapped_winner_index(&c,1),(perk_priority<120).then_some(0));
  // Force a cross-family tie independently of the authored priority.
  c.native_weapon_priority_candidates[0].1[0].2=Some(vec![probe(2,perk_priority,Some(true))]);
  c.native_weapon_priority_candidates[1].1[0].2=Some(vec![probe(1,perk_priority-1,Some(true))]);
  let tied=source_joint_attack_maxima(&c,1).unwrap();
  assert_eq!(tied.len(),2);
  assert!(source_joint_owns_batch(&c,1));
  assert_eq!(source_multi_mapped_winner_index(&c,1),None);
  c.native_advanced_candidates[1].1=Some(vec![AdvancedAttack::DoubleSweep,AdvancedAttack::DoubleSweep]);
  let higher=AdvancedAttack::DoubleSweep.source_priority();
  c.native_weapon_priority_candidates[0].1[0].2=Some(vec![probe(2,higher-1,Some(true))]);
  c.native_weapon_priority_candidates[1].1[0].2=Some(vec![probe(1,higher-2,Some(true))]);
  assert_eq!(source_joint_attack_maxima(&c,1),Some(vec![((1,SourceJointAttack::Perk(AdvancedAttack::DoubleSweep)),higher)]));
  c.native_advanced_candidates[1].1=None;
  assert!(source_joint_attack_maxima(&c,1).is_none());
  c.native_advanced_candidates[1].1=Some(vec![]);
  c.native_weapon_priority_candidates[0].1[0].2=Some(vec![probe(2,120,Some(true))]);
  c.native_weapon_priority_candidates[1].1[0].2=Some(vec![probe(2,120,Some(true))]);
  // Same declaration identity cannot be mapped to two distinct actions.
  assert_eq!(source_multi_mapped_winner_index(&c,1),None);
  // Mix a verified ordinary event with an explicitly routed Down
  // event. The closure stands in for sampled actor/opponent predicates.
  let mut h=crate::original_key_buffer::NativeKeyHistory::default();
  let down=(1..=8).find_map(|d|{h=crate::original_key_buffer::NativeKeyHistory::default();
   h.press_event(crate::original_key_buffer::snapshot_direction(d,false));
   let e=h.press_event(10)?;
   (!crate::original_key_buffer::source_down_kick_candidates(&e,1).is_empty()).then_some(e)
  }).unwrap();
  let mut mixed=Controls::default();
  let e=event(9);let rows=vec![(Move::Punch,None,Some(vec![probe(1,120,Some(true))]))];
  let rank=rank_weapon_candidate_rows(&rows);
  mixed.native_weapon_priority_candidates.push((e.clone(),rows,rank));
  mixed.native_advanced_candidates.push((e,Some(vec![])));
  let rank=rank_weapon_candidate_rows(&[]);
  mixed.native_weapon_priority_candidates.push((down.clone(),vec![],rank));
  mixed.native_advanced_candidates.push((down,Some(vec![])));
  use crate::original_key_buffer::DownKickCandidate;
  // A lower unknown Down row cannot veto a higher admitted weapon row.
  mixed.native_weapon_priority_candidates[0].1[0].2=Some(vec![probe(1,170,Some(true))]);
  let [animated,side]=source_joint_attack_partitions_with_down_bounds(&mixed,1,|_|Some((vec![(DownKickCandidate::Sweep,120)],Some(165)))).unwrap();
  assert_eq!(animated,vec![((0,SourceJointAttack::Mapped(Move::Punch,1)),170)]);
  assert!(side.is_empty());
  for pending in [170,171]{
   assert!(source_joint_attack_partitions_with_down_bounds(&mixed,1,|_|Some((vec![(DownKickCandidate::Sweep,120)],Some(pending)))).is_none());
  }
  mixed.native_weapon_priority_candidates[0].1[0].2=Some(vec![probe(1,120,Some(true))]);
  assert_eq!(source_joint_attack_maxima_with_down(&mixed,1,|_|Some(vec![(DownKickCandidate::LowKick,160)])),
   Some(vec![((1,SourceJointAttack::Down(DownKickCandidate::LowKick)),160)]));
  let group=source_joint_attack_maxima_with_down(&mixed,1,|_|Some(vec![(DownKickCandidate::Sweep,120)])).unwrap();
  assert_eq!(group,vec![((0,SourceJointAttack::Mapped(Move::Punch,1)),120),((1,SourceJointAttack::Down(DownKickCandidate::Sweep)),120)]);
  let mut rng=crate::original_key_buffer::NativeUnityIntRng::from_state([1,2,3,4]);
  assert_eq!(crate::original_key_buffer::native_random_maximum(&group,|lo,hi|Some(rng.range(lo,hi))),
   Some((1,SourceJointAttack::Down(DownKickCandidate::Sweep))));
  assert_eq!(rng.state(),[2,3,4,2061]);
  mixed.punch=true;mixed.kick=true;
  assert!(source_down_host_conflict(&mixed,false));
  assert!(!source_down_host_conflict(&mixed,true));
  mixed.magic=true;assert!(source_down_host_conflict(&mixed,true));
  mixed.punch=false;mixed.kick=false;mixed.magic=false;
  assert!(source_joint_attack_maxima_with_down(&mixed,1,|_|None).is_none());
  // A mapped weapon declaration on the Down event competes with the
  // five source rows; a verified lower-priority one must not win.
  let rows=vec![(Move::LowKick,Some(("TestDistinctWeaponKick".into(),150)),Some(vec![probe(77,150,Some(true))]))];
  let rank=rank_weapon_candidate_rows(&rows);
  mixed.native_weapon_priority_candidates[1].1=rows;
  mixed.native_weapon_priority_candidates[1].2=rank;
  assert_eq!(source_joint_attack_maxima_with_down(&mixed,1,|_|Some(vec![(DownKickCandidate::LowKick,160)])),
   Some(vec![((1,SourceJointAttack::Down(DownKickCandidate::LowKick)),160)]));
  assert_eq!(source_joint_attack_maxima_with_down(&mixed,1,|_|Some(vec![(DownKickCandidate::Sweep,120)])),
   Some(vec![((1,SourceJointAttack::Mapped(Move::LowKick,77)),150)]));
  // The actual LowKick row, if projected by equipment, must be merged
  // by its source declaration identity rather than counted twice.
  let table=source_weapon_template_table();
  let [low]=table.moves["LowKick"].as_slice()else{panic!("unique LowKick source row")};
  let rows=vec![(Move::LowKick,Some(("LowKick".into(),160)),Some(vec![probe(low.order,160,Some(true))]))];
  let rank=rank_weapon_candidate_rows(&rows);
  mixed.native_weapon_priority_candidates[1].1=rows;
  mixed.native_weapon_priority_candidates[1].2=rank;
  assert_eq!(source_joint_attack_maxima_with_down(&mixed,1,|_|Some(vec![(DownKickCandidate::LowKick,160)])),
   Some(vec![((1,SourceJointAttack::Down(DownKickCandidate::LowKick)),160)]));
  assert!(source_joint_attack_maxima_with_down(&mixed,1,|_|Some(vec![(DownKickCandidate::TitanLowKick,160)])).is_none());
  // An exact declaration admitted in a different event must not
  // receive a second RNG slot through the specialized Down projection.
  let rows=vec![(Move::LowKick,Some(("LowKick".into(),160)),Some(vec![probe(low.order,160,Some(true))]))];
  mixed.native_weapon_priority_candidates[0].1=rows;
  assert_eq!(source_joint_attack_maxima_with_down(&mixed,1,|_|Some(vec![(DownKickCandidate::LowKick,160)])),
   Some(vec![((0,SourceJointAttack::Mapped(Move::LowKick,low.order)),160)]));
  mixed.native_weapon_priority_candidates.reverse();mixed.native_advanced_candidates.reverse();
  assert_eq!(source_joint_attack_maxima_with_down(&mixed,1,|_|Some(vec![(DownKickCandidate::LowKick,160)])),
   Some(vec![((0,SourceJointAttack::Down(DownKickCandidate::LowKick)),160)]));
  let double=SourceJointAttack::Down(DownKickCandidate::DoubleSweep);
  assert!(source_joint_same_identity(double,SourceJointAttack::Perk(AdvancedAttack::DoubleSweep)));
  assert!(!source_joint_same_identity(double,SourceJointAttack::Down(DownKickCandidate::Sweep)));
  c.native_weapon_priority_candidates[1].0=event(10);
  c.native_advanced_candidates[1].0=event(10);
  c.native_weapon_priority_candidates[1].1[0].0=Move::Kick;
  assert_eq!(source_multi_mapped_winner_index(&c,1),Some(0));
  assert_eq!(source_armed_mapped_choice(&c,1,Move::Kick),Some((Move::Kick,0)));
  c.native_weapon_priority_candidates[0].1[0].2=Some(vec![probe(2,120,Some(false))]);
  assert_eq!(source_ordinary_attack_index(&c,1),Some(1));
 }
 #[test]fn ordinary_attack_names_match_original_rows_and_host_clips(){
  use crate::inventory::Weapon;
  let mut a=Actor::new(0.,1.,Weapon::Fists);a.weapon_id="Fists".into();
  let table=source_weapon_template_table();
  let expected=[("HighPunch",110),("HeavyPunch",120),("DoublePunch",130),
   ("SpinningPunch",120),("UpperCut",120),("LowPunch",120)];
  assert_eq!(source_ordinary_attack_names(9).len(),expected.len());
  for (&(action,name),&(expected_name,priority)) in source_ordinary_attack_names(9).iter().zip(expected.iter()){
   assert_eq!(name,expected_name);
   assert_eq!(source_named_move_priority(name),Some((name.into(),priority)));
   assert_eq!(crate::equipment::motion(&a,action).unwrap().name.as_str(),name);
  }
  for &(action,name) in source_ordinary_attack_names(9).iter().chain(source_ordinary_attack_names(10)){
   let rows=&table.moves[name];
   assert!(!rows.is_empty());
   if action!=Move::Idle{
    a.anim.set(action);
    assert!(rows.iter().any(|row|row.attrs.as_ref().and_then(|attrs|attrs.get("FileName"))
      .and_then(|s|s.strip_suffix(".bytes"))==Some(a.clip())), "{name}");
   }
  }
  assert!(source_ordinary_attack_names(10).contains(&(Move::HighKneeUp,"HighKneeUp")));
  let lock:WeaponXmlNode=serde_json::from_value(serde_json::json!({"tag":"Item","attrs":{"Type":"Weapon","SubType":"Fists"},"children":[]})).unwrap();
  assert_eq!(weapon_lock_condition(&lock,&a),Some(true));
  a.weapon_id.clear();
  assert_eq!(weapon_lock_condition(&lock,&a),None);
 }
 #[test]fn seven_ordinary_kicks_have_distinct_source_identity_and_combat_windows(){
  use crate::inventory::Weapon;
  let lib=Library{db:serde_json::from_str(include_str!("../assets/fight/clips.json")).unwrap(),pages:vec![],bg:Default::default(),front:Default::default()};
  let expected=[(Move::HighKneeUp,"HighKneeUp","high_knee_up",150,2usize,4usize),
   (Move::BackKick,"BackKick","back_kick",120,6usize,8usize),
   (Move::ReverseJumpKick,"ReverseJumpKick","reverse_jump_kick",120,7usize,9usize),
   (Move::ShortJumpKick,"ShortJumpKick","short_jump_kick",160,6usize,9usize),
   (Move::AxeKick,"AxeKick","air_axe_kick",120,13usize,16usize),
   (Move::DodgeReverseKick,"DodgeReverseKick","dodge_reverse_kick",120,9usize,12usize),
   (Move::DodgeKick,"DodgeKick","dodge_kick",120,9usize,12usize)];
  assert_eq!(Move::SOURCE_ORDINARY_KICKS,expected.map(|row|row.0));
  for (action,name,clip,priority,first,last) in expected{
   let mut a=Actor::new(0.,1.,Weapon::Fists);a.weapon_id="Fists".into();
   a.anim.set(action);
   assert!(action.attack()&&!action.weapon_attack());
   assert_eq!(action.ordinary_kick_name(),Some(name));
   assert_eq!(a.clip(),clip);
   assert_eq!(physics::source_move(&a),Some(name));
   assert_eq!(source_named_move_priority(name),Some((name.into(),priority)));
   assert!(lib.db.clips.contains_key(clip),"{name}");
   assert!(crate::original_regular_transition::spec(name,clip).is_some(),"{name}");
   assert!(crate::combat_timing::window(&a,&lib).is_some(),"{name}");
   let [attack]=physics::attacks(&a)else{panic!("missing original attack window: {name}")};
   assert_eq!((attack.start,attack.end),(first,last),"{name}");
  }
 }
 /// Host integration, not a direct Move::set metadata test. Exercise
 /// native key snapshots against real animation frames and actual
 /// opponent/round context. Keep the fixture bounded and report gaps
 /// instead of mistaking a legacy fallback for a native selection.
 #[test]fn seven_ordinary_kicks_physical_selector_and_transition_coverage(){
  use crate::assets::ClipDb;
  use crate::inventory::Weapon;
  use crate::original_key_buffer::NativeKeyHistory;
  let mut db:ClipDb=serde_json::from_str(include_str!("../assets/fight/clips.json")).unwrap();
  crate::equipment::add_clips(&mut db);crate::ragdoll::add_clips(&mut db);
  let lib=Library{db,pages:vec![],bg:Handle::default(),front:Handle::default()};
  let targets=Move::SOURCE_ORDINARY_KICKS;
  let mut gaps=Vec::new();
  for sign in [1.,-1.]{
   let mut started=[false;7];
   let mut chained=[false;7];
   let mut rng_started=[false;7];
   let mut rng=crate::original_key_buffer::NativeUnityIntRng::from_state([1,2,3,4]);
   let mut reported=std::collections::BTreeSet::new();
   let mut c=Controls::default();
   // HighKneeUp requires the sampled enemy NPivot within 60 source
   // units. Include a genuinely close opponent on BOTH facing sides;
   // actor-origin separation of 100 is not a symmetric node fixture.
   for distance in [50.,100.,250.]{
    let mut b=Actor::new(sign*distance,-sign,Weapon::Fists);
    for _ in 0..3{
     animate(&mut b,Move::Idle,&lib);physics::prepare_event_step(&mut b,&lib);
     physics::advance(&mut b,true,&lib);physics::capture(&mut b,&lib);
    }
    for seed in [Move::Idle,Move::Forward,Move::Back,Move::Jump,Move::FrontFlip,Move::BackFlip,
                 Move::Roll,Move::BackRoll,Move::Block,Move::Kick,Move::HighKick,Move::Punch]
                 .into_iter().chain(targets){
     let mut a=Actor::new(0.,sign,Weapon::Fists);
     crate::equipment::equip(&mut a,"Fists".into(),"ARMOR_SENSEI_KENDO".into(),"HEAD_KENJI".into(),"NoRanged".into());
     a.source_skeleton_compatible=Some(true);
     for _ in 0..3{
      animate(&mut a,Move::Idle,&lib);physics::prepare_event_step(&mut a,&lib);
      physics::advance(&mut a,true,&lib);physics::capture(&mut a,&lib);
     }
     // Seed the previous motion only; every target below must be
     // selected by player_control_action from a fresh physical press.
     animate(&mut a,seed,&lib);
     let mut seen=Vec::new();
     for _ in 0..180{
      if a.anim.action!=seed{break}
      physics::prepare_event_step(&mut a,&lib);
      physics::advance(&mut a,true,&lib);physics::capture(&mut a,&lib);
      if let Some(state)=physics::source_live_local_animation(&a){
       // Reprobe when the original tags/locks change, not every frame.
       // AxeKick also needs an actual representable shifted frame.
       let context=(state.name,state.tags.clone(),state.semi_uninterrupt,state.uninterrupt,
        if seed==Move::BackFlip{source_axe_entry(&a,&lib).is_some()}else{false});
       if !seen.contains(&context){
        seen.push(context);
        for direction in 0u8..=8{
         let mut h=NativeKeyHistory::default();
         if direction!=0{h.press_event(crate::original_key_buffer::snapshot_direction(direction,sign<0.));}
         let Some(event)=h.press_event(10)else{continue};
         c.native_advanced_events.push(event);
         c.kick=true;
         let before=rng.state();
         let selected=player_control_action_with_rng(&mut c,&a,Some(&b),Some(true),&lib,
          Some(&mut |lo,hi|Some(rng.range(lo,hi))));
         let drew=rng.state()!=before;
         if let [(_,rows,_)] = c.native_weapon_priority_candidates.as_slice(){
          for (action,_,probes) in rows{
           if !targets.contains(action){continue}
           if let Some(probes)=probes{
            for p in probes{
             if p.merged_conditions==Some(false){continue}
             let flags=(p.registration_admission,p.registration_event_membership,p.merged_conditions,p.merged_key_event);
             if reported.insert((p.direct_order,flags)){
              println!("RF_JOYSTICK_BLOCKER action={action:?} seed={seed:?} direction={direction} facing={sign} priority={:?} flags={flags:?} locks={:?} declarations={:?}",p.priority,p.merged_locks,p.declarations);
              if p.merged_conditions.is_none()||p.merged_locks.is_none(){
               if let Some(blocks)=&p.merged_blocks{println!("RF_JOYSTICK_PREDICATES {action:?} {:?}",blocks);}
              }
             }
            }
           }
          }
         }
         if let Some(i)=targets.iter().position(|&target|target==selected){
          if c.native_selected_ordinary_attack==Some(selected){
           let mut probe=a.clone();
           let entry=c.native_selected_attack_entry.take().expect("selected ordinary entry");
           assert_eq!(entry.0,selected);
           animate_with_transition_context(&mut probe,selected,&lib,None,true,Some(entry));
           assert_eq!(probe.anim.action,selected,"physical entry: {selected:?}, seed {seed:?}, direction {direction}, facing {sign}");
           assert_eq!(physics::source_move(&probe),selected.ordinary_kick_name());
           assert!(probe.anim.source_clock().is_some(),"missing native clock: {selected:?}");
           if !started[i]{println!("RF_JOYSTICK_START {selected:?} facing={sign} seed={seed:?} direction={direction} distance={distance}");}
           started[i]=true;
           rng_started[i]|=drew;
           if seed.attack()&&seed!=selected{chained[i]=true;}
           let after=rng.state();
           assert_ne!(player_control_action_with_rng(&mut c,&probe,Some(&b),Some(true),&lib,
            Some(&mut |lo,hi|Some(rng.range(lo,hi)))),selected,
            "consumed press replayed: {selected:?}");
           assert_eq!(rng.state(),after,"held input consumed RNG twice: {selected:?}");
          }
         }
         c.kick=false;
         if let Some(release)=h.release_event(10){c.native_advanced_events.push(release);}
         let _=player_control_action_with_rng(&mut c,&a,Some(&b),Some(true),&lib,
          Some(&mut |lo,hi|Some(rng.range(lo,hi))));
        }
       }
      }
      animate(&mut a,Move::Idle,&lib);
     }
    }
   }
   for (i,target) in targets.into_iter().enumerate(){
    println!("RF_JOYSTICK_COVERAGE {target:?} facing={sign} start={} chained={} unity_rng={}",started[i],chained[i],rng_started[i]);
    if !started[i]{gaps.push(format!("{target:?} facing={sign}"));}
   }
  }
  assert!(gaps.is_empty(),"physical selector start not demonstrated in bounded host fixture: {}",gaps.join(", "));
 }
 // Probe the six source punch declarations through physical input, not
 // through Move::set. A bounded fixture reports gaps without claiming
 // that unobserved transitions have been implemented.
 #[test]fn equipped_kicks_share_full_skeleton_candidate_family(){
  use crate::assets::ClipDb;
  use crate::inventory::Weapon;
  use crate::original_key_buffer::NativeKeyHistory;
  let mut db:ClipDb=serde_json::from_str(include_str!("../assets/fight/clips.json")).unwrap();
  crate::equipment::add_clips(&mut db);crate::ragdoll::add_clips(&mut db);
  let lib=Library{db,pages:vec![],bg:Handle::default(),front:Handle::default()};
  for weapon in ["WEAPON_NONNA","WPN_ITU_IPRAXHIM_MADE"]{
   for sign in [1.,-1.]{
    let mut a=Actor::new(0.,sign,Weapon::Fists);
    crate::equipment::equip(&mut a,weapon.into(),"ARMOR_SENSEI_KENDO".into(),"HEAD_KENJI".into(),"NoRanged".into());
    a.source_skeleton_compatible=Some(true);
    assert!(a.weapon.armed());
    let mut b=Actor::new(sign*250.,-sign,Weapon::Fists);
    for actor in [&mut a,&mut b]{
     for _ in 0..3{
      animate(actor,Move::Idle,&lib);physics::prepare_event_step(actor,&lib);
      physics::advance(actor,true,&lib);physics::capture(actor,&lib);
     }
    }
    let mut selected=std::collections::BTreeSet::new();
    for direction in 0u8..=8{
     let mut h=NativeKeyHistory::default();
     if direction!=0{h.press_event(crate::original_key_buffer::snapshot_direction(direction,sign<0.));}
     let event=h.press_event(10).unwrap();
     let expected=source_ordinary_attack_candidates(&event,&a,Some(&b),Some(true),Some(&lib));
     let actual=source_weapon_priority_candidates(&event,&a,Some(&b),Some(true),Some(&lib));
     assert_eq!(actual.iter().map(|(m,_,_)|*m).collect::<Vec<_>>(),expected.iter().map(|(m,_,_)|*m).collect::<Vec<_>>());
     let mut c=Controls::default();c.native_advanced_events.push(event);
     let mut rng=crate::original_key_buffer::NativeUnityIntRng::from_state([1,2,3,4]);
     let action=player_control_action_with_rng(&mut c,&a,Some(&b),Some(true),&lib,Some(&mut |lo,hi|Some(rng.range(lo,hi))));
     if let Some((winner,entry))=c.native_selected_attack_entry.take(){
      assert_eq!(winner,action);
      assert!(!winner.weapon_attack(),"Kick selected an equipment Punch action");
      let mut probe=a.clone();
      animate_with_transition_context(&mut probe,winner,&lib,None,true,Some((winner,entry)));
      assert_eq!(probe.anim.action,winner);
      selected.insert(format!("{winner:?}"));
     }
    }
    println!("RF_EQUIPPED_KICK_COVERAGE weapon={weapon} facing={sign} selected={selected:?}");
   }
  }
 }
 #[test]fn ordinary_punch_physical_combo_rng_coverage(){
  use crate::assets::ClipDb;
  use crate::inventory::Weapon;
  use crate::original_key_buffer::{NativeKeyHistory,NativeUnityIntRng,snapshot_direction};
  let mut db:ClipDb=serde_json::from_str(include_str!("../assets/fight/clips.json")).unwrap();
  crate::equipment::add_clips(&mut db);crate::ragdoll::add_clips(&mut db);
  let lib=Library{db,pages:vec![],bg:Handle::default(),front:Handle::default()};
  let rows=source_ordinary_attack_names(9);
  for sign in [1.,-1.]{
   let mut seen=[false;6];let mut chained=[false;6];let mut drawn=[false;6];
   let mut rng=NativeUnityIntRng::from_state([1,2,3,4]);
   let mut b=Actor::new(sign*100.,-sign,Weapon::Fists);
   for _ in 0..3{
    animate(&mut b,Move::Idle,&lib);physics::prepare_event_step(&mut b,&lib);
    physics::advance(&mut b,true,&lib);physics::capture(&mut b,&lib);
   }
   for seed in [Move::Idle,Move::Punch,Move::Heavy,Move::Double,Move::Spin,Move::Upper,Move::Low]{
    let mut a=Actor::new(0.,sign,Weapon::Fists);
    crate::equipment::equip(&mut a,"Fists".into(),"ARMOR_SENSEI_KENDO".into(),"HEAD_KENJI".into(),"NoRanged".into());
    a.source_skeleton_compatible=Some(true);
    for _ in 0..3{
     animate(&mut a,Move::Idle,&lib);physics::prepare_event_step(&mut a,&lib);
     physics::advance(&mut a,true,&lib);physics::capture(&mut a,&lib);
    }
    animate(&mut a,seed,&lib);
    let mut contexts=Vec::new();let mut c=Controls::default();
    for _ in 0..120{
     if a.anim.action!=seed{break}
     physics::prepare_event_step(&mut a,&lib);
     physics::advance(&mut a,true,&lib);physics::capture(&mut a,&lib);
     if let Some(state)=physics::source_live_local_animation(&a){
      let context=(state.name,state.tags.clone(),state.semi_uninterrupt,state.uninterrupt);
      if !contexts.contains(&context){
       contexts.push(context);
       for direction in 0u8..=8{
        let mut history=NativeKeyHistory::default();
        if direction!=0{history.press_event(snapshot_direction(direction,sign<0.));}
        for _ in 0..2{
         let Some(event)=history.press_event(9)else{break};
         c.native_advanced_events.push(event);c.punch=true;
         let before=rng.state();
         let selected=player_control_action_with_rng(&mut c,&a,Some(&b),Some(true),&lib,
          Some(&mut |lo,hi|Some(rng.range(lo,hi))));
         if let Some(i)=rows.iter().position(|(action,_)|*action==selected){
          if c.native_selected_ordinary_attack==Some(selected){
           let mut probe=a.clone();
           let entry=c.native_selected_attack_entry.take().expect("selected ordinary entry");
           assert_eq!(entry.0,selected);
           animate_with_transition_context(&mut probe,selected,&lib,None,true,Some(entry));
           assert_eq!(probe.anim.action,selected,"punch entry {selected:?} facing {sign}");
           assert_eq!(physics::source_move(&probe),Some(rows[i].1));
           seen[i]=true;chained[i]|=seed.attack()&&seed!=selected;drawn[i]|=before!=rng.state();
           let after=rng.state();
           assert_ne!(player_control_action_with_rng(&mut c,&probe,Some(&b),Some(true),&lib,
            Some(&mut |lo,hi|Some(rng.range(lo,hi)))),selected,"held punch replay");
           assert_eq!(rng.state(),after,"held punch RNG replay");
          }
         }
         c.punch=false;
         if let Some(release)=history.release_event(9){c.native_advanced_events.push(release);}
         let _=player_control_action_with_rng(&mut c,&a,Some(&b),Some(true),&lib,
          Some(&mut |lo,hi|Some(rng.range(lo,hi))));
        }
       }
      }
     }
     animate(&mut a,Move::Idle,&lib);
    }
   }
   for (i,(action,name)) in rows.iter().enumerate(){
    if !chained[i]{
     let table=source_weapon_template_table();
     if let Some(declarations)=table.moves.get(*name){
      for row in declarations{
       let inherited=weapon_native_template_order(table,row).unwrap_or_default();
       let lists:Vec<_>=std::iter::once(row).chain(inherited).filter_map(|r|r.transitions.as_ref().filter(|v|!v.is_empty()).map(|v|(&r.name,v))).collect();
       println!("RF_PUNCH_TRANSITION_GAP {name} authored={lists:?}");
      }
     }
    }
    println!("RF_PUNCH_COVERAGE {action:?} {name} facing={sign} start={} chained={} unity_rng={}",seen[i],chained[i],drawn[i]);
   }
   assert!(seen.iter().any(|v|*v),"no source-selected punch facing {sign}");
  }
 }
 #[test]fn armed_punch_physical_combo_coverage(){
  use crate::assets::ClipDb;
  use crate::inventory::Weapon;
  use crate::original_key_buffer::{NativeKeyHistory,NativeUnityIntRng,snapshot_direction};
  let mut db:ClipDb=serde_json::from_str(include_str!("../assets/fight/clips.json")).unwrap();
  crate::equipment::add_clips(&mut db);crate::ragdoll::add_clips(&mut db);
  let lib=Library{db,pages:vec![],bg:Handle::default(),front:Handle::default()};
  let catalog=crate::content::Content::load();
  let item=catalog.items.iter().find(|i|i.kind=="Weapon"&&i.id!="WPN_ITU_IPRAXHIM_MADE"&&
    i.attrs.get("SubType").is_some_and(|s|!s.is_empty()&&s!="TitanGiantSword")&&
    crate::equipment::item(&i.id).is_some()).expect("original ordinary weapon distinct from Itu");
  for weapon in [item.id.as_str(),"WPN_ITU_IPRAXHIM_MADE"]{
   for sign in [1.,-1.]{
    let mut a=Actor::new(0.,sign,Weapon::Fists);
    let mut b=Actor::new(sign*150.,-sign,Weapon::Fists);
    crate::equipment::equip(&mut a,weapon.into(),"ARMOR_SENSEI_KENDO".into(),"HEAD_KENJI".into(),"NoRanged".into());
    assert!(a.weapon.armed());
    for actor in [&mut a,&mut b]{
     actor.source_skeleton_compatible=Some(true);
     for _ in 0..3{
      animate(actor,Move::Idle,&lib);physics::prepare_event_step(actor,&lib);
      physics::advance(actor,true,&lib);physics::capture(actor,&lib);
     }
    }
    let mut rng=NativeUnityIntRng::from_state([1,2,3,4]);
    let mut c=Controls::default();let mut chosen=std::collections::BTreeSet::new();
    let mut projected=std::collections::BTreeSet::new();
    for direction in 0u8..=8{
     let mut history=NativeKeyHistory::default();
     if direction!=0{history.press_event(snapshot_direction(direction,sign<0.));}
     for _ in 0..2{
      let Some(event)=history.press_event(9)else{break};
      c.native_advanced_events.push(event);c.punch=true;
      let before=rng.state();
      let selected=player_control_action_with_rng(&mut c,&a,Some(&b),Some(true),&lib,
       Some(&mut |lo,hi|Some(rng.range(lo,hi))));
      for (_,rows,_) in &c.native_weapon_priority_candidates{
       for (action,name,probes) in rows{
        if probes.as_ref().is_some_and(|p|p.iter().any(|p|p.merged_key_event==Some(true))){
         if let Some((name,_))=name{projected.insert(name.clone());}
        }
        if *action==selected&&before!=rng.state()&&selected!=Move::Idle{
         if let Some((name,_))=name{
          let mut probe=a.clone();animate(&mut probe,selected,&lib);
          assert_eq!(probe.anim.action,selected,"armed selected entry {weapon} {name} facing {sign}");
          chosen.insert(name.clone());
         }
        }
       }
      }
      c.punch=false;
      if let Some(release)=history.release_event(9){c.native_advanced_events.push(release);}
      let _=player_control_action_with_rng(&mut c,&a,Some(&b),Some(true),&lib,
       Some(&mut |lo,hi|Some(rng.range(lo,hi))));
     }
    }
    println!("RF_ARMED_PUNCH_COVERAGE weapon={weapon} facing={sign} projected={projected:?} rng_started={chosen:?}");
    // Observe real source intervals during a previous weapon attack.
    // Probe each distinct lock/tag state once. A selected transition
    // must reach the same clip and must not replay while held.
    let mut chains=std::collections::BTreeSet::new();
    let mut semi_chains=std::collections::BTreeSet::new();
    let mut repeated_chains=std::collections::BTreeSet::new();
    let mut sequence_seeds=std::collections::BTreeSet::new();
    let mut longest_sequence=0usize;
    let mut locked=0usize;
    // Cache clip metadata once per equipped actor. A repeated lock state
    // can still change shift eligibility at the first/last legal frame.
    let shift_targets:Vec<_>=[Move::Punch,Move::Heavy,Move::Spin,Move::Upper,Move::Low,Move::Double,Move::Super].into_iter().filter_map(|desired|{
     let name=source_weapon_motion_name(&a,desired)?;
     let mut target=a.clone();target.anim.set(desired);
     let clip=target.clip();
     let spec=crate::original_regular_transition::spec(&name,clip)?;
     let last=if spec.end==0{crate::original_absolute_pose::frame_count(clip)?.checked_sub(1)?}else{spec.end};
     Some((desired,name,clip.to_owned(),i32::try_from(spec.first).ok()?,i32::try_from(last).ok()?))
    }).collect();
    for seed in [Move::Punch,Move::Heavy,Move::Spin,Move::Upper,Move::Low,Move::Double,Move::Super]{
     let mut actor=a.clone();animate(&mut actor,seed,&lib);
     let mut states=Vec::new();let mut controls=Controls::default();
     for _ in 0..120{
      if actor.anim.action!=seed{break}
      physics::prepare_event_step(&mut actor,&lib);
      physics::advance(&mut actor,true,&lib);physics::capture(&mut actor,&lib);
      if let Some(state)=physics::source_live_local_animation(&actor){
       let shifts:Vec<_>=if !state.uninterrupt&&!state.tags.contains(&"Physical"){
        let old=physics::axe_kick_shift_source_frame(&actor);
        shift_targets.iter().map(|(_desired,name,clip,first,last)|{
         let entry=source_weapon_transition_entry_with_context(source_weapon_template_table(),&actor,name,clip,Some(&b),Some(true),Some(&lib));
         let in_range=entry.flatten().and_then(|v|v.resolve_frame(old,*first,*last))
          .is_some_and(|v|v.raw>=0&&v.raw==v.stored&&v.raw<*last);
         (entry,in_range)
        }).collect()
       }else{vec![]};
       let context=(state.name,state.tags.clone(),state.semi_uninterrupt,state.uninterrupt,shifts);
       if !states.contains(&context){
        states.push(context);
        let blocked=state.uninterrupt||state.tags.contains(&"Physical");
        if blocked{
         for desired in [Move::Punch,Move::Heavy,Move::Spin,Move::Upper,Move::Low,Move::Double,Move::Super]{
          assert!(!source_armed_regular_interruptible(&actor,desired,&lib));
         }
         locked+=1;
        }
        for direction in 0u8..=8{
         let mut history=NativeKeyHistory::default();
         if direction!=0{history.press_event(snapshot_direction(direction,sign<0.));}
         for _ in 0..2{
         let Some(event)=history.press_event(9)else{break};
         controls.native_advanced_events.push(event);controls.punch=true;
         let selected=player_control_action_with_rng(&mut controls,&actor,Some(&b),Some(true),&lib,
          Some(&mut |lo,hi|Some(rng.range(lo,hi))));
         if let Some((winner,entry))=controls.native_selected_attack_entry.take().filter(|(action,_)|matches!(action,Move::Punch|Move::Heavy|Move::Double|Move::Spin|Move::Upper|Move::Low|Move::Super)){
          assert_eq!(winner,selected);
          assert_eq!(controls.native_selected_ordinary_attack,Some(selected));
          assert!(!blocked);
          // Use the original winner's captured window, not a second XML evaluation.
          if state.semi_uninterrupt||selected==seed{assert!(entry.is_some(),"locked or repeated entry requires an authored shift");}
          let name=source_weapon_motion_name(&actor,selected).unwrap();
          let mut probe=actor.clone();
          if selected==seed{probe.anim.hit_mask=3;probe.anim.connected=true;}
          animate_with_transition_context(&mut probe,selected,&lib,None,true,Some((winner,entry)));
          if selected==seed{
           assert_eq!(probe.anim.hit_mask,0,"repeat retained previous hit mask");
           assert!(!probe.anim.connected,"repeat retained previous connection");
          }
          assert_eq!(probe.anim.action,selected,"armed chain {weapon} {seed:?} -> {selected:?}");
          assert_eq!(physics::source_move(&probe),Some(name.as_str()));
          if weapon=="WPN_ITU_IPRAXHIM_MADE"&&entry.is_some(){
           physics::assert_itu_selected_chain_history(&actor,&probe,&lib);
          }
          if let Some(w)=entry{
           let expected=w.first;
           assert_eq!(crate::combat_timing::window(&probe,&lib).unwrap().first,expected,"shifted weapon clock handoff");
           println!("RF_ARMED_SHIFT {weapon} {seed:?} -> {selected:?} semi={} first={expected}",state.semi_uninterrupt);
          }
          if state.semi_uninterrupt{semi_chains.insert((format!("{seed:?}"),name.clone()));}
          if selected==seed{repeated_chains.insert(name.clone());}
          chains.insert((format!("{seed:?}"),name));
          let after=rng.state();
          assert_ne!(player_control_action_with_rng(&mut controls,&probe,Some(&b),Some(true),&lib,
           Some(&mut |lo,hi|Some(rng.range(lo,hi)))),selected,"held armed attack replay");
          assert_eq!(rng.state(),after,"held armed RNG replay");
          assert!(controls.native_selected_attack_entry.is_none(),"held input retained stale transition");
          // Continue the same live actor and physical key history for a
          // bounded sequence. A held key or release cannot draw again.
          // Try at most three distinct initial links per weapon/facing.
          if longest_sequence<30&&sequence_seeds.len()<3&&sequence_seeds.insert((format!("{seed:?}"),format!("{selected:?}"))){
           let mut next=Controls::default();
           let mut next_history=NativeKeyHistory::default();
           let mut sequence=vec![seed,selected];
           let mut sequence_rng=NativeUnityIntRng::from_state([1,2,3,4]);
           let mut held_direction=None;
           for tick in 0..240{
            let previous=probe.anim.action;
            if !previous.attack()||sequence.len()>=30{break}
            animate(&mut probe,Move::Idle,&lib);
            physics::prepare_event_step(&mut probe,&lib);
            physics::advance(&mut probe,true,&lib);physics::capture(&mut probe,&lib);
            if probe.anim.action!=previous{break}
            let _=next_history.advance();
            let Some(local)=physics::source_live_local_animation(&probe)else{continue};
            if local.uninterrupt||local.tags.contains(&"Physical"){continue}
            // Cycle the actual relative direction keys, not only a
            // neutral double-tap. Time the history on each fixed tick.
            let direction=(tick%9) as u8;
            let key=(direction!=0).then(||snapshot_direction(direction,sign<0.));
            if key!=held_direction{
             if let Some(old)=held_direction{
              if let Some(event)=next_history.release_event(old){next.native_advanced_events.push(event);}
             }
             if let Some(key)=key{
              if let Some(event)=next_history.press_event(key){next.native_advanced_events.push(event);}
             }
             held_direction=key;
            }
            let Some(event)=next_history.press_event(9)else{break};
            next.native_advanced_events.push(event);next.punch=true;
            let mut draws=0;
            let follow=player_control_action_with_rng(&mut next,&probe,Some(&b),Some(true),&lib,
             Some(&mut |lo,hi|{draws+=1;Some(sequence_rng.range(lo,hi))}));
            assert!(draws<=1,"one physical press drew RNG twice");
            if let Some((winner,entry))=next.native_selected_attack_entry.take().filter(|(action,_)|
             matches!(action,Move::Punch|Move::Heavy|Move::Double|Move::Spin|Move::Upper|Move::Low|Move::Super)){
             assert_eq!(winner,follow);
             assert_eq!(next.native_selected_ordinary_attack,Some(winner));
             if previous==winner{assert!(entry.is_some(),"same weapon identity without authored restart");}
             let name=source_weapon_motion_name(&probe,winner).unwrap();
             animate_with_transition_context(&mut probe,winner,&lib,None,true,Some((winner,entry)));
             assert_eq!(probe.anim.action,winner,"sequential armed handoff");
             assert_eq!(physics::source_move(&probe),Some(name.as_str()));
             if let Some(w)=entry{
              assert_eq!(crate::combat_timing::window(&probe,&lib).unwrap().first,w.first);
             }
             sequence.push(winner);
            }
            let after=sequence_rng.state();
            let held=player_control_action_with_rng(&mut next,&probe,Some(&b),Some(true),&lib,
             Some(&mut |_,_|panic!("held sequence input drew RNG")));
            assert!(next.native_selected_attack_entry.is_none(),"held sequence retained transition");
            assert_eq!(sequence_rng.state(),after,"held sequence changed RNG");
            if follow!=Move::Idle{assert_ne!(held,follow,"held sequence replay");}
            next.punch=false;
            if let Some(event)=next_history.release_event(9){next.native_advanced_events.push(event);}
            let _=player_control_action_with_rng(&mut next,&probe,Some(&b),Some(true),&lib,
             Some(&mut |_,_|panic!("release sequence input drew RNG")));
            assert!(next.native_selected_attack_entry.is_none(),"release sequence retained transition");
            assert_eq!(sequence_rng.state(),after,"release sequence changed RNG");
           }
           longest_sequence=longest_sequence.max(sequence.len());
           println!("RF_ARMED_SEQUENCE {weapon} facing={sign} moves={sequence:?}");
          }
         }
         controls.punch=false;
         if let Some(release)=history.release_event(9){controls.native_advanced_events.push(release);}
         let _=player_control_action_with_rng(&mut controls,&actor,Some(&b),Some(true),&lib,
          Some(&mut |lo,hi|Some(rng.range(lo,hi))));
         }
        }
       }
      }
      animate(&mut actor,Move::Idle,&lib);
     }
    }
    // The successful #275 integration established these source-backed
    // transitions for both directions. Keep them mandatory; a log-only
    // coverage probe could otherwise silently regress to zero combos.
    if weapon=="WPN_ITU_IPRAXHIM_MADE"{
     assert!(semi_chains.contains(&("Heavy".to_owned(),"LaidoKatanaSuperSlash".to_owned())),
      "missing original Itu Heavy -> Super transition facing {sign}");
    }else if weapon=="WEAPON_NONNA"{
     for (from,to) in [("Punch","TwoHandedAxeDoubleSlash"),("Heavy","TwoHandedAxeSuperSlash")]{
      assert!(semi_chains.contains(&(from.to_owned(),to.to_owned())),
       "missing original axe transition {from} -> {to} facing {sign}");
     }
    }
    println!("RF_ARMED_SEQUENCE_MAX {weapon} facing={sign} longest={longest_sequence} attempts={}",sequence_seeds.len());
    println!("RF_ARMED_CHAIN_COVERAGE weapon={weapon} facing={sign} locked={locked} chains={chains:?} semi_chains={semi_chains:?} repeated={repeated_chains:?}");
   }
  }
 }
 #[test]fn weapon_entry_checks_native_intervals_even_when_host_action_is_free(){
  for free in [false,true]{
   for authored in [false,true]{
    assert!(!source_weapon_entry_allowed(free,false,Some((true,false,false)),authored));
    assert!(!source_weapon_entry_allowed(free,false,Some((false,false,true)),authored));
   }
   assert!(!source_weapon_entry_allowed(free,false,Some((false,true,false)),false));
   assert!(source_weapon_entry_allowed(free,false,Some((false,true,false)),true));
   assert!(!source_weapon_entry_allowed(free,true,Some((false,false,false)),false));
   assert!(source_weapon_entry_allowed(free,true,Some((false,false,false)),true));
  }
  assert!(source_weapon_entry_allowed(true,false,None,false));
  assert!(!source_weapon_entry_allowed(true,false,None,true));
  assert!(!source_weapon_entry_allowed(false,false,None,false));
 }
 #[test]fn unshifted_attack_gate_rejects_repeated_identity_and_native_locks(){
  for free in [false,true]{
   assert!(!source_weapon_entry_allowed(free,true,Some((false,false,false)),false));
   assert!(!source_weapon_entry_allowed(free,false,Some((false,true,false)),false));
   assert!(!source_weapon_entry_allowed(free,false,Some((true,false,false)),false));
   assert!(!source_weapon_entry_allowed(free,false,Some((false,false,true)),false));
   assert!(source_weapon_entry_allowed(free,false,Some((false,false,false)),false));
  }
  let mut a=Actor::new(0.,1.,crate::inventory::Weapon::Fists);
  a.anim.set(Move::Punch);
  assert!(!source_unshifted_attack_entry_allowed(&a,Move::Punch));
 }
 #[test]fn repeated_ordinary_entry_cannot_restart_without_authored_window(){
  let mut a=Actor::new(0.,1.,crate::inventory::Weapon::Fists);
  for action in [Move::Punch,Move::HighKick,Move::JumpKick]{
   a.anim.set(Move::Idle);
   a.anim.set(action);
   a.anim.tick=9;
   a.anim.hit_mask=1;
   assert!(!source_unshifted_attack_entry_allowed(&a,action));
   source_start_armed_entry(&mut a,action,None);
   assert_eq!(a.anim.action,action);
   assert_eq!(a.anim.tick,9);
   assert_eq!(a.anim.hit_mask,1);
  }
 }
 #[test]fn selected_regular_down_entry_matches_original_interval_predicates(){
  use crate::original_key_buffer::{AdvancedAttackContext,DownKickCandidate,DownKickContext};
  for row in [DownKickCandidate::Sweep,DownKickCandidate::LowKick,DownKickCandidate::TitanLowKick,DownKickCandidate::SuckerKick]{
   for same in [false,true]{
    for semi in [false,true]{
     for uninterrupt in [false,true]{
      for physical in [false,true]{
       for one_key_down in [false,true]{
        let mut tags=vec![];
        if physical{tags.push("Physical");}
        if one_key_down{tags.extend(["1key","Down"]);}
        let local=AdvancedAttackContext::from_verified_state(&[],Some(true),false,&tags,
          if same{row.source_name()}else{"Other"},Some((semi,uninterrupt)),Some(true),false,false).unwrap();
        let context=DownKickContext{local,titan_giant_sword:Some(true),enemy_pivot_x:Some(50.),
         enemy_nodes_x:[Some(50.);6],enemy_fall_or_physical:Some(true)};
        assert_eq!(source_selected_down_regular_allowed(true,true,same,Some((uninterrupt,semi,physical)),one_key_down),
          row.eligibility(&context)==Some(true),"{row:?}: same={same}, semi={semi}, uninterrupt={uninterrupt}, physical={physical}, direction={one_key_down}");
       }
      }
     }
    }
   }
  }
  assert!(!source_selected_down_regular_allowed(false,true,true,Some((false,false,false)),true));
  assert!(!source_selected_down_regular_allowed(true,false,true,Some((false,false,false)),true));
  assert!(!source_selected_down_regular_allowed(true,true,true,None,true));
 }
 #[test]fn selected_regular_perk_transition_matches_source_key_and_direction(){
  use crate::original_key_buffer::{AdvancedAttack,AdvancedAttackContext};
  use crate::original_training_descriptors::SourceLocalAnimationState;
  for perk in [AdvancedAttack::DoubleJumpKick,AdvancedAttack::TwoFootJumpKick,AdvancedAttack::ElbowStrike,AdvancedAttack::BackFlipKick]{
   let owned=[perk.source_perk()];
   for same in [false,true]{
    for semi in [false,true]{
     for uninterrupt in [false,true]{
      for physical in [false,true]{
       for key in ["1key","2key","3key"]{
        for direction in [false,true]{
         let mut tags=vec![key];
         if direction{tags.push(perk.direction_template());}
         if physical{tags.push("Physical");}
         let name=if same{perk.source_name()}else{"Other"};
         let state=SourceLocalAnimationState{name,clip:"",tags,semi_uninterrupt:semi,uninterrupt};
         let ctx=AdvancedAttackContext::from_verified_state(&owned,Some(true),false,&state.tags,name,
          Some((semi,uninterrupt)),Some(true),false,false).unwrap();
         assert_eq!(source_selected_perk_regular_allowed(true,true,true,perk,&state),perk.admits(&ctx));
         assert!(!source_selected_perk_regular_allowed(false,true,true,perk,&state));
         assert!(!source_selected_perk_regular_allowed(true,false,true,perk,&state));
         assert!(!source_selected_perk_regular_allowed(true,true,false,perk,&state));
        }
       }
      }
     }
    }
   }
  }
 }
 #[test]fn selected_regular_perk_repeat_follows_original_unlocked_predicate(){
  use crate::original_key_buffer::{AdvancedAttack,AdvancedAttackContext};
  for perk in [AdvancedAttack::DoubleJumpKick,AdvancedAttack::TwoFootJumpKick,AdvancedAttack::ElbowStrike,AdvancedAttack::BackFlipKick]{
   let owned=[perk.source_perk()];
   let tags=["1key",perk.direction_template()];
   for uninterrupt in [false,true]{
    for semi in [false,true]{
     let context=AdvancedAttackContext::from_verified_state(&owned,Some(true),false,&tags,perk.source_name(),Some((semi,uninterrupt)),Some(true),false,false).unwrap();
     assert_eq!(source_selected_perk_restart_allowed(true,true,perk.admits(&context),Some((uninterrupt,semi,false))),!uninterrupt&&!semi);
    }
   }
   assert!(!source_selected_perk_restart_allowed(true,true,true,Some((false,false,true))));
   assert!(!source_selected_perk_restart_allowed(true,true,true,None));
   assert!(!source_selected_perk_restart_allowed(false,true,true,Some((false,false,false))));
   assert!(!source_selected_perk_restart_allowed(true,false,true,Some((false,false,false))));
   assert!(!source_selected_perk_restart_allowed(true,true,false,Some((false,false,false))));
  }
 }
 #[test]fn accepted_repeat_handoff_resets_attack_clock_and_contacts(){
  use crate::assets::ClipDb;
  let mut db:ClipDb=serde_json::from_str(include_str!("../assets/fight/clips.json")).unwrap();
  crate::equipment::add_clips(&mut db);crate::ragdoll::add_clips(&mut db);
  let lib=Library{db,pages:vec![],bg:Handle::default(),front:Handle::default()};
  for (weapon,id,action) in [
   (crate::inventory::Weapon::Fists,"",Move::Punch),
   (crate::inventory::Weapon::Fists,"",Move::HighKick),
   (crate::inventory::Weapon::Fists,"",Move::Sweep),
   (crate::inventory::Weapon::Fists,"",Move::LowKick),
   (crate::inventory::Weapon::Fists,"",Move::SuckerKick),
   (crate::inventory::Weapon::Fists,"",Move::DoubleSweep),
   (crate::inventory::Weapon::Fists,"",Move::DoubleJumpKick),
   (crate::inventory::Weapon::Fists,"",Move::TwoFootJumpKick),
   (crate::inventory::Weapon::Fists,"",Move::ElbowStrike),
   (crate::inventory::Weapon::Fists,"",Move::BackFlipKick),
   (crate::inventory::Weapon::Other,"WPN_ITU_IPRAXHIM_MADE",Move::Heavy)]{
   for sign in [1.,-1.]{
    let mut a=Actor::new(0.,sign,weapon);
    a.weapon_id=id.into();
    a.anim.set(action);
    let w=crate::combat_timing::window(&a,&lib).expect("existing source window");
    a.anim.begin_source(w);
    let mut fresh=a.clone();
    fresh.anim.set(Move::Idle);fresh.anim.set(action);fresh.anim.begin_source(w);
    for _ in 0..12{
     a.anim.tick=9;a.anim.hit_mask=3;a.anim.connected=true;
     // Exercise the post-admission contract only. This does not claim
     // that the XML authorizes every action to repeat at every frame.
     source_start_armed_entry(&mut a,action,Some(w));
     assert_eq!(a.anim.action,action);
     assert_eq!(a.anim.tick,fresh.anim.tick);
     assert_eq!(a.anim.source_clock().unwrap().age(),fresh.anim.source_clock().unwrap().age());
     assert_eq!(crate::combat_timing::window(&a,&lib).unwrap().first,w.first);
     assert_eq!(a.anim.hit_mask,0);
     assert!(!a.anim.connected);
    }
   }
  }
 }
 #[test]fn selected_weapon_semi_chain_requires_distinct_identity_and_original_interval(){
  for selected in [false,true]{
   for regular in [false,true]{
    for repeated in [false,true]{
     for local_semi in [false,true]{
      for uninterrupt in [false,true]{
       for semi in [false,true]{
        for physical in [false,true]{
         assert_eq!(source_selected_weapon_regular_chain(selected,regular,repeated,local_semi,Some((uninterrupt,semi,physical))),
          selected&&regular&&!repeated&&local_semi&&!uninterrupt&&semi&&!physical);
        }
       }
      }
      assert!(!source_selected_weapon_regular_chain(selected,regular,repeated,local_semi,None));
     }
    }
   }
  }
  let node=|value:serde_json::Value|serde_json::from_value::<WeaponXmlNode>(value).unwrap();
  let local=serde_json::json!({"tag":"CurrentInterval","attrs":{"Name":"SemiUninterrupt","Not":"1"},"children":[]});
  let enemy=serde_json::json!({"tag":"CurrentInterval","attrs":{"Name":"SemiUninterrupt","Player":"Enemy"},"children":[]});
  let unrelated=serde_json::json!({"tag":"CurrentInterval","attrs":{"Name":"Uninterrupt"},"children":[]});
  assert!(source_condition_has_local_semi(&node(local.clone())));
  assert!(!source_condition_has_local_semi(&node(enemy.clone())));
  assert!(!source_condition_has_local_semi(&node(unrelated.clone())));
  assert!(source_condition_has_local_semi(&node(serde_json::json!({"tag":"Operator","attrs":{"Type":"Or"},"children":[unrelated,local]}))));
  assert!(!source_condition_has_local_semi(&node(serde_json::json!({"tag":"Conditions","attrs":{},"children":[enemy]}))));
 }
 #[test]fn selected_weapon_regular_repeat_requires_exact_admission_and_unlocked_state(){
  for selected in [false,true]{
   for regular in [false,true]{
    for repeated in [false,true]{
     for uninterrupt in [false,true]{
      for semi in [false,true]{
       for physical in [false,true]{
        assert_eq!(source_selected_weapon_regular_repeat(selected,regular,repeated,Some((uninterrupt,semi,physical))),
         selected&&regular&&repeated&&!uninterrupt&&!semi&&!physical);
       }
      }
     }
     assert!(!source_selected_weapon_regular_repeat(selected,regular,repeated,None));
    }
   }
  }
 }
 #[test]fn repeated_weapon_entry_cannot_restart_without_authored_window(){
  let mut a=Actor::new(0.,1.,crate::inventory::Weapon::Fists);
  a.anim.set(Move::Punch);
  a.anim.tick=9;
  a.anim.hit_mask=1;
  source_start_armed_entry(&mut a,Move::Punch,None);
  assert_eq!(a.anim.action,Move::Punch);
  assert_eq!(a.anim.tick,9);
  assert_eq!(a.anim.hit_mask,1);
 }
 #[test]fn live_mapped_weapon_selection_uses_registry_and_merged_conditions(){
  let probe=|order,priority,admission,membership,condition,no_animation|SourceWeaponTemplateProbe{
   direct_order:order,declarations:vec![],unresolved_templates:vec![],
   priority:Some(priority),no_animation:Some(no_animation),direct_admission:None,
   merged_blocks:Some(WeaponMergedBlocks{conditions:vec![],locks:vec![],events:vec![]}),
   merged_conditions:condition,merged_locks:Some(true),lock_registration_pending:true,
   registration_admission:admission,registration_event_membership:membership,
   merged_key_event:Some(true),inheritance_pending:true,
  };
  let yes=Some(true);let no=Some(false);
  assert!(source_selected_animated_probe(&probe(1,100,yes,yes,yes,false),1));
  assert!(!source_selected_animated_probe(&probe(1,100,yes,yes,yes,false),2));
  assert!(!source_selected_animated_probe(&probe(1,100,None,yes,yes,false),1));
  assert!(!source_selected_animated_probe(&probe(1,100,yes,no,yes,false),1));
  assert!(!source_selected_animated_probe(&probe(1,100,yes,yes,no,false),1));
  assert!(!source_selected_animated_probe(&probe(1,100,yes,yes,yes,true),1));
  let mut unknown_keys=probe(1,100,yes,yes,yes,false);unknown_keys.merged_key_event=None;
  assert!(!source_selected_animated_probe(&unknown_keys,1));
  let rows=|p,q|vec![(Move::Heavy,None,Some(vec![p])),(Move::Double,None,Some(vec![q]))];
  let select=|p,q|source_mapped_weapon_selection(&rows(p,q),Move::Heavy);
  let rejected=rows(probe(1,100,no,yes,yes,false),probe(2,120,None,yes,yes,false));
  assert!(source_mapped_attack_rejected(&rejected,Move::Heavy));
  assert!(!source_mapped_attack_rejected(&rejected,Move::Double));
  assert!(!source_mapped_attack_rejected(&rejected,Move::Kick));
  let event_rejected=rows(probe(1,100,yes,no,yes,false),probe(2,120,yes,yes,yes,false));
  assert!(source_mapped_attack_rejected(&event_rejected,Move::Heavy));
  // Conditions/Keys can prove rejection even when the remaining row
  // has an unresolved registration predicate and a higher priority.
  let condition_rejected=rows(probe(1,100,yes,yes,no,false),probe(2,120,None,yes,yes,false));
  assert!(source_mapped_weapon_maxima(&condition_rejected).is_none());
  assert!(source_mapped_attack_rejected(&condition_rejected,Move::Heavy));
  assert!(!source_mapped_attack_rejected(&condition_rejected,Move::Double));
  let mut key_rejected=probe(1,100,yes,yes,yes,false);
  key_rejected.merged_key_event=no;
  assert!(source_mapped_attack_rejected(&rows(key_rejected,probe(2,120,None,yes,yes,false)),Move::Heavy));
  let mixed=vec![(Move::Heavy,None,Some(vec![probe(1,100,yes,yes,no,false),probe(2,120,yes,yes,None,false)]))];
  assert!(!source_mapped_attack_rejected(&mixed,Move::Heavy));
  assert!(!source_mapped_attack_rejected(&[(Move::Heavy,None,None)],Move::Heavy));
  assert!(!source_mapped_attack_rejected(&[(Move::Heavy,None,Some(vec![]))],Move::Heavy));
  let mut c=Controls::default();
  let event=crate::original_key_buffer::KeyEvent{kind:crate::original_key_buffer::KeyEventKind::Pressed,key:9,snapshot:crate::original_key_buffer::Snapshot::default()};
  let ranking=rank_weapon_candidate_rows(&condition_rejected);
  c.native_weapon_priority_candidates.push((event,condition_rejected,ranking));
  assert!(source_rejected_legacy_projection(&c,Move::Heavy));
  assert!(!source_rejected_legacy_projection(&c,Move::Double));
  c.magic=true;
  assert!(!source_rejected_legacy_projection(&c,Move::Heavy));
  c.magic=false;c.double=true;
  assert!(!source_rejected_legacy_projection(&c,Move::Heavy));
  let duplicate=vec![(Move::Heavy,None,Some(vec![probe(1,100,no,yes,yes,false),probe(2,120,None,yes,yes,false)]))];
  assert!(!source_mapped_attack_rejected(&duplicate,Move::Heavy));
  assert_eq!(select(probe(1,100,yes,yes,yes,false),probe(2,120,yes,yes,yes,false)),Some(Move::Double));
  assert_eq!(select(probe(1,100,yes,yes,yes,false),probe(2,120,no,yes,yes,false)),Some(Move::Heavy));
  assert_eq!(select(probe(1,100,yes,yes,yes,false),probe(2,120,yes,no,yes,false)),Some(Move::Heavy));
  assert_eq!(select(probe(1,100,yes,yes,yes,false),probe(2,120,yes,yes,no,false)),Some(Move::Heavy));
  assert_eq!(select(probe(1,100,no,yes,yes,false),probe(2,120,yes,no,yes,false)),Some(Move::Idle));
  assert_eq!(select(probe(1,100,yes,yes,yes,false),probe(2,120,None,yes,yes,false)),None);
  assert_eq!(select(probe(1,100,yes,yes,yes,false),probe(2,120,yes,yes,None,false)),None);
  assert_eq!(select(probe(1,150,yes,yes,yes,false),probe(2,120,None,yes,yes,false)),Some(Move::Heavy));
  assert_eq!(select(probe(1,150,yes,yes,yes,false),probe(2,150,None,yes,yes,false)),None);
  assert_eq!(select(probe(1,150,yes,yes,yes,false),probe(2,120,None,yes,yes,true)),None);
  assert_eq!(select(probe(1,150,None,yes,yes,false),probe(2,120,None,yes,yes,false)),None);
  assert_eq!(select(probe(1,100,yes,yes,yes,false),probe(2,100,yes,yes,yes,false)),None);
  assert_eq!(select(probe(1,100,yes,yes,yes,false),probe(2,120,yes,yes,yes,true)),None);
  // Independent priorities: a stronger side action must never remove
  // the animated maximum. An unresolved side row still blocks an
  // unverified batch; a weaker pending side row cannot beat its winner.
  let split=rows(probe(1,100,yes,yes,yes,false),probe(2,220,yes,yes,yes,true));
  assert_eq!(source_mapped_weapon_partitions(&split),Some([vec![((Move::Heavy,1),100)],vec![((Move::Double,2),220)]]));
  let split_pending=vec![(Move::Heavy,None,Some(vec![probe(1,100,yes,yes,yes,false)])),
   (Move::Double,None,Some(vec![probe(2,220,yes,yes,yes,true),probe(3,210,None,yes,yes,true)]))];
  assert_eq!(source_mapped_weapon_partitions(&split_pending),Some([vec![((Move::Heavy,1),100)],vec![((Move::Double,2),220)]]));
  let mut both=Controls::default();
  let press=crate::original_key_buffer::KeyEvent{kind:crate::original_key_buffer::KeyEventKind::Pressed,key:9,snapshot:crate::original_key_buffer::Snapshot::default()};
  let ranking=rank_weapon_candidate_rows(&split);
  both.native_weapon_priority_candidates.push((press.clone(),split,ranking));
  both.native_advanced_candidates.push((press,Some(vec![])));
  assert_eq!(source_joint_attack_partitions_with_down(&both,1,|_|None),
   Some([vec![((0,SourceJointAttack::Mapped(Move::Heavy,1)),100)],vec![((0,SourceJointAttack::Mapped(Move::Double,2)),220)]]));
  assert!(source_joint_attack_maxima(&both,1).is_none());
  let split_unknown=rows(probe(1,200,yes,yes,yes,false),probe(2,120,None,yes,yes,true));
  assert!(source_mapped_weapon_partitions(&split_unknown).is_none());
  // Compare mapped weapon rows with an eligible original perk.
  assert!(source_advanced_precedes_mapped_weapons(&[],130));
  assert!(source_advanced_precedes_mapped_weapons(&rows(probe(1,100,yes,yes,yes,false),probe(2,120,yes,yes,yes,false)),130));
  assert!(!source_advanced_precedes_mapped_weapons(&rows(probe(1,100,yes,yes,yes,false),probe(2,130,yes,yes,yes,false)),130));
  assert!(!source_advanced_precedes_mapped_weapons(&rows(probe(1,100,yes,yes,yes,false),probe(2,140,yes,yes,yes,false)),130));
  assert!(source_advanced_precedes_mapped_weapons(&rows(probe(1,100,yes,yes,yes,false),probe(2,140,no,yes,yes,false)),130));
  assert!(!source_advanced_precedes_mapped_weapons(&rows(probe(1,100,yes,yes,yes,false),probe(2,140,None,yes,yes,false)),130));
  assert!(source_advanced_precedes_mapped_weapons(&rows(probe(1,100,yes,yes,yes,false),probe(2,120,None,yes,yes,false)),130));
  assert!(!source_advanced_precedes_mapped_weapons(&rows(probe(1,100,yes,yes,yes,false),probe(2,130,None,yes,yes,false)),130));
  assert!(!source_advanced_precedes_mapped_weapons(&rows(probe(1,100,yes,yes,yes,false),probe(2,120,None,yes,yes,true)),130));
  assert_eq!(source_mapped_weapon_selection(&rows(probe(1,100,yes,yes,yes,false),probe(2,120,yes,yes,yes,false)),Move::Kick),None);
  // A mapped attack cannot beat an unresolved or tied advanced group
  // merely because that group has no unique winner.
  use crate::original_key_buffer::{AdvancedAttack,KeyEvent,KeyEventKind,Snapshot};
  let event=KeyEvent{kind:KeyEventKind::Pressed,key:10,snapshot:Snapshot::default()};
  let tied=vec![(event.clone(),Some(vec![AdvancedAttack::DoubleSweep,AdvancedAttack::DoubleJumpKick]))];
  let maxima=source_advanced_maxima(&tied).unwrap();
  assert_eq!(maxima.len(),2);
  assert_eq!(maxima[0].1,130);
  assert!(unique_advanced_winner(&tied).is_none());
  assert!(source_advanced_maxima(&[(event,None)]).is_none());
 }
 #[test]fn native_event_code_table_matches_all_sixteen_routes_and_default(){
  let expected=[0x18,0x20,0x28,0x10,0x10,0x58,0x60,0x10,0x30,0x40,0x10,0x48,0x50,0x68,0x70,0x78];
  for (i,offset) in expected.into_iter().enumerate(){assert_eq!(source_event_bucket_offset(i as i32+1),offset);}
  for code in [i32::MIN,-1,0,17,i32::MAX]{assert_eq!(source_event_bucket_offset(code),0x10);}
  let bindings=std::collections::BTreeMap::from([(1,SourceEventBinding{codes:(1..=16).collect(),extra:false})]);
  let buckets=SourceEventBuckets::rebuild(&[(1,Some(true))],&bindings);
  for code in 1..=16{assert!(buckets.list(source_event_bucket_offset(code)).unwrap().contains(&1));}
  assert_eq!(buckets.list(0x10),Some(&[1,1][..]));
 }
 #[test]fn native_event_bucket_insertion_preserves_order_and_last_pointer_dedup(){
  let bindings=std::collections::BTreeMap::from([
   (1,SourceEventBinding{codes:vec![1,2,1],extra:true}),
   (2,SourceEventBinding{codes:vec![1,1],extra:false}),
   (4,SourceEventBinding{codes:vec![1],extra:false}),
   (5,SourceEventBinding{codes:vec![4,11],extra:false}),
  ]);
  let buckets=SourceEventBuckets::rebuild(&[(1,Some(true)),(2,Some(true)),(3,None),
   (4,Some(false)),(5,Some(true)),(6,Some(true))],&bindings);
  assert_eq!(buckets.list(0x18),Some(&[1,2][..]));
  assert_eq!(buckets.list(0x20),Some(&[1][..]));
  assert_eq!(buckets.list(0x80),Some(&[1][..]));
  // The generic-event bucket and the unconditional all-moves append
  // are intentionally separate native operations.
  assert_eq!(buckets.list(0x10),Some(&[1,2,5,5,6][..]));
  assert_eq!(buckets.list(0x88),Some(&[][..]));
  assert_eq!(buckets.list(0x38),None);
  assert_eq!(buckets.pending,vec![3,6]);
  let rebuilt=SourceEventBuckets::rebuild(&[(2,Some(true))],&bindings);
  assert_eq!(rebuilt.list(0x18),Some(&[2][..]));
  assert_eq!(rebuilt.list(0x20),Some(&[][..]));
  assert_eq!(rebuilt.list(0x80),Some(&[][..]));
 }
 #[test]fn native_perk_route_switch_uses_distinct_lists_and_ordered_both(){
  use WeaponPerkListRoute::*;
  for (route,list) in [(1,ContextF8),(2,Context100),(3,Actor270),(4,Actor339aa60),(6,Actor130),(7,Actor339acc0)]{
   assert_eq!(weapon_perk_route_probe(route,|actual|{assert_eq!(actual,list);Some(true)}),Some(true));
   assert_eq!(weapon_perk_route_probe(route,|actual|{assert_eq!(actual,list);None}),None);
  }
  assert_eq!(weapon_perk_route_probe(5,|list|{assert_eq!(list,ContextF8);Some(false)}),Some(false));
  assert_eq!(weapon_perk_route_probe(5,|list|{assert_eq!(list,ContextF8);None}),None);
  let seen=std::cell::RefCell::new(Vec::new());
  assert_eq!(weapon_perk_route_probe(5,|list|{seen.borrow_mut().push(list);Some(list==ContextF8)}),Some(false));
  assert_eq!(*seen.borrow(),vec![ContextF8,Context100]);
  assert_eq!(weapon_perk_route_probe(5,|_|Some(true)),Some(true));
  assert_eq!(weapon_perk_route_probe(5,|list|if list==ContextF8{Some(true)}else{None}),None);
  for route in [0,8,-1,i32::MAX]{assert_eq!(weapon_perk_route_probe(route,|_|panic!("invalid native route cannot read a list")),Some(false));}
 }
 #[test]fn native_perk_names_match_exactly_and_require_complete_negative_evidence(){
  assert_eq!(weapon_perk_name_probe("PERK_A",["PERK_A","PERK_B"],false),Some(true));
  assert_eq!(weapon_perk_name_probe("PERK_A",["perk_a","PERK_AB"],true),Some(false));
  assert_eq!(weapon_perk_name_probe("PERK_A",["PERK_B"],false),None);
  assert_eq!(weapon_perk_name_probe("PERK_A",std::iter::empty::<&str>(),true),Some(false));
  assert_eq!(weapon_perk_name_probe("PERK_A",std::iter::empty::<&str>(),false),None);
 }
 #[test]fn weapon_screen_lock_probe_uses_explicit_scene_and_preserves_unknown_negation(){
  let node=|name:&str,not:&str|serde_json::from_value::<WeaponXmlNode>(serde_json::json!({"tag":"Screen","attrs":{"Name":name,"Not":not},"children":[]})).unwrap();
  for (name,id) in [("ShopArmor",1),("ShopWeapon",2),("ShopHelm",3),("ShopMissile",4),("ShopMagic",5),("ShopRuby",6),("ShopFree",7),("ShopRaidItemPack",8),("Profile",9),("Fight",10)]{
   assert_eq!(weapon_screen_lock_probe(&node(name,"0"),Some(id)),Some(true));
   assert_eq!(weapon_screen_lock_probe(&node(name,"0"),Some(0)),Some(false));
  }
  let fight=node("Fight","0");let not_fight=node("Fight","1");
  let eval=|scene|weapon_registration_locks_probe(&[not_fight.clone()],&|n|weapon_screen_lock_probe(n,scene));
  assert_eq!(eval(Some(10)),Some(false));
  assert_eq!(eval(Some(5)),Some(true));
  assert_eq!(eval(None),None);
  assert_eq!(weapon_screen_lock_probe(&fight,Some(12)),None);
  assert_eq!(weapon_screen_lock_probe(&node("Unknown","1"),Some(10)),Some(false));
  for name in ["Unknown","","fight","GeneralMenu","None"]{
   assert_eq!(weapon_screen_lock_probe(&node(name,"0"),Some(0)),Some(true));
   assert_eq!(weapon_screen_lock_probe(&node(name,"0"),Some(11)),Some(false));
   assert_eq!(weapon_registration_locks_probe(&[node(name,"1")],&|n|weapon_screen_lock_probe(n,Some(0))),Some(false));
   assert_eq!(weapon_registration_locks_probe(&[node(name,"1")],&|n|weapon_screen_lock_probe(n,None)),None);
  }
 }
 #[test]fn weapon_lock_skeleton_uses_exact_source_identity_and_subtype(){
  let mut a=Actor::new(0.,1.,crate::inventory::Weapon::Fists);
  let node=|attrs:serde_json::Value|serde_json::from_value::<WeaponXmlNode>(serde_json::json!({"tag":"Item","attrs":attrs,"children":[]})).unwrap();
  let named=node(serde_json::json!({"Type":"Skeleton","Name":"source_fixture","SubType":"SkeletonMagic"}));
  assert_eq!(weapon_lock_condition(&named,&a),None);
  a.source_lock_skeleton=Some(("source_fixture".into(),"Skeleton".into(),Some("SkeletonMagic".into())));
  assert_eq!(weapon_lock_condition(&named,&a),Some(true));
  assert_eq!(weapon_lock_condition(&node(serde_json::json!({"Name":"source_fixture"})),&a),Some(true));
  assert_eq!(weapon_lock_condition(&node(serde_json::json!({"Type":"Skeleton","Name":"other"})),&a),None);
  a.source_lock_skeleton=None;
  assert_eq!(weapon_lock_condition(&named,&a),None);
 }
 #[test]fn weapon_lock_bound_slots_preserve_exact_magic_and_ranged_ids(){
  let mut a=Actor::new(0.,1.,crate::inventory::Weapon::Fists);
  a.magic_id="MAGIC_FIRE_BALL".into();
  a.ranged_id="source-ranged-fixture".into();
  a.magic=false;a.ranged=false;
  assert_eq!(weapon_bound_item_slots(&a)[3],("Ranged",None));
  assert_eq!(weapon_bound_item_slots(&a)[4],("Magic",None));
  a.magic=true;a.ranged=true;
  assert_eq!(weapon_bound_item_slots(&a)[3],("Ranged",Some(&a.ranged_id)));
  assert_eq!(weapon_bound_item_slots(&a)[4],("Magic",Some(&a.magic_id)));
  a.magic_id="changed-magic-fixture".into();
  a.ranged_id="changed-ranged-fixture".into();
  assert_eq!(weapon_bound_item_slots(&a)[3].1.map(String::as_str),Some("changed-ranged-fixture"));
  assert_eq!(weapon_bound_item_slots(&a)[4].1.map(String::as_str),Some("changed-magic-fixture"));
 }
 #[test]fn native_item_predicate_matches_fields_on_one_row_and_preserves_partial_context(){
  let node=|attrs:serde_json::Value|serde_json::from_value::<WeaponXmlNode>(serde_json::json!({"tag":"Item","attrs":attrs,"children":[]})).unwrap();
  let items=[(Some("Weapon"),Some("Katana"),Some("A")),(Some("Armor"),Some("Light"),Some("B"))];
  assert_eq!(weapon_item_list_probe(&node(serde_json::json!({"Type":"Weapon","SubType":"Katana","Name":"A"})),&items,true),Some(true));
  assert_eq!(weapon_item_list_probe(&node(serde_json::json!({"Type":"Weapon","Name":"B"})),&items,true),Some(false));
  assert_eq!(weapon_item_list_probe(&node(serde_json::json!({"Type":"Weapon","Name":"B"})),&items,false),None);
  assert_eq!(weapon_item_list_probe(&node(serde_json::json!({"Name":"B"})),&items,false),Some(true));
  assert_eq!(weapon_item_list_probe(&node(serde_json::json!({"Type":"Armor","SubType":""})),&items,false),Some(true));
  assert_eq!(weapon_item_list_probe(&node(serde_json::json!({})),&[],true),Some(false));
  assert_eq!(weapon_item_list_probe(&node(serde_json::json!({})),&items,true),Some(true));
  assert_eq!(weapon_item_list_probe(&node(serde_json::json!({"Type":"Weapon","SubType":"Katana"})),&[(Some("Weapon"),None,Some("A"))],true),None);
  assert_eq!(weapon_item_list_probe(&node(serde_json::json!({"Type":"Weapon","Player":"Enemy"})),&items,true),None);
 }
 #[test]fn gatekeeper_exclusion_uses_bound_armor_and_refreshes_registration(){
  use crate::inventory::Weapon;
  let mut a=Actor::new(0.,1.,Weapon::Fists);
  let node:WeaponXmlNode=serde_json::from_value(serde_json::json!({"tag":"Item","attrs":{"Type":"Armor","Name":"BODY_GATEKEEPER","Not":"1"},"children":[]})).unwrap();
  let probe=|a:&Actor|weapon_registration_lock_node(&node,&|n|weapon_lock_condition(n,a));
  a.armor_id.clear();
  assert_eq!(probe(&a),None);
  a.armor_id="BODY_GATEKEEPER".into();
  assert_eq!(probe(&a),Some(false));
  crate::equipment::equip(&mut a,"Fists".into(),"ARMOR_SENSEI_KENDO".into(),"HEAD_KENJI".into(),"NoRanged".into());
  a.source_skeleton_compatible=Some(true);
  assert_eq!(probe(&a),Some(true));
  let table=source_weapon_template_table();
  let mut cache=None;
  SourceLockRegistry::refresh(&mut cache,table,&a,None,Some(10));
  for name in ["HighKneeUp","BackKick","ReverseJumpKick","ShortJumpKick","AxeKick","DodgeReverseKick","DodgeKick"]{
   for row in &table.moves[name]{
    assert_eq!(cache.as_ref().unwrap().probe(row.order),Some(true),"{name}");
    assert_eq!(cache.as_ref().unwrap().event_membership(row.order,2),Some(true),"{name}");
   }
  }
  a.armor_id="BODY_GATEKEEPER".into();
  SourceLockRegistry::refresh(&mut cache,table,&a,None,Some(10));
  for row in &table.moves["BackKick"]{
   assert_eq!(cache.as_ref().unwrap().admission(row.order),Some(false));
  }
  a.armor_id="RF_UNKNOWN_ARMOR".into();
  assert_eq!(probe(&a),None);
 }
 #[test]fn weapon_locks_use_live_skeleton_and_verified_perk_ownership(){
  use crate::original_key_buffer::NativeKeyHistory;
  let mut a=Actor::new(0.,1.,crate::inventory::Weapon::Fists);
  let mut h=NativeKeyHistory::default();
  let event=h.press_event(9).unwrap();
  let skeleton:WeaponXmlNode=serde_json::from_value(serde_json::json!({"tag":"Item","attrs":{"Type":"Skeleton","SubType":"Skeleton"},"children":[]})).unwrap();
  let perk:WeaponXmlNode=serde_json::from_value(serde_json::json!({"tag":"Perk","attrs":{"Name":"PERK_DOUBLE_SWEEP"},"children":[]})).unwrap();
  let unknown:WeaponXmlNode=serde_json::from_value(serde_json::json!({"tag":"Perk","attrs":{"Name":"UNVERIFIED","Not":"1"},"children":[]})).unwrap();
  assert_eq!(weapon_lock_condition(&skeleton,&a),None);
  assert_eq!(weapon_lock_condition(&perk,&a),Some(false));
  a.source_skeleton_compatible=Some(true);
  a.source_move_perks.push("PERK_DOUBLE_SWEEP".into());
  assert_eq!(weapon_lock_condition(&skeleton,&a),Some(true));
  assert_eq!(weapon_lock_condition(&perk,&a),Some(true));
  assert_eq!(weapon_key_condition_probe(&unknown,&event,1,&|n|weapon_lock_condition(n,&a)),None);
  let locks:WeaponXmlNode=serde_json::from_value(serde_json::json!({"tag":"Locks","attrs":{},"children":[
   {"tag":"Item","attrs":{"Type":"Skeleton","SubType":"Skeleton"},"children":[]},
   {"tag":"Perk","attrs":{"Name":"PERK_DOUBLE_SWEEP"},"children":[]}
  ]})).unwrap();
  assert_eq!(weapon_key_condition_probe(&locks,&event,1,&|n|weapon_lock_condition(n,&a)),Some(true));
  a.source_skeleton_compatible=Some(false);
  assert_eq!(weapon_key_condition_probe(&locks,&event,1,&|n|weapon_lock_condition(n,&a)),Some(false));
 }
 #[test]fn weapon_distance_probe_matches_original_x_bounds_and_missing_endpoints(){
  let node:WeaponXmlNode=serde_json::from_value(serde_json::json!({"tag":"Distance","attrs":{"Axis":"X","Min":"100","Max":"500"},"children":[
   {"tag":"From","attrs":{"Player":"Me","Object":"Pivot"},"children":[]},
   {"tag":"To","attrs":{"Player":"Enemy","Object":"Nodes","Part":"NPivot"},"children":[]}
  ]})).unwrap();
  for (d,expected) in [(99.,false),(100.,true),(500.,true),(501.,false)]{
   assert_eq!(weapon_distance_probe(&node,|part|{assert_eq!(part,"NPivot");Some(d)}),Some(expected));
  }
  assert_eq!(weapon_distance_probe(&node,|_|None),None);
  assert_eq!(weapon_distance_probe(&node,|_|Some(f32::NAN)),None);
  let mut unsupported=node;
  unsupported.attrs.insert("Axis".into(),"Y".into());
  assert_eq!(weapon_distance_probe(&unsupported,|_|Some(100.)),None);
 }
 #[test]fn weapon_enemy_predicate_requires_an_actual_opponent(){
  use crate::original_key_buffer::NativeKeyHistory;
  let a=Actor::new(0.,1.,crate::inventory::Weapon::Fists);
  let mut h=NativeKeyHistory::default();
  let event=h.press_event(9).unwrap();
  let node:WeaponXmlNode=serde_json::from_value(serde_json::json!({"tag":"CurrentAnimation","attrs":{"Name":"Physical","Player":"Enemy","Not":"1"},"children":[]})).unwrap();
  assert_eq!(weapon_key_condition_probe(&node,&event,1,&|leaf|weapon_actor_condition(leaf,&a,None,Some(true),"Test",None)),None);
 }
 #[test]fn weapon_actor_probe_preserves_unknown_and_round_negation(){
  use crate::original_key_buffer::NativeKeyHistory;
  let a=Actor::new(0.,1.,crate::inventory::Weapon::Fists);
  let mut h=NativeKeyHistory::default();
  let event=h.press_event(9).unwrap();
  let node=|tag:&str,name:&str,not:bool|->WeaponXmlNode{
   serde_json::from_value(serde_json::json!({"tag":tag,"attrs":{"Name":name,"Not":if not{"1"}else{"0"}},"children":[]})).unwrap()
  };
  let eval=|n:&WeaponXmlNode,round|weapon_key_condition_probe(n,&event,1,&|leaf|weapon_actor_condition(leaf,&a,None,round,"Test",None));
  assert_eq!(eval(&node("RoundStage","Fight",false),Some(true)),Some(true));
  assert_eq!(eval(&node("RoundStage","Fight",true),Some(true)),Some(false));
  assert_eq!(eval(&node("RoundStage","Fight",true),None),None);
  assert_eq!(eval(&node("RoundStage","EndStance",false),Some(false)),None);
  assert_eq!(eval(&node("CurrentAnimation","$Move",true),Some(true)),None);
  assert_eq!(eval(&node("CurrentInterval","Uninterrupt",true),Some(true)),None);
  assert_eq!(eval(&node("ModExists","MOD_UNKNOWN",true),Some(true)),None);
  assert_eq!(eval(&node("ModExists","MOD_TITAN",true),Some(true)),None);
  assert_eq!(eval(&node("ModExists","MOD_NO_MOVE",false),Some(true)),Some(false));
 }
 #[test]fn explicit_weapon_priority_never_defaults_or_collapses_conflicting_rows(){
  assert_eq!(unique_explicit_weapon_priority(&[]),None);
  assert_eq!(unique_explicit_weapon_priority(&[None]),None);
  assert_eq!(unique_explicit_weapon_priority(&[Some(115),None]),None);
  assert_eq!(unique_explicit_weapon_priority(&[Some(115),Some(120)]),None);
  assert_eq!(unique_explicit_weapon_priority(&[Some(130),Some(130)]),Some(130));
  let a=Actor::new(0.,1.,crate::inventory::Weapon::Fists);
  assert!(source_weapon_move_priority(&a,Move::Double).is_none());
 }
 #[test]fn physical_priority_group_replaces_lower_and_preserves_equal_rows(){
  // Native group insertion starts at zero and retains every equal row.
  assert_eq!(physical_animated_maxima([(1,-1)]),vec![]);
  assert_eq!(physical_animated_maxima([(1,0),(2,0)]),vec![(1,0),(2,0)]);
  assert_eq!(physical_animated_maxima([(1,110),(2,120),(3,120),(4,115)]),vec![(2,120),(3,120)]);
  assert_eq!(physical_animated_maxima([(1,120),(2,120),(3,130),(4,120),(3,130)]),vec![(3,130),(3,130)]);
 }
 #[test]fn double_sweep_unique_priority_does_not_invent_a_tie_break(){
  use crate::original_key_buffer::{AdvancedAttack::*,KeyEvent,KeyEventKind,Snapshot};
  let event=KeyEvent{kind:KeyEventKind::Pressed,key:10,snapshot:Snapshot::default()};
  let batch=|v:Vec<_>|vec![(event.clone(),Some(v))];
  assert_eq!(unique_advanced_winner(&batch(vec![ElbowStrike,DoubleSweep])),Some(DoubleSweep));
  assert_eq!(unique_advanced_winner(&batch(vec![DoubleSweep,DoubleSweep])),Some(DoubleSweep));
  assert_eq!(unique_advanced_winner(&batch(vec![DoubleSweep,DoubleJumpKick])),None);
  assert_eq!(unique_advanced_winner(&[(event,None)]),None);
 }
 #[test]fn ordinary_advanced_entry_rejects_special_or_unresolved_transition_rows(){
  let mut table:WeaponTemplateTable=serde_json::from_value(serde_json::json!({
   "moves":{"Test":[{"order":1,"name":"Test","templates":["T"],"attrs":{"Name":"Test","FileName":"test.bytes"},"child_tags":[],"blocks":[]}]},
   "templates":{"T":[{"order":2,"name":"T","templates":[],"attrs":{"Name":"T"},"child_tags":[],"blocks":[]}]}
  })).unwrap();
  assert!(source_other_advanced_regular_target(&table,"Test","test"));
  assert!(!source_other_advanced_regular_target(&table,"Test","wrong"));
  table.templates.get_mut("T").unwrap()[0].child_tags=Some(vec!["Transitions".into()]);
  assert!(!source_other_advanced_regular_target(&table,"Test","test"));
  table.templates.get_mut("T").unwrap()[0].child_tags=None;
  assert!(!source_other_advanced_regular_target(&table,"Test","test"));
 }
 #[test]fn low_kick_tail_respects_live_source_locks_before_other_perk_entry(){
  use crate::assets::ClipDb;
  use crate::original_key_buffer::{AdvancedAttack,NativeKeyHistory};
  let mut db:ClipDb=serde_json::from_str(include_str!("../assets/fight/clips.json")).unwrap();
  crate::equipment::add_clips(&mut db);crate::ragdoll::add_clips(&mut db);
  let lib=Library{db,pages:vec![],bg:Handle::default(),front:Handle::default()};
  for sign in [1.,-1.]{
   let mut a=Actor::new(0.,sign,crate::inventory::Weapon::Fists);
   crate::equipment::equip(&mut a,"Fists".into(),"ARMOR_SENSEI_KENDO".into(),"HEAD_KENJI".into(),"NoRanged".into());
   a.source_skeleton_compatible=Some(true);
   a.source_move_perks=vec!["PERK_ELBOW_STRIKE".into()];
   let b=Actor::new(sign*250.,-sign,crate::inventory::Weapon::Fists);
   let mut h=NativeKeyHistory::default();
   h.press_event(crate::original_key_buffer::snapshot_direction(6,sign<0.));
   let event=h.press_event(9).unwrap();
   for _ in 0..3{
    animate(&mut a,Move::Idle,&lib);physics::prepare_event_step(&mut a,&lib);
    physics::advance(&mut a,true,&lib);physics::capture(&mut a,&lib);
   }
   animate(&mut a,Move::LowKick,&lib);
   let mut locked=0;let mut unlocked=0;
   let ordinary=source_other_advanced_regular_target(source_weapon_template_table(),"ElbowStrike","elbow_strike");
   for _ in 0..180{
    if a.anim.action!=Move::LowKick{break}
    physics::prepare_event_step(&mut a,&lib);
    physics::advance(&mut a,true,&lib);physics::capture(&mut a,&lib);
    if let Some(state)=physics::source_live_local_animation(&a){
     let blocked=state.semi_uninterrupt||state.uninterrupt;
     if blocked{locked+=1;}else{unlocked+=1;}
     let expected=ordinary&&!blocked&&source_player_advanced_candidates(&event,&a,Some(&b),Some(true))
       .is_some_and(|v|v==[AdvancedAttack::ElbowStrike])&&
       crate::combat_timing::may_change_free_move(&a,Move::ElbowStrike);
     let mut c=Controls::default();c.native_advanced_events.push(event.clone());
     let action=player_control_action(&mut c,&a,Some(&b),Some(true),&lib);
     assert_eq!(action==Move::ElbowStrike,expected,"facing {sign}, locks {blocked}");
     if expected{
      let mut probe=a.clone();
      let entry=c.native_selected_attack_entry.take().expect("selected perk entry");
      assert_eq!(entry.0,action);
      animate_with_transition_context(&mut probe,action,&lib,None,true,Some(entry));
      assert_eq!(probe.anim.action,Move::ElbowStrike);
      assert_eq!(probe.clip(),"elbow_strike");
     }
    }
    animate(&mut a,Move::Idle,&lib);
   }
   assert!(locked>0,"missing native locked LowKick frames");
   assert!(unlocked>0,"missing native unlocked LowKick frames");
  }
 }
 #[test]fn other_four_owned_perk_attacks_enter_original_clips_from_physical_queue(){
  use crate::assets::ClipDb;
  use crate::original_key_buffer::{NativeKeyHistory,AdvancedAttack};
  let mut db:ClipDb=serde_json::from_str(include_str!("../assets/fight/clips.json")).unwrap();
  crate::equipment::add_clips(&mut db);crate::ragdoll::add_clips(&mut db);
  let lib=Library{db,pages:vec![],bg:Handle::default(),front:Handle::default()};
  for sign in [1.,-1.]{
   for (direction,key,double,winner,action,clip) in [
    (1,10,true,AdvancedAttack::DoubleJumpKick,Move::DoubleJumpKick,"double_jump_kick"),
    (4,10,true,AdvancedAttack::TwoFootJumpKick,Move::TwoFootJumpKick,"two_foot_jump_kick"),
    (6,9,false,AdvancedAttack::ElbowStrike,Move::ElbowStrike,"elbow_strike"),
    (8,10,true,AdvancedAttack::BackFlipKick,Move::BackFlipKick,"back_flip_kick"),
   ]{
    let mut a=Actor::new(0.,sign,crate::inventory::Weapon::Fists);
    crate::equipment::equip(&mut a,"Fists".into(),"ARMOR_SENSEI_KENDO".into(),"HEAD_KENJI".into(),"NoRanged".into());
    a.source_skeleton_compatible=Some(true);
    a.source_move_perks=vec![winner.source_perk().into()];
    let b=Actor::new(sign*250.,-sign,crate::inventory::Weapon::Fists);
    let mut h=NativeKeyHistory::default();
    h.press_event(crate::original_key_buffer::snapshot_direction(direction,sign<0.));
    let first=h.press_event(key).unwrap();
    let event=if double{h.release_event(key);h.press_event(key).unwrap()}else{first};
    let mut ready=false;
    for _ in 0..180{
     animate(&mut a,Move::Idle,&lib);
     physics::prepare_event_step(&mut a,&lib);
     physics::advance(&mut a,true,&lib);physics::capture(&mut a,&lib);
     if a.anim.action.free()&&source_player_advanced_candidates(&event,&a,Some(&b),Some(true)).is_some_and(|v|v==[winner])&&
       crate::combat_timing::may_change_free_move(&a,action){ready=true;break}
    }
    assert!(ready,"no eligible live idle frame for {clip}, facing {sign}");
    let mut c=Controls::default();
    a.source_move_perks.clear();
    c.native_advanced_events.push(event.clone());
    assert_ne!(player_control_action(&mut c,&a,Some(&b),Some(true),&lib),action);
    a.source_move_perks.push(winner.source_perk().into());
    c.native_advanced_events.push(event.clone());
    c.native_advanced_events.push(event.clone());
    // Native admission deduplicates the same movement identity.
    // Repeated snapshots in a single batch are one winner, not a
    // reason to reject the whole batch or trigger a second action.
    assert_eq!(player_control_action(&mut c,&a,Some(&b),Some(true),&lib),action);
    assert!(c.native_advanced_events.is_empty());
    assert_ne!(player_control_action(&mut c,&a,Some(&b),Some(true),&lib),action);
    c.native_advanced_events.push(event);
    assert_eq!(player_control_action(&mut c,&a,Some(&b),Some(true),&lib),action);
    assert!(c.native_advanced_events.is_empty());
    let entry=c.native_selected_attack_entry.take().expect("exact perk transition handoff");
    assert_eq!(entry.0,action);
    animate_with_transition_context(&mut a,action,&lib,None,true,Some(entry));
    assert_ne!(player_control_action(&mut c,&a,Some(&b),Some(true),&lib),action);
    assert!(c.native_selected_attack_entry.is_none(),"held perk input retained a stale transition");
    assert_eq!(a.anim.action,action);
    assert_eq!(a.clip(),clip);
    assert_eq!(physics::source_move(&a),Some(winner.source_name()));
    assert!(a.anim.source_clock().is_some());
   }
  }
 }
 #[test]fn double_sweep_live_selector_starts_original_clip_only_with_owned_perk(){
  use crate::assets::ClipDb;
  use crate::original_key_buffer::{NativeKeyHistory,AdvancedAttack};
  let mut db:ClipDb=serde_json::from_str(include_str!("../assets/fight/clips.json")).unwrap();
  crate::equipment::add_clips(&mut db);crate::ragdoll::add_clips(&mut db);
  let lib=Library{db,pages:vec![],bg:Handle::default(),front:Handle::default()};
  for sign in [1.,-1.]{
   let mut a=Actor::new(0.,sign,crate::inventory::Weapon::Fists);
   crate::equipment::equip(&mut a,"Fists".into(),"ARMOR_SENSEI_KENDO".into(),"HEAD_KENJI".into(),"NoRanged".into());
   a.source_skeleton_compatible=Some(true);
   a.source_move_perks=vec!["PERK_DOUBLE_SWEEP".into()];
   let mut h=NativeKeyHistory::default();
   h.press_event(5);let first=h.press_event(10).unwrap();
   h.release_event(10);let second=h.press_event(10).unwrap();
   // Locate a genuine reported source frame, not an invented Idle context.
   let mut ready=false;
   for _ in 0..180{
    animate(&mut a,Move::Idle,&lib);
    physics::prepare_event_step(&mut a,&lib);
    physics::advance(&mut a,true,&lib);physics::capture(&mut a,&lib);
    if source_player_advanced_candidates(&second,&a,None,Some(true)).is_some_and(|v|v==[AdvancedAttack::DoubleSweep])&&
       crate::combat_timing::may_change_free_move(&a,Move::DoubleSweep){ready=true;break}
   }
   assert!(ready,"no eligible live source idle frame: name={:?}, clip={}, clock={}, local={:?}",
     physics::source_move(&a),a.clip(),a.anim.source_clock().is_some(),physics::source_live_local_animation(&a));
   let mut c=Controls::default();c.kick=true;
   c.native_advanced_events.push(first);
   assert_ne!(player_control_action(&mut c,&a,None,Some(true),&lib),Move::DoubleSweep);
   a.source_move_perks.clear();
   c.native_advanced_events.push(second.clone());
   assert_ne!(player_control_action(&mut c,&a,None,Some(true),&lib),Move::DoubleSweep);
   a.source_move_perks.push("PERK_DOUBLE_SWEEP".into());
   c.native_advanced_events.push(second);
   let action=player_control_action(&mut c,&a,None,Some(true),&lib);
   assert_eq!(action,Move::DoubleSweep);
   assert!(c.native_advanced_events.is_empty());
   let entry=c.native_selected_attack_entry.take().expect("selected DoubleSweep entry");
   assert_eq!(entry.0,action);
   animate_with_transition_context(&mut a,action,&lib,None,true,Some(entry));
   assert_eq!(a.anim.action,Move::DoubleSweep);
   assert_eq!(a.clip(),"double_sweep");
   assert_eq!(physics::source_move(&a),Some("DoubleSweep"));
   assert!(a.anim.source_clock().is_some());
   assert_ne!(player_control_action(&mut c,&a,None,Some(true),&lib),Move::DoubleSweep);
  }
 }
 #[test]fn double_sweep_second_physical_tap_after_low_kick_uses_live_frame_and_native_window(){
  use crate::assets::ClipDb;
  use crate::original_key_buffer::{AdvancedAttack,NativeKeyHistory,SEQUENCE_RESET};
  let mut db:ClipDb=serde_json::from_str(include_str!("../assets/fight/clips.json")).unwrap();
  crate::equipment::add_clips(&mut db);crate::ragdoll::add_clips(&mut db);
  let lib=Library{db,pages:vec![],bg:Handle::default(),front:Handle::default()};
  for sign in [1.,-1.]{
   let mut locked=0;
   let mut expired=0;
   let mut checked=0;
   for delay in 1..=SEQUENCE_RESET+2{
    let mut a=Actor::new(0.,sign,crate::inventory::Weapon::Fists);
    crate::equipment::equip(&mut a,"Fists".into(),"ARMOR_SENSEI_KENDO".into(),"HEAD_KENJI".into(),"NoRanged".into());
    a.source_skeleton_compatible=Some(true);
    a.source_move_perks=vec!["PERK_DOUBLE_SWEEP".into()];
    // Start from a genuinely sampled pose before the first physical tap.
    for _ in 0..3{
     animate(&mut a,Move::Idle,&lib);
     physics::prepare_event_step(&mut a,&lib);
     physics::advance(&mut a,true,&lib);physics::capture(&mut a,&lib);
    }
    let mut c=Controls::default();c.down=true;c.kick=true;
    let mut history=NativeKeyHistory::default();
    history.press_event(5);
    let first=history.press_event(10).unwrap();
    crate::input::retain_source_advanced_events(&mut c,&[first]);
    let first_action=player_control_action(&mut c,&a,None,Some(true),&lib);
    assert_eq!(first_action,Move::LowKick);
    animate(&mut a,first_action,&lib);
    assert_eq!(a.anim.action,Move::LowKick);
    physics::prepare_event_step(&mut a,&lib);
    physics::advance(&mut a,true,&lib);physics::capture(&mut a,&lib);
    // Native release of a key still in the recent Tap list clears its
    // physical flag without emitting a Released event (0x31d0498).
    assert!(history.release_event(10).is_none());
    assert!(!history.is_pressed(10));
    assert!(c.native_advanced_events.is_empty());
    c.kick=false;
    for _ in 0..delay{
     let _=history.advance();
     animate(&mut a,Move::Idle,&lib);
     physics::prepare_event_step(&mut a,&lib);
     physics::advance(&mut a,true,&lib);physics::capture(&mut a,&lib);
    }
    let second=history.press_event(10).unwrap();
    let matches_keys=crate::original_key_buffer::source_advanced_attack_candidates(&second,sign as i32).contains(&AdvancedAttack::DoubleSweep);
    if !matches_keys{expired+=1;}
    // Only the verified predecessor is under test here. If its native
    // clock already finished, the independent idle-entry test covers it.
    if a.anim.action!=Move::LowKick{continue}
    checked+=1;
    let local=physics::source_live_local_animation(&a);
    let is_locked=local.as_ref().is_some_and(|state|state.uninterrupt);
    if matches_keys&&is_locked{locked+=1;}
    let eligible=source_player_advanced_candidates(&second,&a,None,Some(true))
     .is_some_and(|v|v==[AdvancedAttack::DoubleSweep]);
    let can_enter=eligible&&source_double_sweep_interruptible(&a)&&
     crate::combat_timing::may_change_free_move(&a,Move::DoubleSweep);
    c.kick=true;
    crate::input::retain_source_advanced_events(&mut c,&[second]);
    let desired=player_control_action(&mut c,&a,None,Some(true),&lib);
    assert_eq!(desired==Move::DoubleSweep,can_enter,"facing {sign}, delay {delay}");
    assert!(c.native_advanced_events.is_empty());
    if is_locked{assert_ne!(desired,Move::DoubleSweep,"native Uninterrupt cannot be bypassed");}
    if can_enter{
     assert!(matches_keys);
     let entry=c.native_selected_attack_entry.take().expect("selected DoubleSweep entry");
     assert_eq!(entry.0,desired);
     animate_with_transition_context(&mut a,desired,&lib,None,true,Some(entry));
     assert_eq!(a.anim.action,Move::DoubleSweep);
     assert_eq!(a.clip(),"double_sweep");
     assert_eq!(physics::source_move(&a),Some("DoubleSweep"));
     assert!(a.anim.source_clock().is_some());
    }
    assert_ne!(player_control_action(&mut c,&a,None,Some(true),&lib),Move::DoubleSweep);
   }
   assert!(checked>0,"no active first low kick frames for facing {sign}");
   assert!(expired>0,"native sequence expiry not exercised");
   // The original LowKick has Uninterrupt through frame 12. It is
   // not the authored early DoubleSweep predecessor (Sweep is).
   // Do not demand a transition from a still-locked first attack.
   assert!(locked>0,"no locked LowKick frame with a valid second tap for facing {sign}");
  }
 }
 #[test]fn selected_double_sweep_regular_entry_matches_perk_and_transition(){
  use crate::original_key_buffer::{AdvancedAttack,AdvancedAttackContext};
  use crate::original_training_descriptors::SourceLocalAnimationState;
  let owned=["PERK_DOUBLE_SWEEP"];
  for name in ["Sweep","LowKick","DoubleSweep","Other"]{
   for semi in [false,true]{
    for uninterrupt in [false,true]{
     for physical in [false,true]{
      for key in ["1key","2key","Other"]{
       for down in [false,true]{
        let mut tags=vec![key];
        if down{tags.push("Down");}
        if physical{tags.push("Physical");}
        let state=SourceLocalAnimationState{name,clip:"",tags,semi_uninterrupt:semi,uninterrupt};
        let ctx=AdvancedAttackContext::from_verified_state(&owned,Some(true),false,&state.tags,name,
         Some((semi,uninterrupt)),Some(true),false,false).unwrap();
        let shifted=name=="Sweep"&&semi;
        assert_eq!(source_selected_double_sweep_regular(&state),AdvancedAttack::DoubleSweep.admits(&ctx)&&!shifted);
       }
      }
     }
    }
   }
  }
 }
 #[test]fn double_sweep_entry_admits_authored_shift_only_in_semi_interval(){
  use crate::original_training_descriptors::source_local_animation_state;
  for i in 2..=19{
   let sweep=source_local_animation_state("Sweep","sweep",i,2,19).unwrap();
   let low=source_local_animation_state("LowKick","low_kick",i,2,19).unwrap();
   assert_eq!(source_double_sweep_regular_entry(&sweep),i<=5||i>=19);
   assert_eq!(source_double_sweep_regular_entry(&low),i>=13);
  }
 }
 #[test]fn early_double_sweep_live_physical_tap_preserves_shifted_entry_and_consumes_event(){
  use crate::assets::ClipDb;
  use crate::original_key_buffer::NativeKeyHistory;
  let mut db:ClipDb=serde_json::from_str(include_str!("../assets/fight/clips.json")).unwrap();
  crate::equipment::add_clips(&mut db);crate::ragdoll::add_clips(&mut db);
  let lib=Library{db,pages:vec![],bg:Handle::default(),front:Handle::default()};
  for sign in [1.,-1.]{
   let mut a=Actor::new(0.,sign,crate::inventory::Weapon::Fists);
   let mut far=Actor::new(sign*400.,-sign,crate::inventory::Weapon::Fists);
   for actor in [&mut a,&mut far]{
    crate::equipment::equip(actor,"Fists".into(),"ARMOR_SENSEI_KENDO".into(),"HEAD_KENJI".into(),"NoRanged".into());
    actor.source_skeleton_compatible=Some(true);
    for _ in 0..3{
     animate(actor,Move::Idle,&lib);physics::prepare_event_step(actor,&lib);
     physics::advance(actor,true,&lib);physics::capture(actor,&lib);
    }
   }
   a.source_move_perks.push("PERK_DOUBLE_SWEEP".into());
   let mut h=NativeKeyHistory::default();
   h.press_event(5);let first=h.press_event(10).unwrap();
   let mut c=Controls::default();c.down=true;c.kick=true;
   for _ in 0..180{
    if source_player_advanced_candidates(&first,&a,Some(&far),Some(true)).is_some()&&
     crate::combat_timing::may_change_free_move(&a,Move::Sweep){break}
    animate(&mut a,Move::Idle,&lib);physics::prepare_event_step(&mut a,&lib);
    physics::advance(&mut a,true,&lib);physics::capture(&mut a,&lib);
   }
   c.native_advanced_events.push(first);
   assert_eq!(player_control_action(&mut c,&a,Some(&far),Some(true),&lib),Move::Sweep);
   animate(&mut a,Move::Sweep,&lib);
   physics::prepare_event_step(&mut a,&lib);physics::advance(&mut a,true,&lib);physics::capture(&mut a,&lib);
   assert!(h.release_event(10).is_none());
   c.kick=false;
   for _ in 0..12{
    if physics::double_sweep_shift_source_frame(&a).is_some_and(|i| (2..=5).contains(&i)){break}
    let _=h.advance();
    animate(&mut a,Move::Idle,&lib);physics::prepare_event_step(&mut a,&lib);
    physics::advance(&mut a,true,&lib);physics::capture(&mut a,&lib);
   }
   let old=physics::double_sweep_shift_source_frame(&a).expect("consumed native Sweep frame");
   assert!((2..=5).contains(&old));
   let second=h.press_event(10).unwrap();
   c.kick=true;
   a.source_move_perks.clear();
   c.native_advanced_events.push(second.clone());
   assert_ne!(player_control_action(&mut c,&a,Some(&far),Some(true),&lib),Move::DoubleSweep);
   a.source_move_perks.push("PERK_DOUBLE_SWEEP".into());
   c.native_advanced_events.push(second);
   let selected=player_control_action(&mut c,&a,Some(&far),Some(true),&lib);
   assert_eq!(selected,Move::DoubleSweep,"early transition facing {sign}, frame {old}");
   let entry=c.native_selected_attack_entry.take().expect("selected DoubleSweep entry");
   assert_eq!(entry.0,selected);
   animate_with_transition_context(&mut a,selected,&lib,None,true,Some(entry));
   assert_eq!(a.anim.action,Move::DoubleSweep);
   assert_eq!(crate::combat_timing::double_sweep_clock_entry(&a,&lib),Some((old+1) as usize));
   physics::prepare_event_step(&mut a,&lib);
   assert_eq!(physics::native_event_index(&a),Some(old+1));
   physics::advance(&mut a,true,&lib);physics::capture(&mut a,&lib);
   assert!(c.native_advanced_events.is_empty());
   assert_ne!(player_control_action(&mut c,&a,Some(&far),Some(true),&lib),Move::DoubleSweep);
   animate(&mut a,Move::Idle,&lib);
   assert_eq!(crate::combat_timing::double_sweep_clock_entry(&a,&lib),Some((old+1) as usize));
  }
 }
 #[test]fn live_enemy_membership_never_uses_unsampled_animation_identity(){
  use crate::assets::ClipDb;
  let mut db:ClipDb=serde_json::from_str(include_str!("../assets/fight/clips.json")).unwrap();
  crate::equipment::add_clips(&mut db);crate::ragdoll::add_clips(&mut db);
  let lib=Library{db,pages:vec![],bg:Handle::default(),front:Handle::default()};
  for sign in [1.,-1.]{
   let mut b=Actor::new(0.,sign,crate::inventory::Weapon::Fists);
   crate::equipment::equip(&mut b,"Fists".into(),"ARMOR_SENSEI_KENDO".into(),"HEAD_KENJI".into(),"NoRanged".into());
   assert_eq!(source_enemy_fall_or_physical(&b),None);
   for _ in 0..3{
    animate(&mut b,Move::Idle,&lib);physics::prepare_event_step(&mut b,&lib);
    physics::advance(&mut b,true,&lib);physics::capture(&mut b,&lib);
   }
   assert!(physics::source_live_local_animation(&b).is_some());
   assert_ne!(source_enemy_fall_or_physical(&b),Some(true));
   b.anim.set(Move::Fall);
   assert_eq!(source_enemy_fall_or_physical(&b),None);
  }
 }
 #[test]fn titan_down_kick_lock_uses_exact_equipped_source_weapon_subtype(){
  let mut a=Actor::new(0.,1.,crate::inventory::Weapon::Fists);
  assert_eq!(source_titan_giant_sword(&a),Some(false));
  a.weapon=crate::inventory::Weapon::Other;
  assert_eq!(source_titan_giant_sword(&a),None);
  a.weapon_id="__missing_source_weapon__".into();
  assert_eq!(source_titan_giant_sword(&a),None);
  let content=crate::content::Content::load();
  let mut titan=0;
  let mut ordinary=0;
  for item in content.items.iter().filter(|i|i.kind=="Weapon"){
   let Some(subtype)=item.attrs.get("SubType").filter(|s|!s.is_empty())else{continue};
   let Some(e)=crate::equipment::item(&item.id)else{continue};
   if e.subtype.is_empty(){continue}
   a.weapon_id=item.id.clone();
   assert_eq!(source_titan_giant_sword(&a),Some(subtype=="TitanGiantSword"),"{}",item.id);
   if subtype=="TitanGiantSword"{titan+=1}else{ordinary+=1}
  }
  assert!(titan>0,"source TitanGiantSword not in runtime equipment catalog");
  assert!(ordinary>0);
  a.weapon=crate::inventory::Weapon::Fists;
  assert_eq!(source_titan_giant_sword(&a),Some(false));
 }
 #[test]fn first_down_kick_routes_to_source_sweep_only_when_competitors_are_excluded(){
  use crate::assets::ClipDb;
  use crate::original_key_buffer::NativeKeyHistory;
  let mut db:ClipDb=serde_json::from_str(include_str!("../assets/fight/clips.json")).unwrap();
  crate::equipment::add_clips(&mut db);crate::ragdoll::add_clips(&mut db);
  let lib=Library{db,pages:vec![],bg:Handle::default(),front:Handle::default()};
  for sign in [1.,-1.]{
   let mut a=Actor::new(0.,sign,crate::inventory::Weapon::Fists);
   let mut far=Actor::new(sign*400.,-sign,crate::inventory::Weapon::Fists);
   let mut near=Actor::new(sign*50.,-sign,crate::inventory::Weapon::Fists);
   for actor in [&mut a,&mut far,&mut near]{
    crate::equipment::equip(actor,"Fists".into(),"ARMOR_SENSEI_KENDO".into(),"HEAD_KENJI".into(),"NoRanged".into());
    actor.source_skeleton_compatible=Some(true);
    for _ in 0..3{
     animate(actor,Move::Idle,&lib);
     physics::prepare_event_step(actor,&lib);
     physics::advance(actor,true,&lib);physics::capture(actor,&lib);
    }
   }
   let mut h=NativeKeyHistory::default();
   h.press_event(5);let first=h.press_event(10).unwrap();
   let mut c=Controls::default();c.down=true;c.kick=true;
   // Locate a real sampled free pose before exercising the dispatcher.
   let mut ready=false;
   for _ in 0..180{
    if source_player_advanced_candidates(&first,&a,Some(&far),Some(true)).is_some()&&
       crate::combat_timing::may_change_free_move(&a,Move::Sweep){ready=true;break;}
    animate(&mut a,Move::Idle,&lib);physics::prepare_event_step(&mut a,&lib);
    physics::advance(&mut a,true,&lib);physics::capture(&mut a,&lib);
   }
   assert!(ready,"no sampled free state for Sweep facing {sign}");
   c.native_advanced_events.push(first.clone());
   let near_action=player_control_action(&mut c,&a,Some(&near),Some(true),&lib);
   // A near higher-priority or unresolved SuckerKick/LowKick prevents
   // either migrated lower-priority move from being declared the winner.
   use crate::original_key_buffer::{DownKickCandidate,DownKickSelection};
   let near_winner=source_live_down_kick_selection(&c,&a,&near,Some(true),&lib);
   assert_ne!(near_winner,DownKickSelection::Unique(DownKickCandidate::Sweep));
   assert_ne!(near_action,Move::Sweep);
   if near_winner==DownKickSelection::Unique(DownKickCandidate::LowKick){
    assert_eq!(near_action,Move::LowKick,"facing {sign}");
    let mut probe=a.clone();
    animate(&mut probe,near_action,&lib);
    assert_eq!(probe.anim.action,Move::LowKick);
    assert_eq!(probe.clip(),"low_kick");
   }else{
    assert_ne!(near_action,Move::LowKick,"unresolved or different winner facing {sign}");
   }
   assert!(c.native_advanced_events.is_empty());
   // Compare near and far against the same captured physical snapshot
   // before the next simulation tick replaces the candidate batch.
   assert_eq!(source_live_down_kick_selection(&c,&a,&far,Some(true),&lib),
      DownKickSelection::Unique(DownKickCandidate::Sweep));
   assert_ne!(player_control_action(&mut c,&a,Some(&near),Some(true),&lib),Move::LowKick,
     "held kick must not bypass the native event gate facing {sign}");
   assert!(c.native_advanced_events.is_empty());
   assert!(c.native_advanced_candidates.is_empty());
   assert_eq!(source_live_down_kick_selection(&c,&a,&far,Some(true),&lib),
      DownKickSelection::Unresolved,"no fresh snapshot facing {sign}");
   c.native_advanced_events.push(first.clone());
   assert_ne!(player_control_action(&mut c,&a,Some(&far),None,&lib),Move::Sweep);
   c.native_advanced_events.push(first.clone());
   a.source_skeleton_compatible=None;
   assert_ne!(player_control_action(&mut c,&a,Some(&far),Some(true),&lib),Move::Sweep);
   a.source_skeleton_compatible=Some(true);
   // A second physical Kick also matches the ordinary Sweep row. With
   // no purchased DoubleSweep perk, its presence cannot veto Sweep.
   let mut second_history=NativeKeyHistory::default();
   second_history.press_event(5);second_history.press_event(10).unwrap();
   let _=second_history.release_event(10);
   let second=second_history.press_event(10).unwrap();
   assert!(crate::original_key_buffer::source_down_kick_candidates(&second,sign as i32)
     .contains(&DownKickCandidate::DoubleSweep));
   a.source_move_perks.clear();
   // Two physical presses before the next 60 Hz tick must not discard
   // the entire verified down-kick family. Keep both snapshots and
   // their XML rows; no perk means the repeated Sweep identity wins.
   c.native_advanced_events.push(first.clone());
   c.native_advanced_events.push(second.clone());
   let batch_choice=player_control_action(&mut c,&a,Some(&far),Some(true),&lib);
   assert_eq!(c.native_advanced_candidates.len(),2);
   assert_eq!(source_live_down_kick_selection(&c,&a,&far,Some(true),&lib),
      DownKickSelection::Unique(DownKickCandidate::Sweep));
   assert_eq!(batch_choice,Move::Sweep,"two queued taps without perk facing {sign}");
   assert!(c.native_advanced_events.is_empty());
   // A punch or other movement family must not be silently excluded
   // from priority competition merely because the down-kick rows exist.
   let punch=crate::original_key_buffer::KeyEvent{
    kind:crate::original_key_buffer::KeyEventKind::Pressed,key:9,
    snapshot:crate::original_key_buffer::Snapshot::default()};
   c.native_advanced_events.push(punch);
   c.native_advanced_events.push(second.clone());
   let selected=player_control_action(&mut c,&a,Some(&far),Some(true),&lib);
   assert_eq!(source_live_down_kick_selection(&c,&a,&far,Some(true),&lib),
      DownKickSelection::Unresolved);
   if let Some(group)=source_live_mixed_joint_maxima(&c,&a,&far,Some(true),&lib){
    if matches!(group.as_slice(),[((_,SourceJointAttack::Down(DownKickCandidate::Sweep)),_)]){
     assert_eq!(selected,Move::Sweep);
    }else{assert_ne!(selected,Move::Sweep);}
   }else{assert_ne!(selected,Move::Sweep);}
   c.native_advanced_events.push(second);
   let second_choice=player_control_action(&mut c,&a,Some(&far),Some(true),&lib);
   assert_eq!(source_live_down_kick_selection(&c,&a,&far,Some(true),&lib),
      DownKickSelection::Unique(DownKickCandidate::Sweep));
   assert_eq!(second_choice,Move::Sweep,"second tap without perk facing {sign}");
   assert!(c.native_advanced_events.is_empty());
   c.native_advanced_events.push(first.clone());
   let chosen=player_control_action(&mut c,&a,Some(&far),Some(true),&lib);
   assert_eq!(chosen,Move::Sweep,"unambiguous first tap at far distance facing {sign}");
   assert_eq!(c.native_selected_ordinary_attack,Some(chosen));
   let entry=c.native_selected_attack_entry.take().expect("selected Down transition handoff");
   assert_eq!(entry.0,chosen);
   // Exercise actual fixed-tick dispatch with an isolated state. Unity
   // draws even when the list contains one candidate, and holding the
   // same button cannot trigger a new draw on the next tick.
   let mut seeded=Controls::default();seeded.down=true;seeded.kick=true;
   seeded.native_advanced_events.push(first);
   let mut rng=crate::original_key_buffer::NativeUnityIntRng::from_state([1,2,3,4]);
   let mut calls=0;
   let mut range=|lo,hi|{calls+=1;assert_eq!((lo,hi),(0,1));Some(rng.range(lo,hi))};
   assert_eq!(player_control_action_with_rng(&mut seeded,&a,Some(&far),Some(true),&lib,Some(&mut range)),Move::Sweep);
   assert_ne!(player_control_action_with_rng(&mut seeded,&a,Some(&far),Some(true),&lib,Some(&mut range)),Move::Sweep);
   assert_eq!(calls,1);
   assert_eq!(rng.state(),[2,3,4,2061]);
   assert!(c.native_advanced_events.is_empty());
   animate_with_transition_context(&mut a,chosen,&lib,None,true,Some(entry));
   assert_eq!(a.anim.action,Move::Sweep);
   assert_eq!(physics::source_move(&a),Some("Sweep"));
   assert!(a.anim.source_clock().is_some());
   assert_ne!(player_control_action(&mut c,&a,Some(&far),Some(true),&lib),Move::Sweep);
  }
 }
 #[test]fn armed_source_low_kick_keeps_xml_identity_instead_of_equipment_alias(){
  use crate::assets::ClipDb;
  let mut db:ClipDb=serde_json::from_str(include_str!("../assets/fight/clips.json")).unwrap();
  crate::equipment::add_clips(&mut db);crate::ragdoll::add_clips(&mut db);
  let lib=Library{db,pages:vec![],bg:Handle::default(),front:Handle::default()};
  let catalog=crate::content::Content::load();
  let item=catalog.items.iter().find(|i|i.kind=="Weapon"&&
    i.attrs.get("SubType").is_some_and(|s|!s.is_empty()&&s!="TitanGiantSword")&&
    crate::equipment::item(&i.id).is_some()).expect("original ordinary weapon");
  for sign in [1.,-1.]{
   let mut a=Actor::new(0.,sign,crate::inventory::Weapon::Fists);
   crate::equipment::equip(&mut a,item.id.clone(),"ARMOR_SENSEI_KENDO".into(),"HEAD_KENJI".into(),"NoRanged".into());
   assert!(a.weapon.armed());
   a.source_skeleton_compatible=Some(true);
   let c=Controls::default();
   assert_eq!(source_player_low_kick(&c,&a,&lib,false,false),Some(Move::SourceLowKick));
   let mut busy=a.clone();busy.anim.set(Move::Punch);
   assert_eq!(source_player_low_kick(&c,&busy,&lib,false,false),None,"no unverified busy-state entry");
   animate(&mut a,Move::SourceLowKick,&lib);
   assert_eq!(a.anim.action,Move::SourceLowKick);
   assert_eq!(a.clip(),"low_kick");
   assert_eq!(physics::source_move(&a),Some("LowKick"));
   let attacks=physics::attacks(&a);
   assert_eq!(attacks.len(),1);
   assert_eq!(attacks[0].attack_id,"14");
   assert_eq!((attacks[0].start+1,attacks[0].end+1),(4,6));
   assert_eq!(attacks[0].impulse,[245.,0.,245.]);
   assert_eq!(attacks[0].reaction,"Sweep");
   assert!(crate::combat_timing::window(&a,&lib).is_some());
   a.weapon=crate::inventory::Weapon::Fists;
   assert_eq!(a.clip(),"low_kick");
   assert_eq!(physics::source_move(&a),Some("LowKick"));
  }
 }
 #[test]fn source_sucker_kick_selects_against_verified_physical_fall(){
  use crate::assets::ClipDb;
  use crate::original_key_buffer::{NativeKeyHistory,DownKickCandidate,DownKickSelection};
  let mut db:ClipDb=serde_json::from_str(include_str!("../assets/fight/clips.json")).unwrap();
  crate::equipment::add_clips(&mut db);crate::ragdoll::add_clips(&mut db);
  let lib=Library{db,pages:vec![],bg:Handle::default(),front:Handle::default()};
  for sign in [1.,-1.]{
   let mut a=Actor::new(0.,sign,crate::inventory::Weapon::Fists);
   let mut b=Actor::new(sign*50.,-sign,crate::inventory::Weapon::Fists);
   for actor in [&mut a,&mut b]{
    crate::equipment::equip(actor,"Fists".into(),"ARMOR_SENSEI_KENDO".into(),"HEAD_KENJI".into(),"NoRanged".into());
    actor.source_skeleton_compatible=Some(true);
    actor.enchants.clear();
    for _ in 0..3{
     animate(actor,Move::Idle,&lib);physics::prepare_event_step(actor,&lib);
     physics::advance(actor,true,&lib);physics::capture(actor,&lib);
    }
   }
   let mut history=NativeKeyHistory::default();
   history.press_event(5);let first=history.press_event(10).unwrap();
   let mut ready=false;
   for _ in 0..180{
    if source_player_advanced_candidates(&first,&a,Some(&b),Some(true)).is_some()&&
       crate::combat_timing::may_change_free_move(&a,Move::SuckerKick){ready=true;break;}
    animate(&mut a,Move::Idle,&lib);physics::prepare_event_step(&mut a,&lib);
    physics::advance(&mut a,true,&lib);physics::capture(&mut a,&lib);
   }
   assert!(ready,"no verified attacker state facing {sign}");
   let world=physics::current_world(&b,&lib);
   // A native solver created without the original PhysicalFall admission
   // cannot establish CurrentAnimation membership, even with live nodes.
   let mut unclassified=b.clone();
   unclassified.motion.ragdoll=Some(crate::ragdoll::Ragdoll::new_native(world,&world));
   assert_eq!(source_enemy_fall_or_physical(&unclassified),None);
   let edge=crate::original_edge_contact::body().iter().position(|e|e.name=="EChest").unwrap();
   let node=crate::original_edge_contact::body()[edge].a;
   let point=world[node].truncate();
   assert_eq!(physics::physical_hit_native(&mut b,&a,&lib,sign,[12.,0.,0.],edge,point,"Physycal"),Some(true));
   assert_eq!(b.motion.ragdoll.as_ref().and_then(|r|r.source_physical_move()),Some("PhysicalFall"));
   assert_eq!(source_enemy_fall_or_physical(&b),Some(true));
   let mut c=Controls::default();c.down=true;c.kick=true;
   c.native_advanced_events.push(first.clone());
   let action=player_control_action(&mut c,&a,Some(&b),Some(true),&lib);
   assert_eq!(source_live_down_kick_selection(&c,&a,&b,Some(true),&lib),
      DownKickSelection::Unique(DownKickCandidate::SuckerKick));
   assert_eq!(action,Move::SuckerKick,"native PhysicalFall facing {sign}");
   assert!(c.native_advanced_events.is_empty());
   assert_ne!(player_control_action(&mut c,&a,Some(&b),Some(true),&lib),Move::SuckerKick);
   animate(&mut a,action,&lib);
   assert_eq!(physics::source_move(&a),Some("SuckerKick"));
   assert!(a.anim.source_clock().is_some());
  }
 }
 #[test]fn source_sucker_kick_selects_against_sampled_high_hit_fall(){
  use crate::original_key_buffer::{NativeKeyHistory,DownKickCandidate,DownKickSelection};
  // Use exactly the game's catalogue, including the original reaction
  // clips. A base fight-only fixture omits reaction overlays and panics
  // on Library::len before the real HighHitFall state can be sampled.
  let lib=Library{db:crate::assets::load_clip_db(),pages:vec![],bg:Handle::default(),front:Handle::default()};
  let clip=lib.db.clips.get("high_hit_fall").expect("original HighHitFall reaction in runtime catalogue");
  assert_eq!(clip.frames.len(),51);
  assert_eq!(crate::original_absolute_pose::frame_count("high_hit_fall"),Some(51));
  for sign in [1.,-1.]{
   let mut a=Actor::new(0.,sign,crate::inventory::Weapon::Fists);
   let mut b=Actor::new(sign*50.,-sign,crate::inventory::Weapon::Fists);
   for actor in [&mut a,&mut b]{
    crate::equipment::equip(actor,"Fists".into(),"ARMOR_SENSEI_KENDO".into(),"HEAD_KENJI".into(),"NoRanged".into());
    actor.source_skeleton_compatible=Some(true);
    for _ in 0..3{
     animate(actor,Move::Idle,&lib);physics::prepare_event_step(actor,&lib);
     physics::advance(actor,true,&lib);physics::capture(actor,&lib);
    }
   }
   let mut history=NativeKeyHistory::default();
   history.press_event(5);let first=history.press_event(10).unwrap();
   let mut ready=false;
   for _ in 0..180{
    if source_player_advanced_candidates(&first,&a,Some(&b),Some(true)).is_some()&&
       crate::combat_timing::may_change_free_move(&a,Move::SuckerKick){ready=true;break;}
    animate(&mut a,Move::Idle,&lib);physics::prepare_event_step(&mut a,&lib);
    physics::advance(&mut a,true,&lib);physics::capture(&mut a,&lib);
   }
   assert!(ready,"no verified attacker state facing {sign}");
   let mut c=Controls::default();c.down=true;c.kick=true;
   c.native_advanced_events.push(first.clone());
   assert_ne!(player_control_action(&mut c,&a,Some(&b),Some(true),&lib),Move::SuckerKick);
   // Enter the exact original reaction through the normal reaction/clock
   // path. Do not assign a fake sampled source or a synthetic enemy pose.
   b.react(Move::Fall,Some(("high_hit_fall","HighHitFall")));
   assert_eq!(source_enemy_fall_or_physical(&b),None,"unsampled reaction");
   let mut selected=false;
   for _ in 0..120{
    animate(&mut b,Move::Idle,&lib);physics::prepare_event_step(&mut b,&lib);
    physics::advance(&mut b,true,&lib);physics::capture(&mut b,&lib);
    if b.anim.action!=Move::Fall{break}
    if source_enemy_fall_or_physical(&b)!=Some(true){continue}
    assert_eq!(physics::source_move(&b),Some("HighHitFall"));
    let pose=physics::current_world(&b,&lib);
    let nearby=["NPivot","NTop","NKnee_1","NKnee_2","NHeel_1","NHeel_2"].into_iter().any(|name|{
     crate::original_transition_xml::standard_node(name).and_then(|i|pose.get(i))
      .is_some_and(|p|(a.x-p.x).abs()<=110.)
    });
    if !nearby{continue}
    c.native_advanced_events.push(first.clone());
    let action=player_control_action(&mut c,&a,Some(&b),Some(true),&lib);
    assert_eq!(source_live_down_kick_selection(&c,&a,&b,Some(true),&lib),
      DownKickSelection::Unique(DownKickCandidate::SuckerKick));
    assert_eq!(action,Move::SuckerKick,"sampled HighHitFall facing {sign}");
    assert!(c.native_advanced_events.is_empty());
    assert_ne!(player_control_action(&mut c,&a,Some(&b),Some(true),&lib),Move::SuckerKick);
    animate(&mut a,action,&lib);
    assert_eq!(a.anim.action,Move::SuckerKick);
    assert_eq!(a.clip(),"sucker_kick");
    assert_eq!(physics::source_move(&a),Some("SuckerKick"));
    assert!(a.anim.source_clock().is_some());
    assert_eq!(physics::attacks(&a)[0].attack_id,"17");
    selected=true;break;
   }
   assert!(selected,"no nearby sampled original HighHitFall selected SuckerKick facing {sign}");
  }
 }
 #[test]fn distinct_sucker_kick_uses_original_clip_and_attack_interval(){
  use crate::assets::ClipDb;
  let mut db:ClipDb=serde_json::from_str(include_str!("../assets/fight/clips.json")).unwrap();
  crate::equipment::add_clips(&mut db);crate::ragdoll::add_clips(&mut db);
  let lib=Library{db,pages:vec![],bg:Handle::default(),front:Handle::default()};
  let spec=crate::original_regular_transition::spec("SuckerKick","sucker_kick").unwrap();
  assert_eq!((spec.first,spec.midframes),(2,2));
  assert!(Move::SuckerKick.attack()&&!Move::SuckerKick.weapon_attack());
  for sign in [1.,-1.]{
   let mut a=Actor::new(0.,sign,crate::inventory::Weapon::Fists);
   let mut b=Actor::new(sign*50.,-sign,crate::inventory::Weapon::Fists);
   a.source_skeleton_compatible=Some(true);
   let c=Controls::default();
   assert_eq!(source_player_sucker_kick(&c,&a,&b,&lib,false,false),None);
   b.anim.set(Move::Fall);
   assert_eq!(source_player_sucker_kick(&c,&a,&b,&lib,false,false),None,"unsampled Fall is not verified membership");
   a.anim.set(Move::SuckerKick);
   assert_eq!(a.clip(),"sucker_kick");
   assert_eq!(physics::source_move(&a),Some("SuckerKick"));
   let attacks=physics::attacks(&a);
   assert_eq!(attacks.len(),1);
   let hit=&attacks[0];
   assert_eq!(hit.attack_id,"17");
   assert_eq!((hit.start+1,hit.end+1),(8,9));
   assert_eq!(hit.impulse,[245.,0.,245.]);
   assert_eq!(hit.reaction,"LowHeavy");
   assert!((hit.damage-8.).abs()<0.0001);
   assert_eq!(hit.edges.iter().map(String::as_str).collect::<Vec<_>>(),["EThigh_1","ECalf_1","EInstep_1","EToe_1","EFoot_1"]);
   assert!(crate::combat_timing::window(&a,&lib).is_some());
  }
 }
 #[test]fn equipped_titan_low_kick_is_selected_from_physical_tap_and_keeps_source_identity(){
  use crate::assets::ClipDb;
  use crate::original_key_buffer::{NativeKeyHistory,DownKickCandidate,DownKickSelection};
  let mut db:ClipDb=serde_json::from_str(include_str!("../assets/fight/clips.json")).unwrap();
  crate::equipment::add_clips(&mut db);crate::ragdoll::add_clips(&mut db);
  let lib=Library{db,pages:vec![],bg:Handle::default(),front:Handle::default()};
  let catalog=crate::content::Content::load();
  let item=catalog.items.iter().find(|i|i.kind=="Weapon"&&
    i.attrs.get("SubType").is_some_and(|s|s=="TitanGiantSword")&&
    crate::equipment::item(&i.id).is_some_and(|e|e.subtype=="TitanGiantSword"))
    .expect("original TitanGiantSword equipment");
  for sign in [1.,-1.]{
   let mut a=Actor::new(0.,sign,crate::inventory::Weapon::Fists);
   let mut b=Actor::new(sign*400.,-sign,crate::inventory::Weapon::Fists);
   crate::equipment::equip(&mut a,item.id.clone(),"ARMOR_SENSEI_KENDO".into(),"HEAD_KENJI".into(),"NoRanged".into());
   crate::equipment::equip(&mut b,"Fists".into(),"ARMOR_SENSEI_KENDO".into(),"HEAD_KENJI".into(),"NoRanged".into());
   a.source_skeleton_compatible=Some(true);b.source_skeleton_compatible=Some(true);
   assert!(a.weapon.armed(),"equipped {}",item.id);
   assert_eq!(source_titan_giant_sword(&a),Some(true));
   for actor in [&mut a,&mut b]{
    for _ in 0..3{
     animate(actor,Move::Idle,&lib);physics::prepare_event_step(actor,&lib);
     physics::advance(actor,true,&lib);physics::capture(actor,&lib);
    }
   }
   let mut history=NativeKeyHistory::default();
   history.press_event(5);let first=history.press_event(10).unwrap();
   let mut ready=false;
   for _ in 0..180{
    if source_player_advanced_candidates(&first,&a,Some(&b),Some(true)).is_some()&&
       crate::combat_timing::may_change_free_move(&a,Move::TitanLowKick){ready=true;break;}
    animate(&mut a,Move::Idle,&lib);physics::prepare_event_step(&mut a,&lib);
    physics::advance(&mut a,true,&lib);physics::capture(&mut a,&lib);
   }
   assert!(ready,"no verified equipped idle state: {} facing {sign}",item.id);
   let mut c=Controls::default();c.down=true;c.kick=true;
   c.native_advanced_events.push(first.clone());
   let action=player_control_action(&mut c,&a,Some(&b),Some(true),&lib);
   assert_eq!(source_live_down_kick_selection(&c,&a,&b,Some(true),&lib),
     DownKickSelection::Unique(DownKickCandidate::TitanLowKick));
   assert_eq!(action,Move::TitanLowKick,"equipped {} facing {sign}",item.id);
   assert!(c.native_advanced_events.is_empty());
   assert_ne!(player_control_action(&mut c,&a,Some(&b),Some(true),&lib),Move::TitanLowKick);
   animate(&mut a,action,&lib);
   assert_eq!(a.anim.action,Move::TitanLowKick);
   assert_eq!(a.clip(),"titan_low_kick");
   assert_eq!(physics::source_move(&a),Some("TitanLowKick"));
   assert!(a.anim.source_clock().is_some(),"original clock");
   assert_eq!(physics::attacks(&a)[0].attack_id,"15");
   // Active equipment, not the retained item ID, determines future entry.
   // Preserve the already selected source identity when the weapon drops.
   a.weapon=crate::inventory::Weapon::Fists;
   assert_eq!(source_titan_giant_sword(&a),Some(false));
   assert_eq!(a.clip(),"titan_low_kick");
   assert_eq!(physics::source_move(&a),Some("TitanLowKick"));
   assert_eq!(physics::attacks(&a)[0].attack_id,"15");
   a.anim.set(Move::Idle);
   assert_eq!(source_player_titan_low_kick(&c,&a,&lib,false,false),None);
  }
 }
 #[test]fn distinct_titan_low_kick_uses_original_clip_and_attack_interval(){
  use crate::assets::ClipDb;
  let mut db:ClipDb=serde_json::from_str(include_str!("../assets/fight/clips.json")).unwrap();
  crate::equipment::add_clips(&mut db);crate::ragdoll::add_clips(&mut db);
  let lib=Library{db,pages:vec![],bg:Handle::default(),front:Handle::default()};
  let spec=crate::original_regular_transition::spec("TitanLowKick","titan_low_kick").unwrap();
  assert_eq!((spec.first,spec.midframes),(1,2));
  assert!(Move::TitanLowKick.attack()&&!Move::TitanLowKick.weapon_attack());
  for sign in [1.,-1.]{
   let mut a=Actor::new(0.,sign,crate::inventory::Weapon::Fists);
   let c=Controls::default();
   assert_eq!(source_player_titan_low_kick(&c,&a,&lib,false,false),None);
   a.anim.set(Move::TitanLowKick);
   assert_eq!(a.clip(),"titan_low_kick");
   assert_eq!(physics::source_move(&a),Some("TitanLowKick"));
   let attacks=physics::attacks(&a);
   assert_eq!(attacks.len(),1);
   let hit=&attacks[0];
   assert_eq!(hit.attack_id,"15");
   assert_eq!((hit.start+1,hit.end+1),(11,13));
   assert_eq!(hit.impulse,[345.,0.,245.]);
   assert_eq!(hit.reaction,"LowHeavy");
   assert!(crate::combat_timing::window(&a,&lib).is_some());
  }
 }
 #[test]fn distinct_sweep_uses_original_clip_and_attack_interval(){
  use crate::assets::ClipDb;
  let mut db:ClipDb=serde_json::from_str(include_str!("../assets/fight/clips.json")).unwrap();
  crate::equipment::add_clips(&mut db);crate::ragdoll::add_clips(&mut db);
  let lib=Library{db,pages:vec![],bg:Handle::default(),front:Handle::default()};
  assert!(lib.db.clips.contains_key("sweep"),"original Sweep clip missing");
  let spec=crate::original_regular_transition::spec("Sweep","sweep").unwrap();
  assert_eq!((spec.first,spec.midframes),(2,2));
  for sign in [1.,-1.]{
   let mut a=Actor::new(0.,sign,crate::inventory::Weapon::Fists);
   crate::equipment::equip(&mut a,"Fists".into(),"ARMOR_SENSEI_KENDO".into(),"HEAD_KENJI".into(),"NoRanged".into());
   animate(&mut a,Move::Sweep,&lib);
   assert_eq!(a.anim.action,Move::Sweep);
   assert_eq!(a.clip(),"sweep");
   assert_eq!(physics::source_move(&a),Some("Sweep"));
   let attacks=physics::attacks(&a);
   assert_eq!(attacks.len(),1);
   assert_eq!(attacks[0].attack_id,"11");
   assert_eq!((attacks[0].start+1,attacks[0].end+1),(9,11));
  }
 }
 #[test]fn source_wall_gestures_are_player_relative_and_require_double_entry(){
  use crate::original_stick::Sector::*;
  use crate::original_wall_moves::Gesture::*;
  for (facing,back,up_back,forward,up_forward) in [(1.,Left,UpLeft,Right,UpRight),(-1.,Right,UpRight,Left,UpLeft)]{
   assert_eq!(relative_wall_gesture(up_back,false,facing),Some(UpBackTap));
   assert_eq!(relative_wall_gesture(back,true,facing),Some(BackBackTap));
   assert_eq!(relative_wall_gesture(back,false,facing),None);
   assert_eq!(relative_wall_gesture(forward,true,facing),None);
   assert_eq!(relative_wall_gesture(up_forward,false,facing),None);
  }
  assert_eq!(relative_wall_gesture(Left,true,0.),None);
 }
 #[test]fn source_wall_selection_respects_armor_mode_and_unresolved_endpoints(){
  use crate::original_wall_moves::Gesture::*;
  for g in [UpBackTap,BackBackTap]{
   for (d,m) in [(50.,Move::WallJump50),(125.,Move::WallJump100),(200.,Move::WallJump200),(250.,Move::WallJump250)]{
    assert_eq!(unique_wall_move(d,false,false,g),Some(m));
   }
   assert_eq!(unique_wall_move(50.,true,false,g),Some(Move::WallDashForward50));
   assert_eq!(unique_wall_move(125.,true,false,g),Some(Move::WallDashForward100));
   assert_eq!(unique_wall_move(200.,true,true,g),Some(Move::WallJump200Pvp));
   for d in [100.,150.,230.,301.]{assert_eq!(unique_wall_move(d,false,false,g),None);}
   assert_eq!(unique_wall_move(100.,true,false,g),None);
   assert_eq!(unique_wall_move(200.,true,false,g),None);
  }
 }
 #[test]fn original_back_wall_distance_both_facings(){
  assert_eq!(backward_wall_distance(-249.,-300.,300.,1.),Some(51.));
  assert_eq!(backward_wall_distance(249.,-300.,300.,-1.),Some(51.));
  assert_eq!(backward_wall_distance(-250.,-300.,300.,1.),Some(50.));
  assert_eq!(backward_wall_distance(250.,-300.,300.,-1.),Some(50.));
  assert_eq!(backward_wall_distance(0.,-300.,300.,0.),None);
 }
 #[test]fn source_movement_state_blocks_both_dash_and_wall_routes(){
  use crate::assets::ClipDb;
  use crate::original_wall_moves::Gesture;
  let db:ClipDb=serde_json::from_str(include_str!("../assets/fight/clips.json")).unwrap();
  let lib=Library{db,pages:vec![],bg:Handle::default(),front:Handle::default()};
  for sign in [1.,-1.]{
   let mut a=Actor::new(0.,sign,crate::inventory::Weapon::Fists);
   for (hp,stun) in [(0.,0),(100.,1)]{
    a.hp=hp;a.status.stun=stun;
    assert!(source_movement_state_blocked(&a));
    for action in [Move::DoubleStepForward,Move::BackHandflip,Move::DashBackwards]{
     assert!(!horizontal_dash_allowed(&a,action,&lib));
    }
    for g in [Gesture::UpBackTap,Gesture::BackBackTap]{
     assert!(source_wall_action(&a,&lib,g).is_none());
    }
   }
   a.hp=100.;a.status.stun=0;a.facing=0.;
   assert!(!horizontal_dash_allowed(&a,Move::DoubleStepForward,&lib));
  }
 }
 #[test]fn exact_source_dash_names_and_clips_have_original_clock(){
  use crate::assets::ClipDb;
  let db:ClipDb=serde_json::from_str(include_str!("../assets/fight/clips.json")).unwrap();
  let lib=Library{db,pages:vec![],bg:Handle::default(),front:Handle::default()};
  for (m,name,clip,frames) in [
    (Move::DoubleStepForward,"DoubleStepForward","double_step_forward",17),
    (Move::BackHandflip,"BackHandflip","back_handflip",34),
    (Move::DashBackwards,"DashBackwards","dash_backwards",17)]{
   let mut a=Actor::new(0.,1.,Weapon::Fists);a.anim.set(m);
   assert!(!m.free()&&!m.attack());
   assert_eq!(a.clip(),clip);assert_eq!(physics::source_move(&a),Some(name));
   assert_eq!(lib.db.clips[clip].frames.len(),frames);
   assert!(physics::attacks(&a).is_empty());
   let window=crate::combat_timing::window(&a,&lib).expect("exact source movement timing");
   a.anim.begin_source(window);
   assert!(a.anim.source_clock().is_some());
  }
 }
}
'''

def itu_rendering(s):
 import re
 # Pass the authored cinematic pose only from the actual battle renderer.
 # All other actor_surface callers (Home, assistants) retain their old path.
 signature=re.compile(r"(?m)^(\s*(?:pub(?:\([^)]*\))?\s+)?fn actor_surface\()([^\n)]*)(\))")
 sig=signature.search(s)
 if sig is None:raise RuntimeError("actor_surface signature missing")
 s=s[:sig.start()]+sig.group(1)+sig.group(2).rstrip().rstrip(",")+",stage_itu:Option<&[Vec3]>"+sig.group(3)+s[sig.end():]
 start=s.index("pub fn render(")
 next_fn=re.search(r"(?m)^(?:pub(?:\([^)]*\))?\s+)?fn\s+\w+\s*\(",s[start+1:])
 end=start+1+next_fn.start() if next_fn else len(s)
 calls=re.compile(r"\bactor_surface\(([^()\n]+)\)")
 main=s[start:end]
 main,n=calls.subn(lambda m:"actor_surface("+m.group(1)+",crate::cinematic::staged_itu_world(&f,id.0,&lib,rig.alpha).as_deref())",main)
 if n!=1:raise RuntimeError("expected one live actor_surface call, got "+str(n))
 def other(part):
  return calls.sub(lambda m:m.group(0) if "stage_itu:Option" in m.group(1) else "actor_surface("+m.group(1)+",None)",part)
 s=other(s[:start])+main+other(s[end:])
 s=rep(s,"let depth=pose.iter().take(19).any(|p|(p.z-pose[18].z).abs()>0.001);",
 """let itu=if !staged&&frame.points.len()==75{crate::physics::presented_itu_nodes(a,alpha)}else{None};
 let depth=pose.iter().take(19).any(|p|(p.z-pose[18].z).abs()>0.001)||itu.is_some();""")
 s=rep(s,"let Some(g)=g else{continue};\n  if !staged&&depth{",
 """let Some(g)=g else{continue};
  if let Some(full)=stage_itu.filter(|p|p.len()==75&&frame.points.len()==75&&equipment::weapon_model(a).is_some_and(|w|std::ptr::eq(w,g))){
   if let Some(w)=equipment::weapon_model_for_frame(a,frame){w.append_surface(full,&mut surface,None,x,a.facing,alpha);}
   continue;
  }
  if let Some(extra)=itu.as_ref().filter(|_|equipment::weapon_model(a).is_some_and(|w|std::ptr::eq(w,g))){
   let mut full=pose.to_vec();full.extend_from_slice(extra);
   if let Some(w)=equipment::weapon_model_for_frame(a,frame){w.append_surface(&full,&mut surface,None,x,a.facing,alpha);}
   continue;
  }
  if !staged&&depth{""")
 s=rep(s,"let depth:Vec<f32>=pose.iter().map(|p|p.z-pose[18].z).collect();",
 """let mut depth:Vec<f32>=pose.iter().map(|p|p.z-pose[18].z).collect();
  if !staged&&frame.points.len()==75{if let Some(extra)=crate::physics::presented_itu_nodes(a,alpha){depth.extend(extra.iter().map(|p|p.z-pose[18].z));}}""")
 return s

def preview(s):
 s=rep(s,"if let Some(w)=equipment::weapon_model(a){w.append(f,out);}","if let Some(w)=equipment::weapon_model_for_frame(a,f){w.append(f,out);}")
 s=rep(s,"pub bag_image:Handle<Image>,","pub bag_image:Handle<Image>,pub(crate) home_target_offset:f32,pub(crate) home_target_visible:bool,pub(crate) home_pair_camera:Option<crate::original_training_tick::CameraPair>,")
 s=rep(s,"Preview{image,bag_image,","Preview{image,bag_image,home_target_offset:0.,home_target_visible:false,home_pair_camera:None,")
 s=rep(s,"if s.screen!=Screen::Home{preview.home_camera_nodes=None;preview.home_follow=None;return;}",
   "if s.screen!=Screen::Home{preview.home_camera_nodes=None;preview.home_follow=None;preview.home_pair_camera=None;return;}")
 s=rep(s,"  p.home_camera_nodes=Some([com,pivot]);\n  p.home_follow.get_or_insert_with(crate::original_dojo::HomeFollow::new).advance(com);",
 '''  p.home_camera_nodes=Some([com,pivot]);
  p.home_pair_camera=None;
  let target=if fight.home_target==crate::original_training_tick::HomeTarget::Rival{
   let other=crate::physics::current_world(&fight.actors[1],&lib);
   Some((other[54].truncate(),other[18].truncate()))
  }else{
   fight.home_bag.as_ref().map(|bag|(Vec2::from_array(bag.camera_center()),Vec2::from_array(bag.live_pivot())))
  };
  p.home_pair_camera=target.and_then(|(center,anchor)|crate::original_training_tick::camera_pair(
   [com.to_array(),(center-origin).to_array()],[pivot.to_array(),(anchor-origin).to_array()]));
  let follow=p.home_pair_camera.map_or(com,|pair|Vec2::from_array(pair.center));
  p.home_follow.get_or_insert_with(crate::original_dojo::HomeFollow::new).advance(follow);''')
 s=rep(s," p.home_player_offset=0.;"," p.home_pair_camera=None;p.home_player_offset=0.;")
 a=s.index("pub(crate) fn render_home_bag(")
 # This function is appended by the preceding overlay and ends the file.
 if s[a:].count("pub(crate) fn render_home_bag(")!=1:raise RuntimeError("target renderer not unique")
 return s[:a]+r'''pub(crate) fn render_home_bag(s:Res<Session>,f:Res<crate::core::Fight>,lib:Option<Res<Library>>,
 mut preview:ResMut<Preview>,mut camera:Query<&mut Camera,With<HomeBagCamera>>,
 mut q:Query<(&Mesh2d,&mut Transform,&mut Visibility),With<HomeBagMesh>>,mut meshes:ResMut<Assets<Mesh>>){
 let home=s.screen==Screen::Home&&f.home_player_active&&f.ready;
 let rival=home&&f.home_target==crate::original_training_tick::HomeTarget::Rival&&lib.is_some();
 let geometry=if home&&!rival{f.home_bag.as_ref().and_then(|b|b.geometry())}else{None};
 preview.home_target_offset=0.;preview.home_target_visible=rival||geometry.is_some();
 for mut c in &mut camera{c.is_active=preview.home_target_visible;}
 for (h,mut t,mut v) in &mut q{
  if rival{
   if let Some(lib)=lib.as_ref(){
    let x=crate::rendering::render_home_actor(&mut meshes,h,&mut t,&f.actors[1],lib);
    preview.home_target_offset=x-crate::original_dojo::home_bag_spawn_x();
    *v=Visibility::Visible;
   }
  }else if let Some(g)=geometry.as_ref(){
   *t=Transform::from_xyz(0.,-210.,0.);
   crate::rendering::render_home_bag(&mut meshes,h,g);*v=Visibility::Visible;
  }else{*v=Visibility::Hidden;}
 }
}
'''
def dojo(s):
 s=rep(s,"struct HomePlayerLayer;","pub(crate) struct HomePlayerLayer;\n#[derive(Component)]pub(crate) struct HomeTargetLayer;")
 s=rep(s,"ImageNode::new(preview.bag_image.clone()),node(rect),FocusPolicy::Pass,","HomeTargetLayer,ImageNode::new(preview.bag_image.clone()),node(rect),FocusPolicy::Pass,")
 s=rep(s,"mut layers:Query<(&HomeLayer,&mut Node,Option<&HomePlayerLayer>),Without<DojoCanvas>>",
   "mut layers:Query<(&HomeLayer,&mut Node,Option<&HomePlayerLayer>,Option<&HomeTargetLayer>,Option<&mut Visibility>),Without<DojoCanvas>>")
 s=rep(s,"for (layer,mut n,actor) in &mut layers{",
   "for (layer,mut n,actor,target,visibility) in &mut layers{\n if target.is_some(){if let Some(mut v)=visibility{*v=if preview.home_target_visible{Visibility::Inherited}else{Visibility::Hidden};}}")
 s=rep(s,"preview.home_player_offset)}else{layer.rect};",
   "preview.home_player_offset)}else if target.is_some(){crate::original_training_tick::home_actor_rect(layer.rect,data().world[0],preview.home_target_offset)}else{layer.rect};")
 # Background, player and target layers and leaves share the camera pair.
 old="preview.home_follow.as_ref().map(HomeFollow::camera_x)"
 new=old+",preview.home_pair_camera"
 if s.count(old)!=3:raise RuntimeError("Expected three shared camera call sites")
 s=s.replace(old,new)
 s=rep(s,"home_frame_live(w,h,d,None,None)","home_frame_live(w,h,d,None,None,None)")
 s=rep(s,"nodes:Option<[Vec2;2]>,camera_x:Option<f32>)->(f32,f32)",
   "nodes:Option<[Vec2;2]>,camera_x:Option<f32>,pair:Option<crate::original_training_tick::CameraPair>)->(f32,f32)")
 s=rep(s,"home_frame_live(w,h,d,nodes,camera_x)","home_frame_live(w,h,d,nodes,camera_x,pair)")
 s=rep(s,"nodes:Option<[Vec2;2]>,follow_x:Option<f32>)->Option<(native_camera::Projection,native_camera::Frame)>",
   "nodes:Option<[Vec2;2]>,follow_x:Option<f32>,pair:Option<crate::original_training_tick::CameraPair>)->Option<(native_camera::Projection,native_camera::Frame)>")
 s=rep(s,"camera_x,binding_x:[binding_x,d.viewer.enemy_x],pair_distance:(d.player_x-d.viewer.enemy_x).abs(),",
   """camera_x,binding_x:pair.map_or([binding_x,d.viewer.enemy_x],|v|v.binding.map(|x|d.player_x+x)),
 pair_distance:pair.map_or((binding_x-d.viewer.enemy_x).abs(),|v|v.distance),""")
 # Move the source toggle outside the moving world canvas.
 s=rep(s,'let training=c.spawn((Button,OriginalIcon,Act::Practice("Training"),node([(x-size/2.)/w,(y-size/2.)/h,size/w,size/h]),ImageNode::new(server.load("original_ui/MenuButtons.btn_punching_bag.png")))).id();attach(c,canvas,training);',
  '''let training=c.spawn((Button,OriginalIcon,Act::Practice("Training"),TrainingToggle,node([0.;4]),GlobalZIndex(24))).id();
  attach(c,root,training);
  let icon=c.spawn((TrainingToggleIcon,ImageNode::new(server.load(toggle_data().disciple.clone())),node([0.;4]),FocusPolicy::Pass)).id();attach(c,training,icon);''')
 s+=r'''
#[derive(Component)]pub(crate) struct TrainingToggle;
#[derive(Component)]pub(crate) struct TrainingToggleIcon;
#[derive(Deserialize)]struct ToggleRect{
 anchor_min:[f32;2],anchor_max:[f32;2],anchored_position:[f32;2],size_delta:[f32;2],pivot:[f32;2],
}
#[derive(Deserialize)]struct ToggleData{
 toggle:Vec<ToggleRect>,image:Vec<ToggleRect>,disciple:String,bag:String,
}
fn toggle_data()->&'static ToggleData{
 static D:OnceLock<ToggleData>=OnceLock::new();
 D.get_or_init(||serde_json::from_str(include_str!("../assets/data/original_training_toggle.json")).expect("original TgglDisciple"))
}
fn toggle_rect(chain:&[ToggleRect],size:[f32;2])->[f32;4]{
 let mut r=[0.,0.,size[0],size[1]];
 for n in chain{
  let [x,y,w,h]=r;let a=n.anchor_min;let b=n.anchor_max;let p=n.anchored_position;let v=n.pivot;
  let nw=w*(b[0]-a[0])+n.size_delta[0];let nh=h*(b[1]-a[1])+n.size_delta[1];
  r=[x+w*(a[0]+(b[0]-a[0])*v[0])+p[0]-nw*v[0],y+h*(1.-a[1]-(b[1]-a[1])*v[1])-p[1]-nh*(1.-v[1]),nw,nh];
 }
 r
}
pub(crate) fn update_training_toggle(
 s:Res<crate::campaign::Session>,f:Res<crate::core::Fight>,server:Res<AssetServer>,v:Res<crate::original_scroll::Viewport>,
 mut q:Query<(&mut Node,&mut Visibility), (With<TrainingToggle>,Without<TrainingToggleIcon>)>,
 mut icons:Query<(&mut Node,&mut ImageNode),(With<TrainingToggleIcon>,Without<TrainingToggle>)>){
 let unit=360./1536.;let size=(v.size/v.scale/unit).to_array();
 let d=toggle_data();let r=toggle_rect(&d.toggle,size);let i=toggle_rect(&d.image,size);
 let shown=s.screen==crate::campaign::Screen::Home&&f.home_player_active&&!s.menu_open;
 for (mut n,mut vis) in &mut q{
  n.left=Val::Px(r[0]*unit);n.top=Val::Px(r[1]*unit);n.width=Val::Px(r[2]*unit);n.height=Val::Px(r[3]*unit);
  *vis=if shown{Visibility::Inherited}else{Visibility::Hidden};
 }
 for (mut n,mut art) in &mut icons{
  n.left=Val::Px((i[0]-r[0])*unit);n.top=Val::Px((i[1]-r[1])*unit);
  n.width=Val::Px(i[2]*unit);n.height=Val::Px(i[3]*unit);
  let sprite=crate::original_training_tick::disciple_button_sprite(f.home_target==crate::original_training_tick::HomeTarget::Rival);
  let path=if sprite=="MenuButtons.btn_disciple"{&d.disciple}else{&d.bag};
  let handle=server.load(path.clone());if art.image!=handle{art.image=handle;}
 }
}

#[derive(Component)]pub(crate) struct HomeProjectileSprite(Entity);

// The player image spans 512 world units, with the live mesh shifted down
// 210 units in its render target. Child coordinates share its camera fit.
fn home_projectile_rect(point:Vec2,size:Vec2,actor_x:f32)->[f32;4]{
 let target_size=512.;
 let center=target_size*0.5;
 [(center+point.x-actor_x-size.x*0.5)/target_size,(center+210.-point.y-size.y*0.5)/target_size,
  size.x/target_size,size.y/target_size]
}

fn home_projectile_draw(shot:&crate::special::Shot,alpha:f32)->Option<crate::vfx::HomeProjectileArt>{
 if !shot.home_training_projectile||shot.delay!=0||shot.ttl==0{return None;}
 let point=crate::vfx::projectile_position(shot,alpha);
 if shot.magic{
  crate::vfx::home_magic_flight(shot,point,alpha)
 }else{
  let (file,size)=crate::vfx::ranged_sprite(&shot.ranged_id)?;
  Some(crate::vfx::HomeProjectileArt{file,atlas:None,size,point,flip_x:shot.facing<0.,flip_y:false})
 }
}

fn projectile_visibility(images:&Assets<Image>,handle:&Handle<Image>)->Visibility{
 if images.get(handle).is_some(){Visibility::Inherited}else{Visibility::Hidden}
}

pub(crate) fn render_home_projectiles(
 mut commands:Commands,s:Res<crate::campaign::Session>,f:Res<crate::core::Fight>,
 preview:Res<Preview>,server:Res<AssetServer>,images:Res<Assets<Image>>,fixed:Res<Time<Fixed>>,
 actors:Query<Entity,With<HomePlayerLayer>>,
 mut sprites:Query<(Entity,&HomeProjectileSprite,&mut Node,&mut ImageNode,&mut Visibility)>,
){
 let actor=if s.screen==crate::campaign::Screen::Home&&f.home_player_active&&f.ready&&
  f.home_target==crate::original_training_tick::HomeTarget::Bag&&f.home_bag.is_some(){
  actors.single().ok()
 }else{None};
 let alpha=fixed.overstep_fraction().clamp(0.,1.);
 let actor_x=home_spawn_x()+preview.home_player_offset;
 let mut draws=f.shots.iter().filter_map(|shot|home_projectile_draw(shot,alpha))
  .chain(f.vfx.home_magic_impacts(f.physics_ticks,alpha));
 for (entity,sprite,mut bounds,mut image,mut visibility) in &mut sprites{
  if Some(sprite.0)==actor{
   if let Some(draw)=draws.next(){
    set_rect(&mut bounds,home_projectile_rect(draw.point,draw.size,actor_x));
    let handle=server.load(draw.file);
    *visibility=projectile_visibility(&images,&handle);
    if image.image!=handle{image.image=handle;}
    image.rect=draw.atlas;image.flip_x=draw.flip_x;image.flip_y=draw.flip_y;
    continue;
   }
  }
  commands.entity(entity).despawn();
 }
 if let Some(actor)=actor{
  for draw in draws{
   let rect=home_projectile_rect(draw.point,draw.size,actor_x);
   let mut image=ImageNode::new(server.load(draw.file));
   image.rect=draw.atlas;image.flip_x=draw.flip_x;image.flip_y=draw.flip_y;
   let visibility=projectile_visibility(&images,&image.image);
   let child=commands.spawn((HomeProjectileSprite(actor),node(rect),image,visibility,FocusPolicy::Pass)).id();
   attach(&mut commands,actor,child);
  }
 }
}

#[cfg(test)]mod home_projectile_render_tests{
 use super::*;
 #[test]fn projectile_rect_shares_the_player_origin_and_can_leave_its_texture(){
  let rect=home_projectile_rect(Vec2::new(100.,210.),Vec2::new(40.,20.),100.);
  assert_eq!(rect,[236./512.,246./512.,40./512.,20./512.]);
  let shifted=home_projectile_rect(Vec2::new(620.,210.),Vec2::new(40.,20.),100.);
  assert!(shifted[0]>1.);
  assert_eq!(shifted[1..],rect[1..]);
 }
}
'''
 return s

def animation(s):
 s=rep(s,"Double, Super }","Double, Super, Sweep, SourceLowKick, TitanLowKick, SuckerKick, DoubleSweep, DoubleJumpKick, TwoFootJumpKick, ElbowStrike, BackFlipKick, FrontFlip, BackFlip, ItuSpinCooldown, ItuSpinFollow, DoubleStepForward, BackHandflip, DashBackwards }")
 s=rep(s,"Self::Spin|Self::Double|Self::Super)}","Self::Spin|Self::Double|Self::Super|Self::ItuSpinFollow)}")
 s=rep(s,"Self::HighKick|Self::JumpKick)}","Self::HighKick|Self::JumpKick|Self::Sweep|Self::SourceLowKick|Self::TitanLowKick|Self::SuckerKick|Self::DoubleSweep|Self::DoubleJumpKick|Self::TwoFootJumpKick|Self::ElbowStrike|Self::BackFlipKick|Self::HighKneeUp|Self::BackKick|Self::ReverseJumpKick|Self::ShortJumpKick|Self::AxeKick|Self::DodgeReverseKick|Self::DodgeKick)}")
 s=rep(s,"use Move::*;match (self,w.armed()) {","use Move::*;match (self,w.armed()) {\n            (Sweep,_)=>\"sweep\",(SourceLowKick,_)=>\"low_kick\",(TitanLowKick,_)=>\"titan_low_kick\",(SuckerKick,_)=>\"sucker_kick\",(DoubleSweep,_)=>\"double_sweep\",(DoubleJumpKick,_)=>\"double_jump_kick\",(TwoFootJumpKick,_)=>\"two_foot_jump_kick\",(ElbowStrike,_)=>\"elbow_strike\",(BackFlipKick,_)=>\"back_flip_kick\",(FrontFlip,_)=>\"front_flip\",(BackFlip,_)=>\"back_flip\",(ItuSpinCooldown,_)=>\"laido_katana_spinning_slash_1\",(ItuSpinFollow,_)=>\"laido_katana_spinning_slash_2\",(DoubleStepForward,_)=>\"double_step_forward\",(BackHandflip,_)=>\"back_handflip\",(DashBackwards,_)=>\"dash_backwards\",")
 return s+r'''
impl Move{
 pub(crate) fn horizontal_dash_name(self)->Option<&'static str>{
  match self{
   Self::DoubleStepForward=>Some("DoubleStepForward"),Self::BackHandflip=>Some("BackHandflip"),
   Self::DashBackwards=>Some("DashBackwards"),_=>None,
  }
 }
 pub(crate) const SOURCE_ORDINARY_KICKS:[Self;7]=[Self::HighKneeUp,Self::BackKick,Self::ReverseJumpKick,Self::ShortJumpKick,Self::AxeKick,Self::DodgeReverseKick,Self::DodgeKick];
 pub(crate) fn ordinary_kick_name(self)->Option<&'static str>{
  match self{
   Self::HighKneeUp=>Some("HighKneeUp"),
   Self::BackKick=>Some("BackKick"),
   Self::ReverseJumpKick=>Some("ReverseJumpKick"),
   Self::ShortJumpKick=>Some("ShortJumpKick"),
   Self::AxeKick=>Some("AxeKick"),
   Self::DodgeReverseKick=>Some("DodgeReverseKick"),
   Self::DodgeKick=>Some("DodgeKick"),
   _=>None,
  }
 }
 pub(crate) const DISCIPLE_ATTACKS:[Self;5]=[Self::DoubleSweep,Self::DoubleJumpKick,Self::TwoFootJumpKick,Self::ElbowStrike,Self::BackFlipKick];
 pub(crate) fn disciple_name(self)->Option<&'static str>{
  match self{
   Self::DoubleSweep=>Some("DoubleSweep"),Self::DoubleJumpKick=>Some("DoubleJumpKick"),
   Self::TwoFootJumpKick=>Some("TwoFootJumpKick"),Self::ElbowStrike=>Some("ElbowStrike"),
   Self::BackFlipKick=>Some("BackFlipKick"),_=>None,
  }
 }
}
'''
def ai(s):
 s=rep(s,"key:Option<(Weapon,String,String,String)>","key:Option<(Weapon,String,String,String,Vec<String>,bool)>")
 s=rep(s,"k.3==a.helm_id){return;}","k.3==a.helm_id&&k.4==a.training_move_perks&&k.5==a.training_immortal){return;}")
 s=rep(s,"a.helm_id.clone()));self.attacks.clear();","a.helm_id.clone(),a.training_move_perks.clone(),a.training_immortal));self.attacks.clear();")
 s=rep(s,"  for action in ATTACKS{",r'''  for action in ATTACKS.into_iter().chain(Move::DISCIPLE_ATTACKS){
   if let Some(name)=action.disciple_name(){
    if !disciple_candidate(a,name){continue;}
   }''')
 s=rep(s,"  let (begin,mid,root)=state.own.timing(*m);",r'''  if let Some(name)=m.disciple_name(){
   // Original Tactics distance selector: own Pivot to enemy NPivot.
   let Some((lo,hi))=crate::original_training_descriptors::disciple_attack_range(name)else{continue;};
   let distance=(a.x-conditions.ep[18].x).abs();
   if !distance.is_finite()||distance<lo||distance>hi||!disciple_candidate(a,name){continue;}
  }
  let (begin,mid,root)=state.own.timing(*m);''')
 # The verified scalar overlay runs before this training overlay. Preserve
 # its explicit-zero semantics while resolving authored disciple names.
 # The legacy source remains supported when the native fingerprint fails.
 scalar_anchor='let explicit=equipment::motion(a,m).and_then(|m|p.child("AnimationWeights").and_then(|x|x.named("Animation","Name",&m.name)));'
 legacy_anchor='let explicit=equipment::motion(a,m).map(|m|weight(p,&m.name,c,"")).unwrap_or(0.);'
 if s.count(scalar_anchor)==1 and s.count(legacy_anchor)==0:
  s=rep(s,scalar_anchor,'let explicit=if let Some(name)=m.disciple_name(){p.child("AnimationWeights").and_then(|x|x.named("Animation","Name",name))}else{equipment::motion(a,m).and_then(|m|p.child("AnimationWeights").and_then(|x|x.named("Animation","Name",&m.name)))};')
 elif s.count(legacy_anchor)==1 and s.count(scalar_anchor)==0:
  s=rep(s,legacy_anchor,'let explicit=m.disciple_name().map(|name|weight(p,name,c,"")).or_else(||equipment::motion(a,m).map(|m|weight(p,&m.name,c,""))).unwrap_or(0.);')
 else:
  raise RuntimeError("Expected exactly one verified AI weight overlay variant")
 return s+r'''
// Only the specific training opponent receives these authored move perks.
// Current port's AI scores and collision prediction remain approximations.
fn disciple_candidate(a:&Actor,name:&str)->bool{
 a.training_immortal&&crate::original_training_descriptors::disciple_move_enabled(&a.training_move_perks,name)&&
 crate::original_training_descriptors::owned_source_move_priority(&a.training_move_perks,name).is_some()&&
 (name=="ElbowStrike"||a.armor_id!="BODY_GATEKEEPER")
}
#[cfg(test)]
mod disciple_attack_cache_tests{
 use super::*;
 use crate::assets::ClipDb;
 use bevy::prelude::Handle;
 #[test]fn disciple_only_cache_contains_five_real_source_attacks(){
  let db:ClipDb=serde_json::from_str(include_str!("../assets/fight/clips.json")).unwrap();
  let lib=Library{db,pages:vec![],bg:Handle::default(),front:Handle::default()};
  let mut a=Actor::new(0.,1.,Weapon::Fists);
  crate::equipment::equip(&mut a,"Fists".into(),"ARMOR_SENSEI_KENDO".into(),"HEAD_KENJI".into(),"NoRanged".into());
  let mut cache=Cache::default();
  cache.refresh(&a,&lib);
  assert!(Move::DISCIPLE_ATTACKS.iter().all(|m|cache.samples(*m).is_empty()));
  a.training_immortal=true;
  a.training_move_perks=crate::original_training_descriptors::disciple_template().unwrap().perks;
  cache.refresh(&a,&lib);
  for m in Move::DISCIPLE_ATTACKS{
   let name=m.disciple_name().unwrap();
   a.anim.set(m);
   assert_eq!(physics::source_move(&a),Some(name));
   assert!(!physics::attacks(&a).is_empty());
   assert!(!cache.samples(m).is_empty(),"{name}");
  }
  a.training_move_perks.clear();
  cache.refresh(&a,&lib);
  assert!(Move::DISCIPLE_ATTACKS.iter().all(|m|cache.samples(*m).is_empty()));
 }
}
'''
def combat(s):
 start=s.index("pub(crate) fn training_bag_contacts(")
 end=s.index("\n}\n",start)+2
 s=s[:start]+r'''pub(crate) fn training_bag_contacts(
 a:&mut Actor,bag:&mut crate::original_training_bag::Bag,windows:&[Window],
 before:&Snapshot,after:&Snapshot,
)->bool{
 let model=bag.skeleton();
 let mut connected=false;
 for w in windows{
  if a.anim.hit_mask&(1u64<<w.index)!=0{continue;}
  let Some(targets)=bag.targets.as_ref()else{break;};
  let impulse=crate::original_edge_contact::impulse(w.attack.impulse,a.facing,Vec3::ONE).to_array();
  let hit=match training_named_contact(a,w,after,model,&bag.body,targets){
   Ok(Some(hit))=>bag.apply_resolved_contact(hit,impulse,&[]).is_ok(),
   _=>sweep_training_bag(bag,w,before,after,impulse),
  };
  if hit{
   a.anim.hit_mask|=1u64<<w.index;
   a.anim.connected=true;
   connected=true;
  }
 }
 connected
}

fn sweep_training_bag(bag:&mut crate::original_training_bag::Bag,w:&Window,before:&Snapshot,
 after:&Snapshot,impulse:[f32;3])->bool{
 use crate::original_training_contact as tr;
 let probe=w.attack.edges.iter().find_map(|name|after.edges.get(name.as_str()).map(|(e,_)|
  tr::Segment{a:e.a.to_array(),b:e.b.to_array(),radius:e.radius})
 ).or_else(||after.surface.first().map(|tri|
  tr::Segment{a:tri[0].to_array(),b:tri[1].to_array(),radius:0.}));
 let Some(probe)=probe else{return false;};
 let shape=Segment{a:Vec2::ZERO,b:Vec2::ZERO,radius:0.};
 let mut target=Snapshot{x:bag.live_pivot()[0],targets:vec![Target{shape,head:false,legs:false}],
  native_targets:None,edges:BTreeMap::new(),surface:vec![]};
 matches!(bag.contact_special(&[probe],impulse,&[],|_,body|{
  let a=Vec2::from_array(body.a);let b=Vec2::from_array(body.b);
  target.targets[0].shape=Segment{a,b,radius:body.radius};
  let Some(hit)=contact(w,before,after,&target,&target)else{return tr::PairResult::Miss;};
  let edge=b-a;
  let second=if edge.length_squared()>0.{
   a+edge*((hit.contact.point-a).dot(edge)/edge.length_squared()).clamp(0.,1.)
  }else{a};
  tr::PairResult::Hit{first:hit.contact.point.to_array(),second:second.to_array()}
 }),Ok(Some(_)))
}''' + s[end:]
 return s+r'''
#[cfg(test)]
mod disciple_live_contact_tests{
 use super::*;
 use crate::{assets::ClipDb,inventory::Weapon};

 #[test]fn unverified_bag_hit_uses_the_swept_window_once(){
  let mut bag=crate::original_training_bag::Bag::new_live(100.,[-900.,900.],0.4,0.2,2).unwrap();
  let links=crate::original_training_physics::source_links(bag.skeleton()).unwrap();
  let victim=bag.targets.as_ref().unwrap().iter().find(|t|{
   let [i,j]=links[t.link_index].endpoints;
   !bag.nodes[i].flag_a5&&!bag.nodes[j].flag_a5
  }).unwrap();
  let [i,j]=links[victim.link_index].endpoints;
  let before=bag.body.current.clone();
  let y=(before[i][1]+before[j][1])*0.5;
  let left=before.iter().map(|p|p[0]).fold(f32::INFINITY,f32::min)-20.;
  let right=before.iter().map(|p|p[0]).fold(f32::NEG_INFINITY,f32::max)+20.;
  let attack=physics::named_attack("FireballStart","455").unwrap();
  let edge=attack.edges[0].as_str();
  let snapshot=|x,y|{
   let point=Vec2::new(x,y);
   Snapshot{x,targets:vec![],native_targets:None,
    edges:BTreeMap::from([(edge,(Segment{a:point,b:point,radius:2.},false))]),surface:vec![]}
  };
  let window=Window{index:0,lo:0.,hi:1.,attack,weapon:false};
  let mut a=Actor::new(left,1.,Weapon::Fists);
  assert!(!training_bag_contacts(&mut a,&mut bag,&[window],&snapshot(left,2000.),&snapshot(right,2000.)));
  assert_eq!(bag.body.current,before);
  assert!(training_bag_contacts(&mut a,&mut bag,&[window],&snapshot(left,y),&snapshot(right,y)));
  assert_ne!(bag.body.current,before);
  assert!(a.anim.connected);
  assert!(!training_bag_contacts(&mut a,&mut bag,&[window],&snapshot(left,y),&snapshot(right,y)));
 }
 fn library()->Library{
  let mut db:ClipDb=serde_json::from_str(include_str!("../assets/fight/clips.json")).unwrap();
  crate::equipment::add_clips(&mut db);crate::ragdoll::add_clips(&mut db);
  Library{db,pages:vec![],bg:Handle::default(),front:Handle::default()}
 }
 fn trainee(sign:f32)->Actor{
  let mut a=Actor::new(0.,sign,Weapon::Fists);
  crate::equipment::equip(&mut a,"Fists".into(),"ARMOR_SENSEI_KENDO".into(),"HEAD_KENJI".into(),"NoRanged".into());
  a.training_immortal=true;
  a.training_move_perks=crate::original_training_descriptors::disciple_template().unwrap().perks;
  a
 }
 #[test]
 fn authored_intervals_match_live_collision_catalog(){
  for m in Move::DISCIPLE_ATTACKS{
   let mut a=trainee(1.);a.anim.set(m);
   let name=m.disciple_name().unwrap();
   let source=crate::original_training_descriptors::disciple_attacks(name).unwrap();
   let rules=physics::attacks(&a);
   assert_eq!(source.len(),rules.len(),"{name}");
   for (original,actual) in source.iter().zip(rules){
    assert_eq!(actual.attack_id,original.id);
    assert_eq!((actual.start+1,actual.end+1),(original.first as usize,original.last as usize));
    assert!((actual.damage-original.damage*100.).abs()<0.0001);
    assert_eq!(actual.impulse,original.impulse);
    assert_eq!(actual.reaction,original.hit);
    assert_eq!(actual.edges.iter().map(String::as_str).collect::<Vec<_>>(),original.edges);
    assert!(crate::original_edge_contact::verified_attack(name,a.clip(),&actual.attack_id,&actual.edges,actual.impulse),"{name} {}",actual.attack_id);
   }
  }
 }
 #[test]
 fn live_native_clock_dispatches_every_disciple_attack_interval(){
  let lib=library();
  for m in Move::DISCIPLE_ATTACKS{
   let mut a=trainee(1.);
   for _ in 0..2{physics::advance(&mut a,true,&lib);physics::capture(&mut a,&lib);}
   a.anim.set(m);
   let w=crate::combat_timing::window(&a,&lib).expect("source timing");a.anim.begin_source(w);
   let count=physics::attacks(&a).len();
   let mut seen=0u64;let mut previous=None;
   for _ in 0..300{
    let Some(c)=a.anim.clock.as_mut()else{break};
    if c.done(){break}
    c.advance(true);a.anim.tick=c.tick();
    physics::prepare_event_step(&mut a,&lib);
    let i=physics::native_event_index(&a).expect("source event index");
    if let Some(old)=previous{assert!(i>=old,"{} event cursor",a.clip());}
    previous=Some(i);
    for w in windows(&a,true){
     assert!(crate::original_event_dispatch::imported_active(i,w.attack.start,w.attack.end));
     seen|=1u64<<w.index;
    }
    physics::advance(&mut a,true,&lib);physics::capture(&mut a,&lib);
    if physics::native_regular_finished(&a){break}
   }
   assert_eq!(seen,(1u64<<count)-1,"{} skipped source interval",a.clip());
  }
 }
 #[test]
 fn real_attack_edges_hit_and_each_interval_registers_only_once(){
  let lib=library();
  for m in Move::DISCIPLE_ATTACKS{
   for sign in [1.,-1.]{
    let mut a=trainee(sign);a.anim.set(m);
    let rules=physics::attacks(&a);let count=rules.len();
    let mut connected=0u64;
    // Search authored attack frames against an actual standing fighter,
    // not synthetic target capsules. Each interval must produce a hit
    // somewhere in the tested distance envelope in either facing.
    for (index,rule) in rules.iter().enumerate(){
     'frames:for frame in rule.start..=rule.end{
      a.anim.tick=(frame*2+1) as u32;
      let active=windows(&a,false);
      let active:Vec<_>=active.into_iter().filter(|w|w.index==index).collect();
      if active.is_empty(){continue}
      let p=snapshot(&a,&lib,&active);
      for distance in (0..=500).step_by(10){
       let mut b=Actor::new(sign*distance as f32,-sign,Weapon::Fists);
       b.training_immortal=true;
       let q=snapshot(&b,&lib,&[]);
       let hits=detect(&a,&b,&active,&p,&p,&p,&q,&q,&q,false);
       if let Some(hit)=hits.iter().find(|h|h.interval==index){
        assert_eq!(hit.impulse,rule.impulse);
        assert_eq!(hit.reaction,rule.reaction.as_str());
        assert!(!hit.weapon,"unarmed source attack misclassified");
        register(&mut a,hit);
        assert!(windows(&a,false).iter().all(|w|w.index!=index));
        connected|=1u64<<index;
        break 'frames;
       }
      }
     }
    }
    assert_eq!(connected,(1u64<<count)-1,"{} facing {sign} missing contact",a.clip());
    assert_eq!(a.anim.hit_mask,connected);
   }
  }
 }
}
'''
def assets(s):
 return s+r'''
#[cfg(test)]
mod original_disciple_runtime_clip_tests{
 use super::*;
 #[test]fn itu_original_fighter_frames_retain_every_authored_node(){
  let report:serde_json::Value=serde_json::from_str(include_str!("../assets/data/itu_original_clips.json")).unwrap();
  let clips=report["clips"].as_object().unwrap();
  let db:ClipDb=serde_json::from_str(include_str!("../assets/fight/clips.json")).unwrap();
  let mut base_count=0;
  for (name,row) in clips{
   let n=row["nodes"].as_u64().unwrap() as usize;
   let count=row["frames"].as_u64().unwrap() as usize;
   if n<67{continue;}
   if n==75{base_count+=1;}
   assert_eq!(crate::original_absolute_pose::frame_count(name),Some(count),"{name}");
   let clip=&db.clips[name];
   assert_eq!(clip.frames.len(),count);
   for (i,f) in clip.frames.iter().enumerate(){
    let (_,raw)=crate::original_absolute_pose::raw_frame(name,i).unwrap();
    assert_eq!(raw.len(),n,"{name} frame {i}");
    assert_eq!(f.points.len(),n);
    for (p,r) in f.points.iter().zip(&raw){
     assert!((p[0]-(r.x-raw[18].x)).abs()<0.001);
     assert!((p[1]+r.y).abs()<0.001);
    }
   }
  }
  assert!(base_count>=10,"missing baseline Itu frames");
 }

 #[test]fn source_attack_and_flip_clips_are_present_in_runtime_catalogue(){
  let db:ClipDb=serde_json::from_str(include_str!("../assets/fight/clips.json")).unwrap();
  for key in ["double_sweep","double_jump_kick","two_foot_jump_kick","elbow_strike","back_flip_kick","front_flip","back_flip"]{
   let clip=&db.clips[key];
   assert_eq!(clip.fps,30.);
   assert_eq!(Some(clip.frames.len()),crate::original_absolute_pose::frame_count(key));
   for (i,f) in clip.frames.iter().enumerate(){
    let (_,raw)=crate::original_absolute_pose::raw_frame(key,i).unwrap();
    assert_eq!(f.points.len(),raw.len());
    for (p,r) in f.points.iter().zip(&raw){
     assert!((p[0]-(r.x-raw[18].x)).abs()<0.001);
     // Native loader flips Y; the legacy runtime point table retains
     // the authored sign. Both must refer to the same original node.
     assert!((p[1]+r.y).abs()<0.001);
    }
   }
  }
 }
}
'''
def lib(s):
 return rep(s,"        .run();","""        .add_systems(Update, original_dojo::update_training_toggle.after(menu_preview::render_home_bag))
        .add_systems(Update, original_dojo::render_home_projectiles.after(menu_preview::render).before(original_dojo::fit))
        .add_systems(bevy::prelude::Startup, crate::physics::init_dash_file_settings)
        .add_systems(Update, crate::physics::reload_dash_file_settings)
        .run();""")
def vfx(s):
 s=rep(s,''' let [x,y,r,b]=*s.frames.get(i)?;let rect=Rect::new(x,y,r,b);let wh=rect.size();if wh.min_element()<=0.{return None}
 let scale=size/Vec2::from_array(s.canvas).max_element().max(1.);let offset=Vec2::from_array(s.offsets.get(i).copied().unwrap_or([0.,0.]))*scale;let at=at+Vec2::new(offset.x*(if facing<0.{-1.}else{1.}),offset.y);
 let sprite=Sprite{image:server.load(s.file.clone()),rect:Some(rect),custom_size:Some(wh*scale),''',
 ''' let (rect,wh,at)=frame_layout(s,i,at,size,facing)?;
 let sprite=Sprite{image:server.load(s.file.clone()),rect:Some(rect),custom_size:Some(wh),''')
 s=rep(s,"fn draw_shots(out:",r'''fn frame_layout(s:&Seq,i:usize,at:Vec2,size:f32,facing:f32)->Option<(Rect,Vec2,Vec2)>{
 let [x,y,r,b]=*s.frames.get(i)?;let rect=Rect::new(x,y,r,b);let wh=rect.size();if wh.min_element()<=0.{return None}
 let scale=size/Vec2::from_array(s.canvas).max_element().max(1.);
 let offset=Vec2::from_array(s.offsets.get(i).copied().unwrap_or([0.,0.]))*scale;
 let at=at+Vec2::new(offset.x*(if facing<0.{-1.}else{1.}),offset.y);
 Some((rect,wh*scale,at))
}

pub(crate) struct HomeProjectileArt{
 pub file:&'static str,pub atlas:Option<Rect>,pub size:Vec2,pub point:Vec2,pub flip_x:bool,pub flip_y:bool,
}
fn home_magic_frame(key:&str,profile:Option<&MagicVisualProfile>,ticks:f32,repeat:bool,point:Vec2,size:f32,facing:f32)->Option<HomeProjectileArt>{
 let seq=db().sequences.get(key)?;
 let (elapsed,repeat,sx,sy)=profile.map_or((ticks,repeat,1.,1.),|p|
  (ticks*p.clock_rate,repeat&&p.looped,p.scale[0],p.scale[1]));
 if sx==0.||sy==0.{return None;}
 let sample=crate::vfx_clock::sample(seq.frames.len(),elapsed,repeat)?;
 let direction=if sx<0.{-facing}else{facing};
 let (atlas,mut size,mut at)=frame_layout(seq,sample.current,point,size*sx.abs(),direction)?;
 size.y*=sy.abs()/sx.abs();
 if sy<0.{at.y=2.*point.y-at.y;}
 Some(HomeProjectileArt{file:seq.file.as_str(),atlas:Some(atlas),size,point:at,flip_x:direction<0.,flip_y:sy<0.})
}
pub(crate) fn home_magic_flight(shot:&crate::special::Shot,point:Vec2,alpha:f32)->Option<HomeProjectileArt>{
 let subtype=&shot.subtype;
 let size=shot_size(shot);
 let ticks=(shot.age as f32+alpha)*2.;
 for stage in ["loop","start","end"]{
  if let Some(key)=phase(subtype,stage){
   let profile=magic_visual_profile(subtype,stage,key);
   if let Some(frame)=home_magic_frame(key,profile,ticks,stage=="loop",point,size,shot.facing){
    return Some(frame);
   }
  }
 }
 let file=crate::special::fx().get(subtype)?.as_str();
 Some(HomeProjectileArt{file,atlas:None,size:Vec2::splat(size),point,flip_x:shot.facing<0.,flip_y:false})
}
impl State{
 pub(crate) fn home_magic_impacts(&self,now:u64,alpha:f32)->impl Iterator<Item=HomeProjectileArt>+'_{
  self.bursts.iter().filter_map(move |b|{
   let elapsed=now.saturating_sub(b.born) as f32+alpha*2.;
   if elapsed>=b.ttl as f32{return None;}
   home_magic_frame(b.key,b.profile,elapsed,false,b.at,b.size,b.facing)
  })
 }
}
#[cfg(test)]mod home_fireball_art_tests{
 use super::*;
 #[test]fn fireball_atlases_advance_and_impact_expires(){
  let at=Vec2::new(30.,124.);
  let key=phase("FireBall","loop").unwrap();
  let first=home_magic_frame(key,None,0.,true,at,60.,1.).unwrap();
  let next=home_magic_frame(key,None,FRAME_TICKS as f32,true,at,60.,1.).unwrap();
  let energy=phase("EnergyBall","loop").unwrap();
  let other=home_magic_frame(energy,None,0.,true,at,60.,1.).unwrap();
  assert_ne!(first.file,other.file);
  assert_eq!(first.file,next.file);
  assert_ne!(first.atlas,next.atlas);
  let mut state=State::default();
  state.impact(100,at,false,false,Some("FireBall"),false,1.);
  assert_eq!(state.home_magic_impacts(100,0.).count(),1);
  assert_eq!(state.home_magic_impacts(1000,0.).count(),0);
 }
}
pub(crate) fn ranged_sprite(id:&str)->Option<(&'static str,Vec2)>{
 let model=crate::equipment::missile(id)?;
 let size=Vec2::from_array(model.size);
 Some((model.file.as_str(),size*(40./size.max_element().max(1.))))
}
pub(crate) fn projectile_position(shot:&crate::special::Shot,alpha:f32)->Vec2{
 Vec2::new(shot.previous_x+(shot.x-shot.previous_x)*alpha,shot.y.unwrap_or_else(||shot_y(&shot.style)))
}
fn draw_shots(out:''')
 s=rep(s,"let point=Vec2::new(p.previous_x+(p.x-p.previous_x)*alpha,p.y.unwrap_or_else(||shot_y(&p.style)));",
       "let point=projectile_position(p,alpha);")
 return rep(s,"else if let Some(m)=crate::equipment::missile(&p.ranged_id){let size=Vec2::from_array(m.size);plain(out,server,m.file.clone(),point,size*(40./size.max_element().max(1.)),p.facing,4.);}",
            "else if let Some((file,size))=ranged_sprite(&p.ranged_id){plain(out,server,file.to_owned(),point,size,p.facing,4.);}")
def enchant(s):
 s=rep(s,'(e.has("Animation",source.name())||(source==Source::Ranged&&e.has("Animation","RangedMissile")))','matches_attack_source(e,source)')
 s=rep(s,'!e.has("Animation",source.name())&&!(source==Source::Ranged&&e.has("Animation","RangedMissile"))','!matches_attack_source(e,source)')
 s=rep(s,"pub fn init_round(a:&mut Actor){a.status=Status::default();",
       """pub fn init_round(a:&mut Actor){init_round_with_perk_filter(a,|_|true);}
fn init_round_with_perk_filter(a:&mut Actor,allowed:impl Fn(&str)->bool){
 a.status=Status::default();
 a.enchants.retain(|effect|allowed(&effect.id));""")
 s=rep(s,"let guardian=active(a,Kind::Guardian).is_some();",
       "a.enchants.retain(|effect|allowed(&effect.id));let guardian=active(a,Kind::Guardian).is_some();")
 return s+r'''
fn matches_attack_source(effect:&Effect,source:Source)->bool{
 effect.has("Animation",source.name())||(source==Source::Ranged&&effect.has("Animation","RangedMissile"))
}

pub(crate) fn init_dojo_round(a:&mut Actor,disciple:bool){
 let allowed=|id:&str|!crate::original_training_descriptors::training_rule_disabled(disciple,"NoPerks",id);
 a.training_move_perks.retain(|id|allowed(id));
 init_round_with_perk_filter(a,allowed);
}

#[cfg(test)]mod dojo_enchantment_tests{
 use super::*;
 fn guaranteed_perk(id:&str)->Effect{
  compile(&Ref{id:id.into(),params:Attr::from([
   ("Chance".into(),"1".into()),("ChanceFactor".into(),"100".into()),("Aspect".into(),"1000".into())
  ])}).unwrap()
 }

 #[test]fn allowed_poison_requires_an_unblocked_hit_and_expires(){
  let mut fight=crate::core::Fight::default();
  let [a,b]=&mut fight.actors;
  a.hp=100.;b.hp=100.;a.training_immortal=true;b.training_immortal=true;
  a.enchants.push(guaranteed_perk("PERK_ITEM_SPECIAL_INTOXICATION_WEAPON"));
  init_dojo_round(a,true);init_dojo_round(b,true);
  hit(a,b,10.,Source::Weapon,true,false,&mut fight.rng);
  assert_eq!(b.status.poison,0);
  hit(a,b,10.,Source::Weapon,false,false,&mut fight.rng);
  let duration=b.status.poison;
  assert!(duration>0);
  for _ in 0..duration{tick(b);b.keep_training_alive();}
  assert_eq!(b.status.poison,0);
  assert!(b.hp>0.);
 }

 #[test]fn projectile_sources_are_exclusive_and_bombs_do_not_refresh(){
  let source=crate::special::projectile_enchant_source;
  assert_eq!(source(false,"projectile",""),Source::Ranged);
  assert_eq!(source(true,"mine","MinePlayerBot"),Source::Ranged);
  assert_eq!(source(true,"projectile","RifleShot"),Source::Ranged);
  assert_eq!(source(true,"projectile","FireBall"),Source::Magic);

  for (ranged,id) in [(true,"PERK_ITEM_SPECIAL_TIME_BOMB_RANGED"),(false,"PERK_ITEM_SPECIAL_TIME_BOMB_MAGIC")]{
   let mut fight=crate::core::Fight::default();
   let [a,b]=&mut fight.actors;
   a.hp=100.;b.hp=100.;a.training_immortal=true;b.training_immortal=true;
   a.enchants.push(guaranteed_perk(id));
   init_dojo_round(a,true);init_dojo_round(b,true);
   let matching=if ranged{Source::Ranged}else{Source::Magic};
   let other=if ranged{Source::Magic}else{Source::Ranged};
   assert!(matches_attack_source(&a.enchants[0],matching));
   assert!(!matches_attack_source(&a.enchants[0],other));
   hit(a,b,8.,other,false,false,&mut fight.rng);
   hit(a,b,8.,matching,true,false,&mut fight.rng);
   assert_eq!(b.status.bomb,0);
   hit(a,b,8.,matching,false,false,&mut fight.rng);
   assert_eq!(b.status.bomb,120);
   for _ in 0..30{tick(b);}
   hit(a,b,8.,matching,false,false,&mut fight.rng);
   assert_eq!(b.status.bomb,90);
  }
 }

 #[test]fn filtering_and_target_setup_clear_transient_enchantments(){
  let mut fight=crate::core::Fight::default();
  let a=&mut fight.actors[0];
  a.enchants.push(guaranteed_perk("PERK_ITEM_SPECIAL_INTOXICATION_WEAPON"));
  a.training_move_perks.extend(["EndStanceClear".into(),"Critical".into()]);
  a.status.poison=12;a.status.bomb=10;a.status.frenzy=20;
  init_dojo_round(a,false);
  assert_eq!((a.status.poison,a.status.bomb,a.status.frenzy),(0,0,0));
  assert_eq!(a.training_move_perks,["Critical"]);
  assert_eq!(a.enchants.len(),1);
  init_round_with_perk_filter(a,|id|id!="PERK_ITEM_SPECIAL_INTOXICATION_WEAPON");
  assert!(a.enchants.is_empty());
 }
}
'''
def damage(s):
 return s+r'''
/// Home uses the same authored stage context as Training fight 2, without
/// altering Session.stage or entering the ordinary fight result flow.
pub(crate) fn bind_home_disciple(actors:&mut [Actor;2],content:&Content){
 let Some(id)=crate::original_training_descriptors::training_stage_id(true)else{return;};
 if let Some(stage)=content.fights.iter().find(|s|s.id==id){bind_round(actors,stage);}
}
#[cfg(test)]
mod home_disciple_alignment_tests{
 use super::*;
 #[test]fn home_rival_context_uses_existing_source_stage_in_both_roles(){
  let content=Content::load();
  let mut f=crate::core::Fight::default();
  for a in &mut f.actors{a.damage_stats=Some(Stats::default());}
  bind_home_disciple(&mut f.actors,&content);
  let a=f.actors[0].damage_stats.as_ref().unwrap().alignment.expect("player binding");
  let b=f.actors[1].damage_stats.as_ref().unwrap().alignment.expect("opponent binding");
  assert_eq!(a.role(),crate::native_battle_context::Role::Player);
  assert_eq!(b.role(),crate::native_battle_context::Role::Opponent);
  assert!(crate::native_battle_context::delta(a,b,&[("WeaponDamage",40.,0.)],"BodyDefense",20.,10.).is_some());
  assert!(crate::native_battle_context::delta(b,a,&[("WeaponDamage",40.,0.)],"BodyDefense",20.,10.).is_some());
 }
}
'''
def equipment(s):
 s=rep(s,'Move::Spin=>"Spin",','Move::Spin=>"Spin",Move::Sweep=>"Sweep",Move::SourceLowKick=>"LowKick",Move::TitanLowKick=>"TitanLowKick",Move::SuckerKick=>"SuckerKick",Move::ItuSpinCooldown=>"ItuSpinCooldown",Move::ItuSpinFollow=>"ItuSpinFollow",')
 s=rep(s,"pub(crate) fn append_surface(&self,pose:&crate::transition::Pose,","pub(crate) fn append_surface(&self,pose:&[Vec3],")
 s=rep(s,"let key=model_keys(a)[2];let flex=a.motion.flex.weapon.as_ref().filter(|s|key.is_some_and(|k|s.matches_key(k)));w.append_flex(&frame,&mut vertices,flex,x,a.facing,1.);",'''if let Some(extended)=crate::physics::itu_contact_frame(a,lib,&p){
  weapon_model_for_frame(a,&extended).expect("equipped Itu geometry").append_flex(&extended,&mut vertices,None,x,a.facing,1.);
 }else{
  let key=model_keys(a)[2];let flex=a.motion.flex.weapon.as_ref().filter(|s|key.is_some_and(|k|s.matches_key(k)));w.append_flex(&frame,&mut vertices,flex,x,a.facing,1.);
 }''')
 return s+r'''

/// The shop preview already supplies all authored points, unlike the current
/// live fighter Pose ([Vec3;67]). Select the alternate geometry only there
/// when a full Itu frame is actually present. Keep the 67-node fallback.
pub(crate) fn weapon_model_for_frame(a:&Actor,f:&Frame)->Option<&'static Geometry>{
 if a.weapon.armed()&&a.weapon_id=="WPN_ITU_IPRAXHIM_MADE"&&f.points.len()==75{
  static EXTENDED:OnceLock<Geometry>=OnceLock::new();
  return Some(EXTENDED.get_or_init(||serde_json::from_str(include_str!("../assets/data/itu_extended_geometry.json")).expect("verified Itu extended geometry")));
 }
 weapon_model(a)
}
#[cfg(test)]mod itu_extended_geometry_tests{
 use super::*;
 #[test]fn preview_uses_authored_extra_anchors_and_keeps_generic_fallback(){
  let mut a=Actor::new(0.,1.,Weapon::Fists);
  a.weapon=Weapon::Other;a.weapon_id="WPN_ITU_IPRAXHIM_MADE".into();
  let mut db:ClipDb=serde_json::from_str(include_str!("../assets/fight/clips.json")).unwrap();
  add_clips(&mut db);
  let frame=&db.clips["laido_katana_basic_slash_1"].frames[10];
  assert_eq!(frame.points.len(),75);
  let g=weapon_model_for_frame(&a,frame).unwrap();
  assert_eq!(g.triangles.len(),1577);
  let extra=g.vertices.iter().flatten().filter(|(_,w)|*w!=0.).map(|(i,_)|*i).filter(|i|*i>=67).collect::<std::collections::BTreeSet<_>>();
  assert_eq!(extra,(67..71).collect());
  let mut mesh=vec![];g.append(frame,&mut mesh);
  assert_eq!(mesh.len(),1577*3);
  assert!(mesh.iter().flatten().all(|v|v.is_finite()));
  let mut generic=frame.clone();generic.points.truncate(67);
  assert!(std::ptr::eq(weapon_model_for_frame(&a,&generic).unwrap(),weapon_model(&a).unwrap()));
 }
}
/// Compare the fixed training gear against list.xml, not against a guessed
/// model key. Existing armor/head dispatch continues to select the mesh.
pub(crate) fn audit_disciple_visual_slots(a:&Actor){
 for (id,slot) in [(&a.armor_id,"Armor"),(&a.helm_id,"Helm")]{
  let source=crate::original_training_descriptors::disciple_source_item(id);
  let matches=source.is_some_and(|r|r.attr("Type")==Some(slot)&&
    item(id).is_some_and(|i|r.attr("Model")==Some(i.model.as_str())&&i.renderable)&&model(id).is_some());
  if !matches{bevy::log::warn!("Original disciple visual slot unresolved: {} {}",slot,id);}
 }
}
'''
def bag_runtime(s):
 return s+r'''
impl Bag{
 pub(crate) fn live_pivot(&self)->[f32;2]{
  self.skeleton().nodes.iter().position(|node|node.name=="NPivot")
   .and_then(|i|self.body.current.get(i)).filter(|p|p[0].is_finite()&&p[1].is_finite())
   .map_or([self.origin_x,0.],|p|[p[0],p[1]])
 }

 pub(crate) fn camera_center(&self)->[f32;2]{
  let mut lo=[f32::INFINITY;2];
  let mut hi=[f32::NEG_INFINITY;2];
  for (p,node) in self.body.current.iter().zip(&self.nodes){
   if !node.collisible||node.flag_a5||!p[0].is_finite()||!p[1].is_finite(){continue;}
   for i in 0..2{lo[i]=lo[i].min(p[i]);hi[i]=hi[i].max(p[i]);}
  }
  if lo[0].is_finite(){[(lo[0]+hi[0])*0.5,(lo[1]+hi[1])*0.5]}else{self.live_pivot()}
 }
}
'''

def training_tick(s):
 return s+r'''
pub(crate) fn facing_toward(actor_x:f32,target_x:f32,current:f32)->f32{
 let dx=target_x-actor_x;
 if dx.is_finite()&&dx.abs()>1.{dx.signum()}else{current}
}
#[cfg(test)]
mod bag_facing_tests{
 use super::*;
 #[test]fn facing_tracks_both_sides_and_holds_at_the_pivot(){
  assert_eq!(facing_toward(-25.,0.,-1.),1.);
  assert_eq!(facing_toward(25.,0.,1.),-1.);
  assert_eq!(facing_toward(0.5,0.,1.),1.);
  assert_eq!(facing_toward(0.,f32::NAN,-1.),-1.);
 }
}
'''

def audio(s):
 s=rep(s,"pub fn capture(f:",r'''pub(crate) fn capture_home_bag(f:&mut Fight,lib:&Library){
 f.audio.observe(&f.actors[0],0,lib);
}
pub fn capture(f:''')
 s=rep(s," let restart=f.physics_ticks<*last_tick;*last_tick=f.physics_ticks;let mut live=0;",
       """ let home=s.screen==crate::campaign::Screen::Home&&f.home_player_active&&f.ready&&!s.menu_open;
 let fight_audio=s.active()||home;
 let restart=f.physics_ticks<*last_tick;*last_tick=f.physics_ticks;let mut live=0;""")
 s=rep(s,"tag.fight&&(!s.active()||restart||stale)","tag.fight&&(!fight_audio||restart||stale)")
 return rep(s,"if !p.sound||!s.active(){f.audio.queue.clear();return;}","if !p.sound||!fight_audio{f.audio.queue.clear();return;}")

def flex(s):
 # The source-physics overlay already passes physical arena bounds into
 # step_in_arena. Keep its test wrapper and runtime callers intact.
 s=rep(s,"let [left,right]=bounds;let margin=0.75_f32.min((right-left)*0.5);",
       "let [left,right]=flex_arena_limits(pose,bounds);")
 s=rep(s,"p.x=p.x.clamp(left+margin,right-margin);","p.x=p.x.clamp(left,right);")
 s=rep(s,"if p.x<=left+margin+0.01||p.x>=right-margin-0.01{v.x=0.;}",
       "if (p.x<=left+0.01&&v.x<0.)||(p.x>=right-0.01&&v.x>0.){v.x=0.;}")
 return s+r'''
/// Rebind only during the two-tick DoubleJumpKick landing handoff.
/// Original model seed weights rebuild both render endpoints together.
pub(crate) fn rebind_landing(a:&mut Actor,previous:&Pose,current:&Pose){
 let keys=equipment::model_keys(a);
 let f=&mut a.motion.flex;
 for (slot,key) in [(&mut f.body,keys[0]),(&mut f.head,keys[1]),(&mut f.weapon,keys[2])]{
  *slot=key.and_then(|key|models().get(key).map(|model|landing_state(key,model,previous,current)));
 }
}
fn landing_state(key:&'static str,model:&'static Model,previous:&Pose,current:&Pose)->State{
 let mut state=State::new(key,model,current);
 state.last=State::new(key,model,previous).p;
 state
}
// A pin can extend past the root wall during an animation. Keep the cloth
// solver's wall outside its pins so it cannot pull a seam across the actor.
fn flex_arena_limits(pose:&Pose,arena:[f32;2])->[f32;2]{
 let margin=0.75_f32.min((arena[1]-arena[0])*0.5);
 pose.iter().fold([arena[0]+margin,arena[1]-margin],|[left,right],pin|
  [left.min(pin.x),right.max(pin.x)])
}

#[cfg(test)]
mod live_arena_cloth_tests{
 use super::*;
 #[test]fn original_cloak_and_chain_follow_consumed_turn_pose(){
  use crate::{assets::{ClipDb,Library},core::Actor,inventory::Weapon};
  let mut db:ClipDb=serde_json::from_str(include_str!("../assets/fight/clips.json")).unwrap();
  crate::equipment::add_clips(&mut db);crate::ragdoll::add_clips(&mut db);
  let lib=Library{db,pages:vec![],bg:Handle::default(),front:Handle::default()};
  let mut actor=Actor::new(0.,1.,Weapon::Fists);
  crate::physics::advance(&mut actor,true,&lib);crate::physics::capture(&mut actor,&lib);
  let pose=crate::physics::current_world(&actor,&lib);
  let mut cloak=State::new("mdl_armor_super_cloak",&models()["mdl_armor_super_cloak"],&pose);
  let mut chain=State::new("mdl_weapon_kusarigama",&models()["mdl_weapon_kusarigama"],&pose);
  for facing in [-1.,1.]{
   actor.facing=facing;
   for _ in 0..8{
    crate::physics::advance(&mut actor,true,&lib);crate::physics::capture(&mut actor,&lib);
    let pose=crate::physics::current_world(&actor,&lib);
    for state in [&mut cloak,&mut chain]{
     state.step_in_arena(&pose,[-420.,420.]);
     assert!(state.p.iter().all(|p|p.is_finite()));
     assert!(state.p[..N].iter().zip(&pose).all(|(p,q)|p.distance(*q)<0.001));
    }
   }
  }
 }
 #[test]fn double_jump_landing_rebind_keeps_both_render_endpoints(){
  let db:crate::assets::ClipDb=serde_json::from_str(include_str!("../assets/fight/clips.json")).unwrap();
  let idle=&db.clips["stance_idle"].frames[0];
  let current=crate::ragdoll::world_points(idle,"stance_idle",0,0.,1.,0.);
  let previous=current.map(|p|p+Vec3::new(0.,35.,0.));
  for key in ["mdl_armor_super_cloak","mdl_head_june","mdl_weapon_kusarigama"]{
   let model=&models()[key];
   let state=landing_state(key,model,&previous,&current);
   assert_eq!(&state.p[..N],&current[..]);
   assert_eq!(&state.last[..N],&previous[..]);
   assert_eq!(state.p,state.old,"landing must discard stale particle velocity");
   for (&vertex,weights) in &model.vertices{
    let from=eval(&state.last,weights);let to=eval(&state.p,weights);
    assert_eq!(state.vertex(vertex,0.),Some(from));
    assert!(state.vertex(vertex,1.).unwrap().distance(to)<0.001);
    assert!(state.vertex(vertex,0.5).unwrap().is_finite());
   }
  }
 }
 #[test]fn cloth_uses_live_walls_and_keeps_extended_pins(){
  let mut pose=[Vec3::ZERO;N];
  assert_eq!(flex_arena_limits(&pose,[-700.,580.]),[-699.25,579.25]);
  assert_eq!(flex_arena_limits(&pose,[-0.5,0.5]),[0.,0.]);
  pose[0].x=-710.;pose[1].x=612.;
  assert_eq!(flex_arena_limits(&pose,[-700.,580.]),[-710.,612.]);
 }
}
'''

PATCH={"src/boss191.rs":assistant_variant_boss,"src/special.rs":special,"src/audio.rs":audio,"src/flex.rs":flex,"src/original_training_bag.rs":bag_runtime,"src/original_training_tick.rs":training_tick,"src/vfx.rs":vfx,"src/profile.rs":profile,"src/core.rs":core,"src/campaign.rs":campaign,"src/combat.rs":combat,"src/animation.rs":animation,"src/ai.rs":ai,"src/assets.rs":assets,"src/damage.rs":damage,"src/equipment.rs":equipment,"src/enchant.rs":enchant,"src/menu.rs":menu,"src/input.rs":input_,"src/ui.rs":ui,"src/menu_preview.rs":preview,"src/original_dojo.rs":dojo,"src/lib.rs":lib}
# Exact identities recovered from original APK audit 47514007336.
# Re-extract from the corresponding original bundles on every build;
# names are not sufficient evidence for asset identity.
PROJECTILE_APK_MANIFEST=json.loads("{\"models\":{\"mdl_body_kenji\":[\"56ea7a8854d6fbcd2db6d4f03863ee95d6a928ee05558f1b99afbe575b2826d7\"],\"mdl_ranged_hw15_skull\":[\"ef55f19156752eba0bf4ae71a3d6e396a7e062d7d002ad00eceb8776d3fbf654\"],\"mdl_body\":[\"9762d4cf6c792d96824d7094aac97d844eea7a7d49932b345a9a863a4bd76d99\"],\"mdl_skeleton\":[\"c8e77fd9b5d3808b1c730d2f9d65e49c40470e5bbcf1af8f745d6c30a88e78fc\"],\"mdl_skeleton_missile\":[\"0c1ee6674b041a2ad3ab1a9e12dda16e17cf12af4ee4c5491639fcb2ea624f06\"],\"mdl_head_kenji\":[\"b53b021c2e412747b3c9a8fa717b0c20d066a3536539a137a3f559a9472df54a\"],\"mdl_ranged_bobine\":[\"af6441b8db15833fabc715700bcf47fa0e84d596b86479bdc86544f84e841936\"],\"mdl_ranged_chakram_karcer\":[\"35fe37cbeb2e8ad8ab63669b093093963eb640538996999a8146c3677107045c\"],\"mdl_ranged_chakram_w126\":[\"0426ece746e0122cf37c6d889d88f669a0004d1005494041c72c9ac52f6f8ac5\"],\"mdl_weapon_glaivebow_arrow\":[\"96ff8732bc845fc53d8f1d6290bae90e1ce4ccaf74dfc3b06465a19f5128968e\"],\"mdl_power_fists_super_attack_active\":[\"e5d25f4a84d562c5736432b2e7d6b3711231f40682e33cb616f9c123fe79e16a\"],\"mdl_ranged_chakram_of_master\":[\"86625d490c2b5744579bfb4d576b0d4c697cdbe120e09720a9bfc33011a5a5f9\"],\"mdl_ranged_tomahawk\":[\"b05778ec79824be022c49f252e746094c984c0ff3b3f4e38876a8b707e2f326d\"],\"mdl_ranged_heavy_shurikens\":[\"df3ca70bb6bdb758adfaa1aedba98766c0c72a9531ee35ac393d51d2e7a3fa3a\"],\"mdl_head_titan\":[\"8c051810bfab7fe44dd23d5538bd6d6f14bcb77ca3e9ecf50328a5ffbf21aea7\"],\"mdl_mine\":[\"c37ec10fa1ea37891676dc01555ca41389eacb67ea1a5698588acfb434269bc5\"],\"mdl_ranged_ghost_kunai\":[\"6c1158f012df2f8f007e727214f2b43b9e509918bebfb39343bf9547189805ab\"],\"mdl_ranged_shuriken_of_darkness\":[\"e79c30b7a588c3795e182427bfbdff69c5338ccea64ac92fcf4a11a3311acc40\"],\"mdl_magic_fire_aura\":[\"5fc327a3804516c6c8038567a45964d6ecdcb50c20c6514f91e54ad871b91a08\"],\"mdl_weapon_z6_bg_katana\":[\"a6c8071e51968183364eec5afa3beaf82408d9c6b0c0026547dd4fabcf6cae66\"],\"mdl_ranged_needle\":[\"238b0807d4387720171e1e09d164cd77d9575747473679b252d4b576d02f7be5\"],\"mdl_weapon_hermit_swords\":[\"fa672df6d04456488bdc668251a103b92e545fa64963f822fa941a2d341c4170\"],\"mdl_ranged_c2_z3_sentinel_shuriken\":[\"aa4bdfd72e34a65303870620597cf6f2f739ab2b94b710f9d23c304f7c9f05f5\"],\"mdl_ranged_hw17_needles\":[\"6c7ac18d24deccf032b071f381e48a54c643eacf5dc7bfec518391eff11092eb\"],\"mdl_butcher_super_attack_activ\":[\"fad12d0c79cf72e5efbe23b5ae18f3ab6fc37f52ddf76b01bc4f894d0ca28ad5\"],\"mdl_magic_fireball\":[\"539e85c4e722a0e8f0a1b66f723a8d555d497ad02a20c2dd0a5ed302261d3ab6\"],\"mdl_hermit_storm\":[\"39169ca507e05bf28cfa100739a3fada4bfd6969abc577aa9d1cf933dabdedca\"],\"mdl_weapon_rifle\":[\"dd4711663f3e2c92f0a3b65ece87c413952a34daa704827c6dc6482d09ece47d\"],\"mdl_ranged_super_boomerang\":[\"d1315d509b1d10c23f3907eaf70b61407848a8efdd51f4f6f7ce6795b78e2db4\"],\"mdl_ranged_im_hooks\":[\"958d6b635b1d5fb3bc838ca7357efb4275a44131b2fe3dba4d25e455b7eead99\"],\"mdl_ranged_assassins_dagger\":[\"f034853ccd5a45e837202ed31e362524229cbb4e9551fda33109edda7286e214\"],\"mdl_weapon_giant_sword\":[\"7ce730cab788dadc5324f00a9fd8718b629af192b429e7bbeb585230737a60d0\"],\"mdl_ranged_assassin_kunai\":[\"bccc86ac5e34e47139c17ee6b734c092b3e526171d5be7b4f78e9d821e2dcc3c\"],\"mdl_ranged_dragons_wings\":[\"2ed4dc9ed0fc6cf04e83ad308bcd59a5e04dcf6b6e2ee628b66684d0b3896d87\"],\"mdl_ability_saturn_blaster\":[\"7be80bb55f4083c44e3fd72e27b00e1d313a27a23acd881d7f5dc0031e13eb8c\"],\"mdl_ranged_sun_chakram\":[\"9e1b582dd69a7513998d8991e4f328779909192c492b872d244aa3a7bac08eb6\"],\"mdl_ranged_super_chakram_blades\":[\"9b1b8d8db2d5192bd581e1c9e81adea30c42e2ecc26e1b8c535e502ad5a8968d\"],\"mdl_ranged_im_kunai\":[\"e5daaba2300cc0af06f98d7c47625a24905e5529da79c32fd0d5456395fba87d\"],\"mdl_helm_crescent\":[\"792ed5cd0d865049271126cc193b8c1928bb6503e3b6359e17fcb6be8a9e0c31\"],\"mdl_ranged_needles_w128\":[\"321e703337ed2275120e1c3077454ce924a97ba13a44f5adf728ec094e3c8d5e\"],\"mdl_magic_projectile\":[\"b3f61d9d668abd0a15afc364d96862ac1f2443fc430fab6a4e50e17b4ae05d35\"],\"mdl_ranged_hw16_bat\":[\"db1d9fe28ec948945ceddd2d3d1cf554bebc4b9ee543b263250b3bca744beb0e\"],\"mdl_magic_fire_pillar\":[\"87e51246abb7b78dc5a18f2aaa14610026f905ef1ee38480fdcca5fb39aa75ee\"],\"mdl_ranged_ny18_donut\":[\"36297d0eef7b352d5ce5c8e1a13e6c4bc48537e40ce04d83042e0af66cc56f34\"],\"mdl_magic_death_ray\":[\"866e917b8e921acaf423ef42ed3b6cb67c196b07478336ee02fed6eae1d56ec9\"],\"mdl_magic_collision_box\":[\"dd3346b4401e6cc182e3b5105f50f5e72bafbacdd894d51c8be1beb0dd2c200a\"],\"mdl_ranged_anniversary_10th\":[\"ade7531010026004e5e31c26934b5e0cd99babc222a5b8116fc6b3b0d05c4f44\"],\"mdl_weapon_staff\":[\"a59ce0696979b5810b132c4fb34a04ba6560bcfb3d4273e42ca2093b04f0967d\"],\"mdl_ranged_ancient_chakram\":[\"11bf8f289d1a15d0cf7b91d0d3090abbe626aa8e63834360a9ea5c6477d7e452\"],\"mdl_ranged_glaive\":[\"09a393a1b9ecd46382a0e6c83ee927e9ec1db21b4b4bddf2a0417fcf60a1070e\"],\"mdl_ranged_hunters_knives\":[\"270c6b103f80ba04f70d8ed44355d83a61f62bddf948eb674ca861bce28243a4\"],\"mdl_ranged_kunai_of_wind\":[\"2c7430a4976a3683ec22e13c0faff08a40f0dc2230c5dfb19dc8087f8e9b6b9e\"],\"mdl_magic_asteroid\":[\"e2116ebf41a77e3a817eee1bb6d1c5fa41211f21a7d8f8b4b47deb8d2cb02fc5\"],\"mdl_weapon_z6_bg_naginata\":[\"7e5659978e2f8f52848ec1241f599a06b7fa479bef68ef4bb668bf6ac97b4209\"],\"mdl_ranged_blaster\":[\"18132b1f4336ce559e83964a96cad44febd58ef43bd53a465099f6bbbf99520c\"],\"mdl_magic_mass_bomb\":[\"7fbcefdd8e8a2e0d773fe0c379575e62014b5cb450344846ff46a62bb4a0d80a\"],\"mdl_skelet_magic_with_mirror_nodes\":[\"52e47827475234a9b3c2771c1da85e7dea901bdc772555490c6b97af14e311dc\"],\"mdl_ranged_hunting_kunai\":[\"97d3ae97fe243efa56c50cae587f7f2c499b2dc9a3b6e919831131d00ae92cdf\"],\"mdl_ranged_xmas16_cookie\":[\"2704434c3d474d51f69863055cc19dd9672ba6215b292450547ed4288e28d6bf\"],\"mdl_weapon_glaivebow\":[\"8eda6f94c76e495ed00c94203416c61ac533eb809f1c9862e08ae07029a15cca\"],\"mdl_weapon_naginata\":[\"ffa3650e4e30e5a0a07899340efd5618300aefd509972dbd286a8071ef219a25\"],\"mdl_weapon_super_sabers\":[\"cc6ab6003f52569aa6b4f802187d9b896081927a93f6b9d6ab7406839ae6bce3\"],\"mdl_ranged_silver_shurikens\":[\"51b1de2318ea39d1c059b2f900a3141750b6c6d9a7aa1a3ba255dcfe88f4a8b1\"],\"mdl_weapon_sharp_tonfa\":[\"fdc492be91e4a958e8f273c7e6a024d6587796edb9c0f36ef576930c6610861a\"],\"mdl_magic_energy_ball\":[\"539e85c4e722a0e8f0a1b66f723a8d555d497ad02a20c2dd0a5ed302261d3ab6\"],\"mdl_ranged_beast_axes\":[\"b712ff1b8cb4b8f109698179a99ffbdb0b8adc78510e76c3825a750f77162195\"],\"mdl_magic_root_stun\":[\"ebd1a8a22011889cc43ef345036dedd2d0bb984ee8abafeb867b37f6011fa4f3\"],\"mdl_weapon_z6_bg_yari\":[\"befd1522dc504864e0587220b4f067069b9673fdc268d0c1a8898de038e290b5\"],\"mdl_ranged_super_axes\":[\"658897b66e7eb9aaa64979bc51c817098679d6bbcdc7ed2a7d0ab8937879d57f\"],\"mdl_ranged_shuriken_w145\":[\"3410e44e3a6db4782eb69fb83c078b54fb6a4e890f79c3b231becf44e14c91a9\"],\"mdl_ranged_chakram\":[\"52ed1debc6c6c7a1a09d62c27f9b27331961efff661204db09ba131332a6191d\"],\"mdl_armor_centurion\":[\"89983d884f162cfa00ee510724289fea0d45b3540eb005145d8679d9a49136b2\"],\"mdl_ranged_super_chakram_jewels\":[\"5c4a370c8f02fa500ae2693249defc4af79419c3a2dcbb9f876886c67b5db511\"],\"mdl_ranged_throwing_spikes\":[\"e3fa7ed4e2fe851dcff028f7d3e8572c007af8553c33b27af0759ff2c1006ca5\"],\"mdl_ranged_super_shuriken\":[\"00dbf62cd5257eca283fe811a33d4cb391325560cea8c910aeb7f9916c5ace38\"],\"mdl_ranged_titans_harpoon\":[\"01543726b1a70a0b359b6c01c051e8ebc6a95a5dd31a6fc434641fb9adea513c\"],\"mdl_weapon_battle_hammers\":[\"82805703dce2fbc22d7bb5df347867e3f87c0b289183ee54b862691840eedd0a\"],\"mdl_ranged_kunai\":[\"88f6683184a00a620673695668622e859582a33a391ab146cf1a68cdd2a88c7b\"],\"mdl_ranged_c2_z5_dragon_boomerang\":[\"3f346569c1553223e8b043ca65eb9921de864cd1f7f8191937888d98cdc9660c\"],\"mdl_acid_cloud\":[\"9f92a1c951502ab59cd8e508d10892cac09da10e18ab1cfe6597d5669d68edef\"],\"mdl_ranged_super_daggers\":[\"9abbb4a59803812569b033cc554f565891988784392b425e887de26d5479aada\"],\"mdl_weapon_z6_bg_glaive\":[\"be274a23647e55e119ee73fb03be6fdf019a294af27c5c6ecefd741e41e2ec39\"],\"mdl_ranged_im_axes\":[\"5b714b7174008030725ce3548618acfab86a6a902d6236bf8cad7d35616d0ce6\"],\"mdl_skeleton_shogun_wakidzashi\":[\"ada42e1ad91556d37b376fcfd1f539e4597885e340e7fbdf62b8b7f5a7f66ec1\"],\"mdl_ranged_val17_axe\":[\"9e8676bdd8b2867c0ff713e3ab5d5f6a611efba0008c2c3f6f5eec573467c943\"],\"mdl_body_titan\":[\"da8c681708d88dcca3800b43f9eb453110d86053c70d60ee4699e5384513fc96\"],\"mdl_ranged_c1_z4_steel_axe\":[\"16135ceafa0eebe5cd3642b327736fca99f8a31aca9b35c8a28ab6b2e6fe3800\"],\"mdl_ranged_fish\":[\"34879b5be4f6459b7002b24a6083bebadd9b047b6c626d188548f536beefd46e\"],\"mdl_ranged_super_kunai\":[\"99a5d1ce39fc6f2bfd5312151f20f2a47b8ad7ad99bf5657a41d6932f1bf563d\"],\"mdl_ranged_c2_z2_monk_shuriken\":[\"c406f9d22cfbd50aa9b44bb8ba9f39a2378ff043b91d586e61f58d1bf90a4556\"],\"mdl_ranged_volcano_set\":[\"b9ae8909d14bec46f0d5cbd9e8084a67a6f4e9b0aa4eccb128daa2ae6f4da5a9\"],\"mdl_small_collision_box\":[\"11ca3e43e5f06dae4ec8351afe58c2c475ae8e0ff158a467918e6c2cdcedc306\"],\"mdl_ranged_potion\":[\"b268cf76dcc91d409122807eb4a37ac2951b2340a9fbfdb65b8ef72609eca67a\"],\"mdl_vertical_trigger\":[\"f2124f94e8c4165baae8be3cd013970c47bcf8e97f28b7ae1e5b0b8b61d0d966\"],\"mdl_ranged_futurist\":[\"df45b3fa9d9c37b7879e3d2eb1e6bc5dcfe6f9bbd5debde839fae2d364ae2d4f\"],\"mdl_ranged_sonsofeclipse\":[\"d57febed69c466b221fdf1d4bc23ae34f96391f852404a56f7b40512955919a1\"],\"mdl_ranged_blaster_red\":[\"5fcb55724ed50a66bef6bb455061804111fc8f71fc13f98d12340c4bf512e751\"],\"mdl_ranged_dagger_aztec\":[\"6d7ef2e290b1034684d5251ae42922a06391b81b2f0d00c0782e1e0a74d21389\"],\"mdl_ranged_pathofheresy\":[\"3a38ca811d3cc4e03d3dc71fc55fa90a323263c695ad193f40d7ac28ba15d75c\"],\"mdl_ranged_chakram_valor_and_discipline\":[\"0826a2ab65c3b67c3deb3c9db08169db46b8aebc6690bda730a052709d1813c0\"],\"mdl_ranged_aztec_24\":[\"33a4a890ae23fd9e951a87356b23f359025ea16fc24f01e086b524d7ef7234f9\"],\"mdl_ranged_fungus_set24\":[\"a7aec41c0481e3a6aa2543da37dab3bef5eb7c6846ef13e6ae7c097994cc49cb\"],\"mdl_skeleton_magic\":[\"5a2d04bc5005b4620040d931526e0a740843927c7f71afaf8a602c35508a663d\"],\"mdl_magic_fear_ray\":[\"9c5d9cea1126b8135c8c925d4e66ca2d2212bb538fa7e927aae5298a328ce538\"],\"mdl_armor_kendo\":[\"24e067d589841cad3b36167799d1f8042ecaf4c6bdb1974b43e734de8a4fc5ad\"],\"mdl_magic_lightning\":[\"21280b79ec3480d7b57e35e1f345e2e2f58904434a4010a9f8ec399cdb8f4b9e\"],\"mdl_ranged_shurikens\":[\"b28803d3eea206fd2c0d87f9124c3759412a8516e24fc1967ffbe7a3d91dd4dd\"],\"mdl_ranged_xmas14_snowballs\":[\"46cdc3fa67e6ecdc1d1fef6e9e7ff13b1c526ce234ec66369421b7e80c869b4c\"],\"mdl_magic_bomb\":[\"e65eb1becad58ba54f94bd08d89d0371ddbcaebbf3ade57ed550a5b63e972925\"],\"mdl_ranged_throwing_daggers\":[\"332c679878ffac132dce095e5ff6809cda568e6417b428b1366a30d93bfcdf41\"]},\"clips\":{\"magic_dragon_start\":[\"46420c320cc489d494228080006b63267e71174941ab1965fd4d6e9746c0b470\"],\"lightning_arrow_start\":[\"d5f9abb991a4a8d43dff74d50ecc598fc91721bf897dadfbe93fee4c9fff607f\"],\"fire_splash_middle\":[\"8cf0145b12a57b341d640cf7fb35f63f6391e4c1951d04a6bb7dbb71e5874928\"],\"hermit_storm_middle\":[\"69d6ec377d53c460068dde465bb0d70229d575cf5366ea95fb5b1d6e1dc5a5dc\"],\"kunai_of_wind_fly\":[\"a152f7c37c0e60e4f07cdde93332fb7907a027e973db1c28817b6f49b3f6b4a1\"],\"fire_pillar_end\":[\"c2319efc13913e2378af68780bbae51160ffa3faee2f629f11d073b4eeeccaa7\"],\"kunai_of_wind_start\":[\"8c966ae4a363569419432f21fac0faad9388de4f99330961958d2f2614b3aa0c\"],\"ranged_light_weapon\":[\"120c3128f42485a84365c6c22b8c41ae3e537ed49685e05ecaeac196d57bbcfb\"],\"fireball_middle\":[\"f97bea7937673aa9dc2aa046d4361dcfc4fcf83b096a29248fbd8c2fe480a711\"],\"glaivebow_super_slash_arrow_start\":[\"edd38f18b46ad177a1d75dc25b0b1e927c47c2a2cbd49b24920b0f8339c2c1af\"],\"glaivebow_super_slash_arrow_middle\":[\"6799b5a6baab12e778e17757a496a7075c133374fe9e09ebd574770be8f9d06e\"],\"kunai_fly\":[\"36c2bfb244ae7ecdcd8283fb4056ba6317e96a3c57ef25b255d45d37bf3047b3\"],\"ranged_heavy_weapon\":[\"88b90b15e1202327bb0cdf366ed48b5a03d95050c5f78bcdf92bfcff36d7bd3b\"],\"shuriken_fly\":[\"7525e62933495d68ba31d4507756023138f1066b8b5cd6ef80d532272169dbff\"],\"fireball_start\":[\"70e13d8fccc8bd5a52a7d9b83e34b9a69462148317e11a01b173c7d35a639216\"],\"chakram_fly\":[\"563954f7fd311287f701efbf1bb19b938d20c8e2f76b81bbe413c68134284770\"],\"water_ball_start\":[\"d15a8d7b8b0ce4615d99b259a75ce90d261ee9be6417c5eeed01dc692105e358\"],\"magic_fire_aura_bullet\":[\"c315bedd7584d047c0a097c14a04945ce795f1463e053637e9801e359c633777\"],\"mass_bomb_middle\":[\"247350f5ba3168077c2819d6f21f35b6b79954b97b70d10a4519bd7de0421df6\"],\"simple_idle_anim\":[\"56795dd9385dc0604a856ba01a5d613120dc1c9bf214021171c02ee6f3283395\"],\"volcano_stone_fall\":[\"76b0d47759ec702a3c8a3f81baadd62199765922569f9b9a83cecfe81337b903\"],\"collision_box_trigger\":[\"c96d8eb749efc40dfca443de25a6147f0a57ce39609314467c7783031ccadd95\"],\"rolling_mine_start\":[\"eae11c29f9cf3d20aeb3690e7d7e09ba10d56d72d8b9dbc92a52650237ede5f9\"],\"mine_start\":[\"f6db9cc0b36526d62e21137c9f4c919fa9364eb59096193f9fc39bfe826d452a\"],\"mind_suffocation_start\":[\"8bf92f63086673bc3c45e61b54795c907e43e9fd2f2b233cadc92b55bfe79b17\"],\"mind_suffocation_middle\":[\"3ec93504fcfcdcf888795aeaf32d0555d19679abcc3e5b22c3450bc142edc751\"],\"titans_harpoon_weapon\":[\"78cc7e2d44b3c22b10f95ec64b376b215ec8d785095daa6f647c23e2c5073128\"],\"magic_wave_start\":[\"b47179a5794c32c7e1ed01842f4084dbd3ba81ca0b64b935d60f88d3fb7cd9c9\"],\"ability_power_surge\":[\"28736a2e0daf65c4d2347463b16b8dd08db4b038feaefd4b937b96d1295b2dfe\"],\"magic_empty\":[\"bdfca754073df75f078ab5d766210ead77412465b74ef2409c9a999f30d35f82\"],\"ice_pins_middle\":[\"f03440ecc014bcf247e76615d995ec5bece4037746863db0612d5dac3477cfc7\"],\"ranged_blaster_bulet\":[\"bc884533cc059ea3f90faf42cbccb2152d77f3f34a6b4c0c70271324a4619ff3\"],\"magic_death_ray_end\":[\"ba10e6a77972d423b588fae78e314367a387c5f41bca1cd9e400165caaebf4dd\"],\"magic_acid_cloud_start\":[\"bf506678e5edbb8ce4ee2323d6733d832813589f53104816ea5374c3a0be4712\"],\"butcher_super_attack_activ\":[\"a8229a9499fdbfdcd65ef462517f8da75fa372aace903e3dcb9fbc01839dfa7d\"],\"ranged_circular_saw_weapon\":[\"7cacb1b84f257d5983895b831c2928fcf124a299ff4c02ab77a3a6dfa773f451\"],\"saturn_blaster_strike_pistol\":[\"d9334e853335ae1e0be641e32dc4959aa29f7175213f56f39e2ceed83567c88b\"],\"magic_circular_saw_start\":[\"7071150fbb8aa6cb838a18829535f70eba1621c272c1cb8fdab122725774f1ca\"],\"magic_asteroid_middle_1\":[\"99fd94c45474f7931b3d7af8fd405ac18cb067fb56f52467fcf09c533b0ae3a8\"],\"root_stun_start\":[\"b07081e6b530eb315572cc7fb626b6cb2b9a9592de695636f32661235b3a614e\"]},\"bundles\":[[\"assets/sfml_data/gamedata/bundles/ADDITIONAL/ANIMATIONS\",\"ab2dea77a1d0dcc4b25cd726f5374af5983eb272feb1a2a0a68ba58f31cd54a1\"],[\"assets/sfml_data/gamedata/bundles/ADDITIONAL/CLANS\",\"972670e0b76c527a9fed5ceed77241cdf1359df20228c449b1c214c5ba2c884f\"],[\"assets/sfml_data/gamedata/bundles/ADDITIONAL/KARCER_SET\",\"b2320935b5c6b2304d497e08ee96ce14381630c7d2852e506bbc31bca2a31d7b\"],[\"assets/sfml_data/gamedata/bundles/ADDITIONAL/MODELS\",\"afcde12b47a9b6ece6147ef3483f40fb469e77a5cfc67af3520e32e8fe88ddeb\"],[\"assets/sfml_data/gamedata/bundles/ADDITIONAL/VOLCANO_SET\",\"eeee1a273dc0a58a8e90aaef89b8ff9721ce6ff4760a9bd55533342f1d4596dd\"],[\"assets/sfml_data/gamedata/bundles/ADDITIONAL/baron\",\"a24e992207adc2fbd58671ad5116e82d85d9cf4be02766c11e7eeeb216ff9e90\"],[\"assets/sfml_data/gamedata/bundles/EVENTS/BERSTUUK\",\"4aaff0b7864bb9c263981e88573e15195b421c1ecaab556061dad1d5d285d248\"],[\"assets/sfml_data/gamedata/bundles/ITU PACK/ITU_ANIMS\",\"a501cc24768844f299b17ec55a3f233fc1f9fd7eb0f92a8a510eab2b4ad009a8\"],[\"assets/sfml_data/gamedata/bundles/JUNE PACK/ANIMATIONS_JUNE\",\"b33d5c6c8cddaaab25ca7d962ea1da4aa1942fa3eaf25f720e4e465b25f7e8b4\"],[\"assets/sfml_data/gamedata/bundles/OFFERS/WEEKLY_OFFER_19\",\"2305e6195a3d272e296f5ed1819512519f420fdbafc9a364b9952de5731ccc67\"],[\"assets/sfml_data/gamedata/bundles/OFFERS/WEEKLY_OFFER_21\",\"55ab56e7f3bf5d4771248a5b0a8b4dcb34bee82efd8e52434c640dd1ca3db527\"],[\"assets/sfml_data/gamedata/bundles/OFFERS/WEEKLY_OFFER_26_RANGED_ROGUESFORTUNE\",\"f53e1d847d4ef21b40a2779a1473ba2e291006789a54c32211bd47c22839fe3c\"],[\"assets/sfml_data/gamedata/bundles/OFFERS/WEEKLY_OFFER_34_RANGED_WINDS_HARMONY_25\",\"7846a17d7d0337561f15c1ebdeadb483dc139a651e59ec5486321e8b45815968\"],[\"assets/sfml_data/gamedata/bundles/OFFERS/WEEKLY_OFFER_37_RANGED_PATH_OF_HERESY_25\",\"1c95587c22e57edc01d5d968ffc5c11050bdb41b2f7446bf9730e6a0d2c5432b\"],[\"assets/sfml_data/gamedata/bundles/OFFERS/WEEKLY_OFFER_52_VALOR_AND_DISCIPLINE_26\",\"1ce07e7c9153037c8c663554f8c8a80df947b7476ae968eae8daebf26ec55bdf\"],[\"assets/sfml_data/gamedata/bundles/RAIDS V3 CONTENT/EXTRAS\",\"0cffe72b31b5c57e553ac159ce7bcced63db493e7414eb02d1f04acbd5caa9dd\"],[\"assets/sfml_data/gamedata/bundles/RAIDS V3 CONTENT/EXTRAS_4\",\"ade6b689f7d981bbebd7cb2710562e8bfc88da68752564c15707998a95cccef7\"],[\"assets/sfml_data/gamedata/bundles/SETS/AZTEC_24\",\"3da8fcb73748c287e060eb53a9de20519df510e5ac88302416483481f6bd3d06\"],[\"assets/sfml_data/gamedata/bundles/SETS/FUNGUS_SET\",\"07dae4bf293861e2f2edab6fd2d41a521888403455cd827173b41d2ff80d23f3\"],[\"assets/sfml_data/gamedata/bundles/SETS/KARCER_SET\",\"b2320935b5c6b2304d497e08ee96ce14381630c7d2852e506bbc31bca2a31d7b\"],[\"assets/sfml_data/gamedata/bundles/ZONES/ZONE_1\",\"c7f32e93c6bfe9747288f1eb5216cdf0c343bdb59466b12af39748673e9f1162\"],[\"assets/sfml_data/gamedata/bundles/ZONES/ZONE_7\",\"9fc3a55a72e189e471f706638e7c42d791b174e22ab318c4054f747759242fb0\"],[\"assets/sfml_data/gamedata/bundles/ZONES/ZONE_7_3\",\"b6e568d93a4285e9142216c759d6a5e0f822eb197dbfdf550fd4d82aef94b8c4\"],[\"assets/sfml_data/gamedata/bundles/ZONES/ZONE_RAID\",\"34ae0011ff8bd548297b0c26e8c27163cf8c19ec14185a0bba78625c9c42bd55\"]]}")
def extract_verified_projectile_assets(apk,root):
 import hashlib,zipfile,struct,xml.etree.ElementTree as ET
 import UnityPy
 from original_training_models import text_asset
 from dojo_model_decode import parameters,decode
 from pathlib import Path
 def sha(raw):return hashlib.sha256(raw).hexdigest()
 manifest=PROJECTILE_APK_MANIFEST
 dest=root/"source_data"/"dojo_projectiles_original"
 dest.mkdir(parents=True,exist_ok=True)
 found={"models":set(),"clips":set()}
 with zipfile.ZipFile(apk) as z:
  md=z.read(next(n for n in z.namelist() if n.endswith("/global-metadata.dat")))
  key=parameters(md)
  for entry,expected in manifest["bundles"]:
   raw=z.read(entry)
   if sha(raw)!=expected:raise RuntimeError("Original projectile bundle hash changed: "+entry)
   env=UnityPy.load(raw)
   for obj in env.objects:
    if obj.type.name!="TextAsset":continue
    try:name,payload=text_asset(obj.get_raw_data())
    except (ValueError,UnicodeError,struct.error):continue
    stem=Path(name).stem.casefold()
    if stem in manifest["models"]:
     try:xml=decode(payload,key)
     except (ValueError,UnicodeError,ET.ParseError):continue
     digest=sha(xml)
     if digest in manifest["models"][stem]:
      d=dest/digest;d.mkdir(exist_ok=True)
      (d/(stem+".xml")).write_bytes(xml);found["models"].add((stem,digest))
    if stem in manifest["clips"]:
     digest=sha(payload)
     if digest in manifest["clips"][stem]:
      d=dest/digest;d.mkdir(exist_ok=True)
      (d/(stem+".bytes")).write_bytes(payload);found["clips"].add((stem,digest))
 print("RF_BAG_APK_EXTRACTION",json.dumps({k:len(v) for k,v in found.items()}),flush=True)
 return manifest
def write_projectile_geometry(root):
 # The offline release already contains original decoded source model XML.
 # Preserve provenance separately from the direct APK audit; do not claim
 # APK identity until the audit hashes match. No edge-name-only model choice.
 import hashlib,math,struct,zipfile,xml.etree.ElementTree as ET
 from original_training_descriptors import ITEMS,ITEMS_SHA,read as read_source
 def digest(raw):return hashlib.sha256(raw).hexdigest()
 source=root/"source_data"
 moves_raw=(source/"config/animations/moves.xml").read_bytes()
 assert digest(moves_raw)=="9fdcce0387db79376ca8506663f1f6de76cd07568e142ff3a9c2596b8c645d14"
 tree=ET.fromstring(moves_raw)
 # Bind item/model names through the original item catalogue. Do not infer
 # a magic model from its subtype or a ranged model from an edge name.
 apk=Path(os.environ["RF_ORIGINAL_APK"])
 if apk.is_dir():
  candidates=sorted(apk.glob("*.apk"))
  if len(candidates)!=1:raise RuntimeError("Expected unique original APK")
  apk=candidates[0]
 with zipfile.ZipFile(apk) as z:items_tree=read_source(z,ITEMS,ITEMS_SHA)
 manifest=extract_verified_projectile_assets(apk,root)
 item_candidates={}
 for item in items_tree.iter("Item"):
  if not item.get("Name") or not item.get("Model"):continue
  name=Path(item.get("Model").replace("\\","/")).stem.lower()
  if not name:continue
  item_candidates.setdefault(item.get("Name"),set()).add((item.get("Type",""),name))
 item_models={k:{"kind":next(iter(v))[0],"model":next(iter(v))[1]} for k,v in item_candidates.items() if len(v)==1}
 # Keep the exact original candidates even when source Type labels differ.
 # Do not silently drop an item with more than one candidate type.
 wind_item_candidates={k:sorted(item_candidates.get(k,set())) for k in ("SkeletonMissile","RANGED_KUNAI_OF_WIND")}
 print("RF_BAG_WIND_ITEM_BINDINGS",json.dumps(wind_item_candidates,ensure_ascii=True),flush=True)
 creators={};creator_move_attributes={}
 for m in tree.findall("./Moves/Move"):
  if not m.get("Name"):continue
  actions=[]
  for c in m.findall("./Actions/CreatePlayer"):
   # All attributes are retained, including named children and events.
   actions.append({"attributes":dict(c.attrib),"items":[dict(i.attrib) for i in c.findall("./Item")],
    "xml":ET.tostring(c,encoding="unicode")})
  if actions:
   creators.setdefault(m.get("Name"),[]).append(actions)
   creator_move_attributes.setdefault(m.get("Name"),[]).append(dict(m.attrib))
 creators={k:v[0] for k,v in creators.items() if len(v)==1}
 creator_move_attributes={k:v[0] for k,v in creator_move_attributes.items() if len(v)==1}
 referenced_items={i.get("Name") for actions in creators.values() for c in actions for i in c["items"] if i.get("Name")}
 referenced_models={v["model"] for k,v in item_models.items() if k in referenced_items or v["kind"] in {"Magic","Ranged","Skeleton"}}
 attacks={}
 for m in tree.findall("./Moves/Move"):
  if not any(t.startswith(("MagicMissile","RangedMissile","RaidMissile","MissileStart","MissileFly")) for t in m.get("Template","").split("|")):continue
  for i in m.findall("./Intervals/Interval[@Type='Attack']"):
   names=[e.get("Name") for e in i.findall("./AttackingParts/Edge") if e.get("Name")]
   impulse=i.find("Impulse")
   if not names or impulse is None or not i.get("ID") or not m.get("Name") or not m.get("FileName"):continue
   try:force=[float(impulse.get(axis,"0")) for axis in "XYZ"]
   except ValueError:continue
   if not all(math.isfinite(v) for v in force):continue
   key=m.get("Name")+"|"+i.get("ID")
   attacks.setdefault(key,[]).append({"clip":Path(m.get("FileName")).stem.lower(),
    "first":m.get("FirstFrame"),"last":m.get("EndFrame"),"mid":m.get("MidFrames"),
    "start":i.get("Start"),"end":i.get("End"),"edges":names,"impulse":force,
    "move_xml":ET.tostring(m,encoding="unicode")})
 # Ambiguous descriptors are excluded from executable lookup.
 attacks={k:v[0] for k,v in attacks.items() if len(v)==1}
 names={n for a in attacks.values() for n in a["edges"]}
 models={}
 for file in sorted(source.rglob("*.xml")):
  if not file.name.lower().startswith("mdl_"):continue
  raw=file.read_bytes()
  try:scene=ET.fromstring(raw)
  except ET.ParseError:continue
  if scene.tag!="Scene":continue
  edges=[]
  for e in scene.findall("./Edges/*"):
   if e.tag not in names or e.get("Type")!="Edge" or not e.get("End1") or not e.get("End2"):continue
   try:radius,m1,m2=[float(e.get(key,"0")) for key in ("Radius","Margin1","Margin2")]
   except ValueError:continue
   if radius<0 or not all(math.isfinite(v) for v in (radius,m1,m2)):continue
   edges.append({"name":e.tag,"endpoints":[e.get("End1"),e.get("End2")],
    "radius":radius,"margins":[m1,m2],"attributes":dict(e.attrib)})
  name=file.stem.lower()
  if not edges and name not in referenced_models:continue
  sha=digest(raw);key=name+"|"+sha
  if sha not in manifest["models"].get(name,[]):continue
  if key in models:continue
  models[key]={"name":name,"sha256":sha,"source":str(file.relative_to(root)),
   "nodes":[{"name":n.tag,"attributes":dict(n.attrib)} for n in scene.findall("./Nodes/*")],"edges":edges}
 # Retain exact original child frame payloads even when the original
 # skeleton/model assembly is not known. Never use a 67-node fighter
 # assumption for the smaller projectile skeleton.
 clips={};payload=bytearray();dedup={}
 wanted={a["clip"] for a in attacks.values()}
 for file in sorted(source.rglob("*.bytes")):
  name=file.stem.lower()
  if name not in wanted:continue
  raw=file.read_bytes()
  if len(raw)<4:continue
  count=struct.unpack_from("<I",raw)[0]
  if not 0<count<=100000:continue
  pos=4;frames=[]
  for _ in range(count):
   if pos+5>len(raw):break
   marker,n=struct.unpack_from("<BI",raw,pos);pos+=5
   if not 0<n<=10000 or pos+n*12>len(raw):break
   vals=struct.unpack_from("<"+"f"*(n*3),raw,pos)
   if not all(math.isfinite(v) for v in vals):break
   frames.append([pos,n,marker]);pos+=n*12
  if len(frames)!=count or (pos!=len(raw) and raw[pos:]!=b"\x01"):continue
  sha=digest(raw);key=name+"|"+sha
  if sha not in manifest["clips"].get(name,[]):continue
  if key in clips:continue
  if sha not in dedup:dedup[sha]=len(payload);payload.extend(raw)
  clips[key]={"name":name,"sha256":sha,"source":str(file.relative_to(root)),
   "base":dedup[sha],"frames":frames}
 dst=root/"assets/data";dst.mkdir(parents=True,exist_ok=True)
 report={"attacks":attacks,"models":models,"clips":clips,"item_models":item_models,"creators":creators,
  "creator_move_attributes":creator_move_attributes,"magic_create_bindings":{},"wind_item_candidates":wind_item_candidates,
  "moves_sha256":digest(moves_raw),"provenance":"exact XML and raw frames pinned to APK audit 47514007336"}
 (dst/"home_projectile_frames.bin").write_bytes(payload)
 print("RF_BAG_GEOMETRY_CATALOG",json.dumps({"attacks":len(attacks),"models":len(models),"clips":len(clips),
  "model_keys":list(models),"clip_keys":list(clips),"item_bindings":len(item_models),"creator_moves":len(creators)},ensure_ascii=True),flush=True)
 for key,model in models.items():
  if model["name"] in {"mdl_skeleton_magic","mdl_skeleton_missile","mdl_magic_fireball","mdl_magic_energy_ball","mdl_ranged_shurikens","mdl_ranged_kunai","mdl_magic_mass_bomb"}:
   print("RF_BAG_MODEL_NODE_ORDER",json.dumps({"key":key,"nodes":model["nodes"],"edges":model["edges"]},ensure_ascii=True),flush=True)
 for move,actions in sorted(creators.items()):
  if any(i.get("CopyParentType") in {"Magic","Ranged"} for action in actions for i in action["items"]):
   print("RF_BAG_CREATOR_BINDING",json.dumps({"move":move,"move_attributes":creator_move_attributes.get(move,{}),
    "actions":actions},ensure_ascii=True),flush=True)

 casts_path=root/"assets/data/magic_casts.json"
 attack_rules_path=root/"assets/data/magic_attack_preview7.json"
 if casts_path.is_file() and attack_rules_path.is_file():
  casts_data=json.loads(casts_path.read_text(encoding="utf-8")).get("casts",{})
  attack_rules=json.loads(attack_rules_path.read_text(encoding="utf-8"))
  for subtype,rule in sorted(attack_rules.items()):
   cast=casts_data.get(subtype,{})
   caster=rule.get("caster","")
   cast_move=cast.get("move","")
   creator=caster or cast_move
   actions=creators.get(creator,[])
   spawn_frame=cast.get("spawn_frame")
   matches=[i for i,a in enumerate(actions)
     if spawn_frame is not None and a["attributes"].get("Frame")==str(spawn_frame)]
   if (len(matches)==1 and isinstance(spawn_frame,int) and not isinstance(spawn_frame,bool)
       and caster==cast_move and rule.get("child") and rule.get("attack_id")):
    report["magic_create_bindings"][subtype]={"creator":creator,"child":rule["child"],
     "attack_id":str(rule["attack_id"]),"frame":spawn_frame,"action_index":matches[0]}
   print("RF_BAG_MAGIC_CAST_BINDING",json.dumps({
    "subtype":subtype,"caster":caster,"cast_move":cast_move,"selected_creator":creator,
    "child":rule.get("child"),"attack_id":rule.get("attack_id"),
    "clip":cast.get("clip"),"first_frame":cast.get("first_frame"),
    "spawn_frame":spawn_frame,"matching_action_indices":matches,
    "matching_actions":[actions[i] for i in matches],
   },ensure_ascii=True),flush=True)

 (dst/"home_projectile_geometry.json").write_text(json.dumps(report,separators=(",",":"),ensure_ascii=True),encoding="utf-8")
 print("RF_BAG_VERIFIED_CREATE_PLAYER_BINDINGS",len(report["magic_create_bindings"]),flush=True)

def audit_uploaded_frame_shifts(root,tree,table):
 # Uploaded moves.xml, SHA256 319190a69be43bf8e704cf551e229d12d25f90f5141d11cc62a2ba237d1920d6.
 # Fingerprints include destination identity, declaration-local order,
 # attributes and the complete ordered condition subtree. No APK replacement.
 import hashlib,collections
 uploaded=set("""015caec94171 0215cdf57a88 02e2d18087dc 0513beeb435a 06f73fc5e669 07d464abd051 086bfb5d9665 09c55710e495 0aa42de08d25 0ab23671940e 0af0dcd8d8fb 0bdc9660393b 0c2c537359a2 0c7644ef6d6a 0e45d37ba1d2 0ea0972bdad6 108966516b8a 10bd30431c63 1179c76308a6 1206292a30f1 128bbbe1bb5e 1619af1774d4 16366696db04 168a88f110e8 1a17a1ef3fb6 1c8b11a58756 1cd99a837bbd 1de01268fbcb 201d0be95f05 224127543e7c 22b5f67374d5 2396ac7c1018 23d00c055de0 266509f74f26 26aee53c7893 2810b704454e 28f5b51524a1 2a0fcf0fc09f 2b4301f5bccd 2de4eb0d7822 2eaa38a50be6 31089b622648 31371eef80cb 32023228ad8f 32c623c6f1d2 32f965bcb3bc 33a73f8e26bd 33a922e23f10 33d0df025363 35368fd0d484 35520837ab5e 369709705db1 36f4f156cc3a 394d5f2afffd 398f14bbe8b5 39a721a0eeb0 3c1ac9c422da 3e52a060f05f 3fabae8f832b 407bdde9adff 40bd6845407d 41a48293b1ec 41f6f4e3f651 43a9333be86b 443e07507025 45b5d6cf6104 464a13bd2fb2 46675ee44304 4b2dc68c1357 4b3fd644f272 4be3d52fa575 4c22d9db2360 4c65dd89dcf5 4cc2e21dba0b 4dd0a4b1ed02 4e4d37823c1e 4f84b9a756da 52b66cf06807 54c1806c1287 55e9f392a2b9 57962268d57e 57f49d96ac54 5823da8f91c0 58414042983b 58724f4e9e51 5a58cb7e99b6 5a9130555266 5bad126a6984 5c16bd9d9cda 5d5469437ee6 5de598e94d8f 5f682ac2c39c 5fc49ae776ac 5fc577f30f57 6237ed97bd19 62cf19241966 64335cf3df97 657e2313a41c 66e4b4d8ab76 6868a63dbb2f 688546f39f1e 68ec8d4de148 6acc4f6a6acc 6d20979d254b 6e207c930a65 6f1d7cda1413 715b08b4382b 722245f58349 72446f2d6817 731d1fdbbf89 76d489252c71 77567cd7153f 79fef87b5e8d 7d1602b81d08 7d25d4cd3ff2 7d43d46eca92 7d4a7390e9ba 7d805e3547c0 7e1b2a54ab98 7e409c69c607 7eb3fc2ec50a 7f36b6b88ff9 7fabf023ba44 80e2a0cb02b8 819e7f14e52b 86b0c7e3dd7a 8703d3565afb 8761ff7e61b7 8910f1c85ef0 89a04b81773a 8a001d27ea54 8a5b4c54c59c 8a78dc797ce4 8c4453c444f1 8d35876933a6 8d633cc944c0 8dc3d3fc0a52 8dea5dfa7e02 8e76dd0cdb3e 8f17d10316d0 9039e42bfc30 916c886b7e8f 9174a8b76689 957322a9a594 958153b6406b 9598b204e678 9669839b19d2 9739ebb1a029 97545b4d1b85 977d3d07b590 9adfc00416cc 9bd6bf7f7f73 9c55f248fff5 9cbb4cdbae1f 9ce698fb8415 9d1ba291d346 9ff651d1dfbf a10251353425 a2b7ef3e1130 a4e0ae5d69a9 a4ef550dc64c a640b818cfb3 a85843b693a2 a977c518f1ee aa253443c706 aa7ec2061e88 aa85bea46b18 aac181d5d505 ac971a0ba3ee ad346f693aa8 adeb561e7b00 afbf3d95a4d1 b0836cc2e78a b083e620dbd2 b0b2d43433a6 b0ed6236f999 b1c44e8d6a1b b1db558c6c43 b25f08dad4f5 b5e1552a2b58 b6573e78dbda b819c7abdb77 b86dbf128c86 bb142916ff9b c0b2f21fe50f c40ac38f962d c4225e3fa3e5 c4f252105cb4 c6212c02be4b c7c02d475903 c7d6cc82a3fa c860faa59088 c92340939163 c9cc93bb2200 c9f138a6a310 ca79ef6101d8 cafc3f5d547c cc137c070b91 cecca3e1ae65 d0cfb3ffd5c8 d101be625951 d18728b837a4 d190cebc3b0b d211c1d19bd7 d2bc5120156d d55f8e4a8fc2 d66f10843a9a d67a28c4428b d74762aa00e7 d752288a1bfa d7784a7e7b34 d857768f10cd da0adc97e60d dae257afd693 dcde1a20717d de49c43dd70b de9020acab4c dea48d0d58ed df40b5779090 dff100fdad6b e0ba49663776 e0ec63943ca3 e1e534ec4d3a e3819e5182c2 e4cad8943304 e5064ca61553 e5b018a7aa32 e8013a8c1219 eb2d67577aeb ec269cf6233b eca4e3027223 eee72a978502 ef107c75ab55 eff6fbb3631d f02ce85b75f6 f07de552d6a5 f0b9f7d11a66 f0e24b5bd2cb f199a2ddfb4d f1ebf9ef10de f2e371dfad8d f36a1d80c861 f57539eee768 f588c23e5896 f6339e27b297 f64830542528 f76d02c704dc f8d7fb85aceb fa9dc40b8024 fccfb2d71e23 fcf2cb4b7660 fe64b97425d5 feb7ff78b554 feed25ce8b47 fffb9ea54d42""".split())
 assert len(uploaded)==255
 def xml_node(n):
  return [n.tag,sorted(n.attrib.items()),(n.text or "").strip(),[xml_node(c) for c in n]]
 def exported_node(n):
  return [n["tag"],sorted(n["attrs"].items()),"",[exported_node(c) for c in n["children"]]]
 def digest(row):
  return hashlib.sha256(json.dumps(row,ensure_ascii=False,separators=(",",":")).encode()).hexdigest()
 apk_rows=[[m.get("Name"),m.get("FileName"),i,xml_node(t)] for m in tree.findall("./Moves/Move")
  for i,t in enumerate(m.findall("./Transitions/Transition"))]
 export_rows=[]
 for name,moves in table["moves"].items():
  for m in moves:
   transitions=[t for block in m["transitions"] if block["tag"]=="Transitions" for t in block["children"] if t["tag"]=="Transition"]
   export_rows.extend([name,m["attrs"].get("FileName"),i,exported_node(t)] for i,t in enumerate(transitions))
 full=[digest(row) for row in apk_rows]
 prefixes={h[:12] for h in full}
 exported=collections.Counter(digest(row) for row in export_rows)
 native=collections.Counter(full)
 report={
  "uploaded_count":255,"apk_count":len(apk_rows),"export_count":len(export_rows),
  "matching_fingerprints":len(uploaded&prefixes),
  "uploaded_only":sorted(uploaded-prefixes),
  "apk_only":[{"name":row[0],"clip":row[1],"order":row[2],"rule":row[3],"fingerprint":h[:12]} for row,h in zip(apk_rows,full) if h[:12] not in uploaded],
  "all_uploaded_rules_exact":hashlib.sha256("\n".join(sorted(full)).encode()).hexdigest()=="ed7df988a89e1f1eb50d3dedd15263988740f827bb9039ae226ce3b5d82a25ab",
  "export_matches_apk":native==exported,
  "export_missing":list((native-exported).elements()),"export_extra":list((exported-native).elements()),
  "scope":"XML and exported Rust input only; not live selector or playback coverage",
 }
 (root/"analysis").mkdir(exist_ok=True)
 (root/"analysis/uploaded_frameshift_comparison.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
 print("RF_UPLOADED_FRAMESHIFT_COMPARISON",json.dumps(report,ensure_ascii=False,separators=(",",":")),flush=True)

def write_explicit_move_priorities(root):
 # Exact APK XML already pinned by apply_original_stick.py. Preserve
 # every direct movement row with its explicit priority or absence.
 import hashlib
 import xml.etree.ElementTree as ET
 moves=root/"source_data/config/animations/moves.xml"
 assert hashlib.sha256(moves.read_bytes()).hexdigest()=="9fdcce0387db79376ca8506663f1f6de76cd07568e142ff3a9c2596b8c645d14"
 tree=ET.parse(moves).getroot()
 rows={}
 for move in tree.findall("./Moves/Move"):
  name=move.get("Name")
  if not name:continue
  raw=move.get("Priority")
  rows.setdefault(name,[]).append(int(raw) if raw is not None else None)
 assert len(rows)>1000
 for name,priority in [("LaidoKatanaDoubleSlash",115),("LaidoKatanaSuperSlash",130),("ThrowForward",220)]:
  assert priority in rows.get(name,[]),(name,rows.get(name))
 target=root/"assets/data/original_explicit_move_priorities.json"
 target.parent.mkdir(parents=True,exist_ok=True)
 target.write_text(json.dumps(rows,ensure_ascii=False,separators=(",",":")),encoding="utf-8")
 print("RF_EXPLICIT_MOVE_PRIORITY_ROWS",sum(map(len,rows.values())),flush=True)
 # Preserve original declaration identity, ordered references and nested
 # XML. Do not combine inherited locks or assign precedence during export.
 def node_json(node):
  return {"tag":node.tag,"attrs":dict(node.attrib),"children":[node_json(c) for c in node]}
 def declarations(nodes):
  result={}
  for order,node in enumerate(nodes):
   name=node.get("Name")
   if not name:continue
   result.setdefault(name,[]).append({
    "order":order,"name":name,
    "priority":int(node.get("Priority")) if node.get("Priority") is not None else None,
    "no_animation":node.get("NoAnimation"),
    "attrs":dict(node.attrib),
    "child_tags":[c.tag for c in node],
    "templates":[v for v in node.get("Template","").split("|") if v],
    "blocks":[node_json(c) for c in node if c.tag in ("Conditions","Locks","Events")],
    "transitions":[node_json(c) for c in node if c.tag in ("Transitions","Transition")],
   })
  return result
 table={"moves":declarations(tree.findall("./Moves/Move")),"templates":declarations(tree.iter("Template"))}
 audit_uploaded_frame_shifts(root,tree,table)
 # All four explicitly authored NoAnimation rows in the pinned APK.
 # Keep their actual Actions/Align/SetDirection XML for the later slot
 # consumer; do not silently map these to animated host Moves.
 side_rows=[]
 for order,node in enumerate(tree.findall("./Moves/Move")):
  if node.get("NoAnimation")!="1":continue
  side_rows.append({"order":order,"name":node.get("Name"),"attrs":dict(node.attrib),
    "blocks":[node_json(c) for c in node]})
 assert [(r["order"],r["name"]) for r in side_rows]==[(1173,"WaspFlyHintsOn_PvP"),(1174,"WaspFlyHintsOff_PvP"),(1179,"TeleportationHintOn_PvP"),(1180,"TeleportationHintOff_PvP")]
 assert all(any(c["tag"]=="BattleType" and c["attrs"].get("Value")=="FightPVP"
     for block in r["blocks"] if block["tag"]=="Conditions" for c in block["children"]) for r in side_rows)
 target.with_name("original_no_animation_rows.json").write_text(json.dumps(side_rows,ensure_ascii=False,separators=(",",":")),encoding="utf-8")
 assert "LaidoKatanaDoubleSlash" in table["moves"]
 assert "AxeKick" in table["moves"]
 for row in table["moves"]["AxeKick"]:
  print("RF_AXE_KICK_TRANSITIONS",json.dumps({"order":row["order"],"attrs":row["attrs"],"transitions":row["transitions"]},ensure_ascii=True,separators=(",",":")),flush=True)
 assert all(t in table["templates"] for t in ("1key","2key","3key","Weapon","Controlled"))
 target.with_name("original_weapon_template_declarations.json").write_text(json.dumps(table,ensure_ascii=False,separators=(",",":")),encoding="utf-8")
 print("RF_WEAPON_TEMPLATE_DECLARATIONS",sum(map(len,table["templates"].values())),flush=True)


# User-supplied LOCATIONS_DOJO archive (dojo_new_params and dojo atlas).
# Reuse the already downloaded original APK only after byte verification.
# An optional RF_DOJO_NEW_BUNDLE permits supplying the identical UnityFS
# bundle separately. Never silently substitute unrelated dojo scenery.
DOJO_NEW_BUNDLE_SHA="85654fe79c29a5c67f8bbb2b7b151bdd50dfb63a3e9a3f9dddc89f3a03a31e2c"
DOJO_NEW_XML_SHA="9c00f5727a6c2a55086ef259921605adb2372949b21f1297457f2caff7239fda"
DOJO_NEW_ATLAS_SHA="0a030222f2a433bbe517b47e112947e4ac305d18c5f00304667f0ec87c162569"
DOJO_NEW_ATLAS_RGBA_SHA="c535602073a4da49ffb3360be59318fe496945ee8cdd2b40dcf1b0f0ba31008c"
# Lossless source XML from the supplied archive, including BOM and CRLF.
DOJO_NEW_XML_ZLIB="eNq9l91u2jAUx6+ZtHeIcg/YjvMlhVZT1WmVuhWtVbtdWYYYyGRilpi1PFsv9kh7hdkOBRNYSQsdN+TDPv/fOT4+x/nz+Ds5fZhy5xcrykzkPRd2gOuwfCjSLB/33LkctSP39OT9u+SrENI5E1wUPRc8APNznTvKec+N1NVHLvQrfXmXpXKibMWBuvnEsvFE9lxf3Sg7reSSLljh3CxmTA1R8+hQGpsd7DofJKdlz03FD+E610PKDQU0E1vJxZSOmfNNjXWd7z0Xqb8zNb78QqfKFgEA+mQwtvS9wNKHyHW6hqBrEJ6H8RvDIN/QQAC3cDCZinkuaZaXK6oAW1CeD14CFTSnaiOvwtJ4NSyPSDadcbZm0rF5YkI4fCsmr7OMVRBvQSEyKLJ0vIby/XANBYMXrV7UnCmqkPygsx0oSGTBGKF5SrjmWLFhYAXM82BzNnh4kgOid90x0rw5TBtDf7l4bRjiOhOICafTGeFstA4SBLG1gAgvuSyrGAVro1vhB1FltNgIfc3qi9Iibp6rgd4FOlVDsJ0YAJKxIJIOrD2EkZUSobcHC9mLUEl/Finj5W3G7tWoPteD+6LMpKrLmidWibD5VIctVkLnOZsurKFxWH9oAgzBERPjOtMF5Hw0YkNpwoXC1Ur6HU8nYWW0nw3lvFBhWl5ciiGVptVwdcU3Imu8I3hdloDdP1Dc8VSSGP1WclPQvJzRQvWqhXM1GpVM6i1TvW0lfZHl0umzIhOp7mrKoVvK50oEK8xzWjJN+pSRWxNMoVpOCFcT/j0eWQJ+EwG0RyDp2g5WMe/aQd8qY3FQ1Qvk1fJVryAZ6e5M0Cq0yLdrhq7G9c5e36vtAIP9CvAQBS/Cb+wDRNHb+tBI4BAXGsXoEA8aLfMhHjTK1IPyCFYetBHYqTCb58MJGdAxmQiesmIl5UGr3kBdKPZrxaAS22zTug+Se7tLh7hjWpx9HN5vfrd10xBr5iNVHONG5o97LlBtJdqBOMseGLdW0Rx0n+CinXAX5dWM/pzbZdDaV/9HZpk46lzyrMzmlw0Gr9Tx0PPeIGA3QPRambZX+wY4js46j5Ku/jg8+Qu0fu1U"

def dojo_new_xml():
 import base64,zlib,hashlib
 raw=zlib.decompress(base64.b64decode(DOJO_NEW_XML_ZLIB))
 assert hashlib.sha256(raw).hexdigest()==DOJO_NEW_XML_SHA
 return raw
DOJO_NEW_TEXTURE_OBJECT_SHA="246cd56f479dd1b3248ae857a34b6ce123fe2d8fb8c6b394bbf2ffc2ec135ec7"
DOJO_NEW_RECTS={
 "_0001_go_table":(810,1974,422,73),"_0008_lamp_right":(1,1866,109,122),
 "_0009_lamp_left":(113,1864,109,124),"_0010_Wall":(1,679,1936,512),
 "_0011_tree_and_light":(1,1498,402,331),"_0012_bridge":(544,1809,557,162),
 "_0013_temple":(1104,1681,612,247),"_0014_mountains":(406,1456,646,350),
 "_0015_bg":(1,164,1936,512),"dojo_floor_1":(292,1983,256,64),
 "dojo_floor_2":(551,1983,256,64),"dojo_punch_bag_holder":(225,1832,316,148),
 "layer_4":(1055,1194,504,484),"left_wall":(1719,1416,80,512),
 "pixel_1":(1,2046,1,1),"right_wall":(1802,1416,79,512),
}


def dojo_new_opaque_rects(alpha):
 # Exact disjoint opaque texel rectangles. Merge equal horizontal
 # runs vertically; never turn partly transparent art into a solid quad.
 w,h=alpha.size
 raw=alpha.tobytes()
 active={};out=[]
 for y in range(h+1):
  runs=set()
  if y<h:
   row=raw[y*w:(y+1)*w];x=0
   while x<w:
    if row[x]!=255:x+=1;continue
    start=x;x+=1
    while x<w and row[x]==255:x+=1
    runs.add((start,x))
  for x0,x1 in sorted(active.keys()-runs):
   out.append([x0/w,active[(x0,x1)]/h,x1/w,y/h])
  active={k:active.get(k,y) for k in sorted(runs)}
 return out

# Temporary visual switch. Keep all original particle descriptors and assets.
DOJO_LEAVES_ENABLED=False

def dojo_floor_span(rows):
 # Eight source images share one layer, tint and transform. Reject any
 # source change rather than silently stretching or painting over gaps.
 assert len(rows)==8
 ordered=sorted(rows,key=lambda row:float(row["source_xml"]["X"]))
 first=ordered[0]
 for i,row in enumerate(ordered):
  a=row["source_xml"]
  assert row["name"]==("dojo_floor_2" if i%2==0 else "dojo_floor_1")
  assert float(a["X"])==-896.+256.*i and float(a["Y"])==223.5
  assert float(a["Width"])==256. and float(a["Height"])==59.
  assert row["source_layer"]==first["source_layer"] and row["native_layer"]==first["native_layer"]
  assert row["tint"]==first["tint"] and row["front"] and not row["transparency"]
 return ordered

def merge_dojo_floor(layers,A,out):
 from PIL import Image
 ordered=dojo_floor_span([r for r in layers if r["name"] in ("dojo_floor_1","dojo_floor_2")])
 # Copy exact atlas texels in XML order into one GPU texture; one UI node
 # receives the camera transform and pixel rounding for the entire floor.
 strip=Image.new("RGBA",(2048,64))
 for i,row in enumerate(ordered):
  with Image.open(A/row["file"]) as source:
   assert source.size==(256,64)
   strip.paste(source.convert("RGBA"),(i*256,0))
 target=out/"dojo_floor_continuous.png";strip.save(target)
 first=ordered[0]
 merged=dict(first,name="dojo_floor_continuous",file=str(target.relative_to(A)),
  rect=[first["rect"][0],first["rect"][1],sum(row["rect"][2] for row in ordered),first["rect"][3]],
  source_xml=dict(first["source_xml"],X="0",Width="2048",ClassName="dojo_floor_continuous"),
  source_tiles=[row["source_xml"] for row in ordered])
 return [merged if row is first else row for row in layers if row is first or row not in ordered]

def install_dojo_new_soft_depth(root,layers):
 from PIL import Image
 A=root/"assets";D=A/"data"
 # The retained autumn particles are inserted after the two lamps in
 # source layer 6. Define that layer as local zero in the experimental
 # relative-eye bridge. The recovered constructor advances -3 per layer
 # and -0.01 per picture. This is not a native dojo_new emitter placement.
 leaf_layer=6;rows=[];masks={};counts={}
 for layer in layers:
  li=layer["source_layer"];index=layer["source_index"]
  # Animated transparency / partial-alpha pictures cannot be opaque
  # depth writers. In every other picture use actual alpha=255 pixels.
  if layer["transparency"] or layer["tint"][3]!=1.:continue
  name=layer["name"]
  if name not in masks:
   if layer["file"] is None:
    assert name=="pixel_1"
    masks[name]=[[0.,0.,1.,1.]]
   else:
    with Image.open(A/layer["file"]) as im:
     masks[name]=dojo_new_opaque_rects(im.convert("RGBA").getchannel("A"))
  rects=masks[name]
  if not rects:continue
  rows.append({"layer":li,"index":index,"name":name,
   "local_z":-3.*(li-leaf_layer)-0.01*index,"rects":rects})
  counts[name]=len(rects)
 assert rows and sum(len(r["rects"]) for r in rows)*6<3_000_000
 assert not any(r["name"]=="layer_4" for r in rows)
 assert all(r["rects"] for r in rows if r["name"]=="_0010_Wall")
 manifest={"objects":rows,"leaf_layer":leaf_layer,"experimental":True,
  "alpha_rule":"exact opaque texels only; animated transparency excluded",
  "depth_policy":"relative scene layer proxy using recovered constructor increments; native camera/material assignment unverified",
  "rect_counts":counts}
 (D/"dojo_new_home_depth.json").write_text(json.dumps(manifest,separators=(",",":")),encoding="utf-8")
 p=root/"src/autumn_leaf_depth.rs";rust=p.read_text(encoding="utf-8")
 start=rust.index("fn update_home_opaque_geometry(")
 end=rust.index("#[cfg(test)]mod home_clip_geometry_tests",start)
 rust=rust[:start]+r'''
#[derive(Deserialize)]
struct DojoNewDepthObject{
    layer:usize,index:usize,name:String,local_z:f32,rects:Vec<[f32;4]>,
}
#[derive(Deserialize)]
struct DojoNewDepthSource{
    experimental:bool,leaf_layer:usize,objects:Vec<DojoNewDepthObject>,
}
fn dojo_new_depth_source()->&'static DojoNewDepthSource{
    static DATA:std::sync::OnceLock<DojoNewDepthSource>=std::sync::OnceLock::new();
    DATA.get_or_init(||serde_json::from_str(include_str!("../assets/data/dojo_new_home_depth.json")).expect("dojo_new opaque source masks"))
}
/// The exact opaque-texel regions are normalized to the live UI node,
/// not an independent viewport or a guessed rectangle over the sprite.
fn dojo_new_mask_quad(rect:[f32;4],size:Vec2,transform:&GlobalTransform,screen:UVec2,z:f32)->Option<[[f32;3];6]>{
    let [x0,y0,x1,y1]=rect;
    if !rect.iter().all(|v|v.is_finite()&&(0. ..=1.).contains(v))||x1<=x0||y1<=y0||
        !size.is_finite()||size.min_element()<=0.||screen.x==0||screen.y==0||
        !z.is_finite()||!(0. ..=1.).contains(&z){return None}
    let corners=[[x0,y0],[x1,y0],[x0,y1],[x1,y1]];
    let mut clip=[[0.;3];4];
    for (i,[x,y]) in corners.into_iter().enumerate(){
        let point=transform.transform_point(Vec3::new((x-0.5)*size.x,(y-0.5)*size.y,0.));
        if !point.is_finite(){return None}
        clip[i]=[2.*point.x/screen.x as f32-1.,1.-2.*point.y/screen.y as f32,z];
    }
    Some([clip[0],clip[2],clip[1],clip[1],clip[2],clip[3]])
}
/// Original orange leaf shader with an experimental GPU depth pass
/// generated from the current dojo_new scene. Keep original red leaves
/// on their normal material; all four emitters remain simulated.
fn update_home_opaque_geometry(
    quality:Res<OriginalQualitySelection>,
    caps:Res<LeafGpuCapabilities>,
    session:Res<crate::campaign::Session>,mut frame:ResMut<HomeDepthFrame>,
    windows:Query<&Window,With<bevy::window::PrimaryWindow>>,
    mut images:ResMut<Assets<Image>>,
    decorations:Query<(&crate::original_dojo::HomeDepthDecoration,&ComputedNode,&GlobalTransform,&InheritedVisibility)>,
    leaves:Query<(&crate::original_dojo::DojoLeaf,&Visibility)>,
){
    if !crate::original_dojo::DOJO_LEAVES_ENABLED||session.screen!=crate::campaign::Screen::Home{
        *frame=HomeDepthFrame::default();return;
    }
    let source=dojo_new_depth_source();
    let Ok(window)=windows.single()else{*frame=HomeDepthFrame::default();return;};
    let size=UVec2::new(window.physical_width(),window.physical_height());
    if !caps.supports(size,1,false)||(!quality.soft_requested()&&!source.experimental){
        *frame=HomeDepthFrame::default();return;
    }
    // Never publish the old autumn absolute-depth contract for new art.
    frame.capture=None;frame.particle_eye.clear();frame.opaque_clip_triangles.clear();
    frame.source_opaque_verified=false;frame.source_eye_units_verified=false;
    let Some(inv)=source_inv_fade().filter(|v|v.is_finite()&&*v>0.)else{frame.port_layers.clear();return;};
    let mut opaque=Vec::new();
    for row in &source.objects{
        let mut candidates=decorations.iter().filter(|(d,_,_,_)|(d.layer,d.index)==(row.layer,row.index));
        let Some((_,node,tr,visible))=candidates.next()else{continue;};
        if candidates.next().is_some()||!visible.get()||!row.local_z.is_finite(){continue;}
        opaque.push((node.size(),*tr,row.local_z,row.rects.as_slice()));
    }
    if opaque.is_empty(){frame.port_layers.clear();return;}
    for layer_id in [0usize,1]{
        let particles:HashMap<_,_>=leaves.iter().filter_map(|(leaf,vis)|{
            let key=leaf.source_slot();let z=leaf.source_z();
            (key.0==layer_id&&key.1==2&&*vis!=Visibility::Hidden&&z.is_finite()).then_some((key,z))
        }).collect();
        if particles.is_empty(){frame.port_layers.remove(&layer_id);continue;}
        let mut near=f32::INFINITY;let mut far=f32::NEG_INFINITY;
        for z in particles.values().copied().chain(opaque.iter().map(|r|r.2)){
            near=near.min(z);far=far.max(z);
        }
        near-=1./inv;far+=1./inv;
        if !near.is_finite()||!far.is_finite()||far<=near{frame.port_layers.remove(&layer_id);continue;}
        let mut triangles=Vec::new();
        for &(extent,tr,z,rects) in &opaque{
            for &rect in rects{
                if let Some(quad)=dojo_new_mask_quad(rect,extent,&tr,size,(far-z)/(far-near)){
                    triangles.extend(quad);
                }
            }
        }
        if triangles.is_empty()||!valid_opaque_triangles(&triangles){frame.port_layers.remove(&layer_id);continue;}
        let image=match frame.port_layers.get(&layer_id).filter(|r|r.capture.size==size){
            Some(old)=>old.capture.image.clone(),
            None=>match allocate_depth_copy(size,&mut images){Some(h)=>h,None=>{frame.port_layers.remove(&layer_id);continue;}},
        };
        frame.port_layers.insert(layer_id,HomeLocalDepth{
            capture:LeafDepthCapture{image,size,eye_at_zero:far,eye_at_one:near,runtime_soft:true,camera_verified:false},
            triangles,particles,
        });
    }
}
#[cfg(test)]mod dojo_new_soft_depth_tests{
    use super::*;
    #[test]fn masks_use_actual_subrectangle_not_whole_sprite(){
        let t=GlobalTransform::from(Transform::from_xyz(100.,50.,0.));
        let extent=Vec2::new(200.,100.);let screen=UVec2::new(200,100);
        let full=dojo_new_mask_quad([0.,0.,1.,1.],extent,&t,screen,0.5).unwrap();
        assert_eq!(full,home_clip_quad(extent,&t,screen,0.5).unwrap());
        let part=dojo_new_mask_quad([0.25,0.25,0.75,0.75],extent,&t,screen,0.5).unwrap();
        assert_eq!(part[0],[-0.5,0.5,0.5]);assert_eq!(part[5],[0.5,-0.5,0.5]);
        assert!(dojo_new_mask_quad([0.,0.,0.,1.],extent,&t,screen,0.5).is_none());
    }
    #[test]fn source_masks_keep_openings_and_exclude_translucent_effect(){
        let src=dojo_new_depth_source();
        assert!(src.experimental);assert_eq!(src.leaf_layer,6);
        assert!(src.objects.iter().all(|r|r.name!="layer_4"));
        let wall=src.objects.iter().find(|r|r.name=="_0010_Wall").unwrap();
        assert!(wall.rects.len()>1);
        let area:f32=wall.rects.iter().map(|r|(r[2]-r[0])*(r[3]-r[1])).sum();
        assert!(area>0.&&area<1.);
        assert_eq!(src.objects.iter().filter(|r|r.name=="dojo_floor_continuous").count(),1);
    }
}
''' +rust[end:]
 p.write_text(rust,encoding="utf-8")
 print("RF_DOJO_NEW_SOFT_DEPTH",json.dumps({"objects":len(rows),"rect_counts":counts}),flush=True)

def install_dojo_new_home(root):
 import hashlib,struct,zipfile,xml.etree.ElementTree as ET
 from PIL import Image
 def sha(raw):return hashlib.sha256(raw).hexdigest()
 sys.path.insert(0,str(root/"tools"))
 from probe import unpack
 from serial import objects
 from import_apk import named
 from import_ui import texture
 def read(p):return json.loads(p.read_text(encoding="utf-8"))
 def save(p,data):p.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding="utf-8")
 A=root/"assets";D=A/"data"
 # The two original files already present in GitHub build inputs are
 # checked by their contents, not by an assumed archive name.
 def recover(raw):
  entries=unpack(raw)
  resources={k.decode().split("/")[-1]:v for k,v in entries if k.endswith((b".resS",b".resource"))}
  for cab,serialized in entries:
   if cab.endswith((b".resS",b".resource")):continue
   for pid,cl,data in objects(serialized):
    if cl!=28 or named(data)[0]!="dojo":continue
    exact=sha(data)==DOJO_NEW_TEXTURE_OBJECT_SHA and any(
     len(v)>=32505856+4194304 and sha(v[32505856:32505856+4194304])==DOJO_NEW_ATLAS_SHA for v in resources.values())
    try:atlas,_=texture(data,resources)
    except (ValueError,AssertionError,struct.error,KeyError):continue
    atlas=atlas.convert("RGBA")
    if atlas.size==(2048,2048) and (exact or sha(atlas.tobytes())==DOJO_NEW_ATLAS_RGBA_SHA):
     return atlas
  return None
 supplied=os.environ.get("RF_DOJO_NEW_BUNDLE")
 recovered=None;origin=None
 if supplied:
  raw=Path(supplied).read_bytes()
  assert sha(raw)==DOJO_NEW_BUNDLE_SHA,"Not the user-supplied LOCATIONS_DOJO"
  recovered=recover(raw);origin="RF_DOJO_NEW_BUNDLE"
 else:
  apk=Path(os.environ["RF_ORIGINAL_APK"])
  if apk.is_dir():
   choices=sorted(apk.glob("*.apk"));assert len(choices)==1;apk=choices[0]
  with zipfile.ZipFile(apk) as z:
   candidates=[n for n in z.namelist() if n.rsplit("/",1)[-1].lower().split(".")[0]=="locations_dojo"]
   catalog=root/"analysis/bundle_catalog.json"
   if catalog.is_file():
    for row in read(catalog):
     if "dojo" in row.get("textures",[]) and row["name"] in z.namelist() and row["name"] not in candidates:
      candidates.append(row["name"])
   for name in candidates:
    raw=z.read(name)
    recovered=recover(raw)
    if recovered is not None:origin=name;break
 assert recovered is not None, "Exact dojo_new source absent from original APK; supply the verified LOCATIONS_DOJO bundle via RF_DOJO_NEW_BUNDLE"
 atlas=recovered
 xml=dojo_new_xml()
 source=ET.fromstring(xml)
 W,H,floor,wall=(float(source.get(k)) for k in ("Width","Height","Floor","Wall"))
 assert (W,H,floor,wall)==(1960.,560.,80.,80.)
 viewer=dict(source.find("./Layer/ModelsViewer").attrib)
 assert (float(viewer["PlayerPositionX"]),float(viewer["EnemyPositionX"]))==(690.,973.)
 out=A/"original_dojo_new_home";out.mkdir(exist_ok=True)
 files={}
 for name,(x,y,w,h) in DOJO_NEW_RECTS.items():
  if name=="pixel_1":continue
  crop=atlas.crop((x,atlas.height-y-h,x+w,atlas.height-y))
  target=out/(name+".png");crop.save(target)
  files[name]=str(target.relative_to(A))
 def rgb(s):
  v=int(s,16);return [(v>>i&255)/255 for i in (16,8,0)]
 layers=[];front=False
 for li,l in enumerate(source.findall("Layer")):
  if l.get("Type")=="2":front=True;continue
  assert l.get("Atlas")=="dojo"
  for ei,e in enumerate(l):
   if e.tag not in ("Image","SimpleEffect"):continue
   name=e.get("ClassName");assert name in DOJO_NEW_RECTS
   x,y,w,h=(float(e.get(k)) for k in ("X","Y","Width","Height"))
   tint=rgb(e.get("Color","0xffffff"))+[1.]
   curve=e.find("Transparency")
   points=[] if curve is None else [[float(p.get(k)) for k in ("Period","Value","Ease")] for p in curve.findall("Point")]
   if points:tint[3]=points[-1][1]/100.
   factor=float(l.get("Factor"))
   layers.append({"name":name,"file":files.get(name),"rect":[(W/2+x-w/2)/W,(H/2+y-h/2)/H,w/W,h/H],
    "tint":tint,"front":front,"transparency":points,"factor":factor,
    "source_xml":dict(e.attrib),"source_layer":li,"source_index":ei,
    "native_layer":{"factor":factor,"scaling":l.get("Scaling")=="1"}})
 assert len(layers)==26 and sum(not row["front"] for row in layers)==9
 layers=merge_dojo_floor(layers,A,out)
 assert len(layers)==19 and sum(not row["front"] for row in layers)==9
 autumn=read(D/"autumn_dojo_ui.json")
 # Keep all four recovered leaf emitters, source mesh/texture references,
 # seeds, particle rates, sizes, lifetimes and independent parallax.
 leaves=autumn["leaves"];assert len(leaves)==4 and sum(e["count"] for e in leaves)==64
 assert all((A/e["file"]).is_file() for e in leaves)
 camera=dict(autumn["camera"]);camera["center_x"]=(float(viewer["PlayerPositionX"])+float(viewer["EnemyPositionX"]))/2.
 home={"world":[W,H],"floor":floor,"player_x":float(viewer["PlayerPositionX"]),
  "viewer":viewer,"color":rgb(source.get("Color")),"layers":layers,"leaves":leaves,"camera":camera}
 save(D/"dojo_new_home_ui.json",home)
 # Home only: the separate legacy practice arena and Shop retain their
 # original resources and previously verified autumn particle simulation.
 physical=D/"original_physical_arenas.json";bounds=read(physical)
 bounds["dojo_new_home"]={"width":W,"wall":wall,"floor":floor,"source":"LOCATIONS_DOJO/dojo_new_params.xml","sha256":DOJO_NEW_XML_SHA}
 save(physical,bounds)
 p=root/"src/core.rs";rust=p.read_text(encoding="utf-8")
 rust=rep(rust,'physics::set_physical_arena(a,"autumn");physics::capture(a,lib);','physics::set_physical_arena(a,"dojo_new_home");physics::capture(a,lib);')
 rust=rep(rust,'crate::original_physical_arena::bounds("autumn").and_then(|bounds|crate::original_training_bag::Bag::new_live','crate::original_physical_arena::bounds("dojo_new_home").and_then(|bounds|crate::original_training_bag::Bag::new_live')
 p.write_text(rust,encoding="utf-8")
 p=root/"src/original_dojo.rs";rust=p.read_text(encoding="utf-8")
 old='fn data()->&\'static Dojo{static D:OnceLock<Dojo>=OnceLock::new();D.get_or_init(||serde_json::from_str(include_str!("../assets/data/autumn_dojo_ui.json")).expect("source autumn dojo"))}'
 new=old.replace("autumn_dojo_ui.json","dojo_new_home_ui.json").replace("source autumn dojo","source dojo_new home")
 rust=rep(rust,old,new)
 rust+='\n pub(crate) const DOJO_LEAVES_ENABLED:bool='+str(DOJO_LEAVES_ENABLED).lower()+';\n'
 rust=rep(rust,'background_order(d,preview.is_some())','background_order(d,preview.is_some()&&DOJO_LEAVES_ENABLED)')
 # Draw leaves in the interior, after the wall/lamp scenery and before
 # the actor and foreground. The ordering keys are independent of the
 # original emitter IDs consumed by the fixed-tick particle sampler.
 rust=rep(rust,'order.extend(d.leaves.iter().map(|e|(e.layer,e.index,None,Some(e))));',
  'order.extend(d.leaves.iter().map(|e|(6,2+e.layer*2+e.index,None,Some(e))));')
 rust=rep(rust,'assert_eq!(d.layers.len(),16);assert_eq!(shop_data().layers.len(),18);',
  'assert_eq!(d.layers.len(),19);assert_eq!(shop_data().layers.len(),18);')
 rust=rep(rust,'assert_eq!(d.world,[1936.,512.]);assert_eq!(d.floor,80.);assert_eq!(d.player_x,868.);',
  'assert_eq!(d.world,[1960.,560.]);assert_eq!(d.floor,80.);assert_eq!(d.player_x,690.);')
 rust=rep(rust,'p.factor==0.1&&!p.scaling','p.factor==0.4&&p.scaling')
 rust=rep(rust,'p.factor==0.4&&!p.scaling','p.factor==0.5&&p.scaling')
 rust=rep(rust,'p.factor==1.&&p.scaling)));\n  assert!(shop_data()','p.factor==0.65&&p.scaling)));\n  assert!(shop_data()')
 # dojo_new is 560 units high, not autumn's 512. The native vertical
 # projection is already driven by d.world and d.floor; its old autumn
 # regression oracle must not be used for the selected Home location.
 rust=rep(rust,'  assert!((far[1]-(0.5+(r[1]-0.5)*0.8+22./(d.world[1]*f.scale))).abs()<0.00001);',
 '''  assert_eq!(d.world,[1960.,560.]);assert_eq!(d.floor,80.);
   assert_eq!(p.vertical_offset,100.);
   assert_eq!(native_camera::layer_y(p,f),-25.);
   assert!((far[1]-(0.5+(r[1]-0.5)*0.8+25./(d.world[1]*f.scale))).abs()<0.00001);''')
 rust+=r'''
#[cfg(test)]mod dojo_new_parallax_tests{
 use super::*;
 fn close(a:f32,b:f32){assert!((a-b).abs()<0.002,"{a} != {b}");}
 #[test]fn authored_layers_move_by_their_own_factor_at_each_zoom(){
  let d=data();
  for (index,factor) in [(0,0.4),(1,0.5),(3,0.65)]{
   let rows:Vec<_>=d.layers.iter().filter(|l|l.source_layer==index).collect();
   assert!(!rows.is_empty(),"source layer {index} missing");
   assert!(rows.iter().all(|l|l.native_layer.is_some_and(|p|p.factor==factor&&p.scaling)));
  }
  for (w,h) in [(1920.,1080.),(2400.,1080.),(960.,720.)]{
   let (p,_)=home_frame(w,h,d).unwrap();
   for scale in [0.8,1.,1.25]{
    let neutral=native_camera::Frame{scale,offset_x:0.};
    let moved=native_camera::Frame{scale,offset_x:100.};
    let reversed=native_camera::Frame{scale,offset_x:-100.};
    for art in &d.layers{
     let l=art.native_layer.expect("dojo_new source layer transform");
     let r=art.rect;
     let a=layer_rect(r,d.world,p,neutral,l);
     let b=layer_rect(r,d.world,p,moved,l);
     let c=layer_rect(r,d.world,p,reversed,l);
     close((b[0]-a[0])*d.world[0]*scale,100.*l.factor);
     close((c[0]-a[0])*d.world[0]*scale,-100.*l.factor);
     close(b[1],a[1]);close(c[1],a[1]);
     let ratio=if l.scaling{1.}else{1./scale};
     close(b[2],r[2]*ratio);close(b[3],r[3]*ratio);
    }
    // All four retained autumn emitters use dojo_new's current world
    // projection while keeping their own original non-scaling factors.
    for leaf in &d.leaves{
     let l=NativeLayer{factor:leaf.factor,scaling:false};
     let r=[0.25,0.25,0.04,0.04];
     let a=layer_rect(r,d.world,p,neutral,l);
     let b=layer_rect(r,d.world,p,moved,l);
     close((b[0]-a[0])*d.world[0]*scale,100.*leaf.factor);
     close(b[2]*scale,r[2]);close(b[3]*scale,r[3]);
     let expected_y=0.5+(r[1]-0.5)/scale-
       native_camera::layer_y(p,moved)/(d.world[1]*scale);
     close(b[1],expected_y);
    }
   }
  }
 }
}
'''

 # Existing Home depth proxies describe old autumn wall geometry, not
 # dojo_new. Keep visible normal leaves; never apply stale occlusion.
 rust+='\n#[cfg(test)]mod dojo_new_home_tests{\n use super::*;\n #[test]fn selected_home_keeps_original_leaf_emitters_and_new_bounds(){\n let d=data();assert_eq!(d.world,[1960.,560.]);assert_eq!(d.player_x,690.);assert_eq!(d.viewer.enemy_x,973.);\n assert_eq!(crate::original_physical_arena::bounds("dojo_new_home"),Some([-900.,900.]));\n assert_eq!(home_spawn_x(),-290.);assert_eq!(home_bag_spawn_x(),-7.);\n assert_eq!(d.leaves.len(),4);assert_eq!(d.leaves.iter().map(|e|e.count).sum::<usize>(),64);\n assert_eq!(d.layers.iter().filter(|l|l.front).count(),10);\n let floors:Vec<_>=d.layers.iter().filter(|l|l.file.as_deref().is_some_and(|p|p.contains("dojo_floor_"))).collect();\n assert_eq!(floors.len(),1);let f=floors[0];assert!((f.rect[2]*d.world[0]-2048.).abs()<0.01);\n assert!((f.rect[3]*d.world[1]-59.).abs()<0.01);\n assert!(f.native_layer.is_some_and(|l|l.factor==1.&&l.scaling));\n assert!(background_order(d,DOJO_LEAVES_ENABLED).iter().all(|r|r.3.is_none()));\n assert!(shop_data().leaves.is_empty());\n }\n}\n'
 p.write_text(rust,encoding="utf-8")
 # Disable the legacy autumn dojo leaf renderer and its separate clock,
 # without touching any other arena particles or the original assets.
 live=root/"src/live_arenas.rs";code=live.read_text(encoding="utf-8")
 code=rep(code,'if requested=="autumn"&&autumn_leaf_name(&o.name){',
  'if requested=="autumn"&&autumn_leaf_name(&o.name){\n                        if !crate::original_dojo::DOJO_LEAVES_ENABLED{false}else')
 # Wrap the existing original leaf sample expression (one call).
 import re
 code,n=re.subn(r'(if !crate::original_dojo::DOJO_LEAVES_ENABLED\{false\}else)(\s*)(autumn_leaf_particle\([^\n]+\))',r'\1{\2\3}',code)
 assert n==1,"autumn leaf visibility gate"
 code=rep(code,'if !quality.particles_allowed(){\n  clock.home_ticks=0;',
  'if !crate::original_dojo::DOJO_LEAVES_ENABLED||!quality.particles_allowed(){\n  clock.home_ticks=0;')
 live.write_text(code,encoding="utf-8")
 install_dojo_new_soft_depth(root,layers)
 depth=root/"src/autumn_leaf_depth.rs";code=depth.read_text(encoding="utf-8")
 code=rep(code,'let active=autumn_practice(&session);','let active=crate::original_dojo::DOJO_LEAVES_ENABLED&&autumn_practice(&session);')
 code=rep(code,'if autumn_practice(&session)&&state.geometry.is_some(){','if crate::original_dojo::DOJO_LEAVES_ENABLED&&autumn_practice(&session)&&state.geometry.is_some(){')
 depth.write_text(code,encoding="utf-8")
 save(root/"analysis/dojo_new_home_source.json",{"source":origin,"xml_sha256":DOJO_NEW_XML_SHA,
  "atlas_sha256":DOJO_NEW_ATLAS_SHA,"sprite_rects":DOJO_NEW_RECTS,"world":[W,H],"floor":floor,"wall":wall,
  "leaf_emitters":leaves,"leaves_enabled":DOJO_LEAVES_ENABLED,"floor_render_nodes":1,"home_only":True,"shop_unchanged":True,
  "depth_policy":"dojo_new exact opaque texel masks retained; leaf render passes temporarily disabled"})
 print("RF_DOJO_NEW_HOME: 26 original art objects, 19 render nodes, continuous floor, leaf effects disabled",flush=True)


def smooth_stance_physics(s):
 # Mark only the turn bridge; ordinary non-idle motion blends retain
 # their original root and loop handling.
 s=rep(s,"pub struct MotionState{","pub struct MotionState{completed_attack_handoff:bool,turn_handoff:Option<NativeTurnHandoff>,turn_pair_swap:bool,double_jump_rebind_flex:bool,movement_followup_ticks:u8,post_dash_step_ticks:u8,")
 # Native Regular, paired and physical stand-up paths remain authoritative.
 # The legacy idle handoff used a capped (sometimes zero) destination
 # MidFrames value and restarted whenever the looping idle tick wrapped.
 # Apply the original destination interval where available, with an explicit
 # host-only minimum for unsupported entries. No extra gameplay lock/tick.
 s=rep(s,"let mid=motion(a).map(|m|m.midframes).unwrap_or(2).min(6);",
       "let authored_mid=source_move(a).and_then(|name|crate::original_regular_transition::spec(name,source_data_clip(a))).map(|spec|spec.midframes).or_else(||motion(a).map(|m|m.midframes));let mid=motion(a).map(|m|m.midframes).unwrap_or(2).min(6);let stance_ticks=stance_handoff_ticks(authored_mid,a.motion.sampled_action);let stance_origin=Vec2::new(a.x,a.motion.elevation);let turn_clip=source_data_clip(a);let turn_identity=source_move(a).map(|name|if a.anim.action==Move::Idle&&a.motion.facing!=a.facing{source_direction_idle_identity(name,turn_clip).unwrap_or(name)}else{name});let turn_selector=turn_identity.and_then(|name|crate::original_orientation_loop::selector(name,turn_clip));let turn_spec=turn_identity.and_then(|name|crate::original_regular_transition::spec(name,turn_clip));let turn_mid=turn_spec.map(|spec|spec.midframes).or(authored_mid);let melee_base_entry=turn_spec.is_some_and(|spec|crate::combat_timing::weapon_clock_entry(a,lib)==Some(spec.first));let discrete_base_entry=turn_spec.is_some()&&crate::combat_timing::unshifted_source_clock(a,lib);let extended_melee_target=melee_base_entry&&a.anim.source_clock().is_some_and(|c|c.age()<=1)&&extended_melee_bridge_change(a.motion.sampled_action,a.anim.action,true)&&turn_identity.zip(turn_spec).is_some_and(|(name,spec)|standard_melee_fallback_row(name,turn_clip,spec.first)&&!crate::boss::flight(a)&&a.source_skeleton_compatible!=Some(false));")
 s=rep(s,"if regular.is_some(){state.blend=None;}else if changed {state.blend=if state.kinematic.is_some()&&mid>0{Some(Blend::new(old,velocity,mid*RATIO,false,0.))}else{None};}",
       r'''let turning=state.kinematic.is_some()&&state.facing!=a.facing&&matches!(state.facing,1.0|-1.0)&&matches!(a.facing,1.0|-1.0)&&action.free();
 let entering_stance=action==Move::Idle&&(state.sampled_action!=Some(Move::Idle)||state.sampled_source!=source||state.clip!=clip||state.facing!=a.facing);
 let same_turn_identity=state.clip==clip&&state.sampled_action==Some(action)&&state.sampled_source==source&&state.facing==a.facing;
 // Completed movement and ordinary attacks followed by free movement
 // receive immediate input dispatch; this is not a gameplay lock.
 if action.free()&&state.sampled_action.is_some_and(action_followup){
  state.movement_followup_ticks=if state.sampled_action.is_some_and(discrete_movement_followup){u8::MAX}else{6};
 }else if !action.free(){state.movement_followup_ticks=0;}
 else if state.movement_followup_ticks!=u8::MAX{state.movement_followup_ticks=state.movement_followup_ticks.saturating_sub(1);}
 // A new walk stride immediately after a horizontal dash must not
 // introduce another port movement lock before a real melee press.
 // This is a bounded host handoff policy, not a recovered XML interval.
 if action.free()&&state.sampled_action.is_some_and(|m|m.horizontal_dash_name().is_some()||matches!(m,Move::WallDashForward50|Move::WallDashForward100)){
  state.post_dash_step_ticks=18;
 }else if !action.free(){state.post_dash_step_ticks=0;}
 else{state.post_dash_step_ticks=state.post_dash_step_ticks.saturating_sub(1);}
 // Airborne limb velocities and obsolete cloth pins must not be carried
 // into the grounded stance. Only this authored attack uses this bridge.
 let double_jump_landing=entering_stance&&state.sampled_action==Some(Move::DoubleJumpKick);
 // Rebind cloth once at the actual landing, without holding the body.
 state.double_jump_rebind_flex=double_jump_landing;
 // Use the physical history itself, not the clamped release-velocity
 // helper (it discards the original large inter-frame displacements).
 let previous=regular_entry_previous(state);
 let turn_previous=previous.unwrap_or(old);
 // Ordinary grounded walk/stance changes use the recovered source
 // seed kernel when the full Regular controller cannot be prepared.
 // This is a pose bridge only, never a movement admission timer.
 let melee_walk=grounded_melee_walk_change(state.sampled_action,action)&&
  a.weapon_id!="WPN_ITU_IPRAXHIM_MADE"&&a.push==0.&&
  (!grounded_melee_bridge_action(action)||(melee_base_entry&&a.anim.source_clock().is_some_and(|c|c.age()<=1)));
 // A different admitted ordinary attack may enter directly from the
 // previous consumed attack. The compatibility bridge is restricted to
 // a fresh unshifted clock; authored shifted entries need full Regular.
 let melee_chain=grounded_melee_chain_change(state.sampled_action,action)&&
  a.weapon_id!="WPN_ITU_IPRAXHIM_MADE"&&a.push==0.&&melee_base_entry&&
  a.anim.source_clock().is_some_and(|c|c.age()<=1)&&state.sampled_source.is_some();
 // A movement-to-melee entry has already been admitted by the input
 // dispatcher. This bridge changes only pose sampling, not the dash
 // attack window or any XML lock. Shifted entries remain Regular-only.
 let movement_melee=discrete_melee_bridge_change(state.sampled_action,action)&&
  a.weapon_id!="WPN_ITU_IPRAXHIM_MADE"&&a.push==0.&&melee_base_entry&&
  a.anim.source_clock().is_some_and(|c|c.age()<=1)&&state.sampled_source.is_some()&&
  state.blend.as_ref().is_none_or(|b|!b.recovery);
 // The reverse direction is a pose-only bridge. The existing input
 // controller has already admitted the new discrete movement.
 let melee_movement=melee_discrete_bridge_change(state.sampled_action,action)&&
  a.weapon_id!="WPN_ITU_IPRAXHIM_MADE"&&a.push==0.&&discrete_base_entry&&
  a.anim.source_clock().is_some_and(|c|c.age()<=1)&&state.sampled_source.is_some()&&
  state.blend.as_ref().is_none_or(|b|!b.recovery);
 // The usual idle-to-strike entry must not fall through to Hermite
 // merely because the full Regular buffer is unavailable.
 let melee_idle=stance_melee_bridge_change(state.sampled_action,action)&&
  a.weapon_id!="WPN_ITU_IPRAXHIM_MADE"&&a.push==0.&&melee_base_entry&&
  a.anim.source_clock().is_some_and(|c|c.age()<=1)&&state.sampled_source.is_some()&&
  state.blend.as_ref().is_none_or(|b|!b.recovery);
 let bridge_grounded=!turning&&regular.is_none()&&state.kinematic.is_some()&&
  state.ragdoll.is_none()&&a.reaction.is_none()&&a.hp>0.&&a.status.stun==0&&a.status.slow==0&&
  state.elevation==0.&&state.vertical_speed==0.&&state.facing==a.facing&&previous.is_some();
 // Extend only exact unshifted standard-rig entries. The current
 // physical input admission and dedicated Itu chain are unchanged.
 let melee_extended=extended_melee_bridge_change(state.sampled_action,action,changed)&&
  a.weapon_id!="WPN_ITU_IPRAXHIM_MADE"&&a.push==0.&&melee_base_entry&&extended_melee_target&&
  a.anim.source_clock().is_some_and(|c|c.age()<=1)&&state.sampled_source.is_some()&&
  state.blend.as_ref().is_none_or(|b|!b.recovery);
 let no_interp_melee=bridge_grounded&&(melee_idle||melee_extended)&&turn_spec.is_some_and(|spec|spec.no_interpolation);
 let walk_swap=if !turning&&regular.is_none()&&state.kinematic.is_some()&&
  state.ragdoll.is_none()&&a.reaction.is_none()&&a.hp>0.&&a.status.stun==0&&a.status.slow==0&&
  state.elevation==0.&&state.vertical_speed==0.&&state.facing==a.facing&&previous.is_some()&&
  (walk_stance_change(state.sampled_action,action)||melee_walk||melee_chain||movement_melee||melee_movement||melee_idle||melee_extended){
  turn_spec.zip(turn_selector).filter(|(spec,_)|!spec.no_interpolation)
   .and_then(|(spec,selector)|source_turn_pair_swap(turn_clip,spec.first,&old,a.facing,selector))
 }else{None};
 if regular.is_some(){state.blend=None;state.turn_handoff=None;state.turn_pair_swap=false;}
 else if double_jump_landing {
  state.turn_handoff=None;state.turn_pair_swap=false;
  state.blend=None;
 }
 else if turning {
  // Seed the recovered native quadratic kernel from the consumed poses.
  state.blend=None;state.turn_pair_swap=false;
  state.turn_handoff=if turn_spec.is_some_and(|s|s.no_interpolation){None}else{NativeTurnHandoff::new(old,turn_previous,turn_mid)};
 }
 else if no_interp_melee{
  // An exact NoInterpolationFrames declaration must not be replaced
  // with an invented Hermite transition when Regular cannot attach.
  state.blend=None;state.turn_handoff=None;state.turn_pair_swap=false;
 }
 else if let Some(swap)=walk_swap{
  state.blend=None;
  state.turn_handoff=NativeTurnHandoff::new(old,turn_previous,turn_mid);
  state.turn_pair_swap=swap;
 }
 else if entering_stance {
  state.turn_handoff=None;state.turn_pair_swap=false;
  state.blend=if stance_ticks>0&&state.kinematic.is_some(){Some(Blend::new(old,velocity,stance_ticks,false,0.))}else{None};
 }else if changed&&action!=Move::Idle&&!(same_turn_identity&&(state.turn_handoff.is_some()||state.turn_pair_swap)){
  state.turn_handoff=None;state.turn_pair_swap=false;
  state.blend=if !action.free()&&!discrete_movement_followup(action)&&action.wall_name().is_none()&&state.kinematic.is_some()&&mid>0{Some(Blend::new(old,velocity,mid*RATIO,false,0.))}else{None};
 }
 // A loop wrap inside the same stance is not a new handoff.''')
 s=rep(s,"let mut p=target;",r'''// Keep the stored source pose in the moving actor's coordinate frame.
 // External separation, push and elevation corrections must translate both
 // endpoints, otherwise blending pulls the model back toward its old X/Y.
 if action==Move::Idle{
  let origin=if entering_stance||turning{stance_origin}else{Vec2::new(state.anchor_x,state.anchor_y)};
  let delta=Vec2::new(a.x,state.elevation)-origin;
  if let Some(blend)=state.blend.as_mut().filter(|b|!b.recovery){
   translate_stance_seed(blend,delta);
  }
 }
 // The target already has reflected world X; only apply the native
 // MirrorNode comparison and pair permutation, not a second reflection.
 if regular.is_none()&&(action.free()||grounded_melee_bridge_action(action)||discrete_melee_bridge_movement(action)||extended_melee_bridge_action(action)){
  if turning&&!state.double_jump_rebind_flex{
   state.turn_pair_swap=turn_selector.zip(turn_spec).and_then(|(selector,spec)|
    source_turn_pair_swap(turn_clip,spec.first,&old,a.facing,selector)).unwrap_or(false);
  }
  if state.turn_pair_swap{apply_turn_pair_swap(&mut target);}
  if let Some(turn)=state.turn_handoff.as_mut(){
   let origin=if turning||walk_swap.is_some(){stance_origin}else{Vec2::new(state.anchor_x,state.anchor_y)};
   turn.translate((Vec2::new(a.x,state.elevation)-origin).extend(0.));
   let sample=turn.consume(&target);
   if turn.finished(){state.turn_handoff=None;}
   // Like Regular playback, keep the consumed world pose on the
   // already integrated actor root, not on the extrapolated seed root.
   let correction=target[18].x-sample[18].x;
   target=sample.map(|p|p+Vec3::new(correction,0.,0.));
  }
 }
 let mut p=target;''')
 return s+r'''
/// Host-only handoff tuning when exact original Regular is unavailable.
/// Compatibility stance and movement entries add no delay. The renderer
/// still interpolates captured poses; cloth is rebound once on landing.
fn discrete_movement_followup(action:Move)->bool{
 action.horizontal_dash_name().is_some()||matches!(action,Move::WallDashForward50|Move::WallDashForward100)||
  matches!(action,Move::Jump|Move::Roll|Move::BackRoll|Move::FrontFlip|Move::BackFlip|Move::Duck)
}
pub(crate) fn discrete_movement_end_ready(a:&Actor)->bool{
 if !discrete_movement_followup(a.anim.action)||
  a.motion.sampled_action!=Some(a.anim.action)||a.motion.sampled_source!=source_move(a)||
  !state_clip_same(a,a.clip())||a.motion.ragdoll.is_some(){return false}
 // Never infer completion from an unlocked interval or render time.
 // A clockless compatibility clip keeps animate()'s normal completion.
 native_regular_finished(a)||a.anim.source_clock().is_some_and(|c|c.done())
}
// Explicit ordinary attack family only. Do not retire hits, casts,
// throws, boss-special actions or the authored Itu follow-up chain.
// DoubleJumpKick retains its dedicated landing and cloth bridge.
fn ordinary_attack_followup(action:Move)->bool{
 matches!(action,Move::Punch|Move::Heavy|Move::Upper|Move::Low|Move::Spin|Move::Double|Move::Super|
  Move::Kick|Move::LowKick|Move::HighKick|Move::JumpKick|Move::Sweep|Move::SourceLowKick|
  Move::SuckerKick|Move::HighKneeUp|Move::BackKick|Move::ReverseJumpKick|Move::ShortJumpKick|
  Move::AxeKick|Move::DodgeReverseKick|Move::DodgeKick|Move::DoubleSweep|Move::TwoFootJumpKick|
  Move::ElbowStrike|Move::BackFlipKick)
}
fn action_followup(action:Move)->bool{
 discrete_movement_followup(action)||ordinary_attack_followup(action)
}
pub(crate) fn ordinary_attack_end_ready(a:&Actor)->bool{
 if !ordinary_attack_followup(a.anim.action)||a.motion.sampled_action!=Some(a.anim.action)||
  a.motion.sampled_source!=source_move(a)||!state_clip_same(a,a.clip())||
  a.motion.ragdoll.is_some(){return false}
 native_regular_finished(a)||a.anim.source_clock().is_some_and(|c|c.done())
}
pub(crate) fn mark_discrete_followup(a:&mut Actor){a.motion.movement_followup_ticks=u8::MAX;}
pub(crate) fn mark_completed_attack_handoff(a:&mut Actor){
 a.motion.completed_attack_handoff=ordinary_attack_end_ready(a);
}
fn completed_attack_idle_handoff(a:&Actor)->bool{
 a.motion.completed_attack_handoff&&a.anim.action==Move::Idle&&
 a.motion.sampled_action.is_some_and(ordinary_attack_followup)&&
 a.motion.kinematic.is_some()&&a.motion.ragdoll.is_none()&&
 a.reaction.is_none()&&a.status.stun==0&&a.hp>0.
}
/// Same-identity repeat must initialize a new Regular buffer rather than
/// inherit the previous movement's prepared frames or queued event.
pub(crate) fn reset_rapid_movement_entry(a:&mut Actor){
 // The new discrete action owns fresh seeds and event state, including
 // when the same clip is restarted before another pose is captured.
 invalidate_weapon_restart(a);
}
 pub(crate) fn discrete_idle_handoff(a:&Actor)->bool{
 a.anim.action==Move::Idle&&a.motion.movement_followup_ticks==u8::MAX&&a.motion.sampled_action.is_some_and(discrete_movement_followup)
}
pub(crate) fn movement_followup_ready(a:&Actor)->bool{
 a.anim.action.free()&&(a.motion.sampled_action.is_some_and(action_followup)||
  a.motion.movement_followup_ticks>0)
}
/// A consumed horizontal movement pose or its bounded free continuation.
 /// Android can deliver the released attack burst after the first Idle
 /// capture. The old one-pose predicate lost the horizontal handoff
 /// identity on that capture, despite the separate post-dash timer.
 /// This is compatibility dispatch only: local animation locks still apply.
pub(crate) fn horizontal_dash_handoff(a:&Actor)->bool{
 if a.anim.action!=Move::Idle||a.motion.ragdoll.is_some(){return false}
 (discrete_idle_handoff(a)&&a.motion.sampled_action.is_some_and(|m|
  m.horizontal_dash_name().is_some()||matches!(m,Move::WallDashForward50|Move::WallDashForward100)))||
 (a.motion.post_dash_step_ticks>0&&a.motion.sampled_action==Some(Move::Idle)&&state_clip_same(a,a.clip()))
}
// File-only dash tuning. Read on startup and at most once per second outside fixed physics.
// All adjustable host attack timing is measured in fixed 60 Hz ticks.
const ATTACK_DIRECTIONS:[&str;9]=["neutral","up","up_forward","forward","down_forward","down","down_back","back","up_back"];
const ATTACK_BUTTONS:[&str;2]=["punch","kick"];
const ATTACK_WAIT_DEFAULT:u8=10;
const ATTACK_HISTORY_DEFAULT:u8=20;
const ATTACK_DEFER_DEFAULT:u8=45;
const ATTACK_MOVE_BUFFER_DEFAULT:u8=60;
const ATTACK_MOVE_RETRY_DEFAULT:u8=3;
const ATTACK_MAX_TICKS:u64=120;
const fn packed_attack_ticks(wait:u8,history:u8)->u32{(wait as u32)|((history as u32)<<8)}
const fn attack_default_pair(index:usize)->(u8,u8){
 if index<9||matches!(index,10|13|14|17){(ATTACK_WAIT_DEFAULT,ATTACK_HISTORY_DEFAULT)}else{(0,0)}
}
const fn attack_default_atomic(index:usize)->std::sync::atomic::AtomicU32{
 let (wait,history)=attack_default_pair(index);
 std::sync::atomic::AtomicU32::new(packed_attack_ticks(wait,history))
}
static ATTACK_TICKS:[std::sync::atomic::AtomicU32;18]=[
 attack_default_atomic(0),attack_default_atomic(1),attack_default_atomic(2),
 attack_default_atomic(3),attack_default_atomic(4),attack_default_atomic(5),
 attack_default_atomic(6),attack_default_atomic(7),attack_default_atomic(8),
 attack_default_atomic(9),attack_default_atomic(10),attack_default_atomic(11),
 attack_default_atomic(12),attack_default_atomic(13),attack_default_atomic(14),
 attack_default_atomic(15),attack_default_atomic(16),attack_default_atomic(17),
];
static ATTACK_DEFER:std::sync::atomic::AtomicU32=std::sync::atomic::AtomicU32::new(ATTACK_DEFER_DEFAULT as u32);
static ATTACK_MOVE_BUFFER:std::sync::atomic::AtomicU32=std::sync::atomic::AtomicU32::new(ATTACK_MOVE_BUFFER_DEFAULT as u32);
static ATTACK_MOVE_RETRY:std::sync::atomic::AtomicU32=std::sync::atomic::AtomicU32::new(ATTACK_MOVE_RETRY_DEFAULT as u32);
fn attack_profile_index(key:u8,direction:u8,facing:i32)->usize{
 let d=if direction>8{0}else if facing<0&&direction>=2&&direction!=5{10-direction}else{direction};
 // Reflect absolute sectors around the vertical axis: 2<->8,3<->7,4<->6.
 usize::from(key==10)*9+usize::from(d)
}
pub(crate) fn configured_melee_ticks(key:u8,direction:u8,facing:i32)->(u8,u8){
 let v=ATTACK_TICKS[attack_profile_index(key,direction,facing)].load(std::sync::atomic::Ordering::Relaxed);
 (v as u8,(v>>8) as u8)
}
pub(crate) fn configured_deferred_double_ticks()->u8{ATTACK_DEFER.load(std::sync::atomic::Ordering::Relaxed) as u8}
pub(crate) fn configured_movement_attack_buffer_ticks()->u8{ATTACK_MOVE_BUFFER.load(std::sync::atomic::Ordering::Relaxed) as u8}
pub(crate) fn configured_movement_attack_retry_ticks()->u8{ATTACK_MOVE_RETRY.load(std::sync::atomic::Ordering::Relaxed) as u8}
#[cfg(any(target_os="android",test))]
fn attack_settings_defaults()->serde_json::Value{
 let mut v=serde_json::json!({"deferred_double_ticks":ATTACK_DEFER_DEFAULT,"movement_attack_buffer_ticks":ATTACK_MOVE_BUFFER_DEFAULT,"movement_attack_retry_ticks":ATTACK_MOVE_RETRY_DEFAULT});
 for (b,button) in ATTACK_BUTTONS.into_iter().enumerate(){
  for (d,dir) in ATTACK_DIRECTIONS.into_iter().enumerate(){
   let (wait,history)=attack_default_pair(b*9+d);
   v[button][dir]=serde_json::json!({"single_wait_ticks":wait,"extra_double_window_ticks":history});
  }
 }
 v
}
#[cfg(any(target_os="android",test))]
fn attack_normalize_settings(raw:&serde_json::Value)->(serde_json::Value,bool){
 let mut result=attack_settings_defaults();
 let mut valid=raw.is_object();
 let mut field=|source:&serde_json::Value,target:&mut serde_json::Value|{
  if let Some(n)=source.as_u64().filter(|n|*n<=ATTACK_MAX_TICKS){*target=serde_json::json!(n);}
  else{valid=false;}
 };
 for key in ["deferred_double_ticks","movement_attack_buffer_ticks","movement_attack_retry_ticks"]{field(&raw[key],&mut result[key]);}
 for button in ATTACK_BUTTONS{for dir in ATTACK_DIRECTIONS{
  for key in ["single_wait_ticks","extra_double_window_ticks"]{field(&raw[button][dir][key],&mut result[button][dir][key]);}
 }}
 (result,valid)
}
#[cfg(any(target_os="android",test))]
fn attack_read_settings(path:&std::path::Path)->(serde_json::Value,&'static str){
 use std::io::Write;
 match std::fs::read_to_string(path){
  Ok(text)=>match serde_json::from_str::<serde_json::Value>(&text){
   Ok(raw)=>{let (v,valid)=attack_normalize_settings(&raw);(v,if valid{"ok"}else{"invalid_or_missing_fields_defaulted"})},
   Err(_)=>(attack_settings_defaults(),"invalid_json"),
  },
  Err(e) if e.kind()==std::io::ErrorKind::NotFound=>{
   let v=attack_settings_defaults();
   let created=std::fs::OpenOptions::new().write(true).create_new(true).open(path)
    .and_then(|mut f|writeln!(f,"{}",serde_json::to_string_pretty(&v).unwrap())).is_ok();
   (v,if created{"created"}else{"create_failed"})
  },
  Err(_)=>(attack_settings_defaults(),"read_failed"),
 }
}
#[cfg(target_os="android")]
fn attack_refresh_settings(path:&std::path::Path){
 use std::sync::atomic::Ordering::Relaxed;
 let (v,status)=attack_read_settings(path);
 let number=|x:&serde_json::Value|x.as_u64().unwrap_or(0) as u8;
 for (b,button) in ATTACK_BUTTONS.into_iter().enumerate(){for (d,dir) in ATTACK_DIRECTIONS.into_iter().enumerate(){
  let row=&v[button][dir];
  ATTACK_TICKS[b*9+d].store(packed_attack_ticks(number(&row["single_wait_ticks"]),number(&row["extra_double_window_ticks"])),Relaxed);
 }}
 ATTACK_DEFER.store(number(&v["deferred_double_ticks"]) as u32,Relaxed);
 ATTACK_MOVE_BUFFER.store(number(&v["movement_attack_buffer_ticks"]) as u32,Relaxed);
 ATTACK_MOVE_RETRY.store(number(&v["movement_attack_retry_ticks"]) as u32,Relaxed);
 let report=serde_json::json!({"applied":v,"status":status,"physics_hz":60,"settings_path":path.to_string_lossy()}).to_string();
 let report_path=path.with_file_name("attack_settings_applied.json");
 if std::fs::read_to_string(&report_path).ok().as_deref()!=Some(report.as_str()){let _=std::fs::write(report_path,report);}
}
#[cfg(test)]
#[test]
fn attack_file_direction_mapping_and_real_edits(){
 for direction in 0..=8{
  assert_eq!(attack_profile_index(9,direction,1),direction as usize);
  assert_eq!(attack_profile_index(10,direction,-1),9+[0,1,8,7,6,5,4,3,2][direction as usize]);
  assert_eq!(configured_melee_ticks(9,direction,1),(10,20));
  assert_eq!(configured_melee_ticks(10,direction,1),attack_default_pair(9+direction as usize));
 }
 let dir=std::env::temp_dir().join(format!("rf-attack-{}-{}",std::process::id(),std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).unwrap().as_nanos()));
 std::fs::create_dir(&dir).unwrap();
 let path=dir.join("attack_settings.json");
 let (mut v,status)=attack_read_settings(&path);
 assert_eq!(status,"created");assert_eq!(v,attack_settings_defaults());
 v["punch"]["forward"]["single_wait_ticks"]=serde_json::json!(0);
 v["kick"]["down"]["extra_double_window_ticks"]=serde_json::json!(35);
 v["deferred_double_ticks"]=serde_json::json!(90);
 let original=serde_json::to_string(&v).unwrap();
 std::fs::write(&path,&original).unwrap();
 assert_eq!(attack_read_settings(&path),(v.clone(),"ok"));
 assert_eq!(std::fs::read_to_string(&path).unwrap(),original);
 v["kick"]["down"]["extra_double_window_ticks"]=serde_json::json!(121);
 let (normalized,valid)=attack_normalize_settings(&v);
 assert!(!valid);assert_eq!(normalized["kick"]["down"]["extra_double_window_ticks"],serde_json::json!(20));
 assert_eq!(normalized["punch"]["forward"]["single_wait_ticks"],serde_json::json!(0));
 std::fs::write(&path,"broken").unwrap();
 assert_eq!(attack_read_settings(&path),(attack_settings_defaults(),"invalid_json"));
 assert_eq!(std::fs::read_to_string(&path).unwrap(),"broken");
 std::fs::remove_dir_all(dir).unwrap();
}
const DASH_DEFAULT_TICKS:u32=13;
const DASH_REPEAT_DEFAULT_TICKS:u32=2;
const DASH_ATTACK_KEY:&str="dash_attack_window_ticks";
const DASH_REPEAT_KEY:&str="dash_repeat_window_ticks";
const DASH_MAX_TICKS:u32=30;
static DASH_ATTACK_TICKS:std::sync::atomic::AtomicU32=std::sync::atomic::AtomicU32::new(DASH_DEFAULT_TICKS);
static DASH_FORWARD_REPEAT_TICKS:std::sync::atomic::AtomicU32=std::sync::atomic::AtomicU32::new(DASH_REPEAT_DEFAULT_TICKS);
static DASH_BACKWARD_REPEAT_TICKS:std::sync::atomic::AtomicU32=std::sync::atomic::AtomicU32::new(DASH_REPEAT_DEFAULT_TICKS);
#[cfg(target_os="android")]
static DASH_SETTINGS_PATH:std::sync::OnceLock<std::path::PathBuf>=std::sync::OnceLock::new();
fn dash_file_ticks(text:&str,key:&str)->Option<u32>{
 let value:serde_json::Value=serde_json::from_str(text).ok()?;
 let ticks=value.get(key)?.as_u64()?;
 if ticks>u64::from(DASH_MAX_TICKS){return None}
 Some(ticks as u32)
}
#[cfg(target_os="android")]
fn dash_external_settings_path()->Option<std::path::PathBuf>{
 use jni::{JavaVM,objects::{JObject,JString,JValue}};
 let context=ndk_context::android_context();
 if context.vm().is_null()||context.context().is_null(){return None}
 // Borrow Android's activity reference; never delete the activity's global ref.
 let vm=unsafe{JavaVM::from_raw(context.vm().cast())}.ok()?;
 let mut env=vm.attach_current_thread().ok()?;
 let activity=unsafe{JObject::from_raw(context.context().cast())};
 let result=env.with_local_frame(16,|env|->jni::errors::Result<Option<std::path::PathBuf>>{
  let null=JObject::null();
  let dir=env.call_method(&activity,"getExternalFilesDir","(Ljava/lang/String;)Ljava/io/File;",&[JValue::Object(&null)])?.l()?;
  if dir.is_null(){return Ok(None)}
  let path=env.call_method(&dir,"getAbsolutePath","()Ljava/lang/String;",&[])?.l()?;
  if path.is_null(){return Ok(None)}
  let path=JString::from(path);
  let raw=env.get_string(&path)?;
  let raw:String=raw.into();
  Ok(Some(std::path::PathBuf::from(raw).join("dash_settings.json")))
 });
 if env.exception_check().unwrap_or(false){let _=env.exception_clear();return None}
 result.ok().flatten()
}
#[cfg(any(target_os="android",test))]
fn dash_read_or_create(path:&std::path::Path,key:&str,default:u32)->(u32,&'static str){
 use std::io::Write;
 match std::fs::read_to_string(path){
  Ok(text)=>match dash_file_ticks(&text,key){Some(ticks)=>(ticks,"ok"),None=>(default,"invalid_json_or_ticks")},
  Err(e) if e.kind()==std::io::ErrorKind::NotFound=>{
   if let Ok(mut file)=std::fs::OpenOptions::new().write(true).create_new(true).open(path){
    if writeln!(file,"{}",serde_json::json!({(key):default})).is_ok(){
     return (default,"created");
    }
   }
   (default,"create_failed")
  }
  Err(_)=>(default,"read_failed")
 }
}
#[cfg(any(target_os="android",test))]
fn dash_apply_file(path:&std::path::Path,target:&std::sync::atomic::AtomicU32,key:&str,default:u32){
 let (ticks,status)=dash_read_or_create(path,key,default);
 target.store(ticks,std::sync::atomic::Ordering::Relaxed);
 let report=serde_json::json!({"applied_ticks":ticks,"status":status,"settings_path":path.to_string_lossy(),"physics_hz":60}).to_string();
 let stem=path.file_stem().and_then(|s|s.to_str()).unwrap_or("dash_settings");
 let report_path=path.with_file_name(format!("{stem}_applied.json"));
 if std::fs::read_to_string(&report_path).ok().as_deref()!=Some(report.as_str()){
  let _=std::fs::write(&report_path,report);
 }
}
#[cfg(target_os="android")]
fn dash_refresh_settings(){
 // Startup can precede external storage availability. Retry path discovery
 // at the normal reload cadence rather than falling back for the session.
 if DASH_SETTINGS_PATH.get().is_none(){
  if let Some(path)=dash_external_settings_path(){let _=DASH_SETTINGS_PATH.set(path);}
 }
 if let Some(path)=DASH_SETTINGS_PATH.get(){
  dash_apply_file(path,&DASH_ATTACK_TICKS,DASH_ATTACK_KEY,DASH_DEFAULT_TICKS);
  dash_apply_file(&path.with_file_name("dash_forward_settings.json"),&DASH_FORWARD_REPEAT_TICKS,DASH_REPEAT_KEY,DASH_REPEAT_DEFAULT_TICKS);
  dash_apply_file(&path.with_file_name("dash_backward_settings.json"),&DASH_BACKWARD_REPEAT_TICKS,DASH_REPEAT_KEY,DASH_REPEAT_DEFAULT_TICKS);
  attack_refresh_settings(&path.with_file_name("attack_settings.json"));
 }
}
pub(crate) fn init_dash_file_settings(){
 #[cfg(target_os="android")]
 dash_refresh_settings();
}
pub(crate) fn reload_dash_file_settings(mut last:bevy::prelude::Local<Option<std::time::Instant>>){
 #[cfg(target_os="android")]
 {
  let now=std::time::Instant::now();
  if last.as_ref().is_some_and(|t|now.saturating_duration_since(*t)<std::time::Duration::from_secs(1)){return}
  *last=Some(now);
  dash_refresh_settings();
 }
 #[cfg(not(target_os="android"))]
 {let _=&mut last;}
}
#[cfg(test)]
std::thread_local!{static DASH_TEST_TICKS:std::cell::Cell<Option<u32>>=const{std::cell::Cell::new(None)};}
#[cfg(test)]
pub(crate) fn with_test_dash_attack_ticks<T>(ticks:u32,f:impl FnOnce()->T)->T{
 struct Restore(Option<u32>);
 impl Drop for Restore{fn drop(&mut self){DASH_TEST_TICKS.with(|v|v.set(self.0));}}
 let _restore=Restore(DASH_TEST_TICKS.with(|v|v.replace(Some(ticks))));
 f()
}
pub(crate) fn configured_dash_attack_ticks()->u32{
 #[cfg(test)]
 if let Some(ticks)=DASH_TEST_TICKS.with(|v|v.get()){return ticks}
 DASH_ATTACK_TICKS.load(std::sync::atomic::Ordering::Relaxed)
}
#[cfg(test)]
#[test]
fn dash_file_real_edits_are_read(){
 let unique=std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).unwrap().as_nanos();
 let dir=std::env::temp_dir().join(format!("rf-dash-config-{}-{unique}",std::process::id()));
 std::fs::create_dir(&dir).unwrap();
 let path=dir.join("dash_settings.json");
 let target=std::sync::atomic::AtomicU32::new(0);
 let report=dir.join("dash_settings_applied.json");
 let check=|ticks:u32,status:&str|{
  dash_apply_file(&path,&target,DASH_ATTACK_KEY,DASH_DEFAULT_TICKS);
  assert_eq!(target.load(std::sync::atomic::Ordering::Relaxed),ticks);
  let data:serde_json::Value=serde_json::from_str(&std::fs::read_to_string(&report).unwrap()).unwrap();
  assert_eq!(data["applied_ticks"].as_u64(),Some(u64::from(ticks)));
  assert_eq!(data["status"].as_str(),Some(status));
  assert_eq!(data["settings_path"].as_str(),path.to_str());
  assert_eq!(data["physics_hz"].as_u64(),Some(60));
 };
 check(13,"created");
 for ticks in [0,5,13,30]{
  let original=serde_json::json!({"dash_attack_window_ticks":ticks}).to_string();
  std::fs::write(&path,&original).unwrap();
  check(ticks,"ok");
  assert_eq!(std::fs::read_to_string(&path).unwrap(),original);
 }
 std::fs::write(&path,"broken").unwrap();
 check(13,"invalid_json_or_ticks");
 assert_eq!(std::fs::read_to_string(&path).unwrap(),"broken");
 std::fs::remove_file(&path).unwrap();
 check(13,"created");
 std::fs::remove_dir_all(dir).unwrap();
}
#[cfg(test)]
#[test]
fn dash_file_window_ticks_and_invalid_values(){
 for ticks in 0..=DASH_MAX_TICKS{
  let text=serde_json::json!({"dash_attack_window_ticks":ticks}).to_string();
  assert_eq!(dash_file_ticks(&text,DASH_ATTACK_KEY),Some(ticks));
 }
 assert_eq!(DASH_DEFAULT_TICKS,13);
 for invalid in [r#"{"dash_attack_window_ticks":-1}"#,r#"{"dash_attack_window_ticks":31}"#,r#"{"dash_attack_window_ticks":"13"}"#,r#"{"dash_attack_window_ticks":13.5}"#,r#"{"dash_attack_window_ms":220}"#,"{}","broken"]{
  assert_eq!(dash_file_ticks(invalid,DASH_ATTACK_KEY),None);
 }
}
/// Host feel tuning: the configured final 60 Hz ticks may hand off to a strike.
/// The XML OPEN interval alone can begin far earlier than the visual
/// movement ends. Look ahead on a COPY of the real source clock; never
/// advance the live animation or rely on elapsed wall time.
pub(crate) fn horizontal_dash_melee_finish_window(a:&Actor)->bool{
 let ticks=configured_dash_attack_ticks();
 ticks>0&&horizontal_dash_finish_window(a,ticks)
}
// Forward and backward are relative to the fighter, never screen coordinates.
fn dash_repeat_ticks(desired:Move)->u32{
 #[cfg(test)]
 if let Some((forward,backward))=DASH_TEST_REPEAT_TICKS.with(|v|v.get()){
  return match desired{Move::DoubleStepForward=>forward,Move::BackHandflip|Move::DashBackwards=>backward,_=>DASH_REPEAT_DEFAULT_TICKS}
 }
 match desired{
  Move::DoubleStepForward=>DASH_FORWARD_REPEAT_TICKS.load(std::sync::atomic::Ordering::Relaxed),
  Move::BackHandflip|Move::DashBackwards=>DASH_BACKWARD_REPEAT_TICKS.load(std::sync::atomic::Ordering::Relaxed),
  _=>DASH_REPEAT_DEFAULT_TICKS,
 }
}
#[cfg(test)]
std::thread_local!{static DASH_TEST_REPEAT_TICKS:std::cell::Cell<Option<(u32,u32)>>=const{std::cell::Cell::new(None)};}
#[cfg(test)]
pub(crate) fn with_test_dash_repeat_ticks<T>(forward:u32,backward:u32,f:impl FnOnce()->T)->T{
 struct Restore(Option<(u32,u32)>);
 impl Drop for Restore{fn drop(&mut self){DASH_TEST_REPEAT_TICKS.with(|v|v.set(self.0));}}
 let _restore=Restore(DASH_TEST_REPEAT_TICKS.with(|v|v.replace(Some((forward,backward)))));
 f()
}
pub(crate) fn horizontal_dash_repeat_finish_window(a:&Actor,desired:Move)->bool{
 let ticks=dash_repeat_ticks(desired);
 ticks>0&&horizontal_dash_finish_window(a,ticks)
}
#[cfg(test)]
#[test]
fn directional_dash_files_are_independent(){
 let unique=std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).unwrap().as_nanos();
 let dir=std::env::temp_dir().join(format!("rf-dash-repeat-{}-{unique}",std::process::id()));
 std::fs::create_dir(&dir).unwrap();
 let forward=dir.join("dash_forward_settings.json");
 let backward=dir.join("dash_backward_settings.json");
 let f=std::sync::atomic::AtomicU32::new(0);
 let b=std::sync::atomic::AtomicU32::new(0);
 dash_apply_file(&forward,&f,DASH_REPEAT_KEY,2);
 dash_apply_file(&backward,&b,DASH_REPEAT_KEY,2);
 assert_eq!(f.load(std::sync::atomic::Ordering::Relaxed),2);
 assert_eq!(b.load(std::sync::atomic::Ordering::Relaxed),2);
 std::fs::write(&forward,r#"{"dash_repeat_window_ticks":0}"#).unwrap();
 std::fs::write(&backward,r#"{"dash_repeat_window_ticks":30}"#).unwrap();
 dash_apply_file(&forward,&f,DASH_REPEAT_KEY,2);
 dash_apply_file(&backward,&b,DASH_REPEAT_KEY,2);
 assert_eq!(f.load(std::sync::atomic::Ordering::Relaxed),0);
 assert_eq!(b.load(std::sync::atomic::Ordering::Relaxed),30);
 for (name,ticks) in [("dash_forward_settings_applied.json",0),("dash_backward_settings_applied.json",30)]{
  let report:serde_json::Value=serde_json::from_str(&std::fs::read_to_string(dir.join(name)).unwrap()).unwrap();
  assert_eq!(report["applied_ticks"].as_u64(),Some(ticks));
 }
 std::fs::remove_dir_all(dir).unwrap();
 with_test_dash_repeat_ticks(0,30,||{
  assert_eq!(dash_repeat_ticks(Move::DoubleStepForward),0);
  assert_eq!(dash_repeat_ticks(Move::BackHandflip),30);
  assert_eq!(dash_repeat_ticks(Move::DashBackwards),30);
  assert_eq!(dash_repeat_ticks(Move::BackRoll),2);
  assert_eq!(configured_dash_attack_ticks(),DASH_DEFAULT_TICKS);
 });
}
fn horizontal_dash_finish_window(a:&Actor,tail_ticks:u32)->bool{
 if a.anim.action.horizontal_dash_name().is_none()||a.motion.sampled_action!=Some(a.anim.action)||
  a.motion.sampled_source!=source_move(a)||!state_clip_same(a,a.clip())||
  a.status.slow!=0||a.status.stun!=0||a.motion.ragdoll.is_some()||a.reaction.is_some(){return false}
 let Some(mut clock)=a.anim.source_clock()else{return false};
 if clock.age()==0||clock.native_cursor().is_some(){return false}
 if a.motion.native_regular.as_ref().is_some_and(|r|r.age==clock.age()&&r.duration().saturating_sub(r.age)<=tail_ticks){return true}
 for _ in 0..tail_ticks{
  if clock.done(){return true}
  clock.advance(true);
 }
 clock.done()
}
/// Host attack-only tuning: open the final four authored pose indices of
/// a normal horizontal dash to a real melee press. Never accelerate
/// the clock, retire an unpressed dash, or relax Physical/Uninterrupt.
/// The original source interval is still reported unchanged to XML.
pub(crate) fn horizontal_dash_early_melee_tail(a:&Actor)->bool{
 if a.anim.action.horizontal_dash_name().is_none()||a.motion.ragdoll.is_some()||
  a.status.slow!=0||a.status.stun!=0||a.reaction.is_some()||
  a.motion.sampled_action!=Some(a.anim.action)||a.motion.sampled_source!=source_move(a)||
  !state_clip_same(a,a.clip()){return false}
 let Some((index,first,last))=source_live_regular_bounds(a).or_else(||horizontal_dash_sampled_bounds(a))else{return false};
 if !horizontal_dash_early_frame(index,first,last){return false}
 source_live_local_animation(a).is_some_and(|s|!s.uninterrupt&&!s.tags.contains(&"Physical"))
}
#[cfg(test)]
pub(crate) fn test_dash_compatibility_pose(a:&Actor)->Option<Actor>{
 let mut probe=a.clone();
 probe.motion.native_regular=None;probe.motion.planned_event=None;
 horizontal_dash_sampled_bounds(&probe)?;
 Some(probe)
}
#[cfg(test)]
pub(crate) fn test_clear_dash_regular(a:&mut Actor){
 // Exercise actual compatibility playback rather than stripping the
 // native buffer from a clone while the original actor still completes
 // on the shorter native Regular duration.
 a.motion.native_regular=None;a.motion.planned_event=None;
}
fn horizontal_dash_early_frame(index:i32,first:i32,last:i32)->bool{
 first<=index&&index<=last&&last.saturating_sub(index)<=3&&last>first.saturating_add(3)
}
#[cfg(test)]mod early_dash_melee_window_tests{
 use super::*;
 #[test]fn dash_compatibility_sample_accepts_exact_terminal_pose_not_outside_clip(){
  assert_eq!(horizontal_dash_compat_index(4.,5,16),Some(5));
  assert_eq!(horizontal_dash_compat_index(4.99,5,16),Some(5));
  assert_eq!(horizontal_dash_compat_index(15.,5,16),Some(16));
  assert_eq!(horizontal_dash_compat_index(3.99,5,16),None);
  assert_eq!(horizontal_dash_compat_index(16.,5,16),Some(16));
  assert_eq!(horizontal_dash_compat_index(16.01,5,16),None);
  assert_eq!(horizontal_dash_compat_index(f32::NAN,5,16),None);
 }
 #[test]fn shifted_regular_bounds_accept_earlier_entry_and_reject_retired_frames(){
  assert_eq!(source_checked_interval_bounds(3,3,40),Some((3,3,40)));
  assert_eq!(source_checked_interval_bounds(3,6,40),None);
  assert_eq!(source_checked_interval_bounds(7,8,40),None);
  assert_eq!(source_checked_interval_bounds(41,3,40),None);
  assert_eq!(source_checked_interval_bounds(40,8,40),Some((40,8,40)));
 }
 #[test]fn explicit_self_interval_never_uses_an_unsampled_or_unrelated_actor(){
  let mut a=Actor::new(0.,1.,crate::inventory::Weapon::Fists);
  assert!(source_step_self_interval_bounds(&a).is_none());
  a.anim.set(Move::Forward);
  assert!(source_step_self_interval_bounds(&a).is_none());
  assert_eq!(source_weapon_interval_probe(&a,"SelfUninterrupt"),None);
  a.motion.sampled_action=Some(Move::Back);
  assert!(source_step_self_interval_bounds(&a).is_none());
 }
 #[test]fn opens_only_final_four_source_frames(){
  assert!(!horizontal_dash_early_frame(12,5,16));
  for index in 13..=16{assert!(horizontal_dash_early_frame(index,5,16));}
  assert!(!horizontal_dash_early_frame(17,5,16));
  assert!(!horizontal_dash_early_frame(5,5,6));
  assert!(!horizontal_dash_early_frame(4,5,16));
 }
}
/// Only a freshly entered host walking stride after a real horizontal dash.
/// Ordinary walking, active dash, attacks, falls and physical recovery are unchanged.
pub(crate) fn post_dash_step(a:&Actor)->bool{
 matches!(a.anim.action,Move::Forward|Move::Back)&&a.motion.post_dash_step_ticks>0&&
 a.motion.sampled_action==Some(a.anim.action)&&a.motion.ragdoll.is_none()
}
fn stance_handoff_ticks(_midframes:Option<u32>,_previous:Option<Move>)->u32{0}
/// Only a real change among the ordinary free locomotion identities.
fn walk_stance_change(previous:Option<Move>,next:Move)->bool{
 matches!(next,Move::Idle|Move::Forward|Move::Back)&&
 previous.is_some_and(|p|p!=next&&matches!(p,Move::Idle|Move::Forward|Move::Back))
}
/// Bounded grounded melee compatibility only. Do not mix special,
/// airborne, spin, paired or physical-reaction entry histories.
fn grounded_melee_bridge_action(action:Move)->bool{
 matches!(action,Move::Punch|Move::Heavy|Move::Upper|Move::Low|Move::Double|
  Move::Kick|Move::LowKick|Move::HighKick|Move::Sweep|Move::SourceLowKick|Move::BackKick)
}
fn grounded_melee_walk_change(previous:Option<Move>,next:Move)->bool{
 previous.is_some_and(|p|
  (matches!(p,Move::Forward|Move::Back)&&grounded_melee_bridge_action(next))||
  (grounded_melee_bridge_action(p)&&matches!(next,Move::Forward|Move::Back)))
}
/// Only ordinary rotating and equipped super strikes are candidates.
fn extended_melee_bridge_action(action:Move)->bool{
 matches!(action,Move::Spin|Move::Super)
}
fn extended_melee_bridge_change(previous:Option<Move>,next:Move,changed:bool)->bool{
 let Some(old)=previous else{return false};
 if !changed{return false}
 // A freshly restarted Double may use fresh physical seeds, never
 // the old target pose. Other same-identity attacks stay unchanged.
 if old==next{return next==Move::Double}
 if extended_melee_bridge_action(next){
  return matches!(old,Move::Idle|Move::Forward|Move::Back)||
   grounded_melee_bridge_action(old)||extended_melee_bridge_action(old)||discrete_melee_bridge_movement(old)
 }
 extended_melee_bridge_action(old)&&grounded_melee_bridge_action(next)
}
/// The exact XML row must describe the ordinary self-pivot X/Z Align
/// and a standard physical node count. Dedicated rigs and expressions
/// are not approximated by this compatibility sampler.
fn standard_melee_fallback_row(name:&str,clip:&str,first:usize)->bool{
 (||{
  let row=crate::original_transition_xml::row(crate::original_transition_xml::direct_row(name,clip)?)?;
  let src=row.source.as_ref()?;let dst=row.target.as_ref()?;
  if src.object!=1||src.player!=1||src.standard_node.is_none()||dst.object!=4||dst.player!=1||
     row.axes!=Some([true,false,true])||row.has_shift_model_node(){return Some(false)}
  for offset in [row.shift_x.as_ref()?,row.shift_y.as_ref()?]{
   if offset.key.is_some()||offset.literal!=0.{return Some(false)}
  }
  let (_,nodes)=crate::original_absolute_pose::raw_frame(clip,first)?;
  Some(nodes.len()==crate::transition::N)
 })()==Some(true)
}
fn stance_melee_bridge_change(previous:Option<Move>,next:Move)->bool{
 previous==Some(Move::Idle)&&grounded_melee_bridge_action(next)
}
fn grounded_melee_chain_change(previous:Option<Move>,next:Move)->bool{
 grounded_melee_bridge_action(next)&&previous.is_some_and(|p|p!=next&&grounded_melee_bridge_action(p))
}
/// Standard-rig discrete motion to ordinary unshifted melee only.
/// Wall moves, physical falls, and dedicated airborne attacks keep
/// their own entry paths; eligibility is evaluated by the caller.
fn discrete_melee_bridge_movement(action:Move)->bool{
 action.horizontal_dash_name().is_some()||matches!(action,Move::Roll|Move::BackRoll|Move::FrontFlip|Move::BackFlip)
}
fn discrete_melee_bridge_change(previous:Option<Move>,next:Move)->bool{
 grounded_melee_bridge_action(next)&&previous.is_some_and(discrete_melee_bridge_movement)
}
fn melee_discrete_bridge_change(previous:Option<Move>,next:Move)->bool{
 discrete_melee_bridge_movement(next)&&previous.is_some_and(grounded_melee_bridge_action)
}
/// Exact SetDirectionIdleStance declarations observed in the original
/// moves.xml, integration audit 47716834674. Select only the identical
/// idle clip and uniquely imported descriptor; no guessed weapon alias.
fn source_direction_idle_identity(name:&str,clip:&str)->Option<&'static str>{
 let (candidate,expected)=match name{
  "StanceIdle"|"SetDirectionStanceIdle"=>("SetDirectionStanceIdle","stance_idle"),
  "KatanaIdle"|"SetDirectionKatanaIdle"=>("SetDirectionKatanaIdle","katana_idle"),
  "ClawsIdle"|"SetDirectionClawsIdle"=>("SetDirectionClawsIdle","claws_idle"),
  "TonfaIdle"|"SetDirectionTonfaIdle"=>("SetDirectionTonfaIdle","tonfa_idle"),
  "StaffIdle"|"SetDirectionStaffIdle"=>("SetDirectionStaffIdle","staff_idle"),
  "AxesIdle"|"SetDirectionAxesIdle"=>("SetDirectionAxesIdle","axe_idle"),
  "TwoHandedIdle"|"SetDirectionTwoHandedIdle"=>("SetDirectionTwoHandedIdle","katana_idle"),
  "GlaiveIdle"|"SetDirectionGlaiveIdle"=>("SetDirectionGlaiveIdle","glaive_idle"),
  "SpearIdle"|"SetDirectionSpearIdle"=>("SetDirectionSpearIdle","spear_idle"),
  "OneHandedSwordIdle"|"SetDirectionOneHandedSwordIdle"=>("SetDirectionOneHandedSwordIdle","one_handed_sword_idle"),
  "CompositeScytheIdle"|"SetDirectionCompositeScytheIdle"=>("SetDirectionCompositeScytheIdle","composite_scythe_stance_idle"),
  "GiantSwordIdle"|"SetDirectionGiantSwordIdle"=>("SetDirectionGiantSwordIdle","giant_sword_idle"),
  "TitanGiantSwordIdle"|"SetDirectionTitanGiantSwordIdle"=>("SetDirectionTitanGiantSwordIdle","titan_giant_sword_idle"),
  "CompositeGlaiveIdle"|"SetDirectionCompositeGlaiveIdle"=>("SetDirectionCompositeGlaiveIdle","composite_glaive_idle"),
  "LightKatanaIdle"|"SetDirectionLightKatanaIdle"=>("SetDirectionLightKatanaIdle","katana_idle"),
  _=>return None,
 };
 if clip!=expected{return None}
 crate::original_regular_transition::spec(candidate,clip)?;
 crate::original_orientation_loop::selector(candidate,clip)?;
 Some(candidate)
}
/// FOEDLNHCMNF compares the first authored move pose, after reflection,
/// against the consumed physical pose. Never re-evaluate on later frames:
/// changing the permutation halfway through a clip exchanges limbs.
fn source_turn_pair_swap(clip:&str,first:usize,current:&crate::transition::Pose,facing:f32,
 selector:crate::original_orientation_loop::Selector)->Option<bool>{
 if selector.disabled{return Some(false)}
 if !matches!(facing,1.0|-1.0){return None}
 let [named,other]=selector.indices?;
 let (_,raw)=crate::original_absolute_pose::raw_frame(clip,first)?;
 let named_x=raw.get(named)?.x*facing;
 let other_x=raw.get(other)?.x*facing;
 let cn=current.get(named)?.x;let co=current.get(other)?.x;
 if [named_x,other_x,cn,co].iter().any(|x|!x.is_finite()){return None}
 Some(crate::original_orientation_loop::swap_needed(co,cn,other_x,named_x))
}
fn apply_turn_pair_swap(pose:&mut crate::transition::Pose){
 for i in 0..crate::transition::N{
  if let Some(j)=crate::original_orientation_loop::counterpart(i){if i<j{pose.swap(i,j);}}
 }
}
/// Compatibility bridge when the live Regular cursor is unavailable.
/// Uses verified native seed and sample kernels. The two-interval host
/// bridge lands on the moving target; it is not a recovered turn event.
#[derive(Clone,Debug)]
struct NativeTurnHandoff{
 first:crate::transition::Pose,second:crate::transition::Pose,interval:u32,age:u32,
}
impl NativeTurnHandoff{
 fn new(current:crate::transition::Pose,previous:crate::transition::Pose,midframes:Option<u32>)->Option<Self>{
  let mid=midframes.unwrap_or(1);
  let interval=crate::original_animation_playback::interval_ticks(mid,1)?;
  if interval>65536{return None}
  if current.iter().chain(&previous).any(|p|!p.is_finite()){return None}
  let (first,second)=crate::original_regular_transition::entry_seeds(&current,&previous,mid)?;
  Some(Self{first,second,interval,age:0})
 }
 fn translate(&mut self,delta:Vec3){
  for p in &mut self.first{*p+=delta;}
  for p in &mut self.second{*p+=delta;}
 }
 fn consume(&mut self,target:&crate::transition::Pose)->crate::transition::Pose{
  if self.finished(){return *target}
  let step=self.age%self.interval;
  let second_interval=self.age>=self.interval;
  self.age+=1;
  let weights=crate::original_animation_playback::SampleWeights::at(self.interval,step).expect("bounded native turn interval");
  if self.finished(){return *target}
  std::array::from_fn(|i|if second_interval{
   weights.vector(self.second[i],target[i],target[i])
  }else{weights.vector(self.first[i],self.second[i],target[i])})
 }
 fn finished(&self)->bool{self.age>=self.interval*2}
}
fn translate_stance_seed(blend:&mut crate::transition::Blend,delta:Vec2){
 let delta=delta.extend(0.);
 for node in &mut blend.from{*node+=delta;}
}
#[cfg(test)]mod stance_handoff_tests{
 use super::*;
 #[test]fn locomotion_bridge_is_only_for_changed_ordinary_free_moves(){
  for old in [Move::Idle,Move::Forward,Move::Back,Move::Punch,Move::Roll]{
   for next in [Move::Idle,Move::Forward,Move::Back,Move::Punch,Move::Roll]{
    assert_eq!(walk_stance_change(Some(old),next),old!=next&&
     matches!(old,Move::Idle|Move::Forward|Move::Back)&&matches!(next,Move::Idle|Move::Forward|Move::Back));
   }
  }
  assert!(!walk_stance_change(None,Move::Forward));
 }
 #[test]fn walk_melee_bridge_does_not_replace_special_or_airborne_controller(){
  for walk in [Move::Forward,Move::Back]{
   for strike in [Move::Punch,Move::Heavy,Move::Double,Move::Kick,Move::Sweep]{
    assert!(grounded_melee_walk_change(Some(walk),strike));
    assert!(grounded_melee_walk_change(Some(strike),walk));
   }
   for other in [Move::Jump,Move::DoubleJumpKick,Move::Spin,Move::Super,Move::Throw,Move::Hit,Move::Roll]{
    assert!(!grounded_melee_walk_change(Some(walk),other));
    assert!(!grounded_melee_walk_change(Some(other),walk));
   }
  }
  assert!(!grounded_melee_walk_change(None,Move::Punch));
  assert!(!grounded_melee_walk_change(Some(Move::Punch),Move::Punch));
 }
 #[test]fn extended_melee_bridge_requires_new_identity_or_real_double_restart(){
  for next in [Move::Spin,Move::Super]{
   for old in [Move::Idle,Move::Forward,Move::Back,Move::Punch,Move::Double,Move::Roll]{
    assert!(extended_melee_bridge_change(Some(old),next,true));
    assert!(!extended_melee_bridge_change(Some(old),next,false));
   }
   for old in [Move::Jump,Move::DoubleJumpKick,Move::Hit,Move::Fall,Move::Throw,Move::WallJump50]{
    assert!(!extended_melee_bridge_change(Some(old),next,true));
   }
   assert!(!extended_melee_bridge_change(Some(next),next,true));
   assert!(extended_melee_bridge_change(Some(next),Move::Punch,true));
   assert!(!extended_melee_bridge_change(None,next,true));
  }
  assert!(extended_melee_bridge_change(Some(Move::Double),Move::Double,true));
  assert!(!extended_melee_bridge_change(Some(Move::Double),Move::Double,false));
  assert!(!extended_melee_bridge_change(Some(Move::Punch),Move::Punch,true));
  assert!(!standard_melee_fallback_row("missing_move","missing_clip",0));
 }
 #[test]fn stance_melee_bridge_only_accepts_ordinary_grounded_strikes(){
  for next in [Move::Punch,Move::Heavy,Move::Upper,Move::Low,Move::Double,
   Move::Kick,Move::LowKick,Move::HighKick,Move::Sweep,Move::SourceLowKick,Move::BackKick]{
   assert!(stance_melee_bridge_change(Some(Move::Idle),next));
   assert!(!stance_melee_bridge_change(Some(Move::Block),next));
   assert!(!stance_melee_bridge_change(Some(next),Move::Idle));
   assert!(!stance_melee_bridge_change(None,next));
  }
  for next in [Move::Idle,Move::Forward,Move::Spin,Move::Super,Move::Jump,
   Move::AxeKick,Move::DoubleJumpKick,Move::Throw,Move::Hit,Move::Fall]{
   assert!(!stance_melee_bridge_change(Some(Move::Idle),next));
  }
 }
 #[test]fn grounded_chain_bridge_only_changes_distinct_ordinary_attacks(){
  let ordinary=[Move::Punch,Move::Heavy,Move::Upper,Move::Low,Move::Double,
   Move::Kick,Move::LowKick,Move::HighKick,Move::Sweep,Move::SourceLowKick,Move::BackKick];
  for old in ordinary{
   for next in ordinary{
    assert_eq!(grounded_melee_chain_change(Some(old),next),old!=next);
   }
   for other in [Move::Idle,Move::Forward,Move::Jump,Move::DoubleJumpKick,Move::Spin,
     Move::Super,Move::Throw,Move::Hit,Move::Roll]{
    assert!(!grounded_melee_chain_change(Some(old),other));
    assert!(!grounded_melee_chain_change(Some(other),old));
   }
  }
  assert!(!grounded_melee_chain_change(None,Move::Punch));
 }
 #[test]fn discrete_melee_bridge_is_restricted_to_confirmed_movement_and_attack_families(){
  for old in [Move::DoubleStepForward,Move::BackHandflip,Move::DashBackwards,
    Move::Roll,Move::BackRoll,Move::FrontFlip,Move::BackFlip]{
   for next in [Move::Punch,Move::Heavy,Move::Double,Move::Kick,Move::Sweep]{
    assert!(discrete_melee_bridge_change(Some(old),next));
    assert!(!discrete_melee_bridge_change(Some(next),old));
    assert!(melee_discrete_bridge_change(Some(next),old));
    assert!(!melee_discrete_bridge_change(Some(old),next));
   }
   for next in [Move::Idle,Move::Throw,Move::Hit,Move::AxeKick,Move::DoubleJumpKick,Move::BackFlipKick]{
    assert!(!discrete_melee_bridge_change(Some(old),next));
    assert!(!melee_discrete_bridge_change(Some(next),old));
   }
  }
  for old in [Move::Jump,Move::WallJump50,Move::WallDashForward50,Move::Fall,Move::Hit,Move::Throw,Move::Punch]{
   assert!(!discrete_melee_bridge_change(Some(old),Move::Punch));
   assert!(!melee_discrete_bridge_change(Some(Move::Punch),old));
  }
  assert!(!discrete_melee_bridge_change(None,Move::Punch));
  assert!(!melee_discrete_bridge_change(None,Move::Roll));
 }
 #[test]fn new_attack_entry_discards_compatibility_seeds_but_keeps_consumed_history(){
  let mut a=Actor::new(0.,1.,crate::inventory::Weapon::Fists);
  let current=[Vec3::new(4.,5.,6.);crate::transition::N];
  let previous=current.map(|p|p-Vec3::X);
  a.motion.last_world=Some(current);
  a.motion.previous_world=Some(previous);
  a.motion.turn_handoff=NativeTurnHandoff::new(current,previous,Some(2));
  a.motion.turn_pair_swap=true;
  invalidate_weapon_restart(&mut a);
  assert!(a.motion.turn_handoff.is_none());
  assert!(!a.motion.turn_pair_swap);
  assert_eq!(a.motion.last_world,Some(current));
  assert_eq!(a.motion.previous_world,Some(previous));
  a.motion.turn_handoff=NativeTurnHandoff::new(current,previous,Some(2));
  a.motion.turn_pair_swap=true;
  reset_rapid_movement_entry(&mut a);
  assert!(a.motion.turn_handoff.is_none());
  assert!(!a.motion.turn_pair_swap);
  assert_eq!(a.motion.last_world,Some(current));
  assert_eq!(a.motion.previous_world,Some(previous));
 }
 #[test]fn stance_handoff_is_zero_ticks_for_all_movements(){
  for action in [Move::Forward,Move::Back,Move::Punch,Move::Kick,Move::Jump,Move::Duck,Move::Roll,Move::BackRoll,Move::FrontFlip,Move::BackFlip,Move::DoubleJumpKick,Move::DoubleStepForward,Move::BackHandflip,Move::DashBackwards,Move::WallDashForward50,Move::WallDashForward100]{
   for mid in [None,Some(0),Some(6),Some(12)]{assert_eq!(stance_handoff_ticks(mid,Some(action)),0);}
  }
  assert_eq!(stance_handoff_ticks(None,None),0);
 }
 #[test]fn turn_handoff_starts_at_consumed_pose_in_both_directions(){
  use crate::assets::ClipDb;
  use crate::inventory::Weapon;
  let mut db:ClipDb=serde_json::from_str(include_str!("../assets/fight/clips.json")).unwrap();
  crate::equipment::add_clips(&mut db);crate::ragdoll::add_clips(&mut db);
  let lib=Library{db,pages:vec![],bg:Handle::default(),front:Handle::default()};
  for facing in [1.,-1.]{
   let mut a=Actor::new(0.,facing,Weapon::Fists);
   advance(&mut a,true,&lib);capture(&mut a,&lib);
   let old=current_world(&a,&lib);let start=Vec2::new(a.x,a.motion.elevation);
   a.facing=-facing;
   advance(&mut a,true,&lib);capture(&mut a,&lib);
   assert!(a.motion.blend.is_none(),"turn must not use generic Hermite");
   let shift=(Vec2::new(a.x,a.motion.elevation)-start).extend(0.);
   assert!(shift.is_finite());assert!(old.iter().all(|p|p.is_finite()));
   if let Some(turn)=a.motion.turn_handoff.as_ref(){
    assert_eq!(turn.age,1);
    let duration=turn.interval*2;
    for _ in 1..duration{advance(&mut a,true,&lib);capture(&mut a,&lib);}
   }
   assert!(a.motion.turn_handoff.is_none());assert!(a.motion.blend.is_none());assert_eq!(a.facing,-facing);
   assert!(current_world(&a,&lib).iter().all(|p|p.is_finite()));
  }
 }
 #[test]fn turn_pair_order_uses_original_first_frame_and_keeps_unpaired_anchors(){
  use crate::transition::{Pose,N};
  let clip="high_punch";
  let spec=crate::original_regular_transition::spec("HighPunch",clip).unwrap();
  let selector=crate::original_orientation_loop::selector("HighPunch",clip).unwrap();
  let (_,raw)=crate::original_absolute_pose::raw_frame(clip,spec.first).unwrap();
  let [named,other]=selector.indices.unwrap();
  for facing in [1.,-1.]{
   let current:Pose=std::array::from_fn(|i|Vec3::new(raw[i].x*facing,-raw[i].y,raw[i].z));
   assert_eq!(source_turn_pair_swap(clip,spec.first,&current,facing,selector),Some(false));
   let mut opposite=current;opposite[named].x=0.;opposite[other].x=0.;
   if current[other].x>=current[named].x{opposite[other].x=-1.;}else{opposite[other].x=1.;}
   assert_eq!(source_turn_pair_swap(clip,spec.first,&opposite,facing,selector),Some(true));
   let mut mapped:Pose=std::array::from_fn(|i|Vec3::splat(i as f32));
   let original=mapped;apply_turn_pair_swap(&mut mapped);
   for i in 0..N{
    assert_eq!(mapped[i],original[crate::original_orientation_loop::counterpart(i).unwrap_or(i)]);
   }
   assert_eq!(mapped[18],original[18]);
   apply_turn_pair_swap(&mut mapped);assert_eq!(mapped,original);
  }
 }
 #[test]fn native_direction_idle_uses_exact_verified_weapon_stance(){
  for (name,clip,expected,first,mid) in [
   ("StanceIdle","stance_idle","SetDirectionStanceIdle",3,2),
   ("KatanaIdle","katana_idle","SetDirectionKatanaIdle",3,2),
   ("CompositeGlaiveIdle","composite_glaive_idle","SetDirectionCompositeGlaiveIdle",1,1),
  ]{
   assert_eq!(source_direction_idle_identity(name,clip),Some(expected));
   let spec=crate::original_regular_transition::spec(expected,clip).unwrap();
   assert_eq!((spec.first,spec.midframes),(first,mid));
  }
  assert!(source_direction_idle_identity("KatanaIdle","stance_idle").is_none());
  assert!(source_direction_idle_identity("LaidoKatanaIdle","laido_katana_idle").is_none());
 }
 #[test]fn turn_history_preserves_original_unclamped_entry_seeds(){
  use crate::transition::{Pose,N};
  let current:Pose=std::array::from_fn(|i|Vec3::new(i as f32,2.,3.));
  let previous=current.map(|p|p-Vec3::new(72.,0.,0.));
  let turn=NativeTurnHandoff::new(current,previous,Some(3)).unwrap();
  let (a,b)=crate::original_regular_transition::entry_seeds(&current,&previous,3).unwrap();
  assert_eq!(turn.first,a);assert_eq!(turn.second,b);
  assert_eq!(turn.second[18].x-current[18].x,144.);
  let _=N;
 }
 #[test]fn native_turn_uses_authored_interval_and_reaches_target_without_snap(){
  use crate::transition::N;
  let old=std::array::from_fn(|i|Vec3::new(i as f32,2.,3.));
  let target=old.map(|p|Vec3::new(-p.x,p.y,p.z));
  for mid in [0,1,2,7]{
   let mut turn=NativeTurnHandoff::new(old,old,Some(mid)).unwrap();
   assert_eq!(turn.interval,mid+1);
   let mut last=old;
   for _ in 0..2*(mid+1){last=turn.consume(&target);assert!(last.iter().all(|p|p.is_finite()));}
   assert!(turn.finished());assert_eq!(last,target);
  }
 }
 #[test]fn stance_seed_translation_preserves_relative_pose_and_blend_progress(){
  use crate::transition::{Blend,N};
  let from=std::array::from_fn(|i|Vec3::new(i as f32,2.*i as f32,0.));
  let to=[Vec3::new(1.,2.,3.);N];
  let mut base=Blend::new(from,[Vec3::ZERO;N],8,false,0.);
  base.advance();base.advance();
  let mut moved=base.clone();let shift=Vec2::new(30.,-5.);
  translate_stance_seed(&mut moved,shift);
  let target=to.map(|p|p+shift.extend(0.));
  let expected=base.sample(&to);let actual=moved.sample(&target);
  for i in 0..N{assert!(actual[i].distance(expected[i]+shift.extend(0.))<0.001);}
  assert_eq!(base.elapsed,moved.elapsed);
  assert_eq!(base.duration,moved.duration);
 }
 #[test]fn double_jump_landing_rebinds_flex_without_stance_delay(){
  use crate::assets::ClipDb;
  use crate::inventory::Weapon;
  let mut db:ClipDb=serde_json::from_str(include_str!("../assets/fight/clips.json")).unwrap();
  crate::equipment::add_clips(&mut db);crate::ragdoll::add_clips(&mut db);
  let lib=Library{db,pages:vec![],bg:Handle::default(),front:Handle::default()};
  for facing in [1.,-1.]{
   let mut a=Actor::new(0.,facing,Weapon::Fists);
   a.anim.set(Move::DoubleJumpKick);
   a.anim.tick=4;
   advance(&mut a,true,&lib);capture(&mut a,&lib);
   a.anim.set(Move::Idle);
   advance(&mut a,true,&lib);
   assert!(a.motion.double_jump_rebind_flex);
   assert!(a.motion.turn_handoff.is_none());
   assert!(a.motion.blend.is_none());
   advance_flex(&mut a,&lib);capture(&mut a,&lib);
   assert!(!a.motion.double_jump_rebind_flex);
   advance(&mut a,true,&lib);
   assert!(!a.motion.double_jump_rebind_flex);
   assert!(a.motion.blend.is_none());
   assert!(current_world(&a,&lib).iter().all(|p|p.is_finite()));
  }
 }
 #[test]fn return_to_stance_uses_consumed_pose_and_survives_idle_loop(){
  use crate::assets::ClipDb;
  use crate::inventory::Weapon;
  let mut db:ClipDb=serde_json::from_str(include_str!("../assets/fight/clips.json")).unwrap();
  crate::equipment::add_clips(&mut db);crate::ragdoll::add_clips(&mut db);
  let lib=Library{db,pages:vec![],bg:Handle::default(),front:Handle::default()};
  for facing in [1.,-1.]{
   for action in [Move::Forward,Move::Back,Move::Punch,Move::Kick,Move::Jump,Move::Roll,Move::Block,Move::DoubleStepForward,Move::BackHandflip,Move::DashBackwards]{
    let mut a=Actor::new(0.,facing,Weapon::Fists);
    a.anim.set(action);
    a.anim.tick=4;
    advance(&mut a,true,&lib);capture(&mut a,&lib);
    let from=current_world(&a,&lib);
    a.anim.set(Move::Idle); // Explicit host fallback, no native clock.
    advance(&mut a,true,&lib);capture(&mut a,&lib);
    assert!(a.motion.blend.is_none(),"ordinary action must not create a stance blend: {action:?} {facing}");
    assert_eq!(a.anim.action,Move::Idle);
    let landed=current_world(&a,&lib);
    assert!(landed.iter().all(|p|p.is_finite()));
    assert_eq!(presented(&a,&lib,0.),from);
    assert_eq!(presented(&a,&lib,1.),landed);
    assert!(presented(&a,&lib,0.5).iter().all(|p|p.is_finite()));
    // A looping idle tick cannot reintroduce a transition delay.
    a.motion.sample_tick=100.;
    advance(&mut a,true,&lib);capture(&mut a,&lib);
    assert!(a.motion.blend.is_none(),"idle wrap restarted stance handoff");
    assert!(current_world(&a,&lib).iter().all(|p|p.is_finite()));
   }
  }
 }
}
'''


def double_jump_landing_runtime(physics):
 # Use the same previous/current pose endpoints as the body renderer.
 physics=rep(physics,"pub fn advance_flex(a:&mut Actor,lib:&Library){",
  r'''pub fn advance_flex(a:&mut Actor,lib:&Library){
 if a.motion.double_jump_rebind_flex&&a.motion.ragdoll.is_none(){
  let current=current_world(a,lib);
  let previous=a.motion.last_world.unwrap_or(current);
  crate::flex::rebind_landing(a,&previous,&current);
  a.motion.double_jump_rebind_flex=false;
  return
 }''')
 return physics

def direction_turn_runtime(out):
 # Keep a distinct original Move identity while the host's coarse
 # action remains Idle, so normal attack selection can interrupt it.
 s=out["src/core.rs"]
 s=rep(s,"pub fn clip(&self)->&'static str{","pub fn clip(&self)->&'static str{if let Some((_,clip))=physics::active_direction_entry(self){return clip;}")
 s=rep(s,"if a.anim.action.free()&&a.hp>0.&&a.status.stun==0&&a.motion.ragdoll.is_none()&&!physics::recovering(a){a.facing=crate::original_training_tick::facing_toward(a.x,b.x,a.facing);}if b.anim.action.free()&&b.hp>0.&&b.status.stun==0&&b.motion.ragdoll.is_none()&&!physics::recovering(b){b.facing=crate::original_training_tick::facing_toward(b.x,a.x,b.facing);}",
       "let ap=physics::event_pivot(a).x;let bp=physics::event_pivot(b).x;physics::request_source_direction(a,bp,&lib);physics::request_source_direction(b,ap,&lib);")
 s=rep(s,"a.facing=crate::original_training_tick::facing_toward(a.x,bag.live_pivot()[0],a.facing);","physics::request_source_direction(a,bag.live_pivot()[0],lib);")
 s=rep(s,"fn animate_with_transition_context(a:&mut Actor,desired:Move,lib:&Library,enemy_reaction:Option<&'static str>,ordinary_selected:bool,selected_entry:Option<(Move,Option<crate::combat_timing::Window>)>){",
       "fn animate_with_transition_context(a:&mut Actor,desired:Move,lib:&Library,enemy_reaction:Option<&'static str>,ordinary_selected:bool,selected_entry:Option<(Move,Option<crate::combat_timing::Window>)>){\n physics::dispatch_source_direction(a,desired,lib);")
 s=rep(s,"a.anim=Animator{action,tick:0,connected:false,hit_mask:0,clock:None};a.reaction=None;","physics::retire_itu_locomotion_cycle(a,action);physics::finish_source_direction(a);a.anim=Animator{action,tick:0,connected:false,hit_mask:0,clock:None};a.reaction=None;")
 out["src/core.rs"]=s
 s=out["src/combat_timing.rs"]
 s=rep(s,"fn source_base_window(a:&Actor,lib:&Library)->Option<Window>{","fn source_base_window(a:&Actor,lib:&Library)->Option<Window>{\n if let Some((name,clip))=crate::physics::active_direction_entry(a){let len=lib.db.clips.get(clip)?.frames.len();return Window::from_spec(spec_for(name,clip)?,len);}")
 out["src/combat_timing.rs"]=s
 s=out["src/physics.rs"]
 s=rep(s,"pub struct MotionState{","pub struct MotionState{direction_pending:Option<(&'static str,&'static str)>,direction_entry:Option<(&'static str,&'static str)>,")
 s=rep(s,"pub fn source_move(a:&Actor)->Option<&'static str>{","pub fn source_move(a:&Actor)->Option<&'static str>{if let Some((name,_))=active_direction_entry(a){return Some(name);}")
 s=rep(s,"fn motion(a:&Actor)->Option<&'static Motion>{","fn motion(a:&Actor)->Option<&'static Motion>{if let Some((name,_))=active_direction_entry(a){return data().moves.get(name);}")
 s=rep(s,"pub fn advance(a:&mut Actor,first_half:bool,lib:&Library){","pub fn advance(a:&mut Actor,first_half:bool,lib:&Library){\n if a.anim.action!=Move::Idle||a.reaction.is_some()||a.motion.ragdoll.is_some(){finish_source_direction(a);}")
 s+=r'''
/// Original SetDirectionTransition rows have priority 2 during Fight.
/// Match the already resolved equipped stance, never a similarly named
/// clip from another weapon family. The exact resources are imported
/// from the original APK before the native absolute-pose catalogue.
fn source_direction_transition(idle:&str)->Option<(&'static str,&'static str)>{
 Some(match idle{
  "KatanaIdle"|"SetDirectionKatanaIdle"=>("SetDirectionKatanaTransition","katana_transition"),
  "AxesIdle"|"SetDirectionAxesIdle"=>("SetDirectionAxeTransition","axe_transition"),
  "SpearIdle"|"SetDirectionSpearIdle"=>("SetDirectionSpearTransition","spear_transition"),
  "StaffIdle"|"SetDirectionStaffIdle"=>("SetDirectionStaffTransition","staff_transition"),
  "GlaiveIdle"|"SetDirectionGlaiveIdle"=>("SetDirectionGlaiveTransition","glaive_transition"),
  "TwoHandedIdle"|"SetDirectionTwoHandedIdle"=>("SetDirectionTwoHandedTransition","two_hand_transition"),
  "CompositeScytheIdle"|"SetDirectionCompositeScytheIdle"=>("SetDirectionCompositeScytheTransition","composite_scythe_transition"),
  "CompositeSwordIdle"=>("SetDirectionCompositeSwordTransition","composite_sword_transition"),
  "OneHandedSwordIdle"|"SetDirectionOneHandedSwordIdle"=>("SetDirectionOneHandedSwordTransition","one_handed_sword_transition"),
  "LightKatanaIdle"|"SetDirectionLightKatanaIdle"=>("SetDirectionLightKatanaTransition","katana_transition"),
  _=>return None,
 })
}
pub(crate) fn active_direction_entry(a:&Actor)->Option<(&'static str,&'static str)>{
 if a.anim.action!=Move::Idle||a.reaction.is_some()||a.motion.ragdoll.is_some(){return None}
 a.motion.direction_entry
}
pub(crate) fn finish_source_direction(a:&mut Actor){
 let retired=a.motion.direction_entry.take();
 a.motion.direction_pending=None;
 // An admitted source turn owns a distinct clock even though the
 // host action is Idle. If the turn is cancelled before a new action
 // enters, discard that clock, not the last consumed physical poses.
 // When the caller has already entered a different action/reaction,
 // its new clock and scheduled events must remain authoritative.
 if retired.is_some()&&a.anim.action==Move::Idle&&a.reaction.is_none(){
  a.anim.clock=None;a.anim.tick=0;
  invalidate_weapon_restart(a);
 }
}
/// SetDirection explicitly compares the two NPivot nodes. Keep the
/// existing host dead zone at equal/near-equal pivots and do not turn
/// during a protected animation, ragdoll or physical recovery.
pub(crate) fn request_source_direction(a:&mut Actor,target_x:f32,lib:&Library){
 if !a.anim.action.free()||a.hp<=0.||a.status.stun!=0||a.motion.ragdoll.is_some()||recovering(a)||
  a.reaction.is_some()||!crate::combat_timing::may_change_free_move(a,Move::Idle){return}
 if source_live_local_animation(a).is_some_and(|s|s.uninterrupt||s.semi_uninterrupt||s.tags.contains(&"Physical")){return}
 let direction=crate::original_training_tick::facing_toward(event_pivot(a).x,target_x,a.facing);
 if direction==a.facing{return}
 let mut idle=a.clone();finish_source_direction(&mut idle);idle.anim.set(Move::Idle);
 let entry=source_move(&idle).and_then(source_direction_transition);
 a.facing=direction;
 a.motion.direction_pending=entry.filter(|(name,clip)|{
  if a.source_skeleton_compatible==Some(false){return false}
  let Some(spec)=crate::original_regular_transition::spec(name,clip)else{return false};
  let Some(count)=crate::original_absolute_pose::frame_count(clip)else{return false};
  lib.db.clips.get(*clip).is_some_and(|c|c.frames.len()==count)&&spec.first<count&&
   crate::original_orientation_loop::selector(name,clip).is_some()
 });
}
/// The source turn has no attack lock. A selected attack or movement
/// keeps priority; an idle decision consumes the pending original entry.
pub(crate) fn dispatch_source_direction(a:&mut Actor,desired:Move,lib:&Library){
 if desired!=Move::Idle||!a.anim.action.free()||a.reaction.is_some()||a.hp<=0.||a.status.stun!=0||a.motion.ragdoll.is_some()||recovering(a){
  finish_source_direction(a);return
 }
 let Some(entry)=a.motion.direction_pending.take()else{return};
 let old_entry=a.motion.direction_entry;
 let old_anim=a.anim.clone();
 a.motion.direction_entry=Some(entry);a.anim.set(Move::Idle);a.anim.tick=0;
 if let Some(w)=crate::combat_timing::window(a,lib){
  a.anim.begin_source(w);
  // A new exact native cursor must start from the physical pose, not
  // a prior idle/turn cursor or planned event with the same age.
  invalidate_weapon_restart(a);
 }else{
  a.motion.direction_entry=old_entry;a.anim=old_anim;
 }
}
#[cfg(test)]mod source_direction_dispatch_tests{
 use super::*;
 #[test]fn exact_turn_entry_and_attack_cancellation(){
  use crate::assets::ClipDb;
  let mut db:ClipDb=serde_json::from_str(include_str!("../assets/fight/clips.json")).unwrap();
  crate::equipment::add_clips(&mut db);crate::ragdoll::add_clips(&mut db);
  let lib=Library{db,pages:vec![],bg:Handle::default(),front:Handle::default()};
  let entry=source_direction_transition("KatanaIdle").unwrap();
  assert_eq!(entry,("SetDirectionKatanaTransition","katana_transition"));
  assert!(source_direction_transition("LaidoKatanaIdle").is_none());
  assert!(lib.db.clips.contains_key(entry.1));
  assert!(crate::original_absolute_pose::frame_count(entry.1).is_some());
  for facing in [1.,-1.]{
   let mut a=Actor::new(0.,facing,crate::inventory::Weapon::Katana);
   advance(&mut a,true,&lib);capture(&mut a,&lib);
   let last=a.motion.last_world;
   let previous=a.motion.previous_world;
   a.facing=-facing;a.motion.direction_pending=Some(entry);
   a.motion.planned_event=Some((entry.0,Move::Idle,entry.1,0,1));
   dispatch_source_direction(&mut a,Move::Idle,&lib);
   assert_eq!(active_direction_entry(&a),Some(entry));
   assert_eq!(source_move(&a),Some(entry.0));assert_eq!(a.clip(),entry.1);
   assert!(a.anim.source_clock().is_some());
   assert!(a.motion.planned_event.is_none(),"new turn may not inherit prior event");
   a.motion.planned_event=Some((entry.0,Move::Idle,entry.1,0,1));
   dispatch_source_direction(&mut a,Move::Punch,&lib);
   assert!(active_direction_entry(&a).is_none());
   assert!(a.anim.source_clock().is_none(),"retired turn clock may not drive idle or attack");
   assert_eq!(a.anim.tick,0);
   assert!(a.motion.planned_event.is_none());
   assert_eq!(a.motion.last_world,last);
   assert_eq!(a.motion.previous_world,previous);
   // A late cleanup after actual attack entry must keep that attack's
   // clock and pending events rather than reset the new controller.
   a.anim.set(Move::Punch);
   let w=crate::combat_timing::window(&a,&lib).expect("punch window");
   a.anim.begin_source(w);
   let tick=a.anim.tick;
   a.motion.direction_entry=Some(entry);
   a.motion.planned_event=Some(("Punch",Move::Punch,a.clip(),0,1));
   let event=a.motion.planned_event;
   finish_source_direction(&mut a);
   assert!(active_direction_entry(&a).is_none());
   assert!(a.anim.source_clock().is_some());
   assert_eq!(a.anim.tick,tick);
   assert_eq!(a.motion.planned_event,event);
  }
 }
}
'''
 out["src/physics.rs"]=s

def airborne_seed_history(s):
 # The authored jump height is already in the absolute source frames.
 # The legacy elevation channel, on the other hand, is an external
 # impulse integrated separately by advance(). Record that channel
 # alongside the world-space history, never infer it from body height.
 s=rep(s,"pub struct MotionState{","pub struct MotionState{last_world_elevation:Option<f32>,previous_world_elevation:Option<f32>,")
 s=rep(s,"a.motion.previous_world=a.motion.last_world.replace(p);",
  "a.motion.previous_world=a.motion.last_world.replace(p);a.motion.previous_world_elevation=a.motion.last_world_elevation.replace(a.motion.elevation);")
 # Regular is currently admitted only at zero external height/speed.
 # Its sample path adds the current external height separately.
 # After landing, the previous captured pose can still contain that
 # offset: remove only the known old external component for these
 # standard-rig aerial entries, keeping all authored Y and Z motion.
 s=rep(s,"let prev=regular_entry_previous(&a.motion)?;",
  "let prev=regular_entry_previous(&a.motion)?;let prev=airborne_regular_previous(&a.motion,a.anim.action,prev);")
 return s+r'''
fn airborne_regular_previous(m:&MotionState,action:Move,previous:crate::transition::Pose)->crate::transition::Pose{
 if !matches!(action,Move::AxeKick|Move::BackFlipKick|Move::DoubleJumpKick)||
    m.elevation!=0.||m.vertical_speed!=0.{return previous}
 let elevation=if m.advanced_since_capture{m.last_world_elevation}else{m.previous_world_elevation};
 if let Some(y)=elevation.filter(|y|y.is_finite()&&*y>=0.){
  previous.map(|p|p-Vec3::Y*y)
 }else{previous}
}
#[cfg(test)]mod airborne_regular_history_tests{
 use super::*;
 #[test]fn authored_jump_y_is_preserved_and_only_external_height_is_removed(){
  let mut a=Actor::new(0.,1.,crate::inventory::Weapon::Fists);
  let pose:crate::transition::Pose=std::array::from_fn(|i|Vec3::new(i as f32,80.+i as f32,3.));
  let prior=pose.map(|p|p+Vec3::Y*12.);
  let older=pose.map(|p|p+Vec3::Y*28.);
  a.motion.last_world=Some(prior);
  a.motion.previous_world=Some(older);
  a.motion.last_world_elevation=Some(12.);
  a.motion.previous_world_elevation=Some(28.);
  for action in [Move::AxeKick,Move::BackFlipKick,Move::DoubleJumpKick]{
   for advanced in [true,false]{
    a.motion.advanced_since_capture=advanced;
    let prev=regular_entry_previous(&a.motion).unwrap();
    assert_eq!(airborne_regular_previous(&a.motion,action,prev),pose);
    let current=pose.map(|p|p+Vec3::new(1.,2.,3.));
    let normalized=airborne_regular_previous(&a.motion,action,prev);
    let (seed0,seed1)=crate::original_regular_transition::entry_seeds(&current,&normalized,2).unwrap();
    assert_eq!(seed0,pose);
    assert_eq!(seed1,current.map(|p|p+Vec3::new(1.,2.,3.)));
    assert_eq!(airborne_regular_previous(&a.motion,Move::Punch,prev),prev);
   }
  }
  a.motion.previous_world_elevation=Some(0.);
  a.motion.advanced_since_capture=false;
  assert_eq!(airborne_regular_previous(&a.motion,Move::AxeKick,pose),pose);
  a.motion.previous_world_elevation=None;
  assert_eq!(airborne_regular_previous(&a.motion,Move::AxeKick,pose),pose);
  a.motion.elevation=5.;
  a.motion.previous_world_elevation=Some(28.);
  assert_eq!(airborne_regular_previous(&a.motion,Move::AxeKick,older),older);
 }
}
'''

def audit_original_turn_rows(root):
 import hashlib,xml.etree.ElementTree as ET
 xml=root/"source_data/config/animations/moves.xml"
 assert hashlib.sha256(xml.read_bytes()).hexdigest()=="9fdcce0387db79376ca8506663f1f6de76cd07568e142ff3a9c2596b8c645d14"
 rows=[]
 for m in ET.parse(xml).getroot().findall("./Moves/Move"):
  name=m.get("Name","");clip=m.get("FileName","")
  if any(k in (name+" "+clip).lower() for k in ("turn","reverse","direction","idle","stance","step_forward","step_backward","step_back")):
   rows.append({"attrs":dict(m.attrib),"conditions":ET.tostring(m.find("Conditions"),encoding="unicode") if m.find("Conditions") is not None else None,"transitions":ET.tostring(m.find("Transitions"),encoding="unicode") if m.find("Transitions") is not None else None})
 report={"xml_sha256":hashlib.sha256(xml.read_bytes()).hexdigest(),"candidate_rows":rows,"scope":"candidate source moves, not proof of actor turn dispatch"}
 (root/"analysis/native_turn_rows.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
 print("RF_NATIVE_TURN_ROWS",json.dumps(report,ensure_ascii=True,separators=(",",":")),flush=True)

def duck_source(root):
 import xml.etree.ElementTree as ET
 rows=[m for m in ET.parse(root/"source_data/config/animations/moves.xml").getroot().findall("./Moves/Move") if m.get("Name")=="Duck"]
 assert len(rows)==1,"original Duck move"
 row=rows[0];keys=[(k.get("Type"),k.get("PressType")) for k in row.findall("./Conditions//Key")]
 assert ("Down","Tap") in keys,keys
 clip=row.get("FileName","")
 assert clip.endswith(".bytes"),clip
 clip=clip[:-6]
 assert clip and all(c.isalnum() or c=="_" for c in clip),clip
 print("RF_SOURCE_DUCK",clip,keys,flush=True)
 return clip

def duck_runtime(out,clip):
 out["src/animation.rs"]=rep(out["src/animation.rs"],"DodgeReverseKick, DodgeKick }","DodgeReverseKick, DodgeKick, Duck }")
 out["src/animation.rs"]=rep(out["src/animation.rs"],'use Move::*;match (self,w.armed()) {','use Move::*;match (self,w.armed()) {\n            (Duck,_)=>'+json.dumps(clip)+',')
 out["src/core.rs"]=rep(out["src/core.rs"],"pub fn clip(&self)->&'static str{","pub fn clip(&self)->&'static str{if self.anim.action==Move::Duck{return self.anim.action.clip(self.weapon);}")
 out["src/core.rs"]=rep(out["src/core.rs"],"||desired.wall_name().is_some()||desired.ordinary_kick_name().is_some()","||desired==Move::Duck||desired.wall_name().is_some()||desired.ordinary_kick_name().is_some()")
 out["src/physics.rs"]=rep(out["src/physics.rs"],"pub fn source_move(a:&Actor)->Option<&'static str>{","pub fn source_move(a:&Actor)->Option<&'static str>{if a.anim.action==Move::Duck{return Some(\"Duck\");}")
 out["src/physics.rs"]=rep(out["src/physics.rs"],"fn motion(a:&Actor)->Option<&'static Motion>{","fn motion(a:&Actor)->Option<&'static Motion>{if a.anim.action==Move::Duck{return data().moves.get(\"Duck\");}")
 for file,start in [("src/combat_timing.rs","Move::Jump|Move::Roll|Move::BackRoll"),("src/physics.rs","Move::Roll|Move::BackRoll")]:
  suffix="|Move::FrontFlip|Move::BackFlip|Move::ItuSpinCooldown|Move::DoubleStepForward|Move::BackHandflip|Move::DashBackwards|Move::WallJump50|Move::WallJump100|Move::WallJump200|Move::WallJump250|Move::WallDashForward50|Move::WallDashForward100|Move::WallJump50Pvp|Move::WallJump100Pvp|Move::WallJump200Pvp|Move::WallJump250Pvp)"
  old="matches!(a.anim.action,"+start+suffix
  out[file]=rep(out[file],old,old.replace("matches!(a.anim.action,","matches!(a.anim.action,Move::Duck|"))
 out["src/equipment.rs"]=rep(out["src/equipment.rs"],'Move::Spin=>"Spin",','Move::Spin=>"Spin",Move::Duck=>"Duck",')
 out["src/core.rs"]+=r'''
#[cfg(test)]mod duck_input_regression{
 use super::*;
 use crate::original_key_buffer::NativeKeyHistory;
 #[test]fn duck_is_one_shot_not_backward_stride_or_block(){
  use crate::assets::ClipDb;
  let mut db:ClipDb=serde_json::from_str(include_str!("../assets/fight/clips.json")).unwrap();
  crate::equipment::add_clips(&mut db);crate::ragdoll::add_clips(&mut db);
  let lib=Library{db,pages:vec![],bg:Handle::default(),front:Handle::default()};
  for facing in [1.,-1.]{
   let mut a=Actor::new(0.,facing,crate::inventory::Weapon::Fists);
   let mut c=Controls::default();let mut h=NativeKeyHistory::default();
   assert!(lib.db.clips.contains_key(Move::Duck.clip(a.weapon)),"Duck original runtime frames missing");
   assert!(crate::original_regular_transition::spec("Duck",Move::Duck.clip(a.weapon)).is_some(),"Duck original transition missing");
   c.down=true;c.native_advanced_events.push(h.press_event(5).unwrap());
   assert_eq!(player_control_action(&mut c,&a,None,None,&lib),Move::Duck);
   c.roll_tap=None;
   animate(&mut a,Move::Duck,&lib);
   assert_eq!(physics::source_move(&a),Some("Duck"));
   assert!(a.anim.source_clock().is_some());
   assert_eq!(player_control_action(&mut c,&a,None,None,&lib),Move::Idle);
   let mut h=NativeKeyHistory::default();let press=h.press_event(5).unwrap();h.release_event(5);
   let mut c=Controls::default();c.native_advanced_events.push(press);
   let a=Actor::new(0.,facing,crate::inventory::Weapon::Fists);
   assert_eq!(player_control_action(&mut c,&a,None,None,&lib),Move::Duck);
  }
 }
}
'''

def clear_consumed_double(source):
 return rep(source,"if previous_sequence.is_some(){c.double=false;}","if previous_sequence.is_some(){c.double = false;}").replace("c.double=false;","c.double=false;c.native_punch_sequence=None;")

def advance_fixed_tick_input_history(source):
 # The early special-consume helper clears its batch but does not own
 # the simulation tick. Its caller will reach the normal tick cleanup.
 # Exclude that exact reset to avoid advancing the history twice.
 special="c.grab=false;c.grab_direction=None;c.roll_tap=None;c.wall_tap=None;c.native_stick_gesture=None;"
 assert source.count(special)==1, "special attack cleanup anchor"
 before,after=source.split(special)
 tap="c.roll_tap=None;"
 assert before.count(tap)+after.count(tap)==2, "bag and fight tick cleanup anchors"
 cleanup=tap+"c.wall_tap=None;c.native_stick_gesture=None;c.native_directional_attack=None;c.native_advanced_events.clear();c.native_physical_batch.clear();c.native_advanced_candidates.clear();c.native_weapon_priority_candidates.clear();let _=c.stick_history.advance();"
 return special.join(part.replace(tap,cleanup) for part in (before,after))

def apply(root):
 audit_original_turn_rows(root)
 write_explicit_move_priorities(root)
 write_projectile_geometry(root)
 # Inspect source-authored child attacks and original model/animation
 # references in the unpacked release. Record exact XML, not substitute
 # sprite radii. The source moves hash is verified by native edge overlay.
 import xml.etree.ElementTree as ET
 rule_file=root/"assets/data/magic_attack_preview7.json"
 if rule_file.is_file():
  rules=json.loads(rule_file.read_text(encoding="utf-8"))
  print("RF_BAG_MAGIC_ATTACK_RULES",json.dumps(rules,ensure_ascii=True,separators=(",",":")),flush=True)
  child_names={v["child"] for v in rules.values()}
  moves=root/"source_data/config/animations/moves.xml"
  if moves.is_file():
   tree=ET.parse(moves).getroot()
   for move in tree.iter():
    if move.get("Name") in child_names:
     print("RF_BAG_SOURCE_CHILD",ET.tostring(move,encoding="unicode").replace("\n"," "),flush=True)
   for move in tree.iter():
    name=move.get("Name","")
    if any(v in name.lower() for v in ("ranged","throwing","missile","projectile")) and move.find("Intervals") is not None:
     print("RF_BAG_SOURCE_RANGED",ET.tostring(move,encoding="unicode").replace("\n"," "),flush=True)
  # Discover actual candidate files by their original names, preserving
  # all matches rather than guessing child-model aliases.
  for file in sorted((root/"source_data").rglob("*")):
   if not file.is_file():continue
   if any(v in file.name.lower() for v in ("magic","missile","ranged","projectile","throwing")):
    print("RF_BAG_SOURCE_ASSET",str(file.relative_to(root)),flush=True)
 # Targeted player-perk evidence, from the composed Rust release source
 # before training overlay. Never infer ownership from available moves.
 # Output only nearby source lines concerning ownership/progression.
 import re
 for relative in ("src/profile.rs","src/save_system.rs","src/campaign.rs","src/content.rs","src/core.rs"):
  file=root/relative
  if not file.is_file():
   print("RF_PLAYER_PERK_SOURCE_MISSING",relative,flush=True)
   continue
  matches=[]
  for i,line in enumerate(file.read_text(encoding="utf-8").splitlines(),1):
   for m in list(re.finditer(r"(?i)perk|talent|skill.point|learned|unlocked",line))[:8]:
    matches.append({"line":i,"excerpt":line[max(0,m.start()-110):m.end()+160]})
    if len(matches)>=24:break
   if len(matches)>=24:break
  print("RF_PLAYER_PERK_SOURCE",json.dumps({"file":relative,"matches":matches},ensure_ascii=True),flush=True)
 write_toggle(root)
 out={name:fn((root/name).read_text(encoding="utf-8")) for name,fn in PATCH.items()}
 out["src/input.rs"]=flip_input(out["src/input.rs"])
 out["src/combat_timing.rs"]=wall_intervals_timing(wall_runtime_timing(itu_spin_timing(flip_timing((root/"src/combat_timing.rs").read_text(encoding="utf-8")))))
 out["src/combat_timing.rs"]=frame_shift_timing(out["src/combat_timing.rs"])
 out["src/core.rs"]=wall_intervals_core(wall_runtime_core(horizontal_dash_core(itu_spin_core(out["src/core.rs"]))))
 out["src/animation.rs"]=wall_runtime_animation(out["src/animation.rs"])
 out["src/core.rs"]=advance_fixed_tick_input_history(out["src/core.rs"])
 # A consumed double command clears only its own latch. Physical event
 # queues belong to the fixed-tick dispatcher and explicit capture gates.
 # In particular refresh_player_advanced_candidates may reset an old
 # sequence while a new batch is already waiting to be consumed.
 out["src/core.rs"]=clear_consumed_double(out["src/core.rs"])
 out["src/physics.rs"]=wall_intervals_physics(wall_runtime_physics(horizontal_dash_physics(itu_spin_physics(itu_regular_physics(itu_physics(flip_physics((root/"src/physics.rs").read_text(encoding="utf-8"))))))))
 out["src/physics.rs"]=double_jump_landing_runtime(smooth_stance_physics(frame_shift_physics(out["src/physics.rs"])))
 # The same preceding consumed pose must authorize both the clock and
 # the Regular buffer, even if capture has not yet run.
 out["src/physics.rs"]=rep(out["src/physics.rs"],"if c.age()==0{return a.motion.kinematic.is_some()&&a.motion.previous_world.is_some()}",
 "if c.age()==0{return a.motion.kinematic.is_some()&&regular_entry_previous(&a.motion).is_some()}")
 out["src/original_throw_controller.rs"]=wall_intervals_throw((root/"src/original_throw_controller.rs").read_text(encoding="utf-8"))
 out["src/original_regular_transition.rs"]=wall_regular(itu_regular((root/"src/original_regular_transition.rs").read_text(encoding="utf-8")))
 # Query the actual prepared Regular entry rather than the unshifted XML
 # default when the live interval reader has a matching consumed cursor.
 out["src/original_regular_transition.rs"]=rep(out["src/original_regular_transition.rs"],
 "pub(crate) fn reported_index(&self,age:u32)->i32{",
 "pub(crate) fn entry_first_frame(&self)->Option<i32>{i32::try_from(self.first).ok()}\n pub(crate) fn reported_index(&self,age:u32)->i32{")
 out["src/rendering.rs"]=itu_rendering((root/"src/rendering.rs").read_text(encoding="utf-8"))
 duck_runtime(out,duck_source(root))
 direction_turn_runtime(out)
 # The source-alignment overlays replace the entire Regular entry-spec
 # region. Install the history helper at module scope after composition
 # if that replacement removed it. Never install a duplicate definition.
 if "fn regular_entry_previous(" not in out["src/physics.rs"]:
  out["src/physics.rs"]+=r'''
/// The immediately preceding consumed physics pose, independent of capture cadence.
fn regular_entry_previous(state:&MotionState)->Option<crate::transition::Pose>{
 if state.advanced_since_capture{state.last_world}else{state.previous_world}
}
'''
 assert out["src/physics.rs"].count("fn regular_entry_previous(")==1
 out["src/physics.rs"]=airborne_seed_history(out["src/physics.rs"])
 # The one-selection logical handoff is retired at physical consumption.
 out["src/physics.rs"]=rep(out["src/physics.rs"],"state.advanced_since_capture=true;",
 "state.completed_attack_handoff=false;state.itu_uncaptured_seed=None;state.advanced_since_capture=true;")
 for name,value in out.items():(root/name).write_text(value,encoding="utf-8")
 install_dojo_new_home(root)
 print("Experimental Home target switch wired to existing combat AI and source weapon pool")
def preflight():
 # Compose the real pacing gate with the wall interval rewrite.
 pacing=ast.parse((Path(__file__).parent/"apply_source_combat_pacing.py").read_text(encoding="utf-8"))
 gate=next(n.value for n in ast.walk(pacing) if isinstance(n,ast.Constant) and isinstance(n.value,str) and "pub(crate) fn may_change_free_move(_a:&Actor,_desired:Move)->bool" in n.value)
 composed=wall_intervals_timing(gate)
 assert 'crate::physics::wall_interval(a,"Uninterrupt")==Some(false)' in composed
 assert 'crate::physics::wall_interval(a,"SemiUninterrupt")==Some(false)' in composed
 assert "if a.anim.action==desired{return true;}" in composed
 assert "\n true\n}" in composed
 # Verify the exact stance handoff rewrite without the full source pack.
 stance_fixture="pub struct MotionState{\nlet mid=motion(a).map(|m|m.midframes).unwrap_or(2).min(6);\nif regular.is_some(){state.blend=None;}else if changed {state.blend=if state.kinematic.is_some()&&mid>0{Some(Blend::new(old,velocity,mid*RATIO,false,0.))}else{None};}\nlet mut p=target;"
 stance=smooth_stance_physics(stance_fixture)
 assert "else if changed&&action!=Move::Idle" in stance
 assert "!action.free()&&!discrete_movement_followup(action)&&action.wall_name().is_none()" in stance
 assert "Blend::new(old,velocity,stance_ticks,false,0.)" in stance
 assert "translate_stance_seed(blend,delta);" in stance
 assert "NativeTurnHandoff::new(old,turn_previous,turn_mid)" in stance
 assert "walk_stance_change(state.sampled_action,action)" in stance
 assert "else if let Some(swap)=walk_swap" in stance
 assert "grounded_melee_walk_change(state.sampled_action,action)" in stance
 assert "grounded_melee_chain_change(state.sampled_action,action)" in stance
 assert "discrete_melee_bridge_change(state.sampled_action,action)" in stance
 assert "||melee_chain||movement_melee||melee_movement" in stance
 assert "melee_discrete_bridge_change(state.sampled_action,action)" in stance
 assert "&&discrete_base_entry&&" in stance
 assert "stance_melee_bridge_change(state.sampled_action,action)" in stance
 assert "else if no_interp_melee" in stance
 assert "||melee_movement||melee_idle||melee_extended" in stance
 assert "extended_melee_bridge_change(state.sampled_action,action,changed)" in stance
 assert "&&melee_base_entry&&extended_melee_target&&" in stance
 assert "&&melee_base_entry&&" in stance
 assert "action.free()||grounded_melee_bridge_action(action)" in stance
 assert "source_turn_pair_swap(turn_clip,spec.first,&old,a.facing,selector)" in stance
 assert "if state.turn_pair_swap{apply_turn_pair_swap(&mut target);}" in stance
 assert "fn stance_handoff_ticks(_midframes:Option<u32>,_previous:Option<Move>)->u32{0}" in stance
 assert "state.double_jump_rebind_flex=double_jump_landing;" in stance
 assert "state.movement_followup_ticks=if state.sampled_action.is_some_and(discrete_movement_followup){u8::MAX}else{6}" in stance
 assert "state.sampled_action.is_some_and(action_followup)" in stance
 assert "fn ordinary_attack_end_ready" in stance
 assert "Move::Jump|Move::Roll|Move::BackRoll|Move::FrontFlip|Move::BackFlip|Move::Duck" in stance
 assert "Blend::new(old,[Vec3::ZERO;crate::transition::N],2,false,0.)" not in stance
 aerial=airborne_seed_history("pub struct MotionState{\na.motion.previous_world=a.motion.last_world.replace(p);\nlet prev=regular_entry_previous(&a.motion)?;")
 assert "last_world_elevation.replace(a.motion.elevation)" in aerial
 assert "airborne_regular_previous(&a.motion,a.anim.action,prev)" in aerial
 landing=double_jump_landing_runtime("pub fn advance_flex(a:&mut Actor,lib:&Library){original_body}")
 assert "crate::flex::rebind_landing(a,&previous,&current);" in landing
 assert "return_to_stance_uses_consumed_pose_and_survives_idle_loop" in stance
 source=Path(__file__).read_text(encoding="utf-8")
 assert "let desired=player_control_gameplay(c,a,None,lib)" in source
 assert "player_control_gameplay(&mut c,a,Some(b),&lib)" in source
 # Exercise the actual alpha-mask exporter without external resources.
 class MaskFixture:
  size=(4,3)
  def tobytes(self):return bytes([255,0,255,255,255,128,255,255,0,0,255,255])
 masks=dojo_new_opaque_rects(MaskFixture())
 assert len(masks)==2
 assert abs(sum((r[2]-r[0])*(r[3]-r[1]) for r in masks)-8/12)<1e-8
 import xml.etree.ElementTree as ET
 dojo=ET.fromstring(dojo_new_xml())
 assert (dojo.get("Width"),dojo.get("Height"),dojo.get("Floor"),dojo.get("Wall"))==("1960","560","80","80")
 art=[e for layer in dojo for e in layer if e.tag in ("Image","SimpleEffect")]
 assert len(art)==26 and {e.get("ClassName") for e in art}==set(DOJO_NEW_RECTS)
 floor_rows=[dict(name=e.get("ClassName"),source_xml=dict(e.attrib),source_layer=9,native_layer={"factor":1.,"scaling":True},tint=[0.,0.,0.,1.],front=True,transparency=[]) for e in art if e.get("ClassName") in ("dojo_floor_1","dojo_floor_2")]
 assert len(dojo_floor_span(floor_rows))==8
 assert not DOJO_LEAVES_ENABLED
 # Exercise the actual final Rust rewrite, not a separately maintained model.
 sample="if previous_sequence.is_some(){c.double=false;}\nlet next=c.native_advanced_events.take_main();\nc.double=false;"
 rewritten=clear_consumed_double(sample)
 assert rewritten=="if previous_sequence.is_some(){c.double = false;}\nlet next=c.native_advanced_events.take_main();\nc.double=false;c.native_punch_sequence=None;"
 assert ".clear()" not in rewritten
 from apply_original_training_live import core as endless_core,ui as endless_ui,campaign as endless_campaign
 from apply_original_training_home import core as home_core,input_patch,ui as home_ui
 from apply_original_training_bag import core as bag_core
 root=Path(__file__).parent;t=ast.parse((root/"apply_vs_boss.py").read_text(encoding="utf-8"))
 data=next(json.loads(ast.literal_eval(n.value.args[0])) for n in t.body if isinstance(n,ast.Assign) and any(isinstance(v,ast.Name) and v.id=="PATCHES" for v in n.targets))
 composed_core=core(bag_core(home_core(endless_core(data["src/core.rs"]["content"]))))
 assert "reset_home_target" in composed_core
 assert composed_core.count("let desired=c.action(a.facing);\n // Consume the lower-diagonal tap")==1
 assert "c.roll_tap=None;\n if a.anim.action.free()" in composed_core
 assert "let home_target=f.home_target;let home_equipment_rng=f.home_equipment_rng;*f=Fight{ready,wins,home_target,home_equipment_rng,..default()};" in campaign(endless_campaign(data["src/campaign.rs"]["content"]))
 assert "HomeTarget::Rival" in input_(input_patch(data["src/input.rs"]["content"]))
 assert "HomeTarget::Rival" in ui(home_ui(endless_ui(data["src/ui.rs"]["content"])))
 # Exercise the actual version-locked flex source and preceding overlay,
 # without importing the latter's top-level file writes or reading the APK.
 t=ast.parse((root/"apply_physics60.py").read_text(encoding="utf-8"))
 data=next(json.loads(ast.literal_eval(n.value.args[0])) for n in t.body if isinstance(n,ast.Assign) and any(isinstance(v,ast.Name) and v.id=="PATCHES" for v in n.targets))
 preceding=ast.parse((root/"apply_source_physics_state_throw.py").read_text(encoding="utf-8"))
 fn=next(n for n in preceding.body if isinstance(n,ast.FunctionDef) and n.name=="flex")
 scope={"rep":rep}
 exec(compile(ast.Module(body=[fn],type_ignores=[]),"<source_physics_flex>","exec"),scope)
 composed=flex(scope["flex"](data["src/flex.rs"]["content"]))
 assert "s.step_in_arena(pose,bounds)" in composed
 assert "s.step(&pose);" in composed
 assert "let [left,right]=flex_arena_limits(pose,bounds);" in composed
 assert "p.x=p.x.clamp(left,right);" in composed
 assert "p.x.clamp(left+margin,right-margin)" not in composed
 # Verify late extended-pose edits still match the original base physics overlay.
 itu=itu_physics(data["src/physics.rs"]["content"])
 assert "itu_previous=std::mem::replace" in itu and "append_itu_frame(&mut frame" in itu
 # Reproduce the actual ordered regular-transition source transformations
 # in the small audit workflow. No APK, cargo, or full release required.
 # This catches interactions with the duplicate-seed and paired-throw
 # overlays before the expensive integration workflow reaches Rust.
 def source_ast(name):
  return ast.parse((root/name).read_text(encoding="utf-8"),filename=name)
 t=source_ast("apply_native_regular_transition.py")
 base=next(ast.literal_eval(n.args[0]) for n in ast.walk(t)
  if isinstance(n,ast.Call) and isinstance(n.func,ast.Attribute) and n.func.attr=="write_text"
  and n.args and isinstance(n.args[0],ast.Constant) and isinstance(n.args[0].value,str)
  and "pub(crate) struct Regular{" in n.args[0].value)
 for name in ("apply_native_orientation_loop.py","apply_native_animation_clock_live.py",
              "apply_native_no_interpolation.py","apply_native_complete_throw_controller.py"):
  t=source_ast(name)
  f=next(n for n in t.body if isinstance(n,ast.FunctionDef) and n.name=="regular")
  scope={"rep":rep}
  exec(compile(ast.Module(body=[f],type_ignores=[]),name,"exec"),scope)
  base=scope["regular"](base)
 result=itu_regular(base)
 assert result.count("if p.len()!=N+(if itu.is_some(){8}else{0}){return None}")==1
 assert result.count("if p.len()!=N{return None}")==1
 assert "Self::prepare_inner(clip,s,anchor,current,previous,facing,selector,pair,None)" in result
 assert "let duplicate=if s.no_interpolation{Some(authored.pop()?)}else{None};" in result
 assert "pub(crate) fn sample_itu" in result
 assert "pair.and_then(|p|p.named)" in result
 wall=wall_regular(result)
 assert wall.count("pub(crate) fn prepare_wall(")==1
 assert wall.count("crate::original_wall_moves::entry_alignment(rule,authored.first()?")==1
 assert "selector,pair,None,None)" in wall
 assert "wall_no_repulsion:wall.is_some_and" in wall
 wall_anim=wall_runtime_animation(animation(data["src/animation.rs"]["content"]))
 assert wall_anim.count("pub(crate) const WALL_MOVES:[Self;10]")==1
 assert 'Self::WallDashForward100=>Some("WallDashForward_100")' in wall_anim
 assert '(TitanLowKick,_)=>"titan_low_kick"' in wall_anim
 assert '(SuckerKick,_)=>"sucker_kick"' in wall_anim
 assert '(SourceLowKick,_)=>"low_kick"' in wall_anim
 assert "Self::Sweep|Self::SourceLowKick|Self::TitanLowKick|Self::SuckerKick|Self::DoubleSweep" in wall_anim
 print("RF_ITU_REGULAR_COMPOSITION_PASS: ordinary, mirror, clock, duplicate seed and paired throw overlays")
 print("Home target core/input/HUD/flex preflight passed; full game compile not verified")
if __name__=="__main__":
 if "--preflight" in sys.argv:preflight()
 else:apply(Path(os.environ.get("PROJECT_DIR",".")).resolve())