"""화면들이 같이 쓰는 도구: 작업 스레드, 진행 창, 암호 묻기, 크기 표시 등."""
from __future__ import annotations

import os
import subprocess
import sys
import threading
from typing import Callable, Optional

from PyQt6.QtCore import QThread, Qt, QUrl, pyqtSignal
from PyQt6.QtGui import QDesktopServices
from PyQt6.QtWidgets import (QDialog, QFrame, QHBoxLayout, QInputDialog, QLabel, QLineEdit,
                             QMessageBox, QProgressBar, QPushButton, QVBoxLayout, QWidget)

from ..core import engine


def fmt_size(n: int) -> str:
    if n < 1024:
        return f"{n} B"
    for unit in ("KB", "MB", "GB", "TB"):
        n /= 1024
        if n < 1024 or unit == "TB":
            return f"{n:.1f} {unit}" if n < 100 else f"{n:.0f} {unit}"
    return ""


def open_path(path: str) -> None:
    """탐색기로 폴더를 열거나 파일을 선택해서 보여줍니다."""
    if os.name == "nt":
        if os.path.isfile(path):
            subprocess.Popen(["explorer", "/select,", os.path.normpath(path)])
        else:
            os.startfile(path)  # type: ignore[attr-defined]
    else:
        QDesktopServices.openUrl(QUrl.fromLocalFile(path if os.path.isdir(path) else os.path.dirname(path)))


def primary(text: str) -> QPushButton:
    b = QPushButton(text)
    b.setProperty("primary", True)
    b.setCursor(Qt.CursorShape.PointingHandCursor)
    return b


def label(text: str, *, muted=False, title=False, wrap=False) -> QLabel:
    l = QLabel(text)
    if muted:
        l.setProperty("muted", True)
    if title:
        l.setProperty("title", True)
    l.setWordWrap(wrap)
    return l


def frame(kind: str) -> QFrame:
    f = QFrame()
    f.setProperty(kind, True)
    return f


def footer(*buttons: QWidget) -> QFrame:
    f = frame("footer")
    lay = QHBoxLayout(f)
    lay.setContentsMargins(24, 16, 24, 16)
    lay.setSpacing(10)
    lay.addStretch(1)
    for b in buttons:
        lay.addWidget(b)
    return f


def ask_password(parent, name: str, retry: bool = False) -> Optional[str]:
    msg = (f"'{name}'\n\n" + ("암호가 틀렸어요. 다시 입력해 주세요." if retry else "암호가 걸린 압축파일이에요. 암호를 입력해 주세요."))
    pw, ok = QInputDialog.getText(parent, "암호 입력", msg, QLineEdit.EchoMode.Password)
    return pw if ok and pw else None


class Worker(QThread):
    """fn(progress, cancel)을 백그라운드에서 실행합니다."""
    progress = pyqtSignal(int)
    status = pyqtSignal(str)
    succeeded = pyqtSignal(object)
    failed = pyqtSignal(object)

    def __init__(self, fn: Callable, parent=None):
        super().__init__(parent)
        self._fn = fn
        self._cancel = threading.Event()

    def cancel(self) -> None:
        self._cancel.set()

    def is_cancelled(self) -> bool:
        return self._cancel.is_set()

    def run(self) -> None:
        try:
            res = self._fn(self.progress.emit, self._cancel.is_set)
            self.succeeded.emit(res)
        except BaseException as e:  # noqa: BLE001 - 화면에 그대로 알려줍니다
            self.failed.emit(e)


class ProgressDialog(QDialog):
    def __init__(self, parent, title: str, subtitle: str = ""):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setMinimumWidth(460)
        self.setWindowFlag(Qt.WindowType.WindowContextHelpButtonHint, False)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(24, 22, 24, 18)
        lay.setSpacing(12)
        self.title = label(title, title=True)
        self.sub = label(subtitle, muted=True, wrap=True)
        self.bar = QProgressBar()
        self.bar.setRange(0, 100)
        self.cancel_btn = QPushButton("취소")
        row = QHBoxLayout()
        row.addStretch(1)
        row.addWidget(self.cancel_btn)
        lay.addWidget(self.title)
        lay.addWidget(self.sub)
        lay.addWidget(self.bar)
        lay.addLayout(row)


def run_task(parent, title: str, subtitle: str, fn: Callable,
             on_done: Callable[[object], None], on_error: Optional[Callable[[BaseException], None]] = None) -> Worker:
    """진행 창을 띄우고 fn을 실행합니다. 창은 끝나면 자동으로 닫힙니다."""
    dlg = ProgressDialog(parent, title, subtitle)
    w = Worker(fn, parent)
    w.progress.connect(dlg.bar.setValue)

    def cancel():
        dlg.cancel_btn.setEnabled(False)
        dlg.cancel_btn.setText("취소하는 중…")
        w.cancel()

    dlg.cancel_btn.clicked.connect(cancel)
    dlg.rejected.connect(cancel)

    def done(res):
        dlg.accept()
        on_done(res)

    def err(e):
        dlg.accept()
        if on_error:
            on_error(e)
        else:
            show_error(parent, e)

    w.succeeded.connect(done)
    w.failed.connect(err)
    w.finished.connect(w.deleteLater)
    dlg.show()
    w.start()
    return w


def show_error(parent, e: BaseException) -> None:
    if isinstance(e, engine.Cancelled):
        QMessageBox.information(parent, "취소됨", "작업을 취소했어요. 원본 파일은 그대로예요.")
        return
    QMessageBox.warning(parent, "처리하지 못했어요",
                        f"{e}\n\n원본 파일은 건드리지 않았어요.")


def resource_path(rel: str) -> str:
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    return os.path.join(base, rel)
