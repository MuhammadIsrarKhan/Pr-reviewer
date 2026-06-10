from __future__ import annotations

import json
import re

from crewai import Agent, Crew, Process, Task
from pydantic import ValidationError

from pr_review_bot.models import PRContext, ReviewResult
from pr_review_bot.settings import Settings


def _context_json(context: PRContext) -> str:
    return json.dumps(context.model_dump(mode="json"), indent=2, ensure_ascii=False)


def _agent(role: str, goal: str, backstory: str, model: str) -> Agent:
    return Agent(
        role=role,
        goal=goal,
        backstory=backstory,
        llm=model,
        verbose=False,
        allow_delegation=False,
        max_iter=2,
        respect_context_window=True,
    )


def _extract_json_from_text(raw: str) -> str:
    raw = raw.strip()
    match = re.search(r"```(?:json)?\s*\n(.*?)\n```", raw, re.DOTALL)
    if match:
        return match.group(1).strip()
    return raw


def run_review(context: PRContext, settings: Settings) -> ReviewResult:
    pr_payload = _context_json(context)

    code_reviewer = _agent(
        role="Senior Code Reviewer",
        goal="Find correctness, maintainability, performance, and architecture issues in the PR diff.",
        backstory=(
            "You are a pragmatic staff engineer. You review only changed code, avoid nitpicks, "
            "and prioritize issues that can cause bugs, outages, data loss, or long-term maintenance cost."
        ),
        model=settings.model,
    )
    security_reviewer = _agent(
        role="Application Security Reviewer",
        goal="Identify security, privacy, authentication, authorization, injection, and secret-handling risks.",
        backstory=(
            "You are an AppSec engineer. You focus on exploitable risks, unsafe defaults, "
            "credential leakage, access-control gaps, and dependency or configuration hazards."
        ),
        model=settings.model,
    )
    test_reviewer = _agent(
        role="Test Strategy Reviewer",
        goal="Determine missing tests and risky untested paths introduced by the PR.",
        backstory=(
            "You are a test architect. You recommend precise unit, integration, contract, "
            "migration, and e2e tests that prove the changed behavior is safe."
        ),
        model=settings.model,
    )
    lead_reviewer = _agent(
        role="Lead Review Synthesizer",
        goal="Merge reviewer feedback into a concise, structured pull request review result.",
        backstory=(
            "You are the final human-quality reviewer. You remove duplicates, downgrade speculation, "
            "and produce actionable findings with severity, file path, optional line, and concrete fixes."
        ),
        model=settings.model,
    )

    base_instruction = f"""
Review this GitHub pull request context. Only use the supplied PR title, body, and diff patches.
Do not invent repository code that is not present. Prefer no finding over a speculative finding.
Changed files may be truncated; call that out in reviewer notes when relevant.

PR_CONTEXT_JSON:
{pr_payload}
"""

    code_task = Task(
        description=base_instruction + "\nReturn the highest-signal code quality findings only.",
        expected_output="A concise markdown list of actionable code quality findings with file paths and severity.",
        agent=code_reviewer,
    )
    security_task = Task(
        description=base_instruction + "\nReturn exploitable or compliance-relevant security findings only.",
        expected_output="A concise markdown list of actionable security findings with file paths and severity.",
        agent=security_reviewer,
    )
    test_task = Task(
        description=base_instruction + "\nReturn missing tests and risky untested scenarios only.",
        expected_output="A concise markdown list of required or recommended tests.",
        agent=test_reviewer,
    )
    synth_task = Task(
        description=(
            base_instruction
            + """
Synthesize the prior outputs into a ReviewResult JSON object.
Rules:
- Use severity critical/high only for issues that should block merge.
- Use medium/low/info for improvements, missing tests, or non-blocking concerns.
- Each finding must include category, severity, file_path, line when confidently known, title,
  description, suggestion, and confidence.
- Use one of these categories only: bug, security, performance, maintainability, testing, docs, style, architecture, correctness.
- Keep max 12 findings. Avoid style-only nitpicks unless they hide a bug.
- merge_recommendation must be request_changes for critical/high findings, comment for medium/low,
  approve only when there are no material findings.
"""
        ),
        expected_output="A valid ReviewResult JSON object matching the Pydantic schema exactly.",
        agent=lead_reviewer,
        context=[code_task, security_task, test_task],
    )

    crew = Crew(
        agents=[code_reviewer, security_reviewer, test_reviewer, lead_reviewer],
        tasks=[code_task, security_task, test_task, synth_task],
        process=Process.sequential,
        verbose=False,
        memory=False,
        cache=True,
        output_log_file="logs/crewai-pr-review.json",
    )

    result = crew.kickoff()
    if getattr(result, "pydantic", None):
        return result.pydantic
    if getattr(synth_task.output, "pydantic", None):
        return synth_task.output.pydantic
    if getattr(result, "json_dict", None):
        return ReviewResult.model_validate(result.json_dict)

    raw = str(result)
    raw_json = _extract_json_from_text(raw)
    try:
        return ReviewResult.model_validate_json(raw_json)
    except ValidationError as exc:
        raise RuntimeError(f"CrewAI returned an invalid ReviewResult: {exc}\nRaw output:\n{raw[:4000]}") from exc
