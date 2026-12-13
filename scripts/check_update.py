#!/usr/bin/env python3
"""
VELOX Remote Auto-Updater Tool

Checks for browser updates via signed Velox version.json manifests,
verifies RSA-2048 manifest signatures + SHA-256 + Authenticode before
executing updates.
"""

import argparse
import base64
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import urllib.request
from pathlib import Path

DEFAULT_MANIFEST_URL = (
    "https://raw.githubusercontent.com/okinamo-o/Velox/main/dist/version.json"
)
LOCAL_FALLBACK_MANIFEST = (
    Path(__file__).resolve().parent.parent / "dist" / "version.json"
)
TRUSTED_DOWNLOAD_PREFIX = (
    "https://github.com/okinamo-o/Velox/releases/download/"
)

# Exact DER SPKI hex matching kVeloxManifestPublicKeyInfoHex in velox_update_policy.h.
VELOX_MANIFEST_PUBLIC_KEY_DER_HEX = (
    "30820122300D06092A864886F70D01010105000382010F003082010A0282010100"
    "BFDECD01714BCF685AB0381DCE1840091AE65D6977E1A8328E0B7FF4FDC0D4958"
    "4302E9182816E52B448112295FD002ED8D19D3BC7424B6CB41E7BBB6430703C82"
    "9DEA18563B2C19326505E2FA718ABE0994F17C5FB634590E5490E7D64373421CEE6"
    "AAD661B31F4DD565A01FBD50FF431C193C95895EFCC0F73F7E4BF8932ED449AF77"
    "A65E24EC9CBB2398F09501041898999F0773224740791DB7D2E7710E2216F692C5"
    "04F8E4AC37705342AEE9E2918DBC83FFE95460F68B52F50A49D82E4A13EEC83D33"
    "D4DCA17FE0FB488F51D5F0449880B34B29B7FA5F559A4C9C5ECC8DB58CB7B5D247"
    "E8B0A78596CBF061C407BB557265480AF86FE3836CF3DA547850203010001"
)


def parse_kv_file(path: Path) -> dict[str, str]:
    data: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        s = line.strip()
        if s and not s.startswith("#") and "=" in s:
            k, v = s.split("=", 1)
            data[k.strip()] = v.strip()
    return data


def get_installed_version():
    """Returns currently installed Velox product version (from VELOX_VERSION)."""
    vv_path = Path(__file__).resolve().parent.parent / "VELOX_VERSION"
    if vv_path.exists():
        kv = parse_kv_file(vv_path)
        return f"{kv.get('VELOX_MAJOR', '0')}.{kv.get('VELOX_MINOR', '11')}.{kv.get('VELOX_PATCH', '0')}"
    return "0.11.0"


def compare_versions(v1_str, v2_str):
    """Compares two dot-separated version strings (-1 if v1 < v2, 0 if equal, 1 if v1 > v2)."""
    v1_parts = [int(p) for p in v1_str.strip().split(".") if p.isdigit()]
    v2_parts = [int(p) for p in v2_str.strip().split(".") if p.isdigit()]
    max_len = max(len(v1_parts), len(v2_parts))
    v1_parts += [0] * (max_len - len(v1_parts))
    v2_parts += [0] * (max_len - len(v2_parts))
    if v1_parts < v2_parts:
        return -1
    if v1_parts > v2_parts:
        return 1
    return 0


def is_trusted_download_url(url: str) -> bool:
    return (
        isinstance(url, str)
        and url.startswith(TRUSTED_DOWNLOAD_PREFIX)
        and ".." not in url
        and not any(c in url for c in ("@", "\\", "?", "#"))
        and not any(ord(c) <= 0x20 for c in url)
    )


def _extract_rsa_modulus_exponent_from_spki(spki_der: bytes) -> tuple[bytes, bytes]:
    """Minimal DER parser extracting unsigned RSA (modulus, exponent) from SPKI."""
    def read_tlv(buf: bytes, offset: int):
        tag = buf[offset]
        offset += 1
        length = buf[offset]
        offset += 1
        if length & 0x80:
            n_bytes = length & 0x7F
            length = int.from_bytes(buf[offset : offset + n_bytes], "big")
            offset += n_bytes
        return tag, buf[offset : offset + length], offset + length

    _, top_seq, _ = read_tlv(spki_der, 0)
    _, _, alg_end = read_tlv(top_seq, 0)
    _, bit_str, _ = read_tlv(top_seq, alg_end)
    # Leading byte of BIT STRING is unused-bits count (0x00).
    _, rsa_seq, _ = read_tlv(bit_str[1:], 0)
    _, mod_bytes, mod_end = read_tlv(rsa_seq, 0)
    _, exp_bytes, _ = read_tlv(rsa_seq, mod_end)
    return mod_bytes.lstrip(b"\x00"), exp_bytes.lstrip(b"\x00")


def verify_manifest_rsa_signature(payload: str, signature_b64: str) -> bool:
    """Verifies PKCS#1 v1.5 SHA-256 signature against pinned RSA-2048 SPKI key."""
    if not signature_b64 or len(signature_b64) != 344:
        return False
    try:
        sig_bytes = base64.b64decode(signature_b64, validate=True)
    except Exception:
        return False
    if len(sig_bytes) != 256:
        return False

    spki_der = bytes.fromhex(VELOX_MANIFEST_PUBLIC_KEY_DER_HEX)
    payload_bytes = payload.encode("utf-8")

    # On Windows, use RSACryptoServiceProvider.FromXmlString so Windows PowerShell 5.1
    # (.NET Framework 4.8) works without requiring .NET Core ImportSubjectPublicKeyInfo.
    if os.name == "nt":
        mod_bytes, exp_bytes = _extract_rsa_modulus_exponent_from_spki(spki_der)
        xml_key = (
            "<RSAKeyValue>"
            f"<Modulus>{base64.b64encode(mod_bytes).decode('ascii')}</Modulus>"
            f"<Exponent>{base64.b64encode(exp_bytes).decode('ascii')}</Exponent>"
            "</RSAKeyValue>"
        )
        ps = (
            "$xml = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String('"
            + base64.b64encode(xml_key.encode("utf-8")).decode("ascii")
            + "')); "
            "$payload = [Convert]::FromBase64String('"
            + base64.b64encode(payload_bytes).decode("ascii")
            + "'); "
            "$sig = [Convert]::FromBase64String('"
            + base64.b64encode(sig_bytes).decode("ascii")
            + "'); "
            "$rsa = New-Object System.Security.Cryptography.RSACryptoServiceProvider; "
            "$rsa.FromXmlString($xml); "
            "$sha256 = [System.Security.Cryptography.SHA256]::Create(); "
            "$ok = $rsa.VerifyData($payload, $sha256, $sig); "
            "if ($ok) { exit 0 } else { exit 1 }"
        )
        res = subprocess.run(
            ["powershell", "-NoProfile", "-Command", ps],
            capture_output=True,
            text=True,
        )
        return res.returncode == 0

    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        pub_pem = tmp_path / "pub.pem"
        payload_f = tmp_path / "payload.bin"
        sig_f = tmp_path / "sig.bin"
        b64 = base64.b64encode(spki_der).decode("ascii")
        lines = [b64[i : i + 64] for i in range(0, len(b64), 64)]
        pub_pem.write_text(
            "-----BEGIN PUBLIC KEY-----\n"
            + "\n".join(lines)
            + "\n-----END PUBLIC KEY-----\n",
            encoding="ascii",
        )
        payload_f.write_bytes(payload_bytes)
        sig_f.write_bytes(sig_bytes)
        res = subprocess.run(
            [
                "openssl",
                "dgst",
                "-sha256",
                "-verify",
                str(pub_pem),
                "-signature",
                str(sig_f),
                str(payload_f),
            ],
            capture_output=True,
        )
        return res.returncode == 0


def fetch_manifest(manifest_source):
    if os.path.exists(manifest_source):
        with open(manifest_source, "r", encoding="utf-8") as f:
            return json.load(f)

    req = urllib.request.Request(
        manifest_source, headers={"User-Agent": "VELOX-AutoUpdater/2.0"}
    )
    with urllib.request.urlopen(req, timeout=10) as resp:
        return json.loads(resp.read().decode("utf-8"))


def verify_file_sha256(filepath, expected_sha256):
    hasher = hashlib.sha256()
    with open(filepath, "rb") as f:
        while chunk := f.read(65536):
            hasher.update(chunk)
    actual_hash = hasher.hexdigest().lower()
    return actual_hash == expected_sha256.lower(), actual_hash


def download_installer(url, target_path, expected_sha256):
    if not expected_sha256 or len(str(expected_sha256).strip()) != 64:
        print(
            "SECURITY ERROR: Remote manifest is missing a valid 64-character SHA-256 hash. Aborting."
        )
        return False

    if not is_trusted_download_url(url):
        print(f"SECURITY ERROR: Untrusted installer download URL: {url}")
        return False

    target_path = Path(target_path)
    target_path.parent.mkdir(parents=True, exist_ok=True)
    urllib.request.urlretrieve(url, target_path)

    valid, actual_hash = verify_file_sha256(target_path, expected_sha256)
    if not valid:
        print(
            f"SECURITY ERROR: SHA-256 mismatch! Expected: {expected_sha256}, Got: {actual_hash}"
        )
        target_path.unlink(missing_ok=True)
        return False
    return True


def install_update(
    installer_path, silent=True, allow_unsigned=False, expected_publisher="VELOX"
):
    installer_path = Path(installer_path).resolve()
    if not installer_path.exists():
        return False

    if not allow_unsigned:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import sign_binaries

        is_signed, sig_msg = sign_binaries.verify_signature(
            installer_path, expected_publisher=expected_publisher
        )
        if not is_signed:
            print(f"SECURITY ERROR: {sig_msg}")
            return False

    args = [str(installer_path)]
    if silent:
        args.extend(["--silent", "--do-not-launch-chrome"])
    try:
        proc = subprocess.run(args, check=True)
        return proc.returncode == 0
    except subprocess.CalledProcessError:
        return False


def main():
    parser = argparse.ArgumentParser(description="VELOX Browser Remote Auto-Updater")
    parser.add_argument("--manifest-url", default=None)
    parser.add_argument("--check-only", action="store_true")
    parser.add_argument("--download", action="store_true")
    parser.add_argument("--install", action="store_true")
    parser.add_argument("--allow-unsigned", action="store_true")
    parser.add_argument("--allow-unsigned-manifest", action="store_true")
    parser.add_argument("--expected-publisher", default="VELOX")
    parser.add_argument("--output-dir", default=None)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()

    installed_version = get_installed_version()
    manifest_src = args.manifest_url or (
        str(LOCAL_FALLBACK_MANIFEST)
        if LOCAL_FALLBACK_MANIFEST.exists()
        else DEFAULT_MANIFEST_URL
    )

    result = {
        "installed_version": installed_version,
        "latest_version": None,
        "update_available": False,
        "status": "CHECKING",
        "error": None,
    }

    try:
        manifest = fetch_manifest(manifest_src)
        schema_version = int(manifest.get("schema_version", 1))
        if schema_version >= 2:
            latest_version = manifest.get("velox_version", "")
            cr_version = manifest.get("chromium_version", "")
            installer = manifest.get("installer", {})
            dl_url = installer.get("download_url", "")
            sha256_hash = installer.get("sha256", "")
            sig = installer.get("signature", "")
            payload = f"v2|{latest_version}|{cr_version}|installer|{dl_url}|{sha256_hash}"
        else:
            latest_version = manifest.get("version", "")
            installer = manifest.get("installer") or manifest.get("platforms", {}).get(
                "win_x64", {}
            )
            dl_url = installer.get("download_url") or installer.get("installer_url", "")
            sha256_hash = installer.get("sha256", "")
            sig = installer.get("signature") or manifest.get("signature", "")
            payload = f"{latest_version}|{dl_url}|{sha256_hash}"

        result["latest_version"] = latest_version
        if not args.allow_unsigned_manifest and not verify_manifest_rsa_signature(
            payload, sig
        ):
            result["status"] = "ERROR"
            result["error"] = "Manifest RSA-2048 signature verification failed"
        elif not sha256_hash or len(str(sha256_hash).strip()) != 64:
            result["status"] = "ERROR"
            result["error"] = "Manifest security failure: missing SHA-256"
        elif compare_versions(installed_version, latest_version) < 0:
            result["update_available"] = True
            result["status"] = "UPDATE_AVAILABLE"
            result["installer_url"] = dl_url
            result["sha256"] = sha256_hash
        else:
            result["status"] = "UP_TO_DATE"
    except Exception as e:
        result["status"] = "ERROR"
        result["error"] = str(e)

    if args.json:
        print(json.dumps(result, indent=2))
        return 0 if result["status"] != "ERROR" else 1

    print(f"Installed Version: {result['installed_version']}")
    print(f"Latest Version:    {result['latest_version'] or 'Unknown'}")
    print(f"Status:            {result['status']}")
    if result.get("error"):
        print(f"Check failed: {result['error']}")
        return 1

    if result["update_available"] and (args.download or args.install):
        out_dir = Path(args.output_dir or (Path.home() / "Downloads"))
        out_file = out_dir / "VeloxSetup.exe"
        if not download_installer(
            result["installer_url"], out_file, result.get("sha256")
        ):
            return 1
        if args.install:
            return (
                0
                if install_update(
                    out_file,
                    silent=True,
                    allow_unsigned=args.allow_unsigned,
                    expected_publisher=args.expected_publisher,
                )
                else 1
            )
    return 0


if __name__ == "__main__":
    sys.exit(main())
