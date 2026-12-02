use bevy::prelude::*;
use crate::{assets::Frame,core::Actor};
pub fn point(frame:&Frame,a:&Actor,i:usize)->Vec2 { let p=frame.points[i];Vec2::new(a.x+a.facing*p[0],p[1]+a.motion.elevation) }
// Distance of a point to a segment, robust for coincident endpoints.
pub fn distance(p:Vec2,a:Vec2,b:Vec2)->f32 {let d=b-a; let t=if d.length_squared()>1e-8{((p-a).dot(d)/d.length_squared()).clamp(0.,1.)}else{0.};(p-a-d*t).length()}
#[cfg(test)]mod tests{use super::*;#[test]fn segment(){assert!((distance(Vec2::new(2.,3.),Vec2::ZERO,Vec2::new(4.,0.))-3.).abs()<0.001);}}
