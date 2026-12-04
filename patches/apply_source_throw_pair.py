#!/usr/bin/env python3
"""Bind the source paired-throw animation event to the two fighter clocks."""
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
def animate(s):
    return rep(s,
      "if a.anim.action==Move::Thrown{let last=((lib.len(a.clip())-1)*2) as u32;a.anim.tick=(a.anim.tick+1).min(last);return;}",
      'if a.anim.action==Move::Thrown&&a.reaction.is_some_and(|(action,_,name)|action==Move::Thrown&&name=="ThrowWait"){return;}')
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
 b.facing=-a.facing;b.x=(a.x+a.facing*45.).clamp(-crate::ragdoll::WALL,crate::ragdoll::WALL);
 // The source PlayAnimation frame equals the attacker's FirstFrame. Dispatch
 // it on entry, before either actor advances its newly selected source clock.
 throw_pair_trigger(a,b);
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
 #[test]fn back_victim_waits_until_source_frame_three(){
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
    d["limitations"]=[x for x in d["limitations"] if not x.startswith("Paired victim animation start")]
    d["limitations"].append("Native Align transforms, complete throw-selection condition graph, and Titan-specific pair controller remain unresolved")
    report.write_text(json.dumps(d,ensure_ascii=False,indent=2),encoding="utf-8")
# Preserve complete pair XML evidence for the next alignment/condition pass.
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
 }
report={"source_moves_sha256":hashlib.sha256(moves).hexdigest(),"pairs":pair_audit,
 "runtime_scope":"exact PlayAnimation start frame and shared FirstFrame/MidFrames clocks",
 "unresolved":["live Align execution","complete condition graph execution","Titan-specific pair controller"]}
(R/"analysis/source_throw_pair_controller_report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
print("Bound original ThrowForward / ThrowThroughTheBack pair events to exact source events and shared clocks.")
