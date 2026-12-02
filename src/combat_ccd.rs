//! Continuous contact of projected (render-space) moving segments and weapon surfaces.
//! Unlike the physical solver, a hit requires a verified geometric contact, not merely
//! exhaustion of a conservative-advancement iteration budget.
use bevy::prelude::*;

#[derive(Clone, Copy, Debug)]
pub struct Segment { pub a: Vec2, pub b: Vec2, pub radius: f32 }
#[derive(Clone, Copy, Debug)]
pub struct Contact { pub t: f32, pub point: Vec2 }
const SKIN: f64 = 0.02; // numerical tolerance in game units, not extra weapon reach
impl Segment {
    pub fn at(self, other: Self, t: f32) -> Self {
        Self { a: self.a.lerp(other.a,t), b: self.b.lerp(other.b,t), radius: self.radius.max(other.radius) }
    }
    fn finite(self) -> bool { self.a.is_finite() && self.b.is_finite() && self.radius.is_finite() && self.radius>=0. }
}
fn v(p:Vec2)->DVec2 { DVec2::new(p.x as f64,p.y as f64) }
use bevy::math::DVec2;
fn closest(a:DVec2,b:DVec2,c:DVec2,d:DVec2)->(DVec2,DVec2) {
    let (u,w,r)=(b-a,d-c,a-c);
    let (aa,ee,ff)=(u.length_squared(),w.length_squared(),w.dot(r));
    let (s,t)=if aa<1e-20 && ee<1e-20 {(0.,0.)}
        else if aa<1e-20 {(0.,(ff/ee).clamp(0.,1.))}
        else {let cc=u.dot(r);if ee<1e-20 {((-cc/aa).clamp(0.,1.),0.)}
            else {let bb=u.dot(w);let den=aa*ee-bb*bb;
                let mut s=if den>1e-14*aa*ee {((bb*ff-cc*ee)/den).clamp(0.,1.)}else{0.};
                let mut t=(bb*s+ff)/ee;
                if t<0.{t=0.;s=(-cc/aa).clamp(0.,1.);}else if t>1.{t=1.;s=((bb-cc)/aa).clamp(0.,1.);}(s,t)}};
    (a+u*s,c+w*t)
}
fn eval(c:&[f64],t:f64)->f64 { c.iter().rev().fold(0.,|acc,x|acc*t+x) }
// Isolate all real roots on [0,1] via derivative extrema, including tangencies.
// Low degree (<=4) and f64 keep this well-conditioned at ordinary arena scales.
fn roots(c:&[f64], out:&mut Vec<f64>) {
    let scale=c.iter().map(|x|x.abs()).fold(0.,f64::max);
    if scale==0. || !scale.is_finite(){return;}
    let mut c:Vec<f64>=c.iter().map(|x|x/scale).collect();
    while c.len()>1 && c.last().unwrap().abs()<1e-15 {c.pop();}
    if c.len()==1{return;}
    if c.len()==2 {let t=-c[0]/c[1];if (-1e-12..=1.+1e-12).contains(&t){out.push(t.clamp(0.,1.));}return;}
    let d:Vec<_>=c.iter().enumerate().skip(1).map(|(i,x)|*x*i as f64).collect();
    let mut cuts=vec![0.,1.];roots(&d,&mut cuts);cuts.sort_by(f64::total_cmp);cuts.dedup_by(|a,b|(*a-*b).abs()<1e-12);
    for &t in &cuts {if eval(&c,t).abs()<1e-12 {out.push(t);}}
    for w in cuts.windows(2){let(mut l,mut r)=(w[0],w[1]);let mut fl=eval(&c,l);let fr=eval(&c,r);if fl==0.||fr==0.||fl.signum()==fr.signum(){continue;}
        for _ in 0..52 {let m=(l+r)*0.5;let fm=eval(&c,m);if fm==0.{l=m;r=m;break;}if fl.signum()==fm.signum(){l=m;fl=fm;}else{r=m;}}
        out.push((l+r)*0.5);
    }
}
fn cross(a:DVec2,b:DVec2)->f64{a.x*b.y-a.y*b.x}
fn point_segment_roots(p0:DVec2,p1:DVec2,a0:DVec2,a1:DVec2,b0:DVec2,b1:DVec2,r:f64,out:&mut Vec<f64>){
    let w=p0-a0;let dw=(p1-p0)-(a1-a0);let q=b0-a0;let dq=(b1-b0)-(a1-a0);
    for (x,dx) in [(w,dw),(w-q,dw-dq)]{roots(&[x.length_squared()-r*r,2.*x.dot(dx),dx.length_squared()],out);}
    let (c0,c1,c2)=(cross(w,q),cross(w,dq)+cross(dw,q),cross(dw,dq));let rr=r*r;
    roots(&[c0*c0-rr*q.length_squared(),2.*c0*c1-2.*rr*q.dot(dq),c1*c1+2.*c0*c2-rr*dq.length_squared(),2.*c1*c2,c2*c2],out);
}
fn bounds(s:Segment,e:Segment)->(Vec2,Vec2){let r=Vec2::splat(s.radius.max(e.radius)+SKIN as f32);(s.a.min(s.b).min(e.a).min(e.b)-r,s.a.max(s.b).max(e.a).max(e.b)+r)}
fn broad(a:Segment,b:Segment,c:Segment,d:Segment)->bool{let(lo,hi)=bounds(a,b);let(l,h)=bounds(c,d);lo.cmple(h).all()&&l.cmple(hi).all()}
/// A segment contact first occurs at one of four moving endpoint/segment distances
/// (unless already intersecting at the start). Test all candidate roots and verify
/// the true finite-segment distance, including zero-length and parallel segments.
pub fn sweep(a0:Segment,a1:Segment,b0:Segment,b1:Segment)->Option<Contact>{
    if ![a0,a1,b0,b1].iter().all(|s|s.finite())||!broad(a0,a1,b0,b1){return None;}
    let r=(a0.radius.max(a1.radius)+b0.radius.max(b1.radius)) as f64+SKIN;
    let (a,c,b,d)=(v(a0.a),v(a0.b),v(b0.a),v(b0.b));let (aa,cc,bb,dd)=(v(a1.a),v(a1.b),v(b1.a),v(b1.b));
    let at=|t:f64|{let(p,q)=closest(a.lerp(aa,t),c.lerp(cc,t),b.lerp(bb,t),d.lerp(dd,t));if p.distance_squared(q)<=(r+1e-6).powi(2){Some(Contact{t:t as f32,point:Vec2::new(q.x as f32,q.y as f32)})}else{None}};
    if let Some(h)=at(0.){return Some(h);}
    // Cheap exclusion for static noncontacts.
    if a==aa&&c==cc&&b==bb&&d==dd{return None;}
    let mut times=vec![1.];
    point_segment_roots(a,aa,b,bb,d,dd,r,&mut times);point_segment_roots(c,cc,b,bb,d,dd,r,&mut times);
    point_segment_roots(b,bb,a,aa,c,cc,r,&mut times);point_segment_roots(d,dd,a,aa,c,cc,r,&mut times);
    times.sort_by(f64::total_cmp);times.dedup_by(|a,b|(*a-*b).abs()<1e-10);
    times.into_iter().find_map(at)
}
fn inside(p:Vec2,t:[Vec2;3])->bool {
    let [a,b,c]=t.map(v);let p=v(p);let area=cross(b-a,c-a);if area.abs()<1e-10{return false;}
    let x=cross(b-a,p-a)/area;let y=cross(c-b,p-b)/area;let z=cross(a-c,p-c)/area;x>=-1e-10&&y>=-1e-10&&z>=-1e-10
}
/// Filled, rendered triangle against body capsule. If the capsule starts inside
/// a wide blade there may be no edge contact at all; explicit containment fixes it.
pub fn surface(old:[Vec2;3],new:[Vec2;3],b0:Segment,b1:Segment)->Option<Contact>{
    if !old.iter().chain(&new).all(|p|p.is_finite())||!b0.finite()||!b1.finite(){return None;}
    let lo=old.iter().chain(&new).copied().fold(Vec2::splat(f32::INFINITY),Vec2::min);let hi=old.iter().chain(&new).copied().fold(Vec2::splat(f32::NEG_INFINITY),Vec2::max);
    let(l,h)=bounds(b0,b1);if !lo.cmple(h).all()||!l.cmple(hi).all(){return None;}
    for p in [b0.a,b0.b]{if inside(p,old){return Some(Contact{t:0.,point:p});}}
    let mut hit:Option<Contact>=None;
    for(i,j)in[(0,1),(1,2),(2,0)] {let a=Segment{a:old[i],b:old[j],radius:0.};let e=Segment{a:new[i],b:new[j],radius:0.};if let Some(h)=sweep(a,e,b0,b1){if hit.is_none_or(|x|h.t<x.t){hit=Some(h);}}}
    if hit.is_none(){for p in [b1.a,b1.b]{if inside(p,new){return Some(Contact{t:1.,point:p});}}}
    hit
}
#[cfg(test)]mod tests{
 use super::*;
 fn s(a:[f32;2],b:[f32;2],radius:f32)->Segment{Segment{a:Vec2::from_array(a),b:Vec2::from_array(b),radius}}
 #[test]fn massive_blade_contains_target(){let t=[Vec2::new(-100.,-100.),Vec2::new(100.,-100.),Vec2::new(0.,100.)];let b=s([0.,0.],[0.,20.],3.);assert_eq!(surface(t,t,b,b).unwrap().t,0.);}
 #[test]fn fast_and_moving_target(){let a=s([-100.,-100.],[-100.,100.],0.);let e=s([100.,-100.],[100.,100.],0.);let b=s([10.,0.],[20.,0.],5.);let q=s([-10.,0.],[0.,0.],5.);let h=sweep(a,e,b,q).unwrap();assert!((h.t-105./220.).abs()<0.001);assert!((sweep(b,q,a,e).unwrap().t-h.t).abs()<1e-5);}
 #[test]fn no_ghost_or_parallel_hit(){let a=s([-100.,11.],[100.,11.],0.);let b=s([0.,0.],[0.,0.],10.);assert!(sweep(a,a,b,b).is_none());let e=s([-90.,11.],[110.,11.],0.);assert!(sweep(a,e,b,b).is_none());}
 #[test]fn degenerate_and_grazing(){let a=s([-100.,5.],[ -100.,5.],0.);let e=s([100.,5.],[100.,5.],0.);let b=s([0.,0.],[0.,0.],5.);assert!(sweep(a,e,b,b).is_some());}
 #[test]fn inactive_motion_not_swept(){let a=s([-100.,0.],[-100.,0.],0.);let b=s([100.,0.],[100.,0.],0.);let q=s([0.,0.],[0.,0.],5.);assert!(sweep(a,b,q,q).is_some());assert!(sweep(a.at(b,0.75),b,q,q).is_none());}
}
