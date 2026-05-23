"""
Dialog classes extracted from main.py for better organization.

This is the first step in refactoring the monolithic SystemPulseWindow.
"""

from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QDialogButtonBox,
    QScrollArea, QWidget, QProgressBar
)
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QIcon

from ui.helpers import create_value_row

__version__ = "1.0.0"


class MetricDetailDialog(QDialog):
    """Popup dialog showing detailed information for a specific metric."""

    def __init__(self, key: str, parent=None, monitor=None):
        super().__init__(parent)
        self.key = key
        self.monitor = monitor
        self.setWindowTitle(self._get_title(key))
        self.setMinimumSize(360, 340)
        self.resize(420, 460)

        # The dialog now inherits styling from the main application's current theme
        # (applied globally via apply_theme). We only keep minimal local overrides.

        self.layout = QVBoxLayout(self)
        self.layout.setContentsMargins(18, 18, 18, 18)
        self.layout.setSpacing(12)

        # Scroll area
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.scroll.setStyleSheet("QScrollArea { border: none; background: transparent; }")
        self.layout.addWidget(self.scroll)

        self.content_widget = QWidget()
        self.content_layout = QVBoxLayout(self.content_widget)
        self.content_layout.setContentsMargins(6, 6, 6, 6)
        self.content_layout.setSpacing(8)
        self.scroll.setWidget(self.content_widget)

        # Close button
        button_box = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        button_box.rejected.connect(self.close)
        self.layout.addWidget(button_box)

        # Show loading message until first data arrives
        loading = QLabel("Loading data...")
        loading.setObjectName("muted")
        loading.setStyleSheet("font-style: italic;")
        self.content_layout.addWidget(loading)

    def _get_title(self, key: str) -> str:
        titles = {
            "cpu": "CPU - Per Core Usage",
            "memory": "Memory Details",
            "disk": "Disk I/O Details",
            "network": "Network Details",
            "gpu": "GPU Details",
            "temperatures": "Temperature Sensors",
        }
        return titles.get(key, key.title())

    def update_data(self, stats: dict):
        """Refresh the dialog content with latest stats."""
        # Clear previous widgets
        while self.content_layout.count():
            item = self.content_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        if self.key == "cpu":
            self._build_cpu_view(stats)
        elif self.key == "memory":
            self._build_memory_view(stats)
        elif self.key == "disk":
            self._build_disk_view(stats)
        elif self.key == "network":
            self._build_network_view(stats)
        elif self.key == "gpu":
            self._build_gpu_view(stats)
        elif self.key == "temperatures":
            self._build_temperatures_view(stats)
        else:
            label = QLabel(f"More detailed information for {self.key} will be added in a future update.")
            label.setWordWrap(True)
            label.setStyleSheet("color: #888888; font-size: 13px;")
            self.content_layout.addWidget(label)

        self.adjustSize()

    def _build_cpu_view(self, stats: dict):
        cpu = stats.get("cpu", {})
        per_core = cpu.get("per_core", [])
        logical = cpu.get("logical_cores", len(per_core))
        physical = cpu.get("physical_cores", logical)

        # === Historical Trend (using new HistoryManager) ===
        try:
            parent_window = self.parent()
            if hasattr(parent_window, 'history'):
                history_data = parent_window.history.get_recent("cpu", minutes=60)
                if history_data:
                    hist_values = [v for _, v in history_data]
                    trend_label = QLabel("CPU Usage — Last 60 Minutes")
                    trend_label.setObjectName("muted")
                    trend_label.setStyleSheet("font-size: 12px; margin-top: 8px; margin-bottom: 4px;")
                    self.content_layout.addWidget(trend_label)

                    from core.trend_graph import MiniTrendGraph
                    parent_window = self.parent()
                    accent = "#4a90e2"
                    if hasattr(parent_window, "current_theme_name"):
                        from themes import get_theme
                        accent = get_theme(parent_window.current_theme_name).get("accent", accent)
                    trend = MiniTrendGraph(max_points=60, color=accent)
                    trend.load_history(hist_values)
                    trend.setFixedHeight(52)
                    self.content_layout.addWidget(trend)
                    self.content_layout.addSpacing(12)
        except Exception:
            pass  # History loading is optional and should never break the dialog

        header = QLabel(
            f"{logical} Logical Threads  •  {physical} Physical Cores\n"
            f"(2 Performance + 8 Efficiency + 2 Low Power)"
        )
        header.setObjectName("muted")
        header.setStyleSheet("font-size: 12px; margin-bottom: 12px;")
        self.content_layout.addWidget(header)

        if not per_core:
            label = QLabel("No per-core data available.")
            self.content_layout.addWidget(label)
            return

        for i, usage in enumerate(per_core):
            row = QHBoxLayout()

            # Smarter labeling for hybrid CPUs (Meteor Lake / Arrow Lake style)
            if i < 4:
                p_core = i // 2
                thread = i % 2
                label_text = f"P-Core {p_core} (T{thread})"
            elif i < 12:
                e_core = i - 4
                label_text = f"E-Core {e_core}"
            else:
                lpe_core = i - 12
                label_text = f"LPE {lpe_core}"

            core_label = QLabel(label_text)
            core_label.setMinimumWidth(95)

            bar = QProgressBar()
            bar.setMaximum(100)
            bar.setValue(int(usage))
            bar.setTextVisible(True)
            bar.setFormat(f"{usage:.1f}%")

            if usage > 85:
                color = "#e74c3c"
            elif usage > 70:
                color = "#f39c12"
            else:
                color = "#2ecc71"
            bar.setStyleSheet(f"QProgressBar::chunk {{ background-color: {color}; }}")

            row.addWidget(core_label)
            row.addWidget(bar)
            self.content_layout.addLayout(row)
            self.content_layout.addSpacing(3)

    def _build_memory_view(self, stats: dict):
        mem = stats.get("memory", {})

        usage = mem.get("percent", 0)

        # Historical trend for memory (last 60 min)
        try:
            parent_window = self.parent()
            if hasattr(parent_window, 'history'):
                history_data = parent_window.history.get_recent("memory", minutes=60)
                if history_data:
                    hist_values = [v for _, v in history_data]
                    trend_label = QLabel("Memory Usage — Last 60 Minutes")
                    trend_label.setObjectName("muted")
                    trend_label.setStyleSheet("font-size: 12px; margin-top: 8px; margin-bottom: 4px;")
                    self.content_layout.addWidget(trend_label)

                    from core.trend_graph import MiniTrendGraph
                    parent_window = self.parent()
                    accent = "#5cb85c"
                    if hasattr(parent_window, "current_theme_name"):
                        from themes import get_theme
                        accent = get_theme(parent_window.current_theme_name).get("accent", accent)
                    trend = MiniTrendGraph(max_points=60, color=accent)
                    trend.load_history(hist_values)
                    trend.setFixedHeight(52)
                    self.content_layout.addWidget(trend)
                    self.content_layout.addSpacing(12)
        except Exception:
            pass

        bar = QProgressBar()
        bar.setMaximum(100)
        bar.setValue(int(usage))
        bar.setFormat(f"Memory Usage: {usage}%")
        if usage > 85:
            bar.setStyleSheet("QProgressBar::chunk { background-color: #e74c3c; }")
        elif usage > 70:
            bar.setStyleSheet("QProgressBar::chunk { background-color: #f39c12; }")
        else:
            bar.setStyleSheet("QProgressBar::chunk { background-color: #2ecc71; }")
        self.content_layout.addWidget(bar)

        # Nicer structured rows
        self.content_layout.addWidget(create_value_row("Total", f"{mem.get('total_gb', 0)} GB"))
        self.content_layout.addWidget(create_value_row("Used", f"{mem.get('used_gb', 0)} GB"))
        self.content_layout.addWidget(create_value_row("Available", f"{mem.get('available_gb', 0)} GB"))
        self.content_layout.addWidget(create_value_row("Cached", f"{mem.get('cached_gb', 0)} GB"))
        self.content_layout.addWidget(create_value_row("Shared", f"{mem.get('shared_gb', 0)} GB"))
        self.content_layout.addWidget(create_value_row("Buffers", f"{mem.get('buffers_gb', 0)} GB"))

        if "active_gb" in mem:
            self.content_layout.addWidget(create_value_row("Active", f"{mem.get('active_gb', 0)} GB"))
        if "inactive_gb" in mem:
            self.content_layout.addWidget(create_value_row("Inactive", f"{mem.get('inactive_gb', 0)} GB"))

    def _build_disk_view(self, stats: dict):
        disk = stats.get("disk", {})
        read = disk.get("read_mb_s", 0)
        write = disk.get("write_mb_s", 0)
        total_read = disk.get("total_read_mb", 0)
        total_write = disk.get("total_write_mb", 0)
        read_count = disk.get("read_count", 0)
        write_count = disk.get("write_count", 0)

        # Current speeds with bars
        read_bar = QProgressBar()
        read_bar.setMaximum(100)
        read_bar.setValue(min(int(read), 100))
        read_bar.setFormat(f"Read: {read} MB/s")
        read_bar.setStyleSheet("QProgressBar::chunk { background-color: #3498db; }")

        write_bar = QProgressBar()
        write_bar.setMaximum(100)
        write_bar.setValue(min(int(write), 100))
        write_bar.setFormat(f"Write: {write} MB/s")
        write_bar.setStyleSheet("QProgressBar::chunk { background-color: #9b59b6; }")

        self.content_layout.addWidget(read_bar)
        self.content_layout.addWidget(write_bar)

        # Session totals in clean rows
        self.content_layout.addSpacing(12)
        self.content_layout.addWidget(create_value_row("Total Read", f"{total_read} MB"))
        self.content_layout.addWidget(create_value_row("Total Write", f"{total_write} MB"))
        self.content_layout.addSpacing(8)
        self.content_layout.addWidget(create_value_row("Read Ops", f"{read_count:,}"))
        self.content_layout.addWidget(create_value_row("Write Ops", f"{write_count:,}"))

    def _build_network_view(self, stats: dict):
        net = stats.get("network", {})
        up = net.get("upload_kbps", 0)
        down = net.get("download_kbps", 0)
        total_up = net.get("total_uploaded_mb", 0)
        total_down = net.get("total_downloaded_mb", 0)

        up_bar = QProgressBar()
        up_bar.setMaximum(100)
        up_bar.setValue(min(int(up / 10), 100))
        up_bar.setFormat(f"Upload: {up} KB/s")
        up_bar.setStyleSheet("QProgressBar::chunk { background-color: #e67e22; }")

        down_bar = QProgressBar()
        down_bar.setMaximum(100)
        down_bar.setValue(min(int(down / 10), 100))
        down_bar.setFormat(f"Download: {down} KB/s")
        down_bar.setStyleSheet("QProgressBar::chunk { background-color: #27ae60; }")

        self.content_layout.addWidget(up_bar)
        self.content_layout.addWidget(down_bar)

        self.content_layout.addSpacing(12)
        self.content_layout.addWidget(create_value_row("Total Uploaded", f"{total_up} MB"))
        self.content_layout.addWidget(create_value_row("Total Downloaded", f"{total_down} MB"))
        self.content_layout.addSpacing(8)
        self.content_layout.addWidget(create_value_row("Packets Sent", f"{net.get('packets_sent', 0):,}"))
        self.content_layout.addWidget(create_value_row("Packets Received", f"{net.get('packets_recv', 0):,}"))
        self.content_layout.addSpacing(8)
        self.content_layout.addWidget(create_value_row("Errors In/Out", f"{net.get('errin', 0)} / {net.get('errout', 0)}"))
        self.content_layout.addWidget(create_value_row("Dropped In/Out", f"{net.get('dropin', 0)} / {net.get('dropout', 0)}"))

    def _build_gpu_view(self, stats: dict):
        gpu = stats.get("gpu", {})
        usage = gpu.get("usage")
        temp = gpu.get("temp")
        power = gpu.get("power")
        core_clock = gpu.get("core_clock")
        mem_clock = gpu.get("memory_clock")
        fan = gpu.get("fan")
        mem_used = gpu.get("memory_used")
        mem_total = gpu.get("memory_total")

        if all(v is None for v in [usage, temp, power, core_clock, mem_clock, fan, mem_used]):
            label = QLabel("No GPU sensor data available.\n(Libre Hardware Monitor recommended)")
            label.setStyleSheet("color: #888888;")
            self.content_layout.addWidget(label)
            return

        if usage is not None:
            bar = QProgressBar()
            bar.setMaximum(100)
            bar.setValue(int(usage))
            bar.setFormat(f"GPU Usage: {usage}%")
            if usage > 85:
                bar.setStyleSheet("QProgressBar::chunk { background-color: #e74c3c; }")
            elif usage > 70:
                bar.setStyleSheet("QProgressBar::chunk { background-color: #f39c12; }")
            else:
                bar.setStyleSheet("QProgressBar::chunk { background-color: #8e44ad; }")
            self.content_layout.addWidget(bar)

        self.content_layout.addSpacing(10)

        if temp is not None:
            color = "#2ecc71" if temp < 60 else "#f1c40f" if temp < 80 else "#e74c3c"
            self.content_layout.addWidget(create_value_row("Temperature", f"{temp}°C", color))

        if power is not None:
            self.content_layout.addWidget(create_value_row("Power", f"{power} W"))

        if core_clock is not None:
            self.content_layout.addWidget(create_value_row("Core Clock", f"{core_clock} MHz"))

        if mem_clock is not None:
            self.content_layout.addWidget(create_value_row("Memory Clock", f"{mem_clock} MHz"))

        if fan is not None:
            self.content_layout.addWidget(create_value_row("Fan Speed", f"{fan} RPM"))

        if mem_used is not None and mem_total is not None:
            self.content_layout.addWidget(create_value_row("VRAM", f"{mem_used} / {mem_total} MB"))
        elif mem_used is not None:
            self.content_layout.addWidget(create_value_row("VRAM Used", f"{mem_used} MB"))

    def _build_temperatures_view(self, stats: dict):
        temps = stats.get("temperatures", {}) or {}

        if not temps:
            label = QLabel("No temperature sensors detected.")
            label.setStyleSheet("color: #888888;")
            self.content_layout.addWidget(label)
            return

        # Sort by temperature descending (hottest first)
        sorted_temps = sorted(
            [(name, temp) for name, temp in temps.items() if isinstance(temp, (int, float))],
            key=lambda x: x[1],
            reverse=True
        )

        for name, temp in sorted_temps:
            color = "#2ecc71" if temp < 60 else "#f1c40f" if temp < 80 else "#e74c3c"
            self.content_layout.addWidget(create_value_row(name, f"{temp}°C", color))


class AboutDialog(QDialog):
    """Simple About dialog for SystemPulse."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("About SystemPulse")
        self.setFixedSize(380, 260)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(12)

        # Icon + Title
        header = QHBoxLayout()
        icon_label = QLabel()
        icon = parent._load_application_icon() if parent else QIcon()
        if not icon.isNull():
            pix = icon.pixmap(48, 48)
            icon_label.setPixmap(pix)
        header.addWidget(icon_label)

        title = QLabel("SystemPulse")
        title.setStyleSheet("font-size: 20px; font-weight: 600;")
        header.addWidget(title)
        header.addStretch()
        layout.addLayout(header)

        # Version and description
        version_label = QLabel(f"Version {__version__}")
        version_label.setStyleSheet("color: #888888; font-size: 12px;")
        layout.addWidget(version_label)

        desc = QLabel(
            "A lightweight, modern system monitor for Windows.\n"
            "Real-time CPU, memory, disk, network, GPU and temperature monitoring\n"
            "with history, alerts, and detailed views."
        )
        desc.setWordWrap(True)
        desc.setStyleSheet("font-size: 13px; margin-top: 6px;")
        layout.addWidget(desc)

        layout.addStretch()

        # Buttons
        button_box = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok)
        button_box.accepted.connect(self.accept)
        layout.addWidget(button_box)
