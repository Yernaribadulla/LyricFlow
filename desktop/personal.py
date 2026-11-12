"""A local always-on-top lyric window; only its controls fade when the pointer leaves."""

from PySide6.QtCore import QEasingCurve, QPropertyAnimation, Qt, QTimer, QUrl
from PySide6.QtGui import QColor, QCursor
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWidgets import QFrame, QGraphicsOpacityEffect, QHBoxLayout, QPushButton, QWidget


class DragButton(QPushButton):
    def __init__(self, *args):
        super().__init__(*args)
        self.dragging = False
        self.setCursor(Qt.CursorShape.SizeAllCursor)
        self.setToolTip("Потяните: переместить текст, в том числе к краю экрана")

    def mousePressEvent(self, event):
        super().mousePressEvent(event)
        if event.button() == Qt.MouseButton.LeftButton:
            self.dragging = True
            self.start_position = event.globalPosition().toPoint()
            self.start_window_position = self.window().pos()

    def mouseMoveEvent(self, event):
        if self.dragging:
            # The transparent margin may leave the screen; only the visible lyrics need to fit.
            delta = event.globalPosition().toPoint() - self.start_position
            self.window().move(self.start_window_position + delta)
            event.accept()
        else:
            super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        self.dragging = False
        super().mouseReleaseEvent(event)


class PersonalOverlay(QWidget):
    def __init__(self, url: str, open_studio):
        super().__init__()
        self.setWindowTitle("LyricFlow — Personal overlay")
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
            | Qt.WindowType.WindowTransparentForInput
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.resize(960, 360)
        self.setMinimumSize(480, 220)
        self.view = QWebEngineView(self)
        self.view.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.view.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.view.setStyleSheet("background:transparent")
        self.view.page().setBackgroundColor(QColor(0, 0, 0, 0))
        self.view.setUrl(QUrl(url))
        self.layout_pending = False
        self.controls = QFrame(self)
        self.controls.setStyleSheet(
            "QFrame {background:#201d2d;border-radius:10px;} QPushButton {color:#eee;background:#383148;border:0;border-radius:6px;padding:8px;}"
        )
        row = QHBoxLayout(self.controls)
        self.move_grip = DragButton("⠿ Переместить")
        studio = QPushButton("Студия")
        studio.clicked.connect(open_studio)
        close = QPushButton("× Закрыть")
        close.clicked.connect(self.hide)
        row.addWidget(self.move_grip)
        row.addWidget(studio)
        row.addWidget(close)
        self.size_grip = ResizeButton("↘ Размер", self.controls)
        row.addWidget(self.size_grip)
        self.translated_buttons = [
            (button, button.text(), button.toolTip())
            for button in (self.move_grip, studio, close, self.size_grip)
        ]
        # Stable geometry even while hidden, so approaching it reveals the menu again.
        self.controls.resize(410, 52)
        self.position_controls(self.height() - 64)
        self.controls_visible = True
        self.menu_opacity = QGraphicsOpacityEffect(self.controls)
        self.controls.setGraphicsEffect(self.menu_opacity)
        self.menu_opacity.setOpacity(0.2)
        self.menu_animation = QPropertyAnimation(self.menu_opacity, b"opacity", self)
        self.menu_animation.setDuration(280)
        self.menu_animation.setEasingCurve(QEasingCurve.Type.InOutCubic)
        self.menu_animation.finished.connect(self.finish_menu_animation)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.update_proximity)
        self.timer.start(16)
        self.layout_timer = QTimer(self)
        self.layout_timer.timeout.connect(self.follow_lyrics)
        self.layout_timer.start(250)

    def set_language(self, language):
        from desktop.i18n import translate

        for button, text, tooltip in self.translated_buttons:
            button.setText(translate(text, language))
            button.setToolTip(translate(tooltip, language))

    def resizeEvent(self, event):
        # Reserve room below the web content for the native controls.
        self.view.setGeometry(0, 0, self.width(), max(1, self.height() - 76))
        self.position_controls(self.height() - 64)
        self.controls.raise_()
        super().resizeEvent(event)

    def position_controls(self, top):
        top = max(8, min(round(top), self.height() - self.controls.height() - 8))
        self.controls.move((self.width() - self.controls.width()) // 2, top)

    def follow_lyrics(self):
        if not self.isVisible() or self.layout_pending or self.size_grip.resizing or self.move_grip.dragging:
            return
        self.layout_pending = True

        def position(bottom):
            self.layout_pending = False
            if (
                isinstance(bottom, (int, float))
                and not self.move_grip.dragging
                and not self.size_grip.resizing
            ):
                self.position_controls(bottom + 14)

        # Use layout dimensions, excluding beat transforms, to keep buttons steady.
        self.view.page().runJavaScript(
            "(() => {const idle=document.querySelector('.personal-idle.visible');"
            "if(idle) return idle.offsetTop+idle.offsetHeight;"
            "const stage=document.querySelector('.lyric-stage');"
            "return stage ? stage.offsetTop+stage.offsetHeight/2 : null;})()",
            position,
        )

    def update_proximity(self):
        if not self.isVisible():
            return
        position = self.mapFromGlobal(QCursor.pos())
        dragging = self.size_grip.resizing or self.move_grip.dragging
        near = dragging or self.controls.geometry().adjusted(-35, -35, 35, 35).contains(position)
        point_in_controls = position - self.controls.pos()
        over_button = any(
            button.geometry().contains(point_in_controls)
            for button in self.controls.findChildren(QPushButton)
        )
        # Revealing the menu must not make the lyrics or the space around them intercept clicks.
        self.set_click_through(not (over_button or dragging))
        if near == self.controls_visible:
            return
        self.controls_visible = near
        self.menu_animation.stop()
        if near:
            self.controls.show()
        self.menu_animation.setStartValue(self.menu_opacity.opacity())
        self.menu_animation.setEndValue(0.2 if near else 0.0)
        self.menu_animation.start()

    def finish_menu_animation(self):
        if not self.controls_visible:
            self.controls.hide()

    def set_click_through(self, enabled):
        if bool(self.windowFlags() & Qt.WindowType.WindowTransparentForInput) == enabled:
            return
        # Changing the native flag recreates the window. Never reopen a closed overlay.
        visible = self.isVisible()
        geometry = self.geometry()
        self.setWindowFlag(Qt.WindowType.WindowTransparentForInput, enabled)
        self.setGeometry(geometry)
        if visible:
            self.show()
            # Showing a recreated native window may move it back onto the screen.
            self.setGeometry(geometry)

    def showEvent(self, event):
        self.controls.raise_()
        super().showEvent(event)


class ResizeButton(QPushButton):
    def __init__(self, *args):
        super().__init__(*args)
        self.resizing = False
        self.setCursor(Qt.CursorShape.SizeFDiagCursor)
        self.setToolTip("Потяните: изменить размер окна и текста")

    def mousePressEvent(self, event):
        super().mousePressEvent(event)
        if event.button() == Qt.MouseButton.LeftButton:
            self.resizing = True
            self.start_position = event.globalPosition().toPoint()
            self.start_size = self.window().size()

    def mouseMoveEvent(self, event):
        if self.resizing:
            delta = event.globalPosition().toPoint() - self.start_position
            self.window().resize(
                max(self.window().minimumWidth(), self.start_size.width() + delta.x()),
                max(self.window().minimumHeight(), self.start_size.height() + delta.y()),
            )
            event.accept()
        else:
            super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        self.resizing = False
        super().mouseReleaseEvent(event)
