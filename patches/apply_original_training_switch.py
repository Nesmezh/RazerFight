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
 s=rep(s,"pub training_immortal:bool,","pub training_immortal:bool,pub training_move_perks:Vec<String>,")
 s=rep(s,"training_immortal:false,","training_immortal:false,training_move_perks:vec![],")
 s=rep(s,"pub home_player_active:bool,","pub home_player_active:bool,pub home_target:crate::original_training_tick::HomeTarget,pub home_toggle_requested:bool,pub home_last_weapon:String,pub home_equipment_rng:Option<crate::original_training_tick::NativeTrainingRng>,")
 s=rep(s,"home_player_active:false,","home_player_active:false,home_target:Default::default(),home_toggle_requested:false,home_last_weapon:String::new(),home_equipment_rng:None,")
 start=" if session.screen==crate::campaign::Screen::Home{\n"
 end=" let endless=f.actors.iter().all(|a|a.training_immortal);"
 if s.count(start)!=1 or s.count(end)!=1:raise RuntimeError("Home fixed dispatch anchor missing")
 a=s.index(start);b=s.index(end,a)
 s=s[:a]+''' let home=session.screen==crate::campaign::Screen::Home;
 if home{
  let Some(content)=content.as_ref() else{return;};
  let switch=std::mem::take(&mut f.home_toggle_requested);
  if !f.home_player_active||switch{
   let target=if switch{f.home_target.toggled()}else{f.home_target};
   reset_home_target(&mut f,&mut c,&profile,content,&lib,target);
  }
  if session.menu_open{*c=default();return;}
  if f.home_target==crate::original_training_tick::HomeTarget::Bag{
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
'''+s[b:]
 # Bag-only path shares the actual shot clock, but cannot run the ordinary
 # collect_shots against the hidden actor. Keep controls gated until the
 # authored child edge producer and Home rendering are connected.
 s=rep(s," c.grab=false;c.ranged=false;c.magic=false;c.switch=false;c.restart=false;c.exit=false;",
       " c.grab=false;c.switch=false;c.restart=false;c.exit=false;")
 s=rep(s," if let Some(bag)=f.home_bag.as_mut(){combat::training_bag_contacts(a,bag,lib);let _=bag.step();}\n physics::capture(a,lib);",
       """ if let Some(bag)=f.home_bag.as_mut(){combat::training_bag_contacts(a,bag,lib);}
 physics::capture(a,lib);
 // The actual shot clock runs at the same fixed tick as the live bag.
 // No actor-target collision or damage/proc pass is entered here.
 crate::special::tick_home_bag(f,c,lib);
 if let Some(bag)=f.home_bag.as_mut(){let _=bag.step();}""")
 return s+r'''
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
 crate::campaign::round(&mut local,p,content,f,c);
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
   crate::enchant::init_round(a);crate::damage::start(a);
  }
 }
 // Bind the existing recovered alignment context using the real source
 // training stage, not a synthetic multiplier or a global damage change.
 if target==HomeTarget::Rival{
  crate::damage::bind_home_disciple(&mut f.actors,content);
 }
 f.home_last_weapon=last;
 for a in &mut f.actors{
  a.training_immortal=true;a.keep_training_alive();
  crate::enchant::apply_dojo_perk_restrictions(a,target==HomeTarget::Rival);
  physics::set_physical_arena(a,"autumn");physics::capture(a,lib);
 }
 if target==HomeTarget::Bag{
  f.home_bag=crate::original_physical_arena::bounds("autumn").and_then(|bounds|crate::original_training_bag::Bag::new_live(x,bounds,0.4,0.2,2));
 }
}
'''
def special(s):
 # Per-instance resolved contacts travel with the actual Shot. Ordinary
 # shots have None and retain the existing combat path.
 s=rep(s,"pub wave_delay:u32}","pub wave_delay:u32,pub(crate) home_contact:Option<HomeShotContact>}")
 if s.count("Shot{visual:Default::default(),")!=2:raise RuntimeError("Unexpected shot constructor count")
 s=s.replace("Shot{visual:Default::default(),","Shot{home_contact:None,visual:Default::default(),")
 s=rep(s,"next.visual=Default::default();next.last_pulse=None;","next.visual=Default::default();next.last_pulse=None;next.home_contact=None;")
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
 # No extended controller may read a hidden Actor's position in Bag mode.
 # Keep the existing visual sync for ordinary combat; for the isolated
 # bag phase only non-extended graphs are eligible for this shared path.
 s=rep(s,"pub fn advance_shots(f:&mut Fight,_first:bool,lib:&crate::assets::Library){let now=f.physics_ticks;",
       "pub fn advance_shots(f:&mut Fight,_first:bool,lib:&crate::assets::Library){advance_shots_inner(f,lib,false)}\nfn advance_shots_inner(f:&mut Fight,lib:&crate::assets::Library,bag:bool){let now=f.physics_ticks;")
 s=rep(s,"if s.magic{if let Some(global_age)=visual_age(s)", "if s.magic&&(!bag||!crate::magic_vfx_controller::extended_graph(&s.subtype)){if let Some(global_age)=visual_age(s)")
 return s+r'''
/// Source geometry catalogue: exact decoded XML edges and raw frame bytes.
 /// Model selection and node order are supplied by the native model
 /// constructor; shared edge names do not prove which model was selected.
#[derive(serde::Deserialize)]struct SourceProjectileAttack{
 clip:String,edges:Vec<String>,impulse:[f32;3],
}
#[derive(serde::Deserialize)]struct SourceProjectileEdge{
 name:String,endpoints:[String;2],radius:f32,margins:[f32;2],
}
#[derive(serde::Deserialize)]struct SourceProjectileModel{
 name:String,edges:Vec<SourceProjectileEdge>,
}
#[derive(serde::Deserialize)]struct SourceProjectileItem{
 kind:String,model:String,
}
#[derive(serde::Deserialize)]struct SourceProjectileCreator{
 attributes:BTreeMap<String,String>,items:Vec<BTreeMap<String,String>>,
}
#[derive(serde::Deserialize)]struct SourceProjectileClip{
 base:usize,frames:Vec<[usize;3]>,
}
#[derive(serde::Deserialize)]struct SourceProjectileGeometry{
 attacks:BTreeMap<String,SourceProjectileAttack>,
 models:BTreeMap<String,SourceProjectileModel>,
 clips:BTreeMap<String,SourceProjectileClip>,
 item_models:BTreeMap<String,SourceProjectileItem>,
 creators:BTreeMap<String,Vec<SourceProjectileCreator>>,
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
 let [off,count,_marker]=*c.frames.get(frame)?;
 let pos=c.base.checked_add(off)?;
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
impl Shot{
 /// Attach a source-resolved frame to this specific shot; the native
 /// object's suppression flag is provided by its producer on creation.
 pub(crate) fn bind_home_contact(&mut self,frame:HomeShotFrame,suppress_same:bool)->bool{
  let valid=match &frame.identity{
   HomeShotIdentity::Magic{child,attack_id,raw_impulse}=>self.magic&&
    crate::magic_casts::attack(&self.subtype).is_some_and(|r|
     crate::original_training_contact::magic_identity_matches(
      (&r.child,&r.attack_id,r.impulse),(child,attack_id,*raw_impulse))),
   HomeShotIdentity::Ranged{item}=>!self.magic&&!item.is_empty()&&*item==self.ranged_id,
  };
  if self.owner!=0||!valid||frame.age!=self.age||!frame.world_x.is_finite()||
   frame.segments.is_empty()||!frame.impulse.iter().all(|v|v.is_finite()){return false;}
  let contact=self.home_contact.get_or_insert_with(||HomeShotContact{
   gate:crate::original_training_contact::ContactObjectGate::new(suppress_same),pending:None});
  contact.gate.suppress_same=suppress_same;
  contact.pending=Some(frame);true
 }
}
/// The bag's collision pass uses the current actual shot age and x after
/// movement. Stale source samples are discarded, not used as a fallback.
fn collect_home_bag_shots(f:&mut Fight){
 let Some(bag)=f.home_bag.as_mut()else{return;};
 let now=f.physics_ticks;let mut detached=Vec::new();let mut tails=Vec::new();
 f.shots.retain_mut(|s|{
  let Some(mut contact)=s.home_contact.take()else{return true;};
  let Some(frame)=contact.pending.take()else{s.home_contact=Some(contact);return true;};
  if s.owner!=0||s.delay>0||s.ttl==0||frame.age!=s.age||frame.world_x!=s.x{
   s.home_contact=Some(contact);return true;
  }
  // Home has exactly one bag instance. Resetting Home clears all shots,
  // so the identity is scoped to the current target lifecycle.
  let hit=match &frame.identity{
   HomeShotIdentity::Magic{child,attack_id,raw_impulse}=>crate::combat::training_bag_magic(
    bag,&mut contact.gate,Some(0),&s.subtype,child,attack_id,*raw_impulse,&frame.segments,frame.impulse,&frame.damping_nodes),
   HomeShotIdentity::Ranged{..}=>crate::combat::training_bag_special(
    bag,&mut contact.gate,Some(0),&frame.segments,frame.impulse,&frame.damping_nodes),
  };
  s.home_contact=Some(contact);
  if !matches!(hit,Ok(Some(_))){return true;}
  s.last_pulse=Some(s.age);
  if s.interval!=0{return true;}
  let point=Vec2::new(s.x,s.y.unwrap_or_else(||crate::vfx::shot_y(&s.style)));
  release_visual(s,now,point,&mut detached,&mut tails);
  false
 });
 f.vfx.append_detached(detached);f.vfx.append_magic_tails(tails);
}
/// Only a source-resolved frame may trigger physical impact. Launch
/// controls remain gated until the source producer and renderer exist.
pub(crate) fn tick_home_bag(f:&mut Fight,c:&mut Controls,lib:&crate::assets::Library){
 let _=std::mem::take(&mut c.magic);let _=std::mem::take(&mut c.ranged);
 let Some(bag)=f.home_bag.as_ref()else{return;};
 let target=bag.skeleton().nodes.iter().position(|n|n.name=="NPivot")
  .and_then(|i|bag.body.current.get(i)).map(|p|p[0]).unwrap_or(bag.origin_x);
 // Only already-created player shots, not AI or dummy actor projectiles.
 f.shots.retain(|s|s.owner==0);
 advance_shots_inner(f,lib,true);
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
 #[test]fn isolated_shot_lifetime_advances_without_actor_damage(){
  use crate::assets::{ClipDb,Library};
  let db:ClipDb=serde_json::from_str(include_str!("../assets/fight/clips.json")).unwrap();
  let lib=Library{db,pages:vec![],bg:Handle::default(),front:Handle::default()};
  let mut f=Fight::default();
  f.home_bag=crate::original_training_bag::Bag::new_live(100.,[-900.,900.],0.4,0.2,2);
  assert!(f.home_bag.is_some());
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
 s=rep(s,"pub owned:BTreeMap<String,i64>,","pub owned:BTreeMap<String,i64>,pub acquired_order:Vec<String>,")
 s=rep(s,"owned:default(),equipped:default(),","owned:default(),acquired_order:default(),equipped:default(),")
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
 # Native toggle 0x31db134 writes Disciple before requesting scene 3.
 # Preserve selection through the existing round reconstruction. This is
 # only session lifetime: persistent profile storage is not yet bound.
 s=rep(s,"*f=Fight{ready,wins,..default()};",
       "let home_target=f.home_target;let home_equipment_rng=f.home_equipment_rng;*f=Fight{ready,wins,home_target,home_equipment_rng,..default()};")
 return s+r'''
#[cfg(test)]
mod home_target_lifetime_tests{
 use super::*;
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
 return rep(s,'Act::Practice(m)=>campaign::begin(&mut s,&p,&c,&mut f,&mut ctr,None,m),',
 '''Act::Practice(m)=>{
    if s.screen==Screen::Home&&m=="Training"{f.home_toggle_requested=true;}
    else{campaign::begin(&mut s,&p,&c,&mut f,&mut ctr,None,m);}
 },''')
def input_(s):
 s=rep(s,"if home&&!matches!(id,Id::Joystick|Id::Punch|Id::Kick){continue;}",
 '''if home&&!matches!(id,Id::Joystick|Id::Punch|Id::Kick)&&
          !(fight.home_target==crate::original_training_tick::HomeTarget::Rival&&matches!(id,Id::Magic|Id::Ranged)){continue;}''')
 return s
def ui(s):
 return rep(s,"let home_control=stick.is_some()||control.is_some_and(|p|matches!(p.0,ControlId::Joystick|ControlId::Punch|ControlId::Kick)&&!p.1);",
 '''let home_control=stick.is_some()||control.is_some_and(|p|
    matches!(p.0,ControlId::Joystick|ControlId::Punch|ControlId::Kick)&&!p.1||
    f.home_target==crate::original_training_tick::HomeTarget::Rival&&
    matches!(p.0,ControlId::Magic|ControlId::Ranged)&&!p.1);''')
def preview(s):
 s=rep(s,"pub bag_image:Handle<Image>,","pub bag_image:Handle<Image>,pub(crate) home_target_offset:f32,pub(crate) home_target_visible:bool,pub(crate) home_pair_camera:Option<crate::original_training_tick::CameraPair>,pub(crate) home_bag_binding:Option<f32>,")
 s=rep(s,"Preview{image,bag_image,","Preview{image,bag_image,home_target_offset:0.,home_target_visible:false,home_pair_camera:None,home_bag_binding:None,")
 s=rep(s,"if s.screen!=Screen::Home{preview.home_camera_nodes=None;preview.home_follow=None;return;}",
   "if s.screen!=Screen::Home{preview.home_camera_nodes=None;preview.home_follow=None;preview.home_pair_camera=None;preview.home_bag_binding=None;return;}")
 s=rep(s,"  p.home_camera_nodes=Some([com,pivot]);\n  p.home_follow.get_or_insert_with(crate::original_dojo::HomeFollow::new).advance(com);",
 '''  p.home_camera_nodes=Some([com,pivot]);
  p.home_pair_camera=None;p.home_bag_binding=None;
  // FixedUpdate follows core::tick in the existing chained schedule.
  // Both sources use actual COM/NPivot after the current simulation tick.
  let follow=if fight.home_target==crate::original_training_tick::HomeTarget::Rival{
   let other=crate::physics::current_world(&fight.actors[1],&lib);
   let other_com=other[54].truncate()-origin;
   let other_pivot=other[18].truncate()-origin;
   p.home_pair_camera=crate::original_training_tick::camera_pair(
      [com.to_array(),other_com.to_array()],[pivot.to_array(),other_pivot.to_array()]);
   p.home_pair_camera.map_or(com,|pair|Vec2::from_array(pair.center))
  }else{
   // Anniversary source has NPivot, but no independently authored COM.
   // Preserve the single-model proxy; never substitute NPivot for COM.
   p.home_bag_binding=fight.home_bag.as_ref().and_then(|b|{
    let i=b.skeleton().nodes.iter().position(|n|n.name=="NPivot")?;
    let x=b.body.current.get(i)?[0]-origin.x;
    x.is_finite().then_some(x)
   });
   com
  };
  p.home_follow.get_or_insert_with(crate::original_dojo::HomeFollow::new).advance(follow);''')
 s=rep(s," p.home_player_offset=0.;"," p.home_pair_camera=None;p.home_bag_binding=None;p.home_player_offset=0.;")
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
 # All Home consumers share the same live target sample: backgrounds,
 # player/target layers and leaves. Keep the recovered normal 1/0 weights;
 # do not change to PVP or assume an automatic zoom dispatch.
 old="preview.home_follow.as_ref().map(HomeFollow::camera_x)"
 new=old+",preview.home_pair_camera,preview.home_bag_binding"
 if s.count(old)!=3:raise RuntimeError("Expected three shared camera call sites")
 s=s.replace(old,new)
 s=rep(s,"home_frame_live(w,h,d,None,None)","home_frame_live(w,h,d,None,None,None,None)")
 s=rep(s,"nodes:Option<[Vec2;2]>,camera_x:Option<f32>)->(f32,f32)",
   "nodes:Option<[Vec2;2]>,camera_x:Option<f32>,pair:Option<crate::original_training_tick::CameraPair>,bag_binding:Option<f32>)->(f32,f32)")
 s=rep(s,"home_frame_live(w,h,d,nodes,camera_x)","home_frame_live(w,h,d,nodes,camera_x,pair,bag_binding)")
 s=rep(s,"nodes:Option<[Vec2;2]>,follow_x:Option<f32>)->Option<(native_camera::Projection,native_camera::Frame)>",
   "nodes:Option<[Vec2;2]>,follow_x:Option<f32>,pair:Option<crate::original_training_tick::CameraPair>,bag_binding:Option<f32>)->Option<(native_camera::Projection,native_camera::Frame)>")
 s=rep(s,"camera_x,binding_x:[binding_x,d.viewer.enemy_x],pair_distance:(d.player_x-d.viewer.enemy_x).abs(),",
   """camera_x,binding_x:pair.map_or([binding_x,bag_binding.map_or(d.viewer.enemy_x,|x|d.player_x+x)],|v|v.binding.map(|x|d.player_x+x)),
 pair_distance:pair.map_or((binding_x-bag_binding.map_or(d.viewer.enemy_x,|x|d.player_x+x)).abs(),|v|v.distance),""")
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
'''
 return s

def animation(s):
 s=rep(s,"Double, Super }","Double, Super, DoubleSweep, DoubleJumpKick, TwoFootJumpKick, ElbowStrike, BackFlipKick }")
 s=rep(s,"Self::HighKick|Self::JumpKick)}","Self::HighKick|Self::JumpKick|Self::DoubleSweep|Self::DoubleJumpKick|Self::TwoFootJumpKick|Self::ElbowStrike|Self::BackFlipKick)}")
 s=rep(s,"use Move::*;match (self,w.armed()) {","use Move::*;match (self,w.armed()) {\n            (DoubleSweep,_)=>\"double_sweep\",(DoubleJumpKick,_)=>\"double_jump_kick\",(TwoFootJumpKick,_)=>\"two_foot_jump_kick\",(ElbowStrike,_)=>\"elbow_strike\",(BackFlipKick,_)=>\"back_flip_kick\",")
 return s+r'''
impl Move{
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
 s=rep(s,"let explicit=equipment::motion(a,m).map(|m|weight(p,&m.name,c,\"\")).unwrap_or(0.);","let explicit=m.disciple_name().map(|name|weight(p,name,c,\"\")).or_else(||equipment::motion(a,m).map(|m|weight(p,&m.name,c,\"\"))).unwrap_or(0.);")
 return s+r'''
// Only the specific training opponent receives these authored move perks.
// Current port's AI scores and collision prediction remain approximations.
fn disciple_candidate(a:&Actor,name:&str)->bool{
 a.training_immortal&&crate::original_training_descriptors::disciple_move_enabled(&a.training_move_perks,name)&&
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
 return s+r'''
#[cfg(test)]
mod disciple_live_contact_tests{
 use super::*;
 use crate::{assets::ClipDb,inventory::Weapon};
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
 #[test]fn all_five_source_clips_are_present_in_runtime_catalogue(){
  let db:ClipDb=serde_json::from_str(include_str!("../assets/fight/clips.json")).unwrap();
  for key in ["double_sweep","double_jump_kick","two_foot_jump_kick","elbow_strike","back_flip_kick"]{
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
 return rep(s,"        .run();","        .add_systems(Update, original_dojo::update_training_toggle.after(menu_preview::render_home_bag))\n        .run();")
def enchant(s):
 return s+r'''
/// Apply the explicitly authored NoPerks rules to the training actors.
/// Ordinary battles never invoke this function.
pub(crate) fn apply_dojo_perk_restrictions(a:&mut crate::core::Actor,disciple:bool){
 a.enchants.retain(|e|!crate::original_training_descriptors::training_rule_disabled(disciple,"NoPerks",&e.id));
 a.training_move_perks.retain(|id|!crate::original_training_descriptors::training_rule_disabled(disciple,"NoPerks",id));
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
 return s+r'''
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
PATCH={"src/special.rs":special,"src/profile.rs":profile,"src/core.rs":core,"src/campaign.rs":campaign,"src/combat.rs":combat,"src/animation.rs":animation,"src/ai.rs":ai,"src/assets.rs":assets,"src/damage.rs":damage,"src/equipment.rs":equipment,"src/enchant.rs":enchant,"src/menu.rs":menu,"src/input.rs":input_,"src/ui.rs":ui,"src/menu_preview.rs":preview,"src/original_dojo.rs":dojo,"src/lib.rs":lib}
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
 item_candidates={}
 for item in items_tree.iter("Item"):
  if not item.get("Name") or not item.get("Model"):continue
  name=Path(item.get("Model").replace("\\","/")).stem.lower()
  if not name:continue
  item_candidates.setdefault(item.get("Name"),set()).add((item.get("Type",""),name))
 item_models={k:{"kind":next(iter(v))[0],"model":next(iter(v))[1]} for k,v in item_candidates.items() if len(v)==1}
 creators={}
 for m in tree.findall("./Moves/Move"):
  if not m.get("Name"):continue
  actions=[]
  for c in m.findall("./Actions/CreatePlayer"):
   # All attributes are retained, including named children and events.
   actions.append({"attributes":dict(c.attrib),"items":[dict(i.attrib) for i in c.findall("./Item")],
    "xml":ET.tostring(c,encoding="unicode")})
  if actions:creators.setdefault(m.get("Name"),[]).append(actions)
 creators={k:v[0] for k,v in creators.items() if len(v)==1}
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
  if key in clips:continue
  if sha not in dedup:dedup[sha]=len(payload);payload.extend(raw)
  clips[key]={"name":name,"sha256":sha,"source":str(file.relative_to(root)),
   "base":dedup[sha],"frames":frames}
 dst=root/"assets/data";dst.mkdir(parents=True,exist_ok=True)
 report={"attacks":attacks,"models":models,"clips":clips,"item_models":item_models,"creators":creators,
  "moves_sha256":digest(moves_raw),"provenance":"offline source_data; compare direct APK audit before activation"}
 (dst/"home_projectile_geometry.json").write_text(json.dumps(report,separators=(",",":"),ensure_ascii=True),encoding="utf-8")
 (dst/"home_projectile_frames.bin").write_bytes(payload)
 print("RF_BAG_GEOMETRY_CATALOG",json.dumps({"attacks":len(attacks),"models":len(models),"clips":len(clips),
  "model_keys":list(models),"clip_keys":list(clips),"item_bindings":len(item_models),"creator_moves":len(creators)},ensure_ascii=True),flush=True)
 for key,model in models.items():
  if model["name"] in {"mdl_skeleton_magic","mdl_skeleton_missile","mdl_magic_fireball","mdl_magic_energy_ball","mdl_ranged_shurikens","mdl_ranged_kunai","mdl_magic_mass_bomb"}:
   print("RF_BAG_MODEL_NODE_ORDER",json.dumps({"key":key,"nodes":model["nodes"],"edges":model["edges"]},ensure_ascii=True),flush=True)
 for move in ("FireballPlayer","RangedShurikenPlayer","RangedKunaiPlayer","RangedHeavyPlayer","MassBombPlayer"):
  if move in creators:print("RF_BAG_CREATOR_BINDING",json.dumps({"move":move,"actions":creators[move]},ensure_ascii=True),flush=True)

def apply(root):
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
 write_toggle(root)
 out={name:fn((root/name).read_text(encoding="utf-8")) for name,fn in PATCH.items()}
 for name,value in out.items():(root/name).write_text(value,encoding="utf-8")
 print("Experimental Home target switch wired to existing combat AI and source weapon pool")
def preflight():
 from apply_original_training_live import core as endless_core,ui as endless_ui,campaign as endless_campaign
 from apply_original_training_home import core as home_core,input_patch,ui as home_ui
 from apply_original_training_bag import core as bag_core
 root=Path(__file__).parent;t=ast.parse((root/"apply_vs_boss.py").read_text(encoding="utf-8"))
 data=next(json.loads(ast.literal_eval(n.value.args[0])) for n in t.body if isinstance(n,ast.Assign) and any(isinstance(v,ast.Name) and v.id=="PATCHES" for v in n.targets))
 assert "reset_home_target" in core(bag_core(home_core(endless_core(data["src/core.rs"]["content"]))))
 assert "let home_target=f.home_target;let home_equipment_rng=f.home_equipment_rng;*f=Fight{ready,wins,home_target,home_equipment_rng,..default()};" in campaign(endless_campaign(data["src/campaign.rs"]["content"]))
 assert "HomeTarget::Rival" in input_(input_patch(data["src/input.rs"]["content"]))
 assert "HomeTarget::Rival" in ui(home_ui(endless_ui(data["src/ui.rs"]["content"])))
 print("Home target core/input/HUD preflight passed; full game compile not verified")
if __name__=="__main__":
 if "--preflight" in sys.argv:preflight()
 else:apply(Path(os.environ.get("PROJECT_DIR",".")).resolve())
