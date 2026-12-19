"""The voices of an episode on its page (P21b, FR-22.6): what the speaker engine found, and what the admin calls each voice.

A mixin of ``UnitService`` like the others: it owns no state, it asks ``SpeakerService`` (``self.speakers``, wired by the
composition root) and shapes the answer for the HTTP layer. Nothing here calls the engine or a model: the track was made when
the episode was translated, and naming a voice only changes the labels of the *next* translation.
"""

from __future__ import annotations

from typing import Any

from ..domain.speakers import SpeakersOfUnit


def _answer(view: SpeakersOfUnit) -> dict[str, Any]:
    return {
        "track": view.track, "enabled": view.enabled, "cast": list(view.cast), "uncovered": round(view.uncovered, 3),
        "pipeline_version": view.pipeline_version, "created_at": view.created_at, "min_votes": view.min_votes,
        "min_share": view.min_share,
        "voices": [
            {
                "label": v.label, "cues": v.cues, "seconds": round(v.seconds, 1), "name": v.name, "named": v.named,
                "auto_name": v.auto_name, "manual": v.manual, "votes": [{"name": n, "count": c} for n, c in v.votes],
                "samples": [{"n": s.n, "start": round(s.start, 2), "timecode": s.timecode, "text": s.text} for s in v.samples],
            }
            for v in view.voices
        ],
    }


class SpeakersMixin:
    speakers: Any = None  # ``SpeakerService``; a worker built without it has no speaker page (every answer says there is no track)

    def unit_speakers(self, unit_id: int) -> dict[str, Any]:
        unit = self.unit(unit_id)  # type: ignore[attr-defined]
        if self.speakers is None:
            return _answer(SpeakersOfUnit(track=False, enabled=False))
        return _answer(self.speakers.voices(unit, self._cast_job(unit)))

    def name_voice(self, unit_id: int, label: str, body: dict[str, Any]) -> dict[str, Any]:
        """``{"name": "Hal"}`` names the voice, ``{"name": ""}`` makes it anonymous, whatever the faces said."""
        unit = self.unit(unit_id)  # type: ignore[attr-defined]
        if self.speakers is None:
            raise LookupError("this episode has no speaker track yet")
        if "name" not in body or not isinstance(body["name"], str):
            raise ValueError("name must be text (an empty one makes the voice anonymous)")
        self.speakers.name_voice(unit, label, body["name"])
        return self.unit_speakers(unit_id)

    def reset_voice(self, unit_id: int, label: str) -> dict[str, Any]:
        """Drop the admin's choice: the voice is again what the engine found."""
        unit = self.unit(unit_id)  # type: ignore[attr-defined]
        if self.speakers is None:
            raise LookupError("this episode has no speaker track yet")
        self.speakers.reset_voice(unit, label)
        return self.unit_speakers(unit_id)

    def _cast_job(self, unit: Any) -> dict[str, Any]:
        """What TMDB's cast lookup needs to find the episode, with no job id: nothing is remembered between two page loads."""
        series = self.catalog.get_series(unit.series_id) if unit.series_id is not None else None  # type: ignore[attr-defined]
        return {
            "media_type": unit.media_type or ("series" if series else "movie"),
            "series_id": series.bazarr_id if series else "", "media_id": unit.bazarr_id,
        }
