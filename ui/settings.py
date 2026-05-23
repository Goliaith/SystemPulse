"""
Settings integration for the main window.

Handles:
- Opening the SettingsDialog with fresh hardware probing for the three
  optional metric checkboxes (GPU, Temperatures, Other Drives).
- Applying user changes from the dialog (theme, update rate, visibility,
  always-on-top, notifications, etc.).
- The active WMI probe used to give good first-run defaults.

This used to live directly on SystemPulseWindow. Extracted to keep the
main window class as a thin coordinator.
"""

from PyQt6.QtCore import QSettings, QTimer, Qt
import types


def install_settings_system(window):
    """Bind the settings-related methods onto the window instance.

    Must be called early in __init__, right after self.settings is loaded
    and before _setup_ui() (because the Settings button wires a direct
    connection to open_settings).
    """
    window._probe_gpu_and_temp_sensors = types.MethodType(_probe_gpu_and_temp_sensors, window)
    window.open_settings = types.MethodType(_open_settings, window)
    window._apply_settings = types.MethodType(_apply_settings, window)


# =============================================================================
# Implementation (all take explicit window as first argument)
# =============================================================================

def _probe_gpu_and_temp_sensors(window):
    """Actively check if LibreHardwareMonitor / OpenHardwareMonitor (or equivalent)
    is exposing GPU load or temperature sensors right now.

    This gives an authoritative answer at the exact moment the user opens Settings,
    independent of theme or how long the app has been running.
    """
    from core.platform import is_windows
    if not is_windows():
        return False, False

    try:
        import wmi
        for namespace in ("root\\LibreHardwareMonitor", "root\\OpenHardwareMonitor"):
            try:
                w = wmi.WMI(namespace=namespace)
                for sensor in w.Sensor():
                    sensor_type = getattr(sensor, "SensorType", "")
                    name = (getattr(sensor, "Name", "") or "").upper()
                    if sensor_type == "Temperature":
                        return True, True   # has GPU or temp, has temperatures
                    if sensor_type == "Load" and "GPU" in name:
                        return True, True
            except Exception:
                continue
    except Exception:
        pass
    return False, False   # conservative: we couldn't confirm sensors


def _open_settings(window):
    # Local import to avoid slowing down startup (we only need the full dialog when the user opens Settings)
    from settings_dialog import SettingsDialog

    # Always do a fresh active probe when the user opens Settings.
    # This guarantees the checkboxes are correctly defaulted based on current hardware,
    # no matter which theme or how early after launch the dialog is opened.
    gpu_available, temperatures_available = window._probe_gpu_and_temp_sensors()

    disk_data = window.monitor.get_stats().get("disk", {})
    other_drives_available = window._other_drives_available or (len(disk_data.get("others", [])) > 0)

    # If the probe found sensors, also consider it as "GPU available" for the checkbox logic
    # (the probe returns (gpu_or_temp, temperatures) — we treat either as GPU-capable for the checkbox)
    if gpu_available or temperatures_available:
        gpu_available = True

    # Merge with persistent flags (in case the probe is conservative)
    gpu_available = gpu_available or window._gpu_available
    temperatures_available = temperatures_available or window._temperatures_available

    # Update the persistent flags so future opens are fast and consistent
    if gpu_available:
        window._gpu_available = True
    if temperatures_available:
        window._temperatures_available = True

    # All seven metric checkboxes in Settings → Metrics must reflect the
    # *persisted user preference* (from QSettings), not runtime widget visibility.
    # Using .isVisible() on the cards (or their ancestors) is tab-dependent because
    # non-current QTabWidget pages have hidden children. This was the root cause
    # of "wrong boxes ticked/unticked" depending on which tab was active.
    # Fresh read from disk here guarantees identical, correct state no matter
    # which tab the user is on, how long the app has run, theme changes, etc.
    # Hardware probe results affect *only* the label text for the three optional ones.
    qs = QSettings("SystemPulse", "Config")
    current_visibility = {
        "cpu": qs.value("cpu", True, type=bool),
        "ram": qs.value("ram", True, type=bool),
        "disk": qs.value("disk", True, type=bool),
        "network": qs.value("network", True, type=bool),
        # Pass raw value (None if never set) for the three hardware-dependent metrics.
        # This lets SettingsDialog apply a detection-based default only on first open:
        #   - if hardware detected → default ticked
        #   - if NOT detected → default unticked (user request for machines like this laptop)
        # Once written, the saved choice is always respected.
        "gpu": qs.value("gpu"),
        "other_drives": qs.value("other_drives"),
        "temperatures": qs.value("temperatures"),
    }

    dialog = SettingsDialog(
        current_visibility=current_visibility,
        gpu_available=gpu_available,
        other_drives_available=other_drives_available,
        temperatures_available=temperatures_available,
        parent=window
    )
    if dialog.exec():
        new_settings = dialog.get_settings()
        window._apply_settings(new_settings)


def _apply_settings(window, new_settings):
    window.settings = new_settings

    # Apply new theme if it changed (supports Dark / Light / Blue)
    new_theme = new_settings.get("theme", "dark")
    if getattr(window, 'current_theme_name', None) != new_theme:
        window.apply_theme(new_theme)

    interval_map = {"2 seconds": 2000, "5 seconds": 5000}
    interval = interval_map.get(new_settings["update_interval"], 2000)
    # Delay first update slightly to let window appear faster
    QTimer.singleShot(50, lambda: window.timer.start(interval))

    # Start the 1-second status timer to keep relative "last updated" fresh
    if not window.status_update_timer.isActive():
        window.status_update_timer.start(1000)

    visibility = {
        "cpu": new_settings["show_cpu"],
        "memory": new_settings["show_ram"],
        "disk": new_settings["show_disk"],
        "network": new_settings["show_network"],
        "gpu": new_settings.get("show_gpu", True),
    }
    for key, visible in visibility.items():
        if key in window.widgets:
            window.widgets[key]["container"].setVisible(visible)

    # Other Drives section visibility (dynamic like temperatures)
    if hasattr(window, "drives_card") and window.drives_card:
        show_other = new_settings.get("show_other_drives", True)
        # Actual visibility will be decided in _update_drives based on data
        window.drives_card.setVisible(show_other)

    # Temperature card visibility is now handled dynamically inside
    # _update_temperatures based on both user setting + actual sensor data.

    # Changing window flags on a visible window on Windows will hide it.
    # We must re-show it afterward if it was previously visible.
    was_visible = window.isVisible()

    if new_settings["always_on_top"]:
        window.setWindowFlags(window.windowFlags() | Qt.WindowType.WindowStaysOnTopHint)
    else:
        window.setWindowFlags(window.windowFlags() & ~Qt.WindowType.WindowStaysOnTopHint)

    if was_visible:
        window.show()

    # Reset alert state when settings change (especially notifications)
    if hasattr(window, '_alerting'):
        window._alerting = {k: False for k in window._alerting}

    # For the very first call during __init__, we schedule a non-blocking first update
    # so the window appears instantly. Later calls (from Settings dialog) refresh immediately.
    if getattr(window, '_initial_load_done', False):
        window.update_stats()
    else:
        window._initial_load_done = True
        # Defer first data collection so heavy WMI calls don't block window creation
        QTimer.singleShot(80, window.update_stats)
