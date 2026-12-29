""""Review first, then translate" (FR-23.5, UX 6.10.3): get an episode ready to be reviewed, and say what there is to decide.

Asking makes the chain ``media → speakers → extract → suggest`` and **no translation job**: nothing waits for the admin. The
translation is asked for afterwards through the ordinary Estimate box, and it reads the track and the facts stored here.
A ``preparations`` row only remembers what was asked and which page the admin is on. The pages are:

* ``voices``: the voice match of the Speakers tab (``services.enrollment``);
* ``address``: the pairs who answer each other, with no address rule or with a change waiting;
* ``names``: the terms and characters this episode brought to the inbox;
* ``translate``.

Decisions go where they always go (``SuggestionService``, ``speaker_names``). Nothing here calls a model.
"""

from __future__ import annotations

import re
import time
from collections.abc import Callable
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from subcore import srt

from ..adapters.store import Store
from ..adapters.telemetry import NULL as NULL_TELEMETRY
from ..domain import media as review_media, queue_policy as policy
from ..domain.ports import KIND_EPISODE, KIND_MOVIE, SUGGESTION_PENDING, Telemetry, Unit
from ..jobs.jobs import FAILED, FILL, OPEN_STATES, PUBLISH, SUGGEST_CALLS, WAITING
from ..jobs.queue import JobQueue
from .job_requests import JobRequests, PlannedJob, Selection
from .library import Library
from .media import MediaService
from .memory import unit_label
from .proposals import FactsProposer
from .speakers import SpeakerService
from .suggestions import SuggestionService
from .versions import sha256_bytes

STEPS = ("voices", "address", "names", "translate")
NONE, PREPARING, READY = "none", "preparing", "ready"
MAX_PAIRS = 5  # with the voices and the new names this keeps an episode under ten decisions (criterion 30h)
GAP_MS = 3000  # a line that follows later than this is not an answer
ANONYMOUS = re.compile(r"^S\d+$")


@dataclass(frozen=True)
class _Episode:
    """One (episode or movie, language) a request prepares."""

    unit: Unit
    lang: str
    video_path: str
    bazarr_id: str
    series_bazarr_id: str
    is_episode: bool


class PrepareService:
    def __init__(
        self,
        store: Store,
        library: Library,
        queue: JobQueue,
        requests: JobRequests,
        speakers: SpeakerService,
        media: MediaService,
        suggestions: SuggestionService,
        proposer: FactsProposer,
        *,
        settings_source: Callable[[], dict[str, Any]],
        telemetry: Telemetry | None = None,
        clock: Callable[[], float] = time.time,
    ) -> None:
        self.store = store
        self.library = library
        self.queue = queue
        self.requests = requests
        self.speakers = speakers
        self.media = media
        self.suggestions = suggestions
        self.proposer = proposer
        self._settings = settings_source
        self.telemetry: Telemetry = telemetry or NULL_TELEMETRY
        self._clock = clock

    # -- asking --------------------------------------------------------------------------------------------------------------
    def request(self, body: dict[str, Any]) -> dict[str, Any]:
        """``POST /api/prepare``: the selection of a translation request. ``estimate_only`` says what it would ask and makes
        nothing, not even the units it looked at."""
        selection = Selection.from_body(body)
        plan = self.requests.plan(selection, str(body.get("mode") or FILL))
        rows = list({(job.item_id, job.lang): job for job in plan.planned}.values())
        counts: dict[str, int] = {}
        for job in plan.skipped:
            counts[job.reason] = counts.get(job.reason, 0) + 1
        answer: dict[str, Any] = {
            "planned_total": len(rows), "planned": [{"title": j.title, "lang": j.lang, "cues": j.cues, "calls": 0} for j in rows[:200]],
            "skipped_total": len(plan.skipped), "skipped_by_reason": counts,
        }
        if body.get("estimate_only") is True:
            return {"estimate_only": True, "estimate": asdict(self._estimate(rows)), **answer}
        units = [self._start(job) for job in rows]
        if rows:
            self.telemetry.event(
                "prepare.requested", reason=f"the admin asked to review {len(rows)} item(s) before they are translated",
                jobs=len(rows),
            )
        return {"ok": True, "unit_ids": [u for u in dict.fromkeys(units) if u is not None], **answer}

    def _estimate(self, rows: list[PlannedJob]):
        extract: dict[int, Unit] = {}
        series_of: set[tuple[Any, str]] = set()
        for series, units, asked in self.requests.memory_units(rows):
            for unit in self.requests.memory.extract_needed(asked, units, series, self._settings()):
                extract[unit.id] = unit
        for job in rows:
            entry = self.store.catalog_entry(job.item_id)
            if entry is not None and entry.kind == KIND_EPISODE and self._memory_on(entry):
                series_of.add((entry.parent_id, job.lang))
        return self.requests.estimator.of(
            len(rows), sum(j.cues for j in rows), 0, len(extract), speaker_items=self.requests._speaker_items(rows),
            suggest_calls=SUGGEST_CALLS * len(series_of), media_asked=True,
        )

    def _memory_on(self, entry) -> bool:
        memory = self.requests.memory
        return memory is not None and memory.series_enabled(self.store.series_by_key(entry.series_key), self._settings())

    def _register(self, item_id: int, source_path: str, source_code: str, source_language: str) -> int | None:
        entry = self.store.catalog_entry(item_id)
        if entry is None:
            return None
        series = self.store.catalog_entry(entry.parent_id) if entry.parent_id else None
        return self.library.register_entry(
            entry, series, source_path=source_path, source_code=source_code, source_language=source_language,
        )

    def _start(self, job: PlannedJob) -> int | None:
        unit_id = self._register(job.item_id, job.source_path, job.source_code, job.source_language)
        entry = self.store.catalog_entry(job.item_id)
        if unit_id is None or entry is None:
            return None
        self.store.set_output(unit_id, job.lang, job.output_path, job.language)
        unit = self.store.get_unit(unit_id)
        series = self.store.catalog_entry(entry.parent_id) if entry.parent_id else None
        ids: list[str] = []
        self._ask_media(unit, ids)
        self._ask_voices(unit, entry.video_path, series.bazarr_id if series else "", entry.bazarr_id, entry.kind, ids)
        if entry.kind == KIND_EPISODE and self._memory_on(entry):
            self._ask_facts(job, series, ids)
            stored = self.store.series_by_key(entry.series_key)
            ids.append(self.proposer.request(stored.id, job.lang)[0])
        self.store.save_preparation(unit_id, job.lang, tuple(dict.fromkeys(ids)), self._clock())
        return unit_id

    def _ask_media(self, unit: Unit, ids: list[str]) -> None:
        state = self.media.state(unit)
        if state.state in (review_media.ABSENT, review_media.FAILED, review_media.QUEUED, review_media.RUNNING):
            ids.append(self.media.request(unit).job_id)

    def _ask_voices(self, unit: Unit, video_path: str, series_id: str, media_id: str, kind: str, ids: list[str]) -> None:
        if not self.speakers.plan([(unit.id, unit.source_path, video_path)]).episodes:
            return  # no engine, or the track is there
        job_id, _ = self.speakers.find_voices(unit, {
            "series_id": series_id, "media_id": media_id, "media_type": "series" if kind == KIND_EPISODE else "movie",
        })
        ids.append(job_id)

    def _ask_facts(self, job: PlannedJob, series, ids: list[str]) -> None:
        """The facts a translation of this episode would read first, in story order, so that it reads none again."""
        wanted: list[dict[str, Any]] = []
        settings = self._settings()
        for stored, units, asked in self.requests.memory_units([job]):
            for unit in self.requests.memory.extract_needed(asked, units, stored, settings):
                unit_id = unit.id
                if unit_id < 0:  # an earlier episode the worker has not met: -(catalog id)
                    unit_id = self._register(-unit_id, unit.source_path, unit.source_code or job.source_code, unit.source_language)
                if unit_id:
                    wanted.append({
                        "unit_id": unit_id, "label": unit_label(unit), "title": series.title if series else unit.title,
                        "series_id": series.bazarr_id if series else "",
                    })
        created, existing = self.queue.enqueue_extract(wanted)
        ids.extend([*created, *existing])

    # -- where the admin is ------------------------------------------------------------------------------------------------------
    def _unit(self, unit_id: int) -> Unit:
        unit = self.store.get_unit(unit_id)
        if unit is None:
            raise LookupError(f"no episode {unit_id}")
        return unit

    def _item_id(self, unit: Unit) -> int | None:
        for kind in (KIND_EPISODE, KIND_MOVIE):
            entry = self.store.catalog_lookup(kind, unit.bazarr_id) if unit.bazarr_id else None
            if entry is not None and (kind == KIND_MOVIE) == (unit.series_id is None):
                return entry.id
        return None

    def view(self, unit_id: int, lang: str) -> dict[str, Any]:
        """``GET /api/units/{id}/prepare``. ``none`` when nothing was asked, or a translation was asked for since."""
        unit = self._unit(unit_id)
        empty = {"state": NONE, "step": "", "voices": False, "jobs_open": 0, "waiting": "", "failed": [], "item_id": None,
                 "pairs": [], "names": []}
        empty["item_id"] = self._item_id(unit)
        row = self.store.preparation(unit_id, lang)
        if row is None:
            return empty
        translated = self.queue.jobs.latest_for_unit(unit_id, lang, *OPEN_STATES, "done", "failed", "skipped", kind=PUBLISH)
        if translated is not None and float(translated["created_at"]) >= row.started_at:
            return empty
        jobs = [job for job in (self.queue.jobs.get(i) for i in row.job_ids) if job is not None]
        running = [job for job in jobs if job["state"] in OPEN_STATES]
        voices = self._has_voices(unit)
        step = row.step or (STEPS[0] if voices else STEPS[1])
        return {
            "state": PREPARING if running else READY,
            "step": step,
            "voices": voices,
            "jobs_open": len(running),
            "waiting": next((str(j.get("wait_reason") or "") for j in running if j["state"] == WAITING), ""),
            "failed": [f"{j.get('kind')}: {j.get('error') or 'failed'}" for j in jobs if j["state"] == FAILED],
            "item_id": empty["item_id"],
            "pairs": [] if running else self._pairs(unit, lang),
            "names": [] if running else self._names(unit, lang),
        }

    def _has_voices(self, unit: Unit) -> bool:
        return self.speakers.voices(unit).track

    def set_step(self, unit_id: int, lang: str, step: str) -> dict[str, Any]:
        if step not in STEPS:
            raise ValueError(f"step must be one of {', '.join(STEPS)}")
        self._unit(unit_id)
        if not self.store.set_preparation_step(unit_id, lang, step):
            raise LookupError("this episode is not being reviewed")
        return self.view(unit_id, lang)

    def dismiss(self, unit_id: int, lang: str) -> dict[str, Any]:
        """Stop reviewing. The jobs already asked for go on: what they make is used by the next translation."""
        self._unit(unit_id)
        self.store.delete_preparation(unit_id, lang)
        return {"ok": True}

    # -- who talks to whom -------------------------------------------------------------------------------------------------------
    def _cues(self, unit: Unit) -> tuple[list[srt.Cue], str]:
        try:
            data = Path(unit.source_path).read_bytes()
            return srt.parse_file(unit.source_path), sha256_bytes(data)
        except (OSError, srt.SrtError):
            return [], ""

    def _pairs(self, unit: Unit, lang: str) -> list[dict[str, Any]]:
        """The people who answer each other in this episode (two lines in a row, ``GAP_MS`` apart at most, both named), the
        most talkative first. A pair with a rule and no change waiting is not asked about."""
        if unit.series_id is None:
            return []
        cues, sha = self._cues(unit)
        labels = self.speakers.labels_for(unit.id, sha, len(cues)) if cues else None
        if not labels:
            return []
        owner = self.library.series_owner(unit.series_id)
        glossary = self.library.glossaries.load(owner.kind, owner.key, lang)
        canonical = {}
        for character in glossary.characters:
            for name in (character.name, *character.aliases):
                canonical[name.casefold()] = character.name.casefold()

        def key(a: str, b: str) -> tuple[str, str]:
            return tuple(sorted(canonical.get(n.casefold(), n.casefold()) for n in (a, b)))  # type: ignore[return-value]

        found: dict[tuple[str, str], dict[str, Any]] = {}
        for i in range(len(cues) - 1):
            a, b = labels[i], labels[i + 1]
            if not a or not b or ANONYMOUS.match(a) or ANONYMOUS.match(b) or cues[i + 1].start_ms - cues[i].end_ms > GAP_MS:
                continue
            pair = key(a, b)
            if pair[0] == pair[1]:
                continue
            entry = found.setdefault(pair, {"a": a, "b": b, "lines": 0, "samples": [
                _sample(cues, i, a), _sample(cues, i + 1, b),
            ]})
            entry["lines"] += 1
        rules = {key(r.rule.a, r.rule.b): r.rule for r in glossary.active_address_rules(unit.season, unit.episode, cues)}
        waiting = {
            key(s.payload["a"], s.payload["b"]): s
            for s in self.store.suggestions(series_id=unit.series_id, status=SUGGESTION_PENDING, target_lang=lang, limit=500)
            if s.kind == "address_rule"
        }
        out: list[dict[str, Any]] = []
        for pair, entry in sorted(found.items(), key=lambda item: -item[1]["lines"]):
            rule, suggestion = rules.get(pair), waiting.get(pair)
            if rule is not None and suggestion is None:
                continue
            entry["rule"] = None if rule is None else _address(rule.a, rule.a_to_b, rule.b_to_a, entry["a"], canonical)
            entry["suggestion"] = None if suggestion is None else {
                "id": suggestion.id,
                **_address(suggestion.payload["a"], suggestion.payload.get("a_to_b", ""), suggestion.payload.get("b_to_a", ""),
                           entry["a"], canonical),
            }
            out.append(entry)
        return out[:MAX_PAIRS]

    def set_address(self, unit_id: int, body: dict[str, Any]) -> dict[str, Any]:
        unit = self._unit(unit_id)
        if unit.series_id is None:
            raise ValueError("address rules belong to a series")
        lang = str(body.get("lang") or "")
        self.suggestions.set_address(
            unit.series_id, lang, str(body.get("a") or ""), str(body.get("b") or ""),
            str(body.get("a_to_b") or "").strip(), str(body.get("b_to_a") or "").strip(),
        )
        return self.view(unit_id, lang)

    # -- what this episode brought -----------------------------------------------------------------------------------------------
    def _names(self, unit: Unit, lang: str) -> list[dict[str, Any]]:
        if unit.series_id is None:
            return []
        label = unit_label(unit)
        out: list[dict[str, Any]] = []
        for s in self.store.suggestions(series_id=unit.series_id, status=SUGGESTION_PENDING, target_lang=lang, limit=500):
            if s.kind not in ("term", "character"):
                continue
            if not any(e.get("unit_id") == unit.id or e.get("episode") == label for e in s.evidence if isinstance(e, dict)):
                continue
            payload = s.payload
            title = str(payload.get("name") or payload.get("source") or "")
            detail = str(payload.get("target") or payload.get("gender") or payload.get("note") or "")
            out.append({"id": s.id, "kind": s.kind, "title": title, "detail": detail})
        return out


def _sample(cues: list[srt.Cue], i: int, name: str) -> dict[str, Any]:
    cue = cues[i]
    start = cue.start_ms / 1000.0
    whole = int(start)
    return {
        "n": i + 1, "name": name, "start": start, "end": cue.end_ms / 1000.0,
        "timecode": f"{whole // 3600}:{whole % 3600 // 60:02d}:{whole % 60:02d}", "text": " ".join(cue.text.split()),
    }


def _address(rule_a: str, a_to_b: str, b_to_a: str, first: str, canonical: dict[str, str]) -> dict[str, str]:
    """A rule's two directions, turned so that ``a_to_b`` is how ``first`` addresses the other."""
    same = canonical.get(rule_a.casefold(), rule_a.casefold()) == canonical.get(first.casefold(), first.casefold())
    return {"a_to_b": a_to_b if same else b_to_a, "b_to_a": b_to_a if same else a_to_b}
