#!/usr/bin/env python3
"""Read the actual original frame bytes before pivot-relative conversion.
Native loader ONHLFCFDPAI negates Y, retains absolute X/Z, and discards the
per-frame marker. Preserve the marker for provenance, not as a runtime flag.
The node-consumption kernel accepts explicit native model flags and offsets;
it cannot yet substitute for the legacy live state machine without them.
"""
import hashlib,json,os,struct,zipfile,math
from pathlib import Path
R=Path(os.environ.get("PROJECT_DIR",".")).resolve()
SHA="989303f321fc6abfc8dc4e7a15fb348b5038adc2a042b93aa7f7d36de98ed4d9"
def sha(b):return hashlib.sha256(b).hexdigest()
identity=json.loads((R/"analysis/original_ai_native_identity.json").read_text())
assert identity["release_native_sha256"]==SHA
regions=[
 (0x33efdc0,0x2a8,"1006480830c734d3e8ea6341d8caa80458d387c91cb76082865892ddd8c5237e"),
 (0x349b0bc,0xf8,"d0eb52867a1a14d0e448cb577d0e90709bcb12afe737c63d0924cc11d4187628"),
 (0x349b230,0x160,"71d53c1f9e959f3d6ad53ef4d75a067ac0d62f404b69378f79993ac638236d65"),
 (0x34806ec,0x238,"118eca9869d722da77f2c12989af655f1243a442f246e6232023a30fc19e4615"),
 (0x347fe1c,0x98,"a433506d6707c309d44dfd29e30b2de594dcec49c158929f504a3bf66bed14ce"),
 (0x347f598,0x98,"b13107d7839f053d5ad2ffd723ab52e93eb5689ff421ed98c6e4f65d0f3dbe9b"),
 (0x332115c,0x24,"c5548098653e68a9b4b85d8eb07fad6de417b5ff71d87da4d0edda104bd4a7c5"),
 (0x3321460,0x1c,"ea13b51c9d489a9d57372de601b31f050c42f80ca4caf03f5fab63a84fdb1c2c"),
 (0x2fa6c98,0x34,"d70e02beb0ce80a332d318de75adc99e5b423c8f56bea495f0b591b579ed7228"),
 (0x2fa67ec,0x1c,"bc7a657781bf95a514c7531c9310addd62eb0c6ba604a2d20152b047a226d8e0"),
 (0x347f1d0,0x1e8,"be577c320f6f15526dd40cee9494b0da9d91c41497feb04d7d3210a523445597"),
 (0x33f1bc8,0x6c,"d5351adc1203e780b164e2ac3a573ce824c52b0545910f87bebbefebe9dffa86"),
 (0x349a384,0x50,"30dd488e63930a8d3ee535bb4c6fb094862d06573ac53a60014d420b6c399585"),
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
 assert struct.unpack("<I",read(0x33eff70,4))[0]==0x1e214121 # fneg s1,s9
 assert struct.unpack("<I",read(0x349b17c,4))[0]==0x1e214000 # fneg s0,s0
 direct=True
 del elf
raw=json.loads((R/"analysis/native_transition_raw_frames.json").read_text())
physics=json.loads((R/"assets/equipment/physics.json").read_text())
depth=json.loads((R/"assets/equipment/ragdoll.json").read_text())["depth"]
depth_bytes=(R/"assets/equipment/ragdoll_depth.bin").read_bytes()
payload=bytearray();catalog={};dedup={};total=0;nodes_total=0;root_checked=0;depth_checked=0
for name,info in sorted(raw.items()):
 b=(R/info["source"]).read_bytes();assert sha(b)==info["sha256"]
 n=struct.unpack_from("<I",b)[0];assert n==len(info["frames"]);off=4;rows=[]
 for i in range(n):
  marker,c=struct.unpack_from("<BI",b,off);off+=5
  assert c>=67 and off+c*12<=len(b)
  assert info["frames"][i]==[marker,c,*struct.unpack_from("<III",b,off+18*12)]
  if name in physics["tracks"]:
   assert len(physics["tracks"][name])==n
   assert struct.pack("<f",physics["tracks"][name][i])==b[off+18*12:off+18*12+4],(name,i,"root")
   root_checked+=1
  d=depth[name];assert d["frames"]==n
  for k in range(67):
   z=d["offset"]+(i*67+k)*4
   assert depth_bytes[z:z+4]==b[off+k*12+8:off+k*12+12],(name,i,k,"Z")
   depth_checked+=1
  rows.append([off,c,marker]);off+=c*12;nodes_total+=c
 assert off==len(b) or (off+1==len(b) and b[off:]==b"\1")
 digest=info["sha256"]
 if digest not in dedup:
  dedup[digest]=len(payload);payload.extend(b)
 catalog[name]={"base":dedup[digest],"frames":rows,"sha256":digest}
 total+=n
D=R/"assets/data";D.mkdir(exist_ok=True)
(D/"native_absolute_frames.bin").write_bytes(payload)
(D/"native_absolute_frames.json").write_text(json.dumps(catalog,separators=(",",":")),encoding="utf-8")
(R/"src/original_absolute_pose.rs").write_text(r'''//! Exact source geometry and native node-buffer consumption.
//! ONHLFCFDPAI: source X, -Y, Z; frame marker is read and discarded.
//! No coordinate normalization or synthetic pose substitution in this module.
use bevy::prelude::Vec3;
use serde::Deserialize;
use std::{collections::BTreeMap,sync::OnceLock};
#[derive(Deserialize)]struct Clip{base:usize,frames:Vec<[usize;3]>}
const RAW:&[u8]=include_bytes!("../assets/data/native_absolute_frames.bin");
fn db()->&'static BTreeMap<String,Clip>{
 static DB:OnceLock<BTreeMap<String,Clip>>=OnceLock::new();
 DB.get_or_init(||serde_json::from_str(include_str!("../assets/data/native_absolute_frames.json")).expect("native absolute source index"))
}
fn scalar(b:&[u8],offset:usize)->Option<f32>{
 Some(f32::from_le_bytes(b.get(offset..offset.checked_add(4)?)?.try_into().ok()?))
}
pub(crate) fn frame_count(clip:&str)->Option<usize>{Some(db().get(clip)?.frames.len())}
pub(crate) fn raw_frame(clip:&str,index:usize)->Option<(u8,Vec<Vec3>)>{
 let c=db().get(clip)?;let [off,n,marker]=*c.frames.get(index)?;
 let start=c.base.checked_add(off)?;
 let end=start.checked_add(n.checked_mul(12)?)?;
 let bytes=RAW.get(start..end)?;
 let mut out=Vec::with_capacity(n);
 for i in 0..n{let k=i*12;
  out.push(Vec3::new(scalar(bytes,k)?,-scalar(bytes,k+4)?,scalar(bytes,k+8)?));
 }
 Some((u8::try_from(marker).ok()?,out))
}
/// Exact raw-range construction. start/end are native array coordinates
/// after parser/entry resolution, NOT legacy Window indices.
pub(crate) fn working_frames(clip:&str,start:usize,end:usize,prepend:bool)->Option<Vec<Vec<Vec3>>>{
 use crate::original_transition_state::{slots,Slot};
 slots(frame_count(clip)?,start,end,prepend)?.into_iter().map(|s|{
  let i=match s{Slot::EntrySeed(i)|Slot::Authored(i)=>i};raw_frame(clip,i).map(|(_,p)|p)
 }).collect()
}
/// FAMNIOOBAKP.GLANMOOPCJH: negate X only, skipping the initial two
/// working frames when +0x18 is true.
pub(crate) fn mirror_working(frames:&mut [Vec<Vec3>],flag18:bool){
 for frame in frames.iter_mut().skip(if flag18{2}else{0}){for p in frame{p.x=-p.x;}}
}
/// FOEDLNHCMNF.FPHJCINMABA: original duration of the queried range.
/// Preserve ARM64 32-bit arithmetic (not the legacy inclusive window).
pub(crate) fn native_duration(start:i32,first:i32,mid:i32)->i32{
 start.wrapping_sub(first).wrapping_mul(mid.wrapping_add(1))
}
/// FPHJCINMABA uses raw X difference along the selected node, scaled by facing.
pub(crate) fn offset_extent(base:f32,start_x:f32,first_x:f32,facing:i32,eligible:bool)->f32{
 let d=if eligible{start_x-first_x}else{0.};
 base+d*facing as f32
}
/// Each native node stores current and previous position and an applied flag.
#[derive(Clone,Copy,Debug,PartialEq)]
pub(crate) struct Node{
 pub current:Vec3,pub previous:Vec3,pub flag_a9:bool,pub applied:bool,
}
/// 0x3480750..0x3480850: accumulate first offset, apply selected
/// sample + accumulated offset to unmasked nodes. Caller supplies native
/// model flags, and the original source buffers, rather than approximating.
pub(crate) fn consume(nodes:&mut [Node],sample:&[Vec3],model_flag3c:bool,
 accumulated:&mut Vec3,offset100:Vec3,multiplier:i32)->Option<()>{
 if nodes.len()!=sample.len()||multiplier<=0{return None}
 let inv=1.0_f32/multiplier as f32;
 *accumulated+=if inv==1.{offset100}else{offset100*inv};
 for (node,p) in nodes.iter_mut().zip(sample){
  if model_flag3c&&node.flag_a9{continue}
  node.previous=node.current;
  node.current=*p+*accumulated;
  node.applied=true;
 }
 Some(())
}
/// 0x347F598 scales offset108 by reciprocal multiplier then adds it to
/// offset100, after the buffer cursor and completion flag are updated.
pub(crate) fn next_offset(offset100:Vec3,offset108:Vec3,multiplier:i32)->Option<Vec3>{
 if multiplier<=0{return None}
 let inv=1.0_f32/multiplier as f32;
 Some(offset100+if inv==1.{offset108}else{offset108*inv})
}
#[cfg(test)]mod tests{
 use super::*;
 #[test]fn raw_catalog_all_frames_and_native_y(){
  let mut count=0;
  for (name,c) in db(){for (i,&[off,n,marker]) in c.frames.iter().enumerate(){
   let (m,p)=raw_frame(name,i).unwrap();assert_eq!(m as usize,marker);assert_eq!(p.len(),n);
   for (k,v) in p.iter().enumerate(){
    let o=c.base+off+k*12;
    assert_eq!(v.x.to_bits(),scalar(RAW,o).unwrap().to_bits());
    assert_eq!(v.y.to_bits(),scalar(RAW,o+4).unwrap().to_bits()^0x80000000);
    assert_eq!(v.z.to_bits(),scalar(RAW,o+8).unwrap().to_bits());
   }
   count+=1;
  }}
  assert!(count>=16823);
 }
 #[test]fn list_copy_and_mirror_preserves_seed(){
  let (name,_)=db().iter().find(|(_,c)|c.frames.len()>=5).unwrap();
  let (_,a)=raw_frame(name,3).unwrap();let (_,b)=raw_frame(name,1).unwrap();
  let mut w=working_frames(name,1,3,true).unwrap();
  assert_eq!(w[0],a);assert_eq!(w[1],a);assert_eq!(w[2],b);
  mirror_working(&mut w,true);
  assert_eq!(w[0],a);assert_eq!(w[1],a);
  for (p,q) in w[2].iter().zip(b){assert_eq!(p.x.to_bits(),q.x.to_bits()^0x80000000);assert_eq!(p.y,q.y);assert_eq!(p.z,q.z);}
 }
 #[test]fn native_consumption_preserves_masked_nodes(){
  let old=Node{current:Vec3::new(1.,2.,3.),previous:Vec3::ZERO,flag_a9:false,applied:false};
  let mut nodes=[old,Node{flag_a9:true,..old}];let mut accum=Vec3::new(3.,4.,5.);
  let sample=[Vec3::new(10.,20.,30.);2];
  consume(&mut nodes,&sample,true,&mut accum,Vec3::new(2.,4.,6.),2).unwrap();
  assert_eq!(accum,Vec3::new(4.,6.,8.));
  assert_eq!(nodes[0].previous,old.current);assert_eq!(nodes[0].current,Vec3::new(14.,26.,38.));
  assert!(nodes[0].applied);assert_eq!(nodes[1],Node{flag_a9:true,..old});
  consume(&mut nodes,&sample,false,&mut accum,Vec3::ZERO,1).unwrap();assert!(nodes[1].applied);
  assert_eq!(next_offset(Vec3::ONE,Vec3::splat(6.),3),Some(Vec3::splat(3.)));
  assert!(consume(&mut nodes,&sample,false,&mut accum,Vec3::ZERO,0).is_none());
 }
 #[test]fn source_range_duration_and_extent(){
  assert_eq!(native_duration(5,2,2),9);assert_eq!(native_duration(2,2,2),0);
  assert_eq!(offset_extent(2.,8.,3.,-1,true),-3.);
  assert_eq!(offset_extent(2.,8.,3.,-1,false),2.);
 }
}
''',encoding="utf-8")
def edit(path,a,b):
 p=R/path;s=p.read_text(encoding="utf-8");assert s.count(a)==1,(path,a,s.count(a));p.write_text(s.replace(a,b,1),encoding="utf-8")
edit("src/lib.rs","#[allow(dead_code)] mod original_transition_xml;","#[allow(dead_code)] mod original_transition_xml;\n#[allow(dead_code)] mod original_absolute_pose;")
# A raw unrecognized selector is not a proven ObjectNone. Do not silently use
# zero for Floor or a future model-specific name when entering the exact path.
edit("src/original_transition_xml.rs","pub object:i32,pub player:i32,pub part:String","pub object:i32,pub object_raw:String,pub player:i32,pub part:String")
edit("src/original_transition_xml.rs","let s=row.source.as_ref()?;let t=row.target.as_ref()?;",
 "let s=row.source.as_ref()?;let t=row.target.as_ref()?;\n if [s,t].iter().any(|o|o.object==0&&!o.object_raw.is_empty()&&o.object_raw!=\"None\"){return None}")
report={"native_sha256":SHA,"direct_region_verification":direct,
 "native_regions":[{"va":hex(a),"length":hex(n),"sha256":h} for a,n,h in regions],
 "source_clips":len(catalog),"source_frames":total,"source_node_records":nodes_total,"unique_source_payloads":len(dedup),"payload_bytes":len(payload),"payload_sha256":sha(payload),
 "verified_root_samples":root_checked,"verified_depth_samples":depth_checked,
 "source_loader":"read marker (discard result), read count, read float X/Y/Z, negate Y only; EndFrame=0 becomes source count-1",
 "native_consumer":"copy current to previous; apply sample plus accumulated offset; skip node iff model+0x3c and node+0xa9; mark applied",
 "native_mirror":"negate X beginning at 2*buffer.flag18",
 "live_native_interpolator":False,
 "remaining":["actual producers of model and node flags, entry seed preparation and special mirror-node remapping","native runtime state and event index mapping, not legacy Window indices","named offset table population and template precedence","native-vs-port device trace parity before activating new transition or deleting old blend"]}
(R/"analysis/native_absolute_pose_report.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
print("Native raw source:",len(catalog),"clips;",total,"frames;",root_checked,"root samples;",depth_checked,"depth samples. Native buffer kernel added; old live blend unchanged.")
