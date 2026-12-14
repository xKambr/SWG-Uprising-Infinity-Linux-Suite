# Star Wars Galaxies (SWG) Linux & Handheld Launchers

Unified, all-in-one Python installer and official launcher wrappers for **SWG Uprising** (`v2.2.0`) and **SWG Infinity** (`v2.3.0`). Both scripts automatically detect **SteamOS (Steam Deck)** and **CachyOS / Arch Linux** environments to provision dependencies, configure Wine/Proton prefix overrides, and launch the official community launchers via `umu-run` (Proton), Wine, or Lutris.

---

## Script Directory & Overview

| Script Name | Target Platforms | Community / Server | Key Features & Implementation |
| :--- | :--- | :--- | :--- |
| `uprising.py`<br>*(Current: `v2.2.0`)* | SteamOS (Steam Deck)<br>& CachyOS / Arch Linux | SWG Uprising | • Automatic OS detection: installs native packages (`7zip`, etc.) via `pacman` on Arch/CachyOS or deploys portable Wine 9.0, `7zz`, `unshield`, and `openssl-1.1` to `~/.local` on immutable SteamOS; auto-detects `proton-cachyos-slr`, `proton-cachyos`, and `GE-Proton`<br>• 3-disc retail ISO extraction & `.tre` deployment<br>• Electron 43 launcher support (classic `Uprising Launcher.exe` and 64-bit preview `64 Bit Uprising Client.exe`) with Chromium/X11 hardening flags<br>• Preserves the launcher's bundled DXVK v3.x (`x32`/`x64`), scopes `dinput8` override strictly to `SWGEmu.exe` (protecting 64-bit `SwgClient_r.exe`), synchronizes `user.cfg` + `options.cfg`, and uses clean `umu` multi-box launch delays |
| `infinity.py`<br>*(Current: `v2.3.0`)* | SteamOS (Steam Deck)<br>& CachyOS / Arch Linux | SWG Infinity | • Automatic OS detection (`pacman` on Arch/CachyOS; immutable-safe `~/.local` user-space provisioning on SteamOS) and `proton-cachyos-slr` / `proton-cachyos` / `GE-Proton` detection<br>• WebView2 Fixed Runtime (`131.0.2903.112`) provisioning with `HKLM` WebView2 policies & `EdgeUpdate` client registration for Tauri (`infinity-launcher.exe`)<br>• VC++ 2015–2022 (`x86`/`x64`) provisioning for Sentinel anti-cheat (`sentinel-injector.exe` / `sentinel_anticheat.dll`)<br>• Preserves launcher-managed DXVK 2.5.3 (cleans legacy `dxgi.dll` and invalid `dxvk.conf` entries), prefix-scoped `SWGEmu.exe` multi-box watchdog, Plasma 6 `kscreen-doctor -j` resolution detection, optional retail ISO extraction, and canonical `infinity.py` wrapper syncing |

---

## Usage Instructions

### 1. First-Time Setup
1. **Enable Execution:** Right-click the script file (`uprising.py` or `infinity.py`), select **Properties > Permissions**, and check **Allow executing file as program** (or run `chmod +x <script_name>.py`).
2. **Open Terminal:** Right-click inside the folder containing the script and select **Open in Terminal**.
3. **Run the Setup Wizard:** Execute `./<script_name>.py` and follow the prompts to set your Wine prefix path (default: `~/Games/SWG-Uprising` or `~/Games/SWG-Infinity`), select your runner (`umu`, `wine`, or `lutris`), point to the downloaded community launcher installer (`.exe`), and extract your 3 retail SWG ISOs (required for Uprising; optional for Infinity, which downloads game files automatically through the official launcher).
4. **Subsequent Launches:** Once initialized, the script copies itself and `runner_config.json` into the client directory (`drive_c/SWG/`). Run it directly from there (or via the generated desktop/Steam shortcut) to launch straight into the official launcher.

### 2. Command-Line Options

#### Common Flags (`uprising.py` & `infinity.py`)

| Flag | Description |
| :--- | :--- |
| `--setup` | Re-run the interactive prefix, runner, ISO, and launcher setup wizard |
| `--runner {umu,wine,lutris}` | Override the configured compatibility runner for the current launch |
| `--extract-isos` | Re-extract retail SWG ISOs into `drive_c/SWG` |
| `--reinstall-launcher` | Re-unpack or run the installer for an updated launcher setup `.exe` |
| `--create-shortcut` | Create/refresh the `.desktop` launcher shortcut with extracted PNG icon |
| `--version` | Display the current script version |

#### `uprising.py` Flags

| Flag | Description |
| :--- | :--- |
| `--prefix PATH` | Specify or override the Wine/Proton prefix path |
| `--play` | Bypass the Electron launcher and start the SWG client directly |
| `--instances N` | Launch `N` client instances sequentially when using `--play` |
| `--delay SECS` | Delay in seconds between multi-instance client launches |
| `--fix-registry` | Re-apply Wine/Proton registry tweaks (X11 graphics driver, scoped `dinput8`) |

#### `infinity.py` Flags

| Flag | Description |
| :--- | :--- |
| `--direct` | Bypass Infinity Launcher and start `SWGEmu.exe` directly |
| `--kill` | Terminate running Infinity Launcher and WebView2 processes for this prefix |
| `--fix-prefix` | Re-apply prefix fixes (registry, WebView2 policies/runtime, VC++ redist, display config) |
| `--keep-launcher` | Keep Infinity Launcher open instead of closing WebView2 background processes early |
| `--resolution WxH` | Override the configured display resolution (e.g., `2560x1440`) |
| `--borderless` | Configure borderless windowed mode |
| `--virtual-desktop [WxH]` | Enable Wine virtual desktop mode (optionally specifying `WxH`) |
| `--webview2-winver {win7,win10}` | Set Wine Windows version override for WebView2 (`msedgewebview2.exe`) |
| `--webview2-version VER` | Override the WebView2 Fixed Runtime version to provision |
| `--install-vcredist` | Download and install VC++ 2015–2022 (`x86`/`x64`) redistributables into the prefix |

---

### 3. Known Issues
1. On Wayland compositors (KDE Plasma 6, GNOME, Hyprland), scripts enforce Wine's X11 driver (`Graphics = x11`) via XWayland to prevent popup menu z-ordering and WebView2/Electron surface issues; if dropdowns behave unexpectedly under native Wine, verify XWayland is active.
---

## Acknowledgments

These scripts were developed and refactored with assistance from **Gemini AI**.
