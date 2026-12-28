"""Naming lines by their voice (P22c2, FR-23.8, ADR-21): the lines the admin confirmed one by one are the samples of each actor,
shared by the episodes of a series, and every other line is compared with them. A mixin of ``SpeakerService``. No model call, no
job (except ``find_voices``, which queues the ``speakers`` job again); names are written only by ``apply_voice_match``.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from subcore import srt

from ..domain.speakers import (
    ASK_PER_PERSON, CHECK_LINES, CLEAN_CONFIDENCE, CLEAN_SECONDS, MatchPlan, SpeakerTrack, VoiceSample, auto_name,
    clean_voice_name, cue_labels, is_music, match_voices, plan_matches, spread, suggest_names, voice_names,
)

GROUP_LINES = 2  # lines to hear of a group where the picture and the voice disagree
SAMPLE_LINES = 20  # confirmed lines of a recognised person the answer carries
LIKELY = 2  # people a voice nobody could place sounds most like


@dataclass(frozen=True)
class AskLine:
    cue: VoiceSample
    label: str
    name: str
    suggestions: tuple[str, ...] = ()


@dataclass(frozen=True)
class Portrait:
    """A person the admin may pick, and which pictures there are of them."""

    name: str
    episode: bool
    """A face the engine cut from this episode."""
    cast: bool
    """The actor's picture from TMDB."""


@dataclass(frozen=True)
class AskPerson:
    name: str
    confirmed: int
    lines: tuple[AskLine, ...]


@dataclass(frozen=True)
class Group:
    """Lines of one voice where the faces say one person and the voice sounds like another: answered at once."""

    label: str
    picture: str
    voice: str
    count: int
    lines: tuple[AskLine, ...]


@dataclass(frozen=True)
class SampleLine:
    """A confirmed line of another episode that serves as a sample: what the admin can take back."""

    unit_id: int
    label: str
    cue: VoiceSample
    episode: str


@dataclass(frozen=True)
class Recognised:
    name: str
    samples: tuple[SampleLine, ...]


@dataclass(frozen=True)
class Unplaced:
    """A voice the flow could not name: nobody answered it, the faces were not sure and half its lines or more have no name."""

    label: str
    lines: int
    unnamed: int
    matched: int
    likely: tuple[str, ...]


@dataclass(frozen=True)
class VoiceMatch:
    track: bool = False
    vectors: bool = False
    available: bool = False
    lines: int = 0
    confirmed: int = 0
    named: int = 0
    differs: int = 0
    unclear: int = 0
    applied: int = 0
    changed: bool = False
    cast: tuple[str, ...] = ()
    people: tuple[str, ...] = ()
    recognised: tuple[Recognised, ...] = ()
    ask: tuple[AskPerson, ...] = ()
    check: tuple[AskLine, ...] = ()
    groups: tuple[Group, ...] = ()
    unplaced: tuple[Unplaced, ...] = ()
    total: int = 0
    by_you: int = 0
    by_picture: int = 0
    unnamed: int = 0
    labels: tuple[str, ...] = ()
    """What a translation would be given after an apply; compared with the current translation, not sent to the page."""
    portraits: tuple[Portrait, ...] = ()


def _two_speakers(text: str) -> bool:
    return sum(1 for line in text.splitlines() if line.lstrip().startswith("-")) >= 2


class EnrollmentMixin:
    def voice_match(self, unit: Any, job: dict[str, Any] | None = None) -> VoiceMatch:
        return self._voice_match(unit, job)[0]

    def apply_voice_match(self, unit: Any, job: dict[str, Any] | None = None) -> VoiceMatch:
        """Name the lines the match is sure of. Replaces an earlier apply; the admin's names are never touched."""
        view, track, plan = self._voice_match(unit, job)
        if track is None or not view.vectors:
            raise LookupError("this episode has no voices of single lines yet")
        if not view.available and not view.applied:
            raise ValueError("confirm at least one line first")
        self.store.set_speaker_matches(track.track_id, {n: m.name for n, m in plan.named.items()})
        self.telemetry.event(
            "speakers.matched", unit_id=unit.id, reason=f"{len(plan.named)} line(s) named by their voice",
            named=len(plan.named), differs=len(plan.differs), unclear=len(plan.unclear),
        )
        return self.voice_match(unit, job)

    def undo_voice_match(self, unit: Any) -> None:
        track, _ = self._track_of(unit)
        if track is None:
            raise LookupError("this episode has no speaker track yet")
        self.store.set_speaker_matches(track.track_id, {})
        self.store.clear_speaker_group_names(track.track_id)

    def name_group(
        self, unit: Any, label: str, voice: str, name: object, job: dict[str, Any] | None = None,
    ) -> VoiceMatch:
        """One answer for the lines of voice ``label`` that sound like ``voice`` against the faces. No line becomes a sample."""
        _, track, plan = self._voice_match(unit, job)
        cleaned = clean_voice_name(name)
        if not cleaned:
            raise ValueError("name must not be empty")
        lines = [n for n, m in plan.differs.items() if m.name == voice and track is not None
                 and any(c.n == n and c.label == label for c in track.result.cues)]
        if track is None or not lines:
            raise LookupError("no such group of lines any more")
        for n in lines:
            self.store.set_speaker_cue_name(track.track_id, n, cleaned, sample=False)
        return self.voice_match(unit, job)

    def find_voices(self, unit: Any, job: dict[str, Any] | None = None) -> tuple[str, bool]:
        status = self.status(fresh=True)
        if not status.ready:
            raise ValueError(status.reason or status.state)
        if self.enqueue is None or not unit.source_path or not unit.video_path:
            raise LookupError("the media file or the source subtitle of this episode is not there")
        return self.enqueue({
            "unit_id": unit.id, "source_path": unit.source_path, "video_path": unit.video_path, "label": Path(unit.source_path).stem,
            "title": unit.title, **(job or {}),
        })

    def _voice_match(
        self, unit: Any, job: dict[str, Any] | None,
    ) -> tuple[VoiceMatch, SpeakerTrack | None, MatchPlan]:
        empty = MatchPlan({}, {}, (), {})
        track, cues = self._track_of(unit)
        if track is None:
            return VoiceMatch(), None, empty
        cast = self._cast(job)
        lines = sum(1 for c in track.result.cues if c.label)
        vectors = self.store.speaker_vectors(track.track_id)
        min_votes, min_share = self.thresholds()
        faces = {c.label: auto_name(c, min_votes, min_share) for c in track.result.clusters}
        manual = self.store.speaker_names(track.track_id)
        own = self.store.speaker_cue_names(track.track_id)
        grouped = self.store.speaker_group_lines(track.track_id)
        voted = [name for c in track.result.clusters for name, _ in c.votes]
        total = len(cues)
        music = {n for n, cue in enumerate(cues, start=1) if is_music(cue.text)}
        labels = {c.n: c.label for c in track.result.cues}
        samples = [
            s for s in (self.store.voice_samples(unit.id, track.result.embedding) if vectors else [])
            if not (s.unit_id == unit.id and s.n in music)
        ]
        # Who may speak in this episode: its cast, the faces seen and the names the admin used here. Without any of the first
        # (no TMDB), everyone the series has samples of.
        episode = set(cast) | set(voted) | set(own.values()) | {n for n in manual.values() if n}
        known: dict[str, list[bytes]] = {}
        for sample in samples:
            if not cast or sample.name in episode:
                known.setdefault(sample.name, []).append(sample.vector)
        matches = match_voices(vectors, known)
        plan = plan_matches(track.result, matches, faces, manual, own) if known else empty
        applied = self.store.speaker_matches(track.track_id)
        here = {s.name for s in samples if s.unit_id == unit.id}
        elsewhere = [s for s in samples if s.unit_id != unit.id and s.name in known and s.name not in here]
        planned = {n: m.name for n, m in plan.named.items()}

        # What a translation would be told after an apply, and who told it.
        final = cue_labels(
            track.result, voice_names(track.result.clusters, manual, min_votes, min_share), total,
            self.store.speaker_unsure(track.track_id), own, planned, manual,
        )
        by_you = by_picture = unnamed = 0
        open_of: dict[str, int] = {}
        for n, said in enumerate(final, start=1):
            label = labels.get(n, "")
            if n in own or (n in planned and label not in manual) or (manual.get(label) and said == manual[label]):
                by_you += 1
            elif said in ("", label):
                unnamed += 1
                if label:
                    open_of[label] = open_of.get(label, 0) + 1
            else:
                by_picture += 1

        unplaced = []
        for cluster in sorted(track.result.clusters, key=lambda c: -c.seconds):
            label = cluster.label
            of_voice = [n for n, spoken in labels.items() if spoken == label and 1 <= n <= total]
            left = open_of.get(label, 0)
            if label in manual or faces.get(label) or not left or left * 2 < len(of_voice) or set(of_voice) <= music:
                continue
            likely: dict[str, int] = {}
            for n in of_voice:
                if n in matches and n not in music:
                    likely[matches[n].name] = likely.get(matches[n].name, 0) + 1
            unplaced.append(Unplaced(
                label, len(of_voice), left, sum(1 for n in of_voice if n in planned),
                tuple(sorted(likely, key=lambda name: -likely[name])[:LIKELY]),
            ))

        counted = dict(
            track=True, lines=lines, cast=cast, total=total, by_you=by_you, by_picture=by_picture, unnamed=unnamed,
            labels=tuple(final), unplaced=tuple(unplaced),
        )
        if not vectors:
            return VoiceMatch(**counted), track, empty

        seen: dict[str, int] = {}  # how often the faces saw each person in this episode
        for cluster in track.result.clusters:
            for name, count in cluster.votes:
                seen[name] = seen.get(name, 0) + count
        faces_of = {c.label: [name for name, _ in sorted(c.votes, key=lambda v: -v[1])] for c in track.result.clusters}
        people = tuple(dict.fromkeys(n for n in (*voted, *own.values(), *manual.values()) if n))
        likeliest = sorted(people, key=lambda name: -seen.get(name, 0))

        def line(n: int, name: str) -> AskLine:
            label, found = labels[n], matches.get(n)
            offered = suggest_names(
                (name, manual.get(label, "")), (found.name, *found.others) if found else (), faces_of.get(label, ()), likeliest,
            )
            return AskLine(self._line_of(cues, n), label, name, offered)

        least = sorted(
            ((n, m) for n, m in plan.named.items() if n not in music and 1 <= n <= total),
            key=lambda item: (item[1].lead, item[0]),
        )[:CHECK_LINES]
        check = tuple(line(n, m.name) for n, m in least)
        against: dict[tuple[str, str], list[int]] = {}
        for n, found in sorted(plan.differs.items()):
            if n not in music and 1 <= n <= total:
                against.setdefault((labels[n], found.name), []).append(n)
        groups = tuple(
            Group(label, faces.get(label, ""), voice, len(ns), tuple(line(n, voice) for n in spread(ns, GROUP_LINES)))
            for (label, voice), ns in sorted(against.items(), key=lambda item: -len(item[1]))
        )
        ask = self._ask(track, cues, voted, samples, unit.id, vectors, own, manual, line)
        recognised = self._recognised(elsewhere)
        offered = [name for x in (*(x for p in ask for x in p.lines), *check) for name in x.suggestions]
        offered += [name for g in groups for name in (g.picture, g.voice)] + [name for u in unplaced for name in u.likely]
        return VoiceMatch(
            **counted, vectors=True, available=bool(known),
            confirmed=sum(1 for n in own if labels.get(n) and n not in grouped), named=len(plan.named),
            differs=len(plan.differs), unclear=len(plan.unclear), applied=len(applied),
            people=people, changed=planned != applied, recognised=recognised, ask=ask, check=check, groups=groups,
            # Who was seen least comes first: the admin knows the leads by name and needs the pictures for the others.
            portraits=self._portraits(unit.id, job, track, (*sorted(people, key=lambda name: seen.get(name, 0)), *offered)),
        ), track, plan

    @staticmethod
    def _line_of(cues: list[srt.Cue], n: int) -> VoiceSample:
        cue = cues[n - 1]
        start = cue.start_ms / 1000.0
        whole = int(start)
        stamp = f"{whole // 3600}:{whole % 3600 // 60:02d}:{whole % 60:02d}"
        return VoiceSample(n, start, stamp, " ".join(cue.text.split()), cue.end_ms / 1000.0)

    def _recognised(self, samples: list) -> tuple[Recognised, ...]:
        """The people known from other episodes, with their confirmed lines so that a wrong one can be taken back."""
        read: dict[int, tuple[Any, SpeakerTrack | None, list[srt.Cue]]] = {}
        out: dict[str, list[SampleLine]] = {}
        for sample in samples:
            lines = out.setdefault(sample.name, [])
            if len(lines) >= SAMPLE_LINES:
                continue
            if sample.unit_id not in read:
                other = self.store.get_unit(sample.unit_id)
                read[sample.unit_id] = (other, *(self._track_of(other) if other is not None else (None, [])))
            other, track, cues = read[sample.unit_id]
            label = next((c.label for c in track.result.cues if c.n == sample.n), "") if track is not None else ""
            if label and 1 <= sample.n <= len(cues):
                episode = Path(other.source_path).stem
                lines.append(SampleLine(sample.unit_id, label, self._line_of(cues, sample.n), episode))
        return tuple(Recognised(name, tuple(out[name])) for name in sorted(out))

    def _face_labels(self, track: SpeakerTrack) -> dict[str, str]:
        """For each person with a picture from the episode: the voice they were seen with most."""
        best: dict[str, tuple[int, str]] = {}
        votes = {c.label: dict(c.votes) for c in track.result.clusters}
        for label, name in self.store.speaker_face_labels(track.track_id):
            count = votes.get(label, {}).get(name, 0)
            if name not in best or count > best[name][0]:
                best[name] = (count, label)
        return {name: label for name, (_, label) in best.items()}

    def _portraits(self, unit_id: int, job: dict[str, Any] | None, track: SpeakerTrack, names: tuple[str, ...]) -> tuple[Portrait, ...]:
        """``names`` in that order, then everyone else TMDB has a picture of (guests before the main cast)."""
        faces = self._face_labels(track)
        photos = self._photos(unit_id, job)
        everyone = dict.fromkeys((*names, *reversed(tuple(photos))))
        return tuple(Portrait(name, name in faces, name in photos) for name in everyone)

    def portrait(self, unit: Any, name: str, source: str, job: dict[str, Any] | None = None) -> bytes | None:
        """A picture of ``name``: ``episode`` is the face the engine cut, ``cast`` the actor's picture of TMDB."""
        if source == "cast":
            url = self._photos(unit.id, job).get(name)
            return None if url is None or self._portrait_fetch is None else self._portrait_fetch(url)
        track = self.store.latest_speaker_track(unit.id)
        if track is None:
            return None
        label = self._face_labels(track).get(name)
        return None if label is None else self.store.speaker_face(track.track_id, label, name)

    def _ask(self, track, cues: list[srt.Cue], voted, samples, unit_id, vectors, own, manual, line) -> tuple[AskPerson, ...]:
        """For each person the faces saw and that has too few confirmed lines: clean lines of the voices the faces gave them,
        spread over the episode. A card keeps its lines while it is answered: they are chosen as if nothing was confirmed, and a
        confirmed one leaves its card. Other lines are offered only to a person whose card ran out without a single sample. A
        person recognised from another episode is not asked about again."""
        elsewhere = {s.name for s in samples if s.unit_id != unit_id}
        count: dict[str, int] = {}
        for sample in samples:
            count[sample.name] = count.get(sample.name, 0) + 1
        sung = {n for n, cue in enumerate(cues, start=1) if is_music(cue.text)}
        clean = [
            c for c in track.result.cues
            if c.n in vectors and 1 <= c.n <= len(cues) and c.confidence >= CLEAN_CONFIDENCE
            and cues[c.n - 1].end_ms - cues[c.n - 1].start_ms >= CLEAN_SECONDS * 1000 and not _two_speakers(cues[c.n - 1].text) and c.n not in sung
        ]
        out: list[AskPerson] = []
        taken: set[int] = set()
        spoken = {c.label: c.cues for c in track.result.clusters}
        share_of: dict[str, float] = {}
        for cluster in track.result.clusters:
            votes = dict(cluster.votes)
            for name, seen_here in votes.items():
                share_of[name] = share_of.get(name, 0.0) + spoken[cluster.label] * seen_here / sum(votes.values())
        # Who speaks most comes first: the page asks about the first few only (D-28).
        for name in sorted(dict.fromkeys(voted), key=lambda item: -share_of.get(item, 0.0)):
            if name in elsewhere:
                continue
            # A voice belongs to this person when they have the most of its votes; its lines then come first.
            share = {}
            for cluster in track.result.clusters:
                votes = dict(cluster.votes)
                if votes.get(name) and manual.get(cluster.label, name) == name:
                    share[cluster.label] = votes[name] / sum(votes.values())
            voices = sorted(share, key=lambda item: -share[item])

            def pick(skip: set[int]) -> list[int]:
                picks: list[int] = []
                for label in voices:
                    free = [c.n for c in clean if c.label == label and c.n not in skip]
                    picks.extend(spread(free, ASK_PER_PERSON - len(picks)))
                    if len(picks) >= ASK_PER_PERSON:
                        break
                return picks

            picks = pick(taken)
            open_lines = [n for n in picks if n not in own]
            if not open_lines and not count.get(name):
                open_lines = pick(taken | set(own))
            taken.update(picks, open_lines)
            if open_lines and count.get(name, 0) < ASK_PER_PERSON:
                out.append(AskPerson(name, count.get(name, 0), tuple(line(n, name) for n in sorted(open_lines))))
        logging.debug("asking about %d people for unit %s", len(out), unit_id)
        return tuple(out)
