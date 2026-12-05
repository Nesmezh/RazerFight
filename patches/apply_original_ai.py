#!/usr/bin/env python3
"""Verify the original TACTICS asset and restore the native scalar evaluator.
Do not invent a meaning for still-undecoded outcome-table records."""
import bz2, collections, hashlib, json, math, os, re, shutil, struct, sys, tempfile, zipfile
from pathlib import Path
from decode_original_ai_outcomes import OutcomeAudit
R=Path(os.environ.get("PROJECT_DIR",".")).resolve()
sys.path.insert(0,str(R/"tools"))
from probe import unpack
from serial import objects
from import_apk import text as text_asset
def sha(data):return hashlib.sha256(data).hexdigest()
def patch(path,fn):
 p=R/path;s=p.read_text(encoding="utf-8");v=fn(s);assert v!=s,path;p.write_text(v,encoding="utf-8")
def rep(s,a,b):
 assert s.count(a)==1,(a[:120],s.count(a))
 return s.replace(a,b,1)
def write(path,value):
 (R/path).write_text(json.dumps(value,ensure_ascii=False,indent=2),encoding="utf-8")
SOURCE="assets/sfml_data/gamedata/bundles/ADDITIONAL/TACTICS"
archive_hash="29a50133b75e94731525cd9e837f71e511092821a597b14f84a4e003d501bba9"
native_hash="867371a7fb9cd8dfac18a29a949f74b2cb7a1f3de421e626e65b57e689d175aa"
meta_hash="2bd627b8e4170f7a30ff596ca2fda7c75a4e1edb2a5d4774c1b105ccc0ffcad2"
catalog=json.loads((R/"analysis/ai_original_tables.json").read_text())
assert catalog["bundle_sha256"]==archive_hash
expected={t["name"]:t for t in catalog["tables"]}
assert len(expected)==1573
# Retrieve the exact original bytes from the same GitHub release supplied for UI recovery.
with tempfile.TemporaryDirectory(prefix="rf-tactics-") as tmp:
 p=Path(os.environ["RF_ORIGINAL_APK"])
 if p.is_dir():
  apks=sorted(p.glob("*.apk"));parts=sorted(p.glob("SF2_mod.zip.[0-9][0-9][0-9]"))
  if len(apks)==1 and not parts:p=apks[0]
  elif parts and not apks:
   assert [int(x.suffix[1:]) for x in parts]==list(range(1,len(parts)+1))
   p=Path(tmp)/"source.zip"
   with p.open("wb") as out:
    for part in parts:
     with part.open("rb") as src:shutil.copyfileobj(src,out,1024*1024)
  else:raise ValueError("No unique original APK")
 with zipfile.ZipFile(p) as z:
  nested=[n for n in z.namelist() if n.lower().endswith(".apk")]
  if "AndroidManifest.xml" not in z.namelist() and len(nested)==1:
   p=Path(tmp)/"source.apk"
   with z.open(nested[0]) as src,p.open("wb") as out:shutil.copyfileobj(src,out,1024*1024)
 with zipfile.ZipFile(p) as z:
  blob=z.read(SOURCE);assert sha(blob)==archive_hash
  native=z.read("lib/arm64-v8a/libil2cpp.so")
  actual_native_hash=sha(native)
  metas=[n for n in z.namelist() if n.endswith("/global-metadata.dat")]
  assert len(metas)==1
  actual_metadata_hash=sha(z.read(metas[0]))
  xml_matches={}
  for f in ["tacticSettings.xml","ComputerSettings.xml","animations/moves.xml"]:
   original=z.read("assets/sfml_data/mod/gamedata/"+f)
   xml_matches[f]=original==(R/"source_data/config"/f).read_bytes()
# Audit 47584421880 confirmed the five scalar/parser regions in this
# supplied release. Do not equate that with full binary identity.
current_audited_hash="989303f321fc6abfc8dc4e7a15fb348b5038adc2a042b93aa7f7d36de98ed4d9"
exact_native_match=(actual_native_hash==native_hash and actual_metadata_hash==meta_hash and all(xml_matches.values()))
# Keep resource validation strict, but a different native revision must not
# install unverified behaviour or prevent an otherwise valid APK build.
# Record actual code-region hashes for the next exact native audit.
signatures=[
 (0x2ffb12c,0x110,"e4bc5fa8f2d7881c28869fcc1bc5082d466cb7df961077c94b0135858da9fd87"),
 (0x2ffb23c,0x11c,"bbd34233e993eb1099406b57046bb64f5582d94adec5aa3746529f465d6cf618"),
 (0x2ffb358,0x380,"d75a67bdf29deade0fd155f716caaccedd4a96f204b850ca4c58e36b4c72fd95"),
 (0x2ffb6d8,0x540,"42648546347c72227c40c2122c71140f5c99708edc3db6a8e67271a1531c6bff"),
 (0x2ffc290,0x6dc,"7212bdfee14829f283b11cf095dc789251055fd3593b02c4b2c1b3ad8edfe2cf"),
 (0x3481cb8,0x16c,"35c6a819e97ddc80173089ef53ef346d91b8757dda06090f00d9cceb23d8b736"),
 (0x3481e24,0x1a0,"5ff1b473a7bee3233ec47209b5871163b76bb24d06939d25b6f17030425f28bb"),
 (0x3482010,0x294,"64799d01e6d4b2a03df4bfddb7576ab639cbb727edbd9c365cf58aebbe9d1988"),
 (0x3029874,0xa0,"3ec4045994e22b21dbe982c85ca8a176294e8323da50a3994103b560e1b8206d"),
 (0x3029e60,0x7fc,"1d8cc0b47c53289607c20166cca4e1977eb1b89d951d331d52a3719cd47c899b"),
 (0x302ffa0,0x844,"5014e7a7d47d5768d789d293c83bd594f1280cb9ebc98247cc28f7002b1ec637"),
 (0x302a88c,0x1b0,"25854e20837611d37f1e3ef4c27878214ff6d947555b4236d13a0e993980ac0a"),
 (0x30d6f5c,0x138,"4f144044403b76e4f0047a1a0355b8ea6634b180f1e5fa0e6ad8b9cb19eb2334"),
 (0x3444288,0x2000,"44b6ec4e26da0c65d5a1b6882bc75192491b971b086b74c785f56f635e52303c"),
 (0x33474d8,0xb8,"60db0804692e1823a56fa8c94d618d8bbb88ba6ca8f743d391b44d3302c7350a"),
 (0x33f19a4,0x5c,"324ddeb2fd8fdd22f2ce213b9ca6f6d808f2d7cb991891be3dcfaaa41b17d50e"),
 (0x33ee428,0x5c,"999ff0985fc38086012bc47861c7ca5c08dec54d3044ab4536df51717bcce77e"),
 (0x302b7f0,0xac,"1d4702a86bf0bd5a12d82322cdcd8b91ae548bdb02b45342178cbd38e0ad2e6a"),
 (0x302b584,0xd0,"ef26fef22b3af3c9ce70f2cde7a5e0dbce56f0d5534b3fc09e324e177ea8e069"),
 (0x302a2a4,0x25c,"19752e09cc0d76f42b3f43a0e2c1a26655bce1adefcec0223164c11483c58e61"),
]
def elf_slice(address,size):
 if native[:6]!=b"\x7fELF\x02\x01":return None
 phoff=struct.unpack_from("<Q",native,32)[0]
 entsize,num=struct.unpack_from("<HH",native,54)
 for i in range(num):
  kind,flags,off,va,pa,fs,ms,align=struct.unpack_from("<IIQQQQQQ",native,phoff+i*entsize)
  if kind==1 and flags&1 and va<=address and address+size<=va+fs:
   start=off+address-va
   return native[start:start+size]
 return None
regions=[]
for address,size,reference in signatures:
 data=elf_slice(address,size)
 actual=sha(data) if data is not None else None
 regions.append({"address":hex(address),"size":size,"reference_sha256":reference,"release_sha256":actual,"match":actual==reference})
# The previous whole-file hash blocked the verified scalar even when
# executable regions were identical. Permit only the explicitly audited
# APK revision, and only if ALL 20 existing native dependency pins plus
# the metadata and the three original XML files match. Unknown builds
# remain fail-closed. This is not a claim of full native AI parity.
region_matches=bool(regions) and all(r["match"] for r in regions)
current_compatible=(actual_native_hash==current_audited_hash and actual_metadata_hash==meta_hash
                    and all(xml_matches.values()) and region_matches)
native_matches=region_matches and (exact_native_match or current_compatible)
print("Original AI native identity:",actual_native_hash,"metadata:",actual_metadata_hash,
      "exact match:",exact_native_match,"pinned regions:",sum(r["match"] for r in regions),"/",len(regions),
      "XML matches:",xml_matches,"scalar compatible:",native_matches)
if not native_matches:
 print("::warning::AI scalar compatibility check failed; exact TACTICS asset recovery continues without scalar overlay.")
 for r in regions:
  if not r["match"]:print("AI scalar unmatched region:",r["address"],r["release_sha256"])
write("analysis/original_ai_native_identity.json",{
 "reference_native_sha256":native_hash,"release_native_sha256":actual_native_hash,
 "reference_metadata_sha256":meta_hash,"release_metadata_sha256":actual_metadata_hash,
 "source_xml_matches":xml_matches,"exact_native_match":exact_native_match,
 "current_audited_native_sha256":current_audited_hash,"scalar_compatible":native_matches,
 "all_reference_regions_match":region_matches,"reference_code_regions":regions})
del native
def dictionary(data,pos):
 n=struct.unpack_from("<H",data,pos)[0];pos+=2
 lengths=data[pos:pos+n];pos+=n
 names=[]
 for size in lengths:
  names.append(data[pos:pos+size].decode("ascii"));pos+=size
 assert len(names)==n and len(set(names))==n
 return names,pos
def u32(data,pos):return struct.unpack_from("<I",data,pos)[0]
def cstring(data,pos):
 end=data.index(0,pos);return data[pos:end].decode("ascii"),end+1
# Tested across all 1,573 decoded assets from the user-supplied APK.
# Each asset is a sequence of size-delimited sections, not one single table.
# Types 0,1,2 share two dictionaries and seven counters. Type 7 is the
# single-family shift table. Do not assign semantics to unverified counters.
shift_data=bytearray()
shift_index={}
def parse_sections(data):
 pos=0;sections=[];animations=None;families=None
 while pos<len(data):
  start=pos;kind=u32(data,pos);pos+=4;keys=[]
  assert kind in (0,1,2,7),(kind,pos)
  for _ in range(2 if kind in (0,1) else 1):
   key,pos=cstring(data,pos);keys.append(key)
  length=u32(data,pos);pos+=4;finish=pos+length
  assert finish<=len(data),(kind,finish,len(data))
  record={"type":kind,"weapon_keys":keys,"offset":start,"body_offset":pos,"body_length":length}
  if kind==7:
   count=u32(data,pos);pos+=4
   entries=[];family=shift_index.setdefault(keys[0],{})
   for _ in range(count):
    name,pos=cstring(data,pos);size=u32(data,pos);pos+=4;entry_end=pos+size
    assert entry_end<=finish
    node_count=u32(data,pos);pos+=4;nodes=[]
    for _ in range(node_count):
     node,pos=cstring(data,pos);nodes.append(node)
    assert nodes==["NHeel_2","NHeel_1","NPivot"]
    assert (entry_end-pos)%12==0
    values=data[pos:entry_end]
    assert all(math.isfinite(x[0]) for x in struct.iter_unpack("<f",values))
    rows=len(values)//12
    assert name not in family
    family[name]={"offset":len(shift_data),"rows":rows}
    shift_data.extend(values)
    entries.append({"animation":name,"nodes":nodes,"rows":rows,"source_offset":pos,"float_data_sha256":sha(values)})
    pos=entry_end
   assert pos==finish
   record["shift_records"]=entries
  else:
   a,pos=dictionary(data,pos);f,pos=dictionary(data,pos)
   assert len(a)==858 and len(f)==57
   if animations is None:animations,families=a,f
   assert a==animations and f==families
   dict_bytes=sum(map(len,a))+len(a)+2+sum(map(len,f))+len(f)+2
   assert dict_bytes==17380
   counters=struct.unpack_from("<7I",data,pos);pos+=28
   c0,c1,c2,c3,c4,c5,c6=counters
   assert c0==c1 and c5==c4+c6
   # The recorded size exactly matches this relationship in every section.
   assert length==dict_bytes+30+8*c0+12*c2+2*c3+8*c4+6*c6
   ids=struct.unpack_from("<"+"H"*c0,data,pos);pos+=2*c0
   assert all(i<len(a) for i in ids)
   marker=struct.unpack_from("<H",data,pos)[0];pos+=2
   assert marker==10
   record.update(counters=list(counters),first_animation_ids=list(ids),marker=marker,
                 opaque_offset=pos,opaque_bytes=finish-pos,opaque_sha256=sha(data[pos:finish]))
  pos=finish;sections.append(record)
 assert pos==len(data)
 return sections,animations,families
tables={};animations=None;families=None;total=0
outcome_audit=OutcomeAudit()
section_types=collections.Counter();section_sequences=collections.Counter()
for path,raw in unpack(blob):
 if path.endswith((b".resS",b".resource")):continue
 for pid,kind,obj in objects(raw):
  if kind!=49:continue
  name,compressed=text_asset(obj)
  if name not in expected:continue
  t=expected[name];assert name not in tables
  assert pid==t["path_id"] and len(compressed)==t["compressed_bytes"] and sha(compressed)==t["sha256"],name
  data=bz2.decompress(compressed)
  assert len(data)==t["decoded_bytes"] and sha(data)==t["decoded_sha256"],name
  sections,a,f=parse_sections(data)
  for section in sections:
   if section['type']!=7:outcome_audit.add(data,section,a,f)
  if animations is None:animations,families=a,f
  assert a==animations and f==families,name
  sequence=tuple(s["type"] for s in sections)
  section_sequences[sequence]+=1;section_types.update(sequence)
  # A reversed pair must match the initial keys exactly.
  if sequence==(1,0,1,0):
   assert sections[0]["weapon_keys"]==sections[1]["weapon_keys"]
   assert sections[2]["weapon_keys"]==sections[3]["weapon_keys"]
   assert sections[2]["weapon_keys"]==sections[0]["weapon_keys"][::-1]
  tables[name]={"sections":sections,"path_id":pid,"decoded_sha256":sha(data)}
  total+=len(data)
assert tables.keys()==expected.keys() and total==523439906
outcome_audit.finish(R)
assert section_sequences=={(1,0,1,0):1487,(1,0):43,(2,7):43}
assert section_types=={0:3017,1:3017,2:43,7:43}
types={"pair":1488,"empty_first_key":42,"single":43}
assert sum(len(v) for v in shift_index.values())==324
assert sum(e["rows"] for v in shift_index.values() for e in v.values())==146661
assert len(shift_data)==1759932
write("analysis/original_ai_table_index.json",{"source":SOURCE,"sha256":archive_hash,"animations":animations,"families":families,"tables":tables,
 "section_types":dict(section_types),"section_sequences":{"|".join(map(str,k)):v for k,v in section_sequences.items()}})
# Store exact source bits, without resampling or reconstructing trajectories.
(R/"assets/data/original_ai_shift_tables.bin").write_bytes(shift_data)
write("assets/data/original_ai_shift_index.json",shift_index)
(R/"src/original_ai_shift.rs").write_text(r'''//! Original TACTICS type-7 records. Exact binary f32 samples, grouped by row.
//! Reader shape verified in ABKBFAONGNE.KFNACOHJNPN (0x3482010)
//! and OOHOKIEBOBL (0x3481cb8) in the reference APK.
//! Do not treat the row number as a gameplay tick until its caller is recovered.
use std::{collections::BTreeMap,sync::OnceLock};
use serde::Deserialize;
#[derive(Deserialize)]struct Entry{offset:usize,rows:usize}
type Index=BTreeMap<String,BTreeMap<String,Entry>>;
fn index()->&'static Index{static INDEX:OnceLock<Index>=OnceLock::new();INDEX.get_or_init(||serde_json::from_str(include_str!("../assets/data/original_ai_shift_index.json")).expect("original AI shift index"))}
const DATA:&[u8]=include_bytes!("../assets/data/original_ai_shift_tables.bin");
/// Exact original sample. No guessed alias, extrapolation or replacement.
pub(crate) fn at(weapon:&str,animation:&str,row:usize,node:&str)->Option<f32>{
 let e=index().get(weapon)?.get(animation)?;
 if row>=e.rows{return None;}
 let column=match node{"NHeel_2"=>0,"NHeel_1"=>1,"NPivot"=>2,_=>return None};
 let offset=e.offset.checked_add(row.checked_mul(12)?)?.checked_add(column*4)?;
 Some(f32::from_le_bytes(DATA.get(offset..offset+4)?.try_into().ok()?))
}
/// Native OOHOKIEBOBL returns zero for indices past the end of a
/// known shift record. Keep missing identities distinct from that sentinel.
pub(crate) fn native_at(weapon:&str,animation:&str,row:usize,node:&str)->Option<f32>{
 let e=index().get(weapon)?.get(animation)?;
 if !matches!(node,"NHeel_2"|"NHeel_1"|"NPivot"){return None;}
 if row>=e.rows{Some(0.)}else{at(weapon,animation,row,node)}
}
#[cfg(test)]mod tests{
 use super::*;
 #[test]fn native_upper_index_returns_zero(){
  assert_eq!(native_at("Swords","SwordsDoubleSlash",537,"NPivot"),Some(0.));
  assert_eq!(native_at("Swords","SwordsDoubleSlash",5,"NPivot"),Some(33.1319580078125_f32));
  assert_eq!(native_at("unknown","unknown",0,"NPivot"),None);
 }
 #[test]fn every_original_shift_record_is_addressable(){
  let mut records=0;let mut rows=0;let mut ranges=Vec::new();
  for (weapon,entries) in index(){for (name,e) in entries{
   records+=1;rows+=e.rows;ranges.push((e.offset,e.offset+e.rows*12));
   for row in 0..e.rows{for node in ["NHeel_2","NHeel_1","NPivot"]{assert!(at(weapon,name,row,node).unwrap().is_finite());}}
   assert!(at(weapon,name,e.rows,"NPivot").is_none());
  }}
  assert_eq!(records,324);assert_eq!(rows,146661);assert_eq!(DATA.len(),1759932);
  ranges.sort_unstable();let mut end=0;for (a,b) in ranges{assert_eq!(a,end);end=b;}assert_eq!(end,DATA.len());
 }
 #[test]fn exact_source_samples_and_missing_keys(){
  let p=|node|at("Swords","SwordsDoubleSlash",0,node);
  assert_eq!(p("NHeel_2"),Some(0.));
  assert_eq!(p("NHeel_1"),Some(78.23748779296875_f32));
  assert_eq!(p("NPivot"),Some(30.57958984375_f32));
  assert_eq!(p("unknown"),None);assert_eq!(at("unknown","unknown",0,"NPivot"),None);
 }
}
''',encoding="utf-8")
patch("src/lib.rs",lambda s:rep(s,"mod ai;","mod ai;\n#[allow(dead_code)] mod original_ai_shift;\n#[allow(dead_code)] mod original_ai_outcome;"))
print("Verified exact TACTICS structure:",sum(section_types.values()),"sections; 324 shift records; 146661 rows")
if native_matches:
 # Proven IL2CPP scalar: AANMPJMFOJN.HOCDMKOLFHA (0x2ffb12c),
 # IHBNOGNKNON (0x2ffb23c), ANFODBBMAAL (0x2ffb6d8).
 # Parser ALMCELPPLOF 0x2ffc310 vicinity: field offsets 0x10 Base,
 # 0xec Limit, 0x100 AntiLimit, 0x114 Shift; FactorType dispatch 0x2ffc96c.
 (R/"src/original_ai_factor.rs").write_text(r'''//! Scalar interpolation reconstructed from original ARM64 IL2CPP.
 //! The caller supplies the factor sum, not a pre-multiplied weight.
 #[derive(Clone,Copy,Debug,PartialEq,Eq)]
 pub(crate) enum FactorType{Linear,Exponential}
 pub(crate) fn interpolate(base:f32,limit:f32,anti_limit:f32,x:f32,kind:FactorType)->f32{
  let target=if x<0.{anti_limit}else{limit};
  match kind{
   FactorType::Linear=>base+x.abs().min(1.)*(target-base),
   FactorType::Exponential=>target+(base-target)*(-x.abs()).exp2(),
  }
 }
 #[cfg(test)]mod tests{
  use super::*;
  #[test]fn linear_native_endpoints_and_descending_limits(){
   let f=|x|interpolate(250.,1.,250.,x,FactorType::Linear);
   assert_eq!(f(-1.),250.);assert_eq!(f(0.),250.);assert_eq!(f(0.5),125.5);
   assert_eq!(f(1.),1.);assert_eq!(f(2.),1.);
   assert_eq!(interpolate(100.,800.,-200.,-0.5,FactorType::Linear),-50.);
  }
  #[test]fn exponential_native_half_life(){
   let f=|x|interpolate(100.,500.,20.,x,FactorType::Exponential);
   assert_eq!(f(0.),100.);assert_eq!(f(1.),300.);assert_eq!(f(2.),400.);assert_eq!(f(-1.),60.);
  }
 }
 ''',encoding="utf-8")
 def ai(s):
  start=s.index("fn bounded(");end=s.index("fn random(",start)
  old=s[start:end]
  assert "fn factors(" in old and "fn chance(" in old and "fn weight(" in old
  new=r'''// Source scalar evaluator. Native health terms use 1 - remaining fraction.
 fn factors(n:&Node,c:Context)->f32{
  n.n("CounterFactor",0.)*c.counter+n.n("HitFactor",0.)*c.hit+n.n("DamageFactor",0.)*c.damage+
  n.n("AnimationFramesFactor",0.)*c.frames+n.n("ChildFramesFactor",0.)*c.child_frames+
  n.n("DistanceFactor",0.)*c.distance+n.n("HealthFactor",0.)*(1.-c.health)+n.n("EnemyHealthFactor",0.)*(1.-c.enemy_health)
 }
 fn source_value(n:&Node,c:Context,kind:&str)->f32{
  use crate::original_ai_factor::{interpolate,FactorType};
  // The existing port supplies the prediction inputs. The native scalar
  // combines three nested animation terms (counter, damage, hit).
  let extra=n.named("AnimationFactors","Animation",kind).map(|a|
   a.n("CounterFactor",0.)*c.counter+a.n("DamageFactor",0.)*c.damage+a.n("HitFactor",0.)*c.hit
  ).unwrap_or(0.);
  let mode=if n.attrs.get("FactorType").is_some_and(|s|s=="Exponential"){FactorType::Exponential}else{FactorType::Linear};
  // Preserve the imported alias Antilimit pending XML parser case audit.
  let anti=n.value("AntiLimit").or_else(||n.value("Antilimit")).unwrap_or(0.);
  interpolate(n.n("Base",0.),n.n("Limit",0.),anti,n.n("Shift",0.)+factors(n,c)+extra,mode)
 }
 fn chance(n:Option<&Node>,c:Context,kind:&str)->f32{n.map(|n|source_value(n,c,kind).clamp(0.,1.)).unwrap_or(0.)}
 fn weight(p:&Node,name:&str,c:Context,kind:&str)->f32{
  p.child("AnimationWeights").and_then(|x|x.named("Animation","Name",name)).map(|n|source_value(n,c,kind).max(0.)).unwrap_or(0.)
 }
 '''
  s=s[:start]+new+s[end:]
  s=rep(s,'bounded(n,n.n("Base",0.)+factors(n,c))','source_value(n,c,"").max(0.)')
  # An explicit zero source move weight must not silently fall back to a
  # category weight. This is data binding, not a new scoring heuristic.
  s=rep(s,'let explicit=equipment::motion(a,m).map(|m|weight(p,&m.name,c,"")).unwrap_or(0.);let base=weight(p,category,c,"");if explicit>0.{explicit}else{base/if category=="Weapon"{7.}else{if a.weapon.armed(){4.}else{11.}}}',
  '''let explicit=equipment::motion(a,m).and_then(|m|p.child("AnimationWeights").and_then(|x|x.named("Animation","Name",&m.name)));let base=weight(p,category,c,"");if let Some(n)=explicit{source_value(n,c,"").max(0.)}else{base/if category=="Weapon"{7.}else{if a.weapon.armed(){4.}else{11.}}}''')
  s=s.replace("/// 60 Hz decisions, independent of fixed 120 Hz physics and render FPS.","/// 60 Hz decisions, independent of render FPS.")
  s=s.replace("//! Binary OutcomeTables are inventoried, not interpreted; scores/prediction are\n//! local reconstructions.","//! Native scalar factor interpolation restored. Binary table headers are decoded;\n//! outcome payload and decision scores/prediction remain reconstructed.")
  s+=r'''
 #[cfg(test)]mod native_factor_source_tests{
  use super::*;
  #[test]fn standard_movement_limits_follow_original_direction(){
   let p=&db().profiles["Standard"];
   let c=|distance|Context{distance,health:1.,enemy_health:1.,..Default::default()};
   assert_eq!(weight(p,"BackStep",c(100.),""),250.);
   assert!((weight(p,"BackStep",c(300.),"")-125.5).abs()<0.001);
   assert_eq!(weight(p,"BackStep",c(500.),""),1.);
   assert_eq!(weight(p,"ForwardStep",c(125.),""),800.);
   assert_eq!(weight(p,"ForwardStep",c(625.),""),1600.);
  }
  #[test]fn missing_health_not_remaining_health(){
   let p=&db().profiles["Standard"];
   let n=p.child("ExpectedWait").unwrap().named("Animation","Name","").unwrap();
   assert_eq!(source_value(n,Context{health:1.,enemy_health:1.,..Default::default()},""),5.);
   assert_eq!(source_value(n,Context{health:0.,enemy_health:1.,..Default::default()},""),15.);
   assert_eq!(source_value(n,Context{health:1.,enemy_health:0.,..Default::default()},""),1.);
  }
 }
 '''
  return s
 patch("src/ai.rs",ai)
 patch("src/lib.rs",lambda s:rep(s,"mod ai;","mod ai;\nmod original_ai_factor;"))
write("analysis/original_ai_native_report.json",{
 "bundle_sha256":archive_hash,"reference_il2cpp_sha256":native_hash,"release_il2cpp_sha256":actual_native_hash,"reference_metadata_sha256":meta_hash,"release_metadata_sha256":actual_metadata_hash,"native_scalar_applied":native_matches,
 "native_factor_methods":{"AANMPJMFOJN.HOCDMKOLFHA":"0x2ffb12c","AANMPJMFOJN.IHBNOGNKNON":"0x2ffb23c","AANMPJMFOJN.ANFODBBMAAL":"0x2ffb6d8","AANMPJMFOJN.ALMCELPPLOF":"0x2ffc310","AANMPJMFOJN.DMJEHHGODAD":"0x2ffc96c"},
 "table_count":len(tables),"table_formats":dict(types),"decoded_bytes":total,"animation_dictionary_count":len(animations),"weapon_dictionary_count":len(families),"section_count":sum(section_types.values()),"section_types":dict(section_types),"shift_records":324,"shift_rows":146661,"shift_bytes":len(shift_data),"shift_sha256":sha(shift_data),
 "runtime_changes":["exact indexed type-7 shift data reader"]+(["native linear and exponential scalar interpolation","source Base/Limit/AntiLimit/Shift factor application","missing-health inputs and nested animation factor arithmetic","explicit zero move weights respected"] if native_matches else []),
 "limitations":["Opaque outcome payload semantics, native outcome prediction, reaction selection, memory and conditional-decision graphs not recovered; shift lookup is available but not used in decision selection until row mapping is verified","Existing port geometry prediction and action selection remain approximations","Native inputs for magic/missile/conditional decision factors and exact nested animation matching not fully recovered","Original XML Antilimit casing handling not yet verified","Not an exact native AI replacement"]
})
print("Verified original TACTICS:",len(tables),total,"bytes; native scalar applied:",native_matches)
