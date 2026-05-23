"""
Startup Programs Tab (initial extraction)

This file currently only contains the tab creation and lazy initialization.
The heavy scanning and action logic remains in main.py for this micro-step.
"""

from PyQt6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QTableWidget, QTableWidgetItem, QHeaderView, QLabel, QCheckBox
from PyQt6.QtCore import QTimer, Qt


def create_startup_tab(window):
    """Creates the Startup programs management tab."""

    # Attach all shims early
    window._refresh_startup_list = lambda: _refresh_startup_list(window)
    window._scan_startup_items = lambda: _scan_startup_items(window)
    window._disable_selected_startup = lambda: _disable_selected_startup(window)
    window._enable_selected_startup = lambda: _enable_selected_startup(window)
    window._remove_selected_startup = lambda: _remove_selected_startup(window)
    window._get_disabled_registry_items = lambda: _get_disabled_registry_items(window)
    window._save_disabled_registry_items = lambda items: _save_disabled_registry_items(window, items)

    tab = QWidget()
    layout = QVBoxLayout(tab)
    layout.setContentsMargins(16, 16, 16, 16)
    layout.setSpacing(10)

    # Warning label (theme-aware)
    warning = QLabel("⚠️ Disabling startup entries prevents them from running at login. "
                     "Use with care — some programs are important for security or functionality.")
    warning.setObjectName("warning")
    warning.setWordWrap(True)
    layout.addWidget(warning)

    # Apply current theme warning colors if available
    if hasattr(window, "current_theme_name"):
        from themes import get_theme
        th = get_theme(window.current_theme_name)
        warning.setStyleSheet(f"""
            QLabel {{
                color: {th['warning_text']};
                background-color: {th['warning_bg']};
                font-size: 12px;
                padding: 8px 12px;
                border-radius: 6px;
                border: 1px solid {th['warning_text']};
            }}
        """)
    else:
        warning.setStyleSheet("font-size: 12px; padding: 8px 12px; border-radius: 6px;")

    # Controls
    controls = QHBoxLayout()
    refresh_btn = QPushButton("Refresh")
    refresh_btn.clicked.connect(window._refresh_startup_list)
    controls.addWidget(refresh_btn)

    window.show_all_tasks_checkbox = QCheckBox("Show all Task Scheduler tasks")
    window.show_all_tasks_checkbox.setToolTip("When enabled, shows every scheduled task, not just those that run at login.")
    window.show_all_tasks_checkbox.stateChanged.connect(window._refresh_startup_list)
    controls.addWidget(window.show_all_tasks_checkbox)
    controls.addStretch()
    layout.addLayout(controls)

    # Main table
    window.startup_table = QTableWidget()
    window.startup_table.setColumnCount(5)
    window.startup_table.setHorizontalHeaderLabels(["Name", "Command", "Location", "Status", "Last Run"])
    
    header = window.startup_table.horizontalHeader()
    header.setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
    header.setStretchLastSection(True)
    window.startup_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
    window.startup_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
    window.startup_table.setAlternatingRowColors(True)
    window.startup_table.setSortingEnabled(True)
    layout.addWidget(window.startup_table, 1)

    # Action buttons
    action_layout = QHBoxLayout()
    disable_btn = QPushButton("Disable Selected")
    disable_btn.clicked.connect(window._disable_selected_startup)
    enable_btn = QPushButton("Enable Selected")
    enable_btn.clicked.connect(window._enable_selected_startup)
    delete_btn = QPushButton("Delete Permanently")
    delete_btn.clicked.connect(window._remove_selected_startup)

    action_layout.addWidget(disable_btn)
    action_layout.addWidget(enable_btn)
    action_layout.addWidget(delete_btn)
    action_layout.addStretch()
    layout.addLayout(action_layout)

    return tab


def initialize_startup_tab(window):
    """Lazily build the real Startup tab and replace placeholder."""
    if getattr(window, '_startup_tab_initialized', False):
        return
    real_tab = create_startup_tab(window)
    for i in range(window.main_tabs.count()):
        if window.main_tabs.tabText(i) == "Startup":
            window.main_tabs.blockSignals(True)
            window.main_tabs.removeTab(i)
            window.main_tabs.insertTab(i, real_tab, "Startup")
            window.main_tabs.blockSignals(False)

            window.main_tabs.setCurrentIndex(i)
            break
    window._startup_tab_initialized = True
    QTimer.singleShot(10, window._refresh_startup_list)


# =============================================================================
# Startup Tab - Supporting Logic (moved from main.py)
# =============================================================================

def _get_disabled_registry_items(window):
    import json
    raw = window.qsettings.value("disabled_registry_startup", "[]")
    try:
        return json.loads(raw)
    except Exception:
        return []


def _save_disabled_registry_items(window, items):
    import json
    window.qsettings.setValue("disabled_registry_startup", json.dumps(items))
    window.qsettings.sync()


def _scan_startup_items(window):
    import winreg
    from pathlib import Path
    import os

    items = []

    reg_locations = [
        (winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Run", "HKCU Run"),
        (winreg.HKEY_LOCAL_MACHINE, r"Software\Microsoft\Windows\CurrentVersion\Run", "HKLM Run"),
        (winreg.HKEY_CURRENT_USER, r"Software\Wow6432Node\Microsoft\Windows\CurrentVersion\Run", "HKCU Run (32-bit)"),
        (winreg.HKEY_LOCAL_MACHINE, r"Software\Wow6432Node\Microsoft\Windows\CurrentVersion\Run", "HKLM Run (32-bit)"),
        (winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\RunOnce", "HKCU RunOnce"),
        (winreg.HKEY_LOCAL_MACHINE, r"Software\Microsoft\Windows\CurrentVersion\RunOnce", "HKLM RunOnce"),
        (winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Policies\Explorer\Run", "HKCU Policies Run"),
        (winreg.HKEY_LOCAL_MACHINE, r"Software\Microsoft\Windows\CurrentVersion\Policies\Explorer\Run", "HKLM Policies Run"),
    ]

    for root, path, label in reg_locations:
        try:
            key = winreg.OpenKey(root, path, 0, winreg.KEY_READ)
            i = 0
            while True:
                try:
                    name, value, _ = winreg.EnumValue(key, i)
                    items.append({
                        "name": name, "command": value, "location": label,
                        "type": "Registry", "enabled": True,
                        "root": root, "reg_path": path, "reg_name": name, "original_value": value,
                    })
                    i += 1
                except WindowsError:
                    break
            winreg.CloseKey(key)
        except Exception:
            continue

    for item in _get_disabled_registry_items(window):
        item["enabled"] = False
        items.append(item)

    folder_locations = [
        (os.path.join(os.getenv("APPDATA", ""), r"Microsoft\Windows\Start Menu\Programs\Startup"), "User Startup Folder"),
        (os.path.join(os.getenv("PROGRAMDATA", ""), r"Microsoft\Windows\Start Menu\Programs\Startup"), "Common Startup Folder"),
    ]

    for folder, label in folder_locations:
        try:
            p = Path(folder)
            if p.exists():
                for lnk in p.glob("*.lnk"):
                    items.append({"name": lnk.stem, "command": str(lnk), "location": label, "type": "Folder", "enabled": True, "file_path": str(lnk)})
        except Exception:
            continue

    for folder, label in folder_locations:
        try:
            p = Path(folder)
            if p.exists():
                for disabled in p.glob("*.lnk.disabled"):
                    stem = disabled.stem
                    name = stem[:-4] if stem.lower().endswith(".lnk") else stem
                    items.append({
                        "name": name, "command": str(disabled), "location": label,
                        "type": "Folder", "enabled": False, "file_path": str(disabled),
                        "original_file_path": str(disabled)[:-9],
                    })
        except Exception:
            continue

    only_logon = not getattr(window, 'show_all_tasks_checkbox', None) or not window.show_all_tasks_checkbox.isChecked()
    items.extend(_scan_task_scheduler(window, only_logon=only_logon))

    return items


def _scan_task_scheduler(window, only_logon=True):
    items = []
    try:
        import win32com.client
        scheduler = win32com.client.Dispatch("Schedule.Service")
        scheduler.Connect()
        root_folder = scheduler.GetFolder("\\")

        def get_all_tasks(folder):
            tasks = []
            for task in folder.GetTasks(0):
                tasks.append(task)
            for subfolder in folder.GetFolders(0):
                tasks.extend(get_all_tasks(subfolder))
            return tasks

        all_tasks = get_all_tasks(root_folder)

        for task in all_tasks:
            try:
                if only_logon and task.Actions.Count == 0:
                    continue
                action = task.Actions(1) if task.Actions.Count > 0 else None
                path = getattr(action, "Path", "") if action else ""
                args = getattr(action, "Arguments", "") if action else ""
                exec_path = f'"{path}" {args}'.strip() if path else (args or "(no direct executable)")

                has_logon_trigger = any(t.Type == 1 for t in task.Triggers)

                if only_logon and not has_logon_trigger:
                    continue

                location = "Task Scheduler (Logon)" if has_logon_trigger else "Task Scheduler"

                items.append({
                    "name": task.Name, "command": exec_path, "location": location,
                    "type": "TaskScheduler", "enabled": bool(task.Enabled),
                    "task_path": task.Path,
                    "last_run": str(getattr(task, "LastRunTime", ""))[:19] if getattr(task, "LastRunTime", None) else "",
                })
            except Exception:
                continue
    except Exception:
        pass
    return items


def _refresh_startup_list(window):
    items = _scan_startup_items(window)
    window.startup_table.setRowCount(0)
    window.startup_table.setSortingEnabled(False)

    for item in items:
        row = window.startup_table.rowCount()
        window.startup_table.insertRow(row)
        status_text = "Enabled" if item.get("enabled", True) else "Disabled"
        status_item = QTableWidgetItem(status_text)
        if not item.get("enabled", True):
            status_item.setForeground(Qt.GlobalColor.darkYellow)
        last_run = item.get("last_run", "")
        name = ("[Disabled] " + item["name"]) if (item.get("type") == "TaskScheduler" and not item.get("enabled", True)) else item["name"]

        window.startup_table.setItem(row, 0, QTableWidgetItem(name))
        window.startup_table.setItem(row, 1, QTableWidgetItem(item["command"]))
        window.startup_table.setItem(row, 2, QTableWidgetItem(item["location"]))
        window.startup_table.setItem(row, 3, status_item)
        window.startup_table.setItem(row, 4, QTableWidgetItem(last_run))
        window.startup_table.item(row, 0).setData(Qt.ItemDataRole.UserRole, item)

    window.startup_table.setSortingEnabled(True)


def _disable_selected_startup(window):
    selected = window.startup_table.currentRow()
    if selected < 0:
        QMessageBox.information(window, "No Selection", "Please select an entry to disable.")
        return
    item = window.startup_table.item(selected, 0).data(Qt.ItemDataRole.UserRole)
    if not item or not item.get("enabled", True):
        return

    reply = QMessageBox.question(window, "Disable Startup Entry", f"Disable '{item['name']}'?", QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
    if reply != QMessageBox.StandardButton.Yes:
        return

    try:
        if item["type"] == "Registry":
            import winreg
            key = winreg.OpenKey(item["root"], item["reg_path"], 0, winreg.KEY_SET_VALUE)
            winreg.DeleteValue(key, item["reg_name"])
            winreg.CloseKey(key)
            disabled = _get_disabled_registry_items(window)
            disabled.append({k: item.get(k) for k in ["name","command","location","type","root","reg_path","reg_name","original_value"]})
            _save_disabled_registry_items(window, disabled)
        elif item["type"] == "Folder":
            import os
            if os.path.exists(item["file_path"]):
                os.rename(item["file_path"], item["file_path"] + ".disabled")
        elif item["type"] == "TaskScheduler":
            import win32com.client
            scheduler = win32com.client.Dispatch("Schedule.Service")
            scheduler.Connect()
            task = scheduler.GetFolder("\\").GetTask(item["task_path"])
            task.Enabled = False
            task.RegisterChanges()
        _refresh_startup_list(window)
    except Exception as e:
        QMessageBox.warning(window, "Error", f"Failed to disable:\n{str(e)}")


def _enable_selected_startup(window):
    selected = window.startup_table.currentRow()
    if selected < 0:
        QMessageBox.information(window, "No Selection", "Please select an entry to enable.")
        return
    item = window.startup_table.item(selected, 0).data(Qt.ItemDataRole.UserRole)
    if not item or item.get("enabled", True):
        return

    reply = QMessageBox.question(window, "Enable Startup Entry", f"Re-enable '{item['name']}'?", QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
    if reply != QMessageBox.StandardButton.Yes:
        return

    try:
        if item["type"] == "Registry":
            import winreg
            key = winreg.OpenKey(item["root"], item["reg_path"], 0, winreg.KEY_SET_VALUE)
            winreg.SetValueEx(key, item["reg_name"], 0, winreg.REG_SZ, item.get("original_value", item["command"]))
            winreg.CloseKey(key)
            disabled = [d for d in _get_disabled_registry_items(window) if d.get("reg_name") != item.get("reg_name")]
            _save_disabled_registry_items(window, disabled)
        elif item["type"] == "Folder":
            import os
            if os.path.exists(item["file_path"]):
                original = item.get("original_file_path", item["file_path"].replace(".disabled", ""))
                os.rename(item["file_path"], original)
        elif item["type"] == "TaskScheduler":
            import win32com.client
            scheduler = win32com.client.Dispatch("Schedule.Service")
            scheduler.Connect()
            task = scheduler.GetFolder("\\").GetTask(item["task_path"])
            task.Enabled = True
            task.RegisterChanges()
        _refresh_startup_list(window)
    except Exception as e:
        QMessageBox.warning(window, "Error", f"Failed to enable:\n{str(e)}")


def _remove_selected_startup(window):
    selected = window.startup_table.currentRow()
    if selected < 0:
        QMessageBox.information(window, "No Selection", "Please select an entry to delete.")
        return
    item = window.startup_table.item(selected, 0).data(Qt.ItemDataRole.UserRole)
    if not item:
        return

    reply = QMessageBox.question(window, "Confirm Permanent Deletion", f"Permanently delete '{item['name']}'?", QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
    if reply != QMessageBox.StandardButton.Yes:
        return

    try:
        if item["type"] == "Registry":
            import winreg
            key = winreg.OpenKey(item["root"], item["reg_path"], 0, winreg.KEY_SET_VALUE)
            winreg.DeleteValue(key, item["reg_name"])
            winreg.CloseKey(key)
            disabled = [d for d in _get_disabled_registry_items(window) if d.get("reg_name") != item.get("reg_name")]
            _save_disabled_registry_items(window, disabled)
        elif item["type"] == "Folder":
            import os
            if os.path.exists(item["file_path"]):
                os.remove(item["file_path"])
        elif item["type"] == "TaskScheduler":
            import win32com.client
            scheduler = win32com.client.Dispatch("Schedule.Service")
            scheduler.Connect()
            folder = scheduler.GetFolder("\\")
            folder.DeleteTask(item["task_path"], 0)
        _refresh_startup_list(window)
    except Exception as e:
        QMessageBox.warning(window, "Error", f"Failed to delete:\n{str(e)}")
