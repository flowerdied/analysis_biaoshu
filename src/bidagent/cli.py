import argparse
import json
import sys
from bidagent.config import API_BASE, API_KEY, DB_PATH, MODEL_MAP, OUTPUT_DIR, VECTOR_DIR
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

    pa3 = sub.add_parser("self-audit", help="自资质审验:对比企业资质文件和标书要求,产出匹配打分+答疑")
    pa3.add_argument("tender", help="标书文件路径(PDF/Word/Excel)")
    pa3.add_argument("enterprise", nargs="+", help="企业资质文件(营业执照/资质证书/业绩证明等)")
    pa3.add_argument("--db", default=DB_PATH)
    pa3.add_argument("--no-qa", action="store_true", help="跳过答疑生成(不调 LLM)")

    pf = sub.add_parser("feedback", help="处理用户反馈,提炼候选规律;交互式逐条人工审查 → 通过写关系库/不通过写向量库")
    pf.add_argument("--doc", required=True)
    pf.add_argument("--missed", nargs="*")
    pf.add_argument("--wrong", nargs="*")
    pf.add_argument("--raw", default="")
    pf.add_argument("--db", default=DB_PATH)
    pf.add_argument("--vector-dir", default=VECTOR_DIR, help="软经验向量库目录(不通过的规律存此)")
    pf.add_argument("--yes-all", action="store_true", help="非交互:全部通过(写关系库)")
    pf.add_argument("--no-all", action="store_true", help="非交互:全部不通过(写向量库)")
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
        return _run_feedback(args, llm)
    if args.mode == "self-audit":
        from bidagent.pipeline import run_self_audit
        import json
        audit = run_self_audit(
            args.tender, args.enterprise, llm,
            enable_ocr=False, db_path=args.db,
            generate_qa=not args.no_qa,
        )
        # 输出审查报告
        print(f"=== 自资质审查报告 ===")
        print(f"标书: {args.tender}")
        print(f"企业文件: {args.enterprise}")
        print(f"\n能力条目: {len(audit.capabilities)}")
        print(f"✅ 满足: {audit.satisfied_count}")
        print(f"⚠️ 部分满足: {audit.partial_count}")
        print(f"❌ 不满足(废标风险): {audit.fatal_count}")
        print(f"评分: {audit.total_score:.1f}/{audit.max_score:.1f}")
        print(f"\n详细匹配:")
        for m in audit.matches:
            icon = {"满足":"✅","部分满足":"⚠️","不满足":"❌","不确定":"❓"}.get(m.level, "?")
            print(f"  {icon} {m.requirement_id}: {m.level} | {m.requirement_text[:60]}")
            if m.gap: print(f"     → {m.gap}")
            if m.matched_capability:
                cap = m.matched_capability
                print(f"     📋 企业: {cap.name} ({cap.type})")
        if audit.qa_advice:
            print(f"\n💡 答疑建议:\n{audit.qa_advice}")
        return 0
    return 2


def _run_feedback(args, llm) -> int:
    """反馈 → LLM 提炼候选规律 → 人工逐条审查 → 通过写关系库/不通过写向量库。"""
    from bidagent.pipeline import apply_feedback
    from bidagent.models import Feedback, DimensionSpec
    from bidagent.memory.relational_store import save_approved_dimension
    from bidagent.memory.vector_store import ExperienceStore

    fb = Feedback(doc_id=args.doc, missed_dimensions=args.missed or [],
                  wrong_dimensions=args.wrong or [], raw=args.raw)
    patterns = apply_feedback(fb, llm)
    if not patterns:
        print("(未提炼出候选规律)", file=sys.stderr)
        return 0

    approved_n, rejected_n = 0, 0
    store = ExperienceStore(args.vector_dir)  # 软经验向量库(不通过的存这里)
    next_dim_id = _next_dim_id(args.db)

    for i, p in enumerate(patterns, 1):
        print(f"\n[{i}/{len(patterns)}] 候选规律:", file=sys.stderr)
        print(f"  维度名: {p.dimension_name}", file=sys.stderr)
        print(f"  标志词: {p.find_hints}", file=sys.stderr)
        print(f"  章节  : {p.locate_in}", file=sys.stderr)
        print(f"  理由  : {p.reason}", file=sys.stderr)

        # 决定通过/不通过
        if args.yes_all:
            decision = "y"
        elif args.no_all:
            decision = "n"
        else:
            try:
                decision = input("  通过?(y=写关系库,加入下次分析 / n=不通过,存向量库 / s=跳过): ").strip().lower()
            except EOFError:
                decision = "s"

        if decision == "y":
            dim_id = f"D{next_dim_id}"
            next_dim_id += 1
            spec = DimensionSpec(
                id=dim_id, name=p.dimension_name, category="反馈",
                requirement_type="信息性",  # 反馈来的默认信息性,人工后续可调
                find_hints=p.find_hints, locate_in=p.locate_in,
                description=p.reason,
            )
            save_approved_dimension(spec, args.db, approved_by="feedback-cli")
            approved_n += 1
            print(f"  ✓ 通过 → 关系库({dim_id}),下次 analyze 自动考虑", file=sys.stderr)
        elif decision == "n":
            store.add_experience(
                f"[未通过反馈] {p.dimension_name}: {p.reason} (hints={p.find_hints})",
                {"dimension_name": p.dimension_name, "doc_id": args.doc},
            )
            rejected_n += 1
            print(f"  ✗ 不通过 → 向量库(软经验)", file=sys.stderr)
        else:
            print(f"  - 跳过", file=sys.stderr)

    print(f"\n完成:通过 {approved_n} 条(→关系库) / 不通过 {rejected_n} 条(→向量库)",
          file=sys.stderr)
    return 0


def _next_dim_id(db: str) -> int:
    """从种子维度库 + 已批准维度里推出下一个可用 D 编号。"""
    from bidagent.schema.dimension_lib import load_dimensions
    from bidagent.memory.relational_store import load_approved_dimensions
    import re
    dims = load_dimensions(extra=load_approved_dimensions(db))
    nums = [int(m.group(1)) for d in dims if (m := re.fullmatch(r"D(\d+)", d.id))]
    return (max(nums) + 1) if nums else 1

if __name__ == "__main__":
    sys.exit(main())
