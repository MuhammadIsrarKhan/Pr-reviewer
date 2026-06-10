# CrewAI PR Reviewer

A production-ready first-pass GitHub Pull Request reviewer powered by CrewAI.

It fetches the PR diff, redacts common secrets, runs multiple specialized CrewAI agents, posts one sticky PR comment, and fails the GitHub Action when findings meet your configured severity gate.

## What it reviews

- Correctness and bug risk
- Security and privacy risk
- Maintainability and architecture impact
- Performance concerns
- Missing unit, integration, contract, migration, or e2e tests

## Architecture

```text
GitHub PR event
  -> GitHub Action
  -> pr-review-bot CLI
  -> GitHub API fetches PR metadata + changed files
  -> redaction + truncation
  -> CrewAI agents
      - Senior Code Reviewer
      - Application Security Reviewer
      - Test Strategy Reviewer
      - Lead Review Synthesizer
  -> Pydantic ReviewResult
  -> sticky PR comment
  -> exit 1 when severity gate is hit
```

## Quick setup

### 1. Copy the project into your repository

Place these files at the root of the repository you want reviewed.

### 2. Add GitHub secret

Repository Settings → Secrets and variables → Actions → New repository secret:

```text
OPENAI_API_KEY=your_openai_key
# or
GEMINI_API_KEY=your_gemini_key
```

`GEMINI_API_KEY` is supported as an alternative to `OPENAI_API_KEY`.

### 3. Enable the workflow

The included workflow is located at:

```text
.github/workflows/ai-pr-review.yml
```

It runs on internal pull requests only:

```yaml
if: ${{ !github.event.pull_request.draft && github.event.pull_request.head.repo.full_name == github.repository }}
```

This avoids exposing LLM secrets to forked PRs. Do not switch to `pull_request_target` unless you fully understand the security implications.

### 4. Open a PR

The bot will post or update a single sticky comment on the PR.

## Local development

Use Python 3.10–3.13 for local setup; the current `crewai` dependency is not compatible with Python 3.14.

```bash
python -m venv .venv
source .venv/bin/activate
make dev
cp .env.example .env
# edit .env
make dry-run
```

Required local environment:

```text
OPENAI_API_KEY or GEMINI_API_KEY
GITHUB_TOKEN
GITHUB_REPOSITORY=owner/repo
PR_NUMBER=123
```

If you are using `GEMINI_API_KEY`, also set `CREWAI_MODEL=gemini-3.5-flash` or let the bot default to a Gemini-compatible model when no model is specified.

## Configuration

| Variable | Default | Description |
|---|---:|---|
| `CREWAI_MODEL` | `gpt-4o-mini` | LLM model passed to CrewAI agents. If `GEMINI_API_KEY` is used and no model is provided, the bot defaults to a Gemini-compatible model. |
| `GEMINI_API_KEY` | none | Optional alternative API key; mapped to `GOOGLE_API_KEY` for Gemini provider auth |
| `FAIL_ON_SEVERITY` | `high` | Action fails on this severity or above |
| `MAX_PATCH_CHARS` | `120000` | Total diff budget sent to agents |
| `MAX_FILE_PATCH_CHARS` | `12000` | Per-file diff budget |
| `DRY_RUN` | `false` | Print markdown instead of commenting |

Severity order:

```text
critical > high > medium > low > info
```

## Production notes

- Keep the workflow on `pull_request` for private/internal PRs.
- For public fork PRs, run without secrets or use a separate reviewed deployment pattern.
- Make this workflow a required branch protection check if you want AI-discovered high/critical findings to block merges.
- Keep human review required; this bot is a first-pass reviewer.
- Tune the prompts in `src/pr_review_bot/crew.py` for your stack and internal standards.

## Commands

```bash
make dev
make lint
make test
make dry-run
```

## Docker

```bash
docker build -t crewai-pr-reviewer .
docker run --env-file .env crewai-pr-reviewer
```
