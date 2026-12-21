# Windows 10 Pro Build & Runtime Compatibility Assessment for Chromium 159

**Target Baseline:** `D:\Velox\chromium-159\src` (`159.0.8154.59`)  
**Assessment Scope:** Source-level and toolchain verification only (no SDK installation, no `gn gen`, and no compilation performed).

---

## 1. Local Machine Inventory

Directly observed on the development host:

- **Operating System:** `Microsoft Windows 10 Pro`, Version `10.0.19045`, Build `19045` (`22H2`), `64-bit`
- **System UCRT:** `C:\Windows\System32\ucrtbase.dll` (`FileVersion: 10.0.19041.7940 (WinBuild.160101.0800)`)
- **Visual Studio:** `Visual Studio Build Tools 2022` (`installationVersion: 17.14.37710.0`)
  - Install path: `C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools`
  - MSVC toolset: `14.44.35207` (`VC143`)
  - `ATLMFC`: `True`
  - `REDIST`: `x64`
  - `DIA SDK`: `True` (`C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools\DIA SDK\bin\amd64\msdia140.dll`)
- **Installed Windows SDKs (`Windows Kits\10\Include`):** `10.0.22621.0` only (`10.0.28000.0` is **not** installed)
- **Installed Windows SDK Debugging Tools:** `C:\Program Files (x86)\Windows Kits\10\Debuggers\x64\dbghelp.dll` (`FileVersion: 10.0.22621.5040 (WinBuild.160101.0800)`, which is `< 10.0.26100.3323`); `cdb.exe` is absent.

---

## 2. Build-Host Compatibility (Windows 10 Pro)

1. **Official Chromium Windows Build Requirements** ([docs/windows_build_instructions.md](file:///D:/Velox/chromium-159/src/docs/windows_build_instructions.md#L15-L20)):
   - Requires `* An x86-64 machine with at least 8GB of RAM. More than 16GB is highly recommended.`
   - Requires `* Windows 10 or newer.`
   - Does **not** require Windows 11 as the host OS.
2. **Toolchain Scripts** ([build/vs_toolchain.py](file:///D:/Velox/chromium-159/src/build/vs_toolchain.py#L55-L115), [build/toolchain/win/setup_toolchain.py](file:///D:/Velox/chromium-159/src/build/toolchain/win/setup_toolchain.py#L24)):
   - `_HostIsWindows()` checks `sys.platform in ('win32', 'cygwin')` with no Windows 11 host OS check.
   - `setup_toolchain.py` sets `SDK_VERSION = '10.0.28000.0'` and inspects local SDK/VS directories with no Windows 11 host OS check.
3. **Visual Studio Caveat (VS 2022 vs VS 2026):**
   - [docs/windows_build_instructions.md](file:///D:/Velox/chromium-159/src/docs/windows_build_instructions.md#L26-L27) states `Chromium requires Visual Studio 2026 (>=18.0.0) to build.` (workloads `Microsoft.VisualStudio.Workload.NativeDesktop`, `Microsoft.VisualStudio.Component.VC.ATLMFC`, `--includeRecommended`).
   - However, [build/vs_toolchain.py](file:///D:/Velox/chromium-159/src/build/vs_toolchain.py#L69-L85) still lists `MSVS_VERSIONS` `2026 ('18.0')`, `2022 ('17.0')`, `2019 ('16.0')`, `2017 ('15.0')`, and `MSVC_TOOLSET_VERSION` `'2026': 'VC145', '2022': 'VC143'`.
   - Chromium compiles with bundled `clang-cl` using the MSVC CRT/STL headers and DIA SDK (`msdia140.dll`), so local VS Build Tools 2022 (`17.14.37710.0`, `VC143`, `ATLMFC`, `msdia140.dll`) may suffice once the `10.0.28000` SDK is present, though if Clang flags a VS 2022 STL header incompatibility during compilation, installing Visual Studio 2026 Build Tools would be needed (unrelated to Windows 10 vs 11).
4. **Windows Driver Kit (WDK):**
   - [build/config/win/visual_studio_version.gni](file:///D:/Velox/chromium-159/src/build/config/win/visual_studio_version.gni#L16-L34) sets `wdk_path = ""`, and [build/vs_toolchain.py](file:///D:/Velox/chromium-159/src/build/vs_toolchain.py#L704-L727) reads `WDK_DIR` from environment only optionally. No WDK installation is required.

---

## 3. Windows 11 SDK `10.0.28000.0` & Exact Required Components

1. **Can Windows 11 SDK `10.0.28000` be installed and used on Windows 10 Pro?**
   - **Yes.** Official Microsoft documentation for Windows SDK `10.0.28000` (`developer.microsoft.com`) lists supported host operating systems starting at `Windows 10, version 1507 or higher (Home, Pro, Education, and Enterprise)` alongside Windows 11 21H2+. The "Windows 11 SDK" branding refers to the latest target API headers, not a host OS restriction.
2. **Exact SDK & Debugger Requirements in Chromium 159:**
   - [build/vs_toolchain.py](file:///D:/Velox/chromium-159/src/build/vs_toolchain.py#L63) and [build/toolchain/win/setup_toolchain.py](file:///D:/Velox/chromium-159/src/build/toolchain/win/setup_toolchain.py#L24): `SDK_VERSION = '10.0.28000.0'`.
   - [base/win/windows_version.cc](file:///D:/Velox/chromium-159/src/base/win/windows_version.cc#L30-L32): enforces `#if !defined(NTDDI_WIN11_BR)` -> `#error Windows 10.0.28000.0 SDK or higher required.`
   - [build/vs_toolchain.py](file:///D:/Velox/chromium-159/src/build/vs_toolchain.py#L704-L727): `SDKIncludesIDCompositionDevice4()` requires an SDK version `> 22621`.
   - [docs/windows_build_instructions.md](file:///D:/Velox/chromium-159/src/docs/windows_build_instructions.md#L54-L60) & [build/vs_toolchain.py](file:///D:/Velox/chromium-159/src/build/vs_toolchain.py#L492-L533):
     - **Windows 11 SDK version `10.0.28000.x`** (documented upstream as `10.0.28000.2270`, installed into `Windows Kits\10\...\10.0.28000.0\`) with **Windows SDK for Desktop C++ x64 Apps** (headers, libs, UCRT, metadata).
     - **Debugging Tools for Windows** (`>= 10.0.26100.3323`, e.g. from the `10.0.28000` SDK installer) providing updated `dbghelp.dll` (and `cdb.exe`) required by Chromium's `> 4 GiB` large-page PDB support.
   - `msdia140.dll` is already present in VS 2022 (`C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools\DIA SDK\bin\amd64\msdia140.dll`).

---

## 4. Runtime Compatibility on Windows 10 Pro

Compile-time SDK header selection does **not** raise the minimum runtime OS requirement:

1. **Compile-Time Macros** ([build/config/win/BUILD.gn](file:///D:/Velox/chromium-159/src/build/config/win/BUILD.gn#L302-L316)):
   - Explicitly comments `# Chromium only supports Windowes 10+.`
   - Defines `NTDDI_VERSION=NTDDI_WIN11_BR` (exposing newer SDK structs/enums at compile time) **while pinning** `_WIN32_WINNT=0x0A00` and `WINVER=0x0A00` (Windows 10 API baseline).
2. **OS Version Detection** ([base/win/windows_version.cc](file:///D:/Velox/chromium-159/src/base/win/windows_version.cc#L412-L451)):
   - Explicitly maps Windows 10 builds from `>= 19045` (`Version::WIN10_22H2`) down through `Version::WIN10`.
3. **Runtime API Guards:**
   - Windows 11-specific OS features are guarded dynamically via `base::win::GetVersion()` checks (e.g., `base/win/win_util.cc`, `base/win/default_apps_util.cc` comparing `>= Version::WIN11` / `< Version::WIN11_22H2`).
4. **Installer & Obsolete OS Checks:**
   - [chrome/installer/util/install_util.cc](file:///D:/Velox/chromium-159/src/chrome/installer/util/install_util.cc#L248-L253) and [chrome/installer/setup/setup_main.cc](file:///D:/Velox/chromium-159/src/chrome/installer/setup/setup_main.cc#L1602-L1610): `InstallUtil::IsOSSupported()` returns `base::win::GetVersion() >= base::win::Version::WIN10` (`"Chrome only supports Windows 10 or later."`).
   - [chrome/browser/obsolete_system/obsolete_system_win.cc](file:///D:/Velox/chromium-159/src/chrome/browser/obsolete_system/obsolete_system_win.cc#L25-L35): `IsObsoleteOsVersion()` returns `GetRealOSVersion() < base::win::Version::WIN10`, meaning Windows 10 is still treated as a supported OS in M159.
5. **SDK `d3dcompiler_47.dll` Packaging Note** ([docs/windows_build_instructions.md](file:///D:/Velox/chromium-159/src/docs/windows_build_instructions.md#L67-L75)):
   - The upstream doc warning regarding `d3dcompiler_47.dll` / `__CxxFrameHandler4` applies only to Windows 10 version `1909 or earlier`. This host runs `22H2` (Build `19045`).

---

## 5. Final Verdicts

### Verdict 1: Can Chromium 159 be compiled on this Windows 10 Pro machine?
**Yes** — once **Windows 11 SDK `10.0.28000` (e.g. `10.0.28000.2270`, Desktop C++ x64 Apps + Debugging Tools for Windows `>= 10.0.26100.3323`)** is installed. Windows 10 Pro `22H2` meets Chromium's `"Windows 10 or newer"` host requirement and SDK `10.0.28000` installation requirements. *(Caveat: upstream docs specify VS 2026 `>= 18.0.0`, while `vs_toolchain.py` still defines VS 2022 `VC143`; local VS 2022 `17.14.37710.0` is untested against M159 until authorized to run `gn gen` and compile.)*

### Verdict 2: Can the resulting Velox browser run on Windows 10 Pro?
**Yes (by source verification; runtime-untested until compiled)** — M159 pins `_WIN32_WINNT=0x0A00` / `WINVER=0x0A00`, guards post-Win10 OS APIs via `base::win::GetVersion()`, maps `Build 19045` as `WIN10_22H2`, and treats Windows 10 (`>= Version::WIN10`) as supported in both installer and obsolete-OS checks.

### Verdict 3: Is upgrading to Windows 11 genuinely necessary?
**No.** Upgrading the operating system to Windows 11 is not required to install SDK `10.0.28000`, build Chromium 159, or run the compiled Velox browser.

---

## 6. Exact SDK Components Needed Before Compilation

When authorized by the user:
1. **Windows 11 SDK `10.0.28000` (`10.0.28000.2270` or serviced `10.0.28000.x` in the `10.0.28000.0` kit path):**
   - `Windows SDK for Desktop C++ x64 Apps` (includes headers, libraries, UCRT, Windows App Certification Kit metadata if selected)
   - `Debugging Tools for Windows` (`>= 10.0.26100.3323`, providing updated `dbghelp.dll` and `cdb.exe`)
2. **Not needed:** Windows 11 OS upgrade, Windows Driver Kit (WDK), or uninstalling VS 2022 (unless VS 2026 Build Tools proves necessary after running `gn gen` / compile).
