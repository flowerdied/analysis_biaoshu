"""中间产物持久化:把切分后的 chunks 和最终的 report 落盘,供人工核验。

输出结构(按文档建子目录,互不覆盖):
  output/<时间戳>_<文档名>/
    ├─ chunks.json    切分后的全部 chunk(含页码/章节/表格类型/原文)
    ├─ report.json    最终 Report(结构化,机器可读)
    └─ report.md      人眼可读的维度报告(带页码溯源)

人工核验要点:
  - chunks.json:逐个看原文是否被正确切块、页码/章节准不准、表格有没有被打碎。
  - report.json / report.md:逐条核维度值对不对、溯源页码准不准。
"""
import json
import re
from datetime import datetime
from pathlib import Path

from bidagent.models import Chunk, Report
from bidagent.report.renderer import render_report


def _safe_name(name: str, maxlen: int = 60) -> str:
    """文档名 → 目录安全的名字(保留中文/字母/数字/._-,其余替成 _,折叠连续 _)。"""
    s = re.sub(r"[^\w.\-]", "_", name, flags=re.UNICODE)  # \w 在 re.UNICODE 下含中文
    s = re.sub(r"_+", "_", s).strip("._-")
    return (s or "doc")[:maxlen]


def make_run_dir(base_dir: str | Path, doc_names: list[str], now: str | None = None) -> Path:
    """创建 output/<时间戳>_<文档名>/ 子目录。`now` 可注入用于测试(格式 YYYYMMDD-HHMMSS)。"""
    ts = now or datetime.now().strftime("%Y%m%d-%H%M%S")
    stem = "_".join(_safe_name(n) for n in doc_names) if doc_names else "run"
    d = Path(base_dir) / f"{ts}_{stem[:80]}"
    d.mkdir(parents=True, exist_ok=True)
    return d


def chunk_to_dict(c: Chunk) -> dict:
    """Chunk → 可读 JSON 字典(含 char_count 便于人工筛长短异常)。"""
    return {
        "id": c.id,
        "doc_id": c.doc_id,
        "page_start": c.page_start,
        "page_end": c.page_end,
        "section_path": c.section_path,
        "chunk_type": c.chunk_type,
        "table_type": c.table_type,
        "char_count": len(c.content),
        "content": c.content,
    }


def dump_artifacts(chunks: list[Chunk], report: Report, out_dir: str | Path) -> dict:
    """把 chunks(切分后)和 report(最终)落盘。返回各文件路径。"""
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    chunks_path = out / "chunks.json"
    report_json_path = out / "report.json"
    report_md_path = out / "report.md"

    chunks_path.write_text(
        json.dumps([chunk_to_dict(c) for c in chunks], ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    report_json_path.write_text(report.model_dump_json(indent=2), encoding="utf-8")
    report_md_path.write_text(render_report(report), encoding="utf-8")
    return {
        "chunks": str(chunks_path),
        "report_json": str(report_json_path),
        "report_md": str(report_md_path),
    }
