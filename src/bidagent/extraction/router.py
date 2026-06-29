from bidagent.models import Chunk, DimensionSpec

def route_chunks_to_dimensions(
    chunks: list[Chunk], dimensions: list[DimensionSpec]
) -> dict[str, list[str]]:
    routing: dict[str, list[str]] = {d.id: [] for d in dimensions}
    for d in dimensions:
        for ch in chunks:
            if _matches(ch, d):
                routing[d.id].append(ch.id)
    return routing

def _matches(chunk: Chunk, dim: DimensionSpec) -> bool:
    text = chunk.content
    section = chunk.section_path or ""
    if any(kw in section for kw in dim.locate_in):
        return True
    if any(kw in text for kw in dim.find_hints):
        return True
    # table chunks: a table_type matching a locate_in keyword also counts
    if chunk.table_type and any(chunk.table_type in kw or kw in chunk.table_type for kw in dim.locate_in):
        return True
    return False

def chunk_map(chunks: list[Chunk]) -> dict[str, Chunk]:
    return {c.id: c for c in chunks}
