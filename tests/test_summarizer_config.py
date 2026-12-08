from arxivscribe.llm.summarizer import Summarizer


def test_local_summaries_without_hosted_credentials(monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("HUGGINGFACE_API_KEY", raising=False)
    local = Summarizer.from_config({"llm": {"provider": "ollama", "model": "local-fixture"}})
    assert local.provider_name == "ollama"
    assert local.provider.model == "local-fixture"


def test_hosted_provider_uses_its_own_key(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "openai-fixture")
    monkeypatch.delenv("HUGGINGFACE_API_KEY", raising=False)
    settings = {"llm": {"provider": "huggingface"}}
    assert Summarizer.from_config(settings) is None
    monkeypatch.setenv("HUGGINGFACE_API_KEY", "huggingface-fixture")
    assert Summarizer.from_config(settings).provider.api_key == "huggingface-fixture"
    assert Summarizer.from_config({}).provider.api_key == "openai-fixture"
