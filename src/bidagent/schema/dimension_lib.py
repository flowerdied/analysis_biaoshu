from pathlib import Path
import yaml
from bidagent.models import DimensionSpec

_YAML = Path(__file__).parent / "dimensions.yaml"


def load_seed_dimensions() -> list[DimensionSpec]:
    try:
        raw = yaml.safe_load(_YAML.read_text(encoding="utf-8"))
    except (FileNotFoundError, yaml.YAMLError) as exc:
        raise RuntimeError(f"种子维度库加载失败 ({_YAML}): {exc}") from exc
    if not isinstance(raw, list):
        raise RuntimeError(f"种子维度库格式错误: 期望顶层列表, 得到 {type(raw).__name__}")
    return [DimensionSpec(**item) for item in raw]


def load_dimensions(extra: list[DimensionSpec] | None = None) -> list[DimensionSpec]:
    """加载 YAML 种子 + 人工审查通过项(extra)。extra 优先(同 id 覆盖)。"""
    seed = load_seed_dimensions()
    if not extra:
        return seed
    by_id = {d.id: d for d in seed}
    for e in extra:
        by_id[e.id] = e
    return list(by_id.values())
