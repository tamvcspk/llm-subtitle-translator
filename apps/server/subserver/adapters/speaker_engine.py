"""The speaker engine, reached over HTTP (P21a, FR-22, ADR-19), and a fake of it for tests.

The engine is an optional side container (``apps/speaker-engine``). It answers two routes: ``GET /status`` and
``POST /analyze``. Only the media path and the time span of each cue travel to it; no subtitle text does. It shares the
worker's view of the media folder (``/media/...``), so the path the worker holds is the path the engine reads.
"""

from __future__ import annotations

import base64
import binascii
import json
import logging
import sys
import urllib.error
from array import array
from collections.abc import Callable, Sequence
from typing import Any

from ..domain.speakers import (
    NO_ENGINE, READY, STATES, UNHEALTHY, CastRef, CueSpan, CueSpeaker, SpeakerCluster, SpeakerEngineError, SpeakerResult,
    SpeakerStatus, pack_vector, reason_for,
)
from .http import HTTPClient, describe_http_error

SERVICE = "the speaker engine"
STATUS_TIMEOUT = 4.0  # seconds: the status is asked for on every page that shows Settings, so it must be quick
ANALYZE_TIMEOUT = 4 * 3600.0  # a long episode on a slow CPU; the job's own wait (speaker_wait_minutes) is what gives up
ERROR_DETAIL = 240  # characters of the engine's own explanation that reach the admin
FACES_PER_PERSON = 2
FACE_LIMIT = 64 * 1024  # bytes of one picture; the engine cuts them small
VECTOR_LIMIT = 8 * 1024  # bytes of one voice vector


def _number(value: Any, default: float = 0.0) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


class HttpSpeakerEngine:
    """``SpeakerEngine`` over HTTP. ``url_source`` is read at every call, so a saved address is live at once."""

    def __init__(self, http: HTTPClient, url_source: Callable[[], str]) -> None:
        self.http = http
        self.url_source = url_source

    def _url(self) -> str:
        return str(self.url_source() or "").strip().rstrip("/")

    def status(self) -> SpeakerStatus:
        url = self._url()
        if not url:
            return SpeakerStatus(NO_ENGINE, reason_for(NO_ENGINE))
        try:
            answer = self.http.request_json("GET", f"{url}/status", timeout=STATUS_TIMEOUT)
        except Exception as exc:  # noqa: BLE001 - a status that cannot be had is a state, not an error
            logging.debug("speaker engine status failed: %s", type(exc).__name__)
            return SpeakerStatus(UNHEALTHY, f"{reason_for(UNHEALTHY)} {describe_http_error(exc, SERVICE)}")
        if not isinstance(answer, dict):
            return SpeakerStatus(UNHEALTHY, f"{reason_for(UNHEALTHY)} It answered something that is not a status.")
        state = str(answer.get("state") or "")
        if state not in STATES or state == "disabled":
            return SpeakerStatus(UNHEALTHY, f"{reason_for(UNHEALTHY)} It reported the unknown state {state!r}.")
        rate = _number(answer.get("seconds_per_speech_second"))
        return SpeakerStatus(
            state=state, reason="" if state == READY else reason_for(state, str(answer.get("reason") or "")[:ERROR_DETAIL]),
            pipeline_version=str(answer.get("pipeline_version") or ""), seconds_per_speech_second=rate if rate > 0 else None,
        )

    def analyze(self, media_path: str, cues: Sequence[CueSpan], cast: Sequence[CastRef] = ()) -> SpeakerResult:
        url = self._url()
        if not url:
            raise SpeakerEngineError(reason_for(NO_ENGINE))
        body: dict[str, Any] = {"media_path": media_path, "cues": [{"n": c.n, "start": c.start, "end": c.end} for c in cues]}
        if cast:  # who the faces may be: character, actor and where the engine fetches the actor's picture
            body["cast"] = [{"name": p.name, "actor": p.actor, "photo_url": p.photo_url} for p in cast if p.name and p.photo_url]
        try:
            answer = self.http.request_json("POST", f"{url}/analyze", json_body=body, timeout=ANALYZE_TIMEOUT)
        except urllib.error.HTTPError as exc:
            raise SpeakerEngineError(self._explain(exc)) from None
        except Exception as exc:  # noqa: BLE001
            raise SpeakerEngineError(describe_http_error(exc, SERVICE)) from None
        return parse_result(answer)

    @staticmethod
    def _explain(exc: urllib.error.HTTPError) -> str:
        """The engine's own reason (``{"error": "..."}``) when it gave one, else the status line."""
        try:
            detail = str(json.loads(exc.read().decode("utf-8")).get("error") or "")[:ERROR_DETAIL]
        except Exception:  # noqa: BLE001
            detail = ""
        return f"The speaker engine could not analyze the file: {detail}" if detail else describe_http_error(exc, SERVICE)


def _votes(raw: Any) -> tuple[tuple[str, int], ...]:
    """``{"Hal": 5, "Lois": 1}`` as ``(("Hal", 5), ("Lois", 1))``, most votes first. A shape that is not one is no votes: the
    voice stays anonymous, never an error."""
    if not isinstance(raw, dict):
        return ()
    votes = []
    for name, count in raw.items():
        try:
            number = int(count)
        except (TypeError, ValueError):
            continue
        if str(name).strip() and number > 0:
            votes.append((str(name).strip(), number))
    return tuple(sorted(votes, key=lambda v: (-v[1], v[0])))


def _faces(raw: Any) -> tuple[tuple[str, tuple[bytes, ...]], ...]:
    """``{"Hal": ["<base64 JPEG>", ...]}`` as ``(("Hal", (jpeg, ...)),)``. A picture that is not a small JPEG is left out: the
    pictures are an extra, never an error."""
    if not isinstance(raw, dict):
        return ()
    out = []
    for name, encoded in raw.items():
        pictures = []
        for item in encoded if isinstance(encoded, list) else []:
            try:
                data = base64.b64decode(str(item), validate=True)
            except (binascii.Error, ValueError):
                continue
            if data[:3] == b"\xff\xd8\xff" and len(data) <= FACE_LIMIT and len(pictures) < FACES_PER_PERSON:
                pictures.append(data)
        if str(name).strip() and pictures:
            out.append((str(name).strip(), tuple(pictures)))
    return tuple(out)


def _vectors(raw: Any) -> tuple[tuple[int, bytes], ...]:
    """``{"12": "<base64 little-endian float32>"}`` as ``((12, vector), ...)``. A vector that is not one is left out: the voices
    of single lines are an extra, never an error."""
    if not isinstance(raw, dict):
        return ()
    out = []
    for key, encoded in raw.items():
        try:
            data = base64.b64decode(str(encoded), validate=True)
            n = int(key)
        except (binascii.Error, ValueError):
            continue
        if not data or len(data) % 4 or len(data) > VECTOR_LIMIT:
            continue
        values = array("f")
        values.frombytes(data)
        if sys.byteorder == "big":
            values.byteswap()
        packed = pack_vector(values)
        if packed:
            out.append((n, packed))
    return tuple(sorted(out))


def parse_result(answer: Any) -> SpeakerResult:
    """The engine's answer as a ``SpeakerResult``; a shape that is not one is an error with a sentence."""
    if not isinstance(answer, dict) or not isinstance(answer.get("cues"), list):
        raise SpeakerEngineError("The speaker engine answered something that is not a speaker track.")
    try:
        cues = tuple(
            CueSpeaker(int(c["n"]), str(c.get("label") or ""), max(0.0, min(1.0, _number(c.get("confidence")))))
            for c in answer["cues"]
        )
        clusters = tuple(
            SpeakerCluster(
                str(c["label"]), int(c.get("cues") or 0), _number(c.get("seconds")), _votes(c.get("votes")), _faces(c.get("faces")),
            )
            for c in answer.get("clusters") or []
        )
    except (KeyError, TypeError, ValueError):
        raise SpeakerEngineError("The speaker engine answered something that is not a speaker track.") from None
    return SpeakerResult(
        cues=cues, clusters=clusters, uncovered=max(0.0, min(1.0, _number(answer.get("uncovered")))),
        duration=max(0.0, _number(answer.get("duration"))), vectors=_vectors(answer.get("vectors")),
        embedding=str(answer.get("embedding") or "")[:ERROR_DETAIL],
    )


class FakeSpeakerEngine:
    """A speaker engine for tests (NFR-8): no model, no network, no media file read. It labels cue ``n`` with voice
    ``(n - 1) % voices + 1``, so a test knows the answer, and records every ``analyze`` so it can count calls."""

    def __init__(
        self, status: SpeakerStatus | None = None, *, voices: int = 2, fail: str = "", duration: float = 1320.0,
        votes: dict[str, dict[str, int]] | None = None, vectors: dict[int, Sequence[float]] | None = None,
    ) -> None:
        self._status = status or SpeakerStatus(READY, pipeline_version="fake-1", seconds_per_speech_second=0.3)
        self.voices = voices
        self.fail = fail  # an error sentence: ``analyze`` raises it
        self.duration = duration
        self.votes = votes or {}  # {label: {name: votes}} the faces "gave", for a test that needs names
        self.vectors = vectors or {}  # {cue number: vector} the voices of single lines, for a test that matches them
        self.status_calls = 0
        self.analyzed: list[tuple[str, tuple[CueSpan, ...]]] = []
        self.casts: list[tuple[CastRef, ...]] = []  # the cast of every ``analyze``, to see what the worker sent

    def set_status(self, status: SpeakerStatus) -> None:
        self._status = status

    def status(self) -> SpeakerStatus:
        self.status_calls += 1
        return self._status

    def analyze(self, media_path: str, cues: Sequence[CueSpan], cast: Sequence[CastRef] = ()) -> SpeakerResult:
        self.analyzed.append((media_path, tuple(cues)))
        self.casts.append(tuple(cast))
        if self.fail:
            raise SpeakerEngineError(self.fail)
        labels = [f"S{(c.n - 1) % self.voices + 1}" for c in cues]
        counts: dict[str, list[float]] = {}
        for label, span in zip(labels, cues):
            counts.setdefault(label, []).append(span.end - span.start)
        return SpeakerResult(
            cues=tuple(CueSpeaker(c.n, label, 0.9) for c, label in zip(cues, labels)),
            clusters=tuple(
                SpeakerCluster(label, len(times), sum(times), _votes(self.votes.get(label) if cast else None))
                for label, times in sorted(counts.items())
            ),
            uncovered=0.0, duration=self.duration, embedding="fake-voice" if self.vectors else "",
            vectors=tuple((c.n, pack_vector(self.vectors[c.n])) for c in cues if c.n in self.vectors),
        )
