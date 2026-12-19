"""The arithmetic of speaker detection, with no model and no audio: speech batches, the time map of the batches glued together,
and the label of each cue (P21a, FR-22, ADR-19).

The engine diarizes only the stretches where the subtitle says someone speaks. Those stretches are cut out of the audio and
glued into one signal, so the voices keep one identity over the whole episode (one call, not one per batch); the segments
pyannote finds are then mapped back to the episode's own clock. A cue's speaker is the voice that holds most of its time.
The names are anonymous (``S1``, ``S2``, ... in the order the voices first speak a cue).

This file imports the standard library only, so it is tested without torch.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from typing import Iterable, Sequence

# Cues that start less than GAP seconds after the one before share a batch, which is padded by PAD. The worker's
# ``domain/speakers.py`` batches the same way to estimate the time; keep the two in step.
BATCH_GAP = 1.5
BATCH_PAD = 0.5


@dataclass(frozen=True)
class Cue:
    n: int
    start: float
    end: float


@dataclass(frozen=True)
class Segment:
    """Someone speaks from ``start`` to ``end`` (seconds of the episode); ``speaker`` is the diarizer's own raw name."""

    start: float
    end: float
    speaker: str


@dataclass(frozen=True)
class Placed:
    """Where one batch lies: ``[glued_start, glued_end)`` of the glued signal is ``[start, ...)`` of the episode."""

    glued_start: float
    glued_end: float
    start: float


def speech_batches(cues: Iterable[Cue], gap: float = BATCH_GAP, pad: float = BATCH_PAD) -> list[tuple[float, float]]:
    """The stretches of the episode where someone speaks, padded, in time order; batches that touch after padding are one."""
    ordered = sorted(cues, key=lambda c: (c.start, c.end))
    raw: list[list[float]] = []
    for cue in ordered:
        if raw and cue.start - raw[-1][1] <= gap:
            raw[-1][1] = max(raw[-1][1], cue.end)
        else:
            raw.append([cue.start, cue.end])
    merged: list[list[float]] = []
    for start, end in raw:
        start, end = max(0.0, start - pad), end + pad
        if merged and start <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], end)
        else:
            merged.append([start, end])
    return [(a, b) for a, b in merged]


def glue_layout(batches: Sequence[tuple[float, float]], duration: float) -> list[Placed]:
    """Where each batch lies in the glued signal. A batch is cut at the end of the media; one wholly past it is left out."""
    placed: list[Placed] = []
    at = 0.0
    for start, end in batches:
        end = min(end, duration)
        if end <= start:
            continue
        placed.append(Placed(at, at + (end - start), start))
        at += end - start
    return placed


def to_episode_time(segments: Iterable[Segment], layout: Sequence[Placed]) -> list[Segment]:
    """Segments found in the glued signal, as stretches of the episode. A segment that crosses a join is split there."""
    out: list[Segment] = []
    for seg in segments:
        for place in layout:
            lo, hi = max(seg.start, place.glued_start), min(seg.end, place.glued_end)
            if hi > lo:
                out.append(Segment(place.start + (lo - place.glued_start), place.start + (hi - place.glued_start), seg.speaker))
    return out


@dataclass(frozen=True)
class Labelled:
    cues: list[dict]
    clusters: list[dict]
    uncovered: float


def label_cues(cues: Sequence[Cue], segments: Sequence[Segment]) -> Labelled:
    """The voice that holds most of each cue, renamed ``S1``... in the order the voices first speak a cue.

    ``confidence`` is that voice's share of the speech heard inside the cue. A cue no voice overlaps has the label ``""`` and
    counts toward ``uncovered``. ``clusters`` has one line per named voice: the cues it carries and its seconds in those cues."""
    winners: dict[int, tuple[str, float]] = {}
    seconds: Counter[str] = Counter()
    for cue in cues:
        held: Counter[str] = Counter()
        for seg in segments:
            overlap = min(seg.end, cue.end) - max(seg.start, cue.start)
            if overlap > 0:
                held[seg.speaker] += overlap
        if held:
            speaker, time = held.most_common(1)[0]
            winners[cue.n] = (speaker, time / sum(held.values()))
            seconds[speaker] += time
    names: dict[str, str] = {}
    for cue in cues:
        raw = winners.get(cue.n, ("", 0.0))[0]
        if raw and raw not in names:
            names[raw] = f"S{len(names) + 1}"
    answer: list[dict] = []
    counted: Counter[str] = Counter()
    for cue in cues:
        raw, share = winners.get(cue.n, ("", 0.0))
        label = names.get(raw, "")
        if label:
            counted[label] += 1
        answer.append({"n": cue.n, "label": label, "confidence": round(share, 3)})
    clusters = [
        {"label": label, "cues": counted[label], "seconds": round(seconds[raw], 2)}
        for raw, label in sorted(names.items(), key=lambda item: int(item[1][1:]))
    ]
    uncovered = (len(cues) - sum(counted.values())) / len(cues) if cues else 0.0
    return Labelled(answer, clusters, round(uncovered, 3))
