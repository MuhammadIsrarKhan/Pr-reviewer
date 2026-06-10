from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    github_token: str
    repository: str
    pr_number: int
    model: str = "gpt-4o-mini"
    max_patch_chars: int = 120_000
    max_file_patch_chars: int = 12_000
    fail_on_severity: str = "high"
    dry_run: bool = False

    @staticmethod
    def from_env() -> "Settings":
        token = os.getenv("GITHUB_TOKEN")
        repo = os.getenv("GITHUB_REPOSITORY")
        pr_number = os.getenv("PR_NUMBER") or os.getenv("GITHUB_PR_NUMBER")
        if not token:
            raise RuntimeError("Missing GITHUB_TOKEN")
        if not repo:
            raise RuntimeError("Missing GITHUB_REPOSITORY, expected 'owner/repo'")
        if not pr_number:
            raise RuntimeError("Missing PR_NUMBER")

        raw_model = os.getenv("CREWAI_MODEL", "").strip()
        if raw_model:
            model = raw_model
        elif os.getenv("GEMINI_API_KEY") and not os.getenv("OPENAI_API_KEY"):
            model = "gemini-3.5-flash"
        else:
            model = "gpt-4o-mini"

        if (
            model
            and "/" not in model
            and any(model.startswith(prefix) for prefix in ("gemini-", "gemma-", "learnlm-"))
        ):
            model = f"gemini/{model}"

        return Settings(
            github_token=token,
            repository=repo,
            pr_number=int(pr_number),
            model=model,
            max_patch_chars=int(os.getenv("MAX_PATCH_CHARS", "120000")),
            max_file_patch_chars=int(os.getenv("MAX_FILE_PATCH_CHARS", "12000")),
            fail_on_severity=os.getenv("FAIL_ON_SEVERITY", "high").lower(),
            dry_run=os.getenv("DRY_RUN", "false").lower() == "true",
        )
