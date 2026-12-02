"""② 일괄 풀기, ④ 메일로 보내기, ⑤ 나눠 받은 파일 합치기, 압축하기, 설정 창."""
from __future__ import annotations

import os
from concurrent.futures import ThreadPoolExecutor
from typing import Optional

from PyQt6.QtCore import Qt, QThread, pyqtSignal
from PyQt6.QtGui import QColor
from PyQt6.QtWidgets import (QAbstractItemView, QButtonGroup, QCheckBox, QComboBox, QDialog,
                             QFileDialog, QGridLayout, QHBoxLayout, QHeaderView, QInputDialog,
                             QLineEdit, QMessageBox, QProgressBar, QPushButton, QSpinBox,
                             QTableWidget, QTableWidgetItem, QTreeWidget, QTreeWidgetItem,
                             QVBoxLayout, QWidget)

from .. import settings
from ..core import engine, ops
from ..version import VERSION
from . import style
from .common import (ask_password, fmt_size, footer, frame, label, open_path, primary, run_task,
                     show_error)
from .flows import extract_with_ui

ORIG_OPTIONS = [("keep", "그대로 두기"), ("trash", "휴지통으로"), ("delete", "영구 삭제")]


class BaseDialog(QDialog):
    def __init__(self, parent, title: str, width: int = 720):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setMinimumWidth(width)
        self.setWindowFlag(Qt.WindowType.WindowContextHelpButtonHint, False)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        self.body = QWidget()
        self.lay = QVBoxLayout(self.body)
        self.lay.setContentsMargins(28, 24, 28, 24)
        self.lay.setSpacing(18)
        outer.addWidget(self.body, 1)
        self._outer = outer

    def set_footer(self, *buttons):
        self._outer.addWidget(footer(*buttons))


def choice_row(options, current: str) -> tuple[QWidget, QButtonGroup]:
    w = QWidget()
    g = QGridLayout(w)
    g.setContentsMargins(0, 0, 0, 0)
    g.setSpacing(8)
    group = QButtonGroup(w)
    for i, (key, text) in enumerate(options):
        b = QPushButton(text)
        b.setCheckable(True)
        b.setProperty("choice", True)
        b.setProperty("key", key)
        b.setChecked(key == current)
        group.addButton(b, i)
        g.addWidget(b, 0, i)
    return w, group


def checked_key(group: QButtonGroup) -> str:
    b = group.checkedButton()
    return b.property("key") if b else ""


class AdvancedToggle(QWidget):
    """'고급 옵션 ▸'을 누르면 안쪽 옵션이 펼쳐집니다."""

    def __init__(self, inner: QWidget):
        super().__init__()
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(10)
        self.btn = QPushButton("고급 옵션 ▸")
        self.btn.setProperty("link", True)
        self.btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.inner = inner
        inner.setVisible(False)
        self.btn.clicked.connect(self.toggle)
        lay.addWidget(self.btn, 0, Qt.AlignmentFlag.AlignLeft)
        lay.addWidget(inner)

    def toggle(self):
        v = not self.inner.isVisible()
        self.inner.setVisible(v)
        self.btn.setText("고급 옵션 ▾" if v else "고급 옵션 ▸")
        self.window().adjustSize()


# ────────────────────────────── ② 일괄 풀기 ──────────────────────────────

class BatchRunner(QThread):
    row = pyqtSignal(int, str, str)        # 행 번호, 상태 글자, 색
    overall = pyqtSignal(int)
    finished_all = pyqtSignal(list)        # 암호가 필요한 행 번호 목록

    def __init__(self, jobs, indices, original, flatten, passwords, parent=None):
        super().__init__(parent)
        self.jobs, self.indices = jobs, indices
        self.original, self.flatten, self.passwords = original, flatten, passwords
        self._stop = False

    def stop(self):
        self._stop = True

    def run(self):
        need_pw = []
        try:
            self._run(need_pw)
        finally:
            # 무슨 일이 있어도 화면에 '끝났다'를 알려 멈춘 것처럼 보이지 않게 합니다.
            self.finished_all.emit(sorted(need_pw))

    def _run(self, need_pw):
        done = 0
        workers = 2 if (os.cpu_count() or 2) >= 4 else 1

        def one(i):
            if self._stop:
                return
            job = self.jobs[i]
            if job.missing:
                self.row.emit(i, f"조각 빠짐 ({', '.join(job.missing)})", style.WARN)
                return
            self.row.emit(i, "푸는 중", style.ACCENT)
            try:
                ops.extract_job(job, None, mode="smart", flatten=self.flatten,
                                password=self.passwords.get(i), original=self.original,
                                progress=lambda v: self.row.emit(i, f"푸는 중 {v}%", style.ACCENT),
                                cancel=lambda: self._stop)
                self.row.emit(i, "완료", style.OK)
            except engine.PasswordRequired:
                need_pw.append(i)
                self.row.emit(i, "암호 필요", style.WARN)
            except engine.Cancelled:
                self.row.emit(i, "취소됨", style.MUTED)
            except Exception as e:  # noqa: BLE001
                self.row.emit(i, "실패 · 원본 그대로", "#B91C1C")
                self.row.emit(i, "!" + str(e), "")

        with ThreadPoolExecutor(max_workers=workers) as pool:
            for _ in pool.map(one, self.indices):
                done += 1
                self.overall.emit(int(done * 100 / max(1, len(self.indices))))


class BatchDialog(BaseDialog):
    def __init__(self, parent, folder: Optional[str] = None):
        super().__init__(parent, "폴더 안 모든 압축파일 풀기", 720)
        self.jobs: list[ops.Job] = []
        self.runner: Optional[BatchRunner] = None
        self.passwords: dict[int, str] = {}

        row = QHBoxLayout()
        self.path = QLineEdit(folder or "")
        self.path.setPlaceholderText("압축파일이 들어 있는 폴더")
        pick = QPushButton("폴더 선택")
        pick.clicked.connect(self.pick)
        row.addWidget(self.path, 1)
        row.addWidget(pick)
        self.lay.addLayout(row)

        self.card = frame("card")
        cl = QVBoxLayout(self.card)
        cl.setContentsMargins(0, 0, 0, 0)
        cl.setSpacing(0)
        head = QHBoxLayout()
        head.setContentsMargins(16, 10, 16, 10)
        self.found = label("폴더를 고르면 압축파일을 찾아요")
        self.found.setStyleSheet("font-weight: bold;")
        self.total = label("", muted=True)
        head.addWidget(self.found, 1)
        head.addWidget(self.total)
        cl.addLayout(head)
        self.list = QTreeWidget()
        self.list.setColumnCount(3)
        self.list.setHeaderHidden(True)
        self.list.setRootIsDecorated(False)
        self.list.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        self.list.header().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.list.header().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self.list.header().setSectionResizeMode(2, QHeaderView.ResizeMode.Fixed)
        self.list.header().resizeSection(2, 170)
        self.list.setMinimumHeight(200)
        cl.addWidget(self.list)
        self.lay.addWidget(self.card)

        self.lay.addWidget(label("다 풀고 나서 원본 압축파일은"))
        w, self.orig = choice_row(ORIG_OPTIONS, settings.original_mode())
        self.lay.addWidget(w)

        inner = QWidget()
        il = QVBoxLayout(inner)
        il.setContentsMargins(4, 0, 0, 0)
        self.flatten = QCheckBox("겹친 폴더 자동 정리 (까치 › 까치 › 까치 → 까치)")
        self.flatten.setChecked(True)
        self.recursive = QCheckBox("하위 폴더 안의 압축파일까지 찾기")
        self.recursive.setChecked(True)
        self.recursive.toggled.connect(self.scan)
        il.addWidget(self.flatten)
        il.addWidget(self.recursive)
        self.lay.addWidget(AdvancedToggle(inner))

        self.bar = QProgressBar()
        self.bar.setVisible(False)
        self.lay.addWidget(self.bar)

        self.cancel_btn = QPushButton("닫기")
        self.cancel_btn.clicked.connect(self.close_or_stop)
        self.go = primary("모두 풀기")
        self.go.clicked.connect(lambda: self.start())
        self.set_footer(self.cancel_btn, self.go)
        self.path.editingFinished.connect(self.scan)
        if folder:
            self.scan()

    def pick(self):
        d = QFileDialog.getExistingDirectory(self, "폴더 선택", self.path.text())
        if d:
            self.path.setText(d)
            self.scan()

    def scan(self):
        folder = self.path.text().strip()
        self.list.clear()
        self.jobs = []
        if not folder or not os.path.isdir(folder):
            self.go.setEnabled(False)
            return
        self.jobs = ops.find_archives(folder, self.recursive.isChecked())
        total = 0
        for j in self.jobs:
            size = j.size
            total += size
            rel = os.path.relpath(j.archives[0], folder)
            name = rel if len(j.archives) == 1 else f"{j.name}  (구글 드라이브 {len(j.archives)}개 묶음)"
            it = QTreeWidgetItem([name, fmt_size(size), "대기"])
            it.setTextAlignment(1, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            it.setForeground(2, QColor(style.MUTED))
            self.list.addTopLevelItem(it)
        n = len(self.jobs)
        self.found.setText(f"압축파일 {n}개를 찾았어요" if n else "압축파일이 없어요")
        self.total.setText(fmt_size(total) if n else "")
        self.go.setEnabled(n > 0)

    def start(self, indices=None):
        if not self.jobs:
            return
        original = checked_key(self.orig)
        if original == "delete" and indices is None:
            if QMessageBox.question(self, "영구 삭제 확인",
                                    "다 풀린 원본 압축파일을 휴지통을 거치지 않고 바로 지워요.\n"
                                    "잘 풀린 파일만 지우지만, 지운 원본은 되살릴 수 없어요. 계속할까요?") \
                    != QMessageBox.StandardButton.Yes:
                return
        settings.put("original_mode", original)
        idx = list(range(len(self.jobs))) if indices is None else indices
        self.go.setEnabled(False)
        self.cancel_btn.setText("멈추기")
        self.bar.setVisible(True)
        self.bar.setValue(0)
        self.runner = BatchRunner(self.jobs, idx, original, self.flatten.isChecked(), self.passwords, self)
        self.runner.row.connect(self.set_row)
        self.runner.overall.connect(self.bar.setValue)
        self.runner.finished_all.connect(self.finished)
        self.runner.start()

    def set_row(self, i, text, color):
        it = self.list.topLevelItem(i)
        if not it:
            return
        if text.startswith("!"):
            it.setToolTip(2, text[1:])
            return
        it.setText(2, text)
        if color:
            it.setForeground(2, QColor(color))

    def finished(self, need_pw):
        self.cancel_btn.setText("닫기")
        self.runner = None
        retry = []
        for i in need_pw:
            pw = ask_password(self, os.path.basename(self.jobs[i].archives[0]))
            if pw:
                self.passwords[i] = pw
                retry.append(i)
        if retry:
            self.start(retry)
            return
        self.go.setEnabled(False)
        self.go.setText("다 끝났어요")

    def close_or_stop(self):
        if self.runner:
            self.runner.stop()
            self.cancel_btn.setText("멈추는 중…")
        else:
            self.reject()


# ────────────────────────────── ⑤ 나눠 받은 파일 합치기 ──────────────────────────────

class MergeDialog(BaseDialog):
    def __init__(self, parent, job: ops.Job):
        super().__init__(parent, "나눠 받은 압축파일 합쳐서 풀기", 680)
        self.job = job
        self.dest = os.path.dirname(job.archives[0])
        self.lay.addWidget(label(f"구글 드라이브에서 나눠 받은 파일 {len(job.archives)}개예요", title=True))
        self.lay.addWidget(label("따로 풀지 않고 원래 폴더 하나로 합쳐서 풀어요.", muted=True))
        card = frame("card")
        cl = QVBoxLayout(card)
        cl.setContentsMargins(16, 8, 16, 8)
        for a in job.archives:
            r = QHBoxLayout()
            ok = label("✓")
            ok.setStyleSheet(f"color: {style.OK}; font-weight: bold;")
            r.addWidget(ok)
            r.addWidget(label(os.path.basename(a)), 1)
            r.addWidget(label(fmt_size(os.path.getsize(a)), muted=True))
            cl.addLayout(r)
        for m in job.missing:
            r = QHBoxLayout()
            x = label(f"빠진 조각: -{m}.zip — 마저 받은 뒤에 풀어 주세요")
            x.setStyleSheet(f"color: {style.WARN}; font-weight: bold;")
            r.addWidget(x)
            cl.addLayout(r)
        self.lay.addWidget(card)

        box = frame("notice")
        bl = QVBoxLayout(box)
        bl.setContentsMargins(16, 12, 16, 12)
        self.dest_label = label(os.path.join(self.dest, job.name))
        self.dest_label.setStyleSheet("font-weight: bold;")
        bl.addWidget(self.dest_label)
        bl.addWidget(label("이 폴더 하나에 원래 구조대로 풀려요", muted=True))
        self.lay.addWidget(box)

        self.trash = QCheckBox(f"다 풀리면 원본 압축파일 {len(job.archives)}개는 휴지통으로")
        self.trash.setChecked(settings.original_mode() != "keep")
        self.lay.addWidget(self.trash)

        move = QPushButton("위치 바꾸기")
        move.clicked.connect(self.change_dest)
        self.go = go = primary("합쳐서 풀기")
        go.setEnabled(not job.missing)
        go.clicked.connect(lambda: self.run())
        self.set_footer(move, go)

    def change_dest(self):
        d = QFileDialog.getExistingDirectory(self, "풀 위치", self.dest)
        if d:
            self.dest = d
            self.dest_label.setText(os.path.join(d, self.job.name))

    def run(self):
        self.hide()
        extract_with_ui(self.parentWidget(), self.job, self.dest, "smart",
                        "trash" if self.trash.isChecked() else "keep",
                        on_done=lambda r: (open_path(r.output), self.accept()))


# ────────────────────────────── ④ 메일로 보내기 ──────────────────────────────

class SplitDialog(BaseDialog):
    def __init__(self, parent, sources: list[str]):
        super().__init__(parent, "메일로 보내기 (분할 압축)", 700)
        self.sources = sources
        self.raw = 0
        for s in sources:
            if os.path.isfile(s):
                self.raw += os.path.getsize(s)
            else:
                for r, _d, files in os.walk(s):
                    for f in files:
                        try:
                            self.raw += os.path.getsize(os.path.join(r, f))
                        except OSError:
                            pass
        name = os.path.basename(os.path.normpath(sources[0])) + (f" 외 {len(sources) - 1}개" if len(sources) > 1 else "")
        top = QHBoxLayout()
        t = label(name, title=True)
        top.addWidget(t)
        top.addWidget(label(fmt_size(self.raw), muted=True))
        top.addStretch(1)
        self.lay.addLayout(top)

        self.lay.addWidget(label("어디로 보내나요?"))
        grid = QGridLayout()
        grid.setSpacing(8)
        self.group = QButtonGroup(self)
        self.presets = settings.mail_presets() + [("직접 입력", 0)]
        for i, (n, b) in enumerate(self.presets):
            btn = QPushButton(f"{n}\n{fmt_size(b) if b else '원하는 크기'}")
            btn.setCheckable(True)
            btn.setProperty("target", True)
            self.group.addButton(btn, i)
            grid.addWidget(btn, i // 3, i % 3)
        self.group.button(0).setChecked(True)
        self.group.idClicked.connect(self.picked)
        self.lay.addLayout(grid)
        self.custom_mb = 50

        res = frame("soft")
        rl = QVBoxLayout(res)
        rl.setContentsMargins(20, 16, 20, 16)
        self.result = label("")
        self.result.setStyleSheet("font-size: 15pt; font-weight: bold;")
        self.result_sub = label("받는 사람은 아무 압축 프로그램으로나 풀 수 있어요 (ZIP).", muted=True)
        rl.addWidget(self.result)
        rl.addWidget(self.result_sub)
        self.lay.addWidget(res)

        inner = QWidget()
        il = QVBoxLayout(inner)
        il.setContentsMargins(4, 0, 0, 0)
        self.use7z = QCheckBox("7z 형식으로 더 작게 (받는 사람도 7z를 풀 수 있어야 함)")
        self.use7z.toggled.connect(self.update_result)
        pw_row = QHBoxLayout()
        self.pw_on = QCheckBox("암호 걸기")
        self.pw = QLineEdit()
        self.pw.setEchoMode(QLineEdit.EchoMode.Password)
        self.pw.setPlaceholderText("암호")
        self.pw.setEnabled(False)
        self.pw_on.toggled.connect(self.pw.setEnabled)
        pw_row.addWidget(self.pw_on)
        pw_row.addWidget(self.pw, 1)
        il.addWidget(self.use7z)
        il.addLayout(pw_row)
        self.lay.addWidget(AdvancedToggle(inner))

        cancel = QPushButton("취소")
        cancel.clicked.connect(self.reject)
        self.go = go = primary("압축하기")
        go.clicked.connect(lambda: self.run())
        self.set_footer(cancel, go)
        self.update_result()

    def limit(self) -> int:
        i = self.group.checkedId()
        b = self.presets[i][1]
        return b if b else self.custom_mb * 1024 * 1024

    def picked(self, i):
        if self.presets[i][1] == 0:
            mb, ok = QInputDialog.getInt(self, "직접 입력", "조각 하나의 최대 크기(MB)", self.custom_mb, 1, 100000)
            if ok:
                self.custom_mb = mb
                self.group.button(i).setText(f"직접 입력\n{mb} MB")
        self.update_result()

    def update_result(self):
        cap = int(self.limit() * ops.SAFETY)
        if self.raw <= cap:
            self.result.setText("나눌 필요 없이 파일 1개로 보내면 돼요")
        else:
            n = -(-self.raw // cap)
            self.result.setText(f"{fmt_size(cap)}씩 최대 {n}개로 나눠요")
        self.result_sub.setText("받는 사람도 7z를 풀 수 있어야 해요 (7z)." if self.use7z.isChecked()
                                else "받는 사람은 아무 압축 프로그램으로나 풀 수 있어요 (ZIP).")

    def run(self):
        pw = self.pw.text() if self.pw_on.isChecked() and self.pw.text() else None
        out_dir = os.path.dirname(os.path.abspath(self.sources[0]))
        name = os.path.basename(os.path.normpath(self.sources[0]))
        if len(self.sources) == 1 and os.path.isfile(self.sources[0]):
            name = os.path.splitext(name)[0]
        fmt = "7z" if self.use7z.isChecked() else "zip"
        limit = self.limit()

        def work(progress, cancel):
            return ops.mail_split(self.sources, out_dir, name, limit, fmt, pw, progress, cancel)

        def done(res: ops.SplitResult):
            msg = (f"파일 1개로 만들었어요." if len(res.files) == 1 else f"{len(res.files)}개로 나눠서 만들었어요.")
            if res.note:
                msg += "\n\n" + res.note
            QMessageBox.information(self, "다 됐어요", msg)
            open_path(res.files[0])
            self.accept()

        self.hide()
        run_task(self.parentWidget(), "메일용으로 압축하는 중", name, work, done,
                 lambda e: (show_error(self.parentWidget(), e), self.show()))


# ────────────────────────────── 압축하기 ──────────────────────────────

class CompressDialog(BaseDialog):
    def __init__(self, parent, sources: list[str]):
        super().__init__(parent, "압축하기", 620)
        self.sources = sources
        first = os.path.normpath(sources[0])
        base = os.path.basename(first)
        if os.path.isfile(first) and len(sources) == 1:
            base = os.path.splitext(base)[0]
        self.lay.addWidget(label(base + (f" 외 {len(sources) - 1}개" if len(sources) > 1 else ""), title=True))
        self.lay.addWidget(label("압축파일 이름"))
        self.name = QLineEdit(base)
        self.lay.addWidget(self.name)
        w, self.fmt = choice_row([("zip", "ZIP (어디서나 열림)"), ("7z", "7z (더 작게)")], "zip")
        self.lay.addWidget(w)

        inner = QWidget()
        il = QVBoxLayout(inner)
        il.setContentsMargins(4, 0, 0, 0)
        lv = QHBoxLayout()
        lv.addWidget(label("압축 속도"))
        self.level = QComboBox()
        self.level.addItems(["빠르게", "보통", "가장 작게 (느림)"])
        self.level.setCurrentIndex({3: 0, 5: 1, 9: 2}.get(settings.compress_level(), 0))
        lv.addWidget(self.level, 1)
        il.addLayout(lv)
        pw_row = QHBoxLayout()
        self.pw_on = QCheckBox("암호 걸기")
        self.pw = QLineEdit()
        self.pw.setEchoMode(QLineEdit.EchoMode.Password)
        self.pw.setEnabled(False)
        self.pw_on.toggled.connect(self.pw.setEnabled)
        pw_row.addWidget(self.pw_on)
        pw_row.addWidget(self.pw, 1)
        il.addLayout(pw_row)
        self.lay.addWidget(AdvancedToggle(inner))

        mail = QPushButton("메일로 보내기 (분할 압축)…")
        mail.clicked.connect(self.to_mail)
        self.go = go = primary("압축하기")
        go.clicked.connect(lambda: self.run())
        self.set_footer(mail, go)

    def to_mail(self):
        self.hide()
        SplitDialog(self.parentWidget(), self.sources).exec()
        self.accept()

    def run(self):
        fmt = checked_key(self.fmt) or "zip"
        level = [3, 5, 9][self.level.currentIndex()]
        settings.put("compress_level", level)
        name = self.name.text().strip() or "압축파일"
        out = os.path.join(os.path.dirname(os.path.abspath(self.sources[0])), f"{name}.{fmt}")
        pw = self.pw.text() if self.pw_on.isChecked() and self.pw.text() else None

        def work(progress, cancel):
            return ops.compress_items(self.sources, out, fmt, level, pw, progress, cancel)

        self.hide()
        run_task(self.parentWidget(), "압축하는 중", name, work,
                 lambda p: (open_path(p), self.accept()),
                 lambda e: (show_error(self.parentWidget(), e), self.show()))


# ────────────────────────────── 설정 ──────────────────────────────

class SettingsDialog(BaseDialog):
    def __init__(self, parent):
        super().__init__(parent, "설정", 600)
        self.lay.addWidget(label("다 풀고 나서 원본 압축파일은 (기본값)"))
        w, self.orig = choice_row(ORIG_OPTIONS, settings.original_mode())
        self.lay.addWidget(w)
        self.lay.addWidget(label("압축 속도 (기본값)"))
        w2, self.level = choice_row([("3", "빠르게"), ("5", "보통"), ("9", "가장 작게")], str(settings.compress_level()))
        self.lay.addWidget(w2)

        self.lay.addWidget(label("메일 첨부 한도 (서비스 정책이 바뀌면 숫자만 고치세요)"))
        self.table = QTableWidget(0, 2)
        self.table.setHorizontalHeaderLabels(["받는 곳", "한도 (MB)"])
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.table.verticalHeader().setVisible(False)
        for n, b in settings.mail_presets():
            r = self.table.rowCount()
            self.table.insertRow(r)
            self.table.setItem(r, 0, QTableWidgetItem(n))
            self.table.setItem(r, 1, QTableWidgetItem(str(round(b / 1024 / 1024))))
        self.table.setMinimumHeight(190)
        self.lay.addWidget(self.table)
        reset = QPushButton("기본값으로 되돌리기")
        reset.setProperty("link", True)
        reset.clicked.connect(self.reset_presets)
        self.lay.addWidget(reset, 0, Qt.AlignmentFlag.AlignLeft)

        self.auto = QCheckBox("새 버전이 나오면 자동으로 알려주기")
        self.auto.setChecked(settings.auto_update())
        self.lay.addWidget(self.auto)
        ver = QHBoxLayout()
        ver.addWidget(label(f"현재 버전 {VERSION}", muted=True))
        upd = QPushButton("업데이트 확인")
        upd.clicked.connect(self.check_update)
        ver.addStretch(1)
        ver.addWidget(upd)
        self.lay.addLayout(ver)

        cancel = QPushButton("취소")
        cancel.clicked.connect(self.reject)
        self.save_btn = save = primary("저장")
        save.clicked.connect(lambda: self.save())
        self.set_footer(cancel, save)

    def reset_presets(self):
        self.table.setRowCount(0)
        for n, b in ops.MAIL_PRESETS:
            r = self.table.rowCount()
            self.table.insertRow(r)
            self.table.setItem(r, 0, QTableWidgetItem(n))
            self.table.setItem(r, 1, QTableWidgetItem(str(round(b / 1024 / 1024))))

    def save(self):
        items = []
        for r in range(self.table.rowCount()):
            n = (self.table.item(r, 0).text() if self.table.item(r, 0) else "").strip()
            try:
                mb = float((self.table.item(r, 1).text() if self.table.item(r, 1) else "").strip())
            except ValueError:
                QMessageBox.warning(self, "확인", f"'{n}'의 한도에 숫자를 넣어 주세요.")
                return
            if n and mb > 0:
                items.append((n, int(mb * 1024 * 1024)))
        settings.set_mail_presets(items)
        settings.put("original_mode", checked_key(self.orig))
        settings.put("compress_level", int(checked_key(self.level)))
        settings.put("auto_update", self.auto.isChecked())
        self.accept()

    def check_update(self):
        from ..updater import check_now
        check_now(self, silent=False)
