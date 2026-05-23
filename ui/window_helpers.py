"""
Small window behavior helpers extracted from SystemPulseWindow.

These are the remaining "helper" methods that were still living directly
on the main window class after the major tab / tray / settings / history
extractions.

They are bound at runtime via install_window_helpers() so that
existing call sites (self._foo()) continue to work without changes.
"""

from PyQt6.QtCore import QTimer
from PyQt6.QtGui import QGuiApplication
import types


def install_window_helpers(window):
    """Bind the small window helper methods onto the given window instance.

    Call this once early in __init__, after the core systems (resize, tray,
    settings) have been installed.
    """
    window._get_desired_update_interval = types.MethodType(_get_desired_update_interval, window)
    window._restore_last_tab = types.MethodType(_restore_last_tab, window)
    window._maybe_adjust_timer = types.MethodType(_maybe_adjust_timer, window)
    window._ensure_window_on_screen = types.MethodType(_ensure_window_on_screen, window)
    window._on_card_clicked = types.MethodType(_on_card_clicked, window)
    window._update_detail_dialogs = types.MethodType(_update_detail_dialogs, window)

    # Group 1 + 2 (shortcuts, label refresh, icon, theme)
    window._setup_shortcuts = types.MethodType(_setup_shortcuts, window)
    window._refresh_last_updated_label = types.MethodType(_refresh_last_updated_label, window)
    window._load_application_icon = types.MethodType(_load_application_icon, window)
    window.apply_theme = types.MethodType(apply_theme, window)


# =============================================================================
# Implementations (all take explicit `window` as first argument)
# =============================================================================

def _get_desired_update_interval(window) -> int:
    """Compute a context-aware update interval (in milliseconds).

    Slower when:
    - The user is on the Tasks tab
    - The window is not the active/focused window
    - The window is vertically small (less visible content)
    """
    base_map = {"2 seconds": 2000, "5 seconds": 5000}
    base = base_map.get(window.settings.get("update_interval", "2 seconds"), 2000)

    multiplier = 1.0

    # On Tasks tab the performance numbers are secondary
    if window.main_tabs.currentIndex() == 1:   # Tasks tab
        multiplier *= 1.8

    # Window not focused (user working elsewhere)
    if not window.isActiveWindow():
        multiplier *= 2.2

    # Small window (user has shrunk it)
    if window.height() < 420:
        multiplier *= 1.5

    desired = int(base * multiplier)
    # Cap it at a reasonable maximum so it never becomes glacial
    return min(desired, 12000)


def _restore_last_tab(window):
    """Restore the last used tab after the window is visible."""
    last_tab = window.qsettings.value("main/last_tab", 0, type=int)
    if 0 <= last_tab < window.main_tabs.count():
        window.main_tabs.setCurrentIndex(last_tab)

    # Make sure the window is actually visible on screen
    window._ensure_window_on_screen()
    window.raise_()
    window.activateWindow()


def _maybe_adjust_timer(window):
    """Adjust the main performance timer interval if the desired rate changed."""
    if not hasattr(window, 'timer') or not window.timer.isActive():
        return

    desired = window._get_desired_update_interval()
    current = window.timer.interval()
    if abs(current - desired) > 150:   # avoid tiny jitter
        window.timer.setInterval(desired)


def _ensure_window_on_screen(window):
    """Aggressive 'nuclear' version: always guarantee the window is on a visible screen."""
    try:
        pos = window.pos()
        size = window.size()

        screen = QGuiApplication.screenAt(pos)
        if screen is None:
            primary = QGuiApplication.primaryScreen()
            if primary:
                avail = primary.availableGeometry()
                # Place it nicely centered but not dead center (so title bar is clickable)
                target_x = avail.x() + max(40, (avail.width() - size.width()) // 2)
                target_y = avail.y() + max(40, (avail.height() - size.height()) // 2)
                window.move(target_x, target_y)
    except Exception:
        pass  # Best effort — don't crash if screen detection fails


def _on_card_clicked(window, key):
    """Open or bring to front the detail dialog for a metric card."""
    from ui.dialogs import MetricDetailDialog

    if key in window.detail_dialogs and window.detail_dialogs[key].isVisible():
        window.detail_dialogs[key].raise_()
        window.detail_dialogs[key].activateWindow()
        return

    dialog = MetricDetailDialog(key, window, window.monitor)
    window.detail_dialogs[key] = dialog
    dialog.show()


def _update_detail_dialogs(window, stats):
    """Push fresh data to any open detail dialogs."""
    to_remove = []
    for key, dialog in window.detail_dialogs.items():
        if dialog.isVisible():
            dialog.update_data(stats)
        else:
            to_remove.append(key)
    for key in to_remove:
        del window.detail_dialogs[key]


# =============================================================================
# Additional presentation / chrome helpers (group 1 + 2)
# =============================================================================

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QAction, QKeySequence, QIcon
import sys
import time


def _setup_shortcuts(window):
    """Register global keyboard shortcuts for the main window."""
    # F5 - Refresh Now
    refresh_shortcut = QAction(window)
    refresh_shortcut.setShortcut(Qt.Key.Key_F5)
    refresh_shortcut.triggered.connect(window.force_refresh)
    window.addAction(refresh_shortcut)

    # Ctrl + ,  (also F2 as fallback) - Open Settings
    settings_shortcut = QAction(window)
    settings_shortcut.setShortcut(QKeySequence("Ctrl+,"))
    settings_shortcut.triggered.connect(window.open_settings)
    window.addAction(settings_shortcut)

    settings_shortcut_f2 = QAction(window)
    settings_shortcut_f2.setShortcut(Qt.Key.Key_F2)
    settings_shortcut_f2.triggered.connect(window.open_settings)
    window.addAction(settings_shortcut_f2)

    # Ctrl + Q - Quit
    quit_shortcut = QAction(window)
    quit_shortcut.setShortcut(QKeySequence("Ctrl+Q"))
    quit_shortcut.triggered.connect(lambda: (setattr(window, '_force_quit', True), window.close()))
    window.addAction(quit_shortcut)

    # Esc - Hide window to tray
    hide_shortcut = QAction(window)
    hide_shortcut.setShortcut(Qt.Key.Key_Escape)
    hide_shortcut.triggered.connect(window._hide_to_tray)
    window.addAction(hide_shortcut)


def _refresh_last_updated_label(window):
    """Update the 'Last updated' label with relative time and freshness color.

    The 'just now' threshold is adjusted based on the user's chosen update interval
    so the label doesn't flicker too much on 2s updates, while still feeling alive
    on 5s updates.
    """
    if window._last_update_timestamp == 0:
        window.last_updated.setText("Last updated: --")
        window.last_updated.setStyleSheet("color: #666666; font-size: 11px;")
        return

    seconds_ago = time.time() - window._last_update_timestamp

    # Read user's chosen base interval
    chosen = window.settings.get("update_interval", "2 seconds") if hasattr(window, "settings") else "2 seconds"
    base_seconds = 2 if chosen == "2 seconds" else 5

    # "just now" window is roughly one poll cycle
    just_now_threshold = max(2, base_seconds - 1)

    if seconds_ago < just_now_threshold:
        text = "just now"
        color = "#2ecc71"
    elif seconds_ago < 60:
        text = f"{int(seconds_ago)}s ago"
        color = "#2ecc71" if seconds_ago < (base_seconds + 5) else "#f39c12"
    elif seconds_ago < 3600:
        minutes = int(seconds_ago // 60)
        text = f"{minutes}m ago"
        color = "#e67e22"
    else:
        text = "a while ago"
        color = "#7f8c8d"

    window.last_updated.setText(f"Last updated: {text}")
    window.last_updated.setStyleSheet(f"color: {color}; font-size: 11px;")


# --- Theme and icon (moved together with the above as requested) ---

from themes import get_theme, get_stylesheet


def _load_application_icon(window) -> QIcon:
    """Try to load a custom icon.ico. Falls back to default if not found.

    This version is packaging-friendly for PyInstaller (both --onedir and --onefile).
    """
    from pathlib import Path

    candidates = []

    # PyInstaller bundled app
    if getattr(sys, "frozen", False):
        # --onefile case
        if hasattr(sys, "_MEIPASS"):
            base = Path(sys._MEIPASS)
            candidates.extend([
                base / "icon.ico",
                base / "resources" / "icon.ico",
            ])

        # --onedir case (and fallback)
        base = Path(sys.executable).parent
        candidates.extend([
            base / "icon.ico",
            base / "resources" / "icon.ico",
        ])

    # Development / source tree
    try:
        base = Path(__file__).parent
        candidates.extend([
            base / "icon.ico",
            base.parent / "icon.ico",           # GUI_Apps/
            Path.cwd() / "icon.ico",
            Path.cwd() / "Deploy" / "icon.ico",
        ])
    except Exception:
        pass

    for path in candidates:
        if path and path.exists():
            try:
                return QIcon(str(path))
            except Exception:
                continue

    # Fallback to Qt default
    return window.style().standardIcon(window.style().StandardPixmap.SP_ComputerIcon)


def apply_theme(window, theme_name: str):
    """Applies a theme to the application and updates graphs."""
    theme = get_theme(theme_name)
    stylesheet = get_stylesheet(theme)
    window.setStyleSheet(stylesheet)
    window.current_theme_name = theme_name

    if hasattr(window, 'settings'):
        window.settings["theme"] = theme_name

    # Update graphs for the new theme (keeps them looking good)
    if hasattr(window, 'widgets'):
        graph_bg = theme.get("graph_bg", "#252525")
        graph_grid = theme.get("graph_grid", "#333333")

        for widget_data in window.widgets.values():
            if 'graph' in widget_data and hasattr(widget_data['graph'], 'set_colors'):
                widget_data['graph'].set_colors(bg_color=graph_bg, grid_color=graph_grid)
