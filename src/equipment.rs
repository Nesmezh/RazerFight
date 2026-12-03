//! Original XML-derived geometry and movement dispatch. Anchor order is from the recovered 67-node rig; free cloth/chain nodes use approximate bindings.
use bevy::prelude::*;
use serde::Deserialize;
use std::{collections::BTreeMap,sync::OnceLock};
use crate::{animation::Move,assets::{Clip,Frame,ClipDb},core::Actor,inventory::Weapon};
#[derive(Deserialize,Debug)]pub struct Item{#[serde(default)] pub kind:String,pub model:String,pub subtype:String,pub renderable:bool,pub figures:usize,pub total_figures:usize}
#[derive(Deserialize,Debug)]pub struct Interval{pub start:usize,pub end:usize,pub damage:f32,pub edges:Vec<String>}
#[derive(Deserialize,Debug)]pub struct Motion{pub name:String,pub clip:String,pub intervals:Vec<Interval>}
#[derive(Deserialize,Debug)]pub struct Geometry{vertices:Vec<Vec<(usize,f32)>>,triangles:Vec<[usize;3]>,capsules:Vec<(usize,usize,f32,f32,f32,f32)>,edges:BTreeMap<String,[usize;2]>}
#[derive(Deserialize,Debug)]pub struct RangedModel{pub file:String,pub size:[f32;2]}
fn items()->&'static BTreeMap<String,Item>{static DB:OnceLock<BTreeMap<String,Item>>=OnceLock::new();DB.get_or_init(||serde_json::from_str(include_str!("../assets/equipment/items.json")).expect("equipment items"))}
fn motions()->&'static BTreeMap<String,BTreeMap<String,Motion>>{static DB:OnceLock<BTreeMap<String,BTreeMap<String,Motion>>>=OnceLock::new();DB.get_or_init(||serde_json::from_str(include_str!("../assets/equipment/moves.json")).expect("equipment moves"))}
fn geometries()->&'static BTreeMap<String,Geometry>{static DB:OnceLock<BTreeMap<String,Geometry>>=OnceLock::new();DB.get_or_init(||serde_json::from_str(include_str!("../assets/equipment/geometry.json")).expect("equipment geometry"))}
pub fn item(id:&str)->Option<&'static Item>{items().get(id)}
pub fn model(id:&str)->Option<&'static Geometry>{let i=item(id)?;if !i.renderable{return None}geometries().get(&i.model)}
fn ranged_by_model(model:&str)->Option<&'static RangedModel>{static DB:OnceLock<BTreeMap<String,RangedModel>>=OnceLock::new();let db=DB.get_or_init(||serde_json::from_str(include_str!("../assets/equipment/ranged.json")).expect("ranged geometry"));db.get(model)}
pub fn ranged(id:&str)->Option<&'static RangedModel>{ranged_by_model(&item(id)?.model)}
pub fn static_model(id:&str)->Option<&'static RangedModel>{static DB:OnceLock<BTreeMap<String,RangedModel>>=OnceLock::new();DB.get_or_init(||serde_json::from_str(include_str!("../assets/equipment/static_objects.json")).expect("static models")).get(&item(id)?.model)}
pub fn missile(id:&str)->Option<&'static RangedModel>{if item(id)?.subtype=="Crossbow"{ranged_by_model("mdl_sff_ranged_pirate_crossbow_arrow")}else{ranged(id)}}
pub fn family(a:&Actor)->&str{if !a.weapon.armed(){"Fists"}else{let family=item(&a.weapon_id).map(|i|i.subtype.as_str()).filter(|s|!s.is_empty()).unwrap_or("Katana");
 // The two ChineseSwords items share mdl_weapon_hermit_swords. The source
 // ChineseSwordsSuperSlash and basic Sai attacks lock the HermitSwords subtype.
 if family=="ChineseSwords"{"HermitSwords"}else{family}}}
fn action_key(m:Move)->Option<&'static str>{Some(match m{Move::Idle=>"Idle",Move::Forward=>"Forward",Move::Back=>"Back",Move::Punch=>"Punch",Move::Heavy=>"Heavy",Move::Upper=>"Upper",Move::Low=>"Low",Move::Spin=>"Spin",Move::Double=>"Double",Move::Super=>"Super",_=>return None})}
pub fn motion(a:&Actor,m:Move)->Option<&'static Motion>{if m==Move::Ranged{let key=format!("Ranged:{}",item(&a.ranged_id)?.subtype);return motions().get(&key)?.get("Ranged")}motions().get(family(a))?.get(action_key(m)?)}
pub fn resolve(a:&Actor,m:Move)->Move{if !m.weapon_attack()||motion(a,m).is_some(){return m}if motion(a,Move::Punch).is_some(){Move::Punch}else if motion(a,Move::Heavy).is_some(){Move::Heavy}else if motion(a,Move::Super).is_some(){Move::Super}else{Move::Punch}}
pub fn base_weapon(a:&Actor)->Weapon{if a.weapon==Weapon::Katana{Weapon::Katana}else{Weapon::Fists}}
pub fn weapon_model(a:&Actor)->Option<&'static Geometry>{if !a.weapon.armed(){return None}if a.weapon_id.is_empty()&&a.weapon==Weapon::Katana{geometries().get("mdl_weapon_cool_katana")}else{model(&a.weapon_id)}}
pub fn body_model(a:&Actor)->&'static Geometry{model(&a.armor_id).unwrap_or(&geometries()["body"])}
pub fn body_visible(a:&Actor)->bool{a.armor_id!="BODY_INVISIBLE"}
pub fn head_visible(a:&Actor)->bool{a.helm_id!="HEAD_INVISIBLE"}
pub fn head_model(a:&Actor)->&'static Geometry{model(&a.helm_id).unwrap_or(&geometries()["head"])}
/// Match the exact geometry selected by the render path, including fallback body/head.
pub fn model_keys(a:&Actor)->[Option<&'static str>;3]{
 let body=if body_visible(a){Some(item(&a.armor_id).filter(|i|i.renderable&&geometries().contains_key(&i.model)).map(|i|i.model.as_str()).unwrap_or("body"))}else{None};
 let head=if head_visible(a){Some(item(&a.helm_id).filter(|i|i.renderable&&geometries().contains_key(&i.model)).map(|i|i.model.as_str()).unwrap_or("head"))}else{None};
 let weapon=if a.weapon.armed(){if a.weapon_id.is_empty()&&a.weapon==Weapon::Katana{Some("mdl_weapon_cool_katana")}else{item(&a.weapon_id).filter(|i|i.renderable&&geometries().contains_key(&i.model)).map(|i|i.model.as_str())}}else{None};[body,head,weapon]
}
impl Geometry{
 pub fn point(&self,i:usize,f:&Frame)->Option<Vec2>{let mut p=Vec2::ZERO;for &(j,w) in self.vertices.get(i)?{p+=Vec2::from_array(*f.points.get(j)?)*w;}if p.is_finite(){Some(p)}else{None}}
 pub fn edge(&self,name:&str,f:&Frame)->Option<(Vec2,Vec2)>{let &[a,b]=self.edges.get(name)?;Some((self.point(a,f)?,self.point(b,f)?))}
 pub fn edge_indices(&self,name:&str)->Option<[usize;2]>{self.edges.get(name).copied()}
 /// Conservative local bounds for AI prediction, not damage collision.
 pub(crate) fn local_bounds(&self,f:&Frame)->Option<(Vec2,Vec2)>{let v:Vec<_>=(0..self.vertices.len()).map(|i|self.point(i,f)).collect();let mut lo=Vec2::splat(f32::INFINITY);let mut hi=Vec2::splat(f32::NEG_INFINITY);for t in &self.triangles{for &i in t{if let Some(p)=v[i]{lo=lo.min(p);hi=hi.max(p);}}}for &(a,b,m1,m2,r1,r2) in &self.capsules{if let (Some(a),Some(b))=(v[a],v[b]){let p=a+(b-a)*m1;let q=b+(a-b)*m2;let r=Vec2::splat(r1.max(r2).max(0.));lo=lo.min(p.min(q)-r);hi=hi.max(p.max(q)+r);}}(lo.is_finite()&&hi.is_finite()&&lo.cmple(hi).all()).then_some((lo,hi))}
 /// Reconstruct rendered surfaces from the 3D source pose. This path does not
 /// change append_flex, weapon_surface, hit detection or physics.
 pub(crate) fn append_surface(&self,pose:&crate::transition::Pose,out:&mut crate::surface_normals::Surface,flex:Option<&crate::flex::State>,x:f32,facing:f32,alpha:f32){
  let z0=pose[18].z;
  let local=|p:Vec3|Vec3::new((p.x-x)*facing,p.y,p.z-z0);
  let v:Vec<Option<Vec3>>=self.vertices.iter().enumerate().map(|(i,w)|{
   let p=flex.and_then(|s|s.vertex(i,alpha)).filter(|p|p.is_finite()).map(local).unwrap_or_else(||w.iter().fold(Vec3::ZERO,|a,&(j,k)|a+local(pose[j])*k));
   p.is_finite().then_some(p)
  }).collect();
  out.triangles(&v,&self.triangles);
  for &(a,b,m1,m2,r1,r2) in &self.capsules{if let (Some(a),Some(b))=(v[a],v[b]){out.capsule(a.lerp(b,m1),b.lerp(a,m2),r1,r2);}}
 }
 pub fn append(&self,f:&Frame,out:&mut Vec<[f32;3]>){self.append_flex(f,out,None,0.,1.,1.);}
 pub fn append_flex(&self,f:&Frame,out:&mut Vec<[f32;3]>,flex:Option<&crate::flex::State>,x:f32,facing:f32,alpha:f32){let v:Vec<_>=(0..self.vertices.len()).map(|i|flex.and_then(|s|s.vertex(i,alpha)).map(|p|Vec2::new((p.x-x)*facing,p.y)).or_else(||self.point(i,f))).collect();
  fn tri(out:&mut Vec<[f32;3]>,a:Vec2,b:Vec2,c:Vec2){if a.is_finite()&&b.is_finite()&&c.is_finite(){out.extend([[a.x,a.y,0.],[b.x,b.y,0.],[c.x,c.y,0.]]);}}
  for &[a,b,c] in &self.triangles{if let (Some(a),Some(b),Some(c))=(v[a],v[b],v[c]){tri(out,a,b,c);}}
  for &(a,b,m1,m2,r1,r2) in &self.capsules{let (Some(a),Some(b))=(v[a],v[b])else{continue};let p=a+(b-a)*m1;let q=b+(a-b)*m2;let d=q-p;let n=Vec2::new(-d.y,d.x).normalize_or_zero();tri(out,p+n*r1,q+n*r2,q-n*r2);tri(out,p+n*r1,q-n*r2,p-n*r1);for (c,r) in [(p,r1),(q,r2)]{for i in 0..12{let t=i as f32*std::f32::consts::TAU/12.;let u=(i+1) as f32*std::f32::consts::TAU/12.;tri(out,c,c+Vec2::new(t.cos(),t.sin())*r,c+Vec2::new(u.cos(),u.sin())*r);}}}
 }
}
/// The same triangles as the actual rendered weapon (including tapered capsules,
/// free chain vertices and both hands); no arbitrary distance-based hitbox.
pub fn weapon_surface(a:&Actor,lib:&crate::assets::Library)->Vec<[Vec2;3]>{
 let Some(w)=weapon_model(a)else{return vec![]};let p=crate::physics::current_world(a,lib);let x=p[18].x;let frame=crate::ragdoll::frame(&p,x,a.facing);let mut vertices=vec![];
 let key=model_keys(a)[2];let flex=a.motion.flex.weapon.as_ref().filter(|s|key.is_some_and(|k|s.matches_key(k)));w.append_flex(&frame,&mut vertices,flex,x,a.facing,1.);
 vertices.chunks_exact(3).map(|t|std::array::from_fn(|i|Vec2::new(x+a.facing*t[i][0],t[i][1]))).collect()
}
pub fn add_clips(db:&mut ClipDb){let index:BTreeMap<String,usize>=serde_json::from_str(include_str!("../assets/equipment/motion_index.json")).expect("motion index");let b=include_bytes!("../assets/equipment/motion.bin");for (name,mut p) in index{let n=u32::from_le_bytes(b[p..p+4].try_into().unwrap()) as usize;p+=4;let mut frames=Vec::with_capacity(n);for _ in 0..n{let count=u16::from_le_bytes(b[p..p+2].try_into().unwrap()) as usize;p+=2;let mut points=Vec::with_capacity(count);for _ in 0..count{let x=f32::from_le_bytes(b[p..p+4].try_into().unwrap());let y=f32::from_le_bytes(b[p+4..p+8].try_into().unwrap());p+=8;points.push([x,y]);}frames.push(Frame{page:0,rect:[0.;4],offset:[0.;2],size:[0.;2],points});}db.clips.insert(name,Clip{fps:30.,frames});}}
pub fn equip(a:&mut Actor,weapon:String,armor:String,helm:String,ranged_id:String){a.weapon_id=weapon;a.armor_id=armor;a.helm_id=helm;a.ranged_id=ranged_id;a.weapon=if item(&a.weapon_id).is_some_and(|i|i.subtype!="Fists"&&!i.subtype.is_empty()){Weapon::Other}else{Weapon::Fists};}
pub fn visual_status(id:&str)->&'static str{match id{"Fists"|"NoRanged"|"BODY_INVISIBLE"|"HEAD_INVISIBLE"=>"intentional_empty","WEAPON_SHADOW_SF3"|"BlasterBullet"|"BlasterRedBullet"|"SkeletonCircularSaw"|"SkeletonTonfa"=>"source_has_no_model","PunchingBag"|"Anniversary10ThPunchingBag"=>"static_model_no_physics","MAGIC_MINE"=>"special_model_not_rigged",_=>if item(id).is_some_and(|i|i.renderable){"geometry"}else{"unresolved"}}}
pub fn note(a:&Actor)->String{let mut missing=Vec::new();for (slot,id) in [("weapon",&a.weapon_id),("helm",&a.helm_id),("armor",&a.armor_id),("ranged",&a.ranged_id)]{if id.is_empty()||matches!(id.as_str(),"Fists"|"BODY_INVISIBLE"|"HEAD_INVISIBLE"|"NoRanged"){continue}if let Some(i)=item(id){if !i.renderable{missing.push(format!("{slot}: {}",visual_status(id)));}else if slot!="ranged"&&i.figures<i.total_figures{missing.push(format!("{slot}: partial geometry"));}}else{missing.push(format!("{slot}: unknown item"));}}if a.weapon.armed()&&motion(a,Move::Punch).is_none(){missing.push("basic move unavailable".into());}missing.join(" / ")}
#[cfg(test)]mod tests{use super::*;#[test]fn original_equipment(){assert!(item("WPN_ITU_IPRAXHIM_MADE").unwrap().renderable);assert!(motions()["LaidoKatana"].contains_key("Punch"));assert!(ranged("RANGED_C2_Z5_DRAGON_BOOMERANG").is_some());assert!(!geometries()["body"].triangles.is_empty()||!geometries()["body"].capsules.is_empty());}}

#[derive(Deserialize)]struct Rig{nodes:Vec<String>,edges:BTreeMap<String,[String;2]>}
pub fn rig_edge(name:&str,f:&Frame)->Option<(Vec2,Vec2)>{static R:OnceLock<Rig>=OnceLock::new();let r=R.get_or_init(||serde_json::from_str(include_str!("../assets/equipment/skeleton.json")).expect("rig"));let [a,b]=r.edges.get(name)?;let i=r.nodes.iter().position(|n|n==a)?;let j=r.nodes.iter().position(|n|n==b)?;Some((Vec2::from_array(*f.points.get(i)?),Vec2::from_array(*f.points.get(j)?)))}

pub(crate) fn flex_geometry(key:&str)->Option<(&'static [Vec<(usize,f32)>],&'static [[usize;3]])>{let g=geometries().get(key)?;Some((&g.vertices,&g.triangles))}

pub(crate) fn is_weapon_model(key:&str)->bool{items().values().any(|i|i.kind=="Weapon"&&i.model==key)}
