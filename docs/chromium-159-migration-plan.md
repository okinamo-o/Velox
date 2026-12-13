# Velox Phase 3 — Chromium 159 Stable Migration Plan & Matrix

> **Created:** 2026-12-13  
> **Source Baseline:** Chromium `134.0.6998.178` (`81fef1e264547cc88c9450117b091ea5798a5adf`, 2025-03-24)  
> **Target Stable Baseline:** Chrome / Chromium **`159.0.8154.59`** (`feb46ee808abee961e9321277b0b55697d3f8ad`, announced Dec 8, 2026, 273 security fixes)  
> **Rollback Points:** Outer branch `velox-modernization` (Phase 2 commit); pristine M134 baseline tag/branch `velox-134-modernization` in `src/`. Do **NOT** upgrade `d:\Velox\src` in place — stage `159.0.8154.59` in a parallel checkout (`d:\Velox\src-159\`) and verify before switching.

---

## 1. Subsystem Categorization (25-Milestone Delta: M134 → M159)

| Subsystem / Group | Classification | Migration Action & API/Risk Assessment |
|---|---|---|
| **Velox Modules (`*/velox/*`)** (`velox_version_info`, `velox_update_policy`, `velox_shield`, `velox_privacy_hooks`, `velox_memory_policy`, `velox_spaces_views`, `velox_update_views`) | **Still applicable** | Copy directory trees directly into M159; re-add small `BUILD.gn` `source_set` / file entries; update minor header renames (e.g., `ToolbarView`, `TabStripModel`, `NavigationThrottle`). **Low–Medium risk.** |
| **Branding / Strings / Schemes (`0001`, `0002`, `0004`, `0007`, `0012`, `0013`)** | **Still applicable (mechanical port)** | Re-apply branding/strings (`chromium_strings.grd`), UMA defaults, `velox://` scheme registration (`url_schemes.cc`), and search defaults (`duckduckgo`) cleanly against M159 `.grd`/C++ files. **Low risk.** |
| **Updater (`get_installed_version_{win,linux}.cc`, `version_updater_*.cc`)** | **Still applicable** | Direct port; `UpgradeDetector` / `VersionUpdater` signatures are historically stable. Keep `use_dummy_lastchange = false` and separated `VELOX_VERSION`. **Low risk.** |
| **Velox Shield (`url_loader_throttle_provider_impl.cc`, `chrome_content_browser_client.cc`)** | **Still applicable** | Re-insert thin 3–5 line hooks; verify `NavigationThrottleRegistry` / `CreateThrottlesForNavigation` signature in M159. **Low risk.** |
| **Memory & Process Tuning (`render_process_host_impl.cc`, `render_thread_impl.cc`, `content_features.cc`, `memory_saver_mode_policy.cc`)** | **Requires adaptation** | Check whether M159 already adjusts `kProcessPerSiteUpToMainFrameThreshold` / `MemorySaverModeAggressiveness`; re-apply `kVeloxMaxRendererProcessCap = 64` and `velox-farbling-seed` forwarding cleanly. **Medium risk.** |
| **Blink Domain-Keyed Farbling (`0027`, `0030`)** | **Requires adaptation** | Port `identifiability_digest_helpers.cc` + Blink Canvas2D/WebGL/OfflineAudio/HardwareConcurrency hooks; check upstream Blink Canvas/WebGL buffer spans and `ExecutionContext` signatures across M135–M159. **Medium risk.** |
| **Media / Universal Video & Auto-PiP (`0024`)** | **Requires adaptation** | Check upstream improvements to MediaSession active-player routing and Auto-PiP in M135–M159; adapt `video_picture_in_picture_window_controller_impl.cc` and `media_session_impl.cc` cleanly. **Medium risk.** |
| **Split Screen (`multi_contents_view.{h,cc}`, `browser_view_layout.cc`)** | **Can be replaced / unified with upstream API** | Upstream Chromium 135–159 actively built native Side-by-Side Split View (`MultiContentsView`, `SplitTabId`). Evaluate M159’s native split container first so Velox preserves its glass card/focus polish while dropping redundant M134 workaround code. **High risk / High reward.** |
| **TabStripModel / Tab Islands / Views (`toolbar_view.cc`, `tab_strip_model.cc`, `tab_strip.cc`, `tab_style_views.cc`, `velox_auto_hide_controller.cc`)** | **Requires adaptation / partial redesign** | Upstream `TabStripModel` (`TabCollection`) and `BrowserView` layout changed significantly after M134. Port Spaces (`velox_spaces_views`), Auto-Hide, and Tab Islands incrementally after M159 base compiles. **High risk.** |
| **Win32k/AppContainer Non-Official Fixes (`0005`, `0006`)** | **Verify if no longer necessary** | Test M159 baseline build cleanly first; parts inside `!OFFICIAL_BUILD` may already be resolved upstream or unnecessary under official builds. **Low risk.** |
| **New Tab Page (`app.{ts,css}`, `new_tab_page_ui.cc`, `most_visited_handler.cc`)** | **Requires adaptation** | M135–M159 migrated WebUI polymer components toward Lit (`chrome/browser/resources/new_tab_page/`). Rebase `app.ts` / `app.css` carefully after verifying M159’s NTP build pipeline. **Medium risk.** |
| **Build & Toolchain Dependencies** | **Dependency upgrade required** | M159 requires current `depot_tools`, Windows SDK (10.0.26100+ check during `gclient sync`), updated Rust/Clang/Visual Studio v143+ toolchains, and ~120–150 GB free disk on `D:` (currently **493.7 GB free on `D:`**, ample disk; 15.8 GB RAM requires keeping `symbol_level=0`, `use_thin_lto=false` for local non-official builds and CI/32GB+ for official LTO/PGO). |

---

## 2. Phased Execution Sequence for Phase 3

1. Verify `D:` free space and `depot_tools` update readiness, then initialize a separate workspace `d:\Velox\src-159\` synced to tag `159.0.8154.59` (`gclient sync --with_branch_heads --with_tags`).
2. Compile **pristine** `159.0.8154.59` first (or with Branding/Version/Updater only) to confirm the local toolchain builds M159 cleanly.
3. Layer cleanly in logical stages with compile checkpoints after each stage:
   - **Stage 1:** Branding, `VELOX_VERSION`, `velox://` schemes, Phase 1 `velox::updates` & `version_ui`.
   - **Stage 2:** `velox_shield`, `velox_privacy_hooks`, Blink farbling (`0027`/`0030`), `velox_memory_policy`, DNS fallback.
   - **Stage 3:** Core UI (Auto-Hide, Scroll/Color mixers, Media/Auto-PiP), Split View adaptation against M159 `MultiContentsView`, Tab Islands, Spaces (`velox_spaces_views`), NTP Widgets Studio.
4. Proceed directly into **Phase 4** (Sandbox/SiteIsolation/SafeBrowsing/WebRTC/Privacy/Compatibility/Memory benchmarking) comparing M134 baseline vs M159 build on the same hardware before replacing `d:\Velox\src`.

---

## 3. Concrete M159 (`159.0.8154.59`) Checkout & API Delta Findings (2026-12-13)

Checked out `https://chromium.googlesource.com/chromium/src.git` tag `159.0.8154.59` (`feb46ee808abee961e9321277b0b55697d3f8ad`) into [D:/Velox/chromium-159/src](file:///D:/Velox/chromium-159/src) on branch `velox-159-migration` (`486.6 GB` free on `D:`, `-SkipGclientSync` ready for full sync/build). Running [scripts/audit_m159_api_delta.py](file:///d:/Velox/scripts/audit_m159_api_delta.py) against the real M159 tree confirmed the following exact API shifts:

| File / Area in M159 | Real Observed Delta | Concrete Migration Impact |
|---|---|---|
| `third_party/blink/renderer/platform/privacy_budget/identifiability_digest_helpers.cc` | **MISSING in M159** (`[MISSING]`) | Move Velox's `VeloxDeriveDomainFarblingKey` / PRNG helpers into a standalone `velox_farbling_helpers.{h,cc}` under Blink platform instead of patching `identifiability_digest_helpers.cc`. |
| `chrome/browser/chrome_content_browser_client.cc` (`10,165` lines) | `NavigationThrottleRegistry = True` (`CreateThrottlesForNavigation` changed) | Update `VeloxShieldNavigationThrottle` registration in `CreateThrottlesForNavigation` to register via `NavigationThrottleRegistry`. |
| `chrome/browser/ui/views/frame/multi_contents_view.h` (`362` lines) & `tab_strip_model.h` (`1,625` lines) | Native `MultiContentsView` (`ContentsContainerView`) and `TabCollection` + `SplitTabId` exist upstream | Rebase Velox Split Screen & focus enhancements cleanly onto M159's native `SplitTabId` / `ContentsContainerView` instead of maintaining conflicting M134 workarounds. |
| `chrome/browser/resource_coordinator/tab_lifecycle_unit.cc` (`546` lines) | `TabLifecycleUnit::CanDiscard` refactored | Locate renamed discard-eligibility method (`CanDiscard` helper / `TabLifecycleUnit`) and plug in `velox::memory::IsTabProtectedFromDiscard`. |
| `chrome/browser/resources/new_tab_page/app.ts` (`1,958` lines) | `CrLitElement = True`, `PolymerElement = False` | Adapt Velox NTP Widgets Studio template/bindings from Polymer to Lit (`CrLitElement`). |
| `toolbar_view.cc`, `toolbar/BUILD.gn`, `get_installed_version_{win,linux}.cc`, `version_updater_basic.cc`, `version_ui.cc`, `url_loader_throttle_provider_impl.cc` | Preserved (`True`) | Ready for straightforward module port. |
| `build/vs_toolchain.py` (`744` lines) | Supports VS `2022` + `2026` and Windows SDK `10.0.22621` | Existing host VS 2022 BuildTools & Win11 SDK 22621 remain compatible for M159. |

