#!/usr/bin/env python3
"""Identify wind-kunai list candidates by name membership, never by order/index.
A name match is not proof of an active fitting owner or pre-pose timing.
"""
import argparse
from collections import Counter
import json
from pathlib import Path


def classify(audit, discovery):
    expected = audit["native_order_candidate"]["general_names"]
    if (not isinstance(expected, list) or len(expected) != 69
            or any(not isinstance(n, str) or not n for n in expected)
            or len(set(expected)) != 69):
        raise ValueError("expected 69 unique original XML node names")
    if discovery.get("kind") != "bounded_list_discovery":
        raise ValueError("expected live list discovery envelope")
    candidates = discovery["candidates"]
    if not isinstance(candidates, list):
        raise ValueError("invalid candidates array")
    reference = Counter(expected)
    results = []
    for position, candidate in enumerate(candidates):
        if candidate.get("kind") != "runtime_candidate":
            raise ValueError("candidate provenance missing")
        rows = candidate["rows"]
        if not isinstance(rows, list) or len(rows) != 69:
            raise ValueError("candidate must contain 69 rows")
        for row in rows:
            if (not isinstance(row, dict) or not isinstance(row.get("name"), str)
                    or not row["name"] or type(row.get("index")) is not int):
                raise ValueError("invalid observed node row")
        observed = Counter(row["name"] for row in rows)
        missing = sorted((reference-observed).elements())
        extra = sorted((observed-reference).elements())
        results.append({
            "candidate_position": position, "list": candidate.get("list"),
            "matching_name_count": sum((observed & reference).values()),
            "exact_name_membership": observed == reference,
            "missing_names": missing, "extra_names": extra,
            "duplicate_names": sorted(n for n, count in observed.items() if count > 1),
            "owner_verified": False, "timing_verified": False,
            "rows": rows,
        })
    return {
        "kind": "fitting_identity_diagnostic",
        "candidate_count": len(results),
        "exact_membership_count": sum(r["exact_name_membership"] for r in results),
        "scan_truncated": bool(discovery.get("truncated") or discovery.get("hit_limit")
                               or discovery.get("failed_chunks")
                               or discovery.get("scanned_bytes", 0) < discovery.get("eligible_bytes", 0)),
        "certified_snapshot": False,
        "candidates": results,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("audit", type=Path)
    parser.add_argument("discovery", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    result = classify(json.loads(args.audit.read_text(encoding="utf-8")),
                      json.loads(args.discovery.read_text(encoding="utf-8")))
    args.output.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({k:v for k,v in result.items() if k != "candidates"}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
