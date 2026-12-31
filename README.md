# Star Wars Galaxies (SWG) Linux & Handheld Launchers

Unified, self-contained Python 3 installer and official launcher wrappers for **SWG Uprising (`v2.4.1`)** and **SWG Infinity (`v2.2.0`)**. Both scripts automatically detect **SteamOS (Steam Deck)** and **CachyOS / Arch Linux** (with user-local portable fallbacks on other `x86_64` Linux distributions) to provision dependencies, extract retail `.tre` archives from the 3-disc ISOs, configure Wine/DXVK overrides, and launch the official community launchers via Wine, `umu-run` (Proton), or Lutris.

---

## Script Directory & Overview

| Script Name | Target Platforms | Community / Server | Key Features & Implementation |
| :--- | :--- | :--- | :--- |
| `uprising.py`<br>*(Current: `v2.4.1`)* | SteamOS (Steam Deck),<br>CachyOS / Arch Linux,<br>& `x86_64` Desktop Linux | SWG Uprising | • **Dual Launcher Support:** Install **64-bit Preview (`SwgClient_r.exe`)**, **32-bit Classic (`SWGEmu.exe`)**, or **both side-by-side** in one prefix (`--launcher {32,64,both}`) with dedicated `.desktop` shortcuts and pure-Python PE icon extraction<br>• **Renderer & Config Sync:** Preserves Uprising's bundled DXVK v3.x renderer, scopes per-exe DLL overrides (`dinput8`, `d3dcompiler_47`, `vcruntime140`), and enforces borderless windowed + multi-instance settings in `user.cfg` and `options.cfg`<br>• **KDE Plasma / KWin & Electron 43 Fixes:** Redirects non-TTY GUI stdio to `launcher.log` (preventing Electron Unix-socket crashes), enforces Wine X11 (`Graphics=x11`, `PROTON_ENABLE_WAYLAND=0`), and automatically provisions an idempotent `~/.config/kwinrulesrc` rule so HTML `<select>` dropdown menus render in front and accept mouse clicks<br>• **Launcher Self-Update Fix:** Verifies and applies downloaded 32-bit Classic launcher updates that Uprising's own installer can't complete under Wine<br>• **Steam Deck & Newcomer Hardening:** Auto-relaunches inside Konsole/terminal when double-clicked from a file manager, scans `~/Downloads` automatically for ISOs and launcher installers (with `kdialog`/`zenity` GUI file-picker fallback), checks POSIX symlink support (blocking exFAT/FAT32), free disk space, 64-bit/32-bit Vulkan, and all `24/24` retail `.tre` files, discovers Steam `libraryfolders.vdf` Proton installs, remembers existing installs (`~/.config/swg-uprising/install.json`), and includes `--doctor` diagnostics |
| `infinity_2.x.x.py`<br>*(Current: `infinity_2.2.0.py`)* | SteamOS (Steam Deck)<br>& CachyOS / Arch Linux | SWG Infinity | • Automatic OS detection (`pacman` on Arch/CachyOS; immutable-safe `~/.local` user-space provisioning on SteamOS)<br>• 3-disc retail ISO extraction & `.tre` deployment<br>• Provisions DXVK 2.3 (`x32`), `dxvk.conf`, multi-instance `user.cfg`, and WebView2 Fixed Runtime (`131.0.2903.112`)<br>• Unpacks/installs & wraps the official Infinity Launcher with `wineserver` cleanup guarded against active multi-box `SwgClient` instances |

---

## Usage Instructions

### Quick Start (One-Line Terminal Install for SWG Uprising)
Place your 3 retail Star Wars Galaxies ISOs (Discs 1–3) and the SWG Uprising Launcher Setup `.exe` in `~/Downloads`, then run this in Konsole / your terminal (e.g. Steam Deck Desktop Mode):

```bash
mkdir -p ~/Downloads && cd ~/Downloads && curl -fsSLO https://raw.githubusercontent.com/xKambr/SWG-Uprising-Infinity-Linux-Suite/main/uprising.py && chmod +x uprising.py && ./uprising.py
```

Running it from `~/Downloads` alongside your downloaded ISOs and launcher setup `.exe` lets the wizard auto-detect everything so you can just confirm with `Enter`.

### 1. First-Time Setup (Manual / File Manager)
1. **Download Prerequisites:** Place your 3 retail Star Wars Galaxies ISOs (Discs 1–3) and the community launcher setup `.exe` in `~/Downloads` (or alongside the script).
2. **Enable Execution:** Right-click the script file (`uprising.py` or `infinity_2.2.0.py`), select **Properties > Permissions**, and check **Allow executing file as program** (or run `chmod +x <script_name>.py`).
3. **Run the Setup Wizard:**
   - **SWG Uprising (`uprising.py`):** Double-click `uprising.py` in Dolphin/your file manager (it automatically opens Konsole/your terminal), or run `./uprising.py` from a terminal. Follow the 5-step guided setup—detected ISOs and launcher installers in `~/Downloads` can be accepted by pressing `Enter` (or press `Enter` at a path prompt to open a GUI file picker).
   - **SWG Infinity (`infinity_2.2.0.py`):** Open a terminal in the script folder and run `./infinity_2.2.0.py` to configure your prefix (default: `~/Games/SWG-Infinity`), runner (`umu`, `wine`, or `lutris`), retail ISOs, and launcher `.exe`.
4. **Subsequent Launches & Steam Deck Game Mode:**
   - Setup installs a canonical wrapper (`drive_c/SWG/uprising.py` for Uprising) plus `runner_config.json`. Uprising also creates Desktop and Application Menu shortcuts automatically, and re-running `~/Downloads/uprising.py` forwards to your existing install (and auto-upgrades the installed wrapper when newer).
   - **Steam Deck Game Mode:** Right-click the generated **SWG Uprising** shortcut (or `drive_c/SWG/<script>.py`) and choose **Add to Steam** to launch directly from Gaming Mode.

### 2. Command-Line Options

| Flag | Applies To | Description |
| :--- | :--- | :--- |
| `--setup` | Both | Run (or re-run) the interactive prefix, runner, ISO, and launcher setup wizard |
| `--prefix PATH` | Uprising | Override the target Wine prefix path during `--setup` |
| `--launcher {32,64,both}` | Uprising | Launch `32` (Classic) or `64` (64-bit Preview), or install `32`, `64`, or `both` during `--setup` / `--reinstall-launcher` |
| `--runner {wine,umu,lutris}` | Both | Override the configured compatibility runner for the current launch |
| `--play` | Uprising | Bypass the launcher and launch `SWGEmu.exe` / `SwgClient_r.exe` directly |
| `--instances N` | Uprising | Launch `N` borderless SWG client instances directly (implies `--play`, default: `1`) |
| `--delay SECONDS` | Uprising | Delay in seconds between launching multiple client instances (default: `2.0`) |
| `--create-shortcut` | Uprising | Create or refresh Desktop and Application Menu `.desktop` shortcuts and icons |
| `--fix-registry` | Uprising | Re-apply Wine X11/DLL registry overrides and the KDE KWin dropdown popup rule |
| `--extract-isos` | Both | Re-extract the 3 retail SWG ISOs into `drive_c/SWG` |
| `--reinstall-launcher` | Both | Re-unpack or install an updated launcher setup `.exe` |
| `--doctor` | Uprising | Print a `~`-redacted health check (OS, Vulkan 32/64-bit, KWin rule, prefix, `24/24` `.tre` files, launchers, logs) ready to paste in Discord |
| `--version` | Both | Display the current script version |

### 3. Troubleshooting & Known Notes
1. **Launcher Dropdown Menus (XWayland / KDE Plasma):**
   - **SWG Uprising (`uprising.py` v2.4.0):** Resolved automatically on KDE Plasma / KWin (`~/.config/kwinrulesrc` keeps untitled Chromium `<select>` popups above the launcher without stealing focus; mouse clicks select normally, with only a minor few-pixel hover-highlight offset under Wine X11). If a custom desktop environment still stacks `<select>` popups behind the launcher, run `--fix-registry` on KDE or use keyboard arrow keys.
   - **SWG Infinity (`infinity_2.2.0.py`):** Launcher dropdown menus may still render behind the launcher window under XWayland and require keyboard arrow keys to change selections.
2. **Launcher Won't Update (32-bit Classic):**
   - If **Restart Launcher** leaves you on the old version, update to `uprising.py` v2.4.1 or newer by closing the launcher and re-running the one-line install command above. Start the game through `uprising.py` or its shortcut, and don't run the update installer directly.
3. **Discord Support Diagnostics (Uprising):** Run `python3 ~/Games/SWG-Uprising/drive_c/SWG/uprising.py --doctor` (or `./uprising.py --doctor`) to verify all `24/24` retail `.tre` files, 32-bit/64-bit Vulkan drivers, prefix health, and log paths.

---

## Changelog

See [CHANGELOG.md](CHANGELOG.md) for what broke and what was fixed in each version.

---

## Acknowledgments

These scripts were developed and refactored with assistance from **Gemini AI** and **Claude**.
