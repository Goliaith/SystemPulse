from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QComboBox,
    QCheckBox, QDialogButtonBox, QGroupBox, QSpinBox, QTabWidget, QWidget
)
from PyQt6.QtCore import QSettings

class SettingsDialog(QDialog):
    def __init__(self, current_visibility=None, gpu_available=True, other_drives_available=True,
                 temperatures_available=True, parent=None):
        super().__init__(parent)
        self.setWindowTitle("SystemPulse Settings")
        self.setFixedSize(360, 480)

        self.settings = QSettings("SystemPulse", "Config")
        self.visibility = current_visibility or {}
        self.gpu_available = gpu_available
        self.other_drives_available = other_drives_available
        self.temperatures_available = temperatures_available

        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(15, 15, 15, 15)
        main_layout.setSpacing(10)

        tab_widget = QTabWidget()

        # ====================== TAB 1: General ======================
        general_tab = QWidget()
        general_layout = QVBoxLayout(general_tab)
        general_layout.setContentsMargins(15, 15, 15, 15)
        general_layout.setSpacing(12)

        # Update Interval
        interval_group = QGroupBox("Update Frequency")
        interval_layout = QVBoxLayout()
        self.interval_combo = QComboBox()
        self.interval_combo.addItems(["2 seconds", "5 seconds"])
        self.interval_combo.setCurrentText(
            self.settings.value("update_interval", "2 seconds")
        )
        interval_layout.addWidget(self.interval_combo)
        interval_group.setLayout(interval_layout)
        general_layout.addWidget(interval_group)

        # Startup Behavior
        startup_group = QGroupBox("Startup Behavior")
        startup_layout = QVBoxLayout()

        self.start_minimized = QCheckBox("Start minimized to tray")
        self.start_minimized.setChecked(
            self.settings.value("start_minimized", True, type=bool)
        )
        startup_layout.addWidget(self.start_minimized)

        self.always_on_top = QCheckBox("Always on top")
        self.always_on_top.setChecked(
            self.settings.value("always_on_top", False, type=bool)
        )
        startup_layout.addWidget(self.always_on_top)

        startup_group.setLayout(startup_layout)
        general_layout.addWidget(startup_group)

        # Performance Behavior
        perf_group = QGroupBox("Performance")
        perf_layout = QVBoxLayout()

        self.pause_when_hidden = QCheckBox("Pause updates when window is minimized/hidden")
        self.pause_when_hidden.setChecked(
            self.settings.value("pause_when_hidden", True, type=bool)
        )
        perf_layout.addWidget(self.pause_when_hidden)

        perf_group.setLayout(perf_layout)
        general_layout.addWidget(perf_group)

        # Appearance / Theme
        appearance_group = QGroupBox("Appearance")
        appearance_layout = QVBoxLayout()

        self.theme_combo = QComboBox()
        self.theme_combo.addItems(["Dark", "Blue", "Warm"])
        current_theme = self.settings.value("theme", "dark").capitalize()
        idx = self.theme_combo.findText(current_theme)
        if idx >= 0:
            self.theme_combo.setCurrentIndex(idx)

        appearance_layout.addWidget(QLabel("Theme:"))
        appearance_layout.addWidget(self.theme_combo)

        appearance_group.setLayout(appearance_layout)
        general_layout.addWidget(appearance_group)

        general_layout.addStretch()
        tab_widget.addTab(general_tab, "General")

        # ====================== TAB 2: Metrics ======================
        metrics_tab = QWidget()
        metrics_layout = QVBoxLayout(metrics_tab)
        metrics_layout.setContentsMargins(15, 15, 15, 15)
        metrics_layout.setSpacing(8)

        metrics_group = QGroupBox("Visible Metrics")
        metrics_inner_layout = QVBoxLayout()

        # Smart defaulting for metric visibility:
        # - Normal metrics (CPU/RAM/Disk/Network): default to ticked if the key has never been set.
        # - Hardware-dependent metrics (GPU / Other Drives / Temperatures):
        #     If the key has never been set, default based on live detection:
        #       - detected on this machine → ticked (True)
        #       - NOT detected (e.g. this laptop has no GPU sensors, no extra drives, no temps) → unticked (False)
        #     Once the user has saved a choice (even "off"), it is respected forever.
        #     The user can still manually tick them to enable the monitors later when Libre/OpenHardwareMonitor is running.
        normal_keys = ["cpu", "ram", "disk", "network"]
        hardware_keys = {
            "gpu": self.gpu_available,
            "other_drives": self.other_drives_available,
            "temperatures": self.temperatures_available,
        }

        for key in normal_keys:
            if self.settings.value(key) is None:
                self.settings.setValue(key, True)

        for key, detected in hardware_keys.items():
            if self.settings.value(key) is None:
                self.settings.setValue(key, bool(detected))

        self.checkboxes = {}
        for metric in ["CPU", "RAM", "Disk", "Network", "GPU", "Other Drives", "Temperatures"]:
            if metric == "GPU":
                internal_key = "gpu"
                label = "GPU (usage & temp)" if self.gpu_available else "GPU (requires Libre Hardware Monitor)"
            elif metric == "Other Drives":
                internal_key = "other_drives"
                label = "Other Drives" if self.other_drives_available else "Other Drives (none detected)"
            elif metric == "Temperatures":
                internal_key = "temperatures"
                label = "Temperatures" if self.temperatures_available else "Temperatures (requires Libre Hardware Monitor)"
            else:
                internal_key = metric.lower()
                label = metric

            cb = QCheckBox(label)
            # Prefer the value passed in current_visibility (authoritative at open time).
            # Fall back to QSettings (which the ensure above has already made correct).
            # Treat an explicit None in visibility as "use the (now smart) persisted value".
            if internal_key in self.visibility and self.visibility[internal_key] is not None:
                cb.setChecked(bool(self.visibility[internal_key]))
            else:
                cb.setChecked(self.settings.value(internal_key, True, type=bool))
            cb.setEnabled(True)

            self.checkboxes[internal_key] = cb
            metrics_inner_layout.addWidget(cb)

        # Helpful note
        tip = QLabel(
            "Tip: On Windows, GPU usage, temperatures, and some sensors require "
            "Libre Hardware Monitor or Open Hardware Monitor (free) to be running."
        )
        tip.setWordWrap(True)
        tip.setStyleSheet("color: #888888; font-size: 11px; margin-top: 8px;")
        metrics_inner_layout.addWidget(tip)

        metrics_group.setLayout(metrics_inner_layout)
        metrics_layout.addWidget(metrics_group)
        metrics_layout.addStretch()
        tab_widget.addTab(metrics_tab, "Metrics")

        # ====================== TAB 3: Notifications ======================
        notif_tab = QWidget()
        notif_layout = QVBoxLayout(notif_tab)
        notif_layout.setContentsMargins(15, 15, 15, 15)
        notif_layout.setSpacing(10)

        notif_group = QGroupBox("Alerts")
        notif_inner = QVBoxLayout()
        notif_inner.setSpacing(8)

        self.enable_notifications = QCheckBox("Enable tray notifications")
        self.enable_notifications.setChecked(
            self.settings.value("notifications_enabled", False, type=bool)
        )
        notif_inner.addWidget(self.enable_notifications)

        self.thresholds = {}

        for metric, default, unit in [
            ("CPU", 85, "%"),
            ("RAM", 85, "%"),
            ("GPU", 85, "%"),
            ("Temperature", 85, "°C"),
        ]:
            row = QHBoxLayout()
            label = QLabel(f"{metric} threshold:")
            spin = QSpinBox()
            spin.setRange(50, 100) if metric != "Temperature" else spin.setRange(60, 105)
            spin.setValue(self.settings.value(f"{metric.lower()}_threshold", default, type=int))
            spin.setSuffix(f" {unit}")
            spin.setFixedWidth(80)

            row.addWidget(label)
            row.addStretch()
            row.addWidget(spin)
            notif_inner.addLayout(row)

            self.thresholds[metric.lower()] = spin

        notif_group.setLayout(notif_inner)
        notif_layout.addWidget(notif_group)
        notif_layout.addStretch()
        tab_widget.addTab(notif_tab, "Notifications")

        main_layout.addWidget(tab_widget)

        button_box = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel
        )
        button_box.accepted.connect(self.accept)
        button_box.rejected.connect(self.reject)
        main_layout.addWidget(button_box)

    def accept(self):
        self.settings.setValue("update_interval", self.interval_combo.currentText())
        self.settings.setValue("start_minimized", self.start_minimized.isChecked())
        self.settings.setValue("always_on_top", self.always_on_top.isChecked())

        for key, cb in self.checkboxes.items():
            self.settings.setValue(key, cb.isChecked())

        # Notification settings
        self.settings.setValue("notifications_enabled", self.enable_notifications.isChecked())
        for key, spin in self.thresholds.items():
            self.settings.setValue(f"{key}_threshold", spin.value())

        # Performance settings
        self.settings.setValue("pause_when_hidden", self.pause_when_hidden.isChecked())

        # Appearance
        theme_name = self.theme_combo.currentText().lower()
        self.settings.setValue("theme", theme_name)

        self.settings.sync()
        super().accept()

    def get_settings(self):
        return {
            "update_interval": self.settings.value("update_interval", "2 seconds"),
            "show_cpu": self.settings.value("cpu", True, type=bool),
            "show_ram": self.settings.value("ram", True, type=bool),
            "show_disk": self.settings.value("disk", True, type=bool),
            "show_network": self.settings.value("network", True, type=bool),
            "show_gpu": self.settings.value("gpu", True, type=bool),
            "show_other_drives": self.settings.value("other_drives", True, type=bool),
            "show_temperatures": self.settings.value("temperatures", True, type=bool),
            "start_minimized": self.settings.value("start_minimized", True, type=bool),
            "always_on_top": self.settings.value("always_on_top", False, type=bool),

            # Notifications
            "notifications_enabled": self.settings.value("notifications_enabled", False, type=bool),
            "cpu_threshold": self.settings.value("cpu_threshold", 85, type=int),
            "ram_threshold": self.settings.value("ram_threshold", 85, type=int),
            "gpu_threshold": self.settings.value("gpu_threshold", 85, type=int),
            "temperature_threshold": self.settings.value("temperature_threshold", 85, type=int),

            # Performance
            "pause_when_hidden": self.settings.value("pause_when_hidden", True, type=bool),

            # Appearance
            "theme": self.settings.value("theme", "dark"),
        }


def load_app_settings() -> dict:
    """
    Lightweight settings loader used at application startup.

    This avoids instantiating the full SettingsDialog (which builds a large
    tabbed UI with many widgets). It only reads from QSettings.
    """
    settings = QSettings("SystemPulse", "Config")

    # Robust default for metric visibility: force True if the key has never been set
    # (prevents cards/graphs from being "default unticked" after settings corruption or first run)
    # Hardware availability affects only card population / labels, never the persisted
    # user preference for the three optional monitors (GPU, Temperatures, Other Drives).
    visibility_defaults = {}
    for key in ["cpu", "ram", "disk", "network", "gpu", "other_drives", "temperatures"]:
        if settings.value(key) is None:
            settings.setValue(key, True)
            visibility_defaults[key] = True
        else:
            visibility_defaults[key] = settings.value(key, True, type=bool)

    return {
        "update_interval": settings.value("update_interval", "2 seconds"),
        "show_cpu": visibility_defaults["cpu"],
        "show_ram": visibility_defaults["ram"],
        "show_disk": visibility_defaults["disk"],
        "show_network": visibility_defaults["network"],
        "show_gpu": visibility_defaults["gpu"],
        "show_other_drives": visibility_defaults["other_drives"],
        "show_temperatures": visibility_defaults["temperatures"],
        "start_minimized": settings.value("start_minimized", True, type=bool),
        "always_on_top": settings.value("always_on_top", False, type=bool),

        # Notifications
        "notifications_enabled": settings.value("notifications_enabled", False, type=bool),
        "cpu_threshold": settings.value("cpu_threshold", 85, type=int),
        "ram_threshold": settings.value("ram_threshold", 85, type=int),
        "gpu_threshold": settings.value("gpu_threshold", 85, type=int),
        "temperature_threshold": settings.value("temperature_threshold", 85, type=int),

        # Performance
        "pause_when_hidden": settings.value("pause_when_hidden", True, type=bool),

        # Appearance
        "theme": settings.value("theme", "dark"),
    }