# Design Review

## Status

Review complete and approved. The human approved all four proposed architecture clarifications. No production code was reviewed or changed in this phase.

## Review scope

Reviewed the approved `requirements.md` and proposed `architecture.md` for requirement traceability, phase gates, state integrity, integration boundaries, security/privacy, reliability, and impact on the existing store.

## Findings

| ID | Severity | Finding and evidence | Impact | Recommendation |
| --- | --- | --- | --- | --- |
| DR-01 | Medium | The architecture makes `.sdlc/state.json` the machine source of truth, but says `sdlc-status.md` may be rendered from **or kept consistent with** it. | Two writable representations can diverge and show different approval states. | Make the tracker generate `sdlc-status.md` from JSON; treat the Markdown file as a read-only projection. |
| DR-02 | Medium | Legal transition and dependency validation is required, but the architecture does not specify the complete transition model, especially how rejected phases are retried or approved phases are reopened. | Different tracker commands or concurrent sessions could skip a gate or silently reset prior approvals. | Define explicit transitions: `pending -> in_progress -> awaiting_approval -> approved|rejected`; `rejected -> in_progress` only for revision; reopening an approved phase requires an explicit human-approved reset and invalidates dependent approvals. |
| DR-03 | Medium | The tracker records an orchestrator-supplied approval; it cannot independently authenticate that a human actually sent the chat decision. | A tracker record alone is not cryptographic or access-control proof of human approval. | Treat Copilot Chat as the approval authority and tracker data as an audit record only. Keep explicit chat pauses; never use the JSON state by itself to authorize external side effects. |
| DR-04 | Low | Atomic replacement is specified, but simultaneous tracker invocations are not addressed. | Concurrent writers could overwrite a recent approval or lose a decision-history entry. | Enforce a single-writer operation (for example, a short-lived lock) or detect concurrent state changes and fail without overwriting. |
| DR-05 | Low | Jira and GitHub prerequisites are unavailable in the current workspace. | Jira intake and actual PR creation cannot be demonstrated until approved connectors/repository setup are available. | Preserve explicit fallback/blocker behavior; do not include credentials in code or state. |

## Positive observations

- The phase order and per-task implementation approvals are clear.
- The state tracker is separated from Copilot execution and the existing e-commerce service.
- Jira is read-only, and story text remains a fallback when a connector is unavailable.
- PR creation and other external effects require approval and configured prerequisites; automatic merge is excluded.
- Secrets are excluded from artifacts and tracker arguments.

## Proposed design decisions

1. Generate `sdlc-status.md` from `.sdlc/state.json`; JSON remains the sole writable source of truth.
2. Document and enforce the explicit phase/task transition and retry rules in DR-02.
3. State clearly that tracker approval records are audit data, not proof or a replacement for the human's chat approval.
4. Serialize tracker writes or fail safely on concurrent updates.

The four recommendations were explicitly approved in chat and have been applied to `architecture.md`.

## Disposition

Human disposition: design review approved; all four proposed design decisions accepted. There are no findings that require production code to be written before the design is clarified.
