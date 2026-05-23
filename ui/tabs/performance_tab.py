"""
Performance Dashboard Tab

Contains the logic to build the main performance monitoring tab
with all the metric cards, scroll area, and layout.
"""

from PyQt6.QtWidgets import QWidget, QVBoxLayout, QScrollArea
from PyQt6.QtCore import Qt

from ui.performance_widgets import (
    add_metric_card,
    add_temperature_section,
    add_other_drives_section,
)


def create_performance_tab(window):
    """
    Creates and returns the Performance dashboard tab.

    This function is responsible for assembling the scrollable area
    and all metric cards using the shared widget helpers.
    """
    tab = QWidget()
    layout = QVBoxLayout(tab)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.setSpacing(12)

    # Scrollable area for metric cards
    scroll_area = QScrollArea()
    scroll_area.setWidgetResizable(True)
    scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    scroll_area.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
    scroll_area.setStyleSheet("QScrollArea { border: none; background: transparent; }")

    scroll_content = QWidget()
    scroll_layout = QVBoxLayout(scroll_content)
    scroll_layout.setContentsMargins(0, 0, 0, 0)
    scroll_layout.setSpacing(12)

    # All metric content — using the extracted widget helpers
    add_metric_card(window, scroll_layout, "CPU", "cpu", "#4a90e2", "🖥️")
    add_metric_card(window, scroll_layout, "RAM", "memory", "#5cb85c", "💾")
    add_metric_card(window, scroll_layout, "Disk I/O", "disk", "#f0ad4e", "💿")
    add_metric_card(window, scroll_layout, "Network", "network", "#d9534f", "🌐")
    add_metric_card(window, scroll_layout, "GPU", "gpu", "#6c5ce7", "🎮")

    if "gpu" in window.widgets:
        window.widgets["gpu"]["container"].setVisible(False)

    add_temperature_section(window, scroll_layout)
    add_other_drives_section(window, scroll_layout)

    scroll_area.setWidget(scroll_content)
    layout.addWidget(scroll_area, 1)

    return tab
