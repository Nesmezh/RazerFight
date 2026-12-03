#!/usr/bin/env python3
"""Bind the original PhysicalFall condition tree and its source template lookup.

All predicates are validated against the exact moves.xml in the supplied APK.
Only the already-supported standard-skeleton/native-contact path is enabled;
unsupported modifier producers keep their existing fallback.
"""
import collections
import hashlib
import json
import os
import re
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path.cwd()
APK = Path(os.environ["RF_ORIGINAL_APK"])
if APK.is_dir():
    candidates = list(APK.glob("*.apk"))
    if len(candidates) != 1:
        raise SystemExit(f"Expected one original APK, found {len(candidates)}")
    APK = candidates[0]

SOURCE_PATH = "assets/sfml_data/mod/gamedata/animations/moves.xml"
SOURCE_SHA256 = "9fdcce0387db79376ca8506663f1f6de76cd07568e142ff3a9c2596b8c645d14"
with zipfile.ZipFile(APK) as archive:
    moves = archive.read(SOURCE_PATH)
actual = hashlib.sha256(moves).hexdigest()
if actual != SOURCE_SHA256:
    raise SystemExit(f"Original moves.xml SHA256 mismatch: {actual}")

root = ET.fromstring(moves).find("Moves")
if root is None:
    raise SystemExit("Original moves.xml has no Moves root")


def one_move(name):
    rows = [node for node in root if node.get("Name") == name]
    if len(rows) != 1:
        raise SystemExit(f"Expected one original Move {name}, found {len(rows)}")
    return rows[0]


fall = one_move("PhysicalFall")
expected_attrs = {
    "Name": "PhysicalFall",
    "Template": "Physical|NoMove|NotTitan|Fall",
    "Physics": "1",
    "Priority": "600",
}
for key, value in expected_attrs.items():
    if fall.get(key) != value:
        raise SystemExit(f"PhysicalFall source attribute mismatch: {key}={fall.get(key)!r}")

events = [(node.tag, dict(node.attrib)) for node in fall.find("Events")]
expected_events = [
    ("Hit", {}),
    ("Hit", {"Name": "Physycal"}),
    ("ModExpires", {"Player": "Me", "Name": "ThornHit"}),
]
if events != expected_events:
    raise SystemExit(f"PhysicalFall source events changed: {events!r}")

conditions = list(fall.find("Conditions"))
if len(conditions) != 6:
    raise SystemExit(f"PhysicalFall expected 6 top-level conditions, found {len(conditions)}")
expected_mod_conditions = [
    ("ModExists", {"Name": "WhirlEffectPhysicalFall", "Not": "1"}),
    ("ModExists", {"Name": "PhysicalFallBlock", "Not": "1"}),
    ("CurrentAnimation", {"Name": "ThrowFall", "Not": "1"}),
]
for index, expected in enumerate(expected_mod_conditions):
    node = conditions[index]
    if (node.tag, dict(node.attrib)) != expected:
        raise SystemExit(f"PhysicalFall condition {index} mismatch: {node.tag} {node.attrib}")
if (conditions[3].tag, conditions[3].get("Type")) != ("Operator", "Or"):
    raise SystemExit("PhysicalFall condition 3 is not the original OR expression")
or_children = list(conditions[3])
if [(node.tag, dict(node.attrib)) for node in or_children[:2]] != [
    ("Health", {"Max": "0"}),
    ("Hit", {"Name": "Physycal"}),
]:
    raise SystemExit("PhysicalFall OR health/physical-hit branches changed")
if len(or_children) != 3 or (or_children[2].tag, or_children[2].get("Type")) != ("Operator", "And"):
    raise SystemExit("PhysicalFall OR third branch is not the original AND expression")
and_children = list(or_children[2])
if [(node.tag, dict(node.attrib)) for node in and_children] != [
    ("CurrentInterval", {"Name": "Unstable"}),
    ("CurrentInterval", {"Type": "Block", "Not": "1"}),
]:
    raise SystemExit("PhysicalFall Unstable/Block interval conditions changed")
if (conditions[4].tag, dict(conditions[4].attrib)) != ("ModExists", {"Name": "MOD_TITAN", "Not": "1"}):
    raise SystemExit("PhysicalFall MOD_TITAN condition changed")
if (conditions[5].tag, dict(conditions[5].attrib)) != ("ModExists", {"Name": "MOD_NO_MOVE", "Not": "1"}):
    raise SystemExit("PhysicalFall MOD_NO_MOVE condition changed")

locks = list(fall.find("Locks"))
if len(locks) != 2 or (locks[0].tag, dict(locks[0].attrib)) != (
    "Item", {"Type": "Skeleton", "SubType": "Skeleton"}
):
    raise SystemExit("PhysicalFall standard Skeleton lock changed")
if (locks[1].tag, locks[1].get("Type")) != ("Operator", "Or"):
    raise SystemExit("PhysicalFall armor lock operator changed")
armor_locks = list(locks[1])
if len(armor_locks) != 1 or (armor_locks[0].tag, dict(armor_locks[0].attrib)) != (
    "Item", {"Type": "Armor", "Name": "BODY_GATEKEEPER", "Not": "1"}
):
    raise SystemExit("PhysicalFall BODY_GATEKEEPER exclusion changed")

raw_match = re.search(
    rb'<Move\b(?=[^>]*\bName="PhysicalFall")[^>]*>[\s\S]*?</Move>',
    moves,
)
if raw_match is None:
    raise SystemExit("Could not retain the exact PhysicalFall XML record")

# CurrentAnimation Name="ThrowFall" tests the source animation's Template
# membership, not a guessed clip name. Preserve all unambiguous source names.
variants = collections.defaultdict(set)
for node in root:
    name = node.get("Name")
    if name:
        variants[name].add("ThrowFall" in node.get("Template", "").split("|"))
throw_fall_membership = {}
ambiguous = []
for name, values in variants.items():
    if len(values) == 1:
        throw_fall_membership[name] = next(iter(values))
    else:
        ambiguous.append(name)

catalog = {
    "source_path": SOURCE_PATH,
    "source_sha256": SOURCE_SHA256,
    "move_name": "PhysicalFall",
    "source_xml": raw_match.group(0).decode("utf-8"),
    "throw_fall_membership": throw_fall_membership,
    "ambiguous_template_names": sorted(ambiguous),
}
data_dir = ROOT / "assets/data"
data_dir.mkdir(parents=True, exist_ok=True)
(data_dir / "original_physical_fall.json").write_text(
    json.dumps(catalog, ensure_ascii=False, separators=(",", ":")),
    encoding="utf-8",
)

rust = r'''//! Source-validated PhysicalFall predicates from the original APK moves.xml.
use serde::Deserialize;
use std::{collections::BTreeMap, sync::OnceLock};

#[derive(Deserialize)]
struct Catalog {
    source_sha256: String,
    move_name: String,
    source_xml: String,
    throw_fall_membership: BTreeMap<String, bool>,
    ambiguous_template_names: Vec<String>,
}
fn catalog() -> &'static Catalog {
    static DATA: OnceLock<Catalog> = OnceLock::new();
    DATA.get_or_init(|| {
        serde_json::from_str(include_str!("../assets/data/original_physical_fall.json"))
            .expect("original APK PhysicalFall catalog")
    })
}

/// CurrentAnimation Name="ThrowFall" compares the original move Template
/// membership. Unknown/ambiguous source identities are not guessed.
pub(crate) fn is_throw_fall(move_name: &str) -> Option<bool> {
    let db = catalog();
    if db.ambiguous_template_names.iter().any(|name| name == move_name) {
        return None;
    }
    db.throw_fall_membership.get(move_name).copied()
}

#[derive(Clone, Copy)]
pub(crate) struct Context<'a> {
    pub health_zero: bool,
    pub hit_name: &'a str,
    pub current_animation_throw_fall: bool,
    pub current_interval_unstable: bool,
    pub current_interval_block: bool,
    pub whirl_effect_physical_fall: bool,
    pub physical_fall_block: bool,
    pub mod_titan: bool,
    pub mod_no_move: bool,
    pub standard_skeleton: bool,
    pub armor: &'a str,
}

/// Exact source condition order:
/// !WhirlEffectPhysicalFall && !PhysicalFallBlock && !ThrowFall &&
/// (Health<=0 || Hit("Physycal") || (Unstable && !Block)) &&
/// !MOD_TITAN && !MOD_NO_MOVE, followed by the source locks.
pub(crate) fn eligible(c: Context<'_>) -> bool {
    !c.whirl_effect_physical_fall
        && !c.physical_fall_block
        && !c.current_animation_throw_fall
        && (c.health_zero
            || c.hit_name == "Physycal"
            || (c.current_interval_unstable && !c.current_interval_block))
        && !c.mod_titan
        && !c.mod_no_move
        && c.standard_skeleton
        && c.armor != "BODY_GATEKEEPER"
}

#[cfg(test)]
mod tests {
    use super::*;

    fn base() -> Context<'static> {
        Context {
            health_zero: false,
            hit_name: "",
            current_animation_throw_fall: false,
            current_interval_unstable: false,
            current_interval_block: false,
            whirl_effect_physical_fall: false,
            physical_fall_block: false,
            mod_titan: false,
            mod_no_move: false,
            standard_skeleton: true,
            armor: "BODY_DEFAULT",
        }
    }

    #[test]
    fn exact_original_move_and_template_membership() {
        let db = catalog();
        assert_eq!(
            db.source_sha256,
            "9fdcce0387db79376ca8506663f1f6de76cd07568e142ff3a9c2596b8c645d14"
        );
        assert_eq!(db.move_name, "PhysicalFall");
        assert!(db.source_xml.contains("Name=\"WhirlEffectPhysicalFall\""));
        assert!(db.source_xml.contains("Name=\"PhysicalFallBlock\""));
        assert!(db.source_xml.contains("Name=\"Physycal\""));
        assert!(db.source_xml.contains("Name=\"ThrowFall\""));
        assert_eq!(is_throw_fall("ThrowForwardV"), Some(true));
        assert_eq!(is_throw_fall("ThrowThroughTheBackV"), Some(true));
        assert_eq!(is_throw_fall("ThrowSuplexV"), Some(true));
        assert_eq!(is_throw_fall("Standup"), Some(false));
        assert_eq!(is_throw_fall("not-an-original-move"), None);
    }

    #[test]
    fn original_health_hit_and_interval_branches() {
        assert!(!eligible(base()));
        assert!(eligible(Context { health_zero: true, ..base() }));
        assert!(eligible(Context { hit_name: "Physycal", ..base() }));
        assert!(eligible(Context {
            hit_name: "Physycal",
            current_interval_block: true,
            ..base()
        }));
        assert!(!eligible(Context { hit_name: "Physical", ..base() }));
        assert!(eligible(Context {
            current_interval_unstable: true,
            current_interval_block: false,
            ..base()
        }));
        assert!(!eligible(Context {
            current_interval_unstable: true,
            current_interval_block: true,
            ..base()
        }));
        assert!(!eligible(Context {
            current_interval_unstable: false,
            current_interval_block: false,
            ..base()
        }));
    }

    #[test]
    fn original_negative_conditions_and_locks() {
        assert!(!eligible(Context {
            whirl_effect_physical_fall: true,
            health_zero: true,
            ..base()
        }));
        assert!(!eligible(Context {
            physical_fall_block: true,
            health_zero: true,
            ..base()
        }));
        assert!(!eligible(Context {
            current_animation_throw_fall: true,
            health_zero: true,
            ..base()
        }));
        assert!(!eligible(Context {
            mod_titan: true,
            health_zero: true,
            ..base()
        }));
        assert!(!eligible(Context {
            mod_no_move: true,
            health_zero: true,
            ..base()
        }));
        assert!(!eligible(Context {
            standard_skeleton: false,
            health_zero: true,
            ..base()
        }));
        assert!(!eligible(Context {
            armor: "BODY_GATEKEEPER",
            health_zero: true,
            ..base()
        }));
    }
}
'''
(ROOT / "src/original_physical_fall.rs").write_text(rust, encoding="utf-8")

def replace_once(text, old, new, label):
    count = text.count(old)
    if count != 1:
        raise SystemExit(f"{label}: expected one anchor, found {count}: {old[:140]!r}")
    return text.replace(old, new, 1)

def edit(path, transform):
    target = ROOT / path
    original = target.read_text(encoding="utf-8")
    updated = transform(original)
    if updated == original:
        raise SystemExit(f"No change made to {path}")
    target.write_text(updated, encoding="utf-8")

# Register the source predicate module after the verified native predicate module.
edit(
    "src/lib.rs",
    lambda s: replace_once(
        s,
        "#[allow(dead_code)] mod original_perk_predicates;",
        "#[allow(dead_code)] mod original_perk_predicates;\nmod original_physical_fall;",
        "PhysicalFall module registration",
    ),
)

def physics(s):
    helpers = r'''
/// Resolve the current original animation, including a selected reaction.
pub(crate) fn current_source_move(a:&Actor)->Option<&'static str>{
 if let Some((action,_,name))=a.reaction{if action==a.anim.action{return Some(name)}}
 if let Some(m)=equipment::motion(a,a.anim.action){Some(m.name.as_str())}
 else{data().by_clip.get(a.clip()).map(String::as_str)}
}
/// CurrentInterval Name="Unstable" from the original Unstable intervals.
pub(crate) fn current_interval_unstable(a:&Actor)->Option<bool>{
 let name=current_source_move(a)?;
 Some(ragdoll::unstable(name,a.clip(),a.anim.frame()))
}
/// CurrentInterval Type="Block" from the original Block intervals.
pub(crate) fn current_interval_block(a:&Actor)->Option<bool>{
 let m=motion(a)?;let frame=a.anim.frame();
 Some(m.guards.iter().any(|r|r[0]<=frame&&frame<=r[1]))
}
fn source_physical_fall_mod_blocked(a:&Actor,other:&Actor)->bool{
 a.status.native_clock.local_mod_exists("WhirlEffectPhysicalFall")||
 a.status.boss.no_fall>0||
 a.status.native_clock.local_mod_exists("PhysicalFallBlock")||
 a.status.native_clock.local_mod_exists("ItuCutSlowed")||
 crate::original_mod_namespace::titan_flag(a,other)||
 a.status.native_mod_namespace.exists("Raid_Bosses","MOD_NO_MOVE")
}
fn source_physical_fall_allowed(a:&Actor,other:&Actor,event:&str,standard_skeleton:bool)->Option<bool>{
 let name=current_source_move(a)?;
 let throw_fall=crate::original_physical_fall::is_throw_fall(name)?;
 let unstable=current_interval_unstable(a)?;
 let block_interval=current_interval_block(a)?;
 let whirl=a.status.native_clock.local_mod_exists("WhirlEffectPhysicalFall");
 let physical_block=a.status.boss.no_fall>0||
  a.status.native_clock.local_mod_exists("PhysicalFallBlock")||
  a.status.native_clock.local_mod_exists("ItuCutSlowed");
 Some(crate::original_physical_fall::eligible(crate::original_physical_fall::Context{
  health_zero:a.hp<=0.,hit_name:event,current_animation_throw_fall:throw_fall,
  current_interval_unstable:unstable,current_interval_block:block_interval,
  whirl_effect_physical_fall:whirl,physical_fall_block:physical_block,
  mod_titan:crate::original_mod_namespace::titan_flag(a,other),
  mod_no_move:a.status.native_mod_namespace.exists("Raid_Bosses","MOD_NO_MOVE"),
  standard_skeleton,armor:a.armor_id.as_str(),
 }))
}
'''
    hit_anchor = 'pub fn physical_hit(a:&mut Actor,lib:&Library,dir:f32,imp:[f32;3],point:Option<Vec2>,event:&str,blocked:bool)->bool{'
    s = replace_once(s, hit_anchor, helpers + "\n" + hit_anchor, "source PhysicalFall condition helpers")
    s = replace_once(
        s,
        'if a.armor_id=="BODY_GATEKEEPER"||a.motion.ragdoll.is_some()||\n     crate::boss::flight(a)||crate::boss_geometry::active(a){return None}',
        'if a.armor_id=="BODY_GATEKEEPER"||a.motion.ragdoll.as_ref().is_some_and(|r|!r.native_physical())||\n     crate::boss::flight(a)||crate::boss_geometry::active(a){return None}',
        "allow original body-edge contacts only for native Ragdoll repeats",
    )
    old_native = r'''pub(crate) fn physical_hit_native(a:&mut Actor,lib:&Library,dir:f32,imp:[f32;3],edge:usize,point:Vec2,event:&str)->bool{
 if a.armor_id=="BODY_GATEKEEPER"||crate::boss::no_fall(a)||crate::boss_geometry::active(a)||
    a.anim.action==Move::Thrown||!crate::original_physical_solver::supports_body(edge){return false}
 let should=a.motion.ragdoll.is_some()||a.hp<=0.||event=="Physycal"||event=="Physical"||unstable(a);
 if !should{return false}
 let impulse=crate::original_edge_contact::impulse(imp,dir,Vec3::ONE);
 if let Some(r)=&mut a.motion.ragdoll{
  // Existing legacy falls keep their old integration mode; never switch
  // a partially advanced solver's time convention mid-flight.
  if !r.native_physical(){return false}
  return r.kick_edge(edge,point,impulse);
 }
 let world=current_world(a,lib);
 let velocity=history_velocity(a,&world);
 let old=std::array::from_fn(|i|world[i]-velocity[i]*crate::transition::DT);
 let mut r=ragdoll::Ragdoll::new_native(world,&old);
 if !r.kick_edge(edge,point,impulse){return false}
 a.anim=crate::animation::Animator{action:Move::Fall,tick:0,connected:false,hit_mask:0,clock:None};a.reaction=None;
 a.motion.elevation=0.;a.motion.vertical_speed=0.;a.push=0.;a.x=r.x();a.motion.ragdoll=Some(r);a.motion.blend=None;true
}'''
    new_native = r'''/// Some(false) means the source predicate was evaluated and rejected the
/// PhysicalFall move; None means this actor/contact is outside the verified
/// standard-skeleton/native-contact path and the existing fallback remains.
pub(crate) fn physical_hit_native(a:&mut Actor,other:&Actor,lib:&Library,dir:f32,imp:[f32;3],edge:usize,point:Vec2,event:&str)->Option<bool>{
 if a.armor_id=="BODY_GATEKEEPER"||crate::boss_geometry::active(a)||
    !crate::original_physical_solver::supports_body(edge){return None}
 if a.motion.ragdoll.as_ref().is_some_and(|r|!r.native_physical()){return None}
 let Some(eligible)=source_physical_fall_allowed(a,other,event,true) else{return None};
 if !eligible{return Some(false)}
 let impulse=crate::original_edge_contact::impulse(imp,dir,Vec3::ONE);
 if let Some(r)=&mut a.motion.ragdoll{return Some(r.kick_edge(edge,point,impulse));}
 let world=current_world(a,lib);
 let velocity=history_velocity(a,&world);
 let old=std::array::from_fn(|i|world[i]-velocity[i]*crate::transition::DT);
 let mut r=ragdoll::Ragdoll::new_native(world,&old);
 if !r.kick_edge(edge,point,impulse){return Some(false)}
 a.anim=crate::animation::Animator{action:Move::Fall,tick:0,connected:false,hit_mask:0,clock:None};a.reaction=None;
 a.motion.elevation=0.;a.motion.vertical_speed=0.;a.push=0.;a.x=r.x();a.motion.ragdoll=Some(r);a.motion.blend=None;Some(true)
}'''
    s = replace_once(s, old_native, new_native, "replace reconstructed PhysicalFall gate with source predicate")
    old_hit = r'''pub fn physical_hit(a:&mut Actor,lib:&Library,dir:f32,imp:[f32;3],point:Option<Vec2>,event:&str,blocked:bool)->bool{
 if crate::boss::no_fall(a)&&a.motion.ragdoll.is_none(){return false;}
 if a.anim.action==Move::Thrown&&a.motion.ragdoll.is_none(){return false;}
 let should=a.motion.ragdoll.is_some()||a.hp<=0.||(!blocked&&(event=="Physycal"||event=="Physical"||unstable(a)));
 should&&start_ragdoll(a,lib,dir,if blocked{imp.map(|v|v*0.2)}else{imp},point)
}'''
    new_hit = r'''pub fn physical_hit(a:&mut Actor,other:&Actor,lib:&Library,dir:f32,imp:[f32;3],point:Option<Vec2>,event:&str,blocked:bool)->bool{
 if source_physical_fall_mod_blocked(a,other){return false;}
 if a.enchants.is_empty()&&other.enchants.is_empty()&&a.status.slow==0&&other.status.slow==0{
  let standard_skeleton=a.armor_id!="BODY_GATEKEEPER"&&!crate::boss::flight(a)&&!crate::boss_geometry::active(a);
  if let Some(eligible)=source_physical_fall_allowed(a,other,event,standard_skeleton){
   if !eligible{return false;}
   return start_ragdoll(a,lib,dir,if blocked{imp.map(|v|v*0.2)}else{imp},point);
  }
 }
 // Unmapped effect producers retain their existing compatibility path.
 if crate::boss::no_fall(a)&&a.motion.ragdoll.is_none(){return false;}
 if a.anim.action==Move::Thrown&&a.motion.ragdoll.is_none(){return false;}
 let should=a.motion.ragdoll.is_some()||a.hp<=0.||(!blocked&&(event=="Physycal"||event=="Physical"||unstable(a)));
 should&&start_ragdoll(a,lib,dir,if blocked{imp.map(|v|v*0.2)}else{imp},point)
}'''
    s = replace_once(s, old_hit, new_hit, "gate supported legacy PhysicalFall path with source conditions")
    s = replace_once(s, 'let a=&mut f.actors[0];a.x=0.;a.weapon=Weapon::Fists;', 'let [a,b]=&mut f.actors;a.x=0.;a.weapon=Weapon::Fists;', "PhysicalFall integration test actors")
    if s.count('physical_hit(a,&lib,') != 2:
        raise SystemExit(f"Expected two physical_hit test calls, found {s.count('physical_hit(a,&lib,')}")
    s = s.replace('physical_hit(a,&lib,', 'physical_hit(a,b,&lib,')
    return s
edit("src/physics.rs", physics)

def combat(s):
    old = r'''if let Some(edge)=hit.native_body_edge{
  if !hit.blocked&&attacker.enchants.is_empty()&&victim.enchants.is_empty()&&
     attacker.status.slow==0&&victim.status.slow==0&&
     physics::physical_hit_native(victim,lib,hit.direction,hit.impulse,edge,hit.point,hit.reaction){return;}
 }
 if physics::physical_hit(victim,lib,hit.direction,hit.impulse,Some(hit.point),hit.reaction,hit.blocked){return;}'''
    new = r'''let source_fall=if let Some(edge)=hit.native_body_edge{
  if attacker.enchants.is_empty()&&victim.enchants.is_empty()&&
     attacker.status.slow==0&&victim.status.slow==0{
   physics::physical_hit_native(victim,attacker,lib,hit.direction,hit.impulse,edge,hit.point,hit.reaction)
  }else{None}
 }else{None};
 match source_fall{
  Some(true)=>return,
  Some(false)=>{},
  None=>if physics::physical_hit(victim,attacker,lib,hit.direction,hit.impulse,Some(hit.point),hit.reaction,hit.blocked){return;},
 }'''
    return replace_once(s, old, new, "source PhysicalFall eligibility result")
edit("src/combat.rs", combat)

report = {
    "source": SOURCE_PATH,
    "source_sha256": SOURCE_SHA256,
    "move": "PhysicalFall",
    "priority": 600,
    "template": "Physical|NoMove|NotTitan|Fall",
    "events": [{"name": name, "attributes": attrs} for name, attrs in events],
    "conditions": [
        {"type": "ModExists", "name": "WhirlEffectPhysicalFall", "not": True},
        {"type": "ModExists", "name": "PhysicalFallBlock", "not": True},
        {"type": "CurrentAnimation", "template": "ThrowFall", "not": True},
        {"type": "Or", "branches": [
            {"type": "Health", "max": 0},
            {"type": "Hit", "name": "Physycal"},
            {"type": "And", "conditions": [
                {"type": "CurrentInterval", "name": "Unstable"},
                {"type": "CurrentInterval", "kind": "Block", "not": True},
            ]},
        ]},
        {"type": "ModExists", "name": "MOD_TITAN", "not": True},
        {"type": "ModExists", "name": "MOD_NO_MOVE", "not": True},
    ],
    "locks": [
        {"type": "Skeleton", "subtype": "Skeleton"},
        {"type": "Armor", "name": "BODY_GATEKEEPER", "not": True},
    ],
    "throw_fall_template_names": sum(1 for value in throw_fall_membership.values() if value),
    "known_source_animation_names": len(throw_fall_membership),
    "ambiguous_source_animation_names": sorted(ambiguous),
    "changes": [
        "Replaced the native PhysicalFall entry gate with the exact original XML condition tree",
        "CurrentAnimation ThrowFall is resolved from original Template membership, not guessed clip names",
        "CurrentInterval Unstable and Block are read from source-derived Unstable and Block intervals",
        "A supported native miss no longer falls through to the reconstructed PhysicalFall gate",
        "The same source predicate gates the legacy standard-skeleton hit path when both fighters have no active enchantments or slow effects",
        "Original 13 body colliders remain available against an already-active native Ragdoll for source-gated repeat hits",
    ],
    "limitations": [
        "The source ModExpires Player=Me Name=ThornHit event is retained as evidence but not wired; its PERK_RULE_THORNS producer is a non-transfer trial rule",
        "The exact native path remains limited to verified standard-skeleton contacts with no active enchantments or slow effects",
        "Other enchantment, Chaos, area and boss ModFlag producers remain on their existing fallback until their original producers are connected",
        "No Android on-device trajectory comparison has been performed",
    ],
}
(ROOT / "analysis").mkdir(exist_ok=True)
(ROOT / "analysis/original_physical_fall_report.json").write_text(
    json.dumps(report, ensure_ascii=False, indent=2),
    encoding="utf-8",
)
print(
    "Original PhysicalFall conditions:",
    len(throw_fall_membership),
    "source animation identities;",
    report["throw_fall_template_names"],
    "ThrowFall templates;",
    "native gate connected",
)
