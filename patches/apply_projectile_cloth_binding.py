#!/usr/bin/env python3
"""Bind original cloth topology to per-shot state, after the other overlays.

The attachment coordinates are evaluated from the named native pose buffer
when one exists. No rest-pose substitution or guessed cloth solver settings.
"""
from pathlib import Path
import re

root = Path.cwd()
p = root / "src/special.rs"
s = p.read_text(encoding="utf-8")

def once(old, new):
    global s
    if s.count(old) != 1:
        raise RuntimeError("projectile cloth binding anchor mismatch: " + old)
    s = s.replace(old, new, 1)

once("pub(crate) home_named_projectile_entry:Option<HomeNamedProjectileEntry>,",
     "pub(crate) home_named_projectile_entry:Option<HomeNamedProjectileEntry>,projectile_cloth:Option<ProjectileClothBinding>,")
# Both original constructors and any additional struct literal carrying the
# existing native entry field must initialize the new per-shot state.
s, count = re.subn(r"home_named_projectile_entry:\s*None\s*,",
                    "home_named_projectile_entry:None,projectile_cloth:None,", s)
if count < 2:
    raise RuntimeError("missing projectile constructors")
once("next.home_named_projectile_entry=None;", "next.home_named_projectile_entry=None;next.projectile_cloth=None;")
once("s.x+=s.speed;}}if s.magic", "s.x+=s.speed;}}sync_projectile_cloth(s);if s.magic")

s += r'''
// The topology belongs to the individual Shot, not to the render clock.
// The XML local indices are deliberately not called native frame indices.
#[derive(Debug,serde::Deserialize)]
struct ProjectileClothGraph{
 binding:ProjectileClothSlots,
}
#[derive(Debug,serde::Deserialize)]
struct ProjectileClothSlots{
 rig_order:Vec<String>,
 local_order:Vec<String>,
 anchor_terms:std::collections::BTreeMap<String,Vec<(usize,f32)>>,
 edge_slots:Vec<[usize;2]>,
 figure_slots:Vec<[usize;3]>,
}
#[derive(Clone,Debug)]
struct ProjectileClothBinding{
 graph:&'static ProjectileClothGraph,
 // Current and previous world XYZ, from the actual named native buffer.
 // None means the producer has not yet supplied a complete native pose.
 anchors:Option<std::collections::BTreeMap<String,([f32;3],[f32;3])>>,
}
fn projectile_cloth_graph(id:&str)->Option<&'static ProjectileClothGraph>{
 static DB:std::sync::OnceLock<std::collections::BTreeMap<String,ProjectileClothGraph>>=std::sync::OnceLock::new();
 DB.get_or_init(||serde_json::from_str(include_str!("../assets/data/shop_ranged_cloth_graphs.json")).expect("original projectile cloth graph")).get(id)
}
fn projectile_cloth_anchors(
 graph:&ProjectileClothGraph, mut sample:impl FnMut(&str)->Option<([f32;3],[f32;3])>,
)->Option<std::collections::BTreeMap<String,([f32;3],[f32;3])>>{
 let mut result=std::collections::BTreeMap::new();
 for (name,terms) in &graph.binding.anchor_terms{
  let mut current=[0.;3];let mut previous=[0.;3];
  for &(slot,w) in terms{
   let (a,b)=sample(graph.binding.rig_order.get(slot)?.as_str())?;
   if !w.is_finite()||!a.iter().chain(&b).all(|v|v.is_finite()){return None;}
   for k in 0..3{current[k]+=a[k]*w;previous[k]+=b[k]*w;}
  }
  if terms.is_empty()||!current.iter().chain(&previous).all(|v|v.is_finite()){return None;}
  result.insert(name.clone(),(current,previous));
 }
 Some(result)
}
fn sync_projectile_cloth(s:&mut Shot){
 if s.magic||s.delay!=0{s.projectile_cloth=None;return;}
 let Some(graph)=projectile_cloth_graph(&s.ranged_id)else{s.projectile_cloth=None;return;};
 let anchors=s.home_native_interval.as_ref().and_then(|interval|{
  projectile_cloth_anchors(graph,|name|{
   let mut indices=interval.order.iter().enumerate().filter(|(_,n)|**n==name);
   let (i,_)=indices.next()?;
   if indices.next().is_some(){return None;}
   let node=interval.state().nodes.get(i)?;
   Some((node.current.to_array(),node.previous.to_array()))
  })
 });
 s.projectile_cloth=Some(ProjectileClothBinding{graph,anchors});
}
#[cfg(test)]
mod projectile_cloth_binding_tests{
 use super::*;
 #[test]fn beast_axes_anchors_use_both_native_fields_in_source_order(){
  let graph=projectile_cloth_graph("RANGED_BEAST_AXES").unwrap();
  assert_eq!(graph.binding.local_order.len(),10);
  assert_eq!(graph.binding.edge_slots.len(),99);
  assert_eq!(graph.binding.figure_slots.len(),8);
  let sample=|name:&str|{
   let i=graph.binding.rig_order.iter().position(|n|n==name)? as f32;
   Some(([i,2.*i,3.*i],[10.+i,-i,7.+i]))
  };
  let result=projectile_cloth_anchors(graph,sample).unwrap();
  assert_eq!(result.len(),2);
  for (name,terms) in &graph.binding.anchor_terms{
   let mut expected=([0.;3],[0.;3]);
   for &(i,w) in terms{
    let (a,b)=sample(&graph.binding.rig_order[i]).unwrap();
    for k in 0..3{expected.0[k]+=a[k]*w;expected.1[k]+=b[k]*w;}
   }
   assert_eq!(result[name],expected);
   assert_ne!(expected.0,expected.1);
  }
  assert!(projectile_cloth_anchors(graph,|_|None).is_none());
 }
 #[test]fn real_shot_owns_source_graph_without_inventing_native_pose(){
  let mut actor=crate::core::Actor::new(0.,1.,crate::inventory::Weapon::Fists);
  actor.ranged_id="RANGED_BEAST_AXES".into();
  let mut s=shot(0,&actor,0.,false,None);
  assert!(s.projectile_cloth.is_none());
  s.delay=0;
  sync_projectile_cloth(&mut s);
  let binding=s.projectile_cloth.as_ref().unwrap();
  assert_eq!(binding.graph.binding.edge_slots.len(),99);
  assert!(binding.anchors.is_none());
  s.magic=true;
  sync_projectile_cloth(&mut s);
  assert!(s.projectile_cloth.is_none());
 }
}
'''
p.write_text(s, encoding="utf-8")
print("RF_PROJECTILE_CLOTH_BINDING source graph attached to Shot; native pose and solver settings required")
