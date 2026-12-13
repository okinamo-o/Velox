#!/usr/bin/env python3
"""
VELOX Phase 2 Thin-Overlay Architecture Tests
"""

import subprocess
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent


class TestPhase2ThinOverlayArchitecture(unittest.TestCase):
    def test_extracted_modules_exist_and_registered_in_build_gn(self):
        src = REPO_ROOT / "src"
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
        for rel in required_files:
            self.assertTrue((src / rel).exists(), f"Missing module file: {rel}")

        common_gn = (src / "chrome" / "common" / "BUILD.gn").read_text(encoding="utf-8")
        self.assertIn('source_set("velox_shield")', common_gn)
        self.assertIn('source_set("velox_version_info")', common_gn)

        browser_gn = (src / "chrome" / "browser" / "BUILD.gn").read_text(encoding="utf-8")
        self.assertIn("velox/memory/velox_memory_policy.cc", browser_gn)
        self.assertIn("velox/privacy/velox_privacy_hooks.cc", browser_gn)
        self.assertIn("velox/shield/velox_shield_navigation_throttle.cc", browser_gn)
        self.assertIn("velox/updates/velox_update_policy.cc", browser_gn)

        toolbar_gn = (src / "chrome" / "browser" / "ui" / "views" / "toolbar" / "BUILD.gn").read_text(encoding="utf-8")
        self.assertIn("velox/velox_spaces_views.cc", toolbar_gn)
        self.assertIn("velox/velox_update_views.cc", toolbar_gn)

    def test_upstream_hook_surfaces_are_thin(self):
        src = REPO_ROOT / "src"
        res = subprocess.run(
            ["git", "-C", str(src), "diff", "--numstat", "HEAD", "--", "chrome/browser/ui/views/toolbar/toolbar_view.cc"],
            capture_output=True,
            text=True,
            check=True,
        )
        parts = res.stdout.strip().split("\t")
        self.assertEqual(len(parts), 3)
        adds = int(parts[0])
        self.assertLess(adds, 60, f"toolbar_view.cc should stay thin (<60 adds), got {adds}")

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
        res = subprocess.run(
            ["python", str(REPO_ROOT / "scripts" / "export_overlay_inventory.py")],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
        )
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
        self.assertIn("velox_modules", res.stdout)


if __name__ == "__main__":
    unittest.main()
