//! Camera and staged presentation. Source parameters/poses are preserved; the
//! controller, timing interpretation, framing, and ground-shadow shading are reconstructed.
use bevy::{prelude::*,render::camera::ScalingMode,time::{Real,Virtual},window::PrimaryWindow};
use serde::Deserialize;
use std::{collections::BTreeMap,sync::OnceLock};
use crate::{assets::{Frame,Library},core::{Actor,Fight},campaign::Session,animation::Move};
const FLOOR:f32=-174.;
// User-requested battle-only zoom out: enlarge the orthographic viewport by 10%.
const BATTLE_VIEW_SCALE:f32=1.10;
const BLEND:u32=16;
#[derive(Deserialize)]struct ClipRef { name:String, clip:String, first:usize, end:usize, mid:u32 }
#[derive(Deserialize)]struct Data {
 camera:BTreeMap<String,String>, hit_effects:BTreeMap<String,BTreeMap<String,String>>,
 families:BTreeMap<String,BTreeMap<String,ClipRef>>, clips:BTreeMap<String,Vec<Vec<[f32;2]>>>, root_tracks:BTreeMap<String,Vec<f32>>,
}
fn data()->&'static Data{static DB:OnceLock<Data>=OnceLock::new();DB.get_or_init(||serde_json::from_str(include_str!("../assets/data/cinematic.json")).expect("cinematic source data"))}
fn value(m:&BTreeMap<String,String>,key:&str)->f32{m[key].parse::<f32>().expect("source numeric parameter")}
fn clip(a:&Actor,kind:&str)->Option<&'static ClipRef>{if a.dummy||crate::equipment::static_model(&a.armor_id).is_some(){return None;}data().families.get(crate::equipment::family(a))?.get(kind)}
fn intro(a:&Actor,i:usize)->Option<&'static ClipRef>{clip(a,if i==0{"left"}else{"right"})}
fn length(c:&ClipRef)->u32{((c.end-c.first+1) as u32*c.mid*2).max(1)}
fn pose(c:&ClipRef,age:f32,base:&Frame,enter:bool)->(Frame,f32){
 let frames=&data().clips[&c.clip];let p=(c.first-1) as f32+age.max(0.)/(2*c.mid) as f32;
 let i=(p.floor() as usize).min(c.end-1);let j=(i+1).min(c.end-1);let w=p.fract();
 let mut f=base.clone();let mix=if enter{crate::transition::weight(age/BLEND as f32)*crate::transition::weight((length(c) as f32+BLEND as f32-age)/BLEND as f32)}else{crate::transition::weight(age/BLEND as f32)};
 for (k,v) in f.points.iter_mut().take(67).enumerate(){let a=Vec2::from_array(frames[i][k]);let b=Vec2::from_array(frames[j][k]);*v=Vec2::from_array(*v).lerp(a.lerp(b,w),mix).to_array();}let track=&data().root_tracks[&c.clip];let root=track[i]+(track[j]-track[i])*w;let anchor=track[if enter{c.end-1}else{c.first-1}];(f,(root-anchor)*mix)
}
#[derive(Clone,Copy,Debug,PartialEq,Eq,PartialOrd,Ord)]pub enum Impact{Head,Critical,Shock,Final}
#[derive(Default)]pub struct Stage{pub intro_age:Option<u32>,pub victory:Option<(usize,u32)>,pub cue:Option<(u64,Impact)>}
impl Stage{pub fn record(&mut self,tick:u64,kind:Impact){if self.cue.is_none_or(|(_,k)|kind>=k){self.cue=Some((tick,kind));}}}
/// Intro is outside the battle clock, damage, AI, and input consumption.
pub fn intro_step(f:&mut Fight)->bool{
 let Some(age)=f.cinematic.intro_age else{return false};
 let end=f.actors.iter().enumerate().filter_map(|(i,a)|intro(a,i).map(length)).max().map_or(0,|t|t+BLEND);
 if age>=end{f.cinematic.intro_age=None;f.message.clear();return false;}
 for i in 0..2{if let Some(c)=intro(&f.actors[i],i){stage_audio(f,i,c,age);}}f.cinematic.intro_age=Some(age+1);true
}
/// Only animate a living, grounded, recovered winner. Never replace a KO or a paired attack.
pub fn victory_step(f:&mut Fight){
 if let Some((i,age))=f.cinematic.victory{
  let Some(c)=clip(&f.actors[i],"win")else{return};let end=length(c)+BLEND;
  if age<end{stage_audio(f,i,c,age+1);}f.cinematic.victory=Some((i,(age+1).min(end)));
  if age<end{f.result_delay=f.result_delay.max(2);}return;
 }
 let (a,b)=(f.actors[0].hp,f.actors[1].hp);if a==b{return;}
 let i=if b>a{1}else{0};let a=&f.actors[i];
 if a.hp>0.&&a.anim.action==Move::Idle&&a.motion.ragdoll.is_none()&&!crate::physics::recovering(a)&&a.motion.elevation.abs()<1.&&clip(a,"win").is_some(){f.cinematic.victory=Some((i,0));if let Some(c)=clip(&f.actors[i],"win"){stage_audio(f,i,c,0);}f.result_delay=f.result_delay.max(2);}
}
fn stage_audio(f:&mut Fight,i:usize,c:&ClipRef,age:u32){
 let stride=c.mid*2;let n=length(c);
 if age==0{f.audio.staged(&f.actors[i],i,&c.name,None,"AnimationStart");}
 if age<n&&age%stride==0{let frame=c.first as u32+age/stride;f.audio.staged(&f.actors[i],i,&c.name,Some(frame),"");}
 if age==n{f.audio.staged(&f.actors[i],i,&c.name,None,"AnimationEnd");}
}
pub fn display_pose(f:&Fight,i:usize,lib:&Library,alpha:f32)->(Frame,f32,bool){
 let a=&f.actors[i];let (base,x)=crate::physics::render_pose(a,lib,alpha);
 if let Some(age)=f.cinematic.intro_age{if let Some(c)=intro(a,i){let (p,dx)=pose(c,age.saturating_sub(1) as f32+alpha,&base,true);return(p,(x+dx*a.facing).clamp(-crate::ragdoll::WALL,crate::ragdoll::WALL),true);}}
 if let Some((winner,age))=f.cinematic.victory{if winner==i{if let Some(c)=clip(a,"win"){let (p,dx)=pose(c,age.saturating_sub(1) as f32+alpha,&base,false);return(p,(x+dx*a.facing).clamp(-crate::ragdoll::WALL,crate::ragdoll::WALL),true);}}}
 (base,x,false)
}
#[derive(Resource)]pub struct Rig{pub center:f32,pub alpha:f32,pub height:f32,pub width:f32,y:f32,active:bool,last_tick:u64,age:f32,impact:Option<Impact>,shake:Vec2}
impl Default for Rig{fn default()->Self{Self{center:0.,alpha:1.,height:512.,width:910.2222,y:0.,active:false,last_tick:0,age:0.,impact:None,shake:Vec2::ZERO}}}
impl Rig{
 /// Uniform cover of an opaque base layer only; original scaling flags are not decoded.
 pub fn cover(&self,at:Vec2,size:Vec2)->f32{
  if !self.active||size.x<=0.||size.y<=0.{return 1.;}
  let x=(self.width+2.*(at.x-self.shake.x).abs())/size.x;
  let y=(self.height+2.*(at.y-self.y-self.shake.y).abs())/size.y;
  x.max(y).max(1.).min(4.)
 }
 /// A baked arena includes the floor. Scale about that plane instead of the picture center.
 pub fn cover_ground(&self,at:Vec2,size:Vec2)->f32{
  if !self.active||size.x<=0.||size.y<=0.{return 1.;}
  let x=(self.width+2.*(at.x-self.shake.x).abs())/size.x;
  let above=at.y+size.y*0.5-FLOOR;let below=FLOOR-(at.y-size.y*0.5);
  let top=(self.y+self.shake.y+self.height*0.5-FLOOR).max(0.);
  let bottom=(FLOOR-self.y-self.shake.y+self.height*0.5).max(0.);
  x.max(top/above.max(1.)).max(bottom/below.max(1.)).clamp(1.,4.)
 }
}
fn smooth(now:f32,target:f32,rate:f32,dt:f32)->f32{now+(target-now)*(1.-(-rate*dt).exp())}
/// Body nodes only: do not zoom out to invalid/unused weapon control points.
fn bounds(f:&Frame,x:f32,facing:f32)->(f32,f32,f32){let mut lo=x;let mut hi=x;let mut top=0.0_f32;for p in f.points.iter().take(19){if p[0].is_finite()&&p[1].is_finite(){let a=x+p[0]*facing;lo=lo.min(a);hi=hi.max(a);top=top.max(p[1]);}}(lo,hi,top)}
/// Original MaxWidth/BindingLength/MaxWidthDelta; framing equation is a reconstruction.
fn target(lo:f32,hi:f32,top:f32,aspect:f32,focus:f32,close:bool)->(f32,f32,f32){
 let cfg=&data().camera;let margin=value(cfg,"BindingLength");let max_width=value(cfg,"MaxWidth");let aspect=aspect.clamp(0.5,4.0);
 let minimum=if close{680.0_f32}else{760.0_f32};
 let width=(hi-lo+2.*margin).max(minimum).max((top+84.).max(if close{350.}else{400.})*aspect).min(max_width)*BATTLE_VIEW_SCALE;
 let height=width/aspect;let slack=(width-(hi-lo)).max(0.)*0.5;
 let center=focus.clamp((hi+lo)*0.5-(slack-24.).max(0.),(hi+lo)*0.5+(slack-24.).max(0.)).clamp(-520.,520.);
 // Keep floor visible unless the original width cap makes it impossible.
 let y=(top+FLOOR+45.-height*0.5).max(0.).min((height*0.5+FLOOR-16.).max(0.));
 (center,height,y)
}
fn effect(kind:Impact)->&'static BTreeMap<String,String>{&data().hit_effects[match kind{Impact::Head=>"HeadHit",Impact::Shock=>"Shock",_=>"CriticalHit"}]}
fn pulse(kind:Impact,age:f32)->(Vec2,f32,bool){let e=effect(kind);let duration=value(e,"EffectTime")/60.;let pause=value(e,"PauseTime")/60.;let decay=(1.-age/duration.max(0.001)).clamp(0.,1.);let phase=age*std::f32::consts::TAU*12.;let shake=Vec2::new((phase*value(e,"FrequencyX")).sin()*value(e,"AmplitudeX"),(phase*value(e,"FrequencyY")).sin()*value(e,"AmplitudeY"))*decay*decay;
 // Short real-time slowdown, not a change of the 1/120 simulation step.
 let speed=if age<pause{let u=(age/pause.max(0.001)).clamp(0.,1.);let minimum=if kind==Impact::Final{0.35}else{0.55};minimum+(1.-minimum)*crate::transition::weight(u)}else{1.};(shake,speed,age<duration.max(pause))}
pub fn update(mut f:ResMut<Fight>,s:Res<Session>,lib:Option<Res<Library>>,fixed:Res<Time<Fixed>>,real:Res<Time<Real>>,mut clock:ResMut<Time<Virtual>>,windows:Query<&Window,With<PrimaryWindow>>,mut rig:ResMut<Rig>,mut camera:Query<(&mut Projection,&mut Transform),(With<Camera2d>,Without<crate::menu_preview::PreviewCamera>)>){
 let active=s.battle_visible()&&f.ready&&lib.is_some();
 if !active{*rig=Rig::default();clock.set_relative_speed(1.);}else if let Some(lib)=lib{
  let reset=!rig.active||f.physics_ticks<rig.last_tick||(f.cinematic.intro_age==Some(0));
  if reset{*rig=Rig::default();rig.active=true;}
  if s.active()||reset{
   let dt=real.delta_secs().clamp(0.,0.1);rig.alpha=fixed.overstep_fraction().clamp(0.,1.);
   let (p0,x0,_)=display_pose(&f,0,&lib,rig.alpha);let(p1,x1,_)=display_pose(&f,1,&lib,rig.alpha);
   let (l0,h0,t0)=bounds(&p0,x0,f.actors[0].facing);let(l1,h1,t1)=bounds(&p1,x1,f.actors[1].facing);
   // COM, index 54, and NPivot, index 18, verified against original rig.
   let com=|p:&Frame,x:f32,a:&Actor|x+(p.points[54][0]*a.facing).clamp(-100.,100.);
   let focus=(com(&p0,x0,&f.actors[0])+com(&p1,x1,&f.actors[1])+x0+x1)*0.25;
   let aspect=windows.single().ok().map_or(16./9.,|w|w.width()/w.height().max(1.)).clamp(0.5,4.);
   let close=f.ended||f.boss191.pair.is_some()||f.actors.iter().any(|a|matches!(a.anim.action,Move::Throw|Move::Thrown));
   let (center,height,y)=target(l0.min(l1),h0.max(h1),t0.max(t1),aspect,focus,close);
   if reset{rig.center=center;rig.height=height;rig.y=y;}else{
    rig.center=smooth(rig.center,center,9.,dt);let step=value(&data().camera,"MaxWidthDelta")*60.*dt/aspect.max(1.);
    // Zoom out immediately enough to keep fast opposing fighters in view.
    let desired=smooth(rig.height,height,7.,dt);rig.height+= (desired-rig.height).clamp(-step,step);rig.y=smooth(rig.y,y,8.,dt);
   }
   // Hard safety bounds supplement the smoothed camera when actors separate fast.
   let lo=l0.min(l1);let hi=h0.max(h1);let top=t0.max(t1);let max_width=value(&data().camera,"MaxWidth");
   let required=(hi-lo+48.).max((top+60.)*aspect).min(max_width)/aspect;
   rig.height=rig.height.max(required).min(max_width*BATTLE_VIEW_SCALE/aspect);rig.width=rig.height*aspect;
   let middle=(lo+hi)*0.5;let slack=((rig.width-(hi-lo))*0.5-24.).max(0.);
   rig.center=rig.center.clamp(middle-slack,middle+slack);
   rig.y=rig.y.max(top+FLOOR+32.-rig.height*0.5).clamp(0.,(rig.height*0.5+FLOOR-12.).max(0.));
   if let Some((_,kind))=f.cinematic.cue.take(){if rig.impact.is_none_or(|old|kind>old||(kind==old&&rig.age>=0.15)){rig.impact=Some(kind);rig.age=0.;}}
   let mut speed=1.;rig.shake=Vec2::ZERO;if let Some(kind)=rig.impact{let (shake,rate,live)=pulse(kind,rig.age);rig.shake=shake;speed=rate;rig.age+=dt;if !live{rig.impact=None;}}
   clock.set_relative_speed(if s.active(){speed}else{1.});rig.last_tick=f.physics_ticks;
  }else{clock.set_relative_speed(1.);}
 }
 for (mut p,mut t) in &mut camera{if let Projection::Orthographic(ref mut o)=*p{o.scaling_mode=ScalingMode::FixedVertical{viewport_height:rig.height};}t.translation.x=rig.shake.x;t.translation.y=rig.y+rig.shake.y;}
}
#[cfg(test)]mod tests{use super::*;
 #[test]fn original_parameters(){assert_eq!(data().camera["CameraNode"],"COM");assert_eq!(data().camera["BindingNode"],"NPivot");assert_eq!(value(&data().camera,"MaxWidth"),1100.);assert_eq!(data().clips.len(),46);assert_eq!(data().families.len(),76);}
 #[test]fn framing_and_speed(){for aspect in [1.33,1.77,2.1,2.4]{for dist in [0.,100.,400.,840.]{let (x,h,y)=target(-dist/2.,dist/2.,240.,aspect,0.,false);assert_eq!(x,0.);assert!(h>0.&&y.is_finite());assert!(h*aspect<=1100.1*BATTLE_VIEW_SCALE);}}assert_eq!(pulse(Impact::Head,0.).1,1.);assert!(pulse(Impact::Critical,0.).1<1.);assert_eq!(pulse(Impact::Final,1.).1,1.);}
 #[test]fn battle_zoom_out_preserves_original_framing_ratio(){
  for aspect in [1.33_f32,1.77,2.1,2.4,2.8]{for close in [false,true]{for dist in [0.0_f32,100.,400.,840.]{for top in [100.0_f32,240.,450.]{
   let minimum=if close{680.0_f32}else{760.0_f32};
   let original=(dist+200.).max(minimum).max((top+84.).max(if close{350.}else{400.})*aspect).min(1100.);
   let (_,h,y)=target(-dist/2.,dist/2.,top,aspect,0.,close);
   assert!((h*aspect-original*BATTLE_VIEW_SCALE).abs()<0.001);
   assert!(y.is_finite()&&h>0.);
  }}}}
  assert_eq!(Rig::default().height,512.);
 }
 #[test]fn cue_priority(){let mut s=Stage::default();s.record(12,Impact::Final);s.record(12,Impact::Head);assert_eq!(s.cue,Some((12,Impact::Final)));s.record(13,Impact::Head);assert_eq!(s.cue,Some((12,Impact::Final)));s.cue.take();s.record(14,Impact::Head);assert_eq!(s.cue,Some((14,Impact::Head)));}
 #[test]fn intro_has_no_game_clock_side_effect(){let mut f=Fight::default();f.actors[0].weapon=crate::inventory::Weapon::Fists;f.actors[1].dummy=true;f.cinematic.intro_age=Some(0);let remaining=f.remaining;let mut steps=0;while intro_step(&mut f){steps+=1;assert!(steps<1000);}assert!(steps>0);assert_eq!((f.physics_ticks,f.ticks,f.remaining),(0,0,remaining));assert!(f.cinematic.intro_age.is_none());}
 #[test]fn victory_keeps_result_until_finished(){let mut f=Fight::default();f.actors[0].weapon=crate::inventory::Weapon::Fists;f.actors[1].hp=0.;f.ended=true;f.result_delay=0;victory_step(&mut f);assert_eq!(f.cinematic.victory,Some((0,0)));assert!(f.result_delay>=2);let c=clip(&f.actors[0],"win").unwrap();for _ in 0..length(c)+BLEND{f.result_delay=0;victory_step(&mut f);assert!(f.result_delay>=2);}f.result_delay=0;victory_step(&mut f);assert_eq!(f.result_delay,0);}
 #[test]fn roots_and_pose_bounds(){for f in data().families.values(){for c in f.values(){assert!(c.first>=1&&c.end<=data().clips[&c.clip].len()&&c.end>=c.first);assert_eq!(data().root_tracks[&c.clip].len(),data().clips[&c.clip].len());}}}

}
