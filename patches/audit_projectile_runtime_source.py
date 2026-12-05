#!/usr/bin/env python3
"""Read-only, targeted source excerpts for the original projectile runtime path."""
from pathlib import Path
import hashlib
import re

ROOT = Path.cwd()
TARGETS = {
    "src/special.rs": [
        ("Shot definition", r"(?:pub\s+)?struct\s+Shot\b", 2600),
        ("shot factory", r"(?:pub\s+)?fn\s+shot\b", 9000),
        ("special tick / projectile producer", r"(?:pub\s+)?fn\s+tick\b", 18000),
        ("shot insertion callsites", r"(?:f|fight)\.shots\.(?:push|extend|retain_mut)|shots\.push", 9000),
        ("collect_shots", r"(?:pub\s+)?fn\s+collect_shots\b", 12000),
        ("advance_shots", r"(?:pub\s+)?fn\s+advance_shots\b", 10000),
        ("native child model binding", r"(?:source_projectile_child_models|bind_home_native_buffer|bind_home_native_sample)", 9000),
    ],
    "src/animation.rs": [
        ("Animator definition", r"(?:pub\s+)?struct\s+Animator\b", 9000),
        ("animation source clock", r"(?:pub\s+)?fn\s+(?:begin_source|matches|frame)\b", 7000),
        ("CreatePlayer / child model dispatch", r"CreatePlayer|create_player|child_model", 5000),
    ],
    "src/assets.rs": [
        ("Move / Library definitions", r"(?:pub\s+)?struct\s+(?:Move|Library)\b", 6000),
        ("move or clip lookup", r"(?:pub\s+)?fn\s+(?:move|load_move|clip)\b", 6000),
    ],
    "src/core.rs": [
        ("projectile runtime callsites", r"special::(?:advance_shots|collect_shots|tick_home_bag)", 5000),
    ],
    "src/combat.rs": [
        ("CreatePlayer / child model dispatch", r"CreatePlayer|create_player|child_model", 5000),
    ],
    "src/magic_casts.rs": [
        ("magic cast / child creation entrypoints", r"(?:pub\s+)?fn\s+(?:attack|cast|spawn|tick)\b", 9000),
        ("CreatePlayer / child actor dispatch", r"CreatePlayer|create_player|child_model|child_actor", 7000),
    ],
    "src/magic_vfx_controller.rs": [
        ("projectile visual runtime", r"(?:pub\s+)?struct\s+Runtime\b|(?:pub\s+)?fn\s+(?:event|sync|draw)\b", 9000),
    ],
}

def main():
    for name, patterns in TARGETS.items():
        path = ROOT / name
        if not path.is_file():
            print("RF_SOURCE_MISSING", name, flush=True)
            continue
        raw = path.read_bytes()
        source = raw.decode("utf-8")
        print("RF_SOURCE_FILE", name, hashlib.sha256(raw).hexdigest(), len(raw), flush=True)
        for label, pattern, limit in patterns:
            matches = list(re.finditer(pattern, source, re.I))
            if not matches:
                print("RF_SOURCE_NO_MATCH", name, label, flush=True)
                continue
            # Keep only a few direct anchors; the complete file is never dumped.
            for index, match in enumerate(matches[:3], 1):
                start = max(0, match.start() - 180)
                end = min(len(source), match.start() + limit)
                excerpt = source[start:end]
                print(f"RF_SOURCE_EXCERPT {name} | {label} | {index}/{min(len(matches),3)} | bytes {start}:{end}", flush=True)
                print(excerpt, flush=True)

if __name__ == "__main__":
    main()
