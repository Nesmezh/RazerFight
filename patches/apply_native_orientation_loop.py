#!/usr/bin/env python3
"""Source-locked orientation and repeat handling.
ARM64: MKOAKJBABIJ.IBDHACHOPIC constructs _1/_2 pairs; FOEDLNHCMNF
compares relative X ordering after reflection, then swaps authored nodes.
The ordinary repeat buffer is modeled independently of legacy AI clock.
Explicit Looped projectile moves still require their dedicated event controller.
"""
import json,os,struct,hashlib,zipfile,collections,xml.etree.ElementTree as ET
from pathlib import Path
R=Path(os.environ.get("PROJECT_DIR",".")).resolve()
SHA="989303f321fc6abfc8dc4e7a15fb348b5038adc2a042b93aa7f7d36de98ed4d9"
def sha(b):return hashlib.sha256(b).hexdigest()
identity=json.loads((R/"analysis/original_ai_native_identity.json").read_text())
assert identity["release_native_sha256"]==SHA
regions=[
 (0x33f1700,0x2a4,"de6df98b1241f2f4fc006dc4b0b47c6e27900c1e7265fcfeadc4e8ebb967e8fa"),
 (0x347f560,0x30,"e548dfa5598a64fde212682e37bc14b187283eab48213032da0fb1d8e191fe8a"),
 (0x34804d4,0x168,"44e52a2c1053eed2f347727387c67a50c8d6959b527fdf8abfccee654ec6b7e5"),
 (0x347f090,0x140,"af916d56eb4fb9939978a87a4846cc3df98b3c38f258919e11692b75f7494aae"),
 (0x348199c,0x244,"cd2b108831605419cec27596c155e27a58fb352258437282eb285f2a4a9b635d"),
 (0x33f2ec8,0x164,"7700d19f04651fc0e6a2e38d0da5e333c080fa91e27b8f0d45522a6f3780c85a"),
 (0x32b6450,0x434,"b033bffe0cd2f81b9887d683c5a25ca59402807a555d968eff8d090a73ea2c92"),
 (0x32b80a0,0x16c,"3f12e65627b3718e102e7e4083b321881f8e9563de1a2638bc33f5d4a2e67889"),
 (0x349b0bc,0xf8,"d0eb52867a1a14d0e448cb577d0e90709bcb12afe737c63d0924cc11d4187628"),
]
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
 # NAKIMBDKMKM has two distinct terminal repeat paths. Pin the
 # instructions for the queue-drained-after-consume and empty-on-entry
 # cases, including counter writes and immediate sample dispatch.
 repeat_ops={
  0x3481a30:0x360004c0,0x3481a38:0x97fffb2d,
  0x3481a68:0x97ffedbf,0x3481a6c:0x37000b20,
  0x3481a74:0x11000908,0x3481a78:0x6b14011f,
  0x3481aa4:0x11000402,0x3481ab0:0x97ffed20,
  0x3481ac0:0xb9007260,0x3481ac4:0x14000043,
  0x3481ae4:0x6b14011f,0x3481b10:0x11000402,
  0x3481b1c:0x97ffed05,0x3481b2c:0x11000408,
  0x3481b34:0xb9007268,0x3481b38:0x97fffaed,
  0x3481b44:0xb9007a68,
 }
 for a,w in repeat_ops.items():assert struct.unpack("<I",read(a,4))[0]==w,hex(a)
 # Actual native string literals resolved from IL2CPP metadata:
 # _1, _2, '2', '1', empty.
 for va,t in [(0x40bc868,0x421dde0),(0x40bc838,0x421dde8),(0x408ec90,0x4202b18),(0x408db78,0x4202058),(0x408b3c0,0x41fed28)]:
  assert struct.unpack("<Q",read(va,8))[0]==t
 direct=True
 del elf
sk=R/"source_data/equipment/mdl_skeleton.xml"
assert sha(sk.read_bytes())=="c8e77fd9b5d3808b1c730d2f9d65e49c40470e5bbcf1af8f745d6c30a88e78fc"
names=[e.tag for e in ET.parse(sk).getroot().find("Nodes")]
assert len(names)==67 and len(set(names))==67
assert names==[e["name"] for e in json.loads((R/"assets/equipment/ragdoll.json").read_text())["nodes"]]
# Exact native pair construction in source node order. The native parser
# tests the final two characters for "_1", then finds the prefix + "_2".
pairs=[[i,names.index(n[:-2]+"_2")] for i,n in enumerate(names) if n.endswith("_1") and n[:-2]+"_2" in names]
assert [31,30] in pairs and [3,2] in pairs
assert len({i for pair in pairs for i in pair})==2*len(pairs)
xml=R/"source_data/config/animations/moves.xml"
assert sha(xml.read_bytes())=="9fdcce0387db79376ca8506663f1f6de76cd07568e142ff3a9c2596b8c645d14"
variants=collections.defaultdict(list);explicit_loops=[]
for m in ET.parse(xml).getroot().find("Moves"):
 name=m.get("Name","");clip=Path(m.get("FileName","")).stem.lower()
 if not name or not clip:continue
 if m.get("Looped")=="1":explicit_loops.append({"name":name,"clip":clip,"no_interpolation":m.get("NoInterpolationFrames")=="1"})
 node=m.get("MirrorNode","")
 variants[name+"|"+clip].append(node)
mirror={}
for k,v in variants.items():
 if len(v)!=1:continue
 n=v[0]
 if not n:
  # No explicit node: parser's empty mirror selector disables this comparison.
  mirror[k]={"disabled":True,"indices":None}
 elif n in names and n[-1:] in ("1","2"):
  alt=n[:-1]+("2" if n.endswith("1") else "1")
  if alt in names and [names.index(n if n.endswith("1") else alt),names.index(alt if n.endswith("1") else n)] in pairs:
   mirror[k]={"disabled":False,"indices":[names.index(n),names.index(alt)]}
(R/"assets/data/original_orientation.json").write_text(json.dumps({"pairs":pairs,"mirror":mirror},separators=(",",":")),encoding="utf-8")
(R/"src/original_orientation_loop.rs").write_text(r'''//! Original reflection, mirror ordering predicate and non-special repeat cursor.
use crate::transition::{Pose,N};
use serde::Deserialize;
use std::{collections::BTreeMap,sync::OnceLock};
#[derive(Clone,Copy,Debug,Deserialize)]
pub(crate) struct Selector{pub disabled:bool,pub indices:Option<[usize;2]>}
#[derive(Deserialize)]struct Catalog{pairs:Vec<[usize;2]>,mirror:BTreeMap<String,Selector>}
fn catalog()->&'static Catalog{static DB:OnceLock<Catalog>=OnceLock::new();DB.get_or_init(||serde_json::from_str(include_str!("../assets/data/original_orientation.json")).expect("native mirror catalog"))}
pub(crate) fn selector(name:&str,clip:&str)->Option<Selector>{catalog().mirror.get(&format!("{name}|{clip}")).copied()}
pub(crate) fn counterpart(index:usize)->Option<usize>{catalog().pairs.iter().find_map(|&[a,b]|if a==index{Some(b)}else if b==index{Some(a)}else{None})}
/// FOEDLNHCMNF 0x3480608..0x348062c: CSET GE, CSET GE, EOR.
pub(crate) fn swap_needed(current_first:f32,current_second:f32,frame_first:f32,frame_second:f32)->bool{
 (current_first>=current_second)^(frame_first>=frame_second)
}
/// Reflection is independent of swapping. Only authored frames are
/// passed here; the two captured entry seeds must not be reflected.
pub(crate) fn orient(frames:&mut [Pose],current:&Pose,facing:i32,sel:Selector)->Option<bool>{
 if !matches!(facing,1|-1)||frames.is_empty(){return None}
 if facing==-1{for f in frames.iter_mut(){for v in f{v.x=-v.x;}}}
 let swap=if sel.disabled{false}else{
  let [named,other]=sel.indices?;
  if named>=N||other>=N{return None}
  // 0x34804d4 receives the paired node as first argument, named node second.
  swap_needed(current[other].x,current[named].x,frames[0][other].x,frames[0][named].x)
 };
 if swap{for f in frames{for &[a,b] in &catalog().pairs{f.swap(a,b);}}}
 Some(swap)
}
#[derive(Clone,Copy,Debug,PartialEq,Eq)]
pub(crate) struct Buffer{pub previous:usize,pub center:usize,pub next:usize,pub counter_after:usize,pub looped:bool}
/// Exact terminal ordinary repeat paths in FOEDLNHCMNF::NAKIMBDKMKM.
/// When a sample was just consumed, the new queue is generated but not
/// consumed again in the same update (0x3481a64..0x3481ac4).
/// When the queue was empty on entry, refill also consumes one sample
/// (0x3481ac8..0x3481b48). These are not the special flag branch.
#[derive(Clone,Copy,Debug,PartialEq,Eq)]
pub(crate) struct RepeatRefill{
 pub buffer:Buffer,
 pub consume_now:bool,
}
pub(crate) fn terminal_repeat_refill(counter:usize,list_len:usize,first:usize,queue_just_drained:bool)->Option<RepeatRefill>{
 if counter>=list_len||counter.checked_add(2)?<list_len{return None}
 let center=first.checked_add(1)?;
 let next=center.checked_add(1)?;
 if next>=list_len{return None}
 let consume_now=!queue_just_drained;
 // Native stores first if it already consumed this update, otherwise
 // first+1 before consuming the new queue. No second sample on a tick.
 let counter_after=if consume_now{center}else{first};
 Some(RepeatRefill{buffer:Buffer{previous:counter,center,next,counter_after,looped:true},consume_now})
}
/// Sample-oriented lookup: the caller asks for a sample, so use the
/// empty-on-entry branch. Queue scheduling uses terminal_repeat_refill.
pub(crate) fn next_buffer(counter:usize,list_len:usize,first:usize,repeat:bool)->Option<Buffer>{
 if counter>=list_len{return None}
 let next=counter.checked_add(2)?;
 if next<list_len{return Some(Buffer{previous:counter,center:counter+1,next,counter_after:counter+1,looped:false})}
 if !repeat{return None}
 Some(terminal_repeat_refill(counter,list_len,first,false)?.buffer)
}
/// Return a regular buffer triple and substep for a one-based sample age.
pub(crate) fn phase(age:u32,interval:u32,list_len:usize,first:usize,repeat:bool)->Option<(Buffer,u32)>{
 if age==0||interval==0||list_len<3{return None}
 let block=usize::try_from((age-1)/interval).ok()?;
 let ordinary=list_len-2;
 let counter=if block<ordinary{block}else{
  if !repeat{return None}
  // First repeat buffer starts at exhausted counter. Following buffers
  // advance from first+1 through the last valid ordinary triple.
  let center=first.checked_add(1)?;
  let cycle=ordinary.checked_sub(first)?;
  if cycle==0||center.checked_add(1)?>=list_len{return None}
  let k=(block-ordinary)%cycle;
  if k==0{ordinary}else{center.checked_add(k-1)?}
 };
 Some((next_buffer(counter,list_len,first,repeat)?,(age-1)%interval))
}
#[cfg(test)]mod tests{
 use super::*;
 use bevy::prelude::Vec3;
 #[test]fn source_pair_lookup_and_predicate(){
  assert_eq!(counterpart(31),Some(30));assert_eq!(counterpart(30),Some(31));
  assert_eq!(counterpart(18),None);
  assert_eq!(selector("HighPunch","high_punch").unwrap().indices,Some([31,30]));
  assert!(!swap_needed(0.,2.,3.,5.));assert!(swap_needed(2.,0.,3.,5.));
  assert!(!swap_needed(2.,2.,3.,3.));assert!(swap_needed(2.,2.,3.,4.));
 }
 #[test]fn source_orientation_and_swap_are_separate(){
  let mut raw=[Vec3::ZERO;N];raw[31]=Vec3::new(4.,5.,6.);raw[30]=Vec3::new(1.,2.,3.);
  let sel=Selector{disabled:false,indices:Some([31,30])};
  let mut right=[raw];assert_eq!(orient(&mut right,&raw,1,sel),Some(false));assert_eq!(right[0],raw);
  let current=raw.map(|v|Vec3::new(-v.x,v.y,v.z));
  let mut left=[raw];assert_eq!(orient(&mut left,&current,-1,sel),Some(false));assert_eq!(left[0],current);
  let mut reversed=[raw];assert_eq!(orient(&mut reversed,&raw,-1,sel),Some(true));
  assert_eq!(reversed[0][31],current[30]);assert_eq!(reversed[0][30],current[31]);
 }
 #[test]fn native_terminal_refill_distinguishes_queue_consumption_order(){
  let after_sample=terminal_repeat_refill(6,8,2,true).unwrap();
  let before_sample=terminal_repeat_refill(6,8,2,false).unwrap();
  assert_eq!((after_sample.buffer.previous,after_sample.buffer.center,after_sample.buffer.next),(6,3,4));
  assert_eq!((before_sample.buffer.previous,before_sample.buffer.center,before_sample.buffer.next),(6,3,4));
  assert_eq!((after_sample.buffer.counter_after,after_sample.consume_now),(2,false));
  assert_eq!((before_sample.buffer.counter_after,before_sample.consume_now),(3,true));
  assert_eq!(next_buffer(6,8,2,true),Some(before_sample.buffer));
 }
 #[test]fn terminal_repeat_rejects_nonterminal_or_invalid_indices(){
  assert_eq!(terminal_repeat_refill(5,8,2,true),None);
  assert_eq!(terminal_repeat_refill(8,8,2,false),None);
  assert_eq!(terminal_repeat_refill(6,8,6,false),None);
  assert_eq!(terminal_repeat_refill(usize::MAX,8,2,true),None);
 }
 #[test]fn repeat_buffer_keeps_terminal_predecessor_and_correct_cursor(){
  let len=8;let first=2;let interval=3;
  let (last,k)=phase(18,interval,len,first,true).unwrap();
  assert_eq!((last.previous,last.center,last.next,last.counter_after,k),(5,6,7,6,2));
  let (repeat,k)=phase(19,interval,len,first,true).unwrap();
  assert_eq!((repeat.previous,repeat.center,repeat.next,repeat.counter_after,k),(6,3,4,3,0));
  assert!(repeat.looped);
  let (after,k)=phase(22,interval,len,first,true).unwrap();
  assert_eq!((after.previous,after.center,after.next,after.counter_after,k),(3,4,5,4,0));
  assert_eq!(phase(31,interval,len,first,true).unwrap().0,repeat);
  assert!(phase(19,interval,len,first,false).is_none());
 }
}
''',encoding="utf-8")
def edit(path,fn):
 p=R/path;s=p.read_text(encoding="utf-8");v=fn(s);assert v!=s,path;p.write_text(v,encoding="utf-8")
def rep(s,a,b):
 assert s.count(a)==1,(a[:120],s.count(a))
 return s.replace(a,b,1)
edit("src/lib.rs",lambda s:rep(s,"#[allow(dead_code)] mod original_regular_transition;","#[allow(dead_code)] mod original_regular_transition;\n#[allow(dead_code)] mod original_orientation_loop;"))
def regular(s):
 s=rep(s,"first:usize, shift_x:f32,","first:usize, shift_x:f32, facing:f32, looped:bool,")
 s=rep(s,"  if s.looped||s.no_interpolation||anchor>=N{return None}",
 r'''  Self::prepare_oriented(clip,s,anchor,current,previous,1,crate::original_orientation_loop::Selector{disabled:true,indices:None})
 }
 pub(crate) fn prepare_oriented(clip:&str,s:Spec,anchor:usize,current:Pose,previous:Pose,
 facing:i32,selector:crate::original_orientation_loop::Selector)->Option<Self>{
  if s.no_interpolation||anchor>=N{return None}''')
 s=rep(s,"  let source=authored.first()?[anchor];\n  let diff=current[anchor]-source;",
 r'''  let swapped=crate::original_orientation_loop::orient(&mut authored,&current,facing,selector)?;
  let anchor=if swapped{crate::original_orientation_loop::counterpart(anchor).unwrap_or(anchor)}else{anchor};
  let source=authored.first()?[anchor];
  let diff=current[anchor]-source;''')
 s=rep(s,"Some(Self{frames:Arc::new(frames),initial:current,interval,first,shift_x:shift.x,age:0,last_world_root})",
 "Some(Self{frames:Arc::new(frames),initial:current,interval,first,shift_x:shift.x,facing:facing as f32,looped:s.looped,age:0,last_world_root})")
 s=rep(s,"if age==0{return Some((self.initial,self.initial[18].x-self.shift_x))}\n  if age>self.duration(){return None}\n  let prev=((age-1)/self.interval) as usize;\n  let step=(age-1)%self.interval;\n  let w=crate::original_animation_playback::SampleWeights::at(self.interval,step)?;\n  let a=self.frames.get(prev)?;let b=self.frames.get(prev+1)?;let c=self.frames.get(prev+2)?;",
 r'''if age==0{return Some((self.initial,(self.initial[18].x-self.shift_x)*self.facing))}
  let (buffer,step)=crate::original_orientation_loop::phase(age,self.interval,self.frames.len(),self.first,self.looped)?;
  let w=crate::original_animation_playback::SampleWeights::at(self.interval,step)?;
  let a=self.frames.get(buffer.previous)?;let b=self.frames.get(buffer.center)?;let c=self.frames.get(buffer.next)?;''')
 s=rep(s,"Some((p,p[18].x-self.shift_x))","Some((p,(p[18].x-self.shift_x)*self.facing))")
 s=rep(s,"let counter=if age==0{0}else{((age-1)/self.interval+1) as i32};",
 "let counter=crate::original_orientation_loop::phase(age,self.interval,self.frames.len(),self.first,self.looped).map(|(b,_)|b.counter_after as i32).unwrap_or(0);")
 s=rep(s,"pub(crate) fn finished(&self)->bool{self.age>=self.duration()}","pub(crate) fn finished(&self)->bool{!self.looped&&self.age>=self.duration()}")
 return s
edit("src/original_regular_transition.rs",regular)
def physics(s):
 s=rep(s,"// Restrict the live bridge to the no-remap orientation and ordinary",
 "// Restrict the live bridge to standard-rig, source-resolved orientation and ordinary")
 s=rep(s,"if a.facing!=1.||a.reaction.is_some()","if !matches!(a.facing,1.0|-1.0)||a.reaction.is_some()")
 s=rep(s,"Some((spec,src.standard_node?))","crate::original_orientation_loop::selector(name,clip)?;\n Some((spec,src.standard_node?))")
 s=rep(s,"crate::original_regular_transition::Regular::prepare(a.clip(),spec,anchor,old,prev)",
 "let selector=crate::original_orientation_loop::selector(source_move(a)?,a.clip())?;\n crate::original_regular_transition::Regular::prepare_oriented(a.clip(),spec,anchor,old,prev,a.facing as i32,selector)")
 # For a facing change the previous capture is still the actual physical
 # pose, not a local clip. Allow it as the original entry seed only when
 # the action is truly new; the current movement's orientation is never
 # silently reset halfway through a move.
 s=rep(s,"if age>1||a.motion.facing!=a.facing||a.motion.kinematic.is_none(){return None}",
 "if age>1||a.motion.kinematic.is_none(){return None}")
 s+=r'''
#[cfg(test)]mod native_both_directions_tests{
 use super::*;
 #[test]fn actual_left_and_right_attack_entries_use_native_controller(){
  use crate::assets::{ClipDb,Library};
  let mut db:ClipDb=serde_json::from_str(include_str!("../assets/fight/clips.json")).unwrap();
  crate::equipment::add_clips(&mut db);crate::ragdoll::add_clips(&mut db);
  let lib=Library{db,pages:vec![],bg:Handle::default(),front:Handle::default()};
  for facing in [1.,-1.]{
   let mut a=Actor::new(0.,facing,crate::inventory::Weapon::Fists);
   for _ in 0..2{advance(&mut a,true,&lib);capture(&mut a,&lib);}
   a.anim.set(Move::Punch);
   let w=crate::combat_timing::window(&a,&lib).unwrap();a.anim.begin_source(w);
   let c=a.anim.clock.as_mut().unwrap();c.advance(true);a.anim.tick=c.tick();
   advance(&mut a,true,&lib);
   assert!(a.motion.blend.is_none(),"facing {facing}");
   let r=a.motion.native_regular.as_ref().expect("native oriented entry");
   let (p,root)=r.sample(1).unwrap();
   let pose=current_world(&a,&lib);
   assert_eq!(a.motion.native_sample_root,Some(root));
   for i in 0..crate::transition::N{assert!(pose[i].distance(Vec3::new(p[i].x+a.x-p[18].x,p[i].y,p[i].z))<0.001);}
  }
 }
}
'''
 return s
edit("src/physics.rs",physics)
report={"native_sha256":SHA,"direct_region_verification":direct,
 "native_regions":[{"va":hex(a),"length":hex(n),"sha256":h} for a,n,h in regions],
 "standard_mirror_pairs":[{"first":names[i],"second":names[j],"indices":[i,j]} for i,j in pairs],
 "explicit_mirror_records":len(mirror),"explicit_looped_moves":explicit_loops,
 "live_orientation":"both +/-1 for the existing guarded standard regular path; native X reflection followed by X-order XOR and source node pair permutation; seeds remain captured world poses",
 "regular_repeat_buffer":"native exhausted counter to first+1 and first+2; existing sample-oriented lookup uses empty-on-entry branch",
 "terminal_repeat_paths":{"queue_drained_after_consume":{"refill_call":"0x3481ab0","counter":"first","consume_new_sample_this_tick":False},"queue_empty_on_entry":{"refill_call":"0x3481b1c","counter":"first+1","consume_new_sample_this_tick":True}},
 "additional_terminal_repeat_tests":2,
 "terminal_repeat_scope":"Shared sample-oriented lookup now delegates to the source-verified terminal refill kernel. The second queue scheduling branch is represented and tested but not wired into the unported projectile controller.",
 "live_explicit_loops":False,
 "remaining":["Two explicit Looped=1 projectile entries also specify NoInterpolationFrames=1 and belong to special controllers; do not activate them through the ordinary seeded path","Native special branch and event dispatch, model flags, alternate anchors outside standard rig, and native device trace parity remain unresolved","Existing legacy event windows and fallback blend remain; tests pending"]}
(R/"analysis/native_orientation_loop_report.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
print("Native orientation:",len(pairs),"source pairs;",len(mirror),"direct selector records; both guarded orientations; explicit loops:",len(explicit_loops),"(dedicated controller pending)")
