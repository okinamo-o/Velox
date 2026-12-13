# Velox Phase 4A — Isolated Runtime Security, Privacy & Baseline Validation

> **Date:** 2026-12-13  
> **Binary Tested:** [src/out/Default/chrome.exe](file:///d:/Velox/src/out/Default/chrome.exe) (`0.11.0 (Chromium 134.0.6998.178)`, Developer Build, Phase 2 thin-overlay modules active)  
> **Harness:** [scripts/validate_runtime_baseline.py](file:///d:/Velox/scripts/validate_runtime_baseline.py) (fresh disposable profile, PID-tree isolated, cleanly torn down)

---

## 1. Runtime Measurements (5 Open Tabs: `chrome://version`, `velox://performance`, `velox://media`, `chrome://sandbox`, `about:blank`)

- **CDP Ready Time:** `2,953.0 ms`
- **CDP `/json/version` Metadata:**
  - `Browser`: `Chrome/134.0.6998.178`
  - `V8-Version`: `13.4.114.21`
  - `WebKit-Version`: `537.36 (@81fef1e264547cc88c9450117b091ea5798a5adf)` — **real upstream commit embedded, `0000...0000` eliminated**
- **Process Tree & Memory Footprint:** **10 spawned processes, `497.6 MB` total working set**
  - Browser (`chrome.exe`): `125.6 MB`
  - GPU Process (`--type=gpu-process`): `84.3 MB`
  - Network Service (`--service-sandbox-type=network`): `31.8 MB`
  - Storage Service (`--service-sandbox-type=service`): `19.7 MB`
  - Crashpad Handler: `8.7 MB`
  - 5 Isolated Renderer Processes: `58.5 MB`, `60.5 MB`, `47.4 MB`, `30.7 MB`, `30.4 MB`

---

## 2. Verification Classification

### Confirmed at Runtime
1. **Truthful Version & Non-Zero Revision (`velox://performance` DOM & CDP):** Rendered header shows `0.11.0 (Chromium 134.0.6998.178) [Developer Build]` and revision `81fef1e264547cc88c9450117b091ea5798a5adf-refs/branch-heads/6998@{#2329} (Velox 6d4b5ac0fac4-dirty)`.
2. **Site Isolation & Process Topology:** `velox://performance` rendered `SITE ISOLATION ACTIVE` (`Strict (Dedicated Process)`), with 5 distinct sandboxed renderer processes spawned across loaded tabs.
3. **Windows Binary Mitigations (`Get-ProcessMitigation`):** **All 10/10** spawned processes confirmed `DEP = true`, `BottomUp ASLR = true`, and `Control Flow Guard (CFG) = true`.
4. **No Insecure Sandbox Bypass Switches:** Neither `--no-sandbox` nor `--disable-gpu-sandbox` appeared on any process command line; Network Service runs with `--service-sandbox-type=network`.
5. **Deterministic Domain-Keyed Farbling Injection:** `velox::privacy::AppendFarblingSeedSwitch` passed `--velox-farbling-seed=10054582650330511444` identically across all 5 spawned renderer processes.

### Partially Verified (Code / Build / Script Checked, Full Interactive UI Pending)
1. **Truthful `chrome://version` & `chrome://settings/help`:** Source code, compiled binary resources (`version_info_values.h`), PE `FileVersionInfo` (`134.0.6998.178`), and CDP WebKit revision verified; `chrome://settings/help` live UI click-through deferred to full Phase 4 post-M159 testing.
2. **RSA-2048 Update Verification & Authenticode Pinning:** Verified via compiled Windows/Linux policy code + live unit tests against `dist/version.json` and `dist/VeloxSetup.exe`; full live GitHub auto-update download/install cycle deferred until CA-signed M159 package.

### Unverified (Requires Full Post-M159 Interactive / Network Run)
1. **Live Safe Browsing v4/v5 verdicts** without provisioned `google_api_key` and **CRLSet** background refresh.
2. **Live WebRTC ICE candidate local-IP exposure** test (`velox_security/` remains unintegrated with Chromium `kWebRtcIPHandlingPolicy`).
3. **Interactive Chrome Web Store MV3 extension install**, Widevine DRM playback, multi-site compatibility (Gmail/YouTube/Kick/Instagram/Split Screen), and **AppContainer/Win32k token SIDs** via `chrome://sandbox` (not returned over CDP in the 4s window).
