# Implementation Plan

## Status

Draft for human approval. Based on approved `requirements.md`, the reviewed `architecture.md`, and approved findings in `design-review.md`.

## Task order

| ID | Priority | Task | Dependencies | Acceptance criteria / tests | Status |
| --- | --- | --- | --- | --- | --- |
| T-01 | P0 | Implement the versioned Python state model and transition engine. | None | Initialize all eight phases; validate phase/task transitions and dependencies; record decision events; reject invalid/corrupt state without losing prior state. | Ready after plan approval |
| T-02 | P0 | Add state-tracker CLI operations and Markdown status projection. | T-01 | Support initialize, inspect, phase transition/decision, task pre/post approval, and status rendering; `.sdlc/state.json` is the only writable state source; generated `sdlc-status.md` reflects it. | Blocked by T-01 |
| T-03 | P0 | Add focused automated tests for state, transitions, persistence, and concurrency failure. | T-01, T-02 | Test normal sequential progress, missing prerequisite, rejection/retry, approved-phase reset invalidation, pre/post task approval, malformed JSON, restart persistence, atomic writes, and lock contention using `unittest`. | Blocked by T-01 and T-02 |
| T-04 | P1 | Align Copilot agents, prompt, skill, and instructions with the tracker and Jira source contract. | T-02 | Orchestrator records only explicit chat decisions through the tracker; requirements agent uses a configured read-only Jira MCP issue source when available and falls back to supplied text; no secrets are requested or persisted. Validate required agent/prompt/artifact references. | Blocked by T-02 |
| T-05 | P1 | Configure and validate read-only Jira MCP story intake. | T-04 | Given an authorized connector and issue key/URL, retrieve and attribute summary, description, and available acceptance criteria; report missing access/fields and request text fallback. Do not write to Jira. | **Blocked: Jira MCP connector/configuration unavailable** |
| T-06 | P1 | Configure GitHub PR creation prerequisites and validate the approved PR flow. | T-02, T-03, T-04 | Create a PR only after verification approval and separate explicit human approval; include the required description sections and changelog; never merge. | **Blocked: no Git repository/remote or GitHub authentication configured** |

## Dependency order

1. T-01 state model and transition engine.
2. T-02 CLI and generated status view.
3. T-03 focused tracker tests.
4. T-04 Copilot configuration alignment.
5. T-05 Jira connector validation once its blocker is resolved.
6. T-06 GitHub PR validation once repository/auth prerequisites are resolved.

T-05 and T-06 are independent of each other after T-04/T-03, but both depend on their external setup. Neither may be reported as complete while its prerequisite is missing.

## Implementation approval protocol

- After this plan is approved, request explicit human approval for each task before editing.
- After completing each task, report its files and actual test outcomes, then request post-change approval before starting another task.
- A rejected task remains blocked until feedback is addressed and the human re-approves the next edit.
- Do not commit, push, publish a PR, or merge during implementation.

## Out of scope

- Changes to the store's product APIs or existing QA/security runner behavior.
- Direct Jira REST credentials or writes.
- Automatic production deployment or automatic PR merge.
