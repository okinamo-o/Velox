#!/usr/bin/env python3
"""Single-source-of-truth target resolver for Velox outer-repository tooling.

Resolves the active Chromium target deterministically without mutating any
directory, checkout, or build configuration on import or query.

Precedence:
  1. Explicit CLI target argument (e.g., --target m159 | --target m134)
  2. VELOX_TARGET environment variable
  3. VELOX_DEFAULT_TARGET from VELOX_VERSION (defaulting to "m159")
"""

from __future__ import annotations

import argparse
from dataclasses import asdict, dataclass
import json
import os
from pathlib import Path
from typing import Mapping

VALID_TARGETS = ("m159", "m134")


def get_repo_root() -> Path:
    return Path(__file__).resolve().parent.parent


def parse_kv_file(path: Path) -> dict[str, str]:
    data: dict[str, str] = {}
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        data[key.strip()] = value.strip()
    return data


@dataclass(frozen=True)
class VeloxTarget:
    name: str
    repo_root: Path
    src_dir: Path
    out_rel: str
    out_dir: Path
    chrome_exe: Path
    upstream_version: str
    upstream_commit: str
    args_template: Path
    release_args_template: Path
    velox_version: str
    velox_channel: str

    def to_dict(self) -> dict[str, str]:
        raw = asdict(self)
        return {k: str(v) for k, v in raw.items()}


def resolve_target(
    cli_target: str | None = None,
    repo_root: Path | None = None,
    env: Mapping[str, str] | None = None,
) -> VeloxTarget:
    root = (repo_root or get_repo_root()).resolve()
    env_map = os.environ if env is None else env
    vv = parse_kv_file(root / "VELOX_VERSION")

    if cli_target is not None:
        raw_name = cli_target
    elif env_map.get("VELOX_TARGET"):
        raw_name = env_map["VELOX_TARGET"]
    else:
        raw_name = vv.get("VELOX_DEFAULT_TARGET", "m159")

    name = raw_name.strip().lower()
    if name not in VALID_TARGETS:
        raise ValueError(
            f"Unsupported Velox target '{raw_name}'. "
            f"Valid targets: {', '.join(VALID_TARGETS)}."
        )

    velox_version = f"{vv['VELOX_MAJOR']}.{vv['VELOX_MINOR']}.{vv['VELOX_PATCH']}"
    velox_channel = vv.get("VELOX_CHANNEL", "experimental")

    if name == "m159":
        src_rel = vv.get("VELOX_M159_SRC_REL", "chromium-159/src")
        out_rel = vv.get("VELOX_M159_OUT_REL", "out/PathA")
        upstream_version = vv["CHROMIUM_UPSTREAM_VERSION"]
        upstream_commit = vv["CHROMIUM_UPSTREAM_COMMIT"]
        args_template = root / "build" / "m159_path_a_args.gn"
        release_args_template = root / "build" / "release_args.gn"
    else:
        src_rel = vv.get("VELOX_LEGACY_M134_SRC_REL", "src")
        out_rel = vv.get("VELOX_LEGACY_M134_OUT_REL", "out/Default")
        upstream_version = vv["VELOX_LEGACY_M134_VERSION"]
        upstream_commit = vv["VELOX_LEGACY_M134_COMMIT"]
        args_template = root / "build" / "m134_release_args.gn"
        release_args_template = root / "build" / "m134_release_args.gn"

    src_dir = root / Path(src_rel)
    out_dir = src_dir / Path(out_rel)
    chrome_exe = out_dir / "chrome.exe"

    return VeloxTarget(
        name=name,
        repo_root=root,
        src_dir=src_dir,
        out_rel=out_rel,
        out_dir=out_dir,
        chrome_exe=chrome_exe,
        upstream_version=upstream_version,
        upstream_commit=upstream_commit,
        args_template=args_template,
        release_args_template=release_args_template,
        velox_version=velox_version,
        velox_channel=velox_channel,
    )


def add_target_argument(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--target",
        choices=list(VALID_TARGETS),
        default=None,
        help=(
            "Target Chromium baseline (m159 or m134). "
            "Overrides VELOX_TARGET env var; defaults to VELOX_DEFAULT_TARGET (m159)."
        ),
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="Inspect resolved Velox target (read-only)")
    add_target_argument(parser)
    parser.add_argument("--json", action="store_true", help="Emit JSON output")
    args = parser.parse_args()

    try:
        target = resolve_target(args.target)
    except ValueError as exc:
        parser.error(str(exc))
        return 2

    if args.json:
        print(json.dumps(target.to_dict(), indent=2))
    else:
        print(f"target                : {target.name}")
        print(f"velox_version         : {target.velox_version} ({target.velox_channel})")
        print(f"src_dir               : {target.src_dir}")
        print(f"out_dir               : {target.out_dir}")
        print(f"chrome_exe            : {target.chrome_exe}")
        print(f"upstream_version      : {target.upstream_version}")
        print(f"upstream_commit       : {target.upstream_commit}")
        print(f"args_template         : {target.args_template}")
        print(f"release_args_template : {target.release_args_template}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
