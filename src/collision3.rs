//! Shared 3D capsule math; avoids projection of physical contacts into the 2D screen.
use bevy::prelude::*;
#[derive(Clone,Copy,Debug)]
pub struct Capsule {pub a:Vec3,pub b:Vec3,pub radius:f32}
/// Closest parameters on two finite segments (also handles point segments).
pub fn closest(a:Vec3,b:Vec3,c:Vec3,d:Vec3)->(f32,f32){
 let u=b-a;let v=d-c;let r=a-c;let aa=u.length_squared();let ee=v.length_squared();let f=v.dot(r);
 if aa<=1e-8&&ee<=1e-8{return (0.,0.)}
 if aa<=1e-8{return (0.,(f/ee).clamp(0.,1.))}
 let cc=u.dot(r);if ee<=1e-8{return ((-cc/aa).clamp(0.,1.),0.)}
 let bb=u.dot(v);let den=aa*ee-bb*bb;
 let mut s=if den>1e-8*aa*ee{((bb*f-cc*ee)/den).clamp(0.,1.)}else{0.};let mut t=(bb*s+f)/ee;
 if t<0.{t=0.;s=(-cc/aa).clamp(0.,1.);}else if t>1.{t=1.;s=((bb-cc)/aa).clamp(0.,1.);}(s,t)
}
pub fn point_on(p:Vec3,c:Capsule)->Vec3{let d=c.b-c.a;let t=if d.length_squared()>1e-8{((p-c.a).dot(d)/d.length_squared()).clamp(0.,1.)}else{0.};c.a+d*t}
pub fn near(p:Vec3,c:Capsule,r:f32)->bool{let r=Vec3::splat(r);p.cmpge(c.a.min(c.b)-r).all()&&p.cmple(c.a.max(c.b)+r).all()}
/// Deterministic normal for coincident centres. Prefer previous separation, then a perpendicular axis.
pub fn normal(delta:Vec3,old:Vec3,axis:Vec3)->Vec3{if delta.length_squared()>1e-10{return delta.normalize();}if old.length_squared()>1e-10{return old.normalize();}let n=axis.cross(Vec3::Z).normalize_or_zero();if n.length_squared()>0.5{n}else{Vec3::X}}
#[cfg(test)]mod tests{use super::*;
 #[test]fn crossing_and_parallel(){let(a,b)=closest(-Vec3::X,Vec3::X,-Vec3::Y,Vec3::Y);assert!((a-0.5).abs()<1e-5&&(b-0.5).abs()<1e-5);let(a,b)=closest(Vec3::ZERO,Vec3::X,Vec3::Y,Vec3::ONE);assert!((Vec3::X*a-(Vec3::Y.lerp(Vec3::ONE,b))).length()>=0.99);}
 #[test]fn point_and_zero(){assert_eq!(closest(Vec3::ZERO,Vec3::ZERO,-Vec3::X,Vec3::X),(0.,0.5));assert!(normal(Vec3::ZERO,Vec3::ZERO,Vec3::ZERO).is_finite());}
}

/// Swept AABB and conservative advancement for linearly moving collision features.
/// Distance between convex primitives is Lipschitz bounded by the maximum endpoint
/// relative speed. A small tolerance and a conservative iteration-limit result prevent
/// the usual end-of-step tunnelling; constraint iterations may still leave residuals.
#[derive(Clone,Copy,Debug)]pub struct Bounds{pub lo:Vec3,pub hi:Vec3}
impl Bounds{
 pub fn swept(old:&[Vec3],new:&[Vec3],r:f32)->Self{let mut lo=Vec3::splat(f32::INFINITY);let mut hi=Vec3::splat(f32::NEG_INFINITY);for &p in old.iter().chain(new){lo=lo.min(p);hi=hi.max(p);}Self{lo:lo-Vec3::splat(r),hi:hi+Vec3::splat(r)}}
 pub fn overlaps(self,b:Self)->bool{self.lo.cmple(b.hi).all()&&b.lo.cmple(self.hi).all()}
}
#[derive(Clone,Copy,Debug)]pub struct Sweep<const K:usize>{pub time:f32,pub normal:Vec3,pub feature:[f32;K],pub conservative:bool}
fn speed_bound(a0:&[Vec3],a1:&[Vec3],b0:&[Vec3],b1:&[Vec3])->f32{let mut speed=0.0_f32;for (&a,&b) in a0.iter().zip(a1){for (&c,&d) in b0.iter().zip(b1){speed=speed.max(((b-a)-(d-c)).length());}}speed}
fn sweep<const K:usize>(r:f32,speed:f32,at:impl Fn(f32)->(Vec3,[f32;K]))->Option<Sweep<K>>{
 const EPS:f32=0.001;let(mut t,mut last)=(0.0_f32,Vec3::ZERO);
 for _ in 0..48{let(d,f)=at(t);let l=d.length();if !l.is_finite(){return None;}
  if l<=r+EPS{return Some(Sweep{time:t,normal:normal(d,last,Vec3::ZERO),feature:f,conservative:false});}
  if speed<=1e-8||t>=1.{return None;}last=d;
  let step=(l-r-EPS)/speed;if step>1.-t{return None;}if step<=1e-7{return Some(Sweep{time:t,normal:normal(d,last,Vec3::ZERO),feature:f,conservative:true});}t=(t+step).min(1.);
 }
 let(d,f)=at(t);Some(Sweep{time:t,normal:normal(d,last,Vec3::ZERO),feature:f,conservative:true})
}
/// Closest barycentric coordinates on a closed triangle, including degenerate faces.
pub fn triangle_weights(p:Vec3,v:[Vec3;3])->[f32;3]{
 let a=v[0];let ab=v[1]-a;let ac=v[2]-a;let q=p-a;let aa=ab.dot(ab);let bb=ab.dot(ac);let cc=ac.dot(ac);let den=aa*cc-bb*bb;
 if den>1e-8*(aa*cc).max(1e-12){let u=(cc*q.dot(ab)-bb*q.dot(ac))/den;let w=(aa*q.dot(ac)-bb*q.dot(ab))/den;if u>=0.&&w>=0.&&u+w<=1.{return [1.-u-w,u,w];}}
 let mut best=f32::INFINITY;let mut result=[1.,0.,0.];for (i,j) in [(0,1),(1,2),(2,0)]{let e=v[j]-v[i];let l=e.length_squared();let t=if l>1e-12{((p-v[i]).dot(e)/l).clamp(0.,1.)}else{0.};let d=p.distance_squared(v[i]+e*t);if d<best{best=d;result=[0.;3];result[i]=1.-t;result[j]=t;}}result
}
pub fn triangle_point(v:[Vec3;3],w:[f32;3])->Vec3{v[0]*w[0]+v[1]*w[1]+v[2]*w[2]}
pub fn swept_segments(a0:[Vec3;2],a1:[Vec3;2],b0:[Vec3;2],b1:[Vec3;2],r:f32)->Option<Sweep<2>>{
 if !Bounds::swept(&a0,&a1,r).overlaps(Bounds::swept(&b0,&b1,0.)){return None;}
 sweep(r,speed_bound(&a0,&a1,&b0,&b1),|t|{let a=a0[0].lerp(a1[0],t);let b=a0[1].lerp(a1[1],t);let c=b0[0].lerp(b1[0],t);let d=b0[1].lerp(b1[1],t);let(u,v)=closest(a,b,c,d);(a.lerp(b,u)-c.lerp(d,v),[u,v])})
}
pub fn swept_triangle(p0:Vec3,p1:Vec3,v0:[Vec3;3],v1:[Vec3;3],r:f32)->Option<Sweep<3>>{
 if !Bounds::swept(&[p0],&[p1],r).overlaps(Bounds::swept(&v0,&v1,0.)){return None;}
 sweep(r,speed_bound(&[p0],&[p1],&v0,&v1),|t|{let p=p0.lerp(p1,t);let v=std::array::from_fn(|i|v0[i].lerp(v1[i],t));let w=triangle_weights(p,v);(p-triangle_point(v,w),w)})
}
#[cfg(test)]mod swept_tests{use super::*;
 #[test]fn fast_crossing_segments(){let a=[Vec3::new(-1.,10.,0.),Vec3::new(1.,10.,0.)];let b=[Vec3::new(0.,0.,-1.),Vec3::new(0.,0.,1.)];let h=swept_segments(a,a.map(|p|p-Vec3::Y*20.),b,b,0.5).unwrap();assert!((h.time-0.475).abs()<0.001);assert!(h.normal.y>0.99);}
 #[test]fn moving_triangle_and_fast_vertex(){let t=[Vec3::new(-2.,0.,-2.),Vec3::new(2.,0.,-2.),Vec3::new(0.,0.,2.)];let h=swept_triangle(Vec3::Y*20.,-Vec3::Y*20.,t,t.map(|p|p+Vec3::Y*5.),0.5).unwrap();assert!((h.time-19.5/45.).abs()<0.001);assert!(h.normal.y>0.99);assert!(swept_triangle(Vec3::X*20.,Vec3::X*21.,t,t,0.5).is_none());}
 #[test]fn degenerate_face(){let v=[Vec3::ZERO,Vec3::X,Vec3::X*2.];let w=triangle_weights(Vec3::new(1.5,2.,0.),v);assert!(triangle_point(v,w).distance(Vec3::X*1.5)<1e-5);}
}
