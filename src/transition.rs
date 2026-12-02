//! World-space pose handoff. Durations use simulation ticks (120 Hz), never render frames.
use bevy::prelude::*;
pub const N: usize = 67;
pub const HZ: u32 = 120;
pub const SOURCE_HZ: u32 = 60;
pub const RATIO: u32 = HZ / SOURCE_HZ;
pub const DT: f32 = 1.0 / HZ as f32;
pub const RECOVERY_TICKS: u32 = 24; // 200 ms minimum, independent reconstruction.
pub const MAX_RECOVERY_TICKS: u32 = 60; // 500 ms maximum.
pub fn recovery_ticks(from:&Pose,to:&Pose,first_half:bool)->u32{let distance=from.iter().zip(to).map(|(a,b)|a.distance(*b)).fold(0.0_f32,f32::max);let n=((1.875*distance/12.).ceil() as u32).clamp(RECOVERY_TICKS,MAX_RECOVERY_TICKS-1);let even=(n+1)&!1; if first_half{even.min(MAX_RECOVERY_TICKS-2)+1}else{even}}
pub type Pose = [Vec3; N];
pub fn weight(u: f32) -> f32 { let u=u.clamp(0.,1.); (u*u*u*(10.+u*(-15.+6.*u))).clamp(0.,1.) }
pub fn interpolate(a:&Pose,b:&Pose,t:f32)->Pose { let t=t.clamp(0.,1.); std::array::from_fn(|i|a[i].lerp(b[i],t)) }
pub fn velocity(a:&Pose,b:&Pose)->Pose {std::array::from_fn(|i|((b[i]-a[i])/DT).clamp_length_max(2880.))}
#[derive(Clone,Debug)]
pub struct Blend { pub from:Pose, pub velocity:Pose, pub elapsed:u32, pub duration:u32, pub recovery:bool, pub root_shift:f32, pub applied_shift:f32, pub end_velocity:Pose }
impl Blend {
 pub fn new(from:Pose,velocity:Pose,duration:u32,recovery:bool,root_shift:f32)->Self{Self{from,velocity,elapsed:0,duration:duration.max(1),recovery,root_shift,applied_shift:0.,end_velocity:[Vec3::ZERO;N]}}
 pub fn progress(&self)->f32{(self.elapsed as f32/self.duration as f32).clamp(0.,1.)}
 pub fn advance(&mut self)->f32{self.elapsed=(self.elapsed+1).min(self.duration);let desired=self.root_shift*weight(self.progress());let delta=desired-self.applied_shift;self.applied_shift=desired;delta}
 pub fn done(&self)->bool{self.elapsed>=self.duration}
 pub fn sample(&self,target:&Pose)->Pose{
  let u=self.progress();if u<=0.{return self.from}if u>=1.{return *target}
  let w=weight(u);
  if self.recovery {
   // Local velocity matching at both ends, rather than a long extrapolation of weapon motion.
   let span=4.;let start=(self.elapsed as f32/span).clamp(0.,1.);
   let end=((self.elapsed as f32-self.duration as f32+span)/span).clamp(0.,1.);
   let a=span*DT*start*(1.-start)*(1.-start);let b=span*DT*end*end*(end-1.);
   std::array::from_fn(|i|self.from[i].lerp(target[i],w)+self.velocity[i].clamp_length_max(2880.)*a+self.end_velocity[i].clamp_length_max(2880.)*b)
  }else{let carry=u*(1.-u)*(1.-u)*(self.duration as f32*DT);std::array::from_fn(|i|self.from[i].lerp(target[i],w)+self.velocity[i]*carry)}
 }
}
#[cfg(test)]mod tests{
 use super::*;
 #[test]fn exact_endpoints_and_root(){let a=[Vec3::new(1.,2.,3.);N];let b=[Vec3::new(11.,20.,30.);N];let mut v=Blend::new(a,[Vec3::X;N],24,true,42.);assert_eq!(v.sample(&b),a);let mut shift=0.;for _ in 0..24{shift+=v.advance();}assert_eq!(v.sample(&b),b);assert!((shift-42.).abs()<1e-5);assert!(v.done());}
 #[test]fn adaptive_recovery_aligns_logic(){let a=[Vec3::ZERO;N];let b=[Vec3::splat(500.);N];assert_eq!(recovery_ticks(&a,&a,false),24);assert_eq!(recovery_ticks(&a,&a,true)%2,1);assert!(recovery_ticks(&a,&b,false)<=60);assert!(recovery_ticks(&a,&b,false)>24);}
 #[test]fn zero_weight_slopes(){assert!(weight(0.001)<1e-7);assert!((1.-weight(0.999)).abs()<1e-5);}
 #[test]fn render_endpoints(){let a=[Vec3::ZERO;N];let b=[Vec3::ONE;N];assert_eq!(interpolate(&a,&b,0.),a);assert_eq!(interpolate(&a,&b,1.),b);assert_eq!(interpolate(&a,&b,0.5),[Vec3::splat(0.5);N]);}
}
