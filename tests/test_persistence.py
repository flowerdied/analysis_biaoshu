"""持久化测试:chunks.json / report.json / report.md 落盘 + 目录命名。"""
import json
from pathlib import Path
from bidagent import persistence
from bidagent.models import Chunk, Report, DimensionFinding, Evidence


def _sample_chunks():
    return [
        Chunk(id="doc0-p1", doc_id="doc0", page_start=1, page_end=1,
              section_path="投标人须知", content="最高限价 100 万元。", chunk_type="text"),
        Chunk(id="doc0-p2", doc_id="doc0", page_start=2, page_end=2,
              section_path="评分表", content="| 项 | 权重 |\n|---|---|\n| 技术 | 40 |",
              chunk_type="table", table_type="评分"),
    ]


def _sample_report():
    return Report(
        doc_id="tender.docx",
        dimensions=[DimensionFinding(
            dimension_id="D2", dimension_name="最高限价", category="价格",
            found=True, value="100 万元", requirement_type="实质性",
            evidence=[Evidence(page=1, verbatim_quote="最高限价 100 万元", chunk_id="doc0-p1")],
            confidence=0.9, risk_flag="废标风险",
        )],
        missing_dimensions=["D8"], conflicts=[],
    )


def test_make_run_dir_naming(tmp_path):
    d = persistence.make_run_dir(tmp_path, ["标书.docx"], now="20240101-120000")
    assert d.is_dir()
    assert "20240101-120000" in d.name
    assert "标书" in d.name or "_" in d.name  # 文档名进入目录名


def test_make_run_dir_multiple_docs(tmp_path):
    d = persistence.make_run_dir(tmp_path, ["a.docx", "b.xlsx"], now="20240101-120000")
    assert d.is_dir()
    assert "a" in d.name and "b" in d.name


def test_dump_artifacts_writes_three_files(tmp_path):
    chunks = _sample_chunks()
    report = _sample_report()
    paths = persistence.dump_artifacts(chunks, report, tmp_path)
    assert all(Path(p).exists() for p in paths.values())

    # chunks.json:含全部字段 + char_count
    cj = json.loads(Path(paths["chunks"]).read_text(encoding="utf-8"))
    assert len(cj) == 2
    assert cj[0]["content"] == "最高限价 100 万元。"
    assert cj[0]["char_count"] == len("最高限价 100 万元。")
    assert cj[0]["section_path"] == "投标人须知"
    assert cj[1]["chunk_type"] == "table" and cj[1]["table_type"] == "评分"

    # report.json:可被 Report 反序列化(完整结构化)
    rj = json.loads(Path(paths["report_json"]).read_text(encoding="utf-8"))
    assert rj["doc_id"] == "tender.docx"
    assert rj["dimensions"][0]["dimension_id"] == "D2"
    assert rj["dimensions"][0]["evidence"][0]["page"] == 1
    assert rj["missing_dimensions"] == ["D8"]

    # report.md:含人眼可读的溯源
    md = Path(paths["report_md"]).read_text(encoding="utf-8")
    assert "最高限价" in md and "100 万元" in md and "D8" in md


def test_dump_artifacts_chinese_content_roundtrips(tmp_path):
    # 中文内容经 JSON 落盘后无乱码(ensure_ascii=False)
    chunks = [Chunk(id="c1", doc_id="d", page_start=1, page_end=1,
                    content="投标保证金 50 万元", chunk_type="text")]
    report = Report(doc_id="d", dimensions=[], missing_dimensions=[], conflicts=[])
    paths = persistence.dump_artifacts(chunks, report, tmp_path)
    raw = Path(paths["chunks"]).read_text(encoding="utf-8")
    assert "投标保证金 50 万元" in raw  # 原文保留,非 \uXXXX 转义
