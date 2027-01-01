#!/usr/bin/env python3
"""
SWG Uprising - Installer & Official Launcher Wrapper (CachyOS / SteamOS)
Version: 2.4.1

Self-contained setup wizard and launcher wrapper for Star Wars Galaxies Uprising
on CachyOS, SteamOS, and desktop Linux. Extracts retail SWG ISOs, provisions Wine
X11/DLL and registry overrides plus KDE KWin dropdown-popup window rules, unpacks
or installs the Electron-based Uprising Launcher (32-bit Classic, 64-bit Preview,
or both side-by-side), preserves the launcher's built-in DXVK v3.x renderer,
enforces borderless windowed + multi-instance settings in `user.cfg` and
`options.cfg`, creates application menu & Desktop shortcuts with the launcher icon,
and launches via Wine (default), umu-run (Proton), or Lutris.
"""

# ==============================================================================
# CHANGELOG / VERSION HISTORY
# ==============================================================================
#
# [2.4.1] - 2026-12-31
#   Fixed:
#     - "Restart Launcher" never applying updates: Uprising's NSIS updater relies
#       on PowerShell, which is only a stub under Wine. The wrapper now verifies
#       the downloaded installer and unpacks it over the classic launcher itself.
#     - The 7-Zip fallback download returned 404; it now comes from 7-Zip's GitHub
#       releases.
#
# [2.4.0] - 2026-12-16
#   Added:
#     - Steam Deck / newcomer hardening & cross-distro support:
#       * Auto-relaunch inside Konsole/terminal emulator when double-clicked
#         from a file manager without a TTY, plus `kdialog`/`zenity` GUI error
#         dialogs and optional GUI file picker for ISOs and launcher installers.
#       * Persistent install pointer (`~/.config/swg-uprising/install.json`) and
#         default-prefix auto-discovery so re-running `~/Downloads/uprising.py`
#         launches the existing install (and auto-upgrades the installed wrapper
#         when newer) instead of re-starting `--setup`.
#       * Pre-flight checks during `--setup` (POSIX symlink check rejecting
#         exFAT/FAT32, free disk space warning, 64-bit/32-bit Vulkan check),
#         step `[1/5]`..`[5/5]` progress, and full 24-file retail `.tre` audit.
#       * `--doctor` CLI flag for safe, `~`-redacted diagnostic output ready to
#         paste in Discord support channels.
#       * Automatic scanning of `~/Downloads` and `~/Desktop` for SWG ISOs and
#         Uprising Launcher setup `.exe` files, Steam `libraryfolders.vdf` Proton
#         discovery (`Proton - Experimental`, etc.), download progress + retries,
#         verified `wineboot -u` prefix creation, and portable `7zz`/`unshield`/
#         Wine fallbacks on non-Arch x86_64 distros.
#   Fixed:
#     - Replaced silent `pacman -S --noconfirm` with interactive user-confirmed
#       `sudo pacman -Syu --needed` (or user-local portable fallback), and fixed
#       `ensure_unshield()` downloading `openssl-1.1` before checking existing
#       `unshield` binaries.
#     - Fixed `detect_default_proton_path()` potentially picking non-Proton tool
#       folders (such as `Proton Voice Files`) by requiring a `proton` launcher.
#
# [2.3.1] - 2026-12-16
#   Fixed:
#     - Fixed Uprising Launcher HTML `<select>` dropdown popup menus rendering
#       behind the launcher window or dismissing without selecting on mouse click
#       under KDE Plasma / KWin (Wayland/XWayland and X11). Added automatic,
#       idempotent `~/.config/kwinrulesrc` provisioning (`ensure_kwin_popup_rule`)
#       matching untitled launcher popup windows (`above=true` on open + forced
#       `acceptfocus=false`) with automatic KWin D-Bus `reconfigure`.
#
# [2.3.0] - 2026-12-15
#   Added:
#     - Side-by-side launcher choice during `--setup` and `--reinstall-launcher`:
#       install 64-bit Preview, 32-bit Classic, or both in the same prefix, plus
#       `--launcher {32,64,both}` CLI selection and dedicated dual `.desktop`
#       shortcuts when both launchers are installed.
#     - App-scoped `SwgClient_r.exe` DLL overrides (`d3dcompiler_47=native,builtin`,
#       `vcruntime140=native,builtin`, `dinput8=builtin,native`) so Wine loads the
#       64-bit client's bundled DLLs instead of `PE-Wine` builtins.
#   Fixed:
#     - Fixed 64-bit Preview client discovery and `user.cfg`/`options.cfg` sync for
#       `AppData/Local/Uprising-NGE-Preview/Uprising/Client-NGE-x64/SwgClient_r.exe`
#       (raised `os.walk` depth cap from 6 to 8 and bridged `Uprising-NGE-Preview`
#       in `ensure_profile_bridge()`).
#     - Fixed `find_uprising_launcher()` timestamp (`st_mtime`) collision so a
#       classic `Uprising Launcher.exe` never hijacks `64 Bit Uprising Client.exe`
#       (or vice versa) when both exist in the same prefix.
#
# [2.2.0] - 2026-12-14
#   Fixed:
#     - Stopped sabotaging Uprising Launcher's built-in DXVK v3.x:
#       * Removed DXVK 2.3 (`x32`) download and DLL copying, which triggered
#         `RENDERER_DLL_UNRECOGNIZED` in both Uprising Launcher and the 64-bit
#         Preview client.
#       * Removed invalid `dxvk.conf` keys (`d3d9.forceWindowedMode`,
#         `d3d9.disableModeSwitch`) and cleaned up legacy invalid `dxvk.conf`.
#     - Full support for `64 Bit Uprising Client.exe` (Preview) alongside classic:
#       * Added `64 Bit Uprising Client.exe` to `VALID_LAUNCHER_NAMES`, handled
#         `AppData/Local/Uprising/Client-NGE-x64/SwgClient_r.exe`, cleaned
#         `Singleton*` locks across `Uprising NGE Preview` / Test Center / Dev
#         `userData` folders, and separated its install directory so `app.asar`
#         never overwrites classic `Uprising Launcher`.
#     - Scoped `dinput8` & CachyOS Wayland/X11 fixes:
#       * Kept `dinput8=native,builtin` scoped strictly to `SWGEmu.exe` (required
#         by Uprising's Phase-B proxy DLL) while setting `builtin,native`
#         globally so Electron and 64-bit `SwgClient_r.exe` stay clean.
#       * Enforced `PROTON_ENABLE_WAYLAND=0`, `HKCU\Software\Wine\Drivers`
#         `Graphics=x11`, and added `--disable-gpu-sandbox` and
#         `--disable-direct-composition` for Electron 43 / Chromium 150.
#       * Consolidated registry updates into a single batched `regedit /s` import.
#     - CachyOS packages, `umu-run`, multi-box, and shortcut fixes:
#       * Replaced deprecated `p7zip` with `7zip`, deferred `unshield` to ISO
#         extraction, stopped installing `wine-gecko`/`wine-mono` (conflicting
#         with `wine-cachyos`), added `/opt/wine-cachyos/bin/wine` detection,
#         SLR-preferring Proton selection (`proton-cachyos-slr`), automatic
#         `UMU_NO_RUNTIME=1` for native `proton-cachyos`, and deferred Wine
#         installation until `runner_type == "wine"`.
#       * Fixed `--runner` overrides mutating `runner_config.json` or breaking
#         existing `drive_c` layout, fixed `umu` multi-box delay using `ping`
#         instead of `timeout /t` (which failed with `DEVNULL` stdin), fixed
#         `find_or_prompt_iso` matching digits inside years (`2003`), added
#         `python3` + `gio metadata::trusted` to `.desktop` shortcuts pointing
#         to the installed wrapper in `client_dir`, and added DIB `.rsrc/ICON`
#         fallback to `extract_launcher_icon()`.
#
# [2.1.2] - 2026-12-02
#   Fixed:
#     - Fixed Electron `Uncaught Exception: Error: open EISDIR` in `new Socket`
#       (`createWritableStdioStream`) when launching via `.desktop` shortcuts
#       (`Terminal=false`). KDE/systemd attaches GUI process stdout/stderr to a
#       Unix domain socket, which Wine exposes as a pipe handle that crashes
#       Node's stderr bootstrap. Added `open_safe_stdio()` to redirect non-TTY
#       child stdio to a regular log file (`launcher.log`) or `/dev/null`.
#
# [2.1.1] - 2026-12-02
#   Added:
#     - Automatic `.desktop` shortcut creation in `~/.local/share/applications/`
#       and `~/Desktop/` during `--setup` and via the `--create-shortcut` flag.
#     - Pure-Python PE resource icon extractor (`extract_launcher_icon`) that
#       pulls the highest-resolution embedded PNG icon directly from
#       `Uprising Launcher.exe` into `~/.local/share/icons/swg-uprising.png`
#       (with fallback to bundled `.png`/`.ico` assets) and binds it to the
#       generated `.desktop` shortcut.
#
# [2.1.0] - 2026-12-02
#   Changed:
#     - Refactored full codebase into modular, single-responsibility sections with
#       strict type annotations, centralized CLI argument parsing, and unified
#       client/launcher discovery.
#     - Kept `wine` as the default compatibility layer (`RunnerConfig.runner_type`
#       and initial setup wizard) so multi-box `SWGEmu.exe` instances share a
#       single `wineserver` natively without container locking.
#     - Replaced Tauri/WebView2 runtime provisioning with Electron Chromium CLI
#       flags (`ELECTRON_CLI_FLAGS`) matching the official Uprising Launcher.
#   Fixed:
#     - Enforced `windowed=1` and `borderlessWindow=1` alongside
#       `allowMultipleInstances=true` in `user.cfg` across both `C:/SWG` and
#       `AppData/Local/Uprising/Client`.
#     - Propagated DXVK 2.3 (`d3d9.dll`, `dxgi.dll`, `dxvk.conf`) into the
#       Uprising Launcher's `Client` folder and added loop-safe profile bridging.
#   Added:
#     - `--play`, `--instances N`, `--delay`, `--prefix`, and `--fix-registry`.
#
# [2.0.1] - 2026-12-02
#   Changed:
#     - Reverted to 2.0.0 baseline architecture and set `wine` as default runner.
#
# [2.0.0] - 2026-12-01
#   Added:
#     - `__version__`, `--version` flag, `RunnerConfig` dataclass, and `pathlib`
#       migration.
#
# [1.0.0] - Legacy Baseline
#   - Initial CachyOS / SteamOS installer and wrapper for SWG Uprising.
# ==============================================================================

from __future__ import annotations

import argparse
import base64
from dataclasses import asdict, dataclass
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import shlex
import shutil
import struct
import subprocess
import sys
import tarfile
import tempfile
import time
from typing import BinaryIO, Sequence
import urllib.error
import urllib.request
import uuid

__version__ = "2.4.1"

# Upstream tool & runtime URLs
WINE_PORTABLE_URL = "https://github.com/Kron4ek/Wine-Builds/releases/download/9.0/wine-9.0-staging-amd64.tar.xz"
SEVENZIP_URL = "https://github.com/ip7z/7zip/releases/download/24.08/7z2408-linux-x64.tar.xz"
OPENSSL11_URL = "https://archive.archlinux.org/packages/o/openssl-1.1/openssl-1.1-1.1.1.w-1-x86_64.pkg.tar.zst"
UNSHIELD_URL = "https://archive.archlinux.org/packages/u/unshield/unshield-1.5.1-1-x86_64.pkg.tar.zst"

HTTP_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    "Accept": "*/*",
}

# Electron 43 / Chromium 150 flags for the official Uprising Launcher & 64-bit Preview
ELECTRON_CLI_FLAGS = [
    "--no-sandbox",
    "--disable-gpu",
    "--disable-gpu-compositing",
    "--disable-gpu-sandbox",
    "--disable-direct-composition",
    "--disable-dev-shm-usage",
]

CLASSIC_LAUNCHER_NAMES = {
    "uprising launcher.exe",
    "swg uprising launcher.exe",
    "uprising-launcher.exe",
}

PREVIEW_64_LAUNCHER_NAMES = {
    "64 bit uprising client.exe",
    "uprising-64-preview.exe",
}

VALID_LAUNCHER_NAMES = CLASSIC_LAUNCHER_NAMES | PREVIEW_64_LAUNCHER_NAMES

KWIN_POPUP_RULE_ID = "e7f17768-f6e9-4f04-9ebf-2c5e7bc5d5be"
KWIN_POPUP_RULE_DESCRIPTION = "SWG Uprising launcher dropdown popups - keep above, no focus"
KWIN_POPUP_WMCLASS_REGEX = (
    r"^(uprising launcher\.exe|64 bit uprising client\.exe|"
    r"swg uprising launcher\.exe|uprising-launcher\.exe|uprising-64-preview\.exe)$"
)

UPRISING_ELECTRON_DATA_DIRS = (
    "uprising-launcher",
    "Uprising NGE Preview",
    "Uprising 64 Test Center",
    "Uprising 64 Development",
    "uprising-64-preview",
)

UPRISING_LOCAL_DATA_DIRS = (
    "Uprising",
    "Uprising-NGE-Preview",
    "Uprising-64-Test-Center",
    "Uprising-64-Development",
)

CLIENT_64_SPECS = (
    ("AppData/Local/Uprising-NGE-Preview/Uprising/Client-NGE-x64", "SwgClient_r.exe"),
    ("AppData/Local/Uprising/Client-NGE-x64", "SwgClient_r.exe"),
)

CLIENT_32_SPECS = (
    ("AppData/Local/Uprising/Client", "SWGEmu.exe"),
)

DEFAULT_LUTRIS_SLUG = "star-wars-galaxies-uprising"
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
MIN_RECOMMENDED_FREE_GB = 8.0
MIN_CRITICAL_FREE_GB = 4.0

REQUIRED_RETAIL_TRE_FILES = (
    "bottom.tre",
    "data_animation_00.tre",
    "data_music_00.tre",
    "data_other_00.tre",
    "data_sample_00.tre",
    "data_sample_01.tre",
    "data_sample_02.tre",
    "data_sample_03.tre",
    "data_sample_04.tre",
    "data_skeletal_mesh_00.tre",
    "data_skeletal_mesh_01.tre",
    "data_static_mesh_00.tre",
    "data_static_mesh_01.tre",
    "data_texture_00.tre",
    "data_texture_01.tre",
    "data_texture_02.tre",
    "data_texture_03.tre",
    "data_texture_04.tre",
    "data_texture_05.tre",
    "data_texture_06.tre",
    "data_texture_07.tre",
    "default_patch.tre",
    "patch_00.tre",
    "patch_01.tre",
)


# ---------------------------------------------------------------------------
# Configuration Model
# ---------------------------------------------------------------------------


@dataclass
class RunnerConfig:
    runner_type: str = "wine"
    wine_bin: str = "wine"
    wine_prefix: str = str(Path.home() / "Games" / "SWG-Uprising")
    launcher_exe: str = ""
    launcher_32_exe: str = ""
    launcher_64_exe: str = ""
    default_launcher: str = ""
    lutris_slug: str = ""
    proton_path: str = ""
    is_steamos: bool = False

    @classmethod
    def load(cls, path: Path) -> RunnerConfig:
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError, TypeError) as exc:
            sys.exit(
                f"Error: Configuration file '{path}' is unreadable or corrupted ({exc}). "
                "Re-run with '--setup' to regenerate it."
            )
        if not isinstance(data, dict):
            sys.exit(
                f"Error: Configuration file '{path}' has invalid JSON structure. "
                "Re-run with '--setup' to regenerate it."
            )
        known_fields = {k: v for k, v in data.items() if k in cls.__dataclass_fields__}
        return cls(**known_fields)

    def save(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        payload = json.dumps(asdict(self), indent=2) + "\n"
        fd, tmp_name = tempfile.mkstemp(prefix=".runner_config.", suffix=".tmp", dir=str(path.parent))
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                fh.write(payload)
            os.chmod(tmp_name, 0o644)
            os.replace(tmp_name, path)
        except Exception:
            Path(tmp_name).unlink(missing_ok=True)
            raise

    @property
    def prefix_path(self) -> Path:
        return Path(self.wine_prefix).expanduser()

    @property
    def drive_c(self) -> Path:
        """Resolves drive_c across both standard Wine prefixes and Proton/umu pfx layouts."""
        pfx_drive = self.prefix_path / "pfx" / "drive_c"
        direct_drive = self.prefix_path / "drive_c"
        if pfx_drive.is_dir():
            return pfx_drive
        if direct_drive.is_dir():
            return direct_drive
        if self.runner_type.lower() == "umu":
            return pfx_drive
        return direct_drive

    @property
    def effective_wineprefix(self) -> Path:
        """Returns the directory containing system.reg / user.reg / drive_c for Wine."""
        pfx = self.prefix_path / "pfx"
        pfx_drive = pfx / "drive_c"
        direct_drive = self.prefix_path / "drive_c"
        if pfx_drive.is_dir():
            return pfx
        if direct_drive.is_dir():
            return self.prefix_path
        if pfx.is_dir():
            return pfx
        if self.runner_type.lower() == "umu":
            return pfx
        return self.prefix_path


# ---------------------------------------------------------------------------
# Platform & Runner Helpers
# ---------------------------------------------------------------------------


def is_steamos() -> bool:
    os_release = Path("/etc/os-release")
    if os_release.is_file():
        return "steamos" in os_release.read_text(encoding="utf-8", errors="ignore").lower()
    return False


def _detect_os_pretty_name() -> str:
    os_release = Path("/etc/os-release")
    if os_release.is_file():
        for line in os_release.read_text(encoding="utf-8", errors="ignore").splitlines():
            if line.startswith("PRETTY_NAME="):
                return line.split("=", 1)[1].strip().strip('"').strip("'")
    return platform.platform()


def _pretty_path(path: str | Path) -> str:
    text = str(path)
    home = str(Path.home())
    if text == home:
        return "~"
    if text.startswith(home + "/"):
        return "~" + text[len(home):]
    return text


def inspect_retail_tres(client_dir: Path) -> tuple[list[str], list[str]]:
    """Checks for all 24 required retail SWG .tre files in `client_dir`."""
    present_names: set[str] = set()
    if client_dir.is_dir():
        try:
            for item in client_dir.iterdir():
                if item.is_file() and item.suffix.lower() == ".tre":
                    present_names.add(item.name.lower())
        except OSError:
            pass
    present = [name for name in REQUIRED_RETAIL_TRE_FILES if name in present_names]
    missing = [name for name in REQUIRED_RETAIL_TRE_FILES if name not in present_names]
    return present, missing


def _install_pointer_path(config_home: Path | None = None) -> Path:
    base = config_home if config_home is not None else _resolve_xdg_config_home()
    return base / "swg-uprising" / "install.json"


def save_install_pointer(client_dir: Path, cfg_file: Path, config_home: Path | None = None) -> None:
    pointer = _install_pointer_path(config_home)
    payload = json.dumps(
        {
            "client_dir": str(client_dir.resolve()),
            "cfg_file": str(cfg_file.resolve()),
            "version": __version__,
        },
        indent=2,
    ) + "\n"
    try:
        pointer.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp_name = tempfile.mkstemp(prefix=".install.", suffix=".tmp", dir=str(pointer.parent))
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                fh.write(payload)
            os.chmod(tmp_name, 0o644)
            os.replace(tmp_name, pointer)
        except Exception:
            Path(tmp_name).unlink(missing_ok=True)
            raise
    except OSError:
        pass


def discover_existing_install_cfg(script_dir: Path, config_home: Path | None = None) -> Path | None:
    local_cfg = script_dir / "runner_config.json"
    if local_cfg.is_file():
        return local_cfg

    pointer = _install_pointer_path(config_home)
    if pointer.is_file():
        try:
            data = json.loads(pointer.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                cfg_raw = data.get("cfg_file", "")
                if isinstance(cfg_raw, str) and cfg_raw:
                    cand = Path(cfg_raw).expanduser()
                    if cand.is_file():
                        return cand
        except (OSError, json.JSONDecodeError, TypeError):
            pass

    for default_cfg in (
        Path.home() / "Games/SWG-Uprising/drive_c/SWG/runner_config.json",
        Path.home() / "Games/SWG-Uprising/pfx/drive_c/SWG/runner_config.json",
    ):
        if default_cfg.is_file():
            return default_cfg
    return None


def _parse_version_tuple(ver_str: str) -> tuple[int, ...]:
    nums = [int(part) for part in re.findall(r"\d+", ver_str)]
    return tuple(nums) if nums else (0,)


def _resolve_installed_script_path(client_dir: Path) -> Path:
    canonical = client_dir / "uprising.py"
    if canonical.is_file():
        return canonical
    same_name = client_dir / Path(__file__).name
    if same_name.is_file():
        return same_name
    return Path(__file__).resolve()


def maybe_upgrade_installed_wrapper(client_dir: Path) -> Path:
    dest = client_dir / "uprising.py"
    curr = Path(__file__).resolve()
    if curr.name.lower().startswith("uprising") and curr.suffix.lower() == ".py":
        try:
            if not dest.is_file():
                shutil.copy2(curr, dest)
                dest.chmod(0o755)
                print(f"==> Installed canonical wrapper {dest} (v{__version__})")
            elif curr != dest.resolve():
                installed_text = dest.read_text(encoding="utf-8", errors="ignore")
                m = re.search(r'^__version__\s*=\s*"([^"]+)"', installed_text, re.MULTILINE)
                installed_ver = m.group(1) if m else "0.0.0"
                if _parse_version_tuple(__version__) > _parse_version_tuple(installed_ver):
                    shutil.copy2(curr, dest)
                    dest.chmod(0o755)
                    print(f"==> Updated installed wrapper {dest} to v{__version__}")
        except OSError:
            pass
    return _resolve_installed_script_path(client_dir)


def _has_gui_display() -> bool:
    return bool(os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY"))


def _show_gui_error(message: str, title: str = "SWG Uprising") -> None:
    if not _has_gui_display():
        return
    kdialog_bin = shutil.which("kdialog")
    if kdialog_bin:
        subprocess.run([kdialog_bin, "--title", title, "--error", message], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
        return
    zenity_bin = shutil.which("zenity")
    if zenity_bin:
        subprocess.run([zenity_bin, "--error", f"--title={title}", f"--text={message}"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)


def _open_gui_file_picker(
    title: str,
    start_dir: Path,
    kdialog_filter: str,
    zenity_filter: str,
) -> Path | None:
    if not _has_gui_display():
        return None
    sdir = start_dir if start_dir.is_dir() else Path.home()
    kdialog_bin = shutil.which("kdialog")
    if kdialog_bin:
        res = subprocess.run(
            [kdialog_bin, "--title", title, "--getopenfilename", str(sdir), kdialog_filter],
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
            check=False,
        )
        out = res.stdout.strip()
        if res.returncode == 0 and out:
            cand = Path(out).expanduser()
            if cand.is_file():
                return cand
        return None
    zenity_bin = shutil.which("zenity")
    if zenity_bin:
        res = subprocess.run(
            [zenity_bin, "--file-selection", f"--title={title}", f"--filename={sdir}/", f"--file-filter={zenity_filter}"],
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
            check=False,
        )
        out = res.stdout.strip()
        if res.returncode == 0 and out:
            cand = Path(out).expanduser()
            if cand.is_file():
                return cand
    return None


def _try_relaunch_in_terminal() -> None:
    if sys.stdin.isatty() or not _has_gui_display():
        return
    if os.environ.get("UPRISING_NO_TERMINAL_RELAUNCH") == "1":
        return
    if os.environ.get("UPRISING_TERMINAL_RELAUNCHED") == "1":
        return

    python_bin = sys.executable or shutil.which("python3") or "/usr/bin/python3"
    relaunch_argv = [python_bin, str(Path(__file__).resolve()), *sys.argv[1:]]
    quoted = " ".join(shlex.quote(arg) for arg in relaunch_argv)
    shell_cmd = (
        f"{quoted}; rc=$?; "
        "if [ $rc -ne 0 ]; then "
        "printf '\\n[SWG Uprising] Setup exited with status %s. Press Enter to close...' \"$rc\"; "
        "read -r _; "
        "fi; exit $rc"
    )

    terminals: list[tuple[str, list[str]]] = [
        ("konsole", ["-e", "sh", "-c", shell_cmd]),
        ("ptyxis", ["--", "sh", "-c", shell_cmd]),
        ("kgx", ["-e", f"sh -c {shlex.quote(shell_cmd)}"]),
        ("gnome-terminal", ["--", "sh", "-c", shell_cmd]),
        ("xfce4-terminal", ["-x", "sh", "-c", shell_cmd]),
        ("ghostty", ["-e", "sh", "-c", shell_cmd]),
        ("kitty", ["sh", "-c", shell_cmd]),
        ("alacritty", ["-e", "sh", "-c", shell_cmd]),
        ("xterm", ["-e", "sh", "-c", shell_cmd]),
    ]

    for term_name, term_args in terminals:
        term_bin = shutil.which(term_name)
        if not term_bin:
            continue
        child_env = os.environ.copy()
        child_env["UPRISING_TERMINAL_RELAUNCHED"] = "1"
        try:
            res = subprocess.run([term_bin, *term_args], env=child_env, check=False)
            sys.exit(res.returncode)
        except OSError:
            continue


def require_tty_for_prompt(context: str) -> None:
    if not sys.stdin.isatty():
        _try_relaunch_in_terminal()
        msg = (
            f"Error: Interactive input required ({context}), but stdin is not a terminal. "
            "Please run this script inside a terminal (e.g. Konsole)."
        )
        if os.environ.get("UPRISING_NO_TERMINAL_RELAUNCH") != "1":
            _show_gui_error(
                f"Interactive setup is required ({context}).\n"
                "Please run uprising.py inside a terminal (e.g. Konsole)."
            )
        sys.exit(msg)


def resolve_umu_bin() -> str | None:
    found = shutil.which("umu-run")
    if found:
        return found
    local_umu = Path.home() / ".local/bin/umu-run"
    return str(local_umu) if local_umu.is_file() and os.access(local_umu, os.X_OK) else None


def is_native_proton_cachyos(proton_path: str | Path) -> bool:
    if not proton_path:
        return False
    base = Path(str(proton_path)).expanduser().name.lower()
    return "proton-cachyos" in base and "slr" not in base


def _discover_steam_library_common_dirs() -> list[Path]:
    candidates: list[Path] = [
        Path.home() / ".local/share/Steam/steamapps/common",
        Path.home() / ".steam/root/steamapps/common",
    ]
    for vdf_path in (
        Path.home() / ".local/share/Steam/steamapps/libraryfolders.vdf",
        Path.home() / ".steam/root/steamapps/libraryfolders.vdf",
    ):
        if vdf_path.is_file():
            try:
                vdf_text = vdf_path.read_text(encoding="utf-8", errors="ignore")
                for raw in re.findall(r'"path"\s+"([^"]+)"', vdf_text):
                    lib_common = Path(raw.replace("\\\\", "/")).expanduser() / "steamapps/common"
                    candidates.append(lib_common)
            except OSError:
                pass
    deduped: list[Path] = []
    seen: set[Path] = set()
    for cand in candidates:
        resolved = cand.expanduser()
        if resolved not in seen:
            seen.add(resolved)
            deduped.append(resolved)
    return deduped


def detect_default_proton_path(compat_dirs: list[Path] | None = None) -> str:
    dirs = compat_dirs if compat_dirs is not None else [
        Path.home() / ".local/share/Steam/compatibilitytools.d",
        Path.home() / ".steam/root/compatibilitytools.d",
        Path("/usr/share/steam/compatibilitytools.d"),
        *_discover_steam_library_common_dirs(),
    ]
    preferred = (
        "GE-Proton11-14",
        "GE-Proton11-13",
        "GE-Proton11",
        "GE-Proton10",
        "GE-Proton",
        "proton-cachyos-slr",
        "UMU-Proton-10",
        "UMU-Proton",
        "Proton - Experimental",
        "Proton 10",
        "Proton 9",
        "Proton Hotfix",
    )
    found: list[tuple[str, Path]] = []

    for compat_dir in dirs:
        if compat_dir.is_dir():
            for entry in compat_dir.iterdir():
                if entry.is_dir() and "proton" in entry.name.lower() and (entry / "proton").is_file():
                    found.append((entry.name, entry))

    for tag in preferred:
        for name, full_path in sorted(found, reverse=True):
            if tag.lower() in name.lower():
                return str(full_path)

    non_native = [full_path for _, full_path in sorted(found, reverse=True) if not is_native_proton_cachyos(full_path)]
    if non_native:
        return str(non_native[0])
    return str(sorted(found, reverse=True)[0][1]) if found else ""


def resolve_wine_bin(cfg: RunnerConfig | None = None) -> str:
    if cfg and cfg.wine_bin and Path(cfg.wine_bin).is_file():
        return cfg.wine_bin
    in_path = shutil.which("wine")
    if in_path:
        return in_path
    for cand in (
        Path("/opt/wine-cachyos/bin/wine"),
        Path.home() / ".local/share/wine-runners/wine-9.0-staging-amd64/bin/wine",
    ):
        if cand.is_file():
            return str(cand)
    if cfg and cfg.wine_bin:
        found = shutil.which(cfg.wine_bin)
        if found:
            return found
    return "wine"


def resolve_wineboot_bin(wine_bin: str) -> str:
    sibling = Path(wine_bin).with_name("wineboot")
    if sibling.is_file():
        return str(sibling)
    return shutil.which("wineboot") or f"{wine_bin}boot"


def open_safe_stdio(
    log_path: Path | None = None,
) -> tuple[int, int | BinaryIO | None, int | BinaryIO | None, BinaryIO | None]:
    """
    Returns (stdin, stdout, stderr, opened_file) safe for Wine/Electron processes.
    When launched from a GUI `.desktop` file (`Terminal=false`), KDE/systemd attaches
    stdout/stderr to a Unix domain socket, which Wine exposes as a broken pipe handle
    and causes Electron/Node to crash with `Error: open EISDIR` in `new Socket`.
    """
    if getattr(sys.stdout, "isatty", lambda: False)() and getattr(sys.stderr, "isatty", lambda: False)():
        return subprocess.DEVNULL, None, None, None

    if log_path is not None:
        try:
            log_path.parent.mkdir(parents=True, exist_ok=True)
            fh = log_path.open("wb")
            return subprocess.DEVNULL, fh, fh, fh
        except OSError:
            pass

    return subprocess.DEVNULL, subprocess.DEVNULL, subprocess.DEVNULL, None


def build_runner_env(cfg: RunnerConfig, extra_env: dict[str, str] | None = None) -> dict[str, str]:
    env = os.environ.copy()
    env["PROTON_ENABLE_WAYLAND"] = "0"
    runner = cfg.runner_type.lower()

    if runner == "umu":
        env["WINEPREFIX"] = str(cfg.prefix_path)
        env.setdefault("GAMEID", "umu-default")
        env.setdefault("STORE", "none")
        proton = cfg.proton_path or detect_default_proton_path()
        if proton:
            expanded_proton = str(Path(proton).expanduser())
            env["PROTONPATH"] = expanded_proton
            if is_native_proton_cachyos(expanded_proton):
                env.setdefault("UMU_NO_RUNTIME", "1")
    elif runner == "lutris":
        env["WINEPREFIX"] = str(cfg.prefix_path)
    else:
        env["WINEPREFIX"] = str(cfg.effective_wineprefix)

    if extra_env:
        env.update(extra_env)
    return env


def run_in_prefix(
    cfg: RunnerConfig,
    win_args: Sequence[str],
    extra_env: dict[str, str] | None = None,
    quiet: bool = True,
    capture_stderr: bool = False,
) -> subprocess.CompletedProcess[bytes]:
    runner = cfg.runner_type.lower()
    env = build_runner_env(cfg, extra_env)

    if quiet:
        stdin_fd: int = subprocess.DEVNULL
        stdout_fd: int | BinaryIO | None = subprocess.DEVNULL
        stderr_fd: int | BinaryIO | None = subprocess.PIPE if capture_stderr else subprocess.DEVNULL
        log_fh: BinaryIO | None = None
    else:
        stdin_fd, stdout_fd, stderr_fd, log_fh = open_safe_stdio()

    umu_bin = resolve_umu_bin() if runner == "umu" else None
    if umu_bin:
        cmd = [umu_bin, *win_args]
    else:
        env["WINEPREFIX"] = str(cfg.effective_wineprefix)
        wine_bin = resolve_wine_bin(cfg)
        if win_args and win_args[0] == "wineboot":
            wineboot = resolve_wineboot_bin(wine_bin)
            cmd = [wineboot, *win_args[1:]]
        else:
            cmd = [wine_bin, *win_args]

    try:
        return subprocess.run(cmd, env=env, stdin=stdin_fd, stdout=stdout_fd, stderr=stderr_fd, check=False)
    finally:
        if log_fh is not None:
            log_fh.close()


# ---------------------------------------------------------------------------
# Dependency & Archive Tool Provisioning
# ---------------------------------------------------------------------------


def download_file(
    url: str,
    dest: Path,
    headers: dict[str, str] | None = None,
    retries: int = 3,
) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    part_path = dest.with_name(f".{dest.name}.part")
    is_tty = getattr(sys.stdout, "isatty", lambda: False)()
    last_err: Exception | None = None

    for attempt in range(1, max(1, retries) + 1):
        part_path.unlink(missing_ok=True)
        try:
            req = urllib.request.Request(url, headers=headers or HTTP_HEADERS)
            with urllib.request.urlopen(req, timeout=180.0) as resp, part_path.open("wb") as out:
                raw_len = resp.headers.get("Content-Length")
                total_bytes = int(raw_len) if raw_len and raw_len.isdigit() else 0
                downloaded = 0
                last_print = 0.0
                if not is_tty:
                    print(f"  Downloading {dest.name}...", flush=True)
                while True:
                    chunk = resp.read(262144)
                    if not chunk:
                        break
                    out.write(chunk)
                    downloaded += len(chunk)
                    now = time.monotonic()
                    if is_tty and (now - last_print >= 0.2):
                        done_mb = downloaded / (1024 * 1024)
                        if total_bytes > 0:
                            total_mb = total_bytes / (1024 * 1024)
                            pct = min(100, int(downloaded * 100 / total_bytes))
                            print(f"\r  Downloading {dest.name}: {done_mb:.1f} / {total_mb:.1f} MB ({pct}%)", end="", flush=True)
                        else:
                            print(f"\r  Downloading {dest.name}: {done_mb:.1f} MB", end="", flush=True)
                        last_print = now

                if total_bytes > 0 and downloaded < total_bytes:
                    raise OSError(f"incomplete download ({downloaded}/{total_bytes} bytes)")

                done_mb = downloaded / (1024 * 1024)
                if is_tty:
                    if total_bytes > 0:
                        total_mb = total_bytes / (1024 * 1024)
                        print(f"\r  Downloading {dest.name}: {done_mb:.1f} / {total_mb:.1f} MB (100%)", flush=True)
                    else:
                        print(f"\r  Downloading {dest.name}: {done_mb:.1f} MB (done)", flush=True)
                else:
                    print(f"  Downloaded {dest.name} ({done_mb:.1f} MB).", flush=True)

            os.replace(part_path, dest)
            return
        except (urllib.error.URLError, TimeoutError, ConnectionError, OSError, ValueError) as exc:
            last_err = exc
            if is_tty:
                print("", flush=True)
            part_path.unlink(missing_ok=True)
            if attempt < retries:
                wait_s = 1.5 * attempt
                print(f"  Download failed (attempt {attempt}/{retries}): {exc}. Retrying in {wait_s:.1f}s...")
                time.sleep(wait_s)

    raise RuntimeError(f"Failed to download {url} after {retries} attempts: {last_err}")


def _can_use_x86_64_portable() -> bool:
    return platform.machine().lower() in ("x86_64", "amd64")


def _prompt_pacman_install(pkg: str, purpose: str, allow_portable_fallback: bool) -> bool:
    if not sys.stdin.isatty():
        if allow_portable_fallback:
            return False
        sys.exit(
            f"Error: Missing '{pkg}' ({purpose}). "
            f"Install it with 'sudo pacman -Syu --needed {pkg}' and re-run."
        )

    print(f"\nPackage '{pkg}' is not installed (needed for {purpose}).")
    if allow_portable_fallback:
        while True:
            ans = (
                input(
                    f"Install '{pkg}' system-wide via 'sudo pacman -Syu --needed {pkg}', "
                    "or use a user-local portable binary? [P(acman) / l(ocal) / q(uit)] (default: P): "
                )
                .strip()
                .lower()
            )
            if ans in ("", "p", "pacman"):
                break
            if ans in ("l", "local", "portable"):
                return False
            if ans in ("q", "quit"):
                sys.exit("Setup cancelled.")
            print("  Please enter 'P', 'l', or 'q'.")
    else:
        ans = input(f"Run 'sudo pacman -Syu --needed {pkg}' now? [Y/n]: ").strip().lower() or "y"
        if not ans.startswith("y"):
            sys.exit("Setup cancelled.")

    res = subprocess.run(["sudo", "pacman", "-Syu", "--needed", pkg], check=False)
    if res.returncode == 0:
        return True
    if allow_portable_fallback:
        print(f"Warning: pacman exited with status {res.returncode}; falling back to user-local portable {pkg}...")
        return False
    sys.exit(
        f"Error: Failed to install '{pkg}' via pacman (exit {res.returncode}). "
        f"Run 'sudo pacman -Syu --needed {pkg}' and re-run."
    )


def extract_arch_pkg_zst(sevenzip: str, pkg_path: Path, dest_dir: Path) -> None:
    """Decompresses a .pkg.tar.zst Arch package without invoking a shell."""
    sz_proc = subprocess.Popen(
        [sevenzip, "x", "-y", "-so", str(pkg_path)],
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
    )
    try:
        subprocess.run(
            ["tar", "-xf", "-", "-C", str(dest_dir)],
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
    """Ensures a usable Wine binary is available (system Wine, pacman on Arch/CachyOS, or portable tarball)."""
    wine_bin = shutil.which("wine")
    if not wine_bin and Path("/opt/wine-cachyos/bin/wine").is_file():
        wine_bin = "/opt/wine-cachyos/bin/wine"

    runner_dir = Path.home() / ".local/share/wine-runners"
    runner_ver = "wine-9.0-staging-amd64"
    portable_wine = runner_dir / runner_ver / "bin/wine"
    if not wine_bin and portable_wine.is_file():
        wine_bin = str(portable_wine)

    if wine_bin:
        return wine_bin, resolve_wineboot_bin(wine_bin)

    use_portable = steamos
    if not steamos and shutil.which("pacman"):
        installed = _prompt_pacman_install(
            "wine",
            "running the Windows Uprising Launcher and SWG client",
            allow_portable_fallback=_can_use_x86_64_portable(),
        )
        if installed:
            wine_bin = shutil.which("wine") or (
                "/opt/wine-cachyos/bin/wine" if Path("/opt/wine-cachyos/bin/wine").is_file() else None
            )
            if wine_bin:
                return wine_bin, resolve_wineboot_bin(wine_bin)
        use_portable = _can_use_x86_64_portable()
    elif not steamos:
        use_portable = _can_use_x86_64_portable()

    if use_portable and _can_use_x86_64_portable():
        wineboot_bin = resolve_wineboot_bin(str(portable_wine))
        if not portable_wine.is_file():
            print(f"==> Downloading portable Wine ({runner_ver}) into {_pretty_path(runner_dir)}...")
            runner_dir.mkdir(parents=True, exist_ok=True)
            with tempfile.TemporaryDirectory() as tmp:
                tar_tmp = Path(tmp) / f"{runner_ver}.tar.xz"
                try:
                    download_file(WINE_PORTABLE_URL, tar_tmp)
                except RuntimeError as exc:
                    sys.exit(f"Error: {exc}")
                with tarfile.open(tar_tmp, "r:xz") as tf:
                    tf.extractall(runner_dir)
        if portable_wine.is_file():
            return str(portable_wine), wineboot_bin

    sys.exit("Error: Wine is not installed. Please install Wine (or wine-cachyos) and re-run.")


def _find_existing_7zip() -> str | None:
    local_7zz = Path.home() / ".local/bin/7zz"
    for cand in ("7z", "7zz", "7za", str(local_7zz)):
        found = shutil.which(cand)
        if found:
            return found
        if "/" in cand and Path(cand).is_file() and os.access(cand, os.X_OK):
            return cand
    return None


def ensure_7zip(steamos: bool) -> str:
    """Ensures 7z / 7zip is available for extracting launcher and ISO archives."""
    local_bin = Path.home() / ".local/bin"
    local_bin.mkdir(parents=True, exist_ok=True)
    os.environ["PATH"] = f"{local_bin}:{os.environ.get('PATH', '')}"

    sevenzip = _find_existing_7zip()
    if sevenzip:
        return sevenzip

    use_portable = steamos
    if not steamos and shutil.which("pacman"):
        if _prompt_pacman_install(
            "7zip",
            "extracting launcher and ISO archives",
            allow_portable_fallback=_can_use_x86_64_portable(),
        ):
            sevenzip = _find_existing_7zip()
            if sevenzip:
                return sevenzip
        use_portable = _can_use_x86_64_portable()
    elif not steamos:
        use_portable = _can_use_x86_64_portable()

    if use_portable and _can_use_x86_64_portable():
        with tempfile.TemporaryDirectory() as tmp:
            tar_tmp = Path(tmp) / "7z.tar.xz"
            try:
                download_file(SEVENZIP_URL, tar_tmp)
            except RuntimeError as exc:
                sys.exit(f"Error: {exc}")
            subprocess.run(["tar", "-xf", str(tar_tmp), "-C", str(local_bin), "7zz"], check=True)
        sevenzip_path = local_bin / "7zz"
        sevenzip_path.chmod(0o755)
        return str(sevenzip_path)

    sys.exit("Error: 7z / 7zip is required to extract archives. Install p7zip/7zip and re-run.")


def ensure_unshield(steamos: bool) -> str:
    """Ensures unshield (and openssl-1.1 when using portable unshield) is available for SWG cabinet files."""
    local_bin = Path.home() / ".local/bin"
    local_lib = Path.home() / ".local/lib"
    local_bin.mkdir(parents=True, exist_ok=True)
    local_lib.mkdir(parents=True, exist_ok=True)
    os.environ["PATH"] = f"{local_bin}:{os.environ.get('PATH', '')}"

    local_unshield = local_bin / "unshield"
    system_unshield = shutil.which("unshield")
    if system_unshield and Path(system_unshield) != local_unshield:
        return system_unshield

    use_portable = steamos
    if not (local_unshield.is_file() and os.access(local_unshield, os.X_OK)):
        if not steamos and shutil.which("pacman"):
            if _prompt_pacman_install(
                "unshield",
                "unpacking retail SWG InstallShield cabinet files",
                allow_portable_fallback=_can_use_x86_64_portable(),
            ):
                found = shutil.which("unshield")
                if found:
                    return found
            use_portable = _can_use_x86_64_portable()
        elif not steamos:
            use_portable = _can_use_x86_64_portable()

        if use_portable and _can_use_x86_64_portable():
            sevenzip = ensure_7zip(steamos)
            with tempfile.TemporaryDirectory() as tmp:
                tmp_path = Path(tmp)
                pkg_tmp = tmp_path / "unshield.pkg.tar.zst"
                try:
                    download_file(UNSHIELD_URL, pkg_tmp)
                except RuntimeError as exc:
                    sys.exit(f"Error: {exc}")
                extract_arch_pkg_zst(sevenzip, pkg_tmp, tmp_path)
                shutil.copy2(tmp_path / "usr/bin/unshield", local_unshield)
                local_unshield.chmod(0o755)
                for lib_file in (tmp_path / "usr/lib").glob("libunshield*"):
                    shutil.copy2(lib_file, local_lib)
        elif not system_unshield:
            sys.exit("Error: unshield is required to unpack SWG cabinet files.")

    if local_unshield.is_file() and os.access(local_unshield, os.X_OK):
        if _can_use_x86_64_portable() and not (local_lib / "libcrypto.so.1.1").exists():
            sevenzip = ensure_7zip(steamos)
            with tempfile.TemporaryDirectory() as tmp:
                tmp_path = Path(tmp)
                pkg_tmp = tmp_path / "openssl11.pkg.tar.zst"
                try:
                    download_file(OPENSSL11_URL, pkg_tmp)
                except RuntimeError as exc:
                    sys.exit(f"Error: {exc}")
                extract_arch_pkg_zst(sevenzip, pkg_tmp, tmp_path)
                for lib_file in (tmp_path / "usr/lib").glob("libcrypto.so.1.1*"):
                    shutil.copy2(lib_file, local_lib)
        return str(local_unshield)

    sys.exit("Error: unshield executable not found after installation.")


def ensure_iso_tools(steamos: bool) -> tuple[str, str]:
    """Ensures 7z and unshield are available for archive and ISO extraction."""
    return ensure_7zip(steamos), ensure_unshield(steamos)


# ---------------------------------------------------------------------------
# Retail ISO Extraction
# ---------------------------------------------------------------------------


def _match_iso_disc(fname: str, disc_num: int) -> bool:
    low = fname.lower()
    if not low.endswith(".iso"):
        return False
    if not any(tag in low for tag in ("galaxies", "disc", "disk", "cd", "swg")):
        return False
    if re.search(rf"(?:disc|disk|cd)[\s._-]*0?{disc_num}(?:[^0-9]|$)", low):
        return True
    if re.search(r"(?:disc|disk|cd)[\s._-]*0?[1-9]", low):
        return False
    return bool(re.search(rf"(?:^|[^0-9])0?{disc_num}(?:[^0-9]|$)", low))


def _nearest_existing_dir(path: Path) -> Path:
    curr = path.expanduser()
    while not curr.is_dir():
        parent = curr.parent
        if parent == curr:
            return Path.home()
        curr = parent
    return curr


def check_filesystem_symlinks(target_path: Path) -> tuple[bool, str]:
    base = _nearest_existing_dir(target_path)
    try:
        with tempfile.TemporaryDirectory(dir=str(base), prefix=".swg_symcheck_") as td:
            link_path = Path(td) / "link"
            link_path.symlink_to("target")
        return True, "POSIX symlinks supported"
    except OSError as exc:
        return (
            False,
            f"Filesystem at {_pretty_path(base)} does not support symlinks ({exc}). "
            "Wine prefixes cannot live on exFAT/FAT32 drives—use ext4/btrfs "
            "(e.g. internal SSD or an ext4-formatted SD card).",
        )


def check_free_disk_space_gb(target_path: Path) -> float:
    base = _nearest_existing_dir(target_path)
    return shutil.disk_usage(base).free / (1024 ** 3)


def check_host_vulkan() -> tuple[bool, bool, int]:
    has_vk64 = any(
        Path(p).exists()
        for p in (
            "/usr/lib/libvulkan.so.1",
            "/usr/lib64/libvulkan.so.1",
            "/usr/lib/x86_64-linux-gnu/libvulkan.so.1",
        )
    )
    has_vk32 = any(
        Path(p).exists()
        for p in (
            "/usr/lib32/libvulkan.so.1",
            "/usr/lib/i386-linux-gnu/libvulkan.so.1",
            "/usr/lib/i686-linux-gnu/libvulkan.so.1",
        )
    )
    icd_count = 0
    for icd_dir in (Path("/usr/share/vulkan/icd.d"), Path("/etc/vulkan/icd.d")):
        if icd_dir.is_dir():
            try:
                icd_count += sum(1 for item in icd_dir.glob("*.json") if item.is_file())
            except OSError:
                pass
    return has_vk64, has_vk32, icd_count


def _candidate_download_dirs(primary_dir: Path | None = None) -> list[Path]:
    raw_dirs: list[Path | None] = [
        primary_dir,
        Path.cwd(),
        Path.home() / "Downloads",
        resolve_desktop_dir(),
    ]
    out: list[Path] = []
    seen: set[Path] = set()
    for d in raw_dirs:
        if d is None or not d.is_dir():
            continue
        try:
            resolved = d.resolve()
        except OSError:
            resolved = d
        if resolved not in seen:
            seen.add(resolved)
            out.append(d)
    return out


def _prompt_file_or_gui(
    prompt_label: str,
    gui_title: str,
    start_dir: Path,
    kdialog_filter: str,
    zenity_filter: str,
) -> Path:
    can_gui = _has_gui_display() and bool(shutil.which("kdialog") or shutil.which("zenity"))
    while True:
        suffix = " (or press Enter to browse)" if can_gui else ""
        entered = input(f"Enter path to {prompt_label}{suffix}: ").strip().strip("'\"")
        if entered == "" and can_gui:
            picked = _open_gui_file_picker(gui_title, start_dir, kdialog_filter, zenity_filter)
            if picked:
                return picked
            print("  No file selected.")
            continue
        if entered:
            candidate = Path(entered).expanduser()
            if candidate.is_file():
                return candidate
            print(f"  File not found: {candidate}")


def find_or_prompt_iso(disc_num: int, search_dir: Path) -> Path:
    def _scan_dir_for_iso(base_dir: Path) -> Path | None:
        if not base_dir.is_dir():
            return None
        for root, dirs, files in os.walk(base_dir):
            rel_parts = Path(root).relative_to(base_dir).parts
            if "drive_c" in rel_parts or len(rel_parts) > 2:
                dirs[:] = []
                continue
            for fname in sorted(files):
                if _match_iso_disc(fname, disc_num):
                    return Path(root) / fname
        return None

    direct_hit = _scan_dir_for_iso(search_dir)
    if direct_hit:
        print(f"==> Auto-detected SWG Retail Disc {disc_num} ISO: {_pretty_path(direct_hit)}")
        return direct_hit

    try:
        search_resolved = search_dir.resolve()
    except OSError:
        search_resolved = search_dir

    for extra_dir in _candidate_download_dirs(search_dir):
        try:
            if extra_dir.resolve() == search_resolved:
                continue
        except OSError:
            pass
        hit = _scan_dir_for_iso(extra_dir)
        if hit and sys.stdin.isatty():
            ans = (
                input(f"Found SWG Retail Disc {disc_num} ISO:\n  {_pretty_path(hit)}\nUse this file? [Y/n]: ")
                .strip()
                .lower()
                or "y"
            )
            if ans.startswith("y"):
                return hit

    require_tty_for_prompt(f"SWG Retail Disc {disc_num} ISO path")
    return _prompt_file_or_gui(
        prompt_label=f"SWG Retail Disc {disc_num} ISO",
        gui_title=f"Select SWG Retail Disc {disc_num} ISO",
        start_dir=Path.home() / "Downloads",
        kdialog_filter="ISO Disc Images (*.iso *.ISO)",
        zenity_filter="ISO Disc Images | *.iso *.ISO",
    )


def extract_retail_isos(client_dir: Path, search_dir: Path, steamos: bool) -> None:
    sevenzip = ensure_7zip(steamos)
    unshield = ensure_unshield(steamos)
    discs = [find_or_prompt_iso(i, search_dir) for i in (1, 2, 3)]

    with tempfile.TemporaryDirectory(dir=client_dir, prefix=".swg_stage_") as stage_str:
        stage_dir = Path(stage_str)
        cabs_dir = stage_dir / "cabs"
        unpacked_dir = stage_dir / "unpacked"
        cabs_dir.mkdir()
        unpacked_dir.mkdir()

        print("==> Extracting cabinet archives from ISOs...")
        extract_errors: list[str] = []
        for iso in discs:
            res = subprocess.run(
                [sevenzip, "e", "-y", "-r", f"-o{cabs_dir}", str(iso), "data*.cab", "data*.hdr", "DATA*.CAB", "DATA*.HDR"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.PIPE,
                text=True,
                check=False,
            )
            if res.returncode != 0 and res.stderr:
                extract_errors.append(f"{iso.name}: {res.stderr.strip()}")

        for item in cabs_dir.iterdir():
            if item.name != item.name.lower():
                item.replace(cabs_dir / item.name.lower())

        print("==> Unpacking .tre files from InstallShield cabinets...")
        env = os.environ.copy()
        local_lib = Path.home() / ".local/lib"
        if steamos or str(unshield).startswith(str(Path.home() / ".local/")):
            old_ld = env.get("LD_LIBRARY_PATH", "")
            env["LD_LIBRARY_PATH"] = f"{local_lib}:{old_ld}" if old_ld else str(local_lib)

        data4 = cabs_dir / "data4.cab"
        data1 = cabs_dir / "data1.hdr"

        if data4.exists():
            res = subprocess.run(
                [unshield, "-d", str(unpacked_dir), "-g", "SWG Files", "x", str(data4)],
                cwd=cabs_dir,
                env=env,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.PIPE,
                text=True,
                check=False,
            )
            if res.returncode != 0:
                res2 = subprocess.run(
                    [unshield, "-d", str(unpacked_dir), "x", str(data4)],
                    cwd=cabs_dir,
                    env=env,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.PIPE,
                    text=True,
                    check=False,
                )
                if res2.returncode != 0 and res2.stderr:
                    extract_errors.append(f"unshield data4.cab: {res2.stderr.strip()}")

        if data1.exists():
            res = subprocess.run(
                [unshield, "-d", str(unpacked_dir), "-g", "SWG Files", "x", str(data1)],
                cwd=cabs_dir,
                env=env,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.PIPE,
                text=True,
                check=False,
            )
            if res.returncode != 0 and res.stderr:
                extract_errors.append(f"unshield data1.hdr: {res.stderr.strip()}")

        count = 0
        for tre_file in unpacked_dir.rglob("*"):
            if tre_file.is_file() and tre_file.suffix.lower() == ".tre":
                shutil.move(str(tre_file), client_dir / tre_file.name.lower())
                count += 1

        if count == 0:
            if extract_errors:
                print("  Extraction diagnostics:")
                for err in extract_errors[:6]:
                    print(f"    {err}")
            sys.exit("Error: No .tre archives were extracted from the provided ISOs.")
        print(f"==> Deployed {count} retail .tre archives to {client_dir}.")


# ---------------------------------------------------------------------------
# Prefix, Registry & Profile Management
# ---------------------------------------------------------------------------


def set_dll_override(cfg: RunnerConfig, dll: str, mode: str, app_exe: str | None = None) -> None:
    if app_exe:
        reg_key = rf"HKCU\Software\Wine\AppDefaults\{app_exe}\DllOverrides"
    else:
        reg_key = r"HKCU\Software\Wine\DllOverrides"
    run_in_prefix(cfg, ["reg", "add", reg_key, "/v", dll, "/d", mode, "/f"])


def _reg_escape(value: str) -> str:
    return value.replace("\\", "\\\\").replace('"', '\\"')


def build_uprising_reg_content() -> str:
    """Builds a single Windows Registry Editor 5.00 payload for Wine X11, scoped DLL, and window overrides."""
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
        "[HKEY_CURRENT_USER\\Software\\Wine\\AppDefaults\\SWGEmu.exe\\DllOverrides]",
        '"dinput8"="native,builtin"',
        "",
        "[HKEY_CURRENT_USER\\Software\\Wine\\AppDefaults\\SwgClient_r.exe\\DllOverrides]",
        '"d3dcompiler_47"="native,builtin"',
        '"vcruntime140"="native,builtin"',
        '"dinput8"="builtin,native"',
        "",
        "[HKEY_CURRENT_USER\\Software\\Wine\\X11 Driver]",
        '"Managed"="Y"',
        '"Decorated"="Y"',
        '"GrabFullscreen"="N"',
        '"UseTakeFocus"="Y"',
        "",
        "[HKEY_CURRENT_USER\\Software\\Wine\\Explorer]",
        '"Desktop"=-',
        "",
    ]
    for exe_name in (
        "Uprising Launcher.exe",
        "64 Bit Uprising Client.exe",
        "SWGEmu.exe",
        "SwgClient_r.exe",
        "SwgClient.exe",
    ):
        lines.extend([
            f"[HKEY_CURRENT_USER\\Software\\Wine\\AppDefaults\\{_reg_escape(exe_name)}\\Explorer]",
            '"Desktop"=-',
            "",
        ])
    return "\r\n".join(lines)


def apply_reg_content(cfg: RunnerConfig, reg_text: str) -> None:
    win_temp = cfg.drive_c / "windows" / "temp"
    win_temp.mkdir(parents=True, exist_ok=True)
    reg_file = win_temp / "swg_uprising_fixes.reg"
    try:
        try:
            reg_text.encode("ascii")
            reg_file.write_text(reg_text, encoding="utf-8", newline="")
        except UnicodeEncodeError:
            reg_file.write_text(reg_text, encoding="utf-16", newline="")
        res = run_in_prefix(cfg, ["regedit", "/s", r"C:\windows\temp\swg_uprising_fixes.reg"], capture_stderr=True)
        if res.returncode != 0:
            err_text = (res.stderr or b"").decode("utf-8", errors="ignore").strip()
            detail = f": {err_text.splitlines()[-1]}" if err_text else ""
            print(f"Warning: regedit exited with status {res.returncode}{detail}")
    finally:
        reg_file.unlink(missing_ok=True)


def _resolve_xdg_config_home() -> Path:
    raw = os.environ.get("XDG_CONFIG_HOME", "").strip()
    return Path(raw).expanduser() if raw else (Path.home() / ".config")


def _has_kwin_environment(config_home: Path) -> bool:
    desktop_vars = " ".join(
        os.environ.get(var, "")
        for var in ("XDG_CURRENT_DESKTOP", "XDG_SESSION_DESKTOP", "DESKTOP_SESSION")
    ).lower()
    if "kde" in desktop_vars or "plasma" in desktop_vars or os.environ.get("KDE_FULL_SESSION"):
        return True
    if shutil.which("kwin_wayland") or shutil.which("kwin_x11"):
        return True
    return (config_home / "kwinrc").is_file() or (config_home / "kwinrulesrc").is_file()


def _kconfig_escape(value: str) -> str:
    escaped = value.replace("\\", "\\\\")
    return ("\\s" + escaped[1:]) if escaped.startswith(" ") else escaped


def _kconfig_unescape(value: str) -> str:
    return re.sub(
        r"\\(.)",
        lambda m: {"s": " ", "n": "\n", "t": "\t", "r": "\r"}.get(m.group(1), m.group(1)),
        value,
    )


def _ini_groups(text: str) -> list[str]:
    groups: list[str] = []
    for line in text.splitlines():
        s = line.strip()
        if s.startswith("[") and s.endswith("]"):
            grp = s[1:-1]
            if grp not in groups:
                groups.append(grp)
    return groups


def _ini_read_group(text: str, group: str) -> dict[str, str]:
    out: dict[str, str] = {}
    current: str | None = None
    header = f"[{group}]"
    for line in text.splitlines():
        s = line.strip()
        if not s or s.startswith("#"):
            continue
        if s.startswith("[") and s.endswith("]"):
            current = group if s == header else None
            continue
        if current == group and "=" in s:
            k, v = s.split("=", 1)
            out.setdefault(k.strip(), v.strip())
    return out


def _ini_remove_group(text: str, group: str) -> str:
    out: list[str] = []
    skip = False
    header = f"[{group}]"
    for line in text.splitlines():
        s = line.strip()
        if s.startswith("[") and s.endswith("]"):
            skip = s == header
        if not skip:
            out.append(line)
    while out and not out[-1].strip():
        out.pop()
    return "\n".join(out) + "\n" if out else ""


def _ini_set_key(text: str, group: str, key: str, value: str | None) -> str:
    lines = text.splitlines()
    header = f"[{group}]"
    start: int | None = None
    end: int | None = None
    for i, line in enumerate(lines):
        s = line.strip()
        if s.startswith("[") and s.endswith("]"):
            if start is not None and end is None:
                end = i
            if s == header and start is None:
                start = i
    if start is None:
        if value is None:
            return text
        while lines and not lines[-1].strip():
            lines.pop()
        if lines:
            lines.append("")
        lines.extend([header, f"{key}={value}"])
        return "\n".join(lines) + "\n"
    end = len(lines) if end is None else end
    for i in range(start + 1, end):
        s = lines[i].strip()
        if "=" in s and not s.startswith("#") and s.split("=", 1)[0].strip() == key:
            if value is None:
                del lines[i]
            else:
                lines[i] = f"{key}={value}"
            return "\n".join(lines) + "\n"
    if value is not None:
        insert_at = end
        while insert_at > start + 1 and not lines[insert_at - 1].strip():
            insert_at -= 1
        lines.insert(insert_at, f"{key}={value}")
    return "\n".join(lines) + "\n"


def _kwin_rule_order(text: str) -> list[str]:
    general = _ini_read_group(text, "General")
    raw_list = general.get("Order") or general.get("rules") or ""
    ids = [item.strip() for item in raw_list.split(",") if item.strip()]
    if not ids:
        count_raw = general.get("count", "0").strip()
        if count_raw.isdigit() and int(count_raw) > 0:
            ids = [str(n) for n in range(1, int(count_raw) + 1)]
    existing_groups = set(_ini_groups(text))
    seen: set[str] = set()
    ordered: list[str] = []
    for rule_id in ids:
        if rule_id in existing_groups and rule_id != "General" and rule_id not in seen:
            seen.add(rule_id)
            ordered.append(rule_id)
    return ordered


def _kwin_prefers_order_key(general: dict[str, str], lib_dirs: Sequence[Path] | None = None) -> bool:
    if "Order" in general:
        return True
    if "rules" in general or "count" in general:
        return False
    search_dirs = lib_dirs if lib_dirs is not None else (
        Path("/usr/lib"),
        Path("/usr/lib64"),
        Path("/usr/lib/x86_64-linux-gnu"),
    )
    for lib_dir in search_dirs:
        candidate = lib_dir / "libkwin.so.6"
        if candidate.exists():
            try:
                resolved = candidate.resolve().name
                match = re.search(r"libkwin\.so\.(\d+)\.(\d+)", resolved)
                if match:
                    return (int(match.group(1)), int(match.group(2))) >= (6, 8)
            except OSError:
                pass
    return False


def _reconfigure_kwin() -> None:
    commands: list[list[str]] = []
    busctl_bin = shutil.which("busctl")
    if busctl_bin:
        commands.append([
            busctl_bin, "--user", "--expect-reply=false",
            "call", "org.kde.KWin", "/KWin", "org.kde.KWin", "reconfigure",
        ])
    for qdbus_name in ("qdbus6", "qdbus", "qdbus-qt6", "qdbus-qt5"):
        qdbus_bin = shutil.which(qdbus_name)
        if qdbus_bin:
            commands.append([qdbus_bin, "org.kde.KWin", "/KWin", "org.kde.KWin.reconfigure"])
            break
    dbus_send_bin = shutil.which("dbus-send")
    if dbus_send_bin:
        commands.append([
            dbus_send_bin, "--session", "--type=method_call",
            "--dest=org.kde.KWin", "/KWin", "org.kde.KWin.reconfigure",
        ])

    for cmd in commands:
        try:
            res = subprocess.run(
                cmd,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=5,
                check=False,
            )
            if res.returncode == 0:
                return
        except (OSError, subprocess.SubprocessError):
            continue


def ensure_kwin_popup_rule(
    config_home: Path | None = None,
    *,
    force: bool = False,
    notify_kwin: bool = True,
    lib_dirs: Sequence[Path] | None = None,
) -> bool:
    """
    Ensures a KDE KWin window rule exists so Uprising Launcher's untitled Chromium `<select>`
    popup windows stack above the launcher (`above=true`) without stealing focus (`acceptfocus=false`).
    Returns True if `kwinrulesrc` was created or updated, False if already up to date or non-KDE.
    """
    cfg_home = config_home if config_home is not None else _resolve_xdg_config_home()
    if config_home is None and not _has_kwin_environment(cfg_home):
        return False

    rules_path = cfg_home / "kwinrulesrc"
    try:
        text = rules_path.read_text(encoding="utf-8", errors="replace") if rules_path.is_file() else ""
    except OSError:
        return False

    ordered_ids = _kwin_rule_order(text)
    all_groups = _ini_groups(text)
    desc_target = KWIN_POPUP_RULE_DESCRIPTION.lower()

    matching_ids: list[str] = []
    for grp_id in ordered_ids + [g for g in all_groups if g != "General" and g not in ordered_ids]:
        grp = _ini_read_group(text, grp_id)
        grp_desc = _kconfig_unescape(grp.get("Description") or grp.get("description") or "").strip().lower()
        if grp_id == KWIN_POPUP_RULE_ID or grp_desc == desc_target:
            matching_ids.append(grp_id)

    target_id: str | None = matching_ids[0] if matching_ids else None
    if target_id is None:
        target_id = KWIN_POPUP_RULE_ID if KWIN_POPUP_RULE_ID not in all_groups else str(uuid.uuid4())

    existing_grp = _ini_read_group(text, target_id)
    is_disabled = existing_grp.get("Enabled", "true").strip().lower() == "false"
    if matching_ids and is_disabled and not force:
        return False

    desired_keys = {
        "Description": _kconfig_escape(KWIN_POPUP_RULE_DESCRIPTION),
        "types": "1",
        "wmclass": _kconfig_escape(KWIN_POPUP_WMCLASS_REGEX),
        "wmclassmatch": "3",
        "wmclasscomplete": "false",
        "title": "^$",
        "titlematch": "3",
        "acceptfocus": "false",
        "acceptfocusrule": "2",
        "above": "true",
        "aboverule": "3",
    }

    already_ordered_once = (
        target_id in ordered_ids
        and len(matching_ids) == 1
        and not is_disabled
        and all(existing_grp.get(k) == v for k, v in desired_keys.items())
    )
    if already_ordered_once:
        return False

    stale_ids = [mid for mid in matching_ids if mid != target_id]
    for stale_id in stale_ids:
        text = _ini_remove_group(text, stale_id)
    ordered_ids = [rid for rid in ordered_ids if rid not in stale_ids]
    if target_id not in ordered_ids:
        ordered_ids.append(target_id)

    general = _ini_read_group(text, "General")
    csv_ids = ",".join(ordered_ids)
    if _kwin_prefers_order_key(general, lib_dirs=lib_dirs):
        text = _ini_set_key(text, "General", "Order", csv_ids)
        if "rules" in general:
            text = _ini_set_key(text, "General", "rules", csv_ids)
        if "count" in general:
            text = _ini_set_key(text, "General", "count", str(len(ordered_ids)))
    else:
        text = _ini_set_key(text, "General", "count", str(len(ordered_ids)))
        text = _ini_set_key(text, "General", "rules", csv_ids)

    if is_disabled and force:
        text = _ini_set_key(text, target_id, "Enabled", None)
    for k, v in desired_keys.items():
        text = _ini_set_key(text, target_id, k, v)

    try:
        cfg_home.mkdir(parents=True, exist_ok=True)
        existing_mode = (rules_path.stat().st_mode & 0o777) if rules_path.exists() else 0o644
        fd, tmp_name = tempfile.mkstemp(prefix=".kwinrulesrc.", suffix=".tmp", dir=str(cfg_home))
        try:
            with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
                fh.write(text)
            os.chmod(tmp_name, existing_mode)
            os.replace(tmp_name, rules_path)
        except Exception:
            Path(tmp_name).unlink(missing_ok=True)
            raise
    except OSError as exc:
        print(f"Warning: Could not update KDE KWin rule at {rules_path}: {exc}")
        return False

    if notify_kwin:
        _reconfigure_kwin()
    print(f"==> Configured KDE KWin window rule for Uprising Launcher dropdown popups ({rules_path})")
    return True


def apply_window_overrides(cfg: RunnerConfig) -> None:
    """Applies Wine X11 driver, scoped DLL overrides, window management fixes, and KDE KWin popup rules."""
    apply_reg_content(cfg, build_uprising_reg_content())
    ensure_kwin_popup_rule(force=True)


def init_prefix_overrides(cfg: RunnerConfig) -> None:
    use_umu = cfg.runner_type.lower() == "umu" and resolve_umu_bin() is not None
    boot_env = {"WINEDLLOVERRIDES": "mscoree,mshtml="} if not use_umu else None
    boot_res = run_in_prefix(cfg, ["wineboot", "-u"], extra_env=boot_env, capture_stderr=True)

    deadline = time.monotonic() + 3.0
    while not cfg.drive_c.is_dir() and time.monotonic() < deadline:
        time.sleep(0.25)

    if not cfg.drive_c.is_dir():
        err_lines = [
            ln.strip()
            for ln in (boot_res.stderr or b"").decode("utf-8", errors="ignore").splitlines()
            if ln.strip()
        ]
        err_snippet = "\n".join(f"  {ln}" for ln in err_lines[-15:])
        msg = (
            f"Error: Wine prefix initialization failed at '{_pretty_path(cfg.prefix_path)}' "
            f"(exit {boot_res.returncode}); 'drive_c' was not created."
        )
        if err_snippet:
            msg += f"\n{err_snippet}"
        sys.exit(msg)

    apply_window_overrides(cfg)


def clear_stale_electron_locks(cfg: RunnerConfig) -> None:
    """Removes leftover Chromium Singleton* lock files across all Uprising Electron userData directories."""
    users_dir = cfg.drive_c / "users"
    if not users_dir.is_dir():
        return
    for data_dir in UPRISING_ELECTRON_DATA_DIRS:
        for lock_file in users_dir.glob(f"*/AppData/Roaming/{data_dir}/Singleton*"):
            try:
                lock_file.unlink()
            except OSError:
                pass


def _bridge_dir_pair(src_dir: Path, dst_dir: Path) -> None:
    if dst_dir.is_symlink():
        try:
            dst_dir.resolve(strict=True)
        except OSError:
            dst_dir.unlink(missing_ok=True)
    elif dst_dir.is_dir() and not any(dst_dir.iterdir()):
        try:
            dst_dir.rmdir()
        except OSError:
            pass

    if src_dir.is_dir() and not dst_dir.exists():
        dst_dir.parent.mkdir(parents=True, exist_ok=True)
        dst_dir.symlink_to(src_dir)


def ensure_profile_bridge(cfg: RunnerConfig) -> None:
    """
    Safely bridges Uprising AppData/Local client directories and Electron Roaming
    userData between `steamuser` and `$USER` if a prefix was migrated between
    `umu`/Proton and `wine`.
    """
    users_dir = cfg.drive_c / "users"
    steam_user = users_dir / "steamuser"
    host_user = users_dir / os.environ.get("USER", "")

    if not steam_user.is_dir() or not host_user.is_dir():
        return

    try:
        if steam_user.resolve() == host_user.resolve():
            return
    except OSError:
        return

    if cfg.runner_type.lower() == "umu":
        src_user, dst_user = host_user, steam_user
    else:
        src_user, dst_user = steam_user, host_user

    for local_dir in UPRISING_LOCAL_DATA_DIRS:
        _bridge_dir_pair(
            src_user / f"AppData/Local/{local_dir}",
            dst_user / f"AppData/Local/{local_dir}",
        )
    for data_dir in UPRISING_ELECTRON_DATA_DIRS:
        _bridge_dir_pair(
            src_user / f"AppData/Roaming/{data_dir}",
            dst_user / f"AppData/Roaming/{data_dir}",
        )


# ---------------------------------------------------------------------------
# Launcher & Client Discovery / Provisioning
# ---------------------------------------------------------------------------


def normalize_launcher_variant(value: str | None) -> str:
    raw = (value or "").strip().lower()
    if raw in ("32", "32-bit", "32bit", "classic"):
        return "32"
    if raw in ("64", "64-bit", "64bit", "preview"):
        return "64"
    if raw == "both":
        return "both"
    return ""


def classify_launcher_variant(exe_path: str | Path) -> str:
    p = Path(exe_path)
    low = p.name.lower()
    parent_low = p.parent.name.lower()
    if low in PREVIEW_64_LAUNCHER_NAMES or "64 bit" in low or "64-bit" in low or "preview" in low:
        return "64"
    if "64 bit" in parent_low or "64-bit" in parent_low or "preview" in parent_low:
        return "64"
    return "32"


def _launcher_search_roots(drive_c: Path) -> list[Path]:
    return [
        drive_c / "Program Files/Uprising Launcher",
        drive_c / "Program Files/64 Bit Uprising Client",
        drive_c / "Program Files (x86)/Uprising Launcher",
        drive_c / "Program Files/SWG Uprising",
        drive_c / "users",
    ]


def find_uprising_launcher_by_variant(cfg: RunnerConfig, variant: str) -> str:
    target_var = normalize_launcher_variant(variant)
    if target_var not in ("32", "64"):
        return ""

    drive_c = cfg.drive_c
    valid_names = PREVIEW_64_LAUNCHER_NAMES if target_var == "64" else CLASSIC_LAUNCHER_NAMES
    candidates: list[Path] = []

    configured_str = cfg.launcher_64_exe if target_var == "64" else cfg.launcher_32_exe
    for cand_str in (configured_str, cfg.launcher_exe):
        if cand_str:
            cand = Path(cand_str)
            if cand.is_file() and classify_launcher_variant(cand) == target_var:
                candidates.append(cand)

    for base in _launcher_search_roots(drive_c):
        if not base.is_dir():
            continue
        for exe in base.rglob("*.exe"):
            low = exe.name.lower()
            if low in valid_names and "setup" not in low and "uninstall" not in low:
                candidates.append(exe)

    if not candidates:
        return ""

    newest = max(set(candidates), key=lambda p: p.stat().st_mtime)
    return str(newest)


def sync_discovered_launchers(cfg: RunnerConfig) -> None:
    """Refreshes 32-bit/64-bit launcher paths on disk and keeps default_launcher / launcher_exe consistent."""
    found_32 = find_uprising_launcher_by_variant(cfg, "32")
    found_64 = find_uprising_launcher_by_variant(cfg, "64")
    cfg.launcher_32_exe = found_32
    cfg.launcher_64_exe = found_64

    default_var = normalize_launcher_variant(cfg.default_launcher)
    if default_var not in ("32", "64"):
        default_var = ""
        if cfg.launcher_exe:
            configured = Path(cfg.launcher_exe)
            if configured.is_file():
                inferred = classify_launcher_variant(configured)
                if (inferred == "64" and found_64) or (inferred == "32" and found_32):
                    default_var = inferred
        if not default_var:
            if found_64:
                default_var = "64"
            elif found_32:
                default_var = "32"
        cfg.default_launcher = default_var

    if cfg.default_launcher == "64" and found_64:
        cfg.launcher_exe = found_64
    elif cfg.default_launcher == "32" and found_32:
        cfg.launcher_exe = found_32
    elif found_64:
        cfg.launcher_exe = found_64
    elif found_32:
        cfg.launcher_exe = found_32
    else:
        cfg.launcher_exe = ""


def find_uprising_launcher(cfg: RunnerConfig, variant: str | None = None) -> str:
    if variant is not None:
        norm = normalize_launcher_variant(variant)
        if norm in ("32", "64"):
            return find_uprising_launcher_by_variant(cfg, norm)
        return ""

    preferred = normalize_launcher_variant(cfg.default_launcher)
    if preferred not in ("32", "64") and cfg.launcher_exe:
        configured = Path(cfg.launcher_exe)
        if configured.is_file():
            preferred = classify_launcher_variant(configured)

    if preferred in ("32", "64"):
        pref_exe = find_uprising_launcher_by_variant(cfg, preferred)
        if pref_exe:
            return pref_exe

    found_64 = find_uprising_launcher_by_variant(cfg, "64")
    found_32 = find_uprising_launcher_by_variant(cfg, "32")
    if found_64 and not found_32:
        return found_64
    if found_32 and not found_64:
        return found_32
    if found_64 and found_32:
        newest = max((Path(found_64), Path(found_32)), key=lambda p: p.stat().st_mtime)
        return str(newest)
    return ""


def find_uprising_client_exe(
    cfg: RunnerConfig,
    fallback_dir: Path | None = None,
    variant: str | None = None,
) -> Path | None:
    """Locates the active SWG Uprising client executable (`SWGEmu.exe` or `SwgClient_r.exe`)."""
    drive_c = cfg.drive_c
    host_user = os.environ.get("USER", "")
    user_order = [host_user, "steamuser"] if cfg.runner_type.lower() != "umu" else ["steamuser", host_user]

    norm_var = normalize_launcher_variant(variant)
    if norm_var not in ("32", "64"):
        norm_var = ""

    if norm_var == "64":
        prefer_x64 = True
        client_specs = list(CLIENT_64_SPECS)
        target_names: tuple[str, ...] = ("swgclient_r.exe",)
        fallback_names: tuple[str, ...] = ("SwgClient_r.exe",)
        allow_x64 = True
    elif norm_var == "32":
        prefer_x64 = False
        client_specs = list(CLIENT_32_SPECS)
        target_names = ("swgemu.exe",)
        fallback_names = ("SWGEmu.exe",)
        allow_x64 = False
    else:
        default_var = normalize_launcher_variant(cfg.default_launcher)
        launcher_low = Path(cfg.launcher_exe).name.lower() if cfg.launcher_exe else ""
        prefer_x64 = (default_var == "64") or (
            default_var != "32" and (("64 bit" in launcher_low) or ("preview" in launcher_low))
        )
        client_specs = [*CLIENT_64_SPECS, *CLIENT_32_SPECS] if prefer_x64 else [*CLIENT_32_SPECS, *CLIENT_64_SPECS]
        target_names = ("swgclient_r.exe", "swgemu.exe") if prefer_x64 else ("swgemu.exe", "swgclient_r.exe")
        fallback_names = ("SwgClient_r.exe", "SWGEmu.exe") if prefer_x64 else ("SWGEmu.exe", "SwgClient_r.exe")
        allow_x64 = True

    def _find_x64_glob() -> Path | None:
        users_dir = drive_c / "users"
        for user in user_order:
            if not user:
                continue
            user_dir = users_dir / user
            if user_dir.is_dir():
                for exe in sorted(user_dir.glob("AppData/Local/*/Uprising/Client*/SwgClient_r.exe")):
                    if exe.is_file():
                        return exe
        if users_dir.is_dir():
            for exe in sorted(users_dir.glob("*/AppData/Local/*/Uprising/Client*/SwgClient_r.exe")):
                if exe.is_file():
                    return exe
        return None

    for rel_dir, exe_name in client_specs:
        for user in user_order:
            if not user:
                continue
            candidate = drive_c / "users" / user / rel_dir / exe_name
            if candidate.is_file():
                return candidate

    users_dir = drive_c / "users"
    if users_dir.is_dir():
        for rel_dir, exe_name in client_specs:
            for exe in users_dir.glob(f"*/{rel_dir}/{exe_name}"):
                if exe.is_file():
                    return exe
            if prefer_x64 and exe_name == "SwgClient_r.exe" and rel_dir == CLIENT_64_SPECS[-1][0]:
                glob_hit = _find_x64_glob()
                if glob_hit:
                    return glob_hit
        if allow_x64 and not prefer_x64:
            glob_hit = _find_x64_glob()
            if glob_hit:
                return glob_hit

    if drive_c.is_dir():
        found_by_name: dict[str, Path] = {}
        for root, dirs, files in os.walk(drive_c):
            rel_depth = len(Path(root).relative_to(drive_c).parts)
            if rel_depth > 8:
                dirs[:] = []
                continue
            for fname in files:
                low = fname.lower()
                if low in target_names and low not in found_by_name:
                    found_by_name[low] = Path(root) / fname
        for tname in target_names:
            if tname in found_by_name:
                return found_by_name[tname]

    if fallback_dir:
        for exe_name in fallback_names:
            cand = fallback_dir / exe_name
            if cand.is_file():
                return cand
    return None


def find_uprising_client_dir(
    cfg: RunnerConfig,
    fallback_dir: Path | None = None,
    variant: str | None = None,
) -> Path | None:
    """Locates the directory containing the Uprising client executable (`SWGEmu.exe` or `SwgClient_r.exe`)."""
    exe = find_uprising_client_exe(cfg, fallback_dir=fallback_dir, variant=variant)
    return exe.parent if exe else None


def find_all_uprising_client_dirs(cfg: RunnerConfig) -> list[Path]:
    """Returns all installed Uprising client directories (Classic `Client` and/or `Client-NGE-x64`)."""
    dirs: list[Path] = []
    seen: set[Path] = set()
    users_dir = cfg.drive_c / "users"
    if users_dir.is_dir():
        for rel_dir, exe_name in (*CLIENT_32_SPECS, *CLIENT_64_SPECS):
            for exe in users_dir.glob(f"*/{rel_dir}/{exe_name}"):
                resolved = exe.parent.resolve()
                if resolved not in seen:
                    seen.add(resolved)
                    dirs.append(exe.parent)
        for exe in users_dir.glob("*/AppData/Local/*/Uprising/Client*/SwgClient_r.exe"):
            resolved = exe.parent.resolve()
            if resolved not in seen:
                seen.add(resolved)
                dirs.append(exe.parent)

    for variant in ("32", "64"):
        client_exe = find_uprising_client_exe(cfg, variant=variant)
        if client_exe:
            resolved = client_exe.parent.resolve()
            if resolved not in seen:
                seen.add(resolved)
                dirs.append(client_exe.parent)
    return dirs


def find_launcher_installer_candidates(variant: str | None, search_dirs: Sequence[Path]) -> list[Path]:
    norm_var = normalize_launcher_variant(variant)
    matches: list[Path] = []
    seen: set[Path] = set()

    for base_dir in search_dirs:
        if not base_dir.is_dir():
            continue
        for root, dirs, files in os.walk(base_dir):
            rel_parts = Path(root).relative_to(base_dir).parts
            if "drive_c" in rel_parts or len(rel_parts) > 2:
                dirs[:] = []
                continue
            for fname in files:
                low = fname.lower()
                if not low.endswith(".exe"):
                    continue
                if "uprising" not in low:
                    continue
                if any(skip in low for skip in ("uninstall", "swgemu", "swgclient")):
                    continue
                is_64 = "64" in low or "preview" in low
                if norm_var == "64" and not is_64:
                    continue
                if norm_var == "32" and is_64:
                    continue
                cand = Path(root) / fname
                try:
                    resolved = cand.resolve()
                except OSError:
                    resolved = cand
                if cand.is_file() and resolved not in seen:
                    seen.add(resolved)
                    matches.append(cand)

    matches.sort(key=lambda p: p.stat().st_mtime, reverse=True)
    return matches


def install_uprising_launcher(
    cfg: RunnerConfig,
    variant: str | None = None,
    search_dir: Path | None = None,
) -> str:
    norm_var = normalize_launcher_variant(variant)
    if norm_var == "64":
        print("\n==> Installing 64-bit Preview Uprising Launcher...")
        prompt_ctx = "64-bit Preview Uprising Launcher Setup (.exe)"
    elif norm_var == "32":
        print("\n==> Installing 32-bit Classic Uprising Launcher...")
        prompt_ctx = "32-bit Classic Uprising Launcher Setup (.exe)"
    else:
        print("\nUprising Launcher executable was not found in this prefix.")
        prompt_ctx = "Uprising Launcher Setup (.exe)"

    require_tty_for_prompt(prompt_ctx)
    setup_exe: Path | None = None
    candidates = find_launcher_installer_candidates(
        norm_var if norm_var in ("32", "64") else None,
        _candidate_download_dirs(search_dir),
    )
    if candidates:
        cand = candidates[0]
        ans = (
            input(f"Found {prompt_ctx}:\n  {_pretty_path(cand)}\nUse this installer? [Y/n]: ")
            .strip()
            .lower()
            or "y"
        )
        if ans.startswith("y"):
            setup_exe = cand

    if setup_exe is None:
        setup_exe = _prompt_file_or_gui(
            prompt_label=f"downloaded {prompt_ctx}",
            gui_title=f"Select {prompt_ctx}",
            start_dir=Path.home() / "Downloads",
            kdialog_filter="Windows Executables (*.exe *.EXE)",
            zenity_filter="Windows Executables | *.exe *.EXE",
        )

    sevenzip = ensure_7zip(cfg.is_steamos)
    is_preview_hint = "64" in setup_exe.name.lower() or "preview" in setup_exe.name.lower()
    default_dir_name = "64 Bit Uprising Client" if (norm_var == "64" or is_preview_hint) else "Uprising Launcher"

    installed_exe_path: Path | None = None
    with tempfile.TemporaryDirectory() as tmp:
        stage_dir = Path(tmp)
        try:
            print("==> Inspecting Uprising Launcher installer archive...")
            subprocess.run(
                [sevenzip, "x", "-y", f"-o{stage_dir}", str(setup_exe)],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                check=False,
            )
            for item in stage_dir.rglob("*"):
                if not item.is_file():
                    continue
                low = item.name.lower()
                if low in ("app-64.7z", "app-32.7z"):
                    app_stage = stage_dir / "unpacked_app"
                    app_stage.mkdir(parents=True, exist_ok=True)
                    subprocess.run(
                        [sevenzip, "x", "-y", f"-o{app_stage}", str(item)],
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                        check=True,
                    )
                    found_exe: Path | None = None
                    for candidate in app_stage.iterdir():
                        cand_low = candidate.name.lower()
                        if (
                            candidate.is_file()
                            and cand_low in VALID_LAUNCHER_NAMES
                            and "setup" not in cand_low
                            and "uninstall" not in cand_low
                        ):
                            found_exe = candidate
                            break
                    if found_exe:
                        detected_var = classify_launcher_variant(found_exe)
                    elif norm_var in ("32", "64"):
                        detected_var = norm_var
                    else:
                        detected_var = "64" if is_preview_hint else "32"
                    dir_name = "64 Bit Uprising Client" if detected_var == "64" else "Uprising Launcher"
                    target_dir = cfg.drive_c / "Program Files" / dir_name
                    target_dir.mkdir(parents=True, exist_ok=True)
                    shutil.copytree(app_stage, target_dir, dirs_exist_ok=True)
                    if found_exe:
                        installed_exe_path = target_dir / found_exe.name
                    else:
                        for candidate in target_dir.iterdir():
                            cand_low = candidate.name.lower()
                            if (
                                candidate.is_file()
                                and cand_low in VALID_LAUNCHER_NAMES
                                and "setup" not in cand_low
                                and "uninstall" not in cand_low
                            ):
                                installed_exe_path = candidate
                                break
                    if installed_exe_path and installed_exe_path.is_file():
                        os.utime(installed_exe_path, None)
                    print(f"==> Extracted Uprising Launcher directly to {target_dir}")
                    break
                if low in VALID_LAUNCHER_NAMES and "setup" not in low and "uninstall" not in low:
                    detected_var = classify_launcher_variant(item)
                    dir_name = "64 Bit Uprising Client" if detected_var == "64" else default_dir_name
                    target_dir = cfg.drive_c / "Program Files" / dir_name
                    target_dir.mkdir(parents=True, exist_ok=True)
                    shutil.copytree(
                        item.parent,
                        target_dir,
                        dirs_exist_ok=True,
                        ignore=shutil.ignore_patterns("$PLUGINSDIR", "$R0", "*.nsi"),
                    )
                    installed_exe_path = target_dir / item.name
                    if installed_exe_path.is_file():
                        os.utime(installed_exe_path, None)
                    print(f"==> Extracted Uprising Launcher directly to {target_dir}")
                    break
        except Exception:
            installed_exe_path = None

    if installed_exe_path and installed_exe_path.is_file():
        return str(installed_exe_path)

    print(f"==> Running Uprising Launcher Setup via {cfg.runner_type} (keep the default C:\\ install path)...")
    run_in_prefix(cfg, [str(setup_exe)], quiet=False)
    target_var = norm_var if norm_var in ("32", "64") else ("64" if is_preview_hint else "32")
    return find_uprising_launcher_by_variant(cfg, target_var) or find_uprising_launcher(cfg)


def prompt_launcher_install_choice(existing_32: str, existing_64: str) -> str:
    """Prompts user to install 64-bit Preview, 32-bit Classic, both, or keep existing launchers."""
    require_tty_for_prompt("Uprising Launcher selection")
    if existing_32 or existing_64:
        print("\nDetected existing launcher(s) in this prefix:")
        if existing_64:
            print(f"  - 64-bit Preview: {existing_64}")
        if existing_32:
            print(f"  - 32-bit Classic: {existing_32}")
        while True:
            raw = (
                input("Install or update launcher? [keep / 64 / 32 / both] (default: keep): ")
                .strip()
                .lower()
            )
            if raw in ("", "k", "keep"):
                return "keep"
            norm = normalize_launcher_variant(raw)
            if norm in ("64", "32", "both"):
                return norm
            print("  Please enter 'keep', '64', '32', or 'both'.")

    print("\nSelect Uprising Launcher to install:")
    print("  [1] 64-bit Preview (SwgClient_r.exe)")
    print("  [2] 32-bit Classic (SWGEmu.exe)")
    print("  [3] Both side-by-side (shared C:/SWG retail files, separate client installs)")
    while True:
        raw = input("Choice [1 / 2 / 3] (default: 1): ").strip().lower()
        if raw in ("", "1", "64", "64-bit", "64bit", "preview"):
            return "64"
        if raw in ("2", "32", "32-bit", "32bit", "classic"):
            return "32"
        if raw in ("3", "both"):
            return "both"
        print("  Please enter 1 (64-bit), 2 (32-bit), or 3 (both).")


def install_launchers_for_choice(
    cfg: RunnerConfig,
    choice: str,
    prompt_default_when_both: bool = True,
    search_dir: Path | None = None,
) -> str:
    """Installs selected launcher variant(s), refreshes discovered paths, and sets default_launcher."""
    norm_choice = normalize_launcher_variant(choice)
    installed_variants: list[str] = []

    if norm_choice == "both":
        exe_32 = install_uprising_launcher(cfg, variant="32", search_dir=search_dir)
        if exe_32:
            var_32 = classify_launcher_variant(exe_32)
            if var_32 == "32":
                cfg.launcher_32_exe = exe_32
            else:
                cfg.launcher_64_exe = exe_32
            installed_variants.append(var_32)
        exe_64 = install_uprising_launcher(cfg, variant="64", search_dir=search_dir)
        if exe_64:
            var_64 = classify_launcher_variant(exe_64)
            if var_64 == "64":
                cfg.launcher_64_exe = exe_64
            else:
                cfg.launcher_32_exe = exe_64
            installed_variants.append(var_64)
    elif norm_choice in ("32", "64"):
        exe_path = install_uprising_launcher(cfg, variant=norm_choice, search_dir=search_dir)
        if exe_path:
            actual_var = classify_launcher_variant(exe_path)
            if actual_var == "64":
                cfg.launcher_64_exe = exe_path
            else:
                cfg.launcher_32_exe = exe_path
            installed_variants.append(actual_var)

    sync_discovered_launchers(cfg)

    if cfg.launcher_32_exe and cfg.launcher_64_exe:
        if prompt_default_when_both and sys.stdin.isatty():
            cur_def = cfg.default_launcher if cfg.default_launcher in ("32", "64") else "64"
            while True:
                raw = (
                    input(f"Default launcher when running without --launcher [64 / 32] (default: {cur_def}): ")
                    .strip()
                    .lower()
                )
                if raw == "":
                    cfg.default_launcher = cur_def
                    break
                norm_def = normalize_launcher_variant(raw)
                if norm_def in ("32", "64"):
                    cfg.default_launcher = norm_def
                    break
                print("  Please enter '64' or '32'.")
        elif len(installed_variants) == 1:
            cfg.default_launcher = installed_variants[0]
        elif cfg.default_launcher not in ("32", "64"):
            cfg.default_launcher = "64"
    elif len(installed_variants) == 1:
        cfg.default_launcher = installed_variants[0]

    sync_discovered_launchers(cfg)
    return cfg.default_launcher or (installed_variants[-1] if installed_variants else "")


def upsert_swg_cfg(cfg_path: Path, updates: dict[str, dict[str, object]]) -> None:
    """Safely updates [Section] key=value pairs in a SWG .cfg file while preserving other entries."""
    lines: list[str] = []
    if cfg_path.is_file():
        lines = cfg_path.read_text(encoding="utf-8", errors="ignore").splitlines()

    sections: list[tuple[str | None, list[str]]] = []
    current_sec: str | None = None
    current_lines: list[str] = []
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
                new_s_lines: list[str] = []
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

    out_lines: list[str] = []
    for _, s_lines in sections:
        if not s_lines:
            continue
        if out_lines and out_lines[-1].strip() != "":
            out_lines.append("")
        out_lines.extend(s_lines)

    cfg_path.write_text("\n".join(out_lines).rstrip() + "\n", encoding="utf-8")


def read_launcher_version(launcher_exe: Path) -> str:
    """Reads the launcher version from `resources/app.asar` (package.json). Returns "" if unreadable."""
    try:
        with (launcher_exe.parent / "resources" / "app.asar").open("rb") as fh:
            _, header_size, _, json_len = struct.unpack("<4I", fh.read(16))
            entry = json.loads(fh.read(json_len))["files"]["package.json"]
            fh.seek(8 + header_size + int(entry["offset"]))
            return str(json.loads(fh.read(int(entry["size"])))["version"])
    except (OSError, ValueError, KeyError, TypeError, struct.error):
        return ""


def find_pending_launcher_update(cfg: RunnerConfig, launcher_exe: Path) -> tuple[Path, str] | None:
    """Returns (installer, version) for a verified, newer classic launcher update the updater downloaded."""
    current = read_launcher_version(launcher_exe)
    if not current:
        return None
    best: tuple[Path, str] | None = None
    pattern = "users/*/AppData/Local/uprising-launcher-updater/pending/update-info.json"
    for info_file in cfg.drive_c.glob(pattern):
        try:
            info = json.loads(info_file.read_text(encoding="utf-8"))
            match = re.fullmatch(r"UprisingSetup-(\d+\.\d+\.\d+)\.exe", info["fileName"])
            if not match:
                continue
            version = match.group(1)
            newest = best[1] if best else current
            if _parse_version_tuple(version) <= _parse_version_tuple(newest):
                continue
            installer = info_file.parent / info["fileName"]
            digest = hashlib.sha512()
            with installer.open("rb") as fh:
                for chunk in iter(lambda: fh.read(1 << 20), b""):
                    digest.update(chunk)
            if base64.b64encode(digest.digest()).decode("ascii") != info["sha512"]:
                print(f"Warning: Skipping launcher update {version}: checksum mismatch.")
                continue
            best = (installer, version)
        except (OSError, ValueError, KeyError, TypeError):
            continue
    return best


def apply_pending_launcher_update(cfg: RunnerConfig, launcher_exe: str) -> bool:
    """Unpacks a pending classic launcher update in place. Never runs the installer."""
    target = Path(launcher_exe)
    if classify_launcher_variant(target) != "32":
        return False
    pending = find_pending_launcher_update(cfg, target)
    if not pending:
        return False
    installer, version = pending
    print(f"==> Applying downloaded Uprising Launcher update {version}...")
    try:
        sevenzip = ensure_7zip(cfg.is_steamos or is_steamos())
        with tempfile.TemporaryDirectory() as tmp:
            stage = Path(tmp)
            quiet = {"stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL, "check": False}
            subprocess.run([sevenzip, "x", "-y", f"-o{stage}", str(installer)], **quiet)
            payload = next((f for f in stage.rglob("*") if f.name.lower() in ("app-64.7z", "app-32.7z")), None)
            if payload is None:
                print("Warning: Could not unpack the update; keeping the current launcher.")
                return False
            app_dir = stage / "unpacked_app"
            subprocess.run([sevenzip, "x", "-y", f"-o{app_dir}", str(payload)], **{**quiet, "check": True})
            if not (app_dir / target.name).is_file():
                print("Warning: Update does not contain the launcher; keeping the current one.")
                return False
            shutil.copytree(app_dir, target.parent, dirs_exist_ok=True)
        os.utime(target, None)
    except (OSError, subprocess.SubprocessError) as exc:
        print(f"Warning: Launcher update failed: {exc}")
        return False
    print(f"==> Launcher updated to {version}.")
    return True


def sync_client_configs(target_dir: Path) -> None:
    """
    Removes legacy invalid `dxvk.conf` keys and ensures `user.cfg` and `options.cfg`
    enable multi-boxing (`allowMultipleInstances=true`) and borderless windowed mode
    (`windowed=1`, `borderlessWindow=1`) without touching Uprising's bundled DXVK v3.x.
    """
    if not target_dir.is_dir():
        return

    dxvk_conf = target_dir / "dxvk.conf"
    if dxvk_conf.is_file():
        try:
            content = dxvk_conf.read_text(encoding="utf-8", errors="ignore")
            if "d3d9.forceWindowedMode" in content:
                dxvk_conf.unlink()
                print(f"==> Removed invalid dxvk.conf in {target_dir}")
        except OSError:
            pass

    upsert_swg_cfg(
        target_dir / "user.cfg",
        {
            "SwgClient": {
                "allowMultipleInstances": "true",
            },
            "ClientGraphics": {
                "windowed": 1,
                "borderlessWindow": 1,
            },
        },
    )

    upsert_swg_cfg(
        target_dir / "options.cfg",
        {
            "ClientGraphics": {
                "windowed": 1,
                "borderlessWindow": 1,
            },
        },
    )


# ---------------------------------------------------------------------------
# Desktop Shortcut & Launcher Icon Extraction
# ---------------------------------------------------------------------------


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


def extract_launcher_icon(exe_path: Path, icon_base: Path) -> Path | None:
    """
    Scans a Windows PE executable (`Uprising Launcher.exe` / `64 Bit Uprising Client.exe`)
    for embedded PNG or DIB icon resources and writes to `<icon_base>.png` / `.ico`.
    Falls back to loose `.png` or `.ico` icon files alongside the executable.
    """
    if not exe_path.is_file():
        return None

    dest_png = icon_base.with_suffix(".png")
    try:
        data = exe_path.read_bytes()
    except OSError:
        data = b""

    best_dim = 0
    best_blob: bytes | None = None
    search_pos = 0

    while data:
        start = data.find(PNG_SIGNATURE, search_pos)
        if start == -1:
            break
        search_pos = start + len(PNG_SIGNATURE)

        # Need at least signature (8) + IHDR length/type/data/crc (25)
        if start + 33 > len(data):
            break
        ihdr_len, ihdr_type = struct.unpack(">I4s", data[start + 8 : start + 16])
        if ihdr_len != 13 or ihdr_type != b"IHDR":
            continue

        width, height = struct.unpack(">II", data[start + 16 : start + 24])
        if width != height or not (32 <= width <= 1024):
            continue

        # Walk PNG chunks to locate the exact end of the IEND chunk
        pos = start + 8
        valid_end = -1
        while pos + 12 <= len(data):
            chunk_len, chunk_type = struct.unpack(">I4s", data[pos : pos + 8])
            next_pos = pos + 12 + chunk_len
            if next_pos > len(data):
                break
            if chunk_type == b"IEND" and chunk_len == 0:
                valid_end = next_pos
                break
            pos = next_pos

        if valid_end != -1 and width >= best_dim:
            best_dim = width
            best_blob = data[start:valid_end]

    if best_blob:
        dest_png.parent.mkdir(parents=True, exist_ok=True)
        dest_png.write_bytes(best_blob)
        return dest_png

    # Fallback 1: loose PNG assets in the launcher directory
    for candidate in sorted(exe_path.parent.rglob("*.png")):
        if "icon" in candidate.name.lower() or "logo" in candidate.name.lower():
            dest_png.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(candidate, dest_png)
            return dest_png

    # Fallback 2: loose ICO asset in the launcher directory
    for candidate in sorted(exe_path.parent.rglob("*.ico")):
        dest_ico = icon_base.with_suffix(".ico")
        dest_ico.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(candidate, dest_ico)
        return dest_ico

    # Fallback 3: extract .rsrc/*/ICON resources via 7z/7zz and wrap DIB as .ico
    sevenzip = _find_existing_7zip()
    if sevenzip:
        with tempfile.TemporaryDirectory(prefix="swg_uprising_icon_") as tmpdir:
            subprocess.run(
                [sevenzip, "x", "-y", f"-o{tmpdir}", str(exe_path), ".rsrc/*/ICON/*", ".rsrc/ICON/*"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                check=False,
            )
            icon_files = sorted(
                (p for p in Path(tmpdir).rglob("*") if p.is_file()),
                key=lambda p: p.stat().st_size,
                reverse=True,
            )
            for fpath in icon_files:
                raw = fpath.read_bytes()
                if raw.startswith(PNG_SIGNATURE):
                    dest_png.parent.mkdir(parents=True, exist_ok=True)
                    dest_png.write_bytes(raw)
                    return dest_png
            for fpath in icon_files:
                wrapped = _wrap_dib_as_ico(fpath.read_bytes())
                if wrapped:
                    dest_ico = icon_base.with_suffix(".ico")
                    dest_ico.parent.mkdir(parents=True, exist_ok=True)
                    dest_ico.write_bytes(wrapped)
                    return dest_ico

    return None


def resolve_desktop_dir() -> Path | None:
    """Resolves the user's XDG Desktop directory if it exists."""
    xdg_bin = shutil.which("xdg-user-dir")
    if xdg_bin:
        res = subprocess.run(
            [xdg_bin, "DESKTOP"],
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
            check=False,
        )
        out = res.stdout.strip()
        if out:
            candidate = Path(out).expanduser()
            if candidate.is_dir():
                return candidate

    fallback = Path.home() / "Desktop"
    return fallback if fallback.is_dir() else None


def _remove_generated_desktop_file(path: Path) -> None:
    """Removes a previously generated `.desktop` shortcut only if it invokes an Uprising wrapper script."""
    if not path.is_file():
        return
    try:
        low = path.read_text(encoding="utf-8", errors="ignore").lower()
        if "uprising" in low and ".py" in low:
            path.unlink()
    except OSError:
        pass


def _resolve_shortcut_icon(launcher_path: Path | None, client_dir: Path, icon_stem: str) -> Path | None:
    user_icon_base = Path.home() / f".local/share/icons/{icon_stem}"
    icon_path: Path | None = None

    if launcher_path and launcher_path.is_file():
        icon_path = extract_launcher_icon(launcher_path, user_icon_base)
        if icon_path and icon_path.is_file():
            shutil.copy2(icon_path, client_dir / icon_path.name)

    if not icon_path:
        for ext in (".png", ".ico"):
            existing_user = user_icon_base.with_suffix(ext)
            existing_local = client_dir / f"{icon_stem}{ext}"
            if existing_user.is_file():
                icon_path = existing_user
                break
            if existing_local.is_file():
                icon_path = existing_local
                break
    return icon_path


def _write_desktop_shortcut(
    filename: str,
    name: str,
    exec_cmd: str,
    work_dir: Path,
    wm_class: str,
    icon_path: Path | None,
    apps_dir: Path,
    desktop_dir: Path | None,
) -> None:
    lines = [
        "[Desktop Entry]",
        "Type=Application",
        f"Name={name}",
        "Comment=Star Wars Galaxies Uprising",
        f"Exec={exec_cmd}",
        f"Path={work_dir}",
        "Terminal=false",
        "Categories=Game;",
        f"StartupWMClass={wm_class}",
    ]
    if icon_path:
        lines.insert(6, f"Icon={icon_path}")

    desktop_content = "\n".join(lines) + "\n"
    destinations = [apps_dir / filename]
    if desktop_dir:
        destinations.append(desktop_dir / filename)

    gio_bin = shutil.which("gio")
    for dest in destinations:
        dest.write_text(desktop_content, encoding="utf-8")
        dest.chmod(0o755)
        if desktop_dir and dest.parent == desktop_dir and gio_bin:
            subprocess.run(
                [gio_bin, "set", str(dest), "metadata::trusted", "true"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                check=False,
            )
        print(f"==> Created shortcut: {dest}")

    if icon_path:
        print(f"==> Installed launcher icon: {icon_path}")


def create_desktop_shortcuts(cfg: RunnerConfig, client_dir: Path, script_path: Path) -> None:
    """Creates application menu and Desktop `.desktop` launchers with extracted launcher icons."""
    sync_discovered_launchers(cfg)

    target_script = script_path.resolve()
    work_dir = client_dir.resolve()
    python_bin = shutil.which("python3") or sys.executable or "/usr/bin/python3"

    apps_dir = Path.home() / ".local/share/applications"
    apps_dir.mkdir(parents=True, exist_ok=True)
    desktop_dir = resolve_desktop_dir()
    base_dirs = [apps_dir] + ([desktop_dir] if desktop_dir else [])

    launcher_64 = Path(cfg.launcher_64_exe) if cfg.launcher_64_exe and Path(cfg.launcher_64_exe).is_file() else None
    launcher_32 = Path(cfg.launcher_32_exe) if cfg.launcher_32_exe and Path(cfg.launcher_32_exe).is_file() else None

    if launcher_64 and launcher_32:
        entries = [
            (
                "swg-uprising-64.desktop",
                "SWG Uprising (64-bit)",
                f'"{python_bin}" "{target_script}" --launcher 64',
                launcher_64,
                "swg-uprising-64",
            ),
            (
                "swg-uprising-32.desktop",
                "SWG Uprising (32-bit Classic)",
                f'"{python_bin}" "{target_script}" --launcher 32',
                launcher_32,
                "swg-uprising-32",
            ),
        ]
        for filename, label, exec_cmd, l_path, icon_stem in entries:
            icon_path = _resolve_shortcut_icon(l_path, client_dir, icon_stem)
            _write_desktop_shortcut(
                filename=filename,
                name=label,
                exec_cmd=exec_cmd,
                work_dir=work_dir,
                wm_class=l_path.name,
                icon_path=icon_path,
                apps_dir=apps_dir,
                desktop_dir=desktop_dir,
            )
        for base_dir in base_dirs:
            _remove_generated_desktop_file(base_dir / "swg-uprising.desktop")
    else:
        launcher_path = launcher_64 or launcher_32
        if not launcher_path:
            launcher_str = cfg.launcher_exe or find_uprising_launcher(cfg)
            launcher_path = Path(launcher_str) if launcher_str else None
        is_64 = bool(launcher_path and classify_launcher_variant(launcher_path) == "64")
        label = "SWG Uprising (64-bit)" if is_64 else "SWG Uprising"
        wm_class = launcher_path.name if launcher_path and launcher_path.name else "Uprising Launcher.exe"
        icon_path = _resolve_shortcut_icon(launcher_path, client_dir, "swg-uprising")
        _write_desktop_shortcut(
            filename="swg-uprising.desktop",
            name=label,
            exec_cmd=f'"{python_bin}" "{target_script}"',
            work_dir=work_dir,
            wm_class=wm_class,
            icon_path=icon_path,
            apps_dir=apps_dir,
            desktop_dir=desktop_dir,
        )
        for base_dir in base_dirs:
            _remove_generated_desktop_file(base_dir / "swg-uprising-32.desktop")
            _remove_generated_desktop_file(base_dir / "swg-uprising-64.desktop")

    update_db = shutil.which("update-desktop-database")
    if update_db:
        subprocess.run([update_db, str(apps_dir)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)


# ---------------------------------------------------------------------------
# Setup Wizard & Launch Routines
# ---------------------------------------------------------------------------


def _print_setup_banner(steamos: bool) -> None:
    desktop = os.environ.get("XDG_CURRENT_DESKTOP") or os.environ.get("DESKTOP_SESSION") or "unknown"
    session = os.environ.get("XDG_SESSION_TYPE") or "unknown"
    vk64, vk32, icd_count = check_host_vulkan()
    print("=" * 68)
    print(f"SWG Uprising Setup Wizard v{__version__}")
    print("=" * 68)
    print(f"  OS:      {_detect_os_pretty_name()} ({'SteamOS' if steamos else 'Linux'})")
    print(f"  Session: {desktop} / {session}")
    if vk64 and vk32 and icd_count > 0:
        print(f"  Vulkan:  [OK] 64-bit & 32-bit loaders ({icd_count} ICDs)")
    else:
        print(f"  Vulkan:  [WARN] 64-bit={'yes' if vk64 else 'no'}, 32-bit={'yes' if vk32 else 'no'}, ICDs={icd_count}")
        if not vk32:
            print("           Note: Classic 32-bit SWGEmu.exe requires 32-bit Vulkan (e.g. lib32-vulkan-radeon/intel).")
    print("\nBefore continuing, make sure you have downloaded:")
    print("  1. Retail Star Wars Galaxies Discs 1-3 ISOs (skip if reusing an existing C:/SWG)")
    print("  2. The SWG Uprising Launcher Setup (.exe) from the Uprising website/Discord")
    print("-" * 68)


def run_initial_setup(
    script_source_dir: Path,
    prefix_override: str | None = None,
    force_isos: bool = False,
    runner_override: str | None = None,
    launcher_choice: str | None = None,
    force_launcher: bool = False,
) -> tuple[Path, RunnerConfig]:
    steamos = is_steamos()
    require_tty_for_prompt("initial SWG Uprising setup")
    _print_setup_banner(steamos)

    print("\n[1/5] Prefix Destination & Filesystem Check")
    default_prefix = str(Path.home() / "Games/SWG-Uprising")
    while True:
        if prefix_override:
            prefix = str(Path(prefix_override).expanduser())
        else:
            entered = input(f"Enter prefix destination path [{_pretty_path(default_prefix)}]: ").strip()
            prefix = str(Path(entered or default_prefix).expanduser())

        prefix_p = Path(prefix)
        sym_ok, sym_msg = check_filesystem_symlinks(prefix_p)
        if not sym_ok:
            if prefix_override:
                sys.exit(f"Error: {sym_msg}")
            print(f"  [ERROR] {sym_msg}")
            continue

        free_gb = check_free_disk_space_gb(prefix_p)
        print(f"  Target filesystem: symlinks OK • {free_gb:.1f} GiB free ({_pretty_path(prefix_p)})")
        if free_gb < MIN_RECOMMENDED_FREE_GB:
            level = "CRITICAL" if free_gb < MIN_CRITICAL_FREE_GB else "WARN"
            print(
                f"  [{level}] Less than {MIN_RECOMMENDED_FREE_GB:.0f} GiB free; "
                "retail .tre extraction + Uprising client usually require ~8 GiB."
            )
            cont = input("  Continue with this path anyway? [y/N]: ").strip().lower()
            if not cont.startswith("y"):
                if prefix_override:
                    sys.exit("Setup cancelled due to low disk space.")
                continue
        break

    print("\n[2/5] Compatibility Runner")
    default_runner = "wine"
    valid_runners = {"wine", "umu", "lutris"}
    if runner_override:
        runner_type = "umu" if runner_override.lower() == "proton" else runner_override.lower()
        if runner_type not in valid_runners:
            sys.exit(f"Error: Unsupported runner '{runner_override}'. Choose from wine, umu, or lutris.")
    else:
        while True:
            raw_runner = (
                input(f"Compatibility layer to launch with [wine / umu / lutris] (default: {default_runner}): ")
                .strip()
                .lower()
            ) or default_runner
            if raw_runner == "proton":
                raw_runner = "umu"
            if raw_runner in valid_runners:
                runner_type = raw_runner
                break
            print("  Please enter 'wine', 'umu', or 'lutris'.")

    if runner_type == "umu" and resolve_umu_bin() is None:
        print("  [WARN] 'umu-run' was not found in PATH or ~/.local/bin.")
        sw = input("  Switch to 'wine' instead (recommended)? [Y/n]: ").strip().lower() or "y"
        if sw.startswith("y"):
            runner_type = "wine"
    elif runner_type == "lutris" and shutil.which("lutris") is None:
        print("  [WARN] 'lutris' was not found in PATH.")
        sw = input("  Switch to 'wine' instead (recommended)? [Y/n]: ").strip().lower() or "y"
        if sw.startswith("y"):
            runner_type = "wine"

    lutris_slug = ""
    proton_path = ""
    if runner_type == "lutris":
        lutris_slug = input(f"Lutris game slug [{DEFAULT_LUTRIS_SLUG}]: ").strip() or DEFAULT_LUTRIS_SLUG
    elif runner_type == "umu":
        detected_proton = detect_default_proton_path()
        prompt_hint = f" [{_pretty_path(detected_proton)}]" if detected_proton else " (leave blank for default)"
        entered_proton = input(f"PROTONPATH{prompt_hint}: ").strip()
        proton_path = str(Path(entered_proton).expanduser()) if entered_proton else detected_proton

    if runner_type == "wine" or (runner_type == "umu" and resolve_umu_bin() is None):
        wine_bin, _ = ensure_wine_runner(steamos)
    else:
        wine_bin = resolve_wine_bin()

    cfg = RunnerConfig(
        runner_type=runner_type,
        wine_bin=wine_bin,
        wine_prefix=prefix,
        lutris_slug=lutris_slug,
        proton_path=proton_path,
        is_steamos=steamos,
    )

    print(f"\n[3/5] Initializing Wine Prefix & KDE Window Rules ({_pretty_path(prefix)})...")
    init_prefix_overrides(cfg)

    client_dir = cfg.drive_c / "SWG"
    client_dir.mkdir(parents=True, exist_ok=True)
    sync_client_configs(client_dir)

    print("\n[4/5] Retail SWG .tre Archives")
    present_tres, missing_tres = inspect_retail_tres(client_dir)
    if force_isos or missing_tres:
        print(f"  Retail .tre status: {len(present_tres)}/{len(REQUIRED_RETAIL_TRE_FILES)} present.")
        iso_choice = input("Extract base retail .tre files from ISOs now? [Y/n]: ").strip() or "Y"
        if iso_choice.lower().startswith("y"):
            extract_retail_isos(client_dir, script_source_dir, steamos)
            present_after, missing_after = inspect_retail_tres(client_dir)
            if not missing_after:
                print(f"==> [OK] Verified all {len(present_after)}/{len(REQUIRED_RETAIL_TRE_FILES)} retail .tre archives.")
            else:
                print(
                    f"==> [WARN] Still missing {len(missing_after)}/{len(REQUIRED_RETAIL_TRE_FILES)} retail .tre archives: "
                    + ", ".join(missing_after[:6])
                    + ("..." if len(missing_after) > 6 else "")
                )
    else:
        print(f"==> [OK] All {len(REQUIRED_RETAIL_TRE_FILES)}/{len(REQUIRED_RETAIL_TRE_FILES)} retail .tre archives already present.")

    print("\n[5/5] Uprising Launcher & Desktop Shortcuts")
    sync_discovered_launchers(cfg)
    norm_choice = normalize_launcher_variant(launcher_choice)
    if norm_choice in ("32", "64", "both"):
        chosen_install = norm_choice
    elif force_launcher:
        chosen_install = prompt_launcher_install_choice("", "")
    else:
        chosen_install = prompt_launcher_install_choice(cfg.launcher_32_exe, cfg.launcher_64_exe)

    if chosen_install != "keep":
        install_launchers_for_choice(cfg, chosen_install, search_dir=script_source_dir)
    else:
        if cfg.launcher_32_exe and cfg.launcher_64_exe and not cfg.default_launcher and sys.stdin.isatty():
            while True:
                raw = input("Default launcher when running without --launcher [64 / 32] (default: 64): ").strip().lower()
                if raw == "":
                    cfg.default_launcher = "64"
                    break
                norm_def = normalize_launcher_variant(raw)
                if norm_def in ("32", "64"):
                    cfg.default_launcher = norm_def
                    break
                print("  Please enter '64' or '32'.")
        sync_discovered_launchers(cfg)

    cfg_path = client_dir / "runner_config.json"
    cfg.save(cfg_path)

    curr_script = Path(__file__).resolve()
    dest_script = (client_dir / "uprising.py").resolve()
    if curr_script != dest_script:
        shutil.copy2(curr_script, dest_script)
        dest_script.chmod(0o755)

    save_install_pointer(client_dir, cfg_path)
    create_desktop_shortcuts(cfg, client_dir, dest_script)

    print("\n" + "=" * 68)
    print("Setup complete!")
    print(f"  Install folder: {_pretty_path(client_dir)}")
    print(f"  Diagnostics:    python3 \"{dest_script}\" --doctor")
    if steamos:
        print("  SteamOS tip:    Right-click the Desktop shortcut -> 'Add to Steam' to launch from Game Mode.")
    print("=" * 68)

    return client_dir, cfg


def run_doctor(
    cfg: RunnerConfig | None,
    client_dir: Path | None,
    cfg_file: Path | None = None,
    cfg_error: str | None = None,
) -> int:
    """Runs non-destructive diagnostics and prints a Discord-safe summary. Returns 0 if healthy, 1 otherwise."""
    steamos = is_steamos()
    desktop = os.environ.get("XDG_CURRENT_DESKTOP") or os.environ.get("DESKTOP_SESSION") or "unknown"
    session = os.environ.get("XDG_SESSION_TYPE") or "unknown"
    print(f"SWG Uprising Doctor (wrapper v{__version__})")
    print("-" * 68)
    print(f"  OS / Kernel: {_detect_os_pretty_name()} | {platform.release()} | SteamOS={steamos}")
    print(f"  Desktop:     {desktop} ({session})")

    vk64, vk32, icd_count = check_host_vulkan()
    vk_status = "OK" if (vk64 and vk32 and icd_count > 0) else "WARN"
    print(f"  [{vk_status}] Vulkan: 64-bit={'yes' if vk64 else 'no'}, 32-bit={'yes' if vk32 else 'no'}, ICDs={icd_count}")
    if not vk32:
        print("        Hint: Classic 32-bit SWGEmu.exe needs 32-bit Vulkan drivers (e.g. lib32-vulkan-radeon / lib32-vulkan-intel).")

    cfg_home = _resolve_xdg_config_home()
    if _has_kwin_environment(cfg_home):
        rules_path = cfg_home / "kwinrulesrc"
        if rules_path.is_file():
            r_text = rules_path.read_text(encoding="utf-8", errors="replace")
            ordered = _kwin_rule_order(r_text)
            desc_target = KWIN_POPUP_RULE_DESCRIPTION.lower()
            matched_grp: dict[str, str] | None = None
            for gid in ordered:
                grp = _ini_read_group(r_text, gid)
                gdesc = _kconfig_unescape(grp.get("Description") or grp.get("description") or "").strip().lower()
                if gid == KWIN_POPUP_RULE_ID or gdesc == desc_target:
                    matched_grp = grp
                    break
            if matched_grp is None:
                print(f"  [WARN] KWin popup rule: missing in {_pretty_path(rules_path)} (run '--fix-registry')")
            elif matched_grp.get("Enabled", "true").strip().lower() == "false":
                print(f"  [WARN] KWin popup rule: disabled in {_pretty_path(rules_path)} (run '--fix-registry')")
            elif matched_grp.get("above") == "true" and matched_grp.get("acceptfocus") == "false":
                print(f"  [OK]   KWin popup rule: active in {_pretty_path(rules_path)}")
            else:
                print(f"  [WARN] KWin popup rule: incomplete in {_pretty_path(rules_path)} (run '--fix-registry')")
        else:
            print(f"  [WARN] KWin popup rule: {_pretty_path(rules_path)} not found (run '--fix-registry')")
    else:
        print("  [SKIP] KWin popup rule: non-KDE session")

    if cfg_error:
        print(f"  [FAIL] Config: {cfg_error}")
        return 1

    if cfg is None or client_dir is None:
        print("  [FAIL] Install: No SWG Uprising installation found yet. Run 'python3 uprising.py --setup'.")
        return 1

    print(f"  [OK]   Config: {_pretty_path(cfg_file or (client_dir / 'runner_config.json'))}")
    healthy = True

    runner = cfg.runner_type.lower()
    if runner == "umu":
        umu_bin = resolve_umu_bin()
        proton = cfg.proton_path or detect_default_proton_path()
        if umu_bin:
            p_ok = bool(proton and Path(proton).is_dir())
            status = "OK" if p_ok else "WARN"
            print(f"  [{status}] Runner (umu): {_pretty_path(umu_bin)} | PROTONPATH={_pretty_path(proton) if proton else '<auto/unset>'}")
        else:
            healthy = False
            print("  [FAIL] Runner (umu): 'umu-run' not found in PATH or ~/.local/bin")
    elif runner == "lutris":
        lutris_bin = shutil.which("lutris")
        if lutris_bin:
            print(f"  [OK]   Runner (lutris): {_pretty_path(lutris_bin)} | slug={cfg.lutris_slug or DEFAULT_LUTRIS_SLUG}")
        else:
            healthy = False
            print("  [FAIL] Runner (lutris): 'lutris' binary not found in PATH")
    else:
        wine_bin = resolve_wine_bin(cfg)
        wine_ok = Path(wine_bin).is_file() or shutil.which(wine_bin) is not None
        if wine_ok:
            ver_res = subprocess.run([wine_bin, "--version"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, check=False)
            wine_ver = ver_res.stdout.strip() or "unknown"
            print(f"  [OK]   Runner (wine): {_pretty_path(wine_bin)} ({wine_ver})")
        else:
            healthy = False
            print(f"  [FAIL] Runner (wine): '{_pretty_path(wine_bin)}' not found")

    sym_ok, sym_msg = check_filesystem_symlinks(cfg.prefix_path)
    free_gb = check_free_disk_space_gb(cfg.prefix_path)
    drive_c_ok = cfg.drive_c.is_dir()
    user_reg = cfg.effective_wineprefix / "user.reg"
    reg_ok = user_reg.is_file()
    x11_ok = False
    if reg_ok:
        try:
            x11_ok = '"Graphics"="x11"' in user_reg.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            pass
    if drive_c_ok and reg_ok and sym_ok:
        p_status = "OK" if x11_ok else "WARN"
        print(
            f"  [{p_status}] Prefix: {_pretty_path(cfg.effective_wineprefix)} | "
            f"symlinks=ok | {free_gb:.1f} GiB free | Graphics=x11={'yes' if x11_ok else 'no'}"
        )
    else:
        healthy = False
        print(
            f"  [FAIL] Prefix: {_pretty_path(cfg.effective_wineprefix)} | "
            f"drive_c={'yes' if drive_c_ok else 'no'} | user.reg={'yes' if reg_ok else 'no'} | symlinks={sym_ok} ({sym_msg})"
        )

    present_tres, missing_tres = inspect_retail_tres(client_dir)
    if not missing_tres:
        print(f"  [OK]   Retail .tre: {len(present_tres)}/{len(REQUIRED_RETAIL_TRE_FILES)} present in {_pretty_path(client_dir)}")
    else:
        healthy = False
        preview_missing = ", ".join(missing_tres[:5]) + ("..." if len(missing_tres) > 5 else "")
        print(
            f"  [FAIL] Retail .tre: {len(present_tres)}/{len(REQUIRED_RETAIL_TRE_FILES)} present "
            f"(missing {len(missing_tres)}: {preview_missing}; run '--extract-isos')"
        )

    probe_cfg = RunnerConfig(**asdict(cfg))
    sync_discovered_launchers(probe_cfg)
    has_any_launcher = bool(probe_cfg.launcher_64_exe or probe_cfg.launcher_32_exe)
    if has_any_launcher:
        print(
            f"  [OK]   Launchers: default={probe_cfg.default_launcher or 'auto'} | "
            f"64-bit={'found' if probe_cfg.launcher_64_exe else 'none'} | "
            f"32-bit={'found' if probe_cfg.launcher_32_exe else 'none'}"
        )
    else:
        healthy = False
        print("  [FAIL] Launchers: No Uprising Launcher executable found in prefix")

    c64 = find_uprising_client_exe(probe_cfg, variant="64")
    c32 = find_uprising_client_exe(probe_cfg, variant="32")
    print(
        f"  [INFO] Clients:   64-bit={_pretty_path(c64) if c64 else 'not installed yet'} | "
        f"32-bit={_pretty_path(c32) if c32 else 'not installed yet'}"
    )

    user_cfg = client_dir / "user.cfg"
    cfg_ok = False
    if user_cfg.is_file():
        u_txt = user_cfg.read_text(encoding="utf-8", errors="ignore").lower()
        cfg_ok = "borderlesswindow=1" in u_txt and "allowmultipleinstances=true" in u_txt
    print(f"  [{'OK' if cfg_ok else 'WARN'}] SWG cfg:   {_pretty_path(user_cfg)} (borderless+multibox={'yes' if cfg_ok else 'missing'})")
    print(
        f"  [INFO] Logs:      launcher={_pretty_path(client_dir / 'launcher.log')} | "
        f"client={_pretty_path(client_dir / 'client.log')}"
    )
    print("-" * 68)
    print("Overall: HEALTHY" if healthy else "Overall: ISSUES FOUND (see [FAIL]/[WARN] lines above)")
    return 0 if healthy else 1


def prepare_runtime_state(cfg: RunnerConfig, client_dir: Path) -> None:
    """Synchronizes profile paths, Electron lock cleanup, and borderless multi-box configs."""
    ensure_profile_bridge(cfg)
    clear_stale_electron_locks(cfg)
    sync_client_configs(client_dir)

    for uprising_client in find_all_uprising_client_dirs(cfg):
        sync_client_configs(uprising_client)


def launch_official_launcher(
    cfg: RunnerConfig,
    client_dir: Path,
    cfg_file: Path | None = None,
    persisted_runner_type: str | None = None,
    launcher_variant: str | None = None,
    persisted_default_launcher: str | None = None,
) -> None:
    prepare_runtime_state(cfg, client_dir)
    ensure_kwin_popup_rule(force=False)
    _, missing_tres = inspect_retail_tres(client_dir)
    if missing_tres:
        print(
            f"Warning: Missing {len(missing_tres)}/{len(REQUIRED_RETAIL_TRE_FILES)} retail SWG .tre files in "
            f"{_pretty_path(client_dir)}. Run with '--extract-isos' if assets fail to load."
        )
    runner_type = cfg.runner_type.lower()

    norm_var = normalize_launcher_variant(launcher_variant)
    variant_arg = norm_var if norm_var in ("32", "64") else None

    prev_32 = cfg.launcher_32_exe
    prev_64 = cfg.launcher_64_exe
    prev_exe = cfg.launcher_exe
    prev_default = cfg.default_launcher
    prev_proton = cfg.proton_path
    had_both = bool(prev_32 and prev_64)

    launcher_exe = find_uprising_launcher(cfg, variant=variant_arg)
    if not launcher_exe or not Path(launcher_exe).is_file():
        installed_exe = install_uprising_launcher(cfg, variant=variant_arg)
        launcher_exe = installed_exe or find_uprising_launcher(cfg, variant=variant_arg)
        if not launcher_exe or not Path(launcher_exe).is_file():
            sys.exit("Error: Uprising Launcher executable still not found after installation.")

    apply_pending_launcher_update(cfg, launcher_exe)
    sync_discovered_launchers(cfg)
    if variant_arg:
        saved_default = normalize_launcher_variant(persisted_default_launcher)
        if saved_default in ("32", "64"):
            cfg.default_launcher = saved_default
            sync_discovered_launchers(cfg)
    elif not cfg.launcher_exe:
        cfg.launcher_exe = launcher_exe

    if runner_type == "umu" and not cfg.proton_path:
        detected = detect_default_proton_path()
        if detected:
            cfg.proton_path = detected

    cfg_changed = (
        cfg.launcher_32_exe != prev_32
        or cfg.launcher_64_exe != prev_64
        or cfg.launcher_exe != prev_exe
        or cfg.default_launcher != prev_default
        or cfg.proton_path != prev_proton
    )
    if cfg_changed:
        target_cfg = cfg_file or (client_dir / "runner_config.json")
        if target_cfg.exists():
            to_save = RunnerConfig(**asdict(cfg))
            if persisted_runner_type:
                to_save.runner_type = persisted_runner_type
            to_save.save(target_cfg)

    if not had_both and cfg.launcher_32_exe and cfg.launcher_64_exe:
        shortcut_script = _resolve_installed_script_path(client_dir)
        create_desktop_shortcuts(cfg, client_dir, shortcut_script)

    extra_env = {
        "PROTON_USE_XALIA": "0",
        "WINEDEBUG": "-all,+err",
    }
    env = build_runner_env(cfg, extra_env)
    cli_flags = ELECTRON_CLI_FLAGS if Path(launcher_exe).name.lower() in VALID_LAUNCHER_NAMES else []
    stdin_fd, stdout_fd, stderr_fd, log_fh = open_safe_stdio(client_dir / "launcher.log")

    try:
        if runner_type == "lutris":
            lutris_bin = shutil.which("lutris")
            if not lutris_bin:
                sys.exit("Error: 'lutris' binary not found in PATH.")
            slug = cfg.lutris_slug or DEFAULT_LUTRIS_SLUG
            print(f"==> Launching via Lutris ({slug})...")
            subprocess.run(
                [lutris_bin, f"lutris:rungame/{slug}"],
                env=env,
                stdin=stdin_fd,
                stdout=stdout_fd,
                stderr=stderr_fd,
                check=False,
            )
            return

        if runner_type == "umu":
            umu_bin = resolve_umu_bin()
            if not umu_bin:
                sys.exit("Error: 'umu-run' not found in PATH or ~/.local/bin (install umu-launcher or use '--runner wine').")
            while True:
                print(f"==> Launching via umu-run: {launcher_exe}")
                subprocess.run(
                    [umu_bin, launcher_exe, *cli_flags],
                    env=env,
                    stdin=stdin_fd,
                    stdout=stdout_fd,
                    stderr=stderr_fd,
                    check=False,
                )
                if not apply_pending_launcher_update(cfg, launcher_exe):
                    break
            return

        wine_bin = resolve_wine_bin(cfg)
        while True:
            print(f"==> Launching via Wine ({wine_bin}): {launcher_exe}")
            subprocess.run(
                [wine_bin, launcher_exe, *cli_flags],
                env=env,
                stdin=stdin_fd,
                stdout=stdout_fd,
                stderr=stderr_fd,
                check=False,
            )
            # "Restart Launcher" closes the app; apply what it downloaded and reopen.
            # Each pass needs a strictly newer version, so this cannot loop.
            if not apply_pending_launcher_update(cfg, launcher_exe):
                break
    finally:
        if log_fh is not None:
            log_fh.close()


def launch_game_instances(
    cfg: RunnerConfig,
    client_dir: Path,
    instances: int = 1,
    stagger_seconds: float = 2.0,
    launcher_variant: str | None = None,
) -> None:
    """Launches one or more borderless SWG client instances (`SWGEmu.exe` / `SwgClient_r.exe`) directly."""
    prepare_runtime_state(cfg, client_dir)
    _, missing_tres = inspect_retail_tres(client_dir)
    if missing_tres:
        print(
            f"Warning: Missing {len(missing_tres)}/{len(REQUIRED_RETAIL_TRE_FILES)} retail SWG .tre files in "
            f"{_pretty_path(client_dir)}. Run with '--extract-isos' if assets fail to load."
        )
    norm_var = normalize_launcher_variant(launcher_variant)
    variant_arg = norm_var if norm_var in ("32", "64") else None
    game_exe = find_uprising_client_exe(cfg, fallback_dir=client_dir, variant=variant_arg)
    if not game_exe or not game_exe.is_file():
        if variant_arg == "64":
            sys.exit("Error: 64-bit client (SwgClient_r.exe) not found. Run the 64-bit Preview launcher first and install the client.")
        if variant_arg == "32":
            sys.exit("Error: 32-bit client (SWGEmu.exe) not found. Run the 32-bit Classic launcher first and install the client.")
        sys.exit("Error: SWGEmu.exe / SwgClient_r.exe not found. Run the launcher first and click INSTALL CLIENT.")

    game_dir = game_exe.parent
    exe_name = game_exe.name
    runner_type = cfg.runner_type.lower()
    count = max(1, instances)
    delay = max(0.0, stagger_seconds)
    env = build_runner_env(cfg, {"PROTON_USE_XALIA": "0", "WINEDEBUG": "-all,+err"})
    stdin_fd, stdout_fd, stderr_fd, log_fh = open_safe_stdio(client_dir / "client.log")

    try:
        if runner_type == "umu":
            umu_bin = resolve_umu_bin()
            if not umu_bin:
                sys.exit("Error: 'umu-run' not found in PATH or ~/.local/bin.")
            if count == 1:
                print(f"==> Launching {exe_name} via umu-run in {game_dir}...")
                subprocess.Popen(
                    [umu_bin, str(game_exe)],
                    cwd=game_dir,
                    env=env,
                    stdin=stdin_fd,
                    stdout=stdout_fd,
                    stderr=stderr_fd,
                )
            else:
                wait_sec = max(1, int(round(delay)))
                ping_count = wait_sec + 1
                chain = f" & ping -n {ping_count} 127.0.0.1 >nul & ".join([f'start "" "{exe_name}"'] * count)
                print(f"==> Launching {count} {exe_name} instances via umu-run in {game_dir}...")
                subprocess.Popen(
                    [umu_bin, "cmd", "/c", chain],
                    cwd=game_dir,
                    env=env,
                    stdin=stdin_fd,
                    stdout=stdout_fd,
                    stderr=stderr_fd,
                )
            return

        wine_bin = resolve_wine_bin(cfg)
        for idx in range(count):
            print(f"==> Launching {exe_name} ({idx + 1}/{count}) via Wine ({wine_bin}) in {game_dir}...")
            subprocess.Popen(
                [wine_bin, exe_name],
                cwd=game_dir,
                env=env,
                stdin=stdin_fd,
                stdout=stdout_fd,
                stderr=stderr_fd,
            )
            if idx + 1 < count and delay > 0:
                time.sleep(delay)
    finally:
        if log_fh is not None:
            log_fh.close()


# ---------------------------------------------------------------------------
# CLI Entrypoint
# ---------------------------------------------------------------------------


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="SWG Uprising Official Launcher & Multi-Box Wrapper")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    parser.add_argument("--setup", action="store_true", help="Run prefix/ISO/launcher setup wizard")
    parser.add_argument("--prefix", help="Override Wine prefix path during setup")
    parser.add_argument(
        "--launcher",
        choices=["32", "64", "both"],
        help="Select launcher variant: 32 (Classic), 64 (64-bit Preview), or both (setup/reinstall)",
    )
    parser.add_argument("--play", action="store_true", help="Bypass the launcher and launch SWG client directly")
    parser.add_argument("--instances", type=int, default=1, help="Number of SWG client instances to launch with --play (default: 1)")
    parser.add_argument("--delay", type=float, default=2.0, help="Seconds between launching multiple instances (default: 2.0)")
    parser.add_argument("--create-shortcut", action="store_true", help="Create/update Desktop and application menu shortcuts with launcher icon")
    parser.add_argument("--fix-registry", action="store_true", help="Re-apply Wine DLL/window registry overrides and KDE KWin popup rule")
    parser.add_argument("--extract-isos", action="store_true", help="Re-extract retail SWG ISOs into C:/SWG")
    parser.add_argument("--reinstall-launcher", action="store_true", help="Re-unpack/install a new launcher setup .exe")
    parser.add_argument("--runner", choices=["wine", "umu", "lutris"], help="Override compatibility layer for this launch")
    parser.add_argument("--doctor", action="store_true", help="Run installation, Wine prefix, Vulkan, KWin rule, and retail .tre diagnostics")
    parser.add_argument("--provision-webview2", action="store_true", help=argparse.SUPPRESS)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    script_dir = Path(__file__).resolve().parent

    if args.doctor:
        found_cfg = discover_existing_install_cfg(script_dir)
        doc_cfg: RunnerConfig | None = None
        doc_client: Path | None = None
        cfg_err: str | None = None
        if found_cfg is not None:
            doc_client = found_cfg.parent
            try:
                raw_data = json.loads(found_cfg.read_text(encoding="utf-8"))
                if not isinstance(raw_data, dict):
                    cfg_err = f"{_pretty_path(found_cfg)} has invalid JSON structure"
                else:
                    known = {k: v for k, v in raw_data.items() if k in RunnerConfig.__dataclass_fields__}
                    doc_cfg = RunnerConfig(**known)
            except (OSError, json.JSONDecodeError, TypeError) as exc:
                cfg_err = f"{_pretty_path(found_cfg)} is unreadable or corrupted ({exc})"
        sys.exit(run_doctor(doc_cfg, doc_client, cfg_file=found_cfg, cfg_error=cfg_err))

    if args.setup:
        cfg_file = script_dir / "runner_config.json"
        ran_setup = True
    else:
        found_cfg = discover_existing_install_cfg(script_dir)
        if found_cfg is not None:
            cfg_file = found_cfg
            ran_setup = False
        else:
            cfg_file = script_dir / "runner_config.json"
            ran_setup = True

    if args.launcher == "both" and not (ran_setup or args.reinstall_launcher):
        sys.exit(
            "Error: '--launcher both' can only be used with '--setup' or '--reinstall-launcher'. "
            "Specify '--launcher 32' or '--launcher 64' when launching."
        )

    launch_variant: str | None = args.launcher if args.launcher in ("32", "64") else None

    if ran_setup:
        client_dir, cfg = run_initial_setup(
            script_dir,
            prefix_override=args.prefix,
            force_isos=args.extract_isos,
            runner_override=args.runner,
            launcher_choice=args.launcher,
            force_launcher=args.reinstall_launcher,
        )
        cfg_file = client_dir / "runner_config.json"
        installed_script = _resolve_installed_script_path(client_dir)
        persisted_runner_type = cfg.runner_type
        persisted_default_launcher = cfg.default_launcher
        if args.create_shortcut:
            return
    else:
        client_dir = cfg_file.parent
        cfg = RunnerConfig.load(cfg_file)
        persisted_runner_type = cfg.runner_type
        persisted_default_launcher = cfg.default_launcher
        if client_dir.resolve() != script_dir.resolve():
            print(
                f"==> Using existing SWG Uprising installation at {_pretty_path(client_dir)} "
                "(pass --setup to configure a new prefix)."
            )
            installed_script = maybe_upgrade_installed_wrapper(client_dir)
        else:
            installed_script = _resolve_installed_script_path(client_dir)
        save_install_pointer(client_dir, cfg_file)
        if args.extract_isos:
            extract_retail_isos(client_dir, script_dir, cfg.is_steamos or is_steamos())

    effective_cfg = RunnerConfig(**asdict(cfg))
    if args.runner:
        effective_cfg.runner_type = args.runner

    if args.fix_registry:
        init_prefix_overrides(effective_cfg)

    if args.reinstall_launcher and not ran_setup:
        sync_discovered_launchers(effective_cfg)
        reinstall_choice = (
            args.launcher
            if args.launcher in ("32", "64", "both")
            else prompt_launcher_install_choice("", "")
        )
        chosen_default = install_launchers_for_choice(effective_cfg, reinstall_choice, search_dir=script_dir)
        cfg.launcher_32_exe = effective_cfg.launcher_32_exe
        cfg.launcher_64_exe = effective_cfg.launcher_64_exe
        cfg.default_launcher = effective_cfg.default_launcher
        cfg.launcher_exe = effective_cfg.launcher_exe
        persisted_default_launcher = cfg.default_launcher
        if cfg_file.exists():
            cfg.save(cfg_file)
        create_desktop_shortcuts(effective_cfg, client_dir, installed_script)
        launch_variant = chosen_default or None if reinstall_choice == "both" else reinstall_choice

    if args.create_shortcut:
        create_desktop_shortcuts(effective_cfg, client_dir, installed_script)
        return

    if args.play or args.instances > 1:
        launch_game_instances(
            effective_cfg,
            client_dir,
            instances=args.instances,
            stagger_seconds=args.delay,
            launcher_variant=launch_variant,
        )
        return

    launch_official_launcher(
        effective_cfg,
        client_dir,
        cfg_file=cfg_file,
        persisted_runner_type=persisted_runner_type,
        launcher_variant=launch_variant,
        persisted_default_launcher=persisted_default_launcher,
    )


if __name__ == "__main__":
    main()
