from pr_review_bot.models import Finding, PRContext, PRFile, ReviewResult
from pr_review_bot.renderer import render_markdown, should_fail


def test_should_fail_with_medium_threshold() -> None:
    review = ReviewResult(
        summary="Needs attention",
        overall_risk="medium",
        merge_recommendation="comment",
        findings=[
            Finding(
                category="maintainability",
                severity="medium",
                file_path="src/app.py",
                line=42,
                title="Refactor repeated logic",
                description="This method duplicates logic found in two other locations.",
                suggestion="Extract the shared behavior into a helper function.",
                confidence=0.85,
            )
        ],
    )

    assert should_fail(review, "medium") is True
    assert should_fail(review, "high") is False


def test_render_markdown_includes_required_tests_and_reviewer_notes() -> None:
    context = PRContext(
        repository="example/repo",
        number=101,
        title="Improve PR review tests",
        author="ci-bot",
        base_branch="main",
        head_branch="test-branch",
        head_sha="deadbeef",
        html_url="https://github.com/example/repo/pull/101",
        files=[
            PRFile(filename="src/pr_review_bot/renderer.py", status="modified", additions=4, deletions=2, changes=6, patch="+1\n-1"),
        ],
    )
    review = ReviewResult(
        summary="The review output should show required tests and notes.",
        overall_risk="low",
        merge_recommendation="approve",
        findings=[],
        required_tests=["Add unit tests for markdown rendering", "Verify severity thresholds"],
        reviewer_notes=["This is a first-pass regression test.", "The PR should remain reviewable by humans."],
    )

    markdown = render_markdown(review, context, "high")

    assert "Required / Recommended Tests" in markdown
    assert "- Add unit tests for markdown rendering" in markdown
    assert "Reviewer Notes" in markdown
    assert "- This is a first-pass regression test." in markdown
    assert "No material issues found in the supplied diff." in markdown
