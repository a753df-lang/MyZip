"""화면 동작 테스트: 실제 창을 띄우고 버튼을 눌러 끝까지 실행한 뒤 결과 파일을 확인합니다."""
import os
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from PyQt6.QtCore import Qt  # noqa: E402
from PyQt6.QtWidgets import QMessageBox, QInputDialog  # noqa: E402

from tunazip import settings  # noqa: E402
from tunazip.core import engine, ops  # noqa: E402
from tunazip.ui import common, dialogs, flows, main_window  # noqa: E402
from test_core import digest_tree, make_tree, sz  # noqa: E402


@pytest.fixture(autouse=True)
def quiet(monkeypatch, tmp_path):
    opened = []
    for mod in (common, dialogs, flows, main_window):
        if hasattr(mod, "open_path"):
            monkeypatch.setattr(mod, "open_path", lambda p: opened.append(p))
    msgs = []
    monkeypatch.setattr(QMessageBox, "information", lambda *a, **k: msgs.append(("info", a[2] if len(a) > 2 else "")))
    monkeypatch.setattr(QMessageBox, "warning", lambda *a, **k: msgs.append(("warn", a[2] if len(a) > 2 else "")))
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: QMessageBox.StandardButton.Yes)
    settings._s = None
    from PyQt6.QtCore import QSettings
    QSettings.setPath(QSettings.Format.NativeFormat, QSettings.Scope.UserScope, str(tmp_path / "cfg"))
    settings.store().clear()
    from PyQt6.QtWidgets import QApplication
    from tunazip.ui import style
    style.apply(QApplication.instance())
    return opened, msgs


def click(qtbot, button):
    """사용자가 실제로 버튼을 누르는 것과 똑같이 마우스로 클릭합니다."""
    assert button.isEnabled() and button.isVisible() or button.isEnabled()
    qtbot.mouseClick(button, Qt.MouseButton.LeftButton)


def wait_idle(qtbot, cond, timeout=20000):
    qtbot.waitUntil(cond, timeout=timeout)


def test_main_window_open_and_extract(qtbot, tmp_path, quiet):
    opened, msgs = quiet
    src = tmp_path / "src"
    make_tree(src, {"까치": {"까치": {"까치": {"a.txt": b"A", "사진": {"b.jpg": os.urandom(5000)}}}}})
    sz(["a", "-tzip", str(tmp_path / "까치.zip"), "까치"], cwd=src)
    w = main_window.MainWindow()
    qtbot.addWidget(w)
    w.show()
    w.open_archive(str(tmp_path / "까치.zip"))
    wait_idle(qtbot, lambda: w.archive is not None)
    assert w.stack.currentIndex() == 1
    assert "자동으로 정리" in w.notice_text.text()
    assert w.tree.topLevelItemCount() == 1
    click(qtbot, w.extract_btn)                # '풀기' 버튼을 실제로 누름
    wait_idle(qtbot, lambda: "다 풀었어요" in w.notice_text.text())
    assert (tmp_path / "까치" / "a.txt").read_bytes() == b"A"
    assert (tmp_path / "까치" / "사진" / "b.jpg").exists()
    assert (tmp_path / "까치.zip").exists()           # 기본값: 원본 그대로


def test_password_prompt_flow(qtbot, tmp_path, monkeypatch):
    src = tmp_path / "src"
    make_tree(src, {"비밀": {"a.txt": b"s"}})
    sz(["a", "-t7z", "-ppw", "-mhe=on", str(tmp_path / "비밀.7z"), "비밀"], cwd=src)
    answers = iter([("wrong", True), ("pw", True)])
    monkeypatch.setattr(QInputDialog, "getText", lambda *a, **k: next(answers))
    w = main_window.MainWindow()
    qtbot.addWidget(w)
    w.open_archive(str(tmp_path / "비밀.7z"))
    wait_idle(qtbot, lambda: w.archive is not None)
    assert w.password == "pw"
    w.extract_clicked()
    wait_idle(qtbot, lambda: (tmp_path / "비밀" / "a.txt").exists())


def test_batch_dialog(qtbot, tmp_path, quiet):
    src = tmp_path / "src"
    make_tree(src, {"하나": {"a.txt": b"1"}, "둘": {"둘": {"b.txt": b"2"}}, "비밀": {"c.txt": b"3"}})
    box = tmp_path / "box"
    box.mkdir()
    sz(["a", "-tzip", str(box / "하나.zip"), "하나"], cwd=src)
    sz(["a", "-t7z", str(box / "둘.7z"), "둘"], cwd=src)
    sz(["a", "-tzip", "-pxyz", str(box / "비밀.zip"), "비밀"], cwd=src)
    (box / "깨진.zip").write_bytes(b"PK\x03\x04garbage")
    d = dialogs.BatchDialog(None, str(box))
    qtbot.addWidget(d)
    d.show()
    assert d.list.topLevelItemCount() == 4
    d.orig.button(1).setChecked(True)          # 휴지통으로
    import send2trash
    trashed = []
    import tunazip.core.ops as o
    orig_delete = o.delete_files
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(send2trash, "send2trash", lambda p: (trashed.append(p), os.remove(p)))
        mp.setattr(QInputDialog, "getText", lambda *a, **k: ("xyz", True))
        click(qtbot, d.go)                     # '모두 풀기' 버튼을 실제로 누름
        wait_idle(qtbot, lambda: d.go.text() == "다 끝났어요")
    statuses = {d.list.topLevelItem(i).text(0): d.list.topLevelItem(i).text(2) for i in range(4)}
    assert statuses["하나.zip"] == "완료" and statuses["둘.7z"] == "완료" and statuses["비밀.zip"] == "완료"
    assert statuses["깨진.zip"].startswith("실패")
    assert (box / "하나" / "a.txt").read_bytes() == b"1"
    assert (box / "둘" / "b.txt").read_bytes() == b"2"           # 둘/둘 → 둘 정리
    assert (box / "비밀" / "c.txt").read_bytes() == b"3"
    assert (box / "깨진.zip").exists()                             # 실패한 원본은 그대로
    assert sorted(Path(p).name for p in trashed) == ["둘.7z", "비밀.zip", "하나.zip"]


def test_split_dialog(qtbot, tmp_path, quiet):
    src = tmp_path / "현장 사진"
    make_tree(src, {f"{i}.jpg": os.urandom(300_000) for i in range(10)})
    d = dialogs.SplitDialog(None, [str(src)])
    qtbot.addWidget(d)
    assert "나눌 필요 없이" in d.result.text()           # 첫 칸 = 네이버 대용량
    settings.set_mail_presets([("테스트", 1_000_000)])
    d2 = dialogs.SplitDialog(None, [str(src)])
    qtbot.addWidget(d2)
    d2.show()
    assert "최대" in d2.result.text()
    click(qtbot, d2.go)
    wait_idle(qtbot, lambda: len(list(tmp_path.glob("현장 사진_*.zip"))) >= 3, 30000)
    parts = sorted(tmp_path.glob("현장 사진_*.zip"))
    names = []
    for p in parts:
        assert p.stat().st_size <= 1_000_000 * ops.SAFETY
        with zipfile.ZipFile(p) as zf:
            names += zf.namelist()
    assert sorted(n.split("/")[-1] for n in names if not n.endswith("/")) == sorted(f"{i}.jpg" for i in range(10))


def test_merge_dialog(qtbot, tmp_path, quiet):
    dl = tmp_path / "dl"
    dl.mkdir()
    for i in (1, 2):
        with zipfile.ZipFile(dl / f"자료-20261201T051233Z-{i:03d}.zip", "w") as zf:
            zf.writestr(f"자료/{i}/f.txt", str(i))
    job = ops.find_archives(str(dl))[0]
    d = dialogs.MergeDialog(None, job)
    qtbot.addWidget(d)
    d.show()
    d.trash.setChecked(False)
    click(qtbot, d.go)
    wait_idle(qtbot, lambda: (dl / "자료" / "2" / "f.txt").exists())
    assert (dl / "자료" / "1" / "f.txt").read_text() == "1"


def test_compress_dialog(qtbot, tmp_path, quiet):
    src = tmp_path / "자료"
    make_tree(src, {"a.txt": b"a", "b": {"c.txt": b"c"}})
    d = dialogs.CompressDialog(None, [str(src)])
    qtbot.addWidget(d)
    d.show()
    click(qtbot, d.fmt.button(1))        # 7z
    click(qtbot, d.go)
    wait_idle(qtbot, lambda: (tmp_path / "자료.7z").exists())
    r = ops.extract_job(str(tmp_path / "자료.7z"), str(tmp_path / "chk"))
    assert digest_tree(Path(r.output)) == digest_tree(src)


def test_settings_dialog_saves(qtbot, tmp_path):
    d = dialogs.SettingsDialog(None)
    qtbot.addWidget(d)
    d.show()
    click(qtbot, d.orig.button(1))
    d.table.item(1, 1).setText("12")
    click(qtbot, d.save_btn)
    assert settings.original_mode() == "trash"
    assert dict(settings.mail_presets())["네이버 메일"] == 12 * 1024 * 1024


def test_cli_controller_extract_and_zip(qtbot, tmp_path, quiet):
    from PyQt6.QtWidgets import QApplication
    from tunazip import app as appmod
    src = tmp_path / "src"
    make_tree(src, {"하나": {"a.txt": b"1"}})
    sz(["a", "-tzip", str(tmp_path / "하나.zip"), "하나"], cwd=src)
    dl = tmp_path
    for i in (1, 2):
        with zipfile.ZipFile(dl / f"묶음-20261201T051233Z-{i:03d}.zip", "w") as zf:
            zf.writestr(f"묶음/{i}.txt", str(i))
    ctl = appmod.Controller(QApplication.instance())
    ctl.app = type("A", (), {"quit": lambda self: None, "topLevelWidgets": lambda self: []})()
    # 탐색기에서 3개 파일을 골라 '여기에 풀기' 한 것처럼 (드라이브 조각 1개만 골라도 묶음 전체)
    ctl.queue("--x-smart", [str(tmp_path / "하나.zip")])
    ctl.queue("--x-smart", [str(dl / "묶음-20261201T051233Z-002.zip")])
    wait_idle(qtbot, lambda: (tmp_path / "하나" / "a.txt").exists() and (dl / "묶음" / "1.txt").exists())
    assert (dl / "묶음" / "2.txt").read_text() == "2"
    ctl.queue("--zip", [str(src / "하나")])
    wait_idle(qtbot, lambda: (src / "하나.zip").exists())
    wait_idle(qtbot, lambda: ctl.active == 0)
    ctl.server.close()


def test_single_instance_handoff(qtbot, tmp_path, monkeypatch):
    from PyQt6.QtWidgets import QApplication
    from tunazip import app as appmod
    monkeypatch.setattr(appmod, "SERVER", "TunaZipTest-" + os.urandom(4).hex())
    got = []
    ctl = appmod.Controller(QApplication.instance())
    monkeypatch.setattr(ctl, "run", lambda c, p: got.append((c, p)))
    # 다른 프로세스가 보낸 것처럼: 별도 파이썬 프로세스에서 요청 전송
    code = (f"import sys; sys.path.insert(0, {str(Path(__file__).resolve().parents[1])!r});"
            f"from PyQt6.QtCore import QCoreApplication; a=QCoreApplication([]);"
            f"import tunazip.app as m; m.SERVER={appmod.SERVER!r};"
            f"print(m.send_to_running('--x-smart', ['/a.zip','/b.zip']))")
    import threading
    out = {}
    t = threading.Thread(target=lambda: out.setdefault("r", subprocess.run(
        [sys.executable, "-c", code], capture_output=True, text=True, env={**os.environ, "QT_QPA_PLATFORM": "offscreen"})))
    t.start()
    wait_idle(qtbot, lambda: bool(got), 10000)
    t.join()
    assert out["r"].stdout.strip() == "True"
    assert got == [("--x-smart", ["/a.zip", "/b.zip"])]
    ctl.server.close()


def test_cli_fix_names(qtbot, tmp_path, quiet):
    import unicodedata
    from PyQt6.QtWidgets import QApplication
    from tunazip import app as appmod
    nfd = unicodedata.normalize("NFD", "맥 폴더")
    make_tree(tmp_path / nfd, {unicodedata.normalize("NFD", "한글.txt"): b"x"})
    ctl = appmod.Controller(QApplication.instance())
    ctl.app = type("A", (), {"quit": lambda self: None, "topLevelWidgets": lambda self: []})()
    ctl.queue("--fix-names", [str(tmp_path / nfd)])
    wait_idle(qtbot, lambda: (tmp_path / "맥 폴더" / "한글.txt").exists())
    wait_idle(qtbot, lambda: ctl.active == 0)
    assert any("고쳤어요" in m[1] for m in quiet[1])
    ctl.server.close()


def test_main_window_shows_mac_names(qtbot, tmp_path, quiet):
    import unicodedata
    src = tmp_path / "src"
    make_tree(src, {unicodedata.normalize("NFD", "바다"): {unicodedata.normalize("NFD", "사진.jpg"): b"1"}})
    sz(["a", "-tzip", str(tmp_path / "m.zip"), unicodedata.normalize("NFD", "바다")], cwd=src)
    w = main_window.MainWindow()
    qtbot.addWidget(w)
    w.open_archive(str(tmp_path / "m.zip"))
    wait_idle(qtbot, lambda: w.archive is not None)
    top = w.tree.topLevelItem(0)
    assert top.text(0) == "바다" and top.child(0).text(0) == "사진.jpg"



def test_batch_button_with_delete_confirm(qtbot, tmp_path, quiet):
    """'영구 삭제'를 고르고 '모두 풀기'를 실제로 눌렀을 때 확인 후 끝까지 동작"""
    src = tmp_path / "src"
    make_tree(src, {"a": {"x.txt": b"x"}})
    box = tmp_path / "box"
    box.mkdir()
    sz(["a", "-tzip", str(box / "a.zip"), "a"], cwd=src)
    d = dialogs.BatchDialog(None, str(box))
    qtbot.addWidget(d)
    d.show()
    click(qtbot, d.orig.button(2))
    click(qtbot, d.go)
    wait_idle(qtbot, lambda: d.go.text() == "다 끝났어요")
    assert (box / "a" / "x.txt").read_bytes() == b"x" and not (box / "a.zip").exists()


def test_light_theme_even_in_dark_mode(qtbot, tmp_path):
    """윈도우 다크 모드여도 목록이 흰 배경 + 진한 글자로 보여야 함"""
    from PyQt6.QtGui import QColor, QPalette
    from PyQt6.QtWidgets import QApplication
    from tunazip.ui import style
    app = QApplication.instance()
    dark = QPalette()
    for role in (QPalette.ColorRole.Window, QPalette.ColorRole.Base, QPalette.ColorRole.Button):
        dark.setColor(role, QColor("#202020"))
    for role in (QPalette.ColorRole.Text, QPalette.ColorRole.WindowText):
        dark.setColor(role, QColor("#FFFFFF"))
    app.setPalette(dark)                       # 다크 모드 흉내
    try:
        app.styleHints().setColorScheme(Qt.ColorScheme.Dark)
    except AttributeError:
        pass
    style.apply(app)                           # 프로그램 시작 때 하는 것과 같음
    box = tmp_path / "box"
    box.mkdir()
    with zipfile.ZipFile(box / "음악.zip", "w") as zf:
        zf.writestr("a.mp3", "x")
    d = dialogs.BatchDialog(None, str(box))
    qtbot.addWidget(d)
    d.resize(720, 600)
    d.show()
    qtbot.waitExposed(d)
    vp = d.list.viewport()
    img = vp.grab().toImage()
    bg = img.pixelColor(img.width() - 5, img.height() - 5)
    assert bg.lightness() > 240, bg.name()
    assert d.list.palette().color(QPalette.ColorRole.Text).lightness() < 80
    m = main_window.MainWindow()
    qtbot.addWidget(m)
    m.show()
    img = m.tree.viewport().grab().toImage()
    assert img.pixelColor(img.width() - 5, img.height() - 5).lightness() > 240


def test_unexpected_error_shows_message_not_crash(qtbot, tmp_path, monkeypatch, quiet):
    """작업 스레드에서 예상 못 한 오류가 나도 꺼지지 않고 오류 창 + 기록"""
    import sys as _sys
    from tunazip import app as appmod
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    old = _sys.excepthook
    shown = []
    monkeypatch.setattr(QMessageBox, "warning", lambda *a, **k: shown.append(a[2]))
    try:
        appmod.install_error_handler()
        from PyQt6.QtCore import QThread

        class Boom(QThread):
            def run(self):
                raise RuntimeError("테스트용 오류")
        t = Boom()
        t.start()
        wait_idle(qtbot, lambda: bool(shown))
        t.wait()
    finally:
        _sys.excepthook = old
    assert "테스트용 오류" in shown[0]
    assert "테스트용 오류" in (tmp_path / "TunaZip" / "error.log").read_text(encoding="utf-8")
