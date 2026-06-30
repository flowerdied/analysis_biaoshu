from typing import Callable, Protocol, Type, TypeVar
from pydantic import BaseModel

T = TypeVar("T", bound=BaseModel)

class LLMClient(Protocol):
    def complete(self, prompt: str, tier: str = "tier2") -> str: ...
    def extract(self, prompt: str, response_model: Type[T], tier: str = "tier2") -> T: ...

class FakeLLMClient:
    """测试用:通过 handler 注入返回值。"""
    def __init__(self) -> None:
        self.complete_handler: Callable[[str, str], str] | None = None
        self.extract_handler: Callable[[str, Type[BaseModel], str], BaseModel] | None = None
        self.complete_calls: list[tuple[str, str]] = []
        self.extract_calls: list[tuple[str, type, str]] = []

    def complete(self, prompt: str, tier: str = "tier2") -> str:
        self.complete_calls.append((prompt, tier))
        return self.complete_handler(prompt, tier) if self.complete_handler else ""

    def extract(self, prompt: str, response_model: Type[T], tier: str = "tier2") -> T:
        self.extract_calls.append((prompt, response_model, tier))
        if self.extract_handler:
            return self.extract_handler(prompt, response_model, tier)  # type: ignore[return-value]
        raise RuntimeError(
            "FakeLLMClient.extract called without extract_handler set; "
            "assign client.extract_handler = <callable> before this call"
        )

class OpenAICompatibleClient:
    """生产用:OpenAI 兼容接口(默认对接 GLM/DeepSeek)。"""
    def __init__(self, model_map: dict[str, str], api_base: str, api_key: str) -> None:
        from openai import OpenAI
        import httpx
        import instructor
        self._model_map = model_map
        self._raw = OpenAI(
            base_url=api_base, api_key=api_key,
            timeout=httpx.Timeout(connect=15.0, read=120.0, write=30.0, pool=10.0),
            max_retries=2,
        )
        self._structured = instructor.from_openai(self._raw)

    def complete(self, prompt: str, tier: str = "tier2") -> str:
        resp = self._raw.chat.completions.create(
            model=self._model_map[tier],
            messages=[{"role": "user", "content": prompt}],
        )
        return resp.choices[0].message.content or ""

    def extract(self, prompt: str, response_model: Type[T], tier: str = "tier2") -> T:
        return self._structured.chat.completions.create(
            model=self._model_map[tier],
            response_model=response_model,
            messages=[{"role": "user", "content": prompt}],
        )
