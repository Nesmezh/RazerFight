use std::path::Path;
fn main() {
    println!("cargo:rustc-check-cfg=cfg(original_fonts)");
    println!("cargo:rerun-if-changed=assets/fonts");
    let files = ["CarterOne.ttf", "CarterOneMultiCyr.ttf", "AGOpusBold.ttf", "NotoSans-Regular.ttf", "NotoSans-Extended.ttf", "NotoSansMonoCJKsc-Regular.otf", "majallab.ttf", "Arial-Regular.ttf", "TimesNewRoman-Regular.ttf", "BeVietnamPro-Bold.ttf", "UTM-Americana-EB-Bold.ttf"];
    if files.iter().all(|f| Path::new("assets/fonts").join(f).is_file()) {
        println!("cargo:rustc-cfg=original_fonts");
    } else {
        panic!("Missing original fonts in assets/fonts. Recreate the complete 0.18.0 package.");
    }
}
