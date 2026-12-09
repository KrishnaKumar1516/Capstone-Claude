---
name: agentic-sdlc
description: Coordinate an eight-phase software delivery lifecycle with specialist Copilot agents and explicit human approval gates.
---

# Agentic SDLC skill

Use this workflow when the human asks to take a user story from intake through PR preparation.

## Required artifacts

| Phase | Artifact |
| --- | --- |
| Requirements | `requirements.md` |
| Architecture | `architecture.md` |
| Design review | `design-review.md` and, when human-approved corrections are made, updated `architecture.md` |
| Implementation planning | `impl-plan.md` |
| Implementation | Approved code and focused tests |
| Code review | Findings with evidence and disposition |
| Verification | `verification-report.md` |
| PR preparation | PR description and changelog entry |

## Approval protocol

Track all eight phases in `sdlc-status.md`. Use only `pending`, `in_progress`, `awaiting_approval`, `approved`, or `rejected` as phase statuses. Record the artifact, human decision, and rejection reason where applicable.

At the end of every phase, present its outputs and blockers, then wait for the human's explicit `approve <phase>` or `reject <phase>: <reason>`. A rejection blocks downstream phases; incorporate feedback through the same specialist and ask again. Never infer consent. During implementation, require approval before each task/module is edited and after reporting its result before moving to the next task.

## Operational rules

- Invoke one phase specialist at a time through the orchestrator. Specialists must not advance phases or self-approve.
- Ask for story clarifications and wait for answers before finalizing requirements.
- Keep review read-only. Report actual test commands and results; disclose failures and skipped checks.
- Do not invent source documents, test evidence, approval records, CI links, or dependency/security findings.
- Draft PR content only after verification approval. Creating/publishing a PR and merging are separate actions requiring explicit human authorization; never merge automatically.
- Hooks may run deterministic checks if the host supports and configures them. A hook is not human approval and cannot unblock a phase.
