#!/usr/bin/env python3
"""Bind source paired-throw events, shared clocks and guarded native Align transforms."""
import hashlib, json, os, zipfile, xml.etree.ElementTree as ET
from pathlib import Path
R=Path.cwd()
apk=Path(os.environ["RF_ORIGINAL_APK"])
if apk.is_dir():
    apks=list(apk.glob("*.apk"));assert len(apks)==1;apk=apks[0]
with zipfile.ZipFile(apk) as z:
    moves=z.read("assets/sfml_data/mod/gamedata/animations/moves.xml")
assert hashlib.sha256(moves).hexdigest()=="9fdcce0387db79376ca8506663f1f6de76cd07568e142ff3a9c2596b8c645d14"
root=ET.fromstring(moves).find("Moves")
records={}
for name in ("ThrowForward","ThrowThroughTheBack","ThrowForwardV","ThrowThroughTheBackV"):
    rows=[m for m in root if m.get("Name")==name];assert len(rows)==1
    records[name]=rows[0]
expected=[
    ("ThrowForward","ThrowForwardV","2","2","3","424"),
    ("ThrowThroughTheBack","ThrowThroughTheBackV","3","3","7","426"),
]
for name,victim,frame,attacker_first,victim_first,attack_id in expected:
    row=records[name];victim_row=records[victim]
    assert row.get("FirstFrame")==attacker_first
    assert victim_row.get("FirstFrame")==victim_first
    action=row.find("Actions/PlayAnimation")
    assert action is not None and action.get("Player")=="Enemy"
    assert (action.get("Animation"),action.get("Frame"))==(victim,frame)
    assert Path(victim_row.get("FileName","")).stem==("throw_forward_v" if victim=="ThrowForwardV" else "throw_through_the_back_v")
    strike=row.find("Intervals/Interval[@ID='"+attack_id+"']")
    assert strike is not None and strike.get("Start")==strike.get("End")=="26"
    if name=="ThrowThroughTheBack":
        assert any(e.tag=="Direction" and e.get("Player")=="Enemy" for e in row.findall("Conditions//Direction"))
    else:
        assert not any(e.tag=="Direction" and e.get("Player")=="Enemy" for e in row.findall("Conditions//Direction"))
def rep(s,a,b):
    if s.count(a)!=1:raise RuntimeError(f"Expected one anchor, found {s.count(a)}: {a[:160]}")
    return s.replace(a,b,1)
def edit(path,fn):
    p=R/path;s=p.read_text(encoding="utf-8");p.write_text(fn(s),encoding="utf-8")
# Execute only source-authored, unambiguous Align records for a paired throw.
# Unsupported object/model/offset branches deliberately retain the old fallback.
(R/"src/original_throw_alignment.rs").write_text(r'''//! Source-driven spatial alignment for paired throw animations.
use bevy::prelude::Vec3;
use crate::core::Actor;
fn actor_for<'a>(player:i32,me:&'a Actor,enemy:&'a Actor)->Option<&'a Actor>{
 match player{1=>Some(me),2=>Some(enemy),_=>None}
}
fn facing(a:&Actor)->i32{crate::physics::native_pair_alignment_facing(a)}
fn frame2(a:&Actor)->Option<Vec<Vec3>>{
 let name=crate::physics::source_move(a)?;
 let spec=crate::original_regular_transition::spec(name,a.clip())?;
 // The native working list has two seed slots; list frame 2 is the
 // authored FirstFrame itself (FirstFrame is a raw zero-based source index).
 let (_,raw)=crate::original_absolute_pose::raw_frame(a.clip(),spec.first)?;
 Some(crate::physics::native_pair_alignment_world_frame(a,raw))
}
/// Return the native Align translation for this Move, resolving only explicit
/// Me/Enemy references and standard 67-node selectors. No guessed defaults.
pub(crate) fn shift_for(owner:&Actor,other:&Actor)->Option<Vec3>{
 let name=crate::physics::source_move(owner)?;
 let index=crate::original_transition_xml::direct_row(name,owner.clip())?;
 let row=crate::original_transition_xml::row(index)?;
 let src=row.source.as_ref()?;let dst=row.target.as_ref()?;
 if !matches!(src.object,0|4)||!matches!(dst.object,0|4)||row.shift_model_index.is_some(){return None}
 if row.shift_x.as_ref()?.key.is_some()||row.shift_y.as_ref()?.key.is_some(){return None}
 let source_actor=actor_for(src.player,owner,other)?;
 let target_actor=actor_for(dst.player,owner,other)?;
 let pivot=crate::original_transition_xml::standard_node("NPivot")?;
 let source_frames=if src.object==4{frame2(source_actor)?}else{Vec::new()};
 let target_pose=if dst.object==4{Some(crate::physics::native_pair_alignment_pose(target_actor)?)}else{None};
 let target_pivot=target_pose.as_ref().and_then(|p|p.get(pivot)).copied();
 if dst.object==4&&target_pivot.is_none(){return None}
 let aligned=crate::original_transition_xml::resolved_alignment(
  row,&source_frames,0,pivot,None,None,target_pivot,
  facing(source_actor),facing(target_actor),false,false,
  -crate::ragdoll::WALL,crate::ragdoll::WALL,false,
  &crate::original_transition_xml::Tables::NativeOwnerAbsent)?;
 aligned.translation.is_finite().then_some(aligned.translation)
}
#[cfg(test)]mod tests{
 use super::*;
 #[test]fn shift_updates_root_and_captured_pose_without_changing_local_animation(){
  let mut a=Actor::new(0.,1.,crate::inventory::Weapon::Fists);
  let p=[Vec3::ZERO;crate::transition::N];
  a.motion.kinematic=Some(p);
  crate::physics::apply_native_pair_alignment_shift(&mut a,Vec3::new(2.,3.,4.));
  assert_eq!(crate::physics::native_pair_alignment_root(&a),Vec3::new(2.,3.,4.));
  assert_eq!(crate::physics::native_pair_alignment_pose(&a).unwrap()[18],Vec3::new(2.,3.,4.));
 }
 #[test]fn frame_two_resolves_the_exact_authored_first_frame(){
  for (action,clip,name,first) in [
   (crate::animation::Move::Throw,"throw_forward_a","ThrowForward",2usize),
   (crate::animation::Move::Throw,"throw_through_the_back_a","ThrowThroughTheBack",3usize),
   (crate::animation::Move::Thrown,"throw_forward_v","ThrowForwardV",3usize),
   (crate::animation::Move::Thrown,"throw_through_the_back_v","ThrowThroughTheBackV",7usize)]{
   let mut a=Actor::new(0.,1.,crate::inventory::Weapon::Fists);
   a.react(action,Some((clip,name)));
   let got=frame2(&a).unwrap();
   let (_,raw)=crate::original_absolute_pose::raw_frame(clip,first).unwrap();
   assert_eq!(got,crate::physics::native_pair_alignment_world_frame(&a,raw));
  }
 }
 #[test]fn actor_references_accept_only_me_and_enemy(){
  let a=Actor::new(0.,1.,crate::inventory::Weapon::Fists);
  let b=Actor::new(10.,-1.,crate::inventory::Weapon::Fists);
  assert!(actor_for(1,&a,&b).is_some());
  assert!(actor_for(2,&a,&b).is_some());
  assert!(actor_for(0,&a,&b).is_none());
  assert!(actor_for(3,&a,&b).is_none());
 }
}
''',encoding="utf-8")
edit("src/lib.rs",lambda s:rep(s,"#[allow(dead_code)] mod original_transition_xml;","#[allow(dead_code)] mod original_transition_xml;\nmod original_throw_alignment;"))
def animate(s):
    return rep(s,
      "if a.anim.action==Move::Thrown{let last=((lib.len(a.clip())-1)*2) as u32;a.anim.tick=(a.anim.tick+1).min(last);return;}",
      'if a.anim.action==Move::Thrown&&a.reaction.is_some_and(|(action,_,name)|action==Move::Thrown&&name=="ThrowWait"){return;}')
def physics(s):
    s=rep(s,"pub fn attacks(a:&Actor)->&'static [Attack]",r'''/// Guarded pair-Align bridge. Captured poses are world-space, so the resolved
/// translation is applied to actor transform and history before the next
/// fixed step. Native +0x18 seed-preservation semantics remain unverified.
pub(crate) fn native_pair_alignment_pose(a:&Actor)->Option<Vec<Vec3>>{
 a.motion.kinematic.as_ref().map(|p|p.to_vec())
}
pub(crate) fn native_pair_alignment_world_frame(a:&Actor,points:Vec<Vec3>)->Vec<Vec3>{
 points.into_iter().map(|p|Vec3::new(a.x+p.x*a.facing,p.y+a.motion.elevation,p.z+a.motion.depth_offset)).collect()
}
pub(crate) fn native_pair_alignment_root(a:&Actor)->Vec3{
 Vec3::new(a.x,a.motion.elevation,a.motion.depth_offset)
}
pub(crate) fn native_pair_alignment_facing(a:&Actor)->i32{
 if a.facing<0.0{-1}else{1}
}
fn native_pair_shift_pose(p:&mut Option<crate::transition::Pose>,d:Vec3){
 if let Some(p)=p.as_mut(){for v in p.iter_mut(){*v+=d;}}
}
pub(crate) fn apply_native_pair_alignment_shift(a:&mut Actor,d:Vec3){
 if !d.is_finite(){return}
 a.x+=d.x;a.motion.elevation+=d.y;a.motion.depth_offset+=d.z;
 native_pair_shift_pose(&mut a.motion.kinematic,d);
 native_pair_shift_pose(&mut a.motion.previous_world,d);
 native_pair_shift_pose(&mut a.motion.last_world,d);
}
pub fn attacks(a:&Actor)->&'static [Attack]''')
    return s
edit("src/physics.rs",physics)
def core(s):
    s=rep(s,
      "fn begin_throw(a:&mut Actor,b:&mut Actor){a.anim.set(Move::Throw);b.anim.set(Move::Thrown);b.facing=-a.facing;b.x=(a.x+a.facing*45.).clamp(-crate::ragdoll::WALL,crate::ragdoll::WALL);}",
      """fn source_throw_pair(clip:&str)->Option<(&'static str,&'static str,usize,usize)>{
 match clip{
  "throw_forward_a"=>Some(("throw_forward_v","ThrowForwardV",3,2)),
  "armed_throw_forward_a"=>Some(("armed_throw_forward_v","ThrowForwardV",3,2)),
  "throw_through_the_back_a"=>Some(("throw_through_the_back_v","ThrowThroughTheBackV",7,3)),
  "armed_throw_through_the_back_a"=>Some(("armed_throw_through_the_back_v","ThrowThroughTheBackV",7,3)),
  _=>None,
 }
}
fn begin_throw(a:&mut Actor,b:&mut Actor){
 // Source Direction(Player=Enemy) is satisfied when the target faces the attacker.
 let through_back=(a.x-b.x)*b.facing>0.;if (b.x-a.x).abs()>1.0{a.facing=(b.x-a.x).signum();}
 let (attacker_clip,attacker_name,victim_clip,attacker_first)=match (through_back,a.weapon.armed()){
  (false,false)=>("throw_forward_a","ThrowForward","throw_forward_v",2),
  (false,true)=>("armed_throw_forward_a","ThrowForward","armed_throw_forward_v",2),
  (true,false)=>("throw_through_the_back_a","ThrowThroughTheBack","throw_through_the_back_v",3),
  (true,true)=>("armed_throw_through_the_back_a","ThrowThroughTheBack","armed_throw_through_the_back_v",3),
 };
 a.react(Move::Throw,Some((attacker_clip,attacker_name)));a.anim.tick=((attacker_first-1)*2) as u32;
 b.react(Move::Thrown,Some((victim_clip,"ThrowWait")));
 b.facing=-a.facing;
 // The source PlayAnimation frame equals the attacker's FirstFrame. Dispatch
 // it on entry, before either actor advances its newly selected source clock.
 throw_pair_trigger(a,b);
 let shift_a=crate::original_throw_alignment::shift_for(a,b);
 let shift_b=crate::original_throw_alignment::shift_for(b,a);
 if let Some(d)=shift_a{crate::physics::apply_native_pair_alignment_shift(a,d);}
 if let Some(d)=shift_b{crate::physics::apply_native_pair_alignment_shift(b,d);}
 // Keep the previous compatibility placement only when neither original
 // Move contains a directly resolvable Align record.
 if shift_a.is_none()&&shift_b.is_none(){
  b.x=(a.x+a.facing*45.).clamp(-crate::ragdoll::WALL,crate::ragdoll::WALL);
}
}
fn source_pair_event_due(index:i32,event_frame:usize)->bool{
 crate::original_event_dispatch::frame_event(0,event_frame as i32,index,true)
}
fn throw_pair_trigger(a:&mut Actor,b:&mut Actor){
 if a.anim.action!=Move::Throw||b.anim.action!=Move::Thrown||
    !b.reaction.is_some_and(|(action,_,name)|action==Move::Thrown&&name=="ThrowWait"){return;}
 let Some((victim_clip,victim_name,victim_first,event_frame))=source_throw_pair(a.clip())else{return;};
 let source_index=a.anim.frame() as i32+1;
 if source_pair_event_due(source_index,event_frame){b.react(Move::Thrown,Some((victim_clip,victim_name)));b.anim.tick=((victim_first-1)*2) as u32;}
}""")
    s=rep(s,
      "if ff.boss191.pair.is_none(){throw_damage(a,b,&mut seed);throw_damage(b,a,&mut seed);}",
      "if ff.boss191.pair.is_none(){throw_pair_trigger(a,b);throw_pair_trigger(b,a);throw_damage(a,b,&mut seed);throw_damage(b,a,&mut seed);}")
    return s+r'''
#[cfg(test)]mod source_throw_pair_controller_tests{
 use super::*;
 #[test]fn play_animation_is_dispatched_only_on_its_exact_source_frame(){
  assert!(!source_pair_event_due(1,2));
  assert!(source_pair_event_due(2,2));
  assert!(!source_pair_event_due(3,2));
  assert!(!source_pair_event_due(2,3));
  assert!(source_pair_event_due(3,3));
 }
 #[test]fn forward_victim_starts_at_source_frame_two(){
  let mut f=Fight::default();let [a,b]=&mut f.actors;
  a.weapon=Weapon::Fists;a.x=0.;a.facing=1.;b.x=30.;b.facing=1.;
  begin_throw(a,b);
  assert_eq!(a.clip(),"throw_forward_a");assert_eq!(b.clip(),"throw_forward_v");
  assert_eq!(a.anim.tick,2);
  assert_eq!(b.reaction.unwrap().2,"ThrowForwardV");assert_eq!(b.anim.tick,4);
  throw_pair_trigger(a,b);
  assert_eq!(b.reaction.unwrap().2,"ThrowForwardV");assert_eq!(b.anim.tick,4);
 }
 #[test]fn back_victim_starts_at_source_frame_three(){
  let mut f=Fight::default();let [a,b]=&mut f.actors;
  a.weapon=Weapon::Fists;a.x=0.;a.facing=1.;b.x=30.;b.facing=-1.;
  begin_throw(a,b);
  assert_eq!(a.clip(),"throw_through_the_back_a");assert_eq!(b.clip(),"throw_through_the_back_v");
  assert_eq!(a.anim.tick,4);
  assert_eq!(b.reaction.unwrap().2,"ThrowThroughTheBackV");assert_eq!(b.anim.tick,12);
  a.anim.tick=2;throw_pair_trigger(a,b);assert_eq!(b.reaction.unwrap().2,"ThrowThroughTheBackV");
  a.anim.tick=4;throw_pair_trigger(a,b);assert_eq!(b.anim.tick,12);
 }
 #[test]fn armed_back_pair_uses_armed_source_clips(){
  let mut f=Fight::default();let [a,b]=&mut f.actors;
  a.weapon=Weapon::Katana;a.x=0.;a.facing=1.;b.x=30.;b.facing=-1.;
  begin_throw(a,b);
  assert_eq!(a.clip(),"armed_throw_through_the_back_a");
  assert_eq!(b.clip(),"armed_throw_through_the_back_v");
  assert_eq!(a.anim.tick,4);assert_eq!(b.anim.tick,12);
  assert_eq!(b.reaction.unwrap().2,"ThrowThroughTheBackV");
 }
}
'''
edit("src/core.rs",animate)
edit("src/core.rs",core)
report=R/"analysis/source_physics_state_throw_report.json"
if report.is_file():
    d=json.loads(report.read_text(encoding="utf-8"))
    d["changes"].append("Paired throw clips selected from source Direction condition; victim animation starts on exact original PlayAnimation frame 2 or 3")
    d["changes"].append("Throw and Thrown pair members now use the shared original FirstFrame/MidFrames reaction clock; ThrowWait remains frozen and no longer advances on a compatibility tick")
    d["changes"].append("PlayAnimation dispatch uses the original exact one-based frame event on pair entry, before either source clock advances")
    d["changes"].append("Added guarded paired Align execution for source None/Pivot objects, literal offsets and Me/Enemy references; actor transform and captured world-pose history move together")
    d["limitations"]=[x for x in d["limitations"] if not x.startswith("Paired victim animation start")]
    d["limitations"]=[x for x in d["limitations"] if not x.startswith("Native Align transforms")]
    d["limitations"].append("Align branches using Nodes, Wall, Animation, symbolic offset tables, named-node correction, alternate-node flags or non-Me/Enemy model references retain the compatibility fallback")
    d["limitations"].append("Native +0x18 seed-preservation branch and working-list index mapping still require differential verification")
    d["limitations"].append("Native +0x18 seed-preservation branch and working-list index mapping still require differential verification")
    d["limitations"].append("Complete throw-selection condition graph and Titan-specific pair controller remain unresolved")
    report.write_text(json.dumps(d,ensure_ascii=False,indent=2),encoding="utf-8")
# Preserve complete pair XML evidence and record whether each exact Align row
# meets the runtime's intentionally narrow, verified selector contract.
reaction_report=R/"analysis/native_reaction_clock_report.json"
if reaction_report.is_file():
 rr=json.loads(reaction_report.read_text(encoding="utf-8"))
 rr["limitations"]=[x for x in rr.get("limitations",[]) if not x.startswith("Native pair Align transforms")]
 rr["limitations"].append("Paired throw Align executes only direct None/Pivot rows with literal offsets and Me/Enemy references; Nodes, Wall, Animation and unsupported model branches retain fallback")
 rr["limitations"].append("Native +0x18 seed-preservation branch and working-list index mapping still require differential verification")
 reaction_report.write_text(json.dumps(rr,ensure_ascii=False,indent=2),encoding="utf-8")
align_catalog=json.loads((R/"assets/data/original_transition_align.json").read_text(encoding="utf-8"))
def align_runtime(move):
 key=move.get("Name","")+"|"+Path(move.get("FileName","")).stem.lower()
 index=align_catalog["direct"].get(key)
 if index is None:return {"key":key,"row":None,"supported":False,"reason":"no unique direct Align row"}
 row=align_catalog["rows"][index]
 if row.get("invalid"):return {"key":key,"row":index,"supported":False,"reason":"invalid source Align"}
 src=row.get("source") or {};dst=row.get("target") or {}
 ok=(src.get("object") in (0,4) and dst.get("object") in (0,4)
     and src.get("player") in (1,2) and dst.get("player") in (1,2)
     and row.get("shift_model_index") is None
     and (row.get("shift_x") or {}).get("key") is None
     and (row.get("shift_y") or {}).get("key") is None
     and row.get("axes") is not None)
 return {"key":key,"row":index,"supported":ok,
         "source":{"object":src.get("object"),"player":src.get("player")},
         "target":{"object":dst.get("object"),"player":dst.get("player")},
         "axes":row.get("axes"),"shift_x":row.get("shift_x"),"shift_y":row.get("shift_y"),
         "reason":None if ok else "selector/offset branch is not implemented"}
pair_audit={}
for name,victim,frame,attacker_first,victim_first,attack_id in expected:
 row=records[name];victim_row=records[victim]
 pair_audit[name]={
  "victim":victim,"play_animation":{"player":"Enemy","frame":int(frame),"animation":victim},
  "attacker_first_frame":int(attacker_first),"victim_first_frame":int(victim_first),
  "attacker_conditions":ET.tostring(row.find("Conditions"),encoding="unicode") if row.find("Conditions") is not None else None,
  "victim_conditions":ET.tostring(victim_row.find("Conditions"),encoding="unicode") if victim_row.find("Conditions") is not None else None,
  "attacker_align":[ET.tostring(e,encoding="unicode") for e in row.findall(".//Align")],
  "victim_align":[ET.tostring(e,encoding="unicode") for e in victim_row.findall(".//Align")],
  "attacker_set_direction":[ET.tostring(e,encoding="unicode") for e in row.findall(".//SetDirection")],
  "victim_set_direction":[ET.tostring(e,encoding="unicode") for e in victim_row.findall(".//SetDirection")],
  "attacker_actions":[ET.tostring(e,encoding="unicode") for e in row.findall("Actions/*")],
  "victim_actions":[ET.tostring(e,encoding="unicode") for e in victim_row.findall("Actions/*")],
  "attack_interval":ET.tostring(row.find("Intervals/Interval[@ID='"+attack_id+"']"),encoding="unicode"),
  "attacker_template":row.get("Template",""),"victim_template":victim_row.get("Template",""),
  "attacker_align_runtime":align_runtime(row),"victim_align_runtime":align_runtime(victim_row),
 }
report={"source_moves_sha256":hashlib.sha256(moves).hexdigest(),"pairs":pair_audit,
 "runtime_scope":"exact PlayAnimation start frame and shared FirstFrame/MidFrames clocks; directly resolvable paired Align translations are applied to actor transforms and captured world-pose history",
 "alignment_scope":"direct unique Move/clip rows; literal ShiftX/ShiftY; Me/Enemy references; only None/Pivot object modes; standard NPivot; actor transform/history bridge; unsupported branches retain compatibility fallback",
 "unresolved":["Nodes selectors and alternate-node flags","Wall equality and boundary selectors","Animation object vector semantics","symbolic native offset tables","named ShiftModelNode correction","Parent/Child/SuperParent model references","native +0x18 seed-preservation branch and working-list index mapping","complete throw-selection condition graph","Titan-specific pair controller"]}
(R/"analysis/source_throw_pair_controller_report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
print("Bound original paired throw events, source clocks and supported Pivot/None Align rows.")
