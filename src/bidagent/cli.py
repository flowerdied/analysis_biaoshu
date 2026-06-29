import argparse
import sys
from bidagent.config import API_BASE, API_KEY, DB_PATH, MODEL_MAP, VECTOR_DIR
from bidagent.llm.client import OpenAICompatibleClient

def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="bidagent", description="标书分析智能体")
    parser.add_argument("files", nargs="+", help="标书文件路径(PDF/Word/Excel)")
    parser.add_argument("--ocr", action="store_true", help="启用扫描件 OCR")
    parser.add_argument("--db", default=DB_PATH)
    args = parser.parse_args(argv)

    if not API_KEY:
        print("错误: 未配置 BIDAGENT_API_KEY 环境变量。", file=sys.stderr)
        return 2

    llm = OpenAICompatibleClient(MODEL_MAP, API_BASE, API_KEY)
    from bidagent.pipeline import analyze
    from bidagent.report.renderer import render_report
    report = analyze(args.files, llm, enable_ocr=args.ocr, db_path=args.db)
    print(render_report(report))
    return 0

if __name__ == "__main__":
    sys.exit(main())
