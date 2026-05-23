from PyQt6.QtWidgets import QWidget, QSizePolicy
from PyQt6.QtGui import QPainter, QPen, QColor, QBrush, QPolygon
from PyQt6.QtCore import Qt, QPoint
from collections import deque

class MiniTrendGraph(QWidget):
    def __init__(self, max_points: int = 90, color: str = "#4a90e2", 
                 bg_color: str = "#252525", grid_color: str = "#444444", parent=None):
        super().__init__(parent)
        self.setMinimumHeight(42)
        self.setMaximumHeight(48)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.max_points = max_points
        self.data = deque(maxlen=max_points)
        self.color = QColor(color)
        self.bg_color = QColor(bg_color)
        self.grid_color = QColor(grid_color) if grid_color else QColor("#444444")  # brighter grid for visibility

    def add_value(self, value: float):
        self.data.append(value)
        self.update()

    def load_history(self, values: list):
        """Replace current data with historical values (from HistoryManager)."""
        self.data.clear()
        for v in values[-self.max_points:]:
            self.data.append(float(v))
        self.update()

    def set_colors(self, line_color: str = None, bg_color: str = None, grid_color: str = None):
        """Update colors for live theme switching."""
        if line_color:
            self.color = QColor(line_color)
        if bg_color:
            self.bg_color = QColor(bg_color)
        if grid_color:
            self.grid_color = QColor(grid_color)
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        rect = self.rect()
        width = rect.width()
        height = rect.height()

        painter.fillRect(rect, self.bg_color)

        # Subtle border to make the graph area clearly defined inside the card
        painter.setPen(QPen(QColor(self.grid_color), 1))
        painter.drawRect(rect.adjusted(0, 0, -1, -1))

        # Always draw the grid so the graph area is always visible
        painter.setPen(QPen(self.grid_color, 1, Qt.PenStyle.DotLine))
        for i in range(1, 4):
            y = int(height * (i / 4))
            painter.drawLine(0, y, width, y)

        if len(self.data) < 2:
            # Draw a faint placeholder line so the graph is obviously present even before real data
            painter.setPen(QPen(QColor(self.color), 1.5, Qt.PenStyle.DotLine))
            mid_y = height // 2
            painter.drawLine(5, mid_y, width - 5, mid_y)
            return

        data_list = list(self.data)
        step_x = width / (len(data_list) - 1) if len(data_list) > 1 else 1

        points = []
        for i, value in enumerate(data_list):
            x = int(i * step_x)
            clamped = min(max(value, 0), 100)
            y = height - int((clamped / 100) * height)
            points.append((x, y))

        # Improved fill under the line (more visible but still tasteful)
        if len(points) >= 2:
            fill_color = QColor(self.color)
            fill_color.setAlpha(55)
            painter.setBrush(QBrush(fill_color))
            painter.setPen(Qt.PenStyle.NoPen)

            poly = QPolygon()
            for x, y in points:
                poly.append(QPoint(x, y))
            poly.append(QPoint(points[-1][0], height))
            poly.append(QPoint(points[0][0], height))
            painter.drawPolygon(poly)

        # Thicker, smoother line
        pen = QPen(self.color, 2.8)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)

        for i in range(1, len(points)):
            painter.drawLine(points[i-1][0], points[i-1][1], points[i][0], points[i][1])

        # Nicer end point (small filled circle with subtle border)
        if points:
            last = points[-1]
            cx = int(last[0])
            cy = int(last[1])

            # Outer ring (subtle)
            painter.setPen(QPen(QColor(255, 255, 255, 40), 1.5))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawEllipse(cx - 4, cy - 4, 8, 8)

            # Inner filled dot
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(self.color)
            painter.drawEllipse(cx - 3, cy - 3, 6, 6)