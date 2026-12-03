#!/usr/bin/env python3
"""Source-backed Chaos selection and Overdrive modifier registry.

No guessed input time window, no fabricated NEO move, no generic projectile
substitution. The live OD registry consumes verified native index events
only on actors already carrying the Chaos perk. The child factory and input
history producers remain explicit prerequisites to enabling new moves.
"""
import os,sys,json,math,struct,hashlib,zipfile,collections,xml.etree.ElementTree as ET
from pathlib import Path
R=Path(os.environ.get("PROJECT_DIR",".")).resolve()
D=R/"assets/data"
sys.path.insert(0,str(R/"tools"))
from probe import unpack
from serial import objects
from import_apk import text as text_asset
from decode_models import from_apk,decode
SHA="989303f321fc6abfc8dc4e7a15fb348b5038adc2a042b93aa7f7d36de98ed4d9"
apk=Path(os.environ["RF_ORIGINAL_APK"])
if apk.is_dir():
 apks=list(apk.glob("*.apk"));assert len(apks)==1;apk=apks[0]
def sha(b):return hashlib.sha256(b).hexdigest()
def save(name,v):(D/name).write_text(json.dumps(v,ensure_ascii=False,separators=(",",":"),allow_nan=False),encoding="utf-8")
def rep(s,a,b):
 if s.count(a)!=1:raise RuntimeError(f"Expected one anchor, found {s.count(a)}: {a[:160]!r}")
 return s.replace(a,b,1)
def edit(path,fn):
 p=R/path;s=p.read_text(encoding="utf-8");v=fn(s);assert v!=s,path;p.write_text(v,encoding="utf-8")
def tree(e):
 return {"tag":e.tag,"attrs":dict(e.attrib),"children":[tree(c) for c in e]}
def children(m,tag):
 e=m.find(tag)
 return [] if e is None else [tree(c) for c in e]
regions=[
 (0x345e138,0x1e0,"074a7d8e1ed6e346b83887eea29a19c73250dfd1584f150217fdad087e402b9c"),
 (0x345e318,0x124,"af1ffaab55dc7ae741cd4e17aa9c6f3c9040a8e92d02c209ec4521cb32f5fcef"),
 (0x354a728,0x204,"b1f255f030640299d006a187876cef20ccb6bb75e8820dca679b43f266fc4faa"),
 (0x34d2fb0,0x244,"c0688cce06774bd82b48a39911edd0c57d6e8184041e634687b256c20e022472"),
 (0x3273fe4,0x114,"ed85fbe588634dc791adb990f848b7d9bf964cdb01c7e791d0edfcab32bdd55b"),
 (0x3272ad8,0x394,"75b4989cf3f247ed99cd6c7b85b3354cb3ae120a2edc8f2e8a901d622e8360b0"),
]
with zipfile.ZipFile(apk) as z:
 elf=z.read("lib/arm64-v8a/libil2cpp.so")
 assert sha(elf)==SHA
 ph=struct.unpack_from("<Q",elf,32)[0];es,ct=struct.unpack_from("<HH",elf,54)
 def read(a,n):
  for i in range(ct):
   k,fl,o,v,_,fs,_,_=struct.unpack_from("<IIQQQQQQ",elf,ph+i*es)
   if k==1 and fl&1 and v<=a and a+n<=v+fs:return elf[o+a-v:o+a-v+n]
  raise ValueError(hex(a))
 for a,n,h in regions:assert sha(read(a,n))==h,hex(a)
 # IFIOJFNOLIH::HGMAFEPKKGB: compare AND=2 and OR=1; XOR child
 # result with Not; OR short-circuits on true, AND on false.
 for a,w in [(0x345e218,0x7100093f),(0x345e220,0x7100053f),(0x345e224,0x4a080008),(0x345e274,0x7100051f)]:
  assert struct.unpack("<I",read(a,4))[0]==w
 del elf
 moves=z.read("assets/sfml_data/mod/gamedata/animations/moves.xml")
 perks=z.read("assets/sfml_data/mod/gamedata/perks.xml")
 assert sha(perks)=="53c569f799cb162dc59bc81a5600b2976f0b1bac96d0cb836f73fff5a8044bec"
 root=ET.fromstring(moves)
 rules=[]
 for ordinal,m in enumerate(root.find("Moves")):
  name=m.get("Name","");templates=m.get("Template","").split("|")
  if not (name.startswith("ShadowBlast") or name=="NEOReady" or any(t in templates for t in ("ODStart","NEOReady","ShadowBlastPlayer","ShadowBlastPlayerPlus","ChaosBreak"))):continue
  if not m.get("FileName"):continue
  rules.append({"ordinal":ordinal,"name":name,"stem":Path(m.get("FileName")).stem.lower(),
   "attributes":dict(m.attrib),"templates":[t for t in templates if t],
   "conditions":children(m,"Conditions"),"locks":children(m,"Locks"),
   "events":children(m,"Events"),"actions":children(m,"Actions"),
   "intervals":children(m,"Intervals"),"align":children(m,"Align"),"direction":children(m,"SetDirection")})
 od=[r for r in rules if "ODStart" in r["templates"]]
 assert len(od)==11
 gestures={"ODStart":[("RaidCharge","Tap"),("RaidCharge","Tap")],
  "ShadowBlastLowStart":[("Forward","Hold"),("RaidCharge","Tap")],
  "ShadowBlastHighStart":[("Back","Hold"),("RaidCharge","Tap")],
  "ShadowBlastLowStartPlus":[("Down-Forward","Hold"),("Punch","Tap")],
  "ShadowBlastHighStartPlus":[("Up-Forward","Hold"),("Punch","Tap")]}
 def keys(r):
  ks=[n for n in r["conditions"] if n["tag"]=="Keys"]
  assert len(ks)==1,r["name"]
  return [(n["attrs"]["Type"],n["attrs"]["PressType"]) for n in ks[0]["children"]]
 for r in od:
  assert keys(r)==gestures["ODStart"]
  assert any(n["tag"]=="Bullets" and n["attrs"]=={"Type":"RaidChargeBullet","Min":"5"} for n in r["conditions"])
 for name,expected in gestures.items():
  if name=="ODStart":continue
  found=[r for r in rules if r["name"]==name]
  assert len(found)==1 and keys(found[0])==expected,name
 def text_from(src,wanted):
  blob=z.read(src);found={}
  for cab,d in unpack(blob) if blob.startswith(b"UnityFS\0") else [(b"",blob)]:
   if len(d)<48 or struct.unpack_from(">I",d,8)[0]!=22:continue
   for pid,kind,payload in objects(d):
    if kind!=49:continue
    try:name,raw=text_asset(payload)
    except (ValueError,AssertionError,struct.error,UnicodeError):continue
    if name.lower()==wanted:found.setdefault(sha(raw),(raw,pid))
  assert len(found)==1,(src,wanted,list(found))
  return next(iter(found.values()))
 rig_bundle="assets/sfml_data/gamedata/bundles/ZONES/ZONE_1"
 rig_raw,rig_pid=text_from(rig_bundle,"mdl_skeleton_magic")
 rig_xml=decode(rig_raw,from_apk(z))
 rig=ET.fromstring(rig_xml)
 nodes=list(rig.find("Nodes"));edges=list(rig.find("Edges"))
 assert [n.tag for n in nodes]==["Magic-Node1_1","Magic-Node2_1","Magic-Node3_1","Magic-Node4_1"]
 assert [e.tag for e in edges]==["Magic-Edge"+str(i)+"_1" for i in range(1,7)]
 node_index={n.tag:i for i,n in enumerate(nodes)}
 child_bundle="assets/sfml_data/gamedata/bundles/RAIDS V3 CONTENT/SFR"
 child_raw,child_pid=text_from(child_bundle,"circle_middle")
 count,=struct.unpack_from("<I",child_raw);assert count==4
 frames=[];flags=[];off=4
 for _ in range(count):
  flag,n=struct.unpack_from("<BI",child_raw,off);off+=5
  assert n==4
  pts=list(struct.iter_unpack("<fff",child_raw[off:off+12*n]));off+=12*n
  assert len(pts)==n and all(math.isfinite(x) for pt in pts for x in pt)
  frames.append(pts);flags.append(flag)
 assert off==len(child_raw) or (off+1==len(child_raw) and child_raw[off:]==b"\1")
 child_rules=[r for r in rules if r["stem"]=="circle_middle" and "ChaosBreak" in r["templates"]]
 assert len(child_rules)>=3
 for r in child_rules:
  attack=[i for i in r["intervals"] if i["attrs"].get("Type")=="Attack"]
  assert len(attack)==1
  parts=next(x for x in attack[0]["children"] if x["tag"]=="AttackingParts")
  assert {x["attrs"]["Name"] for x in parts["children"]}=={e.tag for e in edges}
 child={"nodes":[{"name":n.tag,"position":[float(n.get(k)) for k in ("X","Y","Z")],"attrs":dict(n.attrib)} for n in nodes],
  "edges":[{"name":e.tag,"a":node_index[e.get("End1")],"b":node_index[e.get("End2")],"length":float(e.get("Length")),"attrs":dict(e.attrib)} for e in edges],
  "frames":frames,"flags":flags,"source_rig_sha256":sha(rig_raw),"source_xml_sha256":sha(rig_xml),
  "track_sha256":sha(child_raw),"rig_bundle":rig_bundle,"rig_path_id":rig_pid,"track_bundle":child_bundle,"track_path_id":child_pid}
 save("original_chaos_selection.json",rules)
 save("original_chaos_child.json",child)
 (D/"original_chaos_child.bytes").write_bytes(child_raw)
 # Prove the existing throw selection really consumes the named flag.
 throw_moves=[m.get("Name") for m in root.find("Moves") if any(e.get("Name")=="NoThrows" and e.get("Not")=="1" for e in m.findall("Conditions//ModExists"))]
 assert throw_moves
p=ET.fromstring(perks).find(".//Perk[@Name='PERK_CHAOS_SYSTEM']")
assert p is not None
triggers=p.findall("Trigger")
def action(t,tag,name):
 a=t.find("Actions/"+tag+"[@Name='"+name+"']")
 assert a is not None,(tag,name)
 return a.attrib
start=next(t for t in triggers if t.find("Events/RoundStageStart[@Name='StartStance']") is not None and t.find("Actions/SetModVariable[@Name='NoSetEffect']") is not None)
assert action(start,"SetModVariable","NoSetEffect")["Value"]=="1"
assert action(start,"SetModVariable","ChaosCancelTimes")["Value"]=="0"
assert action(start,"SetModVariable","ChargeTime")["Value"]=="360"
assert action(start,"SetModVariable","MAXCancelTimes")["Value"]=="2"
od_start=next(t for t in triggers if t.find("Events/IntervalEnd[@Name='ODStart']") is not None)
assert [(a.tag,a.get("Name","")) for a in od_start.find("Actions")]==[
 ("SetRangeVariable","AnimationRecord"),("ModAttributes",""),("ModAttributes","ODBuff"),
 ("ModAttributes","ODDebuff1"),("ModAttributes","ODDebuff2"),("ModFlag","NoThrows"),
 ("ModFlag","NoThrows"),("ModFlag","OD"),("ModFlag","DuringOD"),("ChangeModelColor","ODColor"),
 ("SetModFrames","CancelTimesIcon"),("SetRangeVariable","ChaosCancelTimes"),
 ("ApplyModEffect","CancelTimesIcon"),("ClearMods","CancelCharge"),("ClearMods","ODCharge")]
assert [a.get("Player") for a in od_start.findall("Actions/ModFlag[@Name='NoThrows']")]==["Me","Enemy"]
assert all(a.get("Frames")=="?Variable[ODFrames] * 60 + 60" for a in od_start.findall("Actions/ModFlag[@Name='NoThrows']"))
assert action(od_start,"ChangeModelColor","ODColor")["Color"]=="#A0A0A0"
assert action(od_start,"ModFlag","OD")["Frames"]=="?Variable[ODFrames] * 60"
assert action(od_start,"ModFlag","DuringOD")["Frames"]=="?Variable[ODFrames] * 60 + 120"
od_end=next(t for t in triggers if t.find("Events/ModExpires[@Name='OD']") is not None)
assert [(a.tag,a.get("Name","")) for a in od_end.find("Actions")]==[
 ("SetModFrames","CancelTimesIcon"),("ModFlag","CancelCharge"),("SetRangeVariable","ODFrames"),
 ("ModFlag","ODEND"),("ModFlag","ODENDMOVE"),("ModFlag","ODCharge")]
assert action(od_end,"SetRangeVariable","ODFrames")["Value"]=="0"
assert action(od_end,"ModFlag","CancelCharge")["Frames"]=="600"
assert action(od_end,"ModFlag","ODCharge")["Frames"]=="300"
assert action(od_end,"ModFlag","ODEND")["Frames"]=="60"
assert action(od_end,"ModFlag","ODENDMOVE")["Frames"]=="1"
(R/"src/original_chaos_selection.rs").write_text(r'''//! Original XML selection trees and exact Overdrive action registrations.
 //! IFIOJFNOLIH::HGMAFEPKKGB (0x345e138) implements nested OR/AND with
 //! child Not. Missing runtime evidence is deliberately distinct from
 //! native false: never turn an unavailable predicate into an activation.
use std::{collections::BTreeMap,sync::OnceLock};
use serde::Deserialize;
use crate::{core::Actor,original_mod_lifetime::Lifetime};
#[derive(Clone,Debug,Deserialize)]
pub(crate) struct Node{
 pub(crate) tag:String,pub(crate) attrs:BTreeMap<String,String>,pub(crate) children:Vec<Node>,
}
impl Node{
 fn attr(&self,k:&str)->Option<&str>{self.attrs.get(k).map(String::as_str)}
 fn get(&self,k:&str)->&str{self.attr(k).unwrap_or("")}
}
#[derive(Clone,Debug,Deserialize)]
pub(crate) struct Rule{
 pub(crate) ordinal:usize,pub(crate) name:String,pub(crate) stem:String,
 pub(crate) attributes:BTreeMap<String,String>,pub(crate) templates:Vec<String>,
 pub(crate) conditions:Vec<Node>,pub(crate) locks:Vec<Node>,pub(crate) events:Vec<Node>,
 pub(crate) actions:Vec<Node>,pub(crate) intervals:Vec<Node>,pub(crate) align:Vec<Node>,
 pub(crate) direction:Vec<Node>,
}
pub(crate) fn rules()->&'static [Rule]{
 static DB:OnceLock<Vec<Rule>>=OnceLock::new();
 DB.get_or_init(||serde_json::from_str(include_str!("../assets/data/original_chaos_selection.json")).expect("original Chaos selection"))
}
fn and(xs:&[Node],leaf:&mut impl FnMut(&Node)->Option<bool>)->Option<bool>{
 let mut unknown=false;
 for x in xs{match evaluate(x,leaf){Some(false)=>return Some(false),None=>unknown=true,_=>{}}}
 if unknown{None}else{Some(true)}
}
fn or(xs:&[Node],leaf:&mut impl FnMut(&Node)->Option<bool>)->Option<bool>{
 let mut unknown=false;
 for x in xs{match evaluate(x,leaf){Some(true)=>return Some(true),None=>unknown=true,_=>{}}}
 if unknown{None}else{Some(false)}
}
fn evaluate(n:&Node,leaf:&mut impl FnMut(&Node)->Option<bool>)->Option<bool>{
 let v=if n.tag=="Operator"{
  match n.get("Type"){"Or"=>or(&n.children,leaf),"And"=>and(&n.children,leaf),_=>None}
 }else{leaf(n)}?;
 match n.attr("Not"){None|Some("0")=>Some(v),Some("1")=>Some(!v),_=>None}
}
pub(crate) fn eligible(r:&Rule,mut leaf:impl FnMut(&Node)->Option<bool>)->Option<bool>{
 match and(&r.locks,&mut leaf){Some(false)=>Some(false),Some(true)=>and(&r.conditions,&mut leaf),
  None=>match and(&r.conditions,&mut leaf){Some(false)=>Some(false),_=>None}}
}
/// NDPELCOAPFH identifiers recovered from the original metadata.
#[derive(Clone,Copy,Debug,PartialEq,Eq)]
#[repr(u8)]
pub(crate) enum Key{UpForward=2,Forward=3,DownForward=4,Back=7,Punch=9,RaidCharge=13}
#[derive(Clone,Copy,Debug,PartialEq,Eq)]
pub(crate) enum Press{Tap,Hold}
#[derive(Clone,Copy,Debug,PartialEq,Eq)]
pub(crate) struct KeySpec{pub(crate) key:Key,pub(crate) press:Press}
fn key_spec(n:&Node)->Option<KeySpec>{
 if n.tag!="Key"{return None}
 let key=match n.get("Type"){"Up-Forward"=>Key::UpForward,"Forward"=>Key::Forward,
 "Down-Forward"=>Key::DownForward,"Back"=>Key::Back,"Punch"=>Key::Punch,"RaidCharge"=>Key::RaidCharge,_=>return None};
 let press=match n.get("PressType"){"Tap"=>Press::Tap,"Hold"=>Press::Hold,_=>return None};
 Some(KeySpec{key,press})
}
pub(crate) fn gesture(r:&Rule)->Option<Vec<KeySpec>>{
 r.conditions.iter().find(|n|n.tag=="Keys")?.children.iter().map(key_spec).collect()
}
/// This boundary accepts key observations already validated by the native
/// history/tap-duration producer. It does NOT guess that duration or
/// conflate two taps with a held button.
#[derive(Clone,Copy,Debug)]
pub(crate) struct KeyObservation{pub(crate) spec:KeySpec,pub(crate) event_id:u64}
pub(crate) fn match_keys(required:&[KeySpec],observed:&[KeyObservation])->bool{
 required.len()==observed.len()&&required.iter().zip(observed).all(|(r,o)|*r==o.spec)&&
 observed.windows(2).all(|w|w[0].event_id<w[1].event_id)
}
#[derive(Clone,Copy,Debug,PartialEq,Eq)]
pub(crate) enum Target{Me,Enemy}
#[derive(Clone,Copy,Debug,PartialEq,Eq)]
pub(crate) enum Payload{Flag,Attribute(&'static str,i32),Color(&'static str)}
#[derive(Clone,Debug)]
struct Entry{name:&'static str,target:Target,payload:Payload,life:Lifetime}
#[derive(Clone,Debug,Default)]
pub(crate) struct Registry{
 initialized:bool,entries:Vec<Entry>,
 pub(crate) od_frames:i32,pub(crate) no_set_effect:i32,pub(crate) animation_record:i32,
 pub(crate) cancel_times:i32,pub(crate) icon_frames:Option<i32>,
}
impl Registry{
 fn add(&mut self,name:&'static str,target:Target,payload:Payload,frames:i32){
  self.entries.push(Entry{name,target,payload,life:Lifetime::new(frames)});
 }
 fn flag(&mut self,name:&'static str,target:Target,frames:i32){self.add(name,target,Payload::Flag,frames);}
 fn attr(&mut self,name:&'static str,key:&'static str,value:i32,frames:i32){
  self.add(name,Target::Me,Payload::Attribute(key,value),frames);
 }
 pub(crate) fn exists(&self,name:&str,target:Target)->bool{
  self.entries.iter().any(|e|e.name==name&&e.target==target)
 }
 pub(crate) fn no_throws(&self)->bool{self.entries.iter().any(|e|e.name=="NoThrows")}
 pub(crate) fn attribute(&self,key:&str,target:Target)->i32{
  self.entries.iter().filter_map(|e|match e.payload{
   Payload::Attribute(k,v) if k==key&&e.target==target=>Some(v),_=>None
  }).fold(0,i32::saturating_add)
 }
 fn mark(&mut self,name:&str){
  for e in &mut self.entries{if name.is_empty()||e.name==name{e.life.mark();}}
 }
 /// Current live port boundary: first fixed fight step, after intro.
 /// StartStance variable defaults come directly from the source XML.
 /// Do not assign the Chaos perk or fabricate any EnemyChild events.
 pub(crate) fn begin_fight(&mut self){
  if self.initialized{return}
  self.initialized=true;
  self.no_set_effect=1;
  self.od_frames=0;
  self.cancel_times=0;
  self.icon_frames=Some(999999999);
  let charge=if self.exists("ODRapidCharge",Target::Me){180}else{360};
  self.flag("ODCharge",Target::Me,charge);
 }
 /// Called only on the confirmed source IntervalEnd(ODStart) event.
 /// Separate entries preserve exact durations and target identities;
 /// SetModFrames icon requests are retained, not treated as a UI timer.
 pub(crate) fn start_od(&mut self)->bool{
  if !self.initialized{return false}
  let active=self.exists("OD",Target::Me);
  let Some(p)=crate::original_chaos_events::od_start(self.od_frames,self.no_set_effect,active)else{return false};
  self.animation_record=0;
  self.attr("","DamageUp",p.damage_up,p.damage_up_frames);
  self.attr("ODBuff","CriticalChance",p.critical_chance,p.active_frames);
  self.attr("ODDebuff1","MagicDamageRecharge",p.magic_debuff,p.magic_debuff_frames);
  self.attr("ODDebuff2","MagicPainRecharge",p.magic_debuff,p.magic_debuff_frames);
  self.flag("NoThrows",Target::Me,p.throw_block_frames);
  self.flag("NoThrows",Target::Enemy,p.throw_block_frames);
  self.flag("OD",Target::Me,p.active_frames);
  self.flag("DuringOD",Target::Me,p.during_frames);
  self.add("ODColor",Target::Me,Payload::Color("#A0A0A0"),p.active_frames);
  self.icon_frames=Some(p.icon_frames);
  self.cancel_times=0;
  self.mark("CancelCharge");self.mark("ODCharge");
  true
 }
 fn expired(&mut self,name:&'static str){
  if name=="ODCharge"{
   let active=self.exists("OD",Target::Me);
   let rapid=self.exists("ODRapidCharge",Target::Me);
   if let Some((frames,next))=crate::original_chaos_events::od_charge_expired(self.od_frames,active,rapid){
    self.od_frames=frames;self.flag("ODFramesUp1",Target::Me,1);self.flag("ODCharge",Target::Me,next as i32);
   }
  }else if name=="OD"{
   self.icon_frames=Some(601);
   self.flag("CancelCharge",Target::Me,600);
   self.od_frames=0;
   self.flag("ODEND",Target::Me,60);
   self.flag("ODENDMOVE",Target::Me,1);
   self.flag("ODCharge",Target::Me,300);
  }
 }
 /// Natively, removal does not skip the following element. New entries
 /// are registered separately, including multiple identically named flags.
 pub(crate) fn tick(&mut self){
  if !self.initialized{return}
  let mut i=0;
  while i<self.entries.len(){
   if self.entries[i].life.after_update(){
    let e=self.entries.remove(i);self.expired(e.name);
   }else{i+=1;}
  }
  self.cleanup();
 }
 fn cleanup(&mut self){
  let mut i=0;
  while i<self.entries.len(){
   if self.entries[i].life.cleanup_requested(false){
    let e=self.entries.remove(i);self.expired(e.name);
   }else{i+=1;}
  }
 }
}
/// Runtime query bridge for already verified animation identities. Input
/// history, bullet count, unsupported flags and other item locks remain
/// unknown unless an authoritative producer supplies them. The caller
/// must not activate a movement from a partial evaluation.
pub(crate) struct ActorQuery<'a>{
 pub(crate) me:&'a Actor,pub(crate) enemy:&'a Actor,
 pub(crate) stage:Option<&'a str>,pub(crate) keys:Option<&'a [KeyObservation]>,
 pub(crate) raid_bullets:Option<u32>,
}
impl ActorQuery<'_>{
 pub(crate) fn leaf(&self,n:&Node)->Option<bool>{
  let (who,other)=match n.attr("Player"){
   None|Some("Me")=>(self.me,self.enemy),
   Some("Enemy")=>(self.enemy,self.me),_=>return None,
  };
  match n.tag.as_str(){
   "CurrentAnimation"=>crate::original_chaos_events::actor_category(who,n.get("Name")),
   "CurrentInterval"=>crate::original_chaos_events::actor_interval(who,n.get("Name")),
   "Perk"=>Some(who.enchants.iter().any(|p|p.id==n.get("Name"))),
   "RoundStage"=>Some(self.stage?==n.get("Name")),
   "Keys"=>{let req:Vec<_>=n.children.iter().map(key_spec).collect::<Option<_>>()?;
    Some(match_keys(&req,self.keys?))}
   "Bullets" if n.get("Type")=="RaidChargeBullet"=>{
    let v=self.raid_bullets?;let min=n.get("Min").parse::<u32>().ok()?;
    Some(v>=min)
   }
   "ModExists" if n.attr("Namespace").is_none()=>{
    let name=n.get("Name");let reg=&who.status.chaos_trace.od;
    if ["OD","ODBuff","ODDebuff1","ODDebuff2","DuringOD","ODEND","ODENDMOVE","ODCharge","ODColor","NoThrows"].contains(&name){
     if !reg.initialized&&!other.status.chaos_trace.od.initialized{return None}
     Some(reg.exists(name,Target::Me)||other.status.chaos_trace.od.exists(name,Target::Enemy))
    }else{None}
   }
   _=>None,
  }
 }
}
#[derive(Clone,Debug,Deserialize)]
struct ChildNode{name:String,position:[f32;3]}
#[derive(Clone,Debug,Deserialize)]
struct ChildEdge{name:String,a:usize,b:usize,length:f32}
#[derive(Clone,Debug,Deserialize)]
pub(crate) struct Child{
 nodes:Vec<ChildNode>,edges:Vec<ChildEdge>,frames:Vec<Vec<[f32;3]>>,flags:Vec<u8>,
}
pub(crate) fn child()->&'static Child{
 static DB:OnceLock<Child>=OnceLock::new();
 DB.get_or_init(||serde_json::from_str(include_str!("../assets/data/original_chaos_child.json")).expect("original SkeletonMagic/circle_middle"))
}
impl Child{
 /// Exact local-space endpoints, no invented standard-rig hitbox.
 pub(crate) fn edges_at(&self,frame:usize)->Option<Vec<(&str,[f32;3],[f32;3])>>{
  let nodes=self.frames.get(frame)?;
  self.edges.iter().map(|e|Some((e.name.as_str(),*nodes.get(e.a)?,*nodes.get(e.b)?))).collect()
 }
}
#[derive(Clone,Debug,PartialEq,Eq)]
pub(crate) struct SpawnRequest{
 pub(crate) ordinal:usize,pub(crate) frame:i32,pub(crate) name:String,
 pub(crate) skeleton:String,pub(crate) weapon:String,
}
/// Only produce requests for exact authored CreatePlayer records. The
/// child factory must still execute the actual Birth/Align/Attack/Delete
/// graph. No generic projectile is substituted for this four-node rig.
pub(crate) fn spawn_requests(r:&Rule,index:i32)->Vec<SpawnRequest>{
 r.actions.iter().filter_map(|n|{
  if n.tag!="CreatePlayer"||n.get("Frame").parse::<i32>().ok()!=Some(index){return None}
  let name=n.attr("Name")?;
  if !matches!(name,"ShadowBlastHitLow"|"ShadowBlastHitHigh"){return None}
  let item=|ty:&str|n.children.iter().find(|i|i.tag=="Item"&&i.get("Type")==ty)?.attr("Name");
  Some(SpawnRequest{ordinal:r.ordinal,frame:index,name:name.into(),skeleton:item("Skeleton")?.into(),weapon:item("Weapon")?.into()})
 }).collect()
}
pub(crate) fn exact_spawn_requests(name:&str,clip:&str,index:i32)->Vec<SpawnRequest>{
 let mut selected=rules().iter().filter(|r|r.name==name&&(r.stem==clip||clip.strip_prefix("chaos_src_")==Some(r.stem.as_str())));
 let Some(r)=selected.next()else{return vec![]};
 if selected.next().is_some(){return vec![]}
 spawn_requests(r,index)
}
#[cfg(test)]mod tests{
 use super::*;
 fn rule(name:&str)->&'static Rule{rules().iter().find(|r|r.name==name).unwrap()}
 #[test]fn nested_or_and_and_not_do_not_admit_unknown(){
  let r=rule("NormalODStart");
  let yes=|n:&Node|match n.tag.as_str(){
   "Perk"|"Keys"|"Bullets"=>Some(true),
   "CurrentAnimation"=>Some(matches!(n.get("Name"),"Punch"|"Hit")),
   "CurrentInterval"=>Some(false),
   "ModExists"=>Some(matches!(n.get("Name"),"CANCELPLUS"|"NOSET")),_=>None,
  };
  assert_eq!(eligible(r,yes),Some(true));
  assert_eq!(eligible(r,|n|if n.get("Name")=="DuringOD"{None}else{yes(n)}),None);
  assert_eq!(eligible(r,|n|if n.get("Name")=="DuringOD"{Some(true)}else{yes(n)}),Some(false));
  assert_eq!(eligible(r,|n|if n.tag=="Bullets"{Some(false)}else{yes(n)}),Some(false));
 }
 #[test]fn original_gesture_ids_and_distinct_taps(){
  let g=gesture(rule("NormalODStart")).unwrap();
  assert_eq!(g,vec![KeySpec{key:Key::RaidCharge,press:Press::Tap};2]);
  assert_eq!(Key::RaidCharge as u8,13);
  let event=|id|KeyObservation{spec:g[0],event_id:id};
  assert!(match_keys(&g,&[event(2),event(3)]));
  assert!(!match_keys(&g,&[event(2),event(2)]));
  assert!(!match_keys(&g,&[event(2)]));
  assert_eq!(gesture(rule("ShadowBlastLowStartPlus")).unwrap()[0],KeySpec{key:Key::DownForward,press:Press::Hold});
  assert_eq!(gesture(rule("ShadowBlastHighStartPlus")).unwrap()[0].key,Key::UpForward);
 }
 #[test]fn all_original_parent_spawns_and_four_node_child(){
  let mut od=0;
  for r in rules(){
   if r.templates.iter().any(|t|t=="ODStart"){
    let a=r.actions.iter().find(|a|a.tag=="CreatePlayer").unwrap();
    let f=a.get("Frame").parse::<i32>().unwrap();
    let req=spawn_requests(r,f);
    assert_eq!(req.len(),1);assert_eq!((&*req[0].name,&*req[0].skeleton,&*req[0].weapon),("ShadowBlastHitLow","SkeletonMagic","MAGIC_FIRE_BALL"));
    assert!(spawn_requests(r,f+1).is_empty());od+=1;
   }
  }
  assert_eq!(od,11);
  assert_eq!(spawn_requests(rule("ShadowBlastLowMiddle"),28)[0].name,"ShadowBlastHitLow");
  assert_eq!(spawn_requests(rule("ShadowBlastHighMiddle"),28)[0].name,"ShadowBlastHitHigh");
  let c=child();assert_eq!((c.nodes.len(),c.edges.len(),c.frames.len(),c.flags.len()),(4,6,4,4));
  assert_eq!(c.edges_at(0).unwrap().len(),6);assert!(c.edges_at(4).is_none());
  assert_eq!(c.nodes[1].name,"Magic-Node2_1");
  assert_eq!(c.nodes[1].position,[-150.,150.,0.]);
  assert!(c.edges.iter().all(|e|e.length>0.));
 }
 #[test]fn registry_keeps_separate_source_attributes_and_targets(){
  let mut r=Registry::default();r.begin_fight();r.od_frames=5;
  assert!(r.start_od());assert!(!r.start_od());
  assert_eq!(r.attribute("DamageUp",Target::Me),1500);
  assert_eq!(r.attribute("CriticalChance",Target::Me),-10000);
  assert_eq!(r.attribute("MagicDamageRecharge",Target::Me),-999999);
  assert_eq!(r.attribute("MagicPainRecharge",Target::Me),-999999);
  assert!(r.exists("NoThrows",Target::Me)&&r.exists("NoThrows",Target::Enemy));
  assert!(r.exists("OD",Target::Me)&&r.exists("DuringOD",Target::Me));
  r.tick();assert!(!r.exists("ODCharge",Target::Me));
  for _ in 1..300{r.tick();}
  assert!(r.exists("OD",Target::Me));
  r.tick();assert!(!r.exists("OD",Target::Me));assert!(r.exists("DuringOD",Target::Me));
  assert_eq!(r.od_frames,0);assert!(r.exists("ODEND",Target::Me));assert!(r.exists("ODCharge",Target::Me));
  assert!(r.no_throws());
 }
 #[test]fn source_charge_expiry_uses_native_age_boundary(){
  let mut r=Registry::default();r.begin_fight();
  for _ in 0..360{r.tick();}assert_eq!(r.od_frames,0);
  r.tick();assert_eq!(r.od_frames,1);assert!(r.exists("ODFramesUp1",Target::Me));
 }
 #[test]fn active_od_no_throws_reaches_real_combat_guard(){
  let mut f=crate::core::Fight::default();let [a,b]=&mut f.actors;
  a.status.chaos_trace.od.begin_fight();a.status.chaos_trace.od.od_frames=5;
  assert!(a.status.chaos_trace.od.start_od());
  assert!(!crate::boss::can_throw(a,b));assert!(!crate::boss::can_throw(b,a));
 }
}
''',encoding="utf-8")
edit("src/lib.rs",lambda s:rep(s,"mod original_chaos_events;","mod original_chaos_events;\n#[allow(dead_code)] mod original_chaos_selection;"))
def events(s):
 s=rep(s,"fn actor_interval(a:&Actor,wanted:&str)->Option<bool>{","pub(crate) fn actor_interval(a:&Actor,wanted:&str)->Option<bool>{")
 s=rep(s,"fn actor_category(a:&Actor,wanted:&str)->Option<bool>{","pub(crate) fn actor_category(a:&Actor,wanted:&str)->Option<bool>{")
 s=rep(s,"pub(crate) last_candidate:Option<Trigger>,",
  "pub(crate) last_candidate:Option<Trigger>,\n pub(crate) od:crate::original_chaos_selection::Registry,\n pub(crate) spawn_candidates:Vec<crate::original_chaos_selection::SpawnRequest>,")
 s=rep(s,'if !new&&old.is_some_and(|(_,_,_,i)|i==index){return}\n  if interval_ended',
  'if !new&&old.is_some_and(|(_,_,_,i)|i==index){return}\n  self.spawn_candidates.extend(crate::original_chaos_selection::exact_spawn_requests(name,clip,index));\n  if interval_ended')
 s=rep(s,'''if let Some((n,c,age,i))=current(a){a.status.chaos_trace.observe(n,c,age,i);}
  else{a.status.chaos_trace.previous=None;}''',r'''let t=&mut a.status.chaos_trace;
  t.od.begin_fight();t.od.tick();t.spawn_candidates.clear();
  // Observe after releasing the mutable trace borrow. The exact source
  // index is the existing fixed-step pose preflight, not a render frame.
  if let Some((n,c,age,i))=current(a){
   let t=&mut a.status.chaos_trace;
   let before=t.od_ends;t.observe(n,c,age,i);
   if t.od_ends!=before{let _=t.od.start_od();}
  }else{a.status.chaos_trace.previous=None;}''')
 return s
edit("src/original_chaos_events.rs",events)
edit("src/boss.rs",lambda s:rep(s,"pub fn can_throw(a:&Actor,b:&Actor)->bool{",
 "pub fn can_throw(a:&Actor,b:&Actor)->bool{if a.status.chaos_trace.od.no_throws()||b.status.chaos_trace.od.no_throws(){return false}"))
def leaves(nodes):
 for n in nodes:
  if n["tag"]=="Operator":yield from leaves(n["children"])
  else:yield n["tag"]
report={"native_sha256":SHA,"source_moves_sha256":sha(moves),"source_perks_sha256":sha(perks),
 "native_regions":[{"address":hex(a),"length":n,"sha256":h} for a,n,h in regions],
 "selection_rule_count":len(rules),"condition_leaf_counts":dict(collections.Counter(t for r in rules for t in leaves(r["conditions"]+r["locks"]))),
 "gesture_rows":gestures,"od_parent_moves":[r["name"] for r in od],
 "child_rig":{"nodes":len(nodes),"edges":len(edges),"frames":len(frames),"track_sha256":sha(child_raw),"model_sha256":sha(rig_raw),"decoded_model_sha256":sha(rig_xml),"variants":[r["ordinal"] for r in child_rules]},
 "source_no_throws_move_conditions":throw_moves,
 "live":"For already-equipped Chaos actors, fixed-step OD registry consumes verified IntervalEnd(ODStart); NoThrows checks the registered source flag in the real throw eligibility path.",
 "limitations":["No new Chaos assignment, selection activation or UI RaidCharge replacement; original native key-history acceptance timing and bullet producer remain missing",
 "Condition interpreter evaluates exact source trees; unknown leaves (including unported CANCEL/CANCELPLUS producers) remain unknown",
 "ShadowBlast requests and four-node/six-edge raw model restored; native child Birth/Align/attack/contact/Delete scheduling not activated",
 "OD damage, crit, magic, model color and icon operations retained in registry; only NoThrows has live consumer; StartStance defaults projected at first fight step",
 "Full cancel-charge/rapid-charge and ModExpires parent event orchestration, cross-perk registry ordering and device parity remain unverified"]}
(R/"analysis/native_chaos_selection_report.json").write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding="utf-8")
print("Chaos selection:",len(rules),"source move variants, 11 OD parents, exact 4-node/6-edge child; live OD registry and NoThrows consumer; six Rust tests")
