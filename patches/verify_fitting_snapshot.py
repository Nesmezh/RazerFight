#!/usr/bin/env python3
"""Compare a recorded model list with the equipment preview channel mapping."""

import argparse
import json
from pathlib import Path


def compare(preview_audit, snapshot):
    """Use array positions as runtime ordinals and check the recorded node field."""
    names = preview_audit["native_order_candidate"]["general_names"]
    mapping = preview_audit["preview_channel_mapping"]
    if (len(names) != 69 or any(not isinstance(name, str) or not name for name in names)
            or len(set(names)) != len(names)):
        raise ValueError("the XML model list must contain 69 distinct node names")
    if not isinstance(mapping, dict) or mapping["names"] != names:
        raise ValueError("the preview mapping and XML model list disagree")
    channels = mapping["indices"]
    if (any(type(index) is not int for index in channels)
            or sorted(channels) != list(range(len(names)))):
        raise ValueError("the preview channels must be a permutation of all 69 indices")
    if not isinstance(snapshot, list) or len(snapshot) != len(names):
        raise ValueError("the runtime snapshot must contain exactly 69 rows in list order")

    preview_channel = dict(zip(names, channels))
    names_seen = set()
    mismatches = []
    for ordinal, (expected_name, row) in enumerate(zip(names, snapshot)):
        if not isinstance(row, dict):
            raise ValueError(f"snapshot row {ordinal} must be an object")
        name, index = row.get("name"), row.get("index")
        if not isinstance(name, str) or not name or type(index) is not int:
            raise ValueError(f"snapshot row {ordinal} must contain a name and integer index")
        if name in names_seen:
            raise ValueError(f"snapshot row {ordinal} repeats node {name!r}")
        names_seen.add(name)

        channel = preview_channel.get(name)
        if name != expected_name or index != ordinal or channel != ordinal:
            mismatches.append({
                "runtime_ordinal": ordinal,
                "runtime_name": name,
                "recorded_index": index,
                "expected_xml_name": expected_name,
                "preview_channel_for_runtime_name": channel,
            })

    return {"node_count": len(snapshot), "matched": len(snapshot) - len(mismatches),
            "mismatches": mismatches}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("preview_audit", type=Path,
                        help="generated shop_wind_kunai_node_audit.json from the host build")
    parser.add_argument("snapshot", type=Path,
                        help="JSON array of {name, index} rows in observed list order; index is the node's +0x54")
    args = parser.parse_args()
    try:
        result = compare(json.loads(args.preview_audit.read_text(encoding="utf-8")),
                         json.loads(args.snapshot.read_text(encoding="utf-8")))
    except (OSError, KeyError, TypeError, ValueError) as error:
        parser.exit(2, f"{parser.prog}: {error}\n")
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return int(bool(result["mismatches"]))


if __name__ == "__main__":
    raise SystemExit(main())
