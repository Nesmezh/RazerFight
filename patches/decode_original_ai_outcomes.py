"""Read all original TACTICS outcome arrays in native serialization order.
No guessed outcome categories. Based on LIHDIMPGNKG.KAHCOEDKKNO (0x3224218)
and KJJBCPAEICK.BCKEDOOCPGF (0x335c13c) in the reference APK.
"""
import collections, hashlib, json, struct
from pathlib import Path
import xml.etree.ElementTree as ET

class OutcomeAudit:
 def __init__(self):
  self.types=collections.Counter()
  self.nodes=collections.Counter()
  self.total=collections.Counter()
  self.fixture=None
 def add(self,data,s,animations,families):
  c0,c1,c2,c3,c4,c5,c6=s["counters"]
  pos=s["opaque_offset"]
  end=s["body_offset"]+s["body_length"]
  def read(fmt,n=1):
   nonlocal pos
   size=struct.calcsize("<"+fmt)*n
   assert pos+size<=end
   v=struct.unpack_from("<"+str(n)+fmt,data,pos)
   pos+=size
   return v
  bounds=read("h",c5)
  results=read("i",c6)
  refs=read("H",c4)
  assert all(r<len(animations) for r in refs)
  nf=nn=ng=nr=nb=nv=0
  for source in s["first_animation_ids"]:
   n,=read("H");nf+=n
   for _ in range(n):
    family,n2=read("H",2);assert family<len(families);nn+=n2
    for _ in range(n2):
     e=data.index(0,pos,end);node=data[pos:e].decode("ascii");pos=e+1
     self.nodes[node]+=1
     n3,=read("H");origin=read("h")[0] if n3 else 0;ng+=n3
     for i in range(n3):
      n4,=read("H")
      sizes=read("H",n4);int_sizes=read("H",n4)
      assert nr+n4<=c4
      for b,v in zip(sizes,int_sizes):
       assert nb+b<=c5 and nv+v<=c6
       if b!=v+1:self.total["nonstandard_leaf_lengths"]+=1
       nb+=b;nv+=v
      nr+=n4
  assert pos==end and (nf,nn,ng,nr,nb,nv)==(c1,c2,c3,c4,c5,c6)
  self.types[s["type"]]+=1
  for k,v in zip(("families","nodes","groups","leaves","boundaries","results"),(nf,nn,ng,nr,nb,nv)):
   self.total[k]+=v
  # The exact unmodified source section, used by Rust tests only.
  if s["type"]==2 and s["weapon_keys"]==["Swords"]:
   assert self.fixture is None
   self.fixture=data[s["offset"]:end]
  s["decoded_outcome_counts"]={"families":nf,"nodes":nn,"groups":ng,"responses":nr,"bounds":nb,"results":nv}
 def finish(self,root):
  assert self.types=={0:3017,1:3017,2:43}
  assert self.nodes=={"NHeel_1":51484,"NHeel_2":51484}
  assert [self.total[k] for k in ("families","nodes","groups","leaves","boundaries","results")]==[52504,102968,6710638,11295466,63003887,51708421]
  assert self.fixture is not None
  # The native XML loader (0x34444dc..0x3444578) binds this exact
  # MovementsTables Step to the static integer at offset 0x10.
  cfg=root/"source_data/config/ComputerSettings.xml"
  assert hashlib.sha256(cfg.read_bytes()).hexdigest()=="fa650e3bed6ace73cbefdbb95e1e2838cb8c53dd219dd0e61a8b64ab910cf9f9"
  movement_step=int(ET.parse(cfg).getroot().find("TablesReduction/MovementsTables").get("Step"))
  assert movement_step==5
  assert hashlib.sha256(self.fixture).hexdigest()=="c20c1e53ed284e0dadd5feb37f18e1ce030b6a053f8298ea884754a1b984f159"
  (root/"assets/data/original_ai_outcome_fixture.bin").write_bytes(self.fixture)
  (root/"src/original_ai_outcome.rs").write_text(RUST.replace("SOURCE_MOVEMENT_STEP",str(movement_step)),encoding="utf-8")
  report={"sections":dict(self.types),"nodes":dict(self.nodes),"totals":dict(self.total),
    "native_methods":{"deserialize":"LIHDIMPGNKG.KAHCOEDKKNO @ 0x3224218","range_check":"KJJBCPAEICK.KLNNMBEEIBM @ 0x335c0f0","range_lookup":"KJJBCPAEICK.BCKEDOOCPGF @ 0x335c13c","row_lookup":"NLANCMOOILP.IDAIEJHBNLH @ 0x31d63a8 / EHIOACALGEM @ 0x31d63d4","positive_filter":"JMPCHBFEBFO.FIFEIHDCDGC @ 0x30d6f5c"},
    "fixture_sha256":hashlib.sha256(self.fixture).hexdigest(),
    "movement_table_step":movement_step,
    "native_consumer_evidence":{"0x302a968":"retains (response identity, positive raw result)","0x30d6fdc":"retains response identity iff raw result >= 1","0x302a1fc":"adjusted = raw_result - second_index + rounded_index - original_relative_index; retain iff >=1","0x303040c":"retains iff 1 <= raw_result <= current_index + sampled_delay","0x3029874":"round signed index upward to multiple of source step","0x302a3d8":"predicted node coordinate = initial coordinate + (shift_at_second - shift_at_first) * direction","0x302a3e8":"query = base + (predicted_node - reference_node) * orientation"},
    "interpretation":"The integer is used as a time/index-like quantity in native consumers. It is not a categorical hit code or damage value; absolute meaning per section kind and integration to live Actor state remain unverified.",
    "limitations":["Exact section reader and interval lookup; not yet used by ai::choose","Returned positive integers are candidate values, not established damage or hit codes","Game-state to native row/coordinate mapping and final action selection remain unresolved","Native addresses refer to the reference APK; release binary identity is separately audited"]}
  (root/"analysis/original_ai_outcome_report.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
  print("Original outcome sections decoded:",sum(self.types.values()),dict(self.total),flush=True)

RUST=r'''//! Exact TACTICS section reader. Native row origin and query coordinate are
//! explicit parameters: no guessed gameplay mapping or interpretation of results.
struct Reader<'a>{data:&'a [u8],pos:usize}
impl<'a> Reader<'a>{
 fn new(data:&'a [u8])->Self{Self{data,pos:0}}
 fn take(&mut self,n:usize)->Option<&'a [u8]>{let end=self.pos.checked_add(n)?;let out=self.data.get(self.pos..end)?;self.pos=end;Some(out)}
 fn u16(&mut self)->Option<u16>{Some(u16::from_le_bytes(self.take(2)?.try_into().ok()?))}
 fn i16(&mut self)->Option<i16>{Some(i16::from_le_bytes(self.take(2)?.try_into().ok()?))}
 fn u32(&mut self)->Option<u32>{Some(u32::from_le_bytes(self.take(4)?.try_into().ok()?))}
 fn text(&mut self)->Option<&'a str>{let n=self.data.get(self.pos..)?.iter().position(|&b|b==0)?;let s=std::str::from_utf8(self.take(n)?).ok()?;self.take(1)?;Some(s)}
 fn dict(&mut self)->Option<Vec<&'a str>>{let n=self.u16()? as usize;let lengths=self.take(n)?;lengths.iter().map(|&len|std::str::from_utf8(self.take(len as usize)?).ok()).collect()}
}
fn u16_at(data:&[u8],i:usize)->Option<u16>{let mut r=Reader{data,pos:i.checked_mul(2)?};r.u16()}
fn i16_at(data:&[u8],i:usize)->Option<i16>{Some(u16_at(data,i)? as i16)}
fn i32_at(data:&[u8],i:usize)->Option<i32>{let mut r=Reader{data,pos:i.checked_mul(4)?};Some(r.u32()? as i32)}
/// Native range test and linear interval lookup. Lower inclusive, upper exclusive.
/// Returns -1 for no interval; None denotes malformed data.
pub(crate) fn interval(bounds:&[u8],values:&[u8],scale:i16,query:f32)->Option<i32>{
 if bounds.len()%2!=0||values.len()%4!=0{return None}
 let n=bounds.len()/2;
 if n<2{return Some(-1)}
 let scale=if scale==0{1.}else{scale as f32};
 let at=|i|Some(i16_at(bounds,i)? as f32*scale);
 if !(at(0)?<=query && at(n-1)?>query){return Some(-1)}
 for i in 1..n{if at(i)?>query{return i32_at(values,i-1)}}
 Some(-1)
}
/// Native row rounding at 0x3029874, signed division truncates toward zero.
pub(crate) const MOVEMENT_STEP:i32=SOURCE_MOVEMENT_STEP;
pub(crate) fn rounded_row(index:i32)->i32{
 let rem=index%MOVEMENT_STEP;
 if rem==0{index}else{index.wrapping_sub(rem).wrapping_add(if index>0{MOVEMENT_STEP}else{0})}
}
/// Native arithmetic at 0x302a3d8..0x302a3f0, without fusing operations.
/// Inputs are the exact native coordinates; the gameplay-state adapter is not yet recovered.
pub(crate) fn shifted_query(base:f32,initial_node:f32,reference_node:f32,shift_first:f32,shift_second:f32,shift_direction:i32,orientation:i32)->f32{
 let predicted=initial_node+(shift_second-shift_first)*shift_direction as f32;
 base+(predicted-reference_node)*orientation as f32
}
/// Native acceptance at 0x3030410..0x3030424.
pub(crate) fn within_deadline(raw:i32,current_index:i32,sampled_delay:i32)->bool{
 raw>=1&&raw<=current_index.wrapping_add(sampled_delay)
}
/// Native adjusted index at 0x302a1fc..0x302a208.
/// Only the matched response from the preceding native scan is adjusted.
pub(crate) fn adjusted_result(raw:i32,second_index:i32,rounded_relative:i32,original_relative:i32)->Option<i32>{
 if raw<1{return None}
 let adjusted=raw.wrapping_sub(second_index).wrapping_add(rounded_relative.wrapping_sub(original_relative));
 (adjusted>=1).then_some(adjusted)
}
#[derive(Clone,Debug,PartialEq,Eq)]
pub(crate) struct Outcome<'a>{pub response:&'a str,pub raw:i32}
/// Enumerate a complete row in native serialized response order.
/// None means missing row or invalid data. Retain all raw values including -1.
pub(crate) fn row_outcomes<'a>(section:&'a [u8],source:&str,family:&str,node:&str,row:i32,query:f32)->Option<Vec<Outcome<'a>>>{
 let mut h=Reader::new(section);
 let kind=h.u32()?;
 if !matches!(kind,0|1|2){return None}
 h.text()?;if kind!=2{h.text()?;}
 let length=h.u32()? as usize;
 let mut r=Reader::new(h.take(length)?);
 if h.pos!=section.len(){return None}
 let animations=r.dict()?;let families=r.dict()?;
 let sid=animations.iter().position(|&s|s==source)?;
 let fid=families.iter().position(|&s|s==family)?;
 let mut c=[0usize;7];for x in &mut c{*x=r.u32()? as usize;}
 let ids=r.take(c[0].checked_mul(2)?)?;
 let scale=r.i16()?;
 let bounds=r.take(c[5].checked_mul(2)?)?;
 let values=r.take(c[6].checked_mul(4)?)?;
 let refs=r.take(c[4].checked_mul(2)?)?;
 let (mut ri,mut bi,mut vi)=(0usize,0usize,0usize);
 for si in 0..c[0]{
  let id=u16_at(ids,si)? as usize;
  for _ in 0..r.u16()?{
   let f=r.u16()? as usize;
   for _ in 0..r.u16()?{
    let name=r.text()?;
    let groups=r.u16()?;
    let origin=if groups>0{r.i16()? as i32}else{0};
    for group in 0..groups{
     let n=r.u16()? as usize;
     let bs=r.take(n.checked_mul(2)?)?;
     let vs=r.take(n.checked_mul(2)?)?;
     let matches_row=id==sid&&f==fid&&name==node&&origin+group as i32==row;
     let mut out=Vec::new();
     for k in 0..n{
      let resp=u16_at(refs,ri)? as usize;ri+=1;
      let bn=u16_at(bs,k)? as usize;let vn=u16_at(vs,k)? as usize;
      let bend=bi.checked_add(bn)?;let vend=vi.checked_add(vn)?;
      let b=bounds.get(bi.checked_mul(2)?..bend.checked_mul(2)?)?;
      let v=values.get(vi.checked_mul(4)?..vend.checked_mul(4)?)?;
      if matches_row{out.push(Outcome{response:*animations.get(resp)?,raw:interval(b,v,scale,query)?});}
      bi=bend;vi=vend;
     }
     if matches_row{return Some(out);}
    }
   }
  }
 }
 None
}
/// Original single response lookup. Missing key/row is distinct from -1.
pub(crate) fn lookup(section:&[u8],source:&str,family:&str,node:&str,row:i32,response:&str,query:f32)->Option<i32>{
 row_outcomes(section,source,family,node,row,query)?.into_iter().find(|r|r.response==response).map(|r|r.raw)
}
/// Native 0x302a968 and 0x30d6fdc enumerate only positive outcomes.
/// Preserve source order: final tactic selection is a separate operation.
pub(crate) fn positive_candidates(rows:Vec<Outcome<'_>>)->Vec<Outcome<'_>>{
 rows.into_iter().filter(|r|r.raw>=1).collect()
}
#[cfg(test)]mod tests{
 use super::*;
 const SOURCE:&[u8]=include_bytes!("../assets/data/original_ai_outcome_fixture.bin");
 #[test]fn exact_source_step_back(){
  let get=|q|lookup(SOURCE,"SwordsDoubleSlash","","NHeel_1",5,"StepBack",q);
  assert_eq!(get(-20.),Some(50));assert_eq!(get(0.),Some(50));assert_eq!(get(259.99),Some(50));
  assert_eq!(get(-20.01),Some(-1));assert_eq!(get(260.),Some(-1));assert_eq!(get(f32::NAN),Some(-1));
 }
 #[test]fn original_row_candidates_and_time_limit(){
  let c=positive_candidates(row_outcomes(SOURCE,"SwordsDoubleSlash","","NHeel_1",5,0.).unwrap());
  assert_eq!(c,vec![Outcome{response:"StepBack",raw:50},Outcome{response:"BackFlip",raw:50}]);
  assert!(!within_deadline(c[0].raw,20,29));
  assert!(within_deadline(c[0].raw,20,30));
  assert_eq!(adjusted_result(c[0].raw,5,10,7),Some(48));
  assert_eq!(adjusted_result(-1,5,10,7),None);
 }
 #[test]fn native_signed_rounding_and_query(){
  for (input,expected) in [(-11,-10),(-10,-10),(-9,-5),(-1,0),(0,0),(1,5),(5,5),(6,10)]{assert_eq!(rounded_row(input),expected);}
  assert_eq!(shifted_query(100.,50.,20.,10.,15.,-1,1),125.);
  assert_eq!(shifted_query(100.,50.,20.,10.,15.,-1,-1),75.);
 }
 #[test]fn no_fabricated_rows_or_keys(){
  assert_eq!(lookup(SOURCE,"missing","","NHeel_1",5,"StepBack",0.),None);
  assert_eq!(lookup(SOURCE,"SwordsDoubleSlash","","NHeel_1",i32::MAX,"StepBack",0.),None);
  assert_eq!(lookup(&SOURCE[..10],"SwordsDoubleSlash","","NHeel_1",5,"StepBack",0.),None);
 }
 #[test]fn native_interval_boundary_rules(){
  let b=[0,0,10,0,20,0];let v=[2,0,0,0,7,0,0,0];
  assert_eq!(interval(&b,&v,1,0.),Some(2));assert_eq!(interval(&b,&v,1,10.),Some(7));
  assert_eq!(interval(&b,&v,1,20.),Some(-1));
 }
}
'''
