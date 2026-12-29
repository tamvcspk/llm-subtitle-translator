"""Lines marked while watching (FR-23.6), by cue number."""

from __future__ import annotations

import time

from .base import Repo


class FlagRepo(Repo):
    def flags(self, unit_id: int, lang: str) -> list[tuple[int, str]]:
        rows = self.query("SELECT n, reason FROM flags WHERE unit_id = ? AND lang = ? ORDER BY n", (unit_id, lang))
        return [(int(row["n"]), str(row["reason"])) for row in rows]

    def set_flag(self, unit_id: int, lang: str, n: int, reason: str) -> None:
        with self.transaction() as db:
            db.execute(
                "INSERT INTO flags (unit_id, lang, n, reason, created_at) VALUES (?, ?, ?, ?, ?)"
                " ON CONFLICT(unit_id, lang, n) DO UPDATE SET reason = excluded.reason",
                (unit_id, lang, n, reason, time.time()),
            )

    def clear_flag(self, unit_id: int, lang: str, n: int) -> None:
        with self.transaction() as db:
            db.execute("DELETE FROM flags WHERE unit_id = ? AND lang = ? AND n = ?", (unit_id, lang, n))
