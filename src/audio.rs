//! Offline playback of original APK audio, with source-authored motion cues.
//! Original FSB banks are pre-converted and bundled in the source payload; no conversion at APK build or runtime.
use bevy::{audio::Volume,prelude::*};
use serde::Deserialize;
use std::{collections::{BTreeMap,VecDeque},sync::OnceLock};
use crate::{animation::Move,assets::Library,campaign::Session,content::Content,core::{Actor,Fight},profile::Profile,ragdoll::Phase};
#[derive(Deserialize)]struct Cue {frame:Option<u32>,event:String,voice:String,enemy_only:bool,volume:f32,looped:bool,paths:Vec<String>}
#[derive(Deserialize)]struct Index {names:BTreeMap<String,String>,moves:BTreeMap<String,Vec<Cue>>,clips:BTreeMap<String,Vec<String>>,stage_music:BTreeMap<String,String>,arena_music:BTreeMap<String,Vec<String>>}
fn index()->&'static Index{static DB:OnceLock<Index>=OnceLock::new();DB.get_or_init(||serde_json::from_str(include_str!("../assets/data/audio_index.json")).expect("original audio index"))}
fn path(name:&str)->Option<&'static str>{index().names.get(&name.to_ascii_lowercase()).map(String::as_str)}
fn source_move(a:&Actor)->&'static str{
 if let Some((action,_,name))=a.reaction{if action==a.anim.action&&index().moves.contains_key(name){return name;}}
 if a.anim.action==Move::Cast{if let Some(c)=crate::magic_casts::cast(&a.status.extra.cast_subtype){if index().moves.contains_key(&c.r#move){return &c.r#move;}}}
 if let Some(n)=crate::physics::source_move(a){if index().moves.contains_key(n){return n;}}
 let clip=a.clip();let clip=clip.strip_prefix("cast14_").unwrap_or(clip);
 index().clips.get(clip).and_then(|v|v.first()).map(String::as_str).unwrap_or("")
}
fn music_path(s:&Session,c:&Content)->Option<&'static str>{
 if !s.active()&&s.screen!=crate::campaign::Screen::Pause{return Some("audio/menu.mp3");}
 if let Some(st)=s.stage.and_then(|i|c.fights.get(i)){
  if let Some(p)=index().stage_music.get(&st.id){return Some(p);}
  // An explicitly named but missing track must not be silently substituted.
  if !st.music.is_empty(){return None;}
 }
 let loc=s.arena.as_deref().or_else(||s.stage.and_then(|i|c.fights.get(i)).map(|st|st.location.as_str())).unwrap_or("dojo");
 index().arena_music.get(loc).or_else(||loc.strip_suffix("_SE").and_then(|l|index().arena_music.get(l))).and_then(|v|v.first()).map(String::as_str)
}
#[derive(Component)]pub struct MusicTrack(&'static str);
pub fn sync(mut commands:Commands,p:Res<Profile>,s:Res<Session>,content:Res<Content>,server:Res<AssetServer>,q:Query<(Entity,&MusicTrack)>){
 let wanted=if p.music{music_path(&s,&content)}else{None};let mut found=false;
 for (e,m) in &q{if !found&&Some(m.0)==wanted{found=true;}else{commands.entity(e).despawn();}}
 if !found{if let Some(file)=wanted{commands.spawn((MusicTrack(file),AudioPlayer::new(server.load(file)),PlaybackSettings::LOOP));}}
}
#[derive(Clone,Copy,Default)]struct Track {clip:&'static str,movement:&'static str,tick:u32,end_tick:u32,generation:u64,ragdoll:bool,grounded:bool,connected:bool}
#[derive(Clone)]struct Play {file:String,volume:f32,loop_key:Option<(usize,u64)>}
#[derive(Default)]pub struct AudioState {track:[Track;2],queue:VecDeque<Play>,serial:u64,started:bool}
const MAX_QUEUE:usize=128;
impl AudioState{
 fn play(&mut self,file:&str,volume:f32,loop_key:Option<(usize,u64)>){if self.queue.len()>=MAX_QUEUE{return;}self.queue.push_back(Play{file:file.into(),volume:volume.clamp(0.,1.),loop_key});}
 fn named(&mut self,name:&str,volume:f32)->bool{if let Some(file)=path(name){self.play(file,volume,None);true}else{false}}
 fn random_named(&mut self,names:&[&str],volume:f32){if names.is_empty(){return;}self.serial=self.serial.wrapping_add(1);let start=(self.serial as usize)%names.len();for i in 0..names.len(){if self.named(names[(start+i)%names.len()],volume){break;}}}
 fn cues(&mut self,movement:&str,a:&Actor,owner:usize,event:&str,frame_range:Option<(u32,u32)>,generation:u64)->bool{
  let Some(cues)=index().moves.get(movement)else{return false;};let mut played=false;
  for cue in cues{
   if cue.enemy_only&&owner==0{continue;}
   if !cue.voice.is_empty()&&(a.dummy||cue.voice!=a.voice){continue;}
   let matches=if let Some((lo,hi))=frame_range{cue.event.is_empty()&&cue.frame.is_some_and(|frame|{let t=frame.saturating_mul(2);lo<=t&&t<=hi})}else{cue.event==event&&!event.is_empty()};
   if !matches||cue.paths.is_empty(){continue;}
   self.serial=self.serial.wrapping_add(1);let file=&cue.paths[(self.serial as usize)%cue.paths.len()];
   // Only frame/start cues may loop; one-shot contacts must never spawn an endless sound.
   let key=(cue.looped&&event!="Strike"&&event!="AnimationEnd").then_some((owner,generation));
   self.play(file,cue.volume,key);played=true;
  }played
 }
 fn observe(&mut self,a:&Actor,owner:usize,lib:&Library){
  let clip=a.clip();let movement=source_move(a);let tick=a.anim.tick;let end_tick=a.anim.source_clock().map(|c|c.end_tick()).unwrap_or_else(||lib.db.clips.get(clip).map_or(0,|c|(c.frames.len() as u32).saturating_mul(2)));let ragdoll=a.motion.ragdoll.is_some();let grounded=a.motion.ragdoll.as_ref().is_some_and(|r|matches!(r.phase,Phase::GroundHit|Phase::Lying));let old=self.track[owner];
  let new=old.generation==0||old.clip!=clip||old.movement!=movement||tick<old.tick||ragdoll!=old.ragdoll;
  let generation=if new{old.generation.wrapping_add(1).max(1)}else{old.generation};
  if grounded&&!old.grounded{self.random_named(&["snd_bodyfall1","snd_bodyfall3"],0.85);}
  if !ragdoll&&!a.dummy{
   if new{
    if old.generation!=0&&!old.ragdoll&&old.end_tick>0&&old.tick.saturating_add(1)>=old.end_tick{self.cues(old.movement,a,owner,"AnimationEnd",None,old.generation);}
    self.cues(movement,a,owner,"AnimationStart",None,generation);
    self.cues(movement,a,owner,"",Some((a.anim.source_clock().map(|c|c.start_tick()).unwrap_or(0),tick)),generation);
   }else if tick>old.tick{self.cues(movement,a,owner,"",Some((old.tick.saturating_add(1),tick)),generation);}
   if a.anim.action==Move::Throw&&a.anim.connected&&(!old.connected||new){self.random_named(&["snd_throwing","snd_bodyfall1"],0.85);}
  }
  self.track[owner]=Track{clip,movement,tick,end_tick,generation,ragdoll,grounded,connected:a.anim.connected};
 }
 pub fn staged(&mut self,a:&Actor,owner:usize,movement:&str,frame:Option<u32>,event:&str){
  let Some(cues)=index().moves.get(movement)else{return;};for cue in cues{
   if cue.looped||cue.paths.is_empty()||(cue.enemy_only&&owner==0)||(!cue.voice.is_empty()&&(a.dummy||cue.voice!=a.voice)){continue;}
   let matches=if let Some(fr)=frame{cue.event.is_empty()&&cue.frame==Some(fr)}else{!event.is_empty()&&cue.event==event};if !matches{continue;}
   self.serial=self.serial.wrapping_add(1);let file=&cue.paths[(self.serial as usize)%cue.paths.len()];self.play(file,cue.volume,None);
  }
 }
 pub fn strike(&mut self,a:&Actor,owner:usize,blocked:bool,critical:bool){
  if blocked{self.random_named(&["block1","block2","block3","block4","block5"],0.85);}
  else{let movement=source_move(a);if !self.cues(movement,a,owner,"Strike",None,self.track[owner].generation){self.random_named(&["snd_hit1","snd_hit2","snd_hit3","snd_hit4","snd_hit5","snd_hit6"],0.85);}if critical{self.random_named(&["snd_critical_sfx","snd_crit"],0.9);}}
 }
 pub fn shot_hit(&mut self,magic:bool,subtype:&str,blocked:bool,head:bool){
  if blocked{self.random_named(&["block1","block2","block3"],0.85);return;}
  let effect=match subtype{"RifleShot"=>"snd_musket_shot_1","FireBall"|"Fireball"=>"snd_magic_fireball_end","FireSplash"=>"snd_magic_fire_splash_end","IceBall"=>"snd_magic_ice_ball_end","EnergyBall"=>"snd_magic_energyball_end","WaterBall"=>"snd_magic_water_ball_end","MagicWave"|"Wave"=>"snd_magic_wave_end","MagicBomb"|"Bomb"=>"snd_magic_bomb_end","MindThrow"=>"snd_magic_mind_throw_hit","LightningArrow"=>"snd_magic_lightningarrow_end",_=>""};
  if !magic||!self.named(effect,0.9){self.random_named(&["snd_hit1","snd_hit2","snd_hit3","snd_hit4"],0.85);}if head{self.named("snd_critical_sfx",0.8);}
 }
 pub fn shot_launch(&mut self,magic:bool,subtype:&str,ranged:&str){
  let effect=if magic{match subtype{"RifleShot"=>"snd_musket_shot_1","FireBall"|"Fireball"=>"snd_magic_fireball_middle","FireSplash"=>"snd_magic_fire_splash_middle1","EnergyBall"=>"snd_magic_energyball_middle","LightningArrow"=>"snd_magic_lightningarrow_middle","IceBall"=>"snd_magic_ice_ball_start","MagicAcidCloud"=>"snd_magic_acid_cloud",_=>""}}else{match crate::equipment::item(ranged).map(|i|i.subtype.as_str()).unwrap_or(""){"Crossbow"=>"snd_bow_fast","Blaster"=>"energy_shot_1",_=>"snd_shuriken_fly"}};
  self.named(effect,0.8);
 }
 pub fn result(&mut self,won:bool,draw:bool){if !draw{self.named(if won{"snd_win"}else{"snd_raid_lose"},0.95);}}
}
/// Capture at the fixed physics schedule, not at render rate, so a 60 FPS frame
/// cannot skip sound cues on a 120 Hz step. No audio affects combat RNG.
pub fn capture(f:&mut Fight,lib:&Library){if !f.audio.started{f.audio.started=true;f.audio.named("snd_gong",0.85);}for i in 0..2{if !f.cinematic.victory.is_some_and(|(winner,_)|winner==i){f.audio.observe(&f.actors[i],i,lib);}}}
#[derive(Component)]pub struct EffectSound{fight:bool,loop_key:Option<(usize,u64)>}
fn spawn(commands:&mut Commands,server:&AssetServer,play:Play,fight:bool){let settings=if play.loop_key.is_some(){PlaybackSettings::LOOP}else{PlaybackSettings::DESPAWN};commands.spawn((EffectSound{fight,loop_key:play.loop_key},AudioPlayer::new(server.load(play.file)),settings.with_volume(Volume::Linear(play.volume))));}
const MAX_VOICES:usize=32;
pub fn effects(mut commands:Commands,mut f:ResMut<Fight>,p:Res<Profile>,s:Res<Session>,server:Res<AssetServer>,q:Query<(Entity,&EffectSound)>,mut last_tick:Local<u64>){
 let restart=f.physics_ticks<*last_tick;*last_tick=f.physics_ticks;let mut live=0;
 for (e,tag) in &q{let stale=tag.loop_key.is_some_and(|(i,g)|f.audio.track[i].generation!=g);if !p.sound||(tag.fight&&(!s.active()||restart||stale)){commands.entity(e).despawn();}else{live+=1;}}
 if !p.sound||!s.active(){f.audio.queue.clear();return;}
 let mut queued=std::mem::take(&mut f.audio.queue);while let Some(play)=queued.pop_front(){if live>=MAX_VOICES{break;}if play.loop_key.is_some_and(|(i,g)|f.audio.track[i].generation!=g){continue;}spawn(&mut commands,&server,play,true);live+=1;}
}
pub fn ui_feedback(mut commands:Commands,p:Res<Profile>,server:Res<AssetServer>,q:Query<&Interaction,(Changed<Interaction>,With<Button>,With<crate::menu::Act>)>){
 if p.sound&&q.iter().any(|i|*i==Interaction::Pressed){if let Some(file)=path("snd_click_1"){spawn(&mut commands,&server,Play{file:file.into(),volume:0.65,loop_key:None},false);}}
}
#[cfg(test)]mod tests{use super::*;
 #[test]fn audio_index_has_source_hits(){assert!(path("snd_hit1").is_some());assert!(path("snd_swish_sword1").is_some());assert!(index().moves["TitanGiantSwordSlash"].iter().any(|c|c.frame==Some(10)));assert!(index().moves["HighPunch"].iter().any(|c|c.event=="Strike"));}
 #[test]fn bounded_queue_and_block(){let mut s=AudioState::default();for _ in 0..200{s.named("snd_hit1",0.8);}assert_eq!(s.queue.len(),MAX_QUEUE);let a=Actor::new(0.,1.,crate::inventory::Weapon::Fists);s.queue.clear();s.strike(&a,0,true,false);assert_eq!(s.queue.len(),1);}
 #[test]fn mod_menu_and_missing_rf2(){let c=Content::load();let mut s=Session::default();assert_eq!(music_path(&s,&c),Some("audio/menu.mp3"));s.screen=crate::campaign::Screen::Fight;s.stage=c.fights.iter().position(|f|f.music=="rf2");assert_eq!(music_path(&s,&c),None);}
}
