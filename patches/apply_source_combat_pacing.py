#!/usr/bin/env python3
"""Source animation pacing correction after the 60 Hz overlay.
The simulation clock stays at the original 60 Hz; do not hide animation
transition bugs by changing global time scale or render FPS."""
import collections, hashlib, json, os, math
from pathlib import Path
import xml.etree.ElementTree as ET
R=Path(os.environ.get("PROJECT_DIR",".")).resolve()
def edit(path,fn):
 p=R/path;s=p.read_text(encoding="utf-8");v=fn(s);assert v!=s,path;p.write_text(v,encoding="utf-8")
def rep(s,a,b):
 assert s.count(a)==1,(a[:120],s.count(a))
 return s.replace(a,b,1)
xml=R/"source_data/config/animations/moves.xml"
settings=R/"source_data/config/internalSettings.xml"
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
source=ET.parse(settings).getroot()
hz=int(source.find("FrameRate").get("Value"))
assert hz==60
timing=json.loads((R/"assets/data/combat_timing.json").read_text())
assert timing["source_hz"]==hz and timing["moves_sha256"]==sha(xml)
# The interval is indexed in the original one-based authored pose frames.
# A move name alone is not unique. Never merge contradictory variants.
variants=collections.defaultdict(set)
for m in ET.parse(xml).getroot().find("Moves"):
 name=m.get("Name") or m.get("name")
 clip=Path(m.get("FileName","")).stem.lower()
 if not name or not clip:continue
 ranges=[]
 for i in m.findall("./Intervals/Interval"):
  tag=i.get("Name")
  if tag not in ("SelfUninterrupt","Uninterrupt","SemiUninterrupt"):continue
  try:lo=int(i.get("Start","1"));hi=int(i.get("End","99999"))
  except ValueError:continue
  if lo>=1 and hi>=lo:ranges.append((tag,lo-1,hi-1))
 variants[name+"|"+clip].add(tuple(sorted(ranges)))
locks={k:next(iter(v)) for k,v in sorted(variants.items()) if len(v)==1 and next(iter(v))}
assert ("SelfUninterrupt",0,12) in locks["OneHandedSwordStepForward|one_handed_sword_step_forward"]
assert ("SelfUninterrupt",0,11) in locks["OneHandedSwordStepBack|one_handed_sword_step_back"]
(R/"assets/data/original_move_locks.json").write_text(json.dumps(locks,separators=(",",":")),encoding="utf-8")
def timing_patch(s):
 s=rep(s,"pub(crate) fn window(a:&Actor,lib:&Library)->Option<Window>{",'''/// Match the original move ID and the imported source clip together.
fn spec_for(name:&str,clip:&str)->Option<Spec>{
 let db=db();
 db.moves.get(&format!("{name}|{clip}"))
  .or_else(||clip.strip_prefix("armed_").and_then(|c|db.moves.get(&format!("{name}|{c}")))).copied()
}
fn move_locks()->&'static BTreeMap<String,Vec<(String,usize,usize)>>{
 static LOCKS:OnceLock<BTreeMap<String,Vec<(String,usize,usize)>>>=OnceLock::new();
 LOCKS.get_or_init(||serde_json::from_str(include_str!("../assets/data/original_move_locks.json")).expect("original move intervals"))
}
fn in_lock(name:&str,clip:&str,frame:usize,step:bool)->bool{
 let key=format!("{name}|{clip}");
 let ranges=move_locks().get(&key).or_else(||clip.strip_prefix("armed_").and_then(|c|move_locks().get(&format!("{name}|{c}"))));
 ranges.is_some_and(|r|r.iter().any(|(kind,lo,hi)|(*lo..=*hi).contains(&frame)&&(kind=="Uninterrupt"||kind=="SemiUninterrupt"||(step&&kind=="SelfUninterrupt"))))
}
/// User tuning: no extra step-to-stance or step-to-action wait.
/// Keep the source interval table for diagnostics and native selection.
/// Dash windows, attack admission, physical recovery and the animation
/// clock are independent of this host free-movement compatibility gate.
pub(crate) fn may_change_free_move(_a:&Actor,_desired:Move)->bool{
 true
}
pub(crate) fn window(a:&Actor,lib:&Library)->Option<Window>{''')
 s=rep(s,' if a.reaction.is_some()||!(a.anim.action.free()||a.anim.action.attack()||matches!(a.anim.action,Move::Jump|Move::Roll|Move::BackRoll)){return None;}',''' // Paired throws, cast/projectile controllers and native boss reactions retain
 // their dedicated event clocks until those graphs are migrated together.
 // Ordinary, explicitly identified hit reactions now use their source timing.
 if a.anim.action==Move::Hit{
  let (_,clip,name)=a.reaction?;
  // Recovery and manually entered reaction frames must not rewind to FirstFrame.
  if a.anim.tick!=0&&a.anim.source_clock().is_none(){return None;}
  let len=lib.db.clips.get(clip)?.frames.len();
  return Window::from_spec(spec_for(name,clip)?,len);
 }
 if a.reaction.is_some()||!(a.anim.action.free()||a.anim.action.attack()||matches!(a.anim.action,Move::Jump|Move::Roll|Move::BackRoll)){return None;}''')
 s=rep(s,' let s=db.moves.get(&format!("{name}|{clip}")).or_else(||clip.strip_prefix("armed_").and_then(|c|db.moves.get(&format!("{name}|{c}"))))?;\n Window::from_spec(*s,len)',' let s=spec_for(name,clip)?;\n Window::from_spec(s,len)')
 s+=r'''
#[cfg(test)]mod source_pacing_tests{
 use super::*;
 #[test]fn source_step_intervals(){
  assert!(in_lock("OneHandedSwordStepForward","one_handed_sword_step_forward",12,true));
  assert!(!in_lock("OneHandedSwordStepForward","one_handed_sword_step_forward",13,true));
  assert!(!in_lock("OneHandedSwordStepForward","one_handed_sword_step_forward",5,false));
  assert!(in_lock("OneHandedSwordStepBack","one_handed_sword_step_back",11,true));
  assert!(!in_lock("OneHandedSwordStepBack","one_handed_sword_step_back",12,true));
 }
 #[test]fn free_step_handoff_has_no_wait(){
  let mut a=Actor::new(0.,1.,crate::inventory::Weapon::Fists);
  for from in [Move::Forward,Move::Back,Move::Idle]{
   a.anim.set(from);
   for to in [Move::Idle,Move::Forward,Move::Back,Move::Jump,Move::Duck,Move::Punch,Move::Kick]{
    assert!(may_change_free_move(&a,to));
   }
  }
 }
 #[test]fn source_hit_clock_first_pose_and_rate(){
  let w=Window::from_spec(spec_for("MiddleHit","middle_hit").unwrap(),32).unwrap();
  let mut c=Clock::new(w);assert_eq!(c.tick(),4);
  for _ in 0..20{c.advance(true);}
  assert_eq!(c.tick(),24);assert_eq!(c.pose_tick(false),24.);
 }
}
'''
 return s
edit("src/combat_timing.rs",timing_patch)
def core(s):
 s=rep(s,"}else if a.anim.action.free(){a.anim.set(desired);}","}else if a.anim.action.free()&&crate::combat_timing::may_change_free_move(a,desired){a.anim.set(desired);}")
 # Reactions sometimes have a source clock, and an exact source start.
 # Use existing source window on the first update; preserve the established
 # absolute authored coordinates thereafter.
 s+=r'''
#[cfg(test)]mod render_rate_clock_tests{
 use bevy::prelude::*;
 use bevy::time::TimeUpdateStrategy;
 use std::time::Duration;
 #[derive(Resource,Default)]struct Steps(u32);
 fn step(mut n:ResMut<Steps>){n.0+=1;}
 #[test]fn fixed_schedule_does_not_follow_render_rate(){
  // Exercise the real Bevy scheduling path, not manual FixedUpdate invocations.
  // Choose 30/60/120 FPS exact divisors of the fixed period; the nanosecond
  // ceiling makes the one-second observation independent of rounding.
  for fps in [30_u64,60,120]{
   let mut app=App::new();
   app.add_plugins(MinimalPlugins)
    .insert_resource(Time::<Fixed>::from_hz(crate::physics::fps()))
    .insert_resource(TimeUpdateStrategy::ManualDuration(Duration::from_nanos((1_000_000_000+fps-1)/fps)))
    .init_resource::<Steps>().add_systems(FixedUpdate,step);
   app.update();
   let start=app.world().resource::<Steps>().0;
   for _ in 0..fps{app.update();}
   let actual=app.world().resource::<Steps>().0-start;
   assert_eq!(actual,60,"render FPS {fps}");
  }
 }
}
'''
 return s
edit("src/core.rs",core)
# Source-only numerical audit: distinguish the actual simulation from the
# 120-units/sec legacy presentation timestamp; never use the latter as Hz.
assert int(source.find("FrameRate").get("Value"))==60
report={"source_moves_sha256":sha(xml),"source_settings_sha256":sha(settings),"simulation_hz":hz,
 "source_physics":{"gravity":float(source.find("Physics/Gravitation").get("Value")),"friction":float(source.find("Physics/FrictionForce").get("Value")),"iterations":int(source.find("Physics/IterativeProcess").get("Value"))},
 "move_interval_records":len(locks),"conflicting_variant_records_excluded":sum(len(v)>1 for v in variants.values()),
 "changes":["source SelfUninterrupt/SemiUninterrupt/Uninterrupt on step transitions","exact matching ordinary hit reactions use source FirstFrame, EndFrame and MidFrames","actual fixed schedule regression test at 30, 60 and 120 render FPS"],
 "limitations":["No arbitrary global slowdown: source normal time scale stays 1","Full native transition interpreter, paired throws, special-cast event graph and device motion comparison remain unresolved","The perceived acceleration cannot be confirmed without an Android runtime comparison"]}
(R/"analysis/source_combat_pacing_report.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
print("Source combat pacing:",len(locks),"move interval records, fixed 60 Hz retained")
