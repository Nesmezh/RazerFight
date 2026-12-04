#!/usr/bin/env python3
"""Stage exact original dojo XML in the Rust asset tree; no speculative gameplay."""
import argparse, json, os, zipfile
from pathlib import Path
from original_training_models import models
from original_training_graph import generate
from original_training_descriptors import write as write_descriptors

RUST = '''
#[derive(Debug, Clone, Copy)]
pub struct SourceElement {
    pub name: &'static str,
    pub attributes: &'static [(&'static str, &'static str)],
}
impl SourceElement {
    pub fn attr(&self, key: &str) -> Option<&'static str> {
        self.attributes.iter().find(|(k,_)| *k == key).map(|(_,v)| *v)
    }
    pub fn number(&self, key: &str) -> Option<f64> {
        self.attr(key)?.parse::<f64>().ok().filter(|v| v.is_finite())
    }
    pub fn flag(&self, key: &str) -> Option<bool> {
        match self.attr(key)? { "0" => Some(false), "1" => Some(true), _ => None }
    }
    pub fn position(&self) -> Option<[f64;3]> {
        Some([self.number("X")?,self.number("Y")?,self.number("Z")?])
    }
    pub fn endpoints(&self) -> Option<[&'static str;2]> {
        Some([self.attr("End1")?,self.attr("End2")?])
    }
}
#[derive(Debug)]
pub struct SourceModel {
    pub name: &'static str,
    pub sha256: &'static str,
    pub nodes: &'static [SourceElement],
    pub edges: &'static [SourceElement],
    pub figures: &'static [SourceElement],
}
pub fn source_model(name: &str) -> Option<&'static SourceModel> {
    SOURCE_MODELS.iter().find(|m| m.name == name)
}
#[cfg(test)]
mod graph_tests {
    use super::*;
    #[test]
    fn exact_skeleton_structure_and_anchor() {
        let a=source_model("mdl_skeleton_punching_bag").unwrap();
        assert_eq!(a.nodes.len(),15);
        assert_eq!(a.edges.len(),23);
        let pin=a.nodes.iter().find(|n| n.name=="Node12").unwrap();
        assert_eq!(pin.flag("Fixed"),Some(true));
        assert_eq!(pin.position(),Some([0.,335.005798339844,0.]));
        assert_eq!(pin.number("Mass"),Some(9.375));
        assert_eq!(pin.number("Attenuation"),Some(0.02));
        let body=a.edges.iter().find(|e|e.name=="Body").unwrap();
        assert_eq!(body.endpoints(),Some(["NBottom","NNeck"]));
        assert_eq!(body.number("Length"),Some(185.));
        let b=source_model("mdl_punch_bag_anniversity_skelet").unwrap();
        assert_eq!(b.nodes.len(),17);
        assert_eq!(b.edges.len(),40);
        let pin=b.nodes.iter().find(|n|n.name=="PunchbagSkelet-Node12").unwrap();
        assert_eq!(pin.flag("Fixed"),Some(true));
        assert_eq!(pin.position(),Some([0.,335.005798339844,0.]));
        assert_eq!(pin.flag("Collisible"),Some(false));
        // Missing attributes remain missing, never acquire invented defaults.
        assert_eq!(pin.attr("Attenuation"),None);
    }
    #[test]
    fn exact_geometry_counts() {
        let a=source_model("mdl_punching_bag").unwrap();
        assert_eq!(a.figures.iter().filter(|e|e.attr("Type").unwrap_or(e.name)=="Capsule").count(),11);
        let b=source_model("mdl_punch_bag_anniversity").unwrap();
        assert_eq!(b.figures.iter().filter(|e|e.attr("Type").unwrap_or(e.name)=="Triangle").count(),622);
        assert_eq!(b.figures.iter().filter(|e|e.attr("Type").unwrap_or(e.name)=="Capsule").count(),7);
    }
}
// Original APK dojo geometry and skeletons. Asset availability only;
// the native model selection and live controller are not yet bound.
pub const STANDARD_SKELETON: &str = include_str!("../assets/original_training/mdl_skeleton_punching_bag.xml");
pub const STANDARD_MODEL: &str = include_str!("../assets/original_training/mdl_punching_bag.xml");
pub const ANNIVERSARY_SKELETON: &str = include_str!("../assets/original_training/mdl_punch_bag_anniversity_skelet.xml");
pub const ANNIVERSARY_MODEL: &str = include_str!("../assets/original_training/mdl_punch_bag_anniversity.xml");
pub const SOURCE_MANIFEST: &str = include_str!("../assets/original_training/manifest.json");

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn exact_original_variants_are_embedded() {
        for model in [STANDARD_SKELETON, STANDARD_MODEL, ANNIVERSARY_SKELETON, ANNIVERSARY_MODEL] {
            assert!(model.contains("<Scene"));
        }
        assert!(STANDARD_SKELETON.contains("Node12"));
        assert!(ANNIVERSARY_SKELETON.contains("PunchbagSkelet-Node12"));
        assert_ne!(STANDARD_MODEL, ANNIVERSARY_MODEL);
        assert!(SOURCE_MANIFEST.contains("068837dc72918c68c1b9a31c78eb72412c98c06eada19328273264c73e10889e"));
    }
}
'''

def apply(root, apk):
    if apk.is_dir():
        candidates=sorted(apk.glob("*.apk"))
        if len(candidates)!=1:
            raise ValueError("Expected exactly one original APK")
        apk=candidates[0]
    lib=root/"src/lib.rs"
    if not lib.is_file():
        raise ValueError("Rust library entry not found")
    dest=root/"assets/original_training"
    dest.mkdir(parents=True,exist_ok=True)
    with zipfile.ZipFile(apk) as z:
        metadata=[n for n in z.namelist() if n.endswith("/global-metadata.dat")]
        if len(metadata)!=1:
            raise ValueError("Expected exactly one original metadata file")
        report=models(z,z.read(metadata[0]),dest)
        write_descriptors(z,dest,root/"src/original_training_descriptors.rs")
    (dest/"manifest.json").write_text(json.dumps(report,indent=2,sort_keys=True)+"\n",encoding="utf-8")
    (root/"src/original_training_models.rs").write_text(RUST+"\n"+generate(dest),encoding="utf-8")
    tick_path=Path(__file__).with_name("original_training_tick.rs")
    (root/"src/original_training_tick.rs").write_bytes(tick_path.read_bytes())
    marker="pub mod original_training_models;"
    source=lib.read_text(encoding="utf-8")
    if marker not in source.splitlines():
        lib.write_text(source.rstrip()+"\n\n"+marker+"\n",encoding="utf-8")
    source=lib.read_text(encoding="utf-8")
    marker="pub mod original_training_tick;"
    if marker not in source.splitlines():
        lib.write_text(source.rstrip()+"\n\n"+marker+"\n",encoding="utf-8")
    physics_path=Path(__file__).with_name("original_training_physics.rs")
    (root/"src/original_training_physics.rs").write_bytes(physics_path.read_bytes())
    source=lib.read_text(encoding="utf-8")
    marker="pub mod original_training_physics;"
    if marker not in source.splitlines():
        lib.write_text(source.rstrip()+"\n\n"+marker+"\n",encoding="utf-8")
    solver_path=Path(__file__).with_name("original_training_solver.rs")
    (root/"src/original_training_solver.rs").write_bytes(solver_path.read_bytes())
    source=lib.read_text(encoding="utf-8")
    marker="pub mod original_training_solver;"
    if marker not in source.splitlines():
        lib.write_text(source.rstrip()+"\n\n"+marker+"\n",encoding="utf-8")
    contact_path=Path(__file__).with_name("original_training_contact.rs")
    (root/"src/original_training_contact.rs").write_bytes(contact_path.read_bytes())
    source=lib.read_text(encoding="utf-8")
    marker="pub mod original_training_contact;"
    if marker not in source.splitlines():
        lib.write_text(source.rstrip()+"\n\n"+marker+"\n",encoding="utf-8")
    bag_path=Path(__file__).with_name("original_training_bag.rs")
    (root/"src/original_training_bag.rs").write_bytes(bag_path.read_bytes())
    source=lib.read_text(encoding="utf-8")
    marker="pub mod original_training_bag;"
    if marker not in source.splitlines():
        lib.write_text(source.rstrip()+"\n\n"+marker+"\n",encoding="utf-8")
    source=lib.read_text(encoding="utf-8")
    marker="pub mod original_training_descriptors;"
    if marker not in source.splitlines():
        lib.write_text(source.rstrip()+"\n\n"+marker+"\n",encoding="utf-8")
    print("Embedded original dojo model XML:", ", ".join(row["name"] for row in report))

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--root",type=Path,default=Path.cwd())
    p.add_argument("--apk",type=Path,default=os.environ.get("RF_ORIGINAL_APK"))
    a=p.parse_args()
    if a.apk is None: p.error("--apk or RF_ORIGINAL_APK required")
    apply(a.root,a.apk)
