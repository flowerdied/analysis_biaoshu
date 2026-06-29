from pydantic import BaseModel


class MetricsResult(BaseModel):
    recall: float
    precision: float
    page_accuracy: float


def compute_metrics(
    predictions: dict[str, dict], gold: dict[str, dict]
) -> MetricsResult:
    gold_pos = {k for k, v in gold.items() if v["found"]}
    pred_pos = {k for k, v in predictions.items() if v["found"]}
    tp = gold_pos & pred_pos
    recall = len(tp) / len(gold_pos) if gold_pos else 1.0
    precision = len(tp) / len(pred_pos) if pred_pos else 1.0

    # 页码准确率:对 TP 维度,预测页与金标页的交并比均值
    ious = []
    for k in tp:
        gp = set(gold[k]["pages"])
        pp = set(predictions[k]["pages"])
        union = gp | pp
        ious.append(len(gp & pp) / len(union) if union else 1.0)
    page_accuracy = sum(ious) / len(ious) if ious else 1.0
    return MetricsResult(recall=recall, precision=precision, page_accuracy=page_accuracy)


def run_gold(gold_path: str, files: list[str], llm) -> MetricsResult:
    """读 JSON 金标 → 跑 analyze → 计算指标。需真实 LLM,手动执行。"""
    import json

    from bidagent.pipeline import analyze

    gold = json.loads(open(gold_path, encoding="utf-8").read())
    report = analyze(files, llm)
    preds = {
        d.dimension_id: {"found": d.found, "pages": {e.page for e in d.evidence}}
        for d in report.dimensions
    }
    return compute_metrics(preds, gold)
