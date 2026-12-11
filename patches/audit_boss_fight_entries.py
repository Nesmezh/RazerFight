#!/usr/bin/env python3
"""Audit boss loads, declared entry moves, and prepared clip availability."""
import argparse
import collections
import json
import os
from pathlib import Path
import xml.etree.ElementTree as ET


PHASES = ("StanceLeft", "StanceRight", "StartIdleStance", "TitanStartIdleStance")
BOSS_TYPES = {"BOSS", "BOSSES", "BOSSES_REPLAYABLE", "FINAL_BATTLE", "RAID"}


def parse(path):
    return ET.parse(path).getroot()


def source_path(directory, filename):
    exact = directory / filename
    if exact.is_file():
        return exact
    matches = sorted(directory.glob(Path(filename).stem + "_*.xml"))
    if len(matches) > 1:
        raise ValueError(f"Ambiguous source for {filename}: {matches}")
    return matches[0] if matches else None


def templates(document):
    return {entry.get("Name"): entry for entry in document.findall("./Warriors/Templates/Template")
            if entry.get("Name")}


def weapons(document):
    return {entry.get("Name"): entry.get("SubType") for entry in document.findall("./Items/Item")
            if entry.get("Type") == "Weapon" and entry.get("Name")}


def warrior_weapons(warrior, catalog, template_catalog):
    visited = set()
    while warrior is not None:
        direct = sorted({item.get("Name") for item in warrior.findall("./Items/Item")
                         if item.get("Name") in catalog})
        if direct:
            return direct
        parent = warrior.get("Template")
        if parent in visited:
            break
        visited.add(parent)
        warrior = template_catalog.get(parent)
    return []


def selector_tree(node):
    return {"tag": node.tag, "attributes": dict(node.attrib),
            "children": [selector_tree(child) for child in node]}


def declared_entries(document, cinematic, fight_clips):
    by_subtype = collections.defaultdict(list)
    by_item = collections.defaultdict(list)
    seen = set()
    for move in document.iter("Move"):
        phases = sorted(set(PHASES).intersection(move.get("Template", "").split("|")))
        if not phases or not move.get("FileName") or not move.get("Name"):
            continue
        clip = Path(move.get("FileName")).stem.casefold()
        poses = cinematic["clips"].get(clip, [])
        roots = cinematic["root_tracks"].get(clip, [])
        fight_frames = fight_clips.get(clip, {}).get("frames", [])
        record = {
            "move": move.get("Name"), "clip": clip, "phases": phases,
            "first_frame": move.get("FirstFrame"), "end_frame": move.get("EndFrame"),
            "mid_frames": move.get("MidFrames"), "priority": move.get("Priority"),
            "ends_stage": move.get("EndsStage") == "1",
            "cinematic_frames": len(poses) if len(poses) == len(roots) else 0,
            "battle_frames": len(fight_frames),
            "selectors": [selector_tree(child) for child in move if child.tag in {"Locks", "Conditions"}],
        }
        key = json.dumps(record, sort_keys=True)
        if key in seen:
            continue
        seen.add(key)
        for condition in move.findall("./Locks//Item"):
            if condition.get("Type") != "Weapon" or condition.get("Not") == "1":
                continue
            item = condition.get("Name")
            if item:
                if record not in by_item[item]:
                    by_item[item].append(record)
                continue
            for subtype in condition.get("SubType", "").split("|"):
                if subtype and record not in by_subtype[subtype]:
                    by_subtype[subtype].append(record)
    return by_subtype, by_item


def encounter_rows(document, origin, catalog, template_catalog, cinematic, entries):
    by_subtype, by_item = entries
    for zone in document.findall("./Zones/Zone"):
        for battle in zone.findall("./Battle"):
            alias = battle.get("Alias", battle.get("Name", ""))
            mode = battle.get("Type", "")
            if mode not in BOSS_TYPES and not alias.upper().startswith(("BOSS_", "RAIDBOSS_")):
                continue
            for fight in battle.findall("./Fight"):
                warriors = fight.findall("./Warriors/Warrior")
                for warrior in warriors or [None]:
                    row = {
                        "source": origin, "zone": zone.get("Name"),
                        "battle": battle.get("Name"), "alias": alias, "mode": mode,
                        "eclipse_toggle": battle.get("EclipseToggleName"),
                        "fight": fight.get("Name"),
                        "warrior_template": warrior.get("Template") if warrior is not None else None,
                        "loadouts": [],
                    }
                    if warrior is not None:
                        for item in warrior_weapons(warrior, catalog, template_catalog):
                            subtype = catalog[item]
                            family = "HermitSwords" if subtype == "ChineseSwords" else subtype
                            existing = cinematic["families"].get(family, {})
                            candidates = list(by_subtype[subtype])
                            candidates.extend(move for move in by_item[item] if move not in candidates)
                            row["loadouts"].append({
                                "weapon": item, "subtype": subtype,
                                "family_entry": {side: existing[side]["name"] for side in ("left", "right")
                                                 if existing.get(side)},
                                "source_candidates": candidates,
                            })
                    yield row


def battle_key(row):
    return row["zone"], row["battle"], row["alias"]


def host_coverage(markers, fights, log):
    tested = collections.defaultdict(lambda: collections.defaultdict(set))
    for line in log.splitlines():
        prefix, _, payload = line.partition(" ")
        if prefix != "RF_BOSS_ENTRY_TESTED":
            continue
        index, weapon = json.loads(payload)
        if not 0 <= index < len(fights) or not weapon:
            raise ValueError(f"Invalid boss entry test record: {payload}")
        stage = fights[index]
        alias = stage["battle_attrs"].get("Alias", stage["battle"])
        tested[(stage["zone"], stage["battle"], alias)][weapon].add(index)
    if not tested:
        raise ValueError("No boss entry test records in the successful host run")

    cases = []
    for marker in markers:
        declared = set(marker["loadouts"])
        observed = tested[battle_key(marker)]
        cases.append({**marker,
                      "tested_loadouts": {weapon: sorted(indices) for weapon, indices in sorted(observed.items())},
                      "untested_declared_loadouts": sorted(declared - observed.keys())})
    return {
        "markers": len(cases),
        "markers_with_host_test": sum(bool(case["tested_loadouts"]) for case in cases),
        "declared_loadouts": sum(len(case["loadouts"]) for case in cases),
        "tested_declared_loadouts": sum(len(case["loadouts"]) - len(case["untested_declared_loadouts"])
                                        for case in cases),
        "cases": cases,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--host-log", type=Path, help="Add coverage from a passed Rust host suite")
    args = parser.parse_args()
    project = args.project
    if args.host_log:
        report = json.loads(args.out.read_text(encoding="utf-8"))
        fights = json.loads((project / "assets/data/content.json").read_text(encoding="utf-8"))["fights"]
        coverage = host_coverage(report["playable_map_markers"], fights, args.host_log.read_text(encoding="utf-8"))
        report["host_coverage"] = coverage
        args.out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        summary = (f"Host handoffs at {coverage['markers_with_host_test']}/{coverage['markers']} map markers; "
                   f"{coverage['tested_declared_loadouts']}/{coverage['declared_loadouts']} declared marker/loadout pairs.")
        print(f"::notice title=Boss entry host coverage::{summary}")
        untested = [f"{case['zone']}/{case['alias']}" for case in coverage["cases"] if not case["tested_loadouts"]]
        if untested:
            print(f"::notice title=Playable boss markers without host handoffs::{', '.join(untested)}")
        if os.environ.get("GITHUB_STEP_SUMMARY"):
            with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as out:
                out.write(f"\n## Boss entry host coverage\n\n{summary}\n\n")
                out.write("The boss-fight-entry-audit artifact lists the exact tested stage indices and untested loadouts.\n")
        return
    config = project / "source_data/config"
    base = project / "source_data/base_config"
    main_stages = parse(config / "stages.xml")
    main_weapons = weapons(parse(config / "list.xml"))
    base_stage_path = source_path(base, "stages.xml")
    base_list_path = source_path(base, "list.xml")
    base_stages = parse(base_stage_path) if base_stage_path else None
    base_weapons = weapons(parse(base_list_path)) if base_list_path else {}
    base_templates = templates(base_stages) if base_stages is not None else {}
    cinematic = json.loads((project / "assets/data/cinematic.json").read_text(encoding="utf-8"))
    battle_clips = json.loads((project / "assets/fight/clips.json").read_text(encoding="utf-8"))["clips"]
    entries = declared_entries(parse(config / "animations/moves.xml"), cinematic, battle_clips)

    rows = []
    inputs = []
    for directory, label, weapon_index, template_index in (
        (config, "mod", base_weapons | main_weapons, base_templates | templates(main_stages)),
        (base, "base", base_weapons, base_templates),
    ):
        for filename in ("stages.xml", "raid_stages_default.xml"):
            path = source_path(directory, filename)
            if path is None:
                continue
            document = parse(path)
            origin = f"{label}/{filename}"
            rows.extend(encounter_rows(document, origin, weapon_index,
                                       template_index | templates(document), cinematic, entries))
            inputs.append(str(path.relative_to(project)))

    # Emit the actual encounter-to-equipment mapping, not guesses based on
    # English boss names. Keep the candidate selectors for the next binding.
    distinct={}
    butcher={}
    for row in rows:
        for loadout in row["loadouts"]:
            identity={k:row[k] for k in ("source","alias","battle","mode","warrior_template")}
            identity.update({"weapon":loadout["weapon"],"subtype":loadout["subtype"],
                             "family_entry":loadout["family_entry"]})
            key=json.dumps(identity,sort_keys=True)
            distinct[key]=identity
            if any("butcher" in str(v).casefold() for v in identity.values()):
                butcher[key]={**identity,"source_candidates":loadout["source_candidates"]}
    print("RF_BOSS_ENTRY_LOADOUTS",json.dumps(list(distinct.values()),ensure_ascii=False,separators=(",",":")))
    print("RF_BUTCHER_ENTRY_SOURCE",json.dumps(list(butcher.values()),ensure_ascii=False,separators=(",",":")))

    # Only encounters actually reachable from the generated game map are
    # restoration targets. Keep the base XML rows as reference evidence,
    # never as a list of new campaign tasks.
    map_data=json.loads((project/"assets/data/original_map_port.json").read_text(encoding="utf-8"))
    content=json.loads((project/"assets/data/content.json").read_text(encoding="utf-8"))
    visible={}
    for page in map_data["pages"]:
        for marker in page["markers"]:
            st=content["fights"][marker["stage"]]
            alias=st["battle_attrs"].get("Alias",st["battle"])
            key=(st["zone"],st["battle"],alias)
            visible[key]={"zone":st["zone"],"battle":st["battle"],"alias":alias,
                          "stage_index":marker["stage"],"title":marker["title"]}
    active = [r for r in rows if r["source"].startswith("mod/") and battle_key(r) in visible]
    declared_loadouts = collections.defaultdict(set)
    for row in active:
        declared_loadouts[battle_key(row)].update(loadout["weapon"] for loadout in row["loadouts"])
    playable_markers = [{**identity, "loadouts": sorted(declared_loadouts[key])}
                        for key, identity in visible.items() if key in declared_loadouts]
    print("RF_PLAYABLE_BOSS_ENTRIES", json.dumps(playable_markers, ensure_ascii=False, separators=(",", ":")))
    counts = collections.Counter()
    for row in rows:
        counts[row["source"], row["mode"]] += 1
    summary = [{"source": origin, "mode": mode, "warrior_rows": count}
               for (origin, mode), count in sorted(counts.items())]
    if not any(row["loadouts"] for row in rows):
        raise SystemExit("No boss weapon can be resolved from the stage documents")

    report = {
        "stage_inputs": inputs, "counts": summary,
        "rows_with_weapon": sum(bool(row["loadouts"]) for row in rows),
        "rows_with_entry_candidate": sum(any(loadout["source_candidates"] for loadout in row["loadouts"])
                                         for row in rows),
        "encounters": rows,
        "playable_map_encounters": active,
        "playable_map_markers": playable_markers,
        "restoration_scope": "Playable mod map markers only; base storyline rows are reference only.",
        "scope": "Stage entries from both sources are compared against the prepared mod move table. "
                 "A candidate has a matching positive weapon lock. Its complete selectors are recorded "
                 "for inspection. Clip counts describe the prepared data. Runtime stage selection and "
                 "timing have separate verification requirements.",
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Recorded {len(rows)} boss encounter warrior rows in {len(inputs)} stage sources")


if __name__ == "__main__":
    main()
