from bidagent.eval.gold_runner import compute_metrics

def test_perfect_match():
    preds = {"D2": {"found": True, "pages": {3}}, "D8": {"found": False, "pages": set()}}
    gold = {"D2": {"found": True, "pages": {3}}, "D8": {"found": False, "pages": set()}}
    m = compute_metrics(preds, gold)
    assert m.recall == 1.0 and m.precision == 1.0 and m.page_accuracy == 1.0

def test_miss_lowers_recall():
    preds = {"D2": {"found": True, "pages": {3}}}  # 漏了 D8
    gold = {"D2": {"found": True, "pages": {3}}, "D8": {"found": True, "pages": {5}}}
    m = compute_metrics(preds, gold)
    assert m.recall == 0.5  # 2 个正例只找到 1 个

def test_page_accuracy_partial():
    preds = {"D2": {"found": True, "pages": {3, 7}}}
    gold = {"D2": {"found": True, "pages": {3}}}
    m = compute_metrics(preds, gold)
    assert m.page_accuracy == 0.5  # 命中 3,误报 7
