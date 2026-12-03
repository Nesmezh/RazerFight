#!/usr/bin/env python3
"""Bind original Freeze Slow Ability to a verified raw track and its native
AbilityCast IntervalEnd. Do not assign the perk to any unrelated boss."""
import os,json,hashlib,struct,zipfile,sys,xml.etree.ElementTree as ET
from pathlib import Path
R=Path(os.environ.get("PROJECT_DIR",".")).resolve()
D=R/"assets/data"
SHA="989303f321fc6abfc8dc4e7a15fb348b5038adc2a042b93aa7f7d36de98ed4d9"
NAME="FreezSlowAbilityPlayer";PERK="PERK_FREEZ_SLOW_ABILITY";CLIP="cast14_big_sphere_player";STEM="big_sphere_player"
p=Path(os.environ["RF_ORIGINAL_APK"])
if p.is_dir():
 apks=list(p.glob("*.apk"));assert len(apks)==1;p=apks[0]
sys.path.insert(0,str(R/"tools"))
from probe import unpack
from serial import objects
from import_apk import text as text_asset
def sha(data):return hashlib.sha256(data).hexdigest()
with zipfile.ZipFile(p) as z:
 assert sha(z.read("lib/arm64-v8a/libil2cpp.so"))==SHA
 moves_raw=z.read("assets/sfml_data/mod/gamedata/animations/moves.xml")
 perk_raw=z.read("assets/sfml_data/mod/gamedata/perks.xml")
 # Read the actual TextAsset from the same original bundle used by import_magic_casts.
 bundle=z.read("assets/sfml_data/gamedata/bundles/ZONES/ZONE_RAID")
 found=[]
 for cab,content in unpack(bundle) if bundle.startswith(b"UnityFS\0") else [(b"",bundle)]:
  if len(content)<48 or struct.unpack_from(">I",content,8)[0]!=22:continue
  for pid,kind,payload in objects(content):
   if kind!=49:continue
   name,b=text_asset(payload)
   if name.lower()==STEM:found.append(b)
 del bundle
digest="817daf98fed61a81e22685ac48c057228aab15f2dfa830e4fbdddc963566299c"
matches=[b for b in found if sha(b)==digest]
assert matches,"Original Freeze track not recovered from ZONE_RAID"
raw=matches[0]
assert raw==(R/"source_data/magic_casts/big_sphere_player.bytes").read_bytes()
root=ET.fromstring(moves_raw)
m=[e for e in root.find("Moves") if e.get("Name")==NAME]
assert len(m)==1;m=m[0]
assert m.get("FileName")==STEM+".bytes" and m.get("MidFrames")=="2" and m.get("FirstFrame")=="1"
assert m.get("PackName")=="ZONE_RAID" and m.get("NoInterpolationFrames","0")=="0"
assert m.get("MirrorNode")=="NHeel_1" and m.find("Align/Pivot").get("Part")=="NHeel_2"
assert m.find("Locks/Perk").get("Name")==PERK
assert m.find("Locks/Item").attrib=={"Type":"Skeleton","SubType":"Skeleton"}
interval=m.find("Intervals/Interval[@Name='AbilityCast']")
assert interval is not None and interval.attrib=={"Name":"AbilityCast","Start":"10","End":"27"}
assert m.find("Intervals/Interval[@Name='Uninterrupt']").get("End")=="37"
assert not list(m.iter("CreatePlayer"))
perks=ET.fromstring(perk_raw)
perk=perks.find(".//Perk[@Name='"+PERK+"']");assert perk is not None and perk.get("Template")=="PERK_BOSS_ABILITY"
params=dict(perks.find(".//Perk[@Name='PERK_BOSS_ABILITY']/Set").attrib)
params.update(perk.find("Set").attrib)
assert params["Speed"]=="5" and params["SlowFrames"]=="300" and params["Frames"]=="300" and params["InitialFrames"]=="300"
trigger=perk.find("Trigger");assert trigger.find("Events/IntervalEnd").attrib=={"Player":"Me","Name":"AbilityCast"}
assert trigger.find("Conditions/ModExists").attrib=={"Name":"IsSlowedDown","Not":"1"}
assert trigger.find("Actions/SlowModel").attrib=={"Player":"Enemy","Speed":"_Speed","IsRulePerk":"false","Frames":"_SlowFrames"}
assert trigger.find("Actions/ModIcon[@Name='IsSlowedDown']").get("Frames")=="_SlowFrames"
assert [e.get("Name") for e in trigger.findall("Actions/ModFlag")]==["TimeShiftSFX","PhysicalFallBlock","ThrowFallBlock","FallBlock","ThrowBlock","ThrowBlock"]
# Preserve original catalog identity; imported Sphere3 geometry is shared,
# but its faster animation spec and CreatePlayer action are not reused.
def load(name):return json.loads((D/name).read_text(encoding="utf-8"))
def save(name,data):(D/name).write_text(json.dumps(data,ensure_ascii=False,separators=(",",":")),encoding="utf-8")
casts=load("magic_casts.json")
assert casts["casts"]["Sphere3"]["clip"]==CLIP
track=casts["clips"][CLIP];assert track["fps"]==30
n=struct.unpack_from("<I",raw)[0];assert n==len(track["frames"])==len(track["root"])==len(track["depth"])
rows=[];off=4
for i in range(n):
 marker,count=struct.unpack_from("<BI",raw,off);off+=5
 assert count==67
 for j in range(count):
  x,y,z=struct.unpack_from("<fff",raw,off+12*j)
  assert struct.pack("<f",track["depth"][i][j])==struct.pack("<f",z)
  if j==18:assert struct.pack("<f",track["root"][i])==struct.pack("<f",x)
 rows.append([off,count,marker]);off+=count*12
assert off==len(raw) or (off+1==len(raw) and raw[off:]==b"\1")
casts["casts"][NAME]={"clip":CLIP,"move":NAME,"spawn_frame":None,"first_frame":1}
save("magic_casts.json",casts)
# The importer unit test deliberately pins the source cast count.
# The separate native alias is kept as an extra boss catalog instead,
# preserving the original 63-entry base magic catalog.
del casts["casts"][NAME];save("magic_casts.json",casts)
extra=load("boss_casts.json");assert NAME not in extra["casts"] and CLIP not in extra["clips"]
extra["casts"][NAME]={"clip":CLIP,"move":NAME,"spawn_frame":None,"first_frame":1}
extra["clips"][CLIP]=track
save("boss_casts.json",extra)
key=NAME+"|"+STEM;alias=NAME+"|"+CLIP
def alias_row(file,sub=None):
 data=load(file);d=data if sub is None else data[sub]
 assert key in d and alias not in d,(file,key)
 d[alias]=d[key];save(file,data)
alias_row("original_ai_animation_clock.json")
clock_rows=load("original_ai_animation_clock.json")
assert len(clock_rows)==1482
assert clock_rows[key]==clock_rows[alias]=={"first_frame":1,"midframes":2}
# Preserve the base XML count and require the extra verified runtime alias.
ai_test=R/"src/original_ai_state.rs"
ai_text=ai_test.read_text(encoding="utf-8")
old_test="   assert_eq!(clock_specs().len(),1481);"
assert ai_text.count(old_test)==1
new_test=r'''   assert_eq!(clock_specs().len(),1482);
   let authored=spec("FreezSlowAbilityPlayer","big_sphere_player");
   let runtime=spec("FreezSlowAbilityPlayer","cast14_big_sphere_player");
   assert_eq!(authored,Some(ClockSpec{first_frame:1,midframes:2}));
   assert_eq!(runtime,authored);
   assert_eq!(clock_specs().keys().filter(|k|k.as_str()!="FreezSlowAbilityPlayer|cast14_big_sphere_player").count(),1481);'''
ai_test.write_text(ai_text.replace(old_test,new_test,1),encoding="utf-8")
alias_row("original_regular_transition.json")
alias_row("original_transition_align.json","direct")
alias_row("original_orientation.json","mirror")
catalog=load("native_absolute_frames.json")
payload=D/"native_absolute_frames.bin";base=payload.stat().st_size
assert CLIP not in catalog
with payload.open("ab") as out:out.write(raw)
catalog[CLIP]={"base":base,"frames":rows,"sha256":digest}
save("native_absolute_frames.json",catalog)
save("original_freeze_slow_definition.json",{"base":"PERK_BOSS_ABILITY","params":params})
def rep(s,a,b):
 n=s.count(a)
 if n!=1:raise RuntimeError(f"Expected one anchor, found {n}: {a[:140]!r}")
 return s.replace(a,b,1)
def edit(path,fn):
 p=R/path;s=p.read_text(encoding="utf-8");v=fn(s);assert v!=s,path;p.write_text(v,encoding="utf-8")
(R/"src/original_freeze_slow.rs").write_text(r'''//! Source-bound cast with no projectile; the action is delivered only
//! from the planned native reported-index event for this exact move.
use crate::{core::Actor,animation::Move,assets::Library};
pub(crate) const PERK:&str="PERK_FREEZ_SLOW_ABILITY";
pub(crate) const NAME:&str="FreezSlowAbilityPlayer";
pub(crate) const CLIP:&str="cast14_big_sphere_player";
pub(crate) fn definition()->&'static crate::enchant::Def{
 static DEF:std::sync::OnceLock<crate::enchant::Def>=std::sync::OnceLock::new();
 DEF.get_or_init(||serde_json::from_str(include_str!("../assets/data/original_freeze_slow_definition.json")).expect("source Freeze Slow Ability"))
}
pub(crate) fn selected(a:&Actor)->bool{
 a.reaction==Some((Move::Cast,CLIP,NAME))&&a.anim.action==Move::Cast
}
pub(crate) fn window(a:&Actor,lib:&Library)->Option<crate::combat_timing::Window>{
 if !selected(a){return None}
 let c=lib.db.clips.get(CLIP)?;
 if c.fps!=30.||crate::original_absolute_pose::frame_count(CLIP)?!=c.frames.len(){return None}
 Some(crate::combat_timing::Window{first:0,end:c.frames.len(),mid:3.})
}
pub(crate) fn dispatch(actors:&mut [Actor;2]){
 for i in 0..2{
  let (a,b)=if i==0{let [a,b]=&mut *actors;(a,b)}else{let [b,a]=&mut *actors;(a,b)};
  if !selected(a)||a.anim.connected||a.hp<=0.||b.hp<=0.{continue}
  let Some(index)=crate::physics::native_event_index(a)else{continue};
  if crate::original_event_dispatch::membership(index,10,27,1,49)!=crate::original_event_dispatch::Membership::Ended{continue}
  // A reported index can be held by the native buffer. Consume the event
  // once, including if its condition fails; do not retry during the hold.
  a.anim.connected=true;
  let Some(e)=a.enchants.iter().find(|e|e.id==PERK)else{continue};
  // Legacy overlapping slow effects are still kept isolated until their
  // full per-perk instance registry is available.
  if b.status.slow!=0||b.status.native_clock.local_mod_exists("IsSlowedDown"){continue}
  let speed=e.n("Speed",5.);
  let frames=crate::boss::ticks(e,"SlowFrames",300.);
  if !b.status.native_clock.start_freeze_for(speed,frames){continue}
  b.status.slow=frames;
  b.status.boss.no_fall=frames;b.status.boss.no_throw=frames;a.status.boss.no_throw=frames;
 }
}
#[cfg(test)]mod tests{
 use super::*;
 #[test]fn source_cast_consumes_ability_interval_end_once(){
  use crate::{core::Fight,enchant,inventory::Weapon};
  use bevy::prelude::Handle;
  let mut f=Fight::default();
  f.actors=[Actor::new(-145.,1.,Weapon::Fists),Actor::new(145.,-1.,Weapon::Fists)];
  let mut db:crate::assets::ClipDb=serde_json::from_str(include_str!("../assets/fight/clips.json")).unwrap();
  crate::equipment::add_clips(&mut db);crate::ragdoll::add_clips(&mut db);crate::magic_casts::add_clips(&mut db);
  let lib=Library{db,pages:vec![],bg:Handle::default(),front:Handle::default()};
  f.actors[0].enchants.push(enchant::compile(&enchant::Ref{id:PERK.into(),params:Default::default()}).unwrap());
  for a in &mut f.actors{enchant::init_round(a);for _ in 0..2{crate::physics::advance(a,true,&lib);crate::physics::capture(a,&lib);}}
  f.actors[0].react(Move::Cast,Some((CLIP,NAME)));
  let w=window(&f.actors[0],&lib).unwrap();f.actors[0].anim.begin_source(w);
  let mut seen=false;
  for _ in 0..150{
   let a=&mut f.actors[0];
   let c=a.anim.clock.as_mut().unwrap();if c.done(){break}
   c.advance(true);a.anim.tick=c.tick();
   crate::physics::prepare_event_step(a,&lib);
   let i=crate::physics::native_event_index(a).expect("native Freeze source index");
   dispatch(&mut f.actors);
   if i<28{assert_eq!(f.actors[1].status.slow,0);}
   else if !seen{assert_eq!(i,28);assert_eq!(f.actors[1].status.slow,300);assert_eq!(f.actors[1].status.native_clock.multiplier(),5);seen=true;}
   else{assert!(f.actors[0].anim.connected);assert_eq!(f.actors[1].status.slow,299);break}
   let a=&mut f.actors[0];crate::physics::advance(a,true,&lib);crate::physics::capture(a,&lib);
   if seen{crate::mythic_extra::tick(&mut f.actors[1]);}
  }
  assert!(seen);
 }
}
''',encoding="utf-8")
# Membership clamps to the actual verified source frame count.
p=R/"src/original_freeze_slow.rs"
p.write_text(p.read_text().replace("index,10,27,1,49",f"index,10,27,1,{n}"))
edit("src/lib.rs",lambda s:rep(s,"#[allow(dead_code)] mod original_mod_namespace;","#[allow(dead_code)] mod original_mod_namespace;\nmod original_freeze_slow;"))
edit("src/enchant.rs",lambda s:rep(s,"fn definition(id:&str)->Option<&'static Def>{if id==REVIVAL_ID",
 "fn definition(id:&str)->Option<&'static Def>{if id==crate::original_freeze_slow::PERK{return Some(crate::original_freeze_slow::definition());}if id==REVIVAL_ID"))
def effects(s):
 s=rep(s,"enum SlowSource{TimeShift,Itu}","enum SlowSource{TimeShift,Itu,Freeze}")
 s=rep(s,"Some(SlowSource::TimeShift)=>&[\"IsSlowedDown\"],","Some(SlowSource::TimeShift|SlowSource::Freeze)=>&[\"IsSlowedDown\"],")
 s=rep(s,"pub(crate) fn start_itu(&mut self){",r'''pub(crate) fn start_freeze_for(&mut self,speed:f32,frames:u32)->bool{
  if self.dependent.is_some()||self.source.is_some()||frames==0{return false}
  let Some(value)=evaluated_multiplier(speed)else{return false};
  // Only actual positive slowdown is admitted to the current legacy
  // guard adapter. The shipped source parameter is 5.
  if value<=1||value>65536/3{return false}
  self.expired=None;
  self.lifetime=Some(crate::original_mod_lifetime::Lifetime::new(frames.min(i32::MAX as u32) as i32));
  self.source=Some(SlowSource::Freeze);
  self.request_evaluated(speed,false,false);true
 }
 pub(crate) fn start_itu(&mut self){''')
 return s
edit("src/original_animation_clock_live.rs",effects)
edit("src/combat_timing.rs",lambda s:rep(s,"pub(crate) fn window(a:&Actor,lib:&Library)->Option<Window>{",
 "pub(crate) fn window(a:&Actor,lib:&Library)->Option<Window>{\n if crate::original_freeze_slow::selected(a){return crate::original_freeze_slow::window(a,lib)}"))
def physics(s):
 s=rep(s,"if !matches!(a.facing,1.0|-1.0)||a.reaction.is_some()||",
 "if !matches!(a.facing,1.0|-1.0)||(a.reaction.is_some()&&!crate::original_freeze_slow::selected(a))||")
 s=rep(s,"!(a.anim.action.free()||a.anim.action.attack()||matches!(a.anim.action,Move::Roll|Move::BackRoll)){return None}",
 "!(crate::original_freeze_slow::selected(a)||a.anim.action.free()||a.anim.action.attack()||matches!(a.anim.action,Move::Roll|Move::BackRoll)){return None}")
 return rep(s,"fn regular_entry_spec(a:&Actor,lib:&Library)",r'''/// This is the existing grounded standard-rig gate for the newly bound
/// source cast, not the complete native key/condition interpreter.
pub(crate) fn freeze_entry_ready(a:&Actor)->bool{
 matches!(a.facing,1.0|-1.0)&&a.hp>0.&&a.status.stun==0&&
 a.motion.elevation==0.&&a.motion.vertical_speed==0.&&a.push==0.&&
 a.motion.ragdoll.is_none()&&!recovering(a)&&a.motion.kinematic.is_some()&&a.motion.previous_world.is_some()
}
fn regular_entry_spec(a:&Actor,lib:&Library)''')
edit("src/physics.rs",physics)
def special(s):
 s=rep(s,'pub fn boss_spec(id:&str)->Option<(&\'static str,&\'static str)>{Some(match id{',
 'pub fn boss_spec(id:&str)->Option<(&\'static str,&\'static str)>{Some(match id{\n crate::original_freeze_slow::PERK=>(crate::original_freeze_slow::NAME,"native_interval"),')
 s=rep(s,"&&crate::boss::eligible(a,&p.id)&&crate::boss::range(&p.id,a,b)",
 "&&crate::boss::eligible(a,&p.id)&&crate::boss::range(&p.id,a,b)&&(p.id!=crate::original_freeze_slow::PERK||crate::physics::freeze_entry_ready(a))")
 s=rep(s," let spec=ability.as_ref().and_then(|p|boss_spec(&p.id));let mut projectile=",
 r''' if let Some(p)=ability.as_ref().filter(|p|p.id==crate::original_freeze_slow::PERK){
  a.status.extra.boss_wait.insert(p.id.clone(),crate::boss::cooldown(p));
  a.status.extra.cast_subtype=crate::original_freeze_slow::NAME.into();
  a.react(Move::Cast,Some((crate::original_freeze_slow::CLIP,crate::original_freeze_slow::NAME)));continue;
 }
 let spec=ability.as_ref().and_then(|p|boss_spec(&p.id));let mut projectile=''')
 return s
edit("src/special.rs",special)
edit("src/boss.rs",lambda s:rep(s,'match id{CLOAK|"BOSS_PERK_ADMIRAL_CANNONS"=>',
 'match id{crate::original_freeze_slow::PERK=>d>=250.,CLOAK|"BOSS_PERK_ADMIRAL_CANNONS"=>'))
edit("src/core.rs",lambda s:rep(s,"for a in &mut f.actors{physics::prepare_event_step(a,&lib);}",
 "for a in &mut f.actors{physics::prepare_event_step(a,&lib);}\n crate::original_freeze_slow::dispatch(&mut f.actors);"))
report={"native_sha256":SHA,"source_moves_sha256":sha(moves_raw),"source_perks_sha256":sha(perk_raw),
 "track_sha256":digest,"frames":n,"source_move":NAME,"source_perk":PERK,
 "source_interval":[10,27],"ended_index":28,"source_speed":5,"source_duration":300,
 "live_scope":"Source perk lock, original raw cast alias, guarded native ordinary buffer, exact reported AbilityCast end event, no projectile; explicit perk configuration only",
 "limitations":["Existing port input and boss selection guards retained, not full original condition or perk registry interpreter","No new boss assignment invented","Model tint, flag instances, icon and sound parity still require original event orchestration","Unsupported rig and interrupted path do not fire without a valid native event index","Tests and Android parity pending"]}
(R/"analysis/native_freeze_slow_report.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
print("Freeze Slow Ability: verified original ZONE_RAID raw pose track and native AbilityCast interval end bound")
