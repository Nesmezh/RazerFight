#!/usr/bin/env python3
"""Import original Chaos source tracks and preserve actual event provenance.
No fabricated NEO animation, alternate input or incomplete Chaos perk is enabled.
"""
import os,sys,json,math,hashlib,struct,zipfile,collections,xml.etree.ElementTree as ET
from pathlib import Path
R=Path(os.environ.get("PROJECT_DIR",".")).resolve()
D=R/"assets/data"
sys.path.insert(0,str(R/"tools"))
from probe import unpack
from serial import objects
from import_apk import text as text_asset
SHA="989303f321fc6abfc8dc4e7a15fb348b5038adc2a042b93aa7f7d36de98ed4d9"
apk=Path(os.environ["RF_ORIGINAL_APK"])
if apk.is_dir():
 apks=list(apk.glob("*.apk"));assert len(apks)==1;apk=apks[0]
def sha(b):return hashlib.sha256(b).hexdigest()
def save(name,value):(D/name).write_text(json.dumps(value,separators=(",",":"),ensure_ascii=False,allow_nan=False),encoding="utf-8")
def rep(s,a,b):
 if s.count(a)!=1:raise RuntimeError(f"Expected one anchor, found {s.count(a)}: {a[:160]!r}")
 return s.replace(a,b,1)
def edit(path,fn):
 p=R/path;s=p.read_text(encoding="utf-8");v=fn(s);assert v!=s,path;p.write_text(v,encoding="utf-8")
with zipfile.ZipFile(apk) as z:
 assert sha(z.read("lib/arm64-v8a/libil2cpp.so"))==SHA
 moves=z.read("assets/sfml_data/mod/gamedata/animations/moves.xml")
 perks=z.read("assets/sfml_data/mod/gamedata/perks.xml")
 assert sha(perks)=="53c569f799cb162dc59bc81a5600b2976f0b1bac96d0cb836f73fff5a8044bec"
 root=ET.fromstring(moves)
 selected=[];rows=[];wanted=set()
 tags={"ODStart","ShadowBlastPlayer","ShadowBlastPlayerPlus","ChaosBreak","UltraSkill","NEOReady"}
 names={"NEOReady","ShadowBlastLowMiddle","ShadowBlastHighMiddle"}
 intervals={"ODStart","CantSlow","SpecialBlock","NEOSlow","NEOReady"}
 for ordinal,m in enumerate(root.find("Moves")):
  name=m.get("Name");stem=Path(m.get("FileName","")).stem.lower()
  if not name or not stem:continue
  ts=[t for t in m.get("Template","").split("|") if t]
  ints=[{"name":i.get("Name"),"start":i.get("Start"),"end":i.get("End")} for i in m.findall("Intervals/Interval") if i.get("Name") in intervals]
  # Retain exact variants instead of overwriting duplicate move names.
  def number(v):
   return int(v) if v is not None and v.lstrip("-").isdigit() else None
  row={"ordinal":ordinal,"name":name,"stem":stem,"templates":ts,
   "first":number(m.get("FirstFrame")),"last":number(m.get("EndFrame")),
   "intervals":[{"name":i["name"],"start":number(i["start"]),"end":number(i["end"])} for i in ints]}
  rows.append(row)
  if name.startswith("ShadowBlast") or name in names or tags.intersection(ts) or ints:
   selected.append({"row":row,"xml":ET.tostring(m,encoding="unicode"),"pack":m.get("PackName")})
   wanted.add(stem)
 assert len([r for r in rows if "ODStart" in r["templates"]])==11
 # Existing import indexes identify candidate Unity TextAssets only.
 # Verify all candidates directly against the exact APK, retaining
 # differing same-name byte streams as unresolved instead of first-wins.
 candidates=collections.defaultdict(set)
 for q in json.loads((R/"analysis/apk_report.json").read_text())["text_assets"]:
  n=q["name"].lower()
  if n in wanted:candidates[q["source"].split(":")[0]].add(n)
 for q in json.loads((R/"analysis/bundle_catalog.json").read_text()):
  for t in q["text_assets"]:
   n=t["name"].lower()
   if n in wanted:candidates[q["name"]].add(n)
 found=collections.defaultdict(dict)
 errors=[]
 def decode(raw):
  if len(raw)<4:raise ValueError("short header")
  count,=struct.unpack_from("<I",raw);off=4;out=[];flags=[]
  if not 0<count<=10000:raise ValueError("frame count")
  for _ in range(count):
   flag,n=struct.unpack_from("<BI",raw,off);off+=5
   if not 0<n<=256 or off+n*12>len(raw):raise ValueError("node count")
   pts=list(struct.iter_unpack("<fff",raw[off:off+n*12]));off+=n*12
   if not all(math.isfinite(x) for pt in pts for x in pt):raise ValueError("nonfinite coordinate")
   out.append(pts);flags.append(flag)
  if not (off==len(raw) or (off+1==len(raw) and raw[off:]==b"\1")):raise ValueError("trailing bytes")
  return out,flags
 for src,ns in sorted(candidates.items()):
  if src not in z.namelist():
   errors.append({"source":src,"reason":"candidate absent from exact APK"});continue
  blob=z.read(src)
  for cab,d in unpack(blob) if blob.startswith(b"UnityFS\0") else [(b"",blob)]:
   if len(d)<48 or struct.unpack_from(">I",d,8)[0]!=22:continue
   for pid,kind,payload in objects(d):
    if kind!=49:continue
    try:n,raw=text_asset(payload)
    except (ValueError,AssertionError,struct.error,UnicodeError):continue
    n=n.lower()
    if n not in ns:continue
    try:frames,flags=decode(raw)
    except (ValueError,struct.error) as e:
     errors.append({"source":src,"name":n,"reason":str(e)});continue
    digest=sha(raw)
    rec=found[n].setdefault(digest,{"raw":raw,"frames":frames,"flags":flags,"sources":[]})
    rec["sources"].append({"apk_entry":src,"path_id":pid})
  del blob
 # Search other original loose XML definitions for unresolved NEO/
 # SpecialBlock/CantSlow producers. These are evidence only, not merged
 # into the active main moves table without native loading precedence.
 other=[]
 for entry in z.infolist():
  if not entry.filename.lower().endswith((".xml",".zml")) or "/gamedata/" not in entry.filename or entry.file_size>32*1024*1024:continue
  if entry.filename.endswith("/animations/moves.xml") or entry.filename.endswith("/perks.xml"):continue
  raw=z.read(entry)
  if not any(t.encode() in raw for t in ("NEOReady","NEOSlow","SpecialBlock","CantSlow","UltraSkill")):continue
  try:x=ET.fromstring(raw)
  except ET.ParseError:continue
  matches=[]
  for m in x.iter("Move"):
   mt=m.get("Template","").split("|")
   if m.get("Name")=="NEOReady" or tags.intersection(mt) or any(i.get("Name") in intervals for i in m.findall("Intervals/Interval")):
    matches.append(ET.tostring(m,encoding="unicode"))
  if matches:other.append({"apk_entry":entry.filename,"sha256":sha(raw),"moves":matches})
del root
raw_index={};clips={};raw_blob=bytearray()
for n,variants in sorted(found.items()):
 for digest,r in sorted(variants.items()):
  raw=r["raw"];frames=r["frames"];counts=sorted(set(map(len,frames)))
  record={"sha256":digest,"offset":len(raw_blob),"length":len(raw),"frames":len(frames),
   "node_counts":counts,"flags":sorted(set(r["flags"])),"sources":r["sources"]}
  raw_blob.extend(raw);raw_index.setdefault(n,[]).append(record)
  # Only 67-node, unambiguous source tracks enter the standard-rig
  # preview library. Four-node projectile and 75-node weapon tracks
  # remain in exact raw form for their separate native model controllers.
  if len(variants)==1 and counts==[67]:
   clips["chaos_src_"+n]={"fps":30,"frames":[{"page":0,"rect":[0]*4,"offset":[0]*2,
    "size":[0]*2,"points":[[p[0]-f[18][0],p[1]] for p in f]} for f in frames]}
  if len(variants)==1:
   for row in rows:
    if row["stem"]==n and row["last"] is None:row["last"]=len(frames)
(D/"original_chaos_tracks.bin").write_bytes(raw_blob)
save("original_chaos_track_index.json",raw_index)
save("original_chaos_source_clips.json",clips)
save("original_chaos_source_rows.json",rows)
# Confirm original Overdrive action order and exact constants from the
# matching perk XML, not an approximate timer chosen by the port.
perk=ET.fromstring(perks).find(".//Perk[@Name='PERK_CHAOS_SYSTEM']")
assert perk is not None
triggers=perk.findall("Trigger")
def action_attrs(t,tag,name):
 a=t.find("Actions/"+tag+"[@Name='"+name+"']")
 assert a is not None,(tag,name)
 return a.attrib
charge=[]
for t in triggers:
 if t.find("Events/ModExpires[@Name='ODCharge']") is None:continue
 a=action_attrs(t,"ModFlag","ODCharge")
 assert action_attrs(t,"SetRangeVariable","ODFrames")["Value"]=="?Variable[ODFrames] + 1"
 charge.append(int(a["Frames"]))
assert charge==[360,1120,1300,180]
od=next(t for t in triggers if t.find("Events/IntervalEnd[@Name='ODStart']") is not None)
assert od.find("Conditions/ModExists").attrib=={"Name":"OD","Not":"1"}
assert action_attrs(od,"ModFlag","OD")["Frames"]=="?Variable[ODFrames] * 60"
assert action_attrs(od,"ModFlag","DuringOD")["Frames"]=="?Variable[ODFrames] * 60 + 120"
assert action_attrs(od,"ModAttributes","ODBuff")["CriticalChance"]=="-10000"
assert action_attrs(od,"ModAttributes","ODDebuff1")["MagicDamageRecharge"]=="-999999"
assert action_attrs(od,"ModAttributes","ODDebuff2")["MagicPainRecharge"]=="-999999"
finish=next(t for t in triggers if t.find("Events/ModExpires[@Name='OD']") is not None)
assert action_attrs(finish,"ModFlag","CancelCharge")["Frames"]=="600"
assert action_attrs(finish,"ModFlag","ODCharge")["Frames"]=="300"
assert action_attrs(finish,"ModFlag","ODEND")["Frames"]=="60"
assert action_attrs(finish,"ModFlag","ODENDMOVE")["Frames"]=="1"
(R/"src/original_chaos_events.rs").write_text(r'''//! Exact source identity and index observation for Chaos System.
 //! Do not activate incomplete Chaos effects or manufacture an NEO pose.
use std::{collections::BTreeMap,sync::OnceLock};
use serde::Deserialize;
use crate::{assets::{Clip,ClipDb},core::Actor,original_event_dispatch::{membership,Membership},
 original_chaos_clock::{self,Conditions,Event,Trigger}};
#[derive(Clone,Debug,Deserialize)]
struct SourceInterval{name:String,start:Option<i32>,end:Option<i32>}
#[derive(Clone,Debug,Deserialize)]
struct Row{ordinal:usize,name:String,stem:String,templates:Vec<String>,
 first:Option<i32>,last:Option<i32>,intervals:Vec<SourceInterval>}
fn rows()->&'static [Row]{
 static DB:OnceLock<Vec<Row>>=OnceLock::new();
 DB.get_or_init(||serde_json::from_str(include_str!("../assets/data/original_chaos_source_rows.json")).expect("original Chaos XML records"))
}
fn identity(row:&Row,name:&str,clip:&str)->bool{
 row.name==name&&(row.stem==clip||clip.strip_prefix("chaos_src_")==Some(row.stem.as_str()))
}
fn matches(row:&Row,wanted:&str)->bool{
 row.name==wanted||row.templates.iter().any(|t|t==wanted)
}
fn consensus<I:Iterator<Item=Option<bool>>>(mut xs:I)->Option<bool>{
 let first=xs.next()??;
 xs.all(|x|x==Some(first)).then_some(first)
}
fn hit_category(name:&str,wanted:&str)->Option<bool>{
 consensus(rows().iter().filter(|r|r.name==name).map(|r|Some(matches(r,wanted))))
}
fn current_category(name:&str,clip:&str,wanted:&str)->Option<bool>{
 consensus(rows().iter().filter(|r|identity(r,name,clip)).map(|r|Some(matches(r,wanted))))
}
fn interval_state(row:&Row,index:i32,wanted:&str)->Option<Membership>{
 let mut matching=row.intervals.iter().filter(|i|i.name==wanted);
 let Some(i)=matching.next()else{return Some(Membership::Neither)};
 if matching.next().is_some(){return None}
 let first=row.first?;let last=row.last?;
 Some(membership(index,i.start.unwrap_or(first),i.end.unwrap_or(last),first,last))
}
fn interval_active(name:&str,clip:&str,index:i32,wanted:&str)->Option<bool>{
 consensus(rows().iter().filter(|r|identity(r,name,clip)).map(|r|interval_state(r,index,wanted).map(|x|x==Membership::Active)))
}
fn interval_ended(name:&str,clip:&str,index:i32,wanted:&str)->Option<bool>{
 consensus(rows().iter().filter(|r|identity(r,name,clip)).map(|r|interval_state(r,index,wanted).map(|x|x==Membership::Ended)))
}
pub(crate) fn add_clips(db:&mut ClipDb){
 let clips:BTreeMap<String,Clip>=serde_json::from_str(include_str!("../assets/data/original_chaos_source_clips.json")).expect("source Chaos tracks");
 db.clips.extend(clips);
}
#[derive(Clone,Debug,Deserialize)]
struct RawTrack{offset:usize,length:usize,frames:usize,node_counts:Vec<usize>,sha256:String}
fn raw_tracks()->&'static BTreeMap<String,Vec<RawTrack>>{
 static DB:OnceLock<BTreeMap<String,Vec<RawTrack>>>=OnceLock::new();
 DB.get_or_init(||serde_json::from_str(include_str!("../assets/data/original_chaos_track_index.json")).expect("source Chaos raw tracks"))
}
pub(crate) fn raw_track(stem:&str)->Option<&'static [u8]>{
 let variants=raw_tracks().get(stem)?;
 let [r]=variants.as_slice()else{return None};
 include_bytes!("../assets/data/original_chaos_tracks.bin").get(r.offset..r.offset.checked_add(r.length)?)
}
/// Observation at the planned native pose boundary. An index held by a
/// slowed buffer does not repeat IntervalEnd. If entry was missed, no
/// AnimationStart is synthesized later. This does not claim that the
/// native transition graph has already been ported.
#[derive(Clone,Debug,Default)]
pub(crate) struct Trace{
 previous:Option<(&'static str,&'static str,u32,i32)>,
 pub(crate) starts:u64,pub(crate) od_ends:u64,pub(crate) neo_ends:u64,
 pub(crate) precrit_candidates:u64,pub(crate) postcrit_candidates:u64,
 pub(crate) last_candidate:Option<Trigger>,
}
impl Trace{
 fn observe(&mut self,name:&'static str,clip:&'static str,age:u32,index:i32){
  let old=self.previous.replace((name,clip,age,index));
  let new=old.is_none_or(|(n,c,a,_)|n!=name||c!=clip||age<a);
  if new&&age==1{
   self.starts=self.starts.saturating_add(1);
   if current_category(name,clip,"NEOReady")==Some(true){
    self.last_candidate=original_chaos_clock::evaluate(Event::AnimationStart{neo_ready:true},Conditions::default());
   }
  }
  if !new&&old.is_some_and(|(_,_,_,i)|i==index){return}
  if interval_ended(name,clip,index,"ODStart")==Some(true){self.od_ends=self.od_ends.saturating_add(1);}
  if interval_ended(name,clip,index,"NEOSlow")==Some(true){self.neo_ends=self.neo_ends.saturating_add(1);}
 }
}
fn equipped(a:&Actor)->bool{a.enchants.iter().any(|e|e.id=="PERK_CHAOS_SYSTEM")}
fn current(a:&Actor)->Option<(&'static str,&'static str,u32,i32)>{
 let name=crate::physics::source_move(a)?;
 let clip=a.clip();let age=a.anim.source_clock()?.age();
 let index=crate::physics::native_event_index(a)?;
 Some((name,clip,age,index))
}
fn actor_interval(a:&Actor,wanted:&str)->Option<bool>{
 let(n,c,_,i)=current(a)?;interval_active(n,c,i,wanted)
}
fn actor_category(a:&Actor,wanted:&str)->Option<bool>{
 let(n,c,_,_)=current(a)?;current_category(n,c,wanted)
}
pub(crate) fn observe_actors(actors:&mut [Actor;2]){
 for a in actors{
  if !equipped(a){continue}
  if let Some((n,c,age,i))=current(a){a.status.chaos_trace.observe(n,c,age,i);}
  else{a.status.chaos_trace.previous=None;}
 }
}
/// Use the actual attacking movement identity from the contact producer,
/// never the caster's current animation for an already spawned projectile.
pub(crate) fn observe_precrit(a:&Actor,b:&mut Actor,source:Option<&str>){
 if !equipped(b)||source.and_then(|n|hit_category(n,"UltraSkill"))!=Some(true){return}
 let c=Conditions{me_special_block:actor_interval(b,"SpecialBlock"),enemy_cant_slow:actor_interval(a,"CantSlow"),..Default::default()};
 if let Some(t)=original_chaos_clock::evaluate(Event::HitPreCrit{player_me:true,ultra_skill:true},c){
  b.status.chaos_trace.precrit_candidates=b.status.chaos_trace.precrit_candidates.saturating_add(1);
  b.status.chaos_trace.last_candidate=Some(t);
 }
}
pub(crate) fn observe_postcrit(a:&mut Actor,source:Option<&str>,blocked:bool){
 if !equipped(a)||blocked||source.and_then(|n|hit_category(n,"ChaosBreak"))!=Some(true){return}
 let c=Conditions{me_od_start:actor_category(a,"ODStart"),..Default::default()};
 if let Some(t)=original_chaos_clock::evaluate(Event::HitPostCrit{player_enemy:true,chaos_break:true,block:0},c){
  a.status.chaos_trace.postcrit_candidates=a.status.chaos_trace.postcrit_candidates.saturating_add(1);
  a.status.chaos_trace.last_candidate=Some(t);
 }
}
/// Exact ODCharge expiry branches. Input is the original perk-local
/// ODFrames variable and flags. No new fixed-step clock is introduced.
pub(crate) fn od_charge_expired(frames:i32,active:bool,rapid:bool)->Option<(i32,u32)>{
 if active||!(0..10).contains(&frames){return None}
 let next=if rapid{180}else if frames<5{360}else if frames<8{1120}else{1300};
 Some((frames+1,next))
}
#[derive(Clone,Copy,Debug,PartialEq,Eq)]
pub(crate) struct OdPlan{
 pub damage_up:i32,pub damage_up_frames:i32,pub critical_chance:i32,
 pub active_frames:i32,pub magic_debuff:i32,pub magic_debuff_frames:i32,
 pub throw_block_frames:i32,pub during_frames:i32,pub icon_frames:i32,
}
/// IntervalEnd(ODStart) action parameters, preserving original integer
/// expressions. Caller still needs the actual native modifier registry.
pub(crate) fn od_start(frames:i32,no_set:i32,active:bool)->Option<OdPlan>{
 if active||!(0..=10).contains(&frames)||!(0..=1).contains(&no_set){return None}
 let duration=frames*60;
 Some(OdPlan{damage_up:frames*100+no_set*1000,damage_up_frames:frames,
 critical_chance:-10000,active_frames:duration,magic_debuff:-999999,
 magic_debuff_frames:duration+120,throw_block_frames:duration+60,
 during_frames:duration+120,icon_frames:duration+1})
}
pub(crate) const OD_EXPIRES:[(&str,i32);5]=[("CancelTimesIcon",601),("CancelCharge",600),("ODEND",60),("ODENDMOVE",1),("ODCharge",300)];
#[cfg(test)]mod tests{
 use super::*;
 #[test]fn source_od_moves_have_distinct_authored_end_indices(){
  let mut ends:Vec<_>=rows().iter().filter(|r|matches(r,"ODStart"))
   .map(|r|(r.name.as_str(),r.intervals.iter().find(|i|i.name=="ODStart").unwrap().end.unwrap())).collect();
  ends.sort_unstable();
  assert_eq!(ends.len(),11);
  assert!(ends.contains(&("FistsODStart",42)));
  assert!(ends.contains(&("NormalODStart",6)));
  assert!(ends.contains(&("TonfaODStart",60)));
  assert_eq!(interval_ended("NormalODStart","energy_release",7,"ODStart"),Some(true));
  assert_eq!(interval_active("NormalODStart","energy_release",6,"ODStart"),Some(true));
  assert_eq!(interval_ended("NormalODStart","energy_release",8,"ODStart"),Some(false));
 }
 #[test]fn hold_does_not_repeat_interval_end_or_start(){
  let mut t=Trace::default();
  t.observe("NormalODStart","energy_release",1,4);
  t.observe("NormalODStart","energy_release",2,4);
  t.observe("NormalODStart","energy_release",3,6);
  t.observe("NormalODStart","energy_release",4,7);
  t.observe("NormalODStart","energy_release",5,7);
  assert_eq!((t.starts,t.od_ends),(1,1));
  t.observe("NormalODStart","energy_release",1,4);
  assert_eq!(t.starts,2);
 }
 #[test]fn duplicate_source_variants_do_not_invent_template_membership(){
  assert_eq!(hit_category("ShadowBlastLowEnd","ChaosBreak"),Some(true));
  assert_eq!(hit_category("ShadowBlastLowEnd","MagicMissile"),None);
  assert_eq!(hit_category("unknown-chaos-move","ChaosBreak"),None);
 }
 #[test]fn exact_od_charge_schedule_and_limit(){
  for f in 0..10{
   assert_eq!(od_charge_expired(f,false,false),Some((f+1,if f<5{360}else if f<8{1120}else{1300})));
   assert_eq!(od_charge_expired(f,false,true),Some((f+1,180)));
   assert_eq!(od_charge_expired(f,true,false),None);
  }
  assert_eq!(od_charge_expired(10,false,false),None);
 }
 #[test]fn od_start_expressions_and_expiry_are_source_values(){
  let p=od_start(5,1,false).unwrap();
  assert_eq!((p.damage_up,p.damage_up_frames,p.active_frames),(1500,5,300));
  assert_eq!((p.critical_chance,p.magic_debuff,p.magic_debuff_frames),(-10000,-999999,420));
  assert_eq!((p.throw_block_frames,p.during_frames,p.icon_frames),(360,420,301));
  assert_eq!(OD_EXPIRES[4],("ODCharge",300));
  assert!(od_start(5,1,true).is_none());
 }
 #[test]fn imported_raw_offsets_and_standard_rig_clips(){
  let bytes=include_bytes!("../assets/data/original_chaos_tracks.bin");
  let mut offset=0;
  let mut clips=0;
  for (name,variants) in raw_tracks(){
   for r in variants{
    assert_eq!(r.offset,offset);
    assert_eq!(r.sha256.len(),64);
    assert!(r.frames>0&&!r.node_counts.is_empty());
    assert_eq!(u32::from_le_bytes(bytes[r.offset..r.offset+4].try_into().unwrap()) as usize,r.frames);
    offset+=r.length;
   }
   if variants.len()==1{assert!(raw_track(name).is_some());}
   if variants.len()==1&&variants[0].node_counts==[67]{clips+=1;}
  }
  assert_eq!(offset,bytes.len());
  let mut db=ClipDb{pages:0,clips:BTreeMap::new()};
  add_clips(&mut db);assert_eq!(db.clips.len(),clips);
 }
}
''',encoding="utf-8")
edit("src/lib.rs",lambda s:rep(s,"mod original_chaos_clock;","mod original_chaos_clock;\n#[allow(dead_code)] mod original_chaos_events;"))
edit("src/assets.rs",lambda s:rep(s,"crate::magic_casts::add_clips(&mut db);","crate::magic_casts::add_clips(&mut db);\n    crate::original_chaos_events::add_clips(&mut db);"))
edit("src/enchant.rs",lambda s:rep(s,"pub(crate) native_clock:crate::original_animation_clock_live::Effects,","pub(crate) native_clock:crate::original_animation_clock_live::Effects,pub(crate) chaos_trace:crate::original_chaos_events::Trace,"))
edit("src/core.rs",lambda s:rep(s,"crate::original_freeze_slow::dispatch(&mut f.actors);","crate::original_freeze_slow::dispatch(&mut f.actors);\n crate::original_chaos_events::observe_actors(&mut f.actors);"))
# Capture the actual source move at melee contact detection, not after
# reaction processing. Existing projectile path already carries identity.
def combat(s):
 s=rep(s,"pub struct Hit{","pub struct Hit{pub(crate) source_animation:Option<&'static str>,")
 s=rep(s,"hits.push(Hit{","hits.push(Hit{source_animation:physics::source_move(a),")
 # The one existing test literal is modified by the earlier impulse overlay.
 s=rep(s,"Hit{native_body_edge:None,damage:8.,","Hit{source_animation:None,native_body_edge:None,damage:8.,")
 return rep(s,"crate::damage::resolve_contact(attacker,victim,hit.damage,source,hit.blocked,hit.head,hit.legs,hit.rule,true,seed);",
  "crate::damage::resolve_contact_animation(attacker,victim,hit.damage,source,hit.blocked,hit.head,hit.legs,hit.rule,true,hit.source_animation,seed);")
edit("src/combat.rs",combat)
def damage(s):
 s=rep(s,"let slow_precrit_handled=crate::original_slow_hit::precrit(a,b,source,source_animation,seed);",
  "crate::original_chaos_events::observe_precrit(a,b,source_animation);\n let slow_precrit_handled=crate::original_slow_hit::precrit(a,b,source,source_animation,seed);")
 return rep(s,"let blocked=pre_blocked&&!plan.post_unblock;",
  "let blocked=pre_blocked&&!plan.post_unblock;\n crate::original_chaos_events::observe_postcrit(a,source_animation,blocked);")
edit("src/damage.rs",damage)
report={"native_sha256":SHA,"source_moves_sha256":sha(moves),"source_perks_sha256":sha(perks),
 "selected_move_records":selected,"all_main_move_rows":len(rows),
 "source_track_index":raw_index,"unresolved_tracks":sorted(wanted-set(found)),
 "ambiguous_track_names":sorted(n for n,v in found.items() if len(v)>1),
 "standard_rig_library_clips":sorted(clips),"extraction_errors":errors,
 "other_loose_xml_candidates":other,
 "missing_active_move_producers":{t:sum(1 for r in rows if r["name"]==t or t in r["templates"] or any(i["name"]==t for i in r["intervals"])) for t in ("NEOReady","NEOSlow","SpecialBlock","CantSlow","UltraSkill")},
 "od_charge_frames":charge,"od_start_xml":ET.tostring(od,encoding="unicode"),"od_expires_xml":ET.tostring(finish,encoding="unicode"),
 "live_scope":"Source clips loaded, actual fixed-step index and melee/projectile contact provenance observed; clock handler candidates evaluated only for an existing equipped Chaos perk",
 "limitations":["No new Chaos perk assignment or activation; incomplete sibling damage, variables, flags, input predicates, child models and transition controllers are not substituted",
 "The four/75-node tracks remain exact raw data; standard rig uses only 67-node records",
 "AnimationStart observation at first verified sample is not yet a full native transition entry producer",
 "ODPlan computes exact XML parameters but does not execute incomplete sibling actions; no device parity claim"]}
(R/"analysis/native_chaos_events_report.json").write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding="utf-8")
print("Chaos source import:",len(selected),"move variants;",len(raw_index),"raw track names;",len(clips),"standard-rig clips; six Rust tests")
