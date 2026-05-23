import sys
import time
import traceback
from datetime import datetime
from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QLabel, QVBoxLayout, QWidget,
    QSystemTrayIcon, QMenu, QProgressBar, QHBoxLayout, QFrame, QPushButton,
    QDialog, QDialogButtonBox, QScrollArea, QTabWidget, QTableWidget, QTableWidgetItem,
    QHeaderView, QLineEdit, QMessageBox, QComboBox, QCheckBox
)
from PyQt6.QtCore import Qt, QTimer, QSettings, QThread, QObject, pyqtSignal
from PyQt6.QtGui import QGuiApplication, QAction, QIcon, QKeySequence

from core.monitoring import SystemMonitor
from core.trend_graph import MiniTrendGraph
from core.history_manager import get_history_manager
from core.worker import MonitorWorkerPool
from core.process_worker import ProcessScanWorker

from themes import get_theme, get_stylesheet
from ui.dialogs import MetricDetailDialog, AboutDialog
from ui.performance_widgets import (
    update_metric,
    update_temperatures,
    update_gpu,
    update_drives,
)


from ui.resize_grip import install_resize_grip
from ui.tray import install_tray_system
from ui.settings import install_settings_system
from ui.window_helpers import install_window_helpers

__version__ = "1.0.0"


class SystemPulseWindow(QMainWindow):
    def __init__(self, debug: bool = False):
        self.debug = debug
        super().__init__()

        self.setWindowTitle("SystemPulse")
        self.setMinimumSize(320, 280)
        self.setWindowFlags(Qt.WindowType.Window)
        self.setMouseTracking(True)

        # Install dynamic helper methods very early — some (like _ensure_window_on_screen)
        # are called during the geometry restoration block below.
        install_window_helpers(self)

        # Set icon as early as possible
        self.setWindowIcon(self._load_application_icon())

        # Load window position from previous session
        self.qsettings = QSettings("SystemPulse", "Config")
        geometry = self.qsettings.value("geometry")
        if geometry:
            self.restoreGeometry(geometry)
            if self.width() < self.minimumWidth() or self.height() < self.minimumHeight():
                self.resize(max(self.width(), self.minimumWidth()),
                            max(self.height(), self.minimumHeight()))
            self._ensure_window_on_screen()

        self.monitor = SystemMonitor()
        self.widgets = {}

        # Persistent history (SQLite) - keeps ~10 days of high-resolution data
        self.history = get_history_manager()

        # Background worker pool for heavy tasks
        self.worker_pool = MonitorWorkerPool(max_threads=3)

        # System Info caching (short-term to make refreshes fast)
        self._system_info_cache = None
        self._system_info_cache_time = 0
        self._system_info_cache_ttl = 45  # seconds - adjust as desired

        # Use the lightweight loader — creating the full SettingsDialog just to read values
        # was the main cause of slow startup.
        from settings_dialog import load_app_settings
        self.settings = load_app_settings()

        # Settings integration (open_settings, _apply_settings, hardware probe)
        # Must be installed before _setup_ui() because the Settings button wires
        # a direct connection to open_settings inside _setup_ui.
        install_settings_system(self)

        # Apply theme (supports Dark, Blue, Warm)
        self.current_theme_name = self.settings.get("theme", "dark")
        self.apply_theme(self.current_theme_name)

        self._setup_ui()
        install_tray_system(self)
        self._setup_shortcuts()

        self.timer = QTimer()
        self.timer.timeout.connect(self.update_stats)

        # Lightweight 1-second timer to keep the "last updated" text fresh (relative time)
        self.status_update_timer = QTimer()
        self.status_update_timer.timeout.connect(self._refresh_last_updated_label)

        # Custom resize grip (wider grab border for frameless/custom chrome)
        # Installed here so the mouse handlers are ready before any events fire.
        install_resize_grip(self)

        # Track open detail dialogs so we don't open duplicates
        self.detail_dialogs = {}

        # Used by the aggressive pause-when-hidden logic
        self._main_timer_paused = False

        # Persistent hardware capability flags (updated as we discover sensors)
        self._gpu_available = False
        self._other_drives_available = False
        self._temperatures_available = False

        self._apply_settings(self.settings)

        # Visibility decision moved OUT of __init__ into main() for a single source of truth.
        # This prevents the previous conflicting show/hide logic between __init__ and main().
        # We still restore the last tab here (safe because it uses QTimer).
        QTimer.singleShot(50, self._restore_last_tab)

    def _setup_ui(self):
        """Build the main window layout (header, tabs, settings button).

        The actual construction logic lives in ui/main_ui.py so the
        window class stays focused on coordination.
        """
        from ui.main_ui import build_main_ui
        build_main_ui(self)

    def _on_main_tab_changed(self, index):
        """Control live refresh + spinner when switching tabs.
        Lazily creates the real (heavy) Tasks tab the first time it is selected.
        """
        from ui.tab_manager import on_tab_changed
        on_tab_changed(self, index)























    def _record_to_history(self, stats: dict):
        """Record current metrics to SQLite history (always runs, even when hidden).

        The actual snapshot building and pruning logic lives in HistoryManager.
        """
        try:
            self.history.record_stats(stats)
        except Exception:
            pass

    def update_stats(self):
        """
        Main update loop.
        When the window is hidden (or pause_when_hidden is active), we do
        almost no work to keep CPU usage very low.
        """
        # Early exit if the timer is paused.
        # (When hidden/minimized we stop the timer in hideEvent/changeEvent.)
        if getattr(self, '_main_timer_paused', False):
            return

        try:
            stats = self.monitor.get_stats()

            # Only record history when the window is actually visible
            self._record_to_history(stats)

            cpu_val = stats["cpu"].get("total_percent", 0)
            update_metric(self, "cpu", cpu_val, f"{cpu_val}%")

            mem = stats["memory"]
            update_metric(self, "memory", mem.get("percent", 0),
                          f"{mem.get('used_gb', 0)} / {mem.get('total_gb', 0)} GB")

            # Prefer plugin data (new architecture), fall back to legacy for transition
            disk = stats.get("disk_plugin") or stats.get("disk", {})
            read = disk.get("read_mb_s", 0)
            write = disk.get("write_mb_s", 0)
            total = read + write

            text = f"↑{write:.0f} ↓{read:.0f} MB/s"

            # Use total throughput as activity level for bar and graph (0-100 scale)
            activity = min(total / 5, 100) if total > 0 else 0
            update_metric(self, "disk", activity, text)

            # Prefer plugin data (new architecture), fall back to legacy for transition
            net = stats.get("network_plugin") or stats.get("network", {})
            net_text = f"↑{net.get('upload_kbps', 0)} ↓{net.get('download_kbps', 0)} KB/s"
            update_metric(self, "network", 0, net_text)

            # GPU handling (usage + optional temperature)
            update_gpu(self, stats.get("gpu", {}))
            update_drives(self, disk)
            update_temperatures(self, stats.get("temperatures", {}))

            # Check notification thresholds
            self._check_notifications(stats)

            # Record successful update time and refresh the relative label
            self._last_update_timestamp = time.time()
            self._refresh_last_updated_label()

            # Update any open detail dialogs
            self._update_detail_dialogs(stats)

            # Dynamically slow down or speed up the timer based on context
            self._maybe_adjust_timer()

        except Exception:
            if getattr(self, 'debug', False):
                import traceback
                print("ERROR in update_stats:")
                traceback.print_exc()
            # else: silently continue in production to keep the UI stable



def main():
    """Production entry point for SystemPulse."""
    # === High DPI handling (critical for Windows 11 multi-monitor + scaling) ===
    try:
        from PyQt6.QtCore import Qt
        QApplication.setHighDpiScaleFactorRoundingPolicy(
            Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
        )
    except Exception:
        pass

    # Basic command-line handling
    debug_mode = "--debug" in sys.argv or "-d" in sys.argv
    force_minimized = "--minimized" in sys.argv or "-m" in sys.argv

    # Console detection (useful for development launches from terminal)
    is_console = False
    try:
        is_console = sys.stdin.isatty()
    except Exception:
        is_console = True

    # === Single-instance guard (Windows only - requires pywin32) ===
    from core.platform import is_windows
    if is_windows():
        try:
            import win32event
            import win32api
            import win32gui
            import win32con

            mutex_name = "Global\\SystemPulseSingleInstanceMutex"
            mutex = win32event.CreateMutex(None, False, mutex_name)
            last_error = win32api.GetLastError()

            if last_error == 183:  # ERROR_ALREADY_EXISTS
                try:
                    hwnd = win32gui.FindWindow(None, "SystemPulse")
                    if hwnd:
                        win32gui.ShowWindow(hwnd, win32con.SW_RESTORE)
                        win32gui.SetForegroundWindow(hwnd)
                except Exception:
                    pass
                print("Another instance is already running — bringing it to front.")
                sys.exit(0)
        except ImportError:
            # pywin32 not installed — single instance guard disabled
            pass
        except Exception:
            pass

    app = QApplication(sys.argv)
    app.setStyle("Fusion")

    # === Create the main window with crash protection ===
    window = None
    try:
        window = SystemPulseWindow(debug=debug_mode)
    except Exception:
        print("FATAL ERROR during SystemPulseWindow construction:")
        print(traceback.format_exc())
        # Minimal fallback window so the user sees something
        try:
            fallback = QWidget()
            fallback.setWindowTitle("SystemPulse — Startup Error")
            fallback.resize(600, 400)
            lay = QVBoxLayout(fallback)
            lbl = QLabel("SystemPulse crashed during initialization.\n\n" + traceback.format_exc())
            lbl.setStyleSheet("color: #ff4444; font-family: monospace; font-size: 12px;")
            lbl.setWordWrap(True)
            lay.addWidget(lbl)
            fallback.show()
            fallback.raise_()
            fallback.activateWindow()
        except Exception:
            pass
        sys.exit(1)

    # === Visibility decision ===
    if force_minimized:
        window.hide()
    else:
        # Show the window (aggressive activation helps on Windows 11)
        window.show()
        window._ensure_window_on_screen()

        for _ in range(3):
            window.raise_()
            window.activateWindow()
            app.processEvents()
            time.sleep(0.03)

    ret = app.exec()
    sys.exit(ret)


if __name__ == "__main__":
    main()
