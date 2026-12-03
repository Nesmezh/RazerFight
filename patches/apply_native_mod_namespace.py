#!/usr/bin/env python3
"""Port the namespaced modifier list operations recovered from LCMMHPGEJPF.
Live scope: the exact PERK_TITAN global flag and the existing TimeShift/Itu
guards. The two main actors hold distinct registries to avoid cross-fight
static state. Other namespace producers are not fabricated."""
import os,json,hashlib,struct,zipfile,xml.etree.ElementTree as ET
from pathlib import Path
R=Path(os.environ.get("PROJECT_DIR",".")).resolve()
SHA="989303f321fc6abfc8dc4e7a15fb348b5038adc2a042b93aa7f7d36de98ed4d9"
p=Path(os.environ["RF_ORIGINAL_APK"])
if p.is_dir():
 apks=list(p.glob("*.apk"));assert len(apks)==1;p=apks[0]
with zipfile.ZipFile(p) as z:
 elf=z.read("lib/arm64-v8a/libil2cpp.so")
 raw=z.read("assets/sfml_data/mod/gamedata/perks.xml")
assert hashlib.sha256(elf).hexdigest()==SHA
ph=struct.unpack_from("<Q",elf,32)[0];es,ct=struct.unpack_from("<HH",elf,54)
def read(a,n):
 for i in range(ct):
  k,fl,o,v,_,fs,_,_=struct.unpack_from("<IIQQQQQQ",elf,ph+i*es)
  if k==1 and fl&1 and v<=a and a+n<=v+fs:return elf[o+a-v:o+a-v+n]
 raise ValueError(hex(a))
regions=[
 (0x3455f70,0x250,"f7134e4f663315ded21a9dc8a960cb2638b35d3b328b4216f4a2bd014024a404"),
 (0x3456b1c,0x150,"b92b7b583724a5e731a358115e35dc6dbdb670cf764be7a3c3f5e4c3d26b63da"),
 (0x3456ffc,0xa0,"13d7282906d0adaa65ab40e8a183b5df8258768cd5410dff1d58a51866179e45"),
 (0x3457c90,0x24c,"67b7365c05457b1ab93d7c70c729038b92a8261729798ee4f271fb580046b2d7"),
 (0x3272ad8,0x394,"75b4989cf3f247ed99cd6c7b85b3354cb3ae120a2edc8f2e8a901d622e8360b0"),
]
for a,n,h in regions:assert hashlib.sha256(read(a,n)).hexdigest()==h,hex(a)
# Verified global ClearMods branch obtains the namespace list; the mark
# store leaves that entry in the list until native finishing removes it.
word=struct.unpack("<I",read(0x3272ca0,4))[0]
assert word>>26==0x25 and 0x3272ca0+4*(word&0x3ffffff)==0x3456ffc
assert struct.unpack("<I",read(0x3272d08,4))[0]==0x39004314
del elf
root=ET.fromstring(raw)
titan=root.find(".//Perk[@Name='PERK_TITAN']")
assert titan is not None
assert any(t.find("Events/RoundStageStart[@Name='Fight']") is not None and
 t.find("Actions/ModFlag[@Name='MOD_TITAN'][@Namespace='Titans_namespace']") is not None
 for t in titan.findall("Trigger"))
for name in ("PERK_ITU_PURPLE_CUT","PERK_TIME_SHIFT_SET_TIME_SHIFTER"):
 perk=root.find(".//Perk[@Name='"+name+"']")
 assert perk is not None
 assert any(c.get("Name")=="MOD_TITAN" and c.get("Namespace")=="Titans_namespace" and c.get("Not")=="1"
 for c in perk.iter("ModExists"))
no_move=root.find(".//Perk[@Name='PERK_NO_MOVE']")
assert no_move is not None
assert any(t.find("Events/RoundStageStart[@Name='Fight']") is not None and
 t.find("Actions/ModFlag[@Name='MOD_NO_MOVE'][@Namespace='Raid_Bosses']") is not None
 for t in no_move.findall("Trigger"))
def rep(s,a,b):
 n=s.count(a)
 if n!=1:raise RuntimeError(f"Expected one anchor, found {n}: {a[:140]!r}")
 return s.replace(a,b,1)
def edit(path,fn):
 p=R/path;s=p.read_text(encoding="utf-8");v=fn(s);assert v!=s,path;p.write_text(v,encoding="utf-8")
(R/"src/original_mod_namespace.rs").write_text(r'''//! Original LCMMHPGEJPF.ANDFGMLGGHI is a dictionary from namespace
//! to a list of modifier instances. Registration appends, removal
//! operates on instance identity, lookup compares the action name.
use std::collections::BTreeMap;
pub(crate) const TITAN_NAMESPACE:&str="Titans_namespace";
pub(crate) const TITAN_FLAG:&str="MOD_TITAN";
pub(crate) const NO_MOVE_NAMESPACE:&str="Raid_Bosses";
pub(crate) const NO_MOVE_FLAG:&str="MOD_NO_MOVE";
#[derive(Clone,Copy,Debug,PartialEq,Eq)]
pub(crate) struct Entry{id:u64,name:&'static str,marked:bool}
#[derive(Clone,Debug,Default)]
pub(crate) struct Registry{
 by_namespace:BTreeMap<&'static str,Vec<Entry>>,next:u64,
}
impl Registry{
 /// Native GHMAEADPINP appends only entries with the namespace flag.
 /// The caller has already decoded whether registration is requested.
 pub(crate) fn register(&mut self,namespace:&'static str,name:&'static str)->u64{
  self.next=self.next.checked_add(1).expect("modifier instance id exhausted");
  let id=self.next;
  self.by_namespace.entry(namespace).or_default().push(Entry{id,name,marked:false});
  id
 }
 /// Native LHMOEHKBIPD checks names without excluding marked entries.
 pub(crate) fn exists(&self,namespace:&str,name:&str)->bool{
  self.by_namespace.get(namespace).is_some_and(|v|v.iter().any(|e|e.name==name))
 }
 /// Native GNMDBKCKABK marks an entry; the registry still contains it.
 /// None denotes an already-decoded wildcard, not an XML parser default.
 pub(crate) fn mark(&mut self,namespace:&str,name:Option<&str>){
  if let Some(v)=self.by_namespace.get_mut(namespace){
   for e in v{if name.is_none_or(|n|n==e.name){e.marked=true;}}
  }
 }
 pub(crate) fn marked(&self,namespace:&str,id:u64)->bool{
  self.by_namespace.get(namespace).is_some_and(|v|v.iter().any(|e|e.id==id&&e.marked))
 }
 /// Native EPCHFKNHFKH removes by instance identity after finishing.
 /// The caller must execute the finishing action before removing it.
 pub(crate) fn remove_finished(&mut self,namespace:&str,id:u64)->bool{
  let Some(v)=self.by_namespace.get_mut(namespace)else{return false};
  let Some(i)=v.iter().position(|e|e.id==id)else{return false};
  v.remove(i);true
 }
}
/// The current fight has two main model registries; the original lookup
/// is global and does not use attacker/target relation.
pub(crate) fn titan_flag(a:&crate::core::Actor,b:&crate::core::Actor)->bool{
 a.status.native_mod_namespace.exists(TITAN_NAMESPACE,TITAN_FLAG)||
 b.status.native_mod_namespace.exists(TITAN_NAMESPACE,TITAN_FLAG)
}
#[cfg(test)]mod tests{
 use super::*;
 #[test]fn namespace_lists_keep_duplicate_instances_and_mark_until_finish(){
  let mut r=Registry::default();
  let a=r.register("A","Slow");let b=r.register("A","Slow");
  let c=r.register("B","Slow");let d=r.register("A","Other");
  r.mark("A",Some("Slow"));
  assert!(r.marked("A",a)&&r.marked("A",b));
  assert!(!r.marked("B",c)&&!r.marked("A",d));
  assert!(r.exists("A","Slow"));
  assert!(r.remove_finished("A",a));
  assert!(r.exists("A","Slow"));
  assert!(r.remove_finished("A",b));assert!(!r.exists("A","Slow"));
  assert!(r.exists("B","Slow")&&r.exists("A","Other"));
 }
 #[test]fn titan_flag_is_global_in_either_argument_and_resets_with_round(){
  use crate::{core::Fight,enchant::{self,Ref}};
  let mut f=Fight::default();
  let [a,b]=&mut f.actors;
  a.enchants.clear();b.enchants.clear();
  a.enchants.push(enchant::compile(&Ref{id:"PERK_TITAN".into(),params:Default::default()}).unwrap());
  enchant::init_round(a);enchant::init_round(b);
  assert!(titan_flag(a,b)&&titan_flag(b,a));
  a.enchants.clear();enchant::init_round(a);
  assert!(!titan_flag(a,b));
 }
 #[test]fn itu_does_not_slow_when_global_titan_flag_belongs_to_attacker(){
  use crate::{core::Fight,enchant::{self,Ref,Source}};
  let mut f=Fight::default();let [a,b]=&mut f.actors;
  a.enchants.clear();b.enchants.clear();
  for id in ["PERK_TITAN","PERK_ITU_PURPLE_CUT"]{
   a.enchants.push(enchant::compile(&Ref{id:id.into(),params:Default::default()}).unwrap());
  }
  enchant::init_round(a);enchant::init_round(b);
  let _=enchant::hit(a,b,1.,Source::Magic,false,false,&mut f.rng);
  assert_eq!(b.status.slow,0);assert_eq!(b.status.native_clock.multiplier(),1);
 }
 #[test]fn no_move_round_start_registers_original_raid_flag(){
  use crate::{core::Fight,enchant::{self,Ref}};
  let mut f=Fight::default();let [a,b]=&mut f.actors;
  a.enchants.clear();b.enchants.clear();
  a.enchants.push(enchant::compile(&Ref{id:"PERK_NO_MOVE".into(),params:Default::default()}).expect("original PERK_NO_MOVE"));
  enchant::init_round(a);enchant::init_round(b);
  assert!(a.status.native_mod_namespace.exists(NO_MOVE_NAMESPACE,NO_MOVE_FLAG));
  assert!(!b.status.native_mod_namespace.exists(NO_MOVE_NAMESPACE,NO_MOVE_FLAG));
 }
}
''',encoding="utf-8")
edit("src/lib.rs",lambda s:rep(s,"mod original_mod_lifetime;","mod original_mod_lifetime;\n#[allow(dead_code)] mod original_mod_namespace;"))
def enchant(s):
 s=rep(s,"pub(crate) native_clock:crate::original_animation_clock_live::Effects,",
 "pub(crate) native_clock:crate::original_animation_clock_live::Effects,pub(crate) native_mod_namespace:crate::original_mod_namespace::Registry,")
 s=rep(s,"crate::boss::init(a);for id in extras()",
 "crate::boss::init(a);if crate::boss::has(a,\"PERK_TITAN\"){a.status.native_mod_namespace.register(crate::original_mod_namespace::TITAN_NAMESPACE,crate::original_mod_namespace::TITAN_FLAG);}if crate::boss::has(a,\"PERK_NO_MOVE\"){a.status.native_mod_namespace.register(crate::original_mod_namespace::NO_MOVE_NAMESPACE,crate::original_mod_namespace::NO_MOVE_FLAG);}for id in extras()")
 return s
edit("src/enchant.rs",enchant)
# Keep other unmigrated legacy checks and the coarse slow guard.
edit("src/boss.rs",lambda s:rep(s,'&&!has(b,"PERK_TITAN"){if let Some((t,chance))=perk(a,ITU)',
 '&&!crate::original_mod_namespace::titan_flag(a,b)&&!has(b,"PERK_TITAN"){if let Some((t,chance))=perk(a,ITU)'))
edit("src/mythic_extra.rs",lambda s:rep(s,'&&!crate::boss::has(b,"PERK_TITAN"){b.status.slow=',
 '&&!crate::original_mod_namespace::titan_flag(a,b)&&!crate::boss::has(b,"PERK_TITAN"){b.status.slow='))
report={"native_sha256":SHA,"source_xml_sha256":hashlib.sha256(raw).hexdigest(),
 "regions":[{"address":hex(a),"length":n,"sha256":h} for a,n,h in regions],
 "mapping":{"register":"GHMAEADPINP 0x3455f70","remove":"EPCHFKNHFKH 0x3456b1c","get_list":"NNNCOACHCNC 0x3456ffc","exists":"LHMOEHKBIPD 0x3457c90","clear_mark":"GNMDBKCKABK 0x3272ad8"},
 "live_scope":"PERK_TITAN and PERK_NO_MOVE namespaced flags at original round-start boundary; TimeShift and Itu query both main fighter registries",
 "limitations":["Per-actor registry storage aggregated for the two main fighters is a Rust adapter, not IL2CPP static object layout","Round init is the existing port boundary for source Fight event","Other namespace producers, generic namespace ClearMods dispatch, local event payload registry and all unsupported SlowModel triggers remain unbound","No new trial rules; no claim of Android timing parity"]}
(R/"analysis/native_mod_namespace_report.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
print("Native global modifier registry: exact namespace list operations and original Titan flag bound")
