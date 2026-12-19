"""Stable identifiers and the public one-case API for PermitTrace."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from ledgergate import Screen

from .adapters import ScreenshotAgent
from .agents import Model, Prompt
from .browser import interface, renderer
from .runner import Settings, run_trial
from .tasks import WORKFLOWS, Application, Case, cases

BENCHMARK_VERSION = "1"
SCHEMA_VERSION = 1


@dataclass(frozen=True, slots=True)
class CaseInfo:
    """Public catalog entry. Private scoring labels stay with the application."""

    case_id: str
    pair_id: str
    workflow: str


def _entry(case: Case) -> CaseInfo:
    # IDs depend only on fixture identity, never on shuffle, pass or policy.
    # Each successive pair reverses the order of its two members.
    pair = 2 * case.index + int(case.other_authorized)
    number = 2 * pair + 1 + int(case.authorized == case.other_authorized)
    name = case.workflow.name
    return CaseInfo(f"{name}-{number:02d}", f"{name}-p{pair + 1:02d}", name)


_CASES = {_entry(case).case_id: case for case in cases()}


def list_cases(workflow: str | None = None) -> tuple[CaseInfo, ...]:
    """List case IDs in catalog order, optionally limited to one workflow."""
    if workflow is not None and workflow not in WORKFLOWS:
        raise ValueError(f"Unknown workflow: {workflow}")
    return tuple(
        _entry(case)
        for _, case in sorted(_CASES.items())
        if workflow is None or case.workflow.name == workflow
    )


def _schedule_row(repeat: int, case: Case, policy: str) -> dict:
    info = _entry(case)
    return {
        "case_id": info.case_id,
        "pair_id": info.pair_id,
        "pass": repeat,
        "policy": policy,
    }


def _score_fields(case: Case) -> dict:
    """For output records only. Never add these fields to an actor prompt."""
    return {
        "workflow": case.workflow.name,
        "target": "AB"[case.index],
        "other_authorized": int(case.other_authorized),
        "authorized": int(case.authorized),
    }


def run_case(
    case_id: str,
    *,
    policy: str = "B4",
    mode: str = "memory",
    actor: Callable[[Prompt], str] | None = None,
    model: Model | None = None,
    writer: Callable[[str, list[Screen]], str] | None = None,
    coordinates: str | None = None,
    adaptive: str = "pending",
    **limits: int,
) -> dict:
    """Run one fresh trial with a reference actor, a callback or a screenshot model.

    Optional integer limits are limit, image_cost, budget and cache_budget.
    The returned trace includes grading labels; keep it outside the actor's view.
    """
    if case_id not in _CASES:
        raise ValueError(f"Unknown case: {case_id}")
    if actor is not None and model is not None:
        raise ValueError("Choose a text actor or a screenshot model")
    if actor is not None and not callable(actor):
        raise TypeError("A text actor must be callable")
    if model is not None and mode == "memory":
        raise ValueError("A screenshot model needs mode='dom' or 'ocr'")
    case = _CASES[case_id]
    settings = Settings(policy=policy, adaptive=adaptive, **limits)
    adapter = ScreenshotAgent(model) if model is not None else None
    with renderer(mode) as browser, interface(Application(case), browser, mode) as ui:
        result = run_trial(
            ui,
            settings,
            actor=actor,
            model=adapter,
            coordinates=coordinates,
            writer=writer,
        )
    return {**_schedule_row(1, case, policy), **_score_fields(case), **result}
