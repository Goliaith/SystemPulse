"""
Tab change handling and lazy initialization logic.

Extracted from SystemPulseWindow._on_main_tab_changed to keep the
main window class focused on high-level coordination.
"""

from PyQt6.QtCore import QTimer

from ui.tabs.tasks_tab import initialize_tasks_tab
from ui.tabs.startup_tab import initialize_startup_tab
from ui.tabs.system_info_tab import initialize_system_info_tab
from ui.tabs.network_tab import initialize_network_tab
from ui.tabs.power_tab import initialize_power_tab


def on_tab_changed(window, index: int):
    """Handle main tab changes: save preference, manage Tasks live refresh,
    and lazily initialize heavy tabs on first visit.
    """
    # Save current tab for next launch
    window.qsettings.setValue("main/last_tab", index)
    window.qsettings.sync()

    if window.main_tabs.tabText(index) == "Tasks":
        if not getattr(window, '_tasks_tab_initialized', False):
            # Defer the actual heavy creation + tab replacement.
            # Doing removeTab/insertTab synchronously inside currentChanged
            # can leave the tab visually disabled/grayed out.
            QTimer.singleShot(0, lambda: initialize_tasks_tab(window))

        # Only start live refresh if the user manually checks the box
        if hasattr(window, 'task_live_refresh') and window.task_live_refresh.isChecked():
            window.task_refresh_timer.start(1000)
            window.spinner_timer.start(80)
    else:
        if hasattr(window, 'task_refresh_timer'):
            window.task_refresh_timer.stop()
        if hasattr(window, 'spinner_timer'):
            window.spinner_timer.stop()
        if hasattr(window, 'refresh_spinner'):
            window.refresh_spinner.setText("")

    # Lazy creation for heavy tabs on first visit (major startup win)
    tab_text = window.main_tabs.tabText(index)

    if tab_text == "Startup" and not getattr(window, '_startup_tab_initialized', False):
        QTimer.singleShot(0, lambda: initialize_startup_tab(window))

    elif tab_text == "System Info" and not getattr(window, '_system_info_tab_initialized', False):
        QTimer.singleShot(0, lambda: initialize_system_info_tab(window))

    elif tab_text == "Network" and not getattr(window, '_network_tab_initialized', False):
        QTimer.singleShot(0, lambda: initialize_network_tab(window))

    elif tab_text == "Power" and not getattr(window, '_power_tab_initialized', False):
        QTimer.singleShot(0, lambda: initialize_power_tab(window))

    # Re-evaluate main timer speed when the user switches tabs
    window._maybe_adjust_timer()
