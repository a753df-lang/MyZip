"""풀기 흐름: 암호가 필요하면 물어보고 다시 시도합니다."""
from __future__ import annotations

import os
from typing import Callable, Optional

from PyQt6.QtWidgets import QMessageBox

from ..core import engine, ops
from .common import ask_password, open_path, run_task, show_error


def extract_with_ui(parent, job: ops.Job, dest: Optional[str], mode: str, original: str,
                    on_done: Optional[Callable[[ops.ExtractResult], None]] = None,
                    password: Optional[str] = None, tries: int = 0, open_after: bool = True,
                    on_finish: Optional[Callable[[], None]] = None) -> None:
    """on_finish는 성공·실패·취소 어느 경우든 마지막에 한 번 불립니다."""
    name = os.path.basename(job.archives[0])
    finish = on_finish or (lambda: None)

    def work(progress, cancel):
        return ops.extract_job(job, dest, mode=mode, password=password, original=original,
                               progress=progress, cancel=cancel)

    def done(res: ops.ExtractResult):
        if res.delete_failed:
            QMessageBox.information(parent, "알림", "다 풀었지만 원본 일부를 지우지 못했어요:\n" +
                                    "\n".join(os.path.basename(p) for p in res.delete_failed))
        if on_done:
            on_done(res)
        elif open_after:
            open_path(res.output)
        finish()

    def error(e):
        if isinstance(e, engine.PasswordRequired) and tries < 5:
            pw = ask_password(parent, name, retry=password is not None)
            if pw:
                extract_with_ui(parent, job, dest, mode, original, on_done, pw, tries + 1, open_after, on_finish)
                return
            finish()
            return
        show_error(parent, e)
        finish()

    sub = name if len(job.archives) == 1 else f"{job.name} ({len(job.archives)}개 묶음)"
    run_task(parent, "푸는 중", sub, work, done, error)
