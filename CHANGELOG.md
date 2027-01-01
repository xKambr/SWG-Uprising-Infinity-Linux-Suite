# Changelog

Notable changes to `uprising.py` (SWG Uprising): what broke, what was fixed and
what was added. Newest first.

## [2.4.1] - 2026-12-31

### Fixed

- **Uprising Launcher updates never applied.** Clicking "Restart Launcher" closed
  the launcher and it stayed on the old version (seen on 0.7.46, alongside
  `MANIFEST_WRONG_LAA_PAIRING`). The likely cause is that Uprising's installer
  asks PowerShell whether the launcher is still running, and Wine's PowerShell is
  only a stub. `uprising.py` now verifies the downloaded installer's checksum,
  unpacks it over the 32-bit Classic launcher and reopens it. The 64-bit Preview
  launcher is not covered.
- The 7-Zip download that setup falls back on no longer existed (404), so setup
  failed where 7-Zip wasn't already installed. It now comes from 7-Zip's GitHub
  releases.

## [2.4.0] - 2026-12-16

### Added

- Steam Deck / newcomer hardening & cross-distro support:
  * Auto-relaunch inside Konsole/terminal emulator when double-clicked
    from a file manager without a TTY, plus `kdialog`/`zenity` GUI error
    dialogs and optional GUI file picker for ISOs and launcher installers.
  * Persistent install pointer (`~/.config/swg-uprising/install.json`) and
    default-prefix auto-discovery so re-running `~/Downloads/uprising.py`
    launches the existing install (and auto-upgrades the installed wrapper
    when newer) instead of re-starting `--setup`.
  * Pre-flight checks during `--setup` (POSIX symlink check rejecting
    exFAT/FAT32, free disk space warning, 64-bit/32-bit Vulkan check),
    step `[1/5]`..`[5/5]` progress, and full 24-file retail `.tre` audit.
  * `--doctor` CLI flag for safe, `~`-redacted diagnostic output ready to
    paste in Discord support channels.
  * Automatic scanning of `~/Downloads` and `~/Desktop` for SWG ISOs and
    Uprising Launcher setup `.exe` files, Steam `libraryfolders.vdf` Proton
    discovery (`Proton - Experimental`, etc.), download progress + retries,
    verified `wineboot -u` prefix creation, and portable `7zz`/`unshield`/
    Wine fallbacks on non-Arch x86_64 distros.

### Fixed

- Replaced silent `pacman -S --noconfirm` with interactive user-confirmed
  `sudo pacman -Syu --needed` (or user-local portable fallback), and fixed
  `ensure_unshield()` downloading `openssl-1.1` before checking existing
  `unshield` binaries.
- Fixed `detect_default_proton_path()` potentially picking non-Proton tool
  folders (such as `Proton Voice Files`) by requiring a `proton` launcher.

## [2.3.1] - 2026-12-16

### Fixed

- Fixed Uprising Launcher HTML `<select>` dropdown popup menus rendering
  behind the launcher window or dismissing without selecting on mouse click
  under KDE Plasma / KWin (Wayland/XWayland and X11). Added automatic,
  idempotent `~/.config/kwinrulesrc` provisioning (`ensure_kwin_popup_rule`)
  matching untitled launcher popup windows (`above=true` on open + forced
  `acceptfocus=false`) with automatic KWin D-Bus `reconfigure`.

## [2.3.0] - 2026-12-15

### Added

- Side-by-side launcher choice during `--setup` and `--reinstall-launcher`:
  install 64-bit Preview, 32-bit Classic, or both in the same prefix, plus
  `--launcher {32,64,both}` CLI selection and dedicated dual `.desktop`
  shortcuts when both launchers are installed.
- App-scoped `SwgClient_r.exe` DLL overrides (`d3dcompiler_47=native,builtin`,
  `vcruntime140=native,builtin`, `dinput8=builtin,native`) so Wine loads the
  64-bit client's bundled DLLs instead of `PE-Wine` builtins.

### Fixed

- Fixed 64-bit Preview client discovery and `user.cfg`/`options.cfg` sync for
  `AppData/Local/Uprising-NGE-Preview/Uprising/Client-NGE-x64/SwgClient_r.exe`
  (raised `os.walk` depth cap from 6 to 8 and bridged `Uprising-NGE-Preview`
  in `ensure_profile_bridge()`).
- Fixed `find_uprising_launcher()` timestamp (`st_mtime`) collision so a
  classic `Uprising Launcher.exe` never hijacks `64 Bit Uprising Client.exe`
  (or vice versa) when both exist in the same prefix.

## [2.2.0] - 2026-12-14

### Fixed

- Stopped sabotaging Uprising Launcher's built-in DXVK v3.x:
  * Removed DXVK 2.3 (`x32`) download and DLL copying, which triggered
    `RENDERER_DLL_UNRECOGNIZED` in both Uprising Launcher and the 64-bit
    Preview client.
  * Removed invalid `dxvk.conf` keys (`d3d9.forceWindowedMode`,
    `d3d9.disableModeSwitch`) and cleaned up legacy invalid `dxvk.conf`.
- Full support for `64 Bit Uprising Client.exe` (Preview) alongside classic:
  * Added `64 Bit Uprising Client.exe` to `VALID_LAUNCHER_NAMES`, handled
    `AppData/Local/Uprising/Client-NGE-x64/SwgClient_r.exe`, cleaned
    `Singleton*` locks across `Uprising NGE Preview` / Test Center / Dev
    `userData` folders, and separated its install directory so `app.asar`
    never overwrites classic `Uprising Launcher`.
- Scoped `dinput8` & CachyOS Wayland/X11 fixes:
  * Kept `dinput8=native,builtin` scoped strictly to `SWGEmu.exe` (required
    by Uprising's Phase-B proxy DLL) while setting `builtin,native`
    globally so Electron and 64-bit `SwgClient_r.exe` stay clean.
  * Enforced `PROTON_ENABLE_WAYLAND=0`, `HKCU\Software\Wine\Drivers`
    `Graphics=x11`, and added `--disable-gpu-sandbox` and
    `--disable-direct-composition` for Electron 43 / Chromium 150.
  * Consolidated registry updates into a single batched `regedit /s` import.
- CachyOS packages, `umu-run`, multi-box, and shortcut fixes:
  * Replaced deprecated `p7zip` with `7zip`, deferred `unshield` to ISO
    extraction, stopped installing `wine-gecko`/`wine-mono` (conflicting
    with `wine-cachyos`), added `/opt/wine-cachyos/bin/wine` detection,
    SLR-preferring Proton selection (`proton-cachyos-slr`), automatic
    `UMU_NO_RUNTIME=1` for native `proton-cachyos`, and deferred Wine
    installation until `runner_type == "wine"`.
  * Fixed `--runner` overrides mutating `runner_config.json` or breaking
    existing `drive_c` layout, fixed `umu` multi-box delay using `ping`
    instead of `timeout /t` (which failed with `DEVNULL` stdin), fixed
    `find_or_prompt_iso` matching digits inside years (`2003`), added
    `python3` + `gio metadata::trusted` to `.desktop` shortcuts pointing
    to the installed wrapper in `client_dir`, and added DIB `.rsrc/ICON`
    fallback to `extract_launcher_icon()`.

## [2.1.2] - 2026-12-02

### Fixed

- Fixed Electron `Uncaught Exception: Error: open EISDIR` in `new Socket`
  (`createWritableStdioStream`) when launching via `.desktop` shortcuts
  (`Terminal=false`). KDE/systemd attaches GUI process stdout/stderr to a
  Unix domain socket, which Wine exposes as a pipe handle that crashes
  Node's stderr bootstrap. Added `open_safe_stdio()` to redirect non-TTY
  child stdio to a regular log file (`launcher.log`) or `/dev/null`.

## [2.1.1] - 2026-12-02

### Added

- Automatic `.desktop` shortcut creation in `~/.local/share/applications/`
  and `~/Desktop/` during `--setup` and via the `--create-shortcut` flag.
- Pure-Python PE resource icon extractor (`extract_launcher_icon`) that
  pulls the highest-resolution embedded PNG icon directly from
  `Uprising Launcher.exe` into `~/.local/share/icons/swg-uprising.png`
  (with fallback to bundled `.png`/`.ico` assets) and binds it to the
  generated `.desktop` shortcut.

## [2.1.0] - 2026-12-02

### Changed

- Refactored full codebase into modular, single-responsibility sections with
  strict type annotations, centralized CLI argument parsing, and unified
  client/launcher discovery.
- Kept `wine` as the default compatibility layer (`RunnerConfig.runner_type`
  and initial setup wizard) so multi-box `SWGEmu.exe` instances share a
  single `wineserver` natively without container locking.
- Replaced Tauri/WebView2 runtime provisioning with Electron Chromium CLI
  flags (`ELECTRON_CLI_FLAGS`) matching the official Uprising Launcher.

### Fixed

- Enforced `windowed=1` and `borderlessWindow=1` alongside
  `allowMultipleInstances=true` in `user.cfg` across both `C:/SWG` and
  `AppData/Local/Uprising/Client`.
- Propagated DXVK 2.3 (`d3d9.dll`, `dxgi.dll`, `dxvk.conf`) into the
  Uprising Launcher's `Client` folder and added loop-safe profile bridging.

### Added

- `--play`, `--instances N`, `--delay`, `--prefix`, and `--fix-registry`.

## [2.0.1] - 2026-12-02

### Changed

- Reverted to 2.0.0 baseline architecture and set `wine` as default runner.

## [2.0.0] - 2026-12-01

### Added

- `__version__`, `--version` flag, `RunnerConfig` dataclass, and `pathlib`
  migration.
