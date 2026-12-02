import pytest


@pytest.fixture(autouse=True)
def _no_paid_calls(monkeypatch):
    """Tests never reach a real AI provider, with or without an API key."""
    from kiezrausch.pipelines import llm

    def refuse():
        raise AssertionError(
            "A test tried to reach the real AI provider; fake llm.extract_structured."
        )

    monkeypatch.setattr(llm, "_get_client", refuse)
