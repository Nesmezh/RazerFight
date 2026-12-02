//! 3D position-based physical fall for the standard original SFML skeleton.
//! Exact source geometry/masses/clip depth and state thresholds; the Verlet solver,
//! substeps, impulse scaling and recovery blend are an independent reconstruction.
use bevy::prelude::*;
use serde::Deserialize;
use std::{collections::BTreeMap, sync::OnceLock};
use crate::assets::{Clip, ClipDb, Frame};

const N: usize = 67;
const SUBSTEPS: usize = 2; // 120 Hz outer step, 240 Hz internal solver (as in 0.8).
const SOURCE_SUBSTEPS: usize = SUBSTEPS * crate::transition::RATIO as usize;
const RATE: u32 = crate::transition::RATIO;
pub const WALL: f32 = 420.; // Existing port's arena bounds, not decoded per-location limits.
const AIR_DAMPING: f32 = 0.998;
const MAX_SUBSTEP_SPEED: f32 = 12.;
const MAX_AGE: u32 = 360 * RATE; // Failsafe for recovery; not an original threshold.

#[derive(Deserialize)]
struct Node { name: String, kind: String, mass: f32, fixed: bool, collisible: bool, children: Vec<usize>, weights: Vec<f32> }
#[derive(Deserialize)]
struct Edge { a: usize, b: usize, length: f32 }
#[derive(Deserialize)]
struct Muscle { a: usize, b: usize, length: f32, tension: f32, minimum: f32, maximum: f32 }
#[derive(Deserialize)]
struct Collider { a: usize, b: usize, radius: f32, margin1: f32, margin2: f32 }
#[derive(Deserialize)]
struct Params { fps: u32, friction: f32, gravity: f32, iterations: usize }
#[derive(Deserialize)]
struct Rules { ground_y: f32, ground_timeout: u32, lying_y: f32, lying_timeout: u32, lying_delta: f32, recovery_dx: f32, recovery_timeout: u32 }
#[derive(Deserialize)]
struct Depth { offset: usize, frames: usize }
#[derive(Deserialize)]
struct Recovery { name: String, first_tick: u32, invulnerable_until: u32, root_x: Vec<f32>, frames: Vec<Vec<[f32;2]>> }
#[derive(Deserialize)]
struct Data { nodes: Vec<Node>, edges: Vec<Edge>, muscles: Vec<Muscle>, colliders: Vec<Collider>, pivot: usize, neck: usize, com: usize, params: Params, rules: Rules, unstable: BTreeMap<String,Vec<[usize;2]>>, depth: BTreeMap<String,Depth>, recovery: BTreeMap<String,Recovery> }
fn data() -> &'static Data {
    static DATA: OnceLock<Data> = OnceLock::new();
    DATA.get_or_init(|| serde_json::from_str(include_str!("../assets/equipment/ragdoll.json")).expect("original ragdoll data"))
}
const DEPTH: &[u8] = include_bytes!("../assets/equipment/ragdoll_depth.bin");
type Weights = Vec<(usize,f32)>;
#[derive(Debug)]
struct Constraint { coeff: Weights, target: f32, min: f32, max: f32, stiffness: f32 }
struct Contact { coeff: Weights, radius: f32 }
struct Rig { inv: [f32;N], weights: Vec<Weights>, constraints: Vec<Constraint>, contacts: Vec<Contact> }
fn mix_weights(a: &Weights, aw: f32, b: &Weights, bw: f32) -> Weights {
    let mut m: BTreeMap<usize,f32> = BTreeMap::new();
    for (w,s) in [(a,aw),(b,bw)] { for &(i,v) in w { *m.entry(i).or_insert(0.) += v*s; } }
    m.into_iter().filter(|(_,v)| v.abs()>1e-7).collect()
}
fn rig() -> &'static Rig {
    static RIG: OnceLock<Rig> = OnceLock::new();
    RIG.get_or_init(|| {
        let d=data(); assert_eq!(d.nodes.len(),N);
        let mut inv=[0.;N]; let mut weights=vec![Vec::new();N];
        for (i,n) in d.nodes.iter().enumerate() {
            if n.kind=="Node" { weights[i]=vec![(i,1.)]; if !n.fixed && n.mass>0. { inv[i]=1./n.mass; } }
            else if n.kind=="MacroNode" { weights[i]=n.children.iter().copied().zip(n.weights.iter().copied()).collect(); }
            else if n.kind=="CenterOfMass" { let total:f32=n.children.iter().map(|&j|d.nodes[j].mass).sum(); weights[i]=n.children.iter().map(|&j|(j,d.nodes[j].mass/total)).collect(); }
        }
        let mut constraints=Vec::new();
        for e in &d.edges { // Signed orientation of eight links is not decoded; keep their original distances.
            constraints.push(Constraint{coeff:mix_weights(&weights[e.b],1.,&weights[e.a],-1.),target:e.length,min:e.length,max:e.length,stiffness:1.});
        }
        for m in &d.muscles { // Original standard rig: all 70 muscle tensions are zero; retain their bounds.
            constraints.push(Constraint{coeff:mix_weights(&weights[m.b],1.,&weights[m.a],-1.),target:m.length,min:m.minimum,max:m.maximum,stiffness:m.tension.clamp(0.,1.)});
        }
        let mut contacts=Vec::new();
        for (i,n) in d.nodes.iter().enumerate() { if n.collisible && inv[i]>0. { contacts.push(Contact{coeff:weights[i].clone(),radius:0.}); } }
        for c in &d.colliders {
            contacts.push(Contact{coeff:mix_weights(&weights[c.a],1.-c.margin1,&weights[c.b],c.margin1),radius:c.radius});
            contacts.push(Contact{coeff:mix_weights(&weights[c.b],1.-c.margin2,&weights[c.a],c.margin2),radius:c.radius});
        }
        Rig{inv,weights,constraints,contacts}
    })
}
fn eval(points: &[Vec3;N], w: &Weights) -> Vec3 { w.iter().fold(Vec3::ZERO, |p,&(i,c)| p+points[i]*c) }
fn denom(inv: &[f32;N], w: &Weights) -> f32 { w.iter().map(|&(i,c)|inv[i]*c*c).sum() }
fn project(points: &mut [Vec3;N], inv: &[f32;N], w: &Weights, delta: Vec3) {
    let den=denom(inv,w); if den<=1e-9 { return; }
    for &(i,c) in w { points[i]+=delta*(inv[i]*c/den); }
}
fn derived(points: &mut [Vec3;N]) {
    for (i,n) in data().nodes.iter().enumerate() { if n.kind!="Node" { points[i]=eval(points,&rig().weights[i]); } }
}
fn solve_constraint(points: &mut [Vec3;N], c: &Constraint, initial:f32, w:f32) {
    let delta=eval(points,&c.coeff); let len=delta.length();
    if len<1e-6 { return; }
    let lo=initial+(c.min-initial)*w;let hi=initial+(c.max-initial)*w;let target=initial+(c.target-initial)*w;
    let goal=if len<lo {lo} else if len>hi {hi} else if c.stiffness>0. {len+(target-len)*c.stiffness} else {return};
    if (goal-len).abs()<1e-5 {return;}
    project(points,&rig().inv,&c.coeff,delta*((goal-len)/len));
}
fn boundaries(points: &mut [Vec3;N], grounded: &mut [bool;N], walled: &mut [bool;N]) {
    let r=rig();
    for c in &r.contacts {
        let p=eval(points,&c.coeff); let dy=(c.radius-p.y).max(0.);
        let dx=p.x.clamp(-WALL+c.radius,WALL-c.radius)-p.x;
        if dy>0. || dx!=0. { project(points,&r.inv,&c.coeff,Vec3::new(dx,dy,0.)); }
        if p.y<=c.radius+0.05 {for &(i,w) in &c.coeff {if w>0. {grounded[i]=true;}}}
        if dx!=0. {for &(i,w) in &c.coeff {if w>0. {walled[i]=true;}}}
    }
}
// Original 13 body capsules, plus conservative reconstructed arm capsules for self-contact only.
#[derive(Clone,Copy)]struct Shape{a:usize,b:usize,m1:f32,m2:f32,r:f32}
fn shapes()->&'static [Shape]{static S:OnceLock<Vec<Shape>>=OnceLock::new();S.get_or_init(||{let mut s:Vec<_>=data().colliders.iter().map(|c|Shape{a:c.a,b:c.b,m1:c.margin1,m2:c.margin2,r:c.radius}).collect();for (a,b,r) in [(2,4,5.),(4,6,4.),(6,8,3.),(3,5,5.),(5,7,4.),(7,9,3.)]{s.push(Shape{a,b,m1:0.1,m2:0.1,r});}s})}
fn shape_at(s:Shape,p:&[Vec3;N])->crate::collision3::Capsule{crate::collision3::Capsule{a:p[s.a].lerp(p[s.b],s.m1),b:p[s.b].lerp(p[s.a],s.m2),radius:s.r}}
pub fn body_capsules(p:&[Vec3;N])->Vec<crate::collision3::Capsule>{shapes().iter().map(|&s|shape_at(s,p)).collect()}
pub fn capsule_weights(k:usize,t:f32)->[(usize,f32);2]{let s=shapes()[k];let u=s.m1+(1.-s.m1-s.m2)*t;[(s.a,1.-u),(s.b,u)]}
pub fn total_mass()->f32{rig().inv.iter().filter(|&&m|m>0.).map(|&m|1./m).sum()}
pub fn source_gravity()->f32{data().params.gravity*data().params.fps.pow(2) as f32}
#[derive(Clone,Copy,Debug)]struct SelfPair{a:usize,b:usize,radius:f32,maximum:f32}
fn adjacent(a:Shape,b:Shape)->bool{
 if [a.a,a.b].iter().any(|i|*i==b.a||*i==b.b){return true;}
 // Neck/shoulder and pelvis/hip neighbours intentionally overlap. Suppress only these joints.
 let torso=|i:usize|matches!(i,1|27|28|10|11|43);let shoulder=|i:usize|matches!(i,2|3);
 ([a.a,a.b].iter().any(|&i|torso(i))&&[b.a,b.b].iter().any(|&i|shoulder(i)))||([b.a,b.b].iter().any(|&i|torso(i))&&[a.a,a.b].iter().any(|&i|shoulder(i)))
}
fn self_pairs(p:&[Vec3;N])->Vec<SelfPair>{let s=shapes();let mut out=Vec::new();for i in 0..s.len(){for j in i+1..s.len(){if adjacent(s[i],s[j]){continue;}let a=shape_at(s[i],p);let b=shape_at(s[j],p);let (t,u)=crate::collision3::closest(a.a,a.b,b.a,b.b);let d=a.a.lerp(a.b,t).distance(b.a.lerp(b.b,u));let maximum=a.radius+b.radius-0.5;let radius=maximum.min(d.max(0.));out.push(SelfPair{a:i,b:j,radius,maximum});}}out}
fn self_contacts(p:&mut [Vec3;N],old:&[Vec3;N],pairs:&mut [SelfPair],release:f32){
 let shapes=shapes();let inv=&rig().inv;
 for pair in pairs{let sa=shapes[pair.a];let sb=shapes[pair.b];let a=shape_at(sa,p);let b=shape_at(sb,p);let oa=shape_at(sa,old);let ob=shape_at(sb,old);
  if !crate::collision3::Bounds::swept(&[oa.a,oa.b],&[a.a,a.b],pair.maximum).overlaps(crate::collision3::Bounds::swept(&[ob.a,ob.b],&[b.a,b.b],0.)){pair.radius=pair.maximum;continue;}
  let (t,u)=crate::collision3::closest(a.a,a.b,b.a,b.b);let delta=a.a.lerp(a.b,t)-b.a.lerp(b.b,u);let len=delta.length();
  let (ot,ou)=crate::collision3::closest(oa.a,oa.b,ob.a,ob.b);let prior=oa.a.lerp(oa.b,ot).distance(ob.a.lerp(ob.b,ou));pair.radius=pair.radius.max(prior.min(pair.maximum));
  let mut feature=[t,u];let mut normal=crate::collision3::normal(delta,oa.a.lerp(oa.b,t)-ob.a.lerp(ob.b,u),a.b-a.a);let mut depth=pair.radius-len;let mut swept=false;
  if pair.radius>0.002{if let Some(h)=crate::collision3::swept_segments([oa.a,oa.b],[a.a,a.b],[ob.a,ob.b],[b.a,b.b],pair.radius){let [x,y]=h.feature;let gap=(a.a.lerp(a.b,x)-b.a.lerp(b.b,y)).dot(h.normal);if pair.radius-gap>depth{depth=pair.radius-gap;feature=h.feature;normal=h.normal;swept=true;}}}
  if depth<=0.001{pair.radius=pair.radius.max(len.min(pair.maximum));continue;}
  let [t,u]=feature;let ta=sa.m1+(1.-sa.m1-sa.m2)*t;let tb=sb.m1+(1.-sb.m1-sb.m2)*u;
  // Expand macro nodes before projection: some original capsule endpoints are derived.
  let wa=mix_weights(&rig().weights[sa.a],1.-ta,&rig().weights[sa.b],ta);let wb=mix_weights(&rig().weights[sb.a],1.-tb,&rig().weights[sb.b],tb);let w=mix_weights(&wa,1.,&wb,-1.);
  project(p,inv,&w,normal*(if swept{depth.min(24.)}else{depth.min(2.)}*release*0.8));derived(p);
 }
}
/// Exact X/Y from the existing interpolated render pose and original Z track.
/// Z is centred at the source pivot; gameplay still projects onto X/Y.
pub fn world_points(f:&Frame,clip:&str,tick:u32,x:f32,facing:f32,elevation:f32)->[Vec3;N] { world_points_at(f,clip,tick as f32,x,facing,elevation) }
pub fn world_points_at(f:&Frame,clip:&str,tick:f32,x:f32,facing:f32,elevation:f32)->[Vec3;N] {
    let mut p=[Vec3::ZERO;N];
    let depth=data().depth.get(clip);
    let z=|i:usize| {let Some(tr)=depth else{return crate::magic_casts::depth(clip,tick,i).unwrap_or(0.);};let k=(tick*0.5).floor() as usize;let a=k.min(tr.frames-1);let b=(k+1).min(tr.frames-1);let read=|j:usize| {let off=tr.offset+(j*N+i)*4;f32::from_le_bytes(DEPTH[off..off+4].try_into().unwrap())};let v=read(a);v+(read(b)-v)*(tick*0.5-k as f32).clamp(0.,1.)};
    let z0=z(data().pivot);
    for (i,v) in p.iter_mut().enumerate(){let q=f.points[i];*v=Vec3::new(x+q[0]*facing,q[1]+elevation,z(i)-z0);}
    p
}
pub fn frame(points:&[Vec3;N],x:f32,facing:f32)->Frame {
    Frame{page:0,rect:[0.;4],offset:[0.;2],size:[0.;2],points:points.iter().map(|p|[(p.x-x)*facing,p.y]).collect()}
}
#[derive(Clone,Copy,Debug,PartialEq,Eq)]
pub enum Phase { Falling, GroundHit, Lying }
#[derive(Clone,Debug)]
pub struct Ragdoll {
    points:[Vec3;N], previous:[Vec3;N], pub age:u32, pub phase:Phase,
    lying_ticks:u32, quiet_ticks:u32, delta_com:Vec3, pub sleeping:bool, release_lengths:Vec<f32>, release_age:u32, self_pairs:Vec<SelfPair>,
}
impl Ragdoll {
    pub fn new(points:[Vec3;N], old:Option<&[Vec3;N]>) -> Self {
        // Preserve the exact visible release pose. Recompute derived nodes during the solve.
        // The last two 120Hz poses establish the release velocity.
        let mut previous=points;
        if let Some(old)=old { for i in 0..N { if rig().inv[i]>0. { previous[i]-=((points[i]-old[i])/SUBSTEPS as f32).clamp_length_max(MAX_SUBSTEP_SPEED); } } }
        let release_lengths=rig().constraints.iter().map(|c|eval(&points,&c.coeff).length()).collect();
        let self_pairs=self_pairs(&points);
        Self{points,previous,age:0,phase:Phase::Falling,lying_ticks:0,quiet_ticks:0,delta_com:Vec3::ZERO,sleeping:false,release_lengths,release_age:0,self_pairs}
    }
    pub fn world(&self)->[Vec3;N]{self.points}
    pub fn velocity(&self)->[Vec3;N]{let mut old=self.previous;derived(&mut old);std::array::from_fn(|i|if self.sleeping{Vec3::ZERO}else{(self.points[i]-old[i])*(crate::transition::HZ as f32*SUBSTEPS as f32)})}
    pub fn x(&self)->f32 { self.points[data().pivot].x.clamp(-WALL,WALL) }
    pub fn anchor(&self,neck:bool)->Vec3 {self.points[if neck{data().neck}else{data().pivot}]}
    pub fn local_pose(&self,x:f32,facing:f32)->Frame {frame(&self.points,x,facing)}
    pub fn back(&self)->bool { self.points[data().neck].y<self.points[data().pivot].y }
    pub fn neck_x(&self)->f32{self.points[data().neck].x}
    pub fn ready_for_recovery(&self)->bool { let r=&data().rules; (self.phase==Phase::Lying && self.lying_ticks>=12*RATE && (self.delta_com.x.abs()<=r.recovery_dx || self.age>=r.recovery_timeout*RATE)) || self.age>=MAX_AGE }
    pub fn settled(&self)->bool { self.phase==Phase::Lying && self.lying_ticks>=12*RATE && (self.sleeping || self.delta_com.length()<0.5) }
    /// Original attack vector, with reconstructed conversion from source units to substep velocity.
    /// Localised acceleration rotates the figure instead of translating a single rigid sprite.
    pub fn kick(&mut self,point:Vec2,impulse:Vec3,tip_dir:f32) {
        let d=data(); let com=self.points[d.com]; let scale=0.35/(d.params.fps as f32*SOURCE_SUBSTEPS as f32);
        self.sleeping=false; self.quiet_ticks=0; if self.phase==Phase::Lying {self.phase=Phase::Falling;self.lying_ticks=0;self.age=0;}
        for i in 0..N { if rig().inv[i]<=0. {continue;}
            let distance=(self.points[i].truncate()-point).length();
            let local=1./(1.+(distance/45.).powi(2));
            let mass=d.nodes[i].mass.max(0.1); let factor=(0.45+local*(2./mass.sqrt()).clamp(0.5,2.5)).min(2.5);
            let tip=tip_dir*((self.points[i].y-com.y)/100.).clamp(-1.5,1.5)*0.45;
            let v=(self.points[i]-self.previous[i]+impulse*(scale*factor)+Vec3::new(tip,0.,0.)).clamp_length_max(MAX_SUBSTEP_SPEED);
            self.previous[i]=self.points[i]-v;
        }
    }
    /// External impulses in source mass * world units / second, accumulated by the
    /// equipment solver. Apply to the independent nodes, including derived anchors.
    pub fn equipment_impulses(&mut self,imp:&[Vec3;N]){
        let mut dv=[Vec3::ZERO;N];for (i,&j) in imp.iter().enumerate(){if !j.is_finite(){continue;}for &(k,w) in &rig().weights[i]{dv[k]+=j*(w*rig().inv[k]);}}
        let peak=dv.iter().map(|v|v.length()).fold(0.0_f32,f32::max);if peak<0.05{return;}
        // Uniform limiter preserves the relative impulse distribution, not exact energy.
        let scale=(180./peak).min(1.)/(crate::transition::HZ as f32*SUBSTEPS as f32);
        if self.sleeping{if peak<2.{return;}self.sleeping=false;self.quiet_ticks=0;}
        for (i,v) in dv.iter().enumerate(){self.previous[i]-=*v*scale;}derived(&mut self.previous);
    }
    pub fn step(&mut self) {
        if self.sleeping {self.age=self.age.saturating_add(1);self.lying_ticks=self.lying_ticks.saturating_add(1);self.delta_com=Vec3::ZERO;return;}
        let d=data(); let r=rig(); let com0=self.points[d.com];let backup=self.points;
        let gravity=Vec3::new(0.,-d.params.gravity/(SOURCE_SUBSTEPS*SOURCE_SUBSTEPS) as f32,0.);
        let friction=(1.-d.params.friction.clamp(0.,1.)).powf(1./SOURCE_SUBSTEPS as f32);
        for sub in 0..SUBSTEPS {
            let sweep_start=self.points;
            let release=crate::transition::weight((self.release_age as f32+(sub+1) as f32/SUBSTEPS as f32)/6.);
            for i in 0..N {if r.inv[i]<=0. {continue;}let current=self.points[i];let v=(current-self.previous[i]).clamp_length_max(MAX_SUBSTEP_SPEED)*AIR_DAMPING;self.points[i]+=v+gravity;self.previous[i]=current;}
            let mut floor=[false;N];let mut walls=[false;N];
            // Two imported iterations per substep; two substeps are a port stabilisation choice.
            for pass in 0..d.params.iterations.max(1) {if pass%2==0 {for (i,c) in r.constraints.iter().enumerate() {solve_constraint(&mut self.points,c,self.release_lengths[i],release);}} else {for (i,c) in r.constraints.iter().enumerate().rev(){solve_constraint(&mut self.points,c,self.release_lengths[i],release);}}derived(&mut self.points);self_contacts(&mut self.points,&sweep_start,&mut self.self_pairs,release);boundaries(&mut self.points,&mut floor,&mut walls);}
            for i in 0..N { if r.inv[i]<=0. {continue;}
                let mut v=(self.points[i]-self.previous[i]).clamp_length_max(MAX_SUBSTEP_SPEED);
                if floor[i] {v.x*=friction;v.z*=friction;v.y=v.y.max(0.)*0.1;}
                if walls[i] {v.x=0.;}
                self.previous[i]=self.points[i]-v;
            }
            derived(&mut self.points);
        }
        self.release_age=(self.release_age+1).min(6);
        // Release builds cannot propagate a corrupt pose into mesh generation.
        if self.points.iter().any(|p|!p.is_finite()) { self.points=backup;derived(&mut self.points);self.previous=self.points; self.phase=Phase::Lying;self.sleeping=true;return; }
        self.age=self.age.saturating_add(1);self.delta_com=(self.points[d.com]-com0)*RATE as f32;let y=self.points[d.com].y;
        let rules=&d.rules;
        if self.phase==Phase::Falling && (y<=rules.ground_y || self.age>=rules.ground_timeout*RATE) {self.phase=Phase::GroundHit;}
        if self.phase==Phase::GroundHit && self.delta_com.y.abs()<=rules.lying_delta && (y<=rules.lying_y || self.age>=rules.lying_timeout*RATE) {self.phase=Phase::Lying;}
        if self.phase==Phase::Lying {self.lying_ticks+=1;let speed=(0..N).filter(|&i|r.inv[i]>0.).map(|i|(self.points[i]-self.previous[i]).length()*SOURCE_SUBSTEPS as f32).fold(0.0_f32,f32::max); if speed<0.35 {self.quiet_ticks+=1;} else {self.quiet_ticks=0;} if self.quiet_ticks>=20*RATE {self.sleeping=true;self.previous=self.points;}}
    }
    /// Approximate projected collision with the other, still animated fighter. The opponent is
    /// kinematic, and the same original capsule endpoints are used. No impulse injection.
    pub fn collide_kinematic(&mut self,other:&[crate::physics::Capsule]) {
        if self.sleeping{return;}
        let r=rig();
        for c in r.contacts.iter().filter(|c|c.radius>0.) {
            let p=eval(&self.points,&c.coeff).truncate();let mut best=Vec2::ZERO;let mut deepest=0.;
            for q in other {
                let ab=q.b-q.a;let t=if ab.length_squared()>1e-8{((p-q.a).dot(ab)/ab.length_squared()).clamp(0.,1.)}else{0.};let delta=p-(q.a+ab*t);let len=delta.length();let penetration=c.radius+q.radius-len;
                if penetration<=deepest||len<1e-5{continue;}
                deepest=penetration;best=delta*(penetration.min(2./RATE as f32)/len);
            }
            let fix=best.extend(0.);if deepest>0.{project(&mut self.points,&r.inv,&c.coeff,fix);project(&mut self.previous,&r.inv,&c.coeff,fix);}
        }
        let mut floor=[false;N];let mut walls=[false;N]; boundaries(&mut self.points,&mut floor,&mut walls);derived(&mut self.points);
    }
}

/// Reduce limb shrinkage during recovery, without changing either endpoint pose.
/// The envelope vanishes at both ends; target distances come from the actual poses.
pub fn stabilize_recovery(p:&mut [Vec3;N],from:&[Vec3;N],to:&[Vec3;N],u:f32){
    let w=crate::transition::weight(u);let envelope=4.*w*(1.-w);let raw=*p;
    if envelope<=1e-6{return;}
    let r=rig();
    let mut pairs=self_pairs(from);let target_pairs=self_pairs(to);for (a,b) in pairs.iter_mut().zip(target_pairs){a.radius=a.radius+(b.radius-a.radius)*w;a.maximum=a.radius;}
    for _ in 0..2 {
        for c in r.constraints.iter().take(data().edges.len()) {
            let delta=eval(p,&c.coeff);let len=delta.length();if len<1e-5{continue;}
            let a=eval(from,&c.coeff).length();let b=eval(to,&c.coeff).length();
            let goal=a+(b-a)*w;
            project(p,&r.inv,&c.coeff,delta*((goal-len)/len)*envelope*0.5);
        }
        self_contacts(p,from,&mut pairs,envelope);
        // Preserve endpoint contact offsets, including authored floor penetration.
        for c in &r.contacts {
            let q=eval(p,&c.coeff);let a=eval(from,&c.coeff);let b=eval(to,&c.coeff);
            let floor=(a.y-c.radius).min(0.)*(1.-w)+(b.y-c.radius).min(0.)*w+c.radius;
            let wall=WALL-c.radius;
            let lo=(-wall).min(a.x)*(1.-w)+(-wall).min(b.x)*w;
            let hi=wall.max(a.x)*(1.-w)+wall.max(b.x)*w;
            project(p,&r.inv,&c.coeff,Vec3::new(q.x.clamp(lo,hi)-q.x,(floor-q.y).max(0.),0.)*envelope);
        }
    }
    // Macro nodes must move with the corrected physical anchors, with endpoint continuity.
    let mut resolved=*p;derived(&mut resolved);
    for (i,n) in data().nodes.iter().enumerate(){if n.kind!="Node"{p[i]=p[i].lerp(resolved[i],envelope);}}
    // Bound the solver correction itself. A near-zero segment must not catapult a weapon node.
    for i in 0..N{p[i]=raw[i]+(p[i]-raw[i]).clamp_length_max(8.*envelope);}
}

pub fn unstable(name:&str,clip:&str,frame:usize)->bool {
    let d=data();let key=format!("{name}|{clip}");let alias=format!("{name}|{}",clip.strip_prefix("armed_").unwrap_or(clip));
    d.unstable.get(&key).or_else(||d.unstable.get(&alias)).is_some_and(|v|v.iter().any(|r|r[0]<=frame&&frame<=r[1]))
}
pub fn recovery(back:bool)->(&'static str,&'static str,u32) {let clip=if back{"standup_back"}else{"standup"};let r=&data().recovery[clip];(clip,&r.name,r.first_tick)}
pub fn recovery_protected(clip:&str,tick:u32)->bool {data().recovery.get(clip).is_some_and(|r|tick<r.invulnerable_until)}
pub fn recovery_track(clip:&str)->Option<&'static [f32]> {data().recovery.get(clip).map(|r|r.root_x.as_slice())}
pub fn add_clips(db:&mut ClipDb) { for (name,r) in &data().recovery {let frames=r.frames.iter().cloned().map(|points|Frame{page:0,rect:[0.;4],offset:[0.;2],size:[0.;2],points}).collect(); db.clips.insert(name.clone(),Clip{fps:30.,frames});}}

#[cfg(test)]
mod tests {
    use super::*;
    fn original_stance(x:f32,facing:f32)->[Vec3;N]{let db:ClipDb=serde_json::from_str(include_str!("../assets/fight/clips.json")).unwrap();world_points(&db.clips["stance_idle"].frames[0],"stance_idle",0,x,facing,0.)}
    #[test]fn self_contact_resolves_crossed_limbs(){let mut p=original_stance(0.,1.);let pairs=self_pairs(&p);assert!(!pairs.is_empty());assert!(pairs.iter().all(|q|!adjacent(shapes()[q.a],shapes()[q.b])));let mut pair=[SelfPair{a:9,b:10,radius:12.,maximum:12.}];let a=shapes()[9];let b=shapes()[10];p[b.a]=p[a.a]+Vec3::Z;p[b.b]=p[a.b]+Vec3::Z;let old=p;for _ in 0..12{self_contacts(&mut p,&old,&mut pair,1.);}let c=shape_at(a,&p);let d=shape_at(b,&p);let(t,u)=crate::collision3::closest(c.a,c.b,d.a,d.b);assert!(c.a.lerp(c.b,t).distance(d.a.lerp(d.b,u))>8.);}
    #[test]fn source_rig(){let d=data();assert_eq!(d.nodes.len(),67);assert_eq!(d.nodes[d.pivot].name,"NPivot");assert_eq!(d.edges.len(),123);assert_eq!(d.muscles.len(),70);assert_eq!(d.colliders.len(),13);assert_eq!(d.params.fps,60);assert_eq!(d.params.iterations,2);assert_eq!(rig().constraints.len(),193);assert_eq!(d.rules.ground_timeout,120);assert_eq!(d.rules.lying_timeout,240);assert_eq!(d.recovery.len(),2);}
    #[test]fn fall_at_both_walls_and_recover(){for (x,dir) in [(0.,1.),(350.,1.),(-350.,-1.)]{let p=original_stance(x,dir);let mut r=Ragdoll::new(p,None);r.kick(Vec2::new(x,170.),Vec3::new(dir*525.,150.,200.),dir);for _ in 0..720 {r.step();assert!(r.points.iter().all(|v|v.is_finite()));}assert!(r.ready_for_recovery());assert!(r.points[data().com].y<65.);for c in &rig().contacts{let p=eval(&r.points,&c.coeff);assert!(p.y>=c.radius-3.,"floor {p:?}");assert!(p.x.abs()<=WALL-c.radius+3.,"wall {p:?}");}for c in rig().constraints.iter().take(123){assert!((eval(&r.points,&c.coeff).length()-c.target).abs()<8.,"constraint {c:?}");}}}
    #[test]fn second_hit_wakes_physics(){let mut r=Ragdoll::new(original_stance(0.,1.),None);r.kick(Vec2::new(0.,170.),Vec3::new(525.,150.,200.),1.);for _ in 0..720{r.step();}let p=r.points;r.kick(Vec2::new(r.x(),20.),Vec3::new(-350.,250.,0.),0.);assert!(!r.sleeping);r.step();assert!(r.points.iter().zip(p).any(|(a,b)|(*a-b).length()>0.01));}
    #[test]fn recovery_uses_original_frames(){let (c,n,t)=recovery(false);assert_eq!((c,n,t),("standup","Standup",12));assert!(recovery_protected(c,t));assert!(!recovery_protected(c,50));assert_eq!(recovery(true),("standup_back","StandupBack",10));}
}

#[cfg(test)]mod equipment_reaction_tests{use super::*;
 #[test]fn chain_reaction_changes_local_body_velocity(){let mut p=[Vec3::ZERO;N];for (i,v) in p.iter_mut().enumerate(){*v=Vec3::new(i as f32,120.,0.);}let mut r=Ragdoll::new(p,None);let mut j=[Vec3::ZERO;N];j[6]=Vec3::X*10.;r.equipment_impulses(&j);let v=r.velocity();assert!(v[6].x>0.);assert!(v[12].length()<1e-5);}
}
