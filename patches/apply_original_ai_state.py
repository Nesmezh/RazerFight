#!/usr/bin/env python3
"""Bind verified native AI index and spatial equations to source skeletal data.
No activation in ai::choose before the native clock and revision are verified."""
import collections, hashlib, json, os
import xml.etree.ElementTree as ET
from pathlib import Path
R=Path(os.environ.get("PROJECT_DIR",".")).resolve()
source=R/"source_data/config/animations/moves.xml"
source_hash=hashlib.sha256(source.read_bytes()).hexdigest()
assert source_hash=="9fdcce0387db79376ca8506663f1f6de76cd07568e142ff3a9c2596b8c645d14"
variants=collections.defaultdict(set)
excluded=collections.Counter()
for m in ET.parse(source).getroot().find("Moves"):
 name=m.get("Name");clip=Path(m.get("FileName","")).stem.lower()
 if not name or not clip:excluded["no_identity"]+=1;continue
 first=m.get("FirstFrame");mid=m.get("MidFrames")
 if first is None or mid is None:excluded["missing"]+=1;continue
 try:first=int(first);mid=int(mid)
 except ValueError:excluded["noninteger"]+=1;continue
 if first<1 or mid<0:excluded["invalid"]+=1;continue
 variants[name+"|"+clip].add((first,mid))
clock={k:{"first_frame":next(iter(v))[0],"midframes":next(iter(v))[1]} for k,v in sorted(variants.items()) if len(v)==1}
assert len(clock)==1481 and sum(len(v)>1 for v in variants.values())==1
assert clock["SwordsDoubleSlash|swords_double_slash"]=={"first_frame":2,"midframes":2}
rig=json.loads((R/"assets/equipment/ragdoll.json").read_text())
nodes=[n["name"] for n in rig["nodes"]]
assert len(nodes)==67 and [nodes.index(n) for n in ("NPivot","NHeel_2","NHeel_1")]==[18,30,31]
(R/"assets/data/original_ai_animation_clock.json").write_text(json.dumps(clock,separators=(",",":")),encoding="utf-8")
(R/"src/original_ai_state.rs").write_text(r'''//! Original native animation index conversion and spatial predicates.
//! Reference IL2CPP: XML parser 0x33474d8..0x334758c, inverse 0x33f19a4,
//! interval-end 0x33ee428, pivot ordering 0x302b7f0, boundary 0x302b584,
//! delayed candidate scan 0x302a2a4..0x302a500.
//! The existing Rust animation clock has a different convention. Do not equate
//! its tick counter with the native index until the playback loop is recovered.
use std::{collections::BTreeMap,sync::OnceLock};
use serde::Deserialize;
use crate::{core::Actor,assets::Library,transition::Pose,original_ai_outcome as out,original_ai_shift as shifts};
#[derive(Clone,Copy,Debug,Deserialize,PartialEq,Eq)]
pub(crate) struct ClockSpec{pub first_frame:i32,pub midframes:i32}
fn clock_specs()->&'static BTreeMap<String,ClockSpec>{
 static DB:OnceLock<BTreeMap<String,ClockSpec>>=OnceLock::new();
 DB.get_or_init(||serde_json::from_str(include_str!("../assets/data/original_ai_animation_clock.json")).expect("original AI animation clocks"))
}
pub(crate) fn spec(name:&str,clip:&str)->Option<ClockSpec>{clock_specs().get(&format!("{name}|{clip}")).copied()}
impl ClockSpec{
 /// Exact positive-index branch of IODKDCCAOLG. Result is zero-based.
 pub(crate) fn pose_index(self,index:i32)->Option<i32>{
  if index<1||self.midframes<0||self.first_frame<1{return None}
  Some(self.first_frame.checked_add((index-1)/self.midframes.checked_add(1)?)?.checked_sub(1)?)
 }
 /// AAMBDNLPFFF returns the first index after the specified one-based frame.
 pub(crate) fn interval_end(self,frame:i32)->Option<i32>{
  let count=frame.checked_sub(self.first_frame)?.checked_add(1)?;
  if count<1||self.midframes<0||self.first_frame<1{return None}
  count.checked_mul(self.midframes.checked_add(1)?)?.checked_add(1)
 }
 /// All native indices that map to this actual zero-based authored pose.
 /// A range, not a guessed sub-frame or an assumed conversion of Rust ticks.
 pub(crate) fn index_range(self,pose:i32)->Option<(i32,i32)>{
  let end=self.interval_end(pose.checked_add(1)?)?;
  Some((end.checked_sub(self.midframes.checked_add(1)?)?,end))
 }
}
#[derive(Clone,Copy,Debug,PartialEq)]
pub(crate) struct Nodes{pub pivot:f32,pub heel_2:f32,pub heel_1:f32}
impl Nodes{
 pub(crate) fn from_pose(p:&Pose)->Self{Self{pivot:p[18].x,heel_2:p[30].x,heel_1:p[31].x}}
 pub(crate) fn x(self,name:&str)->Option<f32>{match name{"NPivot"=>Some(self.pivot),"NHeel_2"=>Some(self.heel_2),"NHeel_1"=>Some(self.heel_1),_=>None}}
}
#[derive(Debug)]
pub(crate) struct Snapshot<'a>{
 pub family:&'a str,pub animation:&'static str,pub nodes:Nodes,
 pub authored_pose:usize,pub possible_native_indices:Option<(i32,i32)>
}
/// Actual current body coordinates, including ragdoll and kinematic poses.
/// Preserve the port's source animation identity. No family-name alias
/// or guessed native phase is inserted for a missing original record.
pub(crate) fn capture<'a>(a:&'a Actor,lib:&Library)->Option<Snapshot<'a>>{
 let animation=crate::physics::source_move(a)?;
 let authored_pose=a.anim.frame();
 let possible_native_indices=spec(animation,a.clip()).and_then(|s|s.index_range(i32::try_from(authored_pose).ok()?));
 Some(Snapshot{family:crate::equipment::family(a),animation,nodes:Nodes::from_pose(&crate::physics::current_world(a,lib)),authored_pose,possible_native_indices})
}
/// Native HJICJHBJLHO returns -1 for left of the second pivot, +1 otherwise,
/// or zero if either pivot object is absent. This is NOT Actor.facing.
pub(crate) fn pivot_order(first:Option<f32>,second:Option<f32>)->i32{
 match (first,second){(Some(a),Some(b))=>if a<b{-1}else{1},_=>0}
}
/// Native 0x302b620..0x302b644: inclusive spatial limit test.
pub(crate) fn inside_limits(node:f32,shift:f32,order:i32,lower:f32,upper:f32)->bool{
 let predicted=node+shift*order as f32;
 lower<=predicted&&predicted<=upper
}
/// Join exact shift samples with the previous native query equation.
/// The supplied indices, initial node, base coordinate and direction must
/// come from the corresponding recovered native calling path.
pub(crate) fn query_at_nodes(base:f32,initial:Nodes,reference:f32,weapon:&str,animation:&str,node:&str,first:usize,second:usize,shift_direction:i32,orientation:i32)->Option<f32>{
 let a=shifts::native_at(weapon,animation,first,node)?;
 let b=shifts::native_at(weapon,animation,second,node)?;
 Some(out::shifted_query(base,initial.x(node)?,reference,a,b,shift_direction,orientation))
}
#[derive(Clone,Debug,PartialEq,Eq)]
pub(crate) enum ScanResult<'a>{Responses(Vec<out::Outcome<'a>>),Wait(i32)}
/// Native nonnegative absolute-index scan: if rounding advances the index
/// and at least one result is positive, emit a null-animation wait record.
pub(crate) fn rounded_scan<'a>(original:i32,candidates:Vec<out::Outcome<'a>>)->Option<ScanResult<'a>>{
 if original<0{return None}
 let rounded=out::rounded_row(original);
 let positive=out::positive_candidates(candidates);
 let delta=rounded.checked_sub(original)?;
 if delta>0&&!positive.is_empty(){Some(ScanResult::Wait(delta))}else{Some(ScanResult::Responses(positive))}
}
#[cfg(test)]mod tests{
 use super::*;
 #[test]fn native_xml_clock_mapping(){
  assert_eq!(clock_specs().len(),1481);
  let c=spec("SwordsDoubleSlash","swords_double_slash").unwrap();
  assert_eq!(c.index_range(1),Some((1,4)));assert_eq!(c.index_range(2),Some((4,7)));
  for pose in 1..50{let (lo,hi)=c.index_range(pose).unwrap();for i in lo..hi{assert_eq!(c.pose_index(i),Some(pose));}assert_eq!(c.pose_index(hi),Some(pose+1));}
  assert_eq!(c.interval_end(2),Some(4));assert_eq!(c.index_range(0),None);
  assert!(spec("unknown","unknown").is_none());
 }
 #[test]fn original_named_coordinates_and_wall_predicate(){
  let mut pose=[bevy::prelude::Vec3::ZERO;67];pose[18].x=100.;pose[30].x=60.;pose[31].x=140.;
  let n=Nodes::from_pose(&pose);assert_eq!(n.x("NHeel_2"),Some(60.));assert_eq!(n.x("NHeel_1"),Some(140.));assert_eq!(n.x("NPivot"),Some(100.));
  assert_eq!(pivot_order(Some(100.),Some(200.)),-1);
  assert_eq!(pivot_order(Some(200.),Some(100.)),1);
  assert_eq!(pivot_order(Some(100.),Some(100.)),1);assert_eq!(pivot_order(None,Some(100.)),0);
  assert!(inside_limits(100.,50.,1,-150.,150.));
  assert!(!inside_limits(100.,50.1,1,-150.,150.));
 }
 #[test]fn exact_source_shift_and_delayed_scan(){
  let n=Nodes{pivot:100.,heel_1:140.,heel_2:60.};
  let got=query_at_nodes(200.,n,50.,"Swords","SwordsDoubleSlash","NPivot",0,5,1,1).unwrap();
  assert_eq!(got,200.+(100.+(33.1319580078125_f32-30.57958984375_f32)-50.));
  let rows=vec![out::Outcome{response:"StepBack",raw:50},out::Outcome{response:"BackFlip",raw:-1}];
  assert_eq!(rounded_scan(4,rows.clone()),Some(ScanResult::Wait(1)));
  assert_eq!(rounded_scan(5,rows),Some(ScanResult::Responses(vec![out::Outcome{response:"StepBack",raw:50}])));
  assert_eq!(rounded_scan(4,vec![]),Some(ScanResult::Responses(vec![])));
 }
}
''',encoding="utf-8")
lib=R/"src/lib.rs";s=lib.read_text(encoding="utf-8")
anchor="#[allow(dead_code)] mod original_ai_outcome;"
assert s.count(anchor)==1
lib.write_text(s.replace(anchor,anchor+"\n#[allow(dead_code)] mod original_ai_state;"),encoding="utf-8")
report={"source_moves_sha256":source_hash,"native_reference_sha256":"867371a7fb9cd8dfac18a29a949f74b2cb7a1f3de421e626e65b57e689d175aa",
 "explicit_integer_clock_records":len(clock),"ambiguous_clock_identities":1,"excluded_xml_records":dict(excluded),
 "verified_rig_indices":{"NPivot":18,"NHeel_2":30,"NHeel_1":31},
 "recovered":{"native_midframes_offset":"0x24","native_firstframe_offset":"0x48","native_pose_index":"first_frame + (native_index - 1) / (midframes + 1) - 1","native_interval_end":"1 + (frame - first_frame + 1) * (midframes + 1)","direction":"compare pivot X, -1 if first < second, +1 otherwise; 0 if missing","boundary":"lower <= node + shift * pivot_order <= upper","positive_rounded_scan":"if rounded_index > original_index and candidates exist, emit unnamed wait of the difference"},
 "limitations":["Native phase range is available from the actual pose, but exact subframe index, native animation playback cadence and base query origin are not yet validated","Native binary in GitHub release differs from reference binary; no unverified changes to gameplay timing or ai::choose","Full archive not yet wired to live decision selection"]}
(R/"analysis/original_ai_state_report.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
print("Original AI state bridge:",len(clock),"exact integer timing records; source node indices and native predicates")
