#!/usr/bin/env python3
"""
Inspects src/ against upstream Chromium HEAD and classifies all modified and
newly added Velox overlay files for migration planning.
"""

import argparse
import json
import subprocess
from pathlib import Path

from velox_target import add_target_argument, resolve_target


def classify_file(path: str, adds: int, dels: int, is_new: bool) -> str:
    norm = path.replace("\\", "/")
    if "/velox/" in norm or norm.startswith("velox_") or is_new:
        if (
            "velox_auto_hide_controller" in norm
            or "velox_performance_ui" in norm
            or "velox_dunes" in norm
        ) and adds > 250:
            return "heavy_ui_surfaces"
        return "velox_modules"
    if adds <= 40 and dels <= 40:
        return "thin_hooks"
    if adds <= 250:
        return "medium_adaptations"
    return "heavy_ui_surfaces"


def collect_inventory(src_dir: Path, base_ref: str = "HEAD") -> dict:
    numstat = subprocess.run(
        ["git", "-C", str(src_dir), "diff", "--numstat", base_ref],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
    )
    untracked = subprocess.run(
        [
            "git",
            "-C",
            str(src_dir),
            "ls-files",
            "--others",
            "--exclude-standard",
            "--",
            "chrome/browser/velox/",
            "chrome/common/velox/",
            "chrome/browser/ui/views/toolbar/velox/",
            "chrome/browser/resources/new_tab_page/icons/",
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
    )

    categories: dict[str, list[dict]] = {
        "velox_modules": [],
        "thin_hooks": [],
        "medium_adaptations": [],
        "heavy_ui_surfaces": [],
    }

    for line in numstat.stdout.splitlines():
        if not line.strip():
            continue
        parts = line.split("\t", 2)
        if len(parts) != 3:
            continue
        a_str, d_str, path = parts
        adds = int(a_str) if a_str.isdigit() else 0
        dels = int(d_str) if d_str.isdigit() else 0
        cat = classify_file(path, adds, dels, is_new=False)
        categories[cat].append({"path": path, "adds": adds, "dels": dels, "new": False})

    for path in untracked.stdout.splitlines():
        p = path.strip()
        if not p:
            continue
        full = src_dir / p
        adds = 0
        try:
            if full.is_file() and not p.endswith((".jpg", ".png", ".pak", ".bin")):
                adds = len(full.read_text(encoding="utf-8", errors="ignore").splitlines())
        except Exception:
            adds = 0
        cat = classify_file(p, adds, 0, is_new=True)
        categories[cat].append({"path": p, "adds": adds, "dels": 0, "new": True})

    summary = {}
    for cat, items in categories.items():
        summary[cat] = {
            "file_count": len(items),
            "adds": sum(i["adds"] for i in items),
            "dels": sum(i["dels"] for i in items),
            "top_files": sorted(items, key=lambda i: i["adds"] + i["dels"], reverse=True)[:10],
        }
    return {"summary": summary, "categories": categories}


def main() -> int:
    parser = argparse.ArgumentParser(description="Export Velox thin-overlay inventory")
    add_target_argument(parser)
    parser.add_argument("--json", default=None, help="Optional JSON output path")
    args = parser.parse_args()

    target = resolve_target(args.target)
    base_ref = target.upstream_commit if target.name == "m159" else "HEAD"
    data = collect_inventory(target.src_dir, base_ref=base_ref)

    if args.json:
        Path(args.json).write_text(json.dumps(data, indent=2), encoding="utf-8")

    print(f"=== Velox Overlay Inventory [{target.name}] (vs {base_ref[:12]}) ===")
    for cat, info in data["summary"].items():
        print(
            f"  {cat:20s}: {info['file_count']:3d} files | "
            f"+{info['adds']} / -{info['dels']}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
