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
