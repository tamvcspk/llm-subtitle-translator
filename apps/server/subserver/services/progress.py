"""Where each episode the admin asked for has got to (FR-24.1, docs/design/P23-EPISODE-PAGE.md).

One row per (episode, language), made of the jobs and the ``preparations`` row that already exist: no table, no job of
its own, no model call and no subtitle file read. The answer is codes and numbers; the console says it in words.

A request is either "review first" (``get_ready → find_voices → review → translate → watch``) or "translate now"
(``find_voices → translate → watch``). ``find_voices`` is drawn only when there is a ``speakers`` job.
"""

from __future__ import annotations

import re
import time
from collections.abc import Callable
from typing import Any

from ..adapters.store import Store
from ..adapters.telemetry import NULL as NULL_TELEMETRY
from ..domain.ports import Telemetry
from ..domain.translation import redact
from ..jobs.jobs import (
    CANCELLED, DONE, EXTRACT, FAILED, MEDIA, OPEN_STATES, PUBLISH, RUNNING, SKIPPED, SPEAKERS, SUGGEST, WAITING,
)
from ..jobs.queue import JobQueue

GET_READY, FIND_VOICES, REVIEW, TRANSLATE, WATCH = "get_ready", "find_voices", "review", "translate", "watch"
TODO, ACTIVE, HELD, NEEDS_YOU, STEP_FAILED, STEP_DONE = "todo", "active", "waiting", "needs_you", "failed", "done"
GROUPS = ("needs_you", "working", "waiting", "finished")
FINISHED_SECONDS = 24 * 3600
MAX_ROWS = 100
PERCENT = re.compile(r"(\d{1,3})%")

Job = dict[str, Any]


class ProgressService:
    def __init__(
        self,
        store: Store,
        queue: JobQueue,
        *,
        settings_source: Callable[[], dict[str, Any]],
        telemetry: Telemetry | None = None,
        clock: Callable[[], float] = time.time,
    ) -> None:
        self.store = store
        self.queue = queue
        self._settings = settings_source
        self.telemetry: Telemetry = telemetry or NULL_TELEMETRY
        self._clock = clock

    # -- asking ------------------------------------------------------------------------------------------------------------------
    def all(self) -> dict[str, Any]:
        """``GET /api/progress``: every episode with something open, waiting for the admin, failed or just finished."""
        rows = self._rows()
        counts = {group: sum(1 for row in rows if row["group"] == group) for group in GROUPS}
        rows.sort(key=lambda row: (GROUPS.index(row["group"]), -row["asked_at"]))
        return {"counts": counts, "rows": rows[:MAX_ROWS]}

    def of_unit(self, unit_id: int, lang: str) -> dict[str, Any]:
        """``GET /api/units/{id}/progress``: the row of one episode and language, None when there is nothing to say."""
        self._unit(unit_id)
        return {"row": next(iter(self._rows(only=(unit_id, lang))), None)}

    def stop(self, unit_id: int, lang: str) -> dict[str, Any]:
        """``POST /api/units/{id}/stop``: stop everything asked for this episode and language, and forget its review. A job
        another request still needs goes on."""
        self._unit(unit_id)
        rows = self._rows(only=(unit_id, lang))
        mine = [job_id for row in rows for job_id in row["job_ids"]]
        needed = self._needed_elsewhere(unit_id, lang)
        stopped = sum(1 for job_id in mine if job_id not in needed and self.queue.stop(job_id))
        self.store.delete_preparation(unit_id, lang)
        self.telemetry.event(
            "progress.stopped", unit_id=unit_id, reason="the admin stopped everything asked for this episode", jobs=stopped,
        )
        return {"ok": True, "stopped": stopped}

    def _unit(self, unit_id: int) -> None:
        if self.store.get_unit(unit_id) is None:
            raise LookupError(f"no episode {unit_id}")

    def _needed_elsewhere(self, unit_id: int, lang: str) -> set[str]:
        """The jobs another open request waits for: another review's chain, and the voices and preview another language of
        this episode shares."""
        others = [p for p in self.store.preparations() if (p.unit_id, p.lang) != (unit_id, lang)]
        live = {(row["unit_id"], row["lang"]): row for row in self._rows() if (row["unit_id"], row["lang"]) != (unit_id, lang)}
        needed = {job_id for p in others if (p.unit_id, p.lang) in live for job_id in p.job_ids}
        for (other_unit, _), row in live.items():
            if other_unit == unit_id:
                needed.update(row["job_ids"])
        return needed

    # -- making the rows ------------------------------------------------------------------------------------------------------------
    def _rows(self, only: tuple[int, str] | None = None) -> list[dict[str, Any]]:
        cutoff = self._clock() - FINISHED_SECONDS
        preparations = {(p.unit_id, p.lang): p for p in self.store.preparations()}
        if only is None:
            units = {unit_id for unit_id, _ in preparations} | self.queue.jobs.units_with_translation_work(cutoff)
        else:
            units = {only[0]}
        publishes: dict[tuple[int, str], list[Job]] = {}
        cpu: dict[int, list[Job]] = {}
        for job in self.queue.jobs.of_units(units, (PUBLISH, SPEAKERS, MEDIA)):
            if job["kind"] == PUBLISH:
                publishes.setdefault((job["_unit_id"], job["_lang"]), []).append(job)
            else:
                cpu.setdefault(job["_unit_id"], []).append(job)
        keys = [only] if only else [k for k in dict.fromkeys([*preparations, *publishes]) if k[0] in units]
        chains = self.queue.jobs.by_ids(i for k in keys if k in preparations for i in preparations[k].job_ids)
        versions = self.store.current_for_units(units)
        names = self.queue.unit_names(units)
        rows = []
        for key in keys:
            row = self._row(key, preparations.get(key), publishes.get(key, []), cpu.get(key[0], []), chains, versions.get(key), cutoff)
            if row is not None:
                row["title"], row["label"] = names.get(key[0], ("", ""))
                rows.append(row)
        return rows

    def _row(self, key, preparation, publishes, cpu, chains, version, cutoff) -> dict[str, Any] | None:
        live = [job for job in publishes if job["state"] != CANCELLED]
        publish = live[-1] if live else None
        reviewing = in_review_flow = False
        if preparation is not None:
            after = [job for job in live if float(job["created_at"]) >= preparation.started_at]
            # The version check covers a translation whose job row the clean-up has since removed.
            reviewing = not after and not (version is not None and version[1] >= preparation.started_at)
            in_review_flow = reviewing or bool(after and after[0] is publish)
        if reviewing:
            publish = None
        elif publish is None or publish["state"] == SKIPPED:
            return None
        elif publish["state"] == DONE and float(publish["_finished_at"] or 0) < cutoff:
            return None

        chain = [chains[i] for i in preparation.job_ids if i in chains] if in_review_flow else []
        if in_review_flow:
            voices = [job for job in chain if job["kind"] == SPEAKERS]
        else:
            voices = _since(cpu, SPEAKERS, publish)[-1:]
        preview = _since(cpu, MEDIA, publish)[-1:] if publish is not None and publish["state"] == DONE else []

        steps: list[tuple[str, str]] = []
        if in_review_flow:
            steps.append((GET_READY, _state_of([j for j in chain if j["kind"] in (MEDIA, EXTRACT, SUGGEST)])))
        if voices:
            steps.append((FIND_VOICES, _state_of(voices)))
        chain_open = [job for job in chain if job["state"] in OPEN_STATES]
        if in_review_flow:
            steps.append((REVIEW, STEP_DONE if not reviewing else TODO if chain_open else NEEDS_YOU))
        steps.append((TRANSLATE, TODO if publish is None else _state_of([publish])))
        watch = TODO
        if publish is not None and publish["state"] == DONE:
            watch = _state_of(preview)
        steps.append((WATCH, watch))

        current = [*chain, *voices, *preview] if reviewing else [*([publish] if publish else []), *voices, *preview]
        current = list({job["job_id"]: job for job in current}.values())  # the voices of a review are also in its chain
        open_jobs = [job for job in current if job["state"] in OPEN_STATES]
        running = [job for job in open_jobs if job["state"] == RUNNING]
        if reviewing:
            group = "working" if running else "waiting" if open_jobs else "needs_you"
        elif publish["state"] == FAILED:
            group = "needs_you"
        else:
            group = "working" if running else "waiting" if open_jobs else "finished"

        waiting = next((job for job in reversed(open_jobs) if job["state"] == WAITING), None)
        if publish is not None and publish["state"] == WAITING:
            waiting = publish
        counted = publish if publish is not None and publish["state"] in (RUNNING, WAITING) else None
        failed = next((job for job in [publish, *chain, *voices] if job is not None and job["state"] == FAILED), None)
        percent = next((int(m[1]) for job in running if job is not publish and (m := PERCENT.search(str(job.get("stage") or "")))), None)
        done = publish is not None and publish["state"] == DONE
        settings = self._settings()
        return {
            "unit_id": key[0], "lang": key[1], "title": "", "label": "", "group": group,
            "steps": [{"id": step, "state": state} for step, state in steps],
            "stage": next((step for step, state in steps if state != STEP_DONE), WATCH),
            "progress_done": _number(counted, "progress_done"), "progress_total": _number(counted, "progress_total"),
            "percent": percent,
            "stopping": any(job.get("cancel_requested") for job in running),
            "wait_reason": str(waiting.get("wait_reason") or "") if waiting else "",
            "retry_at": float(waiting["retry_at"]) if waiting and waiting.get("retry_at") else None,
            "missing_units": [str(m) for m in (waiting or {}).get("missing_units") or []],
            "error": redact(str(failed.get("error") or ""), settings)[-300:] if failed else "",
            "version": version[0] if version and done else None,
            "asked_at": float(preparation.started_at if in_review_flow else publish["created_at"]),
            "finished_at": float(publish["_finished_at"]) if done and publish["_finished_at"] else None,
            "job_ids": [str(job["job_id"]) for job in current if job["state"] in (*OPEN_STATES, FAILED)],
        }


def _since(jobs: list[Job], kind: str, publish: Job | None) -> list[Job]:
    """The jobs of a kind that belong to this translation: still open, or made after it was asked for."""
    return [
        job for job in jobs
        if job["kind"] == kind and publish is not None
        and (job["state"] in OPEN_STATES or float(job["created_at"]) >= float(publish["created_at"]))
    ]


def _state_of(jobs: list[Job]) -> str:
    states = {job["state"] for job in jobs}
    if RUNNING in states:
        return ACTIVE
    if states & set(OPEN_STATES):
        return HELD
    return STEP_FAILED if FAILED in states else STEP_DONE


def _number(job: Job | None, name: str) -> int | None:
    value = job.get(name) if job else None
    return int(value) if isinstance(value, (int, float)) else None
