#!/usr/bin/env python3
"""Download exact GitHub release assets with bounded per-file retries."""
import argparse
import concurrent.futures
import fnmatch
import hashlib
import json
import os
from pathlib import Path
import subprocess
import time
from urllib.parse import quote

ATTEMPTS = 5

def retry(operation, label):
    for attempt in range(1, ATTEMPTS + 1):
        try:
            return operation()
        except (OSError, ValueError, subprocess.SubprocessError) as exc:
            if attempt == ATTEMPTS:
                raise RuntimeError(f"{label}: failed after {ATTEMPTS} attempts") from exc
            print(f"::warning::{label}: attempt {attempt}/{ATTEMPTS} failed ({exc}); retrying", flush=True)
            time.sleep(min(2 ** attempt, 20))

def verified(path, asset):
    if not path.is_file() or path.stat().st_size != asset["size"]:
        return False
    digest = asset.get("digest")
    if digest and digest.startswith("sha256:"):
        with path.open("rb") as stream:
            return hashlib.file_digest(stream, "sha256").hexdigest() == digest[7:]
    return True  # Full source manifest and original native hashes remain mandatory downstream.

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo", required=True)
    parser.add_argument("--tag", required=True)
    parser.add_argument("--dir", required=True, type=Path)
    parser.add_argument("--pattern", action="append", required=True)
    parser.add_argument("--jobs", type=int, default=3, choices=(1, 2, 3))
    args = parser.parse_args()
    args.dir.mkdir(parents=True, exist_ok=True)
    endpoint = f"repos/{args.repo}/releases/tags/{quote(args.tag, safe='')}"
    release = retry(lambda: json.loads(subprocess.check_output(
        ["gh", "api", endpoint], timeout=120)), "Release metadata")
    assets = [a for a in release["assets"]
              if any(fnmatch.fnmatchcase(a["name"], p) for p in args.pattern)]
    if not assets:
        raise SystemExit(f"No matching assets in {args.tag}")
    if len({a["name"] for a in assets}) != len(assets):
        raise SystemExit("Duplicate release asset names")
    for a in assets:
        name = a["name"]
        if not name or Path(name).name != name or name in (".", "..") or any(c in name for c in "*?[]"):
            raise SystemExit(f"Unsafe asset name: {name!r}")

    def download(asset):
        name = asset["name"]
        dest = args.dir / name
        if verified(dest, asset):
            print(f"Reusing verified {name}", flush=True)
            return
        def attempt():
            dest.unlink(missing_ok=True)
            subprocess.run(["gh", "release", "download", args.tag, "--repo", args.repo,
                            "--pattern", name, "--dir", str(args.dir), "--clobber"],
                           check=True, timeout=900)
            if not verified(dest, asset):
                raise ValueError(f"{name}: size or SHA256 mismatch")
        try:
            retry(attempt, name)
        except Exception:
            dest.unlink(missing_ok=True)
            raise
        print(f"Verified {name}: {asset['size']} bytes", flush=True)

    # Retry only failed assets, not the already verified archive parts.
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.jobs) as pool:
        list(pool.map(download, assets))
    print(f"All {len(assets)} release assets verified: {args.tag}", flush=True)

if __name__ == "__main__":
    main()
