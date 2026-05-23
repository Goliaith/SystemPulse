# SystemPulse

**Lightweight, modern system monitor** built with PyQt6.

> **Development Note**  
> I built this entire project through conversations with Grok, using Grok Build and extended Supergrok chat sessions. I have little to no coding experience, but I was honestly blown away by how good the final app turned out. I kept being impressed by how polished and capable the whole thing became.

Real-time performance dashboard with CPU, RAM, Disk I/O, Network, GPU, temperatures, and more — plus powerful tabs for Tasks, Startup programs (Windows), Network connections, Power & Battery (Windows), and deep System Information.

Designed to stay small, fast, and respectful of your system while giving you the information you actually need.

## Platform Support

- **Windows 10 / 11**: Full feature set (recommended)
- **Linux**: Core monitoring + Tasks + Network + basic System Info work. Windows-only features (Startup Programs, Power & Battery, detailed WMI sensors) are gracefully disabled.
- macOS: Not officially supported yet (may work with limitations)

---

## Features

### Performance Dashboard (always visible)
- Live updating cards for CPU (per-core), Memory, Disk I/O speeds + totals, Network, GPU (usage/temp when available)
- Mini sparkline trend graphs on every metric
- Color-coded progress bars and warning states
- Temperature sensors (ACPI + LibreHardwareMonitor/OpenHardwareMonitor)
- Other drives usage section

### Tasks Tab
- Fast-loading process table (interesting processes only on first load)
- Live refresh toggle
- Search/filter
- Kill selected process (with confirmation)
- Detailed process view on double-click

### Startup Programs Tab
- Scans Registry Run keys (including Wow6432Node + Policies), Startup folders, and Task Scheduler
- Enable / Disable / Permanently Delete entries
- Status indicators and last-run times for scheduled tasks

### Network Tab
- Active TCP/UDP connections with process names
- Searchable and refreshable

### Power & Battery Tab
- Battery status, power source, estimated runtime
- Power plans, battery report data, sleep/hibernation settings (via powercfg + WMI)

### System Info Tab
- Detailed hardware and OS information via WMI

### Other Polish
- 3 beautiful themes (Dark, Blue, Warm) with live switching
- System tray + minimize-to-tray
- Notifications when thresholds are crossed (CPU, RAM, GPU, Temperature)
- Persistent history (SQLite) with mini-graphs in detail popups
- Pause updates when minimized (very low CPU when hidden)
- Always-on-top option
- Resizable window with grip
- Remembers window position, last tab, and all settings

---

## Requirements

- Windows 10/11 (primary target)
- Python 3.10+
- PyQt6, psutil, wmi, pywin32 (see `Deploy/requirements.txt`)

**For best GPU and temperature data** (highly recommended):
- Install and run **[LibreHardwareMonitor](https://github.com/LibreHardwareMonitor/LibreHardwareMonitor)** (or the older OpenHardwareMonitor)
- The app will automatically pick up its sensors via WMI

---

## Running from Source

```powershell
cd GUI_Apps\SystemPulse

# Recommended: use the existing venv or create one
# python -m venv venv
# .\venv\Scripts\activate

pip install -r Deploy\requirements.txt

python main.py
# or for diagnostics:
python main.py --debug
```

Command line flags:
- `--debug` / `-d` : Extra console diagnostics + forces window visible
- `--minimized` / `-m` : Start hidden to tray
- `--show` / `-s` : Force show window

---

## Downloads

Pre-built binaries are available on the [Releases](https://github.com/yourusername/SystemPulse/releases) page:

- **Windows**: `SystemPulse_Setup.exe` (recommended) or portable `.exe`
- **Linux**: Basic AppImage / binary (experimental)

---

## Building from Source

### Windows

```powershell
cd GUI_Apps\SystemPulse

# Install dependencies
pip install -r Deploy\requirements.txt

# Run from source
python main.py --debug
```

To build a standalone executable:

```powershell
cd Deploy
.\build_windows.bat
```

The executable will be in `dist\SystemPulse\`.

### Linux

```bash
cd GUI_Apps/SystemPulse

pip install -r Deploy/requirements.txt
python main.py
```

Build:

```bash
cd Deploy
chmod +x build_linux.sh
./build_linux.sh
```

**Note:** Some features (Startup Programs, Power & Battery, full WMI System Info) are Windows-only and are hidden on Linux.

---

## Contributing

Contributions are welcome!

1. Fork the repo
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Commit your changes
4. Push to the branch
5. Open a Pull Request

Please run the app with `--debug` when reporting issues.

See [Deploy/README_Deployment.md](Deploy/README_Deployment.md) if you want to help with packaging.

---

## License

This project is licensed under the MIT License — see the [LICENSE](LICENSE) file for details.

---

## Acknowledgments

- Built with [PyQt6](https://www.riverbankcomputing.com/software/pyqt/)
- Hardware monitoring via [LibreHardwareMonitor](https://github.com/LibreHardwareMonitor/LibreHardwareMonitor)
- Inspired by the need for a lightweight, no-nonsense system monitor on Windows

---

## Screenshots

### Performance Dashboard
![Performance Dashboard](screenshots/performance_dashboard.png)

The main view shows live-updating metric cards with values, progress bars, and mini trend graphs.

### Tasks Tab
![Tasks Tab](screenshots/tasks_tab.png)

View and manage running processes with filtering and live refresh.

### Network Tab
![Network Tab](screenshots/network_tab.png)

Active TCP/UDP connections with process names and search.

### Startup Programs (Windows only)
![Startup Programs](screenshots/startup_tab.png)

Manage programs that start with Windows, including Registry and Task Scheduler entries.

### Power & Battery (Windows only)
![Power & Battery](screenshots/power_tab.png)

Battery status, power source, estimated runtime, power plans, and system power settings.

### System Information
![System Information](screenshots/system_info.png)

Detailed hardware and OS information collected via WMI.

### Settings Dialog
![Settings Dialog](screenshots/setting_dialogue.png)

Configure visibility, update rate, notifications, theme, and more.

### Themes
SystemPulse supports three clean themes that update live:

- **Dark** (default)
- **Blue**
- **Warm**

> **Screenshots wanted!**  
> If you take nice screenshots of any screen (especially different themes or Linux), feel free to contribute them.  
> See [screenshots/README.md](screenshots/README.md) — we now prefer each screenshot to have a short descriptive caption underneath.

---

## Architecture Notes

- Heavy work (process scanning, WMI, etc.) is done in background threads or deferred until the tab is first visited.
- History is stored in `%APPDATA%\SystemPulse\history.db` (auto-pruned after ~10 days).
- The monitoring layer has a new plugin architecture (`core/monitor_plugin.py`) that is partially implemented.
- Single-instance guard and advanced startup features require pywin32.

---

## Project Context

This application was created as part of the **MaxFreePowerPack / GUIMaster** agent system inside `MyGrokProject`.

It serves as a real-world example of a production-grade PyQt6 desktop application that the agent system can generate, test, package, and iterate on.

---

## Contributing / Roadmap Ideas

See the review notes in the development chat for current technical debt and improvement ideas (debug cleanup, plugin migration, packaging size, etc.).

---

**Made with ❤️ for fast, useful system insight on Windows.**