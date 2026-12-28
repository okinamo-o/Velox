#!/usr/bin/env python3
"""
VELOX Production Release Packaging & Checksum Generator

Collects built release artifacts via scripts/velox_target.py (M159 default,
M134 explicit legacy fallback), generates SHA-256 and SHA-512 checksum
manifests, packages portable distribution archives, and synchronizes the
release version manifest.
"""

import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import shutil
import sys
import zipfile

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from velox_target import add_target_argument, resolve_target  # noqa: E402

REPO_ROOT = SCRIPT_DIR.parent
RELEASES_DIR = REPO_ROOT / "releases"

VERSIONED_RUNTIME_FILES = (
    "chrome.dll",
    "chrome_elf.dll",
    "chrome_wer.dll",
    "d3dcompiler_47.dll",
    "dxcompiler.dll",
    "dxil.dll",
    "libEGL.dll",
    "libGLESv2.dll",
    "vk_swiftshader.dll",
    "vk_swiftshader_icd.json",
    "vulkan-1.dll",
    "resources.pak",
    "chrome_100_percent.pak",
    "chrome_200_percent.pak",
    "icudtl.dat",
    "v8_context_snapshot.bin",
)


def compute_hash(file_path: Path, algorithm: str = "sha256") -> str:
    hasher = getattr(hashlib, algorithm)()
    with open(file_path, "rb") as f:
        while chunk := f.read(65536):
            hasher.update(chunk)
    return hasher.hexdigest()


def package_portable_zip(
    target_zip_path: Path,
    build_dir: Path,
    version: str,
) -> bool:
    """Creates a standalone portable ZIP package of VELOX."""
    target_zip_path = Path(target_zip_path)
    target_zip_path.parent.mkdir(parents=True, exist_ok=True)

    print(f"Creating portable ZIP package at: {target_zip_path.name}...")

    files_to_pack: list[tuple[Path, str]] = [
        (build_dir / "chrome.exe", "velox/chrome.exe"),
        (build_dir / "chrome_proxy.exe", "velox/chrome_proxy.exe"),
        (build_dir / "velox.exe", "velox/velox.exe"),
        (REPO_ROOT / "LICENSE", "velox/LICENSE"),
    ]
    for name in VERSIONED_RUNTIME_FILES:
        files_to_pack.append((build_dir / name, f"velox/{version}/{name}"))

    locales_dir = build_dir / "locales"
    if locales_dir.exists():
        for pak in sorted(locales_dir.glob("*.pak")):
            files_to_pack.append((pak, f"velox/{version}/locales/{pak.name}"))

    packed_count = 0
    with zipfile.ZipFile(
        target_zip_path, "w", zipfile.ZIP_DEFLATED, compresslevel=6
    ) as zf:
        for src, arcname in files_to_pack:
            if src.exists():
                zf.write(src, arcname)
                packed_count += 1

    sz_mb = target_zip_path.stat().st_size / (1024 * 1024)
    print(f"[SUCCESS] Portable package created ({sz_mb:.2f} MB, {packed_count} files)")
    return True


def generate_checksum_manifests(release_dir: Path) -> None:
    """Generates SHA256SUMS.txt and SHA512SUMS.txt for all files in releases/."""
    release_dir = Path(release_dir)
    files = [
        f
        for f in release_dir.iterdir()
        if f.is_file() and not f.name.endswith("SUMS.txt")
    ]

    sha256_lines = []
    sha512_lines = []

    for f in sorted(files, key=lambda x: x.name):
        h256 = compute_hash(f, "sha256")
        h512 = compute_hash(f, "sha512")
        sha256_lines.append(f"{h256}  {f.name}")
        sha512_lines.append(f"{h512}  {f.name}")

    (release_dir / "SHA256SUMS.txt").write_text(
        "\n".join(sha256_lines) + "\n", encoding="utf-8"
    )
    (release_dir / "SHA512SUMS.txt").write_text(
        "\n".join(sha512_lines) + "\n", encoding="utf-8"
    )
    print(
        f"[SUCCESS] Generated SHA256SUMS.txt and SHA512SUMS.txt for {len(files)} artifacts."
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="VELOX Release Packaging Tool")
    add_target_argument(parser)
    parser.add_argument(
        "--version",
        default=None,
        help="Release version string (defaults to resolved target upstream_version).",
    )
    parser.add_argument(
        "--build-dir",
        default=None,
        help="Optional build output directory override (defaults to target.out_dir).",
    )
    parser.add_argument(
        "--portable", action="store_true", help="Generate portable ZIP package"
    )
    parser.add_argument(
        "--out-dir", default=str(RELEASES_DIR), help="Output releases directory"
    )
    args = parser.parse_args()

    target = resolve_target(args.target)
    version = args.version or target.upstream_version
    build_dir = Path(args.build_dir).resolve() if args.build_dir else target.out_dir
    out_dir = Path(args.out_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    print("=" * 60)
    print(" VELOX PRODUCTION RELEASE PACKAGING")
    print("=" * 60)
    print(f"Target:         {target.name}")
    print(f"Version:        {version}")
    print(f"Build Dir:      {build_dir}")
    print(f"Releases Dir:   {out_dir}")

    src_installer = build_dir / "velox_installer.exe"
    if not src_installer.exists():
        src_installer = build_dir / "mini_installer.exe"

    if src_installer.exists():
        dst_installer = out_dir / "velox_installer.exe"
        print(f"Staging installer: {src_installer.name} -> {dst_installer.name}...")
        shutil.copy2(src_installer, dst_installer)
        installer_h = compute_hash(dst_installer, "sha256")
        installer_sz = dst_installer.stat().st_size
    else:
        print(f"[WARNING] Installer not found in {build_dir}.")
        installer_h = None
        installer_sz = 0

    if args.portable:
        portable_zip = out_dir / f"velox-v{version}-win-x64-portable.zip"
        package_portable_zip(portable_zip, build_dir, version)

    manifest_file = out_dir / "version.json"
    if manifest_file.exists():
        with open(manifest_file, "r", encoding="utf-8") as f:
            manifest = json.load(f)
        manifest["version"] = version
        manifest["release_date"] = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        if "release_notes_url" in manifest:
            manifest["release_notes_url"] = re.sub(
                r"/tag/v[^/]+$", f"/tag/v{version}", manifest["release_notes_url"]
            )
        if installer_h:
            win_x64 = manifest.setdefault("platforms", {}).setdefault("win_x64", {})
            if "installer_url" in win_x64:
                win_x64["installer_url"] = re.sub(
                    r"/download/v[^/]+/",
                    f"/download/v{version}/",
                    win_x64["installer_url"],
                )
            win_x64["sha256"] = installer_h
            win_x64["size_bytes"] = installer_sz
        with open(manifest_file, "w", encoding="utf-8") as f:
            json.dump(manifest, f, indent=2)
        print("[SUCCESS] Updated releases/version.json with latest metadata & checksums.")

    generate_checksum_manifests(out_dir)

    print("\nRelease packaging completed successfully!")
    print(f"Artifacts ready in: {out_dir}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
