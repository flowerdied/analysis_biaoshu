import argparse
import json
import sys
from bidagent.config import API_BASE, API_KEY, DB_PATH, MODEL_MAP, OUTPUT_DIR
from bidagent.llm.client import OpenAICompatibleClient

def _build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="bidagent", description="标书分析智能体")
    sub = p.add_subparsers(dest="mode", required=True)

    pa = sub.add_parser("analyze", help="分析标书")
    pa.add_argument("files", nargs="+", help="标书文件路径(PDF/Word/Excel)")
    pa.add_argument("--ocr", action="store_true")
    pa.add_argument("--db", default=DB_PATH)
    pa.add_argument("--out", default=OUTPUT_DIR,
                    help="中间产物(chunks.json/report.json/report.md)输出根目录;按文档建子目录。设为空串则不落盘")
    pa.add_argument("--no-persist", action="store_true", help="不落盘中间产物(只打印报告)")

    pf = sub.add_parser("feedback", help="处理用户反馈,提炼候选规律(交人工审查)")
    pf.add_argument("--doc", required=True)
    pf.add_argument("--missed", nargs="*")
    pf.add_argument("--wrong", nargs="*")
    pf.add_argument("--raw", default="")
    pf.add_argument("--db", default=DB_PATH)
    return p

def main(argv: list[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    if not API_KEY:
        print("错误: 未配置 BIDAGENT_API_KEY 环境变量。", file=sys.stderr)
        return 2

    llm = OpenAICompatibleClient(MODEL_MAP, API_BASE, API_KEY)
    if args.mode == "analyze":
        from bidagent.pipeline import analyze
        from bidagent.report.renderer import render_report
        out_dir = None if args.no_persist or not args.out else args.out
        report = analyze(args.files, llm, enable_ocr=args.ocr, db_path=args.db, out_dir=out_dir)
        print(render_report(report))
        if out_dir and report.summary:
            print(f"\n[中间产物已落盘 → {report.summary}](chunks.json / report.json / report.md)", file=sys.stderr)
        return 0
    if args.mode == "feedback":
        from bidagent.pipeline import apply_feedback
        from bidagent.models import Feedback
        fb = Feedback(doc_id=args.doc, missed_dimensions=args.missed or [],
                      wrong_dimensions=args.wrong or [], raw=args.raw)
        patterns = apply_feedback(fb, llm)
        for p in patterns:
            print(json.dumps({"dimension_name": p.dimension_name, "find_hints": p.find_hints,
                              "locate_in": p.locate_in, "reason": p.reason}, ensure_ascii=False))
        print("\n以上为候选规律,请人工审查。通过 → save_approved_dimension;不通过 → add_experience。",
              file=sys.stderr)
        return 0
    return 2

if __name__ == "__main__":
    sys.exit(main())
