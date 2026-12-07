//! Opt-in local latency probe. Measures application receipt, not hardware timestamps.
//! No gameplay mutation, no persistent logs, no allocation in disabled hot paths.
use crate::animation::Move;
use std::sync::{Mutex,atomic::{AtomicBool,Ordering}};
use std::time::{Duration,Instant};
static ENABLED:AtomicBool=AtomicBool::new(false);
static TRACE:Mutex<Option<Trace>>=Mutex::new(None);
#[derive(Debug)]
struct Trace{
 key:u8, at:Instant, raw:bool, accepted:Option<Duration>,
 first_select:Option<Duration>, chosen:Option<Duration>, animated:Option<Duration>,
 action:Move, desired:Move, lock: &'static str, ticks:u32, entry:bool, clip:Option<&'static str>,
}
impl Trace{
 fn new(key:u8,at:Instant,raw:bool)->Self{
  Self{key,at,raw,accepted:None,first_select:None,chosen:None,animated:None,
   action:Move::Idle,desired:Move::Idle,lock:"-",ticks:0,entry:false,clip:None}
 }
 fn accept(&mut self,now:Instant){self.accepted.get_or_insert(now.saturating_duration_since(self.at));}
 fn select(&mut self,now:Instant,action:Move,desired:Move,lock:&'static str,entry:bool,matched:bool){
  if self.animated.is_some()||self.accepted.is_none(){return}
  let elapsed=now.saturating_duration_since(self.at);
  if elapsed>Duration::from_secs(2){return}
  self.first_select.get_or_insert(elapsed);
  self.ticks=self.ticks.saturating_add(1);self.action=action;self.desired=desired;self.lock=lock;self.entry=entry;
  if desired.attack()&&matched{self.chosen=Some(elapsed);}
  else{self.chosen=None;}
 }
 fn animate(&mut self,now:Instant,desired:Move,actual:Move,started:bool,clip:&'static str){
  if self.animated.is_some()||self.chosen.is_none()||self.desired!=desired||!actual.attack()||!started{return}
  let elapsed=now.saturating_duration_since(self.at);
  if elapsed>Duration::from_secs(2){return}
  self.animated=Some(elapsed);self.clip=Some(clip);
 }
 fn display(&self,now:Instant)->String{
  fn ms(d:Option<Duration>)->String{d.map(|v|format!("{:.1}",v.as_secs_f64()*1000.)).unwrap_or_else(||"-".into())}
  let age=now.saturating_duration_since(self.at);
  let status=if self.animated.is_some(){"START"}else if age>Duration::from_secs(2){"TIMEOUT"}else if self.accepted.is_none(){"NO EDGE"}else if self.chosen.is_some(){"SELECTED"}else{"WAIT"};
  format!("{} {} | {}\n{} ms: edge {} / tick {} / select {} / anim {}\n{:?}>{:?} {} #{} {}\n{}",
   if self.key==9{"PUNCH"}else{"KICK"},if self.raw{"touch"}else{"sample"},status,
   if self.raw{"tap"}else{"edge"},ms(self.accepted),ms(self.first_select),ms(self.chosen),ms(self.animated),
   self.action,self.desired,self.lock,self.ticks,if self.entry{"entry"}else{"-"},self.clip.unwrap_or("-"))
 }
}
pub(crate) fn enabled()->bool{ENABLED.load(Ordering::Relaxed)}
pub(crate) fn set_enabled(on:bool){
 if ENABLED.swap(on,Ordering::Relaxed)!=on{if let Ok(mut trace)=TRACE.lock(){*trace=None;}}
}
pub(crate) fn raw(key:u8){
 if !enabled(){return}
 if let Ok(mut t)=TRACE.lock(){*t=Some(Trace::new(key,Instant::now(),true));}
}
pub(crate) fn accepted(key:u8){
 if !enabled(){return}
 if let Ok(mut t)=TRACE.lock(){
  let now=Instant::now();
  if let Some(trace)=t.as_mut().filter(|v|v.key==key&&v.raw&&v.accepted.is_none()&&now.saturating_duration_since(v.at)<Duration::from_millis(100)){trace.accept(now);}
  else{let mut trace=Trace::new(key,now,false);trace.accept(now);*t=Some(trace);}
 }
}
pub(crate) fn select(action:Move,desired:Move,lock:&'static str,entry:bool,presses:[bool;2]){
 if !enabled(){return}
 if let Ok(mut t)=TRACE.lock(){if let Some(v)=t.as_mut(){let matched=presses[usize::from(v.key==10)];v.select(Instant::now(),action,desired,lock,entry,matched);}}
}
pub(crate) fn animation(desired:Move,before:Move,before_tick:u32,actual:Move,after_tick:u32,clip:&'static str){
 if !enabled(){return}
 if let Ok(mut t)=TRACE.lock(){if let Some(v)=t.as_mut(){v.animate(Instant::now(),desired,actual,actual!=before||after_tick<before_tick,clip);}}
}
pub(crate) fn display()->String{
 if !enabled(){return String::new()}
 TRACE.lock().ok().and_then(|t|t.as_ref().map(|v|v.display(Instant::now()))).unwrap_or_else(||"INPUT: tap punch/kick".into())
}
#[cfg(test)]mod tests{
 use super::*;
 #[test]fn separates_touch_selection_and_animation(){
  let t=Instant::now();let mut v=Trace::new(9,t,true);
  v.accept(t+Duration::from_millis(2));
  v.select(t+Duration::from_millis(10),Move::DoubleStepForward,Move::Idle,"LOCK",false,true);
  v.select(t+Duration::from_millis(30),Move::Idle,Move::Punch,"OPEN",true,true);
  v.animate(t+Duration::from_millis(31),Move::Punch,Move::Punch,false,"punch");
  assert!(v.animated.is_none());
  v.animate(t+Duration::from_millis(32),Move::Punch,Move::Punch,true,"punch");
  assert_eq!(v.accepted,Some(Duration::from_millis(2)));
  assert_eq!(v.first_select,Some(Duration::from_millis(10)));
  assert_eq!(v.chosen,Some(Duration::from_millis(30)));
  assert_eq!(v.animated,Some(Duration::from_millis(32)));
  assert!(v.display(t+Duration::from_millis(33)).contains("START"));
 }
 #[test]fn rejected_or_unmatched_press_is_not_an_attack(){
  let t=Instant::now();let mut v=Trace::new(10,t,true);
  v.select(t,Move::Idle,Move::Kick,"OPEN",true,true);
  assert!(v.first_select.is_none());v.accept(t);
  v.select(t,Move::Idle,Move::Kick,"OPEN",true,false);
  v.animate(t,Move::Kick,Move::Kick,true,"kick");
  assert!(v.animated.is_none());assert!(v.display(t+Duration::from_secs(3)).contains("TIMEOUT"));
 }
}
