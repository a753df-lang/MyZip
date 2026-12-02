"""자동 업데이트 테스트: 가짜 GitHub 서버를 띄워 버전 비교·다운로드·검증을 확인합니다."""
import hashlib
import http.server
import json
import os
import sys
import threading
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tunazip import updater  # noqa: E402

PAYLOAD = os.urandom(300_000)


@pytest.fixture
def server():
    class H(http.server.BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def do_GET(self):
            if self.path.startswith("/repos/"):
                body = json.dumps(self.server.release).encode()
            else:
                body = PAYLOAD if self.path.endswith("good.exe") else PAYLOAD[:-10] + b"x" * 10
            self.send_response(200)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield srv
    srv.shutdown()


def release_json(base, name="TunaZip-1.2.0-Setup.exe", sha=None, tag="v1.2.0"):
    body = "버그 수정\n\n" + (f"SHA256: {sha}" if sha else "")
    return {"tag_name": tag, "draft": False, "prerelease": False, "body": body,
            "assets": [{"name": name, "size": len(PAYLOAD), "browser_download_url": f"{base}/dl/{name}"}]}


def test_version_compare():
    assert updater.is_newer("1.0.1", "1.0.0")
    assert updater.is_newer("v1.10.0", "1.9.9")
    assert not updater.is_newer("1.0.0", "1.0.0")
    assert not updater.is_newer("0.9", "1.0.0")


def test_fetch_and_download_verified(server, monkeypatch):
    base = f"http://127.0.0.1:{server.server_address[1]}"
    sha = hashlib.sha256(PAYLOAD).hexdigest()
    server.release = release_json(base, "good.exe".replace("good.exe", "TunaZip-Setup-good.exe"), sha)
    server.release["assets"][0]["name"] = "TunaZip-good-Setup.exe"
    server.release["assets"][0]["browser_download_url"] = f"{base}/dl/good.exe"
    monkeypatch.setattr(updater, "API", base + "/repos/{repo}/releases/latest")
    rel = updater.fetch_latest("x/y")
    assert rel.version == "1.2.0" and rel.sha256 == sha and "버그 수정" in rel.notes
    path = updater.download(rel)
    assert Path(path).read_bytes() == PAYLOAD
    os.remove(path)


def test_download_rejects_tampered_file(server, monkeypatch):
    base = f"http://127.0.0.1:{server.server_address[1]}"
    server.release = release_json(base, sha=hashlib.sha256(PAYLOAD).hexdigest())
    server.release["assets"][0]["browser_download_url"] = f"{base}/dl/bad.exe"
    monkeypatch.setattr(updater, "API", base + "/repos/{repo}/releases/latest")
    rel = updater.fetch_latest("x/y")
    with pytest.raises(RuntimeError):
        updater.download(rel)
    assert not os.path.exists(os.path.join(__import__("tempfile").gettempdir(), "TunaZip-1.2.0-Setup.exe"))


def test_release_without_installer_ignored():
    assert updater.parse_release({"tag_name": "v9", "assets": [{"name": "src.zip"}]}) is None
    assert updater.parse_release({"tag_name": "v9", "prerelease": True, "assets": []}) is None
