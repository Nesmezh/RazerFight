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
# The archived IL2CPP metadata and verified fixed-update call chain
# identify MBDELIBDHAH.NAKIMBDKMKM at 0x354aae0 and its actual solver
# IHIBOJEPGNH at 0x354ac04. 0x31fb7f8 is an XML-loader method.
impulse=json.loads((R/"analysis/native_ragdoll_impulse_report.json").read_text())
constraints=json.loads((R/"analysis/native_ragdoll_constraints_report.json").read_text())
assert impulse["native_sha256"]==constraints["native_sha256"]==macro["native_sha256"]
def region_hash(report,va):
 matches=[x["sha256"] for x in report["native_regions"] if int(x["va"],16)==va]
 assert len(matches)==1,hex(va)
 return matches[0]
assert region_hash(impulse,0x354aae0)=="4de1fcd1d1ee94e044851a9f34867985ff5b0adedc72a2cd80143b742bcbb64e"
assert all(region_hash(report,0x354ac04)=="ac61e5cbd5071c2c76778afb8235f7dee690d1865c12c1a048aadbeb8ecb07a5"
           for report in (impulse,constraints,macro))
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
 s=rep(s,"// Original 13 body capsules, plus conservative reconstructed arm capsules for self-contact only.",
           "// Exactly the 13 original Collisible body edges; not a self-contact pair list.")
 s=rep(s,"            let sweep_start=self.points;\n","")
 s=rep(s,"self_contacts(&mut self.points,&sweep_start,&mut self.self_pairs,release);","")
 s=rep(s,"    let mut pairs=self_pairs(from);let target_pairs=self_pairs(to);for (a,b) in pairs.iter_mut().zip(target_pairs){a.radius=a.radius+(b.radius-a.radius)*w;a.maximum=a.radius;}\n","")
 s=rep(s,"        self_contacts(p,from,&mut pairs,envelope);\n","")
 start=s.index("    #[test]fn self_contact_resolves_crossed_limbs()")
 end=s.index("    #[test]fn source_rig()",start)
 s=s[:start]+r"""    #[test]fn source_body_capsules_are_exact(){
        let p=original_stance(0.,1.);
        let source=crate::original_edge_contact::body();
        let capsules=body_capsules(&p);
        assert_eq!(source.len(),13);
        assert_eq!(data().colliders.len(),source.len());
        assert_eq!(capsules.len(),source.len());
        for (i,e) in source.iter().enumerate(){
            let c=&data().colliders[i];
            assert_eq!((c.a,c.b,c.radius,c.margin1,c.margin2),(e.a,e.b,e.radius,e.margin1,e.margin2));
            assert_eq!(capsules[i].radius,e.radius);
            assert_eq!(capsules[i].a,p[e.a].lerp(p[e.b],e.margin1));
            assert_eq!(capsules[i].b,p[e.b].lerp(p[e.a],e.margin2));
        }
    }
    #[test]fn coincident_body_edges_are_geometry_not_a_self_contact_solver(){
        // The geometry query must not invent a separating impulse or drop an edge.
        let p=[Vec3::ZERO;N];
        let before=p;
        let capsules=body_capsules(&p);
        assert_eq!(capsules.len(),13);
        assert!(capsules.iter().all(|c|c.a==Vec3::ZERO&&c.b==Vec3::ZERO));
        assert_eq!(p,before);
    }
"""+s[end:]
 if "self_contacts(" in s or "SelfPair" in s or "self_pairs(" in s:raise RuntimeError("Reconstructed self-contact symbols remain in ragdoll.rs")
 return s
edit("src/ragdoll.rs",clean_ragdoll)
def clean_physics(s):
 s=rep(s,"planned_event:Option<(&'static str,Move,&'static str,u32,i32)>, physical_arena:Option<[f32;2]>, pub elevation",
           "planned_event:Option<(&'static str,Move,&'static str,u32,i32)>, physical_arena:Option<[f32;2]>, native_recovery:bool, pub elevation")
 s=rep(s,"if blend.recovery{ragdoll::stabilize_recovery(&mut p,&blend.from,&target,blend.progress());}",
           "if blend.recovery&&!state.native_recovery{ragdoll::stabilize_recovery(&mut p,&blend.from,&target,blend.progress());}")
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
assert "native_recovery:bool" in phy and "blend.recovery&&!state.native_recovery" in phy
assert phy.count("if !r.native_physical(){r.collide_kinematic(&contacts);}")==2
for actor in ("a","b"):
 assert phy.count(f"if let Some(r)=&mut {actor}.motion.ragdoll{{if !r.native_physical(){{r.collide_kinematic(&contacts);}}{actor}.x=r.x();}}")==1
report={
 "native_sha256":macro["native_sha256"],
 "native_solver":"MBDELIBDHAH.IHIBOJEPGNH at 0x354ac04; exact region SHA-256 checked against the three native reports",
 "native_fixed_update":"MBDELIBDHAH.NAKIMBDKMKM at 0x354aae0 calls 0x354ab10 then 0x354ac04",
 "metadata_correction":{"0x31fb7f8":"KMGJMADMHKN.BBANBPGGFHP (XML loader), not the solver"},
 "evidence_artifacts":["original-native-animation-audit / dump/dump.cs and report/full_clock_disassembly.txt","exact-original-physics-evidence / native_physics_calls.json"],
 "source_xml":{"nodes":len(nodes),"links":len(links),"muscles":70,"collidable_body_edges":len(colliders),"self_collision_attributes":0},
 "self_collision_finding":"No pairwise self-collision pass or self-collision configuration was found in the recovered standard Ragdoll solver/XML. The 13 Collisible edges are the original body collision shapes; they are not a self-contact pair list.",
 "changes":["Removed reconstructed SelfPair/self_pairs/self_contacts from Ragdoll step and recovery stabilization","Removed six guessed arm capsules; body_capsules now exposes only the 13 source XML colliders for equipment/body contact","Native Ragdoll recovery bypasses reconstructed stabilize_recovery projection","Native Ragdoll bypasses reconstructed collide_kinematic projection against the other fighter"],
 "verified_native_scope":{"source_links":193,"macro_links":22,"arenas":96,"arena_catalog_matches":96,"additional_pairwise_self_contact_pass_confirmed":False},
 "limitations":["No additional pairwise self-collision pass is established by the recovered solver and metadata; indirect calls and separate controllers are not exhaustively audited; none was invented","The legacy Ragdoll solver remains for unsupported hit paths and special rigs","Fall/lying/sleep/recovery state transitions and equipment impulse producers still require separate native recovery","No on-device trajectory comparison has been performed","CI pending"]
}
(R/"analysis/native_ragdoll_cleanup_report.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
print("Ragdoll cleanup: removed reconstructed self-contact; retained 13 source colliders; native recovery/kinematic projections bypassed")
