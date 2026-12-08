#!/usr/bin/env python3
"""Source-locked Align parser, exact rig order and PNJAEJJLGLC offset evaluator.
Read actual source records; do not activate unverified inherited/native entry states.
"""
import json,os,struct,hashlib,zipfile,collections,xml.etree.ElementTree as ET
from pathlib import Path
R=Path(os.environ.get("PROJECT_DIR",".")).resolve()
SHA="989303f321fc6abfc8dc4e7a15fb348b5038adc2a042b93aa7f7d36de98ed4d9"
def digest(b):return hashlib.sha256(b).hexdigest()
identity=json.loads((R/"analysis/original_ai_native_identity.json").read_text())
assert identity["release_native_sha256"]==SHA
regions=[
 (0x331b8c0,0x10c,"ebdadaf714e2f4e6a5ffa67d62f2cb142fda2ccd4d1171e1af8ced124be7b7cb"),
 (0x331ba70,0x138,"93d3bd53ea5c68aeed433a8592aadf8b029e7f9495f25c678d6ce61706aa0971"),
 (0x331bbd8,0x48,"771fc8bb2d0d98359e5cd7d12d09adfe68da277cb69c54fbf3e517b2c9a9e4cb"),
 (0x34c3f20,0x30,"476de4ec295e38e1676c9952b20f679902fcc47e459c224b6354fd4c7d4288c5"),
 (0x3358c44,0x80,"fef998cb8b92d476cb80953a970709fef37d0fc66c66638c7f681094bcab1bdc"),
 (0x3348c70,0x7a8,"0900ed5e1be1b797a58ec411ee845f38a9873fd7cdfe15cdcdfeebd076a82484"),
 (0x33f0844,0x80,"3c81a7a5474f79f1048cfa8d02df0f28f8ad2a622b8eb495dd40d08843515cb0"),
 (0x32426c0,0x2c0,"be1f04db16194a55cbe0dffa1e4b57e8e94420c146060d104ca78bb957c4ed47"),
 (0x1ce3514,0xf0,"4f729f7b16db2eaf34b1d96f7d89c233e6e105aa0322823f39b272484295c886"),
]
p=Path(os.environ["RF_ORIGINAL_APK"])
if p.is_dir():
 apks=list(p.glob("*.apk"));p=apks[0] if len(apks)==1 else p
direct=False
if p.is_file() and p.suffix.lower()==".apk":
 with zipfile.ZipFile(p) as z:b=z.read("lib/arm64-v8a/libil2cpp.so")
 assert digest(b)==SHA
 ph=struct.unpack_from("<Q",b,32)[0];es,ct=struct.unpack_from("<HH",b,54)
 def read(a,n):
  for i in range(ct):
   k,fl,o,v,_,fs,_,_=struct.unpack_from("<IIQQQQQQ",b,ph+i*es)
   if k==1 and v<=a and a+n<=v+fs:return b[o+a-v:o+a-v+n]
  raise ValueError(hex(a))
 for a,n,h in regions:assert digest(read(a,n))==h,hex(a)
 # GOT pointers to string literals recovered using the actual APK's script.json.
 for va,target in [(0x40c8bb8,0x4216560),(0x40c8bd8,0x4216568),(0x40ca338,0x42117b0),(0x40b4e70,0x4204b10),(0x40c3708,0x421be68),(0x40d3ad0,0x4213028)]:
  assert struct.unpack("<Q",read(va,8))[0]==target,hex(va)
 # Read-only native evidence for the unresolved child model and ShiftModelNode.
 # These are known, independently audited regions. Direct branches are
 # decoded from the original ARM64 words, not reconstructed XML order.
 wind_audit_regions=[
  ("align_and_named_followup",0x347d720,0x668,"fb3e50bed30b36a1132c74576cd8c4af7f90cce4ab17c163f9105265b3d42e6a"),
  ("align_followup_a",0x347dd88,0x140,"ba7a14afd3377c15d8c5bccdbf70526b192d4962b8668e1d7c00220ebb22f913"),
  ("align_followup_b",0x347dec8,0x64,"75b624a413279b7b4b7d20ee56599818ce9e650efc8f89f74e523d7fe7bb5b7a"),
  ("macro_a",0x3320724,0x7c,"246b45c6ec1beda295e906e5e0a8b5288bd8fc9c531f6245a991356f04f6e983"),
  ("macro_b",0x3326234,0x108,"168df31833684c8e6b633bd48989c57a4607ac483c8f2e8ff9df14fd90402e51"),
  ("macro_c",0x33264a0,0x120,"7d2f486a2cac7c3593484834f78c6f446540438a7078d7e2293f2cd9bb49b6a6"),
  ("animation_raw_loader",0x33efdc0,0x2a8,"1006480830c734d3e8ea6341d8caa80458d387c91cb76082865892ddd8c5237e"),
 ]
 def native_branch(va,w):
  if w & 0x7c000000 != 0x14000000:return None
  imm=w & 0x03ffffff
  if imm & 0x02000000:imm-=0x04000000
  return {"at":hex(va),"kind":"BL" if w & 0x80000000 else "B","target":hex(va+4*imm)}
 # Distinguish the raw machine evidence from its unproven semantics.
 # Capture the complete bounded regions and their direct call destinations.
 wind_native_evidence=[]
 for label,va,size,expected in wind_audit_regions:
  raw=read(va,size)
  assert digest(raw)==expected,(label,hex(va))
  words=[w[0] for w in struct.iter_unpack("<I",raw)]
  calls=[hit for i,w in enumerate(words) if (hit:=native_branch(va+4*i,w))]
  row={"region":label,"address":hex(va),"length":size,"sha256":expected,
   "words":[f"{w:08x}" for w in words],"branches":calls}
  wind_native_evidence.append(row)
  print("RF_WIND_NATIVE_REGION",json.dumps(row,separators=(",",":")),flush=True)
 # Capture short entry excerpts of unique direct call targets for follow-up
 # analysis; do not infer function boundaries or assert a node ordering.
 targets=sorted({int(c["target"],16) for row in wind_native_evidence for c in row["branches"] if c["kind"]=="BL"})
 for target in targets:
  try:raw=read(target,64)
  except ValueError:continue
  print("RF_WIND_NATIVE_CALLEE",json.dumps({"address":hex(target),"sha256":digest(raw),
   "words":[f"{w[0]:08x}" for w in struct.iter_unpack("<I",raw)]},separators=(",",":")),flush=True)
 print("RF_WIND_NATIVE_ORDER_STATUS",json.dumps({"native_regions":len(wind_native_evidence),
  "direct_call_targets":len(targets),"runtime_order_verified":False,"delta_consumer_verified":False}),flush=True)
 direct=True
 del b
moves=R/"source_data/config/animations/moves.xml"
assert digest(moves.read_bytes())=="9fdcce0387db79376ca8506663f1f6de76cd07568e142ff3a9c2596b8c645d14"
assert identity["source_xml_matches"]["animations/moves.xml"]
root=ET.parse(moves).getroot()
sk=R/"source_data/equipment/mdl_skeleton.xml"
assert digest(sk.read_bytes())=="c8e77fd9b5d3808b1c730d2f9d65e49c40470e5bbcf1af8f745d6c30a88e78fc"
names=[e.tag for e in ET.parse(sk).getroot().find("Nodes")]
rig=json.loads((R/"assets/equipment/ragdoll.json").read_text())
assert names==[e["name"] for e in rig["nodes"]] and len(names)==67
assert (names[18],names[30],names[31])==("NPivot","NHeel_2","NHeel_1")
nodes={n:i for i,n in enumerate(names)}
# Runtime rig identities from original XML, not the standard fighter
# index table. Preserve model macro order explicitly.
equipment_dir=R/"source_data/equipment"
missile_root=ET.parse(equipment_dir/"mdl_skeleton_missile.xml").getroot()
missile_names=[n.tag for n in missile_root.find("Nodes") if n.get("Type")=="Node"]
wind_root=ET.parse(equipment_dir/"mdl_ranged_kunai_of_wind.xml").getroot()
wind_names=missile_names+[n.tag for n in wind_root.find("Nodes") if n.get("Type")=="MacroNode"]
assert len(missile_names)==4 and len(set(wind_names))==len(wind_names)==69
model_rigs={"SkeletonMissile":missile_names,"mdl_ranged_kunai_of_wind":wind_names}
# XML order is only a candidate for the native animation-channel order.
# Keep the six uncertain strip channels visible in the diagnostic output.
print("RF_WIND_XML_ORDER_CANDIDATE",json.dumps({
 "physical":[{"index":i,"name":n} for i,n in enumerate(missile_names)],
 "macro":[{"index":i+4,"name":n} for i,n in enumerate(wind_names[4:])],
 "skeleton_sha256":digest((equipment_dir/"mdl_skeleton_missile.xml").read_bytes()),
 "model_sha256":digest((equipment_dir/"mdl_ranged_kunai_of_wind.xml").read_bytes()),
 "runtime_order_verified":False},separators=(",",":")),flush=True)
objects={"Nodes":1,"Wall":2,"Animation":3,"Pivot":4}
players={"Null":0,"Me":1,"Enemy":2,"Parent":3,"Child":4,"Both":5,"EnemyChild":6,"SuperParent":7}
unknown_objects=collections.Counter();unknown_players=collections.Counter();unknown_nodes=collections.Counter();keys=collections.Counter();rows=[];by_move={}
def offset(s):
 if not s:return {"literal":0.0,"key":None,"raw":s}
 # Native numeric predicate: '-' may occur only at the first character;
 # Char.IsDigit, '-' and at most one '.' are accepted. For observed ASCII
 # numeric strings TryParse uses the same decimal representation.
 numeric=s.rfind("-")<=0 and s.count(".")<=1 and all(c.isdigit() or c in ".-" for c in s)
 if numeric and s.isascii():
  try:v=float(s)
  except ValueError:v=0.0
  return {"literal":v,"key":None,"raw":s}
 keys[s]+=1
 return {"literal":0.0,"key":s,"raw":s}
def obj(e):
 raw=e.get("Object","")
 if raw and raw not in objects:unknown_objects[raw]+=1
 player=e.get("Player","Me")
 if player not in players:unknown_players[player]+=1
 part=e.get("Part","")
 if part and raw=="Nodes" and part not in nodes:unknown_nodes[part]+=1
 return {"object":objects.get(raw,0),"object_raw":raw,"player":players.get(player,0),"player_raw":player,"part":part,"standard_node":nodes.get(part)}
def walk(e,path,owner=None,direct_move=False):
 if e.tag in ("Move","Template"):
  owner={"tag":e.tag,"name":e.get("Name",""),"clip":Path(e.get("FileName","")).stem.lower(),"templates":e.get("Template","")}
 if e.tag=="Align":
  src=e.find("Pivot");dst=e.find("Position")
  if src is None or dst is None:
   rows.append({"path":path,"owner":owner,"invalid":True,"xml":ET.tostring(e,encoding="unicode")})
  else:
   ax=e.get("Axis"); axes=[True]*3 if ax is None else [x in ax.split("|") for x in "XYZ"]
   shift=e.get("ShiftModelNode","")
   if shift and shift not in nodes:unknown_nodes[shift]+=1
   row={"path":path,"owner":owner,"invalid":False,"source":obj(src),"target":obj(dst),"axes":axes,"axis_raw":ax,
    "shift_model_node":shift,"shift_model_index":nodes.get(shift),"shift_x":offset(dst.get("ShiftX","")),"shift_y":offset(dst.get("ShiftY","")),
    "xml":ET.tostring(e,encoding="unicode")}
   idx=len(rows);rows.append(row)
   if direct_move and owner and owner["tag"]=="Move" and owner["name"] and owner["clip"]:
    by_move.setdefault(owner["name"]+"|"+owner["clip"],[]).append(idx)
 for i,c in enumerate(e):
  walk(c,path+"/"+c.tag+"["+str(i)+"]",owner,e.tag=="Move")
walk(root,"/"+root.tag)
# Only direct unambiguous records are activated for lookup. No guessed
# template priority or merge order and no guessed model-specific node IDs.
unique={k:v[0] for k,v in by_move.items() if len(v)==1}
assert len(rows)>1000 and keys.get("AntiCornerCannoneerX",0)>0
ragrep=json.loads((R/"analysis/ragdoll_report.json").read_text())
rawmeta={};flags=collections.Counter();frames_total=0
for name,info in ragrep["source_hashes"].items():
 b=(R/info["source"]).read_bytes();assert digest(b)==info["sha256"]
 count=struct.unpack_from("<I",b)[0];off=4;fr=[]
 for i in range(count):
  flag,n=struct.unpack_from("<BI",b,off);off+=5
  assert flag in range(6) and 67<=n<=256 and off+n*12<=len(b)
  # Record exact source flag and pivot bits, rather than recovering
  # absolute XYZ from previously rounded pivot-relative geometry.
  pivot=list(struct.unpack_from("<III",b,off+18*12))
  fr.append([flag,n,*pivot]);flags[flag]+=1;off+=n*12
 assert off==len(b) or (off+1==len(b) and b[off:]==b"\1")
 rawmeta[name]={"sha256":info["sha256"],"frames":fr,"source":info["source"]}
 frames_total+=count
assets=R/"assets/data"
(assets/"original_transition_align.json").write_text(json.dumps({"nodes":nodes,"rows":rows,"direct":unique,"model_rigs":model_rigs},ensure_ascii=False,separators=(",",":")),encoding="utf-8")
# Retain metadata in the audit, not a second copy of the large animation payload.
(R/"analysis/native_transition_raw_frames.json").write_text(json.dumps(rawmeta,separators=(",",":")),encoding="utf-8")
# Look for named key definitions without treating references in moves as a value.
candidates=[]
for p in (R/"source_data/config").rglob("*.xml"):
 if p==moves:continue
 b=p.read_bytes()
 if b"AntiCornerCannoneerX" in b:
  try:
   for e in ET.fromstring(b).iter():
    if "AntiCornerCannoneerX" in e.tag or "AntiCornerCannoneerX" in e.attrib.values():
     candidates.append({"file":str(p.relative_to(R)),"tag":e.tag,"attributes":dict(e.attrib)})
  except ET.ParseError:pass
(R/"src/original_transition_xml.rs").write_text(r'''//! Original XML Align fields and PNJAEJJLGLC evaluator.
use std::{collections::BTreeMap,sync::OnceLock};
use serde::Deserialize;
use bevy::prelude::Vec3;
#[derive(Clone,Debug,Deserialize)]
pub(crate) struct Offset{pub literal:f32,pub key:Option<String>}
/// KLIONNAFGGG.EHJJNBOMDIO: return exact dictionary value or table default.
/// Missing global owner returns expression fallback. An unavailable Rust
/// table is not the same as a known-absent native owner.
pub(crate) enum Tables<'a>{
 Unavailable,NativeOwnerAbsent,
 Present{when_true:&'a BTreeMap<String,f32>,when_false:&'a BTreeMap<String,f32>,true_default:f32,false_default:f32}
}
impl Offset{
 pub(crate) fn evaluate(&self,flag:bool,tables:&Tables<'_>)->Option<f32>{
  let Some(key)=self.key.as_ref()else{return Some(self.literal)};
  match tables{
   Tables::Unavailable=>None,Tables::NativeOwnerAbsent=>Some(self.literal),
   Tables::Present{when_true,when_false,true_default,false_default}=>{
    let (t,d)=if flag{(when_true,true_default)}else{(when_false,false_default)};
    Some(t.get(key).copied().unwrap_or(*d))
   }
  }
 }
}
#[derive(Clone,Debug,Deserialize)]
pub(crate) struct Selector{pub object:i32,pub player:i32,pub part:String,pub standard_node:Option<usize>}
#[derive(Clone,Debug,Deserialize)]
pub(crate) struct Row{pub invalid:bool,pub source:Option<Selector>,pub target:Option<Selector>,
 pub axes:Option<[bool;3]>,pub shift_model_index:Option<usize>,#[serde(default)]pub shift_model_node:String,pub shift_x:Option<Offset>,pub shift_y:Option<Offset>}
#[derive(Deserialize)]struct Catalog{nodes:BTreeMap<String,usize>,rows:Vec<Row>,direct:BTreeMap<String,usize>,model_rigs:BTreeMap<String,Vec<String>>}
fn catalog()->&'static Catalog{static DB:OnceLock<Catalog>=OnceLock::new();DB.get_or_init(||serde_json::from_str(include_str!("../assets/data/original_transition_align.json")).expect("original Align catalog"))}
pub(crate) fn standard_node(name:&str)->Option<usize>{catalog().nodes.get(name).copied()}
pub(crate) fn model_rig(name:&str)->Option<&'static [String]>{catalog().model_rigs.get(name).map(Vec::as_slice)}
pub(crate) fn direct_row(name:&str,clip:&str)->Option<usize>{catalog().direct.get(&format!("{name}|{clip}")).copied()}
pub(crate) fn row(index:usize)->Option<&'static Row>{catalog().rows.get(index).filter(|r|!r.invalid)}
/// Resolve a name in the actual active rig, not the standard 67-node
/// catalog. An ambiguous or absent name must not silently select node 0.
pub(crate) fn rig_node<T:AsRef<str>>(names:&[T],name:&str)->Option<usize>{
 if name.is_empty(){return None}
 let mut hits=names.iter().enumerate().filter(|(_,n)|n.as_ref()==name);
 let i=hits.next()?.0;
 if hits.next().is_some(){None}else{Some(i)}
}
impl Row{
 pub(crate) fn has_shift_model_node(&self)->bool{!self.shift_model_node.is_empty()}
 pub(crate) fn shift_node_in<T:AsRef<str>>(&self,names:&[T])->Option<usize>{
  rig_node(names,&self.shift_model_node)
 }
}
/// Apply the recovered working-buffer translation and compute the two
/// native named-node follow-up differences from the translated slot 2.
/// The actual +0x38/+0x40 positions must be supplied by the actor state;
/// do not substitute a rest position or a parent render pivot.
/// The returned differences are not automatically written to seed slots:
/// the native consumer of those differences is a separate binding.
pub(crate) fn translate_named_entry<T:AsRef<str>>(row:&Row,names:&[T],
 frames:&mut [Vec<Vec3>],flag18:bool,shift:Vec3,position38:Vec3,position40:Vec3)->Option<(Vec3,Vec3)>{
 let node=row.shift_node_in(names)?;
 if frames.len()<3||!shift.is_finite()||!position38.is_finite()||!position40.is_finite()
   ||frames.iter().any(|f|f.len()!=names.len()||f.iter().any(|p|!p.is_finite())){return None}
 // Validate all arithmetic before mutating the caller's working buffer.
 let p=frames[2][node]+shift;
 let deltas=crate::original_entry_alignment::named_node_deltas(p,position38,position40);
 if !deltas.0.is_finite()||!deltas.1.is_finite()
   ||frames.iter().skip(if flag18{2}else{0}).flatten().any(|p|!(*p+shift).is_finite()){return None}
 crate::original_entry_alignment::translate_frames(frames,flag18,shift);
 Some(deltas)
}
fn object(n:i32)->Option<crate::original_entry_alignment::Object>{
 use crate::original_entry_alignment::Object::*;
 Some(match n{0=>None,1=>Nodes,2=>Wall,3=>Animation,4=>Pivot,_=>return Option::None})
}
/// Exact standard-rig alignment with explicit native-state inputs. All inputs
/// must be in native working coordinates, not Bevy projected pose space.
/// Resolve both actor references and the alternate-node flag outside this
/// function. No missing reference is manufactured here.
pub(crate) fn resolved_alignment(row:&Row,frame2:&[Vec3],source_node:usize,pivot:usize,
 target_node:Option<Vec3>,target_animation:Option<Vec3>,target_pivot:Option<Vec3>,
 source_facing:i32,target_facing:i32,source_wall_equal:bool,target_wall_equal:bool,
 left:f32,right:f32,offset_flag:bool,tables:&Tables<'_>)->Option<crate::original_entry_alignment::Alignment>{
 let s=row.source.as_ref()?;let t=row.target.as_ref()?;
 let src=crate::original_entry_alignment::source(object(s.object)?,frame2,source_node,pivot,source_facing,source_wall_equal,left,right)?;
 let dst=crate::original_entry_alignment::target(object(t.object)?,target_node,target_animation,target_pivot,target_facing,target_wall_equal,left,right)?;
 let ox=row.shift_x.as_ref()?.evaluate(offset_flag,tables)?;
 let oy=row.shift_y.as_ref()?.evaluate(offset_flag,tables)?;
 Some(crate::original_entry_alignment::alignment(src,dst,source_facing,Some(ox),Some(oy),row.axes?))
}
/// Native child entry: exact parent-Animation selector and named-node
/// follow-up. Caller must supply the actual parent +0xf0 and child
/// +0x38/+0x40 positions in the same native coordinate space as frames.
#[derive(Clone,Copy,Debug,PartialEq)]
pub(crate) struct ChildEntry{
 pub alignment:crate::original_entry_alignment::Alignment,
 pub node:usize,pub delta38:Vec3,pub delta40:Vec3,
}
pub(crate) fn prepare_child_named_entry(row:&Row,names:&[String],frames:&mut [Vec<Vec3>],
 flag18:bool,facing:i32,parent_animation:Vec3,position38:Vec3,position40:Vec3)->Option<ChildEntry>{
 let src=row.source.as_ref()?;let dst=row.target.as_ref()?;
 if src.object!=3||src.player!=1||dst.object!=3||dst.player!=3||row.axes!=Some([true,false,true])||
    !matches!(facing,-1|1)||!parent_animation.is_finite(){return None}
 let node=row.shift_node_in(names)?;
 let align=resolved_alignment(row,frames.get(2)?,node,node,None,Some(parent_animation),None,
  facing,facing,false,false,0.,0.,false,&Tables::Unavailable)?;
 let (delta38,delta40)=translate_named_entry(row,names,frames,flag18,align.translation,position38,position40)?;
 Some(ChildEntry{alignment:align,node,delta38,delta40})
}
/// Shared XYZ buffer sample. Slot indices and native flags are supplied by
/// the recovered transition state, never inferred from render FPS.
pub(crate) fn sample_buffer(frames:&[Vec<Vec3>],previous:usize,center:usize,
 interval:u32,step:u32)->Option<Vec<Vec3>>{
 let a=frames.get(previous)?;let b=frames.get(center)?;let c=frames.get(center.checked_add(1)?)?;
 if a.len()!=b.len()||b.len()!=c.len(){return None}
 let w=crate::original_animation_playback::SampleWeights::at(interval,step)?;
 Some((0..a.len()).map(|i|w.vector(a[i],b[i],c[i])).collect())
}
#[cfg(test)]mod tests{
 use super::*;
 #[test]fn offset_table_selection_and_default(){
  let a=BTreeMap::from([("K".to_string(),17.)]);let b=BTreeMap::from([("K".to_string(),-3.)]);
  let t=Tables::Present{when_true:&a,when_false:&b,true_default:8.,false_default:9.};
  let x=Offset{literal:0.,key:Some("K".into())};assert_eq!(x.evaluate(true,&t),Some(17.));assert_eq!(x.evaluate(false,&t),Some(-3.));
  assert_eq!(x.evaluate(false,&Tables::Unavailable),None);assert_eq!(x.evaluate(false,&Tables::NativeOwnerAbsent),Some(0.));
  let x=Offset{literal:1.5,key:None};assert_eq!(x.evaluate(true,&Tables::Unavailable),Some(1.5));
  let x=Offset{literal:0.,key:Some("missing".into())};assert_eq!(x.evaluate(false,&t),Some(9.));
 }
 #[test]fn exact_source_nodes_and_explicit_align(){
  assert_eq!(standard_node("NPivot"),Some(18));assert_eq!(standard_node("NHeel_2"),Some(30));assert_eq!(standard_node("NHeel_1"),Some(31));
  let i=direct_row("LaidoKatanaSlash","laido_katana_basic_slash_1").unwrap();
  let r=row(i).unwrap();assert_eq!(r.axes,Some([true,false,true]));
  assert_eq!(r.source.as_ref().unwrap().standard_node,Some(30));assert_eq!(r.target.as_ref().unwrap().object,4);
 }
 #[test]fn missile_shift_model_node_uses_its_own_rig(){
  let i=direct_row("RangedKunaiOfWindWeapon","kunai_of_wind_start").unwrap();
  let r=row(i).unwrap();
  assert!(r.has_shift_model_node());assert_eq!(r.shift_model_node,"Ranged-Node2_1");
  assert_eq!(r.shift_model_index,None);
  assert_eq!(r.axes,Some([true,false,true]));
  let names=["Ranged-Node1_1","Ranged-Node2_1","Ranged-Node3_1","Ranged-Node4_1"];
  assert_eq!(r.shift_node_in(&names),Some(1));
  assert_eq!(r.shift_node_in(&["NPivot","NHeel_1"]),None);
  assert_eq!(r.shift_node_in(&["Ranged-Node2_1","Ranged-Node2_1"]),None);
  let rig=model_rig("mdl_ranged_kunai_of_wind").unwrap();
  assert_eq!(rig.len(),69);assert_eq!(r.shift_node_in(rig),Some(1));
  assert_eq!(model_rig("SkeletonMissile").unwrap().len(),4);
  let mut frames=vec![vec![Vec3::ONE;69];4];
  let shift=Vec3::new(5.,0.,3.);
  let got=translate_named_entry(r,&rig,&mut frames,true,shift,Vec3::X,Vec3::Y).unwrap();
  assert_eq!(got,(Vec3::new(5.,1.,4.),Vec3::new(6.,0.,4.)));
  assert_eq!(frames[0],vec![Vec3::ONE;69]);assert_eq!(frames[1],frames[0]);
  assert_eq!(frames[2],vec![Vec3::new(6.,1.,4.);69]);assert_eq!(frames[3],frames[2]);
  let mut unseeded=vec![vec![Vec3::ONE;69];3];
  assert_eq!(translate_named_entry(r,&rig,&mut unseeded,false,shift,Vec3::X,Vec3::Y),Some(got));
  assert_eq!(unseeded[0],frames[2]);
  let before=frames.clone();
  assert!(translate_named_entry(r,&rig,&mut frames,true,Vec3::splat(f32::NAN),Vec3::X,Vec3::Y).is_none());
  assert_eq!(frames,before);
 }
 #[test]fn source_child_named_entry_applies_parent_animation_axes(){
  let r=row(direct_row("RangedKunaiOfWindWeapon","kunai_of_wind_start").unwrap()).unwrap();
  let names=model_rig("mdl_ranged_kunai_of_wind").unwrap();
  let mut frames=vec![vec![Vec3::new(1.,2.,3.);69];4];
  let original=frames.clone();
  let e=prepare_child_named_entry(r,names,&mut frames,true,1,Vec3::new(10.,20.,30.),Vec3::X,Vec3::Y).unwrap();
  assert_eq!(e.node,1);assert_eq!(e.alignment.translation,Vec3::new(10.,0.,30.));
  assert_eq!(e.delta38,Vec3::new(10.,2.,33.));assert_eq!(e.delta40,Vec3::new(11.,1.,33.));
  assert_eq!(frames[..2],original[..2]);assert_eq!(frames[2][1],Vec3::new(11.,2.,33.));
  let before=frames.clone();
  assert!(prepare_child_named_entry(r,names,&mut frames,true,0,Vec3::ZERO,Vec3::X,Vec3::Y).is_none());
  assert_eq!(frames,before);
 }
 #[test]fn native_buffer_uses_all_coordinates(){
  let f=vec![vec![Vec3::new(0.,2.,4.);67],vec![Vec3::new(2.,4.,8.);67],vec![Vec3::new(8.,12.,16.);67]];
  let got=sample_buffer(&f,0,1,4,3).unwrap();assert_eq!(got.len(),67);assert_eq!(got[18],Vec3::new(5.,8.,12.));
  assert!(sample_buffer(&f,0,2,4,3).is_none());
 }
}
''',encoding="utf-8")
def edit(path,a,b):
 p=R/path;s=p.read_text(encoding="utf-8");assert s.count(a)==1,(path,a,s.count(a));p.write_text(s.replace(a,b,1),encoding="utf-8")
edit("src/lib.rs","#[allow(dead_code)] mod original_entry_alignment;","#[allow(dead_code)] mod original_entry_alignment;\n#[allow(dead_code)] mod original_transition_xml;")
# Attach the actual source record to the same physics pose identity used by AI.
# This is a live data binding, NOT a change to the existing interpolation.
edit("src/physics.rs","sampled_action:Option<Move>, pub elevation",
 "sampled_action:Option<Move>, native_align_row:Option<usize>, pub elevation")
edit("src/physics.rs","let source=source_move(a);let action=a.anim.action;let flight=",
 "let source=source_move(a);let action=a.anim.action;let native_align_row=source.and_then(|n|crate::original_transition_xml::direct_row(n,clip));let flight=")
edit("src/physics.rs","state.sampled_action=Some(action);state.facing=",
 "state.sampled_action=Some(action);state.native_align_row=native_align_row;state.facing=")
report={"native_sha256":SHA,"direct_region_verification":direct,
 "native_regions":[{"va":hex(a),"length":hex(n),"sha256":h} for a,n,h in regions],
 "xml_sha256":digest(moves.read_bytes()),"standard_skeleton_sha256":digest(sk.read_bytes()),
 "align_records":len(rows),"valid_align_records":sum(not r["invalid"] for r in rows),"direct_unique_move_bindings":len(unique),
 "duplicate_direct_move_keys":{k:v for k,v in by_move.items() if len(v)!=1},
 "named_offsets":dict(keys),"named_offset_definition_candidates":candidates,"unknown_object_names":dict(unknown_objects),
 "unknown_player_names":dict(unknown_players),"nonstandard_nodes":dict(unknown_nodes),
 "raw_depth_tracks":len(rawmeta),"raw_frames":frames_total,"raw_frame_flags":dict(flags),
 "live_binding":"direct unique source Move + clip -> native Align row attached to physics pose identity",
 "shift_model_node":"resolve original model rig by name; prepare parent Animation child working buffer with named-node deltas; native actor fields and delta consumer not bound",
 "live_native_interpolator":False,
 "remaining":["Bind native per-fighter table population and flag producer for symbolic offsets",
 "Resolve native template composition order, runtime model references, alternate node lookup and per-node flags",
 "Use source raw frames without pivot-relative rounding; reproduce seed generation and native buffer cursor in fixed update",
 "Differentially verify event indices, collisions, movement and AI before replacing legacy blend"]}
(R/"analysis/native_transition_xml_report.json").write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding="utf-8")
print("Original transition XML:",len(rows),"Align records;",len(unique),"direct unique move bindings;",len(nodes),"standard nodes;",frames_total,"raw frame records. No unverified live pose replacement.")
