#!/usr/bin/env python3
"""Recovered original physical node kernels and bounded live edge-impulse path.
The remaining recovery, collision and constraint orchestration is not asserted
to be the original complete solver.
"""
import json,os,struct,hashlib,zipfile,collections,xml.etree.ElementTree as ET
from pathlib import Path
R=Path(os.environ.get("PROJECT_DIR",".")).resolve()
SHA="989303f321fc6abfc8dc4e7a15fb348b5038adc2a042b93aa7f7d36de98ed4d9"
def sha(b):return hashlib.sha256(b).hexdigest()
identity=json.loads((R/"analysis/original_ai_native_identity.json").read_text())
assert identity["release_native_sha256"]==SHA
regions=[
 (0x311637c,0x1c8,"208fd90e67d4f3961c52a98930359187837eab1473708133691d57400cff39f3"),
 (0x31161d4,0x178,"9d1ccff46906c692c7d7a58aee699b07b0445c9a374cc76bc02a33f36e2804cc"),
 (0x3125948,0x64,"1115b3626be19971dd08b1b0caeeca2f3db0bf0368253f1df76a51346670e105"),
 (0x3321304,0x30,"94ec3d9f68062095ef2d0d0e8863a746cf4bcdf1d2feee4d776d753be4480121"),
 (0x339d4ec,0x4c,"476ded33f2b6dc60c2d50c8214df541ee3e299225e7c5efeef20b7b98c669e38"),
 (0x3320e90,0x148,"83c143d02e9c67f7308f044e0bafed97d85813d16bb0dbcc90d931036c32eb34"),
 (0x354aae0,0x30,"4de1fcd1d1ee94e044851a9f34867985ff5b0adedc72a2cd80143b742bcbb64e"),
 (0x354ab10,0xf4,"e1f99250153e41851fcd5f802fd93b12a5cc2c5ce10a6d304b2a4819d1c5da01"),
 (0x354ac04,0x1a0,"ac61e5cbd5071c2c76778afb8235f7dee690d1865c12c1a048aadbeb8ecb07a5"),
 (0x354ae5c,0x7c,"4fb31eb75b2225c35f009a5c4875a9176f68b1a90a7bb6cd0c3d36f100fbcc0f"),
 (0x31b563c,0x184,"6563714b4137cf1c7b4587641ce4243292832f9f670d7bae30624e416215a37a"),
 (0x354b308,0x68,"154c8143b17e632a251cc6c627b9a7d8aab3bcec410bd352d4cf53a0dad2de0f"),
 (0x354ada4,0xa8,"9c7aa9f867679889ba54caec0ae2f7fe82c2a1c9e3fa1cc7b3a680412029eacc"),
 (0x354b0a0,0x98,"1e4a725515758c376c654de54aa00d9eebba56b6103976a485d46eb5f8ac9016"),
 (0x35499c0,0x494,"1f329739e041ebbd476edbbe365799d12ff678413d85dbe0ea4be804a1f5569e"),
 (0x33212b4,0x40,"e5b29c7eefc05f2d21f08941b1b8da31f064194f2175146cb7a79e05edd02332"),
 (0x3320688,0x14,"e11b9c05cd82b90d6ca39da57e79b43e0358e03ae58de27dd8013a4b3620b6cb"),
 (0x2fa6ac0,0x34,"03d26a2cc0e7bd5b7e741591c9be4a450c3e0e32d69a880f86132884417788f2"),
 (0x2fa67ec,0x1c,"bc7a657781bf95a514c7531c9310addd62eb0c6ba604a2d20152b047a226d8e0"),
 (0x32b5e74,0x16c,"c8be572901f30009ebef385be7ecf954daa6519a58dbe185873ed7b9867cd386"),
 (0x2fa6848,0x14,"ad24a67390d9fa1e9d8ab76be65d2dc07631155e9404a39c4566117e7f34087b"),
]
p=Path(os.environ["RF_ORIGINAL_APK"])
if p.is_dir():
 apks=list(p.glob("*.apk"));p=apks[0] if len(apks)==1 else p
direct=False
if p.is_file() and p.suffix.lower()==".apk":
 with zipfile.ZipFile(p) as z:elf=z.read("lib/arm64-v8a/libil2cpp.so")
 assert sha(elf)==SHA
 ph=struct.unpack_from("<Q",elf,32)[0];es,ct=struct.unpack_from("<HH",elf,54)
 def read(a,n):
  for i in range(ct):
   k,fl,o,v,_,fs,_,_=struct.unpack_from("<IIQQQQQQ",elf,ph+i*es)
   if k==1 and v<=a and a+n<=v+fs:return elf[o+a-v:o+a-v+n]
  raise ValueError(hex(a))
 for a,n,h in regions:assert sha(read(a,n))==h,hex(a)
 direct=True
 del elf
sk=R/"source_data/equipment/mdl_skeleton.xml"
assert sha(sk.read_bytes())=="c8e77fd9b5d3808b1c730d2f9d65e49c40470e5bbcf1af8f745d6c30a88e78fc"
root=ET.parse(sk).getroot()
nodes=list(root.find("Nodes"))
names=[e.tag for e in nodes]
rig=json.loads((R/"assets/equipment/ragdoll.json").read_text())
assert len(nodes)==67 and names==[e["name"] for e in rig["nodes"]]
def num(e,k,d="0"):return float(e.get(k,d))
def bit(e,k):return e.get(k,"0")=="1"
source_nodes=[dict(name=e.tag,kind=e.get("Type"),mass=num(e,"Mass"),fixed=bit(e,"Fixed"),cloth=bit(e,"Cloth"),attenuation=num(e,"Attenuation"),collisible=bit(e,"Collisible")) for e in nodes]
for a,b in zip(source_nodes,rig["nodes"]):
 assert all(a[k]==b[k] for k in ("name","kind","mass","fixed","collisible")),(a,b)
independent=[i for i,n in enumerate(source_nodes) if n["kind"]=="Node" and n["mass"]>0 and not n["fixed"]]
assert len(independent)==54
assert all(not source_nodes[i]["cloth"] and source_nodes[i]["attenuation"]==0 for i in independent)
# Map exact rigid unsigned links to the old constraint slots without relying
# on map iteration order. Muscle and macro constraints remain separate.
edges=[e for e in root.find("Edges") if e.get("Type")=="Edge"]
direct_links=[]
for i,e in enumerate(rig["edges"]):
 hits=[v for v in edges if names.index(v.get("End1"))==e["a"] and names.index(v.get("End2"))==e["b"] and num(v,"Length")==e["length"]]
 if len(hits)!=1:continue
 if e["a"] not in independent or e["b"] not in independent or bit(hits[0],"WithSign"):continue
 if e["length"]<=0:continue
 direct_links.append(dict(slot=i,a=e["a"],b=e["b"],length=e["length"],name=hits[0].tag))
body=json.loads((R/"assets/data/original_contact_body.json").read_text())
body_eligible=[i for i,e in enumerate(body) if e["a"] in independent and e["b"] in independent]
(R/"assets/data/original_ragdoll_nodes.json").write_text(json.dumps({"nodes":source_nodes,"independent":independent,"links":direct_links,"body_eligible":body_eligible},separators=(",",":")),encoding="utf-8")
(R/"src/original_physical_solver.rs").write_text(r'''//! Original physical-node primitives, from BCBDJBPOAII, ILLIPBFOIJK,
//! MBDELIBDHAH and CNODCLEKBPA. World Y is up, original Y is down.
use bevy::prelude::*;
use serde::Deserialize;
use std::sync::OnceLock;
#[derive(Clone,Debug,Deserialize)]pub(crate) struct SourceNode{pub mass:f32,pub fixed:bool,pub cloth:bool,pub attenuation:f32,pub collisible:bool}
#[derive(Clone,Copy,Debug,Deserialize)]pub(crate) struct Link{pub slot:usize,pub a:usize,pub b:usize,pub length:f32}
#[derive(Deserialize)]struct Catalog{nodes:Vec<SourceNode>,independent:Vec<usize>,links:Vec<Link>,body_eligible:Vec<usize>}
fn catalog()->&'static Catalog{static DB:OnceLock<Catalog>=OnceLock::new();DB.get_or_init(||serde_json::from_str(include_str!("../assets/data/original_ragdoll_nodes.json")).expect("original physical rig"))}
pub(crate) fn nodes()->&'static [SourceNode]{&catalog().nodes}
pub(crate) fn independent()->&'static [usize]{&catalog().independent}
pub(crate) fn links()->&'static [Link]{&catalog().links}
pub(crate) fn supports_body(i:usize)->bool{catalog().body_eligible.contains(&i)}
fn length_xy(a:Vec2,b:Vec2)->f32{let d=a-b;(d.x*d.x+d.y*d.y).sqrt()}
/// 0x311637c. Weight is XY distance from first node to the contact divided
/// by XY length of the trimmed edge (not a barycentric projection).
/// The first/second output displacements are divided by their own masses.
pub(crate) fn edge_impulse(a:Vec3,b:Vec3,trimmed_a:Vec2,trimmed_b:Vec2,contact:Vec2,
 impulse:Vec3,mass_a:f32,mass_b:f32,fixed_a:bool,fixed_b:bool)->Option<[Vec3;2]>{
 if fixed_a&&fixed_b{return Some([Vec3::ZERO;2])}
 let length=length_xy(trimmed_a,trimmed_b);
 let distance=length_xy(a.truncate(),contact);
 if !length.is_finite()||!distance.is_finite()||length<=0.||!impulse.is_finite(){return None}
 let w=if length<distance{1.}else{distance/length};
 if (!fixed_a&&mass_a<=0.)||(!fixed_b&&mass_b<=0.){return None}
 let first=if fixed_a{Vec3::ZERO}else{impulse*((1.-w)/mass_a)};
 let second=if fixed_b{Vec3::ZERO}else{impulse*(w/mass_b)};
 let _=b; // original only reads the first node for distance.
 if !first.is_finite()||!second.is_finite(){return None}
 Some([first,second])
}
/// 0x31161d4: halve existing inertia for the source node list.
pub(crate) fn impact_previous(current:Vec3,previous:Vec3)->Vec3{(previous+current)*0.5}
/// 0x3320e90: ordinary position integration. Attenuation is conditional
/// on the native cloth flag, not a global air-drag multiplier.
pub(crate) fn integrate(current:Vec3,previous:Vec3,gravity:f32,attenuation:Option<f32>)->(Vec3,Vec3){
 let mut delta=current-previous;
 if let Some(a)=attenuation{delta*=1.-a;}
 let mut next=delta+current;next.y-=gravity;(next,current)
}
/// 0x31b563c: mass-weighted centre and length ratio for a single edge.
pub(crate) fn constrain(a:Vec3,b:Vec3,ma:f32,mb:f32,length:f32,active_a:bool,active_b:bool)->Option<[Vec3;2]>{
 if !active_a&&!active_b{return Some([a,b])}
 let v=a-b;let d=(v.x*v.x+v.y*v.y+v.z*v.z).sqrt();
 let total=ma+mb;
 if d<=0.||total<=0.||!d.is_finite()||!total.is_finite(){return None}
 let ratio=length/d;
 let coeff=(1.-ratio)/total;
 let c=a*(ma*coeff)+b*(mb*coeff);
 let p=if active_a{a*ratio+c}else{a};
 let q=if active_b{b*ratio+c}else{b};
 if !p.is_finite()||!q.is_finite(){return None}
 Some([p,q])
}
/// 0x354b0a0: the source gravity for a fixed update is scaled by the
/// square of the native integer animation/physics multiplier.
pub(crate) fn gravity(base:f32,multiplier:i32)->Option<f32>{
 if multiplier<=0{return None}
 Some(base/multiplier.checked_mul(multiplier)? as f32)
}
#[cfg(test)]mod tests{
 use super::*;
 #[test]fn source_mass_and_flags(){
  assert_eq!(nodes().len(),67);assert_eq!(independent().len(),54);
  assert!((independent().iter().map(|&i|nodes()[i].mass).sum::<f32>()-74.91362).abs()<0.0001);
  assert!(independent().iter().all(|&i|!nodes()[i].fixed&&!nodes()[i].cloth&&nodes()[i].attenuation==0.));
 }
 #[test]fn native_impulse_mass_split_and_fixed_endpoint(){
  let a=Vec3::ZERO;let b=Vec3::new(10.,0.,0.);let p=Vec2::new(2.,0.);
  let [x,y]=edge_impulse(a,b,a.truncate(),b.truncate(),p,Vec3::new(100.,0.,0.),2.,4.,false,false).unwrap();
  assert_eq!(x,Vec3::new(40.,0.,0.));assert_eq!(y,Vec3::new(5.,0.,0.));
  let [x,y]=edge_impulse(a,b,a.truncate(),b.truncate(),p,Vec3::new(100.,0.,0.),2.,4.,true,false).unwrap();
  assert_eq!(x,Vec3::ZERO);assert_eq!(y,Vec3::new(5.,0.,0.));
  assert_eq!(impact_previous(Vec3::splat(8.),Vec3::splat(4.)),Vec3::splat(6.));
 }
 #[test]fn native_integrator_no_global_damping(){
  let c=Vec3::new(10.,20.,30.);let p=Vec3::new(8.,16.,24.);
  assert_eq!(integrate(c,p,0.5,None),(Vec3::new(12.,23.5,36.),c));
  assert_eq!(integrate(c,p,0.5,Some(0.5)),(Vec3::new(11.,21.5,33.),c));
  assert_eq!(gravity(0.4,2),Some(0.1));
 }
 #[test]fn mass_weighted_length(){
  let [a,b]=constrain(Vec3::ZERO,Vec3::new(12.,0.,0.),2.,4.,6.,true,true).unwrap();
  assert_eq!(a.x,4.);assert_eq!(b.x,10.);
  assert_eq!((a.x*2.+b.x*4.)/6.,8.);
 }
}
''',encoding="utf-8")
def edit(path,fn):
 p=R/path;s=p.read_text(encoding="utf-8");v=fn(s);assert v!=s,path;p.write_text(v,encoding="utf-8")
def rep(s,a,b):
 assert s.count(a)==1,(a[:120],s.count(a))
 return s.replace(a,b,1)
edit("src/lib.rs",lambda s:rep(s,"mod original_edge_contact;","mod original_edge_contact;\nmod original_physical_solver;"))
# Retain the target edge identity in Hit. No spatial nearest-node guess.
def combat(s):
 s=rep(s,"pub direction:f32}","pub direction:f32,pub(crate) native_body_edge:Option<usize>}")
 s=rep(s,"weapon:bool,authored:bool}","weapon:bool,authored:bool,native_body_edge:Option<usize>}")
 s=s.replace("weapon,authored:true}","weapon,authored:true,native_body_edge:None}")
 s=s.replace("weapon:true,authored:false}","weapon:true,authored:false,native_body_edge:None}")
 s=rep(s,"for target in targets{\n   match crate::original_edge_contact::contact(e,target.shape)","for (body_edge,target) in targets.iter().enumerate(){\n   match crate::original_edge_contact::contact(e,target.shape)")
 s=rep(s,"contact:Contact{t:1.,point:p.second},head:target.head,legs:target.legs,weapon,authored:true,native_body_edge:None",
 "contact:Contact{t:1.,point:p.second},head:target.head,legs:target.legs,weapon,authored:true,native_body_edge:Some(body_edge)")
 s=rep(s,"point:c.contact.point,time,direction:a.facing}","point:c.contact.point,time,direction:a.facing,native_body_edge:c.native_body_edge}")
 # Test literals (struct update expressions already carry the field).
 s=s.replace("Hit{damage:8.,","Hit{native_body_edge:None,damage:8.,")
 s=rep(s,"if physics::physical_hit(victim,lib,hit.direction,hit.impulse,Some(hit.point),hit.reaction,hit.blocked){return;}",
 r'''// Only standard physical hits with a verified named contact and neutral
 // source modifier state enter the bounded recovered Ragdoll path.
 if let Some(edge)=hit.native_body_edge{
  if !hit.blocked&&attacker.enchants.is_empty()&&victim.enchants.is_empty()&&
     attacker.status.slow==0&&victim.status.slow==0&&
     physics::physical_hit_native(victim,lib,hit.direction,hit.impulse,edge,hit.point,hit.reaction){return;}
 }
 if physics::physical_hit(victim,lib,hit.direction,hit.impulse,Some(hit.point),hit.reaction,hit.blocked){return;}''')
 return s
edit("src/combat.rs",combat)
# Other modules may construct the shared Hit with explicit fields. Only
# add to exact struct literal patterns; struct-update syntax inherits it.
import re
for p in (R/"src").rglob("*.rs"):
 if p.name=="combat.rs":continue
 s=p.read_text(encoding="utf-8")
 v=re.sub(r'(?<![\w])(?:crate::combat::|combat::)Hit\s*\{\s*(?=damage\s*[: ,])',lambda m:m.group(0)+"native_body_edge:None,",s)
 if v!=s:p.write_text(v,encoding="utf-8")
def phys(s):
 return rep(s,"pub fn physical_hit(a:&mut Actor,lib:&Library,dir:f32,imp:[f32;3],point:Option<Vec2>,event:&str,blocked:bool)->bool{",
 r'''/// Recovered two-node physical hit. Keep the existing fall eligibility;
/// do not claim that it reproduces the original XML condition interpreter.
pub(crate) fn physical_hit_native(a:&mut Actor,lib:&Library,dir:f32,imp:[f32;3],edge:usize,point:Vec2,event:&str)->bool{
 if a.armor_id=="BODY_GATEKEEPER"||crate::boss::no_fall(a)||crate::boss_geometry::active(a)||
    a.anim.action==Move::Thrown||!crate::original_physical_solver::supports_body(edge){return false}
 let should=a.motion.ragdoll.is_some()||a.hp<=0.||event=="Physycal"||event=="Physical"||unstable(a);
 if !should{return false}
 let impulse=crate::original_edge_contact::impulse(imp,dir,Vec3::ONE);
 if let Some(r)=&mut a.motion.ragdoll{
  // Existing legacy falls keep their old integration mode; never switch
  // a partially advanced solver's time convention mid-flight.
  if !r.native_physical(){return false}
  return r.kick_edge(edge,point,impulse);
 }
 let world=current_world(a,lib);
 let velocity=history_velocity(a,&world);
 let old=std::array::from_fn(|i|world[i]-velocity[i]*crate::transition::DT);
 let mut r=ragdoll::Ragdoll::new_native(world,&old);
 if !r.kick_edge(edge,point,impulse){return false}
 a.anim=crate::animation::Animator{action:Move::Fall,tick:0,connected:false,hit_mask:0,clock:None};a.reaction=None;
 a.motion.elevation=0.;a.motion.vertical_speed=0.;a.push=0.;a.x=r.x();a.motion.ragdoll=Some(r);a.motion.blend=None;true
}
pub fn physical_hit(a:&mut Actor,lib:&Library,dir:f32,imp:[f32;3],point:Option<Vec2>,event:&str,blocked:bool)->bool{''')
edit("src/physics.rs",phys)
def rag(s):
 # Native mode retains the existing substep-based history storage for
 # compatibility with rendering/recovery/equipment APIs. Convert at the
 # boundary to a full source-tick previous position and back.
 s=rep(s,"release_age:u32, self_pairs:Vec<SelfPair>,","release_age:u32, self_pairs:Vec<SelfPair>, native_physical:bool,")
 s=rep(s,"release_age:0,self_pairs}","release_age:0,self_pairs,native_physical:false}")
 s=rep(s,"    pub fn world(&self)->[Vec3;N]{self.points}",
 r'''    pub(crate) fn new_native(points:[Vec3;N],old:&[Vec3;N])->Self{
        let mut r=Self::new(points,Some(old));
        for &i in crate::original_physical_solver::independent(){
            r.previous[i]=points[i]-(points[i]-old[i])/SUBSTEPS as f32;
        }
        r.native_physical=true;r
    }
    pub(crate) fn native_physical(&self)->bool{self.native_physical}
    /// The actual contacted edge is carried through combat Hit. First
    /// reconstruct the full source-tick history, then damp the old inertia
    /// by the original midpoint rule and displace only the hit endpoints.
    pub(crate) fn kick_edge(&mut self,edge:usize,contact:Vec2,impulse:Vec3)->bool{
        use crate::original_physical_solver as native;
        if !self.native_physical||!native::supports_body(edge){return false}
        let Some(e)=crate::original_edge_contact::body().get(edge)else{return false};
        let (a,b)=(e.a,e.b);
        let (ta,tb)=crate::original_edge_contact::margin_points(self.points[a].truncate(),self.points[b].truncate(),e.margin1,e.margin2);
        let (ma,mb)=(native::nodes()[a].mass,native::nodes()[b].mass);
        let Some([da,db])=native::edge_impulse(self.points[a],self.points[b],ta,tb,contact,impulse,ma,mb,native::nodes()[a].fixed,native::nodes()[b].fixed)else{return false};
        let mut full=self.previous;
        for &i in native::independent(){
            full[i]=native::impact_previous(self.points[i],self.points[i]-(self.points[i]-self.previous[i])*SUBSTEPS as f32);
        }
        self.points[a]+=da;self.points[b]+=db;
        for &i in native::independent(){self.previous[i]=self.points[i]-(self.points[i]-full[i])/SUBSTEPS as f32;}
        derived(&mut self.points);derived(&mut self.previous);
        self.sleeping=false;self.quiet_ticks=0;
        if self.phase==Phase::Lying{self.phase=Phase::Falling;self.lying_ticks=0;self.age=0;}
        true
    }
    pub fn world(&self)->[Vec3;N]{self.points}''')
 # Legacy hit without verified edge falls back explicitly. Never silently
 # apply the old broad impulse in the native full-step mode.
 s=rep(s,"let d=data(); let com=self.points[d.com]; let scale=0.35/",
 "self.native_physical=false;\n        let d=data(); let com=self.points[d.com]; let scale=0.35/")
 # Use the recovered node equation and exact rigid links for the supported
 # mode. Existing contacts, macro/muscle links, sleeping/recovery remain.
 s=rep(s,"        for sub in 0..SUBSTEPS {\n            let sweep_start=self.points;",
 r'''        if self.native_physical {
            use crate::original_physical_solver as native;
            let sweep_start=self.points;
            let mut full_previous=self.previous;
            let gravity=native::gravity(d.params.gravity,1).expect("source multiplier");
            for &i in native::independent(){
                let current=self.points[i];
                let prior=current-(current-self.previous[i])*SUBSTEPS as f32;
                let node=&native::nodes()[i];
                let (next,old)=native::integrate(current,prior,gravity,node.cloth.then_some(node.attenuation));
                self.points[i]=next;full_previous[i]=old;
            }
            let mut floor=[false;N];let mut walls=[false;N];
            let links=native::links();
            // The rigid link operation is exact for these source links.
            // Macro/signed/muscle constraints and arena contacts still use
            // the port solver; this is a deliberately bounded hybrid.
            for _ in 0..d.params.iterations{
                for (i,c) in r.constraints.iter().enumerate(){
                    if let Some(l)=links.iter().find(|l|l.slot==i){
                        if let Some([a,b])=native::constrain(self.points[l.a],self.points[l.b],native::nodes()[l.a].mass,native::nodes()[l.b].mass,l.length,true,true){
                            self.points[l.a]=a;self.points[l.b]=b;
                        }
                    }else{solve_constraint(&mut self.points,c,self.release_lengths[i],1.);}
                }
                derived(&mut self.points);
                self_contacts(&mut self.points,&sweep_start,&mut self.self_pairs,1.);
                boundaries(&mut self.points,&mut floor,&mut walls);
            }
            for &i in native::independent(){
                let mut v=self.points[i]-full_previous[i];
                // Preserve the port's existing arena response for now;
                // do not present it as recovered original floor physics.
                if floor[i]{v.x*=1.-d.params.friction;v.z*=1.-d.params.friction;v.y=v.y.max(0.)*0.1;}
                if walls[i]{v.x=0.;}
                self.previous[i]=self.points[i]-v/SUBSTEPS as f32;
            }
            derived(&mut self.points);derived(&mut self.previous);
        } else {for sub in 0..SUBSTEPS {
            let sweep_start=self.points;''')
 s=rep(s,"        }\n        self.release_age=(self.release_age+1).min(6);","        }}\n        self.release_age=(self.release_age+1).min(6);")
 return s+r'''
#[cfg(test)]mod original_physics_live_tests{
 use super::*;
 #[test]fn actual_standard_ragdoll_receives_edge_impulse_and_advances(){
  let db:ClipDb=serde_json::from_str(include_str!("../assets/fight/clips.json")).unwrap();
  let world=world_points(&db.clips["stance_idle"].frames[0],"stance_idle",0,0.,1.,0.);
  let edge=crate::original_edge_contact::body().iter().position(|e|e.name=="EChest").unwrap();
  let e=&crate::original_edge_contact::body()[edge];
  let p=world[e.a].truncate();
  let mut r=Ragdoll::new_native(world,&world);
  assert!(r.kick_edge(edge,p,Vec3::new(12.,0.,0.)));
  assert!(r.native_physical());
  for &i in crate::original_physical_solver::independent(){
   if i!=e.a&&i!=e.b{assert_eq!(r.world()[i],world[i]);}
  }
  assert!(r.world()[e.a].x>world[e.a].x);
  r.step();assert_eq!(r.age,1);assert!(r.world().iter().all(|v|v.is_finite()));
 }
}
'''
edit("src/ragdoll.rs",rag)
report={"native_sha256":SHA,"direct_region_verification":direct,
 "native_regions":[{"va":hex(a),"length":hex(n),"sha256":h} for a,n,h in regions],
 "standard_nodes":len(nodes),"independent_nodes":len(independent),"source_total_mass":sum(source_nodes[i]["mass"] for i in independent),
 "direct_unsigned_rigid_links":len(direct_links),"body_edges_with_independent_endpoints":len(body_eligible),
 "native_impact":"prior=(prior+current)*0.5; w=min(1,XY distance(first node,contact)/XY trimmed edge length); current A += impulse*(1-w)/mass A; current B += impulse*w/mass B",
 "native_integrator":"current += (current-previous)*(1-attenuation if cloth flag) + gravity; previous=old current; gravity divided by square of native multiplier",
 "native_constraint":"length/current length ratio; common mass-weighted centre contribution; apply ratio to each active endpoint",
 "live_scope":"verified regular named edge physical hit, standard independent body endpoints, neutral source scaling/no enchantments; source full-step node integration and eligible unsigned rigid links in bounded hybrid",
 "limitations":["Native hit condition/scale selection not fully recovered; fallback retained for blocked hits, perks, special rigs and unverified edges","History adapter to existing halfstep storage; no native-vs-port device trace yet","Macro/signed/muscle constraints, self-contact, arena/floor response, equipment impulses, sleeping and recovery remain partly reconstructed","Not a complete native solver; tests pending"]}
(R/"analysis/native_ragdoll_impulse_report.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
print("Native ragdoll:",len(independent),"physical nodes;",len(direct_links),"exact unsigned links;",len(body_eligible),"eligible hit edges; bounded live physical hit path")
