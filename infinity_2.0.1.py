#!/usr/bin/env python3
"""
SWG Infinity - Installer & Official Launcher Wrapper (CachyOS / SteamOS)
Version: 2.0.1

Extracts retail SWG ISOs, provisions DXVK/Wine overrides & WebView2 Fixed Runtime,
unpacks or installs the official Infinity Launcher, and launches it via umu-run
(Proton), Wine, or Lutris with Tauri/WebView2 software compositing flags.
"""

# ==============================================================================
# CHANGELOG / VERSION HISTORY
# ==============================================================================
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
#   - Automated retail 3-disc ISO extraction (`7z` + `unshield` -> `.tre` deployment).
#   - Provisioned DXVK 2.3 (x32), `dxvk.conf`, `user.cfg` (`allowMultipleInstances=true`),
#     WebView2 Fixed Runtime (131.0.2903.112), and Wine registry DLL overrides.
#   - Supported `umu-run` (Proton), `wine`, and `lutris` backends with WebView2
#     software compositing arguments.
# ==============================================================================

import argparse
import glob
import json
import os
import shutil
import subprocess
import sys
import urllib.request
from pathlib import Path

__version__ = "2.0.1"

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

def is_steamos() -> bool:
    if os.path.exists("/etc/os-release"):
        with open("/etc/os-release", "r") as f:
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

def cleanup_prefix_wineserver(runner_cfg: dict, prefix: str):
    """Terminates hung WebView2 / wineserver processes after launcher exit unless a game client is active."""
    res = subprocess.run(
        ["pgrep", "-if", r"SwgClient(_r)?\.exe"],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        check=False,
    )
    if res.returncode == 0:
        return

    runner_type = runner_cfg.get("runner_type", "umu").lower()
    wine_bin = runner_cfg.get("wine_bin") or shutil.which("wine") or "wine"
    wineserver = shutil.which("wineserver") or os.path.join(os.path.dirname(wine_bin), "wineserver")
    if shutil.which(wineserver) or os.path.isfile(wineserver):
        env = os.environ.copy()
        env["WINEPREFIX"] = resolve_wineprefix_for_wine_tools(prefix, runner_type)
        subprocess.run([wineserver, "-k"], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)

def detect_default_proton_path() -> str:
    compat_dirs = [
        os.path.expanduser("~/.local/share/Steam/compatibilitytools.d"),
        os.path.expanduser("~/.steam/root/compatibilitytools.d"),
    ]
    preferred = ("GE-Proton11-13", "GE-Proton11", "Proton-CachyOS", "UMU-Proton-10")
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
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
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

def run_prefix_reg_command(runner_cfg: dict, prefix: str, reg_args: list):
    runner_type = runner_cfg.get("runner_type", "umu").lower()
    env = os.environ.copy()
    if runner_type == "umu" and shutil.which("umu-run"):
        env["WINEPREFIX"] = prefix
        env["GAMEID"] = "umu-default"
        env["STORE"] = "none"
        if runner_cfg.get("proton_path"):
            env["PROTONPATH"] = os.path.expanduser(runner_cfg["proton_path"])
        subprocess.run(["umu-run", "reg"] + reg_args, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    else:
        wine_bin = runner_cfg.get("wine_bin") or shutil.which("wine") or "wine"
        env["WINEPREFIX"] = resolve_wineprefix_for_wine_tools(prefix, runner_type)
        subprocess.run([wine_bin, "reg"] + reg_args, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

def init_prefix_overrides(runner_cfg: dict, prefix: str):
    runner_type = runner_cfg.get("runner_type", "umu").lower()
    env = os.environ.copy()
    if runner_type == "umu" and shutil.which("umu-run"):
        env["WINEPREFIX"] = prefix
        env["GAMEID"] = "umu-default"
        env["STORE"] = "none"
        if runner_cfg.get("proton_path"):
            env["PROTONPATH"] = os.path.expanduser(runner_cfg["proton_path"])
        subprocess.run(["umu-run", "wineboot", "-u"], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    else:
        wine_bin = runner_cfg.get("wine_bin") or shutil.which("wine") or "wine"
        wineboot_bin = shutil.which("wineboot") or os.path.join(os.path.dirname(wine_bin), "wineboot")
        env["WINEPREFIX"] = resolve_wineprefix_for_wine_tools(prefix, runner_type)
        env["WINEDLLOVERRIDES"] = "mscoree,mshtml="
        subprocess.run([wineboot_bin, "-u"], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    for dll in ("dinput8", "d3d9"):
        run_prefix_reg_command(
            runner_cfg, prefix,
            ["add", r"HKCU\Software\Wine\DllOverrides", "/v", dll, "/d", "native,builtin", "/f"]
        )

    for dll in ("d3d11", "dxgi"):
        run_prefix_reg_command(
            runner_cfg, prefix,
            ["add", r"HKCU\Software\Wine\AppDefaults\msedgewebview2.exe\DllOverrides", "/v", dll, "/d", "builtin", "/f"]
        )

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

    for dll in ("d3d11", "dxgi"):
        run_prefix_reg_command(
            runner_cfg, prefix,
            ["add", r"HKCU\Software\Wine\AppDefaults\msedgewebview2.exe\DllOverrides", "/v", dll, "/d", "builtin", "/f"]
        )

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
    valid_names = {"infinity-launcher.exe", "infinity launcher.exe", "swg infinity launcher.exe", "infinitylauncher.exe", "swginfinity.exe"}

    for base in search_roots:
        if not base.is_dir():
            continue
        for p in base.rglob("*.exe"):
            low = p.name.lower()
            if low in valid_names and "setup" not in low and "uninstall" not in low:
                candidates.append(p)

    if not candidates:
        return None

    newest = max(set(candidates), key=lambda p: p.stat().st_mtime)
    return str(newest)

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

    valid_names = {"infinity-launcher.exe", "infinity launcher.exe", "infinitylauncher.exe", "swginfinity.exe"}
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
                elif low in valid_names and "setup" not in low:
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

    env = os.environ.copy()
    if runner_type == "umu" and shutil.which("umu-run"):
        env["WINEPREFIX"] = prefix
        env["GAMEID"] = "umu-default"
        env["STORE"] = "none"
        if runner_cfg.get("proton_path"):
            env["PROTONPATH"] = os.path.expanduser(runner_cfg["proton_path"])
        print("==> Running Infinity Launcher Setup via umu-run (keep the default C:\\ install path)...")
        subprocess.run(["umu-run", entered], env=env, check=False)
    else:
        wine_bin = runner_cfg.get("wine_bin") or shutil.which("wine") or "wine"
        env["WINEPREFIX"] = resolve_wineprefix_for_wine_tools(prefix, runner_type)
        print("==> Running Infinity Launcher Setup under Wine (keep the default C:\\ install path)...")
        subprocess.run([wine_bin, entered], env=env, check=False)

def launch_official_launcher(runner_cfg: dict, prefix: str, client_dir: str):
    runner_type = runner_cfg.get("runner_type", "umu").lower()
    wine_bin = runner_cfg.get("wine_bin") or shutil.which("wine") or "wine"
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
            with open(cfg_file, "w") as f:
                json.dump(runner_cfg, f, indent=2)

    env = os.environ.copy()
    env["PROTON_USE_XALIA"] = "0"
    env["WINEDEBUG"] = "-all,+err"
    if wv2_win_dir:
        env["WEBVIEW2_BROWSER_EXECUTABLE_FOLDER"] = wv2_win_dir
    env["WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS"] = WEBVIEW2_BROWSER_ARGS

    try:
        if runner_type == "lutris":
            env["WINEPREFIX"] = prefix
            lutris_bin = shutil.which("lutris")
            if not lutris_bin:
                sys.exit("Error: \x27lutris\x27 binary not found in PATH.")
            slug = runner_cfg.get("lutris_slug") or "star-wars-galaxies-infinity"
            cmd = [lutris_bin, f"lutris:rungame/{slug}"]
            print(f"==> Launching via Lutris ({slug})...")
            subprocess.run(cmd, env=env, check=False)

        elif runner_type == "umu":
            umu_bin = shutil.which("umu-run")
            if not umu_bin:
                sys.exit("Error: \x27umu-run\x27 not found in PATH (install umu-launcher or switch runner to \x27wine\x27).")
            env["WINEPREFIX"] = prefix
            env.setdefault("GAMEID", "umu-default")
            env.setdefault("STORE", "none")
            if runner_cfg.get("proton_path"):
                env["PROTONPATH"] = os.path.expanduser(runner_cfg["proton_path"])
            cmd = [umu_bin, launcher_exe]
            print(f"==> Launching via umu-run: {launcher_exe}")
            subprocess.run(cmd, env=env, check=False)

        else:
            env["WINEPREFIX"] = resolve_wineprefix_for_wine_tools(prefix, runner_type)
            cmd = [wine_bin, launcher_exe]
            print(f"==> Launching via Wine ({wine_bin}): {launcher_exe}")
            subprocess.run(cmd, env=env, check=False)
    finally:
        cleanup_prefix_wineserver(runner_cfg, prefix)

def run_initial_setup(script_source_dir: str, force_isos: bool = False, runner_override: str = None) -> tuple:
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

    with open(os.path.join(client_dir, "dxvk.conf"), "w") as f:
        f.write("d3d9.forceWindowedMode = true\nd3d9.disableModeSwitch = true\n")

    user_cfg = os.path.join(client_dir, "user.cfg")
    if not os.path.exists(user_cfg):
        with open(user_cfg, "w") as f:
            f.write("[SwgClient]\nallowMultipleInstances=true\n\n[ClientGraphics]\nwindowed=1\nborderlessWindow=0\n")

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
    with open(cfg_path, "w") as f:
        json.dump(runner_cfg, f, indent=2)

    dest_script = os.path.join(client_dir, "infinity_2.py")
    curr_script = os.path.abspath(__file__)
    if os.path.abspath(curr_script) != os.path.abspath(dest_script):
        shutil.copy2(curr_script, dest_script)
        os.chmod(dest_script, 0o755)

    return client_dir, runner_cfg

def main():
    parser = argparse.ArgumentParser(description="SWG Infinity Official Launcher Wrapper")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    parser.add_argument("--setup", action="store_true", help="Run prefix/ISO/launcher setup wizard")
    parser.add_argument("--extract-isos", action="store_true", help="Re-extract retail SWG ISOs into C:\\SWG")
    parser.add_argument("--reinstall-launcher", action="store_true", help="Re-unpack/install a new launcher setup .exe")
    parser.add_argument("--runner", choices=["wine", "umu", "lutris"], help="Override compatibility layer for this launch")
    args = parser.parse_args()

    script_dir = os.path.dirname(os.path.abspath(__file__))
    cfg_file = os.path.join(script_dir, "runner_config.json")

    if args.setup or not os.path.exists(cfg_file):
        client_dir, runner_cfg = run_initial_setup(script_dir, force_isos=args.extract_isos, runner_override=args.runner)
    else:
        client_dir = script_dir
        with open(cfg_file, "r") as f:
            runner_cfg = json.load(f)
        if args.extract_isos:
            extract_retail_isos(client_dir, script_dir, is_steamos())

    if args.runner:
        runner_cfg["runner_type"] = args.runner

    prefix = runner_cfg.get("wine_prefix") or os.path.expanduser("~/Games/SWG-Infinity")

    if args.reinstall_launcher:
        install_infinity_launcher(runner_cfg, prefix, runner_cfg.get("is_steamos", is_steamos()))
        runner_cfg["launcher_exe"] = find_infinity_launcher(prefix, runner_cfg.get("runner_type", "umu"))
        with open(os.path.join(client_dir, "runner_config.json"), "w") as f:
            json.dump(runner_cfg, f, indent=2)

    launch_official_launcher(runner_cfg, prefix, client_dir)

if __name__ == "__main__":
    main()
