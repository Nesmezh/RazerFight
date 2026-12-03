//! Source-authored cast poses, launch frames and root/depth tracks. Child-model
//! simulation remains reconstructed in special.rs.
use serde::Deserialize;
use std::{collections::BTreeMap,sync::OnceLock};
use crate::assets::{Clip,ClipDb,Frame};
#[derive(Deserialize)]pub struct Cast{pub clip:String,pub r#move:String,pub spawn_frame:Option<u32>,pub first_frame:u32}
#[derive(Deserialize)]struct Track{fps:f32,frames:Vec<Frame>,root:Vec<f32>,depth:Vec<Vec<f32>>}
#[derive(Deserialize)]struct Data{casts:BTreeMap<String,Cast>,clips:BTreeMap<String,Track>}
fn data()->&'static Data{static DB:OnceLock<Data>=OnceLock::new();DB.get_or_init(||serde_json::from_str(include_str!("../assets/data/magic_casts.json")).expect("source magic cast tracks"))}
fn bosses()->&'static Data{static DB:OnceLock<Data>=OnceLock::new();DB.get_or_init(||serde_json::from_str(include_str!("../assets/data/boss_casts.json")).expect("boss cast tracks"))}
fn extra_bosses()->&'static Data{static DB:OnceLock<Data>=OnceLock::new();DB.get_or_init(||serde_json::from_str(include_str!("../assets/data/boss191_casts.json")).expect("boss191 tracks"))}
pub fn cast(sub:&str)->Option<&'static Cast>{extra_bosses().casts.get(sub).or_else(||bosses().casts.get(sub)).or_else(||data().casts.get(sub))}
fn status_clips()->&'static Data{static DB:OnceLock<Data>=OnceLock::new();DB.get_or_init(||serde_json::from_str(include_str!("../assets/data/magic_status_preview7.json")).expect("source stun tracks"))}
fn track(clip:&str)->Option<&'static Track>{extra_bosses().clips.get(clip).or_else(||bosses().clips.get(clip)).or_else(||data().clips.get(clip)).or_else(||status_clips().clips.get(clip))}
pub fn add_clips(db:&mut ClipDb){for (name,c) in data().clips.iter().chain(bosses().clips.iter()).chain(extra_bosses().clips.iter()).chain(status_clips().clips.iter()){db.clips.insert(name.clone(),Clip{fps:c.fps,frames:c.frames.clone()});}}
pub fn root(clip:&str)->Option<&'static [f32]>{Some(track(clip)?.root.as_slice())}
pub fn depth(clip:&str,tick:f32,index:usize)->Option<f32>{let d=&track(clip)?.depth;let k=tick.max(0.)*0.5;let i=k.floor() as usize;let a=*d[i.min(d.len()-1)].get(index)?;let b=*d[i.saturating_add(1).min(d.len()-1)].get(index)?;Some(a+(b-a)*k.fract())}
#[cfg(test)]mod tests{use super::*;#[test]fn imported_casts_have_full_tracks(){assert_eq!(data().casts.len(),63);for c in data().casts.values(){let t=&data().clips[&c.clip];assert!(!t.frames.is_empty());assert_eq!(t.frames.len(),t.root.len());assert_eq!(t.frames.len(),t.depth.len());assert!(t.depth.iter().all(|f|f.len()==67));}}}

#[derive(Deserialize)]pub struct Timing{pub delay:u32,pub ttl:u32,pub interval:u32,#[serde(default)]pub impact_delay:u32,#[serde(default)]pub impact_ttl:u32}
pub fn timing(sub:&str)->Option<&'static Timing>{static T:OnceLock<BTreeMap<String,Timing>>=OnceLock::new();T.get_or_init(||serde_json::from_str(include_str!("../assets/data/magic_timing_preview7.json")).expect("source magic timing")).get(sub)}
#[cfg(test)]mod preview7_tests{use super::*;#[test]fn source_windows(){assert_eq!(timing("MagicThorns").unwrap().ttl,300);assert_eq!(timing("Mushroom").unwrap().interval,240);assert_eq!(timing("MagicFireAura").unwrap().ttl,13);assert_eq!(timing("MagicAcidCloud").unwrap().ttl,15);}}

#[derive(Deserialize)]pub struct AttackRule{pub child:String,pub attack_id:String,pub damage:f32,pub unblockable:bool,pub body_only:bool,pub no_critical:bool,pub impulse:[f32;3],pub reaction:String}
pub fn attack(sub:&str)->Option<&'static AttackRule>{static T:OnceLock<BTreeMap<String,AttackRule>>=OnceLock::new();T.get_or_init(||serde_json::from_str(include_str!("../assets/data/magic_attack_preview7.json")).expect("source magic attack rules")).get(sub)}
