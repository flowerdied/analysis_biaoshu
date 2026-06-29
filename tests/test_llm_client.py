from bidagent.llm.client import FakeLLMClient
from bidagent.models import DimensionFinding

def test_fake_complete_uses_handler():
    client = FakeLLMClient()
    client.complete_handler = lambda prompt, tier: f"echo:{tier}"
    assert client.complete("hi", tier="tier2") == "echo:tier2"

def test_fake_extract_returns_handler_instance():
    client = FakeLLMClient()
    canned = DimensionFinding(dimension_id="D1", dimension_name="资质", category="资格", found=True, value="一级")
    client.extract_handler = lambda prompt, rm, tier: canned
    out = client.extract("prompt", DimensionFinding, tier="tier2")
    assert out.value == "一级"

def test_fake_records_calls():
    client = FakeLLMClient()
    client.complete_handler = lambda p, t: "x"
    client.complete("p", tier="tier1")
    assert client.complete_calls == [("p", "tier1")]

def test_fake_extract_raises_without_handler():
    import pytest
    from bidagent.models import DimensionFinding
    client = FakeLLMClient()
    with pytest.raises(RuntimeError, match="extract_handler"):
        client.extract("p", DimensionFinding, tier="tier3")
