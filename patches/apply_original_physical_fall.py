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

# Complete source landing records, independently recovered by the native physics audit.
# Validate structure, coordinate operands, operators, event, and equipment locks,
# not just the presence of threshold attributes.
def node_signature(node):
    return (node.tag, tuple(sorted(node.attrib.items())),
            tuple(node_signature(child) for child in node))

landing_conditions = {
    "PhysicalGroundHit": """<Conditions>
        <Operator Type="Or">
            <CurrentAnimation Name="PhysicalFall" />
            <CurrentAnimation Name="PhysicalFallSuperHit" />
        </Operator>
        <Operator Type="Or">
            <Distance Max="45" Axis="Y">
                <From Player="Me" Object="Floor" />
                <To Player="Me" Object="COM" />
            </Distance>
            <PhysicsFrameNumber Min="120" />
        </Operator>
        <ModExists Name="MOD_TITAN" Not="1" />
        <ModExists Name="MOD_NO_MOVE" Not="1" />
    </Conditions>""",
    "PhysicalLying": """<Conditions>
        <CurrentAnimation Name="PhysicalGroundHit" />
        <Distance Min="-1" Max="1" Axis="Y">
            <From Object="COM" Frame="Previous" />
            <To Object="COM" />
        </Distance>
        <Operator Type="Or">
            <Distance Max="30" Axis="Y">
                <From Player="Me" Object="Floor" />
                <To Player="Me" Object="COM" />
            </Distance>
            <PhysicsFrameNumber Min="240" />
        </Operator>
        <ModExists Name="MOD_TITAN" Not="1" />
        <ModExists Name="MOD_NO_MOVE" Not="1" />
    </Conditions>""",
}
landing_records = {}
for landing_name, priority in (("PhysicalGroundHit", "605"), ("PhysicalLying", "610")):
    row = one_move(landing_name)
    assert row.attrib == {"Name": landing_name, "Template": "Physical|NoMove|NotTitan",
                          "Physics": "1", "Priority": priority}, landing_name
    assert node_signature(row.find("Conditions")) == node_signature(
        ET.fromstring(landing_conditions[landing_name])), landing_name
    assert node_signature(row.find("Events")) == node_signature(
        ET.fromstring("<Events><EveryFrame /></Events>")), landing_name
    assert node_signature(row.find("Locks")) == node_signature(fall.find("Locks")), landing_name
    landing_records[landing_name] = ET.tostring(row, encoding="unicode")
assert node_signature(one_move("PhysicalGroundHit").find("Actions")) == node_signature(
    ET.fromstring('<Actions><Sound Name="snd_bodyfall1" Frame="1" /></Actions>'))
assert node_signature(one_move("PhysicalLying").find("Actions")) == ("Actions", (), ())

# Original Standup and StandupBack records from the same hashed moves.xml.
# Verify the full predicates, intervals, locks and alignment before enabling
# the recovered standard PhysicalLying path.
standup_records = {}
for name, filename, first, anchor, side, uninterrupt, unstable in (
    ("Standup", "standup.bytes", 7, "NPivot", "Min", 25, 23),
    ("StandupBack", "standup_back.bytes", 6, "NNeck", "Max", 18, 17),
):
    row = one_move(name)
    assert row.attrib == {
        "Name": name, "Template": "GetUp|AfterPhysics|NoMove|NotTitan",
        "FileName": filename, "MidFrames": "2", "FirstFrame": str(first),
        "Priority": "400", "MirrorNode": "NHeel_1",
    }, name
    expected = f"""<Conditions>
        <Distance {side}="0" Axis="Y">
            <From Player="Me" Object="Nodes" Part="NPivot" />
            <To Player="Me" Object="Nodes" Part="NNeck" />
        </Distance>
        <Operator Type="Or">
            <RoundResult Name="Defeat" Not="1" />
            <RoundResult Type="Timeout" />
        </Operator>
        <Operator Type="Or">
            <CurrentAnimation Name="PhysicalAfterThrow" />
            <Operator Type="And">
                <CurrentAnimation Name="PhysicalLying" />
                <Operator Type="Or">
                    <Distance Min="-3" Max="3" Axis="X">
                        <From Object="COM" Frame="Previous" />
                        <To Object="COM" />
                    </Distance>
                    <PhysicsFrameNumber Min="180" />
                </Operator>
            </Operator>
        </Operator>
        <ModExists Name="MOD_TITAN" Not="1" />
        <ModExists Name="MOD_NO_MOVE" Not="1" />
    </Conditions>"""
    assert node_signature(row.find("Conditions")) == node_signature(ET.fromstring(expected)), name
    assert node_signature(row.find("Events")) == node_signature(
        ET.fromstring("<Events><EveryFrame /></Events>")), name
    assert node_signature(row.find("Locks")) == node_signature(fall.find("Locks")), name
    assert node_signature(row.find("Align")) == node_signature(ET.fromstring(f"""<Align Axis="X|Z">
        <Pivot Object="Nodes" Part="{anchor}" />
        <Position Player="Me" Object="Pivot" />
    </Align>""")), name
    assert node_signature(row.find("SetDirection")) == node_signature(ET.fromstring("""<SetDirection>
        <From Player="Me" Object="Nodes" Part="NNeck" />
        <To Player="Me" Object="Nodes" Part="NPivot" />
    </SetDirection>""")), name
    assert node_signature(row.find("Intervals")) == node_signature(ET.fromstring(f"""<Intervals>
        <Interval Name="Uninterrupt" End="{uninterrupt}" />
        <Interval Type="Block" Start="{uninterrupt+1}" />
        <Interval Name="Unstable" End="{unstable}" />
        <Interval Type="Invulnerable" Name="Recovery" End="{uninterrupt}" />
        <Interval Name="Throwable" Start="{uninterrupt+1}" />
    </Intervals>""")), name
    standup_records[name] = ET.tostring(row, encoding="unicode")

# AnimationEnd Name="ThrowFall" selects the original post-throw get-up move.
after_throw = one_move("StandupAfterThrowFall")
after_throw_attrs = {
    "Name": "StandupAfterThrowFall",
    "Template": "GetUp|AfterThrowFall",
    "FileName": "high_hit_fall.bytes",
    "FirstFrame": "30",
    "Priority": "400",
    "MirrorNode": "NHeel_1",
}
for key, value in after_throw_attrs.items():
    if after_throw.get(key) != value:
        raise SystemExit(f"StandupAfterThrowFall source attribute mismatch: {key}={after_throw.get(key)!r}")
after_throw_events = [(node.tag, dict(node.attrib)) for node in after_throw.find("Events")]
if after_throw_events != [("AnimationEnd", {"Name": "ThrowFall"})]:
    raise SystemExit(f"StandupAfterThrowFall source event changed: {after_throw_events!r}")
after_throw_conditions = [(node.tag, dict(node.attrib)) for node in after_throw.find("Conditions")]
if after_throw_conditions != [("RoundResult", {"Name": "Defeat", "Not": "1"})]:
    raise SystemExit(f"StandupAfterThrowFall source condition changed: {after_throw_conditions!r}")
after_throw_align = after_throw.find("Align")
if after_throw_align is None or after_throw_align.get("Axis") != "X|Z":
    raise SystemExit("StandupAfterThrowFall original X|Z alignment changed")
if [(node.tag, dict(node.attrib)) for node in after_throw_align] != [
    ("Pivot", {"Object": "Nodes", "Part": "NPivot"}),
    ("Position", {"Player": "Me", "Object": "Pivot"}),
]:
    raise SystemExit("StandupAfterThrowFall original NPivot alignment changed")
after_throw_recovery = [
    node for node in after_throw.findall("./Intervals/Interval")
    if node.get("Type") == "Invulnerable" and node.get("Name") == "Recovery"
]
if len(after_throw_recovery) != 1 or dict(after_throw_recovery[0].attrib) != {
    "Type": "Invulnerable", "Name": "Recovery", "End": "40"
}:
    raise SystemExit("StandupAfterThrowFall original Recovery interval changed")
after_throw_raw = re.search(
    rb'<Move\b(?=[^>]*\bName="StandupAfterThrowFall")[^>]*>[\s\S]*?</Move>',
    moves,
)
if after_throw_raw is None:
    raise SystemExit("Could not retain the exact StandupAfterThrowFall XML record")
after_throw_clip = Path(after_throw.get("FileName", "")).stem
if after_throw_clip != "high_hit_fall":
    raise SystemExit(f"Unexpected original after-throw clip: {after_throw_clip}")
after_throw_source_clip = ROOT / "source_data/reactions/high_hit_fall.bytes"
if not after_throw_source_clip.is_file() or after_throw_source_clip.stat().st_size == 0:
    raise SystemExit("Original source_data/reactions/high_hit_fall.bytes is missing")
after_throw_data = {
    "move_name": after_throw.get("Name"),
    "clip": after_throw_clip,
    "first_tick": (int(after_throw.get("FirstFrame")) - 1) * 2,
    "invulnerable_until": int(after_throw_recovery[0].get("End")) * 2,
}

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

expected_throw_fall_names = {
    "ItuSoulPierceHit",
    "LynxSuperSlashHit",
    "LynxToyingWithFoodHit",
    "ElectrocutionHit",
    "KiboHit",
    "ThrowForwardV",
    "ThrowThroughTheBackV",
    "ThrowSuplexV",
    "HoaxenPierceHit",
    "ElectrocutionPowerfieldHit",
}
actual_throw_fall_names = {
    name for name, values in variants.items() if values == {True}
}
if actual_throw_fall_names != expected_throw_fall_names:
    raise SystemExit(
        "Original ThrowFall template membership changed: "
        f"{sorted(actual_throw_fall_names)!r}"
    )

catalog = {
    "source_path": SOURCE_PATH,
    "source_sha256": SOURCE_SHA256,
    "move_name": "PhysicalFall",
    "source_xml": raw_match.group(0).decode("utf-8"),
    "standup_after_throw_xml": after_throw_raw.group(0).decode("utf-8"),
    "standup_after_throw": after_throw_data,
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
struct AfterThrowFall {
    move_name: String,
    clip: String,
    first_tick: u32,
    invulnerable_until: u32,
}
#[derive(Deserialize)]
struct Catalog {
    source_sha256: String,
    move_name: String,
    source_xml: String,
    standup_after_throw_xml: String,
    standup_after_throw: AfterThrowFall,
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

/// Exact source StandupAfterThrowFall move, clip and authored starting tick.
pub(crate) fn standup_after_throw() -> (&'static str, &'static str, u32) {
    let move_data = &catalog().standup_after_throw;
    (&move_data.move_name, &move_data.clip, move_data.first_tick)
}

/// Source Invulnerable/Recovery interval on StandupAfterThrowFall.
pub(crate) fn standup_after_throw_protected(move_name: &str, tick: u32) -> bool {
    let move_data = &catalog().standup_after_throw;
    move_name == move_data.move_name.as_str()
        && tick >= move_data.first_tick
        && tick < move_data.invulnerable_until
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
        for name in [
            "ItuSoulPierceHit",
            "LynxSuperSlashHit",
            "LynxToyingWithFoodHit",
            "ElectrocutionHit",
            "KiboHit",
            "ThrowForwardV",
            "ThrowThroughTheBackV",
            "ThrowSuplexV",
            "HoaxenPierceHit",
            "ElectrocutionPowerfieldHit",
        ] {
            assert_eq!(is_throw_fall(name), Some(true), "{name}");
        }
        assert_eq!(is_throw_fall("Standup"), Some(false));
        assert_eq!(is_throw_fall("not-an-original-move"), None);
        assert!(db.standup_after_throw_xml.contains("AnimationEnd Name=\"ThrowFall\""));
        assert_eq!(
            standup_after_throw(),
            ("StandupAfterThrowFall", "high_hit_fall", 58)
        );
        assert!(standup_after_throw_protected("StandupAfterThrowFall", 58));
        assert!(standup_after_throw_protected("StandupAfterThrowFall", 79));
        assert!(!standup_after_throw_protected("StandupAfterThrowFall", 80));
        assert!(!standup_after_throw_protected("HighHitFall", 79));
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

def replace_once_between(text, before, after, old, new, label):
    if text.count(before) != 1:
        raise SystemExit(f"{label}: expected one opening context, found {text.count(before)}")
    start = text.index(before) + len(before)
    end = text.find(after, start)
    if end < 0:
        raise SystemExit(f"{label}: closing context not found: {after[:140]!r}")
    region = text[start:end]
    count = region.count(old)
    if count != 1:
        raise SystemExit(f"{label}: expected one contextual anchor, found {count}: {old[:140]!r}")
    region = region.replace(old, new, 1)
    return text[:start] + region + text[end:]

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
/// Landing/lying have their own original locks, independent of PhysicalFallBlock.
pub(crate) fn source_landing_allowed(a:&Actor,other:&Actor)->bool{
 !crate::original_mod_namespace::titan_flag(a,other)&&
 !a.status.native_mod_namespace.exists(crate::original_mod_namespace::NO_MOVE_NAMESPACE,crate::original_mod_namespace::NO_MOVE_FLAG)&&
 !other.status.native_mod_namespace.exists(crate::original_mod_namespace::NO_MOVE_NAMESPACE,crate::original_mod_namespace::NO_MOVE_FLAG)&&
 a.armor_id!="BODY_GATEKEEPER"
}
/// Resolve the current original animation, including a selected reaction.
pub(crate) fn current_source_move(a:&Actor)->Option<&'static str>{source_move(a)}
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
 // A known original ThrowFall template excludes PhysicalFall independently of
 // enchantments, slow effects, or the availability of the contact evaluator.
 current_source_move(a).and_then(crate::original_physical_fall::is_throw_fall)==Some(true)||
 a.status.native_clock.local_mod_exists("PhysicalFallBlock")||
 a.status.boss.no_fall>0||
 crate::original_mod_namespace::titan_flag(a,other)||
 a.status.native_mod_namespace.exists(crate::original_mod_namespace::NO_MOVE_NAMESPACE,crate::original_mod_namespace::NO_MOVE_FLAG)||
 other.status.native_mod_namespace.exists(crate::original_mod_namespace::NO_MOVE_NAMESPACE,crate::original_mod_namespace::NO_MOVE_FLAG)
}
fn source_physical_fall_allowed(a:&Actor,other:&Actor,event:&str,standard_skeleton:bool)->Option<bool>{
 if source_physical_fall_mod_blocked(a,other){return Some(false);}
 if !a.enchants.is_empty()||!other.enchants.is_empty()||a.status.slow!=0||other.status.slow!=0{return None;}
 let name=current_source_move(a)?;
 let throw_fall=crate::original_physical_fall::is_throw_fall(name)?;
 let unstable=current_interval_unstable(a)?;
 let block_interval=current_interval_block(a)?;
 // This predicate is called only when both fighters have no active enchants or slow.
 // All recovered WhirlEffectPhysicalFall producers are perk/assist/boss effects;
 // those contexts are deliberately kept on the compatibility path until their
 // original local ModFlag producers are connected.
 let whirl=false;
 let physical_block=a.status.native_clock.local_mod_exists("PhysicalFallBlock")||a.status.boss.no_fall>0;
 Some(crate::original_physical_fall::eligible(crate::original_physical_fall::Context{
  health_zero:a.hp<=0.,hit_name:event,current_animation_throw_fall:throw_fall,
  current_interval_unstable:unstable,current_interval_block:block_interval,
  whirl_effect_physical_fall:whirl,physical_fall_block:physical_block,
  mod_titan:crate::original_mod_namespace::titan_flag(a,other),
  mod_no_move:a.status.native_mod_namespace.exists(crate::original_mod_namespace::NO_MOVE_NAMESPACE,crate::original_mod_namespace::NO_MOVE_FLAG)||
   other.status.native_mod_namespace.exists(crate::original_mod_namespace::NO_MOVE_NAMESPACE,crate::original_mod_namespace::NO_MOVE_FLAG),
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
 // Only an admitted original PhysicalFall contact establishes this
 // provenance; a native solver alone is not an animation identity.
 r.mark_source_physical_fall();
 a.anim=crate::animation::Animator{action:Move::Fall,tick:0,connected:false,hit_mask:0,clock:None};a.reaction=None;
 a.motion.elevation=0.;a.motion.vertical_speed=0.;a.push=0.;a.x=r.x();a.motion.ragdoll=Some(r);a.motion.blend=None;Some(true)
}'''
    def replace_rust_fn(source, marker, replacement, label):
        start = source.find(marker)
        if start < 0:
            raise SystemExit(f"{label}: function marker not found: {marker}")
        brace = source.find("{", start)
        if brace < 0:
            raise SystemExit(f"{label}: function body not found")
        depth = 0
        for index in range(brace, len(source)):
            if source[index] == "{":
                depth += 1
            elif source[index] == "}":
                depth -= 1
                if depth == 0:
                    return source[:start] + replacement + source[index + 1:]
        raise SystemExit(f"{label}: unbalanced function body")
    s = replace_rust_fn(s, "pub(crate) fn physical_hit_native(", new_native,
                        "replace source PhysicalFall native hit function")
    source_wrapper = r'''pub(crate) fn physical_hit_source(a:&mut Actor,other:&Actor,lib:&Library,dir:f32,imp:[f32;3],point:Option<Vec2>,event:&str,blocked:bool)->bool{
 if source_physical_fall_mod_blocked(a,other){return false;}
 // Legacy Ragdolls keep their existing solver until their source body-edge
 // contact path is available; do not reinterpret their partially advanced state.
 if a.motion.ragdoll.as_ref().is_some_and(|r|!r.native_physical()){
  return physical_hit(a,lib,dir,imp,point,event,blocked);
 }
 if a.enchants.is_empty()&&other.enchants.is_empty()&&a.status.slow==0&&other.status.slow==0{
  let standard_skeleton=native_body_regions(a,&pose(a,lib)).is_some();
  if let Some(eligible)=source_physical_fall_allowed(a,other,event,standard_skeleton){
   if !eligible{return false;}
   return start_ragdoll(a,lib,dir,if blocked{imp.map(|v|v*0.2)}else{imp},point);
  }
 }
 physical_hit(a,lib,dir,imp,point,event,blocked)
}'''
    hit_anchor = 'pub fn physical_hit(a:&mut Actor,lib:&Library,dir:f32,imp:[f32;3],point:Option<Vec2>,event:&str,blocked:bool)->bool{'
    s = replace_once(s, hit_anchor, source_wrapper + "\n" + hit_anchor, "source-gated compatibility hit wrapper")
    after_throw_helper = r'''/// Start the original StandupAfterThrowFall move at its authored first frame.
/// The source Align uses NPivot on X|Z; keep the throwfall pose continuous.
fn start_standup_after_throw_fall(a:&mut Actor,lib:&Library)->bool{
 let Some(source)=current_source_move(a) else{return false;};
 if crate::original_physical_fall::is_throw_fall(source)!=Some(true){return false;}
 let (move_name,clip,tick)=crate::original_physical_fall::standup_after_throw();
 if !lib.db.clips.contains_key(clip){return false;}
 let from=current_world(a,lib);
 let frame=lib.sample_at(clip,tick as f32);
 let target=ragdoll::world_points_at(&frame,clip,tick as f32,0.,a.facing,0.);
 let pivot=18usize; // Original mdl_skeleton.xml NPivot; build_ragdoll.py verifies this index.
 let target_x=(from[pivot].x-target[pivot].x).clamp(-ragdoll::WALL,ragdoll::WALL);
 let depth_offset=from[pivot].z-target[pivot].z;
 a.react(Move::Hit,Some((clip,move_name)));
 a.anim.tick=tick;
 a.x=target_x;
 a.motion.kinematic=Some(from);
 a.motion.anchor_x=target_x;
 a.motion.anchor_y=a.motion.elevation;
 a.motion.depth_offset=depth_offset;
 a.motion.blend=None;
 true
}
'''
    s = replace_once(s, "pub fn finish_throw(", after_throw_helper + "\npub fn finish_throw(", "insert source after-throw recovery helper")
    protected_fn = r'''pub fn protected(a:&Actor)->bool{
 a.motion.ragdoll.is_none()&&(
  crate::boss::flight(a)||
  matches!(crate::boss191::source(a),Some("TitanThrowForward"|"TitanThrowForwardV"|"KiboAbilityStartPlayerHit"|"KiboHit"))||
  ragdoll::recovery_protected(a.clip(),a.anim.tick)||
  a.reaction.is_some_and(|(_,_,name)|crate::original_physical_fall::standup_after_throw_protected(name,a.anim.tick))
 )
}'''
    s = replace_rust_fn(s, "pub fn protected(", protected_fn, "bind original after-throw Recovery invulnerability")
    finish_throw_fn = r'''pub fn finish_throw(a:&mut Actor,lib:&Library,round_result_defeat:bool){
 // AnimationEnd Name="ThrowFall" applies to every source move carrying
 // the original ThrowFall template, not only Move::Thrown.
 let throw_fall=current_source_move(a)
  .and_then(crate::original_physical_fall::is_throw_fall)==Some(true);
 let generic_throw=a.anim.action==Move::Thrown;
 if !throw_fall&&!generic_throw{return;}
 if a.anim.frame()+1<lib.len(a.clip()){return;}
 if throw_fall{
  // Original StandupAfterThrowFall requires RoundResult Defeat Not=1.
  if round_result_defeat{return;}
  if start_standup_after_throw_fall(a,lib){return;}
 }
 // Retain the existing physics handoff only for unsupported generic throws.
 if generic_throw{
  let dir=-a.facing;
  if !start_ragdoll(a,lib,dir,[0.,0.,0.],None){
   a.react(if a.hp<=0.{Move::Fall}else{Move::Idle},None);
  }
 }
}'''
    s = replace_rust_fn(s, "pub fn finish_throw(", finish_throw_fn, "use original StandupAfterThrowFall on ThrowFall end")
    test_lib_old = r''' fn library()->Library {
  let mut db:ClipDb=serde_json::from_str(include_str!("../assets/fight/clips.json")).unwrap();
  crate::equipment::add_clips(&mut db);crate::ragdoll::add_clips(&mut db);
  Library{db,pages:vec![],bg:Handle::default(),front:Handle::default()}
 }'''
    test_lib_new = r''' fn library()->Library {
  let mut db:ClipDb=serde_json::from_str(include_str!("../assets/fight/clips.json")).unwrap();
  crate::equipment::add_clips(&mut db);crate::ragdoll::add_clips(&mut db);
  #[derive(serde::Deserialize)]struct Reactions{clips:std::collections::BTreeMap<String,Vec<Vec<[f32;2]>>>}
  let reactions:Reactions=serde_json::from_str(include_str!("../assets/equipment/reactions.json")).unwrap();
  for (name,frames) in reactions.clips{
   let frames=frames.into_iter().map(|points|crate::assets::Frame{page:0,rect:[0.;4],offset:[0.;2],size:[0.;2],points}).collect();
   db.clips.insert(name,crate::assets::Clip{fps:30.,frames});
  }
  Library{db,pages:vec![],bg:Handle::default(),front:Handle::default()}
 }'''
    s = replace_once(s, test_lib_old, test_lib_new, "load original reaction clips in throw recovery tests")
    old_throw_test = r''' #[test]fn authored_throw_releases_into_physics(){
  let lib=library();let mut f=Fight::default();let a=&mut f.actors[0];a.weapon=Weapon::Fists;a.anim.set(Move::Thrown);a.anim.tick=((lib.len(a.clip())-1)*2) as u32;
  advance(a,false,&lib);capture(a,&lib);finish_throw(a,&lib);assert!(a.motion.ragdoll.is_some());assert_eq!(a.anim.action,Move::Fall);
 }'''
    new_throw_tests = r''' #[test]fn authored_throw_fall_uses_original_after_throw_recovery(){
  let lib=library();assert!(lib.db.clips.contains_key("high_hit_fall"));
  let mut f=Fight::default();let a=&mut f.actors[0];a.weapon=Weapon::Fists;a.anim.set(Move::Thrown);
  a.reaction=Some((Move::Thrown,"throw_forward_v","ThrowForwardV"));
  a.anim.tick=((lib.len("throw_forward_v")-1)*2) as u32;
  advance(a,false,&lib);capture(a,&lib);let before=current_world(a,&lib);
  finish_throw(a,&lib,false);
  assert_eq!(a.anim.action,Move::Hit);
  assert_eq!(a.reaction,Some((Move::Hit,"high_hit_fall","StandupAfterThrowFall")));
  assert_eq!(a.anim.tick,58);assert!(a.motion.ragdoll.is_none());assert!(protected(a));
  assert_eq!(before,current_world(a,&lib));
 }
 #[test]fn original_throw_fall_blocks_fallback_physical_hit_during_slow(){
  let lib=library();let mut f=Fight::default();let [a,b]=&mut f.actors;
  a.weapon=Weapon::Fists;
  for name in ["ThrowForwardV","ThrowThroughTheBackV","ItuSoulPierceHit","LynxSuperSlashHit","LynxToyingWithFoodHit","ElectrocutionHit","KiboHit","ThrowSuplexV","HoaxenPierceHit","ElectrocutionPowerfieldHit"]{
   a.react(Move::Thrown,Some(("throw_forward_v",name)));
   a.status.slow=1;
   assert_eq!(current_source_move(a),Some(name));
   assert_eq!(source_physical_fall_allowed(a,b,"Physycal",true),Some(false),"{name}");
   assert!(!physical_hit_source(a,b,&lib,1.,[1.,2.,0.],None,"Physycal",false),"{name}");
   assert!(a.motion.ragdoll.is_none());assert_eq!(a.anim.action,Move::Thrown);
  }
 }
 #[test]fn defeated_throw_fall_does_not_start_get_up(){
  let lib=library();let mut f=Fight::default();let a=&mut f.actors[0];a.weapon=Weapon::Fists;a.anim.set(Move::Thrown);
  a.reaction=Some((Move::Thrown,"throw_forward_v","ThrowForwardV"));
  a.anim.tick=((lib.len("throw_forward_v")-1)*2) as u32;a.hp=0.;
  advance(a,false,&lib);capture(a,&lib);finish_throw(a,&lib,true);
  assert_eq!(a.anim.action,Move::Thrown);assert!(a.motion.ragdoll.is_none());
 }'''
    s = replace_once(s, old_throw_test, new_throw_tests, "test original post-throw recovery and defeated pose")
    old_continuity_test = r''' #[test]fn ordinary_throw_handoff_preserves_visible_pose(){
  let mut db:crate::assets::ClipDb=serde_json::from_str(include_str!("../assets/fight/clips.json")).unwrap();
  crate::equipment::add_clips(&mut db);crate::ragdoll::add_clips(&mut db);
  let lib=Library{db,pages:vec![],bg:Handle::default(),front:Handle::default()};
  let mut a=Actor::new(0.,1.,crate::inventory::Weapon::Fists);
  a.anim.set(Move::Thrown);
  a.anim.tick=((lib.len(a.clip())-1)*2) as u32;
  advance(&mut a,false,&lib);capture(&mut a,&lib);capture(&mut a,&lib);
  let expected=native_throw_clip(a.clip());let before=current_world(&a,&lib);
  finish_throw(&mut a,&lib);
  let r=a.motion.ragdoll.as_ref().unwrap();
  assert_eq!(r.native_physical(),expected);
  assert_eq!(r.world(),before);
 }'''
    new_continuity_test = r''' #[test]fn ordinary_throw_handoff_uses_original_standup_after_throwfall(){
  let mut db:crate::assets::ClipDb=serde_json::from_str(include_str!("../assets/fight/clips.json")).unwrap();
  crate::equipment::add_clips(&mut db);crate::ragdoll::add_clips(&mut db);
  #[derive(serde::Deserialize)]struct Reactions{clips:std::collections::BTreeMap<String,Vec<Vec<[f32;2]>>>}
  let reactions:Reactions=serde_json::from_str(include_str!("../assets/equipment/reactions.json")).unwrap();
  for (name,frames) in reactions.clips{
   let frames=frames.into_iter().map(|points|crate::assets::Frame{page:0,rect:[0.;4],offset:[0.;2],size:[0.;2],points}).collect();
   db.clips.insert(name,crate::assets::Clip{fps:30.,frames});
  }
  let lib=Library{db,pages:vec![],bg:Handle::default(),front:Handle::default()};
  let mut a=Actor::new(0.,1.,crate::inventory::Weapon::Fists);
  a.anim.set(Move::Thrown);
  a.anim.tick=((lib.len(a.clip())-1)*2) as u32;
  advance(&mut a,false,&lib);capture(&mut a,&lib);capture(&mut a,&lib);
  assert!(native_throw_clip(a.clip()));
  let before=current_world(&a,&lib);
  finish_throw(&mut a,&lib,false);
  assert_eq!(a.anim.action,Move::Hit);
  assert_eq!(a.reaction,Some((Move::Hit,"high_hit_fall","StandupAfterThrowFall")));
  assert_eq!(a.anim.tick,58);
  assert!(a.motion.ragdoll.is_none());
  assert!(protected(&a));
  assert_eq!(current_world(&a,&lib),before);
 }'''
    s = replace_once(s, old_continuity_test, new_continuity_test,
                     "validate source StandupAfterThrowFall instead of reconstructed throw ragdoll")
    s = replace_once(s,
        "pub fn advance(a:&mut Actor,first_half:bool,lib:&Library){",
        """pub fn advance(a:&mut Actor,first_half:bool,lib:&Library){
 let landing_allowed=source_landing_allowed(a,a);
 let defeat=a.hp<=0.;
 advance_with_landing_gate(a,first_half,lib,landing_allowed,defeat,false);
}
pub(crate) fn advance_with_landing_gate(a:&mut Actor,first_half:bool,lib:&Library,landing_allowed:bool,round_defeat:bool,round_timeout:bool){""",
        "bind original landing context to physics update")
    s = replace_once(s, "r.step();a.x=r.x();",
        "r.step_with_landing_gate(landing_allowed);a.x=r.x();",
        "pass source landing gate to physical state update")
    s = replace_once(s,
        "if a.hp>0.&&r.ready_for_recovery(){recover(a,lib,r,first_half);}else{a.motion.ragdoll=Some(r);}",
        """let ready=if r.native_physical(){
   r.ready_for_source_recovery(landing_allowed,round_defeat,round_timeout)
  }else{r.ready_for_recovery()};
  // The host KO controller cannot animate a zero-health fighter getting up.
  if a.hp>0.&&ready{recover(a,lib,r,first_half);}else{a.motion.ragdoll=Some(r);}""",
        "gate live native recovery by original round and modifier predicates")
    # Reuse the already imported native arena Wall/Width in the existing
    # standard movement adapter. Compute bounds before borrowing MotionState.
    # Do not infer native camera restrictions or special boss movement rules.
    s = replace_once(s,
        "pub(crate) fn set_physical_arena(a:&mut Actor,arena:&str){",
        """pub(crate) fn clamp_arena_x(a:&Actor,x:f32)->f32{
 let [left,right]=arena_bounds(a);x.clamp(left,right)
}
pub(crate) fn set_physical_arena(a:&mut Actor,arena:&str){""",
        "shared original arena X clamp")
    s = replace_once(s,
        "if let Some(r)=&mut a.motion.ragdoll{if r.native_physical(){r.set_native_bounds(bounds);}}",
        "if let Some(r)=&mut a.motion.ragdoll{r.set_native_bounds(bounds);}",
        "refresh source bounds for existing body solvers")
    s = replace_once(s,
        "pub(crate) fn advance_with_landing_gate(a:&mut Actor,first_half:bool,lib:&Library,landing_allowed:bool,round_defeat:bool,round_timeout:bool){",
        """pub(crate) fn advance_with_landing_gate(a:&mut Actor,first_half:bool,lib:&Library,landing_allowed:bool,round_defeat:bool,round_timeout:bool){
 let [arena_left,arena_right]=arena_bounds(a);""",
        "capture source arena before updating motion state")
    for old in ("(a.x+delta*a.facing+a.push*DT+shift)", "(a.x+root_remaining)"):
        s = replace_once(s,old+".clamp(-ragdoll::WALL,ragdoll::WALL)",
            old+".clamp(arena_left,arena_right)", "source arena movement: "+old)
    for old in ("(r.anchor(back).x-target.points[anchor][0]*a.facing)",
                "(target_x+root)", "(from[pivot].x-target[pivot].x)"):
        s = replace_once(s,old+".clamp(-ragdoll::WALL,ragdoll::WALL)",
            "clamp_arena_x(a,"+old[1:-1]+")", "source arena recovery: "+old)
    s = replace_once(s,
        "if !native_throw{r.kick(point,vector+extra,dir);}",
        "r.set_native_bounds(a.motion.physical_arena);if !native_throw{r.kick(point,vector+extra,dir);}",
        "retain arena bounds for fallback body simulation")
    s = replace_once(s,
        "ragdoll::stabilize_recovery(&mut p,&blend.from,&target,blend.progress());",
        "ragdoll::stabilize_recovery(&mut p,&blend.from,&target,blend.progress(),[arena_left,arena_right]);",
        "keep legacy recovery projection inside the same arena")
    for actor,coord in (("a","a.x-sign*shift"),("b","b.x+sign*shift"),
                        ("a","ax-sign*right"),("b","bx+sign*left")):
        s = replace_once(s,"("+coord+").clamp(-420.,420.)",
            "clamp_arena_x("+actor+","+coord+")", "source arena separation: "+coord)
    return s+r'''
#[cfg(test)]mod source_body_arena_tests{
 use super::*;
 #[test]fn source_arena_clamps_preserve_positions_outside_old_420_limit(){
  let mut a=Actor::new(0.,1.,crate::inventory::Weapon::Fists);
  set_physical_arena(&mut a,"dojo");
  assert_eq!(arena_bounds(&a),[-680.,680.]);
  assert_eq!(clamp_arena_x(&a,600.),600.);
  assert_eq!(clamp_arena_x(&a,-700.),-680.);
  assert_eq!(clamp_arena_x(&a,700.),680.);
  set_physical_arena(&mut a,"bamboo_grove");
  assert_eq!(clamp_arena_x(&a,700.),700.);
  set_physical_arena(&mut a,"");
  assert_eq!(arena_bounds(&a),[-ragdoll::WALL,ragdoll::WALL]);
 }
}
'''
edit("src/physics.rs", physics)

def landing_ragdoll(s):
    s = replace_once(s,"native_physical:bool,", "native_physical:bool, source_physical_fall:bool,",
        "retain original PhysicalFall entry provenance")
    s = replace_once(s,"native_physical:false", "native_physical:false,source_physical_fall:false",
        "do not identify compatibility ragdolls as source PhysicalFall")
    s = replace_once(s,
        "fn physical_bounds(&self)->[f32;2]{if self.native_physical{self.native_bounds.unwrap_or([-WALL,WALL])}else{[-WALL,WALL]}}",
        "fn physical_bounds(&self)->[f32;2]{self.native_bounds.filter(|b|b[0].is_finite()&&b[1].is_finite()&&b[0]<b[1]).unwrap_or([-WALL,WALL])}",
        "use one source arena for native and compatibility body coordinates")
    s = replace_once(s,
        "fn boundaries(points: &mut [Vec3;N], grounded: &mut [bool;N], walled: &mut [bool;N]) {",
        "fn boundaries(points: &mut [Vec3;N], grounded: &mut [bool;N], walled: &mut [bool;N], bounds:[f32;2]) {",
        "pass source bounds to compatibility contact projection")
    s = replace_once(s,"let dx=p.x.clamp(-WALL+c.radius,WALL-c.radius)-p.x;",
        "let radius=c.radius.min((bounds[1]-bounds[0])*0.5);let dx=p.x.clamp(bounds[0]+radius,bounds[1]-radius)-p.x;",
        "retain compatibility contact radius with source wall coordinates")
    s = replace_once(s,"let d=data(); let r=rig(); let com0=self.points[d.com];let backup=self.points;",
        "let body_bounds=self.physical_bounds();let d=data(); let r=rig(); let com0=self.points[d.com];let backup=self.points;",
        "capture body bounds before mutably borrowing node positions")
    s = replace_once(s,"derived(&mut self.points);boundaries(&mut self.points,&mut floor,&mut walls);}",
        "derived(&mut self.points);boundaries(&mut self.points,&mut floor,&mut walls,body_bounds);}",
        "use source walls in compatibility constraint iterations")
    s = replace_once(s,
        "let mut floor=[false;N];let mut walls=[false;N]; boundaries(&mut self.points,&mut floor,&mut walls);derived(&mut self.points);",
        "let bounds=self.physical_bounds();let mut floor=[false;N];let mut walls=[false;N]; boundaries(&mut self.points,&mut floor,&mut walls,bounds);derived(&mut self.points);",
        "preserve source walls during compatibility body contact")
    s = replace_once(s,"pub fn stabilize_recovery(p:&mut [Vec3;N],from:&[Vec3;N],to:&[Vec3;N],u:f32){",
        "pub fn stabilize_recovery(p:&mut [Vec3;N],from:&[Vec3;N],to:&[Vec3;N],u:f32,bounds:[f32;2]){",
        "source walls for compatibility recovery blend")
    s = replace_once(s,
        """let wall=WALL-c.radius;
            let lo=(-wall).min(a.x)*(1.-w)+(-wall).min(b.x)*w;
            let hi=wall.max(a.x)*(1.-w)+wall.max(b.x)*w;""",
        """let radius=c.radius.min((bounds[1]-bounds[0])*0.5);
            let left=bounds[0]+radius;let right=bounds[1]-radius;
            let lo=left.min(a.x)*(1.-w)+left.min(b.x)*w;
            let hi=right.max(a.x)*(1.-w)+right.max(b.x)*w;""",
        "retain endpoint continuity at actual source walls")
    s = replace_once(s, "    pub fn step(&mut self) {",
        """    pub fn step(&mut self) { self.step_with_landing_gate(true); }
    pub(crate) fn step_with_landing_gate(&mut self,landing_allowed:bool) {""",
        "separate live source landing gate from compatibility step")
    s = replace_once(s,
        """        let phase_before=self.phase;
        if self.phase==Phase::Falling && (y<=rules.ground_y || self.age>=rules.ground_timeout*RATE) {self.phase=Phase::GroundHit;}
        if self.phase==Phase::GroundHit && (!self.native_physical||phase_before==Phase::GroundHit) && self.delta_com.y.abs()<=rules.lying_delta && (y<=rules.lying_y || self.age>=rules.lying_timeout*RATE) {self.phase=Phase::Lying;}""",
        """        if self.native_physical {
            self.phase=native_landing_phase(self.phase,self.age,y,self.delta_com.y,landing_allowed,rules);
        } else {
            if self.phase==Phase::Falling && (y<=rules.ground_y || self.age>=rules.ground_timeout*RATE) {self.phase=Phase::GroundHit;}
            if self.phase==Phase::GroundHit && self.delta_com.y.abs()<=rules.lying_delta && (y<=rules.lying_y || self.age>=rules.lying_timeout*RATE) {self.phase=Phase::Lying;}
        }""",
        "evaluate exact source landing transitions one phase per fixed step")
    s = replace_once(s,
        "return self.phase==Phase::Lying&&(self.delta_com.x.abs()<=r.recovery_dx||self.age>=r.recovery_timeout*RATE)||self.age>=MAX_AGE;",
        "return self.ready_for_source_recovery(true,false,false);",
        "remove reconstructed MAX_AGE bypass from verified native recovery")
    return s+r'''
/// Standup / StandupBack share the same source eligibility; their Y
/// comparisons select the existing authored front/back clips via back().
/// PhysicalAfterThrow is a separate original branch, not inferred here.
fn native_recovery_eligible(phase:Phase,age:u32,dx:f32,allowed:bool,defeat:bool,timeout:bool,r:&Rules)->bool{
    allowed&&(!defeat||timeout)&&phase==Phase::Lying&&
        ((dx>=-r.recovery_dx&&dx<=r.recovery_dx)||age>=r.recovery_timeout)
}
impl Ragdoll{
    pub(crate) fn mark_source_physical_fall(&mut self){
        if self.native_physical{self.source_physical_fall=true;}
    }
    /// Read the live source-bound phase only for an admitted original
    /// PhysicalFall. Unknown physical entry paths remain unresolved.
    pub(crate) fn source_physical_move(&self)->Option<&'static str>{
        if !self.native_physical||!self.source_physical_fall{return None}
        Some(match self.phase{
            Phase::Falling=>"PhysicalFall",
            Phase::GroundHit=>"PhysicalGroundHit",
            Phase::Lying=>"PhysicalLying",
        })
    }
    pub(crate) fn ready_for_source_recovery(&self,allowed:bool,defeat:bool,timeout:bool)->bool{
        native_recovery_eligible(self.phase,self.age,self.delta_com.x,allowed,defeat,timeout,&data().rules)
    }
}
#[cfg(test)]mod original_standup_predicate_tests{
 use super::*;
 #[test]fn source_standup_round_result_and_modifier_locks(){
  let r=&data().rules;
  assert_eq!((r.recovery_dx,r.recovery_timeout),(3.,180));
  assert!(native_recovery_eligible(Phase::Lying,1,0.,true,false,false,r));
  assert!(!native_recovery_eligible(Phase::Lying,180,0.,true,true,false,r));
  assert!(native_recovery_eligible(Phase::Lying,180,0.,true,true,true,r));
  assert!(!native_recovery_eligible(Phase::Lying,MAX_AGE,0.,false,false,true,r));
  assert!(!native_recovery_eligible(Phase::GroundHit,MAX_AGE,0.,true,false,false,r));
  assert!(!native_recovery_eligible(Phase::Falling,MAX_AGE,0.,true,false,false,r));
 }
 #[test]fn source_standup_horizontal_displacement_or_age(){
  let r=&data().rules;
  for dx in [-3.,3.]{
   assert!(native_recovery_eligible(Phase::Lying,179,dx,true,false,false,r));
  }
  for dx in [-3.01,3.01]{
   assert!(!native_recovery_eligible(Phase::Lying,179,dx,true,false,false,r));
   assert!(native_recovery_eligible(Phase::Lying,180,dx,true,false,false,r));
  }
 }
}
/// Standard native physical states: one original EveryFrame selection, with
/// Floor->COM and Previous COM->COM in port Y-up space. No legacy cascade.
/// The fixed physics step is 60 Hz; age counts physical frames, not render frames.
fn native_landing_phase(phase:Phase,age:u32,y:f32,dy:f32,allowed:bool,r:&Rules)->Phase{
    if !allowed{return phase;}
    match phase{
        Phase::Falling if y<=r.ground_y||age>=r.ground_timeout=>Phase::GroundHit,
        Phase::GroundHit if dy>=-r.lying_delta&&dy<=r.lying_delta&&
            (y<=r.lying_y||age>=r.lying_timeout)=>Phase::Lying,
        _=>phase,
    }
}
#[cfg(test)]mod original_landing_tests{
 use super::*;
 #[test]fn source_physical_identity_requires_verified_entry_and_tracks_phase(){
  let db:ClipDb=serde_json::from_str(include_str!("../assets/fight/clips.json")).unwrap();
  let world=world_points(&db.clips["stance_idle"].frames[0],"stance_idle",0,0.,1.,0.);
  let mut legacy=Ragdoll::new(world,Some(&world));
  legacy.mark_source_physical_fall();
  assert_eq!(legacy.source_physical_move(),None);
  let mut native=Ragdoll::new_native(world,&world);
  assert_eq!(native.source_physical_move(),None);
  native.mark_source_physical_fall();
  assert_eq!(native.source_physical_move(),Some("PhysicalFall"));
  native.phase=native_landing_phase(native.phase,120,0.,0.,true,&data().rules);
  assert_eq!(native.source_physical_move(),Some("PhysicalGroundHit"));
  native.phase=native_landing_phase(native.phase,240,0.,0.,true,&data().rules);
  assert_eq!(native.source_physical_move(),Some("PhysicalLying"));
 }
 #[test]fn source_landing_height_age_and_previous_phase(){
  let r=&data().rules;
  assert_eq!((r.ground_y,r.ground_timeout,r.lying_y,r.lying_timeout,r.lying_delta),(45.,120,30.,240,1.));
  assert_eq!(native_landing_phase(Phase::Falling,119,45.01,0.,true,r),Phase::Falling);
  assert_eq!(native_landing_phase(Phase::Falling,0,45.,0.,true,r),Phase::GroundHit);
  assert_eq!(native_landing_phase(Phase::Falling,120,100.,0.,true,r),Phase::GroundHit);
  assert_eq!(native_landing_phase(Phase::Falling,240,0.,0.,true,r),Phase::GroundHit);
  assert_eq!(native_landing_phase(Phase::GroundHit,239,30.01,0.,true,r),Phase::GroundHit);
  for dy in [-1.,1.]{
   assert_eq!(native_landing_phase(Phase::GroundHit,1,30.,dy,true,r),Phase::Lying);
   assert_eq!(native_landing_phase(Phase::GroundHit,240,100.,dy,true,r),Phase::Lying);
  }
  for dy in [-1.01,1.01]{
   assert_eq!(native_landing_phase(Phase::GroundHit,240,0.,dy,true,r),Phase::GroundHit);
  }
 }
 #[test]fn source_landing_modifiers_gate_both_transitions(){
  let r=&data().rules;
  let mut f=crate::core::Fight::default();let [a,b]=&mut f.actors;
  assert!(crate::physics::source_landing_allowed(a,b));
  use crate::original_mod_namespace as ns;
  for (space,flag) in [(ns::TITAN_NAMESPACE,ns::TITAN_FLAG),(ns::NO_MOVE_NAMESPACE,ns::NO_MOVE_FLAG)]{
   let id=b.status.native_mod_namespace.register(space,flag);
   let allowed=crate::physics::source_landing_allowed(a,b);
   assert!(!allowed);
   assert_eq!(native_landing_phase(Phase::Falling,120,0.,0.,allowed,r),Phase::Falling);
   assert_eq!(native_landing_phase(Phase::GroundHit,240,0.,0.,allowed,r),Phase::GroundHit);
   assert!(b.status.native_mod_namespace.remove_finished(space,id));
   assert!(crate::physics::source_landing_allowed(a,b));
  }
  a.armor_id="BODY_GATEKEEPER".into();
  assert!(!crate::physics::source_landing_allowed(a,b));
 }
}
'''
edit("src/ragdoll.rs",landing_ragdoll)

def core(s):
    s = replace_once(
        s,
        """  let mut pending=false;let mut all_settled=true;
  for a in &mut f.actors{""",
        """  let round_hp=[f.actors[0].hp,f.actors[1].hp];
  let mut pending=false;let mut all_settled=true;
  for (i,a) in f.actors.iter_mut().enumerate(){""",
        "derive original round result for ended throw recovery",
    )
    s = replace_once_between(
        s,
        "for (i,a) in f.actors.iter_mut().enumerate(){",
        ' if !matches!(a.reaction,Some((Move::Thrown,c,_)) if c.starts_with("boss191_")){physics::finish_throw(a,&lib);}',
        "physics::finish_throw(a,&lib);",
        "physics::finish_throw(a,&lib,a.hp<=0.&&round_hp[1-i]>a.hp);",
        "pass original Defeat result in ended round inside the per-actor loop",
    )
    s = replace_once(
        s,
        """ if !matches!(a.reaction,Some((Move::Thrown,c,_)) if c.starts_with("boss191_")){physics::finish_throw(a,&lib);}
 if !matches!(b.reaction,Some((Move::Thrown,c,_)) if c.starts_with("boss191_")){physics::finish_throw(b,&lib);}""",
        """ let a_defeated=a.hp<=0.&&b.hp>a.hp;
 let b_defeated=b.hp<=0.&&a.hp>b.hp;
 if !matches!(a.reaction,Some((Move::Thrown,c,_)) if c.starts_with("boss191_")){physics::finish_throw(a,&lib,a_defeated);}
 if !matches!(b.reaction,Some((Move::Thrown,c,_)) if c.starts_with("boss191_")){physics::finish_throw(b,&lib,b_defeated);}""",
        "pass original per-fighter Defeat result into throw recovery",
    )
    s = replace_once(s,
        "  let round_hp=[f.actors[0].hp,f.actors[1].hp];",
        """  let round_hp=[f.actors[0].hp,f.actors[1].hp];
  let landing_gates=[physics::source_landing_allowed(&f.actors[0],&f.actors[1]),physics::source_landing_allowed(&f.actors[1],&f.actors[0])];
  let recovery_timeout=f.remaining==0;""",
        "read original landing locks from both fighter registries in ended round")
    s = replace_once(s,"physics::advance(a,first,&lib);\n",
        "physics::advance_with_landing_gate(a,first,&lib,landing_gates[i],round_hp[i]<round_hp[1-i],recovery_timeout);\n",
        "pass original landing gates in ended round")
    s = replace_once(s,"physics::advance(a,first,&lib);physics::advance(b,first,&lib);",
        """let a_landing=physics::source_landing_allowed(a,b);
  let b_landing=physics::source_landing_allowed(b,a);
  physics::advance_with_landing_gate(a,first,&lib,a_landing,false,false);physics::advance_with_landing_gate(b,first,&lib,b_landing,false,false);""",
        "pass original landing gates in active round")
    s = replace_once(s,
        """if let Some(arena)=arena.or_else(||session.stage.is_none().then_some("autumn")){
  let arena=if arena=="dojo"{"autumn"}else{arena};
  for a in &mut f.actors{physics::set_physical_arena(a,arena);}
 }""",
        """let arena=arena.or_else(||session.stage.is_none().then_some("autumn"));
 let arena=match arena{Some("dojo")=>Some("autumn"),other=>other};
 for a in &mut f.actors{physics::set_physical_arena(a,arena.unwrap_or(""));}""",
        "clear stale arena limits if the new arena cannot be resolved")
    s = replace_once(s,
        "(a.x+a.facing*45.).clamp(-crate::ragdoll::WALL,crate::ragdoll::WALL)",
        "physics::clamp_arena_x(b,a.x+a.facing*45.)",
        "keep existing throw placement adapter within source arena")
    return s
edit("src/core.rs", core)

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
  None=>if physics::physical_hit_source(victim,attacker,lib,hit.direction,hit.impulse,Some(hit.point),hit.reaction,hit.blocked){return;},
 }'''
    s = replace_once(s, old, new, "source PhysicalFall eligibility result")
    # The source standard skeleton lists only 13 Collisible edges. Even when
    # an attack lacks a recovered native event/impulse mapping, the fallback
    # melee CCD can use that exact target list at both ends of its sweep.
    # Do not zip a source list with a compatibility list when modes change.
    s = replace_once(s,
        " let targets:Vec<_>=b0.targets.iter().zip(&b1.targets).map(|(p,q)|(p.shape.at(q.shape,w.lo),p.shape.at(q.shape,w.hi),q.head,q.legs)).collect();",
        """ let (targets0,targets1)=melee_target_lists(b0,b1);
 let targets:Vec<_>=targets0.iter().zip(targets1).map(|(p,q)|(p.shape.at(q.shape,w.lo),p.shape.at(q.shape,w.hi),q.head,q.legs)).collect();""",
        "use original collidable edges for standard-skeleton fallback melee sweeps")
    s = replace_once(s,
        "/// Sweep only the active portion; a zero-time opening boundary is tested as a pose,",
        """/// A sweep must retain the same ordered edge identity at both endpoints.
fn melee_target_lists<'a>(start:&'a Snapshot,end:&'a Snapshot)->(&'a [Target],&'a [Target]){
 match (&start.native_targets,&end.native_targets){
  (Some(a),Some(b)) if a.len()==crate::original_edge_contact::body().len()&&b.len()==a.len()=>(a.as_slice(),b.as_slice()),
  _=>(start.targets.as_slice(),end.targets.as_slice()),
 }
}
/// Sweep only the active portion; a zero-time opening boundary is tested as a pose,""",
        "preserve source collision edge identity across both sampled poses")
    return s+r'''
#[cfg(test)]mod source_standard_melee_targets_tests{
 use super::*;
 fn target(x:f32,head:bool,legs:bool)->Target{
  Target{shape:Segment{a:Vec2::new(x,0.),b:Vec2::new(x,1.),radius:1.},head,legs}
 }
 fn snapshot_with_source(native:bool,offset:f32)->Snapshot{
  let source:Vec<_>=crate::original_edge_contact::body().iter().enumerate()
   .map(|(i,e)|target(i as f32+offset,e.head,e.legs)).collect();
  let mut legacy=source.clone();
  for i in 0..8{legacy.push(target(100.+i as f32+offset,false,false));}
  Snapshot{x:offset,targets:legacy,native_targets:native.then_some(source),edges:BTreeMap::new(),surface:vec![]}
 }
 #[test]fn standard_fallback_melee_uses_only_original_edges_in_source_order(){
  let a=snapshot_with_source(true,0.);let b=snapshot_with_source(true,10.);
  let (p,q)=melee_target_lists(&a,&b);
  assert_eq!(p.len(),13);assert_eq!(q.len(),13);
  for (i,e) in crate::original_edge_contact::body().iter().enumerate(){
   assert_eq!(p[i].shape.a.x,i as f32);assert_eq!(q[i].shape.a.x,i as f32+10.);
   assert_eq!((p[i].head,p[i].legs),(e.head,e.legs));
   assert_eq!((q[i].head,q[i].legs),(e.head,e.legs));
  }
  let groin=crate::original_edge_contact::body().iter().position(|e|e.name=="EGroin").unwrap();
  assert!(p[groin].legs&&q[groin].legs);
 }
 #[test]fn unsupported_or_mixed_skeleton_mode_retains_matching_compatibility_lists(){
  let a=snapshot_with_source(true,0.);let b=snapshot_with_source(false,10.);
  for (p,q) in [melee_target_lists(&a,&b),melee_target_lists(&b,&a),melee_target_lists(&b,&b)]{
   assert_eq!(p.len(),21);assert_eq!(q.len(),21);
  }
  let mut c=snapshot_with_source(true,0.);c.native_targets.as_mut().unwrap().pop();
  let (p,q)=melee_target_lists(&a,&c);assert_eq!(p.len(),21);assert_eq!(q.len(),21);
 }
}
'''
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
        "TimeShift, Itu and Freeze register an independent original PhysicalFallBlock lifetime; existing no-fall timer retained for compatibility producers",
        "A supported native miss no longer falls through to the reconstructed PhysicalFall gate",
        "All known original ThrowFall template moves reject PhysicalFall before native or compatibility contact selection, including slow and enchanted contexts; unknown identities retain fallback",
        "The same source predicate gates the legacy standard-skeleton hit path when both fighters have no active enchantments or slow effects",
        "Original 13 body colliders remain available against an already-active native Ragdoll for source-gated repeat hits",
        "Standard-skeleton fallback melee CCD now uses the same ordered 13 source Collisible edges and original HeadDefense/Legs labels at both sweep endpoints, not eight non-collidable arm/finger helpers; unsupported or mixed skeleton modes retain matched compatibility lists",
        "Native PhysicalGroundHit and PhysicalLying now validate complete original conditions, EveryFrame, priority, locks and source sound action; fixed 60 Hz phase transitions require global MOD_TITAN/MOD_NO_MOVE absence and standard native rig armor lock",
        "Standup and StandupBack complete XML predicates, source intervals, direction and anchors validated; native PhysicalLying recovery uses global locks, not Defeat or Timeout, COM X delta within [-3,3] or physical frame >=180, without legacy MAX_AGE override",
        "AnimationEnd ThrowFall is dispatched for all ten original ThrowFall template moves and selects StandupAfterThrowFall at FirstFrame 30 with NPivot X|Z alignment",
        "StandupAfterThrowFall Recovery invulnerability is read from the original End=40 interval; defeated fighters remain in the final ThrowFall pose",
        "PERK_NO_MOVE registers the original Raid_Bosses MOD_NO_MOVE namespace flag at round start; the PhysicalFall predicate checks both fighters",
    ],
    "arena_binding": {"source":"original_physical_arena::bounds / 96 XML Wall and Width records", "floor":"native node plane Y=0 unchanged; XML Floor is not assumed to be world-space altitude", "scope":"body movement, recovery, separation, ordinary throw placement and compatibility body wall contacts; special camera and boss paths not established"},
    "landing_source_records": landing_records,
    "standup_source_records": standup_records,
    "after_throw_recovery": {
        "move": after_throw_data["move_name"],
        "clip": after_throw_data["clip"],
        "first_tick": after_throw_data["first_tick"],
        "invulnerable_until": after_throw_data["invulnerable_until"],
        "event": "AnimationEnd ThrowFall",
        "condition": "RoundResult Defeat Not=1",
        "alignment": "NPivot X|Z",
    },
    "limitations": [
        "The generic PhysicalAfterThrow branch referenced by Standup/StandupBack remains unresolved; only the explicit StandupAfterThrowFall animation-end path is wired",
        "Standup source predicates are live for standard native PhysicalLying; existing front/back tie choice, positive-HP host guard, timeout/defeat derivation, alignment/direction adapter and recovery blend remain port compatibility behavior; exact native priority tie, zero-health round result and blend/event execution are not claimed",
        "The source ModExpires Player=Me Name=ThornHit event is retained as evidence but not wired; its PERK_RULE_THORNS producer is a non-transfer trial rule",
        "The exact native path is limited to verified standard-skeleton contacts with no active enchantments or slow effects; WhirlEffectPhysicalFall producer contexts remain outside this path",
        "PhysicalFallBlock has a separate source-validated lifetime for TimeShift, Itu and Freeze; the coarse no-fall timer remains a compatibility gate, and other area, Wrath, Chaos and boss ModFlag producers remain unbound",
        "Only the original PERK_NO_MOVE producer is connected for Raid_Bosses MOD_NO_MOVE; other namespace producers remain unbound",
        "Native landing uses existing Floor/COM coordinate adapters; full COM membership, PhysicalFallSuperHit producer and exact GroundHit audio dispatch remain to verify; legacy unsupported rigs and finite-value failsafe unchanged",
        "Fallback melee time-of-impact and weapon surface sweep remain reconstructed; projectile contacts, degenerate cached-line state, special rigs and original inter-fighter separation are not changed",
        "Original arena Wall/Width coordinates now feed the existing body movement/recovery/separation and compatibility wall adapters; native camera-derived limits, boss/magic/AI wall consumers and cloth coupling remain separate and unverified",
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
    "native gate connected; original after-throw recovery connected at tick",
    after_throw_data["first_tick"],
)
