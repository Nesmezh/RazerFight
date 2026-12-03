#!/usr/bin/env python3
"""Recovered ground/wall response and the common Edge/Muscle solve list.

The original MBDELIBDHAH solver performs endpoint constraints before each
link. This overlay replaces the corresponding hybrid Ragdoll operations,
but does not invent the native arena extent or a native self-contact solver.
"""
import json,os,struct,hashlib,zipfile,xml.etree.ElementTree as ET
from pathlib import Path
R=Path(os.environ.get("PROJECT_DIR",".")).resolve()
SHA="989303f321fc6abfc8dc4e7a15fb348b5038adc2a042b93aa7f7d36de98ed4d9"
def sha(b):return hashlib.sha256(b).hexdigest()
identity=json.loads((R/"analysis/original_ai_native_identity.json").read_text())
assert identity["release_native_sha256"]==SHA
regions=[
 (0x31fb7f8,0x990,"db169663189f23ce420ec55708082890602348ddde98e248a7899cc2c3500170"),
 (0x354ada4,0xa8,"9c7aa9f867679889ba54caec0ae2f7fe82c2a1c9e3fa1cc7b3a680412029eacc"),
 (0x354b308,0x68,"154c8143b17e632a251cc6c627b9a7d8aab3bcec410bd352d4cf53a0dad2de0f"),
 (0x354ae5c,0x7c,"4fb31eb75b2225c35f009a5c4875a9176f68b1a90a7bb6cd0c3d36f100fbcc0f"),
 (0x354ac04,0x1a0,"ac61e5cbd5071c2c76778afb8235f7dee690d1865c12c1a048aadbeb8ecb07a5"),
 (0x31b563c,0x184,"6563714b4137cf1c7b4587641ce4243292832f9f670d7bae30624e416215a37a"),
 (0x32b7abc,0x1c,"35f0a7bf52240093f1e3c7cca5fdd76a3a438afb890e5aa55378641ab0d61fea"),
 (0x33a1e38,0x2c0,"1111c20a51719d1e5b18c8df3b01e3239a847649c4e1c201d250ad1f1ad04f1e"),
 (0x32b8228,0xac,"8fcfd62e05af7419e278a28603e9309d2c558bc80dfb03e5810c0f4530c0af6b"),
 (0x32b5e74,0x16c,"c8be572901f30009ebef385be7ecf954daa6519a58dbe185873ed7b9867cd386"),
 (0x3321304,0x30,"94ec3d9f68062095ef2d0d0e8863a746cf4bcdf1d2feee4d776d753be4480121"),
]
p=Path(os.environ["RF_ORIGINAL_APK"])
if p.is_dir():
 apks=list(p.glob("*.apk"));p=apks[0] if len(apks)==1 else p
direct=False
if p.is_file() and p.suffix.lower()==".apk":
 with zipfile.ZipFile(p) as z:elf=z.read("lib/arm64-v8a/libil2cpp.so")
 assert sha(elf)==SHA
 ph=struct.unpack_from("<Q",elf,32)[0];es,ct=struct.unpack_from("<HH",elf,54)
 def read(a,n):
  for i in range(ct):
   k,fl,o,v,_,fs,_,_=struct.unpack_from("<IIQQQQQQ",elf,ph+i*es)
   if k==1 and v<=a and a+n<=v+fs:return elf[o+a-v:o+a-v+n]
  raise ValueError(hex(a))
 for a,n,h in regions:assert sha(read(a,n))==h,hex(a)
 # Parser strings Edge, Muscle, Collisible; both types share the list append.
 for va,t in [(0x40ca220,0x4209dd8),(0x40ca1e8,0x4210e98),(0x40ca228,0x4207a28)]:
  assert struct.unpack("<Q",read(va,8))[0]==t
 assert struct.unpack("<I",read(0x31fe544,4))[0]==0x3902aaa8 # Collisible -> node+0xaa
 direct=True
 del elf
sk=R/"source_data/equipment/mdl_skeleton.xml"
assert sha(sk.read_bytes())=="c8e77fd9b5d3808b1c730d2f9d65e49c40470e5bbcf1af8f745d6c30a88e78fc"
root=ET.parse(sk).getroot()
names=[e.tag for e in root.find("Nodes")]
rig=json.loads((R/"assets/equipment/ragdoll.json").read_text())
assert names==[e["name"] for e in rig["nodes"]]
natives=json.loads((R/"assets/data/original_ragdoll_nodes.json").read_text())
independent=set(natives["independent"])
source_order=[]
edge_index={e["name"]:i for i,e in enumerate(rig["edges"])}
muscle_index={e["name"]:i+len(rig["edges"]) for i,e in enumerate(rig["muscles"])}
for e in root.find("Edges"):
 kind=e.get("Type")
 if kind not in ("Edge","Muscle"):continue
 a,b=names.index(e.get("End1")),names.index(e.get("End2"))
 length=float(e.get("Length"))
 slot=(edge_index if kind=="Edge" else muscle_index)[e.tag]
 old=(rig["edges"]+rig["muscles"])[slot]
 assert (old["a"],old["b"],old["length"])==(a,b,length)
 source_order.append(dict(name=e.tag,kind=kind,slot=slot,a=a,b=b,length=length,direct=a in independent and b in independent))
assert len(source_order)==193 and len({e["slot"] for e in source_order})==193
assert sum(e["kind"]=="Muscle" and e["direct"] for e in source_order)==70
assert sum(e["kind"]=="Edge" and e["direct"] for e in source_order)==101
assert sum(not e["direct"] for e in source_order)==22
assert all(e["length"]>0 for e in source_order)
(R/"assets/data/original_ragdoll_link_order.json").write_text(json.dumps(source_order,separators=(",",":")),encoding="utf-8")
(R/"src/original_node_boundary.rs").write_text(r'''//! MBDELIBDHAH.FLMHCAGPPPP (0x354ada4) and AFIBOFCNHLD (0x354b308).
//! Coordinates here use Bevy's up-positive Y. Original uses down-positive.
use bevy::prelude::*;
use serde::Deserialize;
use std::sync::OnceLock;
#[derive(Clone,Debug,Deserialize)]
pub(crate) struct Link{pub name:String,pub kind:String,pub slot:usize,pub a:usize,pub b:usize,pub length:f32,pub direct:bool}
pub(crate) fn links()->&'static [Link]{
 static DB:OnceLock<Vec<Link>>=OnceLock::new();
 DB.get_or_init(||serde_json::from_str(include_str!("../assets/data/original_ragdoll_link_order.json")).expect("original ordered links"))
}
/// Floor contact only for node+0xaa, when the wall bounds differ.
/// Native code resets X,Z to prior position and Y to zero; then restores
/// the part of horizontal displacement exceeding friction*penetration.
/// It does not modify previous, and does not apply a global damping factor.
pub(crate) fn boundary(mut current:Vec3,previous:Vec3,collisible:bool,left:f32,right:f32,friction:f32)->Vec3{
 if left==right{return current}
 if current.y<=0.&&collisible{
  let dx=current.x-previous.x;
  let dz=current.z-previous.z;
  let threshold=(-current.y)*friction;
  let ds=dx*dx+dz*dz;
  current=Vec3::new(previous.x,0.,previous.z);
  if threshold*threshold<ds{
   let f=1.-threshold/ds.sqrt();
   current.x+=dx*f;
   current.z+=dz*f;
  }
 }
 // The wall check is independent of the Collisible flag.
 if current.x<left{current.x=left;}else if current.x>right{current.x=right;}
 current
}
#[cfg(test)]mod tests{
 use super::*;
 #[test]fn source_muscle_and_edge_order(){
  let l=links();assert_eq!(l.len(),193);
  assert_eq!(l.iter().filter(|x|x.kind=="Muscle"&&x.direct).count(),70);
  assert_eq!(l.iter().filter(|x|x.kind=="Edge"&&x.direct).count(),101);
  assert_eq!(l.iter().filter(|x|!x.direct).count(),22);
  assert!(l.iter().any(|x|x.name=="EToeC_1"&&x.direct));
 }
 #[test]fn floor_uses_penetration_not_constant_damping(){
  let prev=Vec3::ZERO;
  assert!(boundary(Vec3::new(6.,-5.,8.),prev,true,-100.,100.,0.2).distance(Vec3::new(5.4,0.,7.2))<1e-5);
  assert_eq!(boundary(Vec3::new(0.1,-5.,0.),prev,true,-100.,100.,0.2),Vec3::ZERO);
  assert_eq!(boundary(Vec3::new(3.,1.,4.),prev,true,-100.,100.,0.2),Vec3::new(3.,1.,4.));
 }
 #[test]fn wall_and_floor_are_separate_native_checks(){
  let p=Vec3::new(12.,-2.,4.);
  assert_eq!(boundary(p,Vec3::ZERO,false,-10.,10.,0.2),Vec3::new(10.,-2.,4.));
  assert_eq!(boundary(p,Vec3::ZERO,true,0.,0.,0.2),p);
  assert_eq!(boundary(Vec3::new(-12.,2.,4.),Vec3::ZERO,true,-10.,10.,0.2),Vec3::new(-10.,2.,4.));
 }
}
''',encoding="utf-8")
def edit(path,fn):
 p=R/path;s=p.read_text(encoding="utf-8");v=fn(s);assert v!=s,path;p.write_text(v,encoding="utf-8")
def rep(s,a,b):
 assert s.count(a)==1,(a[:120],s.count(a))
 return s.replace(a,b,1)
edit("src/lib.rs",lambda s:rep(s,"mod original_physical_solver;","mod original_physical_solver;\nmod original_node_boundary;"))
def rag(s):
 a=s.index("            let mut floor=[false;N];let mut walls=[false;N];\n            let links=native::links();")
 b=s.index("            derived(&mut self.points);derived(&mut self.previous);",a)
 # The source main loop scans the single edge/muscle list twice in source
 # order. For physical endpoints, floor and wall correction precede each
 # link; derived endpoints keep the pre-existing fallback until their
 # native active/mass semantics are established.
 s=s[:a]+r'''            // MBDELIBDHAH iterates one original list of Edge and Muscle.
            // Runtime location bounds are not decoded yet: use the existing
            // arena extent as an explicit adapter, not an original constant.
            for _ in 0..d.params.iterations{
                for l in crate::original_node_boundary::links(){
                    for i in [l.a,l.b]{
                        if r.inv[i]>0.{
                            self.points[i]=crate::original_node_boundary::boundary(self.points[i],full_previous[i],native::nodes()[i].collisible,-WALL,WALL,d.params.friction);
                        }
                    }
                    if l.direct{
                        if let Some([a,b])=native::constrain(self.points[l.a],self.points[l.b],native::nodes()[l.a].mass,native::nodes()[l.b].mass,l.length,true,true){
                            self.points[l.a]=a;self.points[l.b]=b;
                        }
                    }else{
                        let c=&r.constraints[l.slot];
                        solve_constraint(&mut self.points,c,self.release_lengths[l.slot],1.);
                    }
                }
                derived(&mut self.points);
                // No self-contact call exists inside the recovered native
                // edge loop. Keep the port's explicit self-collision feature
                // separately until the rest of the native call graph is known.
                self_contacts(&mut self.points,&sweep_start,&mut self.self_pairs,1.);
            }
            // Native boundary handling never overwrites the prior positions.
            for &i in native::independent(){
                self.previous[i]=self.points[i]-(self.points[i]-full_previous[i])/SUBSTEPS as f32;
            }
'''+s[b:]
 return s
edit("src/ragdoll.rs",rag)
report={"native_sha256":SHA,"direct_region_verification":direct,
 "native_regions":[{"va":hex(a),"length":hex(n),"sha256":h} for a,n,h in regions],
 "xml_link_count":len(source_order),"direct_edge_count":101,"direct_muscle_count":70,"derived_edge_fallback_count":22,
 "native_parser":"KMGJMADMHKN.BBANBPGGFHP creates CNODCLEKBPA for Edge and Muscle; both append to KDOJPBAAEMP list at 0x31fbfc4; no Tension/MinLength/MaxLength lookup in this method",
 "native_order":"MBDELIBDHAH.IHIBOJEPGNH: active mask, iterate source list for configured IterativeProcess passes, boundary per active endpoint before IPEOKGBFEKL",
 "ground":"if native Y>=0 and collisible flag+0xaa and left!=right, reset to prior X/Z, zero Y, retain max(0, horizontal distance-friction*depth) along horizontal delta; previous unchanged",
 "wall":"clamp X to provided left/right when unequal, independent of node collision flag",
 "live":"existing guarded native physical hit mode; 171 direct links use common source length correction in XML order; replace old per-pass radius boundary and post-pass speed friction in this path",
 "limitations":["22 links with derived endpoints use legacy projection, native active flags and derived-node mass not fully mapped","Port arena extent WALL is retained as adapter; per-arena native bound producers unresolved","No self-contact call inside recovered MBDELIBDHAH edge loop; global self-collision behavior not established, retain prior self-contact separately","Special rigs, blocked hits, equipment solver and non-native fall path unchanged; device trace and new tests pending"]}
(R/"analysis/native_ragdoll_constraints_report.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
print("Native Ragdoll ordered links: 101 physical edges + 70 muscles; native ground/wall equations; 22 derived links and self-contact fallback retained")
