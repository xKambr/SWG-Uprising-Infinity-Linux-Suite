#!/usr/bin/env python3
"""
SWG Infinity - Installer & Official Launcher Wrapper (CachyOS / SteamOS)
Version: 2.2.0

Extracts retail SWG ISOs, provisions DXVK/Wine overrides & WebView2 Fixed Runtime,
unpacks or installs the official Infinity Launcher, creates an XDG desktop shortcut
with the extracted Infinity Launcher icon, and launches it via umu-run (Proton),
Wine, or Lutris with hardened WebView2/X11 focus fixes and SWG display sync.
"""

# ==============================================================================
# CHANGELOG / VERSION HISTORY
# ==============================================================================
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
import urllib.request
from pathlib import Path

__version__ = "2.2.0"
FIXES_VERSION = 3  # Increment when prefix/config/shortcut migration should re-run automatically

WINE_PORTABLE_URL = "https://github.com/Kron4ek/Wine-Builds/releases/download/9.0/wine-9.0-staging-amd64.tar.xz"
DXVK_URL = "https://github.com/doitsujin/dxvk/releases/download/v2.3/dxvk-2.3.tar.gz"
SEVENZIP_URL = "https://www.7-zip.org/a/7z2408-linux-x64.tar.xz"
OPENSSL11_URL = "https://archive.archlinux.org/packages/o/openssl-1.1/openssl-1.1-1.1.1.w-1-x86_64.pkg.tar.zst"
UNSHIELD_URL = "https://archive.archlinux.org/packages/u/unshield/unshield-1.5.1-1-x86_64.pkg.tar.zst"
WEBVIEW2_NUGET_URL = "https://www.nuget.org/api/v2/package/WebView2.Runtime.X64/131.0.2903.112"

HTTP_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    "Accept": "*/*",
}

WEBVIEW2_BROWSER_ARGS = (
    "--no-sandbox --disable-gpu --disable-gpu-compositing --disable-gpu-sandbox "
    "--disable-direct-composition --disable-dev-shm-usage "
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

SWG_CLIENT_REGEX = r"SwgClient(_r)?\.exe"


def is_steamos() -> bool:
    if os.path.exists("/etc/os-release"):
        with open("/etc/os-release", "r", encoding="utf-8", errors="ignore") as f:
            return "steamos" in f.read().lower()
    return False


def resolve_drive_c(prefix: str, runner_type: str = "umu") -> str:
    pfx_drive_c = os.path.join(prefix, "pfx", "drive_c")
    direct_drive_c = os.path.join(prefix, "drive_c")
    if runner_type == "umu" or os.path.isdir(pfx_drive_c):
        return pfx_drive_c
    return direct_drive_c


def resolve_wineprefix_for_wine_tools(prefix: str, runner_type: str = "umu") -> str:
    if runner_type == "umu" or os.path.isdir(os.path.join(prefix, "pfx")):
        return os.path.join(prefix, "pfx")
    return prefix


def is_swg_client_running() -> bool:
    res = subprocess.run(
        ["pgrep", "-if", SWG_CLIENT_REGEX],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        check=False,
    )
    return res.returncode == 0


def kill_launcher_and_webview2(launcher_exe: str = "", quiet: bool = False):
    """Terminates hung Infinity Launcher and WebView2 processes without touching SwgClient."""
    patterns = [r"msedgewebview2\.exe"]
    if launcher_exe:
        patterns.append(re.escape(os.path.basename(launcher_exe)))
    else:
        patterns.extend(re.escape(name) for name in LAUNCHER_EXE_NAMES)

    combined = "|".join(sorted(set(patterns)))
    check = subprocess.run(
        ["pgrep", "-if", combined],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        check=False,
    )
    if check.returncode != 0:
        return

    if not quiet:
        print("==> Stopping Infinity Launcher & WebView2 processes...")
    subprocess.run(["pkill", "-TERM", "-if", combined], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
    time.sleep(1.5)
    subprocess.run(["pkill", "-KILL", "-if", combined], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)


def cleanup_prefix_wineserver(runner_cfg: dict, prefix: str, launcher_exe: str = ""):
    """Terminates hung WebView2 processes, and kills wineserver only if no SwgClient is active."""
    kill_launcher_and_webview2(launcher_exe, quiet=True)
    if is_swg_client_running():
        return

    runner_type = runner_cfg.get("runner_type", "umu").lower()
    wine_bin = runner_cfg.get("wine_bin") or shutil.which("wine") or "wine"
    wineserver = shutil.which("wineserver") or os.path.join(os.path.dirname(wine_bin), "wineserver")
    if shutil.which(wineserver) or os.path.isfile(wineserver):
        env = os.environ.copy()
        env["WINEPREFIX"] = resolve_wineprefix_for_wine_tools(prefix, runner_type)
        subprocess.run([wineserver, "-k"], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)


def detect_screen_resolution() -> tuple:
    """Detects primary monitor resolution (width, height), defaulting to 1920x1080."""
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

    if shutil.which("kscreen-doctor"):
        try:
            out = subprocess.check_output(["kscreen-doctor", "-o"], text=True, stderr=subprocess.DEVNULL, timeout=5)
            m = re.search(r"(\d+)x(\d+)@\d+\*", out)
            if m:
                return int(m.group(1)), int(m.group(2))
        except Exception:
            pass

    return 1920, 1080


def parse_resolution(res_str: str) -> tuple:
    m = re.fullmatch(r"\s*(\d+)\s*[xX]\s*(\d+)\s*", res_str or "")
    if not m:
        sys.exit(f"Error: Invalid resolution '{res_str}'. Expected format like 1920x1080.")
    return int(m.group(1)), int(m.group(2))


def upsert_swg_cfg(cfg_path: str, updates: dict):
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
    for s_name, s_lines in sections:
        if not s_lines:
            continue
        if out_lines and out_lines[-1].strip() != "":
            out_lines.append("")
        out_lines.extend(s_lines)

    with open(cfg_path, "w", encoding="utf-8") as f:
        f.write("\n".join(out_lines).rstrip() + "\n")


def configure_swg_display(client_dir: str, resolution: tuple = None, borderless: bool = False):
    """Writes valid DXVK config and synchronizes SWG user.cfg & options.cfg for clean windowed focus."""
    if not os.path.isdir(client_dir):
        return

    dxvk_conf = os.path.join(client_dir, "dxvk.conf")
    with open(dxvk_conf, "w", encoding="utf-8") as f:
        f.write(
            "# SWG Infinity DXVK D3D9 configuration\n"
            "d3d9.enableDialogMode = True\n"
        )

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
        # Validate IHDR chunk right after the 8-byte PNG signature
        if start + 24 <= len(data) and data[start + 12 : start + 16] == b"IHDR":
            width, height = struct.unpack(">II", data[start + 16 : start + 24])
            # Walk chunks cleanly to find exact IEND boundary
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
                    # Prefer square-ish app icons up to 1024x1024 with largest dimensions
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


def extract_launcher_icon(launcher_exe: str, icon_base_dir: str = None) -> str:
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
    sevenzip = next((shutil.which(c) for c in ("7z", "7za", "7zz", os.path.expanduser("~/.local/bin/7zz")) if shutil.which(c)), None)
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
    applications_dir: str = None,
    desktop_dir: str = None,
    icon_base_dir: str = None,
) -> list:
    """Creates XDG application menu and Desktop .desktop shortcuts with the Infinity Launcher icon."""
    wrapper_script = script_path or os.path.join(client_dir, "infinity_2.py")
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
    """Copies the currently running script into C:\\SWG\\infinity_2.py so shortcuts stay up to date."""
    dest_script = os.path.join(client_dir, "infinity_2.py")
    curr_script = os.path.abspath(__file__)
    if os.path.isdir(client_dir) and os.path.abspath(curr_script) != os.path.abspath(dest_script):
        shutil.copy2(curr_script, dest_script)
        os.chmod(dest_script, 0o755)
    return dest_script if os.path.isfile(dest_script) else curr_script


def detect_default_proton_path() -> str:
    compat_dirs = [
        os.path.expanduser("~/.local/share/Steam/compatibilitytools.d"),
        os.path.expanduser("~/.steam/root/compatibilitytools.d"),
    ]
    preferred = ("GE-Proton11-14", "GE-Proton11-13", "GE-Proton11", "Proton-CachyOS", "UMU-Proton-10")
    found = []
    for d in compat_dirs:
        if os.path.isdir(d):
            for entry in os.listdir(d):
                full = os.path.join(d, entry)
                if os.path.isdir(full) and "proton" in entry.lower():
                    found.append((entry, full))
    for tag in preferred:
        for name, full in sorted(found, reverse=True):
            if tag.lower() in name.lower():
                return full
    return found[0][1] if found else ""


def download_file(url: str, dest: str, headers: dict = None):
    req = urllib.request.Request(url, headers=headers or HTTP_HEADERS)
    with urllib.request.urlopen(req, timeout=180.0) as resp, open(dest, "wb") as out:
        shutil.copyfileobj(resp, out, length=262144)


def ensure_wine_runner(steamos: bool) -> tuple:
    if steamos:
        runner_dir = os.path.expanduser("~/.local/share/wine-runners")
        runner_ver = "wine-9.0-staging-amd64"
        wine_bin = os.path.join(runner_dir, runner_ver, "bin", "wine")
        wineboot_bin = os.path.join(runner_dir, runner_ver, "bin", "wineboot")
        if not os.path.isfile(wine_bin):
            os.makedirs(runner_dir, exist_ok=True)
            tar_tmp = f"/tmp/{runner_ver}.tar.xz"
            download_file(WINE_PORTABLE_URL, tar_tmp)
            subprocess.run(["tar", "-xf", tar_tmp, "-C", runner_dir], check=True)
            os.remove(tar_tmp)
        return wine_bin, wineboot_bin

    wine_bin = shutil.which("wine")
    if not wine_bin:
        if shutil.which("pacman"):
            subprocess.run(["sudo", "pacman", "-S", "--needed", "--noconfirm", "wine", "wine-gecko", "wine-mono"], check=True)
            wine_bin = shutil.which("wine")
        else:
            sys.exit("Error: Wine is not installed. Please install Wine and re-run.")
    wineboot_bin = shutil.which("wineboot") or f"{wine_bin}boot"
    return wine_bin, wineboot_bin


def ensure_iso_tools(steamos: bool) -> tuple:
    local_bin = os.path.expanduser("~/.local/bin")
    local_lib = os.path.expanduser("~/.local/lib")
    os.makedirs(local_bin, exist_ok=True)
    os.makedirs(local_lib, exist_ok=True)
    os.environ["PATH"] = f"{local_bin}:{os.environ.get('PATH', '')}"

    sevenzip = next((shutil.which(c) for c in ("7z", "7za", "7zz", os.path.join(local_bin, "7zz")) if shutil.which(c)), None)
    if not sevenzip:
        if steamos:
            tar_tmp = "/tmp/7z.tar.xz"
            download_file(SEVENZIP_URL, tar_tmp)
            subprocess.run(["tar", "-xf", tar_tmp, "-C", local_bin, "7zz"], check=True)
            os.remove(tar_tmp)
            sevenzip = os.path.join(local_bin, "7zz")
            os.chmod(sevenzip, 0o755)
        elif shutil.which("pacman"):
            subprocess.run(["sudo", "pacman", "-S", "--needed", "--noconfirm", "p7zip"], check=True)
            sevenzip = shutil.which("7z") or shutil.which("7za")
        else:
            sys.exit("Error: 7z / p7zip is required to extract archives.")

    if steamos and not os.path.exists(os.path.join(local_lib, "libcrypto.so.1.1")):
        pkg_tmp = "/tmp/openssl11.pkg.tar.zst"
        download_file(OPENSSL11_URL, pkg_tmp)
        subprocess.run(f"\"{sevenzip}\" x -y -so \"{pkg_tmp}\" 2>/dev/null | tar -xf - -C /tmp", shell=True, check=True)
        for f in glob.glob("/tmp/usr/lib/libcrypto.so.1.1*"):
            shutil.copy2(f, local_lib)
        shutil.rmtree("/tmp/usr", ignore_errors=True)
        os.remove(pkg_tmp)

    unshield = os.path.join(local_bin, "unshield") if os.path.exists(os.path.join(local_bin, "unshield")) else shutil.which("unshield")
    if not unshield:
        if steamos:
            pkg_tmp = "/tmp/unshield.pkg.tar.zst"
            download_file(UNSHIELD_URL, pkg_tmp)
            subprocess.run(f"\"{sevenzip}\" x -y -so \"{pkg_tmp}\" 2>/dev/null | tar -xf - -C /tmp", shell=True, check=True)
            shutil.copy2("/tmp/usr/bin/unshield", os.path.join(local_bin, "unshield"))
            os.chmod(os.path.join(local_bin, "unshield"), 0o755)
            for f in glob.glob("/tmp/usr/lib/libunshield*"):
                shutil.copy2(f, local_lib)
            shutil.rmtree("/tmp/usr", ignore_errors=True)
            os.remove(pkg_tmp)
            unshield = os.path.join(local_bin, "unshield")
        elif shutil.which("pacman"):
            subprocess.run(["sudo", "pacman", "-S", "--needed", "--noconfirm", "unshield"], check=True)
            unshield = shutil.which("unshield")
        else:
            sys.exit("Error: unshield is required to unpack SWG cabinet files.")

    return sevenzip, unshield


def find_or_prompt_iso(disc_num: int, search_dir: str) -> str:
    for root, _, files in os.walk(search_dir):
        if root[len(search_dir):].count(os.sep) > 2:
            continue
        for f in sorted(files):
            low = f.lower()
            if low.endswith(".iso") and str(disc_num) in low and ("galaxies" in low or "disc" in low or "swg" in low):
                return os.path.join(root, f)

    while True:
        entered = input(f"Enter path to SWG Retail Disc {disc_num} ISO: ").strip().strip("\x27\"")
        entered = os.path.expanduser(entered)
        if os.path.isfile(entered):
            return entered
        print(f"  File not found: {entered}")


def extract_retail_isos(client_dir: str, search_dir: str, steamos: bool):
    sevenzip, unshield = ensure_iso_tools(steamos)
    disc1 = find_or_prompt_iso(1, search_dir)
    disc2 = find_or_prompt_iso(2, search_dir)
    disc3 = find_or_prompt_iso(3, search_dir)

    stage_dir = os.path.join(client_dir, ".swg_stage_tmp")
    cabs_dir = os.path.join(stage_dir, "cabs")
    unpacked_dir = os.path.join(stage_dir, "unpacked")
    shutil.rmtree(stage_dir, ignore_errors=True)
    os.makedirs(cabs_dir, exist_ok=True)
    os.makedirs(unpacked_dir, exist_ok=True)

    try:
        print("==> Extracting cabinet archives from ISOs...")
        for iso in (disc1, disc2, disc3):
            subprocess.run(
                [sevenzip, "e", "-y", f"-o{cabs_dir}", iso, "data*.cab", "data*.hdr", "DATA*.CAB", "DATA*.HDR"],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )

        for fname in os.listdir(cabs_dir):
            if fname != fname.lower():
                os.replace(os.path.join(cabs_dir, fname), os.path.join(cabs_dir, fname.lower()))

        print("==> Unpacking .tre files from InstallShield cabinets...")
        env = os.environ.copy()
        local_lib = os.path.expanduser("~/.local/lib")
        env["LD_LIBRARY_PATH"] = f"{local_lib}:{env.get('LD_LIBRARY_PATH', '')}"

        data4 = os.path.join(cabs_dir, "data4.cab")
        data1 = os.path.join(cabs_dir, "data1.hdr")
        if os.path.exists(data4):
            res = subprocess.run([unshield, "-d", unpacked_dir, "-g", "SWG Files", "x", data4], cwd=cabs_dir, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            if res.returncode != 0:
                subprocess.run([unshield, "-d", unpacked_dir, "x", data4], cwd=cabs_dir, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if os.path.exists(data1):
            subprocess.run([unshield, "-d", unpacked_dir, "-g", "SWG Files", "x", data1], cwd=cabs_dir, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

        count = 0
        for root, _, files in os.walk(unpacked_dir):
            for f in files:
                if f.lower().endswith(".tre"):
                    shutil.move(os.path.join(root, f), os.path.join(client_dir, f.lower()))
                    count += 1

        if count == 0:
            sys.exit("Error: No .tre archives were extracted from the provided ISOs.")
        print(f"==> Deployed {count} retail .tre archives to {client_dir}.")
    finally:
        shutil.rmtree(stage_dir, ignore_errors=True)


def build_base_env(runner_cfg: dict, prefix: str, wv2_win_dir: str = "") -> dict:
    runner_type = runner_cfg.get("runner_type", "umu").lower()
    env = os.environ.copy()
    # Force XWayland/X11 driver in Proton to avoid Wayland DirectInput keyboard loss
    env["PROTON_ENABLE_WAYLAND"] = "0"
    env["PROTON_USE_XALIA"] = "0"
    env["WINEDEBUG"] = "-all,+err"
    if wv2_win_dir:
        env["WEBVIEW2_BROWSER_EXECUTABLE_FOLDER"] = wv2_win_dir
    env["WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS"] = WEBVIEW2_BROWSER_ARGS

    if runner_type == "umu":
        env["WINEPREFIX"] = prefix
        env.setdefault("GAMEID", "umu-default")
        env.setdefault("STORE", "none")
        if runner_cfg.get("proton_path"):
            env["PROTONPATH"] = os.path.expanduser(runner_cfg["proton_path"])
    elif runner_type == "lutris":
        env["WINEPREFIX"] = prefix
    else:
        env["WINEPREFIX"] = resolve_wineprefix_for_wine_tools(prefix, runner_type)
    return env


def run_prefix_reg_command(runner_cfg: dict, prefix: str, reg_args: list):
    runner_type = runner_cfg.get("runner_type", "umu").lower()
    env = build_base_env(runner_cfg, prefix)
    if runner_type == "umu" and shutil.which("umu-run"):
        subprocess.run(["umu-run", "reg"] + reg_args, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
    else:
        wine_bin = runner_cfg.get("wine_bin") or shutil.which("wine") or "wine"
        env["WINEPREFIX"] = resolve_wineprefix_for_wine_tools(prefix, runner_type)
        subprocess.run([wine_bin, "reg"] + reg_args, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)


def apply_prefix_registry_fixes(runner_cfg: dict, prefix: str):
    """Applies Wine DLL, WebView2 Win7/DirectComposition, and X11 focus/WM registry fixes."""
    run_prefix_reg_command(
        runner_cfg, prefix,
        ["add", r"HKCU\Software\Wine\DllOverrides", "/v", "d3d9", "/d", "native,builtin", "/f"],
    )
    run_prefix_reg_command(
        runner_cfg, prefix,
        ["add", r"HKCU\Software\Wine\DllOverrides", "/v", "dinput8", "/d", "builtin,native", "/f"],
    )

    run_prefix_reg_command(
        runner_cfg, prefix,
        ["add", r"HKCU\Software\Wine\AppDefaults\msedgewebview2.exe", "/v", "Version", "/d", "win7", "/f"],
    )
    for dll, mode in (("d3d11", "builtin"), ("dxgi", "builtin"), ("dcomp", "")):
        run_prefix_reg_command(
            runner_cfg, prefix,
            ["add", r"HKCU\Software\Wine\AppDefaults\msedgewebview2.exe\DllOverrides", "/v", dll, "/d", mode, "/f"],
        )

    for key, val in (
        ("Managed", "Y"),
        ("Decorated", "Y"),
        ("GrabFullscreen", "N"),
        ("UseTakeFocus", "Y"),
    ):
        run_prefix_reg_command(
            runner_cfg, prefix,
            ["add", r"HKCU\Software\Wine\X11 Driver", "/v", key, "/d", val, "/f"],
        )


def init_prefix_overrides(runner_cfg: dict, prefix: str):
    runner_type = runner_cfg.get("runner_type", "umu").lower()
    env = build_base_env(runner_cfg, prefix)
    if runner_type == "umu" and shutil.which("umu-run"):
        subprocess.run(["umu-run", "wineboot", "-u"], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
    else:
        wine_bin = runner_cfg.get("wine_bin") or shutil.which("wine") or "wine"
        wineboot_bin = shutil.which("wineboot") or os.path.join(os.path.dirname(wine_bin), "wineboot")
        env["WINEPREFIX"] = resolve_wineprefix_for_wine_tools(prefix, runner_type)
        env["WINEDLLOVERRIDES"] = "mscoree,mshtml="
        subprocess.run([wineboot_bin, "-u"], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)

    apply_prefix_registry_fixes(runner_cfg, prefix)


def ensure_webview2(runner_cfg: dict, prefix: str, steamos: bool) -> str:
    runner_type = runner_cfg.get("runner_type", "umu").lower()
    drive_c = resolve_drive_c(prefix, runner_type)
    wv2_dir = os.path.join(drive_c, "WebView2Runtime")

    def find_wv2_win_path() -> str:
        if os.path.isdir(wv2_dir):
            for root, _, files in os.walk(wv2_dir):
                if any(f.lower() == "msedgewebview2.exe" for f in files):
                    rel = os.path.relpath(root, drive_c).replace("/", "\\")
                    return f"C:\\{rel}"
        return ""

    existing = find_wv2_win_path()
    if existing:
        return existing

    sevenzip, _ = ensure_iso_tools(steamos)
    stage_dir = "/tmp/wv2_nuget_provision"
    nupkg_path = os.path.join(stage_dir, "webview2.nupkg")
    unpacked_dir = os.path.join(stage_dir, "unpacked")
    shutil.rmtree(stage_dir, ignore_errors=True)
    os.makedirs(unpacked_dir, exist_ok=True)
    os.makedirs(wv2_dir, exist_ok=True)

    try:
        print("==> Downloading & extracting WebView2 Runtime (131.0.2903.112) into C:\\WebView2Runtime...")
        download_file(WEBVIEW2_NUGET_URL, nupkg_path)
        subprocess.run([sevenzip, "x", "-y", f"-o{unpacked_dir}", nupkg_path], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
        src_dir = None
        for root, _, files in os.walk(unpacked_dir):
            if any(f.lower() == "msedgewebview2.exe" for f in files):
                src_dir = root
                break
        if not src_dir:
            sys.exit("Error: msedgewebview2.exe not found inside downloaded WebView2 package.")
        shutil.copytree(src_dir, wv2_dir, dirs_exist_ok=True)
    finally:
        shutil.rmtree(stage_dir, ignore_errors=True)

    apply_prefix_registry_fixes(runner_cfg, prefix)
    return find_wv2_win_path()


def find_infinity_launcher(prefix: str, runner_type: str = "umu", configured_exe: str = "") -> str:
    drive_c = resolve_drive_c(prefix, runner_type)
    candidates = []

    if configured_exe and os.path.isfile(configured_exe):
        candidates.append(Path(configured_exe))

    search_roots = [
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
        return None

    newest = max(set(candidates), key=lambda p: p.stat().st_mtime)
    return str(newest)


def find_swg_client_exe(client_dir: str) -> str:
    for name in ("SwgClient_r.exe", "SWGEmu.exe", "SwgClient.exe"):
        candidate = os.path.join(client_dir, name)
        if os.path.isfile(candidate):
            return candidate
    for root, _, files in os.walk(client_dir):
        for f in files:
            if f.lower() in ("swgclient_r.exe", "swgclient.exe"):
                return os.path.join(root, f)
    return ""


def install_infinity_launcher(runner_cfg: dict, prefix: str, steamos: bool):
    print("\nInfinity Launcher executable was not found in this prefix.")
    while True:
        entered = input("Enter path to downloaded Infinity Launcher Setup (.exe): ").strip().strip("\x27\"")
        entered = os.path.expanduser(entered)
        if os.path.isfile(entered):
            break
        print(f"  File not found: {entered}")

    runner_type = runner_cfg.get("runner_type", "umu").lower()
    drive_c = resolve_drive_c(prefix, runner_type)
    sevenzip, _ = ensure_iso_tools(steamos)
    stage_dir = "/tmp/infinity_setup_unpack"
    target_dir = os.path.join(drive_c, "Program Files", "Infinity Launcher")
    shutil.rmtree(stage_dir, ignore_errors=True)
    os.makedirs(target_dir, exist_ok=True)

    extracted_ok = False
    try:
        print("==> Inspecting Infinity Launcher installer archive...")
        subprocess.run([sevenzip, "x", "-y", f"-o{stage_dir}", entered], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for root, _, files in os.walk(stage_dir):
            for f in files:
                low = f.lower()
                if low in ("app-64.7z", "app-32.7z"):
                    subprocess.run([sevenzip, "x", "-y", f"-o{target_dir}", os.path.join(root, f)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
                    extracted_ok = True
                    break
                elif low in LAUNCHER_EXE_NAMES and "setup" not in low:
                    shutil.copytree(root, target_dir, dirs_exist_ok=True)
                    extracted_ok = True
                    break
            if extracted_ok:
                break
    except Exception:
        extracted_ok = False
    finally:
        shutil.rmtree(stage_dir, ignore_errors=True)

    if extracted_ok:
        print(f"==> Extracted Infinity Launcher directly to {target_dir}")
        return

    env = build_base_env(runner_cfg, prefix)
    if runner_type == "umu" and shutil.which("umu-run"):
        print("==> Running Infinity Launcher Setup via umu-run (keep the default C:\\ install path)...")
        subprocess.run(["umu-run", entered], env=env, check=False)
    else:
        wine_bin = runner_cfg.get("wine_bin") or shutil.which("wine") or "wine"
        print("==> Running Infinity Launcher Setup under Wine (keep the default C:\\ install path)...")
        subprocess.run([wine_bin, entered], env=env, check=False)


def build_runner_command(runner_cfg: dict, exe_path: str, virtual_desktop: str = None) -> list:
    runner_type = runner_cfg.get("runner_type", "umu").lower()
    wine_bin = runner_cfg.get("wine_bin") or shutil.which("wine") or "wine"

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
        umu_bin = shutil.which("umu-run")
        if not umu_bin:
            sys.exit("Error: 'umu-run' not found in PATH (install umu-launcher or switch runner to 'wine').")
        return [umu_bin] + target_args

    return [wine_bin] + target_args


def launch_direct_client(runner_cfg: dict, prefix: str, client_dir: str, virtual_desktop: str = None):
    """Launches SwgClient_r.exe directly, bypassing the WebView2 launcher."""
    client_exe = find_swg_client_exe(client_dir)
    if not client_exe:
        sys.exit(f"Error: SwgClient_r.exe not found in {client_dir}. Run the launcher once to patch first.")

    env = build_base_env(runner_cfg, prefix)
    cmd = build_runner_command(runner_cfg, client_exe, virtual_desktop=virtual_desktop)
    print(f"==> Launching SWG client directly: {client_exe}")
    try:
        subprocess.run(cmd, env=env, cwd=os.path.dirname(client_exe), check=False)
    finally:
        cleanup_prefix_wineserver(runner_cfg, prefix)


def launch_official_launcher(
    runner_cfg: dict,
    prefix: str,
    client_dir: str,
    keep_launcher: bool = False,
    virtual_desktop: str = None,
):
    runner_type = runner_cfg.get("runner_type", "umu").lower()
    steamos = runner_cfg.get("is_steamos", is_steamos())

    wv2_win_dir = ensure_webview2(runner_cfg, prefix, steamos)
    launcher_exe = find_infinity_launcher(prefix, runner_type, runner_cfg.get("launcher_exe", ""))

    if not launcher_exe or not os.path.isfile(launcher_exe):
        install_infinity_launcher(runner_cfg, prefix, steamos)
        launcher_exe = find_infinity_launcher(prefix, runner_type)
        if not launcher_exe:
            sys.exit("Error: Infinity Launcher executable still not found after installation.")

    if runner_cfg.get("launcher_exe") != launcher_exe:
        runner_cfg["launcher_exe"] = launcher_exe
        cfg_file = os.path.join(client_dir, "runner_config.json")
        if os.path.exists(cfg_file):
            with open(cfg_file, "w", encoding="utf-8") as f:
                json.dump(runner_cfg, f, indent=2)

    # Clear any stale hung WebView2 process from an earlier session
    kill_launcher_and_webview2(launcher_exe, quiet=True)

    env = build_base_env(runner_cfg, prefix, wv2_win_dir=wv2_win_dir)
    cmd = build_runner_command(runner_cfg, launcher_exe, virtual_desktop=virtual_desktop)

    print(f"==> Launching Infinity Launcher via {runner_type}: {launcher_exe}")
    if not keep_launcher:
        print("    (Auto-closing launcher/WebView2 5s after SwgClient starts; press Ctrl+C to force-stop launcher)")

    proc = subprocess.Popen(cmd, env=env, start_new_session=True)
    game_was_running = is_swg_client_running()
    game_detected_at = None
    launcher_closed_for_game = False

    def handle_interrupt(_signum, _frame):
        print("\n==> Interrupt received; closing Infinity Launcher & WebView2...")
        kill_launcher_and_webview2(launcher_exe, quiet=True)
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
                running_now = is_swg_client_running()
                if running_now and not game_was_running:
                    if game_detected_at is None:
                        game_detected_at = time.monotonic()
                        print("==> SwgClient detected; closing minimized WebView2 launcher in 5s to keep focus clean...")
                    elif time.monotonic() - game_detected_at >= 5.0:
                        kill_launcher_and_webview2(launcher_exe, quiet=False)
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


def run_initial_setup(
    script_source_dir: str,
    force_isos: bool = False,
    runner_override: str = None,
    resolution: tuple = None,
    borderless: bool = False,
) -> tuple:
    steamos = is_steamos()
    wine_bin, _ = ensure_wine_runner(steamos)

    default_prefix = os.path.expanduser("~/Games/SWG-Infinity")
    entered = input(f"\nEnter prefix destination path [{default_prefix}]: ").strip()
    prefix = os.path.expanduser(entered) if entered else default_prefix

    default_runner = "umu" if shutil.which("umu-run") else "wine"
    runner_type = runner_override or input(f"Compatibility layer to launch with [umu / wine / lutris] (default: {default_runner}): ").strip().lower() or default_runner
    lutris_slug = ""
    proton_path = ""
    if runner_type == "lutris":
        lutris_slug = input("Lutris game slug [star-wars-galaxies-infinity]: ").strip() or "star-wars-galaxies-infinity"
    elif runner_type == "umu":
        detected_proton = detect_default_proton_path()
        prompt_hint = f" [{detected_proton}]" if detected_proton else " (leave blank for default)"
        entered_proton = input(f"PROTONPATH{prompt_hint}: ").strip()
        proton_path = os.path.expanduser(entered_proton) if entered_proton else detected_proton

    runner_cfg = {
        "runner_type": runner_type,
        "wine_bin": wine_bin,
        "wine_prefix": prefix,
        "launcher_exe": "",
        "lutris_slug": lutris_slug,
        "proton_path": proton_path,
        "is_steamos": steamos,
        "fixes_version": FIXES_VERSION,
    }

    print(f"==> Initializing prefix at {prefix}...")
    init_prefix_overrides(runner_cfg, prefix)
    ensure_webview2(runner_cfg, prefix, steamos)

    drive_c = resolve_drive_c(prefix, runner_type)
    client_dir = os.path.join(drive_c, "SWG")
    os.makedirs(client_dir, exist_ok=True)

    print("==> Provisioning DXVK 2.3 (x32)...")
    dxvk_tmp = "/tmp/dxvk.tar.gz"
    download_file(DXVK_URL, dxvk_tmp)
    subprocess.run(["tar", "-xzf", dxvk_tmp, "-C", "/tmp"], check=True)
    for dll in ("d3d9.dll", "dxgi.dll"):
        src = f"/tmp/dxvk-2.3/x32/{dll}"
        if os.path.exists(src):
            shutil.copy2(src, os.path.join(client_dir, dll))
    shutil.rmtree("/tmp/dxvk-2.3", ignore_errors=True)
    os.remove(dxvk_tmp)

    configure_swg_display(client_dir, resolution=resolution, borderless=borderless)

    has_bottom_tre = os.path.exists(os.path.join(client_dir, "bottom.tre"))
    if force_isos or not has_bottom_tre:
        choice = input("\nExtract base retail .tre files from ISOs now? [Y/n]: ").strip() or "Y"
        if choice.lower().startswith("y"):
            extract_retail_isos(client_dir, script_source_dir, steamos)

    launcher_exe = find_infinity_launcher(prefix, runner_type)
    if not launcher_exe:
        install_infinity_launcher(runner_cfg, prefix, steamos)
        launcher_exe = find_infinity_launcher(prefix, runner_type)

    runner_cfg["launcher_exe"] = launcher_exe
    cfg_path = os.path.join(client_dir, "runner_config.json")
    with open(cfg_path, "w", encoding="utf-8") as f:
        json.dump(runner_cfg, f, indent=2)

    wrapper_script = sync_wrapper_script_to_client_dir(client_dir)
    create_desktop_shortcut(client_dir, launcher_exe=launcher_exe or "", script_path=wrapper_script)

    return client_dir, runner_cfg


def main():
    parser = argparse.ArgumentParser(description="SWG Infinity Official Launcher Wrapper")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    parser.add_argument("--setup", action="store_true", help="Run prefix/ISO/launcher setup wizard")
    parser.add_argument("--extract-isos", action="store_true", help="Re-extract retail SWG ISOs into C:\\SWG")
    parser.add_argument("--reinstall-launcher", action="store_true", help="Re-unpack/install a new launcher setup .exe")
    parser.add_argument("--runner", choices=["wine", "umu", "lutris"], help="Override compatibility layer for this launch")
    parser.add_argument("--direct", action="store_true", help="Launch SwgClient_r.exe directly, bypassing WebView2 launcher")
    parser.add_argument("--kill", action="store_true", help="Kill any hung Infinity Launcher / WebView2 processes and exit")
    parser.add_argument("--fix-prefix", action="store_true", help="Re-apply Wine registry, DXVK, and SWG display fixes")
    parser.add_argument("--create-shortcut", action="store_true", help="Create or refresh Desktop & App Menu shortcuts with the Infinity Launcher icon and exit")
    parser.add_argument("--keep-launcher", action="store_true", help="Keep launcher open after SwgClient starts")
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
    args = parser.parse_args()

    script_dir = os.path.dirname(os.path.abspath(__file__))
    cfg_file = os.path.join(script_dir, "runner_config.json")

    if args.kill:
        runner_cfg = {}
        if os.path.exists(cfg_file):
            with open(cfg_file, "r", encoding="utf-8") as f:
                runner_cfg = json.load(f)
        prefix = runner_cfg.get("wine_prefix") or os.path.expanduser("~/Games/SWG-Infinity")
        kill_launcher_and_webview2(runner_cfg.get("launcher_exe", ""), quiet=False)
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
        client_dir, runner_cfg = run_initial_setup(
            script_dir,
            force_isos=args.extract_isos,
            runner_override=args.runner,
            resolution=resolution,
            borderless=args.borderless,
        )
    else:
        client_dir = script_dir
        with open(cfg_file, "r", encoding="utf-8") as f:
            runner_cfg = json.load(f)
        if args.extract_isos:
            extract_retail_isos(client_dir, script_dir, is_steamos())

    if args.runner:
        runner_cfg["runner_type"] = args.runner

    prefix = runner_cfg.get("wine_prefix") or os.path.expanduser("~/Games/SWG-Infinity")
    runner_type = runner_cfg.get("runner_type", "umu").lower()

    if args.create_shortcut:
        launcher_exe = find_infinity_launcher(prefix, runner_type, runner_cfg.get("launcher_exe", "")) or ""
        wrapper_script = sync_wrapper_script_to_client_dir(client_dir)
        create_desktop_shortcut(client_dir, launcher_exe=launcher_exe, script_path=wrapper_script)
        return

    # Automatically migrate existing prefixes to apply WebView2/X11/DXVK/display/shortcut updates
    needs_migration = runner_cfg.get("fixes_version", 0) < FIXES_VERSION
    if args.fix_prefix or needs_migration or args.resolution or args.borderless:
        print("==> Applying Wine WebView2/X11 focus fixes and syncing SWG display configs...")
        apply_prefix_registry_fixes(runner_cfg, prefix)
        configure_swg_display(client_dir, resolution=resolution, borderless=args.borderless)
        if needs_migration or args.fix_prefix:
            launcher_exe = find_infinity_launcher(prefix, runner_type, runner_cfg.get("launcher_exe", "")) or ""
            wrapper_script = sync_wrapper_script_to_client_dir(client_dir)
            create_desktop_shortcut(client_dir, launcher_exe=launcher_exe, script_path=wrapper_script)
            runner_cfg["fixes_version"] = FIXES_VERSION
            with open(cfg_file, "w", encoding="utf-8") as f:
                json.dump(runner_cfg, f, indent=2)

    if args.reinstall_launcher:
        install_infinity_launcher(runner_cfg, prefix, runner_cfg.get("is_steamos", is_steamos()))
        launcher_exe = find_infinity_launcher(prefix, runner_type) or ""
        runner_cfg["launcher_exe"] = launcher_exe
        with open(cfg_file, "w", encoding="utf-8") as f:
            json.dump(runner_cfg, f, indent=2)
        wrapper_script = sync_wrapper_script_to_client_dir(client_dir)
        create_desktop_shortcut(client_dir, launcher_exe=launcher_exe, script_path=wrapper_script)

    if args.direct:
        launch_direct_client(runner_cfg, prefix, client_dir, virtual_desktop=virtual_desktop)
    else:
        launch_official_launcher(
            runner_cfg,
            prefix,
            client_dir,
            keep_launcher=args.keep_launcher,
            virtual_desktop=virtual_desktop,
        )


if __name__ == "__main__":
    main()
