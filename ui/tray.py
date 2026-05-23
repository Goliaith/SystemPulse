"""
Tray icon, notifications, pause-when-hidden, and window lifecycle handling.

This module owns the "desktop integration" behavior for SystemPulse:
- System tray icon + context menu
- Threshold-based notifications
- Smart pause/resume when the window is hidden/minimized (to save CPU)
- Proper close-to-tray vs real quit behavior
- Single-instance friendly show/raise logic

Exposed via a single installer so the main window stays thin.
"""

from PyQt6.QtWidgets import QSystemTrayIcon, QMenu
from PyQt6.QtGui import QAction
from PyQt6.QtCore import QTimer
import types


def install_tray_system(window):
    """Install tray, notifications, and lifecycle behavior on the window.

    Call this once during __init__, after the basic UI is ready but before
    the main update timer starts. It sets up:
    - _alerting state for hysteresis notifications
    - All tray-related methods and the tray icon itself
    - Proper overrides for close/hide/show/change events (with pause logic)
    """
    # --- Notification hysteresis state (used by _check_notifications) ---
    window._alerting = {
        "cpu": False,
        "ram": False,
        "gpu": False,
        "temperature": False,
    }

    # Save originals so we can forward to the real QMainWindow implementations
    # when we don't fully handle an event ourselves.
    window._orig_close_event = window.closeEvent
    window._orig_hide_event = window.hideEvent
    window._orig_show_event = window.showEvent
    window._orig_change_event = window.changeEvent

    # Bind everything as real methods on the instance.
    window._check_notifications = types.MethodType(_check_notifications, window)
    window._check_metric_threshold = types.MethodType(_check_metric_threshold, window)

    window._setup_tray = types.MethodType(_setup_tray, window)
    window._on_tray_clicked = types.MethodType(_on_tray_clicked, window)
    window.show_about = types.MethodType(_show_about, window)
    window.force_refresh = types.MethodType(_force_refresh, window)
    window.toggle_pause_updates = types.MethodType(_toggle_pause_updates, window)
    window._hide_to_tray = types.MethodType(_hide_to_tray, window)

    window.closeEvent = types.MethodType(_close_event, window)
    window.hideEvent = types.MethodType(_hide_event, window)
    window.showEvent = types.MethodType(_show_event, window)
    window.changeEvent = types.MethodType(_change_event, window)

    # Now actually create the tray (this also wires the menu actions that
    # reference the methods we just bound).
    window._setup_tray()


# =============================================================================
# Notification logic (called from update_stats)
# =============================================================================

def _check_notifications(window, stats: dict):
    """Check thresholds and show tray notifications when crossing upward."""
    if not window.settings.get("notifications_enabled", False):
        return

    # Get thresholds (with safe defaults)
    cpu_thresh = window.settings.get("cpu_threshold", 85)
    ram_thresh = window.settings.get("ram_threshold", 85)
    gpu_thresh = window.settings.get("gpu_threshold", 85)
    temp_thresh = window.settings.get("temperature_threshold", 85)

    # === CPU ===
    cpu_val = stats.get("cpu", {}).get("total_percent", 0)
    _check_metric_threshold(window, "cpu", "CPU", cpu_val, cpu_thresh, "%")

    # === RAM ===
    ram_val = stats.get("memory", {}).get("percent", 0)
    _check_metric_threshold(window, "ram", "RAM", ram_val, ram_thresh, "%")

    # === GPU ===
    gpu_data = stats.get("gpu", {})
    if gpu_data.get("usage") is not None:
        _check_metric_threshold(window, "gpu", "GPU", gpu_data["usage"], gpu_thresh, "%")

    # === Temperature (use highest value) ===
    temps = stats.get("temperatures", {}) or {}
    numeric_temps = [v for v in temps.values() if isinstance(v, (int, float))]
    if numeric_temps:
        max_temp = max(numeric_temps)
        _check_metric_threshold(window, "temperature", "Temperature", max_temp, temp_thresh, "°C")


def _check_metric_threshold(window, key: str, name: str, current: float, threshold: int, unit: str):
    """Helper to handle one metric with hysteresis."""
    currently_alerting = window._alerting.get(key, False)

    if current >= threshold and not currently_alerting:
        # Crossed threshold upward -> notify
        window._alerting[key] = True
        if getattr(window, 'tray_icon', None):
            window.tray_icon.showMessage(
                "SystemPulse Alert",
                f"High {name}: {int(current)}{unit}",
                QSystemTrayIcon.MessageIcon.Warning,
                6000
            )

    elif current < threshold and currently_alerting:
        # Dropped back below threshold -> reset alert state
        window._alerting[key] = False


# =============================================================================
# Tray icon and menu
# =============================================================================

def _setup_tray(window):
    tray_available = QSystemTrayIcon.isSystemTrayAvailable()

    if not tray_available:
        return

    window.tray_icon = QSystemTrayIcon(window)

    icon = window._load_application_icon()
    window.tray_icon.setIcon(icon)
    window.setWindowIcon(icon)  # Also set for the main window title bar

    tray_menu = QMenu()
    show_action = QAction("Show SystemPulse", window)
    refresh_action = QAction("Refresh Now", window)
    settings_action = QAction("Settings", window)
    about_action = QAction("About SystemPulse", window)
    window.pause_action = QAction("Pause Updates", window)
    quit_action = QAction("Quit", window)

    refresh_action.triggered.connect(window.force_refresh)
    settings_action.triggered.connect(window.open_settings)
    about_action.triggered.connect(window.show_about)
    window.pause_action.triggered.connect(window.toggle_pause_updates)
    quit_action.triggered.connect(lambda: (setattr(window, '_force_quit', True), window.close()))

    tray_menu.addAction(show_action)
    tray_menu.addAction(refresh_action)
    tray_menu.addSeparator()
    tray_menu.addAction(settings_action)
    tray_menu.addAction(about_action)
    tray_menu.addSeparator()
    tray_menu.addAction(window.pause_action)
    tray_menu.addSeparator()
    tray_menu.addAction(quit_action)

    window.tray_icon.setContextMenu(tray_menu)
    window.tray_icon.activated.connect(window._on_tray_clicked)
    window.tray_icon.show()

    # On some systems the icon needs a moment to appear
    QTimer.singleShot(500, lambda: window.tray_icon.show())


def _on_tray_clicked(window, reason):
    if reason == QSystemTrayIcon.ActivationReason.Trigger:
        window.show()
        window._ensure_window_on_screen()
        window.raise_()
        window.activateWindow()


def _show_about(window):
    from ui.dialogs import AboutDialog
    dialog = AboutDialog(window)
    dialog.exec()


def _force_refresh(window):
    """Immediately refresh the current data (useful from tray menu)."""
    window.update_stats()


def _toggle_pause_updates(window):
    """Toggle live updates on/off from the tray menu."""
    currently_paused = getattr(window, '_main_timer_paused', False)
    new_paused = not currently_paused

    window._main_timer_paused = new_paused

    if new_paused:
        # Stop both timers
        if hasattr(window, 'timer') and window.timer.isActive():
            window.timer.stop()
        if hasattr(window, 'status_update_timer') and window.status_update_timer.isActive():
            window.status_update_timer.stop()
        window.pause_action.setText("Resume Updates")
    else:
        # Resume updates
        interval_map = {"2 seconds": 2000, "5 seconds": 5000}
        current_interval = window.settings.get("update_interval", "2 seconds")
        interval = interval_map.get(current_interval, 2000)

        if hasattr(window, 'timer'):
            window.timer.start(interval)
        if hasattr(window, 'status_update_timer') and not window.status_update_timer.isActive():
            window.status_update_timer.start(1000)
        window.pause_action.setText("Pause Updates")


def _hide_to_tray(window):
    """Hide the window to the system tray (same behavior as clicking X)."""
    window.hide()


# =============================================================================
# Window lifecycle events (close / hide / show / minimize handling)
# =============================================================================

def _close_event(window, event):
    if getattr(window, '_force_quit', False):
        # Real quit requested from tray menu
        if hasattr(window, 'timer'):
            window.timer.stop()
        window.qsettings.sync()
        event.accept()
    else:
        # Hide to tray instead of quitting (standard for tray apps)
        window.hide()
        event.ignore()

        # Save state
        window.qsettings.setValue("geometry", window.saveGeometry())
        window.qsettings.setValue("main/last_tab", window.main_tabs.currentIndex())
        if hasattr(window, 'task_filter'):
            window.qsettings.setValue("tasks/filter", window.task_filter.currentText())
        window.qsettings.sync()


def _hide_event(window, event):
    # Also save position when hidden (e.g. minimized to tray)
    window.qsettings.setValue("geometry", window.saveGeometry())
    window.qsettings.sync()

    # Respect user setting for pausing when hidden
    if window.settings.get("pause_when_hidden", True):
        window._main_timer_paused = True

        if hasattr(window, 'timer') and window.timer.isActive():
            window.timer.stop()
            window._was_timer_active = True

        if hasattr(window, 'task_refresh_timer') and window.task_refresh_timer.isActive():
            window.task_refresh_timer.stop()
            window._was_task_timer_active = True

        # Pause the 1-second status timer as well
        if hasattr(window, 'status_update_timer') and window.status_update_timer.isActive():
            window.status_update_timer.stop()

    window._orig_hide_event(event)


def _show_event(window, event):
    # Resume updates when the window becomes visible again
    window._main_timer_paused = False

    if getattr(window, '_was_timer_active', False) and hasattr(window, 'timer'):
        window.timer.start()
        window._was_timer_active = False

    if getattr(window, '_was_task_timer_active', False) and hasattr(window, 'task_refresh_timer'):
        # Only restart task live refresh if the checkbox is still checked and we're on Tasks tab
        if window.main_tabs.currentIndex() == 1 and window.task_live_refresh.isChecked():
            window.task_refresh_timer.start(1000)
        window._was_task_timer_active = False

    # Restart the 1-second relative time timer if not manually paused
    if not getattr(window, '_main_timer_paused', False):
        if hasattr(window, 'status_update_timer') and not window.status_update_timer.isActive():
            window.status_update_timer.start(1000)

    window._orig_show_event(event)


def _change_event(window, event):
    if event.type() == event.Type.WindowStateChange:
        if window.isMinimized() and window.settings.get("pause_when_hidden", True):
            window._main_timer_paused = True
            if hasattr(window, 'timer') and window.timer.isActive():
                window.timer.stop()
                window._was_timer_active = True
            if hasattr(window, 'task_refresh_timer') and window.task_refresh_timer.isActive():
                window.task_refresh_timer.stop()
                window._was_task_timer_active = True
    window._orig_change_event(event)
