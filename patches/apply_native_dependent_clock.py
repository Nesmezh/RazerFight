#!/usr/bin/env python3
"""Connect source-identified CreatePlayer assistants to the original root clock.
Only the authored-coordinate timing adapter is enabled; retain existing child
transition/deletion and collision logic until native special pose parity."""
import os,json,hashlib,struct,zipfile,xml.etree.ElementTree as ET
from pathlib import Path
R=Path(os.environ.get("PROJECT_DIR",".")).resolve()
SHA="989303f321fc6abfc8dc4e7a15fb348b5038adc2a042b93aa7f7d36de98ed4d9"
p=Path(os.environ["RF_ORIGINAL_APK"])
if p.is_dir():
 apks=list(p.glob("*.apk"));assert len(apks)==1;p=apks[0]
with zipfile.ZipFile(p) as z:
 elf=z.read("lib/arm64-v8a/libil2cpp.so")
 raw=z.read("assets/sfml_data/mod/gamedata/animations/moves.xml")
assert hashlib.sha256(elf).hexdigest()==SHA
ph=struct.unpack_from("<Q",elf,32)[0];es,ct=struct.unpack_from("<HH",elf,54)
def read(a,n):
 for i in range(ct):
  k,fl,o,v,_,fs,_,_=struct.unpack_from("<IIQQQQQQ",elf,ph+i*es)
  if k==1 and fl&1 and v<=a and a+n<=v+fs:return elf[o+a-v:o+a-v+n]
 raise ValueError(hex(a))
regions=[
 (0x33a5c0c,0x1b8,"401398a76a61b8960fd7787e2e9c4492722b21e0f5369cb35df8d150f27ee73b"),
 (0x33a111c,0x1ec,"a41936d5986336284404f1f60c425379b12c9f27ed5a98007be6a419b397dad4"),
 (0x33a1a6c,0xc4,"207aebe378b65e8f74b7bcc85828a7bf9633af135a644b6fce328b1f273c0e20"),
 (0x33a6594,0x1f4,"11880ebf7675cffd9f4047a245cef2e1a26452564426eb2dbbe00b5ce61f222f"),
 (0x339a634,0x1c,"402f7bf41a2d33ec4b4fc0784ccde894ad7253c935aea001c7646038f9ef253e"),
 (0x33a6020,0x180,"1e6b413ea04a72327c1a4935267ef6406b3fdb4e6d67fd823665347659682df0"),
]
for a,n,h in regions:assert hashlib.sha256(read(a,n)).hexdigest()==h,hex(a)
# Direct call from CreatePlayer handler to child factory, then registration.
def call(a,target):
 w=struct.unpack("<I",read(a,4))[0];assert w>>26==0x25
 imm=w&0x3ffffff
 if imm&0x2000000:imm-=0x4000000
 assert a+4*imm==target
call(0x33a5cbc,0x33a111c)
call(0x33a12e8,0x33a1a6c)
assert struct.unpack("<I",read(0x33a65dc,4))[0]==0xf9013a74 # parent field +0x270
assert struct.unpack("<I",read(0x33a1a9c,4))[0]==0xf9411a80 # registered children +0x230
del elf
root=ET.fromstring(raw)
moves=root.find("Moves");assert moves is not None
casts=json.loads((R/"assets/data/boss191_casts.json").read_text())
families=[
 ("AssistantLongKatana","WEAPON_NODACHI",3,True),
 ("AssistantBigNaginata","WEAPON_BG_NAGINATA",1,False),
 ("AssistantBigMagariYari","WEAPON_BG_YARI",3,False),
 ("AssistantUniqGlaive","WEAPON_BG_GLAIVE",3,True),
 ("AssistantTitanRifle","WEAPON_RIFLE",3,True),
]
def unique(name):
 rows=[m for m in moves if m.get("Name")==name]
 assert len(rows)==1,(name,len(rows))
 return rows[0]
records={}; registrations=[]
for family,weapon,frame,has_end in families:
 parent=family+"Player";m=unique(parent)
 a=m.find("Actions/CreatePlayer");assert a is not None
 assert a.get("Name")=="Assistant" and a.get("CacheName")==parent and int(a.get("Frame"))==frame
 assert a.find("Item[@Type='Weapon']").get("Name")==weapon
 registrations.append({"parent":parent,"action":dict(a.attrib),"weapon":weapon})
 for suffix in (("Start","End") if has_end else ("Start",)):
  name=family+suffix;e=unique(name);c=casts["casts"][name]
  first=int(e.get("FirstFrame"));mid=int(e.get("MidFrames"))
  assert c["move"]==name and c["first_frame"]==first and mid>=0
  assert c["clip"]=="boss191_"+Path(e.get("FileName")).stem.lower()
  clip=casts["clips"][c["clip"]]
  assert clip["fps"]==30 and len(clip["frames"])>=first
  records[name]={"clip":c["clip"],"first":first,"mid":mid,"len":len(clip["frames"]),
   "no_interpolation":e.get("NoInterpolationFrames"),"source":e.get("FileName")}
assert len(records)==8
(R/"assets/data/original_dependent_animation_clock.json").write_text(json.dumps(records,separators=(",",":")),encoding="utf-8")
def rep(s,a,b):
 n=s.count(a)
 if n!=1:raise RuntimeError(f"Expected one anchor, found {n}: {a[:140]!r}")
 return s.replace(a,b,1)
def edit(path,fn):
 p=R/path;s=p.read_text(encoding="utf-8");v=fn(s);assert v!=s,path;p.write_text(v,encoding="utf-8")
def effects(s):
 s=rep(s,"pub(crate) struct Effects{selector:NativeClockSelector,source:Option<SlowSource>}",
 "pub(crate) struct Effects{selector:NativeClockSelector,source:Option<SlowSource>,dependent:Option<ClockValue>}")
 s=rep(s,"let value=evaluated_multiplier(value)?;",
 "if self.dependent.is_some(){return None}\n  let value=evaluated_multiplier(value)?;")
 s=rep(s,"pub(crate) fn start_time_shift(&mut self){\n  self.source=",
 "pub(crate) fn start_time_shift(&mut self){\n  if self.dependent.is_some(){return}\n  self.source=")
 s=rep(s,"pub(crate) fn start_itu(&mut self){\n  self.source=",
 "pub(crate) fn start_itu(&mut self){\n  if self.dependent.is_some(){return}\n  self.source=")
 s=rep(s,"pub(crate) fn value(self)->ClockValue{ClockValue::from_selector(self.selector)}",
 r'''pub(crate) fn value(self)->ClockValue{self.dependent.unwrap_or_else(||ClockValue::from_selector(self.selector))}
 /// Actual CreatePlayer parent is supplied by the registered Child entry.
 /// The native getter follows the parent chain to its terminal owner.
 pub(crate) fn inherit_owner(&mut self,owner:Effects){
  self.source=None;
  self.dependent=Some(owner.value());
 }''')
 s=rep(s,"pub(crate) fn multiplier(self)->u32{self.selector.multiplier()}",
 "pub(crate) fn multiplier(self)->u32{self.value().multiplier}")
 s=rep(s,"self.selector.request(ClockMode::FromRules,value,false);",
 "if self.dependent.is_none(){self.selector.request(ClockMode::FromRules,value,false);}")
 return s
edit("src/original_animation_clock_live.rs",effects)
def boss(s):
 s=rep(s,"enchant::init_round(&mut a);f.boss191.children[i]=Some(Child",
 "enchant::init_round(&mut a);a.status.native_clock.inherit_owner(parent.status.native_clock);f.boss191.children[i]=Some(Child")
 s=rep(s,"let a=&mut child.actor;let (_,_,end,_,_,start_end,end_end)=child.variant.moves();",
 "let a=&mut child.actor;a.status.native_clock.inherit_owner(f.actors[i].status.native_clock);let (_,_,end,_,_,start_end,end_end)=child.variant.moves();")
 s=rep(s,"else{a.anim.tick+=1;}}\n if source(a)==Some(\"AssistantTitanRifleEnd\")",
 "else if !advance_dependent_clock(a,lib,limit){a.anim.tick+=1;}}\n if source(a)==Some(\"AssistantTitanRifleEnd\")")
 s=rep(s,"pub fn step_children(f:&mut Fight,lib:&Library,first:bool,old:[&combat::Snapshot;2],new:[&combat::Snapshot;2]){",
 r'''#[derive(Clone,Debug,Deserialize)]
 struct DependentSpec{clip:String,first:usize,mid:u32,len:usize}
 fn dependent_spec(name:&str)->Option<&'static DependentSpec>{
  static DB:OnceLock<BTreeMap<String,DependentSpec>>=OnceLock::new();
  DB.get_or_init(||serde_json::from_str(include_str!("../assets/data/original_dependent_animation_clock.json")).expect("verified CreatePlayer timing")).get(name)
 }
 /// Use the original generated-buffer interval, latched at refill. Preserve
 /// existing child stage limits and imported geometry/event coordinates;
 /// this is not the native special transition/pose controller.
 fn advance_dependent_clock(a:&mut Actor,lib:&Library,limit:usize)->bool{
  let Some(name)=source(a)else{return false};
  let Some(s)=dependent_spec(name)else{return false};
  let Some(clip)=lib.db.clips.get(a.clip())else{return false};
  if s.clip!=a.clip()||s.len!=clip.frames.len()||clip.fps!=30.||limit>s.len{return false}
  let Some(first)=s.first.checked_sub(1)else{return false};
  if first>=limit{return false}
  let Some(base)=crate::original_animation_playback::interval_ticks(s.mid,1)else{return false};
  let multiplier=a.status.native_clock.multiplier();
  if base.checked_mul(multiplier).is_none_or(|n|n==0||n>65536){return false}
  let w=crate::combat_timing::Window{first,end:limit,mid:f64::from(base)};
  if !a.anim.clock.is_some_and(|c|c.matches(w,a.anim.tick)){
   if a.anim.tick!=(first*2) as u32{return false}
   a.anim.begin_source(w);
  }
  let c=a.anim.clock.as_mut().expect("dependent source clock");
  if !c.done(){c.advance_native(multiplier);a.anim.tick=c.tick();}
  true
 }
 pub fn step_children(f:&mut Fight,lib:&Library,first:bool,old:[&combat::Snapshot;2],new:[&combat::Snapshot;2]){''')
 return s+r'''
#[cfg(test)]mod native_child_clock_tests{
 use super::*;
 #[test]fn real_registered_assistant_inherits_owner_without_own_override(){
  let mut f=Fight::default();
  f.actors[0].status.native_clock.start_time_shift();
  start_summon_kind(&mut f,0,true);
  for _ in 0..8{spawn_pending(&mut f);}
  let child=f.boss191.children[0].as_mut().expect("registered CreatePlayer child");
  assert_eq!(child.actor.status.native_clock.multiplier(),5);
  child.actor.status.native_clock.request_evaluated(500.,false,false);
  assert_eq!(child.actor.status.native_clock.multiplier(),5);
  let mut db:crate::assets::ClipDb=serde_json::from_str(include_str!("../assets/fight/clips.json")).unwrap();
  crate::equipment::add_clips(&mut db);crate::ragdoll::add_clips(&mut db);crate::magic_casts::add_clips(&mut db);
  let lib=Library{db,pages:vec![],bg:Handle::default(),front:Handle::default()};
  let a=&mut child.actor;
  assert!(advance_dependent_clock(a,&lib,19));
  let c=a.anim.source_clock().unwrap().native_cursor().unwrap();assert_eq!((c.step,c.interval),(1,15));
  f.actors[0].status.native_clock.expire_time_shift();
  a.status.native_clock.inherit_owner(f.actors[0].status.native_clock);
  for _ in 0..14{assert!(advance_dependent_clock(a,&lib,19));}
  assert_eq!(a.anim.source_clock().unwrap().native_cursor().unwrap().interval,15);
  assert!(advance_dependent_clock(a,&lib,19));
  let c=a.anim.source_clock().unwrap().native_cursor().unwrap();assert_eq!((c.step,c.interval),(1,3));
 }
}
'''
edit("src/boss191.rs",boss)
report={"native_sha256":SHA,"source_xml_sha256":hashlib.sha256(raw).hexdigest(),
 "regions":[{"address":hex(a),"length":n,"sha256":h} for a,n,h in regions],
 "registered_source_creations":registrations,"child_clock_records":records,
 "live_scope":"Five existing CreatePlayer helpers, eight exact named child animations. Parent clock published at spawn and before fixed child update; dependent writes ignored; source buffer intervals used in imported coordinate clock.",
 "limitations":["Existing child spawn, stage end and deletion policy retained; special native pose transitions and exact reported indices not proven","No independent missiles or unverified VFX ownership inferred","Only existing registered assistants bound; other native child factory callers and actual Android timing parity pending"]}
(R/"analysis/native_dependent_clock_report.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
print("Native dependent clock: five verified CreatePlayer registrations and eight matched child animation records")
