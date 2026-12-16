#!/usr/bin/env python3
"""
SWG Uprising - Installer & Official Launcher Wrapper (CachyOS / SteamOS)
Version: 2.3.0

Self-contained setup wizard and launcher wrapper for Star Wars Galaxies Uprising
on CachyOS and SteamOS. Extracts retail SWG ISOs, provisions Wine X11/DLL and
registry overrides, unpacks or installs the Electron-based Uprising Launcher
(32-bit Classic, 64-bit Preview, or both side-by-side), preserves the launcher's
built-in DXVK v3.x renderer, enforces borderless windowed + multi-instance
settings in `user.cfg` and `options.cfg`, creates application menu & Desktop
shortcuts with the launcher icon, and launches via Wine (default), umu-run
(Proton), or Lutris.
"""

# ==============================================================================
# CHANGELOG / VERSION HISTORY
# ==============================================================================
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
from dataclasses import asdict, dataclass
import json
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import sys
import tarfile
import tempfile
import time
from typing import BinaryIO, Sequence
import urllib.request

__version__ = "2.3.0"

# Upstream tool & runtime URLs
WINE_PORTABLE_URL = "https://github.com/Kron4ek/Wine-Builds/releases/download/9.0/wine-9.0-staging-amd64.tar.xz"
SEVENZIP_URL = "https://www.7-zip.org/a/7z2408-linux-x64.tar.xz"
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
        data = json.loads(path.read_text(encoding="utf-8"))
        known_fields = {k: v for k, v in data.items() if k in cls.__dataclass_fields__}
        return cls(**known_fields)

    def save(self, path: Path) -> None:
        path.write_text(json.dumps(asdict(self), indent=2) + "\n", encoding="utf-8")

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
    local_umu = Path.home() / ".local/bin/umu-run"
    return str(local_umu) if local_umu.is_file() and os.access(local_umu, os.X_OK) else None


def is_native_proton_cachyos(proton_path: str | Path) -> bool:
    if not proton_path:
        return False
    base = Path(str(proton_path)).expanduser().name.lower()
    return "proton-cachyos" in base and "slr" not in base


def detect_default_proton_path(compat_dirs: list[Path] | None = None) -> str:
    dirs = compat_dirs if compat_dirs is not None else [
        Path.home() / ".local/share/Steam/compatibilitytools.d",
        Path.home() / ".steam/root/compatibilitytools.d",
        Path("/usr/share/steam/compatibilitytools.d"),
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
    found: list[tuple[str, Path]] = []

    for compat_dir in dirs:
        if compat_dir.is_dir():
            for entry in compat_dir.iterdir():
                if entry.is_dir() and "proton" in entry.name.lower():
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
    cachy_opt = Path("/opt/wine-cachyos/bin/wine")
    if cachy_opt.is_file():
        return str(cachy_opt)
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
) -> subprocess.CompletedProcess[bytes]:
    runner = cfg.runner_type.lower()
    env = build_runner_env(cfg, extra_env)

    if quiet:
        stdin_fd: int = subprocess.DEVNULL
        stdout_fd: int | BinaryIO | None = subprocess.DEVNULL
        stderr_fd: int | BinaryIO | None = subprocess.DEVNULL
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


def download_file(url: str, dest: Path, headers: dict[str, str] | None = None) -> None:
    req = urllib.request.Request(url, headers=headers or HTTP_HEADERS)
    with urllib.request.urlopen(req, timeout=180.0) as resp, dest.open("wb") as out:
        shutil.copyfileobj(resp, out, length=262144)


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
    """Ensures a usable Wine binary is available (portable tarball on SteamOS, pacman on Arch/CachyOS)."""
    if steamos:
        runner_dir = Path.home() / ".local/share/wine-runners"
        runner_ver = "wine-9.0-staging-amd64"
        wine_bin = runner_dir / runner_ver / "bin/wine"
        wineboot_bin = resolve_wineboot_bin(str(wine_bin))

        if not wine_bin.is_file():
            print(f"==> Downloading portable Wine ({runner_ver}) for SteamOS...")
            runner_dir.mkdir(parents=True, exist_ok=True)
            with tempfile.TemporaryDirectory() as tmp:
                tar_tmp = Path(tmp) / f"{runner_ver}.tar.xz"
                download_file(WINE_PORTABLE_URL, tar_tmp)
                with tarfile.open(tar_tmp, "r:xz") as tf:
                    tf.extractall(runner_dir)
        return str(wine_bin), wineboot_bin

    wine_bin = shutil.which("wine")
    if not wine_bin and Path("/opt/wine-cachyos/bin/wine").is_file():
        wine_bin = "/opt/wine-cachyos/bin/wine"

    if not wine_bin:
        if shutil.which("pacman"):
            try:
                subprocess.run(
                    ["sudo", "pacman", "-S", "--needed", "--noconfirm", "wine"],
                    check=True,
                )
            except subprocess.CalledProcessError as exc:
                sys.exit(
                    f"Error: Failed to install Wine via pacman ({exc}). "
                    "If your package databases are stale on CachyOS/Arch, run 'sudo pacman -Syu wine' "
                    "(or install 'wine-cachyos') and re-run."
                )
            wine_bin = shutil.which("wine") or (
                "/opt/wine-cachyos/bin/wine" if Path("/opt/wine-cachyos/bin/wine").is_file() else None
            )
        if not wine_bin:
            sys.exit("Error: Wine is not installed. Please install Wine and re-run.")

    return wine_bin, resolve_wineboot_bin(wine_bin)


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

    if steamos:
        with tempfile.TemporaryDirectory() as tmp:
            tar_tmp = Path(tmp) / "7z.tar.xz"
            download_file(SEVENZIP_URL, tar_tmp)
            subprocess.run(["tar", "-xf", str(tar_tmp), "-C", str(local_bin), "7zz"], check=True)
        sevenzip_path = local_bin / "7zz"
        sevenzip_path.chmod(0o755)
        return str(sevenzip_path)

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
    """Ensures unshield (and openssl-1.1 on SteamOS) is available for SWG cabinet files."""
    local_bin = Path.home() / ".local/bin"
    local_lib = Path.home() / ".local/lib"
    local_bin.mkdir(parents=True, exist_ok=True)
    local_lib.mkdir(parents=True, exist_ok=True)
    os.environ["PATH"] = f"{local_bin}:{os.environ.get('PATH', '')}"

    if steamos and not (local_lib / "libcrypto.so.1.1").exists():
        sevenzip = ensure_7zip(steamos)
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            pkg_tmp = tmp_path / "openssl11.pkg.tar.zst"
            download_file(OPENSSL11_URL, pkg_tmp)
            extract_arch_pkg_zst(sevenzip, pkg_tmp, tmp_path)
            for lib_file in (tmp_path / "usr/lib").glob("libcrypto.so.1.1*"):
                shutil.copy2(lib_file, local_lib)

    local_unshield = local_bin / "unshield"
    unshield = str(local_unshield) if local_unshield.is_file() and os.access(local_unshield, os.X_OK) else shutil.which("unshield")
    if not unshield:
        if steamos:
            sevenzip = ensure_7zip(steamos)
            with tempfile.TemporaryDirectory() as tmp:
                tmp_path = Path(tmp)
                pkg_tmp = tmp_path / "unshield.pkg.tar.zst"
                download_file(UNSHIELD_URL, pkg_tmp)
                extract_arch_pkg_zst(sevenzip, pkg_tmp, tmp_path)
                shutil.copy2(tmp_path / "usr/bin/unshield", local_unshield)
                local_unshield.chmod(0o755)
                for lib_file in (tmp_path / "usr/lib").glob("libunshield*"):
                    shutil.copy2(lib_file, local_lib)
            unshield = str(local_unshield)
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


def find_or_prompt_iso(disc_num: int, search_dir: Path) -> Path:
    if search_dir.is_dir():
        for root, dirs, files in os.walk(search_dir):
            rel_depth = len(Path(root).relative_to(search_dir).parts)
            if rel_depth > 2:
                dirs[:] = []
                continue
            for fname in sorted(files):
                if _match_iso_disc(fname, disc_num):
                    return Path(root) / fname

    require_tty_for_prompt(f"SWG Retail Disc {disc_num} ISO path")
    while True:
        entered = input(f"Enter path to SWG Retail Disc {disc_num} ISO: ").strip().strip("'\"")
        candidate = Path(entered).expanduser()
        if candidate.is_file():
            return candidate
        print(f"  File not found: {candidate}")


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
        run_in_prefix(cfg, ["regedit", "/s", r"C:\windows\temp\swg_uprising_fixes.reg"])
    finally:
        reg_file.unlink(missing_ok=True)


def apply_window_overrides(cfg: RunnerConfig) -> None:
    """Applies Wine X11 driver, scoped DLL overrides, and window management fixes in one batch."""
    apply_reg_content(cfg, build_uprising_reg_content())


def init_prefix_overrides(cfg: RunnerConfig) -> None:
    use_umu = cfg.runner_type.lower() == "umu" and resolve_umu_bin() is not None
    boot_env = {"WINEDLLOVERRIDES": "mscoree,mshtml="} if not use_umu else None
    run_in_prefix(cfg, ["wineboot", "-u"], extra_env=boot_env)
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


def install_uprising_launcher(cfg: RunnerConfig, variant: str | None = None) -> str:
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
    while True:
        entered = input(f"Enter path to downloaded {prompt_ctx}: ").strip().strip("'\"")
        setup_exe = Path(entered).expanduser()
        if setup_exe.is_file():
            break
        print(f"  File not found: {setup_exe}")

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
) -> str:
    """Installs selected launcher variant(s), refreshes discovered paths, and sets default_launcher."""
    norm_choice = normalize_launcher_variant(choice)
    installed_variants: list[str] = []

    if norm_choice == "both":
        exe_32 = install_uprising_launcher(cfg, variant="32")
        if exe_32:
            var_32 = classify_launcher_variant(exe_32)
            if var_32 == "32":
                cfg.launcher_32_exe = exe_32
            else:
                cfg.launcher_64_exe = exe_32
            installed_variants.append(var_32)
        exe_64 = install_uprising_launcher(cfg, variant="64")
        if exe_64:
            var_64 = classify_launcher_variant(exe_64)
            if var_64 == "64":
                cfg.launcher_64_exe = exe_64
            else:
                cfg.launcher_32_exe = exe_64
            installed_variants.append(var_64)
    elif norm_choice in ("32", "64"):
        exe_path = install_uprising_launcher(cfg, variant=norm_choice)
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
    """Removes a previously generated `.desktop` shortcut only if it invokes `uprising.py`."""
    if not path.is_file():
        return
    try:
        content = path.read_text(encoding="utf-8", errors="ignore")
        if "uprising.py" in content:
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

    default_prefix = str(Path.home() / "Games/SWG-Uprising")
    if prefix_override:
        prefix = str(Path(prefix_override).expanduser())
    else:
        entered = input(f"\nEnter prefix destination path [{default_prefix}]: ").strip()
        prefix = str(Path(entered or default_prefix).expanduser())

    default_runner = "wine"
    runner_type = (
        runner_override
        or input(f"Compatibility layer to launch with [wine / umu / lutris] (default: {default_runner}): ").strip().lower()
        or default_runner
    )

    lutris_slug = ""
    proton_path = ""
    if runner_type == "lutris":
        lutris_slug = input(f"Lutris game slug [{DEFAULT_LUTRIS_SLUG}]: ").strip() or DEFAULT_LUTRIS_SLUG
    elif runner_type == "umu":
        detected_proton = detect_default_proton_path()
        prompt_hint = f" [{detected_proton}]" if detected_proton else " (leave blank for default)"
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

    print(f"==> Initializing prefix at {prefix}...")
    init_prefix_overrides(cfg)

    client_dir = cfg.drive_c / "SWG"
    client_dir.mkdir(parents=True, exist_ok=True)
    sync_client_configs(client_dir)

    if force_isos or not (client_dir / "bottom.tre").exists():
        iso_choice = input("\nExtract base retail .tre files from ISOs now? [Y/n]: ").strip() or "Y"
        if iso_choice.lower().startswith("y"):
            extract_retail_isos(client_dir, script_source_dir, steamos)

    sync_discovered_launchers(cfg)
    norm_choice = normalize_launcher_variant(launcher_choice)
    if norm_choice in ("32", "64", "both"):
        chosen_install = norm_choice
    elif force_launcher:
        chosen_install = prompt_launcher_install_choice("", "")
    else:
        chosen_install = prompt_launcher_install_choice(cfg.launcher_32_exe, cfg.launcher_64_exe)

    if chosen_install != "keep":
        install_launchers_for_choice(cfg, chosen_install)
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

    cfg.save(client_dir / "runner_config.json")

    curr_script = Path(__file__).resolve()
    dest_script = (client_dir / curr_script.name).resolve()
    if curr_script != dest_script:
        shutil.copy2(curr_script, dest_script)
        dest_script.chmod(0o755)

    create_desktop_shortcuts(cfg, client_dir, dest_script)

    return client_dir, cfg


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
        shortcut_script = client_dir / Path(__file__).name
        if not shortcut_script.is_file():
            shortcut_script = Path(__file__).resolve()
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
            print(f"==> Launching via umu-run: {launcher_exe}")
            subprocess.run(
                [umu_bin, launcher_exe, *cli_flags],
                env=env,
                stdin=stdin_fd,
                stdout=stdout_fd,
                stderr=stderr_fd,
                check=False,
            )
            return

        wine_bin = resolve_wine_bin(cfg)
        print(f"==> Launching via Wine ({wine_bin}): {launcher_exe}")
        subprocess.run(
            [wine_bin, launcher_exe, *cli_flags],
            env=env,
            stdin=stdin_fd,
            stdout=stdout_fd,
            stderr=stderr_fd,
            check=False,
        )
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
    parser.add_argument("--fix-registry", action="store_true", help="Re-apply Wine DLL and window registry overrides")
    parser.add_argument("--extract-isos", action="store_true", help="Re-extract retail SWG ISOs into C:/SWG")
    parser.add_argument("--reinstall-launcher", action="store_true", help="Re-unpack/install a new launcher setup .exe")
    parser.add_argument("--runner", choices=["wine", "umu", "lutris"], help="Override compatibility layer for this launch")
    parser.add_argument("--provision-webview2", action="store_true", help=argparse.SUPPRESS)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    script_dir = Path(__file__).resolve().parent
    cfg_file = script_dir / "runner_config.json"
    ran_setup = bool(args.setup or not cfg_file.exists())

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
        installed_script = client_dir / Path(__file__).name
        if not installed_script.is_file():
            installed_script = Path(__file__).resolve()
        persisted_runner_type = cfg.runner_type
        persisted_default_launcher = cfg.default_launcher
        if args.create_shortcut:
            return
    else:
        client_dir = script_dir
        cfg = RunnerConfig.load(cfg_file)
        persisted_runner_type = cfg.runner_type
        persisted_default_launcher = cfg.default_launcher
        installed_script = client_dir / Path(__file__).name
        if not installed_script.is_file():
            installed_script = Path(__file__).resolve()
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
        chosen_default = install_launchers_for_choice(effective_cfg, reinstall_choice)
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
