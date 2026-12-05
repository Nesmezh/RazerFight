#!/usr/bin/env python3
"""Native XY edge contact (IINCCLPPDFL.BIBFMPAIHAB), original collidable
body list, named attack edge scan, and source impulse preparation.
The native discrete kernel is used for supported regular events only.
Keep the existing special/ragdoll/flexible-weapon path when not established.
"""
import json,os,struct,hashlib,zipfile,collections,xml.etree.ElementTree as ET
from pathlib import Path
R=Path(os.environ.get("PROJECT_DIR",".")).resolve()
SHA="989303f321fc6abfc8dc4e7a15fb348b5038adc2a042b93aa7f7d36de98ed4d9"
def sha(b):return hashlib.sha256(b).hexdigest()
identity=json.loads((R/"analysis/original_ai_native_identity.json").read_text())
assert identity["release_native_sha256"]==SHA
regions=[
 (0x3124d28,0x304,"57c41124cf733bc16d00a46c4283f2b8185b4fa2ee76f51d6769acc075f8a058"),
 (0x312502c,0x238,"d99023d3429a21b0eb977985c125a26eed86c2a8182d059f12f6cb8a0af0d489"),
 (0x31252d8,0x158,"8c6459d7588427fe7a3f0fa97030511f5d28d9e9fb96deaa33613497436aba28"),
 (0x3124c18,0x6c,"426bbcc6c4db1ca1b1cb5d97057d62a65078d661602700c69b9b7bba607c734f"),
 (0x3125948,0x64,"1115b3626be19971dd08b1b0caeeca2f3db0bf0368253f1df76a51346670e105"),
 (0x306d380,0x1b0,"4edab8374e5326bfbd4e418a4108d87f9c4983b1fbbb1c786d6dfe6f421bfd6a"),
 (0x306d530,0x88,"96d3f95b637303076d3ec7d6bc217a21a1dda181c28628086016e0dc159216ef"),
 (0x30f7ba0,0x20,"e1b9c6c718041c71a69ab69ee412d6d240c5993940f9d1ff4d456f87cf7336a9"),
 (0x30f7e50,0x10,"84698984e85cf51e758bfac6ecacc64edc11581a29517f7fdadcf2aed90ffbb6"),
 (0x30f8030,0x10,"85f92f919fcfacc89e968ef9f0507717a02f2dfec9d98e782a31d1d754e3b74f"),
 (0xc66e30,0x4,"8904496de840b6b3c309b4bd2fc607b2d6c204bea6b8b55ced8035df60624bf1"),
 (0x31b59dc,0xa4,"91b38f09a896a53e4828c49605ea19bfda3ed84194a26fa3a986f3510ece2694"),
 (0x2fa663c,0x54,"2e3972fd44a6c42357a6bcf919b263710b7aeb1dd1d775b76fceb30ffe0812f0"),
 (0x339f750,0x278,"9a38dde6cf274c9cb6f800c16e7235d983682846aba082793f33e2169cf8c7bb"),
 (0x306d854,0x1ac,"901bc483ac2d8615a631503b5031eac6e07034dd746fdce2df0b5fa2db663031"),
 (0x339becc,0x13c,"417ef78f5cb37e752e75b376ca637f7de439299566530c2ee0c6c887eb1235d7"),
 (0x339c008,0x84c,"2be269074b6bec21a7f70aa9c9980cad568ba0464939c86213dc410bdce5e45e"),
 (0x339a0cc,0x38,"c72f08a44d6b0deefd7285752f6a1a94123e9e35993ed7f67f7aa11b4e126a86"),
 (0x339efdc,0x28,"a0017f5cf87dfc6508aecd306975b392b498470f6f616750374f39244717641a"),
 (0x33a1a44,0x28,"4cb8fad0d42d375b0986aab8fea7cc81b96849f94cfa2b24ee3c0adce6021943"),
 (0x3026294,0x30,"5f622937aa193fa53b8379ee8f0a3fb02bbf72ef2873da7ab00c1e3dfb11ce00"),
 (0x30262dc,0x30,"d90de2d7c418b09b25ba181a49deb19be34e7459c9e0e366f3ed0c9e0e41c6be"),
 (0x3025d50,0x30,"84a14520ddf5b976b5be37677b683827b17ec10c0a9c7801c29985b72d64affc"),
 (0x30276d0,0x120,"ee26e66c03c020fd33888d6ba54ce87b76a7d41f2b3c7685d34a3282e96f103a"),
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
 assert struct.unpack("<I",read(0xc66e30,4))[0]==0x2edbe6ff
 direct=True
 del elf
sk=R/"source_data/equipment/mdl_skeleton.xml"
assert sha(sk.read_bytes())=="c8e77fd9b5d3808b1c730d2f9d65e49c40470e5bbcf1af8f745d6c30a88e78fc"
root=ET.parse(sk).getroot()
nodes=[e.tag for e in root.find("Nodes")]
body=[]
for e in root.find("Edges"):
 if e.get("Type")!="Edge" or e.get("Collisible")!="1":continue
 body.append(dict(name=e.tag,a=nodes.index(e.get("End1")),b=nodes.index(e.get("End2")),radius=float(e.get("Radius","0")),margin1=float(e.get("Margin1","0")),margin2=float(e.get("Margin2","0")),head=e.get("Defense")=="HeadDefense",legs=e.get("BodyPart")=="Legs"))
assert len(body)==13
physics=json.loads((R/"assets/equipment/physics.json").read_text())
assert len(physics["body"])==len(body)
for a,b in zip(body,physics["body"]):
 for k in ("name","a","b","radius","margin1","margin2","head"):
  assert a[k]==b[k],(k,a,b)
(R/"assets/data/original_contact_body.json").write_text(json.dumps(body,separators=(",",":")),encoding="utf-8")
xml=R/"source_data/config/animations/moves.xml"
assert sha(xml.read_bytes())=="9fdcce0387db79376ca8506663f1f6de76cd07568e142ff3a9c2596b8c645d14"
# Only exact unambiguous move+attack ID+edge list+literal XYZ entries are
# eligible. Preserve the native raw values; no guessed expression fallback.
variants=collections.defaultdict(list)
for m in ET.parse(xml).getroot().find("Moves"):
 name=m.get("Name","");clip=Path(m.get("FileName","")).stem.lower()
 if not name or not clip:continue
 for e in m.findall("./Intervals/Interval"):
  if e.get("Type")!="Attack":continue
  edges=[v.get("Name") for v in e.findall("./AttackingParts/Edge") if v.get("Name")]
  im=e.find("Impulse")
  if im is None or not edges:continue
  try:vals=[float(im.get(k,"0")) for k in "XYZ"]
  except ValueError:continue
  if not all(abs(v)<float("inf") for v in vals):continue
  variants[name+"|"+clip+"|"+e.get("ID","")].append(dict(edges=edges,impulse=vals))
attacks={k:v[0] for k,v in variants.items() if len(v)==1}
(R/"assets/data/original_contact_attacks.json").write_text(json.dumps(attacks,separators=(",",":")),encoding="utf-8")
(R/"src/original_edge_contact.rs").write_text(r'''//! Native XY collision kernel. Addresses are locked to the original ELF.
//! The returned first/second points preserve the native branch-dependent
//! output order, including the endpoint-copy branches.
use bevy::prelude::*;
use crate::combat_ccd::Segment;
use serde::Deserialize;
use std::{collections::BTreeMap,sync::OnceLock};
const EPS:f32=f32::from_bits(0x2edbe6ff);
#[derive(Clone,Copy,Debug,PartialEq)]
pub(crate) struct Pair{pub first:Vec2,pub second:Vec2}
#[derive(Clone,Copy,Debug,PartialEq)]
pub(crate) enum Result{Unsupported,Miss,Hit(Pair)}
fn between(v:f32,a:f32,b:f32)->bool{a<=v&&v<=b}
fn either(v:f32,a:f32,b:f32)->bool{between(v,a,b)||between(v,b,a)}
fn cross(a:Vec2,b:Vec2)->f32{a.x*b.y-a.y*b.x}
fn sq(v:Vec2)->f32{v.x*v.x+v.y*v.y}
fn near_zero(v:f32)->bool{v.abs()<EPS}
/// 0x312502c, ordered segment axes intersection, first B then A in
/// BIBFMPAIHAB's zero-radius case. The collinear branch is intentionally
/// not replaced by a conventional closest-point algorithm.
fn axis_intersection(a:Vec2,b:Vec2,c:Vec2,d:Vec2)->Option<Vec2>{
 let u=b-a;let v=d-c;let r=a-c;
 if (near_zero(u.x)&&near_zero(u.y))||(near_zero(v.x)&&near_zero(v.y)){return None}
 let mut den=cross(u,v);let n2=cross(u,r);let n1=cross(v,r);
 if near_zero(den){
  if !(near_zero(n1)&&near_zero(n2)){return None}
  if a.x.min(b.x)>c.x.max(d.x)||c.x.min(d.x)>a.x.max(b.x)||
     a.y.min(b.y)>c.y.max(d.y)||c.y.min(d.y)>a.y.max(b.y){return None}
  den=1.;
 }
 let t=n1/den;let s=n2/den;
 if between(t,0.,1.)&&between(s,0.,1.){Some(a+(b-a)*t)}else{None}
}
#[derive(Clone,Copy)]struct Line{normal:Vec2,c:f32}
impl Line{
 /// 0x3124c18: normalized line coefficients in XY.
 fn new(a:Vec2,b:Vec2)->Option<Self>{
  let d=(sq(a-b)).sqrt();if d==0.||!d.is_finite(){return None}
  let n=Vec2::new((a.y-b.y)/d,(b.x-a.x)/d);
  let c=-(n.x*a.x+n.y*a.y);Some(Self{normal:n,c})
 }
 fn signed(self,p:Vec2)->f32{(self.normal.x*p.x+self.normal.y*p.y)+self.c}
}
/// 0x31252d8: projection is retained even when the endpoint-circle
/// condition (rather than the segment-range condition) accepted the hit.
fn project(line:Line,p:Vec2,distance:f32,r:f32,a:Vec2,b:Vec2)->Option<Vec2>{
 if distance.abs()>r{return None}
 let out=p-line.normal*distance;
 if (either(out.x,a.x,b.x)&&either(out.y,a.y,b.y))||
     sq(p-a)<=r*r||sq(p-b)<=r*r{Some(out)}else{None}
}
fn reject(d0:f32,d1:f32,r:f32)->bool{d0.abs()>r&&d1.abs()>r&&d0*d1>=0.}
fn xy(p:Vec2)->Vec2{Vec2::new(p.x,-p.y)}
fn native(a:Segment,b:Segment)->Result{
 if !a.a.is_finite()||!a.b.is_finite()||!b.a.is_finite()||!b.b.is_finite()||
    !a.radius.is_finite()||!b.radius.is_finite()||a.radius<0.||b.radius<0.{return Result::Unsupported}
 // Native calculations use down-positive Y. Convert only at the API boundary.
 let (a0,a1,b0,b1)=(xy(a.a),xy(a.b),xy(b.a),xy(b.b));
 let r=a.radius+b.radius;
 let hit=|p:Vec2,q:Vec2|Result::Hit(Pair{first:xy(p),second:xy(q)});
 if near_zero(r){
  return axis_intersection(b0,b1,a0,a1).map_or(Result::Miss,|p|hit(p,p))
 }
 // Degenerate positive-radius inputs need the original cached-line state;
 // do not manufacture a normal or allow a division by zero.
 let Some(lb)=Line::new(b0,b1)else{return Result::Unsupported};
 let Some(la)=Line::new(a0,a1)else{return Result::Unsupported};
 let (da0,da1)=(lb.signed(a0),lb.signed(a1));
 if reject(da0,da1,r){return Result::Miss}
 let (db0,db1)=(la.signed(b0),la.signed(b1));
 if reject(db0,db1,r){return Result::Miss}
 if da0*da1<0.&&db0*db1<0.{
  let p=b0+(b1-b0)*(db0/(db0-db1));
  return hit(p,p)
 }
 if let Some(q)=project(lb,a0,da0,r,b0,b1){return hit(a0,q)}
 if let Some(q)=project(lb,a1,da1,r,b0,b1){return hit(a1,q)}
 // Native 0x3124fcc and 0x3125010 copy the accepted B endpoint
 // to both outputs, rather than returning the projection on A.
 if project(la,b0,db0,r,a0,a1).is_some(){return hit(b0,b0)}
 if project(la,b1,db1,r,a0,a1).is_some(){return hit(b1,b1)}
 Result::Miss
}
pub(crate) fn contact(a:Segment,b:Segment)->Result{native(a,b)}
/// 0x31b59dc computes the second interpolation from the SAME ordered
/// original node pair using (1-Margin2).
pub(crate) fn margin_points(a:Vec2,b:Vec2,m1:f32,m2:f32)->(Vec2,Vec2){
 (a+(b-a)*m1,a+(b-a)*(1.-m2))
}
#[derive(Deserialize)]pub(crate) struct Body{pub name:String,pub a:usize,pub b:usize,pub radius:f32,pub margin1:f32,pub margin2:f32,pub head:bool,pub legs:bool}
pub(crate) fn body()->&'static [Body]{
 static DB:OnceLock<Vec<Body>>=OnceLock::new();
 DB.get_or_init(||serde_json::from_str(include_str!("../assets/data/original_contact_body.json")).expect("original collision body"))
}
#[derive(Deserialize)]struct Attack{edges:Vec<String>,impulse:[f32;3]}
pub(crate) fn verified_attack(name:&str,clip:&str,id:&str,edges:&[String],impulse:[f32;3])->bool{
 static DB:OnceLock<BTreeMap<String,Attack>>=OnceLock::new();
 DB.get_or_init(||serde_json::from_str(include_str!("../assets/data/original_contact_attacks.json")).expect("original attack contacts"))
 .get(&format!("{name}|{clip}|{id}")).is_some_and(|s|s.edges==edges&&s.impulse==impulse)
}
/// 0x339becc: first multiply X by native direction, then multiply XYZ
/// componentwise by the attacker's vector at +0x408. No block/knockback
/// coefficient is introduced here. Scale is initialized/reset to (1,1,1)
/// by the original, but may be overridden by other native handlers.
pub(crate) fn impulse(raw:[f32;3],direction:f32,scale:Vec3)->Vec3{
 Vec3::new(raw[0]*direction,raw[1],raw[2])*scale
}
#[cfg(test)]mod tests{
 use super::*;
 fn s(a:[f32;2],b:[f32;2],r:f32)->Segment{Segment{a:Vec2::from_array(a),b:Vec2::from_array(b),radius:r}}
 #[test]fn exact_axis_and_two_points(){
  let a=s([-2.,0.],[2.,0.],0.);let b=s([0.,-2.],[0.,2.],0.);
  assert_eq!(contact(a,b),Result::Hit(Pair{first:Vec2::ZERO,second:Vec2::ZERO}));
  let a=s([0.,2.],[3.,2.],1.);let b=s([-10.,0.],[10.,0.],1.);
  assert_eq!(contact(a,b),Result::Hit(Pair{first:Vec2::new(0.,2.),second:Vec2::ZERO}));
  let a=s([0.,2.01],[3.,2.01],1.);
  assert_eq!(contact(a,b),Result::Miss);
 }
 #[test]fn reverse_endpoint_copy_and_degenerate_guard(){
  let a=s([-10.,0.],[10.,0.],1.);let b=s([0.,1.],[0.,5.],1.);
  assert_eq!(contact(a,b),Result::Hit(Pair{first:Vec2::new(0.,1.),second:Vec2::new(0.,1.)}));
  assert_eq!(contact(s([0.,0.],[0.,0.],1.),b),Result::Unsupported);
 }
 #[test]fn source_body_margins_and_impulse(){
  assert_eq!(body().len(),13);assert!(body().iter().any(|b|b.name=="EGroin"&&b.legs));
  assert_eq!(margin_points(Vec2::ZERO,Vec2::new(10.,20.),0.2,0.5),(Vec2::new(2.,4.),Vec2::new(5.,10.)));
  assert_eq!(impulse([245.,10.,3.],-1.,Vec3::new(2.,0.5,3.)),Vec3::new(-490.,5.,9.));
  let e=vec!["EForearm_2".to_string(),"EHand_2".to_string(),"EFingers_2".to_string()];
  assert!(verified_attack("HighPunch","high_punch","21",&e,[245.,0.,0.]));
  assert!(!verified_attack("HighPunch","high_punch","21",&e,[246.,0.,0.]));
 }
}
''',encoding="utf-8")
def edit(path,fn):
 p=R/path;s=p.read_text(encoding="utf-8");v=fn(s);assert v!=s,path;p.write_text(v,encoding="utf-8")
def rep(s,a,b):
 assert s.count(a)==1,(a[:120],s.count(a))
 return s.replace(a,b,1)
edit("src/lib.rs",lambda s:rep(s,"#[allow(dead_code)] mod original_event_dispatch;","#[allow(dead_code)] mod original_event_dispatch;\nmod original_edge_contact;"))
def phys(s):
 # Native endpoint construction replaces the equivalent but differently
 # rounded reverse lerp in the shared capsule factory.
 s=rep(s,"Capsule{a:world(a,p+(q-p)*e.margin1),b:world(a,q+(p-q)*e.margin2),radius:e.radius.max(0.),head}",
 "let (p,q)=crate::original_edge_contact::margin_points(p,q,e.margin1,e.margin2);Capsule{a:world(a,p),b:world(a,q),radius:e.radius.max(0.),head}")
 s=rep(s,"pub fn weapon_edge_name(name:&str)->bool",
 r'''/// Exact XML collision target subset. The eight non-collidable
 /// arm/finger helper targets are retained only in the legacy CCD path.
 pub(crate) fn native_body_regions(a:&Actor,f:&Frame)->Option<Vec<(Capsule,bool)>>{
  if a.armor_id=="BODY_GATEKEEPER"||a.motion.ragdoll.is_some()||
     crate::boss::flight(a)||crate::boss_geometry::active(a){return None}
  crate::original_edge_contact::body().iter().map(|e|{
   let p=Vec2::from_array(*f.points.get(e.a)?);let q=Vec2::from_array(*f.points.get(e.b)?);
   Some((capsule(a,p,q,Edge{radius:e.radius,margin1:e.margin1,margin2:e.margin2},e.head),e.legs))
  }).collect()
 }
 pub fn weapon_edge_name(name:&str)->bool''')
 # Use the verified vector preparation at the existing ragdoll entry.
 # This preserves the port's prior neutral-scale behavior; the downstream
 # native effect and modifier producers are explicitly NOT replaced.
 s=rep(s,"let vector=Vec3::new(dir*imp[0],imp[1],imp[2]);",
 "let vector=crate::original_edge_contact::impulse(imp,dir,Vec3::ONE);")
 return s
edit("src/physics.rs",phys)
def combat(s):
 # Fix actual build 48 E0616 in the cross-module test, not the test itself.
 s=rep(s,"hi:f32,attack:&'static physics::Attack,weapon:bool","hi:f32,pub(crate) attack:&'static physics::Attack,weapon:bool")
 s=rep(s,"pub targets:Vec<Target>,edges:BTreeMap","pub targets:Vec<Target>,native_targets:Option<Vec<Target>>,edges:BTreeMap")
 s=rep(s,"Snapshot{x:a.x,targets,edges,surface}",
 "let native_targets=physics::native_body_regions(a,&f).map(|v|v.into_iter().map(|(c,legs)|Target{shape:segment(c),head:c.head,legs}).collect());Snapshot{x:a.x,targets,native_targets,edges,surface}")
 s=rep(s,"/// Pre-separation and corrected trajectories are both considered,",
 r'''/// Native wrapper scans attack edges then eligible body edges, stopping
/// on the first successful pair. Outer Option distinguishes unsupported
/// mapping from a supported native miss. Do not fall back on a native miss.
fn native_named_contact(a:&Actor,w:&Window,ap:&Snapshot,bp:&Snapshot)->Option<Option<Candidate>>{
 if physics::native_event_index(a).is_none()||a.armor_id=="BODY_GATEKEEPER"||
    crate::boss::flight(a)||crate::boss_geometry::active(a){return None}
 let name=physics::source_move(a)?;
 if !crate::original_edge_contact::verified_attack(name,a.clip(),&w.attack.attack_id,&w.attack.edges,w.attack.impulse){return None}
 let targets=bp.native_targets.as_ref()?;
 if targets.is_empty()||w.attack.edges.is_empty()||w.attack.edges.iter().any(|n|!ap.edges.contains_key(n.as_str())){return None}
 for n in &w.attack.edges{
  let &(e,weapon)=ap.edges.get(n.as_str())?;
  for target in targets{
   match crate::original_edge_contact::contact(e,target.shape){
    crate::original_edge_contact::Result::Unsupported=>return None,
    crate::original_edge_contact::Result::Miss=>{},
    crate::original_edge_contact::Result::Hit(p)=>return Some(Some(Candidate{contact:Contact{t:1.,point:p.second},head:target.head,legs:target.legs,weapon,authored:true})),
   }
  }
 }
 Some(None)
}
/// Pre-separation and corrected trajectories are both considered,''')
 s=rep(s,"for w in windows{let mut best=contact(w,a0,ap,b0,bp);if let Some(c)=contact(w,a0,a1,b0,b1){pick(&mut best,c);}let Some(c)=best else{continue};let time=c.contact.t;",
 r'''for w in windows{
  let best=if let Some(native)=native_named_contact(a,w,ap,bp){native}else{
   let mut best=contact(w,a0,ap,b0,bp);if let Some(c)=contact(w,a0,a1,b0,b1){pick(&mut best,c);}best
  };let Some(c)=best else{continue};let time=c.contact.t;''')
 # Training adapter uses the same native contact and source move window.
 # The original dojo scene still needs a live Actor/BodyState lifecycle.
 s+=r'''
// Training targets share the original regular-attack contact kernel.
// This entry takes real source-verified combat snapshots and windows;
// activation in the live DojoScene is deliberately separate.
pub(crate) fn training_named_contact(
    a:&Actor,w:&Window,ap:&Snapshot,
    model:&crate::original_training_models::SourceModel,
    body:&crate::original_training_solver::BodyState,
    targets:&[crate::original_training_contact::TargetGeometry],
)->std::result::Result<Option<crate::original_training_contact::TargetHit>,crate::original_training_solver::SolveError>{
    use crate::original_training_contact as tr;
    use crate::original_training_solver::SolveError;
    if physics::native_event_index(a).is_none()||a.armor_id=="BODY_GATEKEEPER"||
        crate::boss::flight(a)||crate::boss_geometry::active(a){return Err(SolveError::Contact);}
    let name=physics::source_move(a).ok_or(SolveError::Contact)?;
    if !crate::original_edge_contact::verified_attack(name,a.clip(),&w.attack.attack_id,&w.attack.edges,w.attack.impulse){
        return Err(SolveError::Contact);
    }
    let edges:Vec<tr::Segment>=w.attack.edges.iter().map(|name|{
        let &(e,_weapon)=ap.edges.get(name.as_str()).ok_or(SolveError::Contact)?;
        Ok(tr::Segment{a:e.a.to_array(),b:e.b.to_array(),radius:e.radius})
    }).collect::<std::result::Result<_,SolveError>>()?;
    tr::scan(model,body,&edges,targets,|a,b|{
        let seg=|s:tr::Segment|crate::combat_ccd::Segment{a:Vec2::from_array(s.a),b:Vec2::from_array(s.b),radius:s.radius};
        match crate::original_edge_contact::contact(seg(a),seg(b)){
            crate::original_edge_contact::Result::Unsupported=>tr::PairResult::Unsupported,
            crate::original_edge_contact::Result::Miss=>tr::PairResult::Miss,
            crate::original_edge_contact::Result::Hit(p)=>tr::PairResult::Hit{first:p.first.to_array(),second:p.second.to_array()},
        }
    })
}
/// Reuse the same authored impulse preparation as ordinary combat. Caller
/// supplies the resolved native direction/scale, endpoint mask and damping list.
pub(crate) fn training_apply_named_contact(
    w:&Window,direction:f32,scale:Vec3,
    model:&crate::original_training_models::SourceModel,
    body:&mut crate::original_training_solver::BodyState,
    nodes:&[crate::original_training_solver::NodeRuntime],
    hit:crate::original_training_contact::TargetHit,skip:[bool;2],damping_nodes:&[usize],
)->std::result::Result<(),crate::original_training_solver::SolveError>{
    let impulse=crate::original_edge_contact::impulse(w.attack.impulse,direction,scale).to_array();
    crate::original_training_contact::apply(model,body,nodes,hit,impulse,skip,damping_nodes)
}

/// Runtime entry for a source-resolved special event against the actual
/// training bag. The caller retains the per-instance native hit gate;
/// no hidden actor, damage calculation or generic projectile shape.
pub(crate) fn training_bag_special<T:Copy+Eq>(
    bag:&mut crate::original_training_bag::Bag,
    gate:&mut crate::original_training_contact::ContactObjectGate<T>,
    target:Option<T>,segments:&[crate::original_training_contact::Segment],
    impulse:[f32;3],damping_nodes:&[usize],
)->std::result::Result<Option<crate::original_training_contact::TargetHit>,crate::original_training_solver::SolveError>{
    use crate::original_training_contact as tr;
    bag.contact_special_for_object(gate,target,segments,impulse,damping_nodes,|a,b|{
        let seg=|s:tr::Segment|crate::combat_ccd::Segment{a:Vec2::from_array(s.a),b:Vec2::from_array(s.b),radius:s.radius};
        match crate::original_edge_contact::contact(seg(a),seg(b)){
            crate::original_edge_contact::Result::Unsupported=>tr::PairResult::Unsupported,
            crate::original_edge_contact::Result::Miss=>tr::PairResult::Miss,
            crate::original_edge_contact::Result::Hit(p)=>tr::PairResult::Hit{first:p.first.to_array(),second:p.second.to_array()},
        }
    })
}
/// Bind source child-model identity to the same target-only contact
/// dispatcher; the producer supplies transformed edges and final impulse.
pub(crate) fn training_bag_magic<T:Copy+Eq>(
    bag:&mut crate::original_training_bag::Bag,
    gate:&mut crate::original_training_contact::ContactObjectGate<T>,
    target:Option<T>,subtype:&str,child:&str,attack_id:&str,raw_impulse:[f32;3],
    segments:&[crate::original_training_contact::Segment],
    impulse:[f32;3],damping_nodes:&[usize],
)->std::result::Result<Option<crate::original_training_contact::TargetHit>,crate::original_training_solver::SolveError>{
    use crate::original_training_solver::SolveError;
    let rule=crate::magic_casts::attack(subtype).ok_or(SolveError::Contact)?;
    if !crate::original_training_contact::magic_identity_matches(
        (&rule.child,&rule.attack_id,rule.impulse),(child,attack_id,raw_impulse)){
        return Err(SolveError::Contact);
    }
    training_bag_special(bag,gate,target,segments,impulse,damping_nodes)
}

// Reuse the exact existing native collision kernel for already resolved
// projectile/child-model edge events. Actual original dispatch, hit lifetime,
// target eligibility and special impulse modifiers remain caller-owned.
pub(crate) fn training_special_edges(
    model:&crate::original_training_models::SourceModel,
    body:&mut crate::original_training_solver::BodyState,
    nodes:&[crate::original_training_solver::NodeRuntime],
    targets:&[crate::original_training_contact::TargetGeometry],
    event:crate::original_training_contact::ResolvedSpecial<'_>,
)->std::result::Result<Option<crate::original_training_contact::TargetHit>,crate::original_training_solver::SolveError>{
    use crate::original_training_contact as tr;
    tr::apply_special(model,body,nodes,targets,event,|a,b|{
        let seg=|s:tr::Segment|crate::combat_ccd::Segment{a:Vec2::from_array(s.a),b:Vec2::from_array(s.b),radius:s.radius};
        match crate::original_edge_contact::contact(seg(a),seg(b)){
            crate::original_edge_contact::Result::Unsupported=>tr::PairResult::Unsupported,
            crate::original_edge_contact::Result::Miss=>tr::PairResult::Miss,
            crate::original_edge_contact::Result::Hit(p)=>tr::PairResult::Hit{first:p.first.to_array(),second:p.second.to_array()},
        }
    })
}
/// Source magic identity is checked before accepting an already resolved
/// special edge event. Raw source impulse is not treated as final impulse.
pub(crate) fn training_magic_edges(
    subtype:&str,child:&str,attack_id:&str,raw_impulse:[f32;3],
    model:&crate::original_training_models::SourceModel,
    body:&mut crate::original_training_solver::BodyState,
    nodes:&[crate::original_training_solver::NodeRuntime],
    targets:&[crate::original_training_contact::TargetGeometry],
    event:crate::original_training_contact::ResolvedSpecial<'_>,
)->std::result::Result<Option<crate::original_training_contact::TargetHit>,crate::original_training_solver::SolveError>{
    use crate::original_training_solver::SolveError;
    let rule=crate::magic_casts::attack(subtype).ok_or(SolveError::Contact)?;
    if !crate::original_training_contact::magic_identity_matches(
        (&rule.child,&rule.attack_id,rule.impulse),(child,attack_id,raw_impulse)){
        return Err(SolveError::Contact);
    }
    training_special_edges(model,body,nodes,targets,event)
}

/// Experimental bag binding uses only verified named windows, their source
/// impulse and original target geometry. The bag-specific modifier and
/// hit damping list remain unresolved; no damage or invisible target.
pub(crate) fn training_bag_contacts(a:&mut Actor,bag:&mut crate::original_training_bag::Bag,lib:&Library){
 let model=bag.skeleton();
 let windows=windows(a,true);let snap=snapshot(a,lib,&windows);
 for w in &windows{
  let Some(targets)=bag.targets.as_ref()else{return};
  let Ok(Some(hit))=training_named_contact(a,w,&snap,model,&bag.body,targets)else{continue};
  let impulse=crate::original_edge_contact::impulse(w.attack.impulse,a.facing,Vec3::ONE).to_array();
  if bag.apply_resolved_contact(hit,impulse,&[]).is_ok(){
   a.anim.hit_mask|=1u64<<w.index;a.anim.connected=true;
  }
 }
}

'''
 return s
edit("src/combat.rs",combat)
report={"native_sha256":SHA,"direct_region_verification":direct,
 "native_regions":[{"va":hex(a),"length":hex(n),"sha256":h} for a,n,h in regions],
 "standard_collidable_body_edges":body,"verified_literal_attack_records":len(attacks),
 "original_contact":"IINCCLPPDFL.BIBFMPAIHAB; XY, exact epsilon, summed radii, signed line distances, ordered projections, branch-specific contact point pair",
 "call_chain":["HPDIKFPFIEI.IHENFABHEGL 0x339f750","LOBGICHDANH.NAKIMBDKMKM 0x306d854","LOBGICHDANH.HBIOLBOACFP 0x306d380","IINCCLPPDFL.BIBFMPAIHAB 0x3124d28","HPDIKFPFIEI hit registration 0x339becc -> 0x339c008"],
 "impulse_preparation":"raw XYZ, X times source facing, then componentwise scale at actor+0x408; original reset/initial vector (1,1,1)",
 "live_scope":"supported native regular reported-index attacks with exact XML move/clip/attack ID/ordered edges/raw impulse, current pre-separation source edge snapshots and original 13 collidable body edges; existing CCD for unsupported mappings; no CCD on supported native miss",
 "build48_fix":"combat::Window.attack is crate-visible for the existing runtime event test (E0616)",
 "limitations":["Native frame scheduling and target/edge order beyond standard XML rig not established","Native cached line state for positive radius degenerate segments not restored","Native impact multipliers beyond default, blocked/standing push factors, hit-induced ragdoll mass distribution and solver integration remain unresolved","Existing hit mask, special/weapon mesh and projectile paths remain; no native-vs-port device comparison","CI pending"]}
(R/"analysis/native_edge_contact_report.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
print("Native named contact:",len(body),"collidable source targets;",len(attacks),"unambiguous literal attacks; build 48 test visibility fixed")
