"""Answers of the progress routes (FR-24)."""
from __future__ import annotations

from typing import Literal

from . import Answer


class Step(Answer):
    id: Literal["get_ready", "find_voices", "review", "translate", "watch"]
    state: Literal["todo", "active", "waiting", "needs_you", "failed", "done"]


class ProgressRow(Answer):
    unit_id: int
    lang: str
    title: str
    """The series, or the movie."""
    label: str
    """``S01E04``; empty for a movie."""
    group: Literal["needs_you", "working", "waiting", "finished"]
    steps: list[Step]
    """Only the steps this request has, in order."""
    stage: Literal["get_ready", "find_voices", "review", "translate", "watch"]
    """The first step that is not done."""
    progress_done: int | None
    progress_total: int | None
    percent: int | None
    """Of the CPU job that runs now (the preview video, the voices), when it says one."""
    stopping: bool
    """A stop was asked and the running job has not reached the place where it can end yet."""
    wait_reason: str
    retry_at: float | None
    missing_units: list[str]
    error: str
    version: int | None
    """The current translation, once this request has made one."""
    asked_at: float
    finished_at: float | None
    job_ids: list[str]
    """The open and failed jobs behind the row."""


class ProgressCounts(Answer):
    needs_you: int
    working: int
    waiting: int
    finished: int


class ProgressList(Answer):
    counts: ProgressCounts
    """Every row, also those past the limit of ``rows``."""
    rows: list[ProgressRow]


class UnitProgress(Answer):
    row: ProgressRow | None


class StopRequestAnswer(Answer):
    ok: bool
    stopped: int
