#!/usr/bin/env python3
"""EOIGMPIFAKE entry seed recovery and bounded regular transition integration.
The native working list uses explicit original indices, not AI pose indices.
A narrow live bridge uses actual captured node history for standard self-pivot
entries. Native event dispatch, model flags and other entry modes are not yet
fully mapped. No claim of complete device parity.
"""
import json,os,hashlib,struct,zipfile,collections,xml.etree.ElementTree as ET
from pathlib import Path
R=Path(os.environ.get("PROJECT_DIR",".")).resolve()
SHA="989303f321fc6abfc8dc4e7a15fb348b5038adc2a042b93aa7f7d36de98ed4d9"
def sha(b):return hashlib.sha256(b).hexdigest()
identity=json.loads((R/"analysis/original_ai_native_identity.json").read_text())
assert identity["release_native_sha256"]==SHA
regions=[
 (0x347eb98,0x2b8,"2ed5853e1b1141ce628dbe32fb62bdbe43a41dfb92ea15afc29a882e75778dec"),
 (0x349b39c,0x10c,"7c09ce667429a122c7657651a5890d901364b49f507881bc272be45e8b05e73f"),
 (0x2fa72e8,0x20,"16c227841e07e214a98eb64edfaf8588f3d8df9b54fb4686b79eb8b044a2ae4d"),
 (0x2fa64d8,0x20,"7b098291e35e4dd98c54004a4c495a0467efcd1091485271a69ba861ffd81ec4"),
 (0x3347818,0x70,"9cdf6bbb0e4fe7137b3121ae3aac9f80421ee38f132177131f342d32b7d99c73"),
 (0x347df6c,0xa4,"127add2c0e794e694bd716e93921a1832526c8e4b7f102338f58fbb9d92a6659"),
 (0x33f1bc8,0x6c,"d5351adc1203e780b164e2ac3a573ce824c52b0545910f87bebbefebe9dffa86"),
 (0x347e334,0x5e8,"01315adb7901943f79075a82f92a936c02d936e330492f659541b5e26439cba4"),
 (0x348199c,0x244,"cd2b108831605419cec27596c155e27a58fb352258437282eb285f2a4a9b635d"),
]
# Prior playback patch pins the full ELF. Check these additional regions
# directly on the single APK path when present.
p=Path(os.environ["RF_ORIGINAL_APK"])
if p.is_dir():
 apks=list(p.glob("*.apk"));p=apks[0] if len(apks)==1 else p
direct=False
if p.is_file() and p.suffix.lower()==".apk":
 with zipfile.ZipFile(p) as z:elf=z.read("lib/arm64-v8a/libil2cpp.so")
 assert sha(elf)==SHA
 ph=struct.unpack_from("<Q",elf,32)[0];es,ct=struct.unpack_from("<HH",elf,54)
 def read(a,n):
  for i in range(ct):
   k,fl,o,v,_,fs,_,_=struct.unpack_from("<IIQQQQQQ",elf,ph+i*es)
   if k==1 and v<=a and a+n<=v+fs:return elf[o+a-v:o+a-v+n]
  raise ValueError(hex(a))
 for a,n,h in regions:assert sha(read(a,n))==h,hex(a)
 # The source/current/previous vector instructions and integer half-factor.
 assert struct.unpack("<I",read(0x347ecb4,4))[0]==0x13017ee8
 assert struct.unpack("<I",read(0x347ed4c,4))[0]==0x1e2e3900
 direct=True
 del elf
xml=R/"source_data/config/animations/moves.xml"
assert sha(xml.read_bytes())=="9fdcce0387db79376ca8506663f1f6de76cd07568e142ff3a9c2596b8c645d14"
variants=collections.defaultdict(list)
for m in ET.parse(xml).getroot().find("Moves"):
 name=m.get("Name","");clip=Path(m.get("FileName","")).stem.lower()
 if not name or not clip:continue
 try:
  f=int(m.get("FirstFrame","0"));e=int(m.get("EndFrame","0"));mid=int(m.get("MidFrames","0"))
 except ValueError:continue
 # The raw XML parser stores FirstFrame without decrement. EndFrame=0 is
 # resolved by native loader to source length-1.
 loop=m.get("Looped","0");nointerp=m.get("NoInterpolationFrames","0")
 if loop not in ("0","1") or nointerp not in ("0","1"):continue
 if f<0 or e<0 or mid<0:continue
 variants[name+"|"+clip].append(dict(first=f,end=e,midframes=mid,looped=loop=="1",no_interpolation=nointerp=="1"))
entries={k:v[0] for k,v in variants.items() if len(v)==1}
(R/"assets/data/original_regular_transition.json").write_text(json.dumps(entries,separators=(",",":")),encoding="utf-8")
(R/"src/original_regular_transition.rs").write_text(r'''//! Native EOIGMPIFAKE (0x347eb98): prepare two frames using current and
//! previous physical node positions. Regular playback follows the working
//! list, not the separate AI index conversion.
use bevy::prelude::Vec3;
use crate::transition::{Pose,N};
use serde::Deserialize;
use std::{collections::BTreeMap,sync::{Arc,OnceLock}};
#[derive(Clone,Copy,Debug,Deserialize)]
pub(crate) struct Spec{pub first:usize,pub end:usize,pub midframes:u32,pub looped:bool,pub no_interpolation:bool}
impl Spec{
 /// A bounded ordinary Regular entry may share the stored/raw cursor
 /// only when both values agree. Native 0x347e334 passes the raw value
 /// separately to 0x33f1bc8; do not silently clamp the working list.
 pub(crate) fn with_transition_entry(mut self,clip:&str,raw:i32,stored:i32)->Option<Self>{
  if self.looped||self.no_interpolation||raw!=stored{return None}
  let first=usize::try_from(raw).ok()?;
  let count=crate::original_absolute_pose::frame_count(clip)?;
  let end=if self.end==0{count.checked_sub(1)?}else{self.end};
  if end>=count||first>=end{return None}
  self.first=first;
  Some(self)
 }
}
pub(crate) fn spec(name:&str,clip:&str)->Option<Spec>{
 static DB:OnceLock<BTreeMap<String,Spec>>=OnceLock::new();
 DB.get_or_init(||serde_json::from_str(include_str!("../assets/data/original_regular_transition.json")).expect("native transition spec")).get(&format!("{name}|{clip}")).copied()
}
/// For nonnegative MidFrames, ARM64 CSINC/ASR computes floor((mid+1)/2).
/// Seed0 = current - delta*factor; seed1 = current + delta*factor.
pub(crate) fn entry_seeds<const C:usize>(current:&[Vec3;C],previous:&[Vec3;C],mid:u32)->Option<([Vec3;C],[Vec3;C])>{
 let factor=(mid.checked_add(1)?/2) as f32;
 let delta:[Vec3;C]=std::array::from_fn(|i|(current[i]-previous[i])*factor);
 Some((std::array::from_fn(|i|current[i]-delta[i]),std::array::from_fn(|i|current[i]+delta[i])))
}
#[derive(Clone,Debug)]
pub(crate) struct Regular{
 frames:Arc<Vec<Pose>>, initial:Pose, interval:u32, first:usize, shift_x:f32,
 pub(crate) age:u32,pub(crate) last_world_root:f32,
}
impl Regular{
 /// Bounded ordinary self-pivot case: native flag requesting two seeds,
 /// current and previous pose available, no mirrored node remapping,
 /// no external offset expressions, no special node mask.
 pub(crate) fn prepare(clip:&str,s:Spec,anchor:usize,current:Pose,previous:Pose)->Option<Self>{
  if s.looped||s.no_interpolation||anchor>=N{return None}
  let count=crate::original_absolute_pose::frame_count(clip)?;
  let end=if s.end==0{count.checked_sub(1)?}else{s.end};
  let first=s.first.min(end.checked_sub(1)?);
  if first!=s.first||end>=count||first>end{return None}
  let interval=crate::original_animation_playback::interval_ticks(s.midframes,1)?;
  let (a,b)=entry_seeds(&current,&previous,s.midframes)?;
  // Convert native source Y back into the port's established up-positive
  // world convention. Absolute X/Z remain intact until the Align operation.
  let mut authored=Vec::with_capacity(end-first+1);
  for i in first..=end{
   let (_,p)=crate::original_absolute_pose::raw_frame(clip,i)?;
   if p.len()!=N{return None}
   authored.push(std::array::from_fn::<_,N,_>(|j|Vec3::new(p[j].x,-p[j].y,p[j].z)));
  }
  let source=authored.first()?[anchor];
  let diff=current[anchor]-source;
  let shift=Vec3::new(diff.x,0.,diff.z);
  // BFAAMBACINF shifts only the authored frames when the seed flag is set.
  let mut frames=vec![a,b];
  for mut p in authored{for v in &mut p{*v+=shift;}frames.push(p);}
  let last_world_root=current[18].x;
  Some(Self{frames:Arc::new(frames),initial:current,interval,first,shift_x:shift.x,age:0,last_world_root})
 }
 pub(crate) fn duration(&self)->u32{
  u32::try_from(self.frames.len()-2).ok().and_then(|n|n.checked_mul(self.interval)).expect("bounded source clip")
 }
 /// Ordinary multiplier 1: generation at cursor exhaustion, one consumed
 /// sample per fixed update, then counter advances once per generated buffer.
 pub(crate) fn sample(&self,age:u32)->Option<(Pose,f32)>{
  if age==0{return Some((self.initial,self.initial[18].x-self.shift_x))}
  if age>self.duration(){return None}
  let prev=((age-1)/self.interval) as usize;
  let step=(age-1)%self.interval;
  let w=crate::original_animation_playback::SampleWeights::at(self.interval,step)?;
  let a=self.frames.get(prev)?;let b=self.frames.get(prev+1)?;let c=self.frames.get(prev+2)?;
  let p:Pose=std::array::from_fn(|i|w.vector(a[i],b[i],c[i]));
  Some((p,p[18].x-self.shift_x))
 }
 pub(crate) fn reported_index(&self,age:u32)->i32{
  let counter=if age==0{0}else{((age-1)/self.interval+1) as i32};
  crate::original_transition_state::reported_index(counter,self.first as i32,false)
 }
 pub(crate) fn finished(&self)->bool{self.age>=self.duration()}
}
/// Actual native loop triple when the end buffer is exhausted. The second
/// and third indices are explicit working-list indices, not a fresh raw
/// animation start. Kept separate until looped moves are live-eligible.
pub(crate) fn loop_sample(frames:&[Pose],last_counter:usize,first:usize,interval:u32,step:u32)->Option<Pose>{
 let center=first.checked_add(1)?;
 let (a,b,c)=(frames.get(last_counter)?,frames.get(center)?,frames.get(center.checked_add(1)?)?);
 let w=crate::original_animation_playback::SampleWeights::at(interval,step)?;
 Some(std::array::from_fn(|i|w.vector(a[i],b[i],c[i])))
}
#[cfg(test)]mod tests{
 use super::*;
 #[test]fn native_entry_seed_integer_factor(){
  let c=[Vec3::new(4.,8.,12.);N];let p=[Vec3::new(2.,5.,8.);N];
  let (a,b)=entry_seeds(&c,&p,2).unwrap();
  assert_eq!(a,p);assert_eq!(b,[Vec3::new(6.,11.,16.);N]);
  let (a,b)=entry_seeds(&c,&p,3).unwrap();
  assert_eq!(a,[Vec3::new(0.,2.,4.);N]);assert_eq!(b,[Vec3::new(8.,14.,20.);N]);
 }
 #[test]fn original_working_range_entry_and_terminal_samples(){
  let s=spec("HighPunch","high_punch").unwrap();
  let current=[Vec3::new(10.,20.,30.);N];let previous=[Vec3::new(9.,19.,29.);N];
  let r=Regular::prepare("high_punch",s,30,current,previous).unwrap();
  assert_eq!(r.sample(0).unwrap().0,current);
  let (a,b)=entry_seeds(&current,&previous,s.midframes).unwrap();
  assert_eq!(r.frames[0],a);assert_eq!(r.frames[1],b);
  assert_eq!(r.frames[2][30].x,current[30].x);assert_eq!(r.frames[2][30].z,current[30].z);
  let count=crate::original_absolute_pose::frame_count("high_punch").unwrap();
  assert_eq!(r.duration(),(count-s.first) as u32*(s.midframes+1));
  assert_eq!(r.reported_index(1),s.first as i32);
  assert_eq!(r.reported_index(r.interval+1),s.first as i32);
  assert!(r.sample(r.duration()).is_some());assert!(r.sample(r.duration()+1).is_none());
 }
 #[test]fn double_sweep_shifted_native_buffer_starts_at_selected_frame_both_facings(){
  let clip="double_sweep";
  let base=spec("DoubleSweep",clip).unwrap();
  assert_eq!(base.first,2);
  let count=crate::original_absolute_pose::frame_count(clip).unwrap();
  assert_eq!(count,31);
  let end=if base.end==0{count-1}else{base.end};
  let selector=crate::original_orientation_loop::selector("DoubleSweep",clip).unwrap();
  for facing in [1,-1]{
   for old_frame in 2..=5{
    let state=crate::original_training_descriptors::source_local_animation_state("Sweep","sweep",old_frame,2,23).unwrap();
    let entry=crate::original_training_descriptors::double_sweep_transition_entry(&state).unwrap();
    let resolved=entry.resolve_frame(Some(old_frame),base.first as i32,end as i32).unwrap();
    let shifted=base.with_transition_entry(clip,resolved.raw,resolved.stored).unwrap();
    let (_,source)=crate::original_absolute_pose::raw_frame("sweep",old_frame as usize).unwrap();
    let current:Pose=std::array::from_fn(|i|Vec3::new(source[i].x*facing as f32,-source[i].y,source[i].z));
    let previous=current.map(|p|p-Vec3::new(facing as f32,0.,0.));
    let r=Regular::prepare_oriented(clip,shifted,30,current,previous,facing,selector).unwrap();
    assert_eq!(r.first,(old_frame+1) as usize);
    assert_eq!(r.sample(0).unwrap().0,current);
    let (a,b)=entry_seeds(&current,&previous,base.midframes).unwrap();
    assert_eq!(r.frames[0],a);assert_eq!(r.frames[1],b);
    assert_eq!(r.frames.len(),end-shifted.first+3);
    assert_eq!(r.duration(),(end-shifted.first+1) as u32*(base.midframes+1));
    assert_eq!(r.reported_index(1),old_frame+1);
    assert!(r.sample(r.duration()).is_some());
   }
  }
  assert!(base.with_transition_entry(clip,-1,-1).is_none());
  assert!(base.with_transition_entry(clip,end as i32,(end-1) as i32).is_none());
  assert!(base.with_transition_entry(clip,end as i32,end as i32).is_none());
 }
 #[test]fn native_loop_uses_last_counter_not_restart_seed(){
  let f=[0.,1.,2.,3.,4.,5.].map(|x|[Vec3::splat(x);N]);
  let got=loop_sample(&f,4,1,3,0).unwrap();
  let w=crate::original_animation_playback::SampleWeights::at(3,0).unwrap();
  assert_eq!(got[0],w.vector(f[4][0],f[2][0],f[3][0]));
 }
}
''',encoding="utf-8")
def edit(path,fn):
 p=R/path;s=p.read_text(encoding="utf-8");v=fn(s);assert v!=s,path;p.write_text(v,encoding="utf-8")
def rep(s,a,b):
 assert s.count(a)==1,(a[:120],s.count(a))
 return s.replace(a,b,1)
edit("src/lib.rs",lambda s:rep(s,"#[allow(dead_code)] mod original_absolute_pose;","#[allow(dead_code)] mod original_absolute_pose;\n#[allow(dead_code)] mod original_regular_transition;"))
edit("src/combat_timing.rs",lambda s:rep(s," pub(crate) fn start_tick(self)->u32"," pub(crate) fn age(self)->u32{self.age}\n pub(crate) fn start_tick(self)->u32"))
def phys(s):
 s=rep(s,"native_sample_root:Option<f32>, pub elevation","native_sample_root:Option<f32>, native_regular:Option<crate::original_regular_transition::Regular>, pub elevation")
 s=rep(s,"fn native_live_sample(a:&Actor,lib:&Library)->Option<(crate::transition::Pose,f32)>{","fn native_live_sample(a:&Actor,lib:&Library)->Option<(crate::transition::Pose,f32)>{\n if a.motion.native_regular.is_some(){return None}")
 s=rep(s,"pub fn attacks(a:&Actor)->&'static [Attack]",r'''fn regular_entry_spec(a:&Actor,lib:&Library)->Option<(crate::original_regular_transition::Spec,usize)>{
 // Restrict the live bridge to the no-remap orientation and ordinary
 // grounded standard-rig motions with directly specified alignment.
 if a.facing!=1.||a.reaction.is_some()||a.status.slow!=0||a.status.stun!=0||a.hp<=0.||
    a.motion.elevation!=0.||a.motion.vertical_speed!=0.||a.push!=0.||
    crate::boss::flight(a)||a.motion.ragdoll.is_some()||recovering(a)||
    !(a.anim.action.free()||a.anim.action.attack()||matches!(a.anim.action,Move::Roll|Move::BackRoll)){return None}
 let clip=a.clip();let name=source_move(a)?;
 let c=lib.db.clips.get(clip)?;
 if c.fps!=30.||crate::original_absolute_pose::frame_count(clip)?!=c.frames.len(){return None}
 let row=crate::original_transition_xml::row(crate::original_transition_xml::direct_row(name,clip)?)?;
 let src=row.source.as_ref()?;let dst=row.target.as_ref()?;
 if src.object!=1||src.player!=1||dst.object!=4||dst.player!=1||
    row.axes!=Some([true,false,true])||row.has_shift_model_node(){return None}
 for o in [row.shift_x.as_ref()?,row.shift_y.as_ref()?]{if o.key.is_some()||o.literal!=0.{return None}}
 let spec=crate::original_regular_transition::spec(name,clip)?;
 let clock=crate::original_ai_state::spec(name,clip)?;
 if spec.looped||spec.no_interpolation||i32::try_from(spec.first).ok()?!=clock.first_frame||
    i32::try_from(spec.midframes).ok()?!=clock.midframes||a.anim.source_clock().is_none(){return None}
 Some((spec,src.standard_node?))
}
/// Use the immediately preceding consumed physical pose for the
/// original two-seed entry. A capture can be pending after advance();
/// in that case previous_world is one physical step too old.
fn regular_entry_previous(state:&MotionState)->Option<crate::transition::Pose>{
 if state.advanced_since_capture{state.last_world}else{state.previous_world}
}
fn regular_for_step(a:&Actor,lib:&Library,old:crate::transition::Pose)->Option<crate::original_regular_transition::Regular>{
 let (spec,anchor)=regular_entry_spec(a,lib)?;
 let age=a.anim.source_clock()?.age();
 let same=state_clip_same(a,a.clip())&&a.motion.sampled_source==source_move(a)&&a.motion.sampled_action==Some(a.anim.action);
 if same{
  if let Some(r)=&a.motion.native_regular{if age>=r.age&&age<=r.duration(){return Some(r.clone())}}
  // Only a new/restarted action may initialize an entry; never attach
  // prepared frames partway through an existing movement.
  if age>1{return None}
 }
 if age>1||a.motion.facing!=a.facing||a.motion.kinematic.is_none(){return None}
 let prev=regular_entry_previous(&a.motion)?;
 crate::original_regular_transition::Regular::prepare(a.clip(),spec,anchor,old,prev)
}
pub(crate) fn native_regular_finished(a:&Actor)->bool{
 a.motion.native_regular.as_ref().is_some_and(|r|r.finished()&&a.motion.sampled_source==source_move(a)&&
 a.motion.sampled_action==Some(a.anim.action)&&a.anim.source_clock().is_some_and(|c|c.age()==r.age))
}
pub fn attacks(a:&Actor)->&'static [Attack]''')
 s=rep(s,"let old=current_world(a,lib);let velocity=history_velocity(a,&old);",
 "let old=current_world(a,lib);let velocity=history_velocity(a,&old);\n let mut regular=regular_for_step(a,lib,old);\n let regular_sample=regular.as_ref().and_then(|r|r.sample(a.anim.source_clock()?.age()));\n if regular_sample.is_none(){regular=None;}")
 s=rep(s,"let native=if a.motion.blend.is_none()","let native=if regular.is_none()&&a.motion.blend.is_none()")
 s=rep(s,"if changed {state.blend=if state.kinematic.is_some()&&mid>0",
 "if regular.is_some(){state.blend=None;}else if changed {state.blend=if state.kinematic.is_some()&&mid>0")
 s=rep(s,"let shift=state.blend.as_mut().map(Blend::advance).unwrap_or(0.);",
 r'''if let (Some(r),Some((p,_)))=(regular.as_mut(),regular_sample.as_ref()){
  delta=p[18].x-r.last_world_root;
  r.last_world_root=p[18].x;
  r.age=a.anim.source_clock().expect("regular clock").age();
 }
 let shift=state.blend.as_mut().map(Blend::advance).unwrap_or(0.);''')
 s=rep(s,"let mut target=if let Some((local,_))=native.as_ref(){",
 r'''let mut target=if let Some((p,_))=regular_sample.as_ref(){
  let correction=a.x-p[18].x;
  std::array::from_fn(|i|Vec3::new(p[i].x+correction,p[i].y+state.elevation,p[i].z-state.depth_offset))
 }else if let Some((local,_))=native.as_ref(){''')
 s=rep(s,"state.native_sample_root=native.as_ref().map(|(_,r)|*r);",
 "state.native_sample_root=regular_sample.as_ref().or(native.as_ref()).map(|(_,r)|*r);state.native_regular=regular;")
 # Expose the native reported frame for the actual consumed entry pose.
 s=rep(s,"Some(s.sample_tick*0.5)","if let Some(r)=&s.native_regular{return Some((r.reported_index(r.age)-1).max(0) as f32)}\n Some(s.sample_tick*0.5)")
 s+=r'''
#[cfg(test)]mod native_regular_live_tests{
 use super::*;
 #[test]fn regular_entry_history_tracks_consumed_pose_not_capture_cadence(){
  let mut a=Actor::new(0.,1.,crate::inventory::Weapon::Fists);
  let previous=[Vec3::new(1.,2.,3.);crate::transition::N];
  let last=[Vec3::new(4.,5.,6.);crate::transition::N];
  let current=[Vec3::new(7.,8.,9.);crate::transition::N];
  a.motion.previous_world=Some(previous);
  a.motion.last_world=Some(last);
  a.motion.advanced_since_capture=false;
  assert_eq!(regular_entry_previous(&a.motion),Some(previous));
  a.motion.advanced_since_capture=true;
  let p=regular_entry_previous(&a.motion).unwrap();
  assert_eq!(p,last);
  let (seed0,seed1)=crate::original_regular_transition::entry_seeds(&current,&p,2).unwrap();
  for i in 0..crate::transition::N{
   assert_eq!(seed0[i],last[i]);
   assert_eq!(seed1[i],current[i]+(current[i]-last[i]));
  }
  // With capture performed, the same immediately preceding pose must
  // produce identical seeds. Never fabricate missing history.
  a.motion.previous_world=Some(last);
  a.motion.last_world=Some(current);
  a.motion.advanced_since_capture=false;
  assert_eq!(regular_entry_previous(&a.motion),Some(p));
  a.motion.previous_world=None;
  assert!(regular_entry_previous(&a.motion).is_none());
 }
 #[test]fn real_punch_entry_uses_prepared_frames_not_legacy_blend(){
  use crate::assets::{ClipDb,Library};
  let mut db:ClipDb=serde_json::from_str(include_str!("../assets/fight/clips.json")).unwrap();
  crate::equipment::add_clips(&mut db);crate::ragdoll::add_clips(&mut db);
  let lib=Library{db,pages:vec![],bg:Handle::default(),front:Handle::default()};
  let mut a=Actor::new(0.,1.,crate::inventory::Weapon::Fists);
  // Establish two physical captures before entering the attack.
  for _ in 0..2{advance(&mut a,true,&lib);capture(&mut a,&lib);}
  a.anim.set(Move::Punch);
  let w=crate::combat_timing::window(&a,&lib).unwrap();a.anim.begin_source(w);
  let c=a.anim.clock.as_mut().unwrap();c.advance(true);a.anim.tick=c.tick();
  advance(&mut a,true,&lib);
  let r=a.motion.native_regular.as_ref().expect("real punch must use native entry");
  assert!(a.motion.blend.is_none());
  assert_eq!(r.age,1);
  let (p,root)=r.sample(1).unwrap();
  let actual=current_world(&a,&lib);
  for i in 0..crate::transition::N{assert!(actual[i].distance(Vec3::new(p[i].x+a.x-p[18].x,p[i].y,p[i].z))<0.001);}
  assert_eq!(a.motion.native_sample_root,Some(root));
  assert_eq!(sampled_move_frame(&a),Some((r.reported_index(1)-1).max(0) as f32));
 }
}
'''
 return s
edit("src/physics.rs",phys)
def core(s):
 s=rep(s,'let c=a.anim.clock.as_mut().expect("source clock");\n  if c.done(){true}',
 'let native_finished=physics::native_regular_finished(a);\n  let c=a.anim.clock.as_mut().expect("source clock");\n  if c.done()||native_finished{true}')
 return s
edit("src/core.rs",core)
report={"native_sha256":SHA,"direct_region_verification":direct,
 "native_regions":[{"va":hex(a),"length":hex(n),"sha256":h} for a,n,h in regions],
 "direct_xml_specs":len(entries),"explicit_looped_specs":sum(s["looped"] for s in entries.values()),
 "entry_seed":"current +/- (current-previous)*floor((MidFrames+1)/2), all nodes",
 "native_raw_range":"FirstFrame raw index through EndFrame inclusive; default end count-1",
 "live_regular_entry":True,
 "live_scope":"grounded +1 orientation, ordinary self-pivot direct XML, zero offsets, standard raw 67 nodes, captured prior pose, no status/dedicated path; previous guarded interior path retained elsewhere",
 "regular_finish":"consumed native buffer duration stops the supported move; old fixed clock still schedules existing event windows",
 "loop_kernel":"last counter, first+1, first+2 working list triple; not enabled live for explicit looped moves",
 "limitations":["Native model mask and mirror pair remapping not yet fully integrated","Captured port history is not proof of native solver previous-node equivalence","Existing event window scheduler remains; native dispatch and multiplier transitions still need parity traces","NoInterpolationFrames and special/looped entries remain on existing path","No full removal of fallback blend or device parity claim"]}
(R/"analysis/native_regular_transition_report.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
print("Native regular transition: real entry seed and raw working buffer; bounded live activation; explicit loop kernel")
