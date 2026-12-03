#!/usr/bin/env python3
"""BFAAMBACINF and 0x3481030: exact native-space alignment primitives.
No default actor or anchor mapping is introduced into the Rust battle loop.
"""
import json,os,hashlib,struct,zipfile
from pathlib import Path
R=Path(os.environ.get("PROJECT_DIR",".")).resolve()
identity=json.loads((R/"analysis/original_ai_native_identity.json").read_text())
sha="989303f321fc6abfc8dc4e7a15fb348b5038adc2a042b93aa7f7d36de98ed4d9"
assert identity["release_native_sha256"]==sha
regions=[
 (0x347d720,0x668,"fb3e50bed30b36a1132c74576cd8c4af7f90cce4ab17c163f9105265b3d42e6a"),
 (0xd0d9c5,0x8,"c5cda10e378bef1a95ce1a498f3346c1b3f69e48bda33b1ff3a1091ede2e5b41"),
 (0x347dd88,0x140,"ba7a14afd3377c15d8c5bccdbf70526b192d4962b8668e1d7c00220ebb22f913"),
 (0x347dec8,0x64,"75b624a413279b7b4b7d20ee56599818ce9e650efc8f89f74e523d7fe7bb5b7a"),
 (0x349b4b4,0x11c,"ac84b75fc64c2ad91da69279bc946fad274e241cee7f57ec0cfdd51d5d526dea"),
 (0x2fa64d8,0x20,"7b098291e35e4dd98c54004a4c495a0467efcd1091485271a69ba861ffd81ec4"),
 (0x2fa5f90,0xa0,"646404a30cec631e37c099e06b2585301d63d21ca22a44a2c2e9e3e4073733fc"),
 (0x2fa6c98,0x34,"d70e02beb0ce80a332d318de75adc99e5b423c8f56bea495f0b591b579ed7228"),
 (0x3481030,0x248,"7f4c6b41e409310be87a9f7945d0fbd7ea98f00b95c5bb70f964c64d181a557d"),
]
# The earlier interval patch checks the complete ELF digest on every build.
# Also verify each region directly if the exact APK is supplied as a single file.
p=Path(os.environ["RF_ORIGINAL_APK"])
if p.is_dir():
 apks=list(p.glob("*.apk"));p=apks[0] if len(apks)==1 else p
direct=False
if p.is_file() and p.suffix.lower()==".apk":
 with zipfile.ZipFile(p) as z:b=z.read("lib/arm64-v8a/libil2cpp.so")
 assert hashlib.sha256(b).hexdigest()==sha
 ph=struct.unpack_from("<Q",b,32)[0];es,ct=struct.unpack_from("<HH",b,54)
 def read(a,n):
  for i in range(ct):
   k,fl,o,v,_,fs,_,_=struct.unpack_from("<IIQQQQQQ",b,ph+i*es)
   if k==1 and v<=a and a+n<=v+fs:return b[o+a-v:o+a-v+n]
  raise ValueError(hex(a))
 for a,n,h in regions:assert hashlib.sha256(read(a,n)).hexdigest()==h,hex(a)
 assert read(0xd0d9c5,8)==bytes([0,53,29,34,0,25,12,16])
 direct=True
 del b
(R/"src/original_entry_alignment.rs").write_text(r'''//! Original native-space entry alignment, not Bevy world coordinates.
//! IADCIOMJMEI.BEPCAGDBHIB and FOEDLNHCMNF.BFAAMBACINF (0x347d720).
use bevy::prelude::Vec3;
#[derive(Clone,Copy,Debug,PartialEq,Eq)]
#[repr(i32)]
pub(crate) enum Object{None=0,Nodes=1,Wall=2,Animation=3,Pivot=4}
#[derive(Clone,Copy,Debug,PartialEq,Eq)]
pub(crate) enum ModelRef{This,Other,Parent,Unsupported}
/// KAOPAMBEDJL: both 0 and 1 return self; 2 loads +0x20, 3 loads +0x18.
/// The destination alone falls back to self if the resulting reference is null.
pub(crate) fn model_ref(value:i32)->ModelRef{
 match value{0|1=>ModelRef::This,2=>ModelRef::Other,3=>ModelRef::Parent,_=>ModelRef::Unsupported}
}
/// The alternate node is selected only when the reference actor's +0x80
/// flag is set AND the alternate index is nonnegative.
pub(crate) fn node_index(normal:i32,alternate:i32,flag:bool)->i32{
 if flag&&alternate>=0{alternate}else{normal}
}
/// First selector uses frame 2 of the working list; invalid node index -> 0.
pub(crate) fn source_node_index(normal:i32,alternate:i32,flag:bool,len:usize)->Option<usize>{
 let i=node_index(normal,alternate,flag);
 if len==0{None}else if i<0||i as usize>=len{Some(0)}else{Some(i as usize)}
}
/// 0x347d948..0x347d96c and 0x347da28..0x347da48.
/// equal is result of the original string comparison, not a guessed wall name.
pub(crate) fn wall_x(facing:i32,equal:bool,field128:f32,field12c:f32)->f32{
 if (facing!=1)^equal{field128}else{field12c}
}
/// 0x347d818..0x347d970: first object; its node and pivot positions
/// are looked up in frame 2, using the explicitly resolved indices.
pub(crate) fn source(mode:Object,frame2:&[Vec3],node:usize,pivot:usize,
 facing:i32,wall_equal:bool,left:f32,right:f32)->Option<Vec3>{
 Some(match mode{
 Object::None|Object::Animation=>Vec3::ZERO,
 Object::Nodes=>*frame2.get(node)?,
 Object::Pivot=>*frame2.get(pivot)?,
 Object::Wall=>Vec3::new(-wall_x(facing,wall_equal,left,right),0.,0.),
 })
}
/// 0x347d970..0x347da4c: second object; node position is native +0x38,
/// Animation reads the actor's +0xf0 vector; missing pivot yields zero.
pub(crate) fn target(mode:Object,node:Option<Vec3>,animation:Option<Vec3>,pivot:Option<Vec3>,
 facing:i32,wall_equal:bool,left:f32,right:f32)->Option<Vec3>{
 Some(match mode{
 Object::None=>Vec3::ZERO,
 Object::Nodes=>node?,
 Object::Wall=>Vec3::new(wall_x(facing,wall_equal,left,right),0.,0.),
 Object::Animation=>animation?,
 Object::Pivot=>pivot.unwrap_or(Vec3::ZERO),
 })
}
#[derive(Clone,Copy,Debug,PartialEq)]
pub(crate) struct Alignment{pub target_x:f32,pub difference:Vec3,pub translation:Vec3}
/// 0x347da4c..0x347db74. Offset expressions must be evaluated using
/// PNJAEJJLGLC.ANFODBBMAAL before calling; None is a null expression.
pub(crate) fn alignment(src:Vec3,mut dst:Vec3,facing:i32,ox:Option<f32>,oy:Option<f32>,use_diff:[bool;3])->Alignment{
 if let Some(x)=ox{dst.x+=x*facing as f32;}
 if let Some(y)=oy{dst.y+=y;}
 let difference=dst-src;
 let translation=Vec3::new(if use_diff[0]{difference.x}else{ox.unwrap_or(0.)},
 if use_diff[1]{difference.y}else{oy.unwrap_or(0.)},if use_diff[2]{difference.z}else{0.});
 Alignment{target_x:dst.x,difference,translation}
}
/// FAMNIOOBAKP.JPGDADHAINC: shift all nodes of frames starting
/// at twice the native +0x18 flag (0 or 2), preserving the seed poses.
pub(crate) fn translate_frames(frames:&mut [Vec<Vec3>],flag18:bool,shift:Vec3){
 for f in frames.iter_mut().skip(if flag18{2}else{0}){for p in f{*p+=shift;}}
}
/// BFAAMBACINF named-node follow-up: two separate differences from
/// the translated frame-2 node, using native +0x38 and +0x40 positions.
pub(crate) fn named_node_deltas(frame2_node:Vec3,position38:Vec3,position40:Vec3)->(Vec3,Vec3){
 (frame2_node-position38,frame2_node-position40)
}
/// 0x3481030: apply parent correction if present; otherwise, when the
/// native interval predicate is false, enforce bounds on the selected node.
/// A true predicate with no parent is a no-op (preserve stored correction).
#[derive(Clone,Copy,Debug,PartialEq)]
pub(crate) enum Correction{Keep,Reset,Shift{delta:f32,store:bool}}
pub(crate) fn spatial_correction(counter:usize,len:usize,node_x:f32,left:f32,right:f32,
 left_margin:i32,right_margin:i32,parent:Option<f32>,predicate:bool)->Correction{
 if counter.checked_add(2).is_none_or(|i|i>=len){return Correction::Reset}
 if let Some(delta)=parent{return Correction::Shift{delta,store:false}}
 if predicate{return Correction::Keep}
 let lo=left+left_margin as f32;let hi=right-right_margin as f32;
 let delta=if node_x<lo{node_x-lo}else if node_x>hi{node_x-hi}else{return Correction::Reset};
 Correction::Shift{delta,store:true}
}
/// Only native list frames counter+2 and counter+3 are shifted in X.
pub(crate) fn apply_spatial(frames:&mut [Vec<Vec3>],counter:usize,delta:f32){
 if let Some(start)=counter.checked_add(2){for f in frames.iter_mut().skip(start).take(2){for p in f{p.x-=delta;}}}
}
#[cfg(test)]mod tests{
 use super::*;
 #[test]fn object_selectors(){
  let p=[Vec3::X,Vec3::Y,Vec3::Z];
  assert_eq!(source(Object::Nodes,&p,1,2,1,false,-10.,10.),Some(Vec3::Y));
  assert_eq!(source(Object::Pivot,&p,1,2,1,false,-10.,10.),Some(Vec3::Z));
  assert_eq!(source(Object::Animation,&p,1,2,1,false,-10.,10.),Some(Vec3::ZERO));
  assert_eq!(source(Object::Wall,&p,1,2,1,false,-10.,10.),Some(Vec3::new(-10.,0.,0.)));
  assert_eq!(target(Object::Wall,None,None,None,-1,false,-10.,10.),Some(Vec3::new(-10.,0.,0.)));
  assert_eq!(target(Object::Pivot,None,None,None,1,false,-10.,10.),Some(Vec3::ZERO));
  assert_eq!(target(Object::Animation,None,Some(Vec3::Y),None,1,false,-10.,10.),Some(Vec3::Y));
 }
 #[test]fn actor_and_alternate_node(){
  assert_eq!(model_ref(0),ModelRef::This);assert_eq!(model_ref(2),ModelRef::Other);
  assert_eq!(model_ref(3),ModelRef::Parent);assert_eq!(model_ref(4),ModelRef::Unsupported);
  assert_eq!(node_index(1,2,true),2);assert_eq!(node_index(1,-1,true),1);
  assert_eq!(source_node_index(-1,-1,false,3),Some(0));assert_eq!(source_node_index(9,2,false,3),Some(0));
 }
 #[test]fn offsets_and_axis_flags(){
  let a=alignment(Vec3::new(1.,2.,3.),Vec3::new(10.,20.,30.),-1,Some(2.),Some(4.),[true,false,true]);
  assert_eq!(a.target_x,8.);assert_eq!(a.difference,Vec3::new(7.,22.,27.));
  assert_eq!(a.translation,Vec3::new(7.,4.,27.));
  assert_eq!(alignment(Vec3::ZERO,Vec3::ZERO,-1,Some(2.),None,[false;3]).translation,Vec3::new(2.,0.,0.));
 }
 #[test]fn seed_frames_and_named_node(){
  let mut f=vec![vec![Vec3::ZERO;2];5];translate_frames(&mut f,true,Vec3::ONE);
  assert_eq!(f[1][0],Vec3::ZERO);assert_eq!(f[2][1],Vec3::ONE);
  assert_eq!(named_node_deltas(Vec3::ONE,Vec3::X,Vec3::Y),(Vec3::new(0.,1.,1.),Vec3::new(1.,0.,1.)));
 }
 #[test]fn spatial_only_two_frames(){
  assert_eq!(spatial_correction(0,6,-12.,-10.,10.,1,1,None,false),Correction::Shift{delta:-3.,store:true});
  assert_eq!(spatial_correction(0,6,12.,-10.,10.,1,1,None,false),Correction::Shift{delta:3.,store:true});
  assert_eq!(spatial_correction(0,6,0.,-10.,10.,1,1,None,true),Correction::Keep);
  assert_eq!(spatial_correction(4,6,0.,-10.,10.,1,1,None,false),Correction::Reset);
  let mut f=vec![vec![Vec3::ONE];6];apply_spatial(&mut f,1,3.);
  assert_eq!(f[2][0],Vec3::ONE);assert_eq!(f[3][0],Vec3::new(-2.,1.,1.));
  assert_eq!(f[4][0],f[3][0]);assert_eq!(f[5][0],Vec3::ONE);
 }
}
''',encoding="utf-8")
p=R/"src/lib.rs";s=p.read_text();a="#[allow(dead_code)] mod original_transition_state;"
assert s.count(a)==1;p.write_text(s.replace(a,a+"\n#[allow(dead_code)] mod original_entry_alignment;"))
report={"native_sha256":sha,"direct_region_verification":direct,
 "regions":[{"va":hex(a),"length":hex(n),"sha256":h} for a,n,h in regions],
 "selectors":{"ObjectNone":0,"ObjectNodes":1,"ObjectWall":2,"ObjectAnimation":3,"ObjectPivot":4},
 "source_jump_targets":["0x347d848","0x347d91c","0x347d8bc","0x347d8d0"],
 "target_jump_targets":["0x347d998","0x347d9fc","0x347d9c8","0x347d9d8"],
 "translation":"destination minus source, axis flags or raw expression offset; apply to all nodes from 2*flag18",
 "spatial":"subtract correction from X of frames counter+2 and counter+3",
 "live_native_interpolator":False,
 "remaining":["Bind actual XML parser fields and evaluate PNJAEJJLGLC offsets","Resolve actual native model references and named-node coordinate representations","Prove conversion from native working-frame indices and native coordinates to imported Rust poses","Connect native state machine and collision/AI event indices after differential verification"]}
(R/"analysis/native_entry_alignment_report.json").write_text(json.dumps(report,indent=2))
print("Native entry alignment: four object selectors, model/node resolution, XYZ translation and two-frame wall correction; not yet enabled live")
