"""Who speaks each cue (P21a, FR-22, ADR-19): the use case between the queue and the speaker engine.

``SpeakerService`` decides three things and does one:

* whether the feature can work now (``status``: the **Detect speakers** setting and what the engine reports, kept for a
  moment so a page that asks often does not call the engine each time);
* whether a translation has to wait for the track of its episode (``gate``, FR-22.4): it queues one ``speakers`` job and waits
  at most ``speaker_wait_minutes`` for it, and goes on without labels when the wait is over or the job ended with no track;
* what a request would cost in time (``plan``, for the Estimate box: seconds of CPU, no model call);
* and, for the ``speakers`` job, asks the engine and keeps the answer (``run``): a track is immutable and keyed by the source
  subtitle, the media file and the pipeline, so the same key is never computed twice (FR-22.5);
* what the voices of an episode are called (P21b, P21c): ``voices`` for the page of the episode, ``name_voice`` and
  ``reset_voice`` for the admin's corrections, and ``labels_for`` for the translation, which puts the name of each cue's
  speaker in its bundle. A voice takes the name the faces gave it only when they were sure (``speaker_min_votes``,
  ``speaker_min_share``); the admin's correction beats it; otherwise the voice stays ``S1``, ``S2``...

It never calls a model, never edits a subtitle, and sends the engine the span of each cue, the media path and the cast with a
picture of each actor, never text.
"""

from __future__ import annotations

import logging
import time
from collections.abc import Callable, Iterable, Sequence
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from subcore import srt

from ..adapters.store import Store
from ..adapters.telemetry import NULL as NULL_TELEMETRY
from ..domain.config import SPEAKER_FLOAT_CONFIG_KEYS, SPEAKER_INT_CONFIG_KEYS
from ..domain.ports import SpeakerEngine, Telemetry, Unit
from ..domain.speakers import (
    DEFAULT_SECONDS_PER_SPEECH_SECOND, DISABLED, CastRef, CueSpan, SpeakerEngineError, SpeakerStatus,
    SpeakerTrack, SpeakersOfUnit, Voice, VoiceLine, VoiceSample, auto_name, clean_voice_name, cue_labels, media_fingerprint, speech_seconds,
    voice_names,
)
from ..domain.translation import SpeakersPendingError
from ..jobs.jobs import SPEAKERS, SPEAKERS_WAIT, JobStore, TRANSLATING_KINDS
from .enrollment import EnrollmentMixin
from .versions import sha256_bytes

STATUS_TTL = 15.0  # seconds a status of the engine is believed
POLL_SECONDS = 120.0  # how often a waiting translation looks again, when the ``speakers`` job does not wake it first
DEFAULT_WAIT_MINUTES = SPEAKER_INT_CONFIG_KEYS["speaker_wait_minutes"][0]
SPEED_CACHE_LIMIT = 4096  # subtitles whose seconds of speech are remembered for the Estimate box
SAMPLES = 5  # cues the page shows for a voice
SAMPLE_MIN_CHARS = 12  # a cue shorter than this is a poor sample ("Yes."), used only when a voice has no longer ones
CAST_NAMES = 40  # characters offered to name a voice
PHOTOS_SECONDS = 600.0  # how long the pictures of an episode's cast are remembered


@dataclass(frozen=True)
class Inputs:
    """What a track is made from, read from the disk: the source subtitle (its hash and the span of each cue) and the media
    file (its place and what identifies it)."""

    source_sha256: str
    spans: tuple[CueSpan, ...]
    media_path: str
    fingerprint: str


@dataclass(frozen=True)
class SpeakerPlan:
    """What the episodes of a request would ask of the engine: how many need a track and about how long it takes (seconds of
    CPU). ``skipped`` counts the episodes that cannot have one (no media file on disk, a subtitle that cannot be read)."""

    episodes: int = 0
    seconds: float = 0.0
    skipped: int = 0


def spans_of(cues: Iterable[srt.Cue]) -> tuple[CueSpan, ...]:
    return tuple(CueSpan(n, cue.start_ms / 1000.0, cue.end_ms / 1000.0) for n, cue in enumerate(cues, start=1))


class SpeakerService(EnrollmentMixin):
    def __init__(
        self,
        store: Store,
        jobs: JobStore,
        engine: SpeakerEngine,
        *,
        settings_source: Callable[[], dict[str, Any]],
        enqueue: Callable[..., tuple[str, bool]] | None = None,
        cast_refs: Callable[[dict[str, Any]], Sequence[CastRef]] | None = None,
        cast_names: Callable[[dict[str, Any]], Sequence[str]] | None = None,
        portrait_fetch: Callable[[str], bytes | None] | None = None,
        telemetry: Telemetry | None = None,
        clock: Callable[[], float] = time.time,
    ) -> None:
        self.store = store
        self.jobs = jobs
        self.engine = engine
        self._settings = settings_source
        self.enqueue = enqueue  # ``JobQueue.enqueue_speakers``; set by the composition root
        self._cast_refs = cast_refs  # the people of an episode with a picture each (TMDB), for the faces; None: voices only
        self._cast_names = cast_names  # the characters of an episode, for the page that names the voices
        self._portrait_fetch = portrait_fetch  # the bytes of an actor's picture
        self._photo_urls: dict[int, tuple[float, dict[str, str]]] = {}  # unit id -> when, {character: picture}
        self.telemetry: Telemetry = telemetry or NULL_TELEMETRY
        self._clock = clock
        self._status: tuple[float, SpeakerStatus] | None = None
        self._speech: dict[str, float] = {}

    # -- state ----------------------------------------------------------------------------------------------------------
    def enabled(self) -> bool:
        return self._settings().get("speaker_enabled", True) is not False

    def engine_status(self, *, fresh: bool = False) -> SpeakerStatus:
        """What the engine itself reports (``no_engine`` without an address), whether or not the setting is on."""
        now = self._clock()
        if fresh or self._status is None or now - self._status[0] > STATUS_TTL:
            self._status = (now, self.engine.status())
        return self._status[1]

    def status(self, *, fresh: bool = False) -> SpeakerStatus:
        """What the feature can do now (FR-22.1): ``disabled`` when the admin switched it off, else the engine's own status."""
        if not self.enabled():
            return SpeakerStatus(DISABLED, "Detect speakers is switched off in Settings.")
        return self.engine_status(fresh=fresh)

    def wait_seconds(self) -> float:
        try:
            minutes = int(self._settings().get("speaker_wait_minutes", DEFAULT_WAIT_MINUTES))
        except (TypeError, ValueError):
            minutes = DEFAULT_WAIT_MINUTES
        return max(0, minutes) * 60.0

    # -- reading the disk -------------------------------------------------------------------------------------------------
    def inputs(self, source_path: str, video_path: str) -> Inputs | None:
        """The subtitle and the media file a track is made from, or None when either is not there to be read."""
        if not source_path or not video_path:
            return None
        try:
            video = Path(video_path)
            if not video.is_file():
                return None
            stat = video.stat()
            data = Path(source_path).read_bytes()
            cues = srt.parse_file(source_path)
        except (OSError, srt.SrtError):
            return None
        if not cues:
            return None
        return Inputs(sha256_bytes(data), spans_of(cues), str(video), media_fingerprint(stat.st_size, stat.st_mtime))

    def track_for(self, unit_id: int, inputs: Inputs, status: SpeakerStatus) -> SpeakerTrack | None:
        return self.store.get_speaker_track(unit_id, inputs.source_sha256, inputs.fingerprint, status.pipeline_version)

    # -- a translation and its track (FR-22.4) --------------------------------------------------------------------------------
    def gate(self, job: dict[str, Any]) -> None:
        """Called before a translation runs. Returns when it may go on; raises :class:`SpeakersPendingError` while it should
        wait for the track of its episode. Never makes a model call and never fails a job: whatever is wrong with the engine,
        the translation goes on without labels."""
        if job.get("kind", "publish") not in TRANSLATING_KINDS or not job.get("unit_id"):
            return
        try:
            self._gate(job)
        except SpeakersPendingError:
            raise
        except Exception:  # noqa: BLE001 - labels are an extra: they never fail a translation
            logging.exception("The speaker gate failed for job %s; the translation goes on without labels", job.get("job_id"))

    def _gate(self, job: dict[str, Any]) -> None:
        status = self.status()
        if not status.ready:
            return
        unit_id = int(job["unit_id"])
        inputs = self.inputs(str(job.get("subtitle_path") or ""), str(job.get("video_path") or ""))
        if inputs is None:
            self._note(job, "speakers.skipped", "the media file or the source subtitle cannot be read, so the cues get no speakers")
            return
        if self.track_for(unit_id, inputs, status) is not None:
            return
        now = self._clock()
        since = float(job.get("speakers_since") or 0.0)
        open_job = self.jobs.open_for(f"speakers:{unit_id}", SPEAKERS)
        if open_job is None and since:
            # It was asked for and has ended with no track (failed, stopped, no media): do not ask again, go on without labels.
            self._note(job, "speakers.skipped", "the speaker job ended without a track; the translation goes on without speakers")
            return
        if open_job is None and self.enqueue is not None:
            label = str(job.get("label") or "") or Path(str(job.get("subtitle_path") or "")).stem
            self.enqueue(
                {"unit_id": unit_id, "source_path": str(job.get("subtitle_path") or ""), "video_path": str(job.get("video_path") or ""),
                 "label": label, "title": str(job.get("title") or ""), "series_id": str(job.get("series_id") or ""),
                 "media_type": str(job.get("media_type") or ""), "media_id": str(job.get("media_id") or "")},
                prio=int(job.get("prio") or 0) + 1, origin="translation", created_at=float(job.get("created_at") or 0) or None,
            )
        wait = self.wait_seconds()
        if wait <= 0:
            return  # never wait: the job is queued for the next translation of the episode, this one goes on now
        since = since or now
        if now >= since + wait:
            self._note(job, "speakers.timeout", f"the speaker track was not ready after {int(wait // 60)} min; the translation goes on without speakers")
            return
        raise SpeakersPendingError(
            f"{job.get('label') or 'the episode'} has no speaker track yet", retry_at=min(since + wait, now + POLL_SECONDS), since=since,
        )

    def _note(self, job: dict[str, Any], kind: str, reason: str) -> None:
        self.telemetry.event(kind, job_id=str(job.get("job_id") or ""), unit_id=job.get("unit_id") or None, reason=reason)

    # -- the Estimate box ------------------------------------------------------------------------------------------------------
    def plan(self, items: Iterable[tuple[int | None, str, str]]) -> SpeakerPlan:
        """What these episodes would ask of the engine, for the Estimate box: nothing when the feature is off or not ready, else
        the episodes with no track and the seconds of CPU it takes. An item is ``(unit id or None, source subtitle path, media
        path)``; an episode the worker has not met yet (None) has no track by definition. Reads the disk and the table, never
        calls the engine to analyze."""
        status = self.status()
        if not status.ready:
            return SpeakerPlan()
        episodes, seconds, skipped = 0, 0.0, 0
        for unit_id, source_path, video_path in dict.fromkeys(items):
            inputs = self.inputs(source_path, video_path)
            if inputs is None:
                skipped += 1
                continue
            if unit_id and self.track_for(unit_id, inputs, status) is not None:
                continue
            episodes += 1
            seconds += self._seconds(inputs, status)
        return SpeakerPlan(episodes, seconds, skipped)

    def plan_units(self, units: Iterable[Unit]) -> SpeakerPlan:
        """``plan`` for episodes the worker already knows."""
        return self.plan((u.id if u.id > 0 else None, u.source_path, u.video_path) for u in units)

    def _seconds(self, inputs: Inputs, status: SpeakerStatus) -> float:
        """Seconds of CPU one episode takes: its seconds of speech (remembered by source subtitle) times what the engine says a
        second of speech costs."""
        if len(self._speech) > SPEED_CACHE_LIMIT:
            self._speech.clear()
        speech = self._speech.get(inputs.source_sha256)
        if speech is None:
            speech = self._speech[inputs.source_sha256] = speech_seconds(inputs.spans)
        return speech * (status.seconds_per_speech_second or DEFAULT_SECONDS_PER_SPEECH_SECOND)

    # -- the speakers job ---------------------------------------------------------------------------------------------------------
    def run(self, job: dict[str, Any], update_status: Callable[..., None]) -> str:
        """The ``speakers`` job: ask the engine and keep the track. Wakes the translations that wait for it, whatever the end."""
        unit_id = int(job.get("unit_id") or 0)
        label = str(job.get("label") or "the episode")
        try:
            return self._run(unit_id, job, label, update_status)
        finally:
            self.jobs.wake_waiting(unit_id, SPEAKERS_WAIT)

    def _run(self, unit_id: int, job: dict[str, Any], label: str, update_status: Callable[..., None]) -> str:
        status = self.status(fresh=True)
        if not status.ready:
            raise RuntimeError(f"Speakers of {label} cannot be detected: {status.reason or status.state}")
        inputs = self.inputs(str(job.get("source_path") or ""), str(job.get("video_path") or ""))
        if inputs is None:
            return "skipped-no-media"  # nothing to listen to: the job ends without a fault
        if self.track_for(unit_id, inputs, status) is not None:
            return "cached"
        update_status(f"Detecting speakers in {label}")
        started = self._clock()
        cast = self._refs(job)
        try:
            result = self.engine.analyze(inputs.media_path, inputs.spans, cast)
        except SpeakerEngineError as exc:
            raise RuntimeError(f"Speakers of {label} could not be detected: {exc}") from None
        self.store.save_speaker_track(SpeakerTrack(
            unit_id, inputs.source_sha256, inputs.fingerprint, status.pipeline_version, result, created_at=self._clock(),
        ))
        self.telemetry.event(
            "speakers.detected", job_id=str(job.get("job_id") or ""), unit_id=unit_id,
            reason=f"{len(result.clusters)} voice(s) found in {label}", voices=len(result.clusters), cues=len(result.cues),
            voted=sum(1 for c in result.clusters if c.votes), cast=len(cast),
            uncovered=round(result.uncovered, 3), seconds=round(self._clock() - started, 1), pipeline=status.pipeline_version,
        )
        return "detected"

    def _refs(self, job: dict[str, Any]) -> tuple[CastRef, ...]:
        """The cast of the job's episode with a picture of each actor; none when there is no TMDB, no match or no lookup."""
        if self._cast_refs is None:
            return ()
        try:
            return tuple(self._cast_refs(job))
        except Exception:  # noqa: BLE001 - the faces are an extra: the voices are worth having without them
            logging.exception("Could not read the cast of %s for the speaker engine", job.get("label") or job.get("unit_id"))
            return ()

    def _photos(self, unit_id: int, job: dict[str, Any] | None) -> dict[str, str]:
        """``{character: picture URL}`` of an episode. Kept for a while: a page asks once per picture it shows."""
        kept = self._photo_urls.get(unit_id)
        if kept and self._clock() - kept[0] < PHOTOS_SECONDS:
            return kept[1]
        if not job:
            return {}
        photos: dict[str, str] = {}
        for ref in self._refs(job):
            if ref.photo_url:
                photos.setdefault(ref.name, ref.photo_url)
        if photos:  # an empty answer is asked again: the TMDB key may be saved meanwhile
            self._photo_urls[unit_id] = (self._clock(), photos)
        return photos

    # -- what the voices are called (P21b, P21c) ---------------------------------------------------------------------------------
    def thresholds(self) -> tuple[int, float]:
        """``(speaker_min_votes, speaker_min_share)`` as saved, kept in range."""
        settings = self._settings()
        votes_default, votes_min = SPEAKER_INT_CONFIG_KEYS["speaker_min_votes"]
        share_default, low, high = SPEAKER_FLOAT_CONFIG_KEYS["speaker_min_share"]
        try:
            votes = max(votes_min, int(settings.get("speaker_min_votes", votes_default)))
        except (TypeError, ValueError):
            votes = votes_default
        try:
            share = min(high, max(low, float(settings.get("speaker_min_share", share_default))))
        except (TypeError, ValueError):
            share = share_default
        return votes, share

    def _names_of(self, track: SpeakerTrack) -> dict[str, str]:
        min_votes, min_share = self.thresholds()
        return voice_names(track.result.clusters, self.store.speaker_names(track.track_id), min_votes, min_share)

    def labels_for(self, unit_id: int, source_sha256: str, total: int) -> list[str] | None:
        """Who says each of the ``total`` cues of this source subtitle, for the bundle of a translation (FR-22.7): the admin's
        name, else the name the faces gave, else ``S1``...; ``""`` where no voice covered a cue. None when the feature is off
        or the episode has no track made from this subtitle. A track made late is not a reason to translate again."""
        if not self.enabled() or not unit_id:
            return None
        track = self.store.latest_speaker_track(unit_id, source_sha256)
        if track is None:
            return None
        unsure = self.store.speaker_unsure(track.track_id)
        labels = cue_labels(
            track.result, self._names_of(track), total, unsure, self.store.speaker_cue_names(track.track_id),
            self.store.speaker_matches(track.track_id), self.store.speaker_names(track.track_id),
        )
        return labels if any(labels) else None

    def voices_of(self, unit_id: int, source_sha256: str, total: int) -> list[str]:
        """The voice (``S1``...) of each cue, ``""`` where none covered it: what naming one line needs (P22f)."""
        track = self.store.latest_speaker_track(unit_id, source_sha256)
        if track is None:
            return []
        by_cue = {c.n: c.label for c in track.result.cues if c.label}
        return [by_cue.get(n, "") for n in range(1, total + 1)]

    def _track_of(self, unit: Unit) -> tuple[SpeakerTrack | None, list[srt.Cue]]:
        """The newest track made from the subtitle the episode has now, and that subtitle's cues."""
        if not unit.source_path:
            return None, []
        try:
            data = Path(unit.source_path).read_bytes()
            cues = srt.parse_file(unit.source_path)
        except (OSError, srt.SrtError):
            return None, []
        return self.store.latest_speaker_track(unit.id, sha256_bytes(data)), cues

    def voices(self, unit: Unit, job: dict[str, Any] | None = None) -> SpeakersOfUnit:
        """The voices of an episode for its page (FR-22.6): each with its votes, the name it has and a few cues to judge it by."""
        track, cues = self._track_of(unit)
        min_votes, min_share = self.thresholds()
        if track is None:
            return SpeakersOfUnit(track=False, enabled=self.enabled(), min_votes=min_votes, min_share=min_share)
        corrections = self.store.speaker_names(track.track_id)
        names = voice_names(track.result.clusters, corrections, min_votes, min_share)
        unsure, own = self.store.speaker_unsure(track.track_id), self.store.speaker_cue_names(track.track_id)
        matched = self.store.speaker_matches(track.track_id)
        by_label: dict[str, list[int]] = {}
        for c in track.result.cues:
            if c.label:
                by_label.setdefault(c.label, []).append(c.n)
        voices = tuple(
            Voice(
                label=c.label, cues=c.cues, seconds=c.seconds, votes=c.votes, auto_name=auto_name(c, min_votes, min_share),
                manual=corrections.get(c.label), name=c.label if c.label in unsure else names[c.label],
                samples=_samples(by_label.get(c.label, []), cues), unsure=c.label in unsure,
                split=sum(1 for n in by_label.get(c.label, []) if n in own),
                by_voice=0 if c.label in corrections else sum(1 for n in by_label.get(c.label, []) if n in matched and n not in own),
            )
            for c in sorted(track.result.clusters, key=lambda c: -c.seconds)
        )
        return SpeakersOfUnit(
            track=True, enabled=self.enabled(), voices=voices, cast=self._cast(job), uncovered=track.result.uncovered,
            pipeline_version=track.pipeline_version, created_at=track.created_at, min_votes=min_votes, min_share=min_share,
        )

    def _cast(self, job: dict[str, Any] | None) -> tuple[str, ...]:
        if self._cast_names is None or not job:
            return ()
        try:
            return tuple(dict.fromkeys(n for n in self._cast_names(job) if n))[:CAST_NAMES]
        except Exception:  # noqa: BLE001 - a list to pick from, never a reason to fail the page
            logging.exception("Could not read the cast of the episode")
            return ()

    def name_voice(self, unit: Unit, label: str, name: object) -> None:
        """The admin names a voice of the episode, or makes it anonymous with ``""``. It changes the labels of the whole episode
        for the next translation; a translation that exists is not touched (FR-22.6)."""
        track = self._track_for_edit(unit, label)
        self.store.set_speaker_name(track.track_id, label, clean_voice_name(name))

    def unsure_voice(self, unit: Unit, label: str) -> None:
        """"Not sure": the voice stays without a name and its cues go to the prompt without a label (FR-23.4)."""
        track = self._track_for_edit(unit, label)
        self.store.set_speaker_name(track.track_id, label, "", unsure=True)

    def lines(self, unit: Unit, label: str) -> tuple[VoiceLine, ...]:
        """Every cue of a voice, to say who speaks each one when the voice is two people."""
        track, cues = self._track_for_edit(unit, label), self._track_of(unit)[1]
        own, matched = self.store.speaker_cue_names(track.track_id), self.store.speaker_matches(track.track_id)
        if label in self.store.speaker_names(track.track_id):
            matched = {}  # the admin's name of the voice beats the match
        return tuple(
            VoiceLine(**asdict(_sample(c.n, cues)), name=own.get(c.n), by_voice=matched.get(c.n))
            for c in track.result.cues if c.label == label and 1 <= c.n <= len(cues)
        )

    def name_line(self, unit: Unit, label: str, n: int, name: object) -> None:
        """Name one cue of a voice; ``None`` gives it back to the name of the voice."""
        track = self._track_for_edit(unit, label)
        if not any(c.n == n and c.label == label for c in track.result.cues):
            raise LookupError(f"cue {n} is not spoken by voice {label!r}")
        if name is None:
            self.store.clear_speaker_cue_name(track.track_id, n)
            return
        cleaned = clean_voice_name(name)
        if not cleaned:
            raise ValueError("name must not be empty")
        self.store.set_speaker_cue_name(track.track_id, n, cleaned)

    def reset_voice(self, unit: Unit, label: str) -> None:
        """Back to what the engine found: the name the faces gave when they were sure, else anonymous."""
        track = self._track_for_edit(unit, label)
        self.store.clear_speaker_name(track.track_id, label)

    def _track_for_edit(self, unit: Unit, label: str) -> SpeakerTrack:
        track, _ = self._track_of(unit)
        if track is None:
            raise LookupError("this episode has no speaker track yet")
        if label not in {c.label for c in track.result.clusters}:
            raise LookupError(f"this episode has no voice {label!r}")
        return track


def _timecode(seconds: float) -> str:
    whole = max(0, int(seconds))
    return f"{whole // 3600}:{whole % 3600 // 60:02d}:{whole % 60:02d}"


def _samples(numbers: list[int], cues: list[srt.Cue]) -> tuple[VoiceSample, ...]:
    """Up to ``SAMPLES`` cues of a voice spread over the episode, longer lines first choice: a line like "Yes." tells nothing."""
    known = [n for n in numbers if 1 <= n <= len(cues) and cues[n - 1].text.strip()]
    long = [n for n in known if len(cues[n - 1].text.strip()) >= SAMPLE_MIN_CHARS]
    pool = long if len(long) >= min(SAMPLES, len(known)) else known
    if len(pool) > SAMPLES:
        step = (len(pool) - 1) / (SAMPLES - 1)
        pool = [pool[round(i * step)] for i in range(SAMPLES)]
    return tuple(_sample(n, cues) for n in pool)


def _sample(n: int, cues: list[srt.Cue]) -> VoiceSample:
    cue = cues[n - 1]
    start = cue.start_ms / 1000.0
    return VoiceSample(n, start, _timecode(start), " ".join(cue.text.split()), cue.end_ms / 1000.0)

