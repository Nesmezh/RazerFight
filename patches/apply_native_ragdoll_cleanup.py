#!/usr/bin/env python3
"""Remove reconstructed self-contact from Ragdoll where the original solver
has no pairwise self-collision pass. Keep the 13 XML body colliders for their
source collision consumers. Do not invent a replacement self-collision model.
Also bypass reconstructed recovery stabilization and kinematic body projection
for the verified native Ragdoll mode.
"""
import json,hashlib,xml.etree.ElementTree as ET
from pathlib import Path
R=Path(".").resolve()
macro=json.loads((R/"analysis/native_ragdoll_macro_arena_report.json").read_text())
assert macro["direct_region_verification"] is True
assert macro["standard_link_total"]==193
assert macro["macro_endpoint_links"]==22
assert macro["arena_count"]==96 and macro["render_catalog_matched"]==96
xml=R/"source_data/equipment/mdl_skeleton.xml"
raw=xml.read_bytes()
assert hashlib.sha256(raw).hexdigest()=="c8e77fd9b5d3808b1c730d2f9d65e49c40470e5bbcf1af8f745d6c30a88e78fc"
root=ET.parse(xml).getroot()
nodes=list(root.find("Nodes"));links=list(root.find("Edges"))
colliders=[e for e in links if e.get("Type")=="Edge" and e.get("Collisible")=="1"]
assert len(nodes)==67 and len(links)==193 and len(colliders)==13
assert sum(e.get("Type")=="Muscle" for e in links)==70
assert not any(k.lower() in ("selfcollision","selfcontact","self_collide") for e in nodes+links for k in e.attrib)
def edit(path,fn):
 p=R/path;s=p.read_text(encoding="utf-8");v=fn(s);assert v!=s,path;p.write_text(v,encoding="utf-8")
def rep(s,a,b):
 n=s.count(a)
 if n!=1:raise RuntimeError(f"Expected one anchor, found {n}: {a[:140]!r}")
 return s.replace(a,b,1)
def clean_ragdoll(s):
 s=rep(s,"release_age:u32, self_pairs:Vec<SelfPair>, native_physical:bool, native_bounds:Option<[f32;2]>,",
           "release_age:u32, native_physical:bool, native_bounds:Option<[f32;2]>,")
 s=rep(s,"        let self_pairs=self_pairs(&points);\n","")
 s=rep(s,"release_age:0,self_pairs,native_physical:false,native_bounds:None}",
           "release_age:0,native_physical:false,native_bounds:None}")
 start=s.index("#[derive(Clone,Copy,Debug)]struct SelfPair")
 end=s.index("/// Exact X/Y from the existing interpolated render pose",start)
 s=s[:start]+s[end:]
 old="fn shapes()->&'static [Shape]{static S:OnceLock<Vec<Shape>>=OnceLock::new();S.get_or_init(||{let mut s:Vec<_>=data().colliders.iter().map(|c|Shape{a:c.a,b:c.b,m1:c.margin1,m2:c.margin2,r:c.radius}).collect();for (a,b,r) in [(2,4,5.),(4,6,4.),(6,8,3.),(3,5,5.),(5,7,4.),(7,9,3.)]{s.push(Shape{a,b,m1:0.1,m2:0.1,r});}s})}"
 new="fn shapes()->&'static [Shape]{static S:OnceLock<Vec<Shape>>=OnceLock::new();S.get_or_init(||data().colliders.iter().map(|c|Shape{a:c.a,b:c.b,m1:c.margin1,m2:c.margin2,r:c.radius}).collect())}"
 s=rep(s,old,new)
 s=rep(s,"            let sweep_start=self.points;\n","")
 s=rep(s,"self_contacts(&mut self.points,&sweep_start,&mut self.self_pairs,release);","")
 s=rep(s,"    let mut pairs=self_pairs(from);let target_pairs=self_pairs(to);for (a,b) in pairs.iter_mut().zip(target_pairs){a.radius=a.radius+(b.radius-a.radius)*w;a.maximum=a.radius;}\n","")
 s=rep(s,"        self_contacts(p,from,&mut pairs,envelope);\n","")
 start=s.index("    #[test]fn self_contact_resolves_crossed_limbs()")
 end=s.index("    #[test]fn source_rig()",start)
 s=s[:start]+"    #[test]fn source_body_capsules_are_exact(){let p=original_stance(0.,1.);assert_eq!(data().colliders.len(),13);assert_eq!(body_capsules(&p).len(),13);}\n"+s[end:]
 if "self_contacts(" in s or "SelfPair" in s or "self_pairs(" in s:raise RuntimeError("Reconstructed self-contact symbols remain in ragdoll.rs")
 return s
edit("src/ragdoll.rs",clean_ragdoll)
def clean_physics(s):
 s=rep(s,"planned_event:Option<(&'static str,Move,&'static str,u32,i32)>, physical_arena:Option<[f32;2]>, pub elevation",
           "planned_event:Option<(&'static str,Move,&'static str,u32,i32)>, physical_arena:Option<[f32;2]>, native_recovery:bool, pub elevation")
 s=rep(s,"if blend.recovery{ragdoll::stabilize_recovery(&mut p,&blend.from,&target,blend.progress());}",
           "if blend.recovery&&!a.motion.native_recovery{ragdoll::stabilize_recovery(&mut p,&blend.from,&target,blend.progress());}")
 s=rep(s,"if state.blend.as_ref().is_some_and(Blend::done){state.blend=None;}",
           "if state.blend.as_ref().is_some_and(Blend::done){state.blend=None;state.native_recovery=false;}")
 s=rep(s," if let Some(r)=&mut a.motion.ragdoll {r.kick(point,vector,0.);return true;}\n let world=current_world(a,lib);",
           " if let Some(r)=&mut a.motion.ragdoll {r.kick(point,vector,0.);return true;}\n a.motion.native_recovery=false;\n let world=current_world(a,lib);")
 s=rep(s,"fn recover(a:&mut Actor,lib:&Library,r:ragdoll::Ragdoll,first_half:bool){\n let back=r.back();",
           "fn recover(a:&mut Actor,lib:&Library,r:ragdoll::Ragdoll,first_half:bool){\n let native_recovery=r.native_physical();let back=r.back();")
 s=rep(s,"let mut blend=crate::transition::Blend::new(from,velocity,duration,true,target_x-a.x);blend.end_velocity=crate::transition::velocity(&goal,&next);a.motion.blend=Some(blend);",
           "let mut blend=crate::transition::Blend::new(from,velocity,duration,true,target_x-a.x);blend.end_velocity=crate::transition::velocity(&goal,&next);a.motion.blend=Some(blend);a.motion.native_recovery=native_recovery;")
 # Both original overlay entry paths (legacy start and native edge impact)
 # install a new Ragdoll. Reset recovery state in both, without changing physics.
 old="a.motion.ragdoll=Some(r);a.motion.blend=None;true"
 if s.count(old)!=2:raise RuntimeError(f"Expected 2 Ragdoll entry sites, got {s.count(old)}")
 s=s.replace(old,"a.motion.native_recovery=false;a.motion.ragdoll=Some(r);a.motion.blend=None;true")
 # The two original sites are symmetric but use different actor identifiers.
 for actor in ("a","b"):
  old=f"if let Some(r)=&mut {actor}.motion.ragdoll{{r.collide_kinematic(&contacts);{actor}.x=r.x();}}"
  new=f"if let Some(r)=&mut {actor}.motion.ragdoll{{if !r.native_physical(){{r.collide_kinematic(&contacts);}}{actor}.x=r.x();}}"
  s=rep(s,old,new)
 if s.count("r.collide_kinematic(&contacts);")!=2:raise RuntimeError("Unexpected additional kinematic collision site")
 if "blend.recovery{ragdoll::stabilize_recovery" in s:raise RuntimeError("Native recovery can still invoke reconstructed stabilizer")
 return s
edit("src/physics.rs",clean_physics)
rag=(R/"src/ragdoll.rs").read_text(encoding="utf-8")
phy=(R/"src/physics.rs").read_text(encoding="utf-8")
assert "self_contacts(" not in rag and "SelfPair" not in rag and "self_pairs(" not in rag
assert "native_recovery:bool" in phy and "blend.recovery&&!a.motion.native_recovery" in phy
assert phy.count("if !r.native_physical(){r.collide_kinematic(&contacts);}")==2
for actor in ("a","b"):
 assert phy.count(f"if let Some(r)=&mut {actor}.motion.ragdoll{{if !r.native_physical(){{r.collide_kinematic(&contacts);}}{actor}.x=r.x();}}")==1
report={
 "native_sha256":macro["native_sha256"],
 "native_solver":"MBDELIBDHAH.IHIBOJEPGNH at 0x31fb7f8; exact source hash locked by preceding macro audit",
 "source_xml":{"nodes":len(nodes),"links":len(links),"muscles":70,"collidable_body_edges":len(colliders),"self_collision_attributes":0},
 "self_collision_finding":"No pairwise self-collision pass or self-collision configuration was found in the recovered standard Ragdoll solver/XML. The 13 Collisible edges are the original body collision shapes; they are not a self-contact pair list.",
 "changes":["Removed reconstructed SelfPair/self_pairs/self_contacts from Ragdoll step and recovery stabilization","Removed six guessed arm capsules; body_capsules now exposes only the 13 source XML colliders for equipment/body contact","Native Ragdoll recovery bypasses reconstructed stabilize_recovery projection","Native Ragdoll bypasses reconstructed collide_kinematic projection against the other fighter"],
 "verified_native_scope":{"source_links":193,"macro_links":22,"arenas":96,"arena_catalog_matches":96,"native_self_contact_calls":0},
 "limitations":["No native self-collision routine was found in the recovered solver; none was invented","The legacy Ragdoll solver remains for unsupported hit paths and special rigs","Fall/lying/sleep/recovery state transitions and equipment impulse producers still require separate native recovery","No on-device trajectory comparison has been performed","CI pending"]
}
(R/"analysis/native_ragdoll_cleanup_report.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
print("Ragdoll cleanup: removed reconstructed self-contact; retained 13 source colliders; native recovery/kinematic projections bypassed")
