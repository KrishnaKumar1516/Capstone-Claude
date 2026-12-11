# Requirements: Human-Gated Agentic SDLC for Local E-Commerce

## Status

Revised draft for human approval. The prior draft was approved with a Jira-related scope change; this version reflects that change and the subsequent decision to use the capstone specification, not KAN-6, as the story for this run.

## Story context

Build an Agentic SDLC workflow for the existing Local E-Commerce application. The workflow uses Copilot specialist agents coordinated by an orchestrator and requires explicit human approval or rejection at every SDLC phase.

- Story source: the capstone specification supplied in chat.
- Target application context: the existing local store at `http://127.0.0.1:8000/`.
- Jira issue `KAN-6` was checked but contains only the summary and description `Test`, with no acceptance criteria; it is not used as the story for this run.
- Delivery includes both Copilot-native repository customizations and a runnable Python state tracker.
- Copilot Chat runs the specialist agents and collects human approvals. The Python component records workflow state and approval decisions; it does not invoke Copilot or substitute for chat approval.
- Jira story intake is read-only and uses a configured Jira MCP connector. No such connector is currently available in this workspace.
- The PR phase should create a GitHub pull request after approval, once the project has a Git remote and the required GitHub authentication.

## Scope

### In scope

- Eight ordered phases: requirements, architecture, design review, implementation planning, implementation, code review, verification, and PR preparation/creation.
- One specialist Copilot agent per phase, coordinated by an SDLC Orchestrator.
- Copilot repository custom agents, a workflow prompt, artifact instructions, and an SDLC skill.
- Explicit human approve/reject gates after every phase.
- An additional pre-change and post-change human approval for each implementation task/module.
- A Python state tracker that persists phase/task status and recorded decisions, supports resuming, and refuses invalid state transitions.
- Required SDLC artifacts and structured review/verification/PR output.
- Read-only Jira issue intake through a configured MCP connector, with an explicit text-paste fallback when the connector is unavailable.
- PR creation only after all required gates pass and repository/auth prerequisites are available.

### Out of scope or not yet confirmed

- Direct REST API authentication to Jira/Confluence; the requested integration path is a configured read-only MCP connector, and no credentials may be requested or stored in chat.
- Parsing Word documents automatically; a supported input mechanism and parser requirements are not specified.
- The Python tracker invoking Copilot agents or using a Copilot SDK/API. The agreed boundary is that Copilot Chat runs agents and the tracker only records state.
- Automatic PR merge, push, deployment, or other production side effects.
- Changes to the e-commerce product behavior unrelated to the Agentic SDLC.

## Functional requirements

| ID | Requirement | Acceptance criteria |
| --- | --- | --- |
| FR-01 | The pipeline shall provide distinct specialist agents for requirements, architecture, design review, implementation planning, implementation, code review, verification, and PR work. | Each phase has a dedicated Copilot agent definition with a bounded role, inputs, outputs, and restrictions. |
| FR-02 | The SDLC Orchestrator shall control phase order and delegate to one specialist at a time. | The orchestrator follows the eight phases in sequence and will not start a phase whose prerequisites are not approved. |
| FR-03 | Requirements intake shall use the story supplied by the human and ask clarifying questions before finalizing requirements. | `requirements.md` documents functional/non-functional requirements, testable acceptance criteria, assumptions, out-of-scope items, and unresolved/`Not Found` information without inventing facts. |
| FR-04 | Each phase shall pause for an explicit human approve or reject decision. | Silence or implicit intent never counts as approval; rejection blocks downstream work, records the reason, and returns the phase for revision. |
| FR-05 | The implementation phase shall require approval for every planned task/module before editing and after reporting its result. | No unapproved task is edited; the orchestrator pauses between tasks until the post-change decision is explicit. |
| FR-06 | The architecture phase shall document components, responsibilities, data flow, technology choices, rationale, risks, and open decisions. | `architecture.md` is traceable to approved requirements and is presented for approval before design review. |
| FR-07 | The design review shall evaluate architecture risks and gaps before production code is written. | `design-review.md` contains evidence-based findings, severity, impact, recommended action, and agreed decisions; architecture changes require human agreement. |
| FR-08 | The planning phase shall produce a prioritized, dependency-ordered task list. | `impl-plan.md` gives task IDs, acceptance criteria, tests, dependencies, and explicit blockers. |
| FR-09 | The code review shall assess correctness, security, error handling, test coverage, clarity, duplication, and dependency safety. | Findings distinguish confirmed issues from suggestions and unknowns, with evidence; the reviewer does not modify code. |
| FR-10 | The verification phase shall run relevant unit/integration checks and assess required document quality. | `verification-report.md` records actual commands, results, failures, skipped checks, document-quality findings, and limitations; failures are not reported as passes. |
| FR-11 | PR preparation shall include all requested PR sections and a changelog entry. | The PR draft includes a 2–3 sentence summary, file-by-file changes, actual test evidence, known limitations/`Not Found` items, and a reviewer checklist. |
| FR-12 | The system shall create the GitHub PR only after explicit human approval and when repository and authentication prerequisites exist. | Without a configured Git remote or authentication, the PR phase reports a blocker and does not claim that a PR was created. It never merges automatically. |
| FR-13 | The Python state tracker shall persist and resume phase/task workflow state without running Copilot. | It records statuses and human decisions, resumes from saved state, and rejects transitions that skip prerequisite approvals. |
| FR-14 | The workflow shall maintain a durable approval ledger. | `sdlc-status.md` (or its tracker-backed equivalent) records phase state, artifact/evidence, decisions, rejection reasons, and implementation task gates. |
| FR-15 | The workflow shall accept a Jira issue key/URL through a configured read-only MCP connector, or accept story text supplied in chat. | When the connector is available, retrieve and attribute the issue summary, description, and available acceptance criteria. If the connector is missing, access is denied, or fields are empty, report the limitation and ask for story text; never claim unread content was retrieved. |

## Non-functional requirements

| ID | Requirement | Acceptance criteria |
| --- | --- | --- |
| NFR-01 | Human control and auditability | Every approval/rejection is explicit and recorded; the system never self-approves or silently advances. |
| NFR-02 | Security and privacy | Do not put secrets or private personal data in artifacts, logs, or PR text. Do not execute unapproved external side effects. |
| NFR-03 | Reliability | State survives process restart and invalid transitions fail clearly without changing the prior approved state. |
| NFR-04 | Maintainability | Phase responsibilities and outputs are clearly separated; the existing e-commerce service remains independent from workflow state tracking. |
| NFR-05 | Verifiability | State transitions and rejection/resume behavior have focused automated tests; phase artifacts are checked for required sections. |
| NFR-06 | Error transparency | Missing files, inaccessible story sources, unavailable Copilot/CLI integrations, test failures, and missing PR prerequisites are reported explicitly. |

## Approval and state model

Allowed phase states: `pending`, `in_progress`, `awaiting_approval`, `approved`, `rejected`.

- A phase is eligible only after its documented prerequisites are approved.
- A rejection blocks dependent phases until revisions are presented and explicitly approved.
- Implementation tasks require their own pre-change and post-change human decisions.
- The human decision in Copilot Chat is authoritative; Python state is a durable record and transition checker, not an approval substitute.
- Hooks may be added for deterministic checks if needed and supported by the selected Copilot host. They must not replace human approval.

## Dependencies and constraints

- The existing project includes `app.py`, `agent_runner.py`, and `requirements.txt`; the local store is reachable at `http://127.0.0.1:8000/`.
- The repository currently has no Git repository/remote configured in this workspace, so actual PR creation is blocked until that is addressed.
- The current workflow definitions live under `.github/agents/`, `.github/prompts/`, `.github/instructions/`, and `.github/skills/`.
- No Copilot CLI/API invocation mechanism is specified or installed as part of this project. The confirmed runtime boundary is Copilot Chat plus a Python state-only tracker.

## Open items

- Jira MCP connector availability and read permissions: **Not Found** in this workspace; Jira intake requires the connector to be configured and approved by the user.
- Confluence connector availability and authentication: **Not Found**.
- Word document parsing format and implementation: **Not Found**; do not claim automatic DOC/DOCX ingestion until agreed.
- Git remote/repository identity and GitHub authentication for PR creation: **Not Found**; actual PR creation remains blocked until configured.
- The exact UI/API boundary for the Python state tracker is left to architecture, provided it does not invoke Copilot or become the source of human approval.
