//! Experimental Home binding of exact anniversary skeleton and figures.
//! Effective runtime masses, model flags, cloth initialization and original
//! selection controller remain unresolved. No claim of native parity.
use crate::original_training_models::{source_model,SourceModel};
use crate::original_training_physics::{self as phys,Point};
use crate::original_training_solver::{BodyState,NodeRuntime,SolverRuntime,SolveError};
use crate::original_training_contact::TargetGeometry;
pub const SKELETON:&str="mdl_punch_bag_anniversity_skelet";
pub const MODEL:&str="mdl_punch_bag_anniversity";
#[derive(Clone,Copy,Debug)]
pub struct Capsule{pub a:Point,pub b:Point,pub radius:[f32;2],pub margins:[f32;2]}
#[derive(Debug)]
pub struct BagGeometry{pub triangles:Vec<[Point;3]>,pub capsules:Vec<Capsule>}
#[derive(Debug)]
pub struct Bag{
 pub body:BodyState,pub nodes:Vec<NodeRuntime>,pub origin_x:f32,
 pub targets:Option<Vec<TargetGeometry>>,pub settings:SolverRuntime,pub last_error:Option<SolveError>,
}
fn finite(p:Point)->bool{p.iter().all(|v|v.is_finite())}
impl Bag{
 pub fn skeleton(&self)->&'static SourceModel{source_model(SKELETON).expect("exact anniversary skeleton")}
 pub fn new(origin_x:f32,bounds:[f32;2],gravity:f32,friction:f32,iterations:i32)->Option<Self>{
  if !origin_x.is_finite()||!bounds.iter().all(|v|v.is_finite())||bounds[0]>=bounds[1]||!gravity.is_finite()||!friction.is_finite()||iterations<=0{return None;}
  let m=source_model(SKELETON)?;let mut body=BodyState::new(m)?;
  for p in &mut body.current{p[0]+=origin_x;}body.previous.clone_from(&body.current);
  // Source fields are used directly for this experimental binding. Exact
  // native effective mass aggregation and model flag initialization remain open.
  let nodes=m.nodes.iter().map(|n|{
   let type_zero=n.attr("Type")==Some("Node");
   let fixed=if type_zero{n.flag("Fixed")?}else{true};
   let cloth=if type_zero{n.flag("Cloth")?}else{false};
   let attenuation=n.number("Attenuation").map(|v|v as f32);
   if cloth&&!fixed&&attenuation.is_none(){return None;}
   Some(NodeRuntime{type_zero,flag_a4:cloth,flag_a5:fixed,flag_a9:false,
    collisible:if type_zero{n.flag("Collisible")?}else{false},
    effective_mass:n.number("Mass")? as f32,attenuation})
  }).collect::<Option<Vec<_>>>()?;
  let links=phys::source_links(m)?;
  let targets=links.iter().enumerate().filter(|(_,l)|l.collisible).map(|(i,l)|
   Some(TargetGeometry{link_index:i,radius:l.radius?,margins:[l.margins[0]?,l.margins[1]?]})).collect();
  let settings=SolverRuntime{flag_28:true,model_flag_3c:false,iterations,
   gravity_base:gravity,gravity_multiplier:1,left:bounds[0],right:bounds[1],friction};
  Some(Self{body,nodes,origin_x,targets,settings,last_error:None})
 }
 pub fn step(&mut self)->Result<(),SolveError>{
  let m=self.skeleton();let mut next=self.body.clone();
  let count=phys::source_links(m).ok_or(SolveError::Shape)?.len();
  let result=next.step(m,&self.nodes,&vec![false;count],self.settings).and_then(|_|next.update_derived(m,&self.nodes));
  self.last_error=result.err();if result.is_ok(){self.body=next;}result
 }
 /// Source triangles and cross-model capsule links. The 12 cloth nodes
 /// retain their authored coordinates until their native initialization is recovered.
 pub fn geometry(&self)->Option<BagGeometry>{
  let sk=self.skeleton();let model=source_model(MODEL)?;
  let mut points=std::collections::BTreeMap::new();
  for (i,n) in sk.nodes.iter().enumerate(){
   let mut p=*self.body.current.get(i)?;p[0]-=self.origin_x;
   if !finite(p)||points.insert(n.name,p).is_some(){return None;}
  }
  for n in model.nodes{
   let p=match n.attr("Type")?{
    "MacroNode"=>phys::macro_position(n,|name|points.get(name).copied())?,
    "Node"=>n.position()?.map(|v|v as f32),
    _=>return None,
   };
   if !finite(p)||points.insert(n.name,p).is_some(){return None;}
  }
  let mut triangles=Vec::new();let mut capsules=Vec::new();
  for f in model.figures{match f.attr("Type")?{
   "Triangle"=>triangles.push([*points.get(f.attr("Node1")?)?,*points.get(f.attr("Node2")?)?,*points.get(f.attr("Node3")?)?]),
   "Capsule"=>{
    let e=sk.edges.iter().chain(model.edges).find(|e|Some(e.name)==f.attr("Edge"))?;
    let [a,b]=e.endpoints()?;
    capsules.push(Capsule{a:*points.get(a)?,b:*points.get(b)?,
     radius:[f.number("Radius1")? as f32,f.number("Radius2")? as f32],
     margins:[f.number("Margin1")? as f32,f.number("Margin2")? as f32]});
   },_=>return None,
  }}
  Some(BagGeometry{triangles,capsules})
 }
}
#[cfg(test)]
mod tests{
 use super::*;
 fn bag()->Bag{Bag::new(100.,[-900.,900.],0.4,0.2,2).unwrap()}
 #[test]fn exact_source_figures_and_cross_model_references(){
  let g=bag().geometry().unwrap();assert_eq!(g.triangles.len(),622);assert_eq!(g.capsules.len(),7);
  assert!(g.triangles.iter().flatten().all(|p|finite(*p)));
  assert!(g.capsules.iter().all(|c|finite(c.a)&&finite(c.b)&&c.radius==[2.,10.]));
 }
 #[test]fn fixed_skeleton_ticks_keep_original_pin(){
  let mut b=bag();let i=b.skeleton().nodes.iter().position(|n|n.name=="PunchbagSkelet-Node12").unwrap();
  let p=b.body.current[i];for _ in 0..60{b.step().unwrap();}
  assert_eq!(b.body.current[i],p);assert_eq!(b.body.counter_38,60);assert!(b.geometry().is_some());
 }
 #[test]fn skin_follows_skeleton(){
  let mut b=bag();let old=b.geometry().unwrap().triangles[0];
  let i=b.skeleton().nodes.iter().position(|n|n.name=="PunchbagSkelet-Node29").unwrap();
  b.body.current[i][0]+=10.;assert_ne!(b.geometry().unwrap().triangles[0],old);
 }
 #[test]fn no_guessed_contact_margins(){
  let b=bag();let links=phys::source_links(b.skeleton()).unwrap();
  assert_eq!(b.targets.is_some(),links.iter().filter(|l|l.collisible).all(|l|l.radius.is_some()&&l.margins.iter().all(Option::is_some)));
 }
}
