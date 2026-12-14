#!/usr/bin/env python3
"""
SWG Infinity - Installer & Official Launcher Wrapper (CachyOS / SteamOS)
Version: 2.3.0

Extracts optional retail SWG ISOs, provisions WebView2 Fixed Runtime (via HKLM
policies & EdgeUpdate registration), VC++ 2015-2022 runtimes for Sentinel
anti-cheat, and Wine X11/focus overrides, unpacks or installs the official
Infinity Launcher, creates an XDG desktop shortcut with the extracted Infinity
Launcher icon, and launches via umu-run (Proton), Wine, or Lutris.
"""

# ==============================================================================
# CHANGELOG / VERSION HISTORY
# ==============================================================================
#
# [2.3.0] - 2026-12-14
#   Fixed:
#     - CachyOS package & runner compatibility:
#       * Replaced deprecated `p7zip` with `7zip` (checking `7z`/`7zz`/`7za`),
#         deferred `unshield` installation to retail ISO extraction, and stopped
#         installing `wine-gecko`/`wine-mono` (which conflict with `wine-cachyos`).
#       * Added `/usr/share/steam/compatibilitytools.d` and `/opt/wine-cachyos/bin/wine`
#         discovery, `~/.local/bin/umu-run` fallback, sibling `wineboot`/`wineserver`
#         precedence, SLR-preferring Proton selection (`proton-cachyos-slr`), and
#         automatic `UMU_NO_RUNTIME=1` for native `proton-cachyos`.
#       * Fixed `--runner` overrides corrupting prefix layout (`pfx` vs `drive_c`)
#         or persisting temporary CLI overrides into `runner_config.json`.
#     - WebView2 under Wine/Proton (binary-verified Tauri 2.10 / wry 0.54):
#       * Wrote `HKLM\Software\Policies\Microsoft\Edge\WebView2\AdditionalBrowserArguments`,
#         `BrowserExecutableFolder`, and `EdgeUpdate\Clients\{F3017226-...}` keys
#         via a single batched `regedit /s` import (elevated Wine processes ignore
#         `WEBVIEW2_*` environment variables and `HKCU` WebView2 policies).
#       * Added `--in-process-gpu --disable-software-rasterizer --disable-d3d11`
#         to `WEBVIEW2_BROWSER_ARGS`, enforced Wine `Graphics = x11` (avoiding
#         Wayland blank child DCs), and added NuGet v3 + index fallback with
#         pure-Python `zipfile` extraction staged inside the prefix (not `/tmp`).
#     - Sentinel anti-cheat & DXVK conflicts:
#       * Provisioned VC++ 2015-2022 (`x86` & `x64`) required by 32-bit
#         `sentinel-injector.exe` / `sentinel_anticheat.dll` and Infinity Launcher.
#       * Stopped deploying DXVK 2.3 `d3d9.dll`/`dxgi.dll` and removed invalid/obsolete
#         `d3d9.enableDialogMode` `dxvk.conf` so Infinity Launcher's managed
#         DXVK 2.5.3 and Sentinel provenance audit are never broken.
#     - Process watchdog & client detection:
#       * Matched `SWGEmu.exe` (in addition to `SwgClient_r.exe`) and replaced
#         `pkill -if` with `/proc/<pid>/cmdline[0]` prefix-scoped inspection so
#         `umu-run`, `pressure-vessel`, and active games are never killed.
#       * Guarded `cleanup_prefix_wineserver()` against `lutris` IPC exits.
#     - KDE Plasma 6 resolution detection, shortcuts & ISO extraction:
#       * Added `kscreen-doctor -j` JSON parsing and ANSI-stripped float-refresh
#         regex fallback for `detect_screen_resolution()`.
#       * Fixed canonical wrapper copy name (`infinity.py` instead of `infinity_2.py`),
#         `open_safe_stdio()` for `.desktop` launches, `C:\Games\InfinityLauncher`
#         unpacking without `$PLUGINSDIR`, and non-overlapping disc ISO regex.
#   Added:
#     - `--webview2-winver {win7,win10}`, `--webview2-version VER`, and
#       `--install-vcredist` CLI flags.
#
# [2.2.0] - 2026-12-09
#   Added:
#     - Automatic XDG Desktop & Application Menu shortcut creation
#       (`~/.local/share/applications/swg-infinity.desktop` and
#       `~/Desktop/SWG-Infinity.desktop`) using the extracted Infinity Launcher
#       icon (`extract_launcher_icon()`), complete with right-click actions for
#       Direct Play (`--direct`) and Force-Close (`--kill`).
#     - `--create-shortcut` CLI flag to create or refresh the desktop shortcut
#       and icon on demand.
#     - Automatic copy/sync of the updated wrapper script to `C:\SWG\infinity_2.py`
#       during migration so desktop shortcuts always run the latest version.
#
# [2.1.0] - 2026-12-09
#   Fixed:
#     - WebView2 minimize freeze & stuck screen overlay:
#       * Set `msedgewebview2.exe` Wine AppDefault to Windows 7 (`win7`) and
#         disabled `dcomp` (`DirectComposition`) alongside `d3d11`/`dxgi` builtin.
#       * Added `--disable-direct-composition`, `--disable-gpu-sandbox`,
#         `--disable-backgrounding-occluded-windows`, `--disable-renderer-backgrounding`,
#         and `CalculateNativeWinOcclusion` to `WEBVIEW2_BROWSER_ARGS`.
#       * Added Wine `X11 Driver` registry defaults (`Managed=Y`, `Decorated=Y`,
#         `GrabFullscreen=N`, `UseTakeFocus=Y`) so windows remain closable and
#         never lock keyboard/pointer grabs.
#       * Added launcher watchdog that cleanly terminates `msedgewebview2.exe`
#         and the launcher once `SwgClient_r.exe` starts (override with
#         `--keep-launcher`) so the minimized WebView2 surface cannot freeze or
#         steal keyboard focus.
#     - Half-fullscreen/windowed mode & dead keyboard in `SwgClient_r.exe`:
#       * Replaced invalid `dxvk.conf` keys (`d3d9.forceWindowedMode`,
#         `d3d9.disableModeSwitch`) with valid `d3d9.enableDialogMode = True`.
#       * Synchronized `user.cfg` and `options.cfg` (`windowed=1`,
#         `borderlessWindow=0`, and detected/configured `screenWidth`/`screenHeight`).
#       * Switched `dinput8` override to `builtin,native` and forced
#         `PROTON_ENABLE_WAYLAND=0` to prevent Wayland/DirectInput keyboard loss.
#   Added:
#     - Automatic one-time prefix migration (`FIXES_VERSION`) for existing installs.
#     - CLI flags: `--direct` (launch `SwgClient_r.exe` directly), `--kill`
#       (terminate stuck launcher/WebView2), `--fix-prefix`, `--keep-launcher`,
#       `--resolution WxH`, `--borderless`, and `--virtual-desktop [WxH]`.
#
# [2.0.1] - 2026-12-01
#   Changed:
#     - Hardened `WEBVIEW2_BROWSER_ARGS` (`--disable-dev-shm-usage`,
#       `--disable-background-networking`, `--disable-component-update`) and
#       added `cleanup_prefix_wineserver()` on launcher exit (guarded so active
#       `SwgClient` multi-box instances are never terminated).
#
# [2.0.0] - 2026-12-01
#   Added:
#     - `__version__ = "2.0.0"` and CLI `--version` flag.
#     - Structured version history / changelog block at the top of the script.
#
# [1.0.0] - Legacy Baseline
#   - Initial CachyOS / SteamOS installer and wrapper for SWG Infinity.
# ==============================================================================

from __future__ import annotations

import argparse
import glob
import json
import os
import re
import shutil
import signal
import struct
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
import zipfile
from pathlib import Path
from typing import BinaryIO

__version__ = "2.3.0"
FIXES_VERSION = 4  # Increment when prefix/config/shortcut migration should re-run automatically

WINE_PORTABLE_URL = "https://github.com/Kron4ek/Wine-Builds/releases/download/9.0/wine-9.0-staging-amd64.tar.xz"
SEVENZIP_URL = "https://www.7-zip.org/a/7z2408-linux-x64.tar.xz"
OPENSSL11_URL = "https://archive.archlinux.org/packages/o/openssl-1.1/openssl-1.1-1.1.1.w-1-x86_64.pkg.tar.zst"
UNSHIELD_URL = "https://archive.archlinux.org/packages/u/unshield/unshield-1.5.1-1-x86_64.pkg.tar.zst"

WEBVIEW2_DEFAULT_VERSION = "131.0.2903.112"
WEBVIEW2_NUGET_V3_TEMPLATE = "https://api.nuget.org/v3-flatcontainer/webview2.runtime.x64/{ver}/webview2.runtime.x64.{ver}.nupkg"
WEBVIEW2_NUGET_INDEX_URL = "https://api.nuget.org/v3-flatcontainer/webview2.runtime.x64/index.json"
WEBVIEW2_NUGET_URL = "https://www.nuget.org/api/v2/package/WebView2.Runtime.X64/131.0.2903.112"

VCREDIST_X86_URL = "https://aka.ms/vs/17/release/vc_redist.x86.exe"
VCREDIST_X64_URL = "https://aka.ms/vs/17/release/vc_redist.x64.exe"

HTTP_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    "Accept": "*/*",
}

WEBVIEW2_BROWSER_ARGS = (
    "--no-sandbox --disable-gpu --disable-gpu-compositing --disable-gpu-sandbox "
    "--disable-direct-composition --disable-d3d11 --disable-software-rasterizer "
    "--in-process-gpu --disable-dev-shm-usage "
    "--disable-background-networking --disable-component-update "
    "--disable-renderer-accessibility "
    "--disable-backgrounding-occluded-windows --disable-renderer-backgrounding "
    "--disable-features=msWebOOUI,msPdfOOUI,WinUseBrowserDropTarget,CalculateNativeWinOcclusion"
)

LAUNCHER_EXE_NAMES = {
    "infinity-launcher.exe",
    "infinity launcher.exe",
    "swg infinity launcher.exe",
    "infinitylauncher.exe",
    "swginfinity.exe",
}

SWG_CLIENT_REGEX = r"(?:SWGEmu|SwgClient(?:_r)?)\.exe"
SWG_CLIENT_EXE_NAMES = {"swgemu.exe", "swgclient_r.exe", "swgclient.exe"}

LINUX_WRAPPER_BINS = {
    "umu-run",
    "python",
    "python3",
    "proton",
    "pressure-vessel-wrap",
    "pv-adverb",
    "bwrap",
    "srt-bwrap",
    "sh",
    "bash",
    "wine",
    "wine64",
    "wine-preloader",
    "wine64-preloader",
    "wineserver",
    "lutris",
}

WV2_EDGEUPDATE_GUID = "{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}"
ANSI_ESCAPE_RE = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")


def is_steamos() -> bool:
    if os.path.exists("/etc/os-release"):
        with open("/etc/os-release", "r", encoding="utf-8", errors="ignore") as f:
            return "steamos" in f.read().lower()
    return False


def require_tty_for_prompt(context: str) -> None:
    if not sys.stdin.isatty():
        sys.exit(
            f"Error: Interactive input required ({context}), but stdin is not a terminal. "
            "Please run this command from a terminal."
        )


def resolve_umu_bin() -> str | None:
    found = shutil.which("umu-run")
    if found:
        return found
    local_umu = os.path.expanduser("~/.local/bin/umu-run")
    return local_umu if os.path.isfile(local_umu) and os.access(local_umu, os.X_OK) else None


def resolve_wine_bin(runner_cfg: dict | None = None) -> str:
    configured = (runner_cfg or {}).get("wine_bin", "")
    if configured and os.path.isfile(configured):
        return configured
    in_path = shutil.which("wine")
    if in_path:
        return in_path
    cachy_opt = "/opt/wine-cachyos/bin/wine"
    if os.path.isfile(cachy_opt):
        return cachy_opt
    if configured:
        found = shutil.which(configured)
        if found:
            return found
    return "wine"


def resolve_wineboot_bin(wine_bin: str) -> str:
    sibling = os.path.join(os.path.dirname(wine_bin), "wineboot")
    if os.path.isfile(sibling):
        return sibling
    return shutil.which("wineboot") or f"{wine_bin}boot"


def resolve_drive_c(prefix: str, runner_type: str = "umu") -> str:
    expanded = os.path.expanduser(prefix)
    pfx_drive_c = os.path.join(expanded, "pfx", "drive_c")
    direct_drive_c = os.path.join(expanded, "drive_c")
    if os.path.isdir(pfx_drive_c):
        return pfx_drive_c
    if os.path.isdir(direct_drive_c):
        return direct_drive_c
    if (runner_type or "").lower() == "umu":
        return pfx_drive_c
    return direct_drive_c


def resolve_wineprefix_for_wine_tools(prefix: str, runner_type: str = "umu") -> str:
    expanded = os.path.expanduser(prefix)
    pfx = os.path.join(expanded, "pfx")
    pfx_drive_c = os.path.join(pfx, "drive_c")
    direct_drive_c = os.path.join(expanded, "drive_c")
    if os.path.isdir(pfx_drive_c):
        return pfx
    if os.path.isdir(direct_drive_c):
        return expanded
    if os.path.isdir(pfx):
        return pfx
    if (runner_type or "").lower() == "umu":
        return pfx
    return expanded


def is_native_proton_cachyos(proton_path: str) -> bool:
    if not proton_path:
        return False
    base = os.path.basename(os.path.normpath(os.path.expanduser(proton_path))).lower()
    return "proton-cachyos" in base and "slr" not in base


def detect_default_proton_path(compat_dirs: list[str] | None = None) -> str:
    dirs = compat_dirs if compat_dirs is not None else [
        os.path.expanduser("~/.local/share/Steam/compatibilitytools.d"),
        os.path.expanduser("~/.steam/root/compatibilitytools.d"),
        "/usr/share/steam/compatibilitytools.d",
    ]
    preferred = (
        "GE-Proton11-14",
        "GE-Proton11-13",
        "GE-Proton11",
        "GE-Proton",
        "proton-cachyos-slr",
        "UMU-Proton-10",
        "UMU-Proton",
    )
    found: list[tuple[str, str]] = []
    for d in dirs:
        if os.path.isdir(d):
            for entry in os.listdir(d):
                full = os.path.join(d, entry)
                if os.path.isdir(full) and "proton" in entry.lower():
                    found.append((entry, full))
    for tag in preferred:
        for name, full in sorted(found, reverse=True):
            if tag.lower() in name.lower():
                return full
    non_native = [full for _, full in sorted(found, reverse=True) if not is_native_proton_cachyos(full)]
    if non_native:
        return non_native[0]
    return sorted(found, reverse=True)[0][1] if found else ""


def open_safe_stdio(
    log_path: str | None = None,
) -> tuple[int, int | BinaryIO | None, int | BinaryIO | None, BinaryIO | None]:
    """
    Returns (stdin, stdout, stderr, opened_file) safe for Wine/GUI processes.
    When launched from a `.desktop` file (`Terminal=false`), KDE/systemd attaches
    stdout/stderr to a Unix domain socket, which Wine exposes as a broken pipe handle.
    """
    if getattr(sys.stdout, "isatty", lambda: False)() and getattr(sys.stderr, "isatty", lambda: False)():
        return subprocess.DEVNULL, None, None, None

    if log_path:
        try:
            os.makedirs(os.path.dirname(os.path.abspath(log_path)), exist_ok=True)
            fh = open(log_path, "wb")
            return subprocess.DEVNULL, fh, fh, fh
        except OSError:
            pass

    return subprocess.DEVNULL, subprocess.DEVNULL, subprocess.DEVNULL, None


def _is_linux_wrapper_cmdline(cmd0: str) -> bool:
    base = os.path.basename(cmd0.replace("\\", "/").rstrip("/")).lower()
    if base in LINUX_WRAPPER_BINS:
        return True
    if base.startswith("python") and not base.endswith(".exe"):
        return True
    if base.startswith("wine") and base.endswith("-preloader"):
        return True
    return False


def _iter_prefix_win_processes(prefix: str | None = None, proc_root: str = "/proc") -> list[tuple[int, str]]:
    """
    Inspects `/proc/<pid>/cmdline` (first argv element only) and `/proc/<pid>/environ`
    to locate Windows `.exe` processes belonging to `prefix`, never matching Linux wrappers
    such as `umu-run`, `proton`, or `pressure-vessel`.
    """
    if not os.path.isdir(proc_root):
        return []

    norm_prefix = os.path.realpath(os.path.expanduser(prefix)) if prefix else ""
    norm_pfx = os.path.realpath(os.path.join(norm_prefix, "pfx")) if norm_prefix else ""
    default_wine = os.path.realpath(os.path.expanduser("~/.wine"))

    matches: list[tuple[int, str]] = []
    try:
        entries = os.listdir(proc_root)
    except OSError:
        return []

    for entry in entries:
        if not entry.isdigit():
            continue
        pid = int(entry)
        pdir = os.path.join(proc_root, entry)
        try:
            with open(os.path.join(pdir, "cmdline"), "rb") as f:
                raw_cmd = f.read()
        except OSError:
            continue
        if not raw_cmd:
            continue

        cmd0 = raw_cmd.split(b"\x00", 1)[0].decode("utf-8", errors="ignore").strip()
        if not cmd0 or _is_linux_wrapper_cmdline(cmd0):
            continue

        norm_cmd0 = cmd0.replace("\\", "/").rstrip("/")
        exe_base = os.path.basename(norm_cmd0).lower()
        if not exe_base.endswith(".exe"):
            continue

        if norm_prefix:
            try:
                with open(os.path.join(pdir, "environ"), "rb") as f:
                    raw_env = f.read()
                env_paths: list[str] = []
                for item in raw_env.split(b"\x00"):
                    if not item or b"=" not in item:
                        continue
                    k, v = item.split(b"=", 1)
                    if k in (b"WINEPREFIX", b"STEAM_COMPAT_DATA_PATH") and v:
                        val = v.decode("utf-8", errors="ignore")
                        env_paths.append(os.path.realpath(os.path.expanduser(val)))
                if env_paths:
                    if not any(p in (norm_prefix, norm_pfx) for p in env_paths):
                        continue
                else:
                    if norm_prefix != default_wine and norm_prefix not in norm_cmd0:
                        continue
            except OSError:
                # Environ unreadable (e.g. restricted permissions): fall back to unmatched include
                pass

        matches.append((pid, exe_base))

    return matches


def is_swg_client_running(prefix: str = "") -> bool:
    if os.path.isdir("/proc"):
        return any(exe in SWG_CLIENT_EXE_NAMES for _, exe in _iter_prefix_win_processes(prefix or None))
    res = subprocess.run(
        ["pgrep", "-if", SWG_CLIENT_REGEX],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        check=False,
    )
    return res.returncode == 0


def kill_launcher_and_webview2(launcher_exe: str = "", prefix: str = "", quiet: bool = False) -> None:
    """Terminates hung Infinity Launcher and WebView2 processes without touching SwgClient or umu/pressure-vessel."""
    targets = {"msedgewebview2.exe"}
    if launcher_exe:
        targets.add(os.path.basename(launcher_exe.replace("\\", "/")).lower())
    else:
        targets.update(LAUNCHER_EXE_NAMES)

    if os.path.isdir("/proc"):
        procs = _iter_prefix_win_processes(prefix or None)
        pids = [pid for pid, exe in procs if exe in targets]
        if not pids:
            return
        if not quiet:
            print("==> Stopping Infinity Launcher & WebView2 processes...")
        for pid in pids:
            try:
                os.kill(pid, signal.SIGTERM)
            except OSError:
                pass
        time.sleep(1.5)
        still_alive = {pid for pid, exe in _iter_prefix_win_processes(prefix or None) if exe in targets}
        for pid in pids:
            if pid in still_alive:
                try:
                    os.kill(pid, signal.SIGKILL)
                except OSError:
                    pass
        return

    patterns = [r"msedgewebview2\.exe"]
    if launcher_exe:
        patterns.append(re.escape(os.path.basename(launcher_exe)))
    else:
        patterns.extend(re.escape(name) for name in LAUNCHER_EXE_NAMES)
    combined = "|".join(sorted(set(patterns)))
    check = subprocess.run(["pgrep", "-if", combined], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
    if check.returncode != 0:
        return
    if not quiet:
        print("==> Stopping Infinity Launcher & WebView2 processes...")
    subprocess.run(["pkill", "-TERM", "-if", combined], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
    time.sleep(1.5)
    subprocess.run(["pkill", "-KILL", "-if", combined], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)


def _resolve_wineserver_for_prefix(runner_cfg: dict) -> str | None:
    runner_type = runner_cfg.get("runner_type", "umu").lower()
    if runner_type == "umu":
        proton = runner_cfg.get("proton_path") or detect_default_proton_path()
        if proton:
            proton_root = os.path.expanduser(proton)
            for rel in ("files/bin/wineserver", "dist/bin/wineserver"):
                candidate = os.path.join(proton_root, rel)
                if os.path.isfile(candidate):
                    return candidate
        return None

    wine_bin = resolve_wine_bin(runner_cfg)
    sibling = os.path.join(os.path.dirname(wine_bin), "wineserver")
    if os.path.isfile(sibling):
        return sibling
    return shutil.which("wineserver")


def cleanup_prefix_wineserver(runner_cfg: dict, prefix: str, launcher_exe: str = "") -> None:
    """Terminates hung WebView2 processes, and kills wineserver only if no SWG client is active."""
    runner_type = runner_cfg.get("runner_type", "umu").lower()
    if runner_type == "lutris":
        return

    kill_launcher_and_webview2(launcher_exe, prefix=prefix, quiet=True)
    if is_swg_client_running(prefix):
        return

    wineserver = _resolve_wineserver_for_prefix(runner_cfg)
    if wineserver and (os.path.isfile(wineserver) or shutil.which(wineserver)):
        env = os.environ.copy()
        env["WINEPREFIX"] = resolve_wineprefix_for_wine_tools(prefix, runner_type)
        subprocess.run([wineserver, "-k"], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)


def _parse_kscreen_json_resolution(raw_json: str) -> tuple[int, int] | None:
    try:
        data = json.loads(raw_json)
    except Exception:
        return None
    outputs = data.get("outputs")
    if not isinstance(outputs, list):
        return None

    active = [o for o in outputs if isinstance(o, dict) and o.get("connected") and o.get("enabled")]
    if not active:
        return None

    def _priority_key(out_obj: dict) -> tuple[int, int]:
        prio = out_obj.get("priority")
        if isinstance(prio, int) and prio > 0:
            return (0, prio)
        return (1, 9999)

    active.sort(key=_priority_key)
    for out_obj in active:
        cur_id = out_obj.get("currentModeId")
        modes = out_obj.get("modes") or []
        for mode in modes:
            if isinstance(mode, dict) and mode.get("id") == cur_id:
                size = mode.get("size") or {}
                w, h = size.get("width"), size.get("height")
                if isinstance(w, int) and isinstance(h, int) and w > 0 and h > 0:
                    return w, h
    return None


def detect_screen_resolution() -> tuple[int, int]:
    """Detects primary monitor resolution (width, height), defaulting to 1920x1080."""
    if shutil.which("kscreen-doctor"):
        try:
            out_json = subprocess.check_output(
                ["kscreen-doctor", "-j"], text=True, stderr=subprocess.DEVNULL, timeout=5
            )
            parsed = _parse_kscreen_json_resolution(out_json)
            if parsed:
                return parsed
        except Exception:
            pass

        try:
            out = subprocess.check_output(
                ["kscreen-doctor", "-o"], text=True, stderr=subprocess.DEVNULL, timeout=5
            )
            clean = ANSI_ESCAPE_RE.sub("", out)
            m = re.search(r"(\d+)x(\d+)@\d+(?:\.\d+)?\*", clean)
            if m:
                return int(m.group(1)), int(m.group(2))
        except Exception:
            pass

    if shutil.which("xrandr"):
        try:
            out = subprocess.check_output(["xrandr", "--current"], text=True, stderr=subprocess.DEVNULL, timeout=5)
            for line in out.splitlines():
                if " primary " in line:
                    m = re.search(r"(\d+)x(\d+)\+", line)
                    if m:
                        return int(m.group(1)), int(m.group(2))
            for line in out.splitlines():
                if "*" in line:
                    m = re.search(r"\b(\d+)x(\d+)\b", line)
                    if m:
                        return int(m.group(1)), int(m.group(2))
        except Exception:
            pass

    return 1920, 1080


def parse_resolution(res_str: str) -> tuple[int, int]:
    m = re.fullmatch(r"\s*(\d+)\s*[xX]\s*(\d+)\s*", res_str or "")
    if not m:
        sys.exit(f"Error: Invalid resolution '{res_str}'. Expected format like 1920x1080.")
    return int(m.group(1)), int(m.group(2))


def upsert_swg_cfg(cfg_path: str, updates: dict) -> None:
    """Safely updates [Section] key=value pairs in a SWG .cfg file while preserving other entries."""
    lines = []
    if os.path.isfile(cfg_path):
        with open(cfg_path, "r", encoding="utf-8", errors="ignore") as f:
            lines = f.read().splitlines()

    sections = []
    current_sec = None
    current_lines = []
    for line in lines:
        stripped = line.strip()
        if stripped.startswith("[") and stripped.endswith("]"):
            sections.append((current_sec, current_lines))
            current_sec = stripped[1:-1].strip()
            current_lines = [line]
        else:
            current_lines.append(line)
    sections.append((current_sec, current_lines))

    for sec_name, kv_map in updates.items():
        remaining = {k.lower(): (k, str(v)) for k, v in kv_map.items()}
        found_sec = False
        for idx, (s_name, s_lines) in enumerate(sections):
            if s_name and s_name.lower() == sec_name.lower():
                found_sec = True
                new_s_lines = []
                for ln in s_lines:
                    m = re.match(r"^\s*([A-Za-z0-9_]+)\s*=", ln)
                    if m and m.group(1).lower() in remaining:
                        orig_k, val = remaining.pop(m.group(1).lower())
                        new_s_lines.append(f"{orig_k}={val}")
                    else:
                        new_s_lines.append(ln)
                for orig_k, val in remaining.values():
                    new_s_lines.append(f"{orig_k}={val}")
                sections[idx] = (s_name, new_s_lines)
                break
        if not found_sec:
            block = [f"[{sec_name}]"] + [f"{k}={v}" for k, v in kv_map.items()]
            sections.append((sec_name, block))

    out_lines = []
    for _, s_lines in sections:
        if not s_lines:
            continue
        if out_lines and out_lines[-1].strip() != "":
            out_lines.append("")
        out_lines.extend(s_lines)

    with open(cfg_path, "w", encoding="utf-8") as f:
        f.write("\n".join(out_lines).rstrip() + "\n")


def configure_swg_display(
    client_dir: str,
    resolution: tuple[int, int] | None = None,
    borderless: bool = False,
    cleanup_dxvk: bool = False,
) -> None:
    """Synchronizes SWG user.cfg & options.cfg and removes obsolete wrapper DXVK artifacts."""
    if not client_dir or not os.path.isdir(client_dir):
        return

    dxvk_conf = os.path.join(client_dir, "dxvk.conf")
    if os.path.isfile(dxvk_conf):
        try:
            with open(dxvk_conf, "r", encoding="utf-8", errors="ignore") as f:
                content = f.read()
            non_comment_lines = [
                ln.strip()
                for ln in content.splitlines()
                if ln.strip() and not ln.strip().startswith("#")
            ]
            if (
                "# SWG Infinity DXVK D3D9 configuration" in content
                and non_comment_lines == ["d3d9.enableDialogMode = True"]
            ):
                os.remove(dxvk_conf)
                print(f"==> Removed obsolete dxvk.conf in {client_dir} (d3d9.enableDialogMode is unused on Linux)")
        except OSError:
            pass

    if cleanup_dxvk:
        stale_dxgi = os.path.join(client_dir, "dxgi.dll")
        if os.path.isfile(stale_dxgi):
            bak_path = os.path.join(client_dir, "dxgi.dll.dxvk23.bak")
            try:
                if not os.path.exists(bak_path):
                    os.replace(stale_dxgi, bak_path)
                    print(f"==> Backed up legacy DXVK 2.3 dxgi.dll to {os.path.basename(bak_path)} (prevents launcher renderer audit fallback)")
                else:
                    os.remove(stale_dxgi)
                    print(f"==> Removed legacy DXVK 2.3 dxgi.dll in {client_dir}")
            except OSError:
                pass

    width, height = resolution or detect_screen_resolution()
    borderless_val = 1 if borderless else 0

    user_cfg = os.path.join(client_dir, "user.cfg")
    upsert_swg_cfg(
        user_cfg,
        {
            "SwgClient": {
                "allowMultipleInstances": "true",
            },
            "ClientGraphics": {
                "windowed": 1,
                "borderlessWindow": borderless_val,
                "screenWidth": width,
                "screenHeight": height,
                "constrainMouseCursorToWindow": 0,
            },
        },
    )

    options_cfg = os.path.join(client_dir, "options.cfg")
    upsert_swg_cfg(
        options_cfg,
        {
            "ClientGraphics": {
                "windowed": 1,
                "borderlessWindow": borderless_val,
                "screenWidth": width,
                "screenHeight": height,
            },
            "Direct3d9": {
                "fullscreenRefreshRate": 60,
            },
        },
    )


def _extract_largest_embedded_png(binary_path: str) -> bytes:
    """Scans a PE executable for embedded PNG icons (standard in Tauri/Electron Vista+ icons)."""
    PNG_SIG = b"\x89PNG\r\n\x1a\n"
    IEND_TAG = b"IEND"
    try:
        data = Path(binary_path).read_bytes()
    except OSError:
        return b""

    best_png = b""
    best_area = 0
    pos = 0
    while True:
        start = data.find(PNG_SIG, pos)
        if start == -1:
            break
        if start + 24 <= len(data) and data[start + 12 : start + 16] == b"IHDR":
            width, height = struct.unpack(">II", data[start + 16 : start + 24])
            cursor = start + 8
            valid = False
            while cursor + 12 <= len(data):
                chunk_len = struct.unpack(">I", data[cursor : cursor + 4])[0]
                chunk_type = data[cursor + 4 : cursor + 8]
                next_cursor = cursor + 12 + chunk_len
                if next_cursor > len(data):
                    break
                if chunk_type == IEND_TAG:
                    candidate = data[start:next_cursor]
                    area = width * height
                    if 16 <= width <= 1024 and 16 <= height <= 1024 and area > best_area:
                        best_area = area
                        best_png = candidate
                    valid = True
                    pos = next_cursor
                    break
                cursor = next_cursor
            if not valid:
                pos = start + 8
        else:
            pos = start + 8
    return best_png


def _wrap_dib_as_ico(dib_bytes: bytes) -> bytes:
    """Wraps a raw Windows BITMAPINFOHEADER icon resource into a valid single-image .ico file."""
    if len(dib_bytes) < 40:
        return b""
    header_size, width, height_2x, _planes, bpp = struct.unpack("<IiiHH", dib_bytes[:16])
    if header_size != 40 or width <= 0 or height_2x <= 0:
        return b""
    height = height_2x // 2
    w_byte = 0 if width >= 256 else width
    h_byte = 0 if height >= 256 else height
    ico_header = struct.pack("<HHH", 0, 1, 1)
    ico_entry = struct.pack("<BBBBHHII", w_byte, h_byte, 0, 0, 1, bpp, len(dib_bytes), 22)
    return ico_header + ico_entry + dib_bytes


def _find_existing_7zip() -> str | None:
    local_7zz = os.path.expanduser("~/.local/bin/7zz")
    for c in ("7z", "7zz", "7za", local_7zz):
        found = shutil.which(c)
        if found:
            return found
        if os.path.isabs(c) and os.path.isfile(c) and os.access(c, os.X_OK):
            return c
    return None


def extract_launcher_icon(launcher_exe: str, icon_base_dir: str | None = None) -> str:
    """Extracts the Infinity Launcher icon to ~/.local/share/icons and returns its absolute path."""
    icon_dir = icon_base_dir or os.path.expanduser("~/.local/share/icons/hicolor/256x256/apps")
    os.makedirs(icon_dir, exist_ok=True)
    png_dest = os.path.join(icon_dir, "swg-infinity.png")
    ico_dest = os.path.join(icon_dir, "swg-infinity.ico")

    if not launcher_exe or not os.path.isfile(launcher_exe):
        if os.path.isfile(png_dest):
            return png_dest
        if os.path.isfile(ico_dest):
            return ico_dest
        return "applications-games"

    launcher_dir = os.path.dirname(launcher_exe)

    # 1. Check for standalone icon files bundled next to the launcher executable
    for pattern in ("*.png", "*.ico", "resources/*.png", "resources/*.ico", "icons/*.png", "icons/*.ico"):
        matches = sorted(glob.glob(os.path.join(launcher_dir, pattern)), key=lambda p: os.path.getsize(p), reverse=True)
        for m in matches:
            low = os.path.basename(m).lower()
            if any(tok in low for tok in ("icon", "infinity", "logo", "app")):
                dest = png_dest if low.endswith(".png") else ico_dest
                shutil.copy2(m, dest)
                return dest

    # 2. Try wrestool + icotool (icoutils) if available
    wrestool = shutil.which("wrestool")
    icotool = shutil.which("icotool")
    if wrestool:
        with tempfile.TemporaryDirectory(prefix="swg_icon_") as tmpdir:
            raw_ico = os.path.join(tmpdir, "launcher.ico")
            res = subprocess.run(
                [wrestool, "-x", "-t", "14", launcher_exe, "-o", raw_ico],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                check=False,
            )
            if res.returncode == 0 and os.path.isfile(raw_ico) and os.path.getsize(raw_ico) > 0:
                if icotool:
                    subprocess.run(
                        [icotool, "-x", raw_ico, "-o", tmpdir],
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                        check=False,
                    )
                    pngs = sorted(glob.glob(os.path.join(tmpdir, "*.png")), key=lambda p: os.path.getsize(p), reverse=True)
                    if pngs:
                        shutil.copy2(pngs[0], png_dest)
                        return png_dest
                shutil.copy2(raw_ico, ico_dest)
                return ico_dest

    # 3. Pure-Python scan for embedded PNG icon inside the Windows .exe (works on Tauri/Electron)
    png_bytes = _extract_largest_embedded_png(launcher_exe)
    if png_bytes:
        with open(png_dest, "wb") as f:
            f.write(png_bytes)
        return png_dest

    # 4. Fallback: extract .rsrc/ICON resources via 7z/7zz
    sevenzip = _find_existing_7zip()
    if sevenzip:
        with tempfile.TemporaryDirectory(prefix="swg_7z_icon_") as tmpdir:
            subprocess.run(
                [sevenzip, "x", "-y", f"-o{tmpdir}", launcher_exe, ".rsrc/ICON/*"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                check=False,
            )
            icon_files = sorted(
                glob.glob(os.path.join(tmpdir, ".rsrc", "ICON", "*")),
                key=lambda p: os.path.getsize(p),
                reverse=True,
            )
            for fpath in icon_files:
                raw = Path(fpath).read_bytes()
                if raw.startswith(b"\x89PNG\r\n\x1a\n"):
                    Path(png_dest).write_bytes(raw)
                    return png_dest
            for fpath in icon_files:
                wrapped = _wrap_dib_as_ico(Path(fpath).read_bytes())
                if wrapped:
                    Path(ico_dest).write_bytes(wrapped)
                    return ico_dest

    if os.path.isfile(png_dest):
        return png_dest
    if os.path.isfile(ico_dest):
        return ico_dest
    return "applications-games"


def get_desktop_dir() -> str:
    """Resolves the user's XDG Desktop directory."""
    if shutil.which("xdg-user-dir"):
        try:
            out = subprocess.check_output(["xdg-user-dir", "DESKTOP"], text=True, stderr=subprocess.DEVNULL, timeout=3).strip()
            if out and os.path.isdir(out):
                return out
        except Exception:
            pass
    default_desktop = os.path.expanduser("~/Desktop")
    return default_desktop if os.path.isdir(default_desktop) else ""


def create_desktop_shortcut(
    client_dir: str,
    launcher_exe: str = "",
    script_path: str = "",
    applications_dir: str | None = None,
    desktop_dir: str | None = None,
    icon_base_dir: str | None = None,
) -> list[str]:
    """Creates XDG application menu and Desktop .desktop shortcuts with the Infinity Launcher icon."""
    wrapper_script = script_path or os.path.join(client_dir, "infinity.py")
    if not os.path.isfile(wrapper_script):
        wrapper_script = os.path.abspath(__file__)
    wrapper_script = os.path.abspath(wrapper_script)

    python_bin = shutil.which("python3") or sys.executable or "/usr/bin/python3"
    icon_path = extract_launcher_icon(launcher_exe, icon_base_dir=icon_base_dir)
    wm_class = os.path.basename(launcher_exe) if launcher_exe else "infinity-launcher.exe"

    desktop_entry = (
        "[Desktop Entry]\n"
        "Type=Application\n"
        "Version=1.0\n"
        "Name=SWG Infinity\n"
        "GenericName=Star Wars Galaxies Infinity\n"
        "Comment=Launch Star Wars Galaxies Infinity (with WebView2 & display fixes)\n"
        f'Exec="{python_bin}" "{wrapper_script}"\n'
        f"Path={client_dir}\n"
        f"Icon={icon_path}\n"
        "Terminal=false\n"
        "Categories=Game;RolePlaying;\n"
        "StartupNotify=true\n"
        f"StartupWMClass={wm_class}\n"
        "Actions=DirectPlay;KillHung;\n"
        "\n"
        "[Desktop Action DirectPlay]\n"
        "Name=Launch Game Directly (Skip Launcher)\n"
        f'Exec="{python_bin}" "{wrapper_script}" --direct\n'
        "\n"
        "[Desktop Action KillHung]\n"
        "Name=Force-Close Stuck Launcher / WebView2\n"
        f'Exec="{python_bin}" "{wrapper_script}" --kill\n'
    )

    created = []
    apps_dir = applications_dir or os.path.expanduser("~/.local/share/applications")
    os.makedirs(apps_dir, exist_ok=True)
    app_shortcut = os.path.join(apps_dir, "swg-infinity.desktop")
    with open(app_shortcut, "w", encoding="utf-8") as f:
        f.write(desktop_entry)
    os.chmod(app_shortcut, 0o755)
    created.append(app_shortcut)

    desk_dir = desktop_dir if desktop_dir is not None else get_desktop_dir()
    if desk_dir and os.path.isdir(desk_dir):
        desk_shortcut = os.path.join(desk_dir, "SWG-Infinity.desktop")
        with open(desk_shortcut, "w", encoding="utf-8") as f:
            f.write(desktop_entry)
        os.chmod(desk_shortcut, 0o755)
        if shutil.which("gio"):
            subprocess.run(
                ["gio", "set", desk_shortcut, "metadata::trusted", "true"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                check=False,
            )
        created.append(desk_shortcut)

    if shutil.which("update-desktop-database"):
        subprocess.run(
            ["update-desktop-database", apps_dir],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=False,
        )

    print(f"==> Desktop shortcut created (icon: {icon_path}):")
    for p in created:
        print(f"    {p}")
    return created


def sync_wrapper_script_to_client_dir(client_dir: str) -> str:
    """Copies the currently running script into C:\\SWG\\infinity.py so shortcuts stay up to date."""
    dest_script = os.path.join(client_dir, "infinity.py")
    curr_script = os.path.abspath(__file__)
    if os.path.isdir(client_dir) and os.path.abspath(curr_script) != os.path.abspath(dest_script):
        shutil.copy2(curr_script, dest_script)
        os.chmod(dest_script, 0o755)
    return dest_script if os.path.isfile(dest_script) else curr_script


def download_file(url: str, dest: str, headers: dict | None = None) -> None:
    req = urllib.request.Request(url, headers=headers or HTTP_HEADERS)
    with urllib.request.urlopen(req, timeout=180.0) as resp, open(dest, "wb") as out:
        shutil.copyfileobj(resp, out, length=262144)


def _extract_arch_pkg_zst(sevenzip: str, pkg_path: str, dest_dir: str) -> None:
    sz_proc = subprocess.Popen(
        [sevenzip, "x", "-y", "-so", pkg_path],
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
    )
    try:
        subprocess.run(
            ["tar", "-xf", "-", "-C", dest_dir],
            stdin=sz_proc.stdout,
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    finally:
        if sz_proc.stdout:
            sz_proc.stdout.close()
        sz_proc.wait()


def ensure_wine_runner(steamos: bool) -> tuple[str, str]:
    if steamos:
        runner_dir = os.path.expanduser("~/.local/share/wine-runners")
        runner_ver = "wine-9.0-staging-amd64"
        wine_bin = os.path.join(runner_dir, runner_ver, "bin", "wine")
        wineboot_bin = resolve_wineboot_bin(wine_bin)
        if not os.path.isfile(wine_bin):
            print(f"==> Downloading portable Wine ({runner_ver}) for SteamOS...")
            os.makedirs(runner_dir, exist_ok=True)
            with tempfile.TemporaryDirectory(prefix="swg_wine_") as tmpdir:
                tar_tmp = os.path.join(tmpdir, f"{runner_ver}.tar.xz")
                download_file(WINE_PORTABLE_URL, tar_tmp)
                subprocess.run(["tar", "-xf", tar_tmp, "-C", runner_dir], check=True)
        return wine_bin, wineboot_bin

    wine_bin = shutil.which("wine")
    if not wine_bin and os.path.isfile("/opt/wine-cachyos/bin/wine"):
        wine_bin = "/opt/wine-cachyos/bin/wine"

    if not wine_bin:
        if shutil.which("pacman"):
            try:
                subprocess.run(["sudo", "pacman", "-S", "--needed", "--noconfirm", "wine"], check=True)
            except subprocess.CalledProcessError as exc:
                sys.exit(
                    f"Error: Failed to install Wine via pacman ({exc}). "
                    "If your package databases are stale on CachyOS/Arch, run 'sudo pacman -Syu wine' "
                    "(or install 'wine-cachyos') and re-run."
                )
            wine_bin = shutil.which("wine") or ("/opt/wine-cachyos/bin/wine" if os.path.isfile("/opt/wine-cachyos/bin/wine") else None)
        if not wine_bin:
            sys.exit("Error: Wine is not installed. Please install Wine and re-run.")

    return wine_bin, resolve_wineboot_bin(wine_bin)


def ensure_7zip(steamos: bool) -> str:
    local_bin = os.path.expanduser("~/.local/bin")
    os.makedirs(local_bin, exist_ok=True)
    os.environ["PATH"] = f"{local_bin}:{os.environ.get('PATH', '')}"

    sevenzip = _find_existing_7zip()
    if sevenzip:
        return sevenzip

    if steamos:
        with tempfile.TemporaryDirectory(prefix="swg_7z_") as tmpdir:
            tar_tmp = os.path.join(tmpdir, "7z.tar.xz")
            download_file(SEVENZIP_URL, tar_tmp)
            subprocess.run(["tar", "-xf", tar_tmp, "-C", local_bin, "7zz"], check=True)
        sevenzip = os.path.join(local_bin, "7zz")
        os.chmod(sevenzip, 0o755)
        return sevenzip

    if shutil.which("pacman"):
        try:
            subprocess.run(["sudo", "pacman", "-S", "--needed", "--noconfirm", "7zip"], check=True)
        except subprocess.CalledProcessError as exc:
            sys.exit(
                f"Error: Failed to install '7zip' via pacman ({exc}). "
                "Run 'sudo pacman -Syu 7zip' and re-run."
            )
        sevenzip = _find_existing_7zip()
        if sevenzip:
            return sevenzip

    sys.exit("Error: 7z / 7zip is required to extract archives.")


def ensure_unshield(steamos: bool) -> str:
    local_bin = os.path.expanduser("~/.local/bin")
    local_lib = os.path.expanduser("~/.local/lib")
    os.makedirs(local_bin, exist_ok=True)
    os.makedirs(local_lib, exist_ok=True)
    os.environ["PATH"] = f"{local_bin}:{os.environ.get('PATH', '')}"

    local_unshield = os.path.join(local_bin, "unshield")
    if os.path.isfile(local_unshield) and os.access(local_unshield, os.X_OK):
        unshield = local_unshield
    else:
        unshield = shutil.which("unshield")

    if steamos and not os.path.exists(os.path.join(local_lib, "libcrypto.so.1.1")):
        sevenzip = ensure_7zip(steamos)
        with tempfile.TemporaryDirectory(prefix="swg_openssl_") as tmpdir:
            pkg_tmp = os.path.join(tmpdir, "openssl11.pkg.tar.zst")
            download_file(OPENSSL11_URL, pkg_tmp)
            _extract_arch_pkg_zst(sevenzip, pkg_tmp, tmpdir)
            for f in glob.glob(os.path.join(tmpdir, "usr/lib/libcrypto.so.1.1*")):
                shutil.copy2(f, local_lib)

    if not unshield:
        if steamos:
            sevenzip = ensure_7zip(steamos)
            with tempfile.TemporaryDirectory(prefix="swg_unshield_") as tmpdir:
                pkg_tmp = os.path.join(tmpdir, "unshield.pkg.tar.zst")
                download_file(UNSHIELD_URL, pkg_tmp)
                _extract_arch_pkg_zst(sevenzip, pkg_tmp, tmpdir)
                shutil.copy2(os.path.join(tmpdir, "usr/bin/unshield"), local_unshield)
                os.chmod(local_unshield, 0o755)
                for f in glob.glob(os.path.join(tmpdir, "usr/lib/libunshield*")):
                    shutil.copy2(f, local_lib)
            unshield = local_unshield
        elif shutil.which("pacman"):
            try:
                subprocess.run(["sudo", "pacman", "-S", "--needed", "--noconfirm", "unshield"], check=True)
            except subprocess.CalledProcessError as exc:
                sys.exit(
                    f"Error: Failed to install 'unshield' via pacman ({exc}). "
                    "Run 'sudo pacman -Syu unshield' and re-run."
                )
            unshield = shutil.which("unshield")
        else:
            sys.exit("Error: unshield is required to unpack SWG cabinet files.")

    if not unshield:
        sys.exit("Error: unshield executable not found after installation.")
    return unshield


def ensure_iso_tools(steamos: bool) -> tuple[str, str]:
    return ensure_7zip(steamos), ensure_unshield(steamos)


def _match_iso_disc(fname: str, disc_num: int) -> bool:
    low = fname.lower()
    if not low.endswith(".iso"):
        return False
    if not any(tag in low for tag in ("galaxies", "disc", "disk", "cd", "swg")):
        return False
    if re.search(rf"(?:disc|disk|cd)[\s._-]*0?{disc_num}(?:[^0-9]|$)", low):
        return True
    # Only fall back to standalone numeric token if filename does not explicitly name another disc
    if re.search(r"(?:disc|disk|cd)[\s._-]*0?[1-9]", low):
        return False
    return bool(re.search(rf"(?:^|[^0-9])0?{disc_num}(?:[^0-9]|$)", low))


def find_or_prompt_iso(disc_num: int, search_dir: str) -> str:
    if os.path.isdir(search_dir):
        for root, dirs, files in os.walk(search_dir):
            rel = os.path.relpath(root, search_dir)
            depth = 0 if rel == "." else rel.count(os.sep) + 1
            if depth > 2:
                dirs[:] = []
                continue
            for f in sorted(files):
                if _match_iso_disc(f, disc_num):
                    return os.path.join(root, f)

    require_tty_for_prompt(f"SWG Retail Disc {disc_num} ISO path")
    while True:
        entered = input(f"Enter path to SWG Retail Disc {disc_num} ISO: ").strip().strip("\x27\"")
        entered = os.path.expanduser(entered)
        if os.path.isfile(entered):
            return entered
        print(f"  File not found: {entered}")


def extract_retail_isos(client_dir: str, search_dir: str, steamos: bool) -> None:
    sevenzip = ensure_7zip(steamos)
    unshield = ensure_unshield(steamos)
    disc1 = find_or_prompt_iso(1, search_dir)
    disc2 = find_or_prompt_iso(2, search_dir)
    disc3 = find_or_prompt_iso(3, search_dir)

    with tempfile.TemporaryDirectory(dir=client_dir, prefix=".swg_stage_") as stage_dir:
        cabs_dir = os.path.join(stage_dir, "cabs")
        unpacked_dir = os.path.join(stage_dir, "unpacked")
        os.makedirs(cabs_dir, exist_ok=True)
        os.makedirs(unpacked_dir, exist_ok=True)

        print("==> Extracting cabinet archives from ISOs...")
        extract_errors: list[str] = []
        for iso in (disc1, disc2, disc3):
            res = subprocess.run(
                [sevenzip, "e", "-y", "-r", f"-o{cabs_dir}", iso, "data*.cab", "data*.hdr", "DATA*.CAB", "DATA*.HDR"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.PIPE,
                text=True,
                check=False,
            )
            if res.returncode != 0 and res.stderr:
                extract_errors.append(f"{os.path.basename(iso)}: {res.stderr.strip()}")

        for fname in os.listdir(cabs_dir):
            if fname != fname.lower():
                os.replace(os.path.join(cabs_dir, fname), os.path.join(cabs_dir, fname.lower()))

        print("==> Unpacking .tre files from InstallShield cabinets...")
        env = os.environ.copy()
        local_lib = os.path.expanduser("~/.local/lib")
        if steamos or unshield.startswith(os.path.expanduser("~/.local/")):
            old_ld = env.get("LD_LIBRARY_PATH", "")
            env["LD_LIBRARY_PATH"] = f"{local_lib}:{old_ld}" if old_ld else local_lib

        data4 = os.path.join(cabs_dir, "data4.cab")
        data1 = os.path.join(cabs_dir, "data1.hdr")
        if os.path.exists(data4):
            res = subprocess.run(
                [unshield, "-d", unpacked_dir, "-g", "SWG Files", "x", data4],
                cwd=cabs_dir, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True, check=False,
            )
            if res.returncode != 0:
                res2 = subprocess.run(
                    [unshield, "-d", unpacked_dir, "x", data4],
                    cwd=cabs_dir, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True, check=False,
                )
                if res2.returncode != 0 and res2.stderr:
                    extract_errors.append(f"unshield data4.cab: {res2.stderr.strip()}")
        if os.path.exists(data1):
            res = subprocess.run(
                [unshield, "-d", unpacked_dir, "-g", "SWG Files", "x", data1],
                cwd=cabs_dir, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True, check=False,
            )
            if res.returncode != 0 and res.stderr:
                extract_errors.append(f"unshield data1.hdr: {res.stderr.strip()}")

        count = 0
        for root, _, files in os.walk(unpacked_dir):
            for f in files:
                if f.lower().endswith(".tre"):
                    shutil.move(os.path.join(root, f), os.path.join(client_dir, f.lower()))
                    count += 1

        if count == 0:
            if extract_errors:
                print("  Extraction diagnostics:")
                for err in extract_errors[:6]:
                    print(f"    {err}")
            sys.exit("Error: No .tre archives were extracted from the provided ISOs.")
        print(f"==> Deployed {count} retail .tre archives to {client_dir}.")


def build_base_env(runner_cfg: dict, prefix: str, wv2_win_dir: str = "") -> dict[str, str]:
    runner_type = runner_cfg.get("runner_type", "umu").lower()
    env = os.environ.copy()
    # Force XWayland/X11 driver in Proton to avoid Wayland DirectInput keyboard loss & blank WebView2 child DCs
    env["PROTON_ENABLE_WAYLAND"] = "0"
    env["PROTON_USE_XALIA"] = "0"
    env["WINEDEBUG"] = "-all,+err"
    if wv2_win_dir:
        env["WEBVIEW2_BROWSER_EXECUTABLE_FOLDER"] = wv2_win_dir
    env["WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS"] = WEBVIEW2_BROWSER_ARGS

    if runner_type == "umu":
        env["WINEPREFIX"] = os.path.expanduser(prefix)
        env.setdefault("GAMEID", "umu-default")
        env.setdefault("STORE", "none")
        proton = runner_cfg.get("proton_path") or detect_default_proton_path()
        if proton:
            expanded_proton = os.path.expanduser(proton)
            env["PROTONPATH"] = expanded_proton
            if is_native_proton_cachyos(expanded_proton):
                env.setdefault("UMU_NO_RUNTIME", "1")
    elif runner_type == "lutris":
        env["WINEPREFIX"] = os.path.expanduser(prefix)
    else:
        env["WINEPREFIX"] = resolve_wineprefix_for_wine_tools(prefix, runner_type)
    return env


def run_prefix_reg_command(runner_cfg: dict, prefix: str, reg_args: list[str]) -> None:
    runner_type = runner_cfg.get("runner_type", "umu").lower()
    env = build_base_env(runner_cfg, prefix)
    umu_bin = resolve_umu_bin() if runner_type == "umu" else None
    if umu_bin:
        subprocess.run([umu_bin, "reg"] + reg_args, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
    else:
        wine_bin = resolve_wine_bin(runner_cfg)
        env["WINEPREFIX"] = resolve_wineprefix_for_wine_tools(prefix, runner_type)
        subprocess.run([wine_bin, "reg"] + reg_args, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)


def _reg_escape(value: str) -> str:
    return value.replace("\\", "\\\\").replace('"', '\\"')


def build_prefix_reg_content(
    wv2_win_dir: str = "",
    wv2_version: str = "",
    launcher_exe: str = "",
    wv2_winver: str = "win7",
) -> str:
    """Builds a single Windows Registry Editor 5.00 payload for all Wine/WebView2 fixes."""
    winver = wv2_winver if wv2_winver in ("win7", "win10") else "win7"
    exe_names = ["*", "infinity-launcher.exe"]
    if launcher_exe:
        base = os.path.basename(launcher_exe.replace("\\", "/"))
        if base and base.lower() not in {e.lower() for e in exe_names}:
            exe_names.append(base)

    esc_args = _reg_escape(WEBVIEW2_BROWSER_ARGS)

    lines = [
        "Windows Registry Editor Version 5.00",
        "",
        "[HKEY_CURRENT_USER\\Software\\Wine\\Drivers]",
        '"Graphics"="x11"',
        "",
        "[HKEY_CURRENT_USER\\Software\\Wine\\DllOverrides]",
        '"d3d9"="native,builtin"',
        '"dinput8"="builtin,native"',
        "",
        "[HKEY_CURRENT_USER\\Software\\Wine\\AppDefaults\\msedgewebview2.exe]",
        f'"Version"="{_reg_escape(winver)}"',
        "",
        "[HKEY_CURRENT_USER\\Software\\Wine\\AppDefaults\\msedgewebview2.exe\\DllOverrides]",
        '"d3d11"="builtin"',
        '"dxgi"="builtin"',
        '"dcomp"=""',
        "",
        "[HKEY_CURRENT_USER\\Software\\Wine\\X11 Driver]",
        '"Managed"="Y"',
        '"Decorated"="Y"',
        '"GrabFullscreen"="N"',
        '"UseTakeFocus"="Y"',
        "",
        "[HKEY_LOCAL_MACHINE\\Software\\Policies\\Microsoft\\Edge\\WebView2\\AdditionalBrowserArguments]",
    ]
    for exe in exe_names:
        lines.append(f'"{_reg_escape(exe)}"="{esc_args}"')
    lines.append("")

    if wv2_win_dir:
        esc_dir = _reg_escape(wv2_win_dir)
        ver = _reg_escape(wv2_version or WEBVIEW2_DEFAULT_VERSION)

        lines.append("[HKEY_LOCAL_MACHINE\\Software\\Policies\\Microsoft\\Edge\\WebView2\\BrowserExecutableFolder]")
        for exe in exe_names:
            lines.append(f'"{_reg_escape(exe)}"="{esc_dir}"')
        lines.append("")

        lines.extend([
            "[HKEY_CURRENT_USER\\Environment]",
            f'"WEBVIEW2_BROWSER_EXECUTABLE_FOLDER"="{esc_dir}"',
            "",
            f"[HKEY_LOCAL_MACHINE\\SOFTWARE\\WOW6432Node\\Microsoft\\EdgeUpdate\\Clients\\{WV2_EDGEUPDATE_GUID}]",
            f'"pv"="{ver}"',
            f'"location"="{esc_dir}"',
            '"name"="Microsoft Edge WebView2 Runtime"',
            "",
            f"[HKEY_LOCAL_MACHINE\\SOFTWARE\\Microsoft\\EdgeUpdate\\Clients\\{WV2_EDGEUPDATE_GUID}]",
            f'"pv"="{ver}"',
            f'"location"="{esc_dir}"',
            '"name"="Microsoft Edge WebView2 Runtime"',
            "",
        ])

    return "\r\n".join(lines)


def apply_reg_content(runner_cfg: dict, prefix: str, reg_text: str) -> None:
    runner_type = runner_cfg.get("runner_type", "umu").lower()
    drive_c = resolve_drive_c(prefix, runner_type)
    win_temp = os.path.join(drive_c, "windows", "temp")
    os.makedirs(win_temp, exist_ok=True)
    reg_file = os.path.join(win_temp, "swg_infinity_fixes.reg")
    win_reg_path = r"C:\windows\temp\swg_infinity_fixes.reg"

    try:
        try:
            reg_text.encode("ascii")
            with open(reg_file, "w", encoding="utf-8", newline="") as f:
                f.write(reg_text)
        except UnicodeEncodeError:
            with open(reg_file, "w", encoding="utf-16", newline="") as f:
                f.write(reg_text)

        env = build_base_env(runner_cfg, prefix)
        umu_bin = resolve_umu_bin() if runner_type == "umu" else None
        if umu_bin:
            subprocess.run(
                [umu_bin, "regedit", "/s", win_reg_path],
                env=env,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                check=False,
            )
        else:
            wine_bin = resolve_wine_bin(runner_cfg)
            env["WINEPREFIX"] = resolve_wineprefix_for_wine_tools(prefix, runner_type)
            subprocess.run(
                [wine_bin, "regedit", "/s", win_reg_path],
                env=env,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                check=False,
            )
    finally:
        try:
            if os.path.exists(reg_file):
                os.remove(reg_file)
        except OSError:
            pass


def apply_prefix_registry_fixes(
    runner_cfg: dict,
    prefix: str,
    wv2_win_dir: str = "",
    wv2_version: str = "",
    launcher_exe: str = "",
    wv2_winver: str = "win7",
) -> None:
    """Applies Wine X11/DLL, WebView2 HKLM policy/EdgeUpdate, and focus fixes in one regedit import."""
    reg_text = build_prefix_reg_content(
        wv2_win_dir=wv2_win_dir,
        wv2_version=wv2_version,
        launcher_exe=launcher_exe,
        wv2_winver=wv2_winver,
    )
    apply_reg_content(runner_cfg, prefix, reg_text)


def init_prefix_overrides(runner_cfg: dict, prefix: str) -> None:
    runner_type = runner_cfg.get("runner_type", "umu").lower()
    env = build_base_env(runner_cfg, prefix)
    umu_bin = resolve_umu_bin() if runner_type == "umu" else None
    if umu_bin:
        subprocess.run([umu_bin, "wineboot", "-u"], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
    else:
        wine_bin = resolve_wine_bin(runner_cfg)
        wineboot_bin = resolve_wineboot_bin(wine_bin)
        env["WINEPREFIX"] = resolve_wineprefix_for_wine_tools(prefix, runner_type)
        env["WINEDLLOVERRIDES"] = "mscoree,mshtml="
        subprocess.run([wineboot_bin, "-u"], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)


def _resolve_nuget_webview2_version() -> str:
    try:
        req = urllib.request.Request(WEBVIEW2_NUGET_INDEX_URL, headers=HTTP_HEADERS)
        with urllib.request.urlopen(req, timeout=30.0) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
        versions = [v for v in payload.get("versions", []) if isinstance(v, str) and "-" not in v]
        v131 = [v for v in versions if v.startswith("131.")]
        if v131:
            return v131[-1]
        if versions:
            return versions[-1]
    except Exception:
        pass
    return WEBVIEW2_DEFAULT_VERSION


def ensure_webview2(
    runner_cfg: dict,
    prefix: str,
    steamos: bool = False,
    version: str | None = None,
) -> tuple[str, str, bool]:
    """
    Ensures the x64 Fixed WebView2 Runtime is extracted into `C:\\WebView2Runtime`.
    Returns `(wv2_win_dir, wv2_version, newly_installed)`.
    """
    del steamos  # pure-Python zipfile extraction needs no external 7z/unshield
    runner_type = runner_cfg.get("runner_type", "umu").lower()
    drive_c = resolve_drive_c(prefix, runner_type)
    os.makedirs(drive_c, exist_ok=True)
    wv2_dir = os.path.join(drive_c, "WebView2Runtime")
    ver_marker = os.path.join(wv2_dir, ".wv2_version")

    def find_wv2_win_path() -> str:
        if os.path.isdir(wv2_dir):
            for root, _, files in os.walk(wv2_dir):
                if any(f.lower() == "msedgewebview2.exe" for f in files):
                    rel = os.path.relpath(root, drive_c).replace("/", "\\")
                    return f"C:\\{rel}"
        return ""

    def detect_installed_ver(win_path: str) -> str:
        if os.path.isfile(ver_marker):
            try:
                txt = Path(ver_marker).read_text(encoding="utf-8", errors="ignore").strip()
                if txt:
                    return txt
            except OSError:
                pass
        if os.path.isdir(wv2_dir):
            for entry in os.listdir(wv2_dir):
                if re.fullmatch(r"\d+\.\d+\.\d+\.\d+", entry):
                    return entry
        base = os.path.basename(win_path.replace("\\", "/"))
        if re.fullmatch(r"\d+\.\d+\.\d+\.\d+", base):
            return base
        return WEBVIEW2_DEFAULT_VERSION

    existing = find_wv2_win_path()
    if existing:
        installed_ver = detect_installed_ver(existing)
        if not version or installed_ver == version:
            return existing, installed_ver, False

    target_ver = version or WEBVIEW2_DEFAULT_VERSION
    if existing and version and target_ver != detect_installed_ver(existing):
        shutil.rmtree(wv2_dir, ignore_errors=True)
    os.makedirs(wv2_dir, exist_ok=True)

    with tempfile.TemporaryDirectory(dir=drive_c, prefix=".wv2_stage_") as stage_dir:
        nupkg_path = os.path.join(stage_dir, "webview2.nupkg")
        unpacked_dir = os.path.join(stage_dir, "unpacked")
        os.makedirs(unpacked_dir, exist_ok=True)

        print(f"==> Downloading & extracting WebView2 Runtime ({target_ver}) into C:\\WebView2Runtime...")
        candidate_urls = [
            (target_ver, WEBVIEW2_NUGET_V3_TEMPLATE.format(ver=target_ver.lower())),
            (
                target_ver,
                WEBVIEW2_NUGET_URL
                if target_ver == WEBVIEW2_DEFAULT_VERSION
                else f"https://www.nuget.org/api/v2/package/WebView2.Runtime.X64/{target_ver}",
            ),
        ]
        downloaded_ver = target_ver
        downloaded = False
        last_err: Exception | None = None
        for ver_cand, url in candidate_urls:
            try:
                download_file(url, nupkg_path)
                downloaded_ver = ver_cand
                downloaded = True
                break
            except (urllib.error.URLError, OSError) as exc:
                last_err = exc

        if not downloaded:
            resolved_ver = _resolve_nuget_webview2_version()
            if resolved_ver != target_ver:
                try:
                    fallback_url = WEBVIEW2_NUGET_V3_TEMPLATE.format(ver=resolved_ver.lower())
                    print(f"    Retrying with NuGet index version {resolved_ver}...")
                    download_file(fallback_url, nupkg_path)
                    downloaded_ver = resolved_ver
                    downloaded = True
                except (urllib.error.URLError, OSError) as exc:
                    last_err = exc

        if not downloaded:
            sys.exit(f"Error: Failed to download WebView2 Runtime package: {last_err}")

        with zipfile.ZipFile(nupkg_path, "r") as zf:
            zf.extractall(unpacked_dir)

        src_dir = None
        for root, _, files in os.walk(unpacked_dir):
            if any(f.lower() == "msedgewebview2.exe" for f in files):
                src_dir = root
                break
        if not src_dir:
            sys.exit("Error: msedgewebview2.exe not found inside downloaded WebView2 package.")
        shutil.copytree(src_dir, wv2_dir, dirs_exist_ok=True)
        Path(ver_marker).write_text(downloaded_ver + "\n", encoding="utf-8")

    return find_wv2_win_path(), downloaded_ver, True


def ensure_vcredist(runner_cfg: dict, prefix: str, force: bool = False) -> None:
    """Provisions VC++ 2015-2022 (x86 for Sentinel anti-cheat, x64 for Infinity Launcher)."""
    runner_type = runner_cfg.get("runner_type", "umu").lower()
    drive_c = resolve_drive_c(prefix, runner_type)
    os.makedirs(drive_c, exist_ok=True)
    marker = os.path.join(drive_c, ".vcredist_2022_installed")
    if not force and os.path.isfile(marker):
        return

    win_temp = os.path.join(drive_c, "windows", "temp")
    os.makedirs(win_temp, exist_ok=True)
    env = build_base_env(runner_cfg, prefix)
    umu_bin = resolve_umu_bin() if runner_type == "umu" else None
    wine_bin = resolve_wine_bin(runner_cfg) if not umu_bin else ""
    if not umu_bin:
        env["WINEPREFIX"] = resolve_wineprefix_for_wine_tools(prefix, runner_type)

    print("==> Provisioning Visual C++ 2015-2022 Redistributables (x86 & x64 for Sentinel/Launcher)...")
    all_ok = True
    for arch, url in (("x86", VCREDIST_X86_URL), ("x64", VCREDIST_X64_URL)):
        exe_name = f"vc_redist.{arch}.exe"
        host_exe = os.path.join(win_temp, exe_name)
        win_exe = rf"C:\windows\temp\{exe_name}"
        try:
            download_file(url, host_exe)
            cmd = [umu_bin or wine_bin, win_exe, "/install", "/quiet", "/norestart"]
            res = subprocess.run(cmd, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
            if res.returncode not in (0, 3010, 1638):
                print(f"    Warning: {exe_name} exited with code {res.returncode}.")
                all_ok = False
        except Exception as exc:
            print(f"    Warning: Could not provision {exe_name} ({exc}).")
            all_ok = False
        finally:
            try:
                if os.path.exists(host_exe):
                    os.remove(host_exe)
            except OSError:
                pass

    if all_ok:
        try:
            Path(marker).write_text("installed\n", encoding="utf-8")
        except OSError:
            pass


def find_infinity_launcher(prefix: str, runner_type: str = "umu", configured_exe: str = "") -> str:
    drive_c = resolve_drive_c(prefix, runner_type)
    candidates: list[Path] = []

    if configured_exe and os.path.isfile(configured_exe):
        candidates.append(Path(configured_exe))

    search_roots = [
        Path(drive_c) / "Games" / "InfinityLauncher",
        Path(drive_c) / "Program Files" / "Infinity Launcher",
        Path(drive_c) / "Program Files (x86)" / "Infinity Launcher",
        Path(drive_c) / "Program Files" / "SWG Infinity",
        Path(drive_c) / "Games" / "SWGInfinity",
        Path(drive_c) / "users",
    ]

    for base in search_roots:
        if not base.is_dir():
            continue
        for p in base.rglob("*.exe"):
            low = p.name.lower()
            if low in LAUNCHER_EXE_NAMES and "setup" not in low and "uninstall" not in low:
                candidates.append(p)

    if not candidates:
        return ""

    newest = max(set(candidates), key=lambda p: p.stat().st_mtime)
    return str(newest)


def find_swg_client_exe(client_dir: str) -> str:
    if not client_dir or not os.path.isdir(client_dir):
        return ""
    for name in ("SWGEmu.exe", "SwgClient_r.exe", "SwgClient.exe"):
        candidate = os.path.join(client_dir, name)
        if os.path.isfile(candidate):
            return candidate
    for root, _, files in os.walk(client_dir):
        for f in files:
            if f.lower() in SWG_CLIENT_EXE_NAMES:
                return os.path.join(root, f)
    return ""


def _win_path_to_drive_c(win_path: str, drive_c: str) -> str | None:
    if not isinstance(win_path, str):
        return None
    norm = win_path.strip()
    if len(norm) >= 3 and norm[0].lower() == "c" and norm[1] == ":":
        rel = norm[2:].lstrip("\\/").replace("\\", os.sep)
        return os.path.join(drive_c, rel)
    if os.path.isabs(norm) and os.path.isdir(norm):
        return norm
    return None


def _extract_install_paths_from_json(obj: object) -> list[str]:
    paths: list[str] = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            if isinstance(v, str) and any(tok in k.lower() for tok in ("install", "game", "client", "swg", "path", "dir")):
                paths.append(v)
            else:
                paths.extend(_extract_install_paths_from_json(v))
    elif isinstance(obj, list):
        for item in obj:
            paths.extend(_extract_install_paths_from_json(item))
    return paths


def find_swg_game_dir(prefix: str, runner_type: str = "umu", fallback_client_dir: str = "") -> str:
    """Locates the active SWG Infinity game directory (checking launcher state, C:\\Games\\SWGInfinity, C:\\SWG)."""
    drive_c = resolve_drive_c(prefix, runner_type)
    candidates: list[str] = []

    users_dir = os.path.join(drive_c, "users")
    if os.path.isdir(users_dir):
        for state_glob in (
            os.path.join(users_dir, "*", "AppData", "Roaming", "SWG Infinity", "launcher-state.json"),
            os.path.join(users_dir, "*", "AppData", "Local", "SWG Infinity", "launcher-state.json"),
        ):
            for state_file in glob.glob(state_glob):
                try:
                    data = json.loads(Path(state_file).read_text(encoding="utf-8", errors="ignore"))
                    for raw_path in _extract_install_paths_from_json(data):
                        mapped = _win_path_to_drive_c(raw_path, drive_c)
                        if mapped:
                            candidates.append(mapped)
                except Exception:
                    pass

    candidates.extend([
        os.path.join(drive_c, "Games", "SWGInfinity"),
        os.path.join(drive_c, "SWG"),
    ])
    if fallback_client_dir:
        candidates.append(fallback_client_dir)

    for cand in candidates:
        if cand and os.path.isdir(cand):
            for name in ("SWGEmu.exe", "SwgClient_r.exe", "SwgClient.exe"):
                if os.path.isfile(os.path.join(cand, name)):
                    return cand

    games_root = os.path.join(drive_c, "Games")
    if os.path.isdir(games_root):
        for root, dirs, files in os.walk(games_root):
            rel = os.path.relpath(root, games_root)
            depth = 0 if rel == "." else rel.count(os.sep) + 1
            if depth > 3:
                dirs[:] = []
                continue
            if any(f.lower() in SWG_CLIENT_EXE_NAMES for f in files):
                return root

    if fallback_client_dir and os.path.isdir(fallback_client_dir):
        return fallback_client_dir
    return ""


def install_infinity_launcher(
    runner_cfg: dict,
    prefix: str,
    steamos: bool,
    wv2_win_dir: str = "",
) -> None:
    print("\nInfinity Launcher executable was not found in this prefix.")
    require_tty_for_prompt("Infinity Launcher Setup (.exe) path")
    while True:
        entered = input("Enter path to downloaded Infinity Launcher Setup (.exe): ").strip().strip("\x27\"")
        entered = os.path.expanduser(entered)
        if os.path.isfile(entered):
            break
        print(f"  File not found: {entered}")

    runner_type = runner_cfg.get("runner_type", "umu").lower()
    drive_c = resolve_drive_c(prefix, runner_type)
    os.makedirs(drive_c, exist_ok=True)
    sevenzip = ensure_7zip(steamos)
    target_dir = os.path.join(drive_c, "Games", "InfinityLauncher")
    os.makedirs(target_dir, exist_ok=True)

    extracted_ok = False
    with tempfile.TemporaryDirectory(dir=drive_c, prefix=".inf_setup_") as stage_dir:
        try:
            print("==> Inspecting Infinity Launcher installer archive...")
            subprocess.run(
                [sevenzip, "x", "-y", f"-o{stage_dir}", entered],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                check=False,
            )
            for root, _, files in os.walk(stage_dir):
                for f in files:
                    low = f.lower()
                    if low in ("app-64.7z", "app-32.7z"):
                        subprocess.run(
                            [sevenzip, "x", "-y", f"-o{target_dir}", os.path.join(root, f)],
                            stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL,
                            check=True,
                        )
                        extracted_ok = True
                        break
                    if low in LAUNCHER_EXE_NAMES and "setup" not in low:
                        shutil.copytree(
                            root,
                            target_dir,
                            dirs_exist_ok=True,
                            ignore=shutil.ignore_patterns("$PLUGINSDIR", "$R0", "*.nsi"),
                        )
                        extracted_ok = True
                        break
                if extracted_ok:
                    break
        except Exception:
            extracted_ok = False

    if extracted_ok:
        print(f"==> Extracted Infinity Launcher directly to {target_dir}")
        return

    env = build_base_env(runner_cfg, prefix, wv2_win_dir=wv2_win_dir)
    umu_bin = resolve_umu_bin() if runner_type == "umu" else None
    if umu_bin:
        print("==> Running Infinity Launcher Setup via umu-run (keep a non-Program-Files C:\\Games install path)...")
        subprocess.run([umu_bin, entered], env=env, check=False)
    else:
        wine_bin = resolve_wine_bin(runner_cfg)
        env["WINEPREFIX"] = resolve_wineprefix_for_wine_tools(prefix, runner_type)
        print("==> Running Infinity Launcher Setup under Wine (keep a non-Program-Files C:\\Games install path)...")
        subprocess.run([wine_bin, entered], env=env, check=False)


def build_runner_command(runner_cfg: dict, exe_path: str, virtual_desktop: str | None = None) -> list[str]:
    runner_type = runner_cfg.get("runner_type", "umu").lower()
    wine_bin = resolve_wine_bin(runner_cfg)

    if runner_type == "lutris":
        lutris_bin = shutil.which("lutris")
        if not lutris_bin:
            sys.exit("Error: 'lutris' binary not found in PATH.")
        slug = runner_cfg.get("lutris_slug") or "star-wars-galaxies-infinity"
        return [lutris_bin, f"lutris:rungame/{slug}"]

    target_args = [exe_path]
    if virtual_desktop:
        target_args = ["explorer", f"/desktop=SWGInfinity,{virtual_desktop}", exe_path]

    if runner_type == "umu":
        umu_bin = resolve_umu_bin()
        if not umu_bin:
            sys.exit("Error: 'umu-run' not found in PATH or ~/.local/bin (install umu-launcher or switch runner to 'wine').")
        return [umu_bin] + target_args

    return [wine_bin] + target_args


def launch_direct_client(
    runner_cfg: dict,
    prefix: str,
    client_dir: str,
    virtual_desktop: str | None = None,
) -> None:
    """Launches SWGEmu.exe / SwgClient_r.exe directly, bypassing the WebView2 launcher."""
    runner_type = runner_cfg.get("runner_type", "umu").lower()
    game_dir = find_swg_game_dir(prefix, runner_type, fallback_client_dir=client_dir) or client_dir
    client_exe = find_swg_client_exe(game_dir)
    if not client_exe:
        sys.exit(f"Error: SWGEmu.exe / SwgClient_r.exe not found in {game_dir}. Run the launcher first to patch.")

    print("WARNING: --direct bypasses Infinity Launcher and Sentinel anti-cheat (sentinel-injector.exe); live login/anti-cheat checks may require launching via Infinity Launcher.")
    env = build_base_env(runner_cfg, prefix)
    cmd = build_runner_command(runner_cfg, client_exe, virtual_desktop=virtual_desktop)
    print(f"==> Launching SWG client directly: {client_exe}")
    stdin_fd, stdout_fd, stderr_fd, log_fh = open_safe_stdio(os.path.join(client_dir, "client.log"))
    try:
        subprocess.run(
            cmd,
            env=env,
            cwd=os.path.dirname(client_exe),
            stdin=stdin_fd,
            stdout=stdout_fd,
            stderr=stderr_fd,
            check=False,
        )
    finally:
        if log_fh is not None:
            log_fh.close()
        cleanup_prefix_wineserver(runner_cfg, prefix)


def _save_runner_config(cfg_path: str, cfg: dict, persisted_runner_type: str | None = None) -> None:
    to_write = dict(cfg)
    if persisted_runner_type:
        to_write["runner_type"] = persisted_runner_type
    with open(cfg_path, "w", encoding="utf-8") as f:
        json.dump(to_write, f, indent=2)


def launch_official_launcher(
    runner_cfg: dict,
    prefix: str,
    client_dir: str,
    keep_launcher: bool = False,
    virtual_desktop: str | None = None,
    wv2_version: str | None = None,
    wv2_winver: str = "win7",
    cfg_file: str = "",
    persisted_runner_type: str | None = None,
) -> None:
    runner_type = runner_cfg.get("runner_type", "umu").lower()
    steamos = runner_cfg.get("is_steamos", is_steamos())

    wv2_win_dir, resolved_wv2_ver, newly_installed_wv2 = ensure_webview2(
        runner_cfg, prefix, steamos, version=wv2_version
    )
    launcher_exe = find_infinity_launcher(prefix, runner_type, runner_cfg.get("launcher_exe", ""))

    if not launcher_exe or not os.path.isfile(launcher_exe):
        install_infinity_launcher(runner_cfg, prefix, steamos, wv2_win_dir=wv2_win_dir)
        launcher_exe = find_infinity_launcher(prefix, runner_type)
        if not launcher_exe:
            sys.exit("Error: Infinity Launcher executable still not found after installation.")

    if newly_installed_wv2:
        apply_prefix_registry_fixes(
            runner_cfg,
            prefix,
            wv2_win_dir=wv2_win_dir,
            wv2_version=resolved_wv2_ver,
            launcher_exe=launcher_exe,
            wv2_winver=wv2_winver,
        )

    if runner_cfg.get("launcher_exe") != launcher_exe:
        runner_cfg["launcher_exe"] = launcher_exe
        target_cfg = cfg_file or os.path.join(client_dir, "runner_config.json")
        if os.path.exists(target_cfg):
            _save_runner_config(target_cfg, runner_cfg, persisted_runner_type=persisted_runner_type)

    # Clear any stale hung WebView2 process from an earlier session
    kill_launcher_and_webview2(launcher_exe, prefix=prefix, quiet=True)

    env = build_base_env(runner_cfg, prefix, wv2_win_dir=wv2_win_dir)
    cmd = build_runner_command(runner_cfg, launcher_exe, virtual_desktop=virtual_desktop)

    print(f"==> Launching Infinity Launcher via {runner_type}: {launcher_exe}")
    if runner_type != "lutris" and not keep_launcher:
        print("    (Auto-closing launcher/WebView2 5s after SWG client starts; press Ctrl+C to force-stop launcher)")

    stdin_fd, stdout_fd, stderr_fd, log_fh = open_safe_stdio(os.path.join(client_dir, "launcher.log"))
    try:
        if runner_type == "lutris":
            subprocess.run(cmd, env=env, stdin=stdin_fd, stdout=stdout_fd, stderr=stderr_fd, check=False)
            return

        proc = subprocess.Popen(
            cmd,
            env=env,
            stdin=stdin_fd,
            stdout=stdout_fd,
            stderr=stderr_fd,
            start_new_session=True,
        )
        game_was_running = is_swg_client_running(prefix)
        game_detected_at = None
        launcher_closed_for_game = False

        def handle_interrupt(_signum, _frame):
            print("\n==> Interrupt received; closing Infinity Launcher & WebView2...")
            kill_launcher_and_webview2(launcher_exe, prefix=prefix, quiet=True)
            if proc.poll() is None:
                try:
                    os.killpg(proc.pid, signal.SIGTERM)
                except ProcessLookupError:
                    pass
            sys.exit(0)

        prev_sigint = signal.signal(signal.SIGINT, handle_interrupt)
        prev_sigterm = signal.signal(signal.SIGTERM, handle_interrupt)

        try:
            while proc.poll() is None:
                if not keep_launcher and not launcher_closed_for_game:
                    running_now = is_swg_client_running(prefix)
                    if running_now and not game_was_running:
                        if game_detected_at is None:
                            game_detected_at = time.monotonic()
                            print("==> SWG client detected; closing minimized WebView2 launcher in 5s to keep focus clean...")
                        elif time.monotonic() - game_detected_at >= 5.0:
                            kill_launcher_and_webview2(launcher_exe, prefix=prefix, quiet=False)
                            launcher_closed_for_game = True
                            break
                    elif not running_now:
                        game_was_running = False
                        game_detected_at = None
                time.sleep(1.0)
        finally:
            signal.signal(signal.SIGINT, prev_sigint)
            signal.signal(signal.SIGTERM, prev_sigterm)
            cleanup_prefix_wineserver(runner_cfg, prefix, launcher_exe=launcher_exe)
    finally:
        if log_fh is not None:
            log_fh.close()


def run_initial_setup(
    script_source_dir: str,
    force_isos: bool = False,
    runner_override: str | None = None,
    resolution: tuple[int, int] | None = None,
    borderless: bool = False,
    wv2_version: str | None = None,
    wv2_winver: str = "win7",
) -> tuple[str, dict]:
    steamos = is_steamos()
    require_tty_for_prompt("initial SWG Infinity setup")

    default_prefix = os.path.expanduser("~/Games/SWG-Infinity")
    entered = input(f"\nEnter prefix destination path [{default_prefix}]: ").strip()
    prefix = os.path.expanduser(entered) if entered else default_prefix

    default_runner = "umu" if resolve_umu_bin() else "wine"
    runner_type = (
        runner_override
        or input(f"Compatibility layer to launch with [umu / wine / lutris] (default: {default_runner}): ").strip().lower()
        or default_runner
    )
    lutris_slug = ""
    proton_path = ""
    if runner_type == "lutris":
        lutris_slug = input("Lutris game slug [star-wars-galaxies-infinity]: ").strip() or "star-wars-galaxies-infinity"
    elif runner_type == "umu":
        detected_proton = detect_default_proton_path()
        prompt_hint = f" [{detected_proton}]" if detected_proton else " (leave blank for default)"
        entered_proton = input(f"PROTONPATH{prompt_hint}: ").strip()
        proton_path = os.path.expanduser(entered_proton) if entered_proton else detected_proton

    if runner_type == "wine" or (runner_type == "umu" and not resolve_umu_bin()):
        wine_bin, _ = ensure_wine_runner(steamos)
    else:
        wine_bin = resolve_wine_bin()

    runner_cfg = {
        "runner_type": runner_type,
        "wine_bin": wine_bin,
        "wine_prefix": prefix,
        "launcher_exe": "",
        "lutris_slug": lutris_slug,
        "proton_path": proton_path,
        "is_steamos": steamos,
        "fixes_version": FIXES_VERSION,
        "webview2_winver": wv2_winver,
    }

    print(f"==> Initializing prefix at {prefix}...")
    init_prefix_overrides(runner_cfg, prefix)
    wv2_win_dir, resolved_wv2_ver, _ = ensure_webview2(runner_cfg, prefix, steamos, version=wv2_version)
    ensure_vcredist(runner_cfg, prefix)

    drive_c = resolve_drive_c(prefix, runner_type)
    client_dir = os.path.join(drive_c, "SWG")
    os.makedirs(client_dir, exist_ok=True)

    launcher_exe = find_infinity_launcher(prefix, runner_type)
    if not launcher_exe:
        apply_prefix_registry_fixes(
            runner_cfg,
            prefix,
            wv2_win_dir=wv2_win_dir,
            wv2_version=resolved_wv2_ver,
            wv2_winver=wv2_winver,
        )
        install_infinity_launcher(runner_cfg, prefix, steamos, wv2_win_dir=wv2_win_dir)
        launcher_exe = find_infinity_launcher(prefix, runner_type)

    print("==> Applying Wine WebView2/X11 focus & EdgeUpdate registry fixes...")
    apply_prefix_registry_fixes(
        runner_cfg,
        prefix,
        wv2_win_dir=wv2_win_dir,
        wv2_version=resolved_wv2_ver,
        launcher_exe=launcher_exe,
        wv2_winver=wv2_winver,
    )

    configure_swg_display(client_dir, resolution=resolution, borderless=borderless, cleanup_dxvk=True)

    has_bottom_tre = os.path.exists(os.path.join(client_dir, "bottom.tre"))
    if force_isos:
        extract_retail_isos(client_dir, script_source_dir, steamos)
    elif not has_bottom_tre:
        print("\nNote: The official Infinity Launcher downloads all required game files automatically.")
        choice = input("Extract base retail .tre files from 3-disc ISOs instead? [y/N]: ").strip() or "N"
        if choice.lower().startswith("y"):
            extract_retail_isos(client_dir, script_source_dir, steamos)

    runner_cfg["launcher_exe"] = launcher_exe
    cfg_path = os.path.join(client_dir, "runner_config.json")
    _save_runner_config(cfg_path, runner_cfg)

    wrapper_script = sync_wrapper_script_to_client_dir(client_dir)
    create_desktop_shortcut(client_dir, launcher_exe=launcher_exe or "", script_path=wrapper_script)

    return client_dir, runner_cfg


def main() -> None:
    parser = argparse.ArgumentParser(description="SWG Infinity Official Launcher Wrapper")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    parser.add_argument("--setup", action="store_true", help="Run prefix/ISO/launcher setup wizard")
    parser.add_argument("--extract-isos", action="store_true", help="Re-extract retail SWG ISOs into C:\\SWG")
    parser.add_argument("--reinstall-launcher", action="store_true", help="Re-unpack/install a new launcher setup .exe")
    parser.add_argument("--runner", choices=["wine", "umu", "lutris"], help="Override compatibility layer for this launch")
    parser.add_argument("--direct", action="store_true", help="Launch SWGEmu.exe directly, bypassing WebView2 launcher & Sentinel")
    parser.add_argument("--kill", action="store_true", help="Kill any hung Infinity Launcher / WebView2 processes and exit")
    parser.add_argument("--fix-prefix", action="store_true", help="Re-apply Wine registry, WebView2 HKLM policy, and SWG display fixes")
    parser.add_argument("--create-shortcut", action="store_true", help="Create or refresh Desktop & App Menu shortcuts with the Infinity Launcher icon and exit")
    parser.add_argument("--keep-launcher", action="store_true", help="Keep launcher open after SWG client starts")
    parser.add_argument("--resolution", metavar="WxH", help="Force SWG window resolution (e.g. 1920x1080)")
    parser.add_argument("--borderless", action="store_true", help="Use borderless windowed mode instead of decorated window")
    parser.add_argument(
        "--virtual-desktop",
        nargs="?",
        const="auto",
        default=None,
        metavar="WxH",
        help="Run inside a Wine virtual desktop (optional WxH, defaults to monitor resolution)",
    )
    parser.add_argument(
        "--webview2-winver",
        choices=["win7", "win10"],
        default=None,
        help="Wine Windows version spoof for msedgewebview2.exe (default: win7)",
    )
    parser.add_argument(
        "--webview2-version",
        help=f"Pin a specific WebView2 Runtime x64 version (default: {WEBVIEW2_DEFAULT_VERSION})",
    )
    parser.add_argument(
        "--install-vcredist",
        action="store_true",
        help="Install/repair Visual C++ 2015-2022 (x86 & x64) in the prefix",
    )
    args = parser.parse_args()

    script_dir = os.path.dirname(os.path.abspath(__file__))
    cfg_file = os.path.join(script_dir, "runner_config.json")

    if args.kill:
        runner_cfg = {}
        if os.path.exists(cfg_file):
            with open(cfg_file, "r", encoding="utf-8") as f:
                runner_cfg = json.load(f)
        prefix = runner_cfg.get("wine_prefix") or os.path.expanduser("~/Games/SWG-Infinity")
        kill_launcher_and_webview2(runner_cfg.get("launcher_exe", ""), prefix=prefix, quiet=False)
        cleanup_prefix_wineserver(runner_cfg, prefix, launcher_exe=runner_cfg.get("launcher_exe", ""))
        print("==> Cleanup complete.")
        return

    resolution = parse_resolution(args.resolution) if args.resolution else None

    virtual_desktop = None
    if args.virtual_desktop:
        if args.virtual_desktop == "auto":
            w, h = resolution or detect_screen_resolution()
            virtual_desktop = f"{w}x{h}"
        else:
            w, h = parse_resolution(args.virtual_desktop)
            virtual_desktop = f"{w}x{h}"

    if args.setup or not os.path.exists(cfg_file):
        wv2_winver = args.webview2_winver or "win7"
        client_dir, runner_cfg = run_initial_setup(
            script_dir,
            force_isos=args.extract_isos,
            runner_override=args.runner,
            resolution=resolution,
            borderless=args.borderless,
            wv2_version=args.webview2_version,
            wv2_winver=wv2_winver,
        )
        cfg_file = os.path.join(client_dir, "runner_config.json")
        persisted_runner_type = runner_cfg.get("runner_type")
    else:
        client_dir = script_dir
        with open(cfg_file, "r", encoding="utf-8") as f:
            runner_cfg = json.load(f)
        persisted_runner_type = runner_cfg.get("runner_type", "umu")
        if args.extract_isos:
            extract_retail_isos(client_dir, script_dir, runner_cfg.get("is_steamos", is_steamos()))

    effective_cfg = dict(runner_cfg)
    if args.runner:
        effective_cfg["runner_type"] = args.runner

    prefix = effective_cfg.get("wine_prefix") or os.path.expanduser("~/Games/SWG-Infinity")
    runner_type = effective_cfg.get("runner_type", "umu").lower()
    steamos = effective_cfg.get("is_steamos", is_steamos())
    wv2_winver = args.webview2_winver or runner_cfg.get("webview2_winver") or "win7"

    if args.create_shortcut:
        launcher_exe = find_infinity_launcher(prefix, runner_type, effective_cfg.get("launcher_exe", "")) or ""
        wrapper_script = sync_wrapper_script_to_client_dir(client_dir)
        create_desktop_shortcut(client_dir, launcher_exe=launcher_exe, script_path=wrapper_script)
        return

    # Automatically migrate existing prefixes to apply WebView2/X11/VC++/display/shortcut updates
    needs_migration = runner_cfg.get("fixes_version", 0) < FIXES_VERSION
    if (
        args.fix_prefix
        or needs_migration
        or args.resolution
        or args.borderless
        or args.webview2_winver
        or args.webview2_version
        or args.install_vcredist
    ):
        if args.install_vcredist or needs_migration or args.fix_prefix:
            ensure_vcredist(effective_cfg, prefix, force=args.install_vcredist)
        wv2_win_dir, resolved_wv2_ver, _ = ensure_webview2(
            effective_cfg, prefix, steamos, version=args.webview2_version
        )
        launcher_exe = find_infinity_launcher(prefix, runner_type, effective_cfg.get("launcher_exe", "")) or ""
        print("==> Applying Wine WebView2/X11 focus fixes and syncing SWG display configs...")
        apply_prefix_registry_fixes(
            effective_cfg,
            prefix,
            wv2_win_dir=wv2_win_dir,
            wv2_version=resolved_wv2_ver,
            launcher_exe=launcher_exe,
            wv2_winver=wv2_winver,
        )
        configure_swg_display(
            client_dir,
            resolution=resolution,
            borderless=args.borderless,
            cleanup_dxvk=(needs_migration or args.fix_prefix),
        )
        game_dir = find_swg_game_dir(prefix, runner_type, fallback_client_dir=client_dir)
        if game_dir and os.path.realpath(game_dir) != os.path.realpath(client_dir):
            configure_swg_display(
                game_dir,
                resolution=resolution,
                borderless=args.borderless,
                cleanup_dxvk=(needs_migration or args.fix_prefix),
            )
        if needs_migration or args.fix_prefix or args.webview2_winver:
            if needs_migration or args.fix_prefix:
                wrapper_script = sync_wrapper_script_to_client_dir(client_dir)
                create_desktop_shortcut(client_dir, launcher_exe=launcher_exe, script_path=wrapper_script)
                runner_cfg["fixes_version"] = FIXES_VERSION
            if args.webview2_winver:
                runner_cfg["webview2_winver"] = args.webview2_winver
            _save_runner_config(cfg_file, runner_cfg, persisted_runner_type=persisted_runner_type)

    if args.reinstall_launcher:
        wv2_win_dir, _, _ = ensure_webview2(effective_cfg, prefix, steamos, version=args.webview2_version)
        install_infinity_launcher(effective_cfg, prefix, steamos, wv2_win_dir=wv2_win_dir)
        launcher_exe = find_infinity_launcher(prefix, runner_type) or ""
        runner_cfg["launcher_exe"] = launcher_exe
        effective_cfg["launcher_exe"] = launcher_exe
        _save_runner_config(cfg_file, runner_cfg, persisted_runner_type=persisted_runner_type)
        wrapper_script = sync_wrapper_script_to_client_dir(client_dir)
        create_desktop_shortcut(client_dir, launcher_exe=launcher_exe, script_path=wrapper_script)

    if args.direct:
        launch_direct_client(effective_cfg, prefix, client_dir, virtual_desktop=virtual_desktop)
    else:
        launch_official_launcher(
            effective_cfg,
            prefix,
            client_dir,
            keep_launcher=args.keep_launcher,
            virtual_desktop=virtual_desktop,
            wv2_version=args.webview2_version,
            wv2_winver=wv2_winver,
            cfg_file=cfg_file,
            persisted_runner_type=persisted_runner_type,
        )


if __name__ == "__main__":
    main()
