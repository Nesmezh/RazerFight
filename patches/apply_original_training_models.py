#!/usr/bin/env python3
"""Stage exact original dojo XML in the Rust asset tree; no speculative gameplay."""
import argparse, json, os, zipfile
from pathlib import Path
from original_training_models import models

RUST = '''//! Original APK dojo geometry and skeletons. Asset availability only;
//! the native model selection and live controller are not yet bound.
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
    (dest/"manifest.json").write_text(json.dumps(report,indent=2,sort_keys=True)+"\n",encoding="utf-8")
    (root/"src/original_training_models.rs").write_text(RUST,encoding="utf-8")
    marker="pub mod original_training_models;"
    source=lib.read_text(encoding="utf-8")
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
