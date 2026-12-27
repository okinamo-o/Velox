#!/usr/bin/env python3
"""
Velox Chromium 159 Migration (Checkpoint 2) Source Integrity Verification Suite.

Checks source-level invariants across all added thin-overlay files and
modified Chromium 159 files in D:\\Velox\\chromium-159\\src without requiring
Windows SDK 10.0.28000 installation or running gn/ninja.
"""

from pathlib import Path
import re
import subprocess
import unittest
import xml.etree.ElementTree as ET


REPO_ROOT = Path(__file__).resolve().parent.parent
M159_SRC = REPO_ROOT / "chromium-159" / "src"
M134_SRC = REPO_ROOT / "src"
EXPECTED_OUTER_MAIN_ANCESTOR = "a73f2e5ec2b41200f149c14245517d8a76fa41fb"

ADDED_FILES = [
    "chrome/browser/resources/new_tab_page/icons/velox_dunes.jpg",
    "chrome/browser/ui/color/velox_color_mixer.cc",
    "chrome/browser/ui/color/velox_color_mixer.h",
    "chrome/browser/ui/views/frame/velox/BUILD.gn",
    "chrome/browser/ui/views/frame/velox/velox_auto_hide_controller.cc",
    "chrome/browser/ui/views/frame/velox/velox_auto_hide_controller.h",
    "chrome/browser/ui/views/frame/velox/velox_split_view_adapter.cc",
    "chrome/browser/ui/views/frame/velox/velox_split_view_adapter.h",
    "chrome/browser/ui/views/frame/velox/velox_split_view_outline_painter.cc",
    "chrome/browser/ui/views/frame/velox/velox_split_view_outline_painter.h",
    "chrome/browser/ui/views/toolbar/velox/BUILD.gn",
    "chrome/browser/ui/views/toolbar/velox/velox_spaces_views.cc",
    "chrome/browser/ui/views/toolbar/velox/velox_spaces_views.h",
    "chrome/browser/ui/views/toolbar/velox/velox_update_views.cc",
    "chrome/browser/ui/views/toolbar/velox/velox_update_views.h",
    "chrome/browser/ui/webui/velox/BUILD.gn",
    "chrome/browser/ui/webui/velox/velox_performance_ui.cc",
    "chrome/browser/ui/webui/velox/velox_performance_ui.h",
    "chrome/browser/ui/webui/velox/velox_welcome_ui.cc",
    "chrome/browser/ui/webui/velox/velox_welcome_ui.h",
    "chrome/browser/velox/memory/BUILD.gn",
    "chrome/browser/velox/memory/velox_memory_policy.cc",
    "chrome/browser/velox/memory/velox_memory_policy.h",
    "chrome/browser/velox/privacy/velox_privacy_hooks.cc",
    "chrome/browser/velox/privacy/velox_privacy_hooks.h",
    "chrome/browser/velox/shield/velox_shield_navigation_throttle.cc",
    "chrome/browser/velox/shield/velox_shield_navigation_throttle.h",
    "chrome/browser/velox/updates/BUILD.gn",
    "chrome/browser/velox/updates/velox_update_policy.cc",
    "chrome/browser/velox/updates/velox_update_policy.h",
    "chrome/common/velox/shield/velox_shield_rules.cc",
    "chrome/common/velox/shield/velox_shield_rules.h",
    "chrome/common/velox/shield/velox_shield_throttle.cc",
    "chrome/common/velox/shield/velox_shield_throttle.h",
    "chrome/common/velox/velox_build_metadata.h",
    "chrome/common/velox/velox_version_info.cc",
    "chrome/common/velox/velox_version_info.h",
    "third_party/blink/renderer/platform/velox/velox_farbling_helpers.cc",
    "third_party/blink/renderer/platform/velox/velox_farbling_helpers.h",
]

MODIFIED_FILES = [
    "cc/animation/scroll_offset_animation_curve.cc",
    "chrome/app/chrome_command_ids.h",
    "chrome/app/chromium_strings.grd",
    "chrome/app/generated_resources.grd",
    "chrome/app/settings_chromium_strings.grdp",
    "chrome/app/theme/chromium/BRANDING",
    "chrome/browser/BUILD.gn",
    "chrome/browser/background/extensions/background_mode_manager.cc",
    "chrome/browser/browser_process_impl.cc",
    "chrome/browser/chrome_content_browser_client.cc",
    "chrome/browser/chrome_content_browser_client_navigation_throttles.cc",
    "chrome/browser/first_run/upgrade_util_win.cc",
    "chrome/browser/importer/importer_list.cc",
    "chrome/browser/importer/profile_writer.cc",
    "chrome/browser/lifetime/application_lifetime_desktop.cc",
    "chrome/browser/lifetime/browser_close_manager.cc",
    "chrome/browser/performance_manager/BUILD.gn",
    "chrome/browser/performance_manager/policies/discard_eligibility_policy.cc",
    "chrome/browser/performance_manager/policies/discard_eligibility_policy.h",
    "chrome/browser/performance_manager/policies/memory_saver_mode_policy.cc",
    "chrome/browser/picture_in_picture/auto_picture_in_picture_tab_helper.cc",
    "chrome/browser/prefs/session_startup_pref.cc",
    "chrome/browser/profiles/profile_attributes_entry.cc",
    "chrome/browser/resources/new_tab_page/app.css",
    "chrome/browser/resources/new_tab_page/app.html",
    "chrome/browser/resources/new_tab_page/app.ts",
    "chrome/browser/resources/new_tab_page/icons/google_logo.svg",
    "chrome/browser/resources/new_tab_page/icons/icons.gni",
    "chrome/browser/resources/new_tab_page/new_tab_page.html",
    "chrome/browser/resources/new_tab_page/ntp_searchbox.css",
    "chrome/browser/resources/new_tab_page/ntp_searchbox.ts",
    "chrome/browser/search/search.cc",
    "chrome/browser/sessions/BUILD.gn",
    "chrome/browser/sessions/exit_type_service.cc",
    "chrome/browser/sessions/session_restore.cc",
    "chrome/browser/sessions/session_restore_delegate.cc",
    "chrome/browser/ui/BUILD.gn",
    "chrome/browser/ui/accelerator_table.cc",
    "chrome/browser/ui/browser_command_controller.cc",
    "chrome/browser/ui/browser_commands.cc",
    "chrome/browser/ui/browser_commands.h",
    "chrome/browser/ui/color/BUILD.gn",
    "chrome/browser/ui/color/chrome_color_mixers.cc",
    "chrome/browser/ui/layout_constants.cc",
    "chrome/browser/ui/startup/infobar_utils.cc",
    "chrome/browser/ui/startup/startup_tab_provider.cc",
    "chrome/browser/ui/startup/url_util.cc",
    "chrome/browser/ui/tabs/BUILD.gn",
    "chrome/browser/ui/tabs/tab_menu_model.cc",
    "chrome/browser/ui/tabs/tab_menu_model.h",
    "chrome/browser/ui/tabs/tab_style.cc",
    "chrome/browser/ui/thumbnails/thumbnail_tab_helper.cc",
    "chrome/browser/ui/toolbar/chrome_labs/chrome_labs_utils.cc",
    "chrome/browser/ui/views/frame/BUILD.gn",
    "chrome/browser/ui/views/frame/browser_caption_button_container_win.cc",
    "chrome/browser/ui/views/frame/browser_frame_view.h",
    "chrome/browser/ui/views/frame/browser_frame_view_win.cc",
    "chrome/browser/ui/views/frame/browser_frame_view_win.h",
    "chrome/browser/ui/views/frame/browser_view.cc",
    "chrome/browser/ui/views/frame/browser_view.h",
    "chrome/browser/ui/views/frame/contents_container_outline.cc",
    "chrome/browser/ui/views/frame/contents_container_outline.h",
    "chrome/browser/ui/views/frame/contents_container_view.cc",
    "chrome/browser/ui/views/frame/contents_container_view.h",
    "chrome/browser/ui/views/frame/contents_web_view.cc",
    "chrome/browser/ui/views/frame/horizontal_tab_strip_region_view.cc",
    "chrome/browser/ui/views/frame/layout/browser_view_layout_delegate.h",
    "chrome/browser/ui/views/frame/layout/browser_view_layout_delegate_impl.cc",
    "chrome/browser/ui/views/frame/layout/browser_view_layout_delegate_impl.h",
    "chrome/browser/ui/views/frame/layout/browser_view_tabbed_layout_impl.cc",
    "chrome/browser/ui/views/frame/multi_contents_view.cc",
    "chrome/browser/ui/views/frame/multi_contents_view.h",
    "chrome/browser/ui/views/frame/top_container_view.cc",
    "chrome/browser/ui/views/frame/top_container_view.h",
    "chrome/browser/ui/views/frame/windows_caption_button.cc",
    "chrome/browser/ui/views/frame/windows_icon_painter.cc",
    "chrome/browser/ui/views/location_bar/location_bar_view.cc",
    "chrome/browser/ui/views/omnibox/omnibox_view_views.cc",
    "chrome/browser/ui/views/overlay/video_overlay_window_views.cc",
    "chrome/browser/ui/views/overlay/video_overlay_window_views.h",
    "chrome/browser/ui/views/profiles/profile_menu_view.cc",
    "chrome/browser/ui/views/profiles/profile_menu_view_base.cc",
    "chrome/browser/ui/views/status_icons/status_tray_win.cc",
    "chrome/browser/ui/views/tabs/BUILD.gn",
    "chrome/browser/ui/views/tabs/common/horizontal_tab_style_views.cc",
    "chrome/browser/ui/views/tabs/common/tab_group_style.cc",
    "chrome/browser/ui/views/tabs/hovercard/tab_hover_card_bubble_view.cc",
    "chrome/browser/ui/views/tabs/hovercard/tab_hover_card_controller.cc",
    "chrome/browser/ui/views/tabs/tab.cc",
    "chrome/browser/ui/views/tabs/tab/BUILD.gn",
    "chrome/browser/ui/views/tabs/tab/tab_icon.cc",
    "chrome/browser/ui/views/tabs/tab_container.cc",
    "chrome/browser/ui/views/tabs/tab_group_header.cc",
    "chrome/browser/ui/views/tabs/tab_group_style_views.cc",
    "chrome/browser/ui/views/tabs/tab_group_underline.cc",
    "chrome/browser/ui/views/tabs/tab_slot_controller.h",
    "chrome/browser/ui/views/tabs/tab_strip.cc",
    "chrome/browser/ui/views/tabs/tab_strip.h",
    "chrome/browser/ui/views/tabs/tab_strip_layout_helper.cc",
    "chrome/browser/ui/views/tabs/tab_style_views.h",
    "chrome/browser/ui/views/tabs/z_orderable_tab_container_element.cc",
    "chrome/browser/ui/views/toolbar/BUILD.gn",
    "chrome/browser/ui/views/toolbar/browser_app_menu_button.cc",
    "chrome/browser/ui/views/toolbar/toolbar_view.cc",
    "chrome/browser/ui/views/toolbar/toolbar_view.h",
    "chrome/browser/ui/webui/BUILD.gn",
    "chrome/browser/ui/webui/chrome_web_ui_configs.cc",
    "chrome/browser/ui/webui/cr_components/most_visited/BUILD.gn",
    "chrome/browser/ui/webui/cr_components/most_visited/most_visited_handler.cc",
    "chrome/browser/ui/webui/help/BUILD.gn",
    "chrome/browser/ui/webui/help/version_updater_basic.cc",
    "chrome/browser/ui/webui/help/version_updater_win.cc",
    "chrome/browser/ui/webui/new_tab_page/BUILD.gn",
    "chrome/browser/ui/webui/new_tab_page/new_tab_page_ui.cc",
    "chrome/browser/ui/webui/settings/import_data_handler.cc",
    "chrome/browser/ui/webui/settings/import_data_handler.h",
    "chrome/browser/ui/webui/version/version_ui.cc",
    "chrome/browser/upgrade_detector/BUILD.gn",
    "chrome/browser/upgrade_detector/get_installed_version.h",
    "chrome/browser/upgrade_detector/get_installed_version_linux.cc",
    "chrome/browser/upgrade_detector/get_installed_version_win.cc",
    "chrome/browser/upgrade_detector/installed_version_poller.cc",
    "chrome/browser/upgrade_detector/upgrade_detector_impl.cc",
    "chrome/common/BUILD.gn",
    "chrome/common/webui_url_constants.h",
    "chrome/install_static/chromium_install_modes.h",
    "chrome/renderer/url_loader_throttle_provider_impl.cc",
    "chrome/utility/BUILD.gn",
    "chrome/utility/importer/edge_importer_win.cc",
    "chrome/utility/importer/edge_importer_win.h",
    "components/components_chromium_strings.grd",
    "components/embedder_support/user_agent_utils.cc",
    "components/performance_manager/user_tuning/prefs.cc",
    "components/regional_capabilities/regional_capabilities_utils.cc",
    "components/regional_capabilities/regional_capabilities_utils.h",
    "components/regional_capabilities/regional_capabilities_utils_unittest.cc",
    "components/search_engines/template_url_prepopulate_data.cc",
    "components/tabs/public/tab_context_menu_command.h",
    "content/browser/picture_in_picture/video_picture_in_picture_window_controller_impl.cc",
    "content/browser/picture_in_picture/video_picture_in_picture_window_controller_impl.h",
    "content/browser/renderer_host/render_process_host_impl.cc",
    "content/browser/webui/web_ui_impl.cc",
    "content/common/url_schemes.cc",
    "content/public/browser/url_data_source.cc",
    "content/public/browser/video_picture_in_picture_window_controller.h",
    "content/public/browser/webui_config_map.cc",
    "content/public/common/content_features.cc",
    "content/public/common/url_constants.h",
    "media/base/media_switches.cc",
    "net/dns/resolve_context.cc",
    "third_party/blink/renderer/core/execution_context/execution_context.cc",
    "third_party/blink/renderer/core/execution_context/execution_context.h",
    "third_party/blink/renderer/core/execution_context/navigator_base.cc",
    "third_party/blink/renderer/core/frame/navigator_concurrent_hardware.cc",
    "third_party/blink/renderer/core/html/canvas/canvas_async_blob_creator.cc",
    "third_party/blink/renderer/core/html/canvas/html_canvas_element.cc",
    "third_party/blink/renderer/modules/canvas/canvas2d/base_rendering_context_2d.cc",
    "third_party/blink/renderer/modules/webaudio/analyser_node.cc",
    "third_party/blink/renderer/modules/webaudio/offline_audio_context.cc",
    "third_party/blink/renderer/modules/webgl/webgl_rendering_context_base.cc",
    "third_party/blink/renderer/platform/BUILD.gn",
    "third_party/blink/renderer/platform/graphics/image_data_buffer.cc",
    "ui/native_theme/native_theme.cc",
    "ui/native_theme/native_theme_fluent.cc",
    "ui/native_theme/native_theme_fluent.h",
    "ui/views/controls/menu/menu_config.cc",
    "ui/views/controls/menu/menu_config_win.cc",
    "ui/views/controls/menu/menu_item_view.cc",
    "ui/views/controls/menu/menu_scroll_view_container.cc",
    "ui/views/controls/menu/menu_separator.cc",
    "ui/webui/resources/cr_components/most_visited/most_visited.css",
    "ui/webui/resources/cr_components/most_visited/most_visited.ts",
    "ui/webui/resources/cr_components/searchbox/searchbox_dropdown.css",
    "ui/webui/resources/cr_components/searchbox/searchbox_input.css",
    "ui/webui/resources/cr_components/searchbox/searchbox_match.css",
]

CPP_EXTS = {".cc", ".h"}

GENERATED_HEADER_PATTERNS = (
    re.compile(r"(?:^|/)[^/]*buildflags\.h$"),
    re.compile(r"^chrome/app/chrome_dll_resource\.h$"),
    re.compile(r"^chrome/version\.h$"),
    re.compile(r"^components/version_info/version_info_values\.h$"),
    re.compile(r"^build/.*_buildflags\.h$"),
    re.compile(r"(?:^|/)grit/"),
    re.compile(r"\.mojom[^/]*\.h$"),
    re.compile(r"\.pb\.h$"),
    re.compile(r"^ui/webui/resources/"),
    re.compile(r"^chrome/browser/ui/webui/.*_ui\.mojom.*\.h$"),
    re.compile(r"(?:^|/)vector_icons\.h$"),
    re.compile(r"^chrome/common/chrome_version\.h$"),
    re.compile(r"^build/util/LASTCHANGE_commit_position\.h$"),
    re.compile(r"^chrome/updater/app/server/win/updater_legacy_idl\.h$"),
    re.compile(r"^third_party/search_engines_data/resources/definitions/prepopulated_engines\.h$"),
    re.compile(r"^third_party/search_engines_data/resources/definitions/regional_settings\.h$"),
    re.compile(r"\.pbzero\.h$"),
    re.compile(r"^third_party/blink/renderer/bindings/(?:core|modules)/v8/v8_[^/]+\.h$"),
    re.compile(r"^third_party/blink/renderer/platform/runtime_enabled_features\.h$"),
    re.compile(r"^third_party/blink/renderer/platform/runtime_feature_state/runtime_feature_state_override_context\.h$"),
    re.compile(r"^third_party/blink/renderer/core/(?:event_type_names|html_names|input_type_names|keywords)\.h$"),
    re.compile(r"^sandbox/policy/mac/params\.h$"),
    re.compile(r"^third_party/cros_system_api/switches/chrome_switches\.h$"),
)

# Extra include roots modeled in Chromium BUILD.gn files.
INCLUDE_SEARCH_ROOTS = (
    M159_SRC,
    M159_SRC / "third_party" / "protobuf" / "src",
    M159_SRC / "third_party" / "skia",
    M159_SRC / "third_party" / "abseil-cpp",
)

FORBIDDEN_M134_PATTERNS = (
    ("display::Screen::GetScreen()", re.compile(r"\bdisplay::Screen::GetScreen\s*\(")),
    ("base::Value::Dict", re.compile(r"\bbase::Value::Dict\b")),
    ("base::Value::List", re.compile(r"\bbase::Value::List\b")),
    ("TabAlertState::", re.compile(r"\bTabAlertState::")),
    ("chrome::FindBrowserWithTab", re.compile(r"\bchrome::FindBrowserWithTab\b")),
    ("->tabstrip()", re.compile(r"->tabstrip\s*\(")),
    ("IsSplitSelectionActive", re.compile(r"\bIsSplitSelectionActive\b")),
    ("GetSplitPartnerIndex", re.compile(r"\bGetSplitPartnerIndex\b")),
    ("IconType::UPGRADE_NOTIFICATION", re.compile(r"\bIconType::UPGRADE_NOTIFICATION\b")),
    ("TabGroup::GetContentString", re.compile(r"\bGetContentString\b")),
    ("TabStyle::PathType::kFill", re.compile(r"\bPathType::kFill\b")),
    ("TabStyle::PathType::kInteriorClip", re.compile(r"\bPathType::kInteriorClip\b")),
    ("NativeTheme::ShouldUseDarkColors", re.compile(r"\bShouldUseDarkColors\b")),
)


def is_generated_header(inc: str) -> bool:
    return any(p.search(inc) for p in GENERATED_HEADER_PATTERNS)


def resolve_include(src_file: Path, inc: str) -> bool:
    if (src_file.parent / inc).exists():
        return True
    for root in INCLUDE_SEARCH_ROOTS:
        if (root / inc).exists():
            return True
    return False


class TestM159PortIntegrity(unittest.TestCase):
    def test_added_overlay_files_exist_and_nonempty(self):
        missing = []
        empty = []
        for rel in ADDED_FILES:
            path = M159_SRC / rel
            if not path.is_file():
                missing.append(rel)
            elif path.stat().st_size == 0:
                empty.append(rel)
        self.assertEqual(missing, [], f"Missing added files: {missing}")
        self.assertEqual(empty, [], f"Empty added files: {empty}")

    def test_include_paths_resolve(self):
        inc_re = re.compile(r'^\s*#\s*include\s+"([^"]+)"', re.MULTILINE)
        unresolved = []
        for rel in ADDED_FILES + MODIFIED_FILES:
            path = M159_SRC / rel
            if path.suffix not in CPP_EXTS:
                continue
            text = path.read_text(encoding="utf-8", errors="replace")
            for inc in inc_re.findall(text):
                if is_generated_header(inc):
                    continue
                if not resolve_include(path, inc):
                    unresolved.append(f"{rel}: #{inc}")
        self.assertEqual(unresolved, [], f"Unresolved includes: {unresolved}")

    def test_no_bad_skia_dep_in_build_gn(self):
        bad_gn = []
        for rel in ADDED_FILES + MODIFIED_FILES:
            if not rel.endswith("BUILD.gn"):
                continue
            text = (M159_SRC / rel).read_text(encoding="utf-8")
            if '"//third_party/skia"' in text:
                bad_gn.append(rel)
        self.assertEqual(bad_gn, [], f"Found forbidden //third_party/skia dep in: {bad_gn}")

    def test_no_removed_m134_apis_in_ported_files(self):
        hits = []
        for rel in ADDED_FILES + MODIFIED_FILES:
            path = M159_SRC / rel
            if path.suffix not in CPP_EXTS:
                continue
            text = path.read_text(encoding="utf-8", errors="replace")
            for label, pat in FORBIDDEN_M134_PATTERNS:
                if pat.search(text):
                    hits.append(f"{rel}: {label}")
        self.assertEqual(hits, [], f"Removed M134 API references remain: {hits}")

    def test_no_deprecated_skpath_mutators_on_skpath(self):
        # Verify modified UI painting files build paths with SkPathBuilder rather than mutating SkPath.
        mutator_re = re.compile(r"\b([A-Za-z_][A-Za-z0-9_]*)\.(moveTo|lineTo|addRRect|addRoundRect|arcTo)\(")
        decl_skpath_re = re.compile(r"\bSkPath\s+([A-Za-z_][A-Za-z0-9_]*)\b")
        violations = []
        for rel in ADDED_FILES + MODIFIED_FILES:
            if not (rel.startswith("chrome/browser/ui/views/") or rel.startswith("chrome/browser/ui/tabs/")):
                continue
            path = M159_SRC / rel
            if path.suffix not in CPP_EXTS:
                continue
            lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
            skpath_vars = set()
            for lineno, line in enumerate(lines, 1):
                for m in decl_skpath_re.finditer(line):
                    skpath_vars.add(m.group(1))
                for m in mutator_re.finditer(line):
                    var_name = m.group(1)
                    if var_name in skpath_vars:
                        violations.append(f"{rel}:{lineno}: {var_name}.{m.group(2)}(")
        self.assertEqual(violations, [], f"Deprecated SkPath mutators found: {violations}")

    def test_xml_well_formed_for_grd_files(self):
        xml_files = [
            "chrome/app/chromium_strings.grd",
            "chrome/app/generated_resources.grd",
            "chrome/app/settings_chromium_strings.grdp",
            "components/components_chromium_strings.grd",
        ]
        for rel in xml_files:
            ET.parse(M159_SRC / rel)

    def test_untouched_invariants_and_win10_doc(self):
        m159_ver = (M159_SRC / "chrome" / "VERSION").read_text(encoding="utf-8").strip().splitlines()
        self.assertEqual(
            m159_ver,
            ["MAJOR=159", "MINOR=0", "BUILD=8154", "PATCH=59"],
            f"Unexpected M159 VERSION: {m159_ver}",
        )

        m134_ver = (M134_SRC / "chrome" / "VERSION").read_text(encoding="utf-8").strip().splitlines()
        self.assertEqual(m134_ver[0], "MAJOR=134")

        is_ancestor = subprocess.run(
            [
                "git",
                "-C",
                str(REPO_ROOT),
                "merge-base",
                "--is-ancestor",
                EXPECTED_OUTER_MAIN_ANCESTOR,
                "main",
            ],
            check=False,
        )
        self.assertEqual(
            is_ancestor.returncode,
            0,
            f"Expected pre-promotion main {EXPECTED_OUTER_MAIN_ANCESTOR} to remain an ancestor of main",
        )

        win10_doc = (REPO_ROOT / "docs" / "windows10-m159-compatibility.md").read_text(encoding="utf-8")
        for heading in ("### Verdict 1:", "### Verdict 2:", "### Verdict 3:"):
            self.assertIn(heading, win10_doc)

    def test_frame_velox_mojom_dep_matches_m159(self):
        frame_velox_gn = (
            M159_SRC / "chrome" / "browser" / "ui" / "views" / "frame" / "velox" / "BUILD.gn"
        ).read_text(encoding="utf-8")
        self.assertIn('"//ui/base/mojom"', frame_velox_gn)
        self.assertNotIn('"//ui/base/mojom:ui_base_types"', frame_velox_gn)

    def test_durable_duckduckgo_regional_override_in_m159(self):
        utils_h = (
            M159_SRC / "components" / "regional_capabilities" / "regional_capabilities_utils.h"
        ).read_text(encoding="utf-8")
        self.assertIn("BuildDuckDuckGoFirstSearchEngines", utils_h)

        utils_cc = (
            M159_SRC / "components" / "regional_capabilities" / "regional_capabilities_utils.cc"
        ).read_text(encoding="utf-8")
        for token in (
            "BuildDuckDuckGoFirstSearchEngines",
            'CountryId("US")',
            "CountryId()",
            "&TemplateURLPrepopulateData::duckduckgo",
            "duckduckgo.id",
            "GetRegionalSettings(country_id)",
        ):
            self.assertIn(token, utils_cc, f"Missing {token!r} in regional_capabilities_utils.cc")

        prepop_cc = (
            M159_SRC / "components" / "search_engines" / "template_url_prepopulate_data.cc"
        ).read_text(encoding="utf-8")
        self.assertIn("GetPrepopulatedFallbackSearch", prepop_cc)
        fallback_section = prepop_cc[prepop_cc.index("GetPrepopulatedFallbackSearch"):]
        self.assertIn("duckduckgo.id", fallback_section)

        utils_test = (
            M159_SRC / "components" / "regional_capabilities" / "regional_capabilities_utils_unittest.cc"
        ).read_text(encoding="utf-8")
        for test_name in (
            "VeloxBuildDuckDuckGoFirstSearchEngines_UpstreamAndIdempotent",
            "VeloxUsAndAliasedTerritoryPlaceDuckDuckGoFirst",
            "VeloxZzDefaultAndAliasedTerritoryPlaceDuckDuckGoFirst",
            "VeloxUnrelatedRegionsRemainUnchanged",
        ):
            self.assertIn(test_name, utils_test, f"Missing regression test {test_name}")


if __name__ == "__main__":
    unittest.main(verbosity=2)
