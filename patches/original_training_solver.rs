//! Training body state adapter for the verified common native physical solver.
//! Runtime flags, effective masses, gravity, boundary and hit geometry must
//! come from their original controllers. No default training configuration.
use crate::original_training_models::{SourceElement, SourceModel};
use crate::original_training_physics::{self as phys, Point, SourceLink};

#[derive(Clone,Copy,Debug)]
pub struct NodeRuntime {
    pub type_zero: bool,
    pub flag_a4: bool,
    pub flag_a5: bool,
    pub flag_a9: bool,
    pub collisible: bool,
    pub effective_mass: f32,
    pub attenuation: Option<f32>,
}
/// Original ILLIPBFOIJK node flag lifecycle, audit #284.
/// The decoded ObscuredBool at +0x88/+0x90 is (kind == 0).
/// +0xa9's setter is known; its projectile caller is not yet resolved.
#[derive(Clone,Copy,Debug,PartialEq,Eq)]
pub struct OriginalNodeFlags {
    kind: i32,
    a0: bool,
    a1: bool,
    a2: bool,
    a3: bool,
    pub a4: bool,
    pub a5: bool,
    pub a9: Option<bool>,
}
impl OriginalNodeFlags {
    /// 0x3320af0 calls 0x3320724 with kind=0 after setting +0xa0=1.
    /// No assumption about a live A9 value is made here.
    pub fn new_physical() -> Self {
        Self{kind:0,a0:true,a1:false,a2:false,a3:false,a4:false,a5:true,a9:None}
    }
    /// 0x3320724: changing kind does not rewrite saved A2.
    pub fn set_kind(&mut self, kind:i32) {
        self.kind=kind;
        self.a4=self.a3 && kind==0;
        self.a5=self.a0 || kind!=0;
    }
    /// 0x33210e8; parser 0x31fe264 resolves XML Cloth.
    pub fn set_cloth(&mut self, cloth:bool) {
        self.a3=cloth;
        self.a4=cloth && self.kind==0;
        self.a2=self.a4;
    }
    /// 0x31fe270 copies A3 to A1 after XML Cloth setter.
    pub fn save_source_cloth(&mut self) { self.a1=self.a3; }
    /// 0x33212b4; parser 0x31fe46c resolves XML Fixed.
    pub fn set_fixed(&mut self, fixed:bool) {
        self.a0=fixed;
        self.a5=fixed || self.kind!=0;
    }
    /// Flag subset of 0x3321194. The caller must separately restore
    /// the two coordinate fields, attenuation and other node state.
    pub fn reset_flags(&mut self, saved_fixed:bool) {
        self.set_cloth(self.a1);
        self.set_fixed(saved_fixed);
    }
    /// 0x33207f0 and 0x332108c: conditional clear and restore.
    pub fn clear_a4(&mut self) { if self.kind==0 {self.a4=false;} }
    pub fn restore_a4(&mut self) { if self.kind==0 {self.a4=self.a2;} }
    /// 0x3320508: accept only an independently resolved argument.
    pub fn set_a9(&mut self, value:bool) { self.a9=Some(value); }
    /// Never silently default the unresolved live flag to false.
    pub fn apply_to(self, mut runtime:NodeRuntime)->Option<NodeRuntime> {
        runtime.type_zero=self.kind==0;
        runtime.flag_a4=self.a4;
        runtime.flag_a5=self.a5;
        runtime.flag_a9=self.a9?;
        Some(runtime)
    }
}
#[derive(Clone,Copy,Debug)]
pub struct SolverRuntime {
    pub flag_28: bool,
    pub model_flag_3c: bool,
    pub iterations: i32,
    pub gravity_base: f32,
    pub gravity_multiplier: i32,
    pub left: f32,
    pub right: f32,
    pub friction: f32,
}
// Original internalSettings.xml / 0x3209760, verified by audit #279.
pub const ORIGINAL_FRICTION_FORCE:f32=0.2;
pub const ORIGINAL_GRAVITATION:f32=0.4;
pub const ORIGINAL_ITERATIVE_PROCESS:i32=2;
impl SolverRuntime {
    /// Scene loader 0x31309f8..0x3130a30 uses static +0x00 as the
    /// XML fallback and writes +0x0c; 0x354b1f4 snapshots that field.
    /// None means the scene loader resolved an absent attribute, not
    /// an unknown scene. The caller must establish that distinction.
    pub fn from_original_physics(flag_28:bool,model_flag_3c:bool,
        gravity_multiplier:i32,bounds:[f32;2],scene_friction:Option<f32>)->Option<Self>{
        let friction=scene_friction.unwrap_or(ORIGINAL_FRICTION_FORCE);
        if !bounds.iter().all(|v|v.is_finite())||bounds[0]>bounds[1]||
            !friction.is_finite()||friction<0.{return None;}
        phys::gravity(ORIGINAL_GRAVITATION,gravity_multiplier)?;
        Some(Self{flag_28,model_flag_3c,iterations:ORIGINAL_ITERATIVE_PROCESS,
            gravity_base:ORIGINAL_GRAVITATION,gravity_multiplier,
            left:bounds[0],right:bounds[1],friction})
    }
}
impl NodeRuntime {
    /// 0x354ab90..0x354abec.
    pub fn integrates(self,s:SolverRuntime)->bool {
        !self.flag_a5 && (s.flag_28 || self.flag_a4 || (s.model_flag_3c && self.flag_a9))
    }
    /// 0x354acc8..0x354ad10.
    pub fn active(self,s:SolverRuntime)->bool {
        self.type_zero && !self.flag_a5 &&
            (s.flag_28 || self.flag_a4 || (s.model_flag_3c && self.flag_a9))
    }
}
#[derive(Clone,Debug,PartialEq)]
pub struct BodyState {
    pub current:Vec<Point>,
    pub previous:Vec<Point>,
    pub counter_38:u32,
}
fn finite(p:Point)->bool{p.iter().all(|v|v.is_finite())}
#[derive(Clone,Copy,Debug,PartialEq,Eq)]
pub enum SolveError { Shape, Runtime, Node(usize), Link(usize), Derived(usize), Contact }

/// Original 0x354ada4 / 0x354b308 boundary kernels, in up-positive Y.
/// A degenerate wall interval disables both floor and wall correction.
fn boundary(mut p:Point,old:Point,collisible:bool,s:SolverRuntime)->Point{
    if s.left==s.right{return p;}
    if p[1]<=0.&&collisible{
        let dx=p[0]-old[0];let dz=p[2]-old[2];
        let threshold=-p[1]*s.friction;
        let ds=dx*dx+dz*dz;
        p=[old[0],0.,old[2]];
        if threshold*threshold<ds{
            let f=1.-threshold/ds.sqrt();
            p[0]+=dx*f;p[2]+=dz*f;
        }
    }
    if p[0]<s.left{p[0]=s.left;}else if p[0]>s.right{p[0]=s.right;}
    p
}
/// XML physical-node parser 0x31fde38 (0x31fe06c negates Y) and
/// constructor 0x3320af0 (0x3320c0c / 0x3320c20 copy the same XYZ).
/// This is the constructor-local seed only, never a post-spawn world pose.
pub fn original_physical_node_seed(node:&SourceElement)->Option<(Point,Point)>{
    if !matches!(node.attr("Type"),Some("Node")|Some("CenterOfMass")){return None;}
    let read=|key:&str|node.attr(key)?.parse::<f32>().ok().filter(|v|v.is_finite());
    let p=[read("X")?,-read("Y")?,read("Z")?];
    Some((p,p))
}
impl BodyState{
    /// Resolve both independent native fields by name in adapter-local
    /// order. No XML fallback or implicit field40 = field38 at spawn.
    pub fn from_named_native_fields(model:&SourceModel,
        mut sample:impl FnMut(&str)->Option<(Point,Point)>)->Option<Self>{
        let mut current=Vec::with_capacity(model.nodes.len());
        let mut previous=Vec::with_capacity(model.nodes.len());
        let mut names=std::collections::BTreeSet::new();
        if model.nodes.is_empty(){return None;}
        for node in model.nodes{
            if !names.insert(node.name){return None;}
            let (field38,field40)=sample(node.name)?;
            if !finite(field38)||!finite(field40){return None;}
            current.push(field38);previous.push(field40);
        }
        Some(Self{current,previous,counter_38:0})
    }
    pub fn new(model:&SourceModel)->Option<Self>{
        let current:Vec<Point>=model.nodes.iter().map(|n|n.position().map(|p|p.map(|v|v as f32))).collect::<Option<_>>()?;
        if !current.iter().all(|p|finite(*p)){return None;}
        Some(Self{previous:current.clone(),current,counter_38:0})
    }
    fn check(&self,model:&SourceModel,nodes:&[NodeRuntime])->Result<(),SolveError>{
        if self.current.len()!=model.nodes.len()||self.previous.len()!=self.current.len()||nodes.len()!=self.current.len(){return Err(SolveError::Shape);}
        if !self.current.iter().chain(&self.previous).all(|p|finite(*p))||
            nodes.iter().any(|n|!n.effective_mass.is_finite()||n.effective_mass<0.||
                n.attenuation.is_some_and(|v|!v.is_finite())){return Err(SolveError::Runtime);}
        Ok(())
    }
    /// 0x354aae0: integration -> active mask -> ordered link passes ->
    /// conditional counter. Caller supplies runtime link+0x61 flags, and
    /// resolved original gravity/iterations, not assumed XML defaults.
    /// No implicit render-driven or 120 Hz stepping.
    pub fn step(&mut self,model:&SourceModel,nodes:&[NodeRuntime],link_flag_61:&[bool],s:SolverRuntime)->Result<(),SolveError>{
        self.check(model,nodes)?;
        let links=phys::source_links(model).ok_or(SolveError::Shape)?;
        if links.len()!=link_flag_61.len(){return Err(SolveError::Shape);}
        if ![s.left,s.right,s.friction].iter().all(|v|v.is_finite())||s.left>s.right||s.friction<0.{return Err(SolveError::Runtime);}
        let g=phys::gravity(s.gravity_base,s.gravity_multiplier).ok_or(SolveError::Runtime)?;
        let mut next=self.clone();
        for (i,n) in nodes.iter().enumerate(){
            if !n.integrates(s){continue;}
            let attenuation=if n.flag_a4{Some(n.attenuation.ok_or(SolveError::Node(i))?)}else{None};
            let p=next.current[i];let old=next.previous[i];
            let mut q:Point=std::array::from_fn(|j|{
                let mut d=p[j]-old[j];if let Some(a)=attenuation{d*=1.-a;}d+p[j]
            });
            q[1]-=g;
            if !finite(q){return Err(SolveError::Node(i));}
            next.current[i]=q;next.previous[i]=p;
        }
        let active:Vec<_>=nodes.iter().map(|n|n.active(s)).collect();
        for _ in 0..s.iterations.max(0){
            for (i,link) in links.iter().enumerate(){
                if s.model_flag_3c&&link_flag_61[i]{continue;}
                let [a,b]=link.endpoints;
                for j in [a,b]{
                    if active[j]{next.current[j]=boundary(next.current[j],next.previous[j],nodes[j].collisible,s);}
                }
                let [p,q]=phys::constrain_masked(next.current[a],next.current[b],[nodes[a].effective_mass,nodes[b].effective_mass],
                    [active[a],active[b]],link.length).ok_or(SolveError::Link(i))?;
                next.current[a]=p;next.current[b]=q;
            }
        }
        if s.flag_28{next.counter_38=next.counter_38.wrapping_add(1);}
        *self=next;Ok(())
    }
    /// Original participant update calls COM and then macros after the
    /// physical solver. Only source-supported single-child COM is exposed.
    /// Caller supplies runtime mass; unsupported nodes fail transactionally.
    pub fn update_derived(&mut self,model:&SourceModel,nodes:&[NodeRuntime])->Result<(),SolveError>{
        self.check(model,nodes)?;
        let mut next=self.clone();
        for kind in ["CenterOfMass","MacroNode"]{
            for (i,e) in model.nodes.iter().enumerate(){
                if e.attr("Type")!=Some(kind){continue;}
                let locate=|name:&str|model.nodes.iter().position(|v|v.name==name);
                let p=if kind=="CenterOfMass"{
                    phys::single_child_com(e,|name|{let j=locate(name)?;Some((next.current[j],nodes[j].effective_mass))})
                }else{phys::macro_position(e,|name|Some(next.current[locate(name)?]))}.ok_or(SolveError::Derived(i))?;
                next.previous[i]=next.current[i];next.current[i]=p;
            }
        }
        *self=next;Ok(())
    }
    /// Contact input has to come from the original collision/damage path.
    /// This adapter does not invent a hit, select a target, or compute damage.
    /// The caller resolves the actual trimmed endpoints and source damping list.
    pub fn apply_edge_contact(&mut self,model:&SourceModel,nodes:&[NodeRuntime],hit:ResolvedContact<'_>)->Result<(),SolveError>{
        self.check(model,nodes)?;
        let links=phys::source_links(model).ok_or(SolveError::Shape)?;
        let link=links.get(hit.link_index).filter(|l|l.collisible).ok_or(SolveError::Contact)?;
        let [a,b]=link.endpoints;
        let make=|i:usize,skip:bool|->Option<phys::PhysicalNode>{
            let mut n=phys::physical_node(&model.nodes[i])?;
            n.mass=nodes[i].effective_mass;n.fixed=skip;
            if !skip&&n.mass<=0.{return None;}Some(n)
        };
        let na=make(a,hit.skip_endpoints[0]).ok_or(SolveError::Contact)?;
        let nb=make(b,hit.skip_endpoints[1]).ok_or(SolveError::Contact)?;
        let [da,db]=phys::edge_impulse(&na,&nb,self.current[a],hit.trimmed[0],hit.trimmed[1],hit.contact,hit.impulse).ok_or(SolveError::Contact)?;
        let mut next=self.clone();
        for &i in hit.damping_nodes{
            if i>=nodes.len(){return Err(SolveError::Contact);}
            next.previous[i]=phys::impact_previous(next.current[i],next.previous[i]);
        }
        for (i,d) in [(a,da),(b,db)]{for (j,v) in d.into_iter().enumerate(){next.current[i][j]+=v;}
            if !finite(next.current[i]){return Err(SolveError::Contact);}}
        *self=next;Ok(())
    }
}
#[derive(Clone,Copy,Debug)]
pub struct ResolvedContact<'a>{
    pub link_index:usize,
    pub trimmed:[[f32;2];2],
    pub contact:[f32;2],
    pub impulse:Point,
    pub skip_endpoints:[bool;2],
    pub damping_nodes:&'a [usize],
}
pub fn contact_links(model:&SourceModel)->Option<Vec<(usize,SourceLink)>>{
    Some(phys::source_links(model)?.into_iter().enumerate().filter(|(_,l)|l.collisible).collect())
}
#[cfg(test)]
mod tests{
    use super::*;
    use crate::original_training_models::source_model;
    // Explicit test-only settings; no claim these are original dojo values.
    fn fixture()->(&'static SourceModel,BodyState,Vec<NodeRuntime>,SolverRuntime){
        let m=source_model("mdl_punch_bag_anniversity_skelet").unwrap();
        let body=BodyState::new(m).unwrap();
        let nodes=m.nodes.iter().map(|n|NodeRuntime{
            type_zero:n.attr("Type")==Some("Node"),flag_a4:n.flag("Cloth")==Some(true),
            flag_a5:n.attr("Type")!=Some("Node")||n.flag("Fixed")==Some(true),
            flag_a9:false,collisible:n.flag("Collisible")==Some(true),
            effective_mass:n.number("Mass").unwrap() as f32,
            attenuation:n.number("Attenuation").map(|v|v as f32),
        }).collect();
        (m,body,nodes,SolverRuntime{flag_28:true,model_flag_3c:false,iterations:2,gravity_base:0.1,gravity_multiplier:1,left:-1000.,right:1000.,friction:0.2})
    }
    #[test]fn wind_constructor_local_seed_and_named_runtime_fields_are_distinct(){
        static NODES:&[SourceElement]=&[
            SourceElement{name:"Ranged-Node1_1",attributes:&[("Type","Node"),("X","-150"),("Y","250"),("Z","0"),("Cloth","0")]},
            SourceElement{name:"Ranged-Node2_1",attributes:&[("Type","Node"),("X","-150"),("Y","150"),("Z","0"),("Cloth","0")]},
            SourceElement{name:"Ranged-Node3_1",attributes:&[("Type","Node"),("X","-100"),("Y","150"),("Z","0"),("Cloth","0")]},
            SourceElement{name:"Ranged-Node4_1",attributes:&[("Type","Node"),("X","-150"),("Y","150"),("Z","-50"),("Cloth","0")]},
        ];
        let model=SourceModel{name:"mdl_skeleton_missile",sha256:"0c1ee6674b041a2ad3ab1a9e12dda16e17cf12af4ee4c5491639fcb2ea624f06",nodes:NODES,edges:&[],figures:&[]};
        let expected=[[-150.,-250.,0.],[-150.,-150.,0.],[-100.,-150.,0.],[-150.,-150.,-50.]];
        for (i,n) in NODES.iter().enumerate(){
            assert_eq!(original_physical_node_seed(n),Some((expected[i],expected[i])));
            assert_eq!(n.attr("Cloth"),Some("0"));
        }
        // Explicit synthetic producer: runtime fields may already differ.
        let sample=|name:&str|{
            let i=NODES.iter().position(|n|n.name==name)?;
            let p=expected[i];Some(([p[0]+10.,p[1],p[2]],[p[0]+8.,p[1],p[2]]))
        };
        let body=BodyState::from_named_native_fields(&model,sample).unwrap();
        assert_eq!(body.current[0],[-140.,-250.,0.]);
        assert_eq!(body.previous[0],[-142.,-250.,0.]);
        assert_eq!(body.counter_38,0);
        assert!(BodyState::from_named_native_fields(&model,|name|if name==NODES[3].name{None}else{sample(name)}).is_none());
        assert!(BodyState::from_named_native_fields(&model,|_|Some(([f32::NAN,0.,0.],[0.;3]))).is_none());
    }
    #[test]fn original_xml_settings_and_scene_override(){
        let base=SolverRuntime::from_original_physics(false,false,1,[-10.,10.],None).unwrap();
        assert_eq!(base.friction.to_bits(),0x3e4ccccd);
        assert_eq!(base.gravity_base.to_bits(),0x3ecccccd);
        assert_eq!(base.iterations,2);
        let override_zero=SolverRuntime::from_original_physics(false,false,2,[-10.,10.],Some(0.)).unwrap();
        assert_eq!(override_zero.friction,0.);
        assert_eq!(phys::gravity(override_zero.gravity_base,override_zero.gravity_multiplier),Some(0.1));
        assert_eq!(override_zero.iterations,2);
        assert_eq!(base.friction,0.2);
        assert!(SolverRuntime::from_original_physics(false,false,1,[-10.,10.],Some(f32::NAN)).is_none());
        assert!(SolverRuntime::from_original_physics(false,false,0,[-10.,10.],None).is_none());
    }
    #[test]fn original_flag_lifecycle_keeps_unresolved_a9_distinct(){
        let mut f=OriginalNodeFlags::new_physical();
        assert_eq!((f.a4,f.a5,f.a9),(false,true,None));
        f.set_cloth(true);f.save_source_cloth();f.set_fixed(false);
        assert_eq!((f.a4,f.a5),(true,false));
        f.clear_a4();assert!(!f.a4);
        f.restore_a4();assert!(f.a4);
        f.set_kind(1);assert_eq!((f.a4,f.a5),(false,true));
        f.set_kind(0);assert_eq!((f.a4,f.a5),(true,false));
        f.set_cloth(false);f.set_fixed(true);
        f.reset_flags(false);
        assert_eq!((f.a4,f.a5,f.a9),(true,false,None));
        let runtime=NodeRuntime{type_zero:false,flag_a4:false,flag_a5:true,
            flag_a9:false,collisible:true,effective_mass:1.,attenuation:Some(0.)};
        assert!(f.apply_to(runtime).is_none());
        f.set_a9(true);
        let n=f.apply_to(runtime).unwrap();
        assert!(n.type_zero&&n.flag_a4&&!n.flag_a5&&n.flag_a9);
        assert!(n.collisible);assert_eq!(n.effective_mass,1.);
        f.set_a9(false);assert!(!f.apply_to(runtime).unwrap().flag_a9);
    }
    #[test]fn mask_matches_branch_order(){
        let (_,_,_,mut s)=fixture();let mut n=NodeRuntime{type_zero:true,flag_a4:false,flag_a5:false,flag_a9:false,collisible:false,effective_mass:1.,attenuation:None};
        for bits in 0..64{
            n.type_zero=bits&1!=0;n.flag_a4=bits&2!=0;n.flag_a5=bits&4!=0;n.flag_a9=bits&8!=0;
            s.flag_28=bits&16!=0;s.model_flag_3c=bits&32!=0;
            let expected=if n.flag_a5{false}else if s.flag_28||n.flag_a4{true}else if s.model_flag_3c{n.flag_a9}else{false};
            assert_eq!(n.integrates(s),expected);assert_eq!(n.active(s),n.type_zero&&expected);
        }
    }
    #[test]fn source_suspension_steps_and_macro_history(){
        let (m,mut b,n,s)=fixture();
        let pin=m.nodes.iter().position(|v|v.name=="PunchbagSkelet-Node12").unwrap();
        let pivot=m.nodes.iter().position(|v|v.name=="NPivot").unwrap();
        let p=b.current[pin];let before=b.current[pivot];
        b.step(m,&n,&[false;40],s).unwrap();
        b.update_derived(m,&n).unwrap();
        assert_eq!(b.current[pin],p);assert_eq!(b.previous[pivot],before);assert_eq!(b.counter_38,1);
        assert!(b.current.iter().all(|p|finite(*p)));
    }
    #[test]fn contact_then_solve_and_reject_invalid_contact(){
        let (m,mut b,n,s)=fixture();
        let (index,link)=contact_links(m).unwrap().remove(0);
        let [a,z]=link.endpoints;let pa=b.current[a];let pz=b.current[z];
        let h=ResolvedContact{link_index:index,trimmed:[[pa[0],pa[1]],[pz[0],pz[1]]],
            contact:[pa[0],pa[1]],impulse:[5.,0.,0.],skip_endpoints:[false,false],damping_nodes:&[a,z]};
        b.apply_edge_contact(m,&n,h).unwrap();
        assert!(b.current[a][0]>pa[0]);assert_eq!(b.current[z],pz);
        b.step(m,&n,&[false;40],s).unwrap();
        let saved=b.clone();
        assert_eq!(b.apply_edge_contact(m,&n,ResolvedContact{link_index:1000,..h}),Err(SolveError::Contact));
        assert_eq!(b,saved);
    }
    #[test]fn missing_native_attenuation_rolls_back_step(){
        let (m,mut b,mut n,s)=fixture();let saved=b.clone();
        let i=n.iter().position(|v|v.flag_a4&&!v.flag_a5).unwrap();n[i].attenuation=None;
        assert_eq!(b.step(m,&n,&[false;40],s),Err(SolveError::Node(i)));assert_eq!(b,saved);
    }
    #[test]fn native_boundary_and_degenerate_interval(){
        let (_,_,_,mut s)=fixture();
        assert_eq!(boundary([0.1,-5.,0.],[0.;3],true,s),[0.;3]);
        s.left=0.;s.right=0.;
        assert_eq!(boundary([3.,-4.,5.],[0.;3],true,s),[3.,-4.,5.]);
    }
}
