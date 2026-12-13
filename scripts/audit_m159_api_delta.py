#!/usr/bin/env python3
"""
Compares Velox's M134 hook points and modules against a parallel Chromium M159
source tree (e.g., d:/Velox/chromium-159/src) and reports concrete API/structural deltas.
"""

import argparse
import json
import re
from pathlib import Path


def check_file(src_dir: Path, rel: str, patterns: list[str]) -> dict:
    p = src_dir / rel
    if not p.exists():
        return {"exists": False, "matches": {}}
    text = p.read_text(encoding="utf-8", errors="ignore")
    matches = {pat: bool(re.search(pat, text)) for pat in patterns}
    return {"exists": True, "line_count": len(text.splitlines()), "matches": matches}


def main() -> int:
    parser = argparse.ArgumentParser(description="Audit Chromium M159 API delta for Velox")
    parser.add_argument(
        "--m159-src",
        default=r"d:\Velox\chromium-159\src",
        help="Path to parallel M159 chromium/src directory",
    )
    parser.add_argument("--json-out", default=None, help="Optional JSON output path")
    args = parser.parse_args()

    m159 = Path(args.m159_src)
    if not m159.exists():
        print(f"ERROR: M159 source directory not found: {m159}")
        return 1

    ver_text = (m159 / "chrome" / "VERSION").read_text(encoding="utf-8").strip()

    checks = {
        "toolbar_view.cc": check_file(
            m159,
            "chrome/browser/ui/views/toolbar/toolbar_view.cc",
            [r"void ToolbarView::Init\(\)", r"UpdateTypeAndSeverity", r"PinnedToolbarActionsContainer"],
        ),
        "toolbar_BUILD.gn": check_file(
            m159,
            "chrome/browser/ui/views/toolbar/BUILD.gn",
            [r'source_set\("toolbar"\)'],
        ),
        "multi_contents_view.h": check_file(
            m159,
            "chrome/browser/ui/views/frame/multi_contents_view.h",
            [r"class MultiContentsView", r"SplitTabId", r"ContentsContainerView"],
        ),
        "tab_strip_model.h": check_file(
            m159,
            "chrome/browser/ui/tabs/tab_strip_model.h",
            [r"class TabStripModel", r"TabCollection", r"SplitTabId", r"kSplit"],
        ),
        "tab_strip.cc": check_file(
            m159,
            "chrome/browser/ui/views/tabs/tab_strip.cc",
            [r"TabStrip::TabStrip", r"AddTabAt", r"TabContainer"],
        ),
        "chrome_content_browser_client.cc": check_file(
            m159,
            "chrome/browser/chrome_content_browser_client.cc",
            [
                r"CreateThrottlesForNavigation",
                r"NavigationThrottleRegistry",
                r"CreateURLLoaderThrottles",
                r"AppendExtraCommandLineSwitches",
            ],
        ),
        "tab_lifecycle_unit.cc": check_file(
            m159,
            "chrome/browser/resource_coordinator/tab_lifecycle_unit.cc",
            [r"TabLifecycleUnit::CanDiscard", r"LifecycleUnitDiscardReason"],
        ),
        "get_installed_version_win.cc": check_file(
            m159,
            "chrome/browser/upgrade_detector/get_installed_version_win.cc",
            [r"void GetInstalledVersion\("],
        ),
        "get_installed_version_linux.cc": check_file(
            m159,
            "chrome/browser/upgrade_detector/get_installed_version_linux.cc",
            [r"void GetInstalledVersion\("],
        ),
        "version_updater_basic.cc": check_file(
            m159,
            "chrome/browser/ui/webui/help/version_updater_basic.cc",
            [r"class VersionUpdaterBasic"],
        ),
        "version_ui.cc": check_file(
            m159,
            "chrome/browser/ui/webui/version/version_ui.cc",
            [r"AddVersionDetailStrings", r"GetAnnotatedVersionStringForUi"],
        ),
        "url_loader_throttle_provider_impl.cc": check_file(
            m159,
            "chrome/renderer/url_loader_throttle_provider_impl.cc",
            [r"URLLoaderThrottleProviderImpl::CreateThrottles"],
        ),
        "identifiability_digest_helpers.cc": check_file(
            m159,
            "third_party/blink/renderer/platform/privacy_budget/identifiability_digest_helpers.cc",
            [r"IdentifiabilityBenignStringToken"],
        ),
        "execution_context.cc": check_file(
            m159,
            "third_party/blink/renderer/core/execution_context/execution_context.cc",
            [r"SecurityOrigin", r"RegistrableDomain"],
        ),
        "webgl_rendering_context_base.cc": check_file(
            m159,
            "third_party/blink/renderer/modules/webgl/webgl_rendering_context_base.cc",
            [r"readPixels", r"getParameter"],
        ),
        "ntp_app_ts": check_file(
            m159,
            "chrome/browser/resources/new_tab_page/app.ts",
            [r"CrLitElement", r"PolymerElement"],
        ),
        "vs_toolchain.py": check_file(
            m159,
            "build/vs_toolchain.py",
            [r"2022", r"2026", r"10\.0\.26100", r"10\.0\.22621"],
        ),
    }

    report = {"chrome_version": ver_text.splitlines(), "checks": checks}
    if args.json_out:
        Path(args.json_out).write_text(json.dumps(report, indent=2), encoding="utf-8")

    print("=== Chromium M159 API Delta Audit ===")
    print("VERSION:", " ".join(report["chrome_version"]))
    for name, res in checks.items():
        if not res["exists"]:
            print(f"  [MISSING] {name}")
        else:
            hits = ", ".join(f"{k}={v}" for k, v in res["matches"].items())
            print(f"  [OK] {name} ({res['line_count']} lines): {hits}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
