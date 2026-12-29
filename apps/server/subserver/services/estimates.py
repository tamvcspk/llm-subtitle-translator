"""What an action that spends model calls would cost, said before it runs (FR-15.5, UX 6.4).

One ``Estimator`` serves every button that opens the Estimate/Confirm box: a bulk request (``JobRequests``), Retry,
a variant and a retranslation of a range. It only reads: the cues it is given, the day's calls already spent, the quota
pause and how long a call has taken lately. It never calls a model and never writes.
"""
from __future__ import annotations

import time
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from typing import Any

from subcore import srt
from subcore.translate.planner import plan_parts

from ..domain import queue_policy as policy
from ..domain.config import PROVIDER_OPENAI_COMPAT, model_for_task, provider_name
from ..jobs.queue import JobQueue
from ..adapters.store import Store
from .media import MediaService
from .speakers import SpeakerService

GEMINI_MAX_OUTPUT_TOKENS = 65_536


@dataclass(frozen=True)
class Estimate:
    """What the planned jobs would cost. ``calls`` is the model calls to translate (a repair or a split adds a few
    more); ``extract_calls`` is the story-fact reads they would run first, on ``extract_model`` (shown apart: they are
    not translation); ``calls_left_today`` is what ``max_calls_per_day`` still allows (None: no cap); ``paused_until`` is when a
    spent quota ends (None: not paused); ``minutes``/``finish_at`` are None until a call has been timed."""

    jobs: int = 0
    cues: int = 0
    calls: int = 0
    calls_left_today: int | None = None
    paused_until: float | None = None
    minutes: float | None = None
    finish_at: float | None = None
    extract_calls: int = 0
    extract_model: str = ""
    # The calls that condense the old story summaries (P19c, FR-5.8): memory work like the reads, on ``summarize_model``.
    summarize_calls: int = 0
    summarize_model: str = ""
    # The model the main group of ``calls`` runs on (P19a): the translating model, or the judge's for a judge job.
    # Empty when there are no such calls.
    model: str = ""
    # Detect speakers (P21a, FR-22.4): the episodes that have no speaker track and would run the engine first, and the minutes of
    # CPU that takes. No model call, and not part of ``minutes`` (which is the calls). 0 when the feature is off or not ready.
    speaker_episodes: int = 0
    speaker_minutes: float | None = None
    # Review media (P22b, FR-23.3): the episodes that would get it after their translation (``media_prep`` = ``on_translate``),
    # and about how long the CPU lane is busy with them. No model call, not part of ``minutes``.
    media_episodes: int = 0
    media_minutes: float | None = None
    # Suggestions from the facts, asked for by "Review first" (P22d): an upper bound of calls on ``suggest_model``.
    suggest_calls: int = 0
    suggest_model: str = ""


class Estimator:
    def __init__(
        self, store: Store, queue: JobQueue, settings_source: Callable[[], dict[str, Any]], *,
        clock: Callable[[], float] = time.time,
    ) -> None:
        self.store = store
        self.queue = queue
        self._settings = settings_source
        self._clock = clock
        self.speakers: SpeakerService | None = None  # set by the composition root; None: the box has no speaker line
        self.media: MediaService | None = None  # likewise for the review media line

    def max_output_tokens(self) -> int:
        settings = self._settings()
        if provider_name(settings) == PROVIDER_OPENAI_COMPAT:
            return max(256, int(settings.get("llm_max_output_tokens") or 8_192))
        return GEMINI_MAX_OUTPUT_TOKENS

    def calls_for(self, cues: list[srt.Cue], ordinals: list[int] | None = None) -> int:
        """Model calls to translate these cues (or only the 1-based ``ordinals`` of them): the planner's parts."""
        wanted = ordinals if ordinals is not None else list(range(1, len(cues) + 1))
        return max(1, len(plan_parts(cues, wanted, self.max_output_tokens())))

    def of(
        self, jobs: int, cues: int, calls: int, extract_calls: int = 0, summarize_calls: int = 0, *, model: str | None = None,
        speaker_items: Iterable[tuple[int | None, str, str]] | None = None, suggest_calls: int = 0, media_asked: bool = False,
    ) -> Estimate:
        """``extract_calls`` are the story-fact reads the jobs would run first (P15g) and ``summarize_calls`` the calls
        that condense old story summaries (P19c); they take time like any call. ``model`` is what the ``calls`` run on
        (default: the translating model; a judge job passes the judge's). ``speaker_items`` are the ``(unit id, source subtitle,
        media file)`` of the episodes the jobs translate: those with no speaker track, and those with no review media, are
        counted with the CPU time they take."""
        now = self._clock()
        settings = self._settings()
        cap = int(settings.get("max_calls_per_day") or 0)
        left = None
        if cap > 0:
            used = self.store.calls_since(policy.next_utc_midnight(now) - 86_400)
            left = max(0, cap - used)
        average = self.store.average_call_seconds()
        total = calls + extract_calls + summarize_calls + suggest_calls
        minutes = total * average / 60.0 if average is not None and total else None
        paused = self.queue.quota_pause_until()
        items = list(speaker_items) if speaker_items is not None else None
        plan = self.speakers.plan(items) if self.speakers is not None and items is not None else None
        prepare = self.media.plan(items, asked=media_asked) if self.media is not None and items is not None else None
        finish = None
        if minutes is not None:
            finish = max(now, paused or 0.0) + minutes * 60.0
        return Estimate(
            jobs=jobs, cues=cues, calls=calls, calls_left_today=left, paused_until=paused,
            minutes=round(minutes, 1) if minutes is not None else None, finish_at=finish,
            extract_calls=extract_calls, extract_model=model_for_task(settings, "extract") if extract_calls else "",
            summarize_calls=summarize_calls,
            summarize_model=model_for_task(settings, "summarize") if summarize_calls else "",
            model=(model if model is not None else model_for_task(settings, "translate")) if calls else "",
            speaker_episodes=plan.episodes if plan else 0,
            speaker_minutes=round(plan.seconds / 60.0, 1) if plan and plan.episodes else None,
            media_episodes=prepare.episodes if prepare else 0,
            media_minutes=round(prepare.seconds / 60.0, 1) if prepare and prepare.episodes else None,
            suggest_calls=suggest_calls,
            suggest_model=model_for_task(settings, "suggest") if suggest_calls else "",
        )
