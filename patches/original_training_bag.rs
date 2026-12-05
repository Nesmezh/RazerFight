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
 pub cloth:ClothState,pub cloth_runtime:Option<ClothRuntime>,
 pub skeleton_masses:Vec<SourceMassState>,pub skin_masses:Vec<SourceMassState>,
 pub skin_bindings:Vec<SkinBinding>,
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
  let skeleton_masses=reset_mass_snapshot(m)?;
  let skin=source_model(MODEL)?;
  let skin_masses=reset_mass_snapshot(skin)?;
  let skin_bindings=resolve_skin_bindings(m,skin)?;
  let nodes=m.nodes.iter().zip(&skeleton_masses).map(|(n,mass)|{
   let type_zero=n.attr("Type")==Some("Node");
   let fixed=if type_zero{n.flag("Fixed")?}else{true};
   let cloth=if type_zero{n.flag("Cloth")?}else{false};
   let attenuation=Some(mass.effective_attenuation);
   Some(NodeRuntime{type_zero,flag_a4:cloth,flag_a5:fixed,flag_a9:false,
    collisible:if type_zero{n.flag("Collisible")?}else{false},
    effective_mass:mass.effective,attenuation})
  }).collect::<Option<Vec<_>>>()?;
  let links=phys::source_links(m)?;
  // Original edge XML parser 0x31fb7f8 passes float zero as the
  // default for Radius (0x31fba58), Margin1 (0x31fba94) and
  // Margin2 (0x31fbad4), before writing the resolved values to the edge.
  let targets=Some(links.iter().enumerate().filter(|(_,l)|l.collisible).map(|(i,l)|
   TargetGeometry{link_index:i,radius:l.radius.unwrap_or(0.),margins:l.margins.map(|v|v.unwrap_or(0.))}).collect());
  let settings=SolverRuntime{flag_28:true,model_flag_3c:false,iterations,
   gravity_base:gravity,gravity_multiplier:1,left:bounds[0],right:bounds[1],friction};
  Some(Self{body,nodes,origin_x,cloth:ClothState::source()?,cloth_runtime:None,skeleton_masses,skin_masses,skin_bindings,targets,settings,last_error:None})
 }
 /// Live first-pass cloth binding: original XML masses, native reset
 /// and resolved macro child list. This does not claim that later native
 /// gameplay modifiers or cloth collision passes have been recovered.
 pub fn new_live(origin_x:f32,bounds:[f32;2],gravity:f32,friction:f32,iterations:i32)->Option<Self>{
  let mut bag=Self::new(origin_x,bounds,gravity,friction,iterations)?;
  let skeleton:Vec<_>=bag.skeleton_masses.iter().map(|m|m.effective).collect();
  let skin:Vec<_>=bag.skin_masses.iter().map(|m|m.effective).collect();
  bag.bind_model_effective_masses(&skeleton,&skin).ok()?;
  Some(bag)
 }
 /// Accept effective masses from a resolved native initializer, never
 /// derive the runtime mass of a macro endpoint from a guessed coefficient.
 pub fn bind_cloth_masses(&mut self,masses:Vec<f32>,macro_mass:std::collections::BTreeMap<&'static str,f32>)->Result<(),SolveError>{
  let runtime=ClothRuntime::from_source(source_model(MODEL).ok_or(SolveError::Shape)?,&self.cloth,masses,macro_mass)?;
  self.cloth_runtime=Some(runtime);Ok(())
 }
 /// Model reset (0x32b6f88): reset all node fields in source order before
 /// executing the model-specific post-reset controller. Invalidate the
 /// previous cloth binding so that stale effective masses cannot survive.
 pub fn reset_mass_fields(&mut self){
  for (state,node) in self.skeleton_masses.iter_mut().zip(&mut self.nodes){
   state.reset();node.effective_mass=state.effective;
   node.attenuation=Some(state.effective_attenuation);
  }
  for state in &mut self.skin_masses{state.reset();}
  self.cloth_runtime=None;
 }
 /// Commit only a complete, validated post-reset result from the resolved
 /// model-level controller. No guessed MC mass aggregation is performed.
 pub fn bind_model_effective_masses(&mut self,skeleton:&[f32],skin:&[f32])->Result<(),SolveError>{
  if skeleton.len()!=self.skeleton_masses.len()||skin.len()!=self.skin_masses.len(){return Err(SolveError::Shape);}
  let model=source_model(MODEL).ok_or(SolveError::Shape)?;
  let mut sk=self.skeleton_masses.clone();let mut geometry=self.skin_masses.clone();
  for (state,&m) in sk.iter_mut().zip(skeleton){state.set_effective(m)?;}
  for (state,&m) in geometry.iter_mut().zip(skin){state.set_effective(m)?;}
  // Keep the ordinary source node solver's positive-mass requirement.
  if self.nodes.iter().zip(skeleton).any(|(n,m)|n.type_zero&&*m<=0.){return Err(SolveError::Runtime);}
  let mut cloth=Vec::new();let mut macros=std::collections::BTreeMap::new();
  for (n,state) in model.nodes.iter().zip(&geometry){
   if n.attr("Type")==Some("MacroNode"){macros.insert(n.name,state.effective);}
  }
  for name in &self.cloth.names{
   let i=model.nodes.iter().position(|n|n.name==*name).ok_or(SolveError::Shape)?;
   cloth.push(geometry[i].effective);
  }
  let runtime=ClothRuntime::from_source(model,&self.cloth,cloth,macros)?;
  // Atomic publish to the live solver after all validation succeeds.
  for (n,state) in self.nodes.iter_mut().zip(&sk){n.effective_mass=state.effective;}
  self.skeleton_masses=sk;self.skin_masses=geometry;self.cloth_runtime=Some(runtime);Ok(())
 }
 /// Apply a resolved contact to the actual live bag, not a dummy actor.
 /// The endpoint mask is resolved from the hit link AFTER collision,
 /// so a different hit edge cannot reuse a stale pair of fixed flags.
 /// Impulse, damping list and dispatch eligibility remain producer-owned.
 pub fn apply_resolved_contact(&mut self,hit:crate::original_training_contact::TargetHit,
  impulse:Point,damping_nodes:&[usize])->Result<(),SolveError>{
  let model=self.skeleton();
  let links=phys::source_links(model).ok_or(SolveError::Shape)?;
  let link=links.get(hit.link_index).filter(|l|l.collisible).ok_or(SolveError::Contact)?;
  let [i,j]=link.endpoints;
  let skip=[self.nodes.get(i).ok_or(SolveError::Contact)?.flag_a5,
   self.nodes.get(j).ok_or(SolveError::Contact)?.flag_a5];
  crate::original_training_contact::apply(model,&mut self.body,&self.nodes,hit,impulse,skip,damping_nodes)
 }
 /// Entry point for source-resolved special edges. No replacement circle,
 /// generic impulse, event lifetime or collision eligibility is fabricated.
 /// Use the same first-hit order and actual bag solver as regular contacts.
 pub fn contact_special(&mut self,segments:&[crate::original_training_contact::Segment],
  impulse:Point,damping_nodes:&[usize],
  kernel:impl FnMut(crate::original_training_contact::Segment,crate::original_training_contact::Segment)->crate::original_training_contact::PairResult,
 )->Result<Option<crate::original_training_contact::TargetHit>,SolveError>{
  if !finite(impulse){return Err(SolveError::Contact);}
  let model=self.skeleton();
  let targets=self.targets.as_ref().ok_or(SolveError::Contact)?;
  let Some(hit)=crate::original_training_contact::scan(model,&self.body,segments,targets,kernel)? else{return Ok(None);};
  self.apply_resolved_contact(hit,impulse,damping_nodes)?;
  Ok(Some(hit))
 }
 /// The native object-overload dispatcher caches the identity on a
 /// collision hit, before the physical response. The gate is owned by
 /// the caller's attack instance, never by the training bag.
 pub fn contact_special_for_object<T:Copy+Eq>(&mut self,
  gate:&mut crate::original_training_contact::ContactObjectGate<T>,target:Option<T>,
  segments:&[crate::original_training_contact::Segment],impulse:Point,damping_nodes:&[usize],
  kernel:impl FnMut(crate::original_training_contact::Segment,crate::original_training_contact::Segment)->crate::original_training_contact::PairResult,
 )->Result<Option<crate::original_training_contact::TargetHit>,SolveError>{
  if !gate.permits(target){return Ok(None);}
  if !finite(impulse){return Err(SolveError::Contact);}
  let model=self.skeleton();
  let targets=self.targets.as_ref().ok_or(SolveError::Contact)?;
  let Some(hit)=gate.scan(target,||crate::original_training_contact::scan(model,&self.body,segments,targets,kernel))?
   else{return Ok(None);};
  self.apply_resolved_contact(hit,impulse,damping_nodes)?;
  Ok(Some(hit))
 }
 pub fn step(&mut self)->Result<(),SolveError>{
  let m=self.skeleton();let mut next=self.body.clone();
  let count=phys::source_links(m).ok_or(SolveError::Shape)?.len();
  let result=next.step(m,&self.nodes,&vec![false;count],self.settings).and_then(|_|next.update_derived(m,&self.nodes));
  self.last_error=result.err();if result.is_err(){return result;}
  if let Some(runtime)=self.cloth_runtime.as_ref(){
   let sk=self.skeleton();let model=source_model(MODEL).ok_or(SolveError::Shape)?;
   let mut points=std::collections::BTreeMap::new();
   for (i,n) in sk.nodes.iter().enumerate(){let mut p=next.current[i];p[0]-=self.origin_x;points.insert(n.name,p);}
   for binding in &self.skin_bindings{
    let n=&model.nodes[binding.node_index];
    let p=binding.position(&next.current,self.origin_x).ok_or(SolveError::Shape)?;
    points.insert(n.name,p);
   }
   let gravity=phys::gravity(self.settings.gravity_base,self.settings.gravity_multiplier).ok_or(SolveError::Runtime)?;
   let r=self.cloth.step(model,&points,runtime,gravity,self.settings.iterations);
   self.last_error=r.err();r?;
  }
  self.body=next;Ok(())
 }
 /// Source triangles and cross-model capsule links. The 12 cloth nodes
 /// use their live positions when the source mass binding is active.
 pub fn geometry(&self)->Option<BagGeometry>{
  let sk=self.skeleton();let model=source_model(MODEL)?;
  let mut points=std::collections::BTreeMap::new();
  for (i,n) in sk.nodes.iter().enumerate(){
   let mut p=*self.body.current.get(i)?;p[0]-=self.origin_x;
   if !finite(p)||points.insert(n.name,p).is_some(){return None;}
  }
  for binding in &self.skin_bindings{
   let n=&model.nodes[binding.node_index];
   let p=binding.position(&self.body.current,self.origin_x)?;
   if points.insert(n.name,p).is_some(){return None;}
  }
  for (i,&name) in self.cloth.names.iter().enumerate(){
   let p=*self.cloth.current.get(i)?;
   if !finite(p)||points.insert(name,p).is_some(){return None;}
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
 #[test]fn resolved_special_contacts_use_live_anniversary_body_and_preserve_misses(){
  use crate::original_training_contact::{Segment,PairResult};
  let mut b=bag();
  let source=b.skeleton();
  let links=phys::source_links(source).unwrap();
  let targets=b.targets.as_ref().unwrap();
  let target=targets.iter().find(|t|{
   let [i,j]=links[t.link_index].endpoints;
   !b.nodes[i].flag_a5&&!b.nodes[j].flag_a5&&b.nodes[i].effective_mass>0.&&b.nodes[j].effective_mass>0.
  }).unwrap();
  let expected=target.link_index;
  let index=targets.iter().position(|t|t.link_index==expected).unwrap();
  let segments=[Segment{a:[0.,0.],b:[0.,1.],radius:1.}];
  let before=b.body.clone();
  assert_eq!(b.contact_special(&segments,[5.,0.,0.],&[],|_,_|PairResult::Miss),Ok(None));
  assert_eq!(b.body,before);
  let mut calls=0;
  let hit=b.contact_special(&segments,[5.,0.,0.],&[],|_,s|{
   let i=calls;calls+=1;
   if i==index{PairResult::Hit{first:s.a,second:s.a}}else{PairResult::Miss}
  }).unwrap().unwrap();
  assert_eq!(hit.link_index,expected);
  assert_ne!(b.body.current,before.current);
  let saved=b.body.clone();
  assert_eq!(b.contact_special(&segments,[f32::NAN,0.,0.],&[],|_,_|PairResult::Miss),Err(SolveError::Contact));
  assert_eq!(b.body,saved);
 }
 #[test]fn special_object_gate_is_per_attack_and_skips_duplicate_geometry_scan(){
  use crate::original_training_contact::{ContactObjectGate,Segment,PairResult};
  let mut b=bag();
  let segments=[Segment{a:[0.,0.],b:[0.,1.],radius:1.}];
  let mut gate=ContactObjectGate::new(true);
  gate.record_hit(Some(7u32));
  let saved=b.body.clone();
  assert_eq!(b.contact_special_for_object(&mut gate,Some(7),&segments,[5.,0.,0.],&[],
   |_,_|panic!("repeated target must not be scanned")),Ok(None));
  let mut other=ContactObjectGate::new(true);
  let mut calls=0;
  assert_eq!(b.contact_special_for_object(&mut other,Some(7),&segments,[5.,0.,0.],&[],
   |_,_|{calls+=1;PairResult::Miss}),Ok(None));
  assert_eq!(calls,4);
  assert_eq!(other.last_object,None);
  assert_eq!(b.body,saved);
 }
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
 #[test]fn native_edge_parser_defaults_resolve_all_four_contact_edges(){
  let b=bag();let links=phys::source_links(b.skeleton()).unwrap();
  let targets=b.targets.as_ref().unwrap();
  assert_eq!(targets.len(),4);
  for t in targets{
   let l=&links[t.link_index];
   assert!(l.collisible);
   assert_eq!(l.radius,Some(12.));
   assert_eq!(l.margins,[None,None]);
   assert_eq!(t.radius,12.);
   assert_eq!(t.margins,[0.,0.]);
  }
 }
}

/// Independent authored cloth nodes and links to the current skin macros.
/// Missing source attenuation is not interpreted as a zero default.
#[derive(Clone,Debug)]
pub struct ClothState{
 pub current:Vec<Point>,pub previous:Vec<Point>,pub names:Vec<&'static str>,
}
#[derive(Clone,Debug)]
pub struct ClothRuntime{
 pub attenuation:Vec<f32>,pub effective_mass:Vec<f32>,
 pub macro_mass:std::collections::BTreeMap<&'static str,f32>,
}
/// Constructor 0x3320c90 initializes the field at +0x84 to zero.
/// Parser 0x31fe29c passes 0.0 to GLFGNJLANLI for Attenuation.
/// Preserve the distinction between absent XML and an explicit value in
/// the source records. Only the runtime parameter uses the parser default.
pub fn source_attenuation(n:&crate::original_training_models::SourceElement)->Option<f32>{
 let value=match n.attr("Attenuation"){
  None=>0.0,Some(raw)=>raw.parse::<f32>().ok()?,
 };
 value.is_finite().then_some(value)
}
impl ClothRuntime{
 pub fn from_source(model:&SourceModel,cloth:&ClothState,effective_mass:Vec<f32>,
 macro_mass:std::collections::BTreeMap<&'static str,f32>)->Result<Self,SolveError>{
  if effective_mass.len()!=cloth.names.len()||effective_mass.iter().any(|m|!m.is_finite()||*m<=0.){return Err(SolveError::Runtime);}
  let attenuation=cloth.names.iter().map(|name|{
   let n=model.nodes.iter().find(|n|n.name==*name)?;
   source_attenuation(n)
  }).collect::<Option<Vec<_>>>().ok_or(SolveError::Runtime)?;
  for (i,e) in model.edges.iter().enumerate(){
   let ends=e.endpoints().ok_or(SolveError::Link(i))?;
   if !ends.iter().any(|name|cloth.names.contains(name)){continue;}
   for name in ends{
    if !cloth.names.contains(&name)&&!macro_mass.get(name).is_some_and(|m|m.is_finite()&&*m>=0.){
     return Err(SolveError::Link(i));
    }
   }
  }
  Ok(Self{attenuation,effective_mass,macro_mass})
 }
}
impl ClothState{
 pub fn source()->Option<Self>{
  let m=source_model(MODEL)?;
  let nodes:Vec<_>=m.nodes.iter().filter(|n|n.attr("Type")==Some("Node")).collect();
  let current=nodes.iter().map(|n|n.position().map(|p|p.map(|v|v as f32))).collect::<Option<Vec<_>>>()?;
  Some(Self{previous:current.clone(),current,names:nodes.iter().map(|n|n.name).collect()})
 }
 /// Bounded adapter: reuse the native integrator and constraint kernel.
 /// Native runtime effective masses and damping remain caller-owned.
 pub fn step(&mut self,model:&SourceModel,macros:&std::collections::BTreeMap<&'static str,Point>,
  runtime:&ClothRuntime,gravity:f32,iterations:i32)->Result<(),SolveError>{
  let count=self.names.len();
  if self.current.len()!=count||self.previous.len()!=count||runtime.attenuation.len()!=count||
    runtime.effective_mass.len()!=count||!gravity.is_finite()||iterations<=0||
    runtime.attenuation.iter().any(|a|!a.is_finite())||
    runtime.effective_mass.iter().any(|m|!m.is_finite()||*m<=0.){return Err(SolveError::Runtime);}
  let mut next=self.clone();
  for i in 0..count{
   let n=model.nodes.iter().find(|n|n.name==self.names[i]).ok_or(SolveError::Node(i))?;
   let mut node=phys::physical_node(n).ok_or(SolveError::Node(i))?;
   node.mass=runtime.effective_mass[i];node.attenuation=Some(runtime.attenuation[i]);
   let (p,q)=phys::integrate(&node,next.current[i],next.previous[i],gravity).ok_or(SolveError::Node(i))?;
   next.current[i]=p;next.previous[i]=q;
  }
  for _ in 0..iterations{
   for (i,e) in model.edges.iter().enumerate(){
    let [a,b]=e.endpoints().ok_or(SolveError::Link(i))?;
    let locate=|name:&str|next.names.iter().position(|v|*v==name);
    let ai=locate(a);let bi=locate(b);
    if ai.is_none()&&bi.is_none(){continue;}
    let endpoint=|name:&str,j:Option<usize>|->Option<(Point,f32)>{
     if let Some(j)=j{Some((next.current[j],runtime.effective_mass[j]))}
     else{Some((*macros.get(name)?,*runtime.macro_mass.get(name)?))}
    };
    let (p,ma)=endpoint(a,ai).ok_or(SolveError::Link(i))?;
    let (q,mb)=endpoint(b,bi).ok_or(SolveError::Link(i))?;
    let length=e.number("Length").ok_or(SolveError::Link(i))? as f32;
    let [p,q]=phys::constrain_masked(p,q,[ma,mb],[ai.is_some(),bi.is_some()],length).ok_or(SolveError::Link(i))?;
    if let Some(j)=ai{next.current[j]=p;}if let Some(j)=bi{next.current[j]=q;}
   }
  }
  *self=next;Ok(())
 }
}
#[cfg(test)]
mod cloth_tests{
 use super::*;
 #[test]fn exact_source_cloth_topology_and_missing_damping(){
  let c=ClothState::source().unwrap();let m=source_model(MODEL).unwrap();
  assert_eq!(c.names.len(),12);assert_eq!(m.edges.len(),28);
  assert!(m.nodes.iter().filter(|n|n.attr("Type")==Some("Node")).all(|n|n.flag("Cloth")==Some(true)&&n.attr("Attenuation").is_none()));
 }
 #[test]fn cloth_requires_resolved_runtime_values(){
  let mut c=ClothState::source().unwrap();let before=c.current.clone();
  let runtime=ClothRuntime{attenuation:vec![],effective_mass:vec![],macro_mass:Default::default()};
  assert_eq!(c.step(source_model(MODEL).unwrap(),&Default::default(),&runtime,0.4,2),Err(SolveError::Runtime));
  assert_eq!(c.current,before);
 }
 #[test]fn cloth_projects_against_source_macro_points(){
  let m=source_model(MODEL).unwrap();let mut c=ClothState::source().unwrap();
  let before=c.current.clone();
  let macros:std::collections::BTreeMap<_,_>=m.nodes.iter().filter(|n|n.attr("Type")==Some("MacroNode"))
    .map(|n|(n.name,n.position().unwrap().map(|v|v as f32))).collect();
  // Synthetic test inputs, explicitly not recovered runtime defaults.
  let runtime=ClothRuntime{attenuation:vec![0.1;12],effective_mass:vec![0.001;12],
    macro_mass:macros.keys().map(|&name|(name,1.)).collect()};
  c.step(m,&macros,&runtime,0.4,2).unwrap();
  assert_ne!(before,c.current);assert_eq!(before,c.previous);assert!(c.current.iter().all(|p|finite(*p)));
 }
}

#[cfg(test)]
mod native_initialization_tests{
 use super::*;
 #[test]fn constructor_default_is_distinct_from_absent_xml(){
  let m=source_model(MODEL).unwrap();
  for n in m.nodes.iter().filter(|n|n.attr("Type")==Some("Node")){
   assert_eq!(n.attr("Attenuation"),None);
   assert_eq!(source_attenuation(n),Some(0.));
  }
  let m=source_model(SKELETON).unwrap();
  let n=m.nodes.iter().find(|n|n.attr("Attenuation")==Some("0.08"));
  if let Some(n)=n{assert_eq!(source_attenuation(n),Some(0.08));}
 }
 #[test]fn missing_native_masses_cannot_activate_cloth(){
  let mut b=Bag::new(100.,[-900.,900.],0.4,0.2,2).unwrap();
  assert!(b.bind_cloth_masses(vec![],Default::default()).is_err());
  assert!(b.cloth_runtime.is_none());
 }
 #[test]fn complete_explicit_mass_binding_uses_source_default(){
  let mut b=Bag::new(100.,[-900.,900.],0.4,0.2,2).unwrap();
  let m=source_model(MODEL).unwrap();
  // Only test inputs, not production effective masses.
  let macros=m.nodes.iter().filter(|n|n.attr("Type")==Some("MacroNode")).map(|n|(n.name,1.)).collect();
  b.bind_cloth_masses(vec![0.001;12],macros).unwrap();
  assert_eq!(b.cloth_runtime.as_ref().unwrap().attenuation,vec![0.;12]);
  b.step().unwrap();assert_eq!(b.body.counter_38,1);
 }
}

/// Original XML Mass -> effective +0x6c -> configured +0x58 (0x31fe3e8..428).
/// Reset 0x3321194 copies configured mass and attenuation back to live fields.
/// A subsequent native writer may change effective mass independently.
#[derive(Clone,Copy,Debug,PartialEq)]
pub struct SourceMassState{
 pub configured:f32,pub effective:f32,
 pub configured_attenuation:f32,pub effective_attenuation:f32,
}
impl SourceMassState{
 pub fn from_element(n:&crate::original_training_models::SourceElement)->Option<Self>{
  let m=match n.attr("Mass"){Some(v)=>v.parse::<f32>().ok()?,None=>0.};
  let a=source_attenuation(n)?;
  if !m.is_finite()||m<0.{return None;}
  Some(Self{configured:m,effective:m,configured_attenuation:a,effective_attenuation:a})
 }
 pub fn reset(&mut self){
  self.effective=self.configured;
  self.effective_attenuation=self.configured_attenuation;
 }
 pub fn set_effective(&mut self,m:f32)->Result<(),SolveError>{
  if !m.is_finite()||m<0.{return Err(SolveError::Runtime);}
  self.effective=m;Ok(())
 }
}
/// Source snapshot immediately after node initialization/reset, not proof
/// that the subsequent model-level mass redistribution has completed.
pub fn reset_mass_snapshot(model:&SourceModel)->Option<Vec<SourceMassState>>{
 model.nodes.iter().map(SourceMassState::from_element).collect()
}
#[cfg(test)]
mod mass_reset_tests{
 use super::*;
 #[test]fn physical_cloth_mass_and_attenuation_are_source_initialized(){
  let m=source_model(MODEL).unwrap();
  let states=reset_mass_snapshot(m).unwrap();
  assert_eq!(states.len(),381);
  let mut count=0;
  for (n,s) in m.nodes.iter().zip(states){
   if n.attr("Type")==Some("Node"){
    assert_eq!(s.configured,n.number("Mass").unwrap() as f32);
    assert_eq!(s.configured,s.effective);
    assert_eq!(s.effective_attenuation,0.);
    count+=1;
   }
  }
  assert_eq!(count,12);
 }
 #[test]fn reset_restores_configured_not_previous_effective_values(){
  let m=source_model(MODEL).unwrap();
  let n=m.nodes.iter().find(|n|n.attr("Type")==Some("Node")).unwrap();
  let mut s=SourceMassState::from_element(n).unwrap();let original=s;
  s.set_effective(2.).unwrap();s.effective_attenuation=0.5;
  assert_eq!(s.configured,original.configured);
  s.reset();assert_eq!(s,original);
  assert_eq!(s.set_effective(f32::NAN),Err(SolveError::Runtime));assert_eq!(s,original);
 }
}

/// Signed MC and ordered child identities from the actual source record.
/// The recovered position kernel uses LCC, not these mass coefficients.
/// Keep negative MC values and repeated child references intact.
pub fn source_mass_children(n:&crate::original_training_models::SourceElement)->Option<Vec<(&str,f32)>>{
 if n.attr("Type")!=Some("MacroNode"){return None;}
 let mut children=Vec::new();
 for i in 1..=4{
  let child=n.attr(&format!("ChildNode{i}"))?;
  let mc=n.number(&format!("MC{i}"))? as f32;
  if !mc.is_finite(){return None;}
  children.push((child,mc));
 }
 Some(children)
}
#[cfg(test)]
mod model_mass_binding_tests{
 use super::*;
 fn bag()->Bag{Bag::new(100.,[-900.,900.],0.4,0.2,2).unwrap()}
 #[test]fn source_signed_mass_coefficients_are_not_normalized(){
  let model=source_model(MODEL).unwrap();
  let n=model.nodes.iter().find(|n|n.name=="MacroPunchBagCloth-Node533").unwrap();
  let children=source_mass_children(n).unwrap();
  assert_eq!(children.len(),4);assert_eq!(children[0].0,"PunchbagSkelet-Node29");
  assert!(children[1].1<0.);assert_eq!(children[1].1,n.number("MC2").unwrap() as f32);
 }
 #[test]fn complete_mass_publish_and_reset_are_transactional(){
  let mut b=bag();
  let sk:Vec<_>=b.skeleton_masses.iter().map(|m|m.effective).collect();
  let skin:Vec<_>=b.skin_masses.iter().map(|m|m.effective).collect();
  let before=b.skin_masses.clone();
  let mut invalid=skin.clone();invalid[0]=f32::NAN;
  assert!(b.bind_model_effective_masses(&sk,&invalid).is_err());
  assert_eq!(b.skin_masses,before);assert!(b.cloth_runtime.is_none());
  // Fixture only: supply the source reset snapshot explicitly. This is
  // not a claim that the original model-level redistribution is identity.
  b.bind_model_effective_masses(&sk,&skin).unwrap();
  assert_eq!(b.cloth_runtime.as_ref().unwrap().attenuation,vec![0.;12]);
  b.step().unwrap();
  b.reset_mass_fields();assert!(b.cloth_runtime.is_none());
  assert_eq!(b.skin_masses,before);
 }
}

/// Ordered source macro child binding. The post-reset method 0x32b70e8
/// resolves names and 0x3326128 appends a (node, coefficient) record.
/// 0x3326234 uses that list to accumulate coordinates. LCC is the
/// authored position coefficient; MC is retained independently.
#[derive(Clone,Debug)]
pub struct SkinBinding{
 pub node_index:usize,
 pub children:Vec<(usize,f32)>,
}
pub fn resolve_skin_bindings(skeleton:&SourceModel,skin:&SourceModel)->Option<Vec<SkinBinding>>{
 let mut bindings=Vec::new();
 for (node_index,n) in skin.nodes.iter().enumerate(){
  if n.attr("Type")!=Some("MacroNode"){continue;}
  let count=n.attr("NodesCount")?.parse::<usize>().ok()?;
  if count==0||count>n.attributes.len(){return None;}
  let mut children=Vec::with_capacity(count);
  for i in 1..=count{
   let name=n.attr(&format!("ChildNode{i}"))?;
   let child=skeleton.nodes.iter().position(|v|v.name==name)?;
   let coefficient=n.number(&format!("LCC{i}"))? as f32;
   if !coefficient.is_finite(){return None;}
   children.push((child,coefficient));
  }
  bindings.push(SkinBinding{node_index,children});
 }
 Some(bindings)
}
impl SkinBinding{
 pub fn position(&self,skeleton:&[Point],origin_x:f32)->Option<Point>{
  let mut result=[0.;3];
  for &(index,weight) in &self.children{
   let mut point=*skeleton.get(index)?;point[0]-=origin_x;
   if !finite(point){return None;}
   for axis in 0..3{result[axis]+=point[axis]*weight;}
  }
  finite(result).then_some(result)
 }
}
#[cfg(test)]
mod live_cloth_tests{
 use super::*;
 #[test]fn all_skin_macro_bindings_match_source_position_kernel(){
  let b=Bag::new(100.,[-900.,900.],0.4,0.2,2).unwrap();
  let sk=b.skeleton();let m=source_model(MODEL).unwrap();
  assert_eq!(b.skin_bindings.len(),369);
  for link in &b.skin_bindings{
   let n=&m.nodes[link.node_index];
   let p=phys::macro_position(n,|name|{
    let i=sk.nodes.iter().position(|v|v.name==name)?;
    let mut p=b.body.current[i];p[0]-=b.origin_x;Some(p)
   }).unwrap();
   assert_eq!(link.position(&b.body.current,b.origin_x),Some(p));
  }
 }
 #[test]fn source_initialization_activates_cloth_without_synthetic_mass(){
  let b=Bag::new_live(100.,[-900.,900.],0.4,0.2,2).unwrap();
  let m=source_model(MODEL).unwrap();
  let runtime=b.cloth_runtime.as_ref().unwrap();
  assert_eq!(runtime.attenuation,vec![0.;12]);
  for (i,name) in b.cloth.names.iter().enumerate(){
   let n=m.nodes.iter().find(|n|n.name==*name).unwrap();
   assert_eq!(runtime.effective_mass[i],n.number("Mass").unwrap() as f32);
  }
  for n in m.nodes.iter().filter(|n|n.attr("Type")==Some("MacroNode")){
   assert_eq!(runtime.macro_mass[n.name],n.number("Mass").unwrap_or(0.) as f32);
  }
 }
 #[test]fn active_cloth_updates_and_keeps_fixed_pin_over_sixty_ticks(){
  let mut b=Bag::new_live(100.,[-900.,900.],0.4,0.2,2).unwrap();
  let i=b.skeleton().nodes.iter().position(|n|n.name=="PunchbagSkelet-Node12").unwrap();
  let pin=b.body.current[i];let cloth=b.cloth.current.clone();
  for _ in 0..60{b.step().unwrap();}
  assert_eq!(b.body.counter_38,60);assert_eq!(b.body.current[i],pin);
  assert_ne!(b.cloth.current,cloth);
  assert!(b.cloth.current.iter().all(|p|finite(*p)));
  let g=b.geometry().unwrap();assert_eq!(g.triangles.len(),622);assert_eq!(g.capsules.len(),7);
  assert!(g.triangles.iter().flatten().all(|p|finite(*p)));
 }
}
