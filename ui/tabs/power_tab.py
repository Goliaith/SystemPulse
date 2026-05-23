"""
Power & Battery Tab

Fully extracted Power tab logic.
"""

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QFrame, QLabel, QProgressBar, QPushButton, QScrollArea
)
from PyQt6.QtCore import QTimer, Qt
import psutil
import subprocess
import wmi
import win32com.client


def create_power_tab(window):
    """Fully featured and robust Power & Battery tab with scroll and better readability."""

    # === Attach shims VERY EARLY ===
    window._refresh_power_info = lambda: _refresh_power_info(window)
    window._get_power_plan = lambda: _get_power_plan(window)
    window._get_cpu_throttling = lambda: _get_cpu_throttling(window)
    window._get_battery_health = lambda: _get_battery_health(window)
    window._get_recent_power_events = lambda: _get_recent_power_events(window)
    window._battery_status_text = lambda status_code: _battery_status_text(window, status_code)

    tab = QWidget()
    main_layout = QVBoxLayout(tab)
    main_layout.setContentsMargins(16, 16, 16, 16)
    main_layout.setSpacing(12)

    # Header
    header = QLabel("Power & Battery")
    header.setStyleSheet("font-size: 18px; font-weight: 600;")
    main_layout.addWidget(header)

    # Scroll Area for content
    scroll_area = QScrollArea()
    scroll_area.setWidgetResizable(True)
    scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    scroll_area.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
    scroll_area.setStyleSheet("QScrollArea { border: none; background: transparent; }")

    # Content widget inside scroll
    content_widget = QWidget()
    layout = QVBoxLayout(content_widget)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.setSpacing(14)

    # === Battery Status Card ===
    status_frame = QFrame()
    status_frame.setObjectName("powerSection")
    status_layout = QVBoxLayout(status_frame)
    status_layout.setSpacing(8)

    window.battery_title = QLabel("Battery Status")
    window.battery_title.setObjectName("sectionTitle")
    status_layout.addWidget(window.battery_title)

    window.battery_percent = QLabel("Battery: --%")
    window.battery_percent.setStyleSheet("font-size: 22px; font-weight: 600;")
    status_layout.addWidget(window.battery_percent)

    window.battery_bar = QProgressBar()
    window.battery_bar.setMaximum(100)
    window.battery_bar.setTextVisible(True)
    status_layout.addWidget(window.battery_bar)

    window.battery_status = QLabel("Status: --")
    window.battery_status.setStyleSheet("font-size: 13px;")
    status_layout.addWidget(window.battery_status)

    window.battery_time = QLabel("Time Remaining: --")
    window.battery_time.setObjectName("muted")
    window.battery_time.setStyleSheet("font-size: 12px;")
    status_layout.addWidget(window.battery_time)

    layout.addWidget(status_frame)

    # === Power Plan ===
    plan_frame = QFrame()
    plan_frame.setObjectName("powerSection")
    plan_layout = QVBoxLayout(plan_frame)
    window.power_plan_label = QLabel("Power Plan: Loading...")
    window.power_plan_label.setStyleSheet("font-size: 13px;")
    window.power_plan_label.setWordWrap(True)
    plan_layout.addWidget(window.power_plan_label)
    layout.addWidget(plan_frame)

    # === Throttling ===
    throttle_frame = QFrame()
    throttle_frame.setObjectName("powerSection")
    throttle_layout = QVBoxLayout(throttle_frame)
    window.throttling_label = QLabel("CPU Throttling: Loading...")
    window.throttling_label.setStyleSheet("font-size: 13px;")
    window.throttling_label.setWordWrap(True)
    throttle_layout.addWidget(window.throttling_label)
    layout.addWidget(throttle_frame)

    # === Battery Health ===
    health_frame = QFrame()
    health_frame.setObjectName("powerSection")
    health_layout = QVBoxLayout(health_frame)
    window.health_label = QLabel("Battery Health: Loading...")
    window.health_label.setStyleSheet("font-size: 13px;")
    window.health_label.setWordWrap(True)
    health_layout.addWidget(window.health_label)
    layout.addWidget(health_frame)

    # === Recent Power Events ===
    events_frame = QFrame()
    events_frame.setObjectName("powerSection")
    events_layout = QVBoxLayout(events_frame)
    events_title = QLabel("Recent Power Events")
    events_title.setObjectName("sectionTitle")
    events_layout.addWidget(events_title)

    window.events_label = QLabel("Loading...")
    window.events_label.setStyleSheet("font-size: 12px;")
    window.events_label.setWordWrap(True)
    events_layout.addWidget(window.events_label)
    layout.addWidget(events_frame)

    # Set the content widget for scroll area
    scroll_area.setWidget(content_widget)
    main_layout.addWidget(scroll_area, 1)

    # Refresh button at the bottom (outside scroll)
    refresh_btn = QPushButton("Refresh")
    refresh_btn.clicked.connect(window._refresh_power_info)
    main_layout.addWidget(refresh_btn)

    return tab


def initialize_power_tab(window):
    """Build the real heavy Power tab UI and replace the placeholder."""
    if getattr(window, '_power_tab_initialized', False):
        return

    try:
        real_power_tab = create_power_tab(window)

        # Replace placeholder at index 5 (Power tab)
        window.main_tabs.blockSignals(True)
        window.main_tabs.removeTab(5)
        window.main_tabs.insertTab(5, real_power_tab, "Power")
        window.main_tabs.blockSignals(False)

        window.main_tabs.setCurrentIndex(5)

        window._power_tab_initialized = True

        # Now populate the actual data
        QTimer.singleShot(20, window._refresh_power_info)
    except Exception as e:
        import traceback
        try:
            error_label = QLabel(f"Error loading Power tab:\n{str(e)}")
            error_label.setStyleSheet("color: #ff6b6b; padding: 20px;")
            window.main_tabs.removeTab(5)
            window.main_tabs.insertTab(5, error_label, "Power")
            window.main_tabs.setCurrentIndex(5)
        except Exception:
            pass


# =============================================================================
# Power Tab Supporting Functions (moved from main.py)
# =============================================================================

def _refresh_power_info(window):
    import psutil
    import subprocess

    try:
        battery = psutil.sensors_battery()

        if not battery:
            window.battery_percent.setText("No Battery Detected")
            window.battery_percent.setStyleSheet("font-size: 22px; font-weight: 600;")
            window.battery_bar.setValue(0)
            window.battery_status.setText("This system does not have a battery (desktop)")
            window.battery_status.setStyleSheet("font-size: 13px;")
            window.battery_time.setText("")
            window.power_plan_label.setText("Power Plan: " + _get_power_plan(window))
            window.throttling_label.setText("CPU Throttling: " + _get_cpu_throttling(window))
            window.health_label.setText("Battery Health: N/A (No battery)")
            window.events_label.setText("No battery events on desktop systems.")
            return

        # Battery status
        try:
            percent = battery.percent
            plugged = battery.power_plugged
            secs = battery.secsleft

            window.battery_percent.setText(f"Battery: {percent:.0f}%")
            window.battery_bar.setValue(int(percent))

            if plugged:
                status = "Plugged In (Charging)" if percent < 100 else "Fully Charged"
                time_left = "Calculating time to full..." if percent < 100 else "Battery is full"
                window.battery_bar.setStyleSheet("QProgressBar { color: #f0f0f0; } QProgressBar::chunk { background-color: #2ecc71; }")
            else:
                status = "On Battery"
                MAX_REASONABLE_SECS = 0xFFFFFF

                if 0 < secs < MAX_REASONABLE_SECS and secs != psutil.POWER_TIME_UNLIMITED:
                    mins = secs // 60
                    time_left = f"~{mins} minutes remaining"
                else:
                    try:
                        bats = wmi.WMI().Win32_Battery()
                        if bats:
                            bat = bats[0]
                            est = getattr(bat, "EstimatedRunTime", 0)
                            if est and 0 < est < 100000:
                                time_left = f"~{est} minutes remaining"
                            else:
                                time_left = "Estimating remaining time..."
                        else:
                            time_left = "Estimating remaining time..."
                    except Exception:
                        time_left = "Estimating remaining time..."
                window.battery_bar.setStyleSheet("QProgressBar { color: #f0f0f0; } QProgressBar::chunk { background-color: #f39c12; }")

            window.battery_status.setText(f"Status: {status}")

            if plugged:
                window.battery_time.setText(f"Time to Full: {time_left}")
            else:
                window.battery_time.setText(f"Time Remaining: {time_left}")
        except Exception as e:
            window.battery_status.setText(f"Status error: {str(e)}")

        # Power Plan
        try:
            plan = _get_power_plan(window)
            window.power_plan_label.setText(f"Power Plan: {plan}")
        except Exception:
            window.power_plan_label.setText("Power Plan: Error retrieving")

        # CPU Throttling
        try:
            throttle = _get_cpu_throttling(window)
            window.throttling_label.setText(f"CPU Throttling: {throttle}")
        except Exception:
            window.throttling_label.setText("CPU Throttling: Error retrieving")

        # Battery Health (WMI)
        try:
            health = _get_battery_health(window)
            window.health_label.setText(f"Battery Health: {health}")
        except Exception:
            window.health_label.setText("Battery Health: Error retrieving")

        # Power Events (WMI)
        try:
            events = _get_recent_power_events(window)
            window.events_label.setText(events)
        except Exception:
            window.events_label.setText("Recent Power Events: Error retrieving")

    except Exception as e:
        window.power_plan_label.setText("Power Plan: Critical error")
        window.throttling_label.setText("CPU Throttling: Critical error")
        window.health_label.setText("Battery Health: Critical error")
        window.events_label.setText("Recent Power Events: Critical error")


def _get_power_plan(window):
    try:
        result = subprocess.run(
            ["powercfg", "/getactivescheme"],
            capture_output=True, text=True, timeout=3, creationflags=subprocess.CREATE_NO_WINDOW
        )
        output = result.stdout.strip()

        if "(" in output:
            return output.split("(", 1)[1].replace(")", "").strip()
        if "GUID:" in output:
            parts = output.split("GUID:", 1)[1].strip().split(None, 1)
            if len(parts) > 1:
                return parts[1].strip()
        if result.returncode != 0:
            return f"Error (code {result.returncode})"
        return "Unknown"
    except Exception as e:
        return f"Unable to read ({str(e)})"


def _get_cpu_throttling(window):
    try:
        freq = psutil.cpu_freq()
        if freq and freq.max > 0:
            current = freq.current
            max_speed = freq.max
            diff = ((max_speed - current) / max_speed) * 100
            if diff > 10:
                return f"Throttled (~{diff:.0f}% below max)"
            return "No significant throttling"
        return "Not reported by this CPU"
    except Exception:
        return "Not available"


def _get_battery_health(window):
    try:
        bats = wmi.WMI().Win32_Battery()
        if not bats:
            return "Not available (no Win32_Battery entry)"

        bat = bats[0]
        design = getattr(bat, "DesignCapacity", 0) or 0
        full = getattr(bat, "FullChargeCapacity", 0) or 0

        if design > 0 and full > 0:
            wear = round((1 - (full / design)) * 100, 1)
            return f"{wear}% wear (Health: {100 - wear:.1f}%)"
        return "Not reported by this hardware (common on many laptops)"
    except Exception as e:
        return f"Not available (WMI: {str(e)})"


def _get_recent_power_events(window):
    try:
        events = list(wmi.WMI().Win32_PowerManagementEvent())[-5:]
        if not events:
            return "No recent power events recorded by Windows."

        lines = []
        for ev in reversed(events):
            event_type = getattr(ev, "EventType", "Unknown")
            time_str = str(getattr(ev, "TimeGenerated", ""))[:19]
            lines.append(f"• {event_type} — {time_str}")
        return "\n".join(lines)
    except Exception as e:
        return f"Could not retrieve power events (WMI: {str(e)})"


def _battery_status_text(window, status_code):
    """Convert WMI BatteryStatus code to readable text."""
    status_map = {
        1: "Discharging",
        2: "Charging",
        3: "Fully Charged",
        4: "Low",
        5: "Critical",
        6: "Charging and Low",
        7: "Charging and Critical",
        8: "Charging and High",
        9: "Undefined",
        10: "Partially Charged",
    }
    return status_map.get(status_code, f"Unknown ({status_code})")
