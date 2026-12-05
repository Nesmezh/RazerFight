//! Candidate selection for exact moves.xml Wall moves, not a live action
//! dispatcher. Entry alignment uses the shared native selector and frame buffer.
//! Live gesture admission and spatial-correction lifecycle remain separate.
use serde::Deserialize;
use bevy::prelude::Vec3;
use std::collections::BTreeMap;
use std::sync::OnceLock;

#[derive(Clone,Copy,Debug,PartialEq,Eq)]
pub enum Gesture { UpBackTap, BackBackTap }
#[derive(Debug,Deserialize)]
pub struct Rule {
    pub name:String, pub clip:String, pub min:Option<f32>, pub max:f32,
    pub pvp:bool, pub gatekeeper:Option<bool>, pub priority:u32,
    pub first:u32, pub midframes:u32, pub tactic_wall_shift:i32, pub evade_end:u32,
    pub no_wall_repulsion:bool,
    // Preserve every original interval record in order, even repeated names.
    pub intervals:Vec<BTreeMap<String,String>>,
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
/// Exact direct Align row. The caller supplies the source node index resolved
/// from the native alternate-node flag and the current (pre-entry) NPivot.
/// Inputs are in the native working coordinate space, not projected pixels.
pub(crate) fn entry_alignment(rule:&Rule,frame2:&[Vec3],source_node:Option<usize>,
    current_pivot:Option<Vec3>,facing:i32,left:f32,right:f32)
    ->Option<crate::original_entry_alignment::Alignment>{
    use crate::original_transition_xml as xml;
    if !matches!(facing,1|-1)||!left.is_finite()||!right.is_finite()||left>right{return None}
    let row=xml::row(xml::direct_row(&rule.name,&rule.clip)?)?;
    let src=row.source.as_ref()?;let dst=row.target.as_ref()?;
    if row.axes!=Some([true,false,true])||src.player!=1||dst.player!=1{return None}
    let (node,pivot,back)=match (src.object,dst.object){
        (3,2) if dst.part=="Back"=>(0,None,true),
        (1,4) if src.part=="NHeel_2"=>{
            let n=source_node?;
            // Standard heel or its verified mirrored counterpart only.
            if Some(n)!=xml::standard_node("NHeel_2")&&Some(n)!=xml::standard_node("NHeel_1"){return None}
            if !frame2.get(n)?.is_finite(){return None}
            let p=current_pivot?;
            if !p.is_finite(){return None}
            (n,Some(p),false)
        },
        _=>return None,
    };
    let aligned=xml::resolved_alignment(row,frame2,node,xml::standard_node("NPivot")?,
        None,None,pivot,facing,facing,false,back,left,right,false,&xml::Tables::NativeOwnerAbsent)?;
    aligned.translation.is_finite().then_some(aligned)
}

/// Apply the authored Align once to the working list. Preserve the two
/// physical seed poses when the native +0x18 flag is set. Do not combine
/// this translation with a second generic root-anchor correction.
pub(crate) fn align_entry_frames(rule:&Rule,frames:&mut [Vec<Vec3>],flag18:bool,
    source_node:Option<usize>,current_pivot:Option<Vec3>,facing:i32,left:f32,right:f32)
    ->Option<crate::original_entry_alignment::Alignment>{
    let plan=entry_alignment(rule,frames.get(2)?,source_node,current_pivot,facing,left,right)?;
    crate::original_entry_alignment::translate_frames(frames,flag18,plan.translation);
    Some(plan)
}

/// Source intervals are one-based and inclusive. Missing Start/End are
/// the open endpoints of the move; clamp with the recovered event evaluator.
/// Match either the original Name (Evade) or Type (Invulnerable).
impl Rule{
 pub(crate) fn interval_at(&self,key:&str,index:i32,last:i32)->bool{
  self.has_membership(key,index,last,crate::original_event_dispatch::Membership::Active)
 }
 /// 0x33eea1c: ended iff the previous integer index equals the
 /// clamped end, and the interval was not active at the new index.
 /// A skipped index must not synthesize a late IntervalEnd event.
 pub(crate) fn interval_end_event(&self,key:&str,previous:Option<i32>,index:i32,last:i32)->bool{
  previous!=Some(index)&&self.has_membership(key,index,last,crate::original_event_dispatch::Membership::Ended)
 }
 fn has_membership(&self,key:&str,index:i32,last:i32,want:crate::original_event_dispatch::Membership)->bool{
  let first=self.first as i32;
  if last<first{return false}
  self.intervals.iter().any(|row|{
   if !row.get("Name").is_some_and(|v|v==key)&&!row.get("Type").is_some_and(|v|v==key){return false}
   let start=match row.get("Start"){Some(v)=>match v.parse::<i32>(){Ok(n)=>n,Err(_)=>return false},None=>first};
   let end=match row.get("End"){Some(v)=>match v.parse::<i32>(){Ok(n)=>n,Err(_)=>return false},None=>last};
   crate::original_event_dispatch::membership(index,start,end,first,last)==want
  })
 }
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
    #[test]fn native_wall_uninterrupt_end_fires_only_on_the_exact_changed_index(){
        for r in rules(){
            let end=if r.name.starts_with("WallDash"){13}else{33};
            let last=end+5;
            assert!(!r.interval_end_event("Uninterrupt",Some(end-1),end,last));
            assert!(r.interval_end_event("Uninterrupt",Some(end),end+1,last));
            assert!(!r.interval_end_event("Uninterrupt",Some(end+1),end+1,last));
            assert!(!r.interval_end_event("Uninterrupt",Some(end),end+2,last));
            assert!(!r.interval_end_event("Unknown",Some(end),end+1,last));
            // End clamp matches the original predicate even on shortened moves.
            assert!(r.interval_end_event("Uninterrupt",Some(end-1),end,end-1));
        }
    }
    #[test]fn overlapping_source_ranges_do_not_invent_tie_breaks(){
        for gesture in [Gesture::UpBackTap,Gesture::BackBackTap]{
            assert_eq!(names(100.,false,false,gesture),["WallJump_50","WallJump_100"]);
            assert_eq!(names(150.,false,false,gesture),["WallJump_100","WallJump_200"]);
            assert_eq!(names(230.,false,false,gesture),["WallJump_200","WallJump_250"]);
        }
    }
    #[test]fn source_wall_align_uses_rear_wall_for_both_facings(){
        for r in rules().iter().filter(|r|r.name.starts_with("WallJump")){
            for (facing,expected) in [(1,-300.),(-1,450.)]{
                let plan=entry_alignment(r,&[],None,None,facing,-300.,450.).unwrap();
                assert_eq!(plan.translation,Vec3::new(expected,0.,0.));
            }
        }
    }
    #[test]fn source_dash_align_uses_resolved_heel_and_current_pivot_in_xz(){
        let mut frame=vec![Vec3::ZERO;67];
        frame[30]=Vec3::new(12.,7.,3.);
        frame[31]=Vec3::new(-8.,4.,5.);
        let pivot=Vec3::new(20.,100.,9.);
        for r in rules().iter().filter(|r|r.name.starts_with("WallDash")){
            for (facing,node,expected) in [(1,30,Vec3::new(8.,0.,6.)),(-1,31,Vec3::new(28.,0.,4.))]{
                assert_eq!(entry_alignment(r,&frame,Some(node),Some(pivot),facing,-300.,450.).unwrap().translation,expected);
            }
            assert!(entry_alignment(r,&frame,None,Some(pivot),1,-300.,450.).is_none());
            assert!(entry_alignment(r,&frame,Some(18),Some(pivot),1,-300.,450.).is_none());
            assert!(entry_alignment(r,&frame,Some(30),None,1,-300.,450.).is_none());
        }
    }
    #[test]fn source_wall_align_preserves_seed_frames_and_y(){
        let r=rules().iter().find(|r|r.name=="WallJump_50").unwrap();
        let initial=Vec3::new(4.,8.,12.);
        for flag18 in [true,false]{
            let mut frames=vec![vec![initial;67];4];
            let plan=align_entry_frames(r,&mut frames,flag18,None,None,1,-300.,450.).unwrap();
            assert_eq!(plan.translation,Vec3::new(-300.,0.,0.));
            for (i,frame) in frames.iter().enumerate(){
                let expected=if flag18&&i<2{initial}else{initial+plan.translation};
                assert!(frame.iter().all(|p|*p==expected));
            }
        }
    }
    #[test]fn original_wall_repulsion_flag_and_interval_records_survive_import(){
        for r in rules(){
            assert!(r.no_wall_repulsion);
            let find=|name:&str|r.intervals.iter().find(|i|i.get("Name").or_else(||i.get("Type")).is_some_and(|s|s==name));
            let evade=find("Evade").unwrap();
            assert_eq!(evade.get("Type").map(String::as_str),Some("Invulnerable"));
            assert_eq!(evade["End"].parse::<u32>().unwrap(),r.evade_end);
            assert_eq!(find("SemiUninterrupt").unwrap()["End"],"4");
            assert_eq!(find("Uninterrupt").unwrap()["Start"],"5");
            let dash=r.name.starts_with("WallDash");
            assert_eq!(find("Uninterrupt").unwrap()["End"],if dash{"13"}else{"33"});
            for name in ["Block","Throwable"]{
                assert_eq!(find(name).unwrap()["Start"],if dash{"14"}else{"34"});
            }
        }
    }
    #[test]fn original_wall_intervals_are_inclusive_and_keep_names_and_types(){
        for r in rules(){
            let dash=r.name.starts_with("WallDash");
            let first=r.first as i32;let last=if dash{16}else{40};
            let evade=r.evade_end as i32;
            let (unstable_start,unstable_end,unlock)=if dash{(5,13,14)}else{(7,31,34)};
            for frame in 0..=last+1{
                let inside=frame>=first&&frame<=last;
                assert_eq!(r.interval_at("Invulnerable",frame,last),inside&&frame<=evade);
                assert_eq!(r.interval_at("Evade",frame,last),inside&&frame<=evade);
                assert_eq!(r.interval_at("Unstable",frame,last),inside&&(unstable_start..=unstable_end).contains(&frame));
                assert_eq!(r.interval_at("SemiUninterrupt",frame,last),inside&&frame<=4);
                assert_eq!(r.interval_at("Uninterrupt",frame,last),inside&&(5..unlock).contains(&frame));
                for key in ["Block","Throwable"]{assert_eq!(r.interval_at(key,frame,last),inside&&frame>=unlock);}
                assert_eq!(r.interval_at("WaspSplit",frame,last),inside&&r.name.starts_with("WallJump_250")&&frame>=12);
                assert!(!r.interval_at("NotASourceInterval",frame,last));
            }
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
