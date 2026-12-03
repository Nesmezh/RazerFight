#!/usr/bin/env python3
"""Port the regular native interval recovered from actual APK ARM64 instructions.
Keep canonical authored coordinates and dedicated clocks unchanged. The full
native spline and FromRules/FromPerk clock state are separate migration work."""
import hashlib,json,os,struct,tempfile,shutil,zipfile
from pathlib import Path
R=Path(os.environ.get("PROJECT_DIR",".")).resolve()
NATIVE_SHA="989303f321fc6abfc8dc4e7a15fb348b5038adc2a042b93aa7f7d36de98ed4d9"
REGIONS=[
 (0x347cf30,0x210,"94c402af71ea2649098d80c304cd4fa134ae7695010ffaac38c188c34c8495a8"),
 (0x2fd6428,0x30,"cc58e3f065857aa9bc2ae315ee5bc083c92c41ec3920629515f330e162564fad"),
 (0x2fd63bc,0x6c,"766f943fe6e351921cdf27dbcc94d6d88ccebadc082ab0d20f843df62a16e729"),
 (0x2fd6198,0x224,"3bb3925ca2f8e785a70648c4fb855ad98a9313773aa663ce10c21f854942323e"),
 (0x2fa7210,0x58,"20e368ed18e576c4ee508fd82f21eea0f0f41c64bc1e6fe16901cb99990be98b"),
 (0x348199c,0x244,"cd2b108831605419cec27596c155e27a58fb352258437282eb285f2a4a9b635d"),
 (0x33a1e38,0x2c0,"1111c20a51719d1e5b18c8df3b01e3239a847649c4e1c201d250ad1f1ad04f1e"),
 (0x3260c6c,0x60,"509ba4110d588efe7a6fae74977bf2eb29cbdfe46159821803f50bc866035a51"),
 (0x339a634,0x1c,"402f7bf41a2d33ec4b4fc0784ccde894ad7253c935aea001c7646038f9ef253e"),
 (0x33edb38,0x78,"d3c738de8536d07f54b215c5fa685e0cbb8ebedc625ce9ee1a6ffec488908f68"),
 (0x33a6ee0,0xd4,"48594a6a606e073bc4ca749cdae7736b677a1d72cc31d966d17b783a5db53a05"),
 (0x33a5dc4,0x1b8,"0faf961a312104e20167b2a70af61ca0e5792e268693e2ed5778fab426c8fe58"),
 (0x33a6020,0x180,"1e6b413ea04a72327c1a4935267ef6406b3fdb4e6d67fd823665347659682df0"),
 (0x3397c5c,0xdc,"adf813cbb08c2b51ee25223d7bb89d1d702f65d3c3b7af109757279d9a00d70f"),
 (0x3480ae4,0x18,"1ccc287f7e6bab8110357785282d8cd1a068510cf0c764bf839ccf8ced0e2f54"),
 (0x32c3298,0x18c,"943b230f1202a346d1dddd46c3df1ab654b63a8ec28e52afd06359fb00ebaeba"),
 (0x33a1c38,0x3c,"d85f89cca9416837a54d5bb7fa00cd78513ff8b6176eb03edfc24cdcbf679fd7"),
]
def sha(b):return hashlib.sha256(b).hexdigest()
identity=json.loads((R/"analysis/original_ai_native_identity.json").read_text())
assert identity["release_native_sha256"]==NATIVE_SHA
assert identity["source_xml_matches"]["animations/moves.xml"]
with tempfile.TemporaryDirectory(prefix="rf-native-playback-") as tmp:
 p=Path(os.environ["RF_ORIGINAL_APK"])
 if p.is_dir():
  apks=sorted(p.glob("*.apk"));parts=sorted(p.glob("SF2_mod.zip.[0-9][0-9][0-9]"))
  if len(apks)==1 and not parts:p=apks[0]
  elif parts and not apks:
   assert [int(x.suffix[1:]) for x in parts]==list(range(1,len(parts)+1))
   p=Path(tmp)/"source.zip"
   with p.open("wb") as out:
    for part in parts:
     with part.open("rb") as f:shutil.copyfileobj(f,out,1024*1024)
  else:raise ValueError("No unique original APK")
 with zipfile.ZipFile(p) as z:
  nested=[n for n in z.namelist() if n.lower().endswith(".apk")]
  if "AndroidManifest.xml" not in z.namelist() and len(nested)==1:
   p=Path(tmp)/"source.apk"
   with z.open(nested[0]) as f,p.open("wb") as out:shutil.copyfileobj(f,out,1024*1024)
 with zipfile.ZipFile(p) as z:native=z.read("lib/arm64-v8a/libil2cpp.so")
assert sha(native)==NATIVE_SHA
assert native[:6]==b"\x7fELF\x02\x01" and struct.unpack_from("<H",native,18)[0]==183
phoff=struct.unpack_from("<Q",native,32)[0];entsize,num=struct.unpack_from("<HH",native,54)
def region(addr,size):
 for i in range(num):
  kind,flags,off,va,_,fs,_,_=struct.unpack_from("<IIQQQQQQ",native,phoff+i*entsize)
  if kind==1 and flags&1 and va<=addr and addr+size<=va+fs:return native[off+addr-va:off+addr-va+size]
 raise ValueError(hex(addr))
for a,n,h in REGIONS:assert sha(region(a,n))==h,hex(a)
# Regular reset: HPDIKFPFIEI::BGFLACHJFMB loads 1, passes mode 0
# to JBOIHINENCI; mode 0 is Regular. Record the exact instructions.
assert struct.unpack("<I",region(0x33a1c50,4))[0]==0x52800020
assert struct.unpack("<I",region(0x33a1c68,4))[0]==0x2a1f03e1
assert struct.unpack("<I",region(0x347d050,4))[0]==0x110006e9
assert struct.unpack("<I",region(0x347d054,4))[0]==0x1b097f01
del native
(R/"src/original_animation_playback.rs").write_text(r'''//! Original native regular animation interval and quadratic interpolation.
//! FOEDLNHCMNF::DPECEAMDBDN 0x347cf30, regular reset 0x33a1c38,
//! NDCOIGNPNCA::AAGLHGNCJOB 0x2fd6428 and FPPKMGFBOJK 0x2fd6198.
pub(crate) fn interval_ticks(midframes:u32,multiplier:u32)->Option<u32>{
 if multiplier==0{return None}
 midframes.checked_add(1)?.checked_mul(multiplier)
}
/// Native owner-clock override selector, HPDIKFPFIEI::INBDIJNGFDL
/// (0x33a6ee0), AJDIBAOKEAC (0x33a5dc4), JBOIHINENCI (0x33a6020).
/// The original stores one integer per mode, not a product of modifiers.
/// A request with value 1 removes the mode; lower priority requests remain
/// stored even while a higher priority mode is active.
#[derive(Clone,Copy,Debug,PartialEq,Eq,PartialOrd,Ord)]
#[repr(u8)]
pub(crate) enum ClockMode{Regular=0,FromRules=1,FromPerk=2}
#[derive(Clone,Copy,Debug,PartialEq,Eq)]
pub(crate) struct NativeClockSelector{
 active:ClockMode,multiplier:u32,values:[Option<u32>;3],
}
impl Default for NativeClockSelector{
 fn default()->Self{Self{active:ClockMode::Regular,multiplier:1,values:[None;3]}}
}
impl NativeClockSelector{
 pub(crate) fn active(self)->ClockMode{self.active}
 pub(crate) fn multiplier(self)->u32{self.multiplier}
 /// Native FOEDLNHCMNF setter writes both the integer and its reciprocal.
 pub(crate) fn reciprocal(self)->f32{1.0_f32/self.multiplier as f32}
 pub(crate) fn interval(self,midframes:u32)->Option<u32>{interval_ticks(midframes,self.multiplier)}
 /// The recovered SlowModel producer rejects nonpositive input. Dependent
 /// models do not mutate the root selection; their reads resolve the owner.
 /// Returns the new effective mode/value only when the native setter runs.
 pub(crate) fn request(&mut self,mode:ClockMode,value:u32,dependent:bool)->Option<(ClockMode,u32)>{
  if dependent||value==0||value>i32::MAX as u32{return None}
  let slot=mode as usize;
  if value==1{
   self.values[slot]=None;
   if let Some((i,v))=self.values.iter().enumerate().rev().find_map(|(i,v)|v.map(|n|(i,n))){
    self.active=match i{2=>ClockMode::FromPerk,1=>ClockMode::FromRules,_=>ClockMode::Regular};
    self.multiplier=v;
   }else{self.active=ClockMode::Regular;self.multiplier=1;}
   Some((self.active,self.multiplier))
  }else{
   let apply=mode>=self.active;
   if apply{self.active=mode;self.multiplier=value;}
   self.values[slot]=Some(value);
   apply.then_some((self.active,self.multiplier))
  }
 }
}
#[cfg(test)]mod native_selector_tests{
 use super::*;
 #[test]fn rules_perk_precedence_and_restoration(){
  let mut c=NativeClockSelector::default();
  assert_eq!(c.request(ClockMode::FromRules,2,false),Some((ClockMode::FromRules,2)));
  assert_eq!(c.request(ClockMode::FromPerk,5,false),Some((ClockMode::FromPerk,5)));
  assert_eq!(c.request(ClockMode::FromRules,7,false),None);
  assert_eq!(c.interval(2),Some(15));assert_eq!(c.reciprocal(),0.2);
  assert_eq!(c.request(ClockMode::FromPerk,1,false),Some((ClockMode::FromRules,7)));
  assert_eq!(c.interval(2),Some(21));
  assert_eq!(c.request(ClockMode::FromRules,1,false),Some((ClockMode::Regular,1)));
  assert_eq!(c.interval(2),Some(3));
 }
 #[test]fn ignored_dependent_and_invalid_producer(){
  let mut c=NativeClockSelector::default();
  assert_eq!(c.request(ClockMode::FromPerk,10,true),None);
  assert_eq!(c.request(ClockMode::FromPerk,0,false),None);
  assert_eq!(c.request(ClockMode::FromPerk,u32::MAX,false),None);
  assert_eq!(c.active(),ClockMode::Regular);assert_eq!(c.multiplier(),1);
 }
 #[test]fn same_mode_replaces_and_no_modifier_product(){
  let mut c=NativeClockSelector::default();
  c.request(ClockMode::FromPerk,10,false);
  c.request(ClockMode::FromPerk,5,false);
  assert_eq!(c.multiplier(),5);assert_eq!(c.interval(2),Some(15));
  c.request(ClockMode::FromRules,2,false);
  c.request(ClockMode::FromRules,1,false);
  assert_eq!(c.multiplier(),5);
  c.request(ClockMode::FromPerk,1,false);
  assert_eq!(c.multiplier(),1);
 }
 #[test]fn lower_priority_saved_for_later(){
  let mut c=NativeClockSelector::default();
  c.request(ClockMode::FromPerk,500,false);
  c.request(ClockMode::FromRules,2,false);
  assert_eq!(c.interval(2),Some(1500));
  c.request(ClockMode::FromPerk,1,false);
  assert_eq!(c.interval(2),Some(6));
 }
}
/// The native generator takes three consecutive authored points, then
/// constructs midpoint(A,B), B, midpoint(B,C). Sample k=1..=N.
/// Keep operation order of the native f32 recurrence, not a linear lerp.
/// This pure kernel is not yet attached to the world-space transition graph.
pub(crate) fn quadratic_samples(a:[f32;3],b:[f32;3],c:[f32;3],n:u32)->Option<Vec<[f32;3]>>{
 if n==0||n>65536{return None}
 let n_f=n as f32;
 let inv=1.0_f32/n_f;
 let mut d=-inv/n_f;
 let dd=-d-d;
 let twice=inv+inv;
 let (mut w0,mut w1,mut w2)=(1.0_f32,0.0_f32,0.0_f32);
 let left=std::array::from_fn::<_,3,_>(|i|a[i]+(b[i]-a[i])*0.5);
 let right=std::array::from_fn::<_,3,_>(|i|b[i]+(c[i]-b[i])*0.5);
 let mut out=Vec::with_capacity(n as usize);
 for _ in 0..n{
  d+=dd;w0-=twice-d;w1+=twice-d-d;w2+=d;
  out.push(std::array::from_fn(|i| (left[i]*w0+b[i]*w1)+right[i]*w2));
 }
 Some(out)
}
#[cfg(test)]mod tests{
 use super::*;
 #[test]fn native_regular_interval(){
  assert_eq!(interval_ticks(0,1),Some(1));assert_eq!(interval_ticks(2,1),Some(3));
  assert_eq!(interval_ticks(2,2),Some(6));assert_eq!(interval_ticks(2,0),None);
  assert_eq!(interval_ticks(u32::MAX,1),None);
 }
 #[test]fn native_midpoint_quadratic_recurrence(){
  let a=[0.,0.,0.];let b=[2.,4.,8.];let c=[8.,12.,16.];
  let got=quadratic_samples(a,b,c,4).unwrap();
  for (k,p) in got.iter().enumerate(){
   let t=(k+1) as f32/4.;
   for i in 0..3{
    let l=(a[i]+b[i])*0.5;let r=(b[i]+c[i])*0.5;
    let expected=(1.-t)*(1.-t)*l+2.*t*(1.-t)*b[i]+t*t*r;
    assert!((p[i]-expected).abs()<0.00001);
   }
  }
  assert_eq!(got[3],[5.,8.,12.]);assert!(quadratic_samples(a,b,c,0).is_none());
 }
}
''',encoding="utf-8")
def edit(path,fn):
 p=R/path;s=p.read_text(encoding="utf-8");v=fn(s);assert v!=s,path;p.write_text(v,encoding="utf-8")
def rep(s,a,b):
 assert s.count(a)==1,(a[:120],s.count(a))
 return s.replace(a,b,1)
edit("src/lib.rs",lambda s:rep(s,"#[allow(dead_code)] mod original_ai_state;","#[allow(dead_code)] mod original_ai_state;\n#[allow(dead_code)] mod original_animation_playback;"))
def timing(s):
 s=rep(s,"//! Source move cadence. XML is in 60 Hz simulation ticks per authored pose\n//! (MidFrames), not render FPS.","//! Source move cadence. Verified regular native intervals use MidFrames + 1\n//! at fixed 60 Hz; unmatched and fractional records retain the legacy path.")
 s=rep(s,"fn move_locks()->",'''/// Match the exact XML identity before changing the regular playback interval.
 /// Keep authored coordinates, end window, and the unverified fallback unchanged.
 fn native_window(mut s:Spec,name:&str,clip:&str,len:usize)->Option<Window>{
  let exact=crate::original_ai_state::spec(name,clip)
   .or_else(||clip.strip_prefix("armed_").and_then(|c|crate::original_ai_state::spec(name,c)));
  if let Some(c)=exact.filter(|c|c.first_frame as usize==s.first_frame&&f64::from(c.midframes)==s.midframes){
   s.midframes=f64::from(crate::original_animation_playback::NativeClockSelector::default().interval(c.midframes as u32)?);
  }
  Window::from_spec(s,len)
 }
fn move_locks()->''')
 s=rep(s,"return Window::from_spec(spec_for(name,clip)?,len);","return native_window(spec_for(name,clip)?,name,clip,len);")
 s=rep(s,"return Window::from_spec(s.spec,len);","return match crate::physics::source_move(a){Some(name)=>native_window(s.spec,name,clip,len),None=>Window::from_spec(s.spec,len)};")
 s=rep(s," Window::from_spec(s,len)\n}\n#[derive(Clone,Copy,Debug)]pub(crate) struct Clock"," native_window(s,name,clip,len)\n}\n#[derive(Clone,Copy,Debug)]pub(crate) struct Clock")
 s+=r'''
#[cfg(test)]mod verified_native_playback_tests{
 use super::*;
 #[test]fn exact_source_window_uses_three_regular_steps(){
  let s=spec_for("MiddleHit","middle_hit").unwrap();
  let w=native_window(s,"MiddleHit","middle_hit",32).unwrap();
  assert_eq!(w.mid,3.);assert_eq!(w.first,2);
  let mut c=Clock::new(w);
  for _ in 0..3{c.advance(true);}
  assert_eq!(c.tick(),6);assert_eq!(c.pose_tick(false),6.);
  let fallback=native_window(s,"unverified_move","middle_hit",32).unwrap();
  assert_eq!(fallback.mid,2.);
 }
 #[test]fn swords_double_slash_uses_verified_regular_interval(){
  let s=spec_for("SwordsDoubleSlash","swords_double_slash").unwrap();
  let w=native_window(s,"SwordsDoubleSlash","swords_double_slash",128).unwrap();
  assert_eq!(w.mid,3.);assert_eq!(w.first,1);
 }
}
'''
 return s
edit("src/combat_timing.rs",timing)
# Count eligible exact matches without claiming that all are reachable in battle.
db=json.loads((R/"assets/data/combat_timing.json").read_text())
clock=json.loads((R/"assets/data/original_ai_animation_clock.json").read_text())
exact=sum(1 for k,v in db["moves"].items() if k in clock and v["first_frame"]==clock[k]["first_frame"] and v["midframes"]==clock[k]["midframes"])
report={"native_sha256":NATIVE_SHA,"verified_code_regions":len(REGIONS),"eligible_exact_move_records":exact,
 "native_clock_selector":{"modes":{"Regular":0,"FromRules":1,"FromPerk":2},"priority":"FromPerk > FromRules > Regular","value_one":"remove and select highest remaining mode or regular 1","storage":"one integer per mode","dependent_model":"mutation ignored; owner supplies value","native_setter":"integer and reciprocal","live_scope":"regular default only; runtime SlowModel action binding pending"},
 "regular_multiplier":1,"native_interval_ticks":"(MidFrames + 1) * multiplier",
 "native_caller_path":["ModelContainer.FixedUpdate 0x3260c6c","ModelContainer.NAKIMBDKMKM 0x325e1a8","HPDIKFPFIEI.NAKIMBDKMKM 0x33a1e38","FOEDLNHCMNF.NAKIMBDKMKM 0x348199c"],
 "native_quadratic_kernel":"verified midpoint-based f32 recurrence; pure Rust, not wired to rendered geometry",
 "live_change":"exact integer move identity, regular baseline clock; authored coordinate windows preserved",
 "limitations":["Native initial/terminal transition and spline integration not yet exact","FromRules/FromPerk selector ported as a verified pure Rust kernel; runtime action start/end, owner propagation and buffer/event synchronization not yet bound; existing status clocks retained","Unknown and fractional XML timing left unchanged","Dedicated cast, ranged, throws, boss pair and ragdoll clocks remain unchanged","Device comparison and CI results pending"]}
(R/"analysis/native_animation_playback_report.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
print("Verified regular native playback interval:",exact,"matching move records; fixed 60 Hz, explicit fallback retained")
