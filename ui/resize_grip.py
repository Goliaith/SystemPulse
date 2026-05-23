"""
Custom resize grip for borderless / custom-chrome windows.

Gives the user a wider (configurable) grab margin around the edges of the
main window so they can resize it even when the native title bar is hidden
or the window has a completely custom look.

Usage:
    from ui.resize_grip import install_resize_grip
    install_resize_grip(my_main_window)
"""

from PyQt6.QtCore import Qt
import types


def install_resize_grip(window):
    """Install custom resize grip behavior on the given QMainWindow instance.

    This sets the required state attributes and replaces the mouse event
    handlers with versions that implement the wider grab area.

    Call this once early in the window's __init__ (after the object exists
    but before show() / event loop starts).
    """
    # --- State (same names and defaults as before for full compatibility) ---
    window.RESIZE_MARGIN = 4
    window._resizing = False
    window._resize_edge = None
    window._drag_start_pos = None
    window._drag_start_geometry = None

    # Save originals so we can forward events we don't handle ourselves
    window._orig_mouse_press = window.mousePressEvent
    window._orig_mouse_move = window.mouseMoveEvent
    window._orig_mouse_release = window.mouseReleaseEvent

    # Bind our handlers as real methods on the instance.
    # types.MethodType is required so that Qt's event dispatch sees proper
    # bound methods and the functions receive the window as their first arg.
    window.mousePressEvent = types.MethodType(_mouse_press, window)
    window.mouseMoveEvent = types.MethodType(_mouse_move, window)
    window.mouseReleaseEvent = types.MethodType(_mouse_release, window)

    # Also expose the helpers (mostly for internal use / debugging)
    window._get_resize_edge = types.MethodType(_get_resize_edge, window)
    window._set_resize_cursor = types.MethodType(_set_resize_cursor, window)
    window._perform_resize = types.MethodType(_perform_resize, window)


# =============================================================================
# Internal implementations
# All functions take the window instance as the first explicit argument.
# =============================================================================

def _mouse_press(window, event):
    if event.button() == Qt.MouseButton.LeftButton:
        edge = window._get_resize_edge(event.pos())
        if edge:
            window._resizing = True
            window._resize_edge = edge
            window._drag_start_pos = event.globalPosition().toPoint()
            window._drag_start_geometry = window.geometry()
            event.accept()
            return
    # Not a resize edge — let the original handler run
    window._orig_mouse_press(event)


def _mouse_move(window, event):
    if window._resizing and window._resize_edge:
        window._perform_resize(event.globalPosition().toPoint())
        event.accept()
        return

    # Update cursor when hovering near edges
    edge = window._get_resize_edge(event.pos())
    window._set_resize_cursor(edge)
    window._orig_mouse_move(event)


def _mouse_release(window, event):
    if window._resizing:
        window._resizing = False
        window._resize_edge = None
        window.unsetCursor()
        event.accept()
        return
    window._orig_mouse_release(event)


def _get_resize_edge(window, pos):
    """Return which edge/corner the mouse is on within the resize margin."""
    rect = window.rect()
    margin = window.RESIZE_MARGIN

    left = pos.x() <= margin
    right = pos.x() >= rect.width() - margin
    top = pos.y() <= margin
    bottom = pos.y() >= rect.height() - margin

    if left and top:
        return "top-left"
    elif right and top:
        return "top-right"
    elif left and bottom:
        return "bottom-left"
    elif right and bottom:
        return "bottom-right"
    elif left:
        return "left"
    elif right:
        return "right"
    elif top:
        return "top"
    elif bottom:
        return "bottom"
    return None


def _set_resize_cursor(window, edge):
    if not edge:
        window.unsetCursor()
        return

    cursor_map = {
        "top-left": Qt.CursorShape.SizeFDiagCursor,
        "bottom-right": Qt.CursorShape.SizeFDiagCursor,
        "top-right": Qt.CursorShape.SizeBDiagCursor,
        "bottom-left": Qt.CursorShape.SizeBDiagCursor,
        "left": Qt.CursorShape.SizeHorCursor,
        "right": Qt.CursorShape.SizeHorCursor,
        "top": Qt.CursorShape.SizeVerCursor,
        "bottom": Qt.CursorShape.SizeVerCursor,
    }
    window.setCursor(cursor_map.get(edge, Qt.CursorShape.ArrowCursor))


def _perform_resize(window, global_pos):
    """Resize the window based on which edge is being dragged.

    Prevents the window from collapsing or going below minimum size.
    """
    if not window._drag_start_pos or not window._drag_start_geometry:
        return

    delta = global_pos - window._drag_start_pos
    geo = window._drag_start_geometry

    min_w = window.minimumWidth()
    min_h = window.minimumHeight()

    new_left = geo.left()
    new_top = geo.top()
    new_right = geo.right()
    new_bottom = geo.bottom()

    # Handle horizontal resizing
    if "left" in window._resize_edge:
        new_left = min(geo.left() + delta.x(), geo.right() - min_w)
    if "right" in window._resize_edge:
        new_right = max(geo.right() + delta.x(), geo.left() + min_w)

    # Handle vertical resizing
    if "top" in window._resize_edge:
        new_top = min(geo.top() + delta.y(), geo.bottom() - min_h)
    if "bottom" in window._resize_edge:
        new_bottom = max(geo.bottom() + delta.y(), geo.top() + min_h)

    new_width = new_right - new_left
    new_height = new_bottom - new_top

    # Final safety clamp
    if new_width < min_w:
        if "left" in window._resize_edge:
            new_left = new_right - min_w
        else:
            new_right = new_left + min_w
    if new_height < min_h:
        if "top" in window._resize_edge:
            new_top = new_bottom - min_h
        else:
            new_bottom = new_top + min_h

    window.setGeometry(new_left, new_top, new_right - new_left, new_bottom - new_top)
