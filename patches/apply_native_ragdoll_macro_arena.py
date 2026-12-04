#!/usr/bin/env python3
"""Native macro endpoints, ordered post-solver macro update, source arena extents.

For the previously guarded standard physical-hit mode only, replace the
remaining derived-endpoint projection by the native inactive endpoint rule.
The source constraint solver has no internal synthetic capsule-pair pass.
This does not prove that no other native controller implements self-contact.
"""
import json,os,struct,hashlib,zipfile,xml.etree.ElementTree as ET
from pathlib import Path
R=Path(os.environ.get("PROJECT_DIR",".")).resolve()
SHA="989303f321fc6abfc8dc4e7a15fb348b5038adc2a042b93aa7f7d36de98ed4d9"
def sha(b):return hashlib.sha256(b).hexdigest()
identity=json.loads((R/"analysis/original_ai_native_identity.json").read_text())
assert identity["release_native_sha256"]==SHA
regions=[
(0x3320724,0x7c,"246b45c6ec1beda295e906e5e0a8b5288bd8fc9c531f6245a991356f04f6e983"),
(0x3326234,0x108,"168df31833684c8e6b633bd48989c57a4607ac483c8f2e8ff9df14fd90402e51"),
(0x33264a0,0x120,"7d2f486a2cac7c3593484834f78c6f446540438a7078d7e2293f2cd9bb49b6a6"),
(0x32b8228,0xac,"8fcfd62e05af7419e278a28603e9309d2c558bc80dfb03e5810c0f4530c0af6b"),
(0x32b5e74,0x16c,"c8be572901f30009ebef385be7ecf954daa6519a58dbe185873ed7b9867cd386"),
(0x354ac04,0x1a0,"ac61e5cbd5071c2c76778afb8235f7dee690d1865c12c1a048aadbeb8ecb07a5"),
(0x31b563c,0x184,"6563714b4137cf1c7b4587641ce4243292832f9f670d7bae30624e416215a37a"),
(0x31fe38c,0xbc,"8fd93435725e0776af2c6979a635c00aaa2f6b4d6d296619939b9b26f1b7aefb"),
(0x3130a34,0x38,"cd57c684c0e8838d835a763c7318d3b18ebe556a6762850c3cdf4d9d20e7006e"),
(0x3130b38,0x3c,"c7afae8a4b2eb03627976658c0d9d213c34cea3db40d936f758f1248b35ad688"),
(0x34e5c58,0x40,"2325b39aaeb231865f008d2dd7aa51b2b67823e3d222fcb3c0ec92beca04ac42"),
(0x33a84c0,0x74,"812161ae772ee814e24ef70d57b8346f917c8f3179fdaa9198697a719ca6ae31"),
(0x33a1f28,0x38,"07e9694f85be9f0254a911d343a4be2bf240b627999a09d1cc6333bbc789ae4"),
(0x33c96ac,0x78,"252131f1f41cbea0eaf64b690f0a528f1b741b0156288353d30d7d32a452ffa7"),
(0x33c4278,0x78,"307f427dba33d0d27ddd754dcc694434f7a1c54451361a411abf5d89d1b616d7"),
(0x354aed8,0x8,"1e80c09d4734c3e7e28f1c156e8edb76f6d89a47c1bf5783e4516c49edf57760"),
]
# Exact SHA for the fixed-update sequence (solver -> COM -> macro).
regions[12]=(0x33a1f28,0x38,"07e9694f85be9f0254a911d343a4be2bf240b627999a09da1cc6333bbc789ae4")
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
 for va,target in [(0x40c3708,0x421be68),(0x40c3598,0x421c170),(0x40ca370,0x4200000)]:
  if va==0x40ca370:continue
  assert struct.unpack("<Q",read(va,8))[0]==target,hex(va)
 direct=True
 del elf
sk=R/"source_data/equipment/mdl_skeleton.xml"
assert sha(sk.read_bytes())=="c8e77fd9b5d3808b1c730d2f9d65e49c40470e5bbcf1af8f745d6c30a88e78fc"
root=ET.parse(sk).getroot()
rig=json.loads((R/"assets/equipment/ragdoll.json").read_text())
names=[e.tag for e in root.find("Nodes")]
assert names==[e["name"] for e in rig["nodes"]]
macro={i for i,n in enumerate(rig["nodes"]) if n["kind"]=="MacroNode"}
assert len(macro)==12
links=json.loads((R/"assets/data/original_ragdoll_link_order.json").read_text())
remaining=[e for e in links if not e["direct"]]
assert len(remaining)==22
assert all(e["a"] in macro or e["b"] in macro for e in remaining)
both=[e for e in remaining if e["a"] in macro and e["b"] in macro]
assert len(both)==6
# Source arena root parser Wall -> +0x3c, Width -> +0x40.
# Battle constructor sets native left=Wall, right=Width-Wall.
# Port's existing centre-based world X needs only a translation.
arenas={};invalid=[]
for p in sorted((R/"source_data/config/locations").glob("*/*_params.xml")):
 try:r=ET.parse(p).getroot()
 except ET.ParseError:invalid.append(str(p.relative_to(R)));continue
 try:wall=float(r.attrib["Wall"]);width=float(r.attrib["Width"])
 except (KeyError,ValueError):invalid.append(str(p.relative_to(R)));continue
 if not (0<=wall<width/2):invalid.append(str(p.relative_to(R)));continue
 key=p.parent.name
 assert key not in arenas
 arenas[key]={"wall":wall,"width":width,"floor":r.get("Floor"),"source":str(p.relative_to(R)),"sha256":sha(p.read_bytes())}
assert len(arenas)>50 and arenas["dojo"]["wall"]==300 and arenas["dojo"]["width"]==1960
assert arenas["bamboo_grove"]["wall"]==200 and arenas["bamboo_grove"]["width"]==1936
live=json.loads((R/"assets/data/live_arenas.json").read_text())
for key,v in arenas.items():
 if key in live:
  assert float(live[key]["width"])==v["width"] and float(live[key]["wall"])==v["wall"],key
(R/"assets/data/original_physical_arenas.json").write_text(json.dumps(arenas,separators=(",",":")),encoding="utf-8")
(R/"src/original_physical_arena.rs").write_text(r'''//! Native battle arena bounds; translate from original left-origin X into
//! the port's existing centred world. No change to special camera limits.
use serde::Deserialize;
use std::{collections::BTreeMap,sync::OnceLock};
#[derive(Deserialize)]struct Arena{width:f32,wall:f32}
fn db()->&'static BTreeMap<String,Arena>{
 static DB:OnceLock<BTreeMap<String,Arena>>=OnceLock::new();
 DB.get_or_init(||serde_json::from_str(include_str!("../assets/data/original_physical_arenas.json")).expect("original physical arena XML"))
}
pub(crate) fn bounds(name:&str)->Option<[f32;2]>{
 let a=db().get(name).or_else(||name.strip_suffix("_SE").and_then(|n|db().get(n)))?;
 let center=a.width*0.5;
 Some([a.wall-center,(a.width-a.wall)-center])
}
#[cfg(test)]mod tests{
 use super::*;
 #[test]fn original_location_bounds(){
  assert_eq!(bounds("dojo"),Some([-680.,680.]));
  assert_eq!(bounds("bamboo_grove"),Some([-768.,768.]));
  assert_eq!(bounds("bamboo_grove_SE"),bounds("bamboo_grove"));
  assert_eq!(bounds("missing"),None);
 }
}
''',encoding="utf-8")
def edit(path,fn):
 p=R/path;s=p.read_text(encoding="utf-8");v=fn(s);assert v!=s,path;p.write_text(v,encoding="utf-8")
def rep(s,a,b):
 assert s.count(a)==1,(a[:120],s.count(a))
 return s.replace(a,b,1)
edit("src/lib.rs",lambda s:rep(s,"mod original_node_boundary;","mod original_node_boundary;\nmod original_physical_arena;"))
def rag(s):
 s=rep(s,"native_physical:bool,","native_physical:bool, native_bounds:Option<[f32;2]>,")
 s=rep(s,"native_physical:false}","native_physical:false,native_bounds:None}")
 s=rep(s,"    pub(crate) fn native_physical(&self)->bool{self.native_physical}",
 r'''    pub(crate) fn native_physical(&self)->bool{self.native_physical}
    pub(crate) fn set_native_bounds(&mut self,bounds:Option<[f32;2]>){self.native_bounds=bounds;}
    fn physical_bounds(&self)->[f32;2]{if self.native_physical{self.native_bounds.unwrap_or([-WALL,WALL])}else{[-WALL,WALL]}}''')
 s=rep(s,"pub fn x(&self)->f32 { self.points[data().pivot].x.clamp(-WALL,WALL) }",
 "pub fn x(&self)->f32 { let [lo,hi]=self.physical_bounds();self.points[data().pivot].x.clamp(lo,hi) }")
 # Macro history is its own prior stored position. Recompute current
 # coordinates in exact child order once, after source solver and COM.
 s=rep(s,"fn solve_constraint(points: &mut [Vec3;N], c: &Constraint, initial:f32, w:f32)",
 r'''fn native_post_solve(points:&mut [Vec3;N],previous:&mut [Vec3;N]){
    let d=data();
    // COM uses the existing source-mass child data; preserve prior COM.
    let com=d.com;previous[com]=points[com];points[com]=eval(points,&rig().weights[com]);
    for (i,n) in d.nodes.iter().enumerate(){
        if n.kind=="MacroNode"{
            previous[i]=points[i];
            let mut value=Vec3::ZERO;
            for (&child,&weight) in n.children.iter().zip(&n.weights){value+=points[child]*weight;}
            points[i]=value;
        }
    }
}
fn solve_constraint(points: &mut [Vec3;N], c: &Constraint, initial:f32, w:f32)''')
 s=rep(s,"            let sweep_start=self.points;\n            let mut full_previous=self.previous;",
 "            let [left,right]=self.physical_bounds();\n            let mut full_previous=self.previous;")
 s=rep(s,"native::nodes()[i].collisible,-WALL,WALL,d.params.friction",
 "native::nodes()[i].collisible,left,right,d.params.friction")
 a=s.index("                    if l.direct{")
 b=s.index("            // Native boundary handling never overwrites the prior positions.",a)
 s=s[:a]+r'''                    // MacroNode type 1 is not an active physical endpoint
                    // (3320724 -> 3320688 -> 354ac04). Both endpoint masses
                    // contribute to the common centre in 31b563c, but only
                    // active endpoints receive the correction.
                    let active_a=r.inv[l.a]>0.;let active_b=r.inv[l.b]>0.;
                    if let Some([a,b])=native::constrain(self.points[l.a],self.points[l.b],native::nodes()[l.a].mass,native::nodes()[l.b].mass,l.length,active_a,active_b){
                        self.points[l.a]=a;self.points[l.b]=b;
                    }
                }
                // No derived-node recomputation or extra pairwise capsule
                // pass occurs inside MBDELIBDHAH.IHIBOJEPGNH.
            }
'''+s[b:]
 s=rep(s,"            derived(&mut self.points);derived(&mut self.previous);\n        } else {for sub",
 "            native_post_solve(&mut self.points,&mut self.previous);\n        } else {for sub")
 # Keep other legacy inter-fighter, recovery, equipment and self collision
 # helpers unchanged. Only remove the ungrounded in-loop pass above.
 return s+r'''
#[cfg(test)]mod native_macro_tests{
 use super::*;
 #[test]fn inactive_macro_does_not_move_under_edge_projection(){
  use crate::original_physical_solver as native;
  let a=Vec3::ZERO;let b=Vec3::new(12.,0.,0.);
  let [x,y]=native::constrain(a,b,2.,4.,6.,true,false).unwrap();
  assert_eq!(x.x,4.);assert_eq!(y,b);
  assert_eq!(native::constrain(a,b,2.,4.,6.,false,false),Some([a,b]));
  let links=crate::original_node_boundary::links();
  assert_eq!(links.iter().filter(|l|!l.direct).count(),22);
  assert_eq!(links.iter().filter(|l|rig().inv[l.a]==0.&&rig().inv[l.b]==0.).count(),6);
 }
 #[test]fn macro_post_pass_and_native_arena_bounds(){
  let mut p=std::array::from_fn(|i|Vec3::splat(i as f32));let mut previous=p;let old=p;
  native_post_solve(&mut p,&mut previous);
  for (i,n) in data().nodes.iter().enumerate(){if n.kind=="MacroNode"{
   let expected=n.children.iter().zip(&n.weights).fold(Vec3::ZERO,|a,(&j,&w)|a+p[j]*w);
   assert_eq!(p[i],expected);assert_eq!(previous[i],old[i]);
  }}
  let mut r=Ragdoll::new_native(p,&previous);
  r.set_native_bounds(crate::original_physical_arena::bounds("dojo"));
  r.points[data().pivot].x=700.;assert_eq!(r.x(),680.);
 }
}
'''
edit("src/ragdoll.rs",rag)
def phys(s):
 s=rep(s,"planned_event:Option<(&'static str,Move,&'static str,u32,i32)>, pub elevation",
 "planned_event:Option<(&'static str,Move,&'static str,u32,i32)>, physical_arena:Option<[f32;2]>, pub elevation")
 s=rep(s,"pub(crate) fn physical_hit_native(a:&mut Actor,",
 r'''pub(crate) fn set_physical_arena(a:&mut Actor,arena:&str){
 let bounds=crate::original_physical_arena::bounds(arena);
 a.motion.physical_arena=bounds;
 if let Some(r)=&mut a.motion.ragdoll{if r.native_physical(){r.set_native_bounds(bounds);}}
}
pub(crate) fn physical_hit_native(a:&mut Actor,''')
 s=rep(s,"let mut r=ragdoll::Ragdoll::new_native(world,&old);",
 "let mut r=ragdoll::Ragdoll::new_native(world,&old);r.set_native_bounds(a.motion.physical_arena);")
 return s
edit("src/physics.rs",phys)
def core(s):
 s=rep(s,"session:Res<crate::campaign::Session>,mut profile:ResMut<crate::profile::Profile>",
 "session:Res<crate::campaign::Session>,content:Option<Res<crate::content::Content>>,mut profile:ResMut<crate::profile::Profile>")
 s=rep(s," if !session.active(){return}",
 r''' if !session.active(){return}
 let arena=session.arena.as_deref().or_else(||session.stage.and_then(|i|content.as_ref()?.fights.get(i)).map(|st|st.location.as_str()));
 if let Some(arena)=arena.or_else(||session.stage.is_none().then_some("autumn")){
  let arena=if arena=="dojo"{"autumn"}else{arena};
  for a in &mut f.actors{physics::set_physical_arena(a,arena);}
 }''')
 return s
edit("src/core.rs",core)
report={"native_sha256":SHA,"direct_region_verification":direct,
 "native_regions":[{"va":hex(a),"length":hex(n),"sha256":h} for a,n,h in regions],
 "standard_link_total":193,"physical_only_links":171,"macro_endpoint_links":22,"both_macro_inactive_links":6,"one_macro_links":16,
 "macro_update":"PJJOHIPIIKI.LPOIHJFOMMP: copy current to previous, zero current, accumulate child*LCC in source order; HPDIKFPFIEI.NAKIMBDKMKM invokes COM then macro after MBDELIBDHAH",
 "arena_parser":"MNEPLHNCLAF.KHPBKGDEKFP: Wall at +0x3c, Width at +0x40; fight ctor stores Wall and Width-Wall; centered-port translation applied",
 "arena_count":len(arenas),"render_catalog_matched":sum(k in live for k in arenas),"unresolved_arena_files":invalid,
 "arena_sources":arenas,
 "self_contact":"No extra capsule-pair pass in recovered standard MBDELIBDHAH integration/link loop; removed synthetic in-loop self_contacts from bounded native mode only. No claim that all other native self-contact controllers are absent.",
 "live":"all 193 source links classified, inactive macro endpoints receive no correction, 6 both inactive skip, source arena selected in core tick for native physical hit mode",
 "limitations":["Native per-mode model flags, full source COM membership, special arena camera-derived bounds and nonstandard rigs need further verification","Existing non-native fall path, equipment impulses, inter-fighter collision, sleeping/recovery and finite-value failsafe remain","Arena bounds are source values with centered-port adapter; actual device camera/arena parity not verified","Full native self-contact behavior outside recovered loop unresolved","CI pending"]}
(R/"analysis/native_ragdoll_macro_arena_report.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
print("Native macro constraints: 193 source links; 22 macro links classified; source arena records:",len(arenas))
