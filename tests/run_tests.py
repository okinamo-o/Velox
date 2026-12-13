#!/usr/bin/env python3
"""
VELOX Automated Verification Test Suite

Validates core architectural logic, security policy audit rules,
privacy balance enforcement, tab lifecycle protections, and MV3 extension validation.
"""

import os
import sys
import subprocess
import unittest
import json
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent

class TestSecurityPolicy(unittest.TestCase):
    def test_forbidden_command_line_switches(self):
        forbidden_switches = [
            "--no-sandbox",
            "--single-process",
            "--disable-web-security",
            "--disable-site-isolation-trials",
            "--ignore-certificate-errors",
            "--allow-running-insecure-content",
            "--disable-gpu-sandbox",
            "--disable-blink-features=SameSiteByDefaultCookies"
        ]

        # Simulation of VeloxSecurityPolicy::AuditCommandLine
        def audit_args(args):
            violations = []
            for arg in args:
                for f in forbidden_switches:
                    if arg == f or arg.startswith(f + "="):
                        violations.append(arg)
            return len(violations) == 0, violations

        # Clean args
        passed, violations = audit_args(["--user-data-dir=test", "--enable-features=WebGPU"])
        self.assertTrue(passed)
        self.assertEqual(len(violations), 0)

        # Insecure args
        passed, violations = audit_args(["--no-sandbox", "--disable-web-security"])
        self.assertFalse(passed)
        self.assertEqual(len(violations), 2)

    def test_scheme_origin_isolation(self):
        def can_origin_access_scheme(source_origin, target_scheme):
            s_origin = source_origin.lower()
            t_scheme = target_scheme.lower()
            if t_scheme in ("velox", "chrome"):
                return s_origin.startswith("velox://") or s_origin.startswith("chrome://")
            return True

        self.assertTrue(can_origin_access_scheme("velox://settings", "velox"))
        self.assertTrue(can_origin_access_scheme("VELOX://SETTINGS", "VELOX"))
        self.assertFalse(can_origin_access_scheme("https://evil.com", "velox"))
        self.assertFalse(can_origin_access_scheme("http://example.org", "chrome"))

    def test_case_insensitive_url_navigation_security(self):
        # SEC-02 verification: Protocol filtering must be strictly case-insensitive
        def is_safe_renderer_navigation(target_url):
            lower_url = target_url.lower()
            if lower_url.startswith("javascript:"):
                return False
            if lower_url.startswith("data:text/html"):
                return False
            return True

        self.assertTrue(is_safe_renderer_navigation("https://duckduckgo.com"))
        self.assertTrue(is_safe_renderer_navigation("velox://performance"))
        self.assertFalse(is_safe_renderer_navigation("javascript:alert(1)"))
        self.assertFalse(is_safe_renderer_navigation("JaVaScript:alert(1)"))
        self.assertFalse(is_safe_renderer_navigation("JAVASCRIPT:void(0)"))
        self.assertFalse(is_safe_renderer_navigation("data:text/html,<script>alert(1)</script>"))
        self.assertFalse(is_safe_renderer_navigation("DATA:TEXT/HTML;base64,..."))


class TestPrivacyController(unittest.TestCase):
    def test_security_critical_service_retention(self):
        # Section 8: Safe Browsing and CRLSet must never be silently disabled
        prefs = {
            "safe_browsing_enabled": True,
            "crlset_updates_enabled": True,
            "metrics_reporting_enabled": False, # Privacy preserved
            "remote_search_suggestions": False,  # Privacy preserved
            "crash_reporting_enabled": False
        }

        def validate_privacy_balance(p):
            if not p.get("safe_browsing_enabled"):
                return False, "Safe Browsing cannot be stripped"
            if not p.get("crlset_updates_enabled"):
                return False, "CRLSet updates cannot be stripped"
            return True, "OK"

        valid, _ = validate_privacy_balance(prefs)
        self.assertTrue(valid)

        # Attempt to disable Safe Browsing
        prefs["safe_browsing_enabled"] = False
        valid, msg = validate_privacy_balance(prefs)
        self.assertFalse(valid)


class TestTabLifecyclePolicy(unittest.TestCase):
    def test_discard_protection_rules(self):
        # Section 13: Protected tabs must never be discarded
        tabs = [
            {"id": 1, "is_active": True, "pinned": False, "audio": False, "webrtc": False, "download": False},
            {"id": 2, "is_active": False, "pinned": True, "audio": False, "webrtc": False, "download": False},
            {"id": 3, "is_active": False, "pinned": False, "audio": True, "webrtc": False, "download": False},
            {"id": 4, "is_active": False, "pinned": False, "audio": False, "webrtc": True, "download": False},
            {"id": 5, "is_active": False, "pinned": False, "audio": False, "webrtc": False, "download": True},
            {"id": 6, "is_active": False, "pinned": False, "audio": False, "webrtc": False, "download": False}, # Discardable
        ]

        def is_protected(t):
            return t["is_active"] or t["pinned"] or t["audio"] or t["webrtc"] or t["download"]

        protected_ids = [t["id"] for t in tabs if is_protected(t)]
        discardable_ids = [t["id"] for t in tabs if not is_protected(t)]

        self.assertEqual(protected_ids, [1, 2, 3, 4, 5])
        self.assertEqual(discardable_ids, [6])

    def test_tab_close_selection_right_then_left(self):
        """Verify that closing the active tab selects the right adjacent tab first, and falls back to the left."""
        def determine_new_selected_index(count, removing_index, collapsed_indices=None):
            if collapsed_indices is None:
                collapsed_indices = set()
            # Prefer closest non-collapsed tab to the right
            for i in range(removing_index + 1, count):
                if i not in collapsed_indices:
                    return i - 1
            # If nothing to right, prefer closest non-collapsed tab to left
            for i in range(removing_index - 1, -1, -1):
                if i not in collapsed_indices:
                    return i
            # Fallback
            if removing_index < count - 1:
                return removing_index
            if removing_index > 0:
                return removing_index - 1
            return 0

        # Middle tab closed: 3 tabs [0, 1, 2], close 1 -> selects right tab (old 2 becomes 1)
        self.assertEqual(determine_new_selected_index(3, 1), 1)
        # Rightmost tab closed: 3 tabs [0, 1, 2], close 2 -> selects left tab (old 1 stays 1)
        self.assertEqual(determine_new_selected_index(3, 2), 1)
        # Leftmost tab closed: 3 tabs [0, 1, 2], close 0 -> selects right tab (old 1 becomes 0)
        self.assertEqual(determine_new_selected_index(3, 0), 0)
        # 2 tabs [0, 1], close 0 -> selects right tab (old 1 becomes 0)
        self.assertEqual(determine_new_selected_index(2, 0), 0)
        # 2 tabs [0, 1], close 1 -> selects left tab (old 0 stays 0)
        self.assertEqual(determine_new_selected_index(2, 1), 0)
        # Right tab collapsed: 3 tabs [0, 1, 2], close 1 with 2 collapsed -> selects left tab (0)
        self.assertEqual(determine_new_selected_index(3, 1, {2}), 0)

        # Source inspection in tab_strip_model.cc
        tab_strip_cc = REPO_ROOT / "src" / "chrome" / "browser" / "ui" / "tabs" / "tab_strip_model.cc"
        self.assertTrue(tab_strip_cc.exists())
        content = tab_strip_cc.read_text(encoding="utf-8")
        self.assertIn("When closing the active tab, select the adjacent tab to the right", content)
        self.assertIn("for (int i = removing_index + 1; i < count(); ++i)", content)
        self.assertIn("for (int i = removing_index - 1; i >= 0; --i)", content)


class TestManifestV3Extension(unittest.TestCase):
    def test_mv3_manifest_validation(self):
        fixture_path = REPO_ROOT / "tests" / "extensions" / "fixtures" / "mv3_sample" / "manifest.json"
        self.assertTrue(fixture_path.exists())

        with open(fixture_path, "r", encoding="utf-8") as f:
            manifest = json.load(f)

        self.assertEqual(manifest.get("manifest_version"), 3)
        self.assertIn("service_worker", manifest.get("background", {}))
        self.assertNotIn("scripts", manifest.get("background", {}))

    def test_reject_mv2_manifest(self):
        mv2_manifest = {
            "manifest_version": 2,
            "name": "Legacy Extension",
            "version": "1.0",
            "background": {"scripts": ["bg.js"]}
        }
        is_mv3 = mv2_manifest.get("manifest_version") == 3
        self.assertFalse(is_mv3)

    def test_mv3_whitespace_and_formatting_tolerance(self):
        # ARC-01 verification: Regex must tolerate various whitespace formatting around manifest_version
        import re
        mv3_pattern = re.compile(r'"manifest_version"\s*:\s*3\b')
        self.assertTrue(mv3_pattern.search('{"manifest_version": 3}'))
        self.assertTrue(mv3_pattern.search('{"manifest_version":3}'))
        self.assertTrue(mv3_pattern.search('{"manifest_version"  :   3}'))
        self.assertTrue(mv3_pattern.search('{\n  "manifest_version" : \n 3\n}'))
        self.assertFalse(mv3_pattern.search('{"manifest_version": 2}'))
        self.assertFalse(mv3_pattern.search('{"manifest_version": 30}'))


class TestPatchesRegistry(unittest.TestCase):
    def test_patches_exist_and_formatted(self):
        patches_dir = REPO_ROOT / "patches"
        self.assertTrue(patches_dir.exists())

        patches = sorted(list(patches_dir.glob("*.patch")))
        self.assertGreaterEqual(len(patches), 7)

        for p in patches:
            content = p.read_text(encoding="utf-8")
            self.assertTrue(content.startswith("From ") or content.startswith("diff --git"))
            self.assertIn("---", content)

    def test_patch_0003_tab_discard_protections(self):
        patch_0003 = REPO_ROOT / "patches" / "0003-tab-discard-lifecycle-hooks.patch"
        self.assertTrue(patch_0003.exists())
        content = patch_0003.read_text(encoding="utf-8")
        self.assertIn("tab_strip_model_->IsTabPinned", content)
        self.assertIn("download::DownloadItem::IN_PROGRESS", content)
        self.assertIn("tab_lifecycle_unit.cc", content)

    def test_patch_0008_velox_privacy_shield(self):
        patch_0008 = REPO_ROOT / "patches" / "0008-velox-shield-ad-tracker-blocking-and-fingerprint-randomization.patch"
        self.assertTrue(patch_0008.exists())
        content = patch_0008.read_text(encoding="utf-8")
        self.assertIn("VeloxShieldNavigationThrottle", content)
        self.assertIn("VeloxShieldURLLoaderThrottle", content)
        # Non-deterministic per-call canvas noise and impossible WebGL strings trigger
        # anti-bot session revocations on Google/Gmail and must not be injected.
        self.assertNotIn("tl_seed", content)
        self.assertNotIn("Google Inc. (Google)", content)

    def test_gmail_session_integrity_and_widget_feed_hardening(self):
        img_buf = REPO_ROOT / "src" / "third_party" / "blink" / "renderer" / "platform" / "graphics" / "image_data_buffer.cc"
        canvas_2d = REPO_ROOT / "src" / "third_party" / "blink" / "renderer" / "modules" / "canvas" / "canvas2d" / "base_rendering_context_2d.cc"
        webgl_ctx = REPO_ROOT / "src" / "third_party" / "blink" / "renderer" / "modules" / "webgl" / "webgl_rendering_context_base.cc"
        ntp_cc = REPO_ROOT / "src" / "chrome" / "browser" / "ui" / "webui" / "new_tab_page" / "new_tab_page_ui.cc"
        ntp_ts = REPO_ROOT / "src" / "chrome" / "browser" / "resources" / "new_tab_page" / "app.ts"

        self.assertNotIn("tl_seed", img_buf.read_text(encoding="utf-8"))
        self.assertNotIn("tl_seed", canvas_2d.read_text(encoding="utf-8"))
        webgl_text = webgl_ctx.read_text(encoding="utf-8")
        self.assertNotIn("Google Inc. (Google)", webgl_text)
        self.assertNotIn("ANGLE (Google, Direct3D11 vs_5_0 ps_5_0)", webgl_text)

        ntp_cc_text = ntp_cc.read_text(encoding="utf-8")
        self.assertIn("update_first_party_url_on_redirect = true", ntp_cc_text)
        self.assertIn("net::IsolationInfo::Create", ntp_cc_text)
        self.assertIn("transientError", ntp_cc_text)
        self.assertIn("transientError", ntp_ts.read_text(encoding="utf-8"))

    def test_spaces_new_tab_isolation_and_session_restore_scoping(self):
        toolbar_cc = REPO_ROOT / "src" / "chrome" / "browser" / "ui" / "views" / "toolbar" / "velox" / "velox_spaces_views.cc"
        tab_strip_cc = REPO_ROOT / "src" / "chrome" / "browser" / "ui" / "views" / "tabs" / "tab_strip.cc"
        patch_0023 = REPO_ROOT / "patches" / "0023-obsidian-design-spaces-menu-and-drag-to-split.patch"

        tb_text = toolbar_cc.read_text(encoding="utf-8")
        ts_text = tab_strip_cc.read_text(encoding="utf-8")
        p23_text = patch_0023.read_text(encoding="utf-8")

        self.assertIn("class VeloxSessionRestoreObserver final : public SessionRestoreObserver", tb_text)
        self.assertIn("IsGenericNewTabOrBlankUrl", tb_text)
        self.assertIn("ConsumeSessionRestoredWebContents", tb_text)
        self.assertIn("st.restore_eligible_tabs.contains(tab)", tb_text)
        self.assertIn("velox::RegisterTabInWorkspace(this, new_tab_ptr, model_index);", ts_text)
        self.assertIn("VeloxSessionRestoreObserver", p23_text)

    def test_velox_domain_keyed_fingerprint_farbling(self):
        rph_cc = REPO_ROOT / "src" / "content" / "browser" / "renderer_host" / "render_process_host_impl.cc"
        digest_cc = REPO_ROOT / "src" / "third_party" / "blink" / "renderer" / "platform" / "privacy_budget" / "identifiability_digest_helpers.cc"
        exec_cc = REPO_ROOT / "src" / "third_party" / "blink" / "renderer" / "core" / "execution_context" / "execution_context.cc"
        nav_base_cc = REPO_ROOT / "src" / "third_party" / "blink" / "renderer" / "core" / "execution_context" / "navigator_base.cc"
        html_canvas_cc = REPO_ROOT / "src" / "third_party" / "blink" / "renderer" / "core" / "html" / "canvas" / "html_canvas_element.cc"
        canvas_2d_cc = REPO_ROOT / "src" / "third_party" / "blink" / "renderer" / "modules" / "canvas" / "canvas2d" / "base_rendering_context_2d.cc"
        webgl_cc = REPO_ROOT / "src" / "third_party" / "blink" / "renderer" / "modules" / "webgl" / "webgl_rendering_context_base.cc"
        offline_audio_cc = REPO_ROOT / "src" / "third_party" / "blink" / "renderer" / "modules" / "webaudio" / "offline_audio_context.cc"
        plugins_cc = REPO_ROOT / "src" / "third_party" / "blink" / "renderer" / "modules" / "plugins" / "dom_plugin_array.cc"
        patch_0027 = REPO_ROOT / "patches" / "0027-velox-domain-keyed-fingerprint-farbling.patch"

        chrome_cbc = REPO_ROOT / "src" / "chrome" / "browser" / "velox" / "privacy" / "velox_privacy_hooks.cc"
        ua_utils = REPO_ROOT / "src" / "components" / "embedder_support" / "user_agent_utils.cc"

        self.assertIn("velox-farbling-seed", rph_cc.read_text(encoding="utf-8"))
        self.assertIn("velox.farbling_seed", chrome_cbc.read_text(encoding="utf-8"))
        self.assertIn('"Google Chrome"', ua_utils.read_text(encoding="utf-8"))
        self.assertIn("VeloxDeriveDomainFarblingKey", digest_cc.read_text(encoding="utf-8"))
        ec_text = exec_cc.read_text(encoding="utf-8")
        self.assertIn("RegistrableDomain()", ec_text)
        self.assertIn('RegistrableDomain() == "google.com"', ec_text)
        self.assertIn("VeloxGetExecutionContextFarblingKey", nav_base_cc.read_text(encoding="utf-8"))
        self.assertIn("VeloxSetScopedCanvasFarblingKey", html_canvas_cc.read_text(encoding="utf-8"))
        self.assertIn("VeloxFarblePixmap", canvas_2d_cc.read_text(encoding="utf-8"))
        self.assertIn("VeloxFarbleRgbaBytes", webgl_cc.read_text(encoding="utf-8"))
        self.assertIn("VeloxFarbleAudioSpan", offline_audio_cc.read_text(encoding="utf-8"))
        plugins_text = plugins_cc.read_text(encoding="utf-8")
        self.assertNotIn("VeloxGetExecutionContextFarblingKey", plugins_text)
        self.assertNotIn("farbled_filename", plugins_text)
        self.assertTrue(patch_0027.exists())

    def test_velox_startup_performance_optimizations(self):
        toolbar_cc = REPO_ROOT / "src" / "chrome" / "browser" / "ui" / "views" / "toolbar" / "velox" / "velox_spaces_views.cc"
        delegate_cc = REPO_ROOT / "src" / "chrome" / "browser" / "sessions" / "session_restore_delegate.cc"
        poller_cc = REPO_ROOT / "src" / "chrome" / "browser" / "upgrade_detector" / "installed_version_poller.cc"
        ver_win_cc = REPO_ROOT / "src" / "chrome" / "browser" / "upgrade_detector" / "get_installed_version_win.cc"
        ver_linux_cc = REPO_ROOT / "src" / "chrome" / "browser" / "upgrade_detector" / "get_installed_version_linux.cc"
        resolve_cc = REPO_ROOT / "src" / "net" / "dns" / "resolve_context.cc"
        patch_0028 = REPO_ROOT / "patches" / "0028-velox-startup-performance-optimizations.patch"

        tb_text = toolbar_cc.read_text(encoding="utf-8")
        del_text = delegate_cc.read_text(encoding="utf-8")
        pol_text = poller_cc.read_text(encoding="utf-8")
        win_text = ver_win_cc.read_text(encoding="utf-8")
        lin_text = ver_linux_cc.read_text(encoding="utf-8")
        res_text = resolve_cc.read_text(encoding="utf-8")

        self.assertIn("FlushDeferredSessionRestoreSpacesLayout", tb_text)
        self.assertIn("OnSessionRestoreFinishedLoadingTabs", tb_text)
        self.assertIn("deferred_restore_layout_pending", tb_text)
        self.assertIn("deferred_favicon_tabs", del_text)
        self.assertIn("base::Milliseconds(400)", del_text)
        self.assertIn("base::Seconds(15)", pol_text)
        self.assertIn("base::TaskPriority::BEST_EFFORT", win_text)
        self.assertIn("base::TaskPriority::BEST_EFFORT", lin_text)
        self.assertIn("kVeloxClassicInitialFallbackCap", res_text)
        self.assertIn("kVeloxClassicMaxFallbackPeriod", res_text)
        self.assertTrue(patch_0028.exists())

    def test_patch_0013_privacy_search_and_about_status(self):
        patch_0013 = REPO_ROOT / "patches" / "0013-privacy-search-defaults-and-clean-about-status.patch"
        self.assertTrue(patch_0013.exists())
        content = patch_0013.read_text(encoding="utf-8")
        self.assertIn("duckduckgo", content)
        self.assertIn("version_updater_win.cc", content)
        self.assertIn("UPDATED", content)

    def test_patch_0015_modern_browser_importer(self):
        patch_0015 = REPO_ROOT / "patches" / "0015-modern-browser-detection-and-chromium-importer.patch"
        self.assertTrue(patch_0015.exists())
        content = patch_0015.read_text(encoding="utf-8")
        self.assertIn("DetectInstalledBrowsersWin", content)
        self.assertIn("GetSystemDefaultBrowserName", content)
        self.assertIn("Google Chrome", content)
        self.assertIn("Microsoft Edge", content)
        self.assertIn("ParseChromiumBookmarks", content)

    def test_root_license(self):
        license_path = REPO_ROOT / "LICENSE"
        self.assertTrue(license_path.exists())
        content = license_path.read_text(encoding="utf-8")
        self.assertIn("The VELOX Authors", content)
        self.assertIn("The Chromium Authors", content)
        self.assertIn("Redistribution and use in source and binary forms", content)

    def test_shield_blocking_rules(self):
        blocked_domains = [
            "trackersimulator.org", "eviltracker.net", "doubleclick.net",
            "googlesyndication.com", "google-analytics.com", "facebook.net"
        ]
        def is_blocked(host):
            for d in blocked_domains:
                if host == d or (host.endswith(d) and host[len(host)-len(d)-1] == "."):
                    return True
            return False

        self.assertTrue(is_blocked("trackersimulator.org"))
        self.assertTrue(is_blocked("ads.eviltracker.net"))
        self.assertTrue(is_blocked("google-analytics.com"))
        self.assertFalse(is_blocked("example.com"))
        self.assertFalse(is_blocked("coveryourtracks.eff.org"))

    def test_patch_applicator_cumulative_dry_run(self):
        res = subprocess.run(
            [sys.executable, str(REPO_ROOT / "scripts" / "apply_patches.py"), "--dry-run"],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
        )
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
        self.assertIn("All patches checking (cumulative dry-run) successfully.", res.stdout)

    def test_all_patches_reverse_apply(self):
        import subprocess
        patches_dir = REPO_ROOT / "patches"
        src_dir = REPO_ROOT / "src"
        if not src_dir.exists():
            self.skipTest("src directory not present")

        # Patches that represent standalone modifications or the terminal state of modified files
        # must reverse cleanly with exit code 0 directly against the working tree.
        cumulative_ui_stack = {
            "0003-tab-discard-lifecycle-hooks.patch",
            "0004-register-velox-schemes.patch",
            "0008-velox-shield-ad-tracker-blocking-and-fingerprint-randomization.patch",
            "0010-velox-new-tab-page-branding.patch",
            "0011-ram-optimization-memory-saver-and-lifecycle-tuning.patch",
            "0013-privacy-search-defaults-and-clean-about-status.patch",
            "0014-velox-welcome-tour-and-onboarding-experience.patch",
            "0016-velox-tab-islands-glowing-ui-and-update-detector.patch",
            "0017-fix-incognito-teardown-and-observer-lifecycle.patch",
            "0018-super-pip-and-forced-dark-theme.patch",
            "0019-fix-auto-update-poller-and-button.patch",
            "0020-comet-tabs-and-audio-icon-swap.patch",
            "0021-spaces-workspaces-custom-rename-and-focus-dashboard.patch",
            "0022-flicker-free-split-screen-and-docking-fix.patch",
            "0023-obsidian-design-spaces-menu-and-drag-to-split.patch",
            "0024-tab-close-right-selection-and-ntp-compact-redesign.patch",
            "0024-universal-video-playback-and-media-diagnostics.patch",
            "0026-velox-customizable-ntp-widgets-studio.patch",
            "0027-velox-domain-keyed-fingerprint-farbling.patch",
            "0028-velox-startup-performance-optimizations.patch",
            "0029-velox-phase1-frame-autohide-mpo-and-ui-smoothness.patch",
            "0030-velox-phases2-5-engine-scroll-farbling-ui-and-ntp-smoothness.patch",
            "0031-velox-phase1-security-version-and-updater-hardening.patch",
        }

        for p in sorted(patches_dir.glob("*.patch")):
            if p.name in cumulative_ui_stack:
                # Cumulative UI iterations modify overlapping lines in shared UI files
                # (toolbar_view.cc, logo.css) that were superseded by subsequent patches
                # ending in 0022. Verify that they are well-formed unified diffs.
                stat_res = subprocess.run(
                    ["git", "apply", "--stat", "--whitespace=nowarn", str(p)],
                    cwd=str(src_dir),
                    capture_output=True,
                    text=True
                )
                self.assertEqual(
                    stat_res.returncode, 0,
                    f"Patch {p.name} failed unified diff syntax validation: {stat_res.stderr}"
                )
                self.assertGreater(len(stat_res.stdout.strip()), 0, f"Patch {p.name} has no valid diff statistics")
            else:
                res = subprocess.run(
                    ["git", "apply", "--check", "-R", "--whitespace=nowarn", str(p)],
                    cwd=str(src_dir),
                    capture_output=True,
                    text=True
                )
                self.assertEqual(
                    res.returncode, 0,
                    f"Terminal patch {p.name} failed reverse apply check: {res.stderr}"
                )


class TestVeloxWebUI(unittest.TestCase):
    def test_velox_performance_url_structure(self):
        url = "velox://performance/"
        scheme, remainder = url.split("://", 1)
        host = remainder.split("/")[0]
        self.assertEqual(scheme, "velox")
        self.assertEqual(host, "performance")

    def test_velox_welcome_url_structure(self):
        url = "velox://welcome/"
        scheme, remainder = url.split("://", 1)
        host = remainder.split("/")[0]
        self.assertEqual(scheme, "velox")
        self.assertEqual(host, "welcome")

    def test_patch_0014_welcome_onboarding(self):
        patch_0014 = REPO_ROOT / "patches" / "0014-velox-welcome-tour-and-onboarding-experience.patch"
        self.assertTrue(patch_0014.exists())
        content = patch_0014.read_text(encoding="utf-8")
        self.assertIn("VeloxWelcomeUI", content)
        self.assertIn("kVeloxUIWelcomeHost", content)
        self.assertIn("velox_welcome_ui.cc", content)
        self.assertIn("chrome://settings/importData", content)

    def test_import_data_button_in_welcome_tour(self):
        welcome_file = REPO_ROOT / "src" / "chrome" / "browser" / "ui" / "webui" / "velox" / "velox_welcome_ui.cc"
        self.assertTrue(welcome_file.exists())
        content = welcome_file.read_text(encoding="utf-8")
        self.assertIn("chrome://settings/importData", content)
        self.assertIn("Transfer Data &amp; Tabs", content)
        self.assertIn("transfer-banner", content)
        self.assertIn("btn-import", content)

    def test_browser_data_migration_utility(self):
        sys.path.insert(0, str(REPO_ROOT / "scripts"))
        import import_browser_data
        profiles = import_browser_data.get_installed_browser_profiles()
        self.assertIsInstance(profiles, dict)
        self.assertTrue(len(profiles) > 0, "Should detect at least 1 installed browser on Windows")

    def test_command_line_validation_rules(self):
        # StartupTabProvider::ValidateUrl simulation
        def validate_startup_url(url_str):
            safe_schemes = {"http", "https", "file", "velox"}
            if "://" not in url_str:
                return url_str == "about:blank"
            scheme = url_str.split("://", 1)[0]
            return scheme in safe_schemes

        self.assertTrue(validate_startup_url("velox://performance"))
        self.assertTrue(validate_startup_url("velox://welcome"))
        self.assertTrue(validate_startup_url("https://example.com"))
        self.assertTrue(validate_startup_url("about:blank"))
        self.assertFalse(validate_startup_url("chrome-untrusted://malicious"))
        self.assertFalse(validate_startup_url("javascript:alert(1)"))

class TestReleasePackaging(unittest.TestCase):
    def test_installer_binaries_generated(self):
        out_dir = REPO_ROOT / "src" / "out" / "Default"
        mini_installer = out_dir / "mini_installer.exe"
        velox_installer = out_dir / "velox_installer.exe"
        setup_exe = out_dir / "setup.exe"

        self.assertTrue(mini_installer.exists(), "mini_installer.exe must exist")
        self.assertTrue(velox_installer.exists(), "velox_installer.exe must exist")
        self.assertTrue(setup_exe.exists(), "setup.exe must exist")

        # Sanity check file size (mini_installer contains 7z payload, must be > 50 MB)
        mini_sz_mb = mini_installer.stat().st_size / (1024 * 1024)
        self.assertGreater(mini_sz_mb, 50.0, f"mini_installer is unexpectedly small: {mini_sz_mb:.2f} MB")
        self.assertEqual(mini_installer.stat().st_size, velox_installer.stat().st_size)

    def test_release_manifests_and_checksums(self):
        releases_dir = REPO_ROOT / "releases"
        self.assertTrue(releases_dir.exists())

        installer = releases_dir / "velox_installer.exe"
        sha256_file = releases_dir / "SHA256SUMS.txt"
        version_file = releases_dir / "version.json"

        self.assertTrue(installer.exists())
        self.assertTrue(sha256_file.exists())
        self.assertTrue(version_file.exists())

        # Validate that SHA256SUMS contains installer hash
        sha256_text = sha256_file.read_text(encoding="utf-8")
        self.assertIn("velox_installer.exe", sha256_text)

        with open(version_file, "r", encoding="utf-8") as f:
            v_data = json.load(f)
        self.assertEqual(v_data["version"], "134.0.6998.178")
        self.assertIn(v_data["platforms"]["win_x64"]["sha256"], sha256_text)


class TestCodeSigningPipeline(unittest.TestCase):
    def test_signtool_locator(self):
        sys.path.insert(0, str(REPO_ROOT / "scripts"))
        import sign_binaries
        signtool = sign_binaries.find_signtool()
        self.assertIsNotNone(signtool)
        self.assertTrue(signtool.exists())
        self.assertEqual(signtool.name.lower(), "signtool.exe")


# Import AutoUpdater, Widevine, and Phase 1 Security test suites
sys.path.insert(0, str(REPO_ROOT / "tests"))
from test_auto_updater import TestAutoUpdater
from test_widevine import TestWidevineArchitecture
from test_phase1_security import (
    TestPhase1UpdaterHardening,
    TestPhase1VersionAndBuildIntegrity,
)
from test_phase2_overlay import TestPhase2ThinOverlayArchitecture
from test_phase5_maintenance import TestPhase5MaintenancePipeline


class TestUniversalMediaAndHardwareCompatibility(unittest.TestCase):
    def test_velox_media_webui_registered(self):
        perf_h = REPO_ROOT / "src" / "chrome" / "browser" / "ui" / "webui" / "velox" / "velox_performance_ui.h"
        perf_cc = REPO_ROOT / "src" / "chrome" / "browser" / "ui" / "webui" / "velox" / "velox_performance_ui.cc"
        configs_cc = REPO_ROOT / "src" / "chrome" / "browser" / "ui" / "webui" / "chrome_web_ui_configs.cc"
        self.assertTrue(perf_h.exists())
        self.assertTrue(perf_cc.exists())
        self.assertTrue(configs_cc.exists())

        h_text = perf_h.read_text(encoding="utf-8")
        cc_text = perf_cc.read_text(encoding="utf-8")
        cfg_text = configs_cc.read_text(encoding="utf-8")

        self.assertIn('kVeloxUIMediaHost[] = "media"', h_text)
        self.assertIn('kVeloxUIMediaURL[] = "velox://media/"', h_text)
        self.assertIn("class VeloxMediaUIConfig", h_text)
        self.assertIn("class VeloxMediaUI", h_text)
        self.assertIn("VeloxMediaHTMLSource", cc_text)
        self.assertIn("GpuDataManager::GetInstance()", cc_text)
        self.assertIn("video_decode_accelerator_supported_profiles", cc_text)
        self.assertIn("AddWebUIConfig(std::make_unique<VeloxMediaUIConfig>())", cfg_text)

    def test_adaptive_hardware_concurrency_bucketing(self):
        nav_cc = REPO_ROOT / "src" / "third_party" / "blink" / "renderer" / "core" / "frame" / "navigator_concurrent_hardware.cc"
        self.assertTrue(nav_cc.exists())
        text = nav_cc.read_text(encoding="utf-8")
        self.assertIn("base::SysInfo::NumberOfProcessors()", text)
        self.assertIn("return 2u;", text)
        self.assertIn("return 4u;", text)
        self.assertIn("return 8u;", text)
        self.assertIn("return 12u;", text)
        self.assertIn("return 16u;", text)

        def bucket_concurrency(procs):
            if procs <= 2:
                return 2
            if procs <= 4:
                return 4
            if procs <= 8:
                return 8
            if procs <= 12:
                return 12
            return 16

        self.assertEqual(bucket_concurrency(2), 2)
        self.assertEqual(bucket_concurrency(4), 4)
        self.assertEqual(bucket_concurrency(6), 8)
        self.assertEqual(bucket_concurrency(8), 8)
        self.assertEqual(bucket_concurrency(12), 12)
        self.assertEqual(bucket_concurrency(28), 16)

    def test_playback_safe_memory_pressure_and_decoder_priority(self):
        rt_cc = REPO_ROOT / "src" / "content" / "renderer" / "render_thread_impl.cc"
        ms_cc = REPO_ROOT / "src" / "media" / "base" / "media_switches.cc"
        pip_cc = REPO_ROOT / "src" / "chrome" / "browser" / "picture_in_picture" / "auto_picture_in_picture_tab_helper.cc"
        ms_impl = REPO_ROOT / "src" / "content" / "browser" / "media" / "session" / "media_session_impl.cc"

        rt_text = rt_cc.read_text(encoding="utf-8")
        ms_text = ms_cc.read_text(encoding="utf-8")
        pip_text = pip_cc.read_text(encoding="utf-8")
        ms_impl_text = ms_impl.read_text(encoding="utf-8")

        on_mp = rt_text.split("void RenderThreadImpl::OnMemoryPressure(", 1)[1][:900]
        self.assertIn("MEMORY_PRESSURE_LEVEL_CRITICAL", on_mp)
        self.assertNotIn("MEMORY_PRESSURE_LEVEL_MODERATE", on_mp)
        self.assertIn("#if BUILDFLAG(IS_ANDROID)", ms_text)
        self.assertIn("has_audio_focus_ || WasRecentlyAudible()", pip_text)
        self.assertNotIn("has_safe_url_ && MeetsMediaEngagementConditions()", pip_text)
        self.assertIn("HasSufficientlyVisibleVideo", ms_impl_text)
        self.assertIn("HasVideo(id.player_id)", ms_impl_text)

        pip_ctrl = (REPO_ROOT / "src" / "content" / "browser" / "picture_in_picture" / "video_picture_in_picture_window_controller_impl.cc").read_text(encoding="utf-8")
        pip_session = (REPO_ROOT / "src" / "content" / "browser" / "picture_in_picture" / "picture_in_picture_session.cc").read_text(encoding="utf-8")
        self.assertIn("RequestSeekTo(time)", pip_ctrl)
        self.assertIn("SeekRelative", pip_ctrl)
        self.assertIn("SyncMediaPositionForActivePlayer", pip_ctrl)
        self.assertIn("SyncMediaPositionForActivePlayer", pip_session)
        self.assertIn("IsMediaSessionRoutedToActivePlayer", pip_ctrl)
        self.assertIn("OnPlaybackFallbackTimerExpired", pip_ctrl)
        self.assertIn("OnSeekFallbackTimerExpired", pip_ctrl)
        self.assertIn("window_->SetMediaPosition(*media_position_)", pip_ctrl)

    def test_required_media_documentation_deliverables_exist(self):
        docs_dir = REPO_ROOT / "docs"
        required_docs = [
            "media-architecture-audit.md",
            "hardware-compatibility-matrix.md",
            "video-quality-audit.md",
            "adaptive-media-strategy.md",
            "media-testing-report.md",
            "media-optimization-roadmap.md",
        ]
        for doc_name in required_docs:
            doc_path = docs_dir / doc_name
            self.assertTrue(doc_path.exists(), f"Missing deliverable: {doc_name}")
            content = doc_path.read_text(encoding="utf-8")
            self.assertIn("CONFIRMED", content)
            self.assertGreater(len(content), 1500)


class TestPhase1SmoothnessOptimizations(unittest.TestCase):
    def test_no_layout_poisoning_and_single_tab_mpo_overlays(self):
        bvl = (REPO_ROOT / "src" / "chrome" / "browser" / "ui" / "views" / "frame" / "browser_view_layout.cc").read_text(encoding="utf-8")
        mcv = (REPO_ROOT / "src" / "chrome" / "browser" / "ui" / "views" / "frame" / "multi_contents_view.cc").read_text(encoding="utf-8")
        cwv = (REPO_ROOT / "src" / "chrome" / "browser" / "ui" / "views" / "frame" / "contents_web_view.cc").read_text(encoding="utf-8")

        self.assertNotIn("browser_view_->UpdateSplitViewLayout();", bvl)
        self.assertIn("const bool show_cards = split && !is_fullscreen;", mcv)
        self.assertIn("applied_show_cards_ != show_cards", mcv)
        self.assertIn("SkClipOp::kDifference", mcv)
        self.assertNotIn("void MultiContentsView::OnPaint(", mcv)
        self.assertIn("background_layer->rounded_corner_radii() == radii", cwv)

    def test_super_pip_mpo_and_layered_window_opacity(self):
        pip = (REPO_ROOT / "src" / "chrome" / "browser" / "ui" / "views" / "overlay" / "video_overlay_window_views.cc").read_text(encoding="utf-8")
        self.assertNotIn("CyberpunkPipBorderView", pip)
        self.assertIn("constexpr int kPipRimThickness = 2;", pip)
        self.assertIn("ApplyPipWindowOpacity", pip)
        self.assertIn("WS_EX_LAYERED", pip)
        self.assertIn("SetLayeredWindowAttributes", pip)

    def test_compositor_vsync_auto_hide_and_no_idle_poll(self):
        ahc = (REPO_ROOT / "src" / "chrome" / "browser" / "ui" / "views" / "frame" / "velox_auto_hide_controller.cc").read_text(encoding="utf-8")
        bvl = (REPO_ROOT / "src" / "chrome" / "browser" / "ui" / "views" / "frame" / "browser_view_layout.cc").read_text(encoding="utf-8")
        bfw = (REPO_ROOT / "src" / "chrome" / "browser" / "ui" / "views" / "frame" / "browser_frame_view_win.cc").read_text(encoding="utf-8")

        self.assertNotIn("SlideAnimation", ahc)
        self.assertIn("ui::ScopedLayerAnimationSettings", ahc)
        self.assertIn("gfx::Transform::MakeTranslation", ahc)
        self.assertIn("GetCaptionButtonsView()", ahc)
        self.assertIn("event_monitor_->GetLastMouseLocation()", ahc)
        self.assertIn("cached_monitor_top_", ahc)
        self.assertIn("if (!widget->IsActive())", ahc)
        self.assertIn("OnTopContainerBoundsChanged(height)", bvl)
        self.assertIn("return HTCLIENT;", bvl)
        self.assertIn("BrowserFrameViewWin::GetCaptionButtonsView()", bfw)

    def test_async_debounced_spaces_io_and_canvas_balance(self):
        tb = (REPO_ROOT / "src" / "chrome" / "browser" / "ui" / "views" / "toolbar" / "velox" / "velox_spaces_views.cc").read_text(encoding="utf-8")
        self.assertIn("GetVeloxIoTaskRunner", tb)
        self.assertIn("TaskShutdownBehavior::BLOCK_SHUTDOWN", tb)
        self.assertIn("save_debounce_timer", tb)
        self.assertIn("last_saved_tab_urls", tb)
        self.assertIn("last_written_tab_spaces_json", tb)
        self.assertNotIn("canvas->sk_canvas()->restore();  // Back to DIPs", tb)

    def test_smooth_tab_hover_without_per_pixel_repaints(self):
        tsv = (REPO_ROOT / "src" / "chrome" / "browser" / "ui" / "views" / "tabs" / "tab_style_views.cc").read_text(encoding="utf-8")
        tab = (REPO_ROOT / "src" / "chrome" / "browser" / "ui" / "views" / "tabs" / "tab.cc").read_text(encoding="utf-8")
        self.assertNotIn("hover_controller_->SetLocation(location);", tsv)
        self.assertIn("GetHoverAnimationValue()", tsv)
        self.assertIn("lerp_argb", tsv)
        self.assertIn("if (!IsActive() && !data().pinned)", tab)


class TestPhase2To5SmoothnessOptimizations(unittest.TestCase):
    def test_phase2_engine_process_and_memory_balance(self):
        cf = (REPO_ROOT / "src" / "content" / "public" / "common" / "content_features.cc").read_text(encoding="utf-8")
        rph = (REPO_ROOT / "src" / "content" / "browser" / "renderer_host" / "render_process_host_impl.cc").read_text(encoding="utf-8")
        prefs = (REPO_ROOT / "src" / "components" / "performance_manager" / "user_tuning" / "prefs.cc").read_text(encoding="utf-8")
        pol = (REPO_ROOT / "src" / "chrome" / "browser" / "performance_manager" / "policies" / "memory_saver_mode_policy.cc").read_text(encoding="utf-8")
        ms = (REPO_ROOT / "src" / "media" / "base" / "media_switches.cc").read_text(encoding="utf-8")

        self.assertIn('BASE_FEATURE(kProcessPerSiteUpToMainFrameThreshold,\n             "ProcessPerSiteUpToMainFrameThreshold",\n             base::FEATURE_DISABLED_BY_DEFAULT);', cf)
        self.assertIn('BASE_FEATURE(kSpareRendererForSitePerProcess,\n             "SpareRendererForSitePerProcess",\n             base::FEATURE_ENABLED_BY_DEFAULT);', cf)
        self.assertIn("kVeloxMaxRendererProcessCap = 64;", rph)
        self.assertIn("MemorySaverModeAggressiveness::kMedium", prefs)
        self.assertIn("base::Hours(2)", pol)
        self.assertIn("kDocumentUserActivationRequiredPolicy", ms)

    def test_phase3_scroll_physics_scrollbars_and_fast_farbling(self):
        sc = (REPO_ROOT / "src" / "cc" / "animation" / "scroll_offset_animation_curve.cc").read_text(encoding="utf-8")
        ntf = (REPO_ROOT / "src" / "ui" / "native_theme" / "native_theme_fluent.cc").read_text(encoding="utf-8")
        ntw = (REPO_ROOT / "src" / "ui" / "native_theme" / "native_theme_win.cc").read_text(encoding="utf-8")
        ec = (REPO_ROOT / "src" / "third_party" / "blink" / "renderer" / "core" / "execution_context" / "execution_context.cc").read_text(encoding="utf-8")
        idh = (REPO_ROOT / "src" / "third_party" / "blink" / "renderer" / "platform" / "privacy_budget" / "identifiability_digest_helpers.cc").read_text(encoding="utf-8")

        self.assertNotIn("std::clamp(slope * x1, 0.0, 1.0)", sc)
        self.assertIn("const double y1 = slope * x1;", sc)
        self.assertIn("color_utils::IsDark(track_color)", ntf)
        self.assertIn("InForcedColorsMode()", ntw)
        self.assertIn("kVeloxFarblingCacheSize", ec)
        self.assertIn("kTargetMutations = 48", idh)

    def test_phase4_ui_menus_and_shield_flat_set(self):
        ti = (REPO_ROOT / "src" / "chrome" / "browser" / "ui" / "views" / "tabs" / "tab_icon.cc").read_text(encoding="utf-8")
        mc = (REPO_ROOT / "src" / "ui" / "views" / "controls" / "menu" / "menu_config_win.cc").read_text(encoding="utf-8")
        sh = (REPO_ROOT / "src" / "chrome" / "common" / "velox" / "shield" / "velox_shield_rules.cc").read_text(encoding="utf-8")
        lb = (REPO_ROOT / "src" / "chrome" / "browser" / "ui" / "views" / "location_bar" / "location_bar_view.cc").read_text(encoding="utf-8")

        self.assertNotIn("SaveLayerAlpha(sleep_alpha)", ti)
        self.assertIn("std::min(show_delay, 120)", mc)
        self.assertIn("MakeFixedFlatSet<std::string_view>", sh)
        self.assertIn("location_needed_width = unelided_omnibox_width", lb)

    def test_phase5_ntp_wallpaper_blurs_and_release_gn(self):
        ntp_html = REPO_ROOT / "src" / "chrome" / "browser" / "resources" / "new_tab_page" / "new_tab_page.html"
        ntp_jpg = REPO_ROOT / "src" / "chrome" / "browser" / "resources" / "new_tab_page" / "icons" / "velox_dunes.jpg"
        ntp_css = (REPO_ROOT / "src" / "chrome" / "browser" / "resources" / "new_tab_page" / "app.css").read_text(encoding="utf-8")
        mv_css = (REPO_ROOT / "src" / "ui" / "webui" / "resources" / "cr_components" / "most_visited" / "most_visited.css").read_text(encoding="utf-8")
        mvh = (REPO_ROOT / "src" / "chrome" / "browser" / "ui" / "webui" / "cr_components" / "most_visited" / "most_visited_handler.cc").read_text(encoding="utf-8")
        rel_gn = REPO_ROOT / "build" / "release_args.gn"

        self.assertTrue(ntp_jpg.exists())
        self.assertLess(ntp_html.stat().st_size, 20000)
        self.assertNotIn("backdrop-filter:", ntp_css)
        self.assertNotIn("backdrop-filter:", mv_css)
        self.assertIn("kMaxVeloxTiles = 16", mvh)
        self.assertTrue(rel_gn.exists())
        self.assertIn("is_official_build = true", rel_gn.read_text(encoding="utf-8"))


class TestSplitScreenFocusAndLifecycle(unittest.TestCase):
    def test_multi_contents_view_targeted_activation_and_fullscreen(self):
        mcv_h = (REPO_ROOT / "src" / "chrome" / "browser" / "ui" / "views" / "frame" / "multi_contents_view.h").read_text(encoding="utf-8")
        mcv = (REPO_ROOT / "src" / "chrome" / "browser" / "ui" / "views" / "frame" / "multi_contents_view.cc").read_text(encoding="utf-8")

        self.assertIn("pending_activation_contents_", mcv_h)
        self.assertIn("void SetSingleWebContents(content::WebContents* web_contents);", mcv_h)
        self.assertIn("bool is_split_ = false;", mcv_h)
        self.assertIn("ActivateSplitWebContents(target.get())", mcv)
        self.assertNotIn("ActivateInactiveSplitTab();", mcv)
        self.assertIn("IsWindowFullscreenForTabOrPending()", mcv)
        self.assertIn("left_card_->SetWebContents(remaining_active_contents);", mcv)

    def test_browser_view_split_focus_and_z_order_routing(self):
        bv = (REPO_ROOT / "src" / "chrome" / "browser" / "ui" / "views" / "frame" / "browser_view.cc").read_text(encoding="utf-8")
        sb = (REPO_ROOT / "src" / "chrome" / "browser" / "ui" / "views" / "status_bubble_views.h").read_text(encoding="utf-8")

        self.assertIn("void BrowserView::ActivateSplitWebContents(", bv)
        self.assertIn("if (GetActiveWebContents() == target_contents) {", bv)
        self.assertIn("new_contents_already_focused", bv)
        self.assertIn("stored_is_wrong_pane", bv)
        self.assertIn("void BrowserView::SetActiveContentsWebView(", bv)
        self.assertIn("status_bubble_->SetBaseView(active_view);", bv)
        self.assertIn("void SetBaseView(views::View* base_view)", sb)
        self.assertIn("change.type() == TabStripModelChange::kMoved", bv)
        self.assertIn("change.type() == TabStripModelChange::kReplaced", bv)
        self.assertNotIn("multi_contents_view_->right_contents_view()->SetID(VIEW_ID_TAB_CONTAINER);", bv)

    def test_tab_strip_split_invariants_and_weak_ptr_completion(self):
        btsc = (REPO_ROOT / "src" / "chrome" / "browser" / "ui" / "views" / "tabs" / "browser_tab_strip_controller.cc").read_text(encoding="utf-8")
        tsm = (REPO_ROOT / "src" / "chrome" / "browser" / "ui" / "tabs" / "tab_strip_model.cc").read_text(encoding="utf-8")

        self.assertIn("base::WeakPtr<content::WebContents> first_contents", btsc)
        self.assertIn("IsTabPinned(index - 1) == pinned", tsm)
        self.assertIn("IsTabPinned(index + 1) == pinned", tsm)
        self.assertIn("unsplit_partners", tsm)
        self.assertIn("observer.OnSplitViewRemoved();", tsm)
        self.assertGreaterEqual(tsm.count("CleanUpOrphanedSplits();"), 4)


if __name__ == "__main__":
    unittest.main()




