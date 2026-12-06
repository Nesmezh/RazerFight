#!/usr/bin/env python3
"""Recovered Stick sector/capture math from ARM64 IL2CPP, and exact moves.xml gesture keys.
No executable original native code is linked into the Rust application."""
import hashlib,json,os,math
from pathlib import Path
import xml.etree.ElementTree as ET
R=Path(os.environ.get("PROJECT_DIR",".")).resolve()
def edit(path,fn):
 p=R/path;s=p.read_text(encoding="utf-8");v=fn(s);assert v!=s,path;p.write_text(v,encoding="utf-8")
def rep(s,a,b):
 assert s.count(a)==1,(a[:120],s.count(a))
 return s.replace(a,b,1)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
settings=R/"source_data/config/BuildSettings.json"
moves=R/"source_data/config/animations/moves.xml"
cfg=json.loads(settings.read_text(encoding="utf-8-sig"))
angle=cfg["ControllerPrimaryAngle"];grip=cfg["ControllerGripRelativeRadius"];extension=cfg["ControllerTouchZoneExtensionFactor"]
assert (angle,grip,extension)==(55,0.5,1.5),"Original controller settings changed: review native mapping"
assert sha(settings)=="1258fe3d78c3ac99abc430599280d51d996d8deab7d89ac5fb8206938fd2c9ae"
assert sha(moves)=="9fdcce0387db79376ca8506663f1f6de76cd07568e142ff3a9c2596b8c645d14"
root=ET.parse(moves).getroot()
wanted=["BackRoll","ForwardRoll","FrontFlip","BackFlip","JumpUp","Duck","DoubleStepForward","BackHandflip","ThrowForward","ThrowThroughTheBack","ThrowSuplex"]
keys={e.get("Name"):[[k.get("Type"),k.get("PressType")] for k in e.findall("./Conditions//Key")] for e in root.findall("./Moves/Move") if e.get("Name") in wanted}
assert keys["BackRoll"]==[["Down-Back","Tap"]] and keys["ForwardRoll"]==[["Down-Forward","Tap"]]
assert keys["ThrowForward"]==[["Punch","Tap"],["Forward","Hold"],["Punch","Tap"],["Back","Hold"]]
assert keys["ThrowThroughTheBack"]==[["Punch","Tap"],["Back","Hold"],["Punch","Tap"],["Forward","Hold"]]
# Source-native branch and quadrant numbers. Coordinates use Bevy's down-positive Y.
(R/"src/original_stick.rs").write_text(r'''//! Recovered from original Stick.AFLNBHLHALC, Start, OnPointerDown and OnDrag.
//! 0x3571870, 0x3572818, 0x3571d04, 0x35714f0 (Root.dll, ARM64 metadata v31).
use bevy::prelude::*;
pub const PRIMARY_ANGLE:f32=55.;
pub const SAFE_RADIUS:f32=0.5;
pub const GRIP_RADIUS:f32=0.5;
pub const TOUCH_EXTENSION:f32=1.5;
#[derive(Clone,Copy,Debug,Default,PartialEq,Eq)]
pub enum Sector{#[default] Neutral=0,Up=1,UpRight=2,Right=3,DownRight=4,Down=5,DownLeft=6,Left=7,UpLeft=8}
// NDPELCOAPFH in Root.dll metadata. At Stick output these are physical
// quadrants; the native consumer subsequently mirrors relative to facing.
#[derive(Clone,Copy,Debug,PartialEq,Eq)]
pub enum Signal{Begin(Sector),Change(Sector),End(Sector)}
/// Stick.OnPointerDown/OnDrag/OnPointerUp emit exactly these signals.
/// A drag into another quadrant ends the old quadrant BEFORE changing
/// to the new one; repeating a drag in one quadrant is only Change.
#[derive(Clone,Copy,Debug,Default)]
pub struct Signals{current:Option<Sector>}
impl Signals{
 pub fn begin(&mut self,sector:Sector)->[Option<Signal>;2]{
  self.current=Some(sector);[Some(Signal::Begin(sector)),None]
 }
 pub fn drag(&mut self,sector:Sector)->[Option<Signal>;2]{
  let Some(old)=self.current.replace(sector)else{return self.begin(sector)};
  if old==sector{[Some(Signal::Change(sector)),None]}
  else{[Some(Signal::End(old)),Some(Signal::Change(sector))]}
 }
 pub fn end(&mut self)->[Option<Signal>;2]{
  [self.current.take().map(Signal::End),None]
 }
}
/// A Change to the same quadrant is not a new directional entry.
pub fn entered(signals:[Option<Signal>;2])->Option<Sector>{
 match signals{
  [Some(Signal::Begin(s)),None]=>Some(s),
  [Some(Signal::End(_)),Some(Signal::Change(s))]=>Some(s),
  _=>None,
 }
}
impl Sector{
 pub fn directions(self)->(bool,bool,bool,bool){
  use Sector::*;
  (matches!(self,Left|UpLeft|DownLeft),matches!(self,Right|UpRight|DownRight),matches!(self,Up|UpLeft|UpRight),matches!(self,Down|DownLeft|DownRight))
 }
 pub fn horizontal(self)->bool{matches!(self,Self::Left|Self::Right)}
 pub fn lower_diagonal(self)->bool{matches!(self,Self::DownLeft|Self::DownRight)}
}
/// Exact native radial comparison, rotation and quadrant split. d is in
/// units of the original background radius, before visual clamp.
pub fn sector(d:Vec2)->Sector{
 if !d.is_finite()||d.length_squared()<SAFE_RADIUS*SAFE_RADIUS{return Sector::Neutral;}
 let (sin,cos)=(PRIMARY_ANGLE*0.5).to_radians().sin_cos();
 let x=d.x;let y=-d.y;
 let u=x*cos+y*sin;let v=y*cos-x*sin;
 let (quadrant,a,b)=if u>=0.&&v>=0.{(0,u.abs(),v.abs())}
 else if u>=0.&&v<0.{(1,v.abs(),u.abs())}
 else if u<0.&&v<0.{(2,u.abs(),v.abs())}
 else{(3,v.abs(),u.abs())};
 let diagonal=b<=(90.-PRIMARY_ANGLE).to_radians().tan()*a;
 // Native quadrants are numbered counterclockwise in the rotated plane,
 // with the negative-v branch numbered 1 and positive-v branch 3.
 // Map directly to world directions rather than exposing obfuscated enum IDs.
 match (quadrant,diagonal){
  (0,true)=>Sector::UpRight,(0,false)=>Sector::Up,
  (1,true)=>Sector::DownRight,(1,false)=>Sector::Right,
  (2,true)=>Sector::DownLeft,(2,false)=>Sector::Down,
  (_,true)=>Sector::UpLeft,(_,false)=>Sector::Left
 }
}
/// OnPointerDown stores a local offset if inside movement radius. Outside
/// the grip radius, the first direction is immediate.
pub fn begin(d:Vec2)->Vec2{if d.length_squared()<=GRIP_RADIUS*GRIP_RADIUS{d}else{Vec2::ZERO}}
#[cfg(test)]mod tests{
 use super::*;
 fn at(deg:f32)->Vec2{let a=deg.to_radians();Vec2::new(a.cos(),-a.sin())}
 #[test]fn native_cardinal_and_diagonal_angles(){
  use Sector::*;
  for (deg,expected) in [(0.,Right),(45.,UpRight),(90.,Up),(135.,UpLeft),(180.,Left),(225.,DownLeft),(270.,Down),(315.,DownRight),(27.,Right),(28.,UpRight),(62.,UpRight),(63.,Up),(117.,Up),(118.,UpLeft),(152.,UpLeft),(153.,Left),(207.,Left),(208.,DownLeft),(242.,DownLeft),(243.,Down),(297.,Down),(298.,DownRight),(332.,DownRight),(333.,Right)]{assert_eq!(sector(at(deg)),expected,"angle {deg}");}
 }
 #[test]fn native_quadrant_enum_ids(){
  use Sector::*;
  assert_eq!([Neutral,Up,UpRight,Right,DownRight,Down,DownLeft,Left,UpLeft].map(|s|s as i32),[0,1,2,3,4,5,6,7,8]);
 }
 #[test]fn native_event_order_on_sector_change_and_release(){
  use Sector::*;use Signal::*;
  let mut stick=Signals::default();
  let first=stick.begin(Right);assert_eq!(first,[Some(Begin(Right)),None]);assert_eq!(entered(first),Some(Right));
  let held=stick.drag(Right);assert_eq!(held,[Some(Change(Right)),None]);assert_eq!(entered(held),None);
  let center=stick.drag(Neutral);assert_eq!(center,[Some(End(Right)),Some(Change(Neutral))]);
  let second=stick.drag(Right);assert_eq!(second,[Some(End(Neutral)),Some(Change(Right))]);assert_eq!(entered(second),Some(Right));
  let reverse=stick.drag(Left);assert_eq!(reverse,[Some(End(Right)),Some(Change(Left))]);assert_eq!(entered(reverse),Some(Left));
  assert_eq!(stick.end(),[Some(End(Left)),None]);assert_eq!(stick.end(),[None,None]);
  assert_eq!(entered(stick.begin(Left)),Some(Left));
 }
 #[test]fn radial_deadzone_and_initial_grip(){assert_eq!(sector(Vec2::new(0.49,0.)),Sector::Neutral);assert_eq!(sector(Vec2::new(0.5,0.)),Sector::Right);let d=Vec2::new(0.2,0.1);assert_eq!(begin(d),d);assert_eq!(sector(d-begin(d)),Sector::Neutral);assert_eq!(begin(Vec2::new(0.6,0.)),Vec2::ZERO);}
}
''',encoding="utf-8")
# The native jump table order is [up, right, down, left] in the rotated
# coordinate quadrants above. At quadrant 1 the small-ratio wedge is the
# down-right diagonal, at quadrant 3 the up-left diagonal. No axis OR test.
def control(s):
 s=rep(s,"pub fn hit_for(&self,id:ControlId,aspect:f32)->[f32;4]{adapt(id,self.hit(id),aspect)}","""pub fn hit_for(&self,id:ControlId,aspect:f32)->[f32;4]{
      if id==ControlId::Joystick{let r=self.rect_for(id,aspect);let c=center(r);let k=crate::original_stick::TOUCH_EXTENSION;let w=r[2]*k;let h=r[3]*k;[c.x-w*0.5,c.y-h*0.5,w,h]}else{adapt(id,self.hit(id),aspect)}
    }""")
 s=rep(s,"ControlId::ALL.into_iter().filter(|id|contains(self.hit_for(*id,aspect),p)).min_by","""ControlId::ALL.into_iter().filter(|id|{
        let r=self.hit_for(*id,aspect);
        if *id==ControlId::Joystick{((p-center(r))/Vec2::new(r[2]*0.5,r[3]*0.5)).length_squared()<=1.}else{contains(r,p)}
      }).min_by""")
 s=rep(s,"(bg[2]-r[2])*0.5","bg[2]*0.5")
 s=rep(s,"(bg[3]-r[3])*0.5","bg[3]*0.5")
 return s
edit("src/control_layout.rs",control)
def input_(s):
 s=rep(s,"pub joystick:Vec2,","pub joystick:Vec2,pub stick_offset:Vec2,pub stick_sector:crate::original_stick::Sector,pub roll_tap:Option<Move>,")
 s=rep(s,"    use crate::control_layout::{self as l,ControlId as Id};","    use crate::control_layout::{self as l,ControlId as Id};\n    use crate::original_stick::{self as stick,Sector};")
 s=rep(s,"    c.joystick=Vec2::ZERO;c.joystick_touch=None;","    let previous_sector=c.stick_sector;\n    c.joystick=Vec2::ZERO;c.joystick_touch=None;")
 s=rep(s,"        c.touch_targets.insert(t.id(),id);","""        if id==Id::Joystick{
          let r=layout.rect_for(id,scale.x/scale.y);
          let d=(t.position()/scale-l::center(r))/Vec2::new(r[2]*0.5,r[3]*0.5);
          c.stick_offset=stick::begin(d);c.stick_sector=Sector::Neutral;
        }
        c.touch_targets.insert(t.id(),id);""")
 s=rep(s,"Id::Joystick=>{c.joystick_touch=Some(t.id());let r=layout.rect_for(id,scale.x/scale.y);let d=(t.position()/scale-l::center(r))/Vec2::new(r[2]*0.5,r[3]*0.5);c.joystick=d.clamp_length_max(1.);if d.x.abs()>0.3{if d.x<0.{c.left=true}else{c.right=true}}if d.y< -0.3{c.up=true}if d.y>0.3{c.down=true}}","""Id::Joystick=>{
          c.joystick_touch=Some(t.id());let r=layout.rect_for(id,scale.x/scale.y);
          let d=(t.position()/scale-l::center(r))/Vec2::new(r[2]*0.5,r[3]*0.5)-c.stick_offset;
          c.joystick=d.clamp_length_max(1.);c.stick_sector=stick::sector(d);
          let (left,right,up,down)=c.stick_sector.directions();c.left|=left;c.right|=right;c.up|=up;c.down|=down;
        }""")
 old='''    if c.joystick_touch.is_some(){
      let d=c.joystick;
      let toward=d.x*fight.actors[0].facing>0.3;
      if toward&&c.punch&&!c.last_punch&&crate::ai::can_grab(&fight.actors[0],&fight.actors[1]){c.grab=true;}
      if d.y>0.3&&d.x.abs()>0.3&&!c.punch&&!c.kick{c.roll=true;}
    }
'''
 new='''    if c.joystick_touch.is_some(){
      let sector=c.stick_sector;
      // Original ThrowForward/ThrowThroughTheBack/ThrowSuplex all use a
      // Punch Tap plus horizontal Hold. Keep the existing port's throw
      // eligibility and clip selection (native wall/interval rules unresolved).
      if sector.horizontal()&&c.punch&&!c.last_punch&&crate::ai::can_grab(&fight.actors[0],&fight.actors[1]){c.grab=true;}
      // Original BackRoll/ForwardRoll use a single lower-diagonal Tap.
      // Latch the event until the simulation consumes it at 60 Hz.
      let new_touch=c.joystick_touch.is_some_and(|id|touches.iter_just_pressed().any(|t|t.id()==id));
      if sector.lower_diagonal()&&(sector!=previous_sector||new_touch)&&!c.punch&&!c.kick{
        let back=(sector==Sector::DownLeft&&fight.actors[0].facing>0.)||(sector==Sector::DownRight&&fight.actors[0].facing<0.);
        c.roll_tap=Some(if back{Move::BackRoll}else{Move::Roll});
      }
    }else{c.stick_sector=Sector::Neutral;c.stick_offset=Vec2::ZERO;}
'''
 s=rep(s,old,new)
 s=rep(s,"else if self.roll{if back{Move::BackRoll}else{Move::Roll}}","else if let Some(roll)=self.roll_tap{roll}else if self.roll{if back{Move::BackRoll}else{Move::Roll}}")
 return s
edit("src/input.rs",input_)
edit("src/core.rs",lambda s:rep(s,"let pa=if kibo_cast{Move::Idle}else{c.action(a.facing)};","let pa=if kibo_cast{Move::Idle}else{c.action(a.facing)};c.roll_tap=None;"))
# Keep the recovered buffer subset independent of the Bevy input sampling.
# Its update caller and complete snapshot semantics are still under audit.
(R/"src/original_key_buffer.rs").write_text((Path(__file__).parent/"original_key_buffer.rs").read_text(encoding="utf-8"),encoding="utf-8")
edit("src/lib.rs",lambda s:rep(s,"mod input;","mod input;\nmod original_stick;\n#[allow(dead_code)] mod original_key_buffer;"))
# Android JNI is compiled only for the target; the fast standalone
# host regression remains dependency-free. Respect existing direct deps.
import tomllib
cargo=R/"Cargo.toml"
manifest=cargo.read_text(encoding="utf-8")
parsed=tomllib.loads(manifest)
target='cfg(target_os = "android")'
direct=parsed.get("dependencies",{})
android=parsed.get("target",{}).get(target,{}).get("dependencies",{})
for name,version in (("jni","0.21"),("ndk-context","0.1")):
 if name not in direct and name not in android:
  manifest+=f"\n[target.'{target}'.dependencies.{name}]\nversion = \"{version}\"\n"
tomllib.loads(manifest)
if manifest!=cargo.read_text(encoding="utf-8"):cargo.write_text(manifest,encoding="utf-8")
report={
 "apk_sha256":"e5ccd8ff1deed0224a8cebc631a4254a1280f358ae303a9d1b1ba0b5ac2ceba9",
 "il2cpp_sha256":"867371a7fb9cd8dfac18a29a949f74b2cb7a1f3de421e626e65b57e689d175aa",
 "metadata_sha256":"2bd627b8e4170f7a30ff596ca2fda7c75a4e1edb2a5d4774c1b105ccc0ffcad2",
 "assembly":"Root.dll","metadata_version":31,
 "native_methods":{"Stick.AFLNBHLHALC":"0x3571870","Stick.Start":"0x3572818","Stick.OnPointerDown":"0x3571d04","Stick.OnDrag":"0x35714f0","Stick.OnPointerUp":"0x35726a8","Stick.BEKMKMCOADF":"0x35717b0","Stick.SetTouchZoneExtensionFactor":"0x3572074"},
 "source_settings_sha256":sha(settings),"source_moves_sha256":sha(moves),
 "primary_angle":angle,"grip_relative_radius":grip,"touch_extension_factor":extension,"source_move_keys":keys,
 "implemented":["native eight angular sectors and radial deadzone","initial local grip offset","circular expanded capture","single lower-diagonal roll tap latched to fixed update","horizontal hold plus punch tap for either throw direction"],
 "native_buffer_subset":{"general_reset":30,"sequence_reset":15,"max_press_records":2,"key_records":150,"native_update":"0x31d09f0","source_sequence_seconds":0.25,"native_caller":"HPDIKFPFIEI.NAKIMBDKMKM","update_frequency_verified":False,"port_observation_clock_hz":60,"live_dispatch":False},
 "limitations":["Native buffer counter comparisons recovered; caller frequency, snapshot semantics and animation-condition interpreter not yet recovered","The port still uses its existing throw eligibility and single throw clip instead of wall-specific throw variants","Upper-diagonal flips and double-direction moves are documented from XML but still mapped by the existing Move enum; not fully implemented","Runtime device comparison pending"]
}
(R/"analysis/original_stick_report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
print("Recovered native Stick sectors and XML roll/throw gestures; report written")
