#!/usr/bin/env python3
"""
VELOX Phase 1 Security, Versioning & Update Hardening Tests
"""

import base64
import json
import re
import subprocess
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "scripts"))
from velox_target import resolve_target


def _get_target():
    return resolve_target(repo_root=REPO_ROOT)


class TestPhase1VersionAndBuildIntegrity(unittest.TestCase):
    def test_chromium_version_truthful_and_velox_version_separated(self):
        target = _get_target()
        major, minor, build, patch = target.upstream_version.split(".")

        chrome_ver = (target.src_dir / "chrome" / "VERSION").read_text(encoding="utf-8")
        self.assertIn(f"MAJOR={major}", chrome_ver)
        self.assertIn(f"MINOR={minor}", chrome_ver)
        self.assertIn(f"BUILD={build}", chrome_ver)
        self.assertIn(f"PATCH={patch}", chrome_ver)

        velox_ver = (REPO_ROOT / "VELOX_VERSION").read_text(encoding="utf-8")
        self.assertIn("VELOX_MAJOR=", velox_ver)
        self.assertIn("CHROMIUM_UPSTREAM_VERSION=159.0.8154.59", velox_ver)
        self.assertIn(
            "CHROMIUM_UPSTREAM_COMMIT=feb46ee808abee961e9321277b70b55697d3f8ad",
            velox_ver,
        )
        self.assertIn("VELOX_LEGACY_M134_VERSION=134.0.6998.178", velox_ver)
        self.assertIn(
            "VELOX_LEGACY_M134_COMMIT=81fef1e264547cc88c9450117b091ea5798a5adf",
            velox_ver,
        )

        meta_h = (
            target.src_dir
            / "chrome"
            / "common"
            / "velox"
            / "velox_build_metadata.h"
        )
        self.assertTrue(meta_h.exists())
        meta_text = meta_h.read_text(encoding="utf-8")
        self.assertIn(
            f'kChromiumUpstreamVersion[] = "{target.upstream_version}"', meta_text
        )
        self.assertIn(target.upstream_commit, meta_text)

    def test_args_gn_disables_dummy_lastchange(self):
        target = _get_target()
        args_gn = (target.out_dir / "args.gn").read_text(encoding="utf-8")
        self.assertIn("use_dummy_lastchange = false", args_gn)

        release_gn = target.release_args_template.read_text(encoding="utf-8")
        self.assertIn("use_dummy_lastchange = false", release_gn)

    def test_generated_version_info_values_non_zero_revision(self):
        target = _get_target()
        viv_h = (
            target.out_dir
            / "gen"
            / "base"
            / "version_info"
            / "version_info_values.h"
        )
        self.assertTrue(viv_h.exists())
        text = viv_h.read_text(encoding="utf-8")
        self.assertIn(f'#define PRODUCT_VERSION "{target.upstream_version}"', text)
        self.assertIn(target.upstream_commit, text)
        self.assertNotIn("0000000000000000000000000000000000000000", text)


class TestPhase1UpdaterHardening(unittest.TestCase):
    def test_windows_policy_and_updater_reject_unsigned_and_unpinned(self):
        target = _get_target()
        policy_cc = (
            target.src_dir
            / "chrome"
            / "browser"
            / "velox"
            / "updates"
            / "velox_update_policy.cc"
        ).read_text(encoding="utf-8")
        win_cc = (
            target.src_dir
            / "chrome"
            / "browser"
            / "upgrade_detector"
            / "get_installed_version_win.cc"
        ).read_text(encoding="utf-8")

        self.assertIn("win_verify_trust_status == kStatusNoSignature", policy_cc)
        self.assertIn("F8528AB1C84595CD2C054945F0DCEC4A6EBA4092CBBFE4920ABFBE9A45CB2C85", policy_cc)
        self.assertIn("GetProductionSignerCertSha256Allowlist()", policy_cc)
        self.assertIn("EvaluateWindowsCertificatePolicy", win_cc)
        self.assertIn("LOAD_LIBRARY_SEARCH_SYSTEM32", win_cc)
        self.assertIn("CryptQueryObject", win_cc)
        self.assertIn("CreateNewTempDirectory", win_cc)
        self.assertIn("FILE_SHARE_READ", win_cc)
        self.assertNotIn("urlmon.dll", win_cc)
        self.assertNotIn('base::FilePath(L"curl.exe")', win_cc)
        self.assertNotIn("status == (LONG)0x800B0100L", win_cc)

    def test_linux_updater_never_executes_remote_shell_script(self):
        target = _get_target()
        linux_cc = (
            target.src_dir
            / "chrome"
            / "browser"
            / "upgrade_detector"
            / "get_installed_version_linux.cc"
        ).read_text(encoding="utf-8")

        self.assertNotIn("velox-linux.sh", linux_cc)
        self.assertNotIn("| bash", linux_cc)
        self.assertNotIn("/bin/bash", linux_cc)
        self.assertIn("VerifyFileSha256", linux_cc)
        self.assertIn("ParseAndVerifyManifestJson", linux_cc)

    def test_velox_linux_script_embeds_exact_spki_key(self):
        target = _get_target()
        policy_h = (
            target.src_dir
            / "chrome"
            / "browser"
            / "velox"
            / "updates"
            / "velox_update_policy.h"
        ).read_text(encoding="utf-8")
        hex_chunks = re.findall(r'"([0-9A-F]{40,})"', policy_h)
        spki_hex = "".join(hex_chunks)
        self.assertGreater(len(spki_hex), 400)

        script_text = (REPO_ROOT / "scripts" / "velox-linux.sh").read_text(
            encoding="utf-8"
        )
        m = re.search(
            r"-----BEGIN PUBLIC KEY-----\s*(.*?)\s*-----END PUBLIC KEY-----",
            script_text,
            re.DOTALL,
        )
        self.assertIsNotNone(m)
        pem_b64 = re.sub(r"\s+", "", m.group(1))
        self.assertEqual(base64.b64decode(pem_b64).hex().upper(), spki_hex.upper())
        self.assertIn("openssl dgst -sha256 -verify", script_text)

    def test_rsa_2048_manifest_verification_real_and_tampered(self):
        sys.path.insert(0, str(REPO_ROOT / "scripts"))
        import check_update

        dist_manifest = REPO_ROOT / "dist" / "version.json"
        self.assertTrue(dist_manifest.exists())
        data = json.loads(dist_manifest.read_text(encoding="utf-8"))
        installer = data["installer"]
        schema_version = int(data.get("schema_version", 1))
        if schema_version >= 2:
            valid_v2_installer = (
                f"v2|{data['velox_version']}|{data['chromium_version']}"
                f"|installer|{installer['download_url']}|{installer['sha256']}"
            )
            self.assertTrue(
                check_update.verify_manifest_rsa_signature(
                    valid_v2_installer, installer["signature"]
                )
            )
            tampered_v2 = (
                f"v2|{data['velox_version']}|{data['chromium_version']}"
                f"|installer|https://evil.example/payload.exe|{installer['sha256']}"
            )
            self.assertFalse(
                check_update.verify_manifest_rsa_signature(
                    tampered_v2, installer["signature"]
                )
            )
            self.assertFalse(
                check_update.verify_manifest_rsa_signature(valid_v2_installer, "")
            )
            portable = data.get("portable")
            if portable:
                valid_v2_portable = (
                    f"v2|{data['velox_version']}|{data['chromium_version']}"
                    f"|portable|{portable['download_url']}|{portable['sha256']}"
                )
                self.assertTrue(
                    check_update.verify_manifest_rsa_signature(
                        valid_v2_portable, portable["signature"]
                    )
                )
            # Also verify legacy M134 v1 top-level migration signature when present.
            if data.get("version") and data.get("signature"):
                valid_v1 = (
                    f"{data['version']}|{installer['download_url']}|{installer['sha256']}"
                )
                self.assertTrue(
                    check_update.verify_manifest_rsa_signature(
                        valid_v1, data["signature"]
                    )
                )
                tampered_v1 = (
                    f"{data['version']}|https://evil.example/payload.exe|{installer['sha256']}"
                )
                self.assertFalse(
                    check_update.verify_manifest_rsa_signature(
                        tampered_v1, data["signature"]
                    )
                )
        else:
            valid_payload = (
                f"{data['version']}|{installer['download_url']}|{installer['sha256']}"
            )
            self.assertTrue(
                check_update.verify_manifest_rsa_signature(
                    valid_payload, installer["signature"]
                )
            )
            tampered_payload = (
                f"{data['version']}|https://evil.example/payload.exe|{installer['sha256']}"
            )
            self.assertFalse(
                check_update.verify_manifest_rsa_signature(
                    tampered_payload, installer["signature"]
                )
            )
            self.assertFalse(
                check_update.verify_manifest_rsa_signature(valid_payload, "")
            )

    def test_sign_binaries_certificate_pinning(self):
        sys.path.insert(0, str(REPO_ROOT / "scripts"))
        import sign_binaries

        setup_exe = REPO_ROOT / "dist" / "VeloxSetup.exe"
        if not setup_exe.exists():
            self.skipTest("dist/VeloxSetup.exe not present")

        # Must reject self-signed cert by default when allow_self_signed=False
        ok_strict, _ = sign_binaries.verify_signature(
            setup_exe, allow_self_signed=False, expected_publisher="VELOX"
        )
        self.assertFalse(ok_strict)

        # Must accept when pinned test cert SHA-256 matches AND allow_self_signed=True
        ok_pinned, _ = sign_binaries.verify_signature(
            setup_exe,
            allow_self_signed=True,
            expected_publisher="VELOX",
            expected_cert_sha256="F8528AB1C84595CD2C054945F0DCEC4A6EBA4092CBBFE4920ABFBE9A45CB2C85",
        )
        self.assertTrue(ok_pinned)

        # Must reject mismatched pinned cert SHA-256 even with allow_self_signed=True
        ok_wrong_pin, _ = sign_binaries.verify_signature(
            setup_exe,
            allow_self_signed=True,
            expected_publisher="VELOX",
            expected_cert_sha256="0" * 64,
        )
        self.assertFalse(ok_wrong_pin)

    def test_truthful_ui_and_help_status(self):
        target = _get_target()
        basic_cc = (
            target.src_dir
            / "chrome"
            / "browser"
            / "ui"
            / "webui"
            / "help"
            / "version_updater_basic.cc"
        ).read_text(encoding="utf-8")
        win_updater_cc = (
            target.src_dir
            / "chrome"
            / "browser"
            / "ui"
            / "webui"
            / "help"
            / "version_updater_win.cc"
        ).read_text(encoding="utf-8")
        toolbar_cc = (
            target.src_dir
            / "chrome"
            / "browser"
            / "ui"
            / "views"
            / "toolbar"
            / "velox"
            / "velox_update_views.cc"
        ).read_text(encoding="utf-8")
        perf_cc = (
            target.src_dir
            / "chrome"
            / "browser"
            / "ui"
            / "webui"
            / "velox"
            / "velox_performance_ui.cc"
        ).read_text(encoding="utf-8")

        self.assertIn("CheckVeloxUpdateNow", basic_cc)
        self.assertIn("CheckVeloxUpdateNow", win_updater_cc)
        self.assertNotIn("VELOX standalone version is up to date", win_updater_cc)
        self.assertNotIn("Version 134.0 Ultra", toolbar_cc)
        self.assertIn("GetVeloxUpdateStatus()", toolbar_cc)
        self.assertIn("UseDedicatedProcessesForAllSites()", perf_cc)
        self.assertIn("sandbox::policy::switches::kNoSandbox", perf_cc)

    def test_packaging_script_no_unconditional_allow_self_signed(self):
        pkg_ps1 = (REPO_ROOT / "dist" / "package_release.ps1").read_text(
            encoding="utf-8"
        )
        self.assertIn("AllowSelfSignedDevCert", pkg_ps1)
        self.assertIn("schema_version    = 2", pkg_ps1)
        self.assertIn("velox_version     = $VeloxVersion", pkg_ps1)

    def test_no_private_keys_tracked_in_git(self):
        res = subprocess.run(
            ["git", "-C", str(REPO_ROOT), "ls-files"],
            capture_output=True,
            text=True,
            check=True,
        )
        tracked = res.stdout.splitlines()
        sensitive = [
            f
            for f in tracked
            if re.search(r"\.(pfx|p12|pem|key|jks|keystore)$", f, re.IGNORECASE)
        ]
        self.assertEqual(sensitive, [])


if __name__ == "__main__":
    unittest.main()
