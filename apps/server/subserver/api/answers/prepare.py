"""Answers of the "Review first, then translate" routes (FR-23.5)."""
from __future__ import annotations

from typing import Literal

from . import Answer
from .common import Estimate, PlannedRow


class PrepareEstimate(Answer):
    estimate_only: Literal[True]
    estimate: Estimate
    planned_total: int
    planned: list[PlannedRow]
    skipped_total: int
    skipped_by_reason: dict[str, int]


class PrepareStarted(Answer):
    ok: bool
    unit_ids: list[int]
    planned_total: int
    planned: list[PlannedRow]
    skipped_total: int
    skipped_by_reason: dict[str, int]


class PairLine(Answer):
    n: int
    name: str
    start: float
    end: float
    timecode: str
    text: str


class Address(Answer):
    a_to_b: str
    """How ``a`` addresses ``b``."""
    b_to_a: str


class SuggestedAddress(Address):
    id: int


class AddressPair(Answer):
    a: str
    b: str
    lines: int
    """How often one answers the other in this episode."""
    samples: list[PairLine]
    rule: Address | None
    suggestion: SuggestedAddress | None


class NewName(Answer):
    id: int
    kind: str
    title: str
    detail: str


class PrepareView(Answer):
    state: Literal["none", "preparing", "ready"]
    step: str
    voices: bool
    """A speaker track exists, so there is a Voices page."""
    jobs_open: int
    waiting: str
    failed: list[str]
    item_id: int | None
    """The catalog item to ask the translation of."""
    pairs: list[AddressPair]
    names: list[NewName]
