"""Who speaks a cue (P21, FR-22, ADR-19): the types the speaker engine's port speaks, and the pure rules around them.

The worker knows nothing of pyannote, faces or models: an optional side container (the *speaker engine*) answers two
questions over HTTP. ``status`` says whether it can work now; ``analyze`` turns one media file and the spans of the cues of
its source subtitle into a *speaker track*: one anonymous label per cue (``S1``, ``S2``, ...) and a summary of each label,
with the votes the faces of the cast gave it (P21b). This module holds those answers, why the feature may be off, the
arithmetic of what a run would cost, and the rules that turn votes and an admin's corrections into the name a cue carries
into the prompt (P21c), so the services and the adapters share one vocabulary.
"""

from __future__ import annotations

import hashlib
import json
import math
from array import array
from dataclasses import dataclass
from typing import Iterable, Sequence

# What the status of the engine can be (FR-22.1). Anything but ``ready`` switches the **Detect speakers** setting off in the
# console, with the reason, and queues no job.
READY, DISABLED, NO_ENGINE, MODEL_MISSING, UNSUPPORTED, UNHEALTHY = (
    "ready", "disabled", "no_engine", "model_missing", "unsupported", "unhealthy",
)
STATES = (READY, DISABLED, NO_ENGINE, MODEL_MISSING, UNSUPPORTED, UNHEALTHY)

# The sentence an admin reads for each state that is not ``ready`` (the engine may add its own detail after it).
REASONS = {
    DISABLED: "Detect speakers is switched off in Settings.",
    NO_ENGINE: "No speaker engine is set up. Enter its address in Settings once the speaker-engine container runs.",
    MODEL_MISSING: "The speaker engine has no model. Put the pyannote model in its /models folder.",
    UNSUPPORTED: "This machine does not meet the speaker engine's requirements.",
    UNHEALTHY: "The speaker engine does not answer.",
}

# How a job that translates waits for the track of its episode (FR-22.4), and the cues that make a speech batch: a cue that
# starts less than ``BATCH_GAP`` seconds after the one before it belongs to the same batch, which is padded by ``BATCH_PAD``.
# The engine batches the same way (it only diarizes the speech), so the estimate counts the same seconds.
BATCH_GAP = 1.5
BATCH_PAD = 0.5
# When the faces' votes name a voice (``speaker_min_votes``, ``speaker_min_share``), and how long a name an admin types may be.
DEFAULT_MIN_VOTES = 2
DEFAULT_MIN_SHARE = 0.5
MAX_NAME = 60
# Seconds of CPU the engine spends on one second of speech, when the engine does not say (spike of 2026-12-17: 385 s for the
# 1160 s of speech of a 22-minute episode on a 16-thread laptop).
DEFAULT_SECONDS_PER_SPEECH_SECOND = 0.33


@dataclass(frozen=True)
class SpeakerStatus:
    """Whether the engine can work now. ``reason`` is a sentence for the admin ("" when ``ready``);
    ``pipeline_version`` names the engine's pipeline, so a better one makes tracks to be made again;
    ``seconds_per_speech_second`` is how long it takes on this machine (None: not measured, a default is used)."""

    state: str = NO_ENGINE
    reason: str = ""
    pipeline_version: str = ""
    seconds_per_speech_second: float | None = None

    @property
    def ready(self) -> bool:
        return self.state == READY


@dataclass(frozen=True)
class CueSpan:
    """What the engine is told of a cue: its place in the subtitle and when it is on screen. No text ever leaves the worker."""

    n: int
    start: float
    end: float


@dataclass(frozen=True)
class CueSpeaker:
    """Who speaks cue ``n``: an anonymous label (``S1``...), or ``""`` when no voice covered the cue. ``confidence`` is the
    share of the cue's speech time the label held."""

    n: int
    label: str = ""
    confidence: float = 0.0


@dataclass(frozen=True)
class CastRef:
    """One person the engine may recognise by face (P21b, ADR-19 point 4): the *character* name the translation uses, the actor
    and where the engine fetches a picture of the actor. The worker reads them from TMDB; the engine never calls TMDB."""

    name: str
    actor: str = ""
    photo_url: str = ""


@dataclass(frozen=True)
class SpeakerCluster:
    """One voice of the episode: its label, how many cues carry it and how many seconds it speaks. ``votes`` are the names the
    faces that moved their lips during the cues of this voice were recognised as, ``(name, count)`` most votes first; empty
    when the engine saw no face, or no cast was given (a cartoon): the voice then stays anonymous."""

    label: str
    cues: int = 0
    seconds: float = 0.0
    votes: tuple[tuple[str, int], ...] = ()
    # ``(name, (jpeg, ...))``: a picture or two of each voted person as the engine saw them speaking (P22b). Set on an answer of
    # the engine and kept in its own table; a track read back from the database does not carry them.
    faces: tuple[tuple[str, tuple[bytes, ...]], ...] = ()


@dataclass(frozen=True)
class SpeakerResult:
    """What ``analyze`` answers. ``uncovered`` is the share of the cues no voice covered: a large one says the subtitle is
    not of this cut of the video (FR-22, risk of a timing mismatch). ``duration`` is the length of the media in seconds."""

    cues: tuple[CueSpeaker, ...] = ()
    clusters: tuple[SpeakerCluster, ...] = ()
    uncovered: float = 0.0
    duration: float = 0.0
    # The voice of single cues (P22c2): ``(n, packed float32 vector)``, unit length, and the name of the model that made them
    # (only vectors of one model can be compared). Set on an answer of the engine and kept in their own table, like the faces.
    vectors: tuple[tuple[int, bytes], ...] = ()
    embedding: str = ""


@dataclass(frozen=True)
class VoiceSampleVector:
    """A line the admin confirmed, as the match by voice reads it: who, the vector, and the episode it is from."""

    name: str
    vector: bytes
    unit_id: int
    n: int = 0


@dataclass(frozen=True)
class SpeakerTrack:
    """A stored result: keyed by the episode, the sha256 of the source subtitle, the media file and the pipeline, so the same
    key is never computed twice (FR-22.5). Immutable."""

    unit_id: int
    source_sha256: str
    media_fingerprint: str
    pipeline_version: str
    result: SpeakerResult
    created_at: float = 0.0
    track_id: int = 0  # the row of the table, 0 before it is stored: the names an admin gave are kept against it


class SpeakerEngineError(RuntimeError):
    """The engine could not analyze a file. The message is a sentence for the admin; it never holds an address or a path
    outside the media."""


def media_fingerprint(size: int, mtime: float) -> str:
    """Identifies a media file without reading it: a file that was replaced has another size or modification time."""
    return f"{int(size)}:{int(mtime)}"


def speech_batches(spans: Iterable[CueSpan], *, gap: float = BATCH_GAP, pad: float = BATCH_PAD) -> list[tuple[float, float]]:
    """The stretches of the episode where someone speaks: consecutive cues closer than ``gap`` seconds form one batch, padded
    by ``pad`` on both sides, and batches that touch after padding are one. ``(start, end)`` seconds, in time order."""
    ordered = sorted(spans, key=lambda s: (s.start, s.end))
    raw: list[list[float]] = []
    for span in ordered:
        if raw and span.start - raw[-1][1] <= gap:
            raw[-1][1] = max(raw[-1][1], span.end)
        else:
            raw.append([span.start, span.end])
    merged: list[list[float]] = []
    for start, end in raw:
        start, end = max(0.0, start - pad), end + pad
        if merged and start <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], end)
        else:
            merged.append([start, end])
    return [(a, b) for a, b in merged]


def speech_seconds(spans: Iterable[CueSpan]) -> float:
    """Seconds of speech the engine would work on for these cues."""
    return sum(end - start for start, end in speech_batches(spans))


def estimated_seconds(spans: Sequence[CueSpan], status: SpeakerStatus | None = None) -> float:
    """How long ``analyze`` is expected to take for these cues, from the engine's own measure when it gave one."""
    rate = status.seconds_per_speech_second if status is not None and status.seconds_per_speech_second else DEFAULT_SECONDS_PER_SPEECH_SECOND
    return speech_seconds(spans) * rate


@dataclass(frozen=True)
class VoiceSample:
    """One cue a voice speaks, for the admin to hear in their head before naming it: where it is and what it says."""

    n: int
    start: float
    timecode: str
    text: str
    end: float = 0.0


@dataclass(frozen=True)
class VoiceLine(VoiceSample):
    """A cue of a voice with the name the admin gave this cue alone (``None``: it follows the voice), P22c."""

    name: str | None = None
    by_voice: str | None = None  # the name the match by voice gave this cue (P22c2)


@dataclass(frozen=True)
class Voice:
    """One voice of an episode as the page of the episode shows it (P21b, FR-22.6). ``votes`` are what the faces said;
    ``auto_name`` is the name they gave it when they were sure enough (``""`` otherwise); ``manual`` is what the admin set
    (None: nothing, ``""``: made anonymous on purpose); ``name`` is what the prompt calls the voice, ``label`` when nobody
    named it."""

    label: str
    cues: int = 0
    seconds: float = 0.0
    votes: tuple[tuple[str, int], ...] = ()
    auto_name: str = ""
    manual: str | None = None
    name: str = ""
    samples: tuple[VoiceSample, ...] = ()
    unsure: bool = False  # the admin answered "Not sure": its cues carry no label into the prompt
    split: int = 0  # cues of this voice that have a name of their own
    by_voice: int = 0  # cues of this voice that were named by matching their voice (P22c2)

    @property
    def named(self) -> bool:
        return self.name != self.label


@dataclass(frozen=True)
class SpeakersOfUnit:
    """The speaker track of an episode as its page shows it. ``track`` is False while there is none (the page then says it is
    made when the episode is translated); ``cast`` is the characters the admin can pick a name from."""

    track: bool = False
    enabled: bool = True
    voices: tuple[Voice, ...] = ()
    cast: tuple[str, ...] = ()
    uncovered: float = 0.0
    pipeline_version: str = ""
    created_at: float = 0.0
    min_votes: int = DEFAULT_MIN_VOTES
    min_share: float = DEFAULT_MIN_SHARE


def clean_voice_name(raw: object) -> str:
    """The name an admin typed for a voice: one line, no control characters, at most 60 characters. ``""`` is allowed (it makes
    the voice anonymous)."""
    text = " ".join(str(raw or "").split())
    text = "".join(ch for ch in text if ch.isprintable())
    return text[:MAX_NAME]


# -- who a voice is called (P21b, P21c) ----------------------------------------------------------------------------------------


def auto_name(cluster: SpeakerCluster, min_votes: int = DEFAULT_MIN_VOTES, min_share: float = DEFAULT_MIN_SHARE) -> str:
    """The name the faces gave a voice, or ``""`` when they were not sure: the name with the most votes takes it only with at
    least ``min_votes`` of them and ``min_share`` of all the votes the voice got (FR-22.6). A tie has no name."""
    votes = sorted(((n, c) for n, c in cluster.votes if n and c > 0), key=lambda v: -v[1])
    if not votes:
        return ""
    total = sum(c for _, c in votes)
    name, count = votes[0]
    if len(votes) > 1 and votes[1][1] == count:
        return ""
    return name if count >= max(1, min_votes) and count / total >= min_share else ""


def voice_names(
    clusters: Iterable[SpeakerCluster], corrections: dict[str, str] | None = None,
    min_votes: int = DEFAULT_MIN_VOTES, min_share: float = DEFAULT_MIN_SHARE,
) -> dict[str, str]:
    """What each voice is called in the prompt, by label: the admin's correction first (a name; ``""`` means the admin made the
    voice anonymous), then the name of the faces when they were sure, else the label itself (``S1``). FR-22.6, FR-22.7."""
    corrections = corrections or {}
    out: dict[str, str] = {}
    for cluster in clusters:
        if cluster.label in corrections:
            out[cluster.label] = corrections[cluster.label].strip() or cluster.label
        else:
            out[cluster.label] = auto_name(cluster, min_votes, min_share) or cluster.label
    return out


def cue_labels(
    result: SpeakerResult, names: dict[str, str], total: int,
    unsure: Iterable[str] = (), cue_names: dict[int, str] | None = None,
    matches: dict[int, str] | None = None, manual: Iterable[str] = (),
) -> list[str]:
    """One label per cue of the subtitle (``total`` cues), in order: the name of the voice that speaks it, ``""`` where no voice
    covered the cue. This is what the bundle carries (FR-22.7). A cue with a name of its own has that one; a cue of a voice in
    ``unsure`` has none, so the prompt does not claim that its lines are one person's (FR-23.4).

    In order (FR-23.8): the name of the cue, the name the admin gave the voice (the voices in ``manual``), the match by voice
    (``matches``), the name of the faces, the label.

    A voice with a line that carries a name of its own (by hand or by the match) has no anonymous label left: its other
    lines carry nothing, because the prompt takes two different labels for two people (D-28)."""
    by_cue = {c.n: c.label for c in result.cues if c.label}
    cue_names, silent = cue_names or {}, set(unsure)
    matches, typed = matches or {}, set(manual)
    split = {by_cue.get(n, "") for n in cue_names} | {by_cue[n] for n in matches if n in by_cue and by_cue[n] not in typed}
    out: list[str] = []
    for n in range(1, total + 1):
        label = by_cue.get(n, "")
        if n in cue_names:
            out.append(cue_names[n])
        elif n in matches and label and label not in typed:
            out.append(matches[n])
        else:
            name = names.get(label, label)
            out.append("" if label in silent or (label in split and name == label) else name)
    return out


def labels_fingerprint(labels: Iterable[str]) -> str:
    """A short digest of the labels of an episode, ``""`` when there are none: it joins the hash of what a translation was
    made from, so a labelled translation is not served from an unlabelled one and the other way round (NFR-3). An episode with
    no labels hashes as it did before labels existed."""
    items = list(labels)
    if not any(items):
        return ""
    return hashlib.sha256(json.dumps(items, ensure_ascii=False).encode("utf-8")).hexdigest()[:16]


def reason_for(state: str, detail: str = "") -> str:
    """The sentence for a state that is not ``ready``, with the engine's own detail after it."""
    base = REASONS.get(state, "")
    return f"{base} {detail}".strip() if detail and detail not in base else base


# -- matching the voice of a line (P22c2, FR-23.8, ADR-21) ------------------------------------------------------------------

# A line is named by its voice only when it sounds enough like one actor and clearly more like them than like the next one.
# Measured on two real episodes of one series (D-29): 0.35 names fewer lines than 0.25 and far fewer of them wrongly when a
# speaker has no sample yet (D-32).
MATCH_MIN_SIMILARITY = 0.35
MATCH_MIN_LEAD = 0.05
ASK_PER_PERSON = 3  # lines of one person the admin is asked to confirm
CHECK_LINES = 5  # the least certain answers, the one round of checking (D-28)
CLEAN_SECONDS = 1.5  # a line asked about is at least this long ...
CLEAN_CONFIDENCE = 0.8  # ... and mostly one voice


def pack_vector(values: Iterable[float]) -> bytes:
    """A voice vector scaled to unit length, as float32 bytes: what the table holds."""
    numbers = [float(v) for v in values]
    norm = math.sqrt(sum(v * v for v in numbers))
    if not math.isfinite(norm) or norm <= 0:
        return b""
    return array("f", (v / norm for v in numbers)).tobytes()


def unpack_vector(data: bytes) -> array:
    out = array("f")
    out.frombytes(data)
    return out


@dataclass(frozen=True)
class Match:
    """The actor a line sounds most like: the similarity, and the lead over the second one."""

    name: str
    similarity: float
    lead: float
    others: tuple[str, ...] = ()
    """The next actors the line sounds like, closest first: offered beside ``name``."""

    @property
    def clear(self) -> bool:
        return self.similarity >= MATCH_MIN_SIMILARITY and self.lead >= MATCH_MIN_LEAD


def match_voices(vectors: dict[int, bytes], samples: dict[str, list[bytes]]) -> dict[int, Match]:
    """Each line against the average of each actor's confirmed lines. Cosine, on unit vectors."""
    references: list[tuple[str, list[float]]] = []
    for name, packed in samples.items():
        rows = [unpack_vector(p) for p in packed]
        if not rows:
            continue
        total = [sum(column) for column in zip(*rows)]
        norm = math.sqrt(sum(v * v for v in total))
        if norm > 0:
            references.append((name, [v / norm for v in total]))
    out: dict[int, Match] = {}
    if not references:
        return out
    for n, data in vectors.items():
        vector = unpack_vector(data)
        scores = sorted(
            ((sum(a * b for a, b in zip(vector, ref)), name) for name, ref in references if len(ref) == len(vector)),
            reverse=True,
        )
        if not scores:
            continue
        best, name = scores[0]
        out[n] = Match(
            name, best, best - scores[1][0] if len(scores) > 1 else best, tuple(other for _, other in scores[1:SUGGESTIONS]),
        )
    return out


SUGGESTIONS = 3  # names offered with one tap under a line; everyone else is in the picker


def suggest_names(*groups: Iterable[str], count: int = SUGGESTIONS) -> tuple[str, ...]:
    """The first ``count`` different names of the groups, best group first. An empty name is skipped."""
    return tuple(dict.fromkeys(name for group in groups for name in group if name))[:count]


@dataclass(frozen=True)
class MatchPlan:
    """What matching would do to an episode: the lines it names (``n -> Match``), those whose answer is not what the faces
    said, those that sound like nobody clearly, and lines of a voice the admin named that sound like someone else."""

    named: dict[int, Match]
    differs: dict[int, Match]
    unclear: tuple[int, ...]
    doubts: dict[int, Match]


def plan_matches(
    result: SpeakerResult, matches: dict[int, Match], faces: dict[str, str], manual: dict[str, str],
    cue_names: dict[int, str],
) -> MatchPlan:
    """``faces`` is the name the faces gave each voice (``""`` when unsure), ``manual`` what the admin called voices. A line
    that has its own name, or whose voice the admin named, is left alone; an answer against the faces is not applied."""
    named: dict[int, Match] = {}
    differs: dict[int, Match] = {}
    doubts: dict[int, Match] = {}
    unclear: list[int] = []
    for cue in result.cues:
        if not cue.label or cue.n in cue_names:
            continue
        found = matches.get(cue.n)
        if cue.label in manual:
            if found is not None and found.clear and manual[cue.label] and found.name != manual[cue.label]:
                doubts[cue.n] = found
        elif found is None or not found.clear:
            unclear.append(cue.n)
        elif faces.get(cue.label) and faces[cue.label] != found.name:
            differs[cue.n] = found
        else:
            named[cue.n] = found
    return MatchPlan(named, differs, tuple(unclear), doubts)


def is_music(text: str) -> bool:
    """A cue that is only sung or played: every line with words carries a music mark. Nobody is asked about it (D-28)."""
    worded = [line for line in text.splitlines() if any(ch.isalnum() or ch in "\u266a\u266b" for ch in line)]
    return bool(worded) and all("\u266a" in line or "\u266b" in line for line in worded)


def spread(numbers: Sequence[int], count: int) -> list[int]:
    """Up to ``count`` of the numbers, from all over the list (different scenes)."""
    if len(numbers) <= count:
        return list(numbers)
    step = (len(numbers) - 1) / max(1, count - 1)
    return [numbers[round(i * step)] for i in range(count)]
