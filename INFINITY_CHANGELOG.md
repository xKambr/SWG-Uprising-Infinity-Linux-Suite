# Changelog — SWG Infinity Launcher Wrapper

All notable changes to the SWG Infinity Linux/SteamOS installer and launcher wrapper (`infinity_2.py`) are documented in this file.

## [2.0.1] - 2026-12-01

### Fixed
- **WebView2 Shutdown Hang:** Hardened `WEBVIEW2_BROWSER_ARGS` with `--disable-dev-shm-usage`, `--disable-background-networking`, and `--disable-component-update` to prevent Chromium worker threads from stalling during Wine IPC teardown when closing the launcher.
- **Orphaned `wineserver` Process Cleanup (Multi-Box Safe):** Added `cleanup_prefix_wineserver()` on launcher exit to terminate hung `msedgewebview2.exe` processes immediately, guarded by a `SwgClient` process check so active multi-box game instances are never interrupted.

## [2.0.0] - 2026-12-01

### Added
- **Version Tracking:** Added `__version__ = "2.0.0"` metadata, CLI `--version` flag, and an embedded version history block at the top of the script.

## [1.0.0] - Legacy Baseline

### Added
- Initial CachyOS and SteamOS installer and launcher wrapper for SWG Infinity.
- Automated 3-disc retail SWG ISO extraction (`7z` + `unshield`) and `.tre` deployment into `C:\SWG`.
- Automated provisioning of DXVK 2.3 (x32), `dxvk.conf`, `user.cfg` (`allowMultipleInstances=true`), standalone WebView2 Fixed Runtime (`131.0.2903.112`), and Wine registry DLL overrides.
- Direct archive unpacking (`app-64.7z` / `app-32.7z`) or installer execution for the Infinity Launcher.
- Multi-backend launch support for `umu-run` (Proton), `wine`, and `lutris` with WebView2 software compositing arguments.