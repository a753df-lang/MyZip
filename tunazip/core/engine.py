"""7-Zip 엔진(7z.exe) 호출을 담당하는 모듈.

실제 압축/해제는 모두 7-Zip이 네이티브 속도로 처리하고,
여기서는 명령을 만들고 진행률과 결과를 읽기만 합니다.
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Optional

ProgressFn = Callable[[int], None]          # 0~100
CancelFn = Callable[[], bool]               # True면 중단

# 암호를 모를 때 넘기는 값. 암호가 걸린 파일이면 "Wrong password"로 실패해서 감지할 수 있고,
# 7z가 입력을 기다리며 멈추는 일을 막습니다.
NO_PASSWORD = "tunazip-no-password-7f3a9c"


class EngineError(Exception):
    pass


class PasswordRequired(EngineError):
    pass


class Cancelled(EngineError):
    pass


@dataclass
class Entry:
    path: str
    size: int
    packed: int
    is_dir: bool
    modified: str
    encrypted: bool


@dataclass
class ArchiveInfo:
    type: str = ""
    entries: list[Entry] = field(default_factory=list)
    encrypted: bool = False
    volumes: int = 1

    @property
    def file_count(self) -> int:
        return sum(1 for e in self.entries if not e.is_dir)

    @property
    def total_size(self) -> int:
        return sum(e.size for e in self.entries if not e.is_dir)


def _app_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).parent
    return Path(__file__).resolve().parents[2]


def find_7z() -> str:
    """같이 배포한 7z.exe를 먼저 찾고, 없으면 설치된 7-Zip을 찾습니다."""
    env = os.environ.get("TUNAZIP_7Z")
    if env and Path(env).exists():
        return env
    base = _app_dir()
    meipass = Path(getattr(sys, "_MEIPASS", base))
    for cand in (meipass / "engine" / "7z.exe", base / "engine" / "7z.exe", base / "7z.exe"):
        if cand.exists():
            return str(cand)
    for name in ("7z", "7zz", "7za"):
        p = shutil.which(name)
        if p:
            return p
    for cand in (r"C:\Program Files\7-Zip\7z.exe", r"C:\Program Files (x86)\7-Zip\7z.exe"):
        if Path(cand).exists():
            return cand
    raise EngineError("7-Zip 엔진(7z.exe)을 찾을 수 없습니다.")


def _creationflags() -> int:
    return getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0


def cpu_threads() -> str:
    return "-mmt=on"


_PCT = re.compile(rb"(\d{1,3})%")


def run_7z(args: list[str], progress: Optional[ProgressFn] = None,
           cancel: Optional[CancelFn] = None, cwd: Optional[str] = None) -> tuple[int, str]:
    """7z를 실행하고 (종료코드, 전체 출력)을 돌려줍니다. -bsp1 출력에서 진행률을 읽습니다."""
    exe = find_7z()
    cmd = [exe] + args
    env = dict(os.environ)
    env.setdefault("LANG", "C.UTF-8")
    proc = subprocess.Popen(
        cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
        creationflags=_creationflags(), env=env, cwd=cwd,
    )
    out = bytearray()
    last = -1
    assert proc.stdout is not None
    fd = proc.stdout.fileno()
    while True:
        chunk = os.read(fd, 65536)
        if not chunk:
            break
        out += chunk
        if progress:
            m = None
            for m in _PCT.finditer(chunk):
                pass
            if m:
                v = min(100, int(m.group(1)))
                if v != last:
                    last = v
                    progress(v)
        if cancel and cancel():
            proc.kill()
            proc.wait()
            raise Cancelled("사용자가 취소했습니다.")
    code = proc.wait()
    # 윈도우판 7z는 줄 끝이 \r\n이라 \n으로 맞춰야 목록을 제대로 읽습니다.
    text = out.decode("utf-8", errors="replace").replace("\r\n", "\n").replace("\r", "\n")
    return code, text


def _check_errors(code: int, text: str) -> None:
    low = text.lower()
    if "wrong password" in low or ("can not open encrypted archive" in low):
        raise PasswordRequired("암호가 필요하거나 암호가 틀렸습니다.")
    if code >= 2:
        msg = _error_summary(text)
        raise EngineError(msg)


def _error_summary(text: str) -> str:
    lines = [l.strip() for l in text.splitlines() if l.strip()]
    keys = ("error", "cannot", "can not", "unexpected", "data error", "crc failed", "is not archive")
    picked = [l for l in lines if any(k in l.lower() for k in keys)]
    return "\n".join(picked[:6]) or "압축파일을 처리하지 못했습니다."


def password_arg(password: Optional[str]) -> str:
    return "-p" + (password if password else NO_PASSWORD)


def list_archive(archive: str, password: Optional[str] = None,
                 codepage: Optional[str] = None) -> ArchiveInfo:
    args = ["l", "-slt", "-sccUTF-8", "-scsUTF-8", password_arg(password), archive]
    if codepage:
        args.insert(1, f"-mcp={codepage}")
    code, text = run_7z(args)
    _check_errors(code, text)
    info = ArchiveInfo()
    # 첫 '----------' 이전은 압축파일 자체 정보
    head, _, body = text.partition("\n----------\n")
    for line in head.splitlines():
        if line.startswith("Type = "):
            info.type = line[7:].strip()
        if line.startswith("Volumes = "):
            try:
                info.volumes = int(line[10:].strip())
            except ValueError:
                pass
    for block in body.split("\n\n"):
        kv = {}
        for line in block.splitlines():
            k, sep, v = line.partition(" = ")
            if sep:
                kv[k.strip()] = v
        if "Path" not in kv:
            continue
        is_dir = kv.get("Folder") == "+" or "D" in kv.get("Attributes", "")[:1]
        enc = kv.get("Encrypted") == "+"
        info.encrypted |= enc
        info.entries.append(Entry(
            path=kv["Path"], size=int(kv.get("Size") or 0), packed=int(kv.get("Packed Size") or 0),
            is_dir=is_dir, modified=kv.get("Modified", ""), encrypted=enc,
        ))
    return info


def test_archive(archive: str, password: Optional[str] = None,
                 progress: Optional[ProgressFn] = None, cancel: Optional[CancelFn] = None) -> None:
    code, text = run_7z(["t", "-bsp1", "-bb0", password_arg(password), archive], progress, cancel)
    _check_errors(code, text)
    if code != 0:
        raise EngineError(_error_summary(text))


def extract(archive: str, out_dir: str, password: Optional[str] = None,
            codepage: Optional[str] = None, overwrite: str = "-aou",
            progress: Optional[ProgressFn] = None, cancel: Optional[CancelFn] = None) -> None:
    """out_dir에 풉니다. 기본은 이름이 겹치면 자동으로 새 이름(-aou)이라 아무것도 덮어쓰지 않습니다."""
    args = ["x", "-bsp1", "-bb0", "-y", overwrite, f"-o{out_dir}", password_arg(password), cpu_threads()]
    if codepage:
        args.append(f"-mcp={codepage}")
    args.append(archive)
    code, text = run_7z(args, progress, cancel)
    _check_errors(code, text)
    if code != 0:
        # 종료코드 1 = 경고(일부 파일 실패). 안전을 위해 실패로 취급합니다.
        raise EngineError(_error_summary(text) or "일부 파일을 풀지 못했습니다.")


def compress(sources: list[str], archive: str, fmt: str = "zip", level: int = 5,
             password: Optional[str] = None, volume_bytes: Optional[int] = None,
             progress: Optional[ProgressFn] = None, cancel: Optional[CancelFn] = None,
             cwd: Optional[str] = None, listfile: Optional[str] = None) -> None:
    """sources 대신 listfile(UTF-8 경로 목록)을 주면 경로가 아무리 많아도 처리됩니다."""
    args = ["a", "-bsp1", "-bb0", "-y", f"-t{fmt}", f"-mx={level}", cpu_threads()]
    if fmt == "zip":
        args.append("-mcu=on")                 # 한글 파일명을 UTF-8로 저장
    if password:
        args.append("-p" + password)
        if fmt == "7z":
            args.append("-mhe=on")             # 7z는 파일 이름까지 숨김
        else:
            args.append("-mem=AES256")
    if volume_bytes:
        args.append(f"-v{volume_bytes}b")
    args.append("-scsUTF-8")
    args.append(archive)
    if listfile:
        args.append("@" + listfile)
    else:
        args.append("--")
        args.extend(sources)
    code, text = run_7z(args, progress, cancel, cwd)
    _check_errors(code, text)
    if code != 0:
        raise EngineError(_error_summary(text))
