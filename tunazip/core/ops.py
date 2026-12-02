"""풀기·압축·정리 작업. 중요한 파일을 다루므로 아래 원칙을 지킵니다.

1. 풀 때는 항상 같은 드라이브의 임시 폴더(.tunazip-…)에 먼저 풉니다.
   실패하면 임시 폴더만 지우고, 원래 있던 파일은 건드리지 않습니다.
2. 다 풀린 뒤 파일 개수(와 크기)가 압축파일 목록과 정확히 같을 때만 성공으로 봅니다.
3. 결과는 이름만 바꿔서(os.replace) 옮기므로 복사가 없어 빠르고, 기존 파일·폴더는 절대 덮어쓰지 않습니다.
   같은 이름이 있으면 "이름 (2)"처럼 새 이름을 붙입니다.
4. 원본 압축파일 삭제는 위 검증을 모두 통과한 뒤에만 하고, 기본은 휴지통입니다.
"""
from __future__ import annotations

import os
import re
import shutil
import tempfile
import threading
import unicodedata
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Iterable, Optional

from . import engine
from .encoding import detect_zip_codepage

ProgressFn = Optional[Callable[[int], None]]
CancelFn = Optional[Callable[[], bool]]

TMP_PREFIX = ".tunazip-"

# 여러 작업을 동시에 돌릴 때 최종 이름 정하기·옮기기가 겹치지 않도록 잠급니다.
_PLACE_LOCK = threading.Lock()

ARCHIVE_EXTS = {
    ".zip", ".7z", ".rar", ".tar", ".gz", ".tgz", ".bz2", ".tbz", ".tbz2", ".xz", ".txz",
    ".zst", ".lzma", ".cab", ".iso", ".arj", ".lzh", ".lha", ".z", ".cpio", ".rpm", ".deb",
    ".wim", ".zipx", ".001",
}

# 파일 하나만 압축하는 형식
STREAM_EXTS = (".gz", ".bz2", ".xz", ".zst", ".lzma", ".z")

# 구글 드라이브 폴더 다운로드: 폴더명-20261201T051233Z-001.zip
DRIVE_RE = re.compile(r"^(?P<base>.+)-(?P<stamp>\d{8}T\d{6}Z)-(?P<num>\d{3})\.zip$", re.IGNORECASE)


# ───────────────────────── 분할 압축(볼륨) 이름 규칙 ─────────────────────────

_VOL_NUM = re.compile(r"^(?P<stem>.+)\.(?P<num>\d{3})$")                 # a.7z.001
_PART_RAR = re.compile(r"^(?P<stem>.+)\.part(?P<num>\d+)\.rar$", re.I)   # a.part1.rar
_OLD_RAR = re.compile(r"^(?P<stem>.+)\.r(?P<num>\d{2})$", re.I)          # a.r00
_ZIP_SPAN = re.compile(r"^(?P<stem>.+)\.z(?P<num>\d{2})$", re.I)         # a.z01


def is_secondary_volume(path: str) -> bool:
    """분할 압축의 두 번째 이후 조각이면 True (첫 조각만 풀면 되므로 건너뜁니다)."""
    name = os.path.basename(path)
    m = _VOL_NUM.match(name)
    if m:
        return int(m.group("num")) != 1
    m = _PART_RAR.match(name)
    if m:
        return int(m.group("num")) != 1
    if _OLD_RAR.match(name) or _ZIP_SPAN.match(name):
        return True
    return False


def volume_files(first: str) -> list[str]:
    """첫 조각을 주면 같은 묶음의 모든 조각 경로를 돌려줍니다(원본 삭제용)."""
    d = os.path.dirname(first) or "."
    name = os.path.basename(first)
    out = [first]
    try:
        siblings = os.listdir(d)
    except OSError:
        return out
    m = _VOL_NUM.match(name)
    if m:
        stem = m.group("stem")
        out = [os.path.join(d, s) for s in siblings
               if (mm := _VOL_NUM.match(s)) and mm.group("stem") == stem]
    elif (m := _PART_RAR.match(name)):
        stem = m.group("stem")
        out = [os.path.join(d, s) for s in siblings
               if (mm := _PART_RAR.match(s)) and mm.group("stem") == stem]
    else:
        stem, ext = os.path.splitext(name)
        if ext.lower() == ".rar":
            out += [os.path.join(d, s) for s in siblings
                    if (mm := _OLD_RAR.match(s)) and mm.group("stem") == stem]
        elif ext.lower() == ".zip":
            out += [os.path.join(d, s) for s in siblings
                    if (mm := _ZIP_SPAN.match(s)) and mm.group("stem") == stem]
    return sorted(set(out))


def is_archive(path: str) -> bool:
    name = os.path.basename(path).lower()
    if name.startswith(TMP_PREFIX):
        return False
    if _PART_RAR.match(name) or _VOL_NUM.match(name):
        return True
    return os.path.splitext(name)[1] in ARCHIVE_EXTS


def archive_stem(path: str) -> str:
    """'까치.zip' → '까치', 'a.tar.gz' → 'a', 'b.7z.001' → 'b', 'c.part1.rar' → 'c', 드라이브 묶음 → 폴더명."""
    name = os.path.basename(path)
    m = DRIVE_RE.match(name)
    if m:
        return m.group("base")
    m = _PART_RAR.match(name)
    if m:
        return m.group("stem")
    m = _VOL_NUM.match(name)
    if m:
        name = m.group("stem")
    stem, ext = os.path.splitext(name)
    if stem.lower().endswith(".tar"):
        stem = stem[:-4]
    return stem or name


# ───────────────────────── 작업 묶기 (일괄 풀기·드라이브) ─────────────────────────

@dataclass
class Job:
    archives: list[str]          # 보통 1개. 구글 드라이브 묶음이면 여러 개를 합쳐서 풉니다.
    name: str
    missing: list[str] = field(default_factory=list)   # 드라이브 묶음에서 빠진 번호

    @property
    def is_drive_group(self) -> bool:
        return len(self.archives) > 1 or bool(DRIVE_RE.match(os.path.basename(self.archives[0])))

    @property
    def size(self) -> int:
        total = 0
        for a in self.archives:
            for v in volume_files(a):
                try:
                    total += os.path.getsize(v)
                except OSError:
                    pass
        return total


def group_archives(paths: Iterable[str]) -> list[Job]:
    """압축파일 목록을 작업 단위로 묶습니다. 드라이브 묶음은 하나로, 분할 조각은 첫 조각만."""
    jobs: list[Job] = []
    drive: dict[tuple[str, str, str], list[str]] = {}
    for p in sorted(set(os.path.abspath(x) for x in paths)):
        if not is_archive(p) or is_secondary_volume(p):
            continue
        m = DRIVE_RE.match(os.path.basename(p))
        if m:
            key = (os.path.dirname(p), m.group("base"), m.group("stamp"))
            drive.setdefault(key, []).append(p)
        else:
            jobs.append(Job([p], archive_stem(p)))
    for (d, base, stamp), files in drive.items():
        files.sort()
        nums = sorted(int(DRIVE_RE.match(os.path.basename(f)).group("num")) for f in files)
        missing = [f"{n:03d}" for n in range(1, max(nums) + 1) if n not in nums]
        jobs.append(Job(files, base, missing))
    jobs.sort(key=lambda j: j.archives[0])
    return jobs


def expand_drive_group(path: str) -> list[str]:
    """드라이브 묶음 중 하나만 골라도 같은 폴더의 나머지 조각을 함께 찾습니다."""
    m = DRIVE_RE.match(os.path.basename(path))
    if not m:
        return [path]
    d = os.path.dirname(os.path.abspath(path))
    out = []
    for s in os.listdir(d):
        mm = DRIVE_RE.match(s)
        if mm and mm.group("base") == m.group("base") and mm.group("stamp") == m.group("stamp"):
            out.append(os.path.join(d, s))
    return sorted(out)


def find_archives(folder: str, recursive: bool = True) -> list[Job]:
    found = []
    if recursive:
        for root, dirs, files in os.walk(folder):
            dirs[:] = [x for x in dirs if not x.startswith(TMP_PREFIX)]
            found += [os.path.join(root, f) for f in files]
    else:
        found = [os.path.join(folder, f) for f in os.listdir(folder)
                 if os.path.isfile(os.path.join(folder, f))]
    return group_archives(found)


# ───────────────────────── 파일 시스템 도우미 ─────────────────────────

def unique_path(path: str) -> str:
    """이미 있으면 '이름 (2)', '이름 (3)' … 처럼 비어 있는 이름을 찾습니다."""
    if not os.path.lexists(path):
        return path
    d, name = os.path.split(path)
    stem, ext = os.path.splitext(name)
    if os.path.isdir(path):
        stem, ext = name, ""
    i = 2
    while True:
        cand = os.path.join(d, f"{stem} ({i}){ext}")
        if not os.path.lexists(cand):
            return cand
        i += 1


def _count_files(root: str) -> tuple[int, int]:
    n = size = 0
    for r, _d, files in os.walk(root):
        for f in files:
            n += 1
            try:
                size += os.path.getsize(os.path.join(r, f))
            except OSError:
                pass
    return n, size


def _only_child(path: str) -> Optional[str]:
    try:
        items = os.listdir(path)
    except OSError:
        return None
    if len(items) == 1:
        return os.path.join(path, items[0])
    return None


def _same_name(a: str, b: str) -> bool:
    return a.strip().casefold() == b.strip().casefold()


def _remove_tmp(tmp: str) -> None:
    if tmp and os.path.basename(tmp).startswith(TMP_PREFIX) and os.path.isdir(tmp):
        shutil.rmtree(tmp, ignore_errors=True)


def _assert_no_files(path: str) -> None:
    for _r, _d, files in os.walk(path):
        if files:
            raise RuntimeError("정리 중 남은 파일이 있어 중단했습니다: " + path)


def collapse_same_name(folder: str) -> int:
    """까치/까치/까치/파일 → 까치/파일. 같은 이름 폴더 하나만 들어 있는 경우만 정리합니다.
    정리한 단계 수를 돌려줍니다."""
    steps = 0
    base = os.path.basename(os.path.normpath(folder))
    while True:
        child = _only_child(folder)
        if not child or not os.path.isdir(child) or os.path.islink(child):
            break
        if not _same_name(os.path.basename(child), base):
            break
        # 안쪽 폴더를 임시 이름으로 바꾼 뒤 내용물을 한 단계 위로 옮깁니다.
        hold = os.path.join(folder, TMP_PREFIX + uuid.uuid4().hex[:8])
        os.replace(child, hold)
        for item in os.listdir(hold):
            os.replace(os.path.join(hold, item), os.path.join(folder, item))
        _assert_no_files(hold)
        os.rmdir(hold)
        steps += 1
    return steps


def tidy_tree(root: str) -> int:
    """폴더 안 전체에서 같은 이름이 겹친 폴더를 찾아 정리합니다(폴더 정리 기능)."""
    total = 0
    for r, dirs, _files in os.walk(root, topdown=False):
        for d in dirs:
            p = os.path.join(r, d)
            if os.path.isdir(p) and not os.path.islink(p):
                total += collapse_same_name(p)
    total += collapse_same_name(root)
    return total


def nfc(name: str) -> str:
    """맥 방식(자모가 풀린 NFD) 한글을 윈도우에서 보이는 완성형(NFC)으로 바꿉니다."""
    return unicodedata.normalize("NFC", name)


def normalize_names(root: str, include_root: bool = False) -> tuple[int, str]:
    """root 안의 모든 파일·폴더 이름을 완성형 한글로 바꿉니다. 내용은 건드리지 않습니다.
    바꾼 이름이 이미 있으면 '이름 (2)'처럼 새 이름을 붙여 덮어쓰지 않습니다.
    (바꾼 개수, 바뀐 root 경로)를 돌려줍니다."""
    count = 0
    for r, dirs, files in os.walk(root, topdown=False):
        for name in files + dirs:
            fixed = nfc(name)
            if fixed == name:
                continue
            src = os.path.join(r, name)
            dst = unique_path(os.path.join(r, fixed))
            os.rename(src, dst)
            count += 1
    if include_root:
        parent, name = os.path.split(os.path.normpath(root))
        fixed = nfc(name)
        if fixed != name:
            dst = unique_path(os.path.join(parent, fixed))
            os.rename(root, dst)
            root = dst
            count += 1
    return count, root


def delete_files(paths: list[str], mode: str) -> list[str]:
    """mode: 'keep' | 'trash' | 'delete'. 실패한 경로 목록을 돌려줍니다."""
    if mode == "keep":
        return []
    failed = []
    for p in paths:
        try:
            if mode == "trash":
                from send2trash import send2trash
                send2trash(p)
            else:
                os.remove(p)
        except Exception:
            failed.append(p)
    return failed


# ───────────────────────── 풀기 ─────────────────────────

@dataclass
class ExtractResult:
    output: str
    files: int
    flattened: bool
    deleted: list[str] = field(default_factory=list)
    delete_failed: list[str] = field(default_factory=list)


def extract_job(job: Job | list[str] | str, dest_parent: Optional[str] = None, mode: str = "smart",
                flatten: bool = True, password: Optional[str] = None, original: str = "keep",
                progress: ProgressFn = None, cancel: CancelFn = None) -> ExtractResult:
    """mode:
      'smart'  : 압축파일 안에 폴더 하나만 있으면 그 폴더로, 여러 개면 압축파일 이름 폴더로 풉니다.
      'folder' : 항상 '압축파일 이름' 폴더 안에 풉니다.
      'here'   : 대상 폴더에 바로 풉니다(겹치는 이름은 새 이름).
    """
    if isinstance(job, str):
        job = Job(expand_drive_group(job), archive_stem(job))
    elif isinstance(job, list):
        job = Job(job, archive_stem(job[0]))
    archives = job.archives
    if dest_parent is None:
        dest_parent = os.path.dirname(os.path.abspath(archives[0]))
    os.makedirs(dest_parent, exist_ok=True)

    report = progress or (lambda v: None)
    # 1) 목록을 먼저 읽어 예상 파일 수를 알아 둡니다(암호 필요 여부도 여기서 알 수 있음).
    plans = []
    expect_files = expect_size = 0
    size_known = True
    for a in archives:
        cp = detect_zip_codepage(a) if a.lower().endswith(".zip") else None
        info = engine.list_archive(a, password, cp)
        if info.encrypted and not password:
            raise engine.PasswordRequired("암호가 걸린 압축파일입니다.")
        plans.append((a, cp, info))
        expect_files += info.file_count
        expect_size += info.total_size
        if any(e.size == 0 for e in info.entries if not e.is_dir) and info.type.lower() in ("gzip", "bzip2", "xz"):
            size_known = False

    tmp = os.path.join(dest_parent, TMP_PREFIX + uuid.uuid4().hex[:10])
    os.makedirs(tmp)
    try:
        n = len(plans)
        for i, (a, cp, info) in enumerate(plans):
            prog = (lambda v, i=i: report(int((i * 100 + v) / n * 0.95)))
            if cp and not info.encrypted:
                # 이름 인코딩이 표시되지 않은 옛날 ZIP: 파이썬으로 정확한 인코딩을 지정해 풉니다.
                _py_extract_zip(a, tmp, "cp949" if cp == "949" else "utf-8", prog, cancel)
            else:
                engine.extract(a, tmp, password, cp, progress=prog, cancel=cancel)

        got_files, got_size = _count_files(tmp)
        if got_files != expect_files or (size_known and expect_size and got_size != expect_size):
            raise engine.EngineError(
                f"검증 실패: 예상 {expect_files}개/{expect_size:,}바이트, "
                f"실제 {got_files}개/{got_size:,}바이트. 원본은 그대로 두었습니다.")

        # .tar.gz 처럼 안에 .tar 하나만 나오면 한 번 더 풉니다.
        only = _only_child(tmp)
        if only and os.path.isfile(only) and only.lower().endswith(".tar"):
            inner_info = engine.list_archive(only)
            tmp2 = os.path.join(dest_parent, TMP_PREFIX + uuid.uuid4().hex[:10])
            os.makedirs(tmp2)
            try:
                engine.extract(only, tmp2, cancel=cancel)
                f2, _ = _count_files(tmp2)
                if f2 != inner_info.file_count:
                    raise engine.EngineError("tar 내용 검증에 실패했습니다.")
            except Exception:
                _remove_tmp(tmp2)
                raise
            _remove_tmp(tmp)
            tmp = tmp2
            got_files = f2

        # .gz/.bz2/.xz 같은 단일 파일 압축은 안쪽 이름 대신 압축파일 이름에서 확장자만 뺀 이름을 씁니다.
        # (윈도우에서 만든 gz는 한글 이름을 제대로 저장하지 못해 '__.txt'처럼 나오기 때문)
        if len(archives) == 1:
            low = archives[0].lower()
            if low.endswith(STREAM_EXTS) and not low.endswith((".tar.gz", ".tar.bz2", ".tar.xz", ".tar.zst")):
                only = _only_child(tmp)
                if only and os.path.isfile(only):
                    want = os.path.splitext(os.path.basename(archives[0]))[0]
                    if want and want != os.path.basename(only):
                        os.rename(only, os.path.join(tmp, want))

        normalize_names(tmp)          # 맥에서 만든 압축파일의 한글 이름 복원
        with _PLACE_LOCK:
            output, flattened = _place(tmp, dest_parent, nfc(job.name), mode, flatten)
        report(100)
    except Exception:
        _remove_tmp(tmp)
        raise

    result = ExtractResult(output=output, files=got_files, flattened=flattened)
    if original != "keep":
        targets = []
        for a in archives:
            targets += volume_files(a)
        result.delete_failed = delete_files(targets, original)
        result.deleted = [t for t in targets if t not in result.delete_failed]
    return result


def _py_extract_zip(path: str, out: str, encoding: str, progress: ProgressFn, cancel: CancelFn) -> None:
    import time
    import zipfile
    with zipfile.ZipFile(path, metadata_encoding=encoding) as zf:
        infos = zf.infolist()
        total = sum(i.file_size for i in infos) or 1
        done = 0
        for info in infos:
            if cancel and cancel():
                raise engine.Cancelled("사용자가 취소했습니다.")
            target = zf.extract(info, out)          # '../' 같은 위험한 경로는 zipfile이 걸러냄
            if not info.is_dir():
                try:
                    ts = time.mktime(info.date_time + (0, 0, -1))
                    os.utime(target, (ts, ts))
                except (OverflowError, ValueError, OSError):
                    pass
            done += info.file_size
            if progress:
                progress(int(done * 100 / total))


def _place(tmp: str, dest_parent: str, name: str, mode: str, flatten: bool) -> tuple[str, bool]:
    """임시 폴더의 내용을 최종 위치로 옮깁니다(같은 드라이브라 이름만 바뀌어 즉시 끝남)."""
    flattened = False
    items = os.listdir(tmp)

    if mode == "here":
        moved = []
        for it in items:
            dst = unique_path(os.path.join(dest_parent, it))
            os.replace(os.path.join(tmp, it), dst)
            moved.append(dst)
        _assert_no_files(tmp)
        os.rmdir(tmp)
        return dest_parent, False

    content = tmp
    if mode == "smart" and len(items) == 1:
        only = os.path.join(tmp, items[0])
        if os.path.isfile(only):                       # 파일 하나뿐이면 폴더 없이 그대로
            dst = unique_path(os.path.join(dest_parent, items[0]))
            os.replace(only, dst)
            os.rmdir(tmp)
            return dst, False
        content, name = only, items[0]
    elif mode == "folder" and len(items) == 1 and os.path.isdir(os.path.join(tmp, items[0])) \
            and _same_name(items[0], name):
        content = os.path.join(tmp, items[0])
        flattened = True

    final = unique_path(os.path.join(dest_parent, name))
    os.replace(content, final)
    if content != tmp:
        _assert_no_files(tmp)
        shutil.rmtree(tmp)
    if flatten:
        flattened = collapse_same_name(final) > 0 or flattened
    return final, flattened


# ───────────────────────── 압축 ─────────────────────────

def _common_base(sources: list[str]) -> str:
    parents = {os.path.dirname(os.path.abspath(s)) for s in sources}
    if len(parents) == 1:
        return parents.pop()
    return os.path.commonpath([os.path.abspath(s) for s in sources])


def compress_items(sources: list[str], out_path: str, fmt: str = "zip", level: int = 5,
                   password: Optional[str] = None, progress: ProgressFn = None,
                   cancel: CancelFn = None) -> str:
    """임시 이름으로 만든 뒤 다 되면 최종 이름으로 바꿉니다. 같은 이름이 있으면 덮어쓰지 않습니다."""
    out_dir = os.path.dirname(os.path.abspath(out_path))
    os.makedirs(out_dir, exist_ok=True)
    tmp_out = os.path.join(out_dir, TMP_PREFIX + uuid.uuid4().hex[:10] + "." + fmt)
    base = _common_base(sources)
    rel = [os.path.relpath(os.path.abspath(s), base) for s in sources]
    try:
        engine.compress(rel, tmp_out, fmt, level, password, progress=progress, cancel=cancel, cwd=base)
        engine.test_archive(tmp_out, password)
        with _PLACE_LOCK:
            final = unique_path(out_path)
            os.replace(tmp_out, final)
        return final
    except Exception:
        if os.path.exists(tmp_out):
            os.remove(tmp_out)
        raise


# ───────────────────────── 메일 발신용 분할 압축 ─────────────────────────

MAIL_PRESETS = [
    ("네이버 대용량", 2048 * 1024 * 1024),
    ("네이버 메일", 10 * 1024 * 1024),
    ("다음 메일", 25 * 1024 * 1024),
    ("Gmail", 25 * 1024 * 1024),
    ("네이버 카페", 10 * 1024 * 1024),
]
SAFETY = 0.95   # 메일 인코딩으로 늘어나는 분량을 생각해 한도의 95%만 씁니다.


@dataclass
class SplitResult:
    files: list[str]
    mode: str          # 'single' | 'parts' | 'volumes'
    note: str = ""


def _walk_files(sources: list[str], base: str) -> list[tuple[str, int]]:
    out = []
    for s in sources:
        s = os.path.abspath(s)
        if os.path.isfile(s):
            out.append((os.path.relpath(s, base), os.path.getsize(s)))
        else:
            for r, dirs, files in os.walk(s):
                dirs.sort()
                for f in sorted(files):
                    p = os.path.join(r, f)
                    out.append((os.path.relpath(p, base), os.path.getsize(p)))
    return out


def mail_split(sources: list[str], out_dir: str, name: str, limit: int, fmt: str = "zip",
               password: Optional[str] = None, progress: ProgressFn = None,
               cancel: CancelFn = None) -> SplitResult:
    """받는 곳 한도에 맞춰 압축합니다.
    - 한도 안에 들어가면 파일 1개.
    - ZIP: 각 조각이 따로 열리는 완전한 ZIP 여러 개로 나눕니다(윈도우 기본 기능으로도 열림).
      한도보다 큰 파일이 하나라도 있으면 분할 볼륨(.zip.001 …)으로 만듭니다.
    - 7z: 분할 볼륨(.7z.001 …).
    """
    report = progress or (lambda v: None)
    cap = int(limit * SAFETY)
    base = _common_base(sources)
    files = _walk_files(sources, base)
    if not files:
        raise engine.EngineError("압축할 파일이 없습니다.")
    raw_total = sum(s for _p, s in files)
    work = os.path.join(out_dir, TMP_PREFIX + uuid.uuid4().hex[:10])
    os.makedirs(work)
    try:
        # 1) 통째로 넣어도 되는지 먼저 확인
        if raw_total <= cap * 2:
            single = os.path.join(work, f"{name}.{fmt}")
            rel = [os.path.relpath(os.path.abspath(s), base) for s in sources]
            engine.compress(rel, single, fmt, 5, password, progress=lambda v: report(v // 2),
                            cancel=cancel, cwd=base)
            if os.path.getsize(single) <= cap:
                engine.test_archive(single, password)
                return SplitResult(_move_out(work, out_dir), "single")
            os.remove(single)

        biggest = max(s for _p, s in files)
        if fmt == "7z" or biggest > cap:
            vol = os.path.join(work, f"{name}.{fmt}")
            rel = [os.path.relpath(os.path.abspath(s), base) for s in sources]
            engine.compress(rel, vol, fmt, 5, password, volume_bytes=cap,
                            progress=report, cancel=cancel, cwd=base)
            first = vol + ".001"
            engine.test_archive(first, password)
            note = "" if fmt == "7z" else "한도보다 큰 파일이 있어 분할 볼륨으로 만들었어요. 받는 사람은 7-Zip·반디집 등으로 .001 파일을 열면 됩니다."
            return SplitResult(_move_out(work, out_dir), "volumes", note)

        # 2) ZIP 여러 개로 나누기 (폴더 순서를 유지하며 채움)
        groups: list[list[tuple[str, int]]] = []
        cur, cur_size = [], 0
        for p, s in files:
            if cur and cur_size + s > cap:
                groups.append(cur)
                cur, cur_size = [], 0
            cur.append((p, s))
            cur_size += s
        if cur:
            groups.append(cur)

        done: list[list[tuple[str, int]]] = []
        queue = list(groups)
        made = 0
        while queue:
            g = queue.pop(0)
            path = os.path.join(work, f"part-{made:04d}.zip")
            _zip_group(g, path, base, password, cancel)
            if os.path.getsize(path) > cap and len(g) > 1:
                os.remove(path)
                half = len(g) // 2
                queue[0:0] = [g[:half], g[half:]]
                continue
            done.append(g)
            made += 1
            report(min(99, int(sum(len(x) for x in done) / len(files) * 100)))

        total = made
        width = max(2, len(str(total)))
        for i in range(total):
            src = os.path.join(work, f"part-{i:04d}.zip")
            engine.test_archive(src, password)
            os.replace(src, os.path.join(work, f"{name}_{i + 1:0{width}d}.zip"))
        if total == 1:
            os.replace(os.path.join(work, f"{name}_{1:0{width}d}.zip"), os.path.join(work, f"{name}.zip"))
        return SplitResult(_move_out(work, out_dir), "parts" if total > 1 else "single")
    finally:
        _remove_tmp(work)


def _zip_group(group: list[tuple[str, int]], path: str, base: str,
               password: Optional[str], cancel: CancelFn) -> None:
    fd, listfile = tempfile.mkstemp(suffix=".txt")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write("\n".join(p for p, _s in group))
        engine.compress([], path, "zip", 5, password, cancel=cancel, cwd=base, listfile=listfile)
    finally:
        os.remove(listfile)


def _move_out(work: str, out_dir: str) -> list[str]:
    """조각들을 꺼냅니다. 같은 이름 파일이 하나라도 있으면 조각 이름이 어긋나지 않도록
    전체를 새 폴더에 담습니다(기존 파일은 절대 덮어쓰지 않음)."""
    names = sorted(os.listdir(work))
    if any(os.path.lexists(os.path.join(out_dir, f)) for f in names):
        out_dir = unique_path(os.path.join(out_dir, "메일용 압축"))
        os.makedirs(out_dir)
    out = []
    for f in names:
        dst = os.path.join(out_dir, f)
        os.replace(os.path.join(work, f), dst)
        out.append(dst)
    return out
