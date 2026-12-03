//! Monotonic, non-busy software frame cap. VSync stays enabled; the OS/display can run slower.
use bevy::prelude::*;
use std::time::{Duration,Instant};
pub fn normalize(hz:u32)->u32{if hz==120{120}else{60}}
fn interval(hz:u32)->Duration{Duration::from_nanos((1_000_000_000u64+normalize(hz) as u64-1)/normalize(hz) as u64)}
#[derive(Default)]pub struct Pacer{last:Option<Instant>,hz:u32}
pub fn pace(profile:Res<crate::profile::Profile>,mut p:Local<Pacer>){let hz=normalize(profile.fps_limit);let now=Instant::now();if p.hz==hz{if let Some(last)=p.last{let elapsed=now.saturating_duration_since(last);if let Some(wait)=interval(hz).checked_sub(elapsed){if !wait.is_zero(){std::thread::sleep(wait);}}}}p.hz=hz;p.last=Some(Instant::now());}
#[cfg(test)]mod tests{use super::*;
 #[test]fn rates(){assert_eq!(normalize(0),60);assert_eq!(normalize(90),60);assert_eq!(interval(60).as_nanos(),16666667);assert_eq!(interval(120).as_nanos(),8333334);assert_eq!(crate::transition::HZ,120);}
 #[test]fn old_profile_defaults_to_60(){let p:crate::profile::Profile=serde_json::from_str("{}").unwrap();assert_eq!(p.fps_limit,60);let mut p=p;p.fps_limit=120;let s=serde_json::to_string(&p).unwrap();assert_eq!(serde_json::from_str::<crate::profile::Profile>(&s).unwrap().fps_limit,120);}
}
