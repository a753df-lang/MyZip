"""① 메인 창: 압축파일 열어보기, 풀기, 압축하기, 폴더 일괄 풀기."""
from __future__ import annotations

import os
from typing import Optional

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (QFileDialog, QHBoxLayout, QHeaderView, QMainWindow, QMessageBox,
                             QPushButton, QStackedWidget, QTreeWidget, QTreeWidgetItem, QVBoxLayout,
                             QWidget)

from .. import settings
from ..core import engine, ops
from ..version import APP_NAME
from .common import ask_password, fmt_size, frame, label, open_path, primary, run_task, show_error
from .dialogs import BatchDialog, CompressDialog, MergeDialog, SettingsDialog
from .flows import extract_with_ui


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(APP_NAME)
        self.resize(1100, 720)
        self.setAcceptDrops(True)
        self.archive: Optional[str] = None
        self.password: Optional[str] = None

        root = QWidget()
        self.setCentralWidget(root)
        lay = QVBoxLayout(root)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)

        bar = QWidget()
        bl = QHBoxLayout(bar)
        bl.setContentsMargins(24, 16, 24, 16)
        bl.setSpacing(10)
        self.extract_btn = primary("풀기")
        self.extract_btn.clicked.connect(self.extract_clicked)
        compress = QPushButton("압축하기")
        compress.clicked.connect(self.compress_clicked)
        batch = QPushButton("폴더 일괄 풀기")
        batch.clicked.connect(lambda: BatchDialog(self).exec())
        gear = QPushButton("설정")
        gear.clicked.connect(lambda: SettingsDialog(self).exec())
        for b in (self.extract_btn, compress, batch):
            b.setMinimumHeight(42)
            bl.addWidget(b)
        bl.addStretch(1)
        gear.setMinimumHeight(42)
        bl.addWidget(gear)
        lay.addWidget(bar)
        line = frame("footer")
        line.setFixedHeight(1)
        lay.addWidget(line)

        self.stack = QStackedWidget()
        lay.addWidget(self.stack, 1)

        # 빈 화면: 끌어다 놓기 안내
        empty = QWidget()
        el = QVBoxLayout(empty)
        el.addStretch(1)
        t = label("압축파일이나 폴더를 여기에 끌어다 놓으세요", title=True)
        t.setAlignment(Qt.AlignmentFlag.AlignCenter)
        s = label("압축파일은 열어서 보여주고, 일반 파일·폴더는 압축해요.", muted=True)
        s.setAlignment(Qt.AlignmentFlag.AlignCenter)
        el.addWidget(t)
        el.addWidget(s)
        el.addStretch(1)
        self.stack.addWidget(empty)

        # 압축파일 보기 화면
        view = QWidget()
        vl = QVBoxLayout(view)
        vl.setContentsMargins(24, 16, 24, 8)
        vl.setSpacing(10)
        head = QHBoxLayout()
        self.name_label = label("", title=True)
        self.info_label = label("", muted=True)
        head.addWidget(self.name_label)
        head.addWidget(self.info_label)
        head.addStretch(1)
        vl.addLayout(head)
        self.notice = frame("notice")
        nl = QHBoxLayout(self.notice)
        nl.setContentsMargins(14, 10, 14, 10)
        self.notice_text = label("")
        nl.addWidget(self.notice_text, 1)
        self.notice_btn = QPushButton("폴더 열기")
        self.notice_btn.setVisible(False)
        nl.addWidget(self.notice_btn)
        vl.addWidget(self.notice)
        self.tree = QTreeWidget()
        self.tree.setColumnCount(3)
        self.tree.setHeaderLabels(["이름", "크기", "수정한 날짜"])
        self.tree.header().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.tree.header().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self.tree.header().setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        vl.addWidget(self.tree, 1)
        self.stack.addWidget(view)

        foot = label("  파일을 이 창에 끌어다 놓으면 바로 압축하거나 풀 수 있어요.", muted=True)
        foot.setContentsMargins(24, 6, 24, 10)
        lay.addWidget(foot)

    # ───────── 끌어다 놓기 ─────────
    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls():
            e.acceptProposedAction()

    def dropEvent(self, e):
        paths = [u.toLocalFile() for u in e.mimeData().urls() if u.isLocalFile()]
        if not paths:
            return
        if len(paths) == 1 and os.path.isfile(paths[0]) and ops.is_archive(paths[0]):
            self.open_archive(paths[0])
        elif all(os.path.isfile(p) and ops.is_archive(p) for p in paths):
            jobs = ops.group_archives(paths)
            for j in jobs:
                self.extract_job(j)
        else:
            CompressDialog(self, paths).exec()

    # ───────── 열어보기 ─────────
    def open_archive(self, path: str, password: Optional[str] = None, tries: int = 0) -> None:
        cp = None
        if path.lower().endswith(".zip"):
            from ..core.encoding import detect_zip_codepage
            cp = detect_zip_codepage(path)

        def work(progress, cancel):
            if cp:
                return _list_zip_py(path, cp)
            return engine.list_archive(path, password)

        def done(info: engine.ArchiveInfo):
            self.archive, self.password = path, password
            self.show_listing(path, info)

        def err(e):
            if isinstance(e, engine.PasswordRequired) and tries < 5:
                pw = ask_password(self, os.path.basename(path), retry=password is not None)
                if pw:
                    self.open_archive(path, pw, tries + 1)
                return
            show_error(self, e)

        run_task(self, "여는 중", os.path.basename(path), work, done, err)

    def show_listing(self, path: str, info: engine.ArchiveInfo) -> None:
        self.tree.clear()
        nodes: dict[str, QTreeWidgetItem] = {}

        def node_for(folder: str) -> Optional[QTreeWidgetItem]:
            if not folder:
                return None
            if folder in nodes:
                return nodes[folder]
            parent_path, _, name = folder.replace("\\", "/").rpartition("/")
            parent = node_for(parent_path)
            it = QTreeWidgetItem([name, "", ""])
            (parent.addChild(it) if parent else self.tree.addTopLevelItem(it))
            nodes[folder] = it
            return it

        for e in info.entries:
            p = ops.nfc(e.path.replace("\\", "/").strip("/"))
            if e.is_dir:
                node_for(p)
                continue
            folder, _, name = p.rpartition("/")
            parent = node_for(folder)
            it = QTreeWidgetItem([name, fmt_size(e.size), e.modified[:16]])
            it.setTextAlignment(1, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            (parent.addChild(it) if parent else self.tree.addTopLevelItem(it))
        self.tree.expandToDepth(2)
        self.name_label.setText(ops.nfc(os.path.basename(path)))
        self.info_label.setText(f"· 파일 {info.file_count}개 · {fmt_size(info.total_size)}")
        chain = _same_name_chain(info)
        self.notice_btn.setVisible(False)
        if chain > 1:
            self.notice_text.setText(f"겹친 폴더({' › '.join([_top_name(info)] * chain)})는 풀 때 자동으로 정리돼요.")
            self.notice.setVisible(True)
        else:
            self.notice.setVisible(False)
        self.stack.setCurrentIndex(1)
        self.setWindowTitle(f"{os.path.basename(path)} - {APP_NAME}")

    # ───────── 버튼 ─────────
    def extract_clicked(self):
        if not self.archive:
            path, _ = QFileDialog.getOpenFileName(self, "압축파일 선택")
            if not path:
                return
            self.open_archive(path)
            return
        job = ops.Job(ops.expand_drive_group(self.archive), ops.archive_stem(self.archive))
        self.extract_job(job, self.password)

    def extract_job(self, job: ops.Job, password: Optional[str] = None):
        if len(job.archives) > 1 or job.missing:
            MergeDialog(self, job).exec()
            return

        def done(res: ops.ExtractResult):
            self.notice_text.setText(f"다 풀었어요 → {res.output}")
            self.notice.setVisible(True)
            self.notice_btn.setVisible(True)
            try:
                self.notice_btn.clicked.disconnect()
            except TypeError:
                pass
            self.notice_btn.clicked.connect(lambda: open_path(res.output))
            if self.stack.currentIndex() == 0:
                open_path(res.output)
        extract_with_ui(self, job, None, "smart", settings.original_mode(), done, password)

    def compress_clicked(self):
        paths, _ = QFileDialog.getOpenFileNames(self, "압축할 파일 선택 (폴더는 창에 끌어다 놓으세요)")
        if paths:
            CompressDialog(self, paths).exec()


def _top_name(info: engine.ArchiveInfo) -> str:
    firsts = {ops.nfc(e.path.replace("\\", "/").split("/")[0]) for e in info.entries}
    return firsts.pop() if len(firsts) == 1 else ""


def _same_name_chain(info: engine.ArchiveInfo) -> int:
    """'까치/까치/까치/…'처럼 같은 이름 폴더가 몇 겹인지 셉니다."""
    paths = [ops.nfc(e.path.replace("\\", "/")).split("/") for e in info.entries if not e.is_dir]
    if not paths:
        return 0
    top = _top_name(info)
    if not top:
        return 0
    depth = 0
    while all(len(p) > depth + 1 and p[depth].casefold() == top.casefold() for p in paths):
        depth += 1
    return depth


def _list_zip_py(path: str, cp: str) -> engine.ArchiveInfo:
    import zipfile
    info = engine.ArchiveInfo(type="zip")
    with zipfile.ZipFile(path, metadata_encoding="cp949" if cp == "949" else "utf-8") as zf:
        for i in zf.infolist():
            d = i.date_time
            info.entries.append(engine.Entry(
                path=i.filename.rstrip("/"), size=i.file_size, packed=i.compress_size, is_dir=i.is_dir(),
                modified=f"{d[0]:04d}-{d[1]:02d}-{d[2]:02d} {d[3]:02d}:{d[4]:02d}", encrypted=bool(i.flag_bits & 1)))
    return info
