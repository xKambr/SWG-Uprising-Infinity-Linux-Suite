# Star Wars Galaxies (SWG) Linux & Handheld Launchers

Unified, all-in-one Python installer and official launcher wrappers for **SWG Uprising** and **SWG Infinity** (currently **v2.0.1**). Both scripts automatically detect **SteamOS (Steam Deck)** and **CachyOS / Arch Linux** environments to provision dependencies, extract retail `.tre` archives from the 3-disc ISOs, configure DXVK/Wine overrides, and launch the official community launchers via `umu-run` (Proton), Wine, or Lutris.

---

## Script Directory & Overview

| Script Name | Target Platforms | Community / Server | Key Features & Implementation |
| :--- | :--- | :--- | :--- |
| `uprising_2.x.x.py`<br>*(Current: `uprising_2.0.1.py`)* | SteamOS (Steam Deck)<br>& CachyOS / Arch Linux | SWG Uprising | • Automatic OS detection: installs native packages via `pacman` on Arch/CachyOS or deploys portable Wine 9.0, `7zz`, `unshield`, and `openssl-1.1` to `~/.local` on immutable SteamOS<br>• 3-disc retail ISO extraction & `.tre` deployment<br>• Provisions DXVK 2.3 (`x32`), `dxvk.conf`, and multi-instance `user.cfg`<br>• Unpacks/installs & wraps the official Uprising Launcher with Tauri/WebView2 software compositing flags, X11 popup z-order handling (`Managed = N`), and clean `wineserver` teardown |
| `infinity_2.x.x.py`<br>*(Current: `infinity_2.0.1.py`)* | SteamOS (Steam Deck)<br>& CachyOS / Arch Linux | SWG Infinity | • Automatic OS detection (`pacman` on Arch/CachyOS; immutable-safe `~/.local` user-space provisioning on SteamOS)<br>• 3-disc retail ISO extraction & `.tre` deployment<br>• Provisions DXVK 2.3 (`x32`), `dxvk.conf`, multi-instance `user.cfg`, and WebView2 Fixed Runtime (`131.0.2903.112`)<br>• Unpacks/installs & wraps the official Infinity Launcher with `wineserver` cleanup guarded against active multi-box `SwgClient` instances |

---

## Usage Instructions

### 1. First-Time Setup
1. **Enable Execution:** Right-click the script file (`uprising_2.x.x.py` or `infinity_2.x.x.py`), select **Properties > Permissions**, and check **Allow executing file as program** (or run `chmod +x <script_name>.py`).
2. **Open Terminal:** Right-click inside the folder containing the script and select **Open in Terminal**.
3. **Run the Setup Wizard:** Execute `./<script_name>.py` and follow the prompts to set your Wine prefix path (default: `~/Games/SWG-Uprising` or `~/Games/SWG-Infinity`), select your runner (`umu`, `wine`, or `lutris`), extract your 3 retail SWG ISOs, and point to the downloaded community launcher installer (`.exe`).
4. **Subsequent Launches:** Once initialized, the script copies itself and `runner_config.json` into `drive_c/SWG/`. Run it directly from there (or add it as a Non-Steam Game in Steam) to launch straight into the official launcher.

### 2. Command-Line Options

| Flag | Description |
| :--- | :--- |
| `--setup` | Re-run the interactive prefix, runner, ISO, and launcher setup wizard |
| `--runner {umu,wine,lutris}` | Override the configured compatibility runner for the current launch |
| `--extract-isos` | Re-extract retail SWG ISOs into `drive_c/SWG` |
| `--reinstall-launcher` | Re-unpack or run the installer for an updated launcher setup `.exe` |
| `--version` | Display the current script version |


### 3. Known Issues
1. Launcher drop-down menus require use of arrow keys as the menus are drawn behind the launcher window currently.
---

## Acknowledgments

These scripts were developed and refactored with assistance from **Gemini AI**.
