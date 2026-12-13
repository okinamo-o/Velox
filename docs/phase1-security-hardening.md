# Velox Phase 1 — Security & Release-Infrastructure Hardening

> **Date:** 2026-12-12 / 2026-12-13  
> **Branch:** `velox-modernization` (keeping `main` @ `a73f2e5` untouched)  
> **Chromium Upstream Baseline:** `134.0.6998.178` (`81fef1e264547cc88c9450117b091ea5798a5adf`)  
> **Velox Product Version:** `0.11.0` (`experimental`)

---

## Summary of Changes

### 1A. Truthful Version & Build Integrity
- **Separated Velox and Chromium versions:** Restored [src/chrome/VERSION](file:///d:/Velox/src/chrome/VERSION) to exact upstream `PATCH=178` (`134.0.6998.178`) and introduced [VELOX_VERSION](file:///d:/Velox/VELOX_VERSION) (`0.11.0`, channel `experimental`).
- **Automated build metadata generation:** Added [scripts/generate_build_info.py](file:///d:/Velox/scripts/generate_build_info.py) generating [velox_build_metadata.h](file:///d:/Velox/src/chrome/common/velox/velox_build_metadata.h), surfaced via `velox::GetVeloxAnnotatedVersion()` and `velox::GetVeloxBuildRevision()` in `//chrome/common:velox_version_info`.
- **Eliminated all-zero revision (`0000...0000`):** Added `use_dummy_lastchange = false` to [src/out/Default/args.gn](file:///d:/Velox/src/out/Default/args.gn), [build/release_args.gn](file:///d:/Velox/build/release_args.gn), and [docs/build.md](file:///d:/Velox/docs/build.md).
- **Truthful WebUI reporting:** Updated [version_ui.cc](file:///d:/Velox/src/chrome/browser/ui/webui/version/version_ui.cc) (`chrome://version`) and [velox_performance_ui.cc](file:///d:/Velox/src/chrome/browser/ui/webui/velox/velox_performance_ui.cc) (`velox://performance`) to report runtime Site Isolation (`SiteIsolationPolicy::UseDedicatedProcessesForAllSites()`), renderer/GPU sandbox status, and real Velox + Chromium versions/revisions instead of hardcoded claims.

### 1B. Windows Updater Hardening ([velox_update_policy.cc](file:///d:/Velox/src/chrome/browser/velox/updates/velox_update_policy.cc) & [get_installed_version_win.cc](file:///d:/Velox/src/chrome/browser/upgrade_detector/get_installed_version_win.cc))
- **Manifest Verification:** Verifies RSA-2048 PKCS#1 v1.5 SHA-256 signature against the pinned SPKI public key, enforces strict `https://github.com/okinamo-o/Velox/releases/download/...` prefix, validates 64-hex SHA-256, and prevents legacy `134.0.6998.x` manifests from triggering downgrade/update loops.
- **Transport Hardening:** Replaced `urlmon.dll` and unqualified `curl.exe` PATH lookup with System32-loaded `winhttp.dll` (`LOAD_LIBRARY_SEARCH_SYSTEM32`, HTTPS-only, TLS 1.2+, HTTPS→HTTP redirects disallowed) and a System32-resolved `%SystemRoot%\System32\curl.exe --proto =https --tlsv1.2` fallback.
- **Strict Authenticode & Certificate Pinning:** Replaced the `TRUST_E_NOSIGNATURE` / arbitrary self-signed bypass with `EvaluateWindowsCertificatePolicy(...)` + `CryptQueryObject` leaf certificate DER SHA-256 extraction:
  - Rejects unsigned (`0x800B0100`) and unpinned certificates on native Windows.
  - Accepts pinned dev test certificates (`F8528AB1...`, `256D6133...`) **only** in `!version_info::IsOfficialBuild()`.
  - Official builds require `ERROR_SUCCESS` against `GetProductionSignerCertSha256Allowlist()`.
- **TOCTOU Prevention:** Downloads into a freshly generated `CreateNewTempDirectory(L"VeloxUpdate_", ...)` and acquires a read-only `FILE_SHARE_READ` handle before SHA-256 hashing, holding it locked through Authenticode validation and `LaunchProcess` execution.

### 1C. Linux Updater Hardening ([get_installed_version_linux.cc](file:///d:/Velox/src/chrome/browser/upgrade_detector/get_installed_version_linux.cc) & [scripts/velox-linux.sh](file:///d:/Velox/scripts/velox-linux.sh))
- Eliminated `curl ... velox-linux.sh | bash` remote script execution from `get_installed_version_linux.cc`. Now fetches and RSA-2048-verifies the `portable` manifest section, downloads the verified archive directly, checks SHA-256, and extracts safely with path-traversal protection (`zipfile` member validation).
- Embedded the exact SPKI PEM public key into `scripts/velox-linux.sh`, added `--verify-manifest`, switched to `python3` + `openssl dgst -sha256 -verify`, and enforced SHA-256 + traversal validation prior to extraction.

### 1D. Truthful Update Status UI
- Replaced hardcoded `UPDATED` in [version_updater_win.cc](file:///d:/Velox/src/chrome/browser/ui/webui/help/version_updater_win.cc) and updated [version_updater_basic.cc](file:///d:/Velox/src/chrome/browser/ui/webui/help/version_updater_basic.cc) to invoke `CheckVeloxUpdateNow(...)` and map all states (`CHECKING`, `UPDATED`, `DEFERRED` with available version info, `UPDATING`, `NEARLY_UPDATED`, `DISABLED`, `FAILED` with error details).
- Updated `VeloxUpdateBubble` in [toolbar_view.cc](file:///d:/Velox/src/chrome/browser/ui/views/toolbar/toolbar_view.cc) to remove `"Version 134.0 Ultra"`, report honest `VeloxUpdateState`, and **never relaunch on verification/staging failure**.

### 1E. Release Infrastructure & Secrets Hygiene Audit
- **Git History & Repo Audit:** Verified `git log --all --name-only` and `git ls-files` contain **0** `.pfx`, `.p12`, `.pem`, `.key`, `.jks`, or `.keystore` files. `*.pfx` is excluded via `.gitignore`.
- **Artifact Audit:** Verified `dist/Velox-v134.0.6998.188-Portable-x64.zip` contains **0** `.pfx`/`.key`/`.pem`/`.crt` entries.
- **Certificate Custody:** Inspected `Cert:\CurrentUser\My` public metadata only (`FD1B1106...` / `957CCC42...` test Authenticode certs; `B06B7709...` manifest signing cert) and untracked `dist/velox-test.pfx`; no private keys were exported, modified, or committed.
- **Packaging & Tooling:** Updated [scripts/sign_release_manifest.ps1](file:///d:/Velox/scripts/sign_release_manifest.ps1) and [dist/package_release.ps1](file:///d:/Velox/dist/package_release.ps1) for schema v2 manifests (signing both `installer` and `portable`), removed unconditional `--allow-self-signed`, added `--expected-thumbprint`/`--expected-cert-sha256` to [scripts/sign_binaries.py](file:///d:/Velox/scripts/sign_binaries.py), and updated [scripts/check_update.py](file:///d:/Velox/scripts/check_update.py) to target `okinamo-o/Velox/main/dist/version.json` with RSA-2048 signature verification.
