from __future__ import annotations

import hashlib
import json
from collections import OrderedDict, deque
from dataclasses import dataclass
from typing import Iterable, Sequence, TypeVar


DEFAULT_MAX_CASE_EVALUATIONS = 200
QUICK_ITEM_LIMIT = 10

T = TypeVar("T")


@dataclass(frozen=True)
class EvaluationPlan:
    requested_items: int
    selected_items: int
    modes: int
    providers: int
    repeats: int
    case_evaluations: int
    selection_fingerprint: str

    @property
    def is_subset(self) -> bool:
        return self.selected_items < self.requested_items

    def as_dict(self) -> dict[str, object]:
        return {
            "requested_items": self.requested_items,
            "selected_items": self.selected_items,
            "modes": self.modes,
            "providers": self.providers,
            "repeats": self.repeats,
            "case_evaluations": self.case_evaluations,
            "is_subset": self.is_subset,
            "selection_fingerprint": self.selection_fingerprint,
        }


def balanced_subset(items: Sequence[T], max_items: int | None) -> list[T]:
    """Select a deterministic round-robin subset across item buckets.

    The function expects items to expose ``bucket``, ``suite_id``, and ``id``
    attributes. It deliberately preserves source order within each bucket so a
    quick screen remains reproducible without pretending to be a new holdout.
    """

    if max_items is None or max_items >= len(items):
        return list(items)
    if max_items < 1:
        raise ValueError("max_items must be at least 1")

    grouped: OrderedDict[str, deque[T]] = OrderedDict()
    for item in items:
        bucket = str(
            getattr(item, "bucket", None) or getattr(item, "suite_id", None) or "unbucketed"
        )
        grouped.setdefault(bucket, deque()).append(item)

    selected: list[T] = []
    active = deque(grouped.values())
    while active and len(selected) < max_items:
        group = active.popleft()
        selected.append(group.popleft())
        if group:
            active.append(group)
    return selected


def build_evaluation_plan(
    item_groups: Iterable[Sequence[T]],
    *,
    max_items: int | None,
    modes: int,
    providers: int = 1,
    repeats: int = 1,
) -> EvaluationPlan:
    groups = list(item_groups)
    requested = sum(len(group) for group in groups)
    selected_groups = [balanced_subset(group, max_items) for group in groups]
    selected = sum(len(group) for group in selected_groups)
    ids = [str(getattr(item, "id", "")) for group in selected_groups for item in group]
    fingerprint = hashlib.sha256(
        json.dumps(ids, separators=(",", ":"), ensure_ascii=True).encode("utf-8")
    ).hexdigest()
    return EvaluationPlan(
        requested_items=requested,
        selected_items=selected,
        modes=modes,
        providers=providers,
        repeats=repeats,
        case_evaluations=selected * modes * providers * repeats,
        selection_fingerprint=fingerprint,
    )


def enforce_case_budget(
    plan: EvaluationPlan,
    *,
    max_case_evaluations: int = DEFAULT_MAX_CASE_EVALUATIONS,
    allow_large_campaign: bool = False,
) -> None:
    if max_case_evaluations < 1:
        raise ValueError("max_case_evaluations must be at least 1")
    if plan.case_evaluations <= max_case_evaluations or allow_large_campaign:
        return
    raise ValueError(
        "Evaluation plan contains "
        f"{plan.case_evaluations} case evaluations, exceeding the default budget of "
        f"{max_case_evaluations}. Use a smaller --max-items screen first, or pass "
        "--allow-large-campaign only after the candidate has earned validation."
    )
