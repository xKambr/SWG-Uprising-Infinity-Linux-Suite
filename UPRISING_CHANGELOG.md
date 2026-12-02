# Changelog — SWG Uprising Launcher Wrapper

All notable changes to the SWG Uprising Linux/SteamOS installer and launcher wrapper (`uprising_2.py`) are documented in this file.

## [2.0.1] - 2026-12-01

### Fixed
- **Dropdown Menu Z-Order (`<select>` Popups):** Configured `HKCU\Software\Wine\X11 Driver\Managed = N` and cleared per-app virtual desktop overrides so WebView2 dropdown menus (such as Category and Profession selectors in the Skill Planner) render above the native borderless launcher window instead of behind it.
- **WebView2 Shutdown Hang & Ghost Windows:** Added `--disable-dev-shm-usage`, `--disable-background-networking`, and `--disable-component-update` to `WEBVIEW2_BROWSER_ARGS`, and implemented automatic `wineserver -k` cleanup upon launcher exit so lingering `msedgewebview2.exe` worker processes cannot hang or leave frozen X11 frames on KWin.

## [2.0.0] - 2026-12-01

### Added
- **Version Tracking:** Added `__version__` metadata, CLI `--version` flag, and an embedded version history block at the top of the script.
- **Typed Configuration (`RunnerConfig`):** Introduced a `RunnerConfig` dataclass to handle JSON serialization, safe defaults, and automatic `drive_c` / `pfx` path resolution.
- **Optional WebView2 Provisioning Flag:** Added `--provision-webview2` CLI flag to explicitly download and configure the standalone WebView2 Fixed Runtime when required.

### Changed
- **Pathlib & Safe Temp Directories:** Migrated filesystem operations from `os.path` / `glob` to `pathlib.Path` and replaced hardcoded `/tmp/...` paths with context-managed `tempfile.TemporaryDirectory()`.
- **Unified Runner Execution:** Consolidated duplicated `umu-run` and `wine` environment setup and command execution into `build_runner_env()` and `run_in_prefix()`.
- **Safer Archive Extraction:** Eliminated `shell=True` pipe chains when decompressing Arch `.pkg.tar.zst` dependencies (`openssl-1.1`, `unshield`) on SteamOS.
- **Dynamic Self-Copy:** Initial setup now copies the active script into `C:\SWG` dynamically using `Path(__file__).name` rather than hardcoding the filename.

## [1.0.0] - Legacy Baseline

### Added
- Initial CachyOS and SteamOS installer and launcher wrapper for SWG Uprising.
- Automated 3-disc retail SWG ISO extraction (`7z` + `unshield`) and `.tre` deployment into `C:\SWG`.
- Automated provisioning of DXVK 2.3 (x32), `dxvk.conf`, `user.cfg`, and Wine registry DLL overrides (`dinput8`, `d3d9`, and `msedgewebview2.exe` overrides).
- Multi-backend launch support for `umu-run` (Proton), `wine`, and `lutris` with Tauri/WebView2 software compositing flags.