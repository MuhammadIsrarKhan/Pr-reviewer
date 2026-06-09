from pr_review_bot.models import Finding, PRContext, PRFile, ReviewResult
from pr_review_bot.renderer import render_markdown, should_fail


def test_should_fail_on_high_finding() -> None:
    review = ReviewResult(
        summary="Risky change",
        overall_risk="high",
        merge_recommendation="request_changes",
        findings=[
            Finding(
                category="bug",
                severity="high",
                file_path="src/app.py",
                line=10,
                title="Null path can crash",
                description="The new branch dereferences a nullable value.",
                suggestion="Guard the nullable value before use.",
                confidence=0.9,
            )
        ],
    )
    assert should_fail(review, "high") is True
    assert should_fail(review, "critical") is False


def test_render_markdown_contains_core_sections() -> None:
    context = PRContext(
        repository="acme/api",
        number=7,
        title="Add endpoint",
        author="dev",
        base_branch="main",
        head_branch="feature",
        head_sha="abc123",
        html_url="https://github.com/acme/api/pull/7",
        files=[PRFile(filename="src/app.py", status="modified", additions=3, deletions=1, changes=4, patch="")],
    )
    review = ReviewResult(
        summary="Looks safe overall.",
        overall_risk="low",
        merge_recommendation="approve",
    )
    md = render_markdown(review, context, "high")
    assert "CrewAI PR Review" in md
    assert "No material issues" in md
    assert "`1` files" in md
