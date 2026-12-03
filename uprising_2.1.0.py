#!/usr/bin/env python3
"""
SWG Uprising - Installer & Official Launcher Wrapper (CachyOS / SteamOS)
Version: 2.1.2

Self-contained setup wizard and launcher wrapper for Star Wars Galaxies Uprising
on CachyOS and SteamOS. Extracts retail SWG ISOs, provisions DXVK 2.3 (x32)
and Wine registry overrides, unpacks or installs the Electron-based Uprising
Launcher, enforces borderless windowed + multi-instance client settings,
creates an application menu & Desktop shortcut using the Uprising Launcher
icon, and launches via Wine (default), umu-run (Proton), or Lutris.
"""

# ==============================================================================
# CHANGELOG / VERSION HISTORY
# ==============================================================================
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
import shutil
import struct
import subprocess
import sys
import tarfile
import tempfile
import time
from typing import BinaryIO, Sequence
import urllib.request

__version__ = "2.1.2"

# Upstream tool & runtime URLs
WINE_PORTABLE_URL = "https://github.com/Kron4ek/Wine-Builds/releases/download/9.0/wine-9.0-staging-amd64.tar.xz"
DXVK_URL = "https://github.com/doitsujin/dxvk/releases/download/v2.3/dxvk-2.3.tar.gz"
SEVENZIP_URL = "https://www.7-zip.org/a/7z2408-linux-x64.tar.xz"
OPENSSL11_URL = "https://archive.archlinux.org/packages/o/openssl-1.1/openssl-1.1-1.1.1.w-1-x86_64.pkg.tar.zst"
UNSHIELD_URL = "https://archive.archlinux.org/packages/u/unshield/unshield-1.5.1-1-x86_64.pkg.tar.zst"

HTTP_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    "Accept": "*/*",
}

# Electron / Chromium flags for the official Uprising Launcher
ELECTRON_CLI_FLAGS = [
    "--no-sandbox",
    "--disable-gpu",
    "--disable-gpu-compositing",
    "--disable-dev-shm-usage",
]

VALID_LAUNCHER_NAMES = {
    "uprising launcher.exe",
    "swg uprising launcher.exe",
    "uprising-launcher.exe",
}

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
        if self.runner_type.lower() == "umu" or pfx_drive.is_dir():
            return pfx_drive
        return self.prefix_path / "drive_c"

    @property
    def effective_wineprefix(self) -> Path:
        """Returns the directory containing system.reg / user.reg / drive_c for Wine."""
        pfx = self.prefix_path / "pfx"
        if self.runner_type.lower() == "umu" or pfx.is_dir():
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


def resolve_umu_bin() -> str | None:
    found = shutil.which("umu-run")
    if found:
        return found
    local_umu = Path.home() / ".local/bin/umu-run"
    return str(local_umu) if local_umu.is_file() else None


def detect_default_proton_path() -> str:
    compat_dirs = [
        Path.home() / ".local/share/Steam/compatibilitytools.d",
        Path.home() / ".steam/root/compatibilitytools.d",
        Path("/usr/share/steam/compatibilitytools.d"),
    ]
    preferred = ("GE-Proton11-13", "GE-Proton11", "GE-Proton", "Proton-CachyOS", "UMU-Proton-10", "UMU-Proton")
    found: list[tuple[str, Path]] = []

    for compat_dir in compat_dirs:
        if compat_dir.is_dir():
            for entry in compat_dir.iterdir():
                if entry.is_dir() and "proton" in entry.name.lower():
                    found.append((entry.name, entry))

    for tag in preferred:
        for name, full_path in sorted(found, reverse=True):
            if tag.lower() in name.lower():
                return str(full_path)

    return str(found[0][1]) if found else ""


def resolve_wine_bin(cfg: RunnerConfig) -> str:
    if cfg.wine_bin and Path(cfg.wine_bin).is_file():
        return cfg.wine_bin
    return shutil.which(cfg.wine_bin or "wine") or shutil.which("wine") or "wine"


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
            fh = log_path.open("wb")
            return subprocess.DEVNULL, fh, fh, fh
        except OSError:
            pass

    return subprocess.DEVNULL, subprocess.DEVNULL, subprocess.DEVNULL, None


def build_runner_env(cfg: RunnerConfig, extra_env: dict[str, str] | None = None) -> dict[str, str]:
    env = os.environ.copy()
    runner = cfg.runner_type.lower()

    if runner == "umu":
        env["WINEPREFIX"] = str(cfg.prefix_path)
        env.setdefault("GAMEID", "umu-default")
        env.setdefault("STORE", "none")
        proton = cfg.proton_path or detect_default_proton_path()
        if proton:
            env["PROTONPATH"] = str(Path(proton).expanduser())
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
        wine_bin = resolve_wine_bin(cfg)
        if win_args and win_args[0] == "wineboot":
            wineboot = shutil.which("wineboot") or str(Path(wine_bin).with_name("wineboot"))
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
        wineboot_bin = runner_dir / runner_ver / "bin/wineboot"

        if not wine_bin.is_file():
            print(f"==> Downloading portable Wine ({runner_ver}) for SteamOS...")
            runner_dir.mkdir(parents=True, exist_ok=True)
            with tempfile.TemporaryDirectory() as tmp:
                tar_tmp = Path(tmp) / f"{runner_ver}.tar.xz"
                download_file(WINE_PORTABLE_URL, tar_tmp)
                with tarfile.open(tar_tmp, "r:xz") as tf:
                    tf.extractall(runner_dir)
        return str(wine_bin), str(wineboot_bin)

    wine_bin = shutil.which("wine")
    if not wine_bin:
        if shutil.which("pacman"):
            subprocess.run(
                ["sudo", "pacman", "-S", "--needed", "--noconfirm", "wine", "wine-gecko", "wine-mono"],
                check=True,
            )
            wine_bin = shutil.which("wine")
        else:
            sys.exit("Error: Wine is not installed. Please install Wine and re-run.")

    wineboot_bin = shutil.which("wineboot") or f"{wine_bin}boot"
    return wine_bin, wineboot_bin


def ensure_iso_tools(steamos: bool) -> tuple[str, str]:
    """Ensures 7z and unshield are available for archive and ISO extraction."""
    local_bin = Path.home() / ".local/bin"
    local_lib = Path.home() / ".local/lib"
    local_bin.mkdir(parents=True, exist_ok=True)
    local_lib.mkdir(parents=True, exist_ok=True)
    os.environ["PATH"] = f"{local_bin}:{os.environ.get('PATH', '')}"

    sevenzip = next(
        (shutil.which(c) for c in ("7z", "7za", "7zz", str(local_bin / "7zz")) if shutil.which(c)),
        None,
    )
    if not sevenzip:
        if steamos:
            with tempfile.TemporaryDirectory() as tmp:
                tar_tmp = Path(tmp) / "7z.tar.xz"
                download_file(SEVENZIP_URL, tar_tmp)
                subprocess.run(["tar", "-xf", str(tar_tmp), "-C", str(local_bin), "7zz"], check=True)
            sevenzip_path = local_bin / "7zz"
            sevenzip_path.chmod(0o755)
            sevenzip = str(sevenzip_path)
        elif shutil.which("pacman"):
            subprocess.run(["sudo", "pacman", "-S", "--needed", "--noconfirm", "p7zip"], check=True)
            sevenzip = shutil.which("7z") or shutil.which("7za")
        else:
            sys.exit("Error: 7z / p7zip is required to extract archives.")

    if steamos and not (local_lib / "libcrypto.so.1.1").exists():
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            pkg_tmp = tmp_path / "openssl11.pkg.tar.zst"
            download_file(OPENSSL11_URL, pkg_tmp)
            extract_arch_pkg_zst(sevenzip, pkg_tmp, tmp_path)
            for lib_file in (tmp_path / "usr/lib").glob("libcrypto.so.1.1*"):
                shutil.copy2(lib_file, local_lib)

    local_unshield = local_bin / "unshield"
    unshield = str(local_unshield) if local_unshield.exists() else shutil.which("unshield")
    if not unshield:
        if steamos:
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
            subprocess.run(["sudo", "pacman", "-S", "--needed", "--noconfirm", "unshield"], check=True)
            unshield = shutil.which("unshield")
        else:
            sys.exit("Error: unshield is required to unpack SWG cabinet files.")

    return sevenzip, unshield


# ---------------------------------------------------------------------------
# Retail ISO Extraction
# ---------------------------------------------------------------------------


def find_or_prompt_iso(disc_num: int, search_dir: Path) -> Path:
    for root, dirs, files in os.walk(search_dir):
        rel_depth = len(Path(root).relative_to(search_dir).parts)
        if rel_depth > 2:
            dirs[:] = []
            continue
        for fname in sorted(files):
            low = fname.lower()
            if (
                low.endswith(".iso")
                and str(disc_num) in low
                and any(tag in low for tag in ("galaxies", "disc", "swg"))
            ):
                return Path(root) / fname

    while True:
        entered = input(f"Enter path to SWG Retail Disc {disc_num} ISO: ").strip().strip("'\"")
        candidate = Path(entered).expanduser()
        if candidate.is_file():
            return candidate
        print(f"  File not found: {candidate}")


def extract_retail_isos(client_dir: Path, search_dir: Path, steamos: bool) -> None:
    sevenzip, unshield = ensure_iso_tools(steamos)
    discs = [find_or_prompt_iso(i, search_dir) for i in (1, 2, 3)]

    with tempfile.TemporaryDirectory(dir=client_dir, prefix=".swg_stage_") as stage_str:
        stage_dir = Path(stage_str)
        cabs_dir = stage_dir / "cabs"
        unpacked_dir = stage_dir / "unpacked"
        cabs_dir.mkdir()
        unpacked_dir.mkdir()

        print("==> Extracting cabinet archives from ISOs...")
        for iso in discs:
            subprocess.run(
                [sevenzip, "e", "-y", f"-o{cabs_dir}", str(iso), "data*.cab", "data*.hdr", "DATA*.CAB", "DATA*.HDR"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                check=False,
            )

        for item in cabs_dir.iterdir():
            if item.name != item.name.lower():
                item.replace(cabs_dir / item.name.lower())

        print("==> Unpacking .tre files from InstallShield cabinets...")
        env = os.environ.copy()
        local_lib = Path.home() / ".local/lib"
        env["LD_LIBRARY_PATH"] = f"{local_lib}:{env.get('LD_LIBRARY_PATH', '')}"

        data4 = cabs_dir / "data4.cab"
        data1 = cabs_dir / "data1.hdr"

        if data4.exists():
            res = subprocess.run(
                [unshield, "-d", str(unpacked_dir), "-g", "SWG Files", "x", str(data4)],
                cwd=cabs_dir,
                env=env,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                check=False,
            )
            if res.returncode != 0:
                subprocess.run(
                    [unshield, "-d", str(unpacked_dir), "x", str(data4)],
                    cwd=cabs_dir,
                    env=env,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    check=False,
                )

        if data1.exists():
            subprocess.run(
                [unshield, "-d", str(unpacked_dir), "-g", "SWG Files", "x", str(data1)],
                cwd=cabs_dir,
                env=env,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                check=False,
            )

        count = 0
        for tre_file in unpacked_dir.rglob("*"):
            if tre_file.is_file() and tre_file.suffix.lower() == ".tre":
                shutil.move(str(tre_file), client_dir / tre_file.name.lower())
                count += 1

        if count == 0:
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


def apply_window_overrides(cfg: RunnerConfig) -> None:
    """Ensures X11 window management is enabled and no virtual desktop traps multiple SWGEmu windows."""
    run_in_prefix(
        cfg,
        ["reg", "add", r"HKCU\Software\Wine\X11 Driver", "/v", "Managed", "/d", "Y", "/f"],
    )
    run_in_prefix(
        cfg,
        ["reg", "delete", r"HKCU\Software\Wine\Explorer", "/v", "Desktop", "/f"],
    )
    for exe_name in ("Uprising Launcher.exe", "SWGEmu.exe", "SwgClient_r.exe", "SwgClient.exe"):
        run_in_prefix(
            cfg,
            [
                "reg", "delete",
                rf"HKCU\Software\Wine\AppDefaults\{exe_name}\Explorer",
                "/v", "Desktop", "/f",
            ],
        )


def init_prefix_overrides(cfg: RunnerConfig) -> None:
    boot_env = {"WINEDLLOVERRIDES": "mscoree,mshtml="} if cfg.runner_type.lower() != "umu" else None
    run_in_prefix(cfg, ["wineboot", "-u"], extra_env=boot_env)

    for dll in ("dinput8", "d3d9"):
        set_dll_override(cfg, dll, "native,builtin")

    apply_window_overrides(cfg)


def clear_stale_electron_locks(cfg: RunnerConfig) -> None:
    """Removes leftover Chromium Singleton* lock files so a prior force-close never blocks launcher startup."""
    users_dir = cfg.drive_c / "users"
    if not users_dir.is_dir():
        return
    for lock_file in users_dir.glob("*/AppData/Roaming/uprising-launcher/Singleton*"):
        try:
            lock_file.unlink()
        except OSError:
            pass


def ensure_profile_bridge(cfg: RunnerConfig) -> None:
    """
    Safely bridges AppData/Local/Uprising between `steamuser` and `$USER` if a prefix was
    migrated between `umu`/Proton and `wine` where those user directories are distinct.
    Heals broken symlinks and never creates self-referential loops.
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

    src_uprising = src_user / "AppData/Local/Uprising"
    dst_local = dst_user / "AppData/Local"
    dst_uprising = dst_local / "Uprising"

    if dst_uprising.is_symlink():
        try:
            dst_uprising.resolve(strict=True)
        except OSError:
            dst_uprising.unlink(missing_ok=True)

    if src_uprising.is_dir() and not dst_uprising.exists():
        dst_local.mkdir(parents=True, exist_ok=True)
        dst_uprising.symlink_to(src_uprising)


# ---------------------------------------------------------------------------
# Launcher & Client Discovery / Provisioning
# ---------------------------------------------------------------------------


def find_uprising_launcher(cfg: RunnerConfig) -> str:
    drive_c = cfg.drive_c
    candidates: list[Path] = []

    if cfg.launcher_exe:
        configured = Path(cfg.launcher_exe)
        if configured.is_file():
            candidates.append(configured)

    search_roots = [
        drive_c / "Program Files/Uprising Launcher",
        drive_c / "Program Files (x86)/Uprising Launcher",
        drive_c / "Program Files/SWG Uprising",
        drive_c / "users",
    ]

    for base in search_roots:
        if not base.is_dir():
            continue
        for exe in base.rglob("*.exe"):
            low = exe.name.lower()
            if low in VALID_LAUNCHER_NAMES and "setup" not in low and "uninstall" not in low:
                candidates.append(exe)

    if not candidates:
        return ""

    newest = max(set(candidates), key=lambda p: p.stat().st_mtime)
    return str(newest)


def find_uprising_client_dir(cfg: RunnerConfig, fallback_dir: Path | None = None) -> Path | None:
    """Locates the directory containing SWGEmu.exe installed by the Uprising Launcher."""
    drive_c = cfg.drive_c
    host_user = os.environ.get("USER", "")
    preferred_rel = (
        [
            Path(f"users/{host_user}/AppData/Local/Uprising/Client"),
            Path("users/steamuser/AppData/Local/Uprising/Client"),
        ]
        if cfg.runner_type.lower() != "umu"
        else [
            Path("users/steamuser/AppData/Local/Uprising/Client"),
            Path(f"users/{host_user}/AppData/Local/Uprising/Client"),
        ]
    )

    for rel in preferred_rel:
        candidate = drive_c / rel
        if (candidate / "SWGEmu.exe").is_file():
            return candidate

    users_dir = drive_c / "users"
    if users_dir.is_dir():
        for exe in users_dir.glob("*/AppData/Local/Uprising/Client/SWGEmu.exe"):
            return exe.parent

    if drive_c.is_dir():
        for root, dirs, files in os.walk(drive_c):
            rel_depth = len(Path(root).relative_to(drive_c).parts)
            if rel_depth > 6:
                dirs[:] = []
                continue
            for fname in files:
                if fname.lower() == "swgemu.exe":
                    return Path(root)

    if fallback_dir and (fallback_dir / "SWGEmu.exe").is_file():
        return fallback_dir
    return None


def install_uprising_launcher(cfg: RunnerConfig) -> None:
    print("\nUprising Launcher executable was not found in this prefix.")
    while True:
        entered = input("Enter path to downloaded Uprising Launcher Setup (.exe): ").strip().strip("'\"")
        setup_exe = Path(entered).expanduser()
        if setup_exe.is_file():
            break
        print(f"  File not found: {setup_exe}")

    sevenzip, _ = ensure_iso_tools(cfg.is_steamos)
    target_dir = cfg.drive_c / "Program Files/Uprising Launcher"
    target_dir.mkdir(parents=True, exist_ok=True)

    extracted_ok = False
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
                    subprocess.run(
                        [sevenzip, "x", "-y", f"-o{target_dir}", str(item)],
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                        check=True,
                    )
                    extracted_ok = True
                    break
                if low in VALID_LAUNCHER_NAMES and "setup" not in low:
                    shutil.copytree(item.parent, target_dir, dirs_exist_ok=True)
                    extracted_ok = True
                    break
        except Exception:
            extracted_ok = False

    if extracted_ok:
        print(f"==> Extracted Uprising Launcher directly to {target_dir}")
        return

    print(f"==> Running Uprising Launcher Setup via {cfg.runner_type} (keep the default C:\\ install path)...")
    run_in_prefix(cfg, [str(setup_exe)], quiet=False)


def sync_client_configs(target_dir: Path, dxvk_source_dir: Path | None = None) -> None:
    """
    Ensures user.cfg enables multi-boxing (`allowMultipleInstances=true`) and borderless
    windowed mode (`windowed=1`, `borderlessWindow=1`) so SWGEmu never falls back to
    fullscreen with a desktop-border resolution error, and propagates DXVK files.
    """
    if not target_dir.is_dir():
        return

    if dxvk_source_dir and dxvk_source_dir.resolve() != target_dir.resolve():
        for fname in ("d3d9.dll", "dxgi.dll", "dxvk.conf"):
            src = dxvk_source_dir / fname
            dst = target_dir / fname
            if src.is_file() and not dst.exists():
                shutil.copy2(src, dst)

    dxvk_conf = target_dir / "dxvk.conf"
    if not dxvk_conf.exists():
        dxvk_conf.write_text(
            "d3d9.forceWindowedMode = true\nd3d9.disableModeSwitch = true\n",
            encoding="utf-8",
        )

    user_cfg = target_dir / "user.cfg"
    if not user_cfg.exists():
        user_cfg.write_text(
            "[SwgClient]\nallowMultipleInstances=true\n\n[ClientGraphics]\nwindowed=1\nborderlessWindow=1\n",
            encoding="utf-8",
        )
        return

    raw_lines = user_cfg.read_text(encoding="utf-8", errors="ignore").splitlines()
    has_swgclient = any(ln.strip().lower() == "[swgclient]" for ln in raw_lines)
    has_graphics = any(ln.strip().lower() == "[clientgraphics]" for ln in raw_lines)
    has_multi = any(ln.strip().lower().startswith("allowmultipleinstances") for ln in raw_lines)
    has_windowed = any(ln.strip().lower().startswith("windowed") for ln in raw_lines)
    has_borderless = any(ln.strip().lower().startswith("borderlesswindow") for ln in raw_lines)

    out_lines: list[str] = []
    for ln in raw_lines:
        low = ln.strip().lower()
        if low.startswith("allowmultipleinstances"):
            out_lines.append("allowMultipleInstances=true")
        elif low.startswith("windowed"):
            out_lines.append("windowed=1")
        elif low.startswith("borderlesswindow"):
            out_lines.append("borderlessWindow=1")
        else:
            out_lines.append(ln)
            if low == "[swgclient]" and not has_multi:
                out_lines.append("allowMultipleInstances=true")
                has_multi = True
            elif low == "[clientgraphics]":
                if not has_windowed:
                    out_lines.append("windowed=1")
                    has_windowed = True
                if not has_borderless:
                    out_lines.append("borderlessWindow=1")
                    has_borderless = True

    if not has_swgclient:
        out_lines = ["[SwgClient]", "allowMultipleInstances=true", ""] + out_lines
    if not has_graphics:
        out_lines.extend(["", "[ClientGraphics]", "windowed=1", "borderlessWindow=1"])

    user_cfg.write_text("\n".join(out_lines).strip() + "\n", encoding="utf-8")


def provision_dxvk_and_configs(client_dir: Path) -> None:
    print("==> Provisioning DXVK 2.3 (x32)...")
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        dxvk_tmp = tmp_path / "dxvk.tar.gz"
        download_file(DXVK_URL, dxvk_tmp)
        with tarfile.open(dxvk_tmp, "r:gz") as tf:
            tf.extractall(tmp_path)

        for dll in ("d3d9.dll", "dxgi.dll"):
            src = tmp_path / "dxvk-2.3/x32" / dll
            if src.exists():
                shutil.copy2(src, client_dir / dll)

    sync_client_configs(client_dir)


# ---------------------------------------------------------------------------
# Desktop Shortcut & Launcher Icon Extraction
# ---------------------------------------------------------------------------


def extract_launcher_icon(exe_path: Path, icon_base: Path) -> Path | None:
    """
    Scans a Windows PE executable (`Uprising Launcher.exe`) for embedded PNG icon
    resources and writes the highest-resolution square PNG stream to `<icon_base>.png`.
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


def format_desktop_exec(path: Path) -> str:
    s = str(path.resolve())
    return f'"{s}"' if " " in s else s


def create_desktop_shortcuts(cfg: RunnerConfig, client_dir: Path, script_path: Path) -> None:
    """Creates application menu and Desktop `.desktop` launchers with the Uprising Launcher icon."""
    launcher_str = cfg.launcher_exe or find_uprising_launcher(cfg)
    launcher_path = Path(launcher_str) if launcher_str else None

    user_icon_base = Path.home() / ".local/share/icons/swg-uprising"
    icon_path: Path | None = None

    if launcher_path:
        icon_path = extract_launcher_icon(launcher_path, user_icon_base)
        if icon_path and icon_path.is_file():
            shutil.copy2(icon_path, client_dir / icon_path.name)

    if not icon_path:
        for ext in (".png", ".ico"):
            existing_user = user_icon_base.with_suffix(ext)
            existing_local = client_dir / f"swg-uprising{ext}"
            if existing_user.is_file():
                icon_path = existing_user
                break
            if existing_local.is_file():
                icon_path = existing_local
                break

    target_script = script_path.resolve()
    work_dir = client_dir.resolve()

    lines = [
        "[Desktop Entry]",
        "Type=Application",
        "Name=SWG Uprising",
        "Comment=Star Wars Galaxies Uprising",
        f"Exec={format_desktop_exec(target_script)}",
        f"Path={work_dir}",
        "Terminal=false",
        "Categories=Game;",
        "StartupWMClass=Uprising Launcher.exe",
    ]
    if icon_path:
        lines.insert(6, f"Icon={icon_path}")

    desktop_content = "\n".join(lines) + "\n"
    destinations: list[Path] = []

    apps_dir = Path.home() / ".local/share/applications"
    apps_dir.mkdir(parents=True, exist_ok=True)
    destinations.append(apps_dir / "swg-uprising.desktop")

    desktop_dir = resolve_desktop_dir()
    if desktop_dir:
        destinations.append(desktop_dir / "swg-uprising.desktop")

    for dest in destinations:
        dest.write_text(desktop_content, encoding="utf-8")
        dest.chmod(0o755)
        print(f"==> Created shortcut: {dest}")

    if icon_path:
        print(f"==> Installed launcher icon: {icon_path}")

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
) -> tuple[Path, RunnerConfig]:
    steamos = is_steamos()
    wine_bin, _ = ensure_wine_runner(steamos)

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
    provision_dxvk_and_configs(client_dir)

    if force_isos or not (client_dir / "bottom.tre").exists():
        choice = input("\nExtract base retail .tre files from ISOs now? [Y/n]: ").strip() or "Y"
        if choice.lower().startswith("y"):
            extract_retail_isos(client_dir, script_source_dir, steamos)

    launcher_exe = find_uprising_launcher(cfg)
    if not launcher_exe:
        install_uprising_launcher(cfg)
        launcher_exe = find_uprising_launcher(cfg)

    cfg.launcher_exe = launcher_exe
    cfg.save(client_dir / "runner_config.json")

    curr_script = Path(__file__).resolve()
    dest_script = (client_dir / curr_script.name).resolve()
    if curr_script != dest_script:
        shutil.copy2(curr_script, dest_script)
        dest_script.chmod(0o755)

    create_desktop_shortcuts(cfg, client_dir, dest_script)

    return client_dir, cfg


def prepare_runtime_state(cfg: RunnerConfig, client_dir: Path) -> None:
    """Synchronizes profile paths, Electron lock cleanup, DXVK, and borderless multi-box configs."""
    ensure_profile_bridge(cfg)
    clear_stale_electron_locks(cfg)
    sync_client_configs(client_dir)

    uprising_client = find_uprising_client_dir(cfg)
    if uprising_client:
        sync_client_configs(uprising_client, dxvk_source_dir=client_dir)


def launch_official_launcher(cfg: RunnerConfig, client_dir: Path) -> None:
    prepare_runtime_state(cfg, client_dir)
    runner_type = cfg.runner_type.lower()
    launcher_exe = find_uprising_launcher(cfg)

    if not launcher_exe or not Path(launcher_exe).is_file():
        install_uprising_launcher(cfg)
        launcher_exe = find_uprising_launcher(cfg)
        if not launcher_exe:
            sys.exit("Error: Uprising Launcher executable still not found after installation.")

    cfg_updated = False
    if cfg.launcher_exe != launcher_exe:
        cfg.launcher_exe = launcher_exe
        cfg_updated = True
    if runner_type == "umu" and not cfg.proton_path:
        detected = detect_default_proton_path()
        if detected:
            cfg.proton_path = detected
            cfg_updated = True
    if cfg_updated:
        cfg_file = client_dir / "runner_config.json"
        if cfg_file.exists():
            cfg.save(cfg_file)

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
) -> None:
    """Launches one or more borderless SWGEmu.exe instances directly without opening the launcher."""
    prepare_runtime_state(cfg, client_dir)
    game_dir = find_uprising_client_dir(cfg, fallback_dir=client_dir)
    if not game_dir or not (game_dir / "SWGEmu.exe").is_file():
        sys.exit("Error: SWGEmu.exe not found. Run the launcher first and click INSTALL CLIENT.")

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
                print(f"==> Launching SWGEmu.exe via umu-run in {game_dir}...")
                subprocess.Popen(
                    [umu_bin, str(game_dir / "SWGEmu.exe")],
                    cwd=game_dir,
                    env=env,
                    stdin=stdin_fd,
                    stdout=stdout_fd,
                    stderr=stderr_fd,
                )
            else:
                wait_sec = max(1, int(round(delay)))
                chain = f' && timeout /t {wait_sec} /nobreak >nul && '.join(['start "" SWGEmu.exe'] * count)
                print(f"==> Launching {count} SWGEmu.exe instances via umu-run in {game_dir}...")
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
            print(f"==> Launching SWGEmu.exe ({idx + 1}/{count}) via Wine ({wine_bin}) in {game_dir}...")
            subprocess.Popen(
                [wine_bin, "SWGEmu.exe"],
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
    parser.add_argument("--play", action="store_true", help="Bypass the launcher and launch SWGEmu.exe directly")
    parser.add_argument("--instances", type=int, default=1, help="Number of SWGEmu.exe instances to launch with --play (default: 1)")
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

    if args.setup or not cfg_file.exists():
        client_dir, cfg = run_initial_setup(
            script_dir,
            prefix_override=args.prefix,
            force_isos=args.extract_isos,
            runner_override=args.runner,
        )
        if args.create_shortcut:
            return
    else:
        client_dir = script_dir
        cfg = RunnerConfig.load(cfg_file)
        if args.extract_isos:
            extract_retail_isos(client_dir, script_dir, is_steamos())

    if args.runner and cfg.runner_type != args.runner:
        cfg.runner_type = args.runner
        if cfg_file.exists():
            cfg.save(cfg_file)

    if args.fix_registry:
        init_prefix_overrides(cfg)

    if args.reinstall_launcher:
        install_uprising_launcher(cfg)
        cfg.launcher_exe = find_uprising_launcher(cfg)
        if cfg_file.exists():
            cfg.save(cfg_file)
        create_desktop_shortcuts(cfg, client_dir, Path(__file__).resolve())

    if args.create_shortcut:
        create_desktop_shortcuts(cfg, client_dir, Path(__file__).resolve())
        return

    if args.play or args.instances > 1:
        launch_game_instances(cfg, client_dir, instances=args.instances, stagger_seconds=args.delay)
        return

    launch_official_launcher(cfg, client_dir)


if __name__ == "__main__":
    main()
