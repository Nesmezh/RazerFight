//! Candidate selection for exact moves.xml Wall moves, not a live action
//! dispatcher. Alignment/NoWallRepulsion must be migrated before activation.
use serde::Deserialize;
use std::sync::OnceLock;

#[derive(Clone,Copy,Debug,PartialEq,Eq)]
pub enum Gesture { UpBackTap, BackBackTap }
#[derive(Debug,Deserialize)]
pub struct Rule {
    pub name:String, pub clip:String, pub min:Option<f32>, pub max:f32,
    pub pvp:bool, pub gatekeeper:Option<bool>, pub priority:u32,
    pub first:u32, pub midframes:u32, pub tactic_wall_shift:i32, pub evade_end:u32,
}
pub fn rules()->&'static [Rule] {
    static DATA:OnceLock<Vec<Rule>>=OnceLock::new();
    DATA.get_or_init(||serde_json::from_str(include_str!("../assets/data/original_wall_moves.json"))
        .expect("verified original Wall move rows"))
}
/// Distance is between the rear wall and source NHeel_1 (not COM).
/// Return candidates rather than guessing which wins at shared endpoints.
/// Uninterrupt/SemiUninterrupt, skeleton, MOD_NO_MOVE/MOD_TITAN, fight
/// stage and physical state must be evaluated by the live controller.
pub fn candidates(distance:f32,gatekeeper:bool,pvp:bool,_gesture:Gesture)->Vec<&'static Rule>{
    if !distance.is_finite() || distance<0. {return vec![]}
    rules().iter().filter(|r|r.pvp==pvp
        && r.gatekeeper.is_none_or(|armor|armor==gatekeeper)
        && r.min.is_none_or(|lo|distance>=lo) && distance<=r.max).collect()
}
#[cfg(test)]
mod tests{
    use super::*;
    fn names(d:f32,g:bool,p:bool,gesture:Gesture)->Vec<&'static str>{
        candidates(d,g,p,gesture).into_iter().map(|r|r.name.as_str()).collect()
    }
    #[test]fn source_wall_candidates_preserve_distances_armor_and_pvp(){
        assert_eq!(rules().len(),10);
        for gesture in [Gesture::UpBackTap,Gesture::BackBackTap]{
            assert_eq!(names(50.,false,false,gesture),["WallJump_50"]);
            assert_eq!(names(125.,false,false,gesture),["WallJump_100"]);
            assert_eq!(names(200.,false,false,gesture),["WallJump_200"]);
            assert_eq!(names(250.,false,false,gesture),["WallJump_250"]);
            assert_eq!(names(50.,true,false,gesture),["WallDashForward_50"]);
            assert_eq!(names(125.,true,false,gesture),["WallDashForward_100"]);
            assert!(names(200.,true,false,gesture).is_empty());
            assert_eq!(names(200.,true,true,gesture),["WallJump_200_PVP"]);
            assert!(names(301.,false,false,gesture).is_empty());
            assert!(names(f32::NAN,false,false,gesture).is_empty());
        }
    }
    #[test]fn overlapping_source_ranges_do_not_invent_tie_breaks(){
        for gesture in [Gesture::UpBackTap,Gesture::BackBackTap]{
            assert_eq!(names(100.,false,false,gesture),["WallJump_50","WallJump_100"]);
            assert_eq!(names(150.,false,false,gesture),["WallJump_100","WallJump_200"]);
            assert_eq!(names(230.,false,false,gesture),["WallJump_200","WallJump_250"]);
        }
    }
    #[test]fn all_wall_rows_keep_source_priority_and_timing(){
        for r in rules(){
            assert_eq!(r.priority,50);assert_eq!(r.midframes,2);
            assert_eq!(r.first,if r.name.starts_with("WallDash"){5}else{3});
            assert!(r.evade_end>=13&&r.evade_end<=19);
        }
    }
}
