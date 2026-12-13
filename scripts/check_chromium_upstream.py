#!/usr/bin/env python3
"""
Verifies Velox's recorded Chromium upstream baseline matches src/chrome/VERSION
and src/build/util/LASTCHANGE, and optionally checks remote Chromium git tags
to prevent silent upstream milestone drift.
"""

import argparse
import re
import subprocess
import sys
from pathlib import Path

CHROMIUM_GIT_URL = "https://chromium.googlesource.com/chromium/src.git"


def parse_kv_file(path: Path) -> dict[str, str]:
    data: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        s = line.strip()
        if s and not s.startswith("#") and "=" in s:
            k, v = s.split("=", 1)
            data[k.strip()] = v.strip()
    return data


def get_remote_latest_milestone() -> tuple[int, str]:
    res = subprocess.run(
        ["git", "ls-remote", "--tags", "--refs", CHROMIUM_GIT_URL, "refs/tags/*"],
        capture_output=True,
        text=True,
        timeout=30,
        check=True,
    )
    best_tuple = (0, 0, 0, 0)
    best_tag = ""
    for line in res.stdout.splitlines():
        parts = line.split("\t", 1)
        if len(parts) != 2:
            continue
        tag = parts[1].removeprefix("refs/tags/")
        m = re.fullmatch(r"(\d+)\.(\d+)\.(\d+)\.(\d+)", tag)
        if not m:
            continue
        ver_tuple = tuple(int(g) for g in m.groups())
        if ver_tuple > best_tuple:
            best_tuple = ver_tuple
            best_tag = tag
    return best_tuple[0], best_tag


def main() -> int:
    parser = argparse.ArgumentParser(description="Check Velox Chromium upstream status")
    parser.add_argument("--offline", action="store_true", help="Verify local metadata only")
    parser.add_argument(
        "--fail-if-behind-milestones",
        type=int,
        default=None,
        help="Exit non-zero if local milestone lags remote latest by more than N",
    )
    args = parser.parse_args()

    repo_root = Path(__file__).resolve().parent.parent
    vv = parse_kv_file(repo_root / "VELOX_VERSION")
    cv = parse_kv_file(repo_root / "src" / "chrome" / "VERSION")
    lc = parse_kv_file(repo_root / "src" / "build" / "util" / "LASTCHANGE")

    velox_ver = f"{vv['VELOX_MAJOR']}.{vv['VELOX_MINOR']}.{vv['VELOX_PATCH']}"
    recorded_cr = vv["CHROMIUM_UPSTREAM_VERSION"]
    actual_cr = f"{cv['MAJOR']}.{cv['MINOR']}.{cv['BUILD']}.{cv['PATCH']}"
    recorded_sha = vv["CHROMIUM_UPSTREAM_COMMIT"]
    actual_sha = lc.get("LASTCHANGE", "").split("-", 1)[0]

    print(f"Velox Version          : {velox_ver} ({vv.get('VELOX_CHANNEL', 'unknown')})")
    print(f"Recorded Chromium Base : {recorded_cr} ({recorded_sha})")
    print(f"Actual src/chrome/VER  : {actual_cr} ({actual_sha})")

    if recorded_cr != actual_cr or recorded_sha != actual_sha:
        print("ERROR: VELOX_VERSION metadata diverges from src/chrome/VERSION or LASTCHANGE!")
        return 1

    if args.offline:
        print("Offline consistency check PASSED.")
        return 0

    try:
        local_major = int(cv["MAJOR"])
        remote_major, remote_tag = get_remote_latest_milestone()
        lag = max(0, remote_major - local_major)
        print(f"Latest Remote Tag Seen : {remote_tag} (milestone gap: {lag})")
        if (
            args.fail_if_behind_milestones is not None
            and lag > args.fail_if_behind_milestones
        ):
            print(
                f"ERROR: Milestone gap ({lag}) exceeds allowed threshold "
                f"({args.fail_if_behind_milestones})."
            )
            return 2
    except Exception as exc:
        print(f"WARNING: Remote upstream check failed ({exc}).")
        if args.fail_if_behind_milestones is not None:
            return 3

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
