# Velox Browser — Thin-Overlay Architecture

> **Created:** 2026-12-13  
> **Phase:** Phase 2 — Thin-Overlay Modularization  
> **Branch:** `velox-modernization`

---

## 1. Architectural Principle

Upstream Chromium provides the engine, sandboxing, Site Isolation, networking, codecs, and core browser infrastructure. Velox-owned identity, UI, privacy, memory policy, and update logic live in dedicated `*/velox/*` modules with minimal, documented hook points into Chromium files.

---

## 2. Extracted Modules & Interfaces

| Module | Location in `src/` | Build Target | Upstream Hook Points |
|---|---|---|---|
| **Velox Version & Metadata** | `chrome/common/velox/velox_build_metadata.h`, `velox_version_info.{h,cc}` | `//chrome/common:velox_version_info` (`public_deps` of `//chrome/common:constants`) | `version_ui.cc` (`chrome://version`), `velox_performance_ui.cc` (`velox://performance`) |
| **Velox Update Policy & Crypto** | `chrome/browser/velox/updates/velox_update_policy.{h,cc}` | Desktop `//chrome/browser` | `get_installed_version_{win,linux}.cc`, `version_updater_{basic,win}.cc`, `velox_update_views.cc` |
| **Velox Shield** (Network + Navigation Throttles) | `chrome/common/velox/shield/velox_shield_{rules,throttle}.{h,cc}`, `chrome/browser/velox/shield/velox_shield_navigation_throttle.{h,cc}` | `//chrome/common:velox_shield` (`public_deps` of `:common_lib`), desktop `//chrome/browser` | `chrome_content_browser_client.cc` (`CreateThrottlesForNavigation`, `CreateURLLoaderThrottles`), `url_loader_throttle_provider_impl.cc` |
| **Velox Privacy Hooks** | `chrome/browser/velox/privacy/velox_privacy_hooks.{h,cc}` | Desktop `//chrome/browser` | `chrome_content_browser_client.cc` (`AppendExtraRendererCommandLineSwitches`) |
| **Velox Memory Policy** | `chrome/browser/velox/memory/velox_memory_policy.{h,cc}` | Desktop `//chrome/browser` | `tab_lifecycle_unit.cc` (`CanDiscard` -> `velox::memory::IsTabProtectedFromDiscard`) |
| **Velox Update & Spaces Toolbar Views** | `chrome/browser/ui/views/toolbar/velox/velox_update_views.{h,cc}`, `velox_spaces_views.{h,cc}` | `//chrome/browser/ui/views/toolbar:toolbar` | `toolbar_view.cc` (~25 hook lines), `tab_strip.cc`, `browser_command_controller.cc` |

---

## 3. Hook-Surface Reduction Summary (Phase 1 → Phase 2)

- **`toolbar_view.cc`:** Reduced from `+3,277` inserted lines inline in Chromium's toolbar class to **`+22 / -1` hook lines** (`VeloxUpdateButton`, `velox::CreateVeloxSpacesControl`).
- **`chrome_content_browser_client.cc`:** Replaced inline `VeloxShieldNavigationThrottle` class and 18-line farbling seed block with single-call delegations to `velox_shield::VeloxShieldNavigationThrottle` and `velox::privacy::AppendFarblingSeedSwitch` (**`+15 / -3` lines** total diff).
- **`tab_lifecycle_unit.cc`:** Replaced 27-line inline download/pinned discard logic and 4 download headers with 1 call to `velox::memory::IsTabProtectedFromDiscard` (**`+6 / -0` lines** total diff).
- **`url_loader_throttle_provider_impl.cc` & `tab_strip.cc`:** Reduced to **`+6 / -0`** and **`+25 / -2`** hook lines respectively.
- **`velox_shield_throttle.h`:** Converted inline virtual methods to out-of-line implementations in `velox_shield_throttle.cc`, eliminating `[chromium-style]` compiler warnings.

### Current Overlay Footprint Breakdown (Post-Phase 2)
- `velox_modules`: 24 isolated files (`+4,925 / -0` LOC)
- `thin_hooks`: 182 files (`+1,660 / -744` LOC)
- `medium_adaptations`: 41 files (`+3,539 / -1,469` LOC)
- `heavy_ui_surfaces`: 13 files (`+14,268 / -1,145` LOC)

---

## 4. Remaining Coupled Upstream Surfaces (Explicitly Retained Until Phase 3)

The following files remain directly patched in upstream Chromium because their classes subclass or deeply customize Chromium Views / TabStrip / Blink internals and will be adapted or evaluated against M159 APIs during Phase 3:
- **Views / Split Screen / Auto-Hide:** `velox_auto_hide_controller.{h,cc}`, `multi_contents_view.{h,cc}`, `browser_view.cc`, `browser_view_layout.cc`, `browser_frame_view_win.cc`, `tab_style_views.cc`, `video_overlay_window_views.cc`.
- **TabStripModel & Tab Islands:** `tab_strip_model.{h,cc}`, `tab_menu_model.cc`, `tab.cc`, `tab_icon.cc`, `tab_strip.cc`.
- **Blink Domain-Keyed Farbling:** `identifiability_digest_helpers.cc`, `execution_context.cc`, `navigator_base.cc`, `navigator_concurrent_hardware.cc`, Canvas/WebGL/WebAudio call sites.
- **New Tab Page & WebUI:** `chrome/browser/resources/new_tab_page/app.{ts,css}`, `new_tab_page_ui.cc`, `most_visited_handler.cc`, `velox_performance_ui.cc`, `velox_welcome_ui.cc`.
