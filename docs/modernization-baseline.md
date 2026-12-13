# Velox Modernization Baseline & Preservation Record

> **Created:** 2026-12-12  
> **Phase:** Phase 0 — Safe Baseline & Workspace Protection  
> **Original Outer Branch:** `main` @ `a73f2e5ec2b41200f149c14245517d8a76fa41fb` (unmodified)  
> **Modernization Outer Branch:** `velox-modernization` (initial snapshot commit `1146bcc`)  
> **Chromium Inner Branch:** `velox-134-modernization` @ `81fef1e264547cc88c9450117b091ea5798a5adf` (`134.0.6998.178`, committed `2025-03-24 13:50:14 -0700`)  
> **V8 Engine Baseline:** `13.4.114.21` (`4f282ae4acae85cdcc8c167cbc296a86d24c1cf6`, `2025-03-13`, unmodified)

---

## 1. Environment & Baseline Verification

- **Host OS / Hardware:** Windows 10 22H2 (x64), 15.8 GB physical RAM, ~493.7 GB free on `D:`
- **Toolchain (`D:\depot_tools`):** `gn`, `ninja`, `autoninja`, `gclient`, `python3`; Python 3.11; Windows 10/11 SDK (`signtool.exe` discovered by `scripts/sign_binaries.py`)
- **Active Build Config (`src/out/Default/args.gn`):** `target_os="win"`, `target_cpu="x64"`, `is_debug=false`, `is_component_build=false`, `symbol_level=0`, `enable_widevine=true`, `proprietary_codecs=true`, `ffmpeg_branding="Chrome"` (`is_official_build` omitted / `false`)
- **Pre-Modernization Test Suite (`python tests/run_tests.py`):** **55 tests ran, 54 passed, 1 skipped** (`OK`)
- **Known Pre-Existing Limitations:**
  - `src/` contains 215 modified tracked files (+22,512 / -3,203 LOC) + 1 untracked image (`velox_dunes.jpg`) across 31 sequential patches (`0001`–`0030`) with 124/232 paths touched multiple times.
  - `src/chrome/VERSION` had `PATCH` locally bumped from `178` to `188` across Velox feature releases without upstream Chromium syncs.
  - `src/out/Default/args.gn` omitted `is_official_build`, causing `use_dummy_lastchange = true` (`LASTCHANGE.dummy`, `0000...0000`) and `"Developer Build"`.
  - `.gclient` only syncs `target_os = ['win']`; `out/TestLinux` holds `args.gn` only (Linux currently runs via Wine).
  - Secret hygiene check: `git log --all --name-only` contains **0** `.pfx`/`.p12`/`.pem`/`.key` files; `dist/velox-test.pfx` is git-ignored (`*.pfx` in `.gitignore`) and absent from Portable ZIPs. Local Windows `CurrentUser\My` holds `FD1B1106...` & `957CCC42...` (`CN=VELOX Test Code Signing`) and `B06B7709...` (`CN=Velox Manifest Release Signing 2026`). None were modified or exported.

---

## 2. Preserved Feature Matrix (10 Mandatory Features)

| # | Feature | Primary Files & Dependencies | Chromium APIs / Coupling | Extraction Feasibility | Upgrade Risk (M134 → Current Stable) | Verification Strategy |
|---|---|---|---|---|---|---|
| **1** | **Velox Shield** (ad/tracker blocking) | `chrome/common/velox_shield_rules.h`, `chrome/common/velox_shield_throttle.h`, `chrome/browser/chrome_content_browser_client.cc`, `chrome/renderer/url_loader_throttle_provider_impl.cc` | `blink::URLLoaderThrottle`, `CreateURLLoaderThrottles` | **High** — already compact headers; clean move to `chrome/common/velox/shield/` | **Low** (`URLLoaderThrottle` API stable) | Unit test rule matching + live blocked tracker request test |
| **2** | **Fingerprint Protection & Farbling** | `third_party/blink/renderer/platform/privacy_budget/identifiability_digest_helpers.cc`, `execution_context.cc`, `navigator_base.cc`, `navigator_concurrent_hardware.cc`, canvas/WebGL/WebAudio hooks, `render_process_host_impl.cc`, `chrome_content_browser_client.cc` | Blink Canvas2D/WebGL/AudioBuffer, `ExecutionContext::RegistrableDomain()`, `RenderProcessHostImpl` cmdline switch | **Medium** — core PRNG/domain-key logic isolated in `identifiability_digest_helpers.cc`; Blink call sites remain hooks | **Medium** (Blink Canvas/WebGL internals evolve) | `test_velox_domain_keyed_fingerprint_farbling` + Cover Your Tracks / deterministic readout test |
| **3** | **Tab Islands & Tab Management** | `chrome/browser/ui/tabs/tab_strip_model.{h,cc}`, `tab_menu_model.cc`, `chrome/browser/ui/views/tabs/{tab,tab_icon,tab_strip,tab_style_views}.cc` | `TabStripModel`, `TabGroup`, Views `TabStyle`, `TabStrip` | **Low–Medium** — views/model hooks tightly coupled to `TabStripModel` | **High** (M135+ `TabCollection` & `TabStripModel` refactor) | Tab close right-then-left test, Tab Island visual/grouping tests |
| **4** | **Workspaces / Spaces** | `chrome/browser/ui/views/toolbar/toolbar_view.cc` (Spaces state, `VeloxSessionRestoreObserver`), `tab_strip.cc` | `Browser`, `TabStripModel`, `SessionRestoreObserver`, profile directory JSON storage | **Medium** — Spaces controller/persistence can extract from `toolbar_view.cc` into `velox/workspaces/` | **Medium–High** (Toolbar/TabStrip Views changes) | `test_spaces_new_tab_isolation_and_session_restore_scoping` + multi-space restart persistence test |
| **5** | **Background-Tab Suspension & Memory Optimization** | `tab_lifecycle_unit.cc`, `memory_saver_mode_policy.cc`, `components/performance_manager/user_tuning/prefs.cc`, `render_process_host_impl.cc`, `render_thread_impl.cc`, `content_features.cc` | `PageLifecycleObserver`, `MemorySaverModePolicy`, `MemoryPressureListener` | **Medium** — constants/policies extractable; hooks stay minimal | **Low–Medium** | `test_phase2_engine_process_and_memory_balance`, audio/WebRTC/download discard protection tests |
| **6** | **GPU, Rasterization, MPO & WebGL Tuning** | `multi_contents_view.{h,cc}`, `contents_web_view.cc`, `video_overlay_window_views.cc`, `velox_auto_hide_controller.{h,cc}`, `browser_view_layout.cc`, `webgl_rendering_context_base.cc`, `velox_performance_ui.cc` (`velox://media`) | Views Compositor Layers (`ui::Layer`), MPO background layers, `GpuDataManager`, Blink WebGL | **Medium** — AutoHide & PiP overlays isolated; Split Screen interacts with Views frame | **High** (Chromium native Side-by-Side Split View `MultiContentsView` evolved heavily in M135+) | Smoothness/MPO tests (`TestPhase1SmoothnessOptimizations`), WebGL & HW video decode check on `velox://media` |
| **7** | **Browser UI, Toolbar, NTP & Visual Identity** | `toolbar_view.cc`, `browser_frame_view_win.cc`, `app.{ts,css}`, `new_tab_page_ui.cc`, `most_visited_handler.cc`, color mixers, `velox_welcome_ui.cc`, `velox_performance_ui.cc` | Chrome Views, WebUI (`chrome://new-tab-page`, `velox://`), `ColorProvider` mixers | **Medium–High** — NTP/WebUI self-contained; `toolbar_view.cc` (~3.1k LOC) needs splitting | **Medium–High** | NTP widgets, Gmail widget auth, auto-hide frame, menu hover & theme tests |
| **8** | **Extension Compatibility (MV3)** | Unmodified `extensions/` & `chrome/browser/extensions/`; root `velox_extensions/` scaffold | `ExtensionService`, MV3 Service Workers | **N/A** (upstream core preserved intact) | **Low** (upgrading Chromium improves CWS compatibility) | MV3 fixture tests (`TestManifestV3Extension`) + live extension install/run test |
| **9** | **Windows & Linux Support** | `get_installed_version_{win,linux}.cc`, `scripts/velox-linux.sh`, Win32k/AppContainer (`0005`/`0006`), `.gclient` | `UpgradeDetector`, WinHTTP/WinTrust, Linux Wine runner | **High** — updater policy/verification cleanly extracts to `velox/updates/` | **Low** (patches `0005`/`0006` tiny and localized) | Cross-platform updater tests, Wine/Linux script verifier tests, AppContainer launch test |
| **10** | **Settings, Prefs, Profiles & Browser Data** | `session_startup_pref.cc`, `edge_importer_win.cc`, `importer_list.cc`, profile JSON persistence, Google/Gmail cookie isolation | `PrefService`, `ExternalProcessImporterHost`, `IsolationInfo` | **Medium** — Edge importer modular | **Low–Medium** | `test_gmail_session_integrity_and_widget_feed_hardening`, importer & profile upgrade tests |
