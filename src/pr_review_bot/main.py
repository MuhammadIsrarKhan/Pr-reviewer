from __future__ import annotations

import os
import sys
import traceback

from dotenv import load_dotenv

from pr_review_bot.crew import run_review
from pr_review_bot.github_client import GitHubClient
from pr_review_bot.models import ReviewResult
from pr_review_bot.renderer import render_markdown, should_fail
from pr_review_bot.settings import Settings


def _failure_comment(error: BaseException) -> str:
    return "\n".join(
        [
            "## 🤖 CrewAI PR Review",
            "",
            "❌ The automated review failed before producing a valid result.",
            "",
            "### Error",
            "```text",
            f"{type(error).__name__}: {error}",
            "```",
            "",
            "Check the GitHub Action logs for stack trace and environment/configuration issues.",
        ]
    )


def _sync_api_keys() -> None:
    gemini_key = os.getenv("GEMINI_API_KEY")
    if gemini_key:
        os.environ["GEMINI_API_KEY"] = gemini_key
        os.environ["GOOGLE_API_KEY"] = gemini_key


def main() -> int:
    load_dotenv()
    _sync_api_keys()
    os.makedirs("logs", exist_ok=True)
    settings = Settings.from_env()
    client = GitHubClient(settings)

    try:
        context = client.build_context()
        review: ReviewResult = run_review(context, settings)
        markdown = render_markdown(review, context, settings.fail_on_severity)

        if settings.dry_run:
            print(markdown)
        else:
            client.upsert_comment(markdown)

        if should_fail(review, settings.fail_on_severity):
            print(f"Blocking findings found at or above severity: {settings.fail_on_severity}")
            return 1
        print("No blocking findings found.")
        return 0
    except Exception as exc:  # noqa: BLE001 - top-level CLI should catch and report all failures
        traceback.print_exc()
        if not settings.dry_run:
            try:
                client.upsert_comment(_failure_comment(exc))
            except Exception:
                traceback.print_exc()
        return 2


if __name__ == "__main__":
    sys.exit(main())
