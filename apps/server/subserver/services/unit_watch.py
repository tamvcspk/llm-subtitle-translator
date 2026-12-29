"""Watching an episode (FR-23.6): who says each line, and the lines the admin marked. No model call, no file written.

``WatchMixin`` is a part of ``UnitService`` (``units.py``).
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from .versions import sha256_bytes

REASONS = ("address", "meaning", "name", "timing")


class WatchMixin:
    def watch(self, unit_id: int, lang: str | None) -> dict[str, Any]:
        """The flags of the episode in this language and the speaker of each cue (``""`` where unknown; ``S1`` for a voice
        nobody named). Empty without a speaker track."""
        unit = self.unit(unit_id)
        out = self.output(unit, lang)
        speakers: list[str] = []
        voices: list[str] = []
        if self.speakers is not None and unit.source_path:
            try:
                data = Path(unit.source_path).read_bytes()
            except OSError:
                data = b""
            if data:
                total = len(self._source(unit))
                speakers = self.speakers.labels_for(unit.id, sha256_bytes(data), total) or []
                if speakers:
                    voices = self.speakers.voices_of(unit.id, sha256_bytes(data), total)
        return {
            "lang": out.target_lang,
            "speakers": speakers,
            "voices": voices,
            "flags": [{"n": n, "reason": reason} for n, reason in self.catalog.flags(unit.id, out.target_lang)],
        }

    def set_flag(self, unit_id: int, n: int, body: dict[str, Any]) -> dict[str, Any]:
        unit = self.unit(unit_id)
        out = self.output(unit, body.get("lang"))
        reason = str(body.get("reason") or "")
        if reason and reason not in REASONS:
            raise ValueError(f"reason must be one of {', '.join(REASONS)}")
        total = len(self._source(unit))
        if not 1 <= n <= total:
            raise ValueError(f"cue must be between 1 and {total}")
        self.catalog.set_flag(unit.id, out.target_lang, n, reason)
        return self.watch(unit_id, out.target_lang)

    def clear_flag(self, unit_id: int, n: int, lang: str | None) -> dict[str, Any]:
        unit = self.unit(unit_id)
        out = self.output(unit, lang)
        self.catalog.clear_flag(unit.id, out.target_lang, n)
        return self.watch(unit_id, out.target_lang)
