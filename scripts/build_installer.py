#!/usr/bin/env python3
"""
VELOX Mini Installer Build Orchestrator
Resolves the active Chromium target via scripts/velox_target.py (M159 default,
M134 explicit legacy fallback) and builds the 'mini_installer' target.
"""

import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from velox_target import add_target_argument, resolve_target  # noqa: E402

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(line_buffering=True)
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(line_buffering=True)


def build_env() -> dict[str, str]:
    env = os.environ.copy()
    env["DEPOT_TOOLS_WIN_TOOLCHAIN"] = "0"
    env["DEPOT_TOOLS_UPDATE"] = "0"
    env["GYP_MSVS_VERSION"] = "2022"
    env["vs2022_install"] = (
        r"C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools"
    )
    env["WINDOWSSDKDIR"] = r"C:\Program Files (x86)\Windows Kits\10"
    env["PATH"] = r"D:\depot_tools;" + env.get("PATH", "")
    return env


def main() -> int:
    parser = argparse.ArgumentParser(description="Build Velox mini_installer")
    add_target_argument(parser)
    parser.add_argument(
        "--out-dir",
        default=None,
        help="Optional build output directory override (defaults to target.out_dir).",
    )
    parser.add_argument(
        "-j",
        "--jobs",
        type=int,
        default=None,
        help="Parallel jobs (defaults to 1 for M159 RAM safety, 14 for legacy M134).",
    )
    args = parser.parse_args()

    target = resolve_target(args.target)
    build_dir = Path(args.out_dir).resolve() if args.out_dir else target.out_dir
    jobs = args.jobs if args.jobs is not None else (1 if target.name == "m159" else 14)

    print("=" * 70)
    print(f"VELOX Installer Build ({target.name.upper()} / {target.upstream_version})")
    print("=" * 70)
    print(f"Source dir : {target.src_dir}")
    print(f"Build dir  : {build_dir}")
    print(f"Jobs (-j)  : {jobs}")

    if target.name == "m159":
        tool = r"D:\depot_tools\autoninja.bat"
        cmd = [tool, "-C", str(build_dir), "-j", str(jobs), "mini_installer"]
    else:
        tool = str(target.src_dir / "third_party" / "ninja" / "ninja.exe")
        cmd = [tool, "-C", str(build_dir), "mini_installer", "-j", str(jobs)]

    print(f"Executing  : {' '.join(cmd)}")
    start_time = time.time()

    proc = subprocess.Popen(
        cmd,
        env=build_env(),
        cwd=str(target.src_dir),
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        bufsize=1,
    )

    assert proc.stdout is not None
    for line in proc.stdout:
        print(line, end="", flush=True)

    proc.wait()
    duration = time.time() - start_time
    print(f"\nFinished in {duration:.1f} seconds. Exit code: {proc.returncode}")

    if proc.returncode == 0:
        installer_path = build_dir / "mini_installer.exe"
        if installer_path.exists():
            size_mb = installer_path.stat().st_size / (1024 * 1024)
            print(f"SUCCESS: {installer_path} generated ({size_mb:.2f} MB)")
            velox_installer = build_dir / "velox_installer.exe"
            shutil.copy2(installer_path, velox_installer)
            print(f"Created: {velox_installer}")
            return 0
        print("ERROR: mini_installer.exe not found in output directory")
        return 1

    print("ERROR: installer build failed")
    return proc.returncode


if __name__ == "__main__":
    sys.exit(main())
