#!/usr/bin/env python3
"""
VELOX Phase 2 Thin-Overlay Architecture Tests
"""

import subprocess
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "scripts"))
from velox_target import resolve_target


def _get_target():
    return resolve_target(repo_root=REPO_ROOT)


class TestPhase2ThinOverlayArchitecture(unittest.TestCase):
    def test_extracted_modules_exist_and_registered_in_build_gn(self):
        target = _get_target()
        src = target.src_dir
        required_files = [
            "chrome/common/velox/velox_build_metadata.h",
            "chrome/common/velox/velox_version_info.h",
            "chrome/common/velox/velox_version_info.cc",
            "chrome/common/velox/shield/velox_shield_rules.h",
            "chrome/common/velox/shield/velox_shield_rules.cc",
            "chrome/common/velox/shield/velox_shield_throttle.h",
            "chrome/common/velox/shield/velox_shield_throttle.cc",
            "chrome/browser/velox/shield/velox_shield_navigation_throttle.h",
            "chrome/browser/velox/shield/velox_shield_navigation_throttle.cc",
            "chrome/browser/velox/privacy/velox_privacy_hooks.h",
            "chrome/browser/velox/privacy/velox_privacy_hooks.cc",
            "chrome/browser/velox/memory/velox_memory_policy.h",
            "chrome/browser/velox/memory/velox_memory_policy.cc",
            "chrome/browser/velox/updates/velox_update_policy.h",
            "chrome/browser/velox/updates/velox_update_policy.cc",
            "chrome/browser/ui/views/toolbar/velox/velox_update_views.h",
            "chrome/browser/ui/views/toolbar/velox/velox_update_views.cc",
            "chrome/browser/ui/views/toolbar/velox/velox_spaces_views.h",
            "chrome/browser/ui/views/toolbar/velox/velox_spaces_views.cc",
        ]
        if target.name == "m159":
            required_files.extend([
                "chrome/browser/velox/memory/BUILD.gn",
                "chrome/browser/velox/updates/BUILD.gn",
                "chrome/browser/velox/workspaces/BUILD.gn",
                "chrome/browser/ui/views/toolbar/velox/BUILD.gn",
            ])
        for rel in required_files:
            self.assertTrue((src / rel).exists(), f"Missing module file: {rel}")

        common_gn = (src / "chrome" / "common" / "BUILD.gn").read_text(encoding="utf-8")
        self.assertIn('source_set("velox_shield")', common_gn)
        self.assertIn('source_set("velox_version_info")', common_gn)

        browser_gn = (src / "chrome" / "browser" / "BUILD.gn").read_text(encoding="utf-8")
        self.assertIn("velox/privacy/velox_privacy_hooks.cc", browser_gn)
        self.assertIn("velox/shield/velox_shield_navigation_throttle.cc", browser_gn)

        toolbar_gn = (src / "chrome" / "browser" / "ui" / "views" / "toolbar" / "BUILD.gn").read_text(encoding="utf-8")
        if target.name == "m159":
            self.assertIn("//chrome/browser/velox/workspaces", browser_gn)
            self.assertIn("//chrome/browser/ui/views/toolbar/velox:headers", toolbar_gn)
            self.assertIn("//chrome/browser/ui/views/toolbar/velox:impl", toolbar_gn)
        else:
            self.assertIn("velox/memory/velox_memory_policy.cc", browser_gn)
            self.assertIn("velox/updates/velox_update_policy.cc", browser_gn)
            self.assertIn("velox/velox_spaces_views.cc", toolbar_gn)
            self.assertIn("velox/velox_update_views.cc", toolbar_gn)

    def test_upstream_hook_surfaces_are_thin(self):
        target = _get_target()
        src = target.src_dir
        base_ref = target.upstream_commit if target.name == "m159" else "HEAD"
        diff_args = [
            "git",
            "-C",
            str(src),
            "diff",
            "--numstat",
            base_ref,
        ]
        if target.name == "m159":
            diff_args.append("HEAD")
        diff_args.extend(["--", "chrome/browser/ui/views/toolbar/toolbar_view.cc"])

        res = subprocess.run(
            diff_args,
            capture_output=True,
            text=True,
            check=True,
        )
        parts = res.stdout.strip().split("\t")
        self.assertEqual(len(parts), 3)
        adds = int(parts[0])
        self.assertLess(adds, 60, f"toolbar_view.cc should stay thin (<60 adds), got {adds}")

        if target.name == "m159":
            discard_cc = (
                src / "chrome" / "browser" / "performance_manager" / "policies" / "discard_eligibility_policy.cc"
            ).read_text(encoding="utf-8")
            self.assertIn("IsTabProtectedFromDiscard", discard_cc)
            cbc = (src / "chrome" / "browser" / "chrome_content_browser_client.cc").read_text(encoding="utf-8")
            self.assertIn("AppendFarblingSeedSwitch", cbc)
            nav_cc = (
                src / "chrome" / "browser" / "chrome_content_browser_client_navigation_throttles.cc"
            ).read_text(encoding="utf-8")
            self.assertIn("VeloxShieldNavigationThrottle", nav_cc)
        else:
            tlu = (src / "chrome" / "browser" / "resource_coordinator" / "tab_lifecycle_unit.cc").read_text(encoding="utf-8")
            self.assertIn("velox::memory::IsTabProtectedFromDiscard", tlu)
            self.assertNotIn("DownloadCoreServiceFactory::GetForBrowserContext", tlu)
            cbc = (src / "chrome" / "browser" / "chrome_content_browser_client.cc").read_text(encoding="utf-8")
            self.assertIn("velox::privacy::AppendFarblingSeedSwitch", cbc)
            self.assertIn("velox_shield::VeloxShieldNavigationThrottle", cbc)
            self.assertNotIn("class VeloxShieldNavigationThrottle", cbc)

        throttle_h = (src / "chrome" / "common" / "velox" / "shield" / "velox_shield_throttle.h").read_text(encoding="utf-8")
        self.assertNotIn("delegate_->CancelWithError", throttle_h)

    def test_export_overlay_inventory_runs(self):
        target = _get_target()
        res = subprocess.run(
            ["python", str(REPO_ROOT / "scripts" / "export_overlay_inventory.py"), "--target", target.name],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
        )
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
        self.assertIn("velox_modules", res.stdout)


if __name__ == "__main__":
    unittest.main()
