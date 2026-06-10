from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, HttpUrl

Severity = Literal["critical", "high", "medium", "low", "info"]
Category = Literal[
    "bug",
    "security",
    "performance",
    "maintainability",
    "testing",
    "docs",
    "style",
    "architecture",
    "correctness",
]
Recommendation = Literal["approve", "comment", "request_changes"]
Risk = Literal["critical", "high", "medium", "low"]


class PRFile(BaseModel):
    filename: str
    status: str
    additions: int = 0
    deletions: int = 0
    changes: int = 0
    patch: str | None = None


class PRContext(BaseModel):
    repository: str
    number: int
    title: str
    body: str | None = None
    author: str
    base_branch: str
    head_branch: str
    head_sha: str
    html_url: HttpUrl | str
    files: list[PRFile]


class Finding(BaseModel):
    category: Category
    severity: Severity
    file_path: str = Field(..., description="Changed file path, or 'general' if not file-specific")
    line: int | None = Field(None, description="New-file line number when confidently known")
    title: str = Field(..., max_length=120)
    description: str = Field(..., max_length=900)
    suggestion: str = Field(..., max_length=1200)
    confidence: float = Field(..., ge=0, le=1)


class ReviewResult(BaseModel):
    summary: str = Field(..., max_length=1200)
    overall_risk: Risk
    merge_recommendation: Recommendation
    findings: list[Finding] = Field(default_factory=list, max_length=30)
    required_tests: list[str] = Field(default_factory=list, max_length=15)
    reviewer_notes: list[str] = Field(default_factory=list, max_length=15)
