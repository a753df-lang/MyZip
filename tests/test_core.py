"""핵심 기능 실제 동작 테스트. 모든 테스트는 진짜 압축파일을 만들고 풀어서
파일 내용(해시)까지 원본과 같은지 확인합니다."""
import hashlib
import os
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tunazip.core import engine, ops  # noqa: E402


def make_tree(root: Path, spec: dict) -> None:
    for name, val in spec.items():
        p = root / name
        if isinstance(val, dict):
            p.mkdir(parents=True, exist_ok=True)
            make_tree(p, val)
        else:
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(val)


def digest_tree(root: Path) -> dict:
    out = {}
    for r, _d, files in os.walk(root):
        for f in files:
            p = Path(r) / f
            out[str(p.relative_to(root)).replace("\\", "/")] = hashlib.sha256(p.read_bytes()).hexdigest()
    return out


def sz(cmd, cwd=None):
    subprocess.run([engine.find_7z()] + cmd, cwd=cwd, check=True, stdout=subprocess.DEVNULL)


SAMPLE = {
    "01 아침 공기.flac": os.urandom(300_000),
    "가사집.txt": ("가나다라 " * 5000).encode("utf-8"),
    "사진": {"a.jpg": os.urandom(50_000), "b 복사본.jpg": os.urandom(70_000)},
    "빈폴더": {},
}


@pytest.fixture
def w(tmp_path):
    return tmp_path


# ───────── 풀기: 겹친 폴더 정리 ─────────

def test_nested_same_name_flattened(w):
    src = w / "src"
    make_tree(src, {"까치": {"까치": {"까치": SAMPLE}}})
    sz(["a", "-tzip", str(w / "까치.zip"), "까치"], cwd=src)
    out = w / "out"
    r = ops.extract_job(str(w / "까치.zip"), str(out), mode="smart")
    assert Path(r.output) == out / "까치"
    assert r.flattened
    assert digest_tree(out / "까치") == digest_tree(src / "까치" / "까치" / "까치")
    assert (out / "까치" / "빈폴더").is_dir()
    assert not any(p.name.startswith(ops.TMP_PREFIX) for p in out.iterdir())


def test_different_inner_names_not_flattened(w):
    src = w / "src"
    make_tree(src, {"프로젝트": {"src": {"main.py": b"print(1)"}}})
    sz(["a", "-t7z", str(w / "프로젝트.7z"), "프로젝트"], cwd=src)
    r = ops.extract_job(str(w / "프로젝트.7z"), str(w / "out"))
    assert (Path(r.output) / "src" / "main.py").read_bytes() == b"print(1)"


def test_loose_files_go_into_archive_name_folder(w):
    src = w / "src"
    make_tree(src, SAMPLE)
    sz(["a", "-tzip", str(w / "모음.zip"), "."], cwd=src)
    r = ops.extract_job(str(w / "모음.zip"), str(w / "out"))
    assert Path(r.output) == w / "out" / "모음"
    assert digest_tree(Path(r.output)) == digest_tree(src)


def test_folder_mode_and_here_mode(w):
    src = w / "src"
    make_tree(src, {"까치": {"a.txt": b"A"}})
    sz(["a", "-tzip", str(w / "까치.zip"), "까치"], cwd=src)
    r = ops.extract_job(str(w / "까치.zip"), str(w / "f"), mode="folder")
    assert (Path(r.output) / "a.txt").exists() and Path(r.output).name == "까치"
    r = ops.extract_job(str(w / "까치.zip"), str(w / "h"), mode="here")
    assert (w / "h" / "까치" / "a.txt").exists()


def test_never_overwrites_existing(w):
    src = w / "src"
    make_tree(src, {"까치": {"a.txt": b"NEW"}})
    sz(["a", "-tzip", str(w / "까치.zip"), "까치"], cwd=src)
    out = w / "out"
    make_tree(out, {"까치": {"a.txt": b"OLD - must stay"}})
    r = ops.extract_job(str(w / "까치.zip"), str(out))
    assert (out / "까치" / "a.txt").read_bytes() == b"OLD - must stay"
    assert Path(r.output) == out / "까치 (2)"
    assert (out / "까치 (2)" / "a.txt").read_bytes() == b"NEW"
    # here 모드도 덮어쓰지 않음
    make_tree(w / "h", {"a.txt": b"OLD"})
    sz(["a", "-tzip", str(w / "flat.zip"), "a.txt"], cwd=src / "까치")
    ops.extract_job(str(w / "flat.zip"), str(w / "h"), mode="here")
    assert (w / "h" / "a.txt").read_bytes() == b"OLD"
    assert (w / "h" / "a (2).txt").read_bytes() == b"NEW"


# ───────── 포맷 ─────────

@pytest.mark.parametrize("fmt,ext", [("7z", "7z"), ("zip", "zip"), ("tar", "tar")])
def test_formats_roundtrip(w, fmt, ext):
    src = w / "src"
    make_tree(src, {"자료": SAMPLE})
    sz(["a", f"-t{fmt}", str(w / f"자료.{ext}"), "자료"], cwd=src)
    r = ops.extract_job(str(w / f"자료.{ext}"), str(w / "out"))
    assert digest_tree(Path(r.output)) == digest_tree(src / "자료")


def test_tar_gz_double_extract(w):
    src = w / "src"
    make_tree(src, {"자료": SAMPLE})
    sz(["a", "-ttar", str(w / "자료.tar"), "자료"], cwd=src)
    sz(["a", "-tgzip", str(w / "자료.tar.gz"), str(w / "자료.tar")])
    os.remove(w / "자료.tar")
    r = ops.extract_job(str(w / "자료.tar.gz"), str(w / "out"))
    assert Path(r.output).name == "자료"
    assert digest_tree(Path(r.output)) == digest_tree(src / "자료")


def test_gz_uses_archive_name_not_header(w):
    """윈도우에서 만든 gz는 안쪽 이름이 '__.txt'처럼 깨져 있을 수 있음 → 압축파일 이름을 씀"""
    import gzip
    with open(w / "보고서.txt.gz", "wb") as f:
        with gzip.GzipFile(filename="__.txt", mode="wb", fileobj=f) as g:
            g.write(b"report")
    r = ops.extract_job(str(w / "보고서.txt.gz"), str(w / "out"))
    assert Path(r.output).name == "보고서.txt" and Path(r.output).read_bytes() == b"report"


def test_single_gz_file(w):
    (w / "로그.txt").write_bytes(b"hello " * 1000)
    sz(["a", "-tgzip", str(w / "로그.txt.gz"), str(w / "로그.txt")])
    r = ops.extract_job(str(w / "로그.txt.gz"), str(w / "out"))
    assert Path(r.output).name == "로그.txt"
    assert Path(r.output).read_bytes() == b"hello " * 1000


def test_split_volumes_7z(w):
    src = w / "src"
    make_tree(src, {"큰자료": {"big.bin": os.urandom(3_000_000)}})
    sz(["a", "-t7z", "-v1m", str(w / "큰자료.7z"), "큰자료"], cwd=src)
    vols = sorted(p.name for p in w.glob("큰자료.7z.*"))
    assert len(vols) >= 3
    jobs = ops.find_archives(str(w), recursive=False)
    assert len(jobs) == 1 and jobs[0].archives[0].endswith(".001")
    r = ops.extract_job(jobs[0], str(w / "out"), original="delete")
    assert digest_tree(Path(r.output)) == digest_tree(src / "큰자료")
    assert not list(w.glob("큰자료.7z.*"))      # 모든 조각이 지워짐


# ───────── 한글 파일명 (옛날 CP949 ZIP) ─────────

def test_cp949_zip_names(w):
    # 알집 스타일: 이름을 CP949 바이트로 저장하고 UTF-8 표시는 하지 않은 ZIP을 직접 만듭니다.
    path = w / "옛날.zip"
    entries = [("한글폴더/가나다.txt", b"1"), ("한글폴더/사진 모음.jpg", b"22")]
    swaps = []
    with zipfile.ZipFile(path, "w") as zf:
        for i, (name, data) in enumerate(entries):
            raw = name.encode("cp949")
            ph = (f"P{i}" + "_" * len(raw))[: len(raw)].encode()
            swaps.append((ph, raw))
            zf.writestr(ph.decode(), data)
    blob = path.read_bytes()
    for ph, raw in swaps:
        assert blob.count(ph) == 2
        blob = blob.replace(ph, raw)
    path.write_bytes(blob)
    # zipfile이 비ASCII 이름에 UTF-8 플래그를 자동으로 켜지 않았는지 확인
    with zipfile.ZipFile(path) as zf:
        assert all(not (i.flag_bits & 0x800) for i in zf.infolist())
    from tunazip.core.encoding import detect_zip_codepage
    assert detect_zip_codepage(str(path)) == "949"
    r = ops.extract_job(str(path), str(w / "out"))
    assert (Path(r.output) / "가나다.txt").read_bytes() == b"1"
    assert (Path(r.output) / "사진 모음.jpg").read_bytes() == b"22"


# ───────── 안전성: 실패해도 원본 보존 ─────────

def test_password(w):
    src = w / "src"
    make_tree(src, {"비밀": {"a.txt": b"secret"}})
    sz(["a", "-tzip", "-pabc123", "-mem=AES256", str(w / "비밀.zip"), "비밀"], cwd=src)
    with pytest.raises(engine.PasswordRequired):
        ops.extract_job(str(w / "비밀.zip"), str(w / "out"), original="trash")
    with pytest.raises(engine.PasswordRequired):
        ops.extract_job(str(w / "비밀.zip"), str(w / "out"), password="wrong", original="trash")
    assert (w / "비밀.zip").exists()
    assert not (w / "out").exists() or not any((w / "out").iterdir())
    r = ops.extract_job(str(w / "비밀.zip"), str(w / "out"), password="abc123")
    assert (Path(r.output) / "a.txt").read_bytes() == b"secret"


def test_7z_encrypted_headers(w):
    src = w / "src"
    make_tree(src, {"비밀": {"a.txt": b"secret"}})
    sz(["a", "-t7z", "-pabc", "-mhe=on", str(w / "비밀.7z"), "비밀"], cwd=src)
    with pytest.raises(engine.PasswordRequired):
        ops.extract_job(str(w / "비밀.7z"), str(w / "out"))
    r = ops.extract_job(str(w / "비밀.7z"), str(w / "out"), password="abc")
    assert (Path(r.output) / "a.txt").read_bytes() == b"secret"


def test_corrupted_archive_keeps_original_and_leaves_no_junk(w):
    src = w / "src"
    make_tree(src, {"자료": {"a.bin": os.urandom(400_000), "b.bin": os.urandom(400_000)}})
    sz(["a", "-t7z", "-mx=0", str(w / "자료.7z"), "자료"], cwd=src)
    data = bytearray((w / "자료.7z").read_bytes())
    data[len(data) // 3: len(data) // 3 + 2000] = os.urandom(2000)   # 중간을 망가뜨림
    (w / "깨짐.7z").write_bytes(bytes(data))
    out = w / "out"
    out.mkdir()
    with pytest.raises(engine.EngineError):
        ops.extract_job(str(w / "깨짐.7z"), str(out), original="delete")
    assert (w / "깨짐.7z").exists()                 # 원본 그대로
    assert list(out.iterdir()) == []                # 임시 폴더·반쪽 파일 없음


def test_truncated_zip(w):
    src = w / "src"
    make_tree(src, {"자료": {"a.bin": os.urandom(500_000)}})
    sz(["a", "-tzip", "-mx=0", str(w / "자료.zip"), "자료"], cwd=src)
    data = (w / "자료.zip").read_bytes()
    (w / "잘림.zip").write_bytes(data[: len(data) // 2])
    out = w / "out"
    out.mkdir()
    with pytest.raises(engine.EngineError):
        ops.extract_job(str(w / "잘림.zip"), str(out), original="delete")
    assert (w / "잘림.zip").exists()
    assert list(out.iterdir()) == []


def test_not_an_archive(w):
    (w / "가짜.zip").write_bytes(b"this is not a zip file at all")
    with pytest.raises(engine.EngineError):
        ops.extract_job(str(w / "가짜.zip"), str(w / "out"), original="delete")
    assert (w / "가짜.zip").exists()


def test_cancel_cleans_up(w):
    src = w / "src"
    make_tree(src, {"자료": {f"f{i}.bin": os.urandom(2_000_000) for i in range(10)}})
    sz(["a", "-t7z", "-mx=1", str(w / "자료.7z"), "자료"], cwd=src)
    out = w / "out"
    out.mkdir()
    calls = {"n": 0}

    def cancel():
        calls["n"] += 1
        return calls["n"] > 1
    with pytest.raises(engine.Cancelled):
        ops.extract_job(str(w / "자료.7z"), str(out), cancel=cancel, original="delete")
    assert (w / "자료.7z").exists()
    assert list(out.iterdir()) == []


# ───────── 원본 처리 ─────────

def test_original_trash_only_after_success(w, monkeypatch):
    trashed = []
    import send2trash
    monkeypatch.setattr(send2trash, "send2trash", lambda p: (trashed.append(p), os.remove(p)))
    src = w / "src"
    make_tree(src, {"a": {"x.txt": b"x"}})
    sz(["a", "-tzip", str(w / "a.zip"), "a"], cwd=src)
    r = ops.extract_job(str(w / "a.zip"), str(w / "out"), original="trash")
    assert trashed == [str(w / "a.zip")] and r.deleted == [str(w / "a.zip")]


# ───────── 일괄 풀기 ─────────

def test_batch_folder(w):
    src = w / "src"
    make_tree(src, {"까치": {"까치": {"a.txt": b"a"}}, "둘": {"b.txt": b"b"}, "셋": {"c.txt": b"c"}})
    box = w / "음원 모음"
    (box / "하위").mkdir(parents=True)
    sz(["a", "-tzip", str(box / "까치.zip"), "까치"], cwd=src)
    sz(["a", "-t7z", str(box / "둘.7z"), "둘"], cwd=src)
    sz(["a", "-t7z", "-v1k", str(box / "하위" / "셋.7z"), "셋"], cwd=src)
    (box / "메모.txt").write_text("not archive")
    jobs = ops.find_archives(str(box))
    names = sorted(j.name for j in jobs)
    assert names == ["까치", "셋", "둘"] or sorted(names) == sorted(["까치", "셋", "둘"])
    for j in jobs:
        ops.extract_job(j, None, original="delete")
    assert (box / "까치" / "a.txt").read_bytes() == b"a"
    assert (box / "둘" / "b.txt").read_bytes() == b"b"
    assert (box / "하위" / "셋" / "c.txt").read_bytes() == b"c"
    assert not list(box.rglob("*.zip")) and not list(box.rglob("*.7z*"))
    assert (box / "메모.txt").exists()


# ───────── 구글 드라이브 묶음 합치기 ─────────

def test_google_drive_merge(w):
    full = w / "full" / "프로젝트 자료"
    make_tree(full, {"사진": {"a.jpg": os.urandom(30_000), "b.jpg": os.urandom(30_000)},
                     "문서": {"c.pdf": os.urandom(20_000), "d.xlsx": os.urandom(10_000)},
                     "readme.txt": b"hi"})
    parts = [["사진/a.jpg", "readme.txt"], ["사진/b.jpg", "문서/c.pdf"], ["문서/d.xlsx"]]
    dl = w / "다운로드"
    dl.mkdir()
    for i, files in enumerate(parts, 1):
        zpath = dl / f"프로젝트 자료-20261201T051233Z-{i:03d}.zip"
        with zipfile.ZipFile(zpath, "w") as zf:
            for f in files:
                zf.write(full / f, f"프로젝트 자료/{f}")
    jobs = ops.find_archives(str(dl))
    assert len(jobs) == 1 and len(jobs[0].archives) == 3 and jobs[0].missing == []
    # 한 조각만 골라도 묶음 전체를 찾음
    assert len(ops.expand_drive_group(jobs[0].archives[1])) == 3
    r = ops.extract_job(jobs[0], None, original="delete")
    assert Path(r.output) == dl / "프로젝트 자료"
    assert digest_tree(Path(r.output)) == digest_tree(full)
    assert not list(dl.glob("*.zip"))


def test_google_drive_missing_part_detected(w):
    dl = w / "dl"
    dl.mkdir()
    for i in (1, 3):
        with zipfile.ZipFile(dl / f"자료-20261201T051233Z-{i:03d}.zip", "w") as zf:
            zf.writestr(f"자료/{i}.txt", "x")
    jobs = ops.find_archives(str(dl))
    assert jobs[0].missing == ["002"]


# ───────── 폴더 정리 (이미 풀린 폴더) ─────────

def test_tidy_existing_tree(w):
    root = w / "까치"
    make_tree(root, {"까치": {"까치": {"a.txt": b"a", "sub": {"sub": {"b.txt": b"b"}}}}})
    before = {k.split("/")[-1]: v for k, v in digest_tree(root).items()}
    n = ops.tidy_tree(str(root))
    assert n >= 3
    assert (root / "a.txt").exists() and (root / "sub" / "b.txt").exists()
    after = {k.split("/")[-1]: v for k, v in digest_tree(root).items()}
    assert before == after


# ───────── 압축 ─────────

@pytest.mark.parametrize("fmt", ["zip", "7z"])
def test_compress_roundtrip(w, fmt):
    src = w / "src"
    make_tree(src, {"현장 사진": SAMPLE})
    out = ops.compress_items([str(src / "현장 사진")], str(w / f"현장 사진.{fmt}"), fmt)
    r = ops.extract_job(out, str(w / "out"))
    assert digest_tree(Path(r.output)) == digest_tree(src / "현장 사진")


def test_compress_never_overwrites(w):
    src = w / "src"
    make_tree(src, {"a": {"x.txt": b"x"}})
    (w / "a.zip").write_bytes(b"OLD")
    out = ops.compress_items([str(src / "a")], str(w / "a.zip"))
    assert (w / "a.zip").read_bytes() == b"OLD"
    assert out.endswith("a (2).zip")


def test_compress_zip_has_utf8_names(w):
    src = w / "src"
    make_tree(src, {"한글": {"가나다.txt": b"x"}})
    out = ops.compress_items([str(src / "한글")], str(w / "한글.zip"))
    with zipfile.ZipFile(out) as zf:
        names = zf.namelist()
    assert "한글/가나다.txt" in names


def test_compress_password(w):
    src = w / "src"
    make_tree(src, {"a": {"x.txt": b"x"}})
    out = ops.compress_items([str(src / "a")], str(w / "a.7z"), "7z", password="pw")
    with pytest.raises(engine.PasswordRequired):
        ops.extract_job(out, str(w / "o1"))
    r = ops.extract_job(out, str(w / "o2"), password="pw")
    assert (Path(r.output) / "x.txt").read_bytes() == b"x"


# ───────── 메일 발신용 분할 ─────────

def _union_of_parts(files, w):
    merged = {}
    for i, f in enumerate(files):
        r = ops.extract_job(f, str(w / f"chk{i}"), mode="folder", flatten=False)
        for k, v in digest_tree(Path(r.output)).items():
            assert k not in merged
            merged[k] = v
    return merged


def test_mail_single_when_small(w):
    src = w / "src"
    make_tree(src, {"현장": {"a.txt": b"a" * 1000}})
    res = ops.mail_split([str(src / "현장")], str(w / "out"), "현장", 2048 * 1024 * 1024)
    assert res.mode == "single" and len(res.files) == 1


def test_mail_zip_parts_each_openable_and_under_limit(w):
    src = w / "src"
    make_tree(src, {"현장 사진": {"사진": {f"{i:02d}.jpg": os.urandom(400_000) for i in range(20)},
                                  "메모.txt": b"memo"}})
    limit = 1_000_000
    res = ops.mail_split([str(src / "현장 사진")], str(w / "out"), "현장 사진", limit)
    assert res.mode == "parts" and len(res.files) > 5
    for f in res.files:
        assert os.path.getsize(f) <= int(limit * ops.SAFETY)
        with zipfile.ZipFile(f) as zf:           # 파이썬 기본 zipfile(=윈도우 기본처럼)로도 열림
            assert zf.testzip() is None
    merged = _union_of_parts(res.files, w)
    expect = {"현장 사진/" + k: v for k, v in digest_tree(src / "현장 사진").items()}
    assert {k.split("/", 1)[1] if not k.startswith("현장 사진") else k: v for k, v in merged.items()} == expect \
        or sorted(merged.values()) == sorted(expect.values())


def test_mail_big_file_uses_volumes(w):
    src = w / "src"
    make_tree(src, {"영상": {"big.mp4": os.urandom(2_500_000)}})
    res = ops.mail_split([str(src / "영상")], str(w / "out"), "영상", 1_000_000)
    assert res.mode == "volumes" and len(res.files) >= 3
    assert all(os.path.getsize(f) <= int(1_000_000 * ops.SAFETY) for f in res.files)
    r = ops.extract_job(res.files[0], str(w / "chk"))
    assert digest_tree(Path(r.output)) == digest_tree(src / "영상")


def test_mail_7z_volumes(w):
    src = w / "src"
    make_tree(src, {"자료": {f"{i}.bin": os.urandom(300_000) for i in range(6)}})
    res = ops.mail_split([str(src / "자료")], str(w / "out"), "자료", 1_000_000, fmt="7z")
    assert res.mode == "volumes"
    r = ops.extract_job(res.files[0], str(w / "chk"))
    assert digest_tree(Path(r.output)) == digest_tree(src / "자료")


def test_mail_output_never_overwrites(w):
    src = w / "src"
    make_tree(src, {"a": {"x.txt": b"x"}})
    out = w / "out"
    out.mkdir()
    (out / "a.zip").write_bytes(b"OLD")
    res = ops.mail_split([str(src / "a")], str(out), "a", 10_000_000)
    assert (out / "a.zip").read_bytes() == b"OLD"
    assert res.files[0] != str(out / "a.zip")


# ───────── 위험한 경로(../) 차단 ─────────

def test_zip_slip_blocked(w):
    path = w / "evil.zip"
    with zipfile.ZipFile(path, "w") as zf:
        zf.writestr("ok.txt", "ok")
        zf.writestr("../../evil.txt", "evil")
    out = w / "deep" / "out"
    try:
        ops.extract_job(str(path), str(out))
    except engine.EngineError:
        pass
    assert not (w / "evil.txt").exists() and not (w / "deep" / "evil.txt").exists()


def test_drive_group_with_broken_part_changes_nothing(w):
    dl = w / "dl"
    dl.mkdir()
    for i in (1, 2):
        with zipfile.ZipFile(dl / f"자료-20261201T051233Z-{i:03d}.zip", "w") as zf:
            zf.writestr(f"자료/{i}.bin", os.urandom(200_000))
    p2 = dl / "자료-20261201T051233Z-002.zip"
    p2.write_bytes(p2.read_bytes()[:5000])
    before = sorted(x.name for x in dl.iterdir())
    with pytest.raises(engine.EngineError):
        ops.extract_job(ops.find_archives(str(dl))[0], None, original="delete")
    assert sorted(x.name for x in dl.iterdir()) == before


# ───────── 맥에서 만든 한글 이름(자모 분리, NFD) ─────────

import unicodedata  # noqa: E402

NFD = lambda s: unicodedata.normalize("NFD", s)  # noqa: E731


@pytest.mark.parametrize("fmt", ["zip", "7z"])
def test_mac_nfd_names_restored(w, fmt):
    src = w / "src"
    spec = {NFD("바다 사진"): {NFD("바다.jpg"): os.urandom(20_000), NFD("여름 메모.txt"): b"memo",
                              "english.txt": b"en", NFD("깊은"): {NFD("폴더"): {NFD("한글.bin"): os.urandom(5000)}}}}
    make_tree(src, spec)
    assert any(len(n) > len(unicodedata.normalize("NFC", n)) for n in os.listdir(src))
    sz(["a", f"-t{fmt}", str(w / f"맥.{fmt}"), NFD("바다 사진")], cwd=src)
    r = ops.extract_job(str(w / f"맥.{fmt}"), str(w / "out"))
    out = Path(r.output)
    assert out.name == "바다 사진"
    names = {p.relative_to(out).as_posix() for p in out.rglob("*")}
    assert names == {"바다.jpg", "여름 메모.txt", "english.txt", "깊은", "깊은/폴더", "깊은/폴더/한글.bin"}
    expect = {unicodedata.normalize("NFC", k): v for k, v in digest_tree(src / NFD("바다 사진")).items()}
    assert digest_tree(out) == expect


def test_mac_names_already_nfc_untouched(w):
    root = w / "정상"
    make_tree(root, {"가나다.txt": b"1"})
    n, newroot = ops.normalize_names(str(root), include_root=True)
    assert n == 0 and newroot == str(root)
    assert (root / "가나다.txt").read_bytes() == b"1"


def test_fix_names_existing_folder_and_conflict(w):
    root = w / NFD("맥 자료")
    make_tree(root, {NFD("문서.txt"): b"nfd", "문서.txt": b"nfc-existing", NFD("하위"): {NFD("사진.jpg"): b"p"}})
    n, newroot = ops.normalize_names(str(root), include_root=True)
    assert Path(newroot).name == "맥 자료" and n == 4
    r = Path(newroot)
    assert (r / "문서.txt").read_bytes() == b"nfc-existing"        # 기존 파일은 덮어쓰지 않음
    assert (r / "문서 (2).txt").read_bytes() == b"nfd"
    assert (r / "하위" / "사진.jpg").read_bytes() == b"p"


def test_mac_finder_zip_without_utf8_flag(w):
    """맥 Finder '압축'처럼 UTF-8 표시 없이 NFD 바이트로 이름을 넣은 ZIP."""
    path = w / "Archive.zip"
    entries = [(NFD("바다 사진/바다.jpg"), b"1"), (NFD("바다 사진/메모.txt"), b"22")]
    swaps = []
    with zipfile.ZipFile(path, "w") as zf:
        for i, (name, data) in enumerate(entries):
            raw = name.encode("utf-8")
            ph = (f"Q{i}" + "_" * len(raw))[: len(raw)].encode()
            swaps.append((ph, raw))
            zf.writestr(ph.decode(), data)
    blob = path.read_bytes()
    for ph, raw in swaps:
        blob = blob.replace(ph, raw)
    path.write_bytes(blob)
    from tunazip.core.encoding import detect_zip_codepage
    assert detect_zip_codepage(str(path)) == "65001"
    r = ops.extract_job(str(path), str(w / "out"))
    assert Path(r.output).name == "바다 사진"
    assert (Path(r.output) / "바다.jpg").read_bytes() == b"1"
    assert (Path(r.output) / "메모.txt").read_bytes() == b"22"
