#!/usr/bin/env python3
"""Port verified perk condition/event predicates, without inventing missing producers."""
import os, json, hashlib, struct, zipfile
from pathlib import Path
R=Path(os.environ.get("PROJECT_DIR",".")).resolve()
SHA="989303f321fc6abfc8dc4e7a15fb348b5038adc2a042b93aa7f7d36de98ed4d9"
p=Path(os.environ["RF_ORIGINAL_APK"])
if p.is_dir():
 apks=list(p.glob("*.apk"));assert len(apks)==1;p=apks[0]
with zipfile.ZipFile(p) as z:elf=z.read("lib/arm64-v8a/libil2cpp.so")
assert hashlib.sha256(elf).hexdigest()==SHA
ph=struct.unpack_from("<Q",elf,32)[0];es,ct=struct.unpack_from("<HH",elf,54)
def read(a,n):
 for i in range(ct):
  k,fl,o,v,_,fs,_,_=struct.unpack_from("<IIQQQQQQ",elf,ph+i*es)
  if k==1 and fl&1 and v<=a and a+n<=v+fs:return elf[o+a-v:o+a-v+n]
 raise ValueError(hex(a))
regions=[
 (0x354a728,0x204,"b1f255f030640299d006a187876cef20ccb6bb75e8820dca679b43f266fc4faa"),
 (0x34d2fb0,0x244,"c0688cce06774bd82b48a39911edd0c57d6e8184041e634687b256c20e022472"),
 (0x2fadad8,0x524,"c85b8859a1f641080b95c1c83fdf7677bd49e413898a8a25caa74843e5d8be86"),
 (0x344c630,0x198,"e3b2b9c4595188761bae3f24de67a59df61027102cbf21c9f44181cfeede12bf"),
 (0x33396ac,0x274,"1af77c9654cc988a451b83afd54d11fe02cc40890b57b49dd59a51c7522912b2"),
 (0x3272ad8,0x394,"75b4989cf3f247ed99cd6c7b85b3354cb3ae120a2edc8f2e8a901d622e8360b0"),
 (0x3424014,0xbc,"e02c495cfe5e0b9a3753ed1a764c05c691976f3dd78e856e8be0fdf389ae85fd"),
 (0x3048914,0x70,"dea22f0f53fdc0b5e896004fa364445c9af1d71cc1119d4d86804502fb42a205"),
 (0x3394bf8,0xd4,"b31cb1ffe709fe70e2ad3c393a1d996ab06f069d17be9bd841543083722711f4"),
 (0x33950c8,0xc8,"ff421d9efa3c4ab90c0bc2687a365dec90a7378480282ff3219f28bc94d943dc"),
 (0x3457c90,0x24c,"67b7365c05457b1ab93d7c70c729038b92a8261729798ee4f271fb580046b2d7"),
 (0x32d4824,0xec,"11a1f950a12f0cfc5f5c74a3b7e26e100f6bd979387f65a51657704029ff4281"),
 (0x32740f8,0x4a0,"df7781f9c1bf4c40cf6a5cfc6fb340597d917dcbd64a2683ecdd4f3970a2d83a"),
 (0x3271970,0xc,"a062e7b53bbd258e6ce685f1799a00555bf884e81e473b6ef3f449119bc2bf24"),
 (0x3271aec,0x10,"d0e255c1ab2cd24a0338b5b4a077a351f567f296c7a6feb471083ba4b75abb17"),
]
for a,n,h in regions:assert hashlib.sha256(read(a,n)).hexdigest()==h,hex(a)
del elf
def rep(s,a,b):
 n=s.count(a)
 if n!=1:raise RuntimeError(f"Expected one anchor, found {n}: {a[:140]!r}")
 return s.replace(a,b,1)
def edit(path,fn):
 p=R/path;s=p.read_text(encoding="utf-8");v=fn(s);assert v!=s,path;p.write_text(v,encoding="utf-8")
(R/"src/original_perk_predicates.rs").write_text(r'''//! Verified predicate kernels; callers must supply decoded native payloads.
//! No fabricated XML defaults or independent combat/animation event clocks.
#[derive(Clone,Copy,Debug,PartialEq,Eq)]
#[repr(i32)]
pub(crate) enum EventKind{HitPreCrit=5,HitPostCrit=6,PostHit=7,IntervalStart=12,IntervalEnd=13,ModExpires=14}
#[derive(Clone,Copy,Debug,PartialEq,Eq)]
#[repr(i32)]
pub(crate) enum Player{None=0,Me=1,Enemy=2}
/// GFBIMMJLLGD::HGMAFEPKKGB: relation comes from equality of
/// the two model references in the emitted payload, not screen position.
pub(crate) fn event_base(expected:EventKind,actual:EventKind,player:Player,same_model:bool)->bool{
 expected==actual&&match player{Player::None=>true,Player::Me=>same_model,Player::Enemy=>!same_model}
}
/// MJNGGHHINCE::EDDBGHBLPMN, PFIKPMCMJOL: virtual evaluator result
/// compared to Not, in source order; both loops short circuit.
pub(crate) fn conditions<I:IntoIterator<Item=(bool,bool)>>(items:I)->bool{
 items.into_iter().all(|(value,not)|value!=not)
}
pub(crate) fn events<I:IntoIterator<Item=(bool,bool)>>(items:I)->bool{
 items.into_iter().any(|(value,not)|value!=not)
}
/// ELDFCGBECEL: if a nonempty namespace matches a global registered
/// action name return true; otherwise inspect the supplied local names.
pub(crate) fn mod_exists(name:&str,namespace:&str,global:&[(&str,&str)],local:Option<&[&str]>)->bool{
 if !namespace.is_empty()&&global.iter().any(|(ns,n)|*ns==namespace&&*n==name){return true}
 local.is_some_and(|names|names.contains(&name))
}
#[derive(Clone,Copy,Debug)]
pub(crate) struct Interval<'a>{pub name:&'a str,pub kind:i32}
/// FMHOFNHMMCF: independent latched name and type flags over active list.
/// Type 0 means no type filter. A missing list is not an empty list.
pub(crate) fn current_interval(name:&str,kind:i32,active:Option<&[Interval<'_>]>)->bool{
 let Some(active)=active else{return false};
 let(mut nm,mut ty)=(name.is_empty(),kind==0);
 for i in active{nm|=i.name==name;ty|=i.kind==kind;}
 nm&&ty
}
/// NHADAMPDMDN: base event predicate, then optional name and type
/// comparison against the actual Interval payload.
pub(crate) fn interval_event(expected:EventKind,actual:EventKind,player:Player,same_model:bool,name:&str,kind:i32,interval:Option<Interval<'_>>)->bool{
 event_base(expected,actual,player,same_model)&&interval.is_some_and(|i|(name.is_empty()||i.name==name)&&(kind==0||kind==i.kind))
}
/// MBPCNONEOBE: comparisons after extraction of the original event
/// dictionary. Animation category membership must be resolved by caller.
#[derive(Clone,Copy,Debug)]
pub(crate) struct HitFilter<'a>{pub defense:&'a str,pub animation_matches:bool,pub critical:i32,pub shock:i32,pub block:i32,pub min_damage:f32,pub max_damage:f32}
#[derive(Clone,Copy,Debug)]
pub(crate) struct HitPayload<'a>{pub defense:&'a str,pub critical:bool,pub shock:i32,pub block:i32,pub damage:f32}
pub(crate) fn hit_event(expected:EventKind,actual:EventKind,player:Player,same_model:bool,filter:HitFilter<'_>,payload:Option<HitPayload<'_>>)->bool{
 if !event_base(expected,actual,player,same_model){return false}
 let Some(p)=payload else{return false};
 (filter.defense.is_empty()||filter.defense==p.defense)&&filter.animation_matches
 &&(filter.critical<0||filter.critical==p.critical as i32)
 &&(filter.shock<0||filter.shock==p.shock)&&(filter.block<0||filter.block==p.block)
 // ARM64 FCMP MI and GT reject ordered less/greater respectively.
 // Unordered flags do not reject the payload; LE skips an unordered bound.
 &&!(filter.min_damage > -1. && p.damage < filter.min_damage)
 &&!(filter.max_damage > -1. && p.damage > filter.max_damage)
}
/// JMELNMNGMBJ local branch: event kind/player, actual payload,
/// matching parent-perk identity, optional exact modifier name.
pub(crate) fn local_mod_expires(actual:EventKind,player:Player,same_model:bool,expected_parent:usize,parent:Option<usize>,name:&str,expired:Option<&str>)->bool{
 event_base(EventKind::ModExpires,actual,player,same_model)&&parent==Some(expected_parent)&&expired.is_some_and(|n|name.is_empty()||name==n)
}
/// DDLDDJPDPHJ::GNMDBKCKABK: mark for destruction; cleanup happens
/// subsequently in NAKIMBDKMKM/HCDNOIJKEFL, not inside ClearMods.
#[derive(Clone,Copy,Debug,PartialEq,Eq)]
pub(crate) struct ModEntry<'a>{pub name:&'a str,pub marked:bool}
pub(crate) fn clear_local_mods(name:&str,mods:&mut [ModEntry<'_>]){
 for m in mods{if name.is_empty()||m.name==name{m.marked=true;}}
}
#[cfg(test)]mod tests{
 use super::*;
 #[test]fn event_and_condition_order_and_negation(){
  assert!(conditions([]));assert!(!events([]));
  assert!(conditions([(true,false),(false,true)]));
  assert!(!conditions([(true,false),(true,true)]));
  assert!(events([(false,false),(false,true)]));
  assert!(event_base(EventKind::HitPreCrit,EventKind::HitPreCrit,Player::Enemy,false));
  assert!(!event_base(EventKind::HitPreCrit,EventKind::HitPostCrit,Player::Enemy,false));
 }
 #[test]fn namespace_first_local_fallback(){
  assert!(mod_exists("M","N",&[("N","M")],None));
  assert!(mod_exists("M","N",&[("Q","M")],Some(&["M"])));
  assert!(!mod_exists("M","",&[("N","M")],None));
 }
 #[test]fn current_interval_independent_latches(){
  let list=[Interval{name:"CantSlow",kind:1},Interval{name:"Other",kind:2}];
  assert!(current_interval("CantSlow",2,Some(&list)));
  assert!(!current_interval("CantSlow",3,Some(&list)));
  assert!(current_interval("",0,Some(&[])));
  assert!(!current_interval("",0,None));
  assert!(!interval_event(EventKind::IntervalEnd,EventKind::IntervalEnd,Player::Me,true,"CantSlow",2,Some(list[0])));
  assert!(interval_event(EventKind::IntervalEnd,EventKind::IntervalEnd,Player::Me,true,"CantSlow",0,Some(list[0])));
 }
 #[test]fn hit_filter_and_lifecycle(){
  let filter=HitFilter{defense:"Body",animation_matches:true,critical:-1,shock:-1,block:0,min_damage:2.,max_damage:4.};
  let p=HitPayload{defense:"Body",critical:false,shock:0,block:0,damage:2.};
  assert!(hit_event(EventKind::HitPreCrit,EventKind::HitPreCrit,Player::Enemy,false,filter,Some(p)));
  assert!(!hit_event(EventKind::HitPreCrit,EventKind::HitPreCrit,Player::Enemy,false,filter,Some(HitPayload{block:1,..p})));
  assert!(!hit_event(EventKind::HitPreCrit,EventKind::HitPreCrit,Player::Enemy,false,filter,None));
  assert!(hit_event(EventKind::HitPreCrit,EventKind::HitPreCrit,Player::Enemy,false,filter,Some(HitPayload{damage:f32::NAN,..p})));
  assert!(hit_event(EventKind::HitPreCrit,EventKind::HitPreCrit,Player::Enemy,false,HitFilter{min_damage:f32::NAN,max_damage:f32::NAN,..filter},Some(p)));
  let mut m=[ModEntry{name:"Slow",marked:false},ModEntry{name:"Other",marked:false}];
  clear_local_mods("Slow",&mut m);assert!(m[0].marked&&!m[1].marked);
  clear_local_mods("",&mut m);assert!(m.iter().all(|m|m.marked));
  assert!(local_mod_expires(EventKind::ModExpires,Player::Enemy,false,7,Some(7),"Slow",Some("Slow")));
  assert!(!local_mod_expires(EventKind::ModExpires,Player::Enemy,false,7,Some(8),"Slow",Some("Slow")));
 }
}
''',encoding="utf-8")
edit("src/lib.rs",lambda s:rep(s,"#[allow(dead_code)] mod original_animation_clock_live;","#[allow(dead_code)] mod original_animation_clock_live;\n#[allow(dead_code)] mod original_perk_predicates;"))
# The two already connected native slow effects supply actual local names.
# Keep the coarse port guard as an additional guard for unmigrated effects.
def live(s):
 return rep(s,"pub(crate) fn source(self)->Option<SlowSource>{self.source}",
 r'''pub(crate) fn source(self)->Option<SlowSource>{self.source}
 pub(crate) fn local_mod_exists(self,name:&str)->bool{
  let names:&[&str]=match self.source{
   Some(SlowSource::TimeShift)=>&["IsSlowedDown"],
   Some(SlowSource::Itu)=>&["ItuCutSlowed"],
   None=>&[],
  };
  crate::original_perk_predicates::mod_exists(name,"",&[],Some(names))
 }''')
edit("src/original_animation_clock_live.rs",live)
def mythic(s):
 return rep(s,'s.cooldown==0&&b.status.slow==0&&active(b,Kind::Titan).is_none()',
 's.cooldown==0&&b.status.slow==0&&crate::original_perk_predicates::conditions([(b.status.native_clock.local_mod_exists("IsSlowedDown"),true)])&&active(b,Kind::Titan).is_none()')
edit("src/mythic_extra.rs",mythic)
def boss(s):
 return rep(s,'src==Source::Magic&&b.status.slow==0&&!has(b,"PERK_TITAN")',
 'src==Source::Magic&&b.status.slow==0&&crate::original_perk_predicates::conditions([(b.status.native_clock.local_mod_exists("ItuCutSlowed"),true)])&&!has(b,"PERK_TITAN")')
edit("src/boss.rs",boss)
report={"native_sha256":SHA,"regions":[{"address":hex(a),"length":n,"sha256":h} for a,n,h in regions],
 "mapping":{"ModExists":"ELDFCGBECEL 0x354a728","CurrentInterval":"FMHOFNHMMCF 0x34d2fb0","HitPreCrit":"MBPCNONEOBE 0x2fadad8","IntervalEnd":"NHADAMPDMDN 0x344c630","ModExpires":"JMELNMNGMBJ 0x33396ac","ClearMods":"DDLDDJPDPHJ 0x3272ad8"},
 "live_scope":"Existing TimeShift and Itu local named-modifier gates; retain legacy coarse guard for unported effects",
 "findings":["AND conditions, OR events with post-evaluation Not","ModExists namespaced global lookup followed by local names","CurrentInterval independent name/type latches","IntervalEnd payload filtering","HitPreCrit decoded dictionary scalar predicates","ModExpires local parent identity and name matching","ClearMods deferred local marking"],
 "limitations":["Global ModExpires and namespace ClearMods orchestration not bound","Actual native event dictionary, interval list and modifier registry producers remain to be mapped","No new unsupported SlowModel triggers enabled; excluded trials not restored","Dependent model registration and child clock cadence still unresolved","Compilation, new tests and device parity pending"]}
(R/"analysis/native_perk_predicates_report.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
print("Native perk predicates: 15 verified regions, six handler mappings, two live named modifier gates")
