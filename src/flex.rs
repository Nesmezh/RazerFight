//! Attached cloth/chain nodes from decoded source models; swept capsule contacts,
//! deferred reciprocal equipment impulses, and shared source-surface self contact.
use bevy::prelude::*;
use serde::Deserialize;
use std::{collections::BTreeMap,sync::OnceLock};
use crate::{transition::{Pose,DT,N},collision3::{self},core::Actor,equipment};
const SUB:usize=2;
const ITER:usize=3;
type Weights=Vec<(usize,f32)>;
#[derive(Debug,Deserialize)]struct Particle{seed:Weights,mass:f32,attenuation:f32,collisible:bool}
#[derive(Debug,Deserialize)]struct Link{name:String,weights:Weights,length:f32,min:f32,max:f32,tension:f32,muscle:bool}
#[derive(Debug,Deserialize)]struct Model{particles:Vec<Particle>,links:Vec<Link>,vertices:BTreeMap<usize,Weights>}
fn models()->&'static BTreeMap<String,Model>{static DB:OnceLock<BTreeMap<String,Model>>=OnceLock::new();DB.get_or_init(||serde_json::from_str(include_str!("../assets/equipment/flex.json")).expect("source flex geometry"))}
fn eval(p:&[Vec3],w:&Weights)->Vec3{w.iter().fold(Vec3::ZERO,|a,&(i,c)|a+p[i]*c)}
fn denom(inv:&[f32],w:&Weights)->f32{w.iter().map(|&(i,c)|inv[i]*c*c).sum()}
#[derive(Clone,Debug)]struct Segment{a:usize,b:usize,limits:Vec<f32>}
#[derive(Clone,Debug)]pub struct State{key:&'static str,model:&'static Model,p:Vec<Vec3>,old:Vec<Vec3>,last:Vec<Vec3>,inv:Vec<f32>,initial:Vec<f32>,limits:Vec<Vec<f32>>,segments:Vec<Segment>,topology:crate::cloth_contact::Topology,age:u32}
impl State{
 fn new(key:&'static str,model:&'static Model,pose:&Pose)->Self{
  let mut p=pose.to_vec();let mut inv=vec![0.;N];for n in &model.particles{p.push(eval(pose,&n.seed));inv.push(1./n.mass.max(1e-6));}
  let initial=model.links.iter().map(|l|eval(&p,&l.weights).length()).collect();
  // Respect source intentional overlap at attachments; do not push a pinned seam out of the torso.
  let caps=crate::ragdoll::body_capsules(pose);let limits=model.particles.iter().enumerate().map(|(i,n)|caps.iter().map(|&c|{let radius=c.radius+if n.collisible{1.5}else{0.75};let d=p[N+i].distance(collision3::point_on(p[N+i],c));radius.min((d-0.25).max(0.))}).collect()).collect();
  // For original chain edges, collide the continuous link rather than only its endpoints.
  let weapon=equipment::is_weapon_model(key)||key=="mdl_weapon_cool_katana";
  let segments:Vec<Segment>=model.links.iter().filter_map(|l|{if l.muscle||(!weapon&&!l.name.to_ascii_lowercase().contains("chain"))||l.weights.len()!=2{return None;}let (a,wa)=l.weights[0];let (b,wb)=l.weights[1];if (wa.abs()-1.).abs()>1e-5||(wb.abs()-1.).abs()>1e-5||(wa+wb).abs()>1e-5{return None;}let limits=caps.iter().map(|&c|{let(t,u)=collision3::closest(p[a],p[b],c.a,c.b);(c.radius+0.75).min(p[a].lerp(p[b],t).distance(c.a.lerp(c.b,u)))}).collect();Some(Segment{a,b,limits})}).collect();
  let (base,faces)=equipment::flex_geometry(key).expect("flex geometry source");let mut topology=crate::cloth_contact::Topology::new(base,faces,&model.vertices);topology.add_chain_edges(&segments.iter().map(|s|[s.a,s.b]).collect::<Vec<_>>());
  Self{key,model,old:p.clone(),last:p.clone(),p,inv,initial,limits,segments,topology,age:0}
 }
 fn step(&mut self,pose:&Pose)->Pose{
  let mut reaction=[Vec3::ZERO;N];
  // Teleport/round reset: do not accumulate a large fictitious impulse.
  if self.p[18].distance(pose[18])>220.||!pose.iter().all(|v|v.is_finite()){if pose.iter().all(|v|v.is_finite()){*self=Self::new(self.key,self.model,pose);}return reaction;}
  self.last.clone_from(&self.p);let start:Pose=std::array::from_fn(|i|self.p[i]);let dt=DT/SUB as f32;let gravity=Vec3::new(0.,-crate::ragdoll::source_gravity()*dt*dt,0.);
  for sub in 0..SUB{
   let t=(sub+1) as f32/SUB as f32;let anchors=crate::transition::interpolate(&start,pose,t);self.p[..N].copy_from_slice(&anchors);
   let caps=crate::ragdoll::body_capsules(&anchors);let prev_anchors=crate::transition::interpolate(&start,pose,sub as f32/SUB as f32);let prev_caps=crate::ragdoll::body_capsules(&prev_anchors);self.old[..N].copy_from_slice(&prev_anchors);let mut sweep_start=self.p.clone();sweep_start[..N].copy_from_slice(&prev_anchors);let release=crate::transition::weight((self.age as f32+t)/12.);
   for (j,n) in self.model.particles.iter().enumerate(){let i=N+j;let cur=self.p[i];let damping=(1.-n.attenuation.clamp(0.,0.95)).powf(dt*60.);let v=(cur-self.old[i]).clamp_length_max(12.)*damping;self.p[i]+=v+gravity;self.old[i]=cur;}
   for pass in 0..ITER{
    for k in 0..self.model.links.len(){let k=if pass%2==0{k}else{self.model.links.len()-1-k};let l=&self.model.links[k];let delta=eval(&self.p,&l.weights);let len=delta.length();if len<1e-6{continue;}let init=self.initial[k];let lo=init+(l.min-init)*release;let hi=init+(l.max-init)*release;let target=init+(l.length-init)*release;
     let goal=if len<lo{lo}else if len>hi{hi}else if l.muscle{len+(target-len)*l.tension.clamp(0.,1.)}else{target};let den=denom(&self.inv,&l.weights);if den<1e-9{continue;}let mut lambda=delta*((goal-len)/(len*den));let max=l.weights.iter().filter(|&&(i,_)|i>=N).map(|&(i,c)|(lambda*(self.inv[i]*c)).length()).fold(0.0_f32,f32::max);lambda*= (12./max.max(1e-8)).min(1.);
     for &(i,c) in &l.weights{if i>=N{self.p[i]+=lambda*(self.inv[i]*c);}else{reaction[i]+=lambda*(c/dt);}}
    }
    for seg in &mut self.segments{for (k,&c) in caps.iter().enumerate(){
      let prev=prev_caps[k];let a=self.p[seg.a];let b=self.p[seg.b];let oa=sweep_start[seg.a];let ob=sweep_start[seg.b];let maximum=c.radius+0.75;
      if !collision3::Bounds::swept(&[oa,ob],&[a,b],maximum).overlaps(collision3::Bounds::swept(&[prev.a,prev.b],&[c.a,c.b],0.)){seg.limits[k]=maximum;continue;}
      let (t,u)=collision3::closest(a,b,c.a,c.b);let d=a.lerp(b,t)-c.a.lerp(c.b,u);let len=d.length();let (ot,ou)=collision3::closest(oa,ob,prev.a,prev.b);let prior=oa.lerp(ob,ot).distance(prev.a.lerp(prev.b,ou));seg.limits[k]=seg.limits[k].max(prior.min(maximum));let radius=seg.limits[k];
      let(mut t,mut u,mut n,mut depth)=(t,u,collision3::normal(d,oa.lerp(ob,t)-prev.a.lerp(prev.b,u),b-a),radius-len);let mut swept=false;
      if radius>0.002{if let Some(h)=collision3::swept_segments([oa,ob],[a,b],[prev.a,prev.b],[c.a,c.b],radius){let[x,y]=h.feature;let gap=(a.lerp(b,x)-c.a.lerp(c.b,y)).dot(h.normal);if radius-gap>depth{t=x;u=y;n=h.normal;depth=radius-gap;swept=true;}}}
      if depth<=0.001{seg.limits[k]=seg.limits[k].max(len.min(maximum));continue;}let ia=self.inv[seg.a];let ib=self.inv[seg.b];let den=ia*(1.-t)*(1.-t)+ib*t*t;if den<=1e-9{continue;}
      let limit=if swept{24.}else{3.};let mut lambda=n*(depth.min(limit)*release/den);let max=(lambda*(ia*(1.-t))).length().max((lambda*(ib*t)).length());lambda*=(limit/max.max(1e-8)).min(1.);
      self.p[seg.a]+=lambda*(ia*(1.-t));self.p[seg.b]+=lambda*(ib*t);for(i,w)in crate::ragdoll::capsule_weights(k,u){reaction[i]-=lambda*(w/dt);}if seg.a<N{reaction[seg.a]+=lambda*((1.-t)/dt);}if seg.b<N{reaction[seg.b]+=lambda*(t/dt);}
    }}
    for j in 0..self.model.particles.len(){let i=N+j;let mut p=self.p[i];let op=sweep_start[i];for (k,&c) in caps.iter().enumerate(){let prev=prev_caps[k];let maximum=c.radius+if self.model.particles[j].collisible{1.5}else{0.75};
     if !collision3::Bounds::swept(&[op],&[p],maximum).overlaps(collision3::Bounds::swept(&[prev.a,prev.b],&[c.a,c.b],0.)){self.limits[j][k]=maximum;continue;}
     let (_,u)=collision3::closest(p,p,c.a,c.b);let d=p-c.a.lerp(c.b,u);let len=d.length();let prior=op.distance(collision3::point_on(op,prev));self.limits[j][k]=self.limits[j][k].max(prior.min(maximum));let radius=self.limits[j][k];let(mut u,mut n,mut depth)=(u,collision3::normal(d,op-collision3::point_on(op,prev),c.b-c.a),radius-len);let mut swept=false;
     if radius>0.002{if let Some(h)=collision3::swept_segments([op,op],[p,p],[prev.a,prev.b],[c.a,c.b],radius){let y=h.feature[1];let gap=(p-c.a.lerp(c.b,y)).dot(h.normal);if radius-gap>depth{u=y;n=h.normal;depth=radius-gap;swept=true;}}}
     if depth>0.001{let fix=n*(depth.min(if swept{24.}else{4.})*release);p+=fix;let impulse=fix*(1./(self.inv[i]*dt));for (j,w) in crate::ragdoll::capsule_weights(k,u){reaction[j]-=impulse*w;}}else{self.limits[j][k]=self.limits[j][k].max(len.min(maximum));}
    }p.y=p.y.max(0.75);p.x=p.x.clamp(-crate::ragdoll::WALL+0.75,crate::ragdoll::WALL-0.75);self.p[i]=p;}
   }
   for i in N..self.p.len(){let p=self.p[i];let mut v=(p-self.old[i]).clamp_length_max(12.);if p.y<=0.76{v.x*=0.9;v.z*=0.9;v.y=v.y.max(0.);}if p.x.abs()>=crate::ragdoll::WALL-0.76{v.x=0.;}self.old[i]=p-v;}
  }
  self.age=self.age.saturating_add(1);if self.p.iter().any(|v|!v.is_finite()||v.abs().max_element()>10000.){*self=Self::new(self.key,self.model,pose);return [Vec3::ZERO;N];}reaction
 }
 /// Geometry index in original vertex table, world-space output.
 pub fn matches_key(&self,key:&str)->bool{self.key==key}
 pub fn vertex(&self,index:usize,alpha:f32)->Option<Vec3>{let w=self.model.vertices.get(&index)?;Some(eval(&self.last,w).lerp(eval(&self.p,w),alpha.clamp(0.,1.)))}
}
#[derive(Clone,Debug,Default)]pub struct EquipmentFlex{pub body:Option<State>,pub head:Option<State>,pub weapon:Option<State>}
fn update(slot:&mut Option<State>,key:Option<&'static str>,pose:&Pose)->Pose{let Some(key)=key else{*slot=None;return [Vec3::ZERO;N]};let Some(model)=models().get(key)else{*slot=None;return [Vec3::ZERO;N]};if slot.as_ref().is_none_or(|s|s.key!=key){*slot=Some(State::new(key,model,pose));}slot.as_mut().map(|s|s.step(pose)).unwrap_or([Vec3::ZERO;N])}
fn surface_part(s:&mut State)->crate::cloth_contact::Part<'_>{crate::cloth_contact::Part{topology:&s.topology,p:&mut s.p,previous:&mut s.old,sweep_start:&s.last,inv:&s.inv}}
pub fn advance(a:&mut Actor,pose:&Pose){
 let keys=equipment::model_keys(a);let f=&mut a.motion.flex;let mut reaction=[Vec3::ZERO;N];
 for (slot,key) in [(&mut f.body,keys[0]),(&mut f.head,keys[1]),(&mut f.weapon,keys[2])]{let j=update(slot,key,pose);for i in 0..N{reaction[i]+=j[i];}}
 let mut parts=Vec::new();for slot in [&mut f.body,&mut f.head,&mut f.weapon]{if let Some(s)=slot.as_mut(){parts.push(surface_part(s));}}
 crate::cloth_contact::solve(&mut parts);drop(parts);
 // Ragdoll receives local reaction impulses. Authored animation is kinematic, so
 // its reaction is a bounded root impulse on the next physics tick, not bone deformation.
 if let Some(r)=&mut a.motion.ragdoll{r.equipment_impulses(&reaction);}else{let j=reaction.iter().copied().sum::<Vec3>();if j.is_finite(){let dv=(j/crate::ragdoll::total_mass().max(1.)).clamp_length_max(35.);a.push=(a.push+dv.x).clamp(-800.,800.);if a.motion.elevation>0.||dv.y>0.{a.motion.vertical_speed=(a.motion.vertical_speed+dv.y).clamp(-800.,800.);}}}
}
impl EquipmentFlex{pub fn active(&self)->bool{self.body.is_some()||self.head.is_some()||self.weapon.is_some()}}
#[cfg(test)]mod tests{use super::*;
 #[test]fn original_cloth_and_chain_loaded(){assert!(models().len()>=180);assert!(models()["mdl_weapon_kusarigama"].particles.len()>=8);assert!(!models()["mdl_armor_super_cloak"].links.is_empty());let lib:crate::assets::ClipDb=serde_json::from_str(include_str!("../assets/fight/clips.json")).unwrap();let pose=crate::ragdoll::world_points(&lib.clips["stance_idle"].frames[0],"stance_idle",0,0.,1.,0.);let s=State::new("mdl_weapon_kusarigama",&models()["mdl_weapon_kusarigama"],&pose);assert!(!s.segments.is_empty());}
 #[test]fn moving_anchors_and_fall_are_finite(){let lib:crate::assets::ClipDb=serde_json::from_str(include_str!("../assets/fight/clips.json")).unwrap();let f=&lib.clips["stance_idle"].frames[0];let mut pose=crate::ragdoll::world_points(f,"stance_idle",0,0.,1.,0.);for key in ["mdl_weapon_kusarigama","mdl_armor_super_cloak","mdl_head_june"]{let mut s=State::new(key,&models()[key],&pose);for t in 0..240{for p in &mut pose{p.x+=(t as f32*0.1).sin()*0.5;}s.step(&pose);assert!(s.p.iter().all(|v|v.is_finite()));assert!(s.p[N..].iter().all(|p|p.y>=0.74));}assert!(s.age>=240);}}
}
