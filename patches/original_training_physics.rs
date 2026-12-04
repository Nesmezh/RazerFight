//! Source-bound numerical primitives for original dojo model nodes.
//! Same formulas as the existing original_physical_solver overlay.
//! Coordinates use Bevy's up-positive Y. This is not a complete bag solver.

use crate::original_training_models::{SourceElement, SourceModel};

pub type Point = [f32;3];

#[derive(Debug,Clone,Copy)]
pub struct PhysicalNode {
    pub name: &'static str,
    pub mass: f32,
    pub fixed: bool,
    pub cloth: bool,
    pub attenuation: Option<f32>,
    pub collisible: bool,
    pub initial: Point,
}

pub fn physical_node(element: &SourceElement) -> Option<PhysicalNode> {
    if element.attr("Type") != Some("Node") { return None; }
    let mass=element.number("Mass")? as f32;
    let [x,y,z]=element.position()?;
    let fixed=element.flag("Fixed")?;
    let cloth=element.flag("Cloth")?;
    let attenuation=element.number("Attenuation").map(|v|v as f32);
    if !mass.is_finite() || mass<=0. || (cloth && attenuation.is_none()) {return None;}
    Some(PhysicalNode {name:element.name,mass,fixed,cloth,attenuation,
        collisible:element.flag("Collisible")?,initial:[x as f32,y as f32,z as f32]})
}
fn find_node(model:&SourceModel,name:&str)->Option<PhysicalNode> {
    physical_node(model.nodes.iter().find(|e|e.name==name)?)
}
pub fn edge_nodes(model:&SourceModel,edge:&str)->Option<(PhysicalNode,PhysicalNode,f32)> {
    let edge=model.edges.iter().find(|e|e.name==edge)?;
    if !matches!(edge.attr("Type"),Some("Edge"|"Muscle")) {return None;}
    let [a,b]=edge.endpoints()?;
    let length=edge.number("Length")? as f32;
    if length<=0.||!length.is_finite(){return None;}
    Some((find_node(model,a)?,find_node(model,b)?,length))
}
fn finite(p:Point)->bool {p.iter().all(|v|v.is_finite())}
fn xy_distance(a:[f32;2],b:[f32;2])->f32 {
    let x=a[0]-b[0];let y=a[1]-b[1];(x*x+y*y).sqrt()
}
/// 0x311637c: contact distance/trimmed XY edge length, mass split.
/// Fixed endpoints receive no displacement. Inputs are in one coordinate space.
pub fn edge_impulse(a:&PhysicalNode,b:&PhysicalNode,current_a:Point,
    trimmed_a:[f32;2],trimmed_b:[f32;2],contact:[f32;2],impulse:Point)->Option<[Point;2]>{
    if a.fixed&&b.fixed {return Some([[0.;3];2]);}
    let length=xy_distance(trimmed_a,trimmed_b);
    let distance=xy_distance([current_a[0],current_a[1]],contact);
    if !length.is_finite()||!distance.is_finite()||length<=0.||!finite(impulse){return None;}
    let w=if length<distance{1.}else{distance/length};
    let first=if a.fixed{[0.;3]}else{impulse.map(|v|v*((1.-w)/a.mass))};
    let second=if b.fixed{[0.;3]}else{impulse.map(|v|v*(w/b.mass))};
    (finite(first)&&finite(second)).then_some([first,second])
}
/// 0x31161d4: halve existing inertia, without applying an invented impulse.
pub fn impact_previous(current:Point,previous:Point)->Point {
    std::array::from_fn(|i|(previous[i]+current[i])*0.5)
}
/// 0x3320e90: ordinary position integration. Attenuation is conditional
/// on Cloth, never a global damping factor. Fixed nodes are not integrated.
pub fn integrate(node:&PhysicalNode,current:Point,previous:Point,gravity:f32)->Option<(Point,Point)> {
    if !finite(current)||!finite(previous)||!gravity.is_finite(){return None;}
    if node.fixed{return Some((current,previous));}
    let attenuation=if node.cloth{Some(node.attenuation?)}else{None};
    let mut next=std::array::from_fn(|i|{
        let mut delta=current[i]-previous[i];
        if let Some(a)=attenuation{delta*=1.-a;}
        delta+current[i]
    });
    next[1]-=gravity;
    finite(next).then_some((next,current))
}
/// 0x354b0a0: use source gravity and the square of the native multiplier.
/// No gravity constant is guessed here.
pub fn gravity(base:f32,multiplier:i32)->Option<f32>{
    if multiplier<=0||!base.is_finite(){return None;}
    Some(base/multiplier.checked_mul(multiplier)? as f32)
}
/// 0x31b563c: mass-weighted centre and length ratio. Only the already
/// verified both-active path is exposed; fixed/derived constraint branches
/// are explicitly deferred rather than replaced with approximate rules.
pub fn constrain_dynamic_pair(a:&PhysicalNode,b:&PhysicalNode,
    p:Point,q:Point,length:f32)->Option<[Point;2]>{
    if a.fixed||b.fixed||!length.is_finite()||length<=0.{return None;}
    let v:[f32;3]=std::array::from_fn(|i|p[i]-q[i]);
    let d=(v[0]*v[0]+v[1]*v[1]+v[2]*v[2]).sqrt();
    let total=a.mass+b.mass;
    if d<=0.||total<=0.||!d.is_finite()||!total.is_finite(){return None;}
    let ratio=length/d;
    let coeff=(1.-ratio)/total;
    let c:[f32;3]=std::array::from_fn(|i|p[i]*(a.mass*coeff)+q[i]*(b.mass*coeff));
    let x=std::array::from_fn(|i|p[i]*ratio+c[i]);
    let y=std::array::from_fn(|i|q[i]*ratio+c[i]);
    (finite(x)&&finite(y)).then_some([x,y])
}
#[cfg(test)]
mod tests{
    use super::*;
    use crate::original_training_models::source_model;
    fn node(mass:f32,fixed:bool,cloth:bool,attenuation:Option<f32>)->PhysicalNode{
        PhysicalNode{name:"fixture",mass,fixed,cloth,attenuation,collisible:true,initial:[0.;3]}
    }
    #[test]fn source_pin_and_body_are_resolved(){
        let m=source_model("mdl_skeleton_punching_bag").unwrap();
        let pin=find_node(m,"Node12").unwrap();
        assert!(pin.fixed);
        assert_eq!(pin.mass,9.375);
        assert_eq!(pin.attenuation,Some(0.02));
        let (a,b,length)=edge_nodes(m,"Body").unwrap();
        assert_eq!((a.name,b.name,length),("NBottom","NNeck",185.));
        assert_eq!(integrate(&pin,pin.initial,pin.initial,1.),Some((pin.initial,pin.initial)));
    }
    #[test]fn source_anniversary_pin_preserves_missing_attenuation(){
        let m=source_model("mdl_punch_bag_anniversity_skelet").unwrap();
        let pin=find_node(m,"PunchbagSkelet-Node12").unwrap();
        assert!(pin.fixed);
        assert!(!pin.collisible);
        assert_eq!(pin.attenuation,None);
    }
    #[test]fn impulse_split_and_fixed_endpoint(){
        let a=node(2.,false,false,None);let b=node(4.,false,false,None);
        let x=edge_impulse(&a,&b,[0.;3],[0.;2],[10.,0.],[2.,0.],[100.,0.,0.]).unwrap();
        assert_eq!(x,[[40.,0.,0.],[5.,0.,0.]]);
        let a=PhysicalNode{fixed:true,..a};
        assert_eq!(edge_impulse(&a,&b,[0.;3],[0.;2],[10.,0.],[2.,0.],[100.,0.,0.]),Some([[0.;3],[5.,0.,0.]]));
    }
    #[test]fn cloth_only_attenuation_and_scaled_gravity(){
        let a=node(2.,false,false,Some(0.5));let b=PhysicalNode{cloth:true,..a};
        let c=[10.,20.,30.];let p=[8.,16.,24.];
        assert_eq!(integrate(&a,c,p,0.5),Some(([12.,23.5,36.],c)));
        assert_eq!(integrate(&b,c,p,0.5),Some(([11.,21.5,33.],c)));
        assert_eq!(gravity(0.4,2),Some(0.1));
        assert_eq!(impact_previous([8.;3],[4.;3]),[6.;3]);
    }
    #[test]fn mass_weighted_constraint_and_unresolved_fixed_branch(){
        let a=node(2.,false,false,None);let b=node(4.,false,false,None);
        assert_eq!(constrain_dynamic_pair(&a,&b,[0.;3],[12.,0.,0.],6.),Some([[4.,0.,0.],[10.,0.,0.]]));
        assert_eq!(constrain_dynamic_pair(&PhysicalNode{fixed:true,..a},&b,[0.;3],[12.,0.,0.],6.),None);
    }
}
