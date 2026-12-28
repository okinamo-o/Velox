<div align="center">

<img src="branding/assets/velox_logo_512.png" alt="Velox Browser Logo" width="96" height="96" />

# VELOX BROWSER

### Fast, Light, and Focused — Built on Chromium 159

[![Release](https://img.shields.io/github/v/release/okinamo-o/Velox?color=38bdf8&label=Release&style=for-the-badge)](https://github.com/okinamo-o/Velox/releases)
[![Platform](https://img.shields.io/badge/Platform-Windows%2010%2F11%20x64-1e293b?style=for-the-badge&logo=windows&logoColor=38bdf8)](https://github.com/okinamo-o/Velox/releases)
[![License](https://img.shields.io/badge/License-BSD%203--Clause-0ea5e9?style=for-the-badge)](LICENSE)
[![Engine](https://img.shields.io/badge/Engine-Chromium%20159.0.8154.59-0f172a?style=for-the-badge&logo=googlechrome&logoColor=7dd3fc)](https://chromium.googlesource.com/chromium/src)

<br/>

**Velox** is a custom Chromium 159 desktop browser engineered for speed, low memory usage, and clean focus. It pairs an Obsidian & Midnight glass interface with Spaces (Workspaces), Tab Islands, aggressive memory management, built-in tracking protection, and DuckDuckGo as the default search engine.

[**Download Windows Installer**](https://github.com/okinamo-o/Velox/releases/latest/download/velox_installer.exe) · [**Download Portable ZIP**](https://github.com/okinamo-o/Velox/releases/latest/download/velox-v159.0.8154.59-win-x64-portable.zip) · [**All Releases**](https://github.com/okinamo-o/Velox/releases) · [**Build Status & Docs**](docs/STATUS.md)

</div>

---

## Key Features

| Feature | Description |
| :--- | :--- |
| **Workspaces (Spaces)** | Organize tabs into isolated named Spaces with custom colors, `Ctrl+1/2/3` switching, cross-window transfers, Recently Closed persistence, Saved Tab Group identity, and automatic legacy M134 profile migration. |
| **RAM Optimization Suite** | Space-aware lazy session restore (loads only the active tab on startup), 10-minute inactive Space auto-unload with manual right-click unload options, disabled preloading and spare renderer overhead, and 4-tab process sharing. |
| **Native Shield & Privacy** | Network-level content blocking, per-session domain-keyed fingerprint farbling, reporting disabled, and DuckDuckGo pre-populated as the default search provider via a durable C++ override. |
| **Tab Islands & Split View** | Frosted-glass color-coded tab groups, Split View pane preservation across windows and restarts, and high-contrast active tab highlighting tailored to the Obsidian & Midnight palette. |
| **Obsidian Glass Dashboard** | Redesigned `chrome://newtab` with a dusk dunes backdrop, vector emblem, permanent drag-snap clock, customizable glass widgets, scratchpad, focus tasks, and instant cached rendering. |
| **Super-PiP Controls** | Enhanced video Picture-in-Picture with conservative 1,500 ms seek fallback when sites ignore relative or absolute MediaSession seek requests. |
| **Zero Background Clutter** | Closing Velox exits cleanly with no lingering background processes or tray daemons, while keeping Google sign-in sessions intact across restarts. |
| **Signed Update Verification** | In-browser update checks enforce pinned RSA-2048 manifest signatures, SHA-256 artifact verification, and Authenticode certificate checks before staging updates. |

---

## Download & Install

### Windows (10 / 11, 64-bit)

#### Option 1 — Standalone Installer (Recommended)
Download and run the latest installer:
- **[velox_installer.exe](https://github.com/okinamo-o/Velox/releases/latest/download/velox_installer.exe)**

#### Option 2 — Portable Edition (No Install)
Download, extract anywhere (including USB storage), and run `velox.exe` / `chrome.exe`:
- **[velox-v159.0.8154.59-win-x64-portable.zip](https://github.com/okinamo-o/Velox/releases/latest/download/velox-v159.0.8154.59-win-x64-portable.zip)**

#### Option 3 — Windows Package Manager (`winget`)
```powershell
winget install Velox.VeloxBrowser
```

---

## Checksums & Release Verification

Every release publishes `SHA256SUMS.txt`, `SHA512SUMS.txt`, and `version.json` alongside the installer and portable archive in [GitHub Releases](https://github.com/okinamo-o/Velox/releases).

```powershell
Get-FileHash .\velox_installer.exe -Algorithm SHA256
```

---

## Repository Structure

```text
Velox/
├── branding/                  # Official Velox app icons (1:1 square Win32 ICO & 512px PNG)
├── build/                     # M159 Path A, M159 release, and legacy M134 GN args
├── dist/                      # Legacy v1/v2 release manifest & packaging helpers
├── docs/                      # Engineering status, Windows 10 M159 notes, and policy docs
├── scripts/
│   ├── velox_target.py        # Single source of truth for M159 (default) / M134 targets
│   ├── enter_m159_path_a_env.ps1 # Session-scoped VS 2022 + Win11 SDK 10.0.28000 env setup
│   ├── build_installer.py     # Builds mini_installer and stages velox_installer.exe
│   ├── package_release.py     # Packages portable ZIP, updates version.json & checksums
│   ├── check_update.py        # RSA-2048 signed manifest & SHA-256 updater CLI
│   └── sign_binaries.py       # Authenticode signing and strict certificate verification
├── tests/                     # Port integrity, security, overlay, and maintenance suites
├── VELOX_VERSION              # Velox product & upstream Chromium version metadata
├── LICENSE                    # BSD 3-Clause License
└── README.md                  # Project documentation
```

---

## Building From Source (Windows M159 Path A)

### Prerequisites
- Visual Studio 2022 Build Tools (`VC143` + ATL/MFC)
- Windows 11 SDK `10.0.28000.0` + Debugging Tools
- Google `depot_tools` in `D:\depot_tools`
- Chromium `159.0.8154.59` checkout at `D:\Velox\chromium-159\src`

### Build Chrome, Installer & Release Artifacts

```powershell
# 1. Enter the session-scoped M159 Path A build environment
. D:\Velox\scripts\enter_m159_path_a_env.ps1

# 2. Build Chrome (single-job RAM-safe invocation for 16 GB hosts)
Set-Location D:\Velox\chromium-159\src
autoninja -C out/PathA -j 1 chrome

# 3. Build mini_installer & stage velox_installer.exe
python D:\Velox\scripts\build_installer.py

# 4. Package portable ZIP, checksums, and version.json into D:\Velox\releases\
python D:\Velox\scripts\package_release.py --portable
```

### Verification Tests

```powershell
Set-Location D:\Velox
python -m unittest discover -s tests -p "test_m159_port_integrity.py" -v
python -m unittest discover -s tests -p "test_phase1_security.py" -v
python -m unittest discover -s tests -p "test_phase2_overlay.py" -v
python -m unittest discover -s tests -p "test_phase5_maintenance.py" -v
```

For legacy M134 rollback builds, pass `--target m134` or set `VELOX_TARGET=m134`.

---

## License & Acknowledgements

- **Velox Browser** is open-source under the [BSD 3-Clause License](LICENSE).
- Chromium is a trademark of Google LLC. Velox is an independent open-source fork.
