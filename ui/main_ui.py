"""
Main window UI layout builder.

Contains the skeleton construction of the central widget, header,
QTabWidget with lazy placeholders for all tabs, and the bottom
Settings button.

This used to be the _setup_ui method on SystemPulseWindow.
Extracted to keep the main window class focused on orchestration
rather than UI assembly.
"""

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QTabWidget,
    QPushButton
)

from core.platform import is_windows, supports_feature


def build_main_ui(window):
    """Builds the main central widget, header, tabs, and settings button.

    Sets the following attributes on the window:
      - last_updated
      - _last_update_timestamp
      - main_tabs
      - tasks_tab_placeholder, _tasks_tab_initialized
      - startup_tab_placeholder, _startup_tab_initialized
      - system_info_tab_placeholder, _system_info_tab_initialized
      - network_tab_placeholder, _network_tab_initialized
      - power_tab_placeholder, _power_tab_initialized
    """
    central = QWidget()
    main_layout = QVBoxLayout(central)
    main_layout.setContentsMargins(16, 12, 16, 16)
    main_layout.setSpacing(12)

    # Global header
    header_layout = QHBoxLayout()
    header = QLabel("SystemPulse")
    header.setObjectName("header")
    window.last_updated = QLabel("Last updated: --")
    window.last_updated.setStyleSheet("color: #666666; font-size: 11px;")
    window._last_update_timestamp = 0.0  # Unix timestamp of last successful data update
    header_layout.addWidget(header)
    header_layout.addStretch()
    header_layout.addWidget(window.last_updated)
    main_layout.addLayout(header_layout)

    # Main Tab Widget
    window.main_tabs = QTabWidget()
    # Tab styling now comes from the theme system in themes.py

    # Always connect this — the handler decides whether to lazily create the Tasks tab
    window.main_tabs.currentChanged.connect(window._on_main_tab_changed)

    # Tab 1: Performance Dashboard (existing content)
    from ui.tabs.performance_tab import create_performance_tab
    performance_tab = create_performance_tab(window)
    window.main_tabs.addTab(performance_tab, "Performance")

    # Tab 2: Tasks tab — created lazily on first access for faster startup
    window.tasks_tab_placeholder = QWidget()
    window.main_tabs.addTab(window.tasks_tab_placeholder, "Tasks")
    window._tasks_tab_initialized = False

    # Tab 3: Startup programs — Windows only
    if supports_feature("startup_programs"):
        window.startup_tab_placeholder = QWidget()
        window.main_tabs.addTab(window.startup_tab_placeholder, "Startup")
        window._startup_tab_initialized = False

    # Tab 4: System Information — always available (graceful degradation inside)
    window.system_info_tab_placeholder = QWidget()
    window.main_tabs.addTab(window.system_info_tab_placeholder, "System Info")
    window._system_info_tab_initialized = False

    # Tab 5: Network Connections — works on Linux via psutil
    window.network_tab_placeholder = QWidget()
    window.main_tabs.addTab(window.network_tab_placeholder, "Network")
    window._network_tab_initialized = False

    # Tab 6: Power & Battery — Windows only
    if supports_feature("power_battery"):
        window.power_tab_placeholder = QWidget()
        window.main_tabs.addTab(window.power_tab_placeholder, "Power")
        window._power_tab_initialized = False

    main_layout.addWidget(window.main_tabs, 1)

    # Bottom settings button (global)
    btn_layout = QHBoxLayout()
    btn_layout.addStretch()
    settings_btn = QPushButton("⚙ Settings")
    settings_btn.clicked.connect(window.open_settings)
    btn_layout.addWidget(settings_btn)
    btn_layout.addStretch()
    main_layout.addLayout(btn_layout)

    window.setCentralWidget(central)
    central.setMouseTracking(True)
