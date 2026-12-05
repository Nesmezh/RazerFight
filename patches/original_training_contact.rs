//! Bridge from original ordered attacking edges to the training body solver.
//! Geometry and impulse must be resolved by the original runtime. No damage,
//! special-event, projectile or magic dispatch rules are inferred.
use crate::original_training_models::SourceModel;
use crate::original_training_physics::{self as phys,Point};
use crate::original_training_solver::{BodyState,NodeRuntime,ResolvedContact,SolveError};

#[derive(Clone,Copy,Debug,PartialEq)]
pub struct Segment{pub a:[f32;2],pub b:[f32;2],pub radius:f32}
#[derive(Clone,Copy,Debug,PartialEq)]
pub enum PairResult{Unsupported,Miss,Hit{first:[f32;2],second:[f32;2]}}
#[derive(Clone,Copy,Debug)]
pub struct TargetGeometry{pub link_index:usize,pub radius:f32,pub margins:[f32;2]}
#[derive(Clone,Copy,Debug,PartialEq)]
pub struct TargetHit{pub attack_index:usize,pub link_index:usize,pub trimmed:[[f32;2];2],pub contact:[f32;2]}
fn finite2(p:[f32;2])->bool{p.iter().all(|v|v.is_finite())}
fn valid(s:Segment)->bool{finite2(s.a)&&finite2(s.b)&&s.radius.is_finite()&&s.radius>=0.}
fn trimmed(a:Point,b:Point,m:[f32;2])->[[f32;2];2]{
    [std::array::from_fn(|i|a[i]+(b[i]-a[i])*m[0]),std::array::from_fn(|i|a[i]+(b[i]-a[i])*(1.-m[1]))]
}
/// Exact original target order, with resolved defaults passed by the caller.
/// Missing or inconsistent geometry is unsupported, never a native miss.
pub fn scan(model:&SourceModel,body:&BodyState,attacks:&[Segment],targets:&[TargetGeometry],
    mut contact:impl FnMut(Segment,Segment)->PairResult)->Result<Option<TargetHit>,SolveError>{
    if body.current.len()!=model.nodes.len()||attacks.is_empty()||attacks.iter().any(|a|!valid(*a)){return Err(SolveError::Contact);}
    let links=phys::source_links(model).ok_or(SolveError::Shape)?;
    let collidable:Vec<_>=links.iter().enumerate().filter(|(_,l)|l.collisible).collect();
    if collidable.is_empty()||targets.len()!=collidable.len(){return Err(SolveError::Contact);}
    let mut resolved=Vec::with_capacity(targets.len());
    for ((i,l),t) in collidable.into_iter().zip(targets){
        if i!=t.link_index||!t.margins.iter().all(|v|v.is_finite())||
            l.radius.is_some_and(|v|v!=t.radius)||
            l.margins.iter().zip(t.margins).any(|(source,runtime)|source.is_some_and(|v|v!=runtime)){
            return Err(SolveError::Contact);
        }
        let [a,b]=l.endpoints;
        let [p,q]=trimmed(body.current[a],body.current[b],t.margins);
        let s=Segment{a:p,b:q,radius:t.radius};
        if !valid(s){return Err(SolveError::Contact);}
        resolved.push((i,s));
    }
    for (attack_index,a) in attacks.iter().copied().enumerate(){
        for &(link_index,b) in &resolved{
            match contact(a,b){
                PairResult::Unsupported=>return Err(SolveError::Contact),
                PairResult::Miss=>{},
                PairResult::Hit{first,second}=>{
                    if !finite2(first)||!finite2(second){return Err(SolveError::Contact);}
                    return Ok(Some(TargetHit{attack_index,link_index,trimmed:[b.a,b.b],contact:second}));
                }
            }
        }
    }
    Ok(None)
}
/// Original hit producer supplies the impulse vector and endpoint skip flags.
/// Apply the verified node impulse only after a supported first contact.
pub fn apply(model:&SourceModel,body:&mut BodyState,nodes:&[NodeRuntime],hit:TargetHit,
    impulse:Point,skip:[bool;2],damping_nodes:&[usize])->Result<(),SolveError>{
    body.apply_edge_contact(model,nodes,ResolvedContact{
        link_index:hit.link_index,trimmed:hit.trimmed,contact:hit.contact,impulse,
        skip_endpoints:skip,damping_nodes,
    })
}
#[cfg(test)]
mod tests{
    use super::*;
    use crate::original_training_models::source_model;
    fn fixture()->(&'static SourceModel,BodyState,Vec<TargetGeometry>){
        let m=source_model("mdl_skeleton_punching_bag").unwrap();
        let body=BodyState::new(m).unwrap();
        let targets=phys::source_links(m).unwrap().iter().enumerate().filter(|(_,l)|l.collisible).map(|(i,l)|
            TargetGeometry{link_index:i,radius:l.radius.unwrap(),margins:l.margins.map(|x|x.unwrap())}).collect();
        (m,body,targets)
    }
    fn attack()->Segment{Segment{a:[0.,0.],b:[2.,2.],radius:1.}}
    #[test]fn ordered_first_hit_and_target_side_contact(){
        let (m,b,t)=fixture();
        let mut calls=0;
        let h=scan(m,&b,&[attack(),attack()],&t,|_,s|{calls+=1;
            if calls==3{PairResult::Hit{first:[99.,99.],second:s.a}}else{PairResult::Miss}
        }).unwrap().unwrap();
        assert_eq!(calls,3);assert_eq!(h.attack_index,1);assert_eq!(h.link_index,t[0].link_index);
        assert_eq!(h.contact,h.trimmed[0]);
    }
    #[test]fn supported_miss_and_unsupported_are_distinct(){
        let (m,b,t)=fixture();
        assert_eq!(scan(m,&b,&[attack()],&t,|_,_|PairResult::Miss),Ok(None));
        assert_eq!(scan(m,&b,&[attack()],&t,|_,_|PairResult::Unsupported),Err(SolveError::Contact));
    }
    #[test]fn reject_missing_reordered_or_modified_target_geometry(){
        let (m,b,mut t)=fixture();
        assert_eq!(scan(m,&b,&[attack()],&t[..1],|_,_|PairResult::Miss),Err(SolveError::Contact));
        t.swap(0,1);
        assert_eq!(scan(m,&b,&[attack()],&t,|_,_|PairResult::Miss),Err(SolveError::Contact));
        t.swap(0,1);t[0].radius+=1.;
        assert_eq!(scan(m,&b,&[attack()],&t,|_,_|PairResult::Miss),Err(SolveError::Contact));
    }
    #[test]fn target_margin_uses_original_order(){
        let [p,q]=trimmed([0.,0.,0.],[10.,20.,0.],[0.2,0.5]);
        assert_eq!((p,q),([2.,4.],[5.,10.]));
    }
}

/// Original LOBGICHDANH object-overload contact gate (0x306d724):
/// if +0x28 is true and +0x18 equals the incoming object, skip the scan.
/// On a successful scan only, replace +0x18 with that object. The gate
/// compares the last object, not a set of every previous target.
/// The producer owns the instance, flag and target identity; a bag does
/// not globally suppress distinct casts or projectiles.
#[derive(Clone,Debug,PartialEq,Eq)]
pub struct ContactObjectGate<T>{
 pub suppress_same:bool,
 pub last_object:Option<T>,
}
impl<T:Copy+Eq> ContactObjectGate<T>{
 pub fn new(suppress_same:bool)->Self{Self{suppress_same,last_object:None}}
 pub fn permits(&self,target:Option<T>)->bool{
  !self.suppress_same||self.last_object!=target
 }
 pub fn record_hit(&mut self,target:Option<T>){self.last_object=target;}
 /// Run exactly one source scan if eligible. Misses and unsupported
 /// events must not change the stored identity.
 pub fn scan<R,E>(&mut self,target:Option<T>,scan:impl FnOnce()->Result<Option<R>,E>)->Result<Option<R>,E>{
  if !self.permits(target){return Ok(None);}
  let hit=scan()?;
  if hit.is_some(){self.record_hit(target);}
  Ok(hit)
 }
}
#[cfg(test)]
mod object_gate_tests{
 use super::*;
 #[test]fn native_gate_skips_only_last_matching_object_when_enabled(){
  let mut gate=ContactObjectGate::new(true);
  assert!(!gate.permits(None));assert!(gate.permits(Some(1u32)));
  assert_eq!(gate.scan(Some(1),||Ok::<_,()>(Some(10))),Ok(Some(10)));
  assert_eq!(gate.scan(Some(1),||->Result<Option<i32>,()>{panic!("duplicate scan")}),Ok(None));
  assert_eq!(gate.scan(Some(2),||Ok::<_,()>(None::<i32>)),Ok(None));
  assert_eq!(gate.last_object,Some(1));
  assert_eq!(gate.scan(Some(2),||Err::<Option<i32>,_>("unsupported")),Err("unsupported"));
  assert_eq!(gate.last_object,Some(1));
  assert_eq!(gate.scan(Some(2),||Ok::<_,()>(Some(20))),Ok(Some(20)));
  assert!(gate.permits(Some(1)));
  gate.suppress_same=false;
  assert_eq!(gate.scan(Some(2),||Ok::<_,()>(Some(30))),Ok(Some(30)));
 }
}
/// Original special controllers must supply their resolved geometry and impulse.
/// No substitute circle/radius, generic damage, or synthetic magic force.
#[derive(Clone,Copy,Debug)]
pub struct ResolvedSpecial<'a>{
    pub attack_segments:&'a [Segment],
    pub impulse:Point,
    pub skip_endpoints:[bool;2],
    pub damping_nodes:&'a [usize],
}
/// For special events whose original dispatch is established to use ordered
/// XY edge contacts. The dispatcher must supply the actual target eligibility
/// and hit lifetime; this function does not consume projectiles or magic.
pub fn apply_special(
    model:&SourceModel,body:&mut BodyState,nodes:&[NodeRuntime],
    targets:&[TargetGeometry],event:ResolvedSpecial<'_>,
    kernel:impl FnMut(Segment,Segment)->PairResult,
)->Result<Option<TargetHit>,SolveError>{
    if !event.impulse.iter().all(|v|v.is_finite()){return Err(SolveError::Contact);}
    let Some(hit)=scan(model,body,event.attack_segments,targets,kernel)? else{return Ok(None);};
    apply(model,body,nodes,hit,event.impulse,event.skip_endpoints,event.damping_nodes)?;
    Ok(Some(hit))
}

/// Exact identity fields supplied by the existing source-authored magic
/// attack table. Compare raw impulse before any runtime modifiers.
pub fn magic_identity_matches(expected:(&str,&str,Point),actual:(&str,&str,Point))->bool{
    !expected.0.is_empty()&&!expected.1.is_empty()&&
    expected.2.iter().all(|v|v.is_finite())&&expected==actual
}
#[cfg(test)]
mod special_tests{
    use super::*;
    use crate::original_training_models::source_model;
    fn fixture()->(&'static SourceModel,BodyState,Vec<NodeRuntime>,Vec<TargetGeometry>){
        let m=source_model("mdl_skeleton_punching_bag").unwrap();
        let body=BodyState::new(m).unwrap();
        let nodes=m.nodes.iter().map(|n|NodeRuntime{
            type_zero:n.attr("Type")==Some("Node"),flag_a4:n.flag("Cloth")==Some(true),
            flag_a5:n.flag("Fixed")==Some(true),flag_a9:false,
            collisible:n.flag("Collisible")==Some(true),
            effective_mass:n.number("Mass").unwrap_or(0.) as f32,
            attenuation:n.number("Attenuation").map(|v|v as f32),
        }).collect();
        let targets=phys::source_links(m).unwrap().iter().enumerate().filter(|(_,l)|l.collisible).map(|(i,l)|
            TargetGeometry{link_index:i,radius:l.radius.unwrap(),margins:l.margins.map(|x|x.unwrap())}).collect();
        (m,body,nodes,targets)
    }
    #[test]fn verified_special_contact_reaches_body_and_miss_does_not(){
        let (m,mut b,n,t)=fixture();
        let segments=[Segment{a:[0.,0.],b:[0.,1.],radius:1.}];
        let event=ResolvedSpecial{attack_segments:&segments,impulse:[5.,0.,0.],skip_endpoints:[false,false],damping_nodes:&[]};
        let saved=b.clone();
        assert_eq!(apply_special(m,&mut b,&n,&t,event,|_,_|PairResult::Miss),Ok(None));
        assert_eq!(b,saved);
        let hit=apply_special(m,&mut b,&n,&t,event,|_,s|PairResult::Hit{first:s.a,second:s.a}).unwrap().unwrap();
        assert_eq!(hit.link_index,t[0].link_index);
        assert_ne!(b.current,saved.current);
    }
    #[test]fn invalid_special_contact_is_transactional(){
        let (m,mut b,n,t)=fixture();let saved=b.clone();
        let segments=[Segment{a:[0.,0.],b:[0.,1.],radius:1.}];
        let e=ResolvedSpecial{attack_segments:&segments,impulse:[f32::NAN,0.,0.],skip_endpoints:[false,false],damping_nodes:&[]};
        assert_eq!(apply_special(m,&mut b,&n,&t,e,|_,_|PairResult::Miss),Err(SolveError::Contact));assert_eq!(b,saved);
    }
    #[test]fn magic_identity_requires_child_attack_and_raw_vector(){
        let id=("source_child","source_attack",[1.,2.,3.]);
        assert!(magic_identity_matches(id,id));
        assert!(!magic_identity_matches(id,("other","source_attack",[1.,2.,3.])));
        assert!(!magic_identity_matches(id,("source_child","other",[1.,2.,3.])));
        assert!(!magic_identity_matches(id,("source_child","source_attack",[1.,2.,4.])));
    }
}
