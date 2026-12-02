"""사용자 설정 (윈도우 레지스트리에 저장)."""
from __future__ import annotations

import json

from PyQt6.QtCore import QSettings

from .core.ops import MAIL_PRESETS

_s = None


def store() -> QSettings:
    global _s
    if _s is None:
        _s = QSettings("TunaZip", "TunaZip")
    return _s


def get(key: str, default):
    v = store().value(key, default)
    if isinstance(default, bool):
        return v in (True, "true", "1", 1)
    if isinstance(default, int):
        try:
            return int(v)
        except (TypeError, ValueError):
            return default
    return v


def put(key: str, value) -> None:
    store().setValue(key, value)


# 원본 압축파일 처리: keep | trash | delete
def original_mode() -> str:
    return get("original_mode", "keep")


def compress_level() -> int:
    """빠르게=3(기본), 보통=5, 작게=9"""
    return get("compress_level", 3)


def auto_update() -> bool:
    return get("auto_update", True)


def mail_presets() -> list[tuple[str, int]]:
    raw = get("mail_presets", "")
    if raw:
        try:
            return [(n, int(b)) for n, b in json.loads(raw)]
        except Exception:
            pass
    return list(MAIL_PRESETS)


def set_mail_presets(items: list[tuple[str, int]]) -> None:
    put("mail_presets", json.dumps(items, ensure_ascii=False))
