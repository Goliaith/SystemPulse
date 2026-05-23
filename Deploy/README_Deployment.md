# SystemPulse - Deployment Guide

## Quick Build (Windows)

**Important:** Use the project's virtual environment if possible (recommended). Avoid the Microsoft Store Python version.

1. Open a terminal in this `Deploy/` folder.
2. Run:
   ```powershell
   .\build_windows.bat
   ```
3. If successful, the executable will be in `dist\SystemPulse\SystemPulse.exe`.

## Manual PyInstaller Build

```bash
pip install -r requirements.txt pyinstaller
pyinstaller SystemPulse.spec --clean --noconfirm
```

## Creating an Installer

1. Install [Inno Setup](https://jrsoftware.org/isinfo.php)
2. Open `installer.iss` in Inno Setup Compiler
3. Compile

The installer will be generated in `Output/SystemPulse_Setup.exe`

## Recommended PyInstaller Flags (for reference)

```bash
pyinstaller --onefile --windowed --icon=icon.ico --name "SystemPulse" main.py
```

## Linux Build

```bash
cd Deploy
chmod +x build_linux.sh
./build_linux.sh
```

Note:
- Some features (Startup Programs, Power & Battery, detailed WMI System Info, LibreHardwareMonitor temperatures) are Windows-only.
- The application will still launch and run the Performance, Tasks, Network, and basic System Info sections on Linux.
- For a polished Linux experience, consider packaging as an AppImage or .deb using tools like `linuxdeploy` or `appimage-builder`.

## Size Optimization Tips

- Use `--onefile` (already recommended)
- Remove unused Qt plugins after first build
- Use UPX (enabled in the .spec file)
- Consider using `nuitka` for even smaller binaries in the future

## Distribution Checklist

- [ ] Test the .exe on a clean Windows machine (no Python installed)
- [ ] Verify system tray icon works
- [ ] Test real-time updates for 10+ minutes
- [ ] Check temperature detection on target hardware
- [ ] Add a proper `icon.ico` (256x256 recommended)
- [ ] Sign the executable (recommended for distribution)
- [ ] Test the Inno Setup installer
- [ ] Create a GitHub Release with the installer attached

## Notes

- The app is designed to be lightweight.
- Temperature readings use WMI on Windows and may not work on all hardware.
- For best results, run the packaged version (not from source) when testing.