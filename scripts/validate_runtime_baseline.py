#!/usr/bin/env python3
"""
Phase 4A Live Runtime Security, Privacy & Baseline Telemetry Harness.

Spawns the freshly built src/out/Default/chrome.exe with a fresh disposable
profile in scratch/, queries CDP (/json/version, /json/list, Runtime.evaluate
over WebSocket), inspects ONLY the spawned PID tree's process mitigations and
working set memory, and cleanly tears down only its own PID tree.
"""

import argparse
import base64
import hashlib
import json
import os
import shutil
import socket
import struct
import subprocess
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path


def cdp_eval(ws_url: str, expression: str, timeout: float = 8.0) -> str:
    parsed = urllib.parse.urlparse(ws_url)
    host = parsed.hostname or "127.0.0.1"
    port = parsed.port or 9229
    path = parsed.path or "/"

    sock = socket.create_connection((host, port), timeout=timeout)
    try:
        key = base64.b64encode(os.urandom(16)).decode("ascii")
        req = (
            f"GET {path} HTTP/1.1\r\n"
            f"Host: {host}:{port}\r\n"
            "Upgrade: websocket\r\n"
            "Connection: Upgrade\r\n"
            f"Sec-WebSocket-Key: {key}\r\n"
            "Sec-WebSocket-Version: 13\r\n\r\n"
        )
        sock.sendall(req.encode("ascii"))
        buf = b""
        while b"\r\n\r\n" not in buf:
            chunk = sock.recv(4096)
            if not chunk:
                raise RuntimeError("WebSocket handshake closed")
            buf += chunk

        def send_text(msg: str) -> None:
            data = msg.encode("utf-8")
            mask = os.urandom(4)
            header = bytearray([0x81])
            n = len(data)
            if n < 126:
                header.append(0x80 | n)
            elif n < 65536:
                header.append(0x80 | 126)
                header.extend(struct.pack("!H", n))
            else:
                header.append(0x80 | 127)
                header.extend(struct.pack("!Q", n))
            header.extend(mask)
            masked = bytes(b ^ mask[i % 4] for i, b in enumerate(data))
            sock.sendall(bytes(header) + masked)

        def recv_exact(n: int) -> bytes:
            out = bytearray()
            while len(out) < n:
                chunk = sock.recv(n - len(out))
                if not chunk:
                    raise RuntimeError("Unexpected EOF on WebSocket")
                out.extend(chunk)
            return bytes(out)

        def recv_text() -> str:
            b1, b2 = recv_exact(2)
            length = b2 & 0x7F
            if length == 126:
                length = struct.unpack("!H", recv_exact(2))[0]
            elif length == 127:
                length = struct.unpack("!Q", recv_exact(8))[0]
            if b2 & 0x80:
                _ = recv_exact(4)
            payload = recv_exact(length)
            return payload.decode("utf-8", errors="replace")

        send_text(
            json.dumps(
                {
                    "id": 1,
                    "method": "Runtime.evaluate",
                    "params": {"expression": expression, "returnByValue": True},
                }
            )
        )
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            resp = json.loads(recv_text())
            if resp.get("id") == 1:
                result = resp.get("result", {}).get("result", {})
                return str(result.get("value", ""))
        raise TimeoutError("Timed out waiting for CDP Runtime.evaluate")
    finally:
        sock.close()


def inspect_pid_tree(root_pid: int) -> list[dict]:
    ps = f"""
$rootPid = {root_pid}
$all = Get-CimInstance Win32_Process | Select-Object ProcessId, ParentProcessId, Name, CommandLine, WorkingSetSize
$byParent = @{{}}
foreach ($p in $all) {{
  $ppid = [int]$p.ParentProcessId
  if (-not $byParent.ContainsKey($ppid)) {{ $byParent[$ppid] = @() }}
  $byParent[$ppid] += $p
}}
$tree = @()
$queue = New-Object System.Collections.Queue
$seen = New-Object System.Collections.Generic.HashSet[int]
foreach ($p in $all) {{
  if ([int]$p.ProcessId -eq $rootPid) {{
    $queue.Enqueue($p)
    [void]$seen.Add([int]$p.ProcessId)
  }}
}}
while ($queue.Count -gt 0) {{
  $cur = $queue.Dequeue()
  $tree += $cur
  $cid = [int]$cur.ProcessId
  if ($byParent.ContainsKey($cid)) {{
    foreach ($child in $byParent[$cid]) {{
      $cpid = [int]$child.ProcessId
      if (-not $seen.Contains($cpid)) {{
        [void]$seen.Add($cpid)
        $queue.Enqueue($child)
      }}
    }}
  }}
}}
$out = foreach ($p in $tree) {{
  $mit = $null
  try {{
    $m = Get-ProcessMitigation -Id $p.ProcessId -ErrorAction Stop
    $mit = @{{
      dep = [bool]$m.Dep.Enable
      aslr_bottom_up = [bool]$m.Aslr.BottomUp
      cfg = [bool]$m.CFG.Enable
    }}
  }} catch {{}}
  [ordered]@{{
    pid = [int]$p.ProcessId
    ppid = [int]$p.ParentProcessId
    name = $p.Name
    ws_mb = [math]::Round(($p.WorkingSetSize / 1MB), 1)
    cmd = [string]$p.CommandLine
    mitigations = $mit
  }}
}}
$out | ConvertTo-Json -Depth 4
"""
    res = subprocess.run(
        ["powershell", "-NoProfile", "-Command", ps],
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    if res.returncode != 0 or not res.stdout.strip():
        return []
    parsed = json.loads(res.stdout)
    return parsed if isinstance(parsed, list) else [parsed]


def main() -> int:
    from velox_target import add_target_argument, resolve_target

    parser = argparse.ArgumentParser(description="Validate live Velox runtime baseline")
    add_target_argument(parser)
    parser.add_argument(
        "--chrome-exe",
        default=None,
        help="Path to chrome.exe binary (defaults to resolved target out_dir/chrome.exe)",
    )
    parser.add_argument(
        "--port", type=int, default=9231, help="Remote debugging port"
    )
    parser.add_argument(
        "--json-out",
        default=None,
        help="Optional output JSON report path",
    )
    args = parser.parse_args()

    target = resolve_target(args.target)
    chrome_exe = Path(args.chrome_exe) if args.chrome_exe else target.chrome_exe
    if not chrome_exe.exists():
        print(f"ERROR: Binary not found: {chrome_exe}")
        return 1

    profile_dir = (
        Path(os.environ.get("TEMP", r"d:\Velox\scratch"))
        / f"velox_phase4_profile_{os.getpid()}"
    )
    shutil.rmtree(profile_dir, ignore_errors=True)
    profile_dir.mkdir(parents=True, exist_ok=True)

    urls = [
        "chrome://version",
        "velox://performance",
        "velox://media",
        "chrome://sandbox",
        "about:blank",
    ]
    cmd = [
        str(chrome_exe),
        f"--user-data-dir={profile_dir}",
        f"--remote-debugging-port={args.port}",
        "--no-first-run",
        "--no-default-browser-check",
        "--window-size=1280,800",
        *urls,
    ]

    report: dict = {"chrome_exe": str(chrome_exe), "urls": urls}
    t0 = time.monotonic()
    proc = subprocess.Popen(
        cmd,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        version_info = None
        deadline = time.monotonic() + 25.0
        while time.monotonic() < deadline:
            try:
                with urllib.request.urlopen(
                    f"http://127.0.0.1:{args.port}/json/version", timeout=1.5
                ) as resp:
                    version_info = json.loads(resp.read().decode("utf-8"))
                    break
            except Exception:
                time.sleep(0.15)
        cdp_ready_ms = round((time.monotonic() - t0) * 1000.0, 1)
        if not version_info:
            raise RuntimeError("Timed out waiting for CDP /json/version")

        report["cdp_ready_ms"] = cdp_ready_ms
        report["cdp_version"] = version_info

        # Let all 5 tabs settle
        time.sleep(4.0)

        with urllib.request.urlopen(
            f"http://127.0.0.1:{args.port}/json/list", timeout=3.0
        ) as resp:
            targets = json.loads(resp.read().decode("utf-8"))

        dom_checks = {}
        for t in targets:
            if t.get("type") != "page":
                continue
            t_url = t.get("url", "")
            ws_url = t.get("webSocketDebuggerUrl")
            if not ws_url:
                continue
            if (
                t_url.startswith("chrome://version")
                or t_url.startswith("velox://performance")
                or t_url.startswith("chrome://sandbox")
            ):
                try:
                    txt = cdp_eval(ws_url, "document.body ? document.body.innerText : ''")
                    dom_checks[t_url] = txt[:4000]
                except Exception as exc:
                    dom_checks[t_url] = f"CDP_EVAL_ERROR: {exc}"

        report["dom_checks"] = dom_checks

        procs = inspect_pid_tree(proc.pid)
        report["process_count"] = len(procs)
        report["total_working_set_mb"] = round(sum(p.get("ws_mb", 0.0) for p in procs), 1)
        report["processes"] = procs

        renderer_cmds = [p["cmd"] for p in procs if "--type=renderer" in p.get("cmd", "")]
        gpu_cmds = [p["cmd"] for p in procs if "--type=gpu-process" in p.get("cmd", "")]
        report["security_checks"] = {
            "no_sandbox_switch_present": any("--no-sandbox" in p.get("cmd", "") for p in procs),
            "disable_gpu_sandbox_present": any(
                "--disable-gpu-sandbox" in c for c in gpu_cmds
            ),
            "renderer_farbling_seed_present": any(
                "--velox-farbling-seed=" in c for c in renderer_cmds
            ),
            "renderer_count": len(renderer_cmds),
            "gpu_process_count": len(gpu_cmds),
        }

        if args.json_out:
            Path(args.json_out).write_text(json.dumps(report, indent=2), encoding="utf-8")

        print(f"CDP Ready          : {cdp_ready_ms} ms")
        print(f"CDP Browser        : {version_info.get('Browser')}")
        print(f"CDP V8-Version     : {version_info.get('V8-Version')}")
        print(f"Spawned Processes  : {report['process_count']} ({report['total_working_set_mb']} MB total WS)")
        print(f"Security Checks    : {json.dumps(report['security_checks'])}")
        for k, v in dom_checks.items():
            preview = " | ".join(line.strip() for line in v.splitlines() if line.strip())[:240]
            print(f"DOM [{k}]: {preview}")
        return 0
    finally:
        # Terminate ONLY our spawned PID tree
        subprocess.run(
            ["taskkill", "/PID", str(proc.pid), "/T", "/F"],
            capture_output=True,
        )
        time.sleep(0.8)
        shutil.rmtree(profile_dir, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
