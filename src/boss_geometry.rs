//! Source-defined extended skeleton and mine geometry, shared by rendering and CCD.
use crate::{assets::Frame,core::Actor,equipment::Geometry,combat_ccd::Segment};
use bevy::prelude::*;
use serde::Deserialize;
use std::{collections::BTreeMap,sync::OnceLock};
#[derive(Deserialize)]struct Track{geometry:Geometry,frames:Vec<Vec<[f32;2]>>,edges:BTreeMap<String,f32>}
fn tracks()->&'static BTreeMap<String,Track>{static DATA:OnceLock<BTreeMap<String,Track>>=OnceLock::new();DATA.get_or_init(||serde_json::from_str(include_str!("../assets/data/boss191_extended.json")).expect("extended boss geometry"))}
fn sample(t:&Track,frame:f32)->Frame{let frame=frame.clamp(0.,(t.frames.len()-1) as f32);let i=frame.floor() as usize;let j=(i+1).min(t.frames.len()-1);let k=frame-i as f32;let points=t.frames[i].iter().zip(&t.frames[j]).map(|(a,b)|Vec2::from_array(*a).lerp(Vec2::from_array(*b),k).to_array()).collect();Frame{page:0,rect:[0.;4],offset:[0.;2],size:[0.;2],points}}
fn key(a:&Actor)->Option<&'static str>{match crate::boss191::source(a)?{"HoaxenSpikeStrikePlayer"=>Some("hoaxen"),"DirectorHoaxenSpikeStrikePlayer"=>Some("director"),_=>None}}
pub fn active(a:&Actor)->bool{key(a).is_some()}
fn pose(a:&Actor,base:&Frame,tick:f32)->Option<(&'static Track,Frame)>{let t=tracks().get(key(a)?)?;let mut f=sample(t,tick*0.5);if base.points.len()<67{return None;}f.points[..67].copy_from_slice(&base.points[..67]);Some((t,f))}
pub fn edge(a:&Actor,base:&Frame,name:&str)->Option<crate::physics::Capsule>{let (t,f)=pose(a,base,crate::physics::sample_tick(a))?;let radius=*t.edges.get(name)?;let (p,q)=t.geometry.edge(name,&f)?;let world=|p:Vec2|Vec2::new(a.x+a.facing*p.x,p.y+a.motion.elevation);Some(crate::physics::Capsule{a:world(p),b:world(q),radius,head:false})}
pub fn append(a:&Actor,base:&Frame,tick:f32,out:&mut Vec<[f32;3]>){if let Some((t,mut f))=pose(a,base,tick){for p in &mut f.points[67..]{p[1]+=a.motion.elevation;}t.geometry.append(&f,out);}}
fn mine_frame(age:f32)->(&'static Track,Frame){let t=&tracks()["mine"];(t,sample(t,2.+age.max(0.)*0.5))}
pub fn mine_edge(x:f32,facing:f32,age:f32)->Segment{let (t,f)=mine_frame(age);let (p,q)=t.geometry.edge("Mine-Edge1",&f).expect("source mine edge");let world=|v:Vec2|Vec2::new(x+v.x*facing,v.y);Segment{a:world(p),b:world(q),radius:t.edges["Mine-Edge1"]}}
pub fn mine_mesh(age:f32)->Vec<[f32;3]>{let (t,f)=mine_frame(age);let mut v=vec![];t.geometry.append(&f,&mut v);v}
#[cfg(test)]mod tests{use super::*;#[test]fn mine_rig_has_exact_mesh_and_contact(){assert_eq!(mine_mesh(0.).len(),300);assert_eq!(mine_mesh(44.).len(),300);let p=mine_edge(0.,1.,44.);let q=mine_edge(0.,-1.,44.);assert_eq!(p.a.x,-q.a.x);assert_eq!(p.b.y,q.b.y);assert!(p.a.is_finite()&&p.b.is_finite());}}
