"""ZIP 안의 한글 파일명 인코딩 판별.

옛날 윈도우(알집 등)에서 만든 ZIP은 파일 이름을 CP949로 저장하고 UTF-8 표시를 하지 않습니다.
이런 파일을 다른 PC에서 풀면 이름이 깨지므로, 실제 바이트를 보고 맞는 코드페이지를 고릅니다.
"""
from __future__ import annotations

import zipfile
from typing import Optional


def detect_zip_codepage(path: str) -> Optional[str]:
    """7z에 넘길 -mcp 값('949' 또는 '65001')을 돌려줍니다. 판단할 필요가 없으면 None."""
    try:
        with zipfile.ZipFile(path) as zf:
            infos = zf.infolist()
    except Exception:
        return None
    raw_names: list[bytes] = []
    for info in infos:
        if info.flag_bits & 0x800:      # 이미 UTF-8 표시가 된 이름은 문제없음
            continue
        try:
            raw = info.filename.encode("cp437")
        except UnicodeEncodeError:
            continue
        if any(b >= 0x80 for b in raw):
            raw_names.append(raw)
    if not raw_names:
        return None
    if all(_decodes(r, "utf-8") for r in raw_names):
        return "65001"
    if all(_decodes(r, "cp949") for r in raw_names):
        return "949"
    return None


def _decodes(raw: bytes, enc: str) -> bool:
    try:
        raw.decode(enc)
        return True
    except UnicodeDecodeError:
        return False
