//! Source move cadence. XML is in 60 Hz simulation ticks per authored pose
//! (MidFrames), not render FPS. Canonical tick coordinates remain 2 per pose
//! for existing audio, collision, geometry and legacy special-move controllers.
use std::{collections::BTreeMap,sync::OnceLock};
use serde::Deserialize;
use crate::{animation::Move,assets::Library,core::Actor};
#[derive(Clone,Copy,Debug,Deserialize)]struct Spec{midframes:f64,first_frame:usize,end_frame:usize}
#[derive(Deserialize)]struct IdleSpec{clip:String,#[serde(flatten)]spec:Spec}
#[derive(Deserialize)]struct Db{source_hz:u32,moves:BTreeMap<String,Spec>,idle:BTreeMap<String,IdleSpec>}
fn db()->&'static Db{static DB:OnceLock<Db>=OnceLock::new();DB.get_or_init(||{let d:Db=serde_json::from_str(include_str!("../assets/data/combat_timing.json")).expect("source combat timing");assert_eq!(d.source_hz,crate::transition::SOURCE_HZ);d})}
#[derive(Clone,Copy,Debug,PartialEq)]pub(crate) struct Window{pub(crate) first:usize,pub(crate) end:usize,pub(crate) mid:f64}
impl Window{
 fn from_spec(s:Spec,len:usize)->Option<Self>{let first=s.first_frame.checked_sub(1)?;let end=if s.end_frame==0{len}else{s.end_frame};(first<end&&end<=len&&s.midframes.is_finite()&&s.midframes>0.).then_some(Self{first,end,mid:s.midframes})}
 fn duration(self)->f64{(self.end-self.first) as f64*self.mid}
 fn pos(self,age:u32)->f32{(2.*(self.first as f64+(age as f64/self.mid).min((self.end-self.first) as f64))) as f32}
}
/// Keep independently scripted magic, throws, recovery, boss reactions and
/// projectile lifetimes on their existing dedicated clocks until their full
/// event/transition graph is migrated. Unknown or invalid XML falls back.
pub(crate) fn window(a:&Actor,lib:&Library)->Option<Window>{
 if a.reaction.is_some()||!(a.anim.action.free()||a.anim.action.attack()||matches!(a.anim.action,Move::Jump|Move::Roll|Move::BackRoll)){return None;}
 let clip=a.clip();let len=lib.db.clips.get(clip)?.frames.len();let db=db();
 if a.anim.action==Move::Idle{if let Some(s)=db.idle.get(crate::equipment::family(a)).filter(|s|s.clip==clip){return Window::from_spec(s.spec,len);}}
 let name=crate::physics::source_move(a)?;
 // armed_* is an existing duplicated original unarmed geometry clip, not an independently authored file.
 let s=db.moves.get(&format!("{name}|{clip}")).or_else(||clip.strip_prefix("armed_").and_then(|c|db.moves.get(&format!("{name}|{c}"))))?;
 Window::from_spec(*s,len)
}
#[derive(Clone,Copy,Debug)]pub(crate) struct Clock{window:Window,age:u32,from:f32,to:f32}
impl Clock{
 pub(crate) fn new(window:Window)->Self{let p=window.pos(0);Self{window,age:0,from:p,to:p}}
 pub(crate) fn matches(self,w:Window,tick:u32)->bool{self.window==w&&self.tick()==tick}
 pub(crate) fn advance(&mut self,run:bool){self.from=self.to;if run{self.age=self.age.saturating_add(1);}self.to=self.window.pos(self.age);}
 pub(crate) fn done(self)->bool{self.age as f64+1e-8>=self.window.duration()}
 pub(crate) fn tick(self)->u32{self.to.min(self.window.end as f32*2.-0.0001).max(0.).floor() as u32}
 pub(crate) fn start_tick(self)->u32{(self.window.first*2) as u32}
 pub(crate) fn end_tick(self)->u32{(self.window.end*2) as u32}
 pub(crate) fn span(self,first:bool)->(f32,f32){let mid=(self.from+self.to)*0.5;if first{(self.from,mid)}else{(mid,self.to)}}
 pub(crate) fn pose_tick(self,first:bool)->f32{self.span(first).1.min((self.window.end-1) as f32*2.)}
}
#[cfg(test)]mod tests{use super::*;
 #[test]fn original_clock_slow_fast_fractional(){for mid in [0.9,1.,2.,3.,9.,13.]{let w=Window{first:3,end:15,mid};let mut c=Clock::new(w);let mut prev=6.;for _ in 0..(w.duration().ceil() as u32){assert!(!c.done());c.advance(true);let (a,b)=c.span(true);let (d,e)=c.span(false);assert_eq!(a,prev);assert_eq!(b,d);assert!(a<=b&&b<=e);assert!(c.pose_tick(false)<=28.);prev=e;}assert!(c.done());assert_eq!(prev,30.);assert_eq!(c.tick(),29);}}
 #[test]fn no_advance_when_frozen(){let mut c=Clock::new(Window{first:1,end:10,mid:3.});c.advance(true);let t=c.tick();let p=c.span(false).1;c.advance(false);assert_eq!(c.tick(),t);assert_eq!(c.span(true),(p,p));assert_eq!(c.span(false),(p,p));}
}
