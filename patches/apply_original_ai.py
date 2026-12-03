#!/usr/bin/env python3
"""Verify the original TACTICS asset and restore the native scalar evaluator.
Do not invent a meaning for still-undecoded outcome-table records."""
import bz2, collections, hashlib, json, os, re, shutil, struct, sys, tempfile, zipfile
from pathlib import Path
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
  assert sha(z.read("lib/arm64-v8a/libil2cpp.so"))==native_hash
  metas=[n for n in z.namelist() if n.endswith("/global-metadata.dat")]
  assert len(metas)==1 and sha(z.read(metas[0]))==meta_hash
  for f in ["tacticSettings.xml","ComputerSettings.xml","animations/moves.xml"]:
   original=z.read("assets/sfml_data/mod/gamedata/"+f)
   assert original==(R/"source_data/config"/f).read_bytes(),f
def dictionary(data,pos):
 n=struct.unpack_from("<H",data,pos)[0];pos+=2
 lengths=data[pos:pos+n];pos+=n
 names=[]
 for size in lengths:
  names.append(data[pos:pos+size].decode("ascii"));pos+=size
 assert len(names)==n and len(set(names))==n
 return names,pos
def header(data):
 version=struct.unpack_from("<I",data)[0];assert version in (1,2)
 pos=4;weapons=[]
 for _ in range(2 if version==1 else 1):
  end=data.index(0,pos);weapons.append(data[pos:end].decode("ascii"));pos=end+1
 field=struct.unpack_from("<I",data,pos)[0];pos+=4
 anim,pos=dictionary(data,pos);families,pos=dictionary(data,pos)
 assert len(anim)==858 and len(families)==57
 return {"format":version,"weapon_keys":weapons,"unknown_header_u32":field,"payload_offset":pos,"payload_bytes":len(data)-pos},anim,families
tables={};animations=None;families=None;total=0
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
  h,a,f=header(data)
  if animations is None:animations,families=a,f
  assert a==animations and f==families,name
  tables[name]={**h,"path_id":pid,"decoded_sha256":sha(data)}
  total+=len(data)
assert tables.keys()==expected.keys() and total==523439906
types=collections.Counter(("single" if t["format"]==2 else "pair" if t["weapon_keys"][0] else "empty_first_key") for t in tables.values())
assert types=={"single":43,"pair":1488,"empty_first_key":42}
write("analysis/original_ai_table_index.json",{"source":SOURCE,"sha256":archive_hash,"animations":animations,"families":families,"tables":tables})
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
 "bundle_sha256":archive_hash,"il2cpp_sha256":native_hash,"metadata_sha256":meta_hash,
 "native_factor_methods":{"AANMPJMFOJN.HOCDMKOLFHA":"0x2ffb12c","AANMPJMFOJN.IHBNOGNKNON":"0x2ffb23c","AANMPJMFOJN.ANFODBBMAAL":"0x2ffb6d8","AANMPJMFOJN.ALMCELPPLOF":"0x2ffc310","AANMPJMFOJN.DMJEHHGODAD":"0x2ffc96c"},
 "table_count":len(tables),"table_formats":dict(types),"decoded_bytes":total,"animation_dictionary_count":len(animations),"weapon_dictionary_count":len(families),
 "runtime_changes":["native linear and exponential scalar interpolation","source Base/Limit/AntiLimit/Shift factor application","missing-health inputs and nested animation factor arithmetic","explicit zero move weights respected"],
 "limitations":["Table payload semantics, native outcome prediction, reaction selection, memory and conditional-decision graphs not recovered","Existing port geometry prediction and action selection remain approximations","Native inputs for magic/missile/conditional decision factors and exact nested animation matching not fully recovered","Original XML Antilimit casing handling not yet verified","Not an exact native AI replacement"]
})
print("Verified original TACTICS:",len(tables),total,"bytes; native scalar evaluator applied")
