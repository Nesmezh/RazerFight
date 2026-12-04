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
    if !mass.is_finite() || mass<=0. {return None;}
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
/// 0x31b563c: common centre includes both effective masses. Each endpoint
/// is written only if its native +0xa8 active mask is set. The caller must
/// provide resolved runtime masses and masks, not infer them from XML.
pub fn constrain_dynamic_pair(a:&PhysicalNode,b:&PhysicalNode,
    p:Point,q:Point,length:f32)->Option<[Point;2]>{
    if a.fixed||b.fixed{return None;}
    constrain_masked(p,q,[a.mass,b.mass],[true,true],length)
}
pub fn constrain_masked(p:Point,q:Point,mass:[f32;2],active:[bool;2],length:f32)->Option<[Point;2]>{
    if !finite(p)||!finite(q){return None;}
    if !active[0]&&!active[1]{return Some([p,q]);}
    if !length.is_finite()||length<=0.||mass.iter().any(|m|!m.is_finite()||*m<0.){return None;}
    let v:[f32;3]=std::array::from_fn(|i|p[i]-q[i]);
    let d=(v[0]*v[0]+v[1]*v[1]+v[2]*v[2]).sqrt();
    let total=mass[0]+mass[1];
    if d<=0.||total<=0.||!d.is_finite()||!total.is_finite(){return None;}
    let ratio=length/d;
    let coeff=(1.-ratio)/total;
    let c:[f32;3]=std::array::from_fn(|i|p[i]*(mass[0]*coeff)+q[i]*(mass[1]*coeff));
    let x=if active[0]{std::array::from_fn(|i|p[i]*ratio+c[i])}else{p};
    let y=if active[1]{std::array::from_fn(|i|q[i]*ratio+c[i])}else{q};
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

/// XML macro children are ordered and may repeat. Never deduplicate or
/// normalize the LCC weights: original PJJOHIPIIKI.LPOIHJFOMMP accumulates
/// the listed child positions in order.
pub fn macro_position(node:&SourceElement,mut lookup:impl FnMut(&str)->Option<Point>)->Option<Point>{
    if node.attr("Type")!=Some("MacroNode"){return None;}
    let count=node.attr("NodesCount")?.parse::<usize>().ok()?;
    if count==0 || count>node.attributes.len(){return None;}
    let mut out=[0.;3];
    for i in 1..=count{
        let child=lookup(node.attr(&format!("ChildNode{i}"))?)?;
        let w=node.number(&format!("LCC{i}"))? as f32;
        for axis in 0..3{out[axis]+=child[axis]*w;}
    }
    finite(out).then_some(out)
}

/// A one-child COM with positive resolved child mass has the child's
/// position. Multi-child COM and zero-mass cases are not inferred.
pub fn single_child_com(node:&SourceElement,mut lookup:impl FnMut(&str)->Option<(Point,f32)>)->Option<Point>{
    if node.attr("Type")!=Some("CenterOfMass")||node.attr("NodesCount")!=Some("1"){return None;}
    let (p,m)=lookup(node.attr("ChildNode1")?)?;
    (finite(p)&&m.is_finite()&&m>0.).then_some(p)
}

#[derive(Debug,Clone)]
pub struct SourceLink {
    pub name:&'static str,
    pub endpoints:[usize;2],
    pub length:f32,
    pub collisible:bool,
    pub radius:Option<f32>,
    pub margins:[Option<f32>;2],
}
/// Resolve indices against exact source order. No radius/margin defaults.
/// The separate live contact detector must resolve absent attributes.
pub fn source_links(model:&SourceModel)->Option<Vec<SourceLink>>{
    model.edges.iter().filter(|e|matches!(e.attr("Type"),Some("Edge"|"Muscle"))).map(|e|{
        let [a,b]=e.endpoints()?;
        let endpoints=[model.nodes.iter().position(|n|n.name==a)?,model.nodes.iter().position(|n|n.name==b)?];
        let length=e.number("Length")? as f32;
        if !length.is_finite()||length<=0.{return None;}
        Some(SourceLink{name:e.name,endpoints,length,collisible:e.flag("Collisible")?,
            radius:e.number("Radius").map(|v|v as f32),
            margins:[e.number("Margin1").map(|v|v as f32),e.number("Margin2").map(|v|v as f32)]})
    }).collect()
}
/// Apply one ordered native length projection pass to provided world state.
/// Effective masses and masks are runtime inputs; no gravity, boundary,
/// collision, iteration count or fixed-node activation is guessed.
/// Work on a copy so unresolved constraints cannot leave a partial update.
pub fn project_source_links(model:&SourceModel,positions:&mut [Point],mass:&[f32],active:&[bool])->Option<()>{
    if positions.len()!=model.nodes.len()||mass.len()!=positions.len()||active.len()!=positions.len(){return None;}
    let mut next=positions.to_vec();
    for link in source_links(model)?{
        let [a,b]=link.endpoints;
        let [p,q]=constrain_masked(next[a],next[b],[mass[a],mass[b]],[active[a],active[b]],link.length)?;
        next[a]=p;next[b]=q;
    }
    positions.copy_from_slice(&next);
    Some(())
}
#[cfg(test)]
mod suspension_tests{
    use super::*;
    use crate::original_training_models::source_model;
    #[test]fn masked_native_projection(){
        assert_eq!(constrain_masked([0.;3],[12.,0.,0.],[2.,4.],[true,false],6.),Some([[4.,0.,0.],[12.,0.,0.]]));
        assert_eq!(constrain_masked([0.;3],[12.,0.,0.],[2.,4.],[false,true],6.),Some([[0.;3],[10.,0.,0.]]));
        assert_eq!(constrain_masked([0.;3],[0.;3],[0.,0.],[false,false],6.),Some([[0.;3];2]));
    }
    #[test]fn source_edges_and_collision_attributes(){
        let m=source_model("mdl_skeleton_punching_bag").unwrap();
        let links=source_links(m).unwrap();
        assert_eq!(links.len(),23);
        let hit:Vec<_>=links.iter().filter(|e|e.collisible).collect();
        assert_eq!(hit.len(),2);
        assert!(hit.iter().all(|e|e.radius==Some(15.)&&e.margins==[Some(0.),Some(0.2)]));
        let m=source_model("mdl_punch_bag_anniversity_skelet").unwrap();
        let links=source_links(m).unwrap();
        assert_eq!(links.len(),40);
        assert_eq!(links.iter().filter(|e|e.collisible).count(),4);
        assert!(links.iter().filter(|e|e.collisible).all(|e|e.radius==Some(12.)));
    }
    #[test]fn exact_macro_duplicate_child_and_single_com(){
        let m=source_model("mdl_punch_bag_anniversity_skelet").unwrap();
        let n=m.nodes.iter().find(|e|e.name=="NPivot").unwrap();
        let mut names=vec![];
        let p=macro_position(n,|name|{names.push(name.to_owned());Some([1.,2.,3.])}).unwrap();
        assert_eq!(names,["PunchbagSkelet-Node28","PunchbagSkelet-Node28","PunchbagSkelet-Node26","PunchbagSkelet-Node27"]);
        assert!((p[0]-1.).abs()<1e-6);
        let m=source_model("mdl_skeleton_punching_bag").unwrap();
        let n=m.nodes.iter().find(|e|e.name=="COM").unwrap();
        assert_eq!(single_child_com(n,|name|{assert_eq!(name,"Node12");Some(([0.,335.0058,0.],9.375))}),Some([0.,335.0058,0.]));
    }
    #[test]fn missing_attenuation_is_not_invented(){
        let m=source_model("mdl_skeleton_punching_bag").unwrap();
        let n=find_node(m,"NBottom").unwrap();
        assert!(n.cloth);assert_eq!(n.attenuation,None);
        assert_eq!(integrate(&n,n.initial,n.initial,1.),None);
    }
    #[test]fn ordered_pass_respects_runtime_inactive_pin(){
        let m=source_model("mdl_punch_bag_anniversity_skelet").unwrap();
        let mut points:Vec<Point>=m.nodes.iter().map(|n|n.position().unwrap().map(|x|x as f32)).collect();
        let mass:Vec<_>=m.nodes.iter().map(|n|n.number("Mass").unwrap() as f32).collect();
        let active:Vec<_>=m.nodes.iter().map(|n|n.attr("Type")==Some("Node")&&n.flag("Fixed")==Some(false)).collect();
        let pin=m.nodes.iter().position(|n|n.name=="PunchbagSkelet-Node12").unwrap();
        let before=points[pin];
        project_source_links(m,&mut points,&mass,&active).unwrap();
        assert_eq!(points[pin],before);
        assert!(points.iter().all(|p|finite(*p)));
    }
}
