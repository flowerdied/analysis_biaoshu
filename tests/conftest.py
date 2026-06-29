import pytest

@pytest.fixture
def fake_llm():
    from bidagent.llm.client import FakeLLMClient
    return FakeLLMClient()
