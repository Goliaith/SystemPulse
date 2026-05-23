"""
Performance tab metric card widgets.

These helpers build the visual cards for CPU, Memory, Disk, Network,
as well as the Temperatures and Other Drives sections.
"""

from PyQt6.QtWidgets import QFrame, QVBoxLayout, QHBoxLayout, QLabel, QProgressBar, QWidget
from PyQt6.QtCore import Qt

from themes import get_theme
from core.trend_graph import MiniTrendGraph


def add_metric_card(window, parent_layout, title, key, color, icon=""):
    """Creates a standard metric card with title, value, progress bar, and mini graph."""
    card = QFrame()
    card.setObjectName("metricCard")
    v = QVBoxLayout(card)
    v.setContentsMargins(14, 10, 14, 10)
    v.setSpacing(6)

    header = QHBoxLayout()
    title_label = QLabel(f"{icon}  {title}" if icon else title)
    title_label.setObjectName("metricTitle")
    value_label = QLabel("--")
    value_label.setObjectName("metricValue")
    value_label.setAlignment(Qt.AlignmentFlag.AlignRight)

    header.addWidget(title_label)
    header.addStretch()
    header.addWidget(value_label)
    v.addLayout(header)

    progress = QProgressBar()
    progress.setMaximum(100)
    progress.setTextVisible(False)
    v.addWidget(progress)

    # Pull graph colors from current theme
    current_theme = get_theme(getattr(window, 'current_theme_name', 'dark'))
    graph_bg = current_theme.get("graph_bg", "#252525")
    graph_grid = current_theme.get("graph_grid", "#333333")

    graph = MiniTrendGraph(max_points=80, color=color, bg_color=graph_bg, grid_color=graph_grid)
    v.addWidget(graph)

    # Seed with two values
    graph.add_value(30)
    graph.add_value(65)

    parent_layout.addWidget(card)

    # Make the card clickable for detailed view
    card.mousePressEvent = lambda e, k=key: window._on_card_clicked(k)

    window.widgets[key] = {
        "value": value_label,
        "bar": progress,
        "graph": graph,
        "container": card
    }


def add_temperature_section(window, parent_layout):
    """Creates the Temperatures section card (populated later by update logic)."""
    card = QFrame()
    card.setObjectName("metricCard")
    v = QVBoxLayout(card)
    v.setContentsMargins(14, 10, 14, 10)
    v.setSpacing(6)

    title = QLabel("🌡️  Temperatures")
    title.setObjectName("metricTitle")
    v.addWidget(title)

    window.temp_labels = {}
    window.temp_container = QWidget()
    temp_layout = QVBoxLayout(window.temp_container)
    temp_layout.setContentsMargins(0, 0, 0, 0)
    temp_layout.setSpacing(3)
    v.addWidget(window.temp_container)

    window.temp_card = card
    card.setVisible(False)  # Hidden until we confirm real sensors exist
    parent_layout.addWidget(card)


def add_other_drives_section(window, parent_layout):
    """Creates the Other Drives section card (populated later by update logic)."""
    card = QFrame()
    card.setObjectName("metricCard")
    v = QVBoxLayout(card)
    v.setContentsMargins(14, 10, 14, 10)
    v.setSpacing(6)

    title = QLabel("💿  Other Drives")
    title.setObjectName("metricTitle")
    v.addWidget(title)

    window.drives_labels = {}
    window.drives_container = QWidget()
    drives_layout = QVBoxLayout(window.drives_container)
    drives_layout.setContentsMargins(0, 0, 0, 0)
    drives_layout.setSpacing(3)
    v.addWidget(window.drives_container)

    window.drives_card = card
    card.setVisible(False)
    parent_layout.addWidget(card)


# =============================================================================
# Performance Update Functions
# These operate on the window's widget state (self.widgets, temp_card, etc.)
# =============================================================================

def update_metric(window, key, percent, text):
    """Update a standard metric card (value, bar, graph)."""
    w = window.widgets.get(key)
    if not w:
        return
    w["value"].setText(text)

    if percent > 85:
        color = "#e74c3c"
    elif percent > 70:
        color = "#f39c12"
    else:
        color = "#2ecc71"

    w["bar"].setStyleSheet(f"QProgressBar::chunk {{ background-color: {color}; }}")
    w["bar"].setValue(int(percent))

    # Always update the graph
    w["graph"].add_value(percent)


def update_temperatures(window, temps: dict):
    """Update the Temperatures section."""
    # Clear previous labels
    for label in window.temp_labels.values():
        label.deleteLater()
    window.temp_labels.clear()

    user_wants_temps = window.settings.get("show_temperatures", True) if hasattr(window, 'settings') else True

    real_temps = {name: temp for name, temp in (temps or {}).items()
                  if isinstance(temp, (int, float))}

    has_sensors = bool(real_temps)

    if has_sensors:
        window._temperatures_available = True

    show_card = user_wants_temps and has_sensors

    if window.temp_card:
        window.temp_card.setVisible(show_card)

    if not show_card:
        return

    layout = window.temp_container.layout()

    for name, temp in real_temps.items():
        if temp < 60:
            color = "#2ecc71"
        elif temp < 80:
            color = "#f1c40f"
        else:
            color = "#e74c3c"

        label = QLabel(f"{name.upper()}: {temp}°C")
        label.setStyleSheet(f"color: {color}; font-size: 13px; padding-left: 4px;")
        layout.addWidget(label)
        window.temp_labels[name] = label


def update_gpu(window, gpu_data: dict):
    """Update the GPU card."""
    w = window.widgets.get("gpu")
    if not w:
        return

    usage = gpu_data.get("usage")
    temp = gpu_data.get("temp")

    has_data = usage is not None

    if has_data:
        window._gpu_available = True

    gpu_card = w.get("container")
    user_wants = window.settings.get("show_gpu", True) if hasattr(window, "settings") else True
    if gpu_card:
        gpu_card.setVisible(user_wants and has_data)

    if not has_data:
        return

    text = f"{usage}%"
    if temp is not None:
        text += f"  •  {temp}°C"

    w["value"].setText(text)

    if usage > 85:
        color = "#e74c3c"
    elif usage > 70:
        color = "#f39c12"
    else:
        color = "#6c5ce7"

    w["bar"].setStyleSheet(f"QProgressBar::chunk {{ background-color: {color}; }}")
    w["bar"].setValue(int(usage))

    w["graph"].add_value(usage)


def update_drives(window, disk_data: dict):
    """Update the Other Drives section."""
    for label in window.drives_labels.values():
        label.deleteLater()
    window.drives_labels.clear()

    others = disk_data.get("others", []) or []
    has_others = len(others) > 0

    if has_others:
        window._other_drives_available = True

    user_wants = window.settings.get("show_other_drives", True) if hasattr(window, "settings") else True

    if window.drives_card:
        window.drives_card.setVisible(user_wants and has_others)

    if not has_others or not user_wants:
        return

    layout = window.drives_container.layout()

    for drive in others:
        mp = drive.get("mountpoint", "?")
        pct = drive.get("usage_percent", 0)
        used = drive.get("used_gb", 0)
        total = drive.get("total_gb", 0)

        if pct > 85:
            color = "#e74c3c"
        elif pct > 70:
            color = "#f39c12"
        else:
            color = "#f0ad4e"

        text = f"{mp}  {pct}%  ({used} / {total} GB)"
        label = QLabel(text)
        label.setStyleSheet(f"color: {color}; font-size: 12px; padding-left: 4px;")
        layout.addWidget(label)
        window.drives_labels[mp] = label
