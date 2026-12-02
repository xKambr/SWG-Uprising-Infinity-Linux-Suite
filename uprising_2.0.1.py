#!/usr/bin/env python3
"""
SWG Uprising - Installer & Official Launcher Wrapper (CachyOS / SteamOS)
Version: 2.0.1

Extracts retail SWG ISOs, provisions DXVK/Wine overrides & optional WebView2
Fixed Runtime, unpacks or installs the official Uprising Launcher, and launches
it via umu-run (Proton), Wine, or Lutris with Tauri/WebView2 software
compositing flags.
"""

# ==============================================================================
# CHANGELOG / VERSION HISTORY
# ==============================================================================
#
# [2.0.1] - 2026-12-01
#   Changed:
#     - Reverted virtual desktop overrides and restored `HKCU\Software\Wine\X11 Driver\Managed = N`
#       so WebView2 `<select>` dropdowns render above the native borderless launcher window.
#     - Hardened `WEBVIEW2_BROWSER_ARGS` (`--disable-dev-shm-usage`, `--disable-background-networking`,
#       `--disable-component-update`) and added automatic `wineserver -k` teardown on launcher
#       exit so lingering `msedgewebview2.exe` workers cannot hang or leave frozen X11 frames.
#
# [2.0.0] - 2026-12-01
#   Added:
#     - `__version__ = "2.0.0"` and CLI `--version` flag.
#     - `RunnerConfig` dataclass for typed JSON config persistence and path resolution.
#     - `--provision-webview2` CLI flag (replaces hardcoded early-return stub in `ensure_webview2`).
#     - Structured version history / changelog section.
#   Changed:
#     - Migrated filesystem operations from `os.path` / `glob` to `pathlib.Path`.
#     - Replaced hardcoded `/tmp/...` staging paths with context-managed `tempfile.TemporaryDirectory()`.
#     - Consolidated duplicated `umu-run` / `wine` environment and execution logic into
#       `build_runner_env()` and `run_in_prefix()`.
#     - Eliminated `shell=True` pipe execution when extracting `.pkg.tar.zst` archives on SteamOS.
#     - Self-copy during initial setup now dynamically uses `Path(__file__).name` instead of
#       hardcoding `"uprising_2.py"`.
#
# [1.0.0] - Legacy Baseline
#   - Initial CachyOS / SteamOS installer and wrapper for SWG Uprising.
#   - Automated retail 3-disc ISO extraction (`7z` + `unshield` -> `.tre` deployment).
#   - Provisioned DXVK 2.3 (x32), `dxvk.conf`, `user.cfg`, and Wine registry DLL overrides.
#   - Supported `umu-run` (Proton), `wine`, and `lutris` backends with Tauri/WebView2 software
#     compositing flags.
# ==============================================================================

from __future__ import annotations

import argparse
from dataclasses import asdict, dataclass
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import tempfile
import urllib.request

__version__ = "2.0.1"

# External dependency URLs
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
    "--no-sandbox --disable-gpu --disable-gpu-compositing "
    "--disable-dev-shm-usage --disable-background-networking "
    "--disable-component-update --disable-renderer-accessibility "
    "--disable-features=msWebOOUI,msPdfOOUI,WinUseBrowserDropTarget"
)

TAURI_CLI_FLAGS = [
    "--no-sandbox",
    "--disable-gpu-sandbox",
    "--disable-gpu",
    "--disable-gpu-compositing",
    "--disable-dev-shm-usage",
]

VALID_LAUNCHER_NAMES = {
    "uprising launcher.exe",
    "infinity launcher.exe",
    "swg infinity launcher.exe",
    "swg uprising launcher.exe",
    "uprising-launcher.exe",
}


@dataclass
class RunnerConfig:
    runner_type: str = "umu"
    wine_bin: str = "wine"
    wine_prefix: str = str(Path.home() / "Games" / "SWG-Uprising")
    launcher_exe: str = ""
    lutris_slug: str = ""
    proton_path: str = ""
    is_steamos: bool = False
    provision_webview2: bool = False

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
        pfx_drive = self.prefix_path / "pfx" / "drive_c"
        if self.runner_type.lower() == "umu" or pfx_drive.is_dir():
            return pfx_drive
        return self.prefix_path / "drive_c"

    @property
    def effective_wineprefix(self) -> Path:
        pfx = self.prefix_path / "pfx"
        if self.runner_type.lower() == "umu" or pfx.is_dir():
            return pfx
        return self.prefix_path


# ---------------------------------------------------------------------------
# System & Environment Helpers
# ---------------------------------------------------------------------------


def is_steamos() -> bool:
    os_release = Path("/etc/os-release")
    if os_release.is_file():
        return "steamos" in os_release.read_text(encoding="utf-8", errors="ignore").lower()
    return False


def detect_default_proton_path() -> str:
    compat_dirs = [
        Path.home() / ".local/share/Steam/compatibilitytools.d",
        Path.home() / ".steam/root/compatibilitytools.d",
    ]
    preferred = ("GE-Proton11-13", "GE-Proton11", "Proton-CachyOS", "UMU-Proton-10")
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


def build_runner_env(cfg: RunnerConfig, extra_env: dict[str, str] | None = None) -> dict[str, str]:
    env = os.environ.copy()
    runner = cfg.runner_type.lower()

    if runner == "umu":
        env["WINEPREFIX"] = str(cfg.prefix_path)
        env.setdefault("GAMEID", "umu-default")
        env.setdefault("STORE", "none")
        if cfg.proton_path:
            env["PROTONPATH"] = str(Path(cfg.proton_path).expanduser())
    elif runner == "lutris":
        env["WINEPREFIX"] = str(cfg.prefix_path)
    else:
        env["WINEPREFIX"] = str(cfg.effective_wineprefix)

    if extra_env:
        env.update(extra_env)
    return env


def run_in_prefix(
    cfg: RunnerConfig,
    win_args: list[str],
    extra_env: dict[str, str] | None = None,
    quiet: bool = True,
) -> subprocess.CompletedProcess:
    runner = cfg.runner_type.lower()
    env = build_runner_env(cfg, extra_env)
    stdout = subprocess.DEVNULL if quiet else None
    stderr = subprocess.DEVNULL if quiet else None

    if runner == "umu" and shutil.which("umu-run"):
        cmd = ["umu-run", *win_args]
    else:
        wine_bin = cfg.wine_bin or shutil.which("wine") or "wine"
        if win_args and win_args[0] == "wineboot":
            wineboot = shutil.which("wineboot") or str(Path(wine_bin).with_name("wineboot"))
            cmd = [wineboot, *win_args[1:]]
        else:
            cmd = [wine_bin, *win_args]

    return subprocess.run(cmd, env=env, stdout=stdout, stderr=stderr, check=False)


def cleanup_prefix_wineserver(cfg: RunnerConfig) -> None:
    """Terminates lingering msedgewebview2.exe / wineserver processes after launcher exit."""
    wine_bin = cfg.wine_bin or shutil.which("wine") or "wine"
    wineserver = shutil.which("wineserver") or str(Path(wine_bin).with_name("wineserver"))
    if shutil.which(wineserver) or Path(wineserver).is_file():
        env = os.environ.copy()
        env["WINEPREFIX"] = str(cfg.effective_wineprefix)
        subprocess.run([wineserver, "-k"], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)


# ---------------------------------------------------------------------------
# Dependency & Tool Provisioning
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
    if steamos:
        runner_dir = Path.home() / ".local/share/wine-runners"
        runner_ver = "wine-9.0-staging-amd64"
        wine_bin = runner_dir / runner_ver / "bin/wine"
        wineboot_bin = runner_dir / runner_ver / "bin/wineboot"

        if not wine_bin.is_file():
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
    for root, _, files in os.walk(search_dir):
        rel_depth = len(Path(root).relative_to(search_dir).parts)
        if rel_depth > 2:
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
# Prefix, DXVK, WebView2 & Launcher Provisioning
# ---------------------------------------------------------------------------


def set_dll_override(cfg: RunnerConfig, dll: str, mode: str, app_exe: str | None = None) -> None:
    if app_exe:
        reg_key = rf"HKCU\Software\Wine\AppDefaults\{app_exe}\DllOverrides"
    else:
        reg_key = r"HKCU\Software\Wine\DllOverrides"
    run_in_prefix(cfg, ["reg", "add", reg_key, "/v", dll, "/d", mode, "/f"])


def apply_popup_zorder_fix(cfg: RunnerConfig) -> None:
    """Uses unmanaged X11 mode so WebView2 dropdowns render on top, and clears any virtual desktop."""
    run_in_prefix(
        cfg,
        ["reg", "add", r"HKCU\Software\Wine\X11 Driver", "/v", "Managed", "/d", "N", "/f"],
    )
    run_in_prefix(
        cfg,
        [
            "reg", "delete",
            r"HKCU\Software\Wine\AppDefaults\Uprising Launcher.exe\Explorer",
            "/v", "Desktop", "/f",
        ],
    )


def init_prefix_overrides(cfg: RunnerConfig) -> None:
    boot_env = {"WINEDLLOVERRIDES": "mscoree,mshtml="} if cfg.runner_type.lower() != "umu" else None
    run_in_prefix(cfg, ["wineboot", "-u"], extra_env=boot_env)

    for dll in ("dinput8", "d3d9"):
        set_dll_override(cfg, dll, "native,builtin")

    for dll in ("d3d11", "dxgi"):
        set_dll_override(cfg, dll, "builtin", app_exe="msedgewebview2.exe")

    apply_popup_zorder_fix(cfg)


def ensure_webview2(cfg: RunnerConfig) -> str:
    if not cfg.provision_webview2:
        return ""

    drive_c = cfg.drive_c
    wv2_dir = drive_c / "WebView2Runtime"

    def find_wv2_win_path() -> str:
        if wv2_dir.is_dir():
            for exe in wv2_dir.rglob("*"):
                if exe.is_file() and exe.name.lower() == "msedgewebview2.exe":
                    rel = exe.parent.relative_to(drive_c)
                    return "C:\\" + "\\".join(rel.parts)
        return ""

    existing = find_wv2_win_path()
    if existing:
        return existing

    sevenzip, _ = ensure_iso_tools(cfg.is_steamos)
    wv2_dir.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        nupkg_path = tmp_path / "webview2.nupkg"
        unpacked_dir = tmp_path / "unpacked"
        unpacked_dir.mkdir()

        print("==> Downloading & extracting WebView2 Runtime (131.0.2903.112) into C:\\WebView2Runtime...")
        download_file(WEBVIEW2_NUGET_URL, nupkg_path)
        subprocess.run(
            [sevenzip, "x", "-y", f"-o{unpacked_dir}", str(nupkg_path)],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=True,
        )

        src_dir = next(
            (exe.parent for exe in unpacked_dir.rglob("*") if exe.is_file() and exe.name.lower() == "msedgewebview2.exe"),
            None,
        )
        if not src_dir:
            sys.exit("Error: msedgewebview2.exe not found inside downloaded WebView2 package.")
        shutil.copytree(src_dir, wv2_dir, dirs_exist_ok=True)

    for dll in ("d3d11", "dxgi"):
        set_dll_override(cfg, dll, "builtin", app_exe="msedgewebview2.exe")

    return find_wv2_win_path()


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
        drive_c / "Games/SWGInfinity",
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


# ---------------------------------------------------------------------------
# Setup Wizard & Launch Routine
# ---------------------------------------------------------------------------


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

    (client_dir / "dxvk.conf").write_text(
        "d3d9.forceWindowedMode = true\nd3d9.disableModeSwitch = true\n",
        encoding="utf-8",
    )

    user_cfg = client_dir / "user.cfg"
    if not user_cfg.exists():
        user_cfg.write_text(
            "[SwgClient]\nallowMultipleInstances=true\n\n[ClientGraphics]\nwindowed=1\nborderlessWindow=0\n",
            encoding="utf-8",
        )


def run_initial_setup(
    script_source_dir: Path,
    force_isos: bool = False,
    runner_override: str | None = None,
    provision_wv2: bool = False,
) -> tuple[Path, RunnerConfig]:
    steamos = is_steamos()
    wine_bin, _ = ensure_wine_runner(steamos)

    default_prefix = str(Path.home() / "Games/SWG-Uprising")
    entered = input(f"\nEnter prefix destination path [{default_prefix}]: ").strip()
    prefix = str(Path(entered or default_prefix).expanduser())

    default_runner = "umu" if shutil.which("umu-run") else "wine"
    runner_type = (
        runner_override
        or input(f"Compatibility layer to launch with [umu / wine / lutris] (default: {default_runner}): ").strip().lower()
        or default_runner
    )

    lutris_slug = ""
    proton_path = ""
    if runner_type == "lutris":
        lutris_slug = input("Lutris game slug [star-wars-galaxies-uprising]: ").strip() or "star-wars-galaxies-uprising"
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
        provision_webview2=provision_wv2,
    )

    print(f"==> Initializing prefix at {prefix}...")
    init_prefix_overrides(cfg)
    ensure_webview2(cfg)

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

    return client_dir, cfg


def launch_official_launcher(cfg: RunnerConfig, client_dir: Path) -> None:
    runner_type = cfg.runner_type.lower()
    apply_popup_zorder_fix(cfg)
    wv2_win_dir = ensure_webview2(cfg)
    launcher_exe = find_uprising_launcher(cfg)

    if not launcher_exe or not Path(launcher_exe).is_file():
        install_uprising_launcher(cfg)
        launcher_exe = find_uprising_launcher(cfg)
        if not launcher_exe:
            sys.exit("Error: Uprising Launcher executable still not found after installation.")

    if cfg.launcher_exe != launcher_exe:
        cfg.launcher_exe = launcher_exe
        cfg_file = client_dir / "runner_config.json"
        if cfg_file.exists():
            cfg.save(cfg_file)

    extra_env = {
        "PROTON_USE_XALIA": "0",
        "WINEDEBUG": "-all,+err",
        "WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS": WEBVIEW2_BROWSER_ARGS,
    }
    if wv2_win_dir:
        extra_env["WEBVIEW2_BROWSER_EXECUTABLE_FOLDER"] = wv2_win_dir

    env = build_runner_env(cfg, extra_env)

    try:
        if runner_type == "lutris":
            lutris_bin = shutil.which("lutris")
            if not lutris_bin:
                sys.exit("Error: 'lutris' binary not found in PATH.")
            slug = cfg.lutris_slug or "star-wars-galaxies-uprising"
            print(f"==> Launching via Lutris ({slug})...")
            subprocess.run([lutris_bin, f"lutris:rungame/{slug}"], env=env, check=False)
            return

        if runner_type == "umu":
            umu_bin = shutil.which("umu-run")
            if not umu_bin:
                sys.exit("Error: 'umu-run' not found in PATH (install umu-launcher or switch runner to 'wine').")
            print(f"==> Launching via umu-run: {launcher_exe}")
            subprocess.run([umu_bin, launcher_exe, *TAURI_CLI_FLAGS], env=env, check=False)
            return

        wine_bin = cfg.wine_bin or shutil.which("wine") or "wine"
        print(f"==> Launching via Wine ({wine_bin}): {launcher_exe}")
        subprocess.run([wine_bin, launcher_exe, *TAURI_CLI_FLAGS], env=env, check=False)
    finally:
        cleanup_prefix_wineserver(cfg)


def main() -> None:
    parser = argparse.ArgumentParser(description="SWG Uprising Official Launcher Wrapper")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    parser.add_argument("--setup", action="store_true", help="Run prefix/ISO/launcher setup wizard")
    parser.add_argument("--extract-isos", action="store_true", help="Re-extract retail SWG ISOs into C:\\SWG")
    parser.add_argument("--reinstall-launcher", action="store_true", help="Re-unpack/install a new launcher setup .exe")
    parser.add_argument("--provision-webview2", action="store_true", help="Download and configure standalone WebView2 Runtime")
    parser.add_argument("--runner", choices=["wine", "umu", "lutris"], help="Override compatibility layer for this launch")
    args = parser.parse_args()

    script_dir = Path(__file__).resolve().parent
    cfg_file = script_dir / "runner_config.json"

    if args.setup or not cfg_file.exists():
        client_dir, cfg = run_initial_setup(
            script_dir,
            force_isos=args.extract_isos,
            runner_override=args.runner,
            provision_wv2=args.provision_webview2,
        )
    else:
        client_dir = script_dir
        cfg = RunnerConfig.load(cfg_file)
        if args.extract_isos:
            extract_retail_isos(client_dir, script_dir, is_steamos())

    if args.runner:
        cfg.runner_type = args.runner
    if args.provision_webview2:
        cfg.provision_webview2 = True

    if args.reinstall_launcher:
        install_uprising_launcher(cfg)
        cfg.launcher_exe = find_uprising_launcher(cfg)
        cfg.save(client_dir / "runner_config.json")

    launch_official_launcher(cfg, client_dir)


if __name__ == "__main__":
    main()
