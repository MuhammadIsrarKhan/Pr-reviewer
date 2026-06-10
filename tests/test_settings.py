import os

from pr_review_bot.settings import Settings


def test_default_model_uses_gemini_when_no_openai_key(monkeypatch) -> None:
    monkeypatch.setenv("GITHUB_TOKEN", "token")
    monkeypatch.setenv("GITHUB_REPOSITORY", "example/repo")
    monkeypatch.setenv("PR_NUMBER", "1")
    monkeypatch.setenv("GEMINI_API_KEY", "gemini-key")
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("CREWAI_MODEL", raising=False)

    settings = Settings.from_env()

    assert settings.model == "gemini/gemini-3.5-flash"


def test_explicit_gemini_model_is_normalized(monkeypatch) -> None:
    monkeypatch.setenv("GITHUB_TOKEN", "token")
    monkeypatch.setenv("GITHUB_REPOSITORY", "example/repo")
    monkeypatch.setenv("PR_NUMBER", "1")
    monkeypatch.setenv("GEMINI_API_KEY", "gemini-key")
    monkeypatch.setenv("CREWAI_MODEL", "gemini-3.5-flash")
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)

    settings = Settings.from_env()

    assert settings.model == "gemini/gemini-3.5-flash"
