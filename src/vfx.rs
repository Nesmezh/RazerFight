//! Offline VFX playback: original texture and Sprite rectangles, reconstructed phase
//! binding and timing. All transient state belongs to a round, never gameplay RNG.
use bevy::prelude::*;
use serde::Deserialize;
use std::{collections::BTreeMap,sync::OnceLock};
use crate::{core::Fight,campaign::Session,assets::Library,animation::Move,magic_vfx_controller as controller};
const MAX_EVENTS:usize=128;
const MAX_SPRITES:usize=192;
const FRAME_TICKS:u64=crate::vfx_clock::SOURCE_FRAME_TICKS; // 30 authored frames/s; interpolate at every presented frame
#[derive(Deserialize)]struct Seq{file:String,atlas_size:[u32;2],frames:Vec<[f32;4]>,canvas:[f32;2],offsets:Vec<[f32;2]>}
#[derive(Deserialize)]struct Db{sequences:BTreeMap<String,Seq>,magic:BTreeMap<String,BTreeMap<String,String>>,status:BTreeMap<String,String>,events:BTreeMap<String,String>}
fn db()->&'static Db{static DB:OnceLock<Db>=OnceLock::new();DB.get_or_init(||serde_json::from_str(include_str!("../assets/data/vfx18.json")).expect("VFX manifest"))}
fn phase(sub:&str,p:&str)->Option<&'static str>{match (sub,p){("RifleShot","start")=>Some("mgc_tonfa_guns_start"),("RifleShot","loop")=>Some("mgc_tonfa_guns_middle"),("RifleShot","end")=>Some("mgc_tonfa_guns_end"),("MinePlayerBot","loop")=>Some("mgc_effect_mine"),("MinePlayerBot","end")=>Some("mgc_effect_time_bomb"),("BossBlaster","start")=>Some("mgc_blaster_start"),("BossBlaster","loop")=>Some("mgc_blaster_shot_idle"),("BossBlaster","end")=>Some("mgc_blaster_end"),("BossCannons","start")=>Some("mgc_cannonball_strike_start_vfx"),("BossCannons","loop")=>Some("mgc_cannonball_strike_vfx"),("BossCannons","end")=>Some("mgc_cannonball_strike_smoke_vfx"),("BossJaguarRay","loop")=>Some("effect_energy_ray_1_brown"),_=>db().magic.get(sub)?.get(p).map(String::as_str)}}
/// Authored Effect metadata with reconstructed playback units; no gameplay state.
#[derive(Debug,Deserialize)]pub(crate) struct MagicVisualProfile{pub(crate) sequence:String,pub(crate) scale:[f32;2],pub(crate) clock_rate:f32,pub(crate) looped:bool}
fn magic_visual_profile(sub:&str,stage:&str,key:&str)->Option<&'static MagicVisualProfile>{
 static DB:OnceLock<BTreeMap<String,BTreeMap<String,MagicVisualProfile>>>=OnceLock::new();
 let db=DB.get_or_init(||serde_json::from_str(include_str!("../assets/data/magic_vfx_preview31.json")).expect("magic visual profiles"));
 db.get(sub)?.get(stage).filter(|p|p.sequence==key)
}
fn event(key:&str)->Option<&'static str>{db().events.get(key).map(String::as_str)}
fn length(key:&str)->u64{db().sequences.get(key).map(|s|s.frames.len() as u64*FRAME_TICKS).unwrap_or(0)}
#[derive(Clone,Debug)]struct Burst{key:&'static str,at:Vec2,velocity:Vec2,born:u64,ttl:u64,size:f32,facing:f32,fade:bool,profile:Option<&'static MagicVisualProfile>}
#[derive(Clone,Copy,Debug)]struct Trail{from:Vec2,to:Vec2,born:u64}
/// A finite source visual graph may outlive its gameplay collision proxy.
/// Never reintroduces a collider or damage, and has a bounded lifetime.
pub(crate) struct MagicTail{owner:usize,subtype:String,point:Vec2,facing:f32,size:f32,age:u32,born:u64,runtime:controller::Runtime}
impl MagicTail{
 pub(crate) fn from_shot(s:&mut crate::special::Shot,age:u32,now:u64,point:Vec2)->Self{Self{owner:s.owner,subtype:s.subtype.clone(),point,facing:s.facing,size:shot_size(s),age,born:now,runtime:std::mem::take(&mut s.visual)}}
 fn age(&self,now:u64)->u32{self.age.saturating_add((now.saturating_sub(self.born)/2).min(u32::MAX as u64) as u32)}
 fn context(&self,actors:&[crate::core::Actor;2],lib:&Library,now:u64,alpha:Option<f32>)->controller::Context{let fraction=(now.saturating_sub(self.born)%2) as f32*0.5+alpha.unwrap_or(0.)*0.5;controller::Context::projectile_at(&self.subtype,self.age(now),fraction,self.point,self.facing,self.size).with_actors(&actors[self.owner],&actors[1-self.owner],lib,alpha)}
 fn sync(&mut self,actors:&[crate::core::Actor;2],lib:&Library,now:u64)->bool{let age=self.age(now);let Some(duration)=controller::finite_duration(&self.subtype)else{return false;};if now.saturating_sub(self.born)>1200&&(self.subtype!="Mushroom"||now.saturating_sub(self.born)>2400){return false;}let ctx=self.context(actors,lib,now,None);if let Some((t,local))=controller::child(&self.subtype,age){self.runtime.sync(Some(t),local,t.duration,now,&ctx,true);}age<duration||!self.runtime.instances.is_empty()}
}
#[derive(Default)]pub struct State{bursts:Vec<Burst>,trails:[Vec<Trail>;2],last_tip:[Option<Vec2>;2],status_flags:[[bool;4];2],controllers:[controller::Runtime;2],detached:Vec<controller::Instance>,magic_tails:Vec<MagicTail>}
impl State{
 fn push(&mut self,key:&'static str,at:Vec2,velocity:Vec2,born:u64,size:f32,facing:f32,fade:bool){self.push_profile(key,at,velocity,born,size,facing,fade,None);}
 fn push_profile(&mut self,key:&'static str,at:Vec2,velocity:Vec2,born:u64,size:f32,facing:f32,fade:bool,profile:Option<&'static MagicVisualProfile>){
  let ttl=if let Some(p)=profile{(length(key) as f32/p.clock_rate).ceil().clamp(0.,600.) as u64}else{length(key).min(if fade{36}else{144})};
  if ttl==0||!at.is_finite()||!velocity.is_finite(){return}if self.bursts.len()>=MAX_EVENTS{self.bursts.remove(0);}self.bursts.push(Burst{key,at,velocity,born,ttl,size,facing,fade,profile});
 }
 pub fn prune(&mut self,now:u64){for c in &mut self.controllers{c.prune(now);}self.detached.retain(|i|i.alive(now));self.bursts.retain(|b|now.saturating_sub(b.born)<b.ttl);for t in &mut self.trails{t.retain(|x|now.saturating_sub(x.born)<16);}}
 pub(crate) fn sync_controllers(&mut self,actors:&[crate::core::Actor;2],lib:&Library,now:u64){for i in 0..2{let (t,age,duration)=controller::actor_track(&actors[i],lib);if t.is_none()&&!self.controllers[i].controlled()&&self.controllers[i].instances.is_empty(){continue;}let ctx=controller::Context::actors(&actors[i],&actors[1-i],lib,None);self.controllers[i].sync(t,age,duration,now,&ctx,false);}self.magic_tails.retain_mut(|tail|tail.sync(actors,lib,now));}
 pub(crate) fn controller_contact(&mut self,owner:usize,attacker:&crate::core::Actor,victim:&crate::core::Actor,lib:&Library,now:u64,strike:bool,hit:bool){if strike{let ctx=controller::Context::actors(attacker,victim,lib,None);self.controllers[owner].event("Strike",now,&ctx);}if hit{let ctx=controller::Context::actors(victim,attacker,lib,None);self.controllers[1-owner].event("Hit",now,&ctx);}}
 pub(crate) fn append_detached(&mut self,items:Vec<controller::Instance>){self.detached.extend(items);if self.detached.len()>MAX_EVENTS{let n=self.detached.len()-MAX_EVENTS;self.detached.drain(..n);}}
 pub(crate) fn append_magic_tails(&mut self,items:Vec<MagicTail>){self.magic_tails.extend(items);if self.magic_tails.len()>32{let n=self.magic_tails.len()-32;self.magic_tails.drain(..n);}}
 pub fn track_tip(&mut self,i:usize,now:u64,tip:Option<Vec2>){let old=self.last_tip[i];self.last_tip[i]=tip.filter(|p|p.is_finite());if let (Some(a),Some(b))=(old,self.last_tip[i]){let d=a.distance(b);if (0.5..=100.).contains(&d){let t=&mut self.trails[i];if t.len()>=16{t.remove(0);}t.push(Trail{from:a,to:b,born:now});}}}
 pub fn observe(&mut self,i:usize,now:u64,flags:[bool;4],center:Vec2,hand:Vec2,facing:f32){
  let keys=[("effect_heal_start","effect_heal_end"),("mgc_poison_smoke_start_vfx","mgc_poison_cloud_end_vfx"),("mod/magic/mgc_effect_fire_fists_start/mgc_effect_fire_fists_start","mod/magic/mgc_effect_fire_fists_end/mgc_effect_fire_fists_end"),("effect_rage_back_start","effect_rage_back_end")];
  for (j,(start,end)) in keys.into_iter().enumerate(){if self.status_flags[i][j]!=flags[j]{self.push(if flags[j]{start}else{end},if j==2{hand}else{center},Vec2::ZERO,now,if j==2{75.}else if j==3{170.}else{145.},facing,false);}}self.status_flags[i]=flags;
 }
 pub fn impact(&mut self,now:u64,point:Vec2,blocked:bool,critical:bool,sub:Option<&str>,ranged:bool,direction:f32){
  let key=if blocked{event("block")}else{sub.and_then(|s|phase(s,"end")).or_else(||event(if critical{"critical"}else if ranged{"ranged"}else{"hit"}))};if let Some(key)=key{let profile=if blocked{None}else{sub.and_then(|sub|magic_visual_profile(sub,"end",key))};self.push_profile(key,point,Vec2::ZERO,now,if sub.is_some(){120.}else if critical{88.}else{62.},direction,false,profile);}
  // Deterministic decorative spark particles; not damage, no gameplay RNG.
  if !blocked&&sub.is_none(){if let Some(key)=event("hit"){for i in 0..3{let vel=Vec2::new(direction*(36.+i as f32*32.),55.+i as f32*35.);self.push(key,point,vel,now,24.+i as f32*5.,direction,true);}}}
 }
 pub fn expire(&mut self,now:u64,sub:&str,point:Vec2,size:f32,facing:f32){if let Some(key)=phase(sub,"end"){self.push_profile(key,point,Vec2::ZERO,now,size,facing,false,magic_visual_profile(sub,"end",key));}}
 pub fn teleport(&mut self,now:u64,point:Vec2){if let Some(key)=event("teleport"){self.push(key,point,Vec2::ZERO,now,150.,1.,false);}}
 pub fn bomb(&mut self,now:u64,point:Vec2){if let Some(key)=event("bomb_end"){self.push(key,point,Vec2::ZERO,now,130.,1.,false);}}
}
#[derive(Component)]pub struct VfxSprite;
/// Preload the most likely short effects without uploading the full atlas catalogue.
#[derive(Default)]pub struct Cache{handles:BTreeMap<String,Handle<Image>>,bytes:u64}
impl Cache{fn keep(&mut self,server:&AssetServer,key:&str){if self.handles.contains_key(key){return}let Some(s)=db().sequences.get(key)else{return};let bytes=u64::from(s.atlas_size[0])*u64::from(s.atlas_size[1])*4;if self.bytes+bytes>32*1024*1024{return}self.bytes+=bytes;self.handles.insert(key.into(),server.load(s.file.clone()));}}
impl Cache{fn keep_layers(&mut self,server:&AssetServer,key:&str){self.keep(server,key);if let Some(layers)=crate::vfx_layers::recipes().get(key){for layer in layers{self.keep(server,&layer.sequence);}}}}
fn warm(cache:&mut Cache,server:&AssetServer,f:&Fight){for key in ["hit","block","critical","ranged"]{if let Some(seq)=event(key){cache.keep_layers(server,seq);}}for a in &f.actors{if let Some(m)=crate::enchant::magic(crate::enchant::cast_magic_id(a)){for stage in ["start","loop","end"]{if let Some(key)=phase(&m.subtype,stage){cache.keep_layers(server,key);}}}for p in &a.enchants{if let Some((sub,_))=crate::special::boss_spec(&p.id){for stage in ["start","loop","end"]{if let Some(key)=phase(sub,stage){cache.keep_layers(server,key);}}}}}}

// Keep one primary slot for every logical effect. Extra interpolation layers
// use only spare pool capacity, never displace a later gameplay effect.
struct Blend{sprite:Sprite,transform:Transform,mix:f32,opacity:f32,tint:[f32;3]}
#[derive(Clone,Copy)]
struct Decoration{key:&'static str,ticks:f32,repeat:bool,at:Vec2,size:f32,facing:f32,z:f32,opacity:f32}
struct Draw{sprite:Sprite,transform:Transform,blend:Option<Blend>,decoration:Option<Decoration>}
fn frame_sprite(server:&AssetServer,s:&Seq,i:usize,at:Vec2,size:f32,facing:f32,z:f32,opacity:f32)->Option<(Sprite,Transform)>{
 let [x,y,r,b]=*s.frames.get(i)?;let rect=Rect::new(x,y,r,b);let wh=rect.size();if wh.min_element()<=0.{return None}
 let scale=size/Vec2::from_array(s.canvas).max_element().max(1.);let offset=Vec2::from_array(s.offsets.get(i).copied().unwrap_or([0.,0.]))*scale;let at=at+Vec2::new(offset.x*(if facing<0.{-1.}else{1.}),offset.y);
 let sprite=Sprite{image:server.load(s.file.clone()),rect:Some(rect),custom_size:Some(wh*scale),flip_x:facing<0.,color:Color::srgba(1.,1.,1.,opacity),..default()};Some((sprite,Transform::from_xyz(at.x,at.y-174.,z)))
}
fn add(out:&mut Vec<Draw>,server:&AssetServer,key:&str,ticks:f32,repeat:bool,at:Vec2,size:f32,facing:f32,z:f32,opacity:f32){
 if out.len()>=MAX_SPRITES{return}let Some(s)=db().sequences.get(key)else{return};let Some(sample)=crate::vfx_clock::sample(s.frames.len(),ticks,repeat)else{return};let opacity=opacity.clamp(0.,1.);
 let Some((sprite,transform))=frame_sprite(server,s,sample.current,at,size,facing,z,opacity)else{return};
 let blend=if sample.mix>0.&&sample.current!=sample.next{frame_sprite(server,s,sample.next,at,size,facing,z+0.0001,opacity*sample.mix).map(|(sprite,transform)|Blend{sprite,transform,mix:sample.mix,opacity,tint:[1.,1.,1.]})}else{None};
 let decoration=crate::vfx_layers::recipes().get_key_value(key).map(|(k,_)|Decoration{key:k.as_str(),ticks,repeat,at,size,facing,z,opacity});
 out.push(Draw{sprite,transform,blend,decoration});
}
/// Apply scale to both interpolation frames. Old phase durations are retained for
/// unmatched effects. For a live one-shot effect, hold the final frame until its
/// gameplay proxy ends; the exact original child-player scheduler is not ported.
fn add_profiled(out:&mut Vec<Draw>,server:&AssetServer,key:&str,elapsed:f32,legacy_ticks:f32,repeat:bool,at:Vec2,size:f32,facing:f32,z:f32,opacity:f32,profile:Option<&MagicVisualProfile>){
 let Some(p)=profile else{add(out,server,key,legacy_ticks,repeat,at,size,facing,z,opacity);return;};
 let before=out.len();let sx=p.scale[0].abs();let sy=p.scale[1].abs()/sx;let signed_facing=if p.scale[0]<0.{-facing}else{facing};
 add(out,server,key,elapsed*p.clock_rate,repeat&&p.looped,at,size*sx,signed_facing,z,opacity);
 if out.len()==before{return;}
 let d=&mut out[before];
 let scale_y=|sprite:&mut Sprite,t:&mut Transform|{if let Some(wh)=sprite.custom_size.as_mut(){wh.y*=sy;}if p.scale[1]<0.{sprite.flip_y=!sprite.flip_y;}t.translation.y=at.y-174.+(t.translation.y-(at.y-174.))*if p.scale[1]<0.{-sy}else{sy};};
 scale_y(&mut d.sprite,&mut d.transform);if let Some(b)=d.blend.as_mut(){scale_y(&mut b.sprite,&mut b.transform);}
}
/// Preserve all primary slots and their interpolation before allocating secondary layers.
fn finish_draws(out:&mut Vec<Draw>,server:&AssetServer){
 let mut spare=MAX_SPRITES.saturating_sub(out.len());let mut extras=Vec::with_capacity(spare.min(out.len()));
 for d in out.iter_mut(){if let Some(b)=d.blend.take(){if spare>0{spare-=1;d.sprite.color=Color::srgba(b.tint[0],b.tint[1],b.tint[2],b.opacity*(1.-b.mix));extras.push(Draw{sprite:b.sprite,transform:b.transform,blend:None,decoration:None});}}}
 // First allocate a single slot for each secondary layer; interpolation of extras is optional.
 for d in out.iter_mut(){
  let Some(req)=d.decoration.take()else{continue};
  let Some(layers)=crate::vfx_layers::recipes().get(req.key)else{continue};
  for l in layers{for i in 0..l.count.min(12){
   if spare==0{break;}
   let Some(seq)=db().sequences.get(&l.sequence)else{continue};
   let Some(s)=crate::vfx_layers::evaluate(l,i,req.ticks,req.repeat,length(req.key) as f32,length(&l.sequence) as f32)else{continue};
   let opacity=(req.opacity*s.opacity).clamp(0.,1.);if opacity<=0.001{continue;}
   let at=req.at+Vec2::new(s.offset[0]*if req.facing<0.{-1.}else{1.},s.offset[1])*req.size;
   let Some(sample)=crate::vfx_clock::sample(seq.frames.len(),s.ticks,s.repeat)else{continue};
   let z=req.z+l.z+i as f32*0.00001;
   let Some((mut sprite,transform))=frame_sprite(server,seq,sample.current,at,req.size*s.scale,req.facing,z,opacity)else{continue};
   // Reconstructed alpha material; do not claim the original Unity blend or shader.
   sprite.color=Color::srgba(l.tint[0],l.tint[1],l.tint[2],opacity);
   let blend=if sample.mix>0.&&sample.current!=sample.next{frame_sprite(server,seq,sample.next,at,req.size*s.scale,req.facing,z+0.000001,opacity*sample.mix).map(|(mut sprite,transform)|{sprite.color=Color::srgba(l.tint[0],l.tint[1],l.tint[2],opacity*sample.mix);Blend{sprite,transform,mix:sample.mix,opacity,tint:l.tint}})}else{None};
   extras.push(Draw{sprite,transform,blend,decoration:None});spare-=1;
  }}
 }
 // Interpolate decorative frames only after all available secondary base slots are allocated.
 let mut secondary_blends=Vec::new();for d in &mut extras{if let Some(b)=d.blend.take(){if spare>0{spare-=1;d.sprite.color=Color::srgba(b.tint[0],b.tint[1],b.tint[2],b.opacity*(1.-b.mix));secondary_blends.push(Draw{sprite:b.sprite,transform:b.transform,blend:None,decoration:None});}}}
 out.extend(extras);out.extend(secondary_blends);
}
fn plain(out:&mut Vec<Draw>,server:&AssetServer,file:String,at:Vec2,size:Vec2,facing:f32,z:f32){if out.len()>=MAX_SPRITES{return}out.push(Draw{sprite:Sprite{image:server.load(file),custom_size:Some(size),flip_x:facing<0.,..default()},transform:Transform::from_xyz(at.x,at.y-174.,z),blend:None,decoration:None});}
pub(crate) fn shot_y(style:&str)->f32{if matches!(style,"ground"|"trap"|"root"|"mine"){24.}else{124.}}
pub(crate) fn shot_size(p:&crate::special::Shot)->f32{match p.style.as_str(){"beam"|"ground"=> (p.radius*2.).clamp(100.,900.),"target"|"aura"|"root"=> (p.radius*2.).clamp(80.,400.),_=>(p.radius*1.6).clamp(48.,180.)}}
fn draw_controller(out:&mut Vec<Draw>,server:&AssetServer,instances:&[controller::Instance],ctx:Option<&controller::Context>,now:u64,alpha:f32){
 for i in instances{if !i.alive(now){continue;}let Some(p)=i.command.profile.as_ref()else{continue;};let age=now.saturating_sub(i.born) as f32+alpha;let at=i.position(ctx);let before=out.len();let z=if i.command.background{0.8}else{4.};add_profiled(out,server,&p.sequence,age,age,true,at,i.size,i.facing,z,1.,Some(p));
  if out.len()>before{let d=&mut out[before];let angle=i.command.rotation.to_radians()*i.facing;d.transform.rotation=Quat::from_rotation_z(angle);if let Some(b)=d.blend.as_mut(){b.transform.rotation=Quat::from_rotation_z(angle);}}
 }
}
fn draw_shots(out:&mut Vec<Draw>,server:&AssetServer,f:&Fight,lib:&Library,alpha:f32){
 for a in &f.actors{if a.anim.action==Move::Ranged&&crate::equipment::item(&a.ranged_id).is_some_and(|i|i.subtype=="Crossbow"){if let Some(m)=crate::equipment::ranged(&a.ranged_id){let hand=crate::physics::presented(a,lib,alpha)[9].truncate();let size=Vec2::from_array(m.size);plain(out,server,m.file.clone(),hand,size*(65./size.max_element().max(1.)),a.facing,4.);}}}
 let substep=crate::vfx_clock::gameplay_substep(f.physics_ticks,alpha);
 for p in &f.shots{
  if p.style=="thorn_dot"{if p.delay==0{let point=Vec2::new(p.x,shot_y("aura"));if let Some(key)=phase(&p.subtype,"loop"){let elapsed=p.age as f32*2.+substep;add_profiled(out,server,key,elapsed,elapsed,true,point,shot_size(p),p.facing,4.,1.,magic_visual_profile(&p.subtype,"loop",key));}}continue;}
  let point=Vec2::new(p.previous_x+(p.x-p.previous_x)*alpha,p.y.unwrap_or_else(||shot_y(&p.style)));
  if p.magic&&p.visual.controlled(){let age=crate::special::visual_age(p).unwrap_or(p.age);let ctx=controller::Context::projectile_at(&p.subtype,age,substep*0.5,point,p.facing,shot_size(p));let ctx=if controller::extended_graph(&p.subtype){ctx.with_actors(&f.actors[p.owner],&f.actors[1-p.owner],lib,Some(alpha))}else{ctx};draw_controller(out,server,&p.visual.instances,Some(&ctx),f.physics_ticks,alpha);continue;}
  if p.magic&&controller::extended_graph(&p.subtype)&&p.delay>0{continue;}
  if p.delay>0{if p.magic{if let Some(key)=phase(&p.subtype,"start"){if f.vfx.controllers[p.owner].instances.iter().any(|i|i.command.profile.as_ref().is_some_and(|x|x.sequence==key)){continue;}let a=&f.actors[p.owner];let pose=crate::physics::presented(a,lib,alpha);let point=if p.subtype=="BossCannons"{Vec2::new(p.x,124.)}else{(pose[9]+pose[8]).truncate()*0.5};let elapsed=p.initial_delay.saturating_sub(p.delay) as f32*2.+substep;let progress=elapsed/(p.initial_delay.max(1) as f32*2.);add_profiled(out,server,key,elapsed,progress*length(key).saturating_sub(1) as f32,false,point,shot_size(p).min(180.),p.facing,4.,1.,magic_visual_profile(&p.subtype,"start",key));}}continue;}
  if p.magic{if let Some(key)=phase(&p.subtype,"loop"){let elapsed=p.age as f32*2.+substep;add_profiled(out,server,key,elapsed,elapsed,true,point,shot_size(p),p.facing,4.,1.,magic_visual_profile(&p.subtype,"loop",key));}else if let Some(file)=crate::special::fx().get(&p.subtype){plain(out,server,file.clone(),point,Vec2::splat(shot_size(p)),p.facing,4.);}}
  else if let Some(m)=crate::equipment::missile(&p.ranged_id){let size=Vec2::from_array(m.size);plain(out,server,m.file.clone(),point,size*(40./size.max_element().max(1.)),p.facing,4.);}
 }
}
fn draw_mythics(out:&mut Vec<Draw>,server:&AssetServer,f:&Fight,lib:&Library,alpha:f32){
 for (i,a) in f.actors.iter().enumerate(){if a.hp<=0.{continue;}let b=&f.actors[1-i];let pose=crate::physics::presented(a,lib,alpha);let center=pose[28].truncate();let enemy=crate::physics::presented(b,lib,alpha)[28].truncate();let t=f.physics_ticks as f32+alpha;let x=&a.status.extra;let (_,_,guardian)=crate::enchant::mythic_presentation(a);
  if a.status.mythic.revival.step>0&&!f.ended{add(out,server,"effect_heal_loop",t,true,center,145.,a.facing,0.9,0.8);}
  if guardian>0{add(out,server,"mgc_effect_blizzard_shield",t,true,center,190.,a.facing,3.2,0.8);}
  if x.warlock.stacks>0&&b.hp>0.{let key=match x.warlock.stacks{1=>"mgc_magic_blood_curse_start",2=>"mgc_magic_blood_curse_middle",_=>"mgc_magic_blood_curse_full"};add(out,server,key,t,true,enemy,145.,b.facing,3.3,0.85);}
  if x.arcane.stacks>0{let key=match x.arcane.stacks{1=>"mgc_effect_arcane_martial_art_stack1",2=>"mgc_effect_arcane_martial_art_stack2",3=>"mgc_effect_arcane_martial_art_stack3",_=>"mgc_effect_arcane_martial_art_stack4"};add(out,server,key,t,true,center,160.,a.facing,3.3,0.85);}
  if x.magma.ready{add(out,server,"mgc_volcano_magma_loop_vfx",t,true,Vec2::new(x.magma.area_x,20.),660.,a.facing,0.8,0.85);}
  if x.hunger.orb{add(out,server,"mgc_karcer_hunger_red_vfx",t,true,Vec2::new(x.hunger.area_x,200.),65.,a.facing,3.5,1.);}
  if x.hunger.ready{add(out,server,"mgc_karcer_hunger_black_vfx",t,true,center,145.,a.facing,3.4,0.75);}
  if x.gust.timer>0{add(out,server,"mgc_effect_gust_up",t,true,enemy,150.,a.facing,3.3,0.85);}
 }
}
fn draw_status(out:&mut Vec<Draw>,server:&AssetServer,f:&Fight,lib:&Library,alpha:f32){for (i,a) in f.actors.iter().enumerate(){if a.hp<=0.{continue}let pose=crate::physics::presented(a,lib,alpha);let center=pose[28].truncate();let head=pose[43].truncate();let s=&a.status;
 if s.boss.shadow_hits>0||s.boss.gatekeeper>0{add(out,server,"mgc_effect_shield_hex",f.physics_ticks as f32+alpha,true,center,220.,a.facing,3.2,0.65);}
 if s.boss.cloak_flash>0{let key=if s.boss.invisible{"mgc_magic_invisible_start"}else{"mgc_magic_invisible_end"};if !f.vfx.controllers[i].instances.iter().any(|e|e.command.profile.as_ref().is_some_and(|p|p.sequence==key)){add(out,server,key,(36-s.boss.cloak_flash) as f32*2.+alpha,false,center,170.,a.facing,3.3,1.);}}
 for (name,timer,at,size,z) in [("bleed",s.bleed,center,70.,3.4),("poison",s.poison,center,145.,3.1),("regen",s.regen,center,145.,0.9),("shield",s.shield,center,235.,3.2),("frenzy",s.frenzy,center,170.,0.8),("overheat",s.overheat,pose[9].truncate(),75.,3.3),("weak",s.weak,center,115.,3.1),("stun",s.stun,head+Vec2::Y*25.,75.,3.5),("bomb",s.bomb,center,95.,3.5),("slow",s.slow,center,120.,3.2)]{if timer>0{if let Some(key)=db().status.get(name){add(out,server,key,f.physics_ticks as f32+alpha,true,at,size,a.facing,z,0.8);}}}
}}
/// Pooled entities, no per-render-frame despawn/recreate cycle. Hidden slots release image handles.
pub fn render(mut commands:Commands,f:Res<Fight>,s:Res<Session>,server:Res<AssetServer>,lib:Option<Res<Library>>,rig:Res<crate::cinematic::Rig>,mut pool:Query<(&mut Sprite,&mut Transform,&mut Visibility),With<VfxSprite>>,mut cache:Local<Cache>){
 if s.battle_visible(){warm(&mut cache,&server,&f);}else{*cache=Cache::default();}
 // This is an Update system, not FixedUpdate. The shared frame_limit::pace
 // reads the player's 60/120 FPS setting before Update; sample continuous
 // simulation time on every actual rendered frame, without a second limiter.
 let mut out=Vec::with_capacity(MAX_SPRITES);if let Some(lib)=lib.filter(|_|s.battle_visible()&&f.ready){let alpha=rig.alpha;let camera=rig.center;if !f.ended&&f.cinematic.intro_age.is_none(){draw_shots(&mut out,&server,&f,&lib,alpha);for tail in &f.vfx.magic_tails{let ctx=tail.context(&f.actors,&lib,f.physics_ticks,Some(alpha));draw_controller(&mut out,&server,&tail.runtime.instances,Some(&ctx),f.physics_ticks,alpha);}for i in 0..2{let ctx=controller::Context::actors(&f.actors[i],&f.actors[1-i],&lib,Some(alpha));draw_controller(&mut out,&server,&f.vfx.controllers[i].instances,Some(&ctx),f.physics_ticks,alpha);}draw_status(&mut out,&server,&f,&lib,alpha);draw_mythics(&mut out,&server,&f,&lib,alpha);}
 draw_controller(&mut out,&server,&f.vfx.detached,None,f.physics_ticks,alpha);
 // Local, short-lived ribbon from actual swept weapon surface tips. No authored shader recovered.
 for t in f.vfx.trails.iter().flatten(){let age=f.physics_ticks.saturating_sub(t.born) as f32+alpha;if age>=16.||out.len()>=MAX_SPRITES{continue}let d=t.to-t.from;let center=(t.to+t.from)*0.5;let fade=1.-age/16.;out.push(Draw{sprite:Sprite{color:Color::srgba(0.95,0.95,1.,fade*0.32),custom_size:Some(Vec2::new(d.length()+1.,2.+fade*4.)),..default()},transform:Transform::from_xyz(center.x,center.y-174.,3.05).with_rotation(Quat::from_rotation_z(d.y.atan2(d.x))),blend:None,decoration:None});}
 for b in &f.vfx.bursts{let age=f.physics_ticks.saturating_sub(b.born) as f32+alpha;if age>=b.ttl as f32{continue}let opacity=if b.fade{1.-age/b.ttl as f32}else{1.};add_profiled(&mut out,&server,b.key,age,age/b.ttl as f32*length(b.key).saturating_sub(1) as f32,false,b.at+b.velocity*(age/120.),b.size,b.facing,5.,opacity,b.profile);}
 // Do not consume primary slots for interpolation. If saturated, keep
 // the original current frame fully visible instead of partially faded.
 finish_draws(&mut out,&server);for d in &mut out{d.transform.translation.x-=camera;}}
 let mut draws=out.into_iter();for (mut sprite,mut transform,mut visible) in &mut pool{if let Some(d)=draws.next(){*sprite=d.sprite;*transform=d.transform;*visible=Visibility::Visible;}else{*sprite=Sprite::default();*visible=Visibility::Hidden;}}
 for d in draws{commands.spawn((VfxSprite,d.sprite,d.transform,Visibility::Visible));}
}
#[cfg(test)]mod tests{use super::*;
 #[test]fn authored_magic_profiles_and_ttl(){let key=phase("Snowball","loop").unwrap();let p=magic_visual_profile("Snowball","loop",key).unwrap();assert_eq!(p.scale,[0.75,0.75]);assert_eq!(p.clock_rate,2.);assert!(p.looped);assert!(magic_visual_profile("ComboSphere3","loop",key).is_none());let mut state=State::default();state.expire(0,"IceBall",Vec2::ZERO,100.,1.);assert_eq!(state.bursts.len(),1);assert!(state.bursts[0].profile.is_some());assert_eq!(state.bursts[0].profile.unwrap().scale,[1.5,1.5]);}

 #[test]fn database_and_event_bound(){assert!(db().sequences.len()>100);let key=phase("FireBall","loop").unwrap();assert!(length(key)>4);let mut s=State::default();for _ in 0..MAX_EVENTS+10{s.push(key,Vec2::ZERO,Vec2::ZERO,0,20.,1.,false);}assert_eq!(s.bursts.len(),MAX_EVENTS);s.prune(length(key));assert!(s.bursts.is_empty());s.track_tip(0,1,Some(Vec2::ZERO));s.track_tip(0,2,Some(Vec2::X*10.));assert_eq!(s.trails[0].len(),1);s.track_tip(0,3,None);s.track_tip(0,4,Some(Vec2::X*50.));assert_eq!(s.trails[0].len(),1);s.prune(20);assert!(s.trails[0].is_empty());}
}

/// Separate shop-trial decoration. The original effect sprites are reused with
/// continuous 120-Hz presentation time; this does not mutate combat or VFX state.
pub(crate) fn preview_magic(server:&AssetServer,sub:&str,elapsed:f32,at:Vec2,scale:f32)->Vec<(Sprite,Transform)>{
 let launch=crate::magic_casts::cast(sub).and_then(|c|c.spawn_frame.map(|n|n.saturating_sub(c.first_frame) as f32/30.)).unwrap_or(0.);
 let (key,ticks,repeat)=if elapsed<launch{(phase(sub,"start"),elapsed*120.,false)}else{(phase(sub,"loop").or_else(||phase(sub,"end")),(elapsed-launch)*120.,true)};
 let Some(key)=key else{return vec![]};let mut draws=vec![];
 let stage=if elapsed<launch{"start"}else if phase(sub,"loop")==Some(key){"loop"}else{"end"};add_profiled(&mut draws,server,key,ticks,ticks,repeat,at,100.*scale,1.,2.,1.,magic_visual_profile(sub,stage,key));finish_draws(&mut draws,server);
 draws.into_iter().map(|d|{let mut t=d.transform;t.translation.y+=174.;(d.sprite,t)}).collect()
}

/// Shop trial shares the battle caster scheduler but owns independent state.
/// No enemy exists in fitting; enemy-bound commands are skipped, not fabricated.
pub(crate) fn preview_controller_magic(server:&AssetServer,sub:&str,elapsed:f32,frame:&crate::assets::Frame,fit:&Transform,duration:u32,state:&mut controller::Runtime,shop:&mut controller::ShopPreview,clip:&crate::assets::Clip)->Vec<(Sprite,Transform)>{
 let age=(elapsed.max(0.)*60.).floor() as u32;let now=(elapsed.max(0.)*120.).floor() as u64;
 if controller::ShopPreview::supported(sub){
  let mut draws=vec![];if let Some(ctx)=shop.sync_sampled(sub,elapsed,|seconds|crate::menu_preview::sample(clip,seconds,false)){draw_controller(&mut draws,server,&shop.runtime.instances,Some(&ctx),now,0.);}
  finish_draws(&mut draws,server);let scale=fit.scale.x;let origin=fit.translation.truncate();return draws.into_iter().map(|d|{let mut sp=d.sprite;let mut t=d.transform;let pos=Vec2::new(t.translation.x,t.translation.y+174.)*scale+origin;t.translation.x=pos.x;t.translation.y=pos.y;if let Some(size)=sp.custom_size.as_mut(){*size*=scale;} (sp,t)}).collect();
 }
 let ctx=controller::Context::preview_actor(frame);
 state.sync(controller::actor(sub),age,duration,now,&ctx,false);
 let mut draws=vec![];draw_controller(&mut draws,server,&state.instances,Some(&ctx),now,0.);
 // The previous trial renderer still supplies the child/projectile demonstration.
 // Do not duplicate its sequence if a source caster effect already supplies it.
 let launch=crate::magic_casts::cast(sub).and_then(|c|c.spawn_frame.map(|n|n.saturating_sub(c.first_frame) as f32/30.)).unwrap_or(0.);
 let key=if elapsed<launch{phase(sub,"start")}else{phase(sub,"loop").or_else(||phase(sub,"end"))};
 let duplicate=key.is_some_and(|k|state.instances.iter().any(|i|i.command.profile.as_ref().is_some_and(|p|p.sequence==k)&&i.alive(now)));
 finish_draws(&mut draws,server);let scale=fit.scale.x;let origin=fit.translation.truncate();
 let mut out:Vec<_>=draws.into_iter().map(|d|{let mut sp=d.sprite;let mut t=d.transform;let pos=Vec2::new(t.translation.x,t.translation.y+174.)*scale+origin;t.translation.x=pos.x;t.translation.y=pos.y;if let Some(size)=sp.custom_size.as_mut(){*size*=scale;} (sp,t)}).collect();
 if !duplicate{let at=frame.points.get(9).copied().map(Vec2::from_array).unwrap_or(Vec2::ZERO)*scale+origin;out.extend(preview_magic(server,sub,elapsed,at,scale));}
 out
}
