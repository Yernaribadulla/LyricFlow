"""Windows launcher, tray, transparent/chroma capture windows and backend lifecycle."""

import argparse
import logging
import logging.handlers
import os
import socket
import subprocess
import sys
import threading
import time
import webbrowser
from pathlib import Path

import httpx
import uvicorn

from backend.app.storage import Storage, data_directory
from backend.app.version import VERSION


def server_conflict(health: dict, headless: bool) -> str:
    if health.get("version") != VERSION:
        return (
            f"Уже запущен сервер LyricFlow {health.get('version', '?')}, а открывается версия {VERSION}. "
            "Завершите старый LyricFlow через значок в трее (Quit LyricFlow) и повторите запуск."
        )
    if not headless and not health.get("desktop_available"):
        return "Уже запущен сервер без настольного окна. Остановите его и запустите LyricFlow заново."
    return ""


def configure_logging(directory: Path) -> None:
    handler = logging.handlers.RotatingFileHandler(
        directory / "lyricflow.log", maxBytes=1_000_000, backupCount=3, encoding="utf-8"
    )
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
    logging.getLogger().addHandler(handler)
    logging.getLogger().setLevel(logging.INFO)
    logging.getLogger("httpx").setLevel(logging.WARNING)


def set_startup(enabled: bool) -> None:
    if sys.platform != "win32":
        return
    import winreg

    command = (
        [sys.executable]
        if getattr(sys, "frozen", False)
        else [str(Path(sys.executable).with_name("pythonw.exe")), "-m", "desktop.launcher"]
    )
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Run") as key:
        if enabled:
            winreg.SetValueEx(key, "LyricFlow", 0, winreg.REG_SZ, subprocess.list2cmdline(command))
        else:
            try:
                winreg.DeleteValue(key, "LyricFlow")
            except FileNotFoundError:
                pass


def qt_app(server, store: Storage, base: str, smoke_seconds: float = 0) -> int:
    from PySide6.QtCore import Qt, QTimer, QUrl
    from PySide6.QtGui import QAction, QColor, QIcon, QPainter, QPixmap
    from PySide6.QtWebEngineWidgets import QWebEngineView
    from PySide6.QtWidgets import QApplication, QMainWindow, QMenu, QSystemTrayIcon

    app = QApplication(sys.argv[:1])
    app.setApplicationName("LyricFlow")
    app.setQuitOnLastWindowClosed(False)
    pixmap = QPixmap(64, 64)
    pixmap.fill(QColor("#aa92f5"))
    painter = QPainter(pixmap)
    painter.setPen(QColor("#201930"))
    font = painter.font()
    font.setPixelSize(49)
    painter.setFont(font)
    painter.drawText(pixmap.rect(), Qt.AlignmentFlag.AlignCenter, "≋")
    painter.end()
    icon = QIcon(pixmap)
    app.setWindowIcon(icon)
    captures = []
    personal = None

    class Dashboard(QMainWindow):
        def closeEvent(self, event):
            if store.settings().minimize_to_tray and QSystemTrayIcon.isSystemTrayAvailable():
                self.hide()
                event.ignore()
            else:
                app.quit()
                event.accept()

    window = Dashboard()
    window.setWindowTitle("LyricFlow — Studio")
    window.resize(1320, 920)
    view = QWebEngineView()
    view.setUrl(QUrl(f"{base}/#token={store.token}"))
    window.setCentralWidget(view)

    def show_studio():
        window.showNormal()
        window.raise_()
        window.activateWindow()

    def show_personal():
        nonlocal personal
        if personal is None:
            from desktop.personal import PersonalOverlay

            personal = PersonalOverlay(f"{base}/overlay?personal=1#token={store.overlay_token}", show_studio)
        personal.set_language(store.settings().language)
        personal.show()
        personal.raise_()

    engine = server.config.app.state.engine
    engine.desktop_available = True

    def desktop_commands():
        from queue import Empty

        try:
            while True:
                if engine.desktop_requests.get_nowait() == "personal":
                    show_personal()
        except Empty:
            pass

    command_timer = QTimer()
    command_timer.timeout.connect(desktop_commands)
    command_timer.start(150)

    def capture(chroma=False):
        settings = store.settings()
        overlay = QWebEngineView()
        overlay.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, True)
        overlay.destroyed.connect(lambda: captures.remove(overlay) if overlay in captures else None)
        overlay.setWindowTitle("LyricFlow Chroma" if chroma else "LyricFlow Transparent")
        overlay.resize(settings.width, settings.height)
        overlay.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, not chroma)
        if chroma:
            # Qt's white page surface can show through before the HTML paints.
            # Keep the native surface and the web document the same key colour.
            overlay.setStyleSheet("background: #00ff00")
            overlay.page().setBackgroundColor(QColor("#00ff00"))
        else:
            overlay.setWindowFlag(Qt.WindowType.FramelessWindowHint, True)
            overlay.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
            overlay.setStyleSheet("background: transparent")
            overlay.page().setBackgroundColor(QColor(0, 0, 0, 0))
        overlay.setUrl(QUrl(f"{base}/overlay?chroma={int(chroma)}#token={store.overlay_token}"))
        overlay.show()
        captures.append(overlay)

    tray = QSystemTrayIcon(icon, app)
    tray.setToolTip("LyricFlow")
    menu = QMenu()
    translated_actions = []
    for title, callback in [
        ("Open studio", lambda: (window.showNormal(), window.raise_(), window.activateWindow())),
        ("Transparent capture window", lambda: capture(False)),
        ("Personal overlay / Оверлей для себя", show_personal),
        ("Chroma capture window", lambda: capture(True)),
        ("Close capture windows", lambda: [w.close() for w in captures.copy()]),
        (
            "Copy browser-source URL",
            lambda: app.clipboard().setText(f"{base}/overlay.html#token={store.overlay_token}"),
        ),
        ("Quit LyricFlow", app.quit),
    ]:
        action = QAction(title, menu)
        action.triggered.connect(callback)
        menu.addAction(action)
        translated_actions.append((action, title))
    tray.setContextMenu(menu)
    tray.activated.connect(
        lambda reason: window.showNormal() if reason == QSystemTrayIcon.ActivationReason.DoubleClick else None
    )
    tray.show()
    window.show()
    previous_startup = None
    previous_language = None

    def apply_system_settings():
        nonlocal previous_startup, previous_language
        settings = store.settings()
        if settings.language != previous_language:
            from desktop.i18n import translate

            previous_language = settings.language
            for action, title in translated_actions:
                action.setText(translate(title, settings.language))
            if personal:
                personal.set_language(settings.language)
        current = settings.start_with_windows
        if current != previous_startup:
            try:
                set_startup(current)
                previous_startup = current
            except OSError:
                logging.exception("Could not update Windows startup entry")

    timer = QTimer()
    timer.timeout.connect(apply_system_settings)
    timer.start(2000)
    apply_system_settings()
    if store.settings().launch_overlay:
        capture()
    if smoke_seconds:
        QTimer.singleShot(int(smoke_seconds * 1000), app.quit)
    code = app.exec()
    engine.desktop_available = False
    if personal:
        personal.close()
    tray.hide()
    for overlay in captures.copy():
        overlay.close()
    server.should_exit = True
    return code


def main() -> None:
    parser = argparse.ArgumentParser(description="LyricFlow desktop launcher")
    parser.add_argument("--headless", action="store_true", help="Backend only; no desktop window")
    parser.add_argument("--port", type=int, default=int(os.getenv("LYRICFLOW_PORT", "8765")))
    parser.add_argument(
        "--smoke-seconds", type=float, default=0, help="Exit desktop automatically after a smoke test"
    )
    args = parser.parse_args()
    store = Storage(data_directory())
    configure_logging(store.directory)
    base = f"http://127.0.0.1:{args.port}"
    with socket.socket() as probe:
        busy = probe.connect_ex(("127.0.0.1", args.port)) == 0
    if busy:
        try:
            response = httpx.get(
                f"{base}/api/status", headers={"Authorization": f"Bearer {store.token}"}, timeout=2
            )
            response.raise_for_status()
            health = httpx.get(f"{base}/api/health", timeout=2)
            health.raise_for_status()
        except Exception:
            raise SystemExit(f"Port {args.port} is occupied by another application") from None
        conflict = server_conflict(health.json(), args.headless)
        if conflict:
            logging.error(conflict)
            store.close()
            if sys.platform == "win32" and not args.headless:
                import ctypes

                ctypes.windll.user32.MessageBoxW(None, conflict, "LyricFlow — перезапуск", 0x40)
                return
            raise SystemExit(conflict)
        if not args.headless:
            webbrowser.open(f"{base}/#token={store.token}")
        store.close()
        return
    lan = store.settings().lan_binding
    if lan:
        os.environ["LYRICFLOW_LAN"] = "1"
    from backend.app.main import create_app

    server = uvicorn.Server(
        uvicorn.Config(
            create_app(),
            host="0.0.0.0" if lan else "127.0.0.1",
            port=args.port,
            log_config=None,
            access_log=False,
            ws_max_size=600000,
            ws_max_queue=8,
        )
    )
    if args.headless:
        store.close()
        server.run()
        return
    # Load Qt DLLs on the main thread before WinRT starts in the server thread.
    # Concurrent first-time Qt/WinRT imports can crash in the Windows loader.
    try:
        import PySide6.QtCore  # noqa: F401
        import PySide6.QtGui  # noqa: F401
        import PySide6.QtWebEngineWidgets  # noqa: F401
        import PySide6.QtWidgets  # noqa: F401
    except ImportError:
        pass  # qt_app fallback below opens the browser when desktop extras are absent.
    thread = threading.Thread(target=server.run, name="LyricFlow server", daemon=True)
    thread.start()
    for _ in range(100):
        if server.started:
            break
        if not thread.is_alive():
            raise SystemExit("Backend failed to start; see lyricflow.log")
        time.sleep(0.05)
    if not server.started:
        raise SystemExit("Backend startup timed out")
    try:
        code = qt_app(server, store, base, args.smoke_seconds)
    except ImportError:
        logging.exception("Desktop dependencies missing; opening browser dashboard")
        webbrowser.open(f"{base}/#token={store.token}")
        try:
            thread.join()
        except KeyboardInterrupt:
            pass
        code = 0
    finally:
        server.should_exit = True
        thread.join(timeout=8)
        store.close()
    raise SystemExit(code)


if __name__ == "__main__":
    main()
