"""The voices of an episode on its page (P21b, FR-22.6): what the speaker engine found, and what the admin calls each voice.

A mixin of ``UnitService`` like the others: it owns no state, it asks ``SpeakerService`` (``self.speakers``, wired by the
composition root) and shapes the answer for the HTTP layer. Nothing here calls the engine or a model: the track was made when
the episode was translated, and naming a voice only changes the labels of the *next* translation.
"""

from __future__ import annotations

import json
from typing import Any

from ..domain.speakers import SpeakersOfUnit, VoiceSample
from .enrollment import AskLine, VoiceMatch


def _cue(sample: VoiceSample) -> dict[str, Any]:
    return {"n": sample.n, "start": round(sample.start, 2), "end": round(sample.end, 2), "timecode": sample.timecode, "text": sample.text}


def _answer(view: SpeakersOfUnit) -> dict[str, Any]:
    return {
        "track": view.track, "enabled": view.enabled, "cast": list(view.cast), "uncovered": round(view.uncovered, 3),
        "pipeline_version": view.pipeline_version, "created_at": view.created_at, "min_votes": view.min_votes,
        "min_share": view.min_share,
        "voices": [
            {
                "label": v.label, "cues": v.cues, "seconds": round(v.seconds, 1), "name": v.name, "named": v.named,
                "auto_name": v.auto_name, "manual": v.manual, "votes": [{"name": n, "count": c} for n, c in v.votes],
                "unsure": v.unsure, "split": v.split, "by_voice": v.by_voice, "samples": [_cue(s) for s in v.samples],
            }
            for v in view.voices
        ],
    }


def _line(line: AskLine) -> dict[str, Any]:
    return {**_cue(line.cue), "label": line.label, "name": line.name, "suggestions": list(line.suggestions)}


def _match(view: VoiceMatch, since: tuple[int | None, int | None] = (None, None)) -> dict[str, Any]:
    return {
        "track": view.track, "vectors": view.vectors, "available": view.available, "lines": view.lines,
        "confirmed": view.confirmed, "named": view.named, "differs": view.differs, "unclear": view.unclear,
        "applied": view.applied, "changed": view.changed, "cast": list(view.cast), "people": list(view.people),
        "total": view.total, "by_you": view.by_you, "by_picture": view.by_picture, "unnamed": view.unnamed,
        "version": since[0], "changed_lines": since[1],
        "recognised": [{"name": r.name, "samples": [
            {**_cue(x.cue), "unit_id": x.unit_id, "label": x.label, "episode": x.episode} for x in r.samples
        ]} for r in view.recognised],
        "ask": [{"name": p.name, "confirmed": p.confirmed, "lines": [_line(x) for x in p.lines]} for p in view.ask],
        "check": [_line(x) for x in view.check],
        "groups": [
            {"label": g.label, "picture": g.picture, "voice": g.voice, "count": g.count, "lines": [_line(x) for x in g.lines]}
            for g in view.groups
        ],
        "unplaced": [
            {"label": u.label, "lines": u.lines, "unnamed": u.unnamed, "matched": u.matched, "likely": list(u.likely)}
            for u in view.unplaced
        ],
        "portraits": [{"name": p.name, "episode": p.episode, "cast": p.cast} for p in view.portraits],
    }


class SpeakersMixin:
    speakers: Any = None  # ``SpeakerService``; a worker built without it has no speaker page (every answer says there is no track)

    def unit_speakers(self, unit_id: int) -> dict[str, Any]:
        unit = self.unit(unit_id)  # type: ignore[attr-defined]
        if self.speakers is None:
            return _answer(SpeakersOfUnit(track=False, enabled=False))
        return _answer(self.speakers.voices(unit, self._cast_job(unit)))

    def name_voice(self, unit_id: int, label: str, body: dict[str, Any]) -> dict[str, Any]:
        """``{"name": "Hal"}`` names the voice, ``{"name": ""}`` makes it anonymous, whatever the faces said, and
        ``{"unsure": true}`` says the admin cannot tell: its cues then carry no label."""
        unit = self.unit(unit_id)  # type: ignore[attr-defined]
        if self.speakers is None:
            raise LookupError("this episode has no speaker track yet")
        if body.get("unsure") is True:
            self.speakers.unsure_voice(unit, label)
        elif "name" not in body or not isinstance(body["name"], str):
            raise ValueError("name must be text (an empty one makes the voice anonymous)")
        else:
            self.speakers.name_voice(unit, label, body["name"])
        return self.unit_speakers(unit_id)

    def reset_voice(self, unit_id: int, label: str) -> dict[str, Any]:
        """Drop the admin's choice: the voice is again what the engine found."""
        unit = self.unit(unit_id)  # type: ignore[attr-defined]
        if self.speakers is None:
            raise LookupError("this episode has no speaker track yet")
        self.speakers.reset_voice(unit, label)
        return self.unit_speakers(unit_id)

    def voice_lines(self, unit_id: int, label: str) -> dict[str, Any]:
        unit = self.unit(unit_id)  # type: ignore[attr-defined]
        if self.speakers is None:
            raise LookupError("this episode has no speaker track yet")
        lines = self.speakers.lines(unit, label)
        return {"label": label, "lines": [{**_cue(line), "name": line.name, "by_voice": line.by_voice} for line in lines]}

    def name_line(self, unit_id: int, label: str, n: int, body: dict[str, Any] | None) -> dict[str, Any]:
        """``{"name": "Reese"}`` names one cue of a voice; ``None`` (DELETE) gives it back to the voice."""
        unit = self.unit(unit_id)  # type: ignore[attr-defined]
        if self.speakers is None:
            raise LookupError("this episode has no speaker track yet")
        if body is not None and not isinstance(body.get("name"), str):
            raise ValueError("name must be text")
        self.speakers.name_line(unit, label, n, None if body is None else body["name"])
        return self.voice_lines(unit_id, label)

    # -- naming lines by their voice (P22c2, FR-23.8) ---------------------------------------------------------------------------
    def voice_match(self, unit_id: int) -> dict[str, Any]:
        """What matching the lines by voice would do, and what to ask the admin first. Nothing is written."""
        unit = self.unit(unit_id)  # type: ignore[attr-defined]
        if self.speakers is None:
            return _match(VoiceMatch())
        return self._matched(unit, self.speakers.voice_match(unit, self._cast_job(unit)))

    def apply_voice_match(self, unit_id: int) -> dict[str, Any]:
        unit = self.unit(unit_id)  # type: ignore[attr-defined]
        if self.speakers is None:
            raise LookupError("this episode has no speaker track yet")
        return self._matched(unit, self.speakers.apply_voice_match(unit, self._cast_job(unit)))

    def name_group(self, unit_id: int, body: dict[str, Any]) -> dict[str, Any]:
        """``{"label": "S9", "voice": "Eric", "name": "Hal"}``: one name for the lines of a voice that sound against the faces."""
        unit = self.unit(unit_id)  # type: ignore[attr-defined]
        if self.speakers is None:
            raise LookupError("this episode has no speaker track yet")
        if not all(isinstance(body.get(key), str) for key in ("label", "voice", "name")):
            raise ValueError("label, voice and name must be text")
        view = self.speakers.name_group(unit, body["label"], body["voice"], body["name"], self._cast_job(unit))
        return self._matched(unit, view)

    def undo_voice_match(self, unit_id: int) -> dict[str, Any]:
        unit = self.unit(unit_id)  # type: ignore[attr-defined]
        if self.speakers is None:
            raise LookupError("this episode has no speaker track yet")
        self.speakers.undo_voice_match(unit)
        return self.voice_match(unit_id)

    def _matched(self, unit: Any, view: VoiceMatch) -> dict[str, Any]:
        return _match(view, self._since(unit, view))

    def _since(self, unit: Any, view: VoiceMatch) -> tuple[int | None, int | None]:
        """``(current version, lines that would change speaker)``. The version is ``None`` while the episode has no translation;
        the count is ``None`` when the labels that translation was given are not kept any more (D-28)."""
        versions = getattr(self, "versions", None)
        if versions is None or not view.track:
            return None, None
        repo = versions.repo
        current = [
            v for v in (repo.current_version(o.output_path) for o in self.catalog.outputs(unit.id))  # type: ignore[attr-defined]
            if v is not None
        ]
        if not current:
            return None, None
        newest = max(current, key=lambda v: v.created_at)
        made = newest
        while not made.job_id and made.parent_version:  # an edit of cues keeps the speakers of what it was made from
            parent = repo.get_version(made.output_path, made.parent_version)
            if parent is None:
                break
            made = parent
        kept = self.speakers.store.job_bundle(made.job_id) if made.job_id else None
        if kept is None:
            return newest.version, None
        cues = json.loads(kept.bundle_json).get("cues") or []
        before = [str(c.get("speaker") or "") for c in cues]
        if len(before) != len(view.labels):
            return newest.version, None
        return newest.version, sum(1 for a, b in zip(before, view.labels) if a != b)

    def portrait(self, unit_id: int, name: str, source: str) -> bytes | None:
        """A picture of one person of the episode, or ``None``. Not an answer of JSON: ``media_api`` sends the bytes."""
        try:
            unit = self.unit(unit_id)  # type: ignore[attr-defined]
        except LookupError:
            return None
        if self.speakers is None or not name:
            return None
        return self.speakers.portrait(unit, name, source, self._cast_job(unit))

    def find_voices(self, unit_id: int) -> dict[str, Any]:
        """Queue the ``speakers`` job again for a track made before the voices of single lines were kept (CPU, no model call)."""
        unit = self.unit(unit_id)  # type: ignore[attr-defined]
        if self.speakers is None:
            raise LookupError("this episode has no speaker track yet")
        job_id, queued = self.speakers.find_voices(unit, self._cast_job(unit))
        return {"job_id": job_id, "queued": queued}

    def _cast_job(self, unit: Any) -> dict[str, Any]:
        """What TMDB's cast lookup needs to find the episode, with no job id: nothing is remembered between two page loads."""
        series = self.catalog.get_series(unit.series_id) if unit.series_id is not None else None  # type: ignore[attr-defined]
        return {
            "media_type": unit.media_type or ("series" if series else "movie"),
            "series_id": series.bazarr_id if series else "", "media_id": unit.bazarr_id,
        }
