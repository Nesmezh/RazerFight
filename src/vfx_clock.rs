//! Presentation-only timing. Source frames retain their reconstructed 30 Hz
//! cadence. The existing profile-driven 60/120 FPS render cap controls how
//! often this continuous sampler runs. No change to gameplay time or RNG.
pub const SOURCE_FRAME_TICKS:u64=4; // four 120 Hz simulation ticks
#[derive(Clone,Copy,Debug,PartialEq)]
pub struct Sample{pub current:usize,pub next:usize,pub mix:f32}
pub fn sample(count:usize,ticks:f32,repeat:bool)->Option<Sample>{
 if count==0||!ticks.is_finite(){return None}
 let phase=ticks.max(0.)/SOURCE_FRAME_TICKS as f32;
 let phase=if repeat{phase.rem_euclid(count as f32)}else{phase.min((count-1) as f32)};
 let current=(phase.floor() as usize).min(count-1);
 let next=if current+1<count{current+1}else if repeat{0}else{current};
 let mix=if current==next{0.}else{(phase-current as f32).clamp(0.,1.)};
 Some(Sample{current,next,mix})
}
/// Gameplay shot age and cast delay change every second physics tick (even).
/// Recover the odd half-step and actual fractional render time in between.
pub fn gameplay_substep(physics_ticks:u64,alpha:f32)->f32{(physics_ticks%2) as f32+alpha.clamp(0.,1.)}
#[cfg(test)]mod tests{use super::*;
 #[test]fn nominal_60_and_120(){
  for fps in [60,120]{let step=120/fps;for i in 0..fps{let ticks=(i*step) as f32;let s=sample(31,ticks,false).unwrap();assert_eq!(s.current,(i*step/4) as usize);assert_eq!(s.mix,(i*step%4) as f32/4.);}
  assert_eq!(sample(31,120.,false).unwrap(),Sample{current:30,next:30,mix:0.});}
 }
 #[test]fn endpoints(){assert_eq!(sample(3,11.,true),Some(Sample{current:2,next:0,mix:0.75}));assert_eq!(sample(3,12.,true),Some(Sample{current:0,next:1,mix:0.}));assert_eq!(sample(3,100.,false),Some(Sample{current:2,next:2,mix:0.}));assert_eq!(sample(1,9.,true),Some(Sample{current:0,next:0,mix:0.}));assert_eq!(sample(0,0.,true),None);assert_eq!(sample(3,f32::NAN,true),None);}
 #[test]fn half_steps_and_fractional_render_time(){for t in 0..120{let expected=t as f32+0.25;let age=t/2;assert_eq!(age as f32*2.+gameplay_substep(t,0.25),expected);}}
 #[test]fn no_restart_when_mode_changes(){let mut last=0.;for t in [0.,1.,2.,3.,5.,7.,9.,10.,11.,12.]{let s=sample(31,t,false).unwrap();let at=s.current as f32+s.mix;assert!(at>=last);last=at;}assert_eq!(last,3.);}
}
