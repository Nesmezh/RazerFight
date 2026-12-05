#!/usr/bin/env python3
"""Source-identified recoil, block reaction, scripted fall, get-up and paired-throw clocks.

Preserve the current physical fall/recovery solver and its admission gate.
The native animation cursor is an animation clock, NOT a timestep for
the physical solver. No new reaction selection or physics thresholds.
"""
import os,json,hashlib,struct,zipfile,collections,xml.etree.ElementTree as ET
from pathlib import Path
R=Path(os.environ.get("PROJECT_DIR",".")).resolve()
D=R/"assets/data"
SHA="989303f321fc6abfc8dc4e7a15fb348b5038adc2a042b93aa7f7d36de98ed4d9"
def sha(b):return hashlib.sha256(b).hexdigest()
apk=Path(os.environ["RF_ORIGINAL_APK"])
if apk.is_dir():
 apks=list(apk.glob("*.apk"));assert len(apks)==1;apk=apks[0]
with zipfile.ZipFile(apk) as z:
 elf=z.read("lib/arm64-v8a/libil2cpp.so")
 assert sha(elf)==SHA
 moves=z.read("assets/sfml_data/mod/gamedata/animations/moves.xml")
assert sha(moves)=="9fdcce0387db79376ca8506663f1f6de76cd07568e142ff3a9c2596b8c645d14"
ph=struct.unpack_from("<Q",elf,32)[0];es,ct=struct.unpack_from("<HH",elf,54)
def read(a,n):
 for i in range(ct):
  k,fl,o,v,_,fs,_,_=struct.unpack_from("<IIQQQQQQ",elf,ph+i*es)
  if k==1 and v<=a and a+n<=v+fs:return elf[o+a-v:o+a-v+n]
 raise ValueError(hex(a))
regions=[
 (0x347cf30,0x210,"94c402af71ea2649098d80c304cd4fa134ae7695010ffaac38c188c34c8495a8"),
 (0x348199c,0x244,"cd2b108831605419cec27596c155e27a58fb352258437282eb285f2a4a9b635d"),
 (0x347d164,0x98,"f83e6b6776c2c42abc94e85f585f0ba374da2a4c7d5674788fa358c46c201041"),
 (0x347eabc,0x48,"c0fc638c9ced7cf74574a5986e5f2d25d0d299a3e1edb95a5263d2f61bc02a3f"),
 (0x34806ec,0x238,"118eca9869d722da77f2c12989af655f1243a442f246e6232023a30fc19e4615"),
 (0x349b5d0,0x100,"5f5e64ec1dc844518688f70ef492b240e4e2339b750d2493c75746e685403176"),
]
for a,n,h in regions:assert sha(read(a,n))==h,hex(a)
# Native ordinary terminal branch: compare counter+2 with working-list
# length after the last buffer sample; not an extra authored frame.
for a,w in [(0x3481a74,0x11000908),(0x3481a78,0x6b14011f),
 (0x3481bb4,0x3900c27f),(0x3481bcc,0x79006268),
 (0x347d050,0x110006e9),(0x347d054,0x1b097f01)]:
 assert struct.unpack("<I",read(a,4))[0]==w,hex(a)
del elf
root=ET.fromstring(moves).find("Moves")
raw=json.loads((R/"analysis/native_transition_raw_frames.json").read_text())
specs=json.loads((D/"original_regular_transition.json").read_text())
reaction=json.loads((R/"assets/equipment/reactions.json").read_text())["mapping"]
targets=collections.defaultdict(set)
for kind,entries in reaction.items():
 for e in entries.values():
  name=e.get("move",e.get("name"))
  assert name and e.get("clip")
  targets[(name,e["clip"])].add(kind)
# Source-verified Itu victim clip must have a timing entry even when
# the generic hit map has not yet been wired to its special alignment.
targets[("LaidoKatanaSpinningSlashHit","laido_katana_spinnish_slash_hit_sf3")].add("hit")
targets[("Standup","standup")].add("recovery")
targets[("StandupBack","standup_back")].add("recovery")
# Paired throws are two source-selected ordinary animation clocks. Role 1 is
# the attacker; role 2 is the victim started by the source PlayAnimation event.
paired_throw_roles={
 ("ThrowForward","throw_forward_a"):(1,2),
 ("ThrowForward","armed_throw_forward_a"):(1,2),
 ("ThrowThroughTheBack","throw_through_the_back_a"):(1,3),
 ("ThrowThroughTheBack","armed_throw_through_the_back_a"):(1,3),
 ("ThrowForwardV","throw_forward_v"):(2,3),
 ("ThrowForwardV","armed_throw_forward_v"):(2,3),
 ("ThrowThroughTheBackV","throw_through_the_back_v"):(2,7),
 ("ThrowThroughTheBackV","armed_throw_through_the_back_v"):(2,7),
}
for key in paired_throw_roles:targets[key].add("paired_throw")
by_key=collections.defaultdict(list);physical=[]
for ordinal,m in enumerate(root):
 name=m.get("Name","");clip=Path(m.get("FileName","")).stem.lower()
 if m.get("Physics")=="1" and name.startswith("Physical"):
  physical.append({"ordinal":ordinal,"name":name,"xml":ET.tostring(m,encoding="unicode")})
 if (name,clip) in targets:by_key[(name,clip)].append((ordinal,m))
for key,(_,expected_first) in paired_throw_roles.items():
 if key[1].startswith("armed_"):continue
 if len(by_key[key])!=1:
  raise SystemExit("Paired throw Move XML identity mismatch: "+json.dumps({"key":key,"move_rows":len(by_key[key]),"available":[(m.get("Name"),Path(m.get("FileName","")).stem.lower()) for m in root if "throw" in Path(m.get("FileName","")).stem.lower()]},ensure_ascii=False))
 # JSON transition specs use "Move|clip" string keys, not tuple keys.
 spec_key="|".join(key)
 if spec_key not in specs:
  raise SystemExit("Paired throw has no validated native interval spec: "+json.dumps({"key":spec_key,"spec_count":len(specs)},ensure_ascii=False))
 if key[1] not in raw:
  raise SystemExit("Paired throw has no original raw pose buffer after recovery: "+json.dumps({"key":key,"raw_count":len(raw),"matching":[x for x in raw if key[1].split("_")[0] in x]},ensure_ascii=False))
 if specs[spec_key]["first"]!=expected_first:
  raise SystemExit("Paired throw FirstFrame differs from original role: "+json.dumps({"key":spec_key,"actual":specs[spec_key]["first"],"expected":expected_first},ensure_ascii=False))
rows={};unresolved=[]
for (name,clip),kinds in sorted(targets.items()):
 key=name+"|"+clip
 candidates=by_key[(name,clip)]
 if len(candidates)!=1 or key not in specs or clip not in raw:
  unresolved.append({"key":key,"reason":"ambiguous/missing exact XML or raw track","xml_variants":len(candidates)});continue
 ordinal,m=candidates[0];s=specs[key]
 count=len(raw[clip]["frames"])
 if (any(f[1]!=67 for f in raw[clip]["frames"]) or s["looped"] or m.get("Physics")=="1" or s["first"]<1 or s["midframes"]<0):
  unresolved.append({"key":key,"reason":"nonstandard/special or invalid source"});continue
 first=s["first"];end=s["end"] or count-1
 if not first<end<count:
  unresolved.append({"key":key,"reason":"unsupported source range"});continue
 templates=m.get("Template","").split("|")
 pair_role,expected_first=paired_throw_roles.get((name,clip),(0,0))
 if "paired_throw" in kinds:
  assert pair_role in (1,2) and s["first"]==expected_first,(key,s["first"],expected_first)
  assert m.get("Physics")!="1" and not s["looped"],key
 if "recovery" in kinds:
  assert "GetUp" in templates and "AfterPhysics" in templates
 elif "paired_throw" in kinds:
  pass
 elif not any(t in templates for t in ("Hit","Block","Fall","Recoil")):
  unresolved.append({"key":key,"reason":"not an ordinary reaction template"});continue
 # Timing only: retain special alignment/conditions for the upcoming
 # pose transition stage rather than treating them as solved geometry.
 rows[key]={"first":first,"end":end,"midframes":s["midframes"],"count":count,
  "recovery":"recovery" in kinds,"fall":"fall" in kinds,
  "hit":bool(kinds.intersection({"hit","guard"})),"pair_role":pair_role,
  "no_interpolation":s["no_interpolation"],
  "ordinal":ordinal,"templates":templates,"source_sha256":raw[clip]["sha256"],
  "xml":ET.tostring(m,encoding="unicode")}
for (name,clip),(role,expected_first) in paired_throw_roles.items():
 if not clip.startswith("armed_"):
  row=rows.get(name+"|"+clip)
  assert row is not None and row["pair_role"]==role and row["first"]==expected_first, (name,clip,row)
for key,first in [("MiddleHit|middle_hit",3),("HighHitFall|high_hit_fall",3),("Standup|standup",7),("StandupBack|standup_back",6)]:
 assert rows[key]["first"]==first and rows[key]["midframes"]==2,key
for name in ("Standup","StandupBack"):
 r=next(m for m in root if m.get("Name")==name)
 assert any(x.get("Min")=="180" for x in r.findall("Conditions//PhysicsFrameNumber"))
 assert any(x.get("Min")=="-3" and x.get("Max")=="3" and x.get("Axis")=="X" for x in r.findall("Conditions//Distance"))
 assert any(x.get("Name")=="PhysicalAfterThrow" for x in r.findall("Conditions//CurrentAnimation"))
 assert any(x.get("Name")=="PhysicalLying" for x in r.findall("Conditions//CurrentAnimation"))
assert {"PhysicalFall","PhysicalGroundHit","PhysicalLying"}.issubset({r["name"] for r in physical})
(D/"original_reaction_clock.json").write_text(json.dumps(rows,ensure_ascii=False,separators=(",",":")),encoding="utf-8")
def rep(s,a,b):
 n=s.count(a)
 if n!=1:raise RuntimeError(f"Expected one anchor, found {n}: {a[:160]!r}")
 return s.replace(a,b,1)
def edit(path,fn):
 p=R/path;s=p.read_text(encoding="utf-8");v=fn(s);assert v!=s,path;p.write_text(v,encoding="utf-8")
def assets(s):
 loader="pub fn load(mut commands:Commands,server:Res<AssetServer>) {"
 pages="    let pages=Vec::new();"
 s=rep(s,loader+"\n    let mut db:ClipDb=", "pub(crate) fn load_clip_db()->ClipDb {\n    let mut db:ClipDb=")
 return rep(s,pages,"    db\n}\n"+loader+"\n    let db=load_clip_db();\n"+pages)
edit("src/assets.rs",assets)
(R/"src/original_reaction_clock.rs").write_text(r'''//! Clock-only bridge for source-selected ordinary reactions.
//! PhysicalFall/Lying and the existing ragdoll-to-pose entry remain
//! independent. No frame rate changes or new movement selection.
use std::{collections::BTreeMap,sync::OnceLock};
use serde::Deserialize;
use crate::{animation::Move,assets::Library,core::Actor,combat_timing::Window};
#[derive(Clone,Copy,Debug,Deserialize)]
struct Source{
 first:usize,end:usize,midframes:u32,count:usize,
 recovery:bool,fall:bool,hit:bool,pair_role:u8,
}
fn source(name:&str,clip:&str)->Option<Source>{
 static DB:OnceLock<BTreeMap<String,Source>>=OnceLock::new();
 DB.get_or_init(||serde_json::from_str(include_str!("../assets/data/original_reaction_clock.json")).expect("original reaction clocks"))
 .get(&format!("{name}|{clip}")).copied()
}
fn role_matches(action:Move,role:u8)->bool{
 match role{1=>action==Move::Throw,2=>action==Move::Thrown,_=>false}
}
fn selected(a:&Actor,lib:&Library)->Option<Source>{
 if a.motion.ragdoll.is_some()||crate::physics::recovering(a){return None}
 let(action,clip,name)=a.reaction?;
 if action!=a.anim.action||clip!=a.clip(){return None}
 let s=source(name,clip)?;
 let paired=role_matches(action,s.pair_role);
 if !(paired||action==Move::Hit&&(s.hit||s.recovery)||action==Move::Fall&&s.fall){return None}
 let c=lib.db.clips.get(clip)?;
 if c.fps!=30.||c.frames.len()!=s.count||crate::original_absolute_pose::frame_count(clip)!=Some(s.count){return None}
 Some(s)
}
pub(crate) fn window(a:&Actor,lib:&Library)->Option<Window>{
 let s=selected(a,lib)?;
 let first=s.first.checked_sub(1)?;
 let end=s.end.checked_add(1)?;
 let base=crate::original_animation_playback::interval_ticks(s.midframes,1)?;
 let w=Window{first,end,mid:f64::from(base)};
 if let Some(c)=a.anim.source_clock(){
  return c.matches(w,a.anim.tick).then_some(w)
 }
 // Explicit reactions normally enter at zero. The existing physical
 // recovery bridge sets exactly (FirstFrame-1)*2 and holds it until its
 // pose blend is over. Never rewind manually entered intermediate poses.
 if s.pair_role!=0&&a.anim.tick==(first*2) as u32||
    s.pair_role==0&&(a.anim.tick==0&&!s.recovery||s.recovery&&a.anim.tick==(first*2) as u32){Some(w)}else{None}
}
pub(crate) fn finished(a:&Actor,lib:&Library)->bool{
 let Some(s)=selected(a,lib)else{return false};
 if window(a,lib).is_none(){return false}
 // Two entry seeds + inclusive authored range => count of generated
 // triples is exactly end-first+1. The compatibility Window has one
 // additional coordinate interval, so use the native terminal test.
 a.anim.source_clock().and_then(|c|c.native_cursor()).is_some_and(|c|c.finished(s.end-s.first+1))
}
pub(crate) fn can_use(a:&Actor,lib:&Library)->bool{
 // Do not change the legacy countdown for still-unported slow sources.
 window(a,lib).is_some()&&(a.status.slow==0||a.status.native_clock.requires_cursor())
}
#[cfg(test)]mod tests{
 use super::*;
 #[test]fn exact_source_ranges_and_ordinary_cadence(){
  for (name,clip,first,count,blocks) in [
   ("MiddleHit","middle_hit",3,20,17),
   ("HighHitFall","high_hit_fall",3,51,48),
   ("Standup","standup",7,37,30),
   ("StandupBack","standup_back",6,28,22)]{
   let s=source(name,clip).unwrap();
   assert_eq!((s.first,s.count,s.end-s.first+1,s.midframes),(first,count,blocks,2));
  }
  assert!(source("MiddleHit","high_hit").is_none());
  assert!(source("PhysicalFall","middle_hit").is_none());
 }
}
#[cfg(test)]mod paired_throw_clock_tests{
 use super::*;
 #[test]fn both_sides_use_exact_original_first_frames(){
  for (name,clip,role,first) in [
   ("ThrowForward","throw_forward_a",1,2),
   ("ThrowThroughTheBack","throw_through_the_back_a",1,3),
   ("ThrowForwardV","throw_forward_v",2,3),
   ("ThrowThroughTheBackV","throw_through_the_back_v",2,7)]{
   let s=source(name,clip).expect("required original paired throw");
   assert_eq!((s.pair_role,s.first),(role,first),"{name}|{clip}");
  }
  for (name,clip,role,first) in [
   ("ThrowForward","armed_throw_forward_a",1,2),
   ("ThrowThroughTheBack","armed_throw_through_the_back_a",1,3),
   ("ThrowForwardV","armed_throw_forward_v",2,3),
   ("ThrowThroughTheBackV","armed_throw_through_the_back_v",2,7)]{
   if let Some(s)=source(name,clip){assert_eq!((s.pair_role,s.first),(role,first),"{name}|{clip}");}
  }
 }
 #[test]fn paired_role_is_limited_to_its_original_actor_action(){
  assert!(role_matches(Move::Throw,1));
  assert!(!role_matches(Move::Thrown,1));
  assert!(role_matches(Move::Thrown,2));
  assert!(!role_matches(Move::Throw,2));
  assert!(!role_matches(Move::Throw,0));
 }
}
''',encoding="utf-8")
edit("src/lib.rs",lambda s:rep(s,"mod original_no_interpolation;","mod original_no_interpolation;\nmod original_reaction_clock;"))
edit("src/combat_timing.rs",lambda s:rep(s,"pub(crate) fn window(a:&Actor,lib:&Library)->Option<Window>{",
 "pub(crate) fn window(a:&Actor,lib:&Library)->Option<Window>{\n if let Some(w)=crate::original_reaction_clock::window(a,lib){return Some(w)}"))
def timing(s):
 return rep(s,"pub(crate) fn advance_native(&mut self,multiplier:u32)->bool{",
  "pub(crate) fn hold_native(&mut self){self.from=self.to;}\n pub(crate) fn advance_native(&mut self,multiplier:u32)->bool{")
edit("src/combat_timing.rs",timing)
def physics(s):
 s=rep(s,"(a.status.native_clock.requires_cursor()&&can_start_native_clock(a,lib));",
  "(a.status.native_clock.requires_cursor()&&can_start_native_clock(a,lib))||crate::original_reaction_clock::can_use(a,lib);")
 s=rep(s,'let c=a.anim.clock.as_mut().expect("source clock");\n  if c.done()||native_finished{return true}',
  'let reaction_finished=crate::original_reaction_clock::finished(a,lib);\n  let c=a.anim.clock.as_mut().expect("source clock");\n  if c.done()||native_finished||reaction_finished{c.hold_native();return true}')
 return s
edit("src/physics.rs",physics)
def core(s):
 old="if a.hp<=0.{a.anim.set(Move::Fall);a.anim.tick=(a.anim.tick+1).min(((lib.len(a.clip())-1)*2) as u32);return;}"
 s=rep(s,old,r'''if a.hp<=0.{
  // Preserve the explicitly selected nonphysical terminal reaction when
  // a physical fall is unavailable. Actual ragdoll is handled above.
  if let Some(w)=crate::original_reaction_clock::window(a,lib){
   if !a.anim.clock.is_some_and(|c|c.matches(w,a.anim.tick)){a.anim.begin_source(w);}
   let _=physics::advance_actor_source(a,lib,true,false);
   return;
  }
  a.anim.set(Move::Fall);a.anim.tick=(a.anim.tick+1).min(((lib.len(a.clip())-1)*2) as u32);return;
 }''')
 return s+r'''
#[cfg(test)]mod native_reaction_clock_tests{
 use super::*;
 fn lib()->Library{
  Library{db:crate::assets::load_clip_db(),pages:vec![],bg:Handle::default(),front:Handle::default()}
 }
 #[test]fn real_hit_and_fall_animate_use_mode_latched_at_refill(){
  let lib=lib();
  for (action,clip,name) in [(Move::Hit,"middle_hit","MiddleHit"),(Move::Fall,"high_hit_fall","HighHitFall")]{
   let mut a=Actor::new(0.,1.,crate::inventory::Weapon::Fists);
   a.react(action,Some((clip,name)));
   a.status.native_clock.request_rule(2);
   animate(&mut a,Move::Idle,&lib);
   let c=a.anim.source_clock().unwrap().native_cursor().unwrap();
   assert_eq!((c.block,c.step,c.interval),(0,1,6));
   a.status.native_clock.request_evaluated(5.,false,false);
   for _ in 1..6{animate(&mut a,Move::Idle,&lib);}
   let c=a.anim.source_clock().unwrap().native_cursor().unwrap();
   assert_eq!((c.block,c.step,c.interval),(0,6,6));
   animate(&mut a,Move::Idle,&lib);
   let c=a.anim.source_clock().unwrap().native_cursor().unwrap();
   assert_eq!((c.block,c.step,c.interval),(1,1,15));
   a.status.native_clock.request_evaluated(1.,false,false);
   for _ in 1..15{animate(&mut a,Move::Idle,&lib);}
   animate(&mut a,Move::Idle,&lib);
   assert_eq!(a.anim.source_clock().unwrap().native_cursor().unwrap().interval,6);
  }
 }
 #[test]fn source_getup_resumes_at_existing_entry_without_rewind(){
  let lib=lib();
  for back in [false,true]{
   let mut a=Actor::new(0.,1.,crate::inventory::Weapon::Fists);
   let(clip,name,tick)=crate::ragdoll::recovery(back);
   a.react(Move::Hit,Some((clip,name)));a.anim.tick=tick;
   let w=crate::original_reaction_clock::window(&a,&lib).unwrap();
   assert_eq!((w.first*2) as u32,tick);
   a.status.native_clock.request_rule(2);
   animate(&mut a,Move::Idle,&lib);
   assert_eq!(a.anim.source_clock().unwrap().native_cursor().unwrap().interval,6);
   assert!(a.anim.tick>=tick);
   a.react(Move::Hit,Some((clip,name)));a.anim.tick=tick+2;
   assert!(crate::original_reaction_clock::window(&a,&lib).is_none());
  }
 }
 #[test]fn native_reaction_terminal_holds_last_sample_on_nonphysical_ko(){
  let lib=lib();
  let mut a=Actor::new(0.,1.,crate::inventory::Weapon::Fists);
  a.hp=0.;a.react(Move::Fall,Some(("high_hit_fall","HighHitFall")));
  for _ in 0..144{animate(&mut a,Move::Idle,&lib);}
  assert!(crate::original_reaction_clock::finished(&a,&lib));
  let c=a.anim.source_clock().unwrap();
  animate(&mut a,Move::Idle,&lib);
  let hold=a.anim.source_clock().unwrap();
  assert_eq!(hold.age(),c.age());assert_eq!(hold.tick(),c.tick());
  assert_eq!(hold.span(true).0,hold.span(true).1);
  assert_eq!(a.anim.action,Move::Fall);
 }
}
'''
edit("src/core.rs",core)
report={"native_sha256":SHA,"source_moves_sha256":sha(moves),
 "native_regions":[{"address":hex(a),"length":n,"sha256":h} for a,n,h in regions],
 "registered_reaction_identities":len(targets),"exact_clock_rows":len(rows),
 "rows":rows,"unresolved":unresolved,"physical_state_source_rows":physical,
 "confirmed_recovery_conditions":{"PhysicalAfterThrow":"direct permitted branch; other original conditions still apply",
 "PhysicalLying":"COM X displacement [-3,3] OR PhysicsFrameNumber >=180; other original conditions still apply"},
 "live_scope":"Existing source-selected Hit/Fall and paired Throw/Thrown clips, source get-up clock after existing recovery blend, and nonphysical KO final hold. Paired throw attacker and victim use exact original FirstFrame and MidFrames under the shared owner clock; no change to physical solver or fixed rate.",
 "regression_tests":6,
 "limitations":["Exact source timing is implemented independently of the remaining reaction pose/Align transition solver; the compatibility geometry sampling remains for reaction paths",
 "PhysicalFall/GroundHit/Lying/AfterThrow eligibility, native event ordering and ragdoll entry/exit conditions retained as evidence, not activated or replaced",
 "Recovery blend and collision logic retain previous implementation; only post-blend animation clock changes",
 "Unsupported, duplicate or unverified identities retain existing fallback, no inferred source mapping",
  "Native pair Align transforms, complete throw-selection condition graph, and Titan-specific pair controller remain unresolved",
 "CI and on-device frame traces not yet verified"]}
(R/"analysis/native_reaction_clock_report.json").write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding="utf-8")
print("Native reaction clocks:",len(rows),"of",len(targets),"exact imported identities; six tests; physical solver unchanged")
