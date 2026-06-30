import chromadb

# TODO(step2/embedder): chromadb 的默认 embedding(all-MiniLM-L6-v2)是英文模型,对中文经验
# 召回质量不佳。Step 2 建经验库时,应换成中文 embedding(传给 get_or_create_collection 的
# embedding_function=...)。当前先用默认(能用,短文本召回尚可)。
# 另:该模型 ~79MB,首次使用时下载(本机网络限速时会较慢)。

class ExperienceStore:
    def __init__(self, persist_dir: str, collection: str = "experience") -> None:
        self._client = chromadb.PersistentClient(path=persist_dir)
        self._col = self._client.get_or_create_collection(collection)
        self._seq = 0

    def add_experience(self, text: str, meta: dict | None = None) -> None:
        self._seq += 1
        self._col.add(ids=[f"exp{self._seq}"], documents=[text], metadatas=[meta or {}])

    def query_experience(self, query: str, k: int = 3) -> list[str]:
        if self._col.count() == 0:
            return []
        res = self._col.query(query_texts=[query], n_results=min(k, self._col.count()))
        return (res.get("documents") or [[]])[0]

    def get_all_experiences(self) -> list[str]:
        """返回向量库中所有经验文本（用于 LLM 全局判断重要度）。"""
        if self._col.count() == 0:
            return []
        res = self._col.get()
        return res.get("documents") or []

    def count(self) -> int:
        return self._col.count()
