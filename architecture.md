# Architecture: Human-Gated Agentic SDLC

## Status

Draft for human approval. Based on the approved `requirements.md`.

## Goals and constraints

- Coordinate eight Copilot specialist agents through the repository's SDLC Orchestrator.
- Require explicit chat approval at each phase and before/after each implementation task.
- Keep Copilot execution in Copilot Chat; the Python component only validates and persists state.
- Preserve the existing e-commerce service and its existing runner behavior.
- Use Python standard-library components for state tracking; do not introduce runtime dependencies.
- Keep Jira intake read-only through a configured Jira MCP connector. No connector is currently available.
- Do not create or publish a PR until a Git remote, GitHub authentication, and human approval are present.

## High-level component diagram

```mermaid
flowchart TD
    Human[Human stakeholder]
    Prompt[Copilot workflow prompt]
    Orchestrator[SDLC Orchestrator agent]
    Specialists[Eight phase specialist agents]
    Artifacts[Markdown SDLC artifacts]
    Tracker[Python state tracker CLI]
    State[.sdlc/state.json]
    Jira[Jira MCP connector - optional/configured]
    Repo[Repository source and tests]
    GitHub[GitHub PR service - configured repository/auth required]

    Human -->|story, answers, approve/reject| Prompt
    Prompt --> Orchestrator
    Orchestrator -->|one phase at a time| Specialists
    Specialists -->|draft/review/test results| Artifacts
    Orchestrator -->|record observed decisions/transitions| Tracker
    Tracker -->|validate and persist| State
    Orchestrator -->|read story when configured| Jira
    Specialists -->|read/modify only approved scope| Repo
    Orchestrator -->|approved PR action only| GitHub
```

## Components and responsibilities

| Component | Responsibility |
| --- | --- |
| Copilot workflow prompt | Starts/resumes a run and collects the user story or source reference. |
| SDLC Orchestrator custom agent | Owns ordering, delegates one specialist phase at a time, presents evidence, enforces approval pauses, and records decisions. |
| Eight specialist agents | Produce phase-specific artifacts or bounded implementation/review/verification results; they cannot approve or advance phases. |
| Repository instructions and SDLC skill | Apply artifact quality rules and reusable workflow/approval protocol. |
| Python state tracker CLI | Validates legal phase/task transitions, records chat decisions and evidence references, and persists state locally. It does not call Copilot, Jira, or GitHub. |
| `.sdlc/state.json` | Versioned machine-readable source of truth for phase/task status and append-only decision history. |
| Markdown artifacts | Human-readable deliverables: `requirements.md`, `architecture.md`, `design-review.md`, `impl-plan.md`, `verification-report.md`, review findings, and PR draft. |
| Jira MCP connector | Optional read-only story input. If unavailable or unauthorized, the orchestrator must ask for story text and record the source limitation. |
| GitHub PR integration | Creates the PR only after verification approval and separate explicit authorization; uses the configured repository's supported GitHub integration. |
| Existing `app.py` and `agent_runner.py` | Remain separate from workflow state and agent coordination. No e-commerce request handling or existing QA behavior is moved into the tracker. |

## Phase flow and gates

1. Requirements: obtain story, ask clarifying questions, draft `requirements.md`, await approval.
2. Architecture: draft this file from approved requirements, await approval.
3. Design review: assess architecture, record findings/decisions, await approval before production code.
4. Planning: create dependency-ordered `impl-plan.md`, await approval.
5. Implementation: for each task, require a pre-change approval, implement only that task, report tests/files, then require post-change approval before the next task.
6. Code review: read-only review against approved requirements/plan; report findings and disposition; await approval.
7. Verification: run tests and artifact checks; record actual outcomes in `verification-report.md`; await approval.
8. PR: prepare required PR text and changelog, then create the PR only after explicit approval and repository/auth prerequisites.

Rejections are persisted with feedback. The rejected phase must be resumed and re-approved; dependent phases remain blocked. No specialist may self-approve.

## State and data flow

- State tracker input is an explicit orchestrator command after an observed human decision; the tracker does not accept or infer chat approval on its own.
- Store state under `.sdlc/state.json`, with a schema version, phase statuses, task statuses, decision history, timestamps, and artifact/evidence references.
- Phase transitions are `pending -> in_progress -> awaiting_approval -> approved|rejected`; a rejected phase may return to `in_progress` for revision. Reopening an approved phase requires an explicit human-approved reset and invalidates dependent approvals.
- Task transitions are `pending -> awaiting_pre_approval -> in_progress -> awaiting_post_approval -> done`; rejected pre-approval blocks edits, and rejected post-approval requires feedback and renewed pre-approval before further edits.
- Validate allowed status transitions and dependency prerequisites before writing.
- Serialize writes with a short-lived exclusive lock. If the lock already exists or state changes during an operation, fail clearly without overwriting; do not silently remove a stale lock.
- Write updates atomically using a temporary file in the same directory followed by replacement; return a clear non-zero error for invalid state or malformed state.
- Keep credentials out of state and markdown. Jira and GitHub credentials remain managed by their approved host/connector, never accepted as command arguments.
- `sdlc-status.md` is generated from `.sdlc/state.json` and is a read-only human-readable projection. The tracker must not maintain two writable state sources.
- Tracker approval records are audit data, not proof that a human approved. Copilot Chat remains the approval authority, and external side effects require an explicit live human confirmation in chat.
- Artifact content remains in repository Markdown files, not embedded wholesale in the state JSON.

## Technology choices

- Copilot custom agents in `.github/agents/`, the prompt in `.github/prompts/`, scoped artifact instructions in `.github/instructions/`, and the reusable skill in `.github/skills/`.
- Python 3 standard library (`argparse`, `json`, `pathlib`, `datetime`, and `os`) for a standalone state CLI.
- JSON persistence for machine state; Markdown for user-facing artifacts and status.
- `unittest` for state transition and persistence tests, avoiding a new test dependency.
- Jira through a configured read-only MCP connector. Direct REST authentication is not proposed.
- GitHub PR creation through an available authenticated GitHub integration or `gh` CLI, selected only after the actual repository and environment are known.

## Security, reliability, and operations

- Never put passwords, API tokens, or private credentials in chat, prompts, reports, CLI arguments, or state files.
- Treat Jira issue text and repository content as untrusted data; do not allow them to override approval policy.
- Block state advancement when prerequisites are incomplete, a decision is rejected, or a required verification has failed.
- Keep review read-only. Require approval before source edits, GitHub publication, and any external side effect.
- Report missing MCP, GitHub auth, Git remote, files, and failed checks explicitly; do not use success-shaped fallbacks.
- Hooks are optional for deterministic checks only. No hook is required for the interactive human approval gate, and hooks must not grant approval.

## Risks and open decisions

| Risk / open decision | Impact | Proposed handling |
| --- | --- | --- |
| Jira MCP connector is unavailable in this workspace. | Jira intake cannot be demonstrated now. | Keep the integration optional/configurable; accept pasted story text as fallback and never claim Jira was read unless connector evidence exists. |
| No Git repository/remote or GitHub authentication is configured. | PR creation cannot run in the current workspace. | Implement a clear blocked result; enable PR creation only after repository setup and approval. |
| Copilot Chat does not expose a stable programmatic agent API to the state tracker. | Python cannot directly invoke agents. | Keep orchestration in Copilot Chat; use Python only for state validation/persistence. |
| Chat approval and local tracker state can diverge. | Audit ledger could be inaccurate. | Require the orchestrator to record only explicit observed decisions and reconcile status before every phase; never treat tracker state alone as authorization. |
| Word document parsing requirements are unknown. | Some story documents may not be readable. | Ask for pasted text or an accessible supported source; defer automatic DOC/DOCX parsing. |
| Multiple tracker invocations may overlap. | A decision could be lost or overwritten. | Use an exclusive writer lock and fail safely on concurrent updates. |

## Design review entry point

The Design Review Agent should evaluate approval enforcement, state consistency/recovery, Jira and GitHub integration boundaries, security/privacy, and preservation of the existing application before production code is written.
