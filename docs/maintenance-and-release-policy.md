# Velox Browser — Build, Release, Security & Upstream Maintenance Policy

> **Status:** ACTIVE (`velox-modernization` Phase 5)  
> **Effective Date:** 2026-12-13

---

## 1. Version Separation & Build Traceability
- Chromium’s upstream engine version resides strictly in `src/chrome/VERSION` and **must match the exact checked-out upstream Chromium tag**. Never increment `PATCH` in `src/chrome/VERSION` for Velox feature changes.
- Velox’s own application version resides in [VELOX_VERSION](file:///d:/Velox/VELOX_VERSION).
- Every build runs `python scripts/generate_build_info.py` before `gn gen` / `autoninja` and sets `use_dummy_lastchange = false` so binaries embed the exact Chromium upstream revision (`build/util/LASTCHANGE`) and Velox outer Git commit.

---

## 2. Upstream Tracking & Rebase SLA
- Run `python scripts/check_chromium_upstream.py --fail-if-behind-milestones 1` on every release cycle and weekly CI check.
- **Regular rebase cadence:** Rebase `*/velox/*` modules and thin hook patches on every new Chrome Stable milestone (every ~4 weeks).
- **Emergency 0-day SLA:** Within **48 hours** of an upstream Chrome Stable security update containing an actively exploited CVE (`CISA KEV` / Google TAG in-the-wild advisory), sync the patched point tag in a parallel checkout, verify, and ship an updated release.
- Never upgrade an active working checkout in place; use `scripts/bootstrap_chromium_migration.ps1` into a sibling directory (`D:\Velox\chromium-<major>`) and run `scripts/audit_m159_api_delta.py` (or milestone equivalent).

---

## 3. Automated Validation Gates Before Release
Every candidate build must pass all of the following on an **isolated** profile before packaging:
1. `python tests/run_tests.py` (0 failures).
2. `python scripts/check_chromium_upstream.py --offline`.
3. `python scripts/validate_runtime_baseline.py` confirming truthful `chrome://version` / `velox://performance`, active Site Isolation, Renderer & GPU sandboxes, and farbling switches.
4. Authenticode verification via `scripts/sign_binaries.py --verify-only` (CA-issued cert required for public releases; dev self-signed certs require explicit `-AllowSelfSignedDevCert` + pinned thumbprint/SHA-256 and `!is_official_build`).

---

## 4. Signed Release & Rollback Procedure
- Package using `dist/package_release.ps1` which emits `schema_version = 2` manifests with RSA-2048 signatures covering **both** `installer` (`VeloxSetup.exe`) and `portable` (`Velox-v<ver>-Portable-x64.zip`), identifying both `velox_version`, `chromium_version`, and `chromium_revision`.
- Keep manifest private keys inside Windows `CurrentUser\My` / HSM (never commit `.pfx`/`.key`/`.pem` to Git or include in ZIP archives).
- **Rollback:**
  1. Do **not** delete old signed manifests from GitHub releases until verified.
  2. If a regression ships, revert `dist/version.json` on `main` to the previous known-good signed manifest + bump `VELOX_VERSION` to release a clean forward fix, or roll back `src/` cleanly via `git -C src checkout -f` + re-applying verified patches.
