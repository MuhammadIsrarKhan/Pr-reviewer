from __future__ import annotations

from typing import Any

import requests
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from pr_review_bot.models import PRContext, PRFile
from pr_review_bot.redaction import redact
from pr_review_bot.settings import Settings

COMMENT_MARKER = "<!-- crewai-pr-reviewer -->"


class GitHubApiError(RuntimeError):
    pass


class GitHubClient:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.base_url = "https://api.github.com"
        self.session = requests.Session()
        self.session.headers.update(
            {
                "Accept": "application/vnd.github+json",
                "Authorization": f"Bearer {settings.github_token}",
                "X-GitHub-Api-Version": "2022-11-28",
                "User-Agent": "crewai-pr-reviewer/0.1.0",
            }
        )

    @retry(
        reraise=True,
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=1, max=8),
        retry=retry_if_exception_type((requests.RequestException, GitHubApiError)),
    )
    def _request(self, method: str, path: str, **kwargs: Any) -> Any:
        url = f"{self.base_url}{path}"
        response = self.session.request(method, url, timeout=30, **kwargs)
        if response.status_code >= 400:
            raise GitHubApiError(f"GitHub API {method} {path} failed: {response.status_code} {response.text}")
        if response.status_code == 204:
            return None
        return response.json()

    def get_pull_request(self) -> dict[str, Any]:
        return self._request("GET", f"/repos/{self.settings.repository}/pulls/{self.settings.pr_number}")

    def list_pull_request_files(self) -> list[dict[str, Any]]:
        files: list[dict[str, Any]] = []
        page = 1
        while True:
            chunk = self._request(
                "GET",
                f"/repos/{self.settings.repository}/pulls/{self.settings.pr_number}/files",
                params={"per_page": 100, "page": page},
            )
            files.extend(chunk)
            if len(chunk) < 100:
                return files
            page += 1

    def build_context(self) -> PRContext:
        pr = self.get_pull_request()
        raw_files = self.list_pull_request_files()

        remaining_budget = self.settings.max_patch_chars
        files: list[PRFile] = []
        for raw in raw_files:
            patch = redact(raw.get("patch") or "")
            if len(patch) > self.settings.max_file_patch_chars:
                patch = patch[: self.settings.max_file_patch_chars] + "\n...[truncated file diff]"
            if remaining_budget <= 0:
                patch = "[omitted: diff budget exceeded]"
            elif len(patch) > remaining_budget:
                patch = patch[:remaining_budget] + "\n...[truncated total diff]"
                remaining_budget = 0
            else:
                remaining_budget -= len(patch)

            files.append(
                PRFile(
                    filename=raw["filename"],
                    status=raw.get("status", "modified"),
                    additions=raw.get("additions", 0),
                    deletions=raw.get("deletions", 0),
                    changes=raw.get("changes", 0),
                    patch=patch,
                )
            )

        return PRContext(
            repository=self.settings.repository,
            number=self.settings.pr_number,
            title=pr.get("title", ""),
            body=redact(pr.get("body") or ""),
            author=pr.get("user", {}).get("login", "unknown"),
            base_branch=pr.get("base", {}).get("ref", "unknown"),
            head_branch=pr.get("head", {}).get("ref", "unknown"),
            head_sha=pr.get("head", {}).get("sha", ""),
            html_url=pr.get("html_url", ""),
            files=files,
        )

    def _find_existing_review_comment_id(self) -> int | None:
        page = 1
        while True:
            comments = self._request(
                "GET",
                f"/repos/{self.settings.repository}/issues/{self.settings.pr_number}/comments",
                params={"per_page": 100, "page": page},
            )
            for comment in comments:
                if COMMENT_MARKER in (comment.get("body") or ""):
                    return int(comment["id"])
            if len(comments) < 100:
                return None
            page += 1

    def upsert_comment(self, markdown: str) -> None:
        body = f"{COMMENT_MARKER}\n{markdown}"
        existing_id = self._find_existing_review_comment_id()
        if existing_id:
            self._request("PATCH", f"/repos/{self.settings.repository}/issues/comments/{existing_id}", json={"body": body})
        else:
            self._request(
                "POST",
                f"/repos/{self.settings.repository}/issues/{self.settings.pr_number}/comments",
                json={"body": body},
            )
