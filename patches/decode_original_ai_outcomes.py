"""Read all original TACTICS outcome arrays in native serialization order.
No guessed outcome categories. Based on LIHDIMPGNKG.KAHCOEDKKNO (0x3224218)
and KJJBCPAEICK.BCKEDOOCPGF (0x335c13c) in the reference APK.
"""
import collections, hashlib, json, struct
from pathlib import Path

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
  (root/"assets/data/original_ai_outcome_fixture.bin").write_bytes(self.fixture)
  (root/"src/original_ai_outcome.rs").write_text(RUST,encoding="utf-8")
  report={"sections":dict(self.types),"nodes":dict(self.nodes),"totals":dict(self.total),
    "native_methods":{"deserialize":"LIHDIMPGNKG.KAHCOEDKKNO @ 0x3224218","range_check":"KJJBCPAEICK.KLNNMBEEIBM @ 0x335c0f0","range_lookup":"KJJBCPAEICK.BCKEDOOCPGF @ 0x335c13c","row_lookup":"NLANCMOOILP.IDAIEJHBNLH @ 0x31d63a8 / EHIOACALGEM @ 0x31d63d4","positive_filter":"JMPCHBFEBFO.FIFEIHDCDGC @ 0x30d6f5c"},
    "fixture_sha256":hashlib.sha256(self.fixture).hexdigest(),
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
/// Read a single complete original type-0/1/2 section, including its header.
/// Caller supplies the exact source section and native lookup arguments.
/// None = missing key/row or invalid data; Some(-1) = no matching interval.
pub(crate) fn lookup(section:&[u8],source:&str,family:&str,node:&str,row:i32,response:&str,query:f32)->Option<i32>{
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
 let rid=animations.iter().position(|&s|s==response)?;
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
     for k in 0..n{
      let resp=u16_at(refs,ri)? as usize;ri+=1;
      let bn=u16_at(bs,k)? as usize;let vn=u16_at(vs,k)? as usize;
      let bend=bi.checked_add(bn)?;let vend=vi.checked_add(vn)?;
      let b=bounds.get(bi.checked_mul(2)?..bend.checked_mul(2)?)?;
      let v=values.get(vi.checked_mul(4)?..vend.checked_mul(4)?)?;
      if id==sid&&f==fid&&name==node&&origin+group as i32==row&&resp==rid{return interval(b,v,scale,query)}
      bi=bend;vi=vend;
     }
    }
   }
  }
 }
 None
}
#[cfg(test)]mod tests{
 use super::*;
 const SOURCE:&[u8]=include_bytes!("../assets/data/original_ai_outcome_fixture.bin");
 #[test]fn exact_source_step_back(){
  let get=|q|lookup(SOURCE,"SwordsDoubleSlash","","NHeel_1",5,"StepBack",q);
  assert_eq!(get(-20.),Some(26));assert_eq!(get(0.),Some(26));assert_eq!(get(259.99),Some(26));
  assert_eq!(get(-20.01),Some(-1));assert_eq!(get(260.),Some(-1));assert_eq!(get(f32::NAN),Some(-1));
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
