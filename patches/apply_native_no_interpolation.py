#!/usr/bin/env python3
"""Native NoInterpolationFrames: authored seed duplication, not no tweening.

Source parser stores flag at Move+0x9c. Actor entry negates it for the
physical-seed argument. Native working-list generation duplicates raw
min(requested_first+2, raw_last) twice before the authored inclusive range
when the physical seed path is disabled. Normal quadratic refill still runs.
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
 (0x3347860,0x28,"e8b3452619aeb6916b4440b22ed41139da5775ce1e9ecf230a8da82958ed519b"),
 (0x33a8dd4,0x30,"412fa141f393134ce281d876e81a2e9360d8131b33ab61d6da4a09f7bfee7ca0"),
 (0x347e6a0,0x88,"3fabc46f1a05e34465e980bc0b117b74773e4daa576b969f5d9d65adf5b6e28c"),
 (0x33f1bc8,0x6c,"d5351adc1203e780b164e2ac3a573ce824c52b0545910f87bebbefebe9dffa86"),
 (0x349b5d0,0x100,"5f5e64ec1dc844518688f70ef492b240e4e2339b750d2493c75746e685403176"),
 (0x349b390,0xc,"dc1c0e6aee520b34f1f4b22532d39f7945ee63c3b6949b83d68c3ebf7e4dae20"),
 (0x349b39c,0x10c,"7c09ce667429a122c7657651a5890d901364b49f507881bc272be45e8b05e73f"),
 (0x349b4b4,0x11c,"ac84b75fc64c2ad91da69279bc946fad274e241cee7f57ec0cfdd51d5d526dea"),
 (0x347e770,0x24,"3b017c9062503582b8685bbf67d8b0fa6fe7e4cc5aaedd3ab75f1383c4126ea1"),
 (0x347cf30,0x210,"94c402af71ea2649098d80c304cd4fa134ae7695010ffaac38c188c34c8495a8"),
 (0x348199c,0x244,"cd2b108831605419cec27596c155e27a58fb352258437282eb285f2a4a9b635d"),
]
for a,n,h in regions:assert sha(read(a,n))==h,hex(a)
# Pin actual native XML literal relocation and relevant branch operations.
assert struct.unpack("<Q",read(0x40d4198,8))[0]==0x4211748
opcodes={
 0x3347884:0x39027368, # store parsed NoInterpolationFrames to Move+0x9c
 0x33a8dd4:0x394272a8,0x33a8df4:0x1a9f17e3, # negate XML flag
 0x347e6cc:0x36000155,0x347e6e8:0x9400012c, # only physical seed call if enabled
 0x347e70c:0x2a2003e8,0x347e710:0x12000103, # inverted working-list flag
 0x349b614:0x36000377,0x349b638:0x11000aa1,0x349b640:0x51000500,
 0x349b644:0x97e7ab71,0x349b664:0x97fffef3,0x349b67c:0x97fffeed,
 0x349b680:0x6b1402bf,0x349b6a8:0x110006b5, # inclusive authored range
 0x349b394:0x3900601f,0x349b3fc:0x39006289,
 0x349b504:0x39406268,0x349b50c:0x531f7914, # shift from 2*physical seed flag
 0x347d050:0x110006e9,0x347d054:0x1b097f01, # same (MidFrames+1)*owner speed
}
for a,w in opcodes.items():assert struct.unpack("<I",read(a,4))[0]==w,hex(a)
del elf
def rep(s,a,b):
 n=s.count(a)
 if n!=1:raise RuntimeError(f"Expected one anchor, found {n}: {a[:160]!r}")
 return s.replace(a,b,1)
def edit(path,fn):
 p=R/path;s=p.read_text(encoding="utf-8");v=fn(s);assert v!=s,path;p.write_text(v,encoding="utf-8")
# Retain exact XML identities for future hit/fall/child controller work.
# Do not deduplicate same name/file variants by first match.
catalog=json.loads((D/"original_regular_transition.json").read_text())
raw=json.loads((D/"native_absolute_frames.json").read_text())
rows=[];loops=[];reaction_candidates=[]
for ordinal,m in enumerate(ET.fromstring(moves).find("Moves")):
 if m.get("NoInterpolationFrames")!="1" and m.get("Looped")!="1":continue
 name=m.get("Name","");stem=Path(m.get("FileName","")).stem.lower()
 row={"ordinal":ordinal,"name":name,"file":stem,"attrs":dict(m.attrib),
  "templates":m.get("Template","").split("|"),"xml":ET.tostring(m,encoding="unicode")}
 if m.get("NoInterpolationFrames")=="1":rows.append(row)
 if m.get("Looped")=="1":loops.append(row)
 if any(t in ("Hit","Fall","PhysicalFall","Recovery","WallHit") for t in row["templates"]):reaction_candidates.append({"ordinal":ordinal,"name":name,"file":stem})
assert rows and len(loops)==2
mapped=[]
for key,s in catalog.items():
 if not s["no_interpolation"]:continue
 name,clip=key.split("|",1)
 if clip not in raw:continue
 r=raw[clip]
 mapped.append({"key":key,"source_frame_count":len(r["frames"]),"spec":s})
(R/"src/original_no_interpolation.rs").write_text(r'''//! FAMNIOOBAKP::GFKAPLJJLMN (0x349b5d0).
//! The XML flag disables physical entry seeds, not quadratic playback.
use crate::original_orientation_loop::Buffer;
/// The raw-file last index is independent of the selected EndFrame.
/// Explicit guards are Rust bounds checks; native invalid data throws.
pub(crate) fn authored_seed_index(first:usize,raw_count:usize)->Option<usize>{
 let last=raw_count.checked_sub(1)?;
 if first>last{return None}
 Some(first.checked_add(2)?.min(last))
}
/// Exact raw source indices for the no-physical-seed branch. Duplicates
/// are independent copies. Works for any source rig/node count.
pub(crate) fn working_indices(first:usize,end:usize,raw_count:usize)->Option<Vec<usize>>{
 if first>end||end>=raw_count{return None}
 let seed=authored_seed_index(first,raw_count)?;
 let mut out=vec![seed,seed];out.extend(first..=end);Some(out)
}
/// The native translation routine skips the first two entries only
/// when physical seeds were installed by IJENEABACOF.
pub(crate) fn alignment_start(physical_seeds:bool)->usize{
 usize::from(physical_seeds)*2
}
/// Translate a cumulative generated-block ordinal to the native working
/// list counter. The repeated triple retains the terminal predecessor.
pub(crate) fn buffer_for_block(block:usize,len:usize,first:usize,repeat:bool)->Option<Buffer>{
 if len<3{return None}
 let ordinary=len-2;
 let counter=if block<ordinary{block}else{
  if !repeat{return None}
  let center=first.checked_add(1)?;
  let cycle=ordinary.checked_sub(first)?;
  if cycle==0||center.checked_add(1)?>=len{return None}
  let k=(block-ordinary)%cycle;
  if k==0{ordinary}else{center.checked_add(k-1)?}
 };
 crate::original_orientation_loop::next_buffer(counter,len,first,repeat)
}
#[cfg(test)]mod tests{
 use super::*;
 #[test]fn authored_duplicate_seed_uses_file_bound_not_selected_end(){
  assert_eq!(working_indices(3,5,12).unwrap(),vec![5,5,3,4,5]);
  assert_eq!(working_indices(3,4,12).unwrap(),vec![5,5,3,4]);
  assert_eq!(working_indices(8,9,10).unwrap(),vec![9,9,8,9]);
  assert_eq!(working_indices(0,0,1).unwrap(),vec![0,0,0]);
  assert_eq!(working_indices(2,1,3),None);
  assert_eq!(authored_seed_index(0,0),None);
  assert_eq!(alignment_start(true),2);assert_eq!(alignment_start(false),0);
 }
 #[test]fn repeated_triple_uses_same_block_mapping_at_variable_intervals(){
  let len=8;let first=2;
  for block in 0..50{
   let expected=crate::original_orientation_loop::phase((block*3+1) as u32,3,len,first,true).unwrap().0;
   assert_eq!(buffer_for_block(block,len,first,true),Some(expected));
  }
  assert!(buffer_for_block(6,len,first,false).is_none());
 }
}
''',encoding="utf-8")
edit("src/lib.rs",lambda s:rep(s,"#[allow(dead_code)] mod original_orientation_loop;","#[allow(dead_code)] mod original_orientation_loop;\n#[allow(dead_code)] mod original_no_interpolation;"))
def regular(s):
 s=rep(s,"if s.no_interpolation||anchor>=N{return None}","if anchor>=N{return None}")
 s=rep(s,"  let (a,b)=entry_seeds(&current,&previous,s.midframes)?;\n","")
 s=rep(s,"  let swapped=crate::original_orientation_loop::orient(&mut authored,&current,facing,selector)?;",
 r'''  // Raw authored duplicate can lie past EndFrame. Include it in the
  // same reflection and paired-node permutation, but calculate mirror
  // order from the first authored move pose (working-list index two).
  if s.no_interpolation{
   let index=crate::original_no_interpolation::authored_seed_index(first,count)?;
   let (_,p)=crate::original_absolute_pose::raw_frame(clip,index)?;
   if p.len()!=N{return None}
   authored.push(std::array::from_fn::<_,N,_>(|j|Vec3::new(p[j].x,-p[j].y,p[j].z)));
  }
  let swapped=crate::original_orientation_loop::orient(&mut authored,&current,facing,selector)?;
  let duplicate=if s.no_interpolation{Some(authored.pop()?)}else{None};''')
 s=rep(s,"  let mut frames=vec![a,b];\n  for mut p in authored{for v in &mut p{*v+=shift;}frames.push(p);}",
 r'''  let mut frames=if let Some(seed)=duplicate{
   vec![seed,seed]
  }else{
   let (a,b)=entry_seeds(&current,&previous,s.midframes)?;
   vec![a,b]
  };
  frames.extend(authored);
  // 0x349b504: translation begins at two for captured physical
  // seeds, at zero for duplicated source frames.
  for p in &mut frames[crate::original_no_interpolation::alignment_start(!s.no_interpolation)..]{
   for v in p{*v+=shift;}
  }''')
 s=rep(s,"if c.step==0||self.looped{return None}\n   let b=crate::original_orientation_loop::next_buffer(c.block as usize,self.frames.len(),self.first,false)?;",
  "if c.step==0{return None}\n   let b=crate::original_no_interpolation::buffer_for_block(c.block as usize,self.frames.len(),self.first,self.looped)?;")
 return s+r'''
#[cfg(test)]mod no_interp_working_list_tests{
 use super::*;
 #[test]fn source_duplicate_is_shifted_and_does_not_depend_on_history(){
  // Exercise the recovered entry branch on an existing verified standard
  // rig track. This deliberately sets the flag in the test fixture; it
  // does not change the actual source HighPunch XML selection.
  let mut s=spec("HighPunch","high_punch").unwrap();
  s.no_interpolation=true;
  s.end=s.first+1;
  let current=[Vec3::new(10.,20.,30.);N];
  let p1=[Vec3::new(9.,19.,29.);N];
  let p2=[Vec3::new(-100.,-100.,-100.);N];
  let r=Regular::prepare("high_punch",s,30,current,p1).unwrap();
  let q=Regular::prepare("high_punch",s,30,current,p2).unwrap();
  assert_eq!(r.frames,q.frames);
  let index=crate::original_no_interpolation::authored_seed_index(s.first,crate::original_absolute_pose::frame_count("high_punch").unwrap()).unwrap();
  let (_,raw)=crate::original_absolute_pose::raw_frame("high_punch",index).unwrap();
  let (_,first)=crate::original_absolute_pose::raw_frame("high_punch",s.first).unwrap();
  let shift=Vec3::new(current[30].x-first[30].x,0.,current[30].z-first[30].z);
  let duplicate:Pose=std::array::from_fn(|j|Vec3::new(raw[j].x,-raw[j].y,raw[j].z)+shift);
  assert_eq!(r.frames[0],duplicate);assert_eq!(r.frames[1],duplicate);
  assert_eq!(r.frames.len(),4);assert_eq!(r.duration(),2*(s.midframes+1));
  assert_eq!(r.reported_index(1),s.first as i32);
  assert_eq!(r.sample(1).unwrap().0,q.sample(1).unwrap().0);
  assert!(r.sample(r.duration()+1).is_none());
 }
 #[test]fn no_interp_repeat_buffer_latches_variable_owner_interval(){
  let mut s=spec("HighPunch","high_punch").unwrap();
  s.no_interpolation=true;s.looped=true;s.end=2*s.first+5;
  let current=[Vec3::new(10.,20.,30.);N];
  let r=Regular::prepare("high_punch",s,30,current,current).unwrap();
  let w=crate::combat_timing::Window{first:s.first-1,end:s.end+1,mid:f64::from(s.midframes+1)};
  let mut clock=crate::combat_timing::Clock::new(w);
  let blocks=r.frames.len()-2;
  let mut saw_repeat=false;
  for _ in 0..(blocks+6)*(s.midframes+1) as usize*3{
   assert!(clock.advance_native(if clock.age()<3{1}else{3}));
   let c=clock.native_cursor().unwrap();
   let Some(b)=crate::original_no_interpolation::buffer_for_block(c.block as usize,r.frames.len(),r.first,true)else{panic!("native repeat")};
   let planned=r.clone().with_clock(clock).unwrap();
   assert!(planned.sample(clock.age()).is_some());
   if b.looped{saw_repeat=true;break}
  }
  assert!(saw_repeat);
 }
}
'''
edit("src/original_regular_transition.rs",regular)
# Narrow live admission: existing grounded ordinary standard-rig gate
# and exact name/clip/clock/Align/mirror remain required. Do not route
# special, paired or explicit Looped projectiles through the main fighter.
edit("src/physics.rs",lambda s:rep(s,"if spec.looped||spec.no_interpolation||i32::try_from(spec.first).ok()?!=clock.first_frame||",
 "if spec.looped||i32::try_from(spec.first).ok()?!=clock.first_frame||"))
report={"native_sha256":SHA,"source_moves_sha256":sha(moves),
 "native_regions":[{"address":hex(a),"length":n,"sha256":h} for a,n,h in regions],
 "checked_opcodes":{hex(a):hex(w) for a,w in opcodes.items()},
 "no_interpolation_xml_rows":len(rows),"source_rows":rows,"explicit_loop_rows":loops,
 "source_reaction_candidates":reaction_candidates,"raw_clip_mapped_candidates":mapped,
 "verified_semantics":["NoInterpolationFrames=1 disables physical entry seeds, not quadratic interpolation",
 "duplicate min(requested_first+2, raw_file_last) twice before inclusive source range",
 "reflection and mirror permutation cover duplicate seeds",
 "translation starts at zero for authored duplicates and two for physical seeds",
 "same effective owner multiplier read at refill; loop buffer lookup supports variable interval"],
 "live_scope":"Existing exact standard-rig ordinary move gate now admits NoInterpolationFrames without changing special, hit/fall, paired or projectile controller eligibility",
 "regression_tests":4,
 "limitations":["Need CI compilation and actual eligible move/device frame comparison before claiming runtime parity",
 "Existing standard-rig pose and self-alignment bridge retains its bounds and entry history prerequisites",
 "NoInterpolationFrames source duplicates are generalized at raw index level; nonstandard rig physics and special controller paths are not enabled",
 "Explicit Looped projectile controller still not connected; variable-clock repeating buffer kernel only",
 "Next: native hit/fall reaction identity, timing and physical state handoff"]}
(R/"analysis/native_no_interpolation_report.json").write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding="utf-8")
print("NoInterpolationFrames: native working-list seeds and shared buffer; XML rows",len(rows),"raw-mapped candidates",len(mapped),"four tests")
