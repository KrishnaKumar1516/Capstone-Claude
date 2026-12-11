"""Persistent, human-audited state transitions for the Agentic SDLC."""

from __future__ import annotations

import json
import os
import tempfile
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Generator


SCHEMA_VERSION = 1
PHASES = (
    "requirements",
    "architecture",
    "design_review",
    "implementation_planning",
    "implementation",
    "code_review",
    "verification",
    "pr_preparation",
)
PHASE_PREREQUISITES = {
    "requirements": (),
    "architecture": ("requirements",),
    "design_review": ("architecture",),
    "implementation_planning": ("design_review",),
    "implementation": ("implementation_planning",),
    "code_review": ("implementation",),
    "verification": ("code_review",),
    "pr_preparation": ("verification",),
}
PHASE_ARTIFACTS = {
    "requirements": "requirements.md",
    "architecture": "architecture.md",
    "design_review": "design-review.md",
    "implementation_planning": "impl-plan.md",
    "implementation": None,
    "code_review": "review-findings.md",
    "verification": "verification-report.md",
    "pr_preparation": "PR draft and changelog entry",
}
PHASE_STATUSES = {
    "pending",
    "in_progress",
    "awaiting_approval",
    "approved",
    "rejected",
}
TASK_STATUSES = {
    "pending",
    "blocked",
    "awaiting_pre_approval",
    "in_progress",
    "awaiting_post_approval",
    "done",
    "rejected",
    "revision_required",
}

State = dict[str, Any]
StateMutation = Callable[[State], None]


class StateError(Exception):
    """Raised when persisted state is invalid or a transition is not allowed."""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _require_text(value: str, name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise StateError(f"{name} must be a non-empty string")
    return value.strip()


def _optional_text(value: str, name: str) -> str:
    if not isinstance(value, str):
        raise StateError(f"{name} must be a string")
    return value.strip()


def create_initial_state() -> State:
    """Create an in-memory state document with every phase pending."""
    now = _now()
    return {
        "schema_version": SCHEMA_VERSION,
        "phases": {
            phase: {
                "status": "pending",
                "artifact": PHASE_ARTIFACTS[phase],
                "evidence": None,
                "decision": None,
                "blocker": None,
                "updated_at": now,
            }
            for phase in PHASES
        },
        "tasks": {},
        "history": [],
    }


def validate_state(state: State) -> None:
    """Validate the structure and dependency invariants of a state document."""
    if not isinstance(state, dict) or state.get("schema_version") != SCHEMA_VERSION:
        raise StateError(f"state schema_version must be {SCHEMA_VERSION}")

    phases = state.get("phases")
    if not isinstance(phases, dict) or set(phases) != set(PHASES):
        raise StateError("state must contain exactly the eight defined phases")

    for phase in PHASES:
        entry = phases[phase]
        if not isinstance(entry, dict) or entry.get("status") not in PHASE_STATUSES:
            raise StateError(f"invalid state for phase {phase}")
        if entry["status"] in {
            "in_progress",
            "awaiting_approval",
            "approved",
            "rejected",
        }:
            for prerequisite in PHASE_PREREQUISITES[phase]:
                if phases[prerequisite]["status"] != "approved":
                    raise StateError(
                        f"phase {phase} requires approved prerequisite {prerequisite}"
                    )

    tasks = state.get("tasks")
    if not isinstance(tasks, dict):
        raise StateError("state tasks must be an object")
    for task_id, task in tasks.items():
        if not isinstance(task_id, str) or not isinstance(task, dict):
            raise StateError("each task must have a string ID and object state")
        if task.get("status") not in TASK_STATUSES:
            raise StateError(f"invalid state for task {task_id}")
        if task.get("phase") not in PHASES:
            raise StateError(f"task {task_id} has an unknown phase")
        dependencies = task.get("depends_on")
        if not isinstance(dependencies, list):
            raise StateError(f"task {task_id} dependencies must be a list")
        for dependency in dependencies:
            if dependency not in tasks:
                raise StateError(f"task {task_id} depends on unknown task {dependency}")
        if task["status"] in {
            "awaiting_pre_approval",
            "in_progress",
            "awaiting_post_approval",
            "done",
        }:
            if phases[task["phase"]]["status"] != "in_progress":
                raise StateError(
                    f"task {task_id} requires phase {task['phase']} to be in progress"
                )
            unfinished = [
                dependency
                for dependency in dependencies
                if tasks[dependency]["status"] != "done"
            ]
            if unfinished:
                raise StateError(
                    f"task {task_id} is blocked by unfinished dependencies: "
                    + ", ".join(unfinished)
                )

    history = state.get("history")
    if not isinstance(history, list) or any(not isinstance(item, dict) for item in history):
        raise StateError("state history must be a list of event objects")


def _append_event(
    state: State,
    *,
    event_type: str,
    actor: str,
    target: str,
    previous: str,
    current: str,
    note: str,
) -> None:
    state["history"].append(
        {
            "timestamp": _now(),
            "type": event_type,
            "actor": _require_text(actor, "actor"),
            "target": target,
            "from": previous,
            "to": current,
            "note": note.strip(),
        }
    )


def start_phase(state: State, phase: str, actor: str) -> None:
    actor = _require_text(actor, "actor")
    if phase not in PHASES:
        raise StateError(f"unknown phase: {phase}")
    entry = state["phases"][phase]
    previous = entry["status"]
    if previous not in {"pending", "rejected"}:
        raise StateError(f"phase {phase} cannot start from {previous}")
    for prerequisite in PHASE_PREREQUISITES[phase]:
        if state["phases"][prerequisite]["status"] != "approved":
            raise StateError(
                f"phase {phase} is blocked until {prerequisite} is approved"
            )
    entry.update(status="in_progress", decision=None, blocker=None, updated_at=_now())
    _append_event(
        state,
        event_type="phase_started",
        actor=actor,
        target=phase,
        previous=previous,
        current="in_progress",
        note="",
    )


def submit_phase(state: State, phase: str, actor: str, evidence: str = "") -> None:
    actor = _require_text(actor, "actor")
    evidence = _optional_text(evidence, "evidence")
    if phase not in PHASES:
        raise StateError(f"unknown phase: {phase}")
    entry = state["phases"][phase]
    if entry["status"] != "in_progress":
        raise StateError(f"phase {phase} is not in progress")
    entry.update(status="awaiting_approval", updated_at=_now())
    if evidence:
        entry["evidence"] = evidence
    _append_event(
        state,
        event_type="phase_submitted",
        actor=actor,
        target=phase,
        previous="in_progress",
        current="awaiting_approval",
        note=evidence,
    )


def decide_phase(
    state: State, phase: str, approved: bool, actor: str, note: str = ""
) -> None:
    actor = _require_text(actor, "actor")
    note = _optional_text(note, "note")
    if phase not in PHASES:
        raise StateError(f"unknown phase: {phase}")
    if not isinstance(approved, bool):
        raise StateError("approved must be a boolean")
    entry = state["phases"][phase]
    if entry["status"] != "awaiting_approval":
        raise StateError(f"phase {phase} is not awaiting approval")
    decision = "approved" if approved else "rejected"
    entry.update(
        status=decision,
        decision={"approved": approved, "actor": _require_text(actor, "actor"), "note": note.strip()},
        blocker=None if approved else note.strip() or "Human rejected this phase",
        updated_at=_now(),
    )
    _append_event(
        state,
        event_type="phase_decision",
        actor=actor,
        target=phase,
        previous="awaiting_approval",
        current=decision,
        note=note,
    )


def _phase_descendants(phase: str) -> set[str]:
    affected = {phase}
    changed = True
    while changed:
        changed = False
        for candidate, prerequisites in PHASE_PREREQUISITES.items():
            if candidate not in affected and any(item in affected for item in prerequisites):
                affected.add(candidate)
                changed = True
    return affected


def reset_phase(
    state: State,
    phase: str,
    actor: str,
    note: str,
    approved_in_chat: bool,
) -> None:
    actor = _require_text(actor, "actor")
    if phase not in PHASES:
        raise StateError(f"unknown phase: {phase}")
    if approved_in_chat is not True:
        raise StateError("reset requires explicit human approval recorded in chat")
    if state["phases"][phase]["status"] != "approved":
        raise StateError(f"only an approved phase can be reset: {phase}")
    reason = _require_text(note, "reset reason")
    affected = _phase_descendants(phase)
    for affected_phase in PHASES:
        if affected_phase not in affected:
            continue
        entry = state["phases"][affected_phase]
        previous = entry["status"]
        entry.update(
            status="pending",
            decision=None,
            blocker=None,
            updated_at=_now(),
        )
        _append_event(
            state,
            event_type="phase_reset",
            actor=actor,
            target=affected_phase,
            previous=previous,
            current="pending",
            note=reason,
        )
    for task_id, task in state["tasks"].items():
        if task["phase"] in affected and task["status"] != "pending":
            previous = task["status"]
            task.update(status="pending", blocker=None, updated_at=_now())
            _append_event(
                state,
                event_type="task_reset",
                actor=actor,
                target=task_id,
                previous=previous,
                current="pending",
                note=reason,
            )


def register_task(
    state: State,
    task_id: str,
    title: str,
    actor: str,
    depends_on: tuple[str, ...] = (),
    blocker: str = "",
) -> None:
    task_id = _require_text(task_id, "task_id")
    title = _require_text(title, "title")
    actor = _require_text(actor, "actor")
    blocker = _optional_text(blocker, "blocker")
    if task_id in state["tasks"]:
        raise StateError(f"task already exists: {task_id}")
    if state["phases"]["implementation"]["status"] != "in_progress":
        raise StateError("implementation phase must be in progress to register tasks")
    unknown = [dependency for dependency in depends_on if dependency not in state["tasks"]]
    if unknown:
        raise StateError("unknown task dependencies: " + ", ".join(unknown))
    task_status = "blocked" if blocker.strip() else "pending"
    state["tasks"][task_id] = {
        "phase": "implementation",
        "title": title,
        "depends_on": list(depends_on),
        "status": task_status,
        "blocker": blocker.strip() or None,
        "updated_at": _now(),
    }
    _append_event(
        state,
        event_type="task_registered",
        actor=actor,
        target=task_id,
        previous="",
        current=task_status,
        note=blocker,
    )


def request_task_approval(
    state: State, task_id: str, actor: str, resolution: str = ""
) -> None:
    actor = _require_text(actor, "actor")
    resolution = _optional_text(resolution, "resolution")
    task = state["tasks"].get(task_id)
    if task is None:
        raise StateError(f"unknown task: {task_id}")
    if task["status"] not in {"pending", "blocked", "rejected", "revision_required"}:
        raise StateError(f"task {task_id} cannot request approval from {task['status']}")
    if task.get("blocker"):
        if not resolution:
            raise StateError(
                f"task {task_id} needs a resolution for its blocker: {task['blocker']}"
            )
    unfinished = [
        dependency
        for dependency in task["depends_on"]
        if state["tasks"][dependency]["status"] != "done"
    ]
    if unfinished:
        raise StateError(
            f"task {task_id} is blocked by unfinished dependencies: "
            + ", ".join(unfinished)
        )
    previous = task["status"]
    task.update(
        status="awaiting_pre_approval",
        blocker=None,
        updated_at=_now(),
    )
    _append_event(
        state,
        event_type="task_pre_approval_requested",
        actor=actor,
        target=task_id,
        previous=previous,
        current="awaiting_pre_approval",
        note=resolution,
    )


def decide_task(
    state: State, task_id: str, approved: bool, actor: str, note: str = ""
) -> None:
    actor = _require_text(actor, "actor")
    note = _optional_text(note, "note")
    task = state["tasks"].get(task_id)
    if task is None:
        raise StateError(f"unknown task: {task_id}")
    if not isinstance(approved, bool):
        raise StateError("approved must be a boolean")
    previous = task["status"]
    if previous == "awaiting_pre_approval":
        current = "in_progress" if approved else "rejected"
    elif previous == "awaiting_post_approval":
        current = "done" if approved else "revision_required"
    else:
        raise StateError(f"task {task_id} is not awaiting approval")
    task.update(
        status=current,
        blocker=None if approved else note.strip() or "Human rejected this task",
        updated_at=_now(),
    )
    _append_event(
        state,
        event_type="task_decision",
        actor=actor,
        target=task_id,
        previous=previous,
        current=current,
        note=note,
    )


def submit_task(state: State, task_id: str, actor: str, evidence: str = "") -> None:
    actor = _require_text(actor, "actor")
    evidence = _optional_text(evidence, "evidence")
    task = state["tasks"].get(task_id)
    if task is None:
        raise StateError(f"unknown task: {task_id}")
    if task["status"] != "in_progress":
        raise StateError(f"task {task_id} is not in progress")
    task.update(status="awaiting_post_approval", updated_at=_now())
    _append_event(
        state,
        event_type="task_submitted",
        actor=actor,
        target=task_id,
        previous="in_progress",
        current="awaiting_post_approval",
        note=evidence,
    )


@contextmanager
def _exclusive_lock(state_path: Path) -> Generator[None, None, None]:
    state_path.parent.mkdir(parents=True, exist_ok=True)
    lock_path = state_path.with_suffix(state_path.suffix + ".lock")
    try:
        descriptor = os.open(lock_path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError as exc:
        raise StateError(f"state is locked by another operation: {lock_path}") from exc
    os.close(descriptor)
    try:
        yield
    finally:
        try:
            lock_path.unlink()
        except FileNotFoundError:
            pass


def _write_atomic(path: Path, state: State) -> None:
    temporary_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=path.parent,
            prefix=path.name + ".",
            suffix=".tmp",
            delete=False,
        ) as temporary_file:
            temporary_path = Path(temporary_file.name)
            json.dump(state, temporary_file, indent=2, ensure_ascii=False)
            temporary_file.write("\n")
            temporary_file.flush()
            os.fsync(temporary_file.fileno())
        os.replace(temporary_path, path)
        temporary_path = None
    finally:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)


def initialize_state(path: str | Path) -> State:
    state_path = Path(path)
    with _exclusive_lock(state_path):
        if state_path.exists():
            raise StateError(f"state file already exists: {state_path}")
        state = create_initial_state()
        validate_state(state)
        _write_atomic(state_path, state)
    return state


def load_state(path: str | Path) -> State:
    state_path = Path(path)
    try:
        with state_path.open("r", encoding="utf-8") as state_file:
            state = json.load(state_file)
    except FileNotFoundError as exc:
        raise StateError(f"state file does not exist: {state_path}") from exc
    except json.JSONDecodeError as exc:
        raise StateError(f"state file contains invalid JSON: {state_path}") from exc
    validate_state(state)
    return state


def update_state(path: str | Path, mutation: StateMutation) -> State:
    """Apply one mutation under an exclusive lock and persist it atomically."""
    state_path = Path(path)
    with _exclusive_lock(state_path):
        state = load_state(state_path)
        mutation(state)
        validate_state(state)
        _write_atomic(state_path, state)
    return state


def start_phase_in_file(path: str | Path, phase: str, actor: str) -> State:
    return update_state(path, lambda state: start_phase(state, phase, actor))


def submit_phase_in_file(
    path: str | Path, phase: str, actor: str, evidence: str = ""
) -> State:
    return update_state(path, lambda state: submit_phase(state, phase, actor, evidence))


def decide_phase_in_file(
    path: str | Path, phase: str, approved: bool, actor: str, note: str = ""
) -> State:
    return update_state(
        path, lambda state: decide_phase(state, phase, approved, actor, note)
    )


def reset_phase_in_file(
    path: str | Path,
    phase: str,
    actor: str,
    note: str,
    approved_in_chat: bool,
) -> State:
    return update_state(
        path,
        lambda state: reset_phase(state, phase, actor, note, approved_in_chat),
    )
