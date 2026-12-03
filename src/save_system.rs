//! Legacy round counter, read only for migration into Profile.
use std::{fs,path::PathBuf};
fn path()->Option<PathBuf>{
    #[cfg(target_os="android")] {Some(crate::profile::path().with_file_name("rounds.txt"))}
    #[cfg(not(target_os="android"))] {Some(PathBuf::from("razerfight-rounds.txt"))}
}
pub fn load()->u32{path().and_then(|p|fs::read_to_string(p).ok()).and_then(|s|s.trim().parse().ok()).unwrap_or(0)}
