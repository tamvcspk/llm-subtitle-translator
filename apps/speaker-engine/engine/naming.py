"""Who a voice is, from the faces that speak while it does (P21b, FR-22.2 b-d, ADR-19 point 3). Pure: no model, no image, no numpy.

The face reader (``faces.py``) turns the picture of each cue into *tracks*: a face followed through the frames of one cue, with
the opening of its mouth in each frame and an embedding of how it looks. This module decides, from those and from the embeddings
of the cast's photos:

1. which track of a cue is the one speaking (the mouth that moves most, clearly more than the others);
2. who every face of the episode is: the tracks are grouped by likeness (average-linkage clustering) and a group is named by the
   cast person its faces look most like, if clearly more than the next one;
3. the votes: each cue whose speaking face has a name is one vote of that name for the voice that speaks the cue.

The worker keeps the votes and decides, with its own thresholds, whether a voice takes a name. The numbers below are the ones the
spike of 2026-12-17 measured on a real episode (P21-NOTES section 11); a different series may want others.
"""

from __future__ import annotations

import heapq
import math
from collections import Counter
from dataclasses import dataclass
from typing import Mapping, Sequence

CLUSTER_DISTANCE = 0.6  # two groups of faces further apart than this (cosine distance, average linkage) are not one person
MIN_CLUSTER_TRACKS = 8  # a group of fewer faces is not named: it is too little to tell who it is
MIN_SIMILARITY = 0.25  # a group is named only when it looks at least this much like someone of the cast
MIN_MARGIN = 0.15  # ... and this much more than like the next one
MIN_MOTION = 0.25  # the mouth of the speaking face moves at least this much (std / mean of its opening) ...
MOTION_MARGIN = 0.08  # ... and clearly more than every other face of the cue


@dataclass(frozen=True)
class Track:
    """One face followed through the frames of one cue: ``opening`` is how open the mouth was in each frame; ``embedding`` is
    how the face looks (a unit vector), or None when it was too small to tell. ``picture`` is a small JPEG of it and ``height``
    how tall the face was, so the clearest one can be shown to the admin."""

    opening: tuple[float, ...] = ()
    embedding: tuple[float, ...] | None = None
    picture: bytes | None = None
    height: float = 0.0


PICTURES_PER_NAME = 2


def motion(opening: Sequence[float]) -> float:
    """How much a mouth moves: the spread of its opening relative to its mean. 0 for fewer than 3 frames, where nothing can be told."""
    if len(opening) < 3:
        return 0.0
    mean = sum(opening) / len(opening)
    spread = math.sqrt(sum((v - mean) ** 2 for v in opening) / len(opening))
    return spread / (mean + 1e-6)


def speaking_track(tracks: Sequence[Track]) -> int | None:
    """The index of the track of a cue whose mouth speaks: it has an embedding, moves at least ``MIN_MOTION`` and, when there are
    other faces, clearly more than any of them. None when no face qualifies: a cue then gives no vote (a voice-over, a back turned)."""
    scored = sorted(((motion(t.opening), i) for i, t in enumerate(tracks) if t.embedding is not None), reverse=True)
    if not scored:
        return None
    best, index = scored[0]
    if best < MIN_MOTION or (len(scored) > 1 and best - scored[1][0] < MOTION_MARGIN):
        return None
    return index


def similarities(vectors: Sequence[Sequence[float]]) -> list[list[float]]:
    """``vectors[i] . vectors[j]`` for every pair. With numpy (the engine image has it) it is one matrix product; without, plain loops."""
    try:
        import numpy as np
    except ImportError:
        return [[sum(a * b for a, b in zip(u, v)) for v in vectors] for u in vectors]
    matrix = np.asarray(vectors, dtype=float)
    return (matrix @ matrix.T).tolist()


def group_faces(vectors: Sequence[Sequence[float]], max_distance: float = CLUSTER_DISTANCE) -> list[int]:
    """Group faces by likeness: average-linkage agglomerative clustering on the cosine distance, merging until the closest two
    groups are further apart than ``max_distance``. Returns a group number for each vector, from 0, in order of first appearance."""
    count = len(vectors)
    if count == 0:
        return []
    sim = similarities(vectors)
    distance: dict[int, dict[int, float]] = {i: {j: 1.0 - sim[i][j] for j in range(count) if j != i} for i in range(count)}
    size = {i: 1 for i in range(count)}
    members: dict[int, list[int]] = {i: [i] for i in range(count)}
    heap = [(distance[i][j], i, j) for i in range(count) for j in range(i + 1, count)]
    heapq.heapify(heap)
    fresh = count
    while heap:
        d, a, b = heapq.heappop(heap)
        if a not in distance or b not in distance:
            continue  # one of them was merged into something else since this pair was pushed
        if d > max_distance:
            break
        merged, na, nb = fresh, size[a], size[b]
        fresh += 1
        distance[merged] = {}
        for other in distance[a].keys() & distance[b].keys():
            if other in (a, b):
                continue
            # The average over all pairs between the new group and ``other`` (Lance-Williams for average linkage).
            value = (na * distance[a][other] + nb * distance[b][other]) / (na + nb)
            distance[merged][other] = distance[other][merged] = value
            heapq.heappush(heap, (value, other, merged))
        for gone in (a, b):
            for other in distance[gone]:
                distance[other].pop(gone, None)
            del distance[gone]
        size[merged] = na + nb
        members[merged] = members.pop(a) + members.pop(b)
    numbers: dict[int, int] = {}
    labels = [0] * count
    for group, indexes in sorted(members.items(), key=lambda item: min(item[1])):
        numbers[group] = len(numbers)
        for i in indexes:
            labels[i] = numbers[group]
    return labels


def name_groups(
    vectors: Sequence[Sequence[float]], labels: Sequence[int], people: Mapping[str, Sequence[Sequence[float]]],
    min_tracks: int = MIN_CLUSTER_TRACKS,
) -> dict[int, str]:
    """The name of each group of faces that is big enough and clearly looks like one person of the cast: for each person, the
    mean over the group's faces of their best match among that person's photos; the best person wins if above ``MIN_SIMILARITY``
    and ``MIN_MARGIN`` ahead of the second."""
    names = [n for n, photos in people.items() if photos]
    if not names:
        return {}
    by_group: dict[int, list[int]] = {}
    for i, group in enumerate(labels):
        by_group.setdefault(group, []).append(i)
    found: dict[int, str] = {}
    for group, indexes in by_group.items():
        if len(indexes) < min_tracks:
            continue
        scores = []
        for name in names:
            best = [max(sum(a * b for a, b in zip(vectors[i], photo)) for photo in people[name]) for i in indexes]
            scores.append((sum(best) / len(best), name))
        scores.sort(reverse=True)
        top = scores[0]
        if top[0] >= MIN_SIMILARITY and (len(scores) < 2 or top[0] - scores[1][0] >= MIN_MARGIN):
            found[group] = top[1]
    return found


def vote(
    cue_labels: Mapping[int, str], tracks_by_cue: Mapping[int, Sequence[Track]], people: Mapping[str, Sequence[Sequence[float]]],
    pictures: dict[str, dict[str, list[bytes]]] | None = None,
) -> dict[str, dict[str, int]]:
    """``{voice label: {name: votes}}``: every cue with a voice, a speaking face and a named group of faces is one vote of that
    name for the voice. A voice nobody voted for is not in the answer (it stays anonymous). ``pictures``, when given, is filled
    with ``{voice label: {name: [JPEG, ...]}}``: the tallest ``PICTURES_PER_NAME`` faces behind those votes."""
    located = [(n, i) for n, tracks in tracks_by_cue.items() for i, t in enumerate(tracks) if t.embedding is not None]
    if not located or not people:
        return {}
    vectors = [tracks_by_cue[n][i].embedding for n, i in located]
    labels = group_faces(vectors)
    group_of = dict(zip(located, labels))
    group_name = name_groups(vectors, labels, people)
    votes: dict[str, Counter[str]] = {}
    seen: dict[tuple[str, str], list[tuple[float, bytes]]] = {}
    for n, label in cue_labels.items():
        tracks = tracks_by_cue.get(n)
        if not label or not tracks:
            continue
        index = speaking_track(tracks)
        if index is None:
            continue
        name = group_name.get(group_of.get((n, index), -1))
        if name:
            votes.setdefault(label, Counter())[name] += 1
            if tracks[index].picture:
                seen.setdefault((label, name), []).append((tracks[index].height, tracks[index].picture))
    if pictures is not None:
        for (label, name), found in seen.items():
            best = sorted(found, key=lambda item: -item[0])[:PICTURES_PER_NAME]
            pictures.setdefault(label, {})[name] = [picture for _, picture in best]
    return {label: dict(counter.most_common()) for label, counter in votes.items()}
