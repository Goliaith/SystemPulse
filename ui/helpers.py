"""
Small shared UI helper functions.

Extracted from the monolithic SystemPulseWindow to reduce coupling
and eliminate the need for extracted dialogs/tabs to reach into the main window.
"""

from PyQt6.QtWidgets import QHBoxLayout, QLabel, QWidget
from PyQt6.QtCore import Qt


def create_value_row(label: str, value: str, value_color: str = None) -> QWidget:
    """Creates a nicely styled label + value row.

    Used by System Info sections and MetricDetailDialog.
    """
    row = QHBoxLayout()
    row.setContentsMargins(0, 3, 0, 3)
    row.setSpacing(8)

    lbl = QLabel(label)
    lbl.setObjectName("muted")
    lbl.setStyleSheet("font-size: 13px;")
    lbl.setMinimumWidth(130)

    val = QLabel(str(value))
    if value_color:
        val.setStyleSheet(f"font-size: 14px; font-family: monospace; font-weight: 500; color: {value_color};")
    else:
        val.setStyleSheet("font-size: 14px; font-family: monospace; font-weight: 500;")

    row.addWidget(lbl)
    row.addStretch()
    row.addWidget(val)

    container = QWidget()
    container.setLayout(row)
    return container
