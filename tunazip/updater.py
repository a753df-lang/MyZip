"""자동 업데이트: GitHub Releases에 올린 새 설치 파일을 받아 실행합니다.

새 버전 내는 법 (README 참고):
  1) tunazip/version.py 의 VERSION을 올림 (예: 1.0.1)
  2) git tag v1.0.1 && git push --tags  → GitHub Actions가 설치 파일을 만들어 릴리스에 올림
  3) 사용자 PC의 TunaZip이 다음 실행 때 알아서 알려주고 업데이트함
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import urllib.request
from dataclasses import dataclass
from typing import Optional

from .version import APP_NAME, UPDATE_REPO, VERSION

API = "https://api.github.com/repos/{repo}/releases/latest"
UA = f"{APP_NAME}/{VERSION}"


@dataclass
class Release:
    version: str
    url: str
    size: int
    sha256: Optional[str]
    notes: str


def parse_version(v: str) -> tuple[int, ...]:
    nums = re.findall(r"\d+", v)
    return tuple(int(n) for n in nums[:4]) or (0,)


def is_newer(remote: str, local: str = VERSION) -> bool:
    return parse_version(remote) > parse_version(local)


def parse_release(data: dict) -> Optional[Release]:
    tag = data.get("tag_name") or ""
    if data.get("draft") or data.get("prerelease"):
        return None
    asset = next((a for a in data.get("assets", [])
                  if a.get("name", "").lower().endswith("setup.exe")), None)
    if not asset:
        return None
    body = data.get("body") or ""
    m = re.search(r"sha256[:=\s]+([0-9a-fA-F]{64})", body, re.I)
    return Release(version=tag.lstrip("vV"), url=asset["browser_download_url"], size=int(asset.get("size", 0)),
                   sha256=m.group(1).lower() if m else None, notes=body.split("sha256")[0].strip()[:800])


def fetch_latest(repo: str = UPDATE_REPO, timeout: float = 8.0) -> Optional[Release]:
    req = urllib.request.Request(API.format(repo=repo), headers={"User-Agent": UA,
                                                               "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return parse_release(json.loads(r.read().decode("utf-8")))


def download(rel: Release, progress=None, cancel=None) -> str:
    """받은 뒤 크기와 SHA256을 확인합니다. 하나라도 다르면 파일을 지우고 실패로 처리합니다."""
    dst = os.path.join(tempfile.gettempdir(), f"{APP_NAME}-{rel.version}-Setup.exe")
    req = urllib.request.Request(rel.url, headers={"User-Agent": UA})
    h = hashlib.sha256()
    got = 0
    with urllib.request.urlopen(req, timeout=30) as r, open(dst, "wb") as f:
        total = int(r.headers.get("Content-Length") or rel.size or 0)
        while True:
            if cancel and cancel():
                f.close()
                os.remove(dst)
                raise RuntimeError("업데이트를 취소했어요.")
            chunk = r.read(1 << 20)
            if not chunk:
                break
            f.write(chunk)
            h.update(chunk)
            got += len(chunk)
            if progress and total:
                progress(int(got * 100 / total))
    if rel.size and got != rel.size:
        os.remove(dst)
        raise RuntimeError("받은 파일 크기가 맞지 않아요. 다시 시도해 주세요.")
    if rel.sha256 and h.hexdigest() != rel.sha256:
        os.remove(dst)
        raise RuntimeError("받은 파일 검증(SHA256)에 실패했어요. 업데이트하지 않았어요.")
    return dst


def launch_installer(path: str) -> None:
    # /SILENT: 진행 창만 보여주고 자동 설치, 끝나면 TunaZip을 다시 켭니다.
    subprocess.Popen([path, "/SILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/CLOSEAPPLICATIONS"])


# ───────────────────────── 화면 연결 ─────────────────────────

def check_now(parent, silent: bool = True) -> None:
    from PyQt6.QtWidgets import QApplication, QMessageBox

    from . import settings
    from .ui.common import Worker, run_task

    if not getattr(sys, "frozen", False) and silent:
        return          # 개발 중(파이썬으로 실행)에는 자동 확인을 하지 않습니다.

    w = Worker(lambda p, c: fetch_latest(), parent)

    def got(rel: Optional[Release]):
        settings.put("last_update_check", int(time.time()))
        if not rel or not is_newer(rel.version):
            if not silent:
                QMessageBox.information(parent, "업데이트", f"지금 최신 버전({VERSION})이에요.")
            return
        msg = f"새 버전 {rel.version}이 나왔어요. (지금 {VERSION})\n\n{rel.notes}\n\n지금 업데이트할까요?"
        if QMessageBox.question(parent, "업데이트", msg) != QMessageBox.StandardButton.Yes:
            return

        def done(path):
            launch_installer(path)
            QApplication.quit()

        run_task(parent, "업데이트 받는 중", f"{APP_NAME} {rel.version}",
                 lambda p, c: download(rel, p, c), done)

    def fail(e):
        if not silent:
            QMessageBox.warning(parent, "업데이트", f"업데이트를 확인하지 못했어요.\n{e}")

    w.succeeded.connect(got)
    w.failed.connect(fail)
    w.finished.connect(w.deleteLater)
    w.start()


def maybe_auto_check(parent) -> None:
    from . import settings
    if not settings.auto_update():
        return
    last = settings.get("last_update_check", 0)
    if time.time() - last > 24 * 3600:
        check_now(parent, silent=True)
