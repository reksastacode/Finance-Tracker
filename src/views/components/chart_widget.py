"""
Custom Financial Line Chart Component.
Uses QPainter and paintEvent to render multi-series charts (Pemasukan, Pengeluaran, Target).
Draws points up to the current computer date without inaccurate extrapolation.
"""
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QComboBox, QFrame, QSizePolicy
)
from PySide6.QtCore import Qt, QPointF, Signal
from PySide6.QtGui import QPainter, QPen, QBrush, QColor, QFont, QPainterPath
from src.core.constants import AppColors, AppFonts
from src.views.components.elided_label import ElidedLabel

class ChartCanvas(QWidget):
    """Inner canvas rendering lines and points via paintEvent."""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.labels = ["1 Sep", "2 Sep", "3 Sep", "4 Sep", "5 Sep", "6 Sep", "7 Sep"]
        self.pemasukan = [1.0, 0.2, 0.8]
        self.pengeluaran = [0.3, 0.7, 0.2]
        self.target = [0.5, 0.8, 1.2]
        self.max_val = 3.5

    def set_data(self, labels, pemasukan, pengeluaran, target, max_val=6.0):
        self.labels = labels
        self.pemasukan = pemasukan
        self.pengeluaran = pengeluaran
        self.target = target
        all_vals = [v for v in (pemasukan + pengeluaran + target) if v is not None]
        self.max_val = max(max_val, max(all_vals + [1.0]))
        self.update()  # Triggers paintEvent

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)

        w = self.width()
        h = self.height()
        
        left_pad = 42
        right_pad = 24
        top_pad = 14
        bottom_pad = 28

        plot_w = w - left_pad - right_pad
        plot_h = h - top_pad - bottom_pad

        if plot_w <= 0 or plot_h <= 0:
            return

        # Y-Grid and labels
        y_steps = 6
        painter.setFont(QFont(AppFonts.PRIMARY, 10))
        
        for i in range(y_steps + 1):
            val = (self.max_val / y_steps) * i
            y_pos = top_pad + plot_h - (i * (plot_h / y_steps))

            painter.setPen(QPen(QColor("#F0EDE6"), 1, Qt.SolidLine))
            painter.drawLine(int(left_pad), int(y_pos), int(w - right_pad), int(y_pos))

            painter.setPen(QPen(QColor(AppColors.TEXT_SECONDARY)))
            label_str = f"{int(val)} jt" if val.is_integer() else f"{val:.1f} jt"
            painter.drawText(0, int(y_pos - 7), int(left_pad - 6), 16, Qt.AlignRight | Qt.AlignVCenter, label_str)

        # Draw series function
        def draw_series(data, hex_color):
            if not data:
                return
            total_slots = len(self.labels)
            step_x = plot_w / (total_slots - 1) if total_slots > 1 else plot_w
            points = []
            for idx, val in enumerate(data):
                if val is None:
                    continue
                px = left_pad + idx * step_x
                py = top_pad + plot_h - (val / self.max_val * plot_h)
                points.append(QPointF(px, py))

            # Draw line curve if 2 or more points
            if len(points) >= 2:
                path = QPainterPath()
                path.moveTo(points[0])
                for i in range(len(points) - 1):
                    p0 = points[i]
                    p1 = points[i + 1]
                    ctrl1 = QPointF(p0.x() + step_x / 2, p0.y())
                    ctrl2 = QPointF(p1.x() - step_x / 2, p1.y())
                    path.cubicTo(ctrl1, ctrl2, p1)

                pen = QPen(QColor(hex_color), 3.0, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
                painter.setPen(pen)
                painter.setBrush(Qt.NoBrush)
                painter.drawPath(path)

            # Draw Point Dots
            dot_brush = QBrush(QColor(hex_color))
            white_pen = QPen(QColor("#FFFFFF"), 2)
            painter.setPen(white_pen)
            painter.setBrush(dot_brush)

            total_pts = len(points)
            for idx, pt in enumerate(points):
                if total_pts > 15:
                    if idx == 0 or idx == total_pts - 1 or idx % 5 == 4:
                        painter.drawEllipse(pt, 4.5, 4.5)
                else:
                    painter.drawEllipse(pt, 4.5, 4.5)

        draw_series(self.target, AppColors.TARGET)
        draw_series(self.pengeluaran, AppColors.PENGELUARAN)
        draw_series(self.pemasukan, AppColors.PEMASUKAN)

        # X-Axis Labels
        if self.labels:
            total_lbls = len(self.labels)
            step_x = plot_w / (total_lbls - 1) if total_lbls > 1 else plot_w
            painter.setPen(QPen(QColor(AppColors.TEXT_SECONDARY)))
            painter.setFont(QFont(AppFonts.PRIMARY, 10))

            if total_lbls > 12:
                # Month view: use evenly spaced labels. Never force adjacent
                # endpoint labels such as "30 Des" and "31 Des" together.
                label_count = min(7, total_lbls)
                indices = sorted({
                    round(i * (total_lbls - 1) / (label_count - 1))
                    for i in range(label_count)
                }) if label_count > 1 else [0]

                # Keep endpoint visible, dropping previous labels when needed.
                metrics = painter.fontMetrics()
                label_widths = {
                    idx: max(42, metrics.horizontalAdvance(self.labels[idx]) + 10)
                    for idx in indices
                }
                visible = []
                for idx in indices[:-1]:
                    px = left_pad + idx * step_x
                    left = px - label_widths[idx] / 2
                    right = px + label_widths[idx] / 2
                    if not visible or left >= visible[-1][1] + 4:
                        visible.append((idx, right))

                last_idx = indices[-1]
                last_px = left_pad + last_idx * step_x
                last_width = label_widths[last_idx]
                last_left = last_px - last_width / 2
                while visible and last_left < visible[-1][1] + 4:
                    visible.pop()
                visible.append((last_idx, last_px + last_width / 2))

                for idx, _ in visible:
                    px = left_pad + idx * step_x
                    width = label_widths[idx]
                    painter.drawText(
                        int(px - width / 2), int(h - bottom_pad + 6),
                        int(width), 20, Qt.AlignCenter, self.labels[idx]
                    )
            else:
                for idx, lbl in enumerate(self.labels):
                    px = left_pad + idx * step_x
                    painter.drawText(int(px - 35), int(h - bottom_pad + 6), 70, 20, Qt.AlignCenter, lbl)


class ChartWidget(QFrame):
    period_changed = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._setup_ui()

    def _setup_ui(self):
        self.setProperty("class", "card")
        self.setMinimumHeight(340)
        self.setStyleSheet(f"""
            ChartWidget {{
                background-color: {AppColors.CARD_BG};
                border: 1px solid {AppColors.BORDER_CARD};
                border-radius: 12px;
            }}
            QLabel {{
                background: transparent;
                border: none;
            }}
        """)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 12)
        layout.setSpacing(6)

        # Header Row
        header_layout = QHBoxLayout()
        header_layout.setSpacing(12)

        title = ElidedLabel("Grafik keuangan")
        title.setStyleSheet(f"font-size: 14px; font-weight: 700; color: {AppColors.TEXT_PRIMARY}; background: transparent; border: none;")
        header_layout.addWidget(title, 1)

        # Period Dropdown
        self.period_combo = QComboBox()
        self.period_combo.addItems(["Minggu ini", "Bulan ini", "Tahun ini"])
        self.period_combo.setFixedWidth(150)
        self.period_combo.setFixedHeight(34)
        self.period_combo.currentTextChanged.connect(self.period_changed.emit)
        header_layout.addWidget(self.period_combo)

        layout.addLayout(header_layout)

        # Legends live on their own row so the chart card can shrink.
        legend_layout = QHBoxLayout()
        legend_layout.setSpacing(12)
        legend_layout.setContentsMargins(0, 0, 0, 0)

        def make_legend(color, text):
            frame = QFrame()
            frame.setFixedHeight(18)
            frame.setMinimumWidth(0)
            frame.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
            frame.setStyleSheet("background: transparent; border: none;")
            fl = QHBoxLayout(frame)
            fl.setContentsMargins(0, 0, 0, 0)
            fl.setSpacing(4)
            dot = QLabel("●")
            dot.setFixedWidth(12)
            dot.setStyleSheet(f"color: {color}; font-size: 11px; background: transparent; border: none;")
            lbl = ElidedLabel(text)
            lbl.setStyleSheet(f"font-size: 10px; color: {AppColors.TEXT_SECONDARY}; font-weight: 600; background: transparent; border: none;")
            fl.addWidget(dot)
            fl.addWidget(lbl, 1)
            return frame

        legend_layout.addWidget(make_legend(AppColors.PEMASUKAN, "Pemasukan"), 1)
        legend_layout.addWidget(make_legend(AppColors.PENGELUARAN, "Pengeluaran"), 1)
        legend_layout.addWidget(make_legend(AppColors.TARGET, "Target"), 1)
        layout.addLayout(legend_layout)

        # Chart Canvas
        self.canvas = ChartCanvas(self)
        self.canvas.setMinimumWidth(0)
        layout.addWidget(self.canvas)

    def set_period(self, period: str):
        idx = self.period_combo.findText(period)
        if idx >= 0 and self.period_combo.currentIndex() != idx:
            self.period_combo.blockSignals(True)
            self.period_combo.setCurrentIndex(idx)
            self.period_combo.blockSignals(False)

    def update_chart_data(self, data: dict):
        period = data.get("period")
        if period:
            self.set_period(str(period))
        labels = data.get("labels", [])
        pemasukan = data.get("pemasukan", [])
        pengeluaran = data.get("pengeluaran", [])
        target = data.get("target", [])
        max_val = data.get("max_val", 6.0)
        self.canvas.set_data(labels, pemasukan, pengeluaran, target, max_val)
