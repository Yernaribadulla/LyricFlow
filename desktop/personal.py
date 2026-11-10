"""A local always-on-top lyric window; only its controls fade when the pointer leaves."""

from PySide6.QtCore import Qt, QTimer, QUrl
from PySide6.QtGui import QColor, QCursor
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWidgets import QFrame, QHBoxLayout, QPushButton, QWidget


class DragButton(QPushButton):
    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and self.window().windowHandle():
            self.window().windowHandle().startSystemMove()
        super().mousePressEvent(event)


class PersonalOverlay(QWidget):
    def __init__(self, url: str, open_studio):
        super().__init__()
        self.setWindowTitle("LyricFlow — Personal overlay")
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.resize(960, 360)
        self.setMinimumSize(480, 220)
        self.view = QWebEngineView(self)
        self.view.setStyleSheet("background:transparent")
        self.view.page().setBackgroundColor(QColor(0, 0, 0, 0))
        self.view.setUrl(QUrl(url))
        self.controls = QFrame(self)
        self.controls.setStyleSheet(
            "QFrame {background:#201d2d;border-radius:10px;} QPushButton {color:#eee;background:#383148;border:0;border-radius:6px;padding:8px;}"
        )
        row = QHBoxLayout(self.controls)
        grip = DragButton("⠿ Переместить")
        studio = QPushButton("Студия")
        studio.clicked.connect(open_studio)
        close = QPushButton("× Закрыть")
        close.clicked.connect(self.hide)
        row.addWidget(grip)
        row.addWidget(studio)
        row.addWidget(close)
        self.size_grip = ResizeButton("↘ Размер", self.controls)
        row.addWidget(self.size_grip)
        # Stable geometry even while hidden, so approaching it reveals the menu again.
        self.controls.resize(410, 52)
        self.controls.move(12, 8)
        self.controls_visible = True
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.update_proximity)
        self.timer.start(120)

    def resizeEvent(self, event):
        self.view.setGeometry(self.rect())
        self.controls.raise_()
        super().resizeEvent(event)

    def update_proximity(self):
        if not self.isVisible():
            return
        position = self.mapFromGlobal(QCursor.pos())
        near = self.controls.geometry().adjusted(-35, -35, 35, 35).contains(position)
        if self.controls.underMouse() or self.controls.hasFocus() or self.size_grip.underMouse():
            near = True
        if near == self.controls_visible:
            return
        self.controls_visible = near
        self.controls.setVisible(near)
        # When the menu is hidden, game clicks pass through the entire personal window.
        geometry = self.geometry()
        self.setWindowFlag(Qt.WindowType.WindowTransparentForInput, not near)
        self.setGeometry(geometry)
        self.show()

    def showEvent(self, event):
        self.controls.raise_()
        super().showEvent(event)


class ResizeButton(QPushButton):
    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and self.window().windowHandle():
            self.window().windowHandle().startSystemResize(Qt.Edge.RightEdge | Qt.Edge.BottomEdge)
        super().mousePressEvent(event)
