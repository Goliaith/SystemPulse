"""
Tasks Tab

Contains the creation and supporting logic for the Task Manager tab.
"""

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLineEdit, QComboBox, 
    QCheckBox, QLabel, QPushButton, QTableWidget, QTableWidgetItem,
    QHeaderView, QMessageBox
)
from PyQt6.QtCore import QThread, QTimer, Qt
from PyQt6.QtGui import QIcon

from core.process_worker import ProcessScanWorker


def create_tasks_tab(window):
    """Creates the Task Manager tab with process listing, filtering, and management."""

    # === Attach method shims FIRST so early signal connections work ===
    window._filter_processes = lambda: _filter_processes(window)
    window._kill_selected_process = lambda: _kill_selected_process(window)
    window._show_process_details = lambda index: _show_process_details(window, index)
    window._refresh_process_list = lambda full=False: _refresh_process_list(window, full)
    window._toggle_live_process_refresh = lambda: _toggle_live_process_refresh(window)
    window._save_tasks_filter = lambda text: _save_tasks_filter(window, text)
    window._advance_spinner = lambda: _advance_spinner(window)
    window._on_process_scan_finished = lambda rows: _on_process_scan_finished(window, rows)
    window._light_fill_extra_details = lambda: _light_fill_extra_details(window)
    window._light_refresh_processes = lambda: _light_refresh_processes(window)
    window._full_refresh_processes = lambda: _full_refresh_processes(window)

    tab = QWidget()
    layout = QVBoxLayout(tab)
    layout.setContentsMargins(16, 16, 16, 16)
    layout.setSpacing(10)

    # Top controls
    controls_layout = QHBoxLayout()

    # Search / Filter
    window.task_search = QLineEdit()
    window.task_search.setPlaceholderText("Search by name or PID...")
    window.task_search.textChanged.connect(window._filter_processes)
    controls_layout.addWidget(window.task_search, 2)

    # Filter type
    window.task_filter = QComboBox()
    window.task_filter.addItems(["All Processes", "User Processes", "System Processes"])

    # Load saved filter preference
    saved_filter = window.qsettings.value("tasks/filter", "All Processes")
    index = window.task_filter.findText(saved_filter)
    if index >= 0:
        window.task_filter.setCurrentIndex(index)

    window.task_filter.currentTextChanged.connect(window._save_tasks_filter)
    window.task_filter.currentTextChanged.connect(window._filter_processes)
    controls_layout.addWidget(window.task_filter, 1)

    # Live refresh toggle — always starts disabled on launch
    window.task_live_refresh = QCheckBox("Live Refresh (1s)")
    window.task_live_refresh.setChecked(False)

    window.task_live_refresh.stateChanged.connect(window._toggle_live_process_refresh)
    controls_layout.addWidget(window.task_live_refresh)

    # Spinner indicator for live refresh
    window.refresh_spinner = QLabel("")
    window.refresh_spinner.setStyleSheet("font-size: 14px; font-weight: bold;")
    window.refresh_spinner.setFixedWidth(18)
    controls_layout.addWidget(window.refresh_spinner)

    # Spinner animation data
    window._spinner_frames = ["⠋", "⠙", "⠹", "⠸", "⠼", "⠴", "⠦", "⠧", "⠇", "⠏"]
    window._spinner_index = 0
    window.spinner_timer = QTimer()
    window.spinner_timer.timeout.connect(window._advance_spinner)

    # Refresh button
    refresh_btn = QPushButton("Refresh")
    refresh_btn.clicked.connect(window._refresh_process_list)
    controls_layout.addWidget(refresh_btn)

    layout.addLayout(controls_layout)

    note = QLabel("Only showing processes with meaningful CPU or Memory usage to keep the app lightweight.")
    note.setObjectName("muted")
    note.setStyleSheet("font-size: 11px; font-style: italic;")
    layout.addWidget(note)

    # Process Table
    window.process_table = QTableWidget()
    window.process_table.setColumnCount(8)
    window.process_table.setHorizontalHeaderLabels([
        "PID", "Name", "CPU %", "Memory %", "Threads", "Status", "User", "Command Line"
    ])
    window.process_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
    window.process_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
    window.process_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
    window.process_table.setAlternatingRowColors(True)
    window.process_table.setSortingEnabled(True)
    window.process_table.doubleClicked.connect(window._show_process_details)
    layout.addWidget(window.process_table, 1)

    # Action buttons
    action_layout = QHBoxLayout()
    window.kill_btn = QPushButton("Kill Selected Process")
    window.kill_btn.clicked.connect(window._kill_selected_process)
    action_layout.addWidget(window.kill_btn)
    action_layout.addStretch()
    layout.addLayout(action_layout)

    # Storage
    window._process_cache = {}
    window._all_processes = []

    # Live refresh timer — uses cheap light refresh by default
    window.task_refresh_timer = QTimer()
    window.task_refresh_timer.timeout.connect(lambda: _light_refresh_processes(window))

    return tab


# =============================================================================
# Tasks Tab Supporting Methods (moved from main.py)
# =============================================================================

def _toggle_live_process_refresh(window):
    """Toggle live refresh (no persistence for this setting)."""
    if window.task_live_refresh.isChecked() and window.main_tabs.currentIndex() == 1:
        window.task_refresh_timer.start(1000)
        window.spinner_timer.start(80)
    else:
        window.task_refresh_timer.stop()
        window.spinner_timer.stop()
        window.refresh_spinner.setText("")


def _save_tasks_filter(window, text):
    """Save the current filter selection persistently."""
    window.qsettings.setValue("tasks/filter", text)
    window.qsettings.sync()


def _advance_spinner(window):
    """Advance the braille spinner animation."""
    if hasattr(window, 'refresh_spinner'):
        window._spinner_index = (window._spinner_index + 1) % len(window._spinner_frames)
        window.refresh_spinner.setText(window._spinner_frames[window._spinner_index])


def _filter_processes(window):
    """Filter the process table based on search text and filter type."""
    if not hasattr(window, '_all_processes'):
        return

    search_text = window.task_search.text().lower() if hasattr(window, 'task_search') else ""
    window.process_table.setRowCount(0)

    for row_data in window._all_processes:
        pid_str = str(row_data[0])
        name = str(row_data[1]).lower()

        if search_text and search_text not in name and search_text not in pid_str:
            continue

        row = window.process_table.rowCount()
        window.process_table.insertRow(row)
        for col, value in enumerate(row_data):
            item = QTableWidgetItem(str(value))
            window.process_table.setItem(row, col, item)


def _kill_selected_process(window):
    """Kill the selected process after confirmation."""
    selected = window.process_table.currentRow()
    if selected < 0:
        QMessageBox.warning(window, "No Selection", "Please select a process to kill.")
        return

    pid_item = window.process_table.item(selected, 0)
    name_item = window.process_table.item(selected, 1)

    if not pid_item:
        return

    pid = int(pid_item.text())
    name = name_item.text() if name_item else "Unknown"

    reply = QMessageBox.question(
        window,
        "Confirm Kill",
        f"Are you sure you want to terminate process '{name}' (PID {pid})?\n\nThis action cannot be undone.",
        QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        QMessageBox.StandardButton.No
    )

    if reply == QMessageBox.StandardButton.Yes:
        try:
            import psutil
            proc = psutil.Process(pid)
            proc.terminate()
            proc.wait(timeout=3)
            QMessageBox.information(window, "Success", f"Process {pid} terminated.")
            _refresh_process_list(window)
        except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.TimeoutExpired) as e:
            QMessageBox.critical(window, "Error", f"Failed to kill process {pid}:\n{str(e)}")


def _show_process_details(window, index):
    """Show detailed information about the selected process (fetches cmdline on demand)."""
    row = index.row()
    pid_item = window.process_table.item(row, 0)
    if not pid_item:
        return

    pid = int(pid_item.text())

    try:
        import psutil
        proc = psutil.Process(pid)

        try:
            cmdline = " ".join(proc.cmdline()) or "N/A"
        except (psutil.AccessDenied, psutil.NoSuchProcess):
            cmdline = "Access Denied"

        info = f"""Process Details

PID:          {pid}
Name:         {proc.name()}
Status:       {proc.status()}
CPU %:        {proc.cpu_percent(interval=0.1):.1f}
Memory %:     {proc.memory_percent():.2f}%
Threads:      {proc.num_threads()}
User:         {proc.username()}

CPU Times:
  User:       {proc.cpu_times().user:.2f}s
  System:     {proc.cpu_times().system:.2f}s

Memory Info:
  RSS:        {proc.memory_info().rss / (1024*1024):.1f} MB
  VMS:        {proc.memory_info().vms / (1024*1024):.1f} MB

Create Time:  {proc.create_time()}

Command Line:
{cmdline}
"""

        try:
            info += f"\nExecutable:   {proc.exe()}"
        except Exception:
            pass

        QMessageBox.information(window, f"Process {pid}", info)

    except (psutil.NoSuchProcess, psutil.AccessDenied) as e:
        QMessageBox.warning(window, "Error", f"Could not retrieve details for PID {pid}:\n{str(e)}")


def _refresh_process_list(window, full=False):
    """Public entry point. Use full=True for manual refresh or first open."""
    if full:
        if hasattr(window, 'process_table'):
            window.process_table.setRowCount(1)
            loading_item = QTableWidgetItem("Scanning processes... (keeping only interesting ones)")
            loading_item.setForeground(Qt.GlobalColor.gray)
            window.process_table.setItem(0, 1, loading_item)
            for col in range(8):
                if col != 1:
                    window.process_table.setItem(0, col, QTableWidgetItem(""))

        _full_refresh_processes(window)
    else:
        _light_refresh_processes(window)
    _filter_processes(window)


def _full_refresh_processes(window):
    """Expensive but complete scan."""
    import psutil

    if not hasattr(window, '_process_cache'):
        window._process_cache = {}

    window.process_table.setRowCount(0)
    window._all_processes = []

    filter_text = window.task_filter.currentText() if hasattr(window, 'task_filter') else "All Processes"

    try:
        pids = psutil.pids()
    except Exception:
        pids = []

    current_pids = set(pids)

    for pid in list(window._process_cache.keys()):
        if pid not in current_pids:
            del window._process_cache[pid]

    candidates = []

    for proc in psutil.process_iter(['pid', 'name', 'status', 'memory_percent']):
        try:
            pid = proc.info['pid']
            name = proc.info.get('name') or "Unknown"
            status = proc.info.get('status') or "unknown"
            mem = float(proc.info.get('memory_percent') or 0.0)

            if pid not in window._process_cache:
                window._process_cache[pid] = proc

            candidates.append({
                'pid': pid,
                'name': name,
                'status': status,
                'mem_percent': mem,
                'proc': window._process_cache[pid]
            })
        except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
            continue

    MIN_MEM_PRE_FILTER = 0.25
    candidates = [c for c in candidates if c.get('mem_percent', 0) >= MIN_MEM_PRE_FILTER]

    candidates.sort(key=lambda x: x.get('mem_percent', 0), reverse=True)

    MAX_HEAVY = 70
    for item in candidates[:MAX_HEAVY]:
        p = item['proc']
        try:
            item['cpu_percent'] = p.cpu_percent(interval=None)
        except Exception:
            item['cpu_percent'] = 0.0
        try:
            item['num_threads'] = p.num_threads()
        except Exception:
            item['num_threads'] = 0
        try:
            username = p.username() or "Unknown"
            item['username'] = username.split('\\')[-1]
        except Exception:
            item['username'] = "Unknown"

    for item in candidates[MAX_HEAVY:]:
        item['cpu_percent'] = 0.0
        item['num_threads'] = 0
        item['username'] = "Unknown"

    for item in candidates:
        is_system = item['username'].lower() in ['system', 'root', 'nt authority\\system']
        if filter_text == "User Processes" and is_system:
            continue
        if filter_text == "System Processes" and not is_system:
            continue

        window._all_processes.append([
            item['pid'],
            item['name'],
            round(item.get('cpu_percent', 0), 1),
            round(item.get('mem_percent', 0), 1),
            item.get('num_threads', 0),
            item['status'],
            item['username'],
            ""
        ])

    window._all_processes.sort(key=lambda x: x[2], reverse=True)

    MIN_CPU = 0.5
    MIN_MEM = 0.8

    window._all_processes = [
        p for p in window._all_processes
        if p[2] >= MIN_CPU or p[3] >= MIN_MEM
    ]


def _light_refresh_processes(window):
    """Very cheap refresh (used by Live Refresh)."""
    if not window.isVisible():
        return
    if not window._process_cache or not window._all_processes:
        return

    for item in window._all_processes:
        pid = item[0]
        if pid in window._process_cache:
            try:
                p = window._process_cache[pid]
                item[2] = round(p.cpu_percent(interval=None), 1)
                item[3] = round(p.memory_percent(), 1)
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                pass

    window._all_processes.sort(key=lambda x: x[2], reverse=True)
    _filter_processes(window)


def _on_process_scan_finished(window, rows):
    """Called from the background worker when the first scan completes."""
    import psutil

    window._all_processes = rows

    window._process_cache = {}
    for row in rows:
        pid = row[0]
        try:
            window._process_cache[pid] = psutil.Process(pid)
        except Exception:
            pass

    _filter_processes(window)

    QTimer.singleShot(1100, lambda: _light_fill_extra_details(window))


def _light_fill_extra_details(window):
    """After the fast first load, quietly improve CPU + usernames for visible rows."""
    if not hasattr(window, '_all_processes') or not window._all_processes:
        return
    if not hasattr(window, '_process_cache'):
        return

    changed = False
    for item in window._all_processes:
        pid = item[0]
        if pid in window._process_cache:
            try:
                p = window._process_cache[pid]
                item[2] = round(p.cpu_percent(interval=None), 1)
                if item[6] == "...":
                    try:
                        username = p.username() or "Unknown"
                        item[6] = username.split('\\')[-1]
                    except Exception:
                        pass
                changed = True
            except Exception:
                pass

    if changed:
        _filter_processes(window)


def initialize_tasks_tab(window):
    """Actually build the real Tasks tab and replace the placeholder."""
    if getattr(window, '_tasks_tab_initialized', False):
        return

    real_tasks_tab = create_tasks_tab(window)

    # Find the current placeholder index by name
    for i in range(window.main_tabs.count()):
        if window.main_tabs.tabText(i) == "Tasks":
            window.main_tabs.blockSignals(True)
            window.main_tabs.removeTab(i)
            window.main_tabs.insertTab(i, real_tasks_tab, "Tasks")
            window.main_tabs.blockSignals(False)

            window.main_tabs.setCurrentIndex(i)
            break

    window._tasks_tab_initialized = True
    real_tasks_tab.setEnabled(True)

    # Restore saved filter
    saved_filter = window.qsettings.value("tasks/filter", "All Processes")
    if hasattr(window, 'task_filter'):
        idx = window.task_filter.findText(saved_filter)
        if idx >= 0:
            window.task_filter.setCurrentIndex(idx)

    # Start background scan
    _start_background_process_scan(window)

    # Restore live refresh if it was enabled
    if hasattr(window, 'task_live_refresh') and window.task_live_refresh.isChecked():
        window.task_refresh_timer.start(1000)
        if hasattr(window, 'spinner_timer'):
            window.spinner_timer.start(80)


def _start_background_process_scan(window):
    """Kick off the first expensive process discovery off the main thread."""
    if hasattr(window, 'process_table'):
        window.process_table.setRowCount(1)
        item = QTableWidgetItem("Loading interesting processes...")
        item.setForeground(Qt.GlobalColor.gray)
        window.process_table.setItem(0, 1, item)
        for col in range(8):
            if col != 1:
                window.process_table.setItem(0, col, QTableWidgetItem(""))

    window._scan_thread = QThread()
    window._scan_worker = ProcessScanWorker(include_usernames=False)
    window._scan_worker.moveToThread(window._scan_thread)

    window._scan_thread.started.connect(window._scan_worker.run)
    window._scan_worker.scan_finished.connect(window._on_process_scan_finished)
    window._scan_worker.scan_finished.connect(window._scan_thread.quit)
    window._scan_worker.scan_finished.connect(window._scan_worker.deleteLater)
    window._scan_thread.finished.connect(window._scan_thread.deleteLater)

    window._scan_thread.start()


# Note: The following methods are still in main.py for now:
# _filter_processes, _kill_selected_process, _show_process_details,
# _refresh_process_list, _full_refresh_processes, _light_refresh_processes,
# _toggle_live_process_refresh, _save_tasks_filter, _advance_spinner,
# _on_process_scan_finished, _light_fill_extra_details
#
# They will be moved in subsequent micro-steps.