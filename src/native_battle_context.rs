//! Candidate adapter: source-specific round bindings for the recovered scalar math.
//! Native context merge/role semantics are not yet runtime-verified.
use std::{collections::BTreeMap,sync::OnceLock};
use serde::Deserialize;
use crate::native_damage_math::{self as math, AlignRule, AlignContext, AlignTerm, ModifiedAlign};

#[derive(Deserialize,Debug)]
struct Modified { threshold:f32, apply_to_player:bool, multiplier:f32, net_damage:f32 }
#[derive(Deserialize,Debug)]
struct StageRules { source:String, id:String, rules:Vec<AlignRule> }
#[derive(Deserialize,Debug)]
struct Catalog { targets:BTreeMap<String,f32>, modified:BTreeMap<String,Modified>, stages:Vec<StageRules> }
fn catalog()->&'static Catalog {
    static DB:OnceLock<Catalog>=OnceLock::new();
    DB.get_or_init(||serde_json::from_str(include_str!("../assets/data/battle_alignment_recovered.json")).expect("recovered battle alignment catalog"))
}
#[derive(Clone,Copy,Debug,PartialEq,Eq)]
pub(crate) enum Role { Player, Opponent }
#[derive(Clone,Copy,Debug)]
pub(crate) struct Binding { stage:&'static StageRules, role:Role }
impl Binding {
    /// A clone of the parent's Stats inherits the same role and rules, including boss helpers.
    pub(crate) fn role(self)->Role {self.role}
}
pub(crate) fn pair(stage:&crate::content::Stage)->Option<(Binding,Binding)> {
    let rules=catalog().stages.iter().find(|r|r.id==stage.id&&r.source==stage.source)?;
    Some((Binding{stage:rules,role:Role::Player}, Binding{stage:rules,role:Role::Opponent}))
}
/// Unknown attributes/mismatched context or same-team contact must fall back, not use sentinels.
/// The port currently implements non-Eclipse local rounds. No server/special-mode flags are invented.
pub(crate) fn delta(a:Binding,b:Binding,attack:&[(&str,f32,f32)],defense_key:&str,defense:f32,range:f32)->Option<f32>{
    if !std::ptr::eq(a.stage,b.stage)||a.role==b.role||attack.is_empty()||!defense.is_finite()||!range.is_finite()||range<=0. {return None;}
    let db=catalog();
    let target_defense=*db.targets.get(defense_key)?;
    let mut terms=Vec::with_capacity(attack.len());
    for &(key,value,shift) in attack {
        if !value.is_finite()||!shift.is_finite(){return None;}
        let target_attack=*db.targets.get(key)?;
        let modified=db.modified.get(key).map(|m|ModifiedAlign{threshold:m.threshold,apply_to_player:m.apply_to_player,range,multiplier:m.multiplier,net_damage:m.net_damage});
        terms.push(AlignTerm{attack:value as i32,shift,target_attack,modified});
    }
    let minimum_branch=a.role()==Role::Player;
    // Native 0x33b991c chooses opponent's rule group in both directions for local player-vs-opponent.
    // Mapping the native boolean to player role is inferred from the authored ApplyTo="Player" branch.
    let ar=if a.role==Role::Opponent{a.stage.rules.as_slice()}else{&[]};
    let br=if b.role==Role::Opponent{b.stage.rules.as_slice()}else{&[]};
    let rules=math::alignment_side(minimum_branch,ar,br);
    if rules.is_empty(){return None;}
    let value=math::aggregate_native(&terms,defense as i32,target_defense,rules,AlignContext{minimum_branch,eclipse_flag:false,override_flag:false});
    (value.is_finite()&&value.abs()<f32::MAX).then_some(value)
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test] fn stage_binding_and_both_directions(){
        let content=crate::content::Content::load();
        let st=content.fights.iter().find(|s|s.id=="Punchbag|Training|2").unwrap();
        let (a,b)=pair(st).unwrap();
        assert_eq!(a.role(),Role::Player);assert_eq!(b.role(),Role::Opponent);
        assert_eq!(delta(a,b,&[("WeaponDamage",40.,0.)],"BodyDefense",20.,10.),Some(10.));
        assert_eq!(delta(b,a,&[("WeaponDamage",40.,0.)],"BodyDefense",20.,10.),Some(20.));
        assert!(delta(a,a,&[("WeaponDamage",40.,0.)],"BodyDefense",20.,10.).is_none());
        assert!(delta(a,b,&[("UnknownDamage",40.,0.)],"BodyDefense",20.,10.).is_none());
        let x=delta(a,b,&[("RangedDamage",40.,0.)],"BodyDefense",20.,10.).unwrap();
        assert!((math::damage_scale(x,10.)-1.6666667).abs()<0.00001);
    }
    #[test] fn excluded_stage_does_not_bind(){
        let content=crate::content::Content::load();
        for id in ["Punchbag|Training|1","ZONE_1|Challenger|1"] {
            assert!(pair(content.fights.iter().find(|s|s.id==id).unwrap()).is_none());
        }
        assert_eq!(content.fights.iter().filter(|s|pair(s).is_some()).count(),56);
    }
}
