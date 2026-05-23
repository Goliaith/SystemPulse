"""
Network Connections Tab

Contains the creation and supporting logic for the Network tab.
"""

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLineEdit, 
    QPushButton, QTableWidget, QTableWidgetItem, QHeaderView, QLabel
)
from PyQt6.QtCore import QTimer, Qt


def create_network_tab(window):
    """Network Connections tab with search/filter support."""

    # === Attach method shims FIRST so early signal connections work ===
    window._filter_network_connections = lambda: _filter_network_connections(window)
    window._refresh_network_connections = lambda: _refresh_network_connections(window)

    tab = QWidget()
    layout = QVBoxLayout(tab)
    layout.setContentsMargins(16, 16, 16, 16)
    layout.setSpacing(10)

    # Header
    header = QLabel("Active Network Connections")
    header.setStyleSheet("font-size: 16px; font-weight: 600;")
    layout.addWidget(header)

    # Search / Filter bar
    filter_layout = QHBoxLayout()
    filter_layout.setSpacing(8)

    window.network_search = QLineEdit()
    window.network_search.setPlaceholderText("Search by PID, address, status, or type...")
    window.network_search.textChanged.connect(window._filter_network_connections)
    filter_layout.addWidget(window.network_search, 1)

    refresh_btn = QPushButton("Refresh")
    refresh_btn.clicked.connect(window._refresh_network_connections)
    filter_layout.addWidget(refresh_btn)

    layout.addLayout(filter_layout)

    # Table
    window.network_table = QTableWidget()
    window.network_table.setColumnCount(6)
    window.network_table.setHorizontalHeaderLabels(["PID", "Process", "Local Address", "Remote Address", "Status", "Type"])
    window.network_table.horizontalHeader().setStretchLastSection(True)
    window.network_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
    window.network_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
    window.network_table.setAlternatingRowColors(True)
    layout.addWidget(window.network_table, 1)

    # Store raw data for filtering
    window._all_network_connections = []

    return tab


def _get_process_name(window, pid):
    """Safely get the process executable name."""
    if not pid or pid == 0:
        return "System"
    try:
        import psutil
        proc = psutil.Process(pid)
        return proc.name()
    except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
        return "Unknown"
    except Exception:
        return "Unknown"


def _get_process_description(window, name):
    """Return a friendly description for common processes."""
    if not name or name in ("System", "Unknown"):
        return ""

    name_lower = name.lower()

    descriptions = {
        "chrome.exe": "Google Chrome",
        "msedge.exe": "Microsoft Edge",
        "firefox.exe": "Mozilla Firefox",
        "opera.exe": "Opera Browser",
        "brave.exe": "Brave Browser",
        "vivaldi.exe": "Vivaldi Browser",
        "svchost.exe": "Windows Service Host",
        "explorer.exe": "Windows Explorer",
        "discord.exe": "Discord",
        "teams.exe": "Microsoft Teams",
        "onedrive.exe": "OneDrive",
        "spotify.exe": "Spotify",
        "steam.exe": "Steam",
        "outlook.exe": "Microsoft Outlook",
        "winword.exe": "Microsoft Word",
        "excel.exe": "Microsoft Excel",
        "powerpnt.exe": "Microsoft PowerPoint",
        "notepad.exe": "Notepad",
        "cmd.exe": "Command Prompt",
        "powershell.exe": "PowerShell",
        "python.exe": "Python",
        "code.exe": "Visual Studio Code",
        "zoom.exe": "Zoom",
        "slack.exe": "Slack",
        "skype.exe": "Skype",
        "dropbox.exe": "Dropbox",
        "googledrivesync.exe": "Google Drive",
        "nvidia web helper.exe": "NVIDIA Web Helper",
        "nvidia container.exe": "NVIDIA Container",
        "com.docker.backend.exe": "Docker Desktop",
        "docker.exe": "Docker",
        "system": "Windows System Process",
        "smss.exe": "Session Manager",
        "csrss.exe": "Client/Server Runtime",
        "wininit.exe": "Windows Initialization",
        "services.exe": "Service Control Manager",
        "lsass.exe": "Local Security Authority",
    }

    for key, desc in descriptions.items():
        if key in name_lower:
            return desc

    return ""


def _refresh_network_connections(window):
    import psutil
    window._all_network_connections = []

    try:
        for conn in psutil.net_connections(kind='inet'):
            laddr = f"{conn.laddr.ip}:{conn.laddr.port}" if conn.laddr else ""
            raddr = f"{conn.raddr.ip}:{conn.raddr.port}" if conn.raddr else ""
            conn_type = "TCP" if conn.type == 1 else "UDP"

            pid = conn.pid or 0
            proc_name = _get_process_name(window, pid)
            description = _get_process_description(window, proc_name)

            if description:
                process_display = f"{proc_name} ({description})"
            else:
                process_display = proc_name

            window._all_network_connections.append({
                "pid": str(pid),
                "process": process_display,
                "local": laddr,
                "remote": raddr,
                "status": conn.status,
                "type": conn_type,
            })
    except Exception as e:
        window._all_network_connections = [{
            "pid": "Error",
            "process": str(e),
            "local": "",
            "remote": "",
            "status": "",
            "type": "",
        }]

    # Apply current filter
    _filter_network_connections(window)


def _filter_network_connections(window):
    """Filter the network table based on the search text."""
    search_text = window.network_search.text().lower().strip() if hasattr(window, 'network_search') else ""

    window.network_table.setRowCount(0)

    for conn in window._all_network_connections:
        if search_text:
            combined = " ".join([
                conn["pid"],
                conn["process"],
                conn["local"],
                conn["remote"],
                conn["status"],
                conn["type"]
            ]).lower()

            if search_text not in combined:
                continue

        row = window.network_table.rowCount()
        window.network_table.insertRow(row)

        window.network_table.setItem(row, 0, QTableWidgetItem(conn["pid"]))
        window.network_table.setItem(row, 1, QTableWidgetItem(conn["process"]))
        window.network_table.setItem(row, 2, QTableWidgetItem(conn["local"]))
        window.network_table.setItem(row, 3, QTableWidgetItem(conn["remote"]))
        window.network_table.setItem(row, 4, QTableWidgetItem(conn["status"]))
        window.network_table.setItem(row, 5, QTableWidgetItem(conn["type"]))


def initialize_network_tab(window):
    """Lazily build the real Network tab and replace placeholder."""
    if getattr(window, '_network_tab_initialized', False):
        return
    real_tab = create_network_tab(window)
    # Find current index of the placeholder (safer than hardcoding)
    for i in range(window.main_tabs.count()):
        if window.main_tabs.tabText(i) == "Network":
            window.main_tabs.blockSignals(True)
            window.main_tabs.removeTab(i)
            window.main_tabs.insertTab(i, real_tab, "Network")
            window.main_tabs.blockSignals(False)

            window.main_tabs.setCurrentIndex(i)
            break
    window._network_tab_initialized = True
    QTimer.singleShot(10, lambda: _refresh_network_connections(window))
