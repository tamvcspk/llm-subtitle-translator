""""Review first, then translate" (FR-23.5): one row per episode and language the admin is reviewing."""

from __future__ import annotations

import json
from dataclasses import dataclass

from .base import Repo


@dataclass(frozen=True)
class Preparation:
    unit_id: int
    lang: str
    step: str
    job_ids: tuple[str, ...]
    started_at: float


class PreparationRepo(Repo):
    def preparation(self, unit_id: int, lang: str) -> Preparation | None:
        rows = self.query("SELECT * FROM preparations WHERE unit_id = ? AND lang = ?", (unit_id, lang))
        if not rows:
            return None
        row = rows[0]
        return Preparation(int(row["unit_id"]), row["lang"], row["step"], tuple(json.loads(row["job_ids"])), float(row["started_at"]))

    def preparations(self) -> list[Preparation]:
        return [
            Preparation(int(r["unit_id"]), r["lang"], r["step"], tuple(json.loads(r["job_ids"])), float(r["started_at"]))
            for r in self.query("SELECT * FROM preparations")
        ]

    def save_preparation(self, unit_id: int, lang: str, job_ids: tuple[str, ...], started_at: float) -> None:
        """A second request keeps the step the admin reached."""
        with self.transaction() as db:
            db.execute(
                "INSERT INTO preparations (unit_id, lang, job_ids, started_at) VALUES (?, ?, ?, ?)"
                " ON CONFLICT(unit_id, lang) DO UPDATE SET job_ids = excluded.job_ids, started_at = excluded.started_at",
                (unit_id, lang, json.dumps(list(job_ids)), started_at),
            )

    def set_preparation_step(self, unit_id: int, lang: str, step: str) -> bool:
        with self.transaction() as db:
            return db.execute("UPDATE preparations SET step = ? WHERE unit_id = ? AND lang = ?", (step, unit_id, lang)).rowcount > 0

    def delete_preparation(self, unit_id: int, lang: str) -> bool:
        with self.transaction() as db:
            return db.execute("DELETE FROM preparations WHERE unit_id = ? AND lang = ?", (unit_id, lang)).rowcount > 0
