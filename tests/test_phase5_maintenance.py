#!/usr/bin/env python3
"""
VELOX Phase 5 Maintenance, Tracking & Packaging Hygiene Tests
"""

import subprocess
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "scripts"))
from velox_target import resolve_target


class TestPhase5MaintenancePipeline(unittest.TestCase):
    def test_upstream_tracker_offline_passes(self):
        # Default target (M159)
        res_m159 = subprocess.run(
            ["python", str(REPO_ROOT / "scripts" / "check_chromium_upstream.py"), "--offline"],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
        )
        self.assertEqual(res_m159.returncode, 0, res_m159.stdout + res_m159.stderr)
        self.assertIn("Target                 : m159", res_m159.stdout)
        self.assertIn("Offline consistency check PASSED.", res_m159.stdout)

        # Explicit legacy M134 fallback
        res_m134 = subprocess.run(
            [
                "python",
                str(REPO_ROOT / "scripts" / "check_chromium_upstream.py"),
                "--target",
                "m134",
                "--offline",
            ],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
        )
        self.assertEqual(res_m134.returncode, 0, res_m134.stdout + res_m134.stderr)
        self.assertIn("Target                 : m134", res_m134.stdout)
        self.assertIn("Offline consistency check PASSED.", res_m134.stdout)

    def test_generate_build_info_check_read_only(self):
        for target_args in ([], ["--target", "m134"]):
            res = subprocess.run(
                ["python", str(REPO_ROOT / "scripts" / "generate_build_info.py"), *target_args, "--check"],
                cwd=str(REPO_ROOT),
                capture_output=True,
                text=True,
            )
            self.assertEqual(res.returncode, 0, res.stdout + res_m_err(res))
            self.assertIn("Metadata check PASSED", res.stdout)

    def test_velox_target_resolver_precedence_and_validation(self):
        t_default = resolve_target(cli_target=None, repo_root=REPO_ROOT, env={})
        self.assertEqual(t_default.name, "m159")
        self.assertEqual(t_default.upstream_version, "159.0.8154.59")

        t_env = resolve_target(
            cli_target=None, repo_root=REPO_ROOT, env={"VELOX_TARGET": "m134"}
        )
        self.assertEqual(t_env.name, "m134")
        self.assertEqual(t_env.upstream_version, "134.0.6998.178")

        # Explicit CLI overrides VELOX_TARGET env var
        t_cli_wins = resolve_target(
            cli_target="m159", repo_root=REPO_ROOT, env={"VELOX_TARGET": "m134"}
        )
        self.assertEqual(t_cli_wins.name, "m159")

        with self.assertRaises(ValueError):
            resolve_target(cli_target="m999", repo_root=REPO_ROOT, env={})
        with self.assertRaises(ValueError):
            resolve_target(
                cli_target=None, repo_root=REPO_ROOT, env={"VELOX_TARGET": "invalid"}
            )

    def test_migration_scripts_and_policy_docs_exist(self):
        self.assertTrue((REPO_ROOT / "scripts" / "bootstrap_chromium_migration.ps1").exists())
        self.assertTrue((REPO_ROOT / "scripts" / "enter_m159_path_a_env.ps1").exists())
        self.assertTrue((REPO_ROOT / "build" / "m159_path_a_args.gn").exists())
        self.assertTrue((REPO_ROOT / "build" / "m134_release_args.gn").exists())
        self.assertTrue((REPO_ROOT / "docs" / "maintenance-and-release-policy.md").exists())
        self.assertTrue((REPO_ROOT / "docs" / "chromium-159-migration-plan.md").exists())
        self.assertTrue((REPO_ROOT / "docs" / "thin-overlay-architecture.md").exists())

        m159_rel = (REPO_ROOT / "build" / "release_args.gn").read_text(encoding="utf-8")
        self.assertNotIn("enable_nacl = false", m159_rel)
        self.assertNotIn("v8_symbol_level = 0", m159_rel)
        self.assertIn("use_dummy_lastchange = false", m159_rel)

        m134_rel = (REPO_ROOT / "build" / "m134_release_args.gn").read_text(encoding="utf-8")
        self.assertIn("enable_nacl = false", m134_rel)
        self.assertIn("v8_symbol_level = 0", m134_rel)

        gitignore = (REPO_ROOT / ".gitignore").read_text(encoding="utf-8")
        self.assertIn("chromium-159/", gitignore)
        self.assertIn("src-*/", gitignore)


def res_m_err(res: subprocess.CompletedProcess) -> str:
    return res.stderr or ""


if __name__ == "__main__":
    unittest.main()
