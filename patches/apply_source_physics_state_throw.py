#!/usr/bin/env python3
"""Bind verified original physical state predicates and throw strike records.
Retain existing pair alignment and weapon solver where native code is unresolved.
"""
import json, hashlib, os, zipfile, xml.etree.ElementTree as ET
from pathlib import Path
R=Path.cwd()
apk=Path(os.environ["RF_ORIGINAL_APK"])
if apk.is_dir():
    candidates=list(apk.glob("*.apk"));assert len(candidates)==1;apk=candidates[0]
with zipfile.ZipFile(apk) as z:
    moves=z.read("assets/sfml_data/mod/gamedata/animations/moves.xml")
assert hashlib.sha256(moves).hexdigest()=="9fdcce0387db79376ca8506663f1f6de76cd07568e142ff3a9c2596b8c645d14"
root=ET.fromstring(moves).find("Moves")
names=["PhysicalFall","PhysicalFallSuperHit","PhysicalGroundHit","PhysicalLying","Standup","StandupBack","ThrowForward","ThrowForwardV","ThrowThroughTheBack","ThrowThroughTheBackV","StandupAfterThrowFall"]
records={}
for name in names:
    rows=[m for m in root if m.get("Name")==name];assert len(rows)==1,name
    records[name]=rows[0]
def val(name,tag,attr,value):
    assert any(e.get(attr)==str(value) for e in records[name].findall("Conditions//"+tag)),(name,tag,attr,value)
val("PhysicalGroundHit","Distance","Max",45);val("PhysicalGroundHit","PhysicsFrameNumber","Min",120)
val("PhysicalLying","Distance","Min",-1);val("PhysicalLying","Distance","Max",1)
val("PhysicalLying","Distance","Max",30);val("PhysicalLying","PhysicsFrameNumber","Min",240)
for name in ("Standup","StandupBack"):
    val(name,"Distance","Min",-3);val(name,"Distance","Max",3);val(name,"PhysicsFrameNumber","Min",180)
    val(name,"CurrentAnimation","Name","PhysicalLying");val(name,"CurrentAnimation","Name","PhysicalAfterThrow")
db=json.loads((R/"assets/equipment/physics.json").read_text())
# Physical transition thresholds are asserted directly against source XML below.
for name,aid,clip,frame in [("ThrowForward","424","ThrowForwardV","2"),("ThrowThroughTheBack","426","ThrowThroughTheBackV","3")]:
    row=records[name]; attack=row.find("Intervals/Interval[@ID='"+aid+"']")
    assert attack.get("Start")==attack.get("End")=="26"
    assert attack.find("Damage").get("Value")=="0.35"
    assert attack.find("Damage/Damage").get("Type")=="UnarmedDamage"
    assert attack.find("Damage/Defense").get("Type")=="BodyDefense"
    pair=row.find("Actions/PlayAnimation");assert pair.get("Player")=="Enemy" and pair.get("Animation")==clip and pair.get("Frame")==frame
    a=next(x for x in db["moves"][name]["attacks"] if x["attack_id"]==aid)
    assert a["start"]==a["end"]==25 and a["damage"]==35 and not a["edges"]
def rep(s,a,b):
    if s.count(a)!=1:raise RuntimeError(f"Expected one anchor, found {s.count(a)}: {a[:160]}")
    return s.replace(a,b,1)
def edit(path,fn):
    p=R/path;s=p.read_text(encoding="utf-8");p.write_text(fn(s),encoding="utf-8")
def rag(s):
    # Existing age is the fixed physical step counter, not rendered time.
    # Do not impose the reconstructed 12-tick delay on verified Lying.
    s=rep(s,"pub fn ready_for_recovery(&self)->bool { let r=&data().rules; (self.phase==Phase::Lying && self.lying_ticks>=12*RATE && (self.delta_com.x.abs()<=r.recovery_dx || self.age>=r.recovery_timeout*RATE)) || self.age>=MAX_AGE }",
             """pub fn ready_for_recovery(&self)->bool {
        let r=&data().rules;
        if self.native_physical {
            return self.phase==Phase::Lying&&(self.delta_com.x.abs()<=r.recovery_dx||self.age>=r.recovery_timeout*RATE)||self.age>=MAX_AGE;
        }
        (self.phase==Phase::Lying&&self.lying_ticks>=12*RATE&&(self.delta_com.x.abs()<=r.recovery_dx||self.age>=r.recovery_timeout*RATE))||self.age>=MAX_AGE
    }""")
    # Each native phase predicate sees the state at the beginning of the event.
    s=rep(s,"        if self.phase==Phase::Falling && (y<=rules.ground_y || self.age>=rules.ground_timeout*RATE)",
             "        let phase_before=self.phase;\n        if self.phase==Phase::Falling && (y<=rules.ground_y || self.age>=rules.ground_timeout*RATE)")
    s=rep(s,"if self.phase==Phase::GroundHit && self.delta_com.y.abs()<=rules.lying_delta",
             "if self.phase==Phase::GroundHit && (!self.native_physical||phase_before==Phase::GroundHit) && self.delta_com.y.abs()<=rules.lying_delta")
    return s+r'''
#[cfg(test)]mod source_recovery_predicate_tests{
 use super::*;
 #[test]fn native_lying_recovery_has_no_extra_delay(){
  let db:ClipDb=serde_json::from_str(include_str!("../assets/fight/clips.json")).unwrap();let p=world_points(&db.clips["stance_idle"].frames[0],"stance_idle",0,0.,1.,0.);let mut r=Ragdoll::new_native(p,&p);
  r.phase=Phase::Lying;r.lying_ticks=0;r.age=179;r.delta_com.x=3.;r.delta_com.y=0.;
  assert!(r.ready_for_recovery());
  r.delta_com.x=3.01;assert!(!r.ready_for_recovery());
  r.age=180;assert!(r.ready_for_recovery());
  r.phase=Phase::GroundHit;assert!(!r.ready_for_recovery());
 }
}
'''
edit("src/ragdoll.rs",rag)
def core(s):
    s=rep(s,"fn throw_damage(a:&mut Actor,b:&mut Actor,seed:&mut u64){if a.hp>0.&&b.hp>0.&&a.anim.action==Move::Throw&&a.anim.frame()>=20&&!a.anim.connected&&b.anim.action==Move::Thrown{a.anim.connected=true;crate::damage::resolve(a,b,18.,crate::enchant::Source::Unarmed,false,false,false,false,seed);}}",
             """fn source_throw_strike_active(index:i32,rule:&crate::physics::Attack)->bool{
  crate::original_event_dispatch::imported_active(index,rule.start,rule.end)
 }
 fn source_throw_attack(clip:&str)->Option<&'static crate::physics::Attack>{
 let (name,id)=match clip{
  "throw_forward_a"|"armed_throw_forward_a"=>("ThrowForward","424"),
  "throw_through_the_back_a"|"armed_throw_through_the_back_a"=>("ThrowThroughTheBack","426"),
  _=>return None,
 };
 crate::physics::named_attack(name,id)
}
fn throw_damage(a:&mut Actor,b:&mut Actor,seed:&mut u64){
 if a.hp<=0.||b.hp<=0.||a.anim.action!=Move::Throw||a.anim.connected||b.anim.action!=Move::Thrown{return;}
 if let Some(rule)=source_throw_attack(a.clip()){
  let source_index=a.anim.frame() as i32+1;
  if !source_throw_strike_active(source_index,rule){return;}
  a.anim.connected=true;
  crate::damage::resolve_authored(a,b,rule.damage,crate::enchant::Source::Unarmed,false,false,false,false,Some(rule),seed);
 }else if a.anim.frame()>=20{
  a.anim.connected=true;crate::damage::resolve(a,b,18.,crate::enchant::Source::Unarmed,false,false,false,false,seed);
 }
}""")
    return s+r'''
#[cfg(test)]mod source_throw_attack_tests{
 use super::*;
 #[test]fn original_throw_strike_frames_and_damage(){
  let rule=source_throw_attack("throw_forward_a").unwrap();
  assert!(!source_throw_strike_active(25,rule));
  assert!(source_throw_strike_active(26,rule));
  assert!(!source_throw_strike_active(27,rule));
  for clip in ["throw_forward_a","armed_throw_forward_a","throw_through_the_back_a","armed_throw_through_the_back_a"]{
   let a=source_throw_attack(clip).unwrap();
   assert_eq!((a.start,a.end,a.damage),(25,25,35.));
   assert_eq!(a.damage_types[0].attribute,"UnarmedDamage");
   assert_eq!(a.defense_types[0].attribute,"BodyDefense");
  }
  assert!(source_throw_attack("titan_throw_forward_a").is_none());
 }
}
'''
edit("src/core.rs",core)
def flex(s):
    # Preserve the numerical compatibility solver and its floor radius.
    # The world boundary now agrees with the original arena and body solver.
    s=rep(s," fn step(&mut self,pose:&Pose)->Pose{",
             """ // Fixed reference bounds for the isolated shop mannequin and host tests.
 fn step(&mut self,pose:&Pose)->Pose{self.step_in_arena(pose,[-crate::ragdoll::WALL,crate::ragdoll::WALL])}
 fn step_in_arena(&mut self,pose:&Pose,bounds:[f32;2])->Pose{
  let [left,right]=bounds;let margin=0.75_f32.min((right-left)*0.5);""")
    s=rep(s,"p.x=p.x.clamp(-crate::ragdoll::WALL+0.75,crate::ragdoll::WALL-0.75);",
             "p.x=p.x.clamp(left+margin,right-margin);")
    s=rep(s,"if p.x.abs()>=crate::ragdoll::WALL-0.76{v.x=0.;}",
             "if p.x<=left+margin+0.01||p.x>=right-margin-0.01{v.x=0.;}")
    s=rep(s,"fn update(slot:&mut Option<State>,key:Option<&'static str>,pose:&Pose)->Pose{",
             "fn update(slot:&mut Option<State>,key:Option<&'static str>,pose:&Pose,bounds:[f32;2])->Pose{")
    s=rep(s,"slot.as_mut().map(|s|s.step(pose))","slot.as_mut().map(|s|s.step_in_arena(pose,bounds))")
    s=rep(s,"let keys=equipment::model_keys(a);let f=&mut a.motion.flex;",
             "let bounds=crate::physics::arena_bounds(a);let keys=equipment::model_keys(a);let f=&mut a.motion.flex;")
    s=rep(s,"let j=update(slot,key,pose);","let j=update(slot,key,pose,bounds);")
    return s
edit("src/flex.rs",flex)
def damage(s):
    # Contact approach must include rotational velocity at the actual point,
    # even if the centre of mass is travelling parallel to the target.
    s=rep(s," fn contact_impulse(&mut self,point:bevy::math::Vec2,n:bevy::math::Vec2,surface_velocity:bevy::math::Vec2,restitution:f32,friction:f32)->f32{",
             """ fn point_velocity(&self,point:bevy::math::Vec2,center:bevy::math::Vec2)->bevy::math::Vec2{
  let r=point-center;self.velocity+bevy::math::Vec2::new(-r.y,r.x)*self.spin
 }
 fn contact_impulse(&mut self,point:bevy::math::Vec2,n:bevy::math::Vec2,surface_velocity:bevy::math::Vec2,restitution:f32,friction:f32)->f32{""")
    s=rep(s,"let r=point-self.pos;let v=self.velocity+bevy::math::Vec2::new(-r.y,r.x)*self.spin-surface_velocity;",
             "let r=point-self.pos;let v=self.point_velocity(point,self.pos)-surface_velocity;")
    s=rep(s,"let approach=(self.velocity-vel).dot(n);",
             "let approach=(self.point_velocity(c.point,at)-vel).dot(n);")
    s=rep(s," #[test]fn no_floor_or_wall_penetration(){",
             """ #[test]fn spinning_weapon_contact_uses_tip_velocity(){
  let mut d=test_weapon();d.velocity=Vec2::ZERO;d.spin=2.;
  assert_eq!(d.point_velocity(d.pos+Vec2::new(50.,0.),d.pos),Vec2::new(0.,100.));
  assert_eq!(d.point_velocity(d.pos+Vec2::new(-50.,0.),d.pos),Vec2::new(0.,-100.));
 }
 #[test]fn no_floor_or_wall_penetration(){""")
    return s
edit("src/damage.rs",damage)
report={"moves_sha256":hashlib.sha256(moves).hexdigest(),"physical_states":{n:ET.tostring(v,encoding="unicode") for n,v in records.items()},
 "changes":["Native Lying predicate uses original horizontal displacement or physical age without legacy 12-step minimum; legacy timeout failsafe remains","Native ground/lying transitions inspect previous phase rather than cascading in one step","Standard throw strike uses exact source interval 26 through the shared one-based frame dispatcher (imported zero-based 25), damage value 0.35 (imported 35), UnarmedDamage and BodyDefense","Flex uses original arena limits","Dropped weapon contact gate includes angular point velocity"],
 "limitations":["PhysicalAfterThrow selection, template modifier gates, round result and exact phase event ordering still require native verification; existing mode eligibility and failsafe retained","Paired victim animation start, native alignment and direction selection recorded as XML, not fully executed","Dropped weapon remains a single rigid reconstructed body; chain/flex substeps, reciprocal impulses and source controller inheritance remain reconstructed","CI and Android trajectory comparison pending"]}
(R/"analysis/source_physics_state_throw_report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
print("Source state/throw rules validated; bound flex arena and angular contact adapter.")
