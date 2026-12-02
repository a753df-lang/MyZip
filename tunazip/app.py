"""프로그램 시작점.

명령줄(탐색기 우클릭 메뉴가 이 형식으로 실행합니다):
  TunaZip.exe                         메인 창
  TunaZip.exe 파일.zip                 열어보기
  TunaZip.exe --x-smart 파일들…        여기에 풀기 (구글 드라이브 묶음은 자동으로 합침)
  TunaZip.exe --x-folder 파일들…       '압축파일 이름' 폴더에 풀기
  TunaZip.exe --batch 폴더             폴더 안 모든 압축파일 풀기
  TunaZip.exe --zip 파일·폴더들…        바로 ZIP으로 압축
  TunaZip.exe --compress 파일·폴더들…   압축하기 창
  TunaZip.exe --mail 파일·폴더들…       메일로 보내기 (분할 압축)
  TunaZip.exe --fix-names 폴더들…       맥 한글 파일명 고치기 (자모 분리 → 완성형)

탐색기에서 여러 파일을 골라 우클릭하면 파일마다 프로그램이 따로 실행되는데,
먼저 켜진 TunaZip이 나머지 요청을 받아서 한 번에 처리합니다.
"""
from __future__ import annotations

import getpass
import json
import os
import sys
import threading
import traceback
from datetime import datetime
from typing import Optional

from PyQt6.QtCore import QObject, QTimer, pyqtSignal
from PyQt6.QtGui import QIcon
from PyQt6.QtNetwork import QLocalServer, QLocalSocket
from PyQt6.QtWidgets import QApplication

from . import settings
from .core import ops
from .ui import style
from .ui.common import open_path, resource_path, run_task, show_error
from .ui.dialogs import BatchDialog, CompressDialog, MergeDialog, SplitDialog
from .ui.flows import extract_with_ui
from .ui.main_window import MainWindow
from .version import APP_NAME, VERSION

SERVER = f"{APP_NAME}-{getpass.getuser()}"
COMMANDS = {"--x-smart", "--x-folder", "--batch", "--zip", "--compress", "--mail", "--open", "--fix-names"}


def parse(argv: list[str]) -> tuple[str, list[str]]:
    if argv and argv[0] in COMMANDS:
        return argv[0], [os.path.abspath(a) for a in argv[1:]]
    if argv:
        return "--open", [os.path.abspath(argv[0])]
    return "", []


class Controller:
    def __init__(self, app: QApplication):
        self.app = app
        self.win = MainWindow()
        self.active = 0
        self.pending: dict[str, list[str]] = {}
        self.flush_timer = QTimer()
        self.flush_timer.setSingleShot(True)
        self.flush_timer.setInterval(450)
        self.flush_timer.timeout.connect(self.flush)
        self.server = QLocalServer()
        QLocalServer.removeServer(SERVER)
        self.server.listen(SERVER)
        self.server.newConnection.connect(self.on_connection)

    # 다른 TunaZip 실행에서 보낸 요청 받기
    def on_connection(self):
        sock = self.server.nextPendingConnection()

        def read():
            try:
                data = json.loads(bytes(sock.readAll()).decode("utf-8"))
                self.queue(data["cmd"], data["paths"])
            except Exception:
                pass
            sock.disconnectFromServer()
        sock.readyRead.connect(read)

    def queue(self, cmd: str, paths: list[str]):
        self.pending.setdefault(cmd, []).extend(paths)
        self.flush_timer.start()

    def flush(self):
        items, self.pending = self.pending, {}
        for cmd, paths in items.items():
            self.run(cmd, list(dict.fromkeys(paths)))
        self.maybe_quit()

    def begin(self):
        self.active += 1

    def end(self):
        self.active -= 1
        QTimer.singleShot(300, self.maybe_quit)

    def maybe_quit(self):
        if self.active <= 0 and not self.win.isVisible() and not self.pending:
            visible = [w for w in self.app.topLevelWidgets() if w.isVisible()]
            if not visible:
                self.app.quit()

    def show_main(self):
        self.win.show()
        self.win.raise_()
        self.win.activateWindow()

    def run(self, cmd: str, paths: list[str]):
        win = self.win
        if cmd in ("", "--open"):
            self.show_main()
            if paths and os.path.isfile(paths[0]):
                win.open_archive(paths[0])
            return
        if cmd in ("--x-smart", "--x-folder"):
            mode = "smart" if cmd == "--x-smart" else "folder"
            expanded = []
            for p in paths:
                expanded += ops.expand_drive_group(p)
            for job in ops.group_archives(expanded):
                if job.missing:
                    self.begin()
                    dlg = MergeDialog(win, job)
                    dlg.finished.connect(lambda *_: self.end())
                    dlg.show()
                    continue
                self.begin()
                extract_with_ui(win, job, None, mode, settings.original_mode(),
                                on_done=lambda r: None, on_finish=self.end)
            return
        if cmd == "--batch":
            self.begin()
            dlg = BatchDialog(win, paths[0] if paths else None)
            dlg.finished.connect(lambda *_: self.end())
            dlg.show()
            return
        if cmd == "--zip":
            first = os.path.normpath(paths[0])
            base = os.path.basename(first)
            if len(paths) == 1 and os.path.isfile(first):
                base = os.path.splitext(base)[0]
            out = os.path.join(os.path.dirname(first), base + ".zip")
            self.begin()
            run_task(win, "압축하는 중", base,
                     lambda p, c: ops.compress_items(paths, out, "zip", settings.compress_level(), None, p, c),
                     lambda r: self.end(), lambda e: (show_error(win, e), self.end()))
            return
        if cmd == "--fix-names":
            from PyQt6.QtWidgets import QMessageBox

            def work(progress, cancel):
                total = 0
                for p in paths:
                    n, _ = ops.normalize_names(p, include_root=True)
                    total += n
                return total

            def done(n):
                QMessageBox.information(win, "맥 한글 파일명 고치기",
                                        f"이름 {n}개를 고쳤어요." if n else "고칠 이름이 없어요. 모두 정상이에요.")
                self.end()
            self.begin()
            run_task(win, "파일명 고치는 중", os.path.basename(paths[0]) if paths else "", work, done,
                     lambda e: (show_error(win, e), self.end()))
            return
        if cmd in ("--compress", "--mail"):
            self.begin()
            dlg = (CompressDialog if cmd == "--compress" else SplitDialog)(win, paths)
            dlg.finished.connect(lambda *_: self.end())
            dlg.show()
            return


class _ErrorBridge(QObject):
    """어느 스레드에서 난 오류든 화면(메인 스레드)으로 넘겨서 창으로 보여줍니다."""
    show = pyqtSignal(str)


_bridge: Optional[_ErrorBridge] = None


def log_path() -> str:
    base = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
    d = os.path.join(base, APP_NAME)
    os.makedirs(d, exist_ok=True)
    return os.path.join(d, "error.log")


def install_error_handler() -> None:
    """예상 못 한 오류가 나도 프로그램이 꺼지지 않고, 오류 내용을 창으로 보여주고 기록합니다."""
    global _bridge
    from PyQt6.QtWidgets import QMessageBox
    _bridge = _ErrorBridge()

    def popup(msg: str) -> None:
        QMessageBox.warning(None, "오류가 났어요",
                            "예상하지 못한 오류가 났어요. 원본 파일은 건드리지 않았어요.\n\n"
                            f"{msg}\n\n기록: {log_path()}")
    _bridge.show.connect(popup)

    def hook(exc_type, exc, tb):
        text = "".join(traceback.format_exception(exc_type, exc, tb))
        try:
            with open(log_path(), "a", encoding="utf-8") as f:
                f.write(f"--- {datetime.now():%Y-%m-%d %H:%M:%S} v{VERSION}\n{text}\n")
        except OSError:
            pass
        if _bridge is not None:
            _bridge.show.emit(f"{exc_type.__name__}: {exc}")
    sys.excepthook = hook
    threading.excepthook = lambda a: hook(a.exc_type, a.exc_value, a.exc_traceback)


def send_to_running(cmd: str, paths: list[str]) -> bool:
    sock = QLocalSocket()
    sock.connectToServer(SERVER)
    if not sock.waitForConnected(300):
        return False
    sock.write(json.dumps({"cmd": cmd, "paths": paths}, ensure_ascii=False).encode("utf-8"))
    sock.flush()
    sock.waitForBytesWritten(1000)
    sock.disconnectFromServer()
    return True


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    cmd, paths = parse(argv)
    app = QApplication(sys.argv[:1])
    app.setApplicationName(APP_NAME)
    style.apply(app)
    install_error_handler()
    icon = resource_path("assets/tunazip.ico")
    if os.path.exists(icon):
        app.setWindowIcon(QIcon(icon))

    if cmd and cmd != "--open" and send_to_running(cmd, paths):
        return 0           # 이미 켜진 TunaZip이 처리합니다.

    ctl = Controller(app)
    app.setQuitOnLastWindowClosed(False)
    app.lastWindowClosed.connect(lambda: QTimer.singleShot(300, ctl.maybe_quit))
    if cmd in ("", "--open"):
        ctl.run(cmd, paths)
        from .updater import maybe_auto_check
        maybe_auto_check(ctl.win)
    else:
        ctl.queue(cmd, paths)
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
