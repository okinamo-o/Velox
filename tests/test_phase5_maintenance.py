#!/usr/bin/env python3
"""
VELOX Phase 5 Maintenance, Tracking & Packaging Hygiene Tests
"""

import subprocess
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent


class TestPhase5MaintenancePipeline(unittest.TestCase):
    def test_upstream_tracker_offline_passes(self):
        res = subprocess.run(
            ["python", str(REPO_ROOT / "scripts" / "check_chromium_upstream.py"), "--offline"],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
        )
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
        self.assertIn("Offline consistency check PASSED.", res.stdout)

    def test_migration_scripts_and_policy_docs_exist(self):
        self.assertTrue((REPO_ROOT / "scripts" / "bootstrap_chromium_migration.ps1").exists())
        self.assertTrue((REPO_ROOT / "docs" / "maintenance-and-release-policy.md").exists())
        self.assertTrue((REPO_ROOT / "docs" / "chromium-159-migration-plan.md").exists())
        self.assertTrue((REPO_ROOT / "docs" / "thin-overlay-architecture.md").exists())

        gitignore = (REPO_ROOT / ".gitignore").read_text(encoding="utf-8")
        self.assertIn("chromium-159/", gitignore)
        self.assertIn("src-*/", gitignore)


if __name__ == "__main__":
    unittest.main()
