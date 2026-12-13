#!/usr/bin/env bash
# ==============================================================================
# VELOX BROWSER - Linux Verified Installer, Updater & Build Helper
# https://github.com/okinamo-o/Velox
# ==============================================================================
set -euo pipefail

CYAN='\033[0;36m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m'

# Exact RSA-2048 SubjectPublicKeyInfo PEM corresponding to
# kVeloxManifestPublicKeyInfoHex in velox_update_policy.h.
VELOX_MANIFEST_PUBLIC_KEY_PEM=$(cat <<'EOF'
-----BEGIN PUBLIC KEY-----
MIIBIjANBgkqhkiG9w0BAQEFAAOCAQ8AMIIBCgKCAQEAv97NAXFLz2hasDgdzhhA
CRrmXWl34agyjgt/9P3A1JWEMC6RgoFuUrRIESKV/QAu2NGdO8dCS2y0Hnu7ZDBw
PIKd6hhWOywZMmUF4vpxir4JlPF8X7Y0WQ5UkOfWQ3NCHO5qrWYbMfTdVloB+9UP
9DHBk8lYle/MD3P35L+JMu1Emvd6ZeJOycuyOY8JUBBBiYmZ8HcyJHQHkdt9LncQ
4iFvaSxQT45Kw3cFNCrunikY28g//pVGD2i1L1CknYLkoT7sg9M9TcoX/g+0iPUd
XwRJiAs0spt/pfVZpMnF7MjbWMt7XSR+iwp4WWy/BhxAe7VXJlSAr4b+ODbPPaVH
hQIDAQAB
-----END PUBLIC KEY-----
EOF
)

require_tools() {
    local missing=()
    for cmd in python3 openssl curl; do
        if ! command -v "$cmd" >/dev/null 2>&1; then
            missing+=("$cmd")
        fi
    done
    if [ "${#missing[@]}" -gt 0 ]; then
        echo -e "${RED}[!] Missing required verification tools: ${missing[*]}${NC}" >&2
        exit 1
    fi
}

# Cryptographically verify a Velox version.json manifest for a target artifact
# ('portable' or 'installer') and print tab-separated verified metadata:
#   velox_version <TAB> chromium_version <TAB> download_url <TAB> sha256
verify_manifest_file() {
    local manifest_path="$1"
    local artifact_type="${2:-portable}"
    require_tools

    local tmp_dir
    tmp_dir=$(mktemp -d)
    trap 'rm -rf "$tmp_dir"' RETURN

    local pub_pem="$tmp_dir/velox_pub.pem"
    local payload_file="$tmp_dir/payload.txt"
    local sig_bin="$tmp_dir/signature.bin"
    printf '%s\n' "$VELOX_MANIFEST_PUBLIC_KEY_PEM" > "$pub_pem"

    local parsed
    parsed=$(python3 - "$manifest_path" "$artifact_type" "$payload_file" "$sig_bin" <<'PY'
import base64
import json
import re
import sys

manifest_path, artifact_type, payload_file, sig_bin = sys.argv[1:5]
with open(manifest_path, "r", encoding="utf-8") as f:
    data = json.load(f)

schema_version = int(data.get("schema_version", 1))
artifact = data.get(artifact_type)
if not isinstance(artifact, dict):
    raise SystemExit(f"SECURITY ERROR: Missing '{artifact_type}' section in manifest.")

download_url = str(artifact.get("download_url", ""))
sha256 = str(artifact.get("sha256", ""))
sig_b64 = str(artifact.get("signature") or (data.get("signature", "") if schema_version < 2 and artifact_type == "installer" else ""))

prefix = "https://github.com/okinamo-o/Velox/releases/download/"
if not download_url.startswith(prefix) or ".." in download_url or any(c in download_url for c in ("@", "\\", "?", "#")) or any(ord(c) <= 0x20 for c in download_url):
    raise SystemExit(f"SECURITY ERROR: Untrusted download URL: {download_url}")
if not re.fullmatch(r"[0-9a-fA-F]{64}", sha256):
    raise SystemExit("SECURITY ERROR: Missing or malformed 64-char SHA-256 hash.")
if len(sig_b64) != 344:
    raise SystemExit("SECURITY ERROR: Missing or invalid RSA-2048 signature.")

if schema_version >= 2:
    velox_ver = str(data.get("velox_version", ""))
    cr_ver = str(data.get("chromium_version", ""))
    if not velox_ver or not cr_ver:
        raise SystemExit("SECURITY ERROR: Manifest v2 missing velox_version or chromium_version.")
    payload = f"v2|{velox_ver}|{cr_ver}|{artifact_type}|{download_url}|{sha256}"
else:
    if artifact_type != "installer":
        raise SystemExit("SECURITY ERROR: Schema v1 manifests do not sign portable artifacts.")
    velox_ver = str(data.get("version", ""))
    cr_ver = velox_ver
    if not velox_ver:
        raise SystemExit("SECURITY ERROR: Manifest missing version.")
    payload = f"{velox_ver}|{download_url}|{sha256}"

sig_bytes = base64.b64decode(sig_b64, validate=True)
if len(sig_bytes) != 256:
    raise SystemExit("SECURITY ERROR: Decoded signature is not 256 bytes.")

with open(payload_file, "wb") as pf:
    pf.write(payload.encode("utf-8"))
with open(sig_bin, "wb") as sf:
    sf.write(sig_bytes)

print(f"{velox_ver}\t{cr_ver}\t{download_url}\t{sha256}")
PY
)

    if ! openssl dgst -sha256 -verify "$pub_pem" -signature "$sig_bin" "$payload_file" >/dev/null 2>&1; then
        echo -e "${RED}[!] SECURITY ERROR: Manifest RSA-2048 signature verification FAILED.${NC}" >&2
        return 1
    fi

    printf '%s\n' "$parsed"
}

verify_and_extract_zip() {
    local zip_path="$1"
    local expected_sha="$2"
    local dest_dir="$3"
    python3 - "$zip_path" "$expected_sha" "$dest_dir" <<'PY'
import hashlib
import os
import sys
import zipfile

zip_path, expected_sha, dest_dir = sys.argv[1:4]
h = hashlib.sha256()
with open(zip_path, "rb") as f:
    for chunk in iter(lambda: f.read(65536), b""):
        h.update(chunk)
actual = h.hexdigest().lower()
if actual != expected_sha.lower():
    raise SystemExit(f"SECURITY ERROR: SHA-256 mismatch! expected={expected_sha} actual={actual}")

real_dest = os.path.realpath(dest_dir)
with zipfile.ZipFile(zip_path, "r") as zf:
    for member in zf.infolist():
        rel = member.filename
        if os.path.isabs(rel) or rel.startswith("/") or ".." in rel.replace("\\", "/").split("/"):
            raise SystemExit(f"SECURITY ERROR: Unsafe archive member path: {rel}")
        out_path = os.path.realpath(os.path.join(real_dest, rel))
        if out_path != real_dest and not out_path.startswith(real_dest + os.sep):
            raise SystemExit(f"SECURITY ERROR: Archive path traversal blocked: {rel}")
    zf.extractall(real_dest)
print(f"Verified SHA-256 ({actual}) and extracted cleanly.")
PY
}

show_menu() {
    echo -e "${CYAN}====================================================${NC}"
    echo -e "${CYAN}          VELOX BROWSER FOR LINUX (VERIFIED)        ${NC}"
    echo -e "${CYAN}====================================================${NC}"
    echo -e "Please select an option:"
    echo -e "  ${GREEN}1)${NC} Install / Update Verified Velox Portable via Wine"
    echo -e "  ${GREEN}2)${NC} Check & Apply Latest Verified Velox Update"
    echo -e "  ${GREEN}3)${NC} Build Native Linux Velox from Source"
    echo -e "  ${GREEN}4)${NC} Create Desktop Launcher (.desktop) for Velox"
    echo -e "  ${GREEN}5)${NC} Exit"
    echo ""
    read -rp "Enter choice [1-5]: " choice
    case "$choice" in
        1) install_wine_runner ;;
        2) update_velox_linux ;;
        3) build_native_linux ;;
        4) create_desktop_entry ;;
        5) exit 0 ;;
        *) echo -e "${RED}Invalid option.${NC}"; exit 1 ;;
    esac
}

install_wine_runner() {
    require_tools
    if ! command -v wine >/dev/null 2>&1; then
        echo -e "${RED}[!] Wine is not installed.${NC}" >&2
        exit 1
    fi

    local install_dir="$HOME/.local/share/velox"
    mkdir -p "$install_dir"

    local work_dir
    work_dir=$(mktemp -d)
    trap 'rm -rf "$work_dir"' RETURN

    local manifest_file="$work_dir/version.json"
    echo -e "${GREEN}[*] Fetching and verifying signed Velox manifest...${NC}"
    curl --proto '=https' --tlsv1.2 -fsSL \
        "https://raw.githubusercontent.com/okinamo-o/Velox/main/dist/version.json?t=$(date +%s)" \
        -o "$manifest_file"

    local verified
    verified=$(verify_manifest_file "$manifest_file" "portable")
    local velox_ver cr_ver download_url expected_sha
    IFS=$'\t' read -r velox_ver cr_ver download_url expected_sha <<<"$verified"

    local archive_path="$work_dir/velox-portable.zip"
    echo -e "${GREEN}[*] Downloading Velox v$velox_ver (Chromium $cr_ver)...${NC}"
    curl --proto '=https' --tlsv1.2 -fsSL "$download_url" -o "$archive_path"

    echo -e "${GREEN}[*] Verifying SHA-256 and extracting safely...${NC}"
    verify_and_extract_zip "$archive_path" "$expected_sha" "$install_dir"
    printf '%s\n' "$velox_ver" > "$install_dir/VERSION"
    printf '%s\n' "$cr_ver" > "$install_dir/CHROMIUM_VERSION"

    cat << 'EOF' > "$install_dir/velox"
#!/usr/bin/env bash
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
export WINEPREFIX="$HOME/.local/share/velox/wineprefix"
APP_DIR="$WINEPREFIX/drive_c/users/$USER/AppData/Local/Velox/Application"
if [ -d "$APP_DIR" ] && [ -f "$APP_DIR/chrome.exe" ]; then
    exec wine "$APP_DIR/chrome.exe" "$@"
elif [ -f "$SCRIPT_DIR/velox.exe" ]; then
    exec wine "$SCRIPT_DIR/velox.exe" "$@"
else
    exec wine "$SCRIPT_DIR/chrome.exe" "$@"
fi
EOF
    chmod +x "$install_dir/velox"
    mkdir -p "$HOME/.local/bin"
    ln -sf "$install_dir/velox" "$HOME/.local/bin/velox"
    create_desktop_entry
    echo -e "${GREEN}[OK] Verified Velox v$velox_ver (Chromium $cr_ver) installed.${NC}"
}

update_velox_linux() {
    local install_dir="$HOME/.local/share/velox"
    local local_ver="none"
    if [ -f "$install_dir/VERSION" ]; then
        local_ver=$(tr -d '[:space:]' < "$install_dir/VERSION")
    fi
    echo -e "${GREEN}[*] Local Velox version: $local_ver${NC}"
    install_wine_runner
}

create_desktop_entry() {
    local desktop_dir="$HOME/.local/share/applications"
    mkdir -p "$desktop_dir"
    local icon_path="$HOME/.local/share/velox/velox.png"
    cat << EOF > "$desktop_dir/velox.desktop"
[Desktop Entry]
Name=Velox Browser
Comment=The Ultra-Fast, Shielded Web Browser
Exec=$HOME/.local/bin/velox %U
Icon=$icon_path
Terminal=false
Type=Application
Categories=Network;WebBrowser;
MimeType=text/html;text/xml;application/xhtml+xml;x-scheme-handler/http;x-scheme-handler/https;
StartupWMClass=velox.exe
EOF
    chmod +x "$desktop_dir/velox.desktop"
}

build_native_linux() {
    echo -e "${CYAN}See docs/build.md and out/TestLinux/args.gn for source build instructions.${NC}"
}

case "${1:-}" in
    --verify-manifest)
        if [ $# -lt 2 ]; then
            echo "Usage: $0 --verify-manifest <manifest_json> [portable|installer]" >&2
            exit 2
        fi
        verify_manifest_file "$2" "${3:-portable}"
        ;;
    --wine|-w)
        install_wine_runner
        ;;
    --update|-u)
        update_velox_linux
        ;;
    --build|-b)
        build_native_linux
        ;;
    *)
        show_menu
        ;;
esac
