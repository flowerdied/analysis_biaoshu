import subprocess, sys, fitz, pytest, os

@pytest.fixture
def tender_pdf(tmp_path):
    p = tmp_path / "t.pdf"
    doc = fitz.open(); pg = doc.new_page(); pg.insert_text((72,72), "最高限价 100 万元")
    doc.save(str(p)); doc.close()
    return str(p)

def test_cli_smoke_without_api_key(tender_pdf, tmp_path, monkeypatch):
    # 无 API key → 应给出清晰错误而非堆栈
    env = os.environ.copy(); env.pop("BIDAGENT_API_KEY", None)
    proc = subprocess.run(
        [sys.executable, "-m", "bidagent.cli", "analyze", tender_pdf, "--db", str(tmp_path/"t.db")],
        capture_output=True, text=True, encoding="utf-8", errors="replace", env=env,
    )
    assert proc.returncode != 0
    assert "API_KEY" in (proc.stdout or "") or "API_KEY" in (proc.stderr or "") or "未配置" in (proc.stderr or "")
