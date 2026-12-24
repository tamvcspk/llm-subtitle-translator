"""The engine's two answers, ``status`` and ``analyze``, over a diarizer and a face reader it is given (so tests need no model).

``Engine`` checks what a client sent (a media path under the media root, well-formed cues, a cast of names with the address of a
picture each), asks the diarizer to find the voices in the speech batches, turns what it found into labels and, when it has a
cast and a face reader, lets the faces that speak vote for the name of each voice (P21b). It never reads or sends subtitle text:
a cue is a number and two times. Faces are an extra: when they fail the voices are still answered, without votes.
"""

from __future__ import annotations

import base64
import logging
import math
import os
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any, Mapping, Protocol, Sequence
from urllib.parse import urlsplit

from .analysis import Cue, Segment, label_cues, speech_batches
from .naming import Track, vote

READY, MODEL_MISSING, UNSUPPORTED = "ready", "model_missing", "unsupported"
MAX_CUES = 20000  # a feature film has about 2000; more is a mistake, not a subtitle
SMOOTHING = 0.5  # weight of the newest run in the measured seconds-per-speech-second
MAX_CAST = 80  # people the worker may send; more is a mistake
MAX_NAME = 80
# The only place a picture of the cast is fetched from (TMDB's image server): the worker names an address and the engine must not
# be made to fetch any other.
PHOTO_HOSTS = ("image.tmdb.org",)


class AnalysisError(ValueError):
    """The request cannot be analyzed; the message is a sentence for the admin and says nothing about the server's disk."""


@dataclass(frozen=True)
class Diarization:
    """The voices found, as stretches of the episode, and the episode's length in seconds."""

    segments: list[Segment]
    duration: float
    vectors: Mapping[int, bytes] = field(default_factory=dict)  # the voice of single cues, float32 little-endian
    embedding: str = ""  # the model that made them


class Diarizer(Protocol):
    def availability(self) -> tuple[str, str]:
        """``(state, reason)``: ``ready``, ``model_missing`` or ``unsupported``, with a sentence when it is not ready."""

    def pipeline_version(self) -> str:
        """Names the pipeline and its settings, so a better one makes the worker store new tracks."""

    def run(
        self, media_path: str, batches: Sequence[tuple[float, float]], spans: Sequence[tuple[int, float, float]] = (),
    ) -> Diarization:
        """Diarize the glued batches of the media file and answer in the episode's time, with the voice of each cue of
        ``spans`` (``(n, start, end)``) that is long enough to have one."""


class FaceReader(Protocol):
    def availability(self) -> tuple[bool, str]:
        """``(usable, reason)``: the models and libraries for faces are there."""

    def version(self) -> str:
        """Names the face pass, so a better one makes the worker store new tracks."""

    def people(self, photos: Sequence[tuple[str, str]]) -> Mapping[str, Sequence[Sequence[float]]]:
        """``{name: [embedding of each photo]}`` for ``(name, photo url)``; people whose photos have no face are left out."""

    def watch(self, media_path: str, cues: Sequence[Cue]) -> Mapping[int, Sequence[Track]]:
        """The faces followed through each cue."""


def photo_allowed(url: Any) -> bool:
    """A picture the engine may fetch: an https address on a host of ``PHOTO_HOSTS``."""
    if not isinstance(url, str):
        return False
    parts = urlsplit(url)
    return parts.scheme == "https" and (parts.hostname or "") in PHOTO_HOSTS and not parts.username and parts.port in (None, 443)


class Engine:
    def __init__(
        self, diarizer: Diarizer, media_root: str = "/media", clock: Callable[[], float] = time.monotonic,
        faces: FaceReader | None = None,
    ) -> None:
        self.diarizer = diarizer
        self.media_root = media_root
        self.clock = clock
        self.faces = faces
        self.seconds_per_speech_second: float | None = None
        self._lock = threading.Lock()  # one analysis at a time: the CPU is the whole machine

    def status(self) -> dict[str, Any]:
        state, reason = self.diarizer.availability()
        answer: dict[str, Any] = {"state": state, "reason": "" if state == READY else reason}
        if state == READY:
            answer["pipeline_version"] = self._pipeline()
            usable, why = self.faces.availability() if self.faces is not None else (False, "No face reader in this engine.")
            answer["faces"] = usable  # whether the voices can be named by the faces that speak them
            if not usable:
                answer["faces_reason"] = why
            if self.seconds_per_speech_second:
                answer["seconds_per_speech_second"] = round(self.seconds_per_speech_second, 3)
        return answer

    def _pipeline(self) -> str:
        """The pipeline of the voices, and of the faces when they can be read: a machine that gains its face models makes new tracks."""
        base = self.diarizer.pipeline_version()
        if self.faces is not None and self.faces.availability()[0]:
            return f"{base}+{self.faces.version()}"
        return base

    def analyze(self, body: Any) -> dict[str, Any]:
        path, cues = self._request(body)
        cast = self._cast(body)
        state, reason = self.diarizer.availability()
        if state != READY:
            raise AnalysisError(reason or f"The engine is {state}.")
        batches = speech_batches(cues)
        speech = sum(end - start for start, end in batches)
        with self._lock:
            began = self.clock()
            found = self.diarizer.run(path, batches, [(c.n, c.start, c.end) for c in cues])
            labelled = label_cues(cues, found.segments)
            pictures: dict[str, dict[str, list[bytes]]] = {}
            votes, note = self._votes(path, cues, labelled.cues, cast, pictures)
            took = self.clock() - began
        if speech > 0 and took > 0:
            rate = took / speech
            old = self.seconds_per_speech_second
            self.seconds_per_speech_second = rate if old is None else old + SMOOTHING * (rate - old)
        clusters = [
            {
                **c, "votes": votes.get(c["label"], {}),
                "faces": {
                    name: [base64.b64encode(data).decode("ascii") for data in found]
                    for name, found in pictures.get(c["label"], {}).items()
                },
            }
            for c in labelled.clusters
        ]
        answer: dict[str, Any] = {
            "cues": labelled.cues, "clusters": clusters, "uncovered": labelled.uncovered,
            "duration": round(found.duration, 2), "pipeline_version": self._pipeline(),
        }
        if found.vectors:
            answer["embedding"] = found.embedding
            answer["vectors"] = {str(n): base64.b64encode(data).decode("ascii") for n, data in found.vectors.items()}
        if note:
            answer["faces_note"] = note  # why the voices have no votes, for whoever reads the answer
        return answer

    def _votes(
        self, path: str, cues: Sequence[Cue], labelled: Sequence[dict], cast: list[tuple[str, str]],
        pictures: dict[str, dict[str, list[bytes]]],
    ) -> tuple[dict[str, dict[str, int]], str]:
        """The names the faces that speak give to each voice: ``({label: {name: votes}}, why there are none)``. Never raises."""
        if not cast:
            return {}, "no cast was sent"
        if self.faces is None or not self.faces.availability()[0]:
            return {}, "the engine has no face models"
        try:
            people = self.faces.people(cast)
            if not people:
                return {}, "no picture of the cast showed a face"
            by_label = {c["n"]: c["label"] for c in labelled if c.get("label")}
            wanted = [cue for cue in cues if cue.n in by_label]
            tracks = self.faces.watch(path, wanted)
            return vote(by_label, tracks, people, pictures), ""
        except Exception:  # noqa: BLE001 - the faces are an extra: the voices are worth answering without them
            logging.exception("reading the faces failed; the voices are answered without names")
            return {}, "reading the faces failed"

    @staticmethod
    def _cast(body: Any) -> list[tuple[str, str]]:
        """``(name, picture address)`` of the people the worker sent that the engine may look for; the rest are left out."""
        raw = body.get("cast") if isinstance(body, dict) else None
        if not isinstance(raw, list):
            return []
        people: list[tuple[str, str]] = []
        for item in raw[:MAX_CAST]:
            if not isinstance(item, dict):
                continue
            name, url = item.get("name"), item.get("photo_url")
            if isinstance(name, str) and name.strip() and len(name) <= MAX_NAME and photo_allowed(url):
                people.append((name.strip(), url))
        return people

    def _request(self, body: Any) -> tuple[str, list[Cue]]:
        if not isinstance(body, dict):
            raise AnalysisError("The request is not a JSON object.")
        return self._media(body.get("media_path")), self._cues(body.get("cues"))

    def _media(self, value: Any) -> str:
        if not isinstance(value, str) or not value:
            raise AnalysisError("The request names no media file.")
        root = os.path.realpath(self.media_root)
        real = os.path.realpath(value)
        # realpath resolves links and "..", so a path that leaves the media root by either way is refused here.
        if os.path.commonpath([root, real]) != root:
            raise AnalysisError("The media file is not under the media folder this engine can see.")
        if not os.path.isfile(real):
            raise AnalysisError("The engine cannot see the media file: is the media folder mounted at the same path as the worker's?")
        return real

    @staticmethod
    def _cues(value: Any) -> list[Cue]:
        if not isinstance(value, list) or not value:
            raise AnalysisError("The request has no cues.")
        if len(value) > MAX_CUES:
            raise AnalysisError("The request has too many cues for one subtitle.")
        cues: list[Cue] = []
        for item in value:
            try:
                n, start, end = int(item["n"]), float(item["start"]), float(item["end"])
            except (KeyError, TypeError, ValueError):
                raise AnalysisError("A cue is not {n, start, end}.") from None
            if not (math.isfinite(start) and math.isfinite(end)) or start < 0 or end < start:
                raise AnalysisError(f"Cue {n} has a time that is not a stretch of the episode.")
            cues.append(Cue(n, start, end))
        return cues
