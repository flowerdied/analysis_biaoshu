import os
import tempfile
from pathlib import Path

os.environ.setdefault("BIDAGENT_API_KEY", "test-key")

from fastapi.testclient import TestClient
from backend.main import create_app
from backend.services.task_store import TaskStore
from backend.services.sse_manager import SSEManager


def _make_app_with_dist(dist):
    store = TaskStore(Path(tempfile.mkdtemp()))
    sse = SSEManager()
    return create_app(task_store=store, sse_manager=sse, static_dir=str(dist))


def test_spa_serves_index_at_root(tmp_path):
    (tmp_path / "index.html").write_text("<html>SPA HOME</html>", encoding="utf-8")
    with TestClient(_make_app_with_dist(tmp_path)) as c:
        r = c.get("/")
        assert r.status_code == 200
        assert "SPA HOME" in r.text


def test_spa_serves_real_asset(tmp_path):
    (tmp_path / "index.html").write_text("<html>SPA</html>", encoding="utf-8")
    (tmp_path / "assets").mkdir()
    (tmp_path / "assets" / "app.js").write_text("console.log(1)", encoding="utf-8")
    with TestClient(_make_app_with_dist(tmp_path)) as c:
        r = c.get("/assets/app.js")
        assert r.status_code == 200
        assert "console.log(1)" in r.text


def test_spa_fallback_for_unknown_route(tmp_path):
    (tmp_path / "index.html").write_text("<html>SPA</html>", encoding="utf-8")
    with TestClient(_make_app_with_dist(tmp_path)) as c:
        r = c.get("/analysis/whatever-123")
        assert r.status_code == 200
        assert "SPA" in r.text


def test_spa_api_paths_return_404_not_index(tmp_path):
    (tmp_path / "index.html").write_text("<html>SPA</html>", encoding="utf-8")
    with TestClient(_make_app_with_dist(tmp_path)) as c:
        r = c.get("/api/does-not-exist")
        assert r.status_code == 404


def test_no_dist_means_api_only_mode(tmp_path):
    store = TaskStore(Path(tempfile.mkdtemp()))
    sse = SSEManager()
    app = create_app(task_store=store, sse_manager=sse, static_dir=str(tmp_path / "nope"))
    with TestClient(app) as c:
        assert c.get("/").status_code == 404  # 未挂载兜底
        assert c.get("/api/analysis/nonexistent").status_code == 404  # API 路由仍正常


def test_spa_rejects_path_traversal(tmp_path):
    dist = tmp_path / "dist"
    dist.mkdir()
    (dist / "index.html").write_text("<html>SPA</html>", encoding="utf-8")
    # 秘密文件放在 dist 之外（其父目录），模拟穿越目标
    secret = tmp_path / "secret.txt"
    secret.write_text("TOP SECRET", encoding="utf-8")
    with TestClient(_make_app_with_dist(dist)) as c:
        # %2e%2e 是编码后的 ..，能绕过客户端归一化真正打到服务端
        r = c.get("/%2e%2e/secret.txt")
        assert r.status_code == 404
