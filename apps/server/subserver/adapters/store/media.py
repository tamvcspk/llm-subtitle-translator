"""The review media in the cache: one row per episode (FR-23.3, ADR-20). The files are on disk, not here."""

from __future__ import annotations

import time

from ...domain.media import MediaAsset
from .base import Repo


def _asset(row) -> MediaAsset:
    return MediaAsset(
        unit_id=int(row["unit_id"]), media_fingerprint=row["media_fingerprint"], prep_version=row["prep_version"],
        bytes=int(row["bytes"]), duration=float(row["duration"]), created_at=float(row["created_at"]),
        opened_at=float(row["opened_at"]),
    )


class MediaRepo(Repo):
    def media_asset(self, unit_id: int) -> MediaAsset | None:
        rows = self.query("SELECT * FROM media_assets WHERE unit_id = ?", (unit_id,))
        return _asset(rows[0]) if rows else None

    def media_assets(self) -> list[MediaAsset]:
        """Every row, the one opened longest ago first."""
        return [_asset(row) for row in self.query("SELECT * FROM media_assets ORDER BY opened_at, unit_id")]

    def save_media_asset(self, asset: MediaAsset) -> None:
        with self.transaction() as db:
            db.execute(
                "INSERT OR REPLACE INTO media_assets (unit_id, media_fingerprint, prep_version, bytes, duration, created_at,"
                " opened_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (asset.unit_id, asset.media_fingerprint, asset.prep_version, asset.bytes, asset.duration, asset.created_at,
                 asset.opened_at),
            )

    def touch_media_asset(self, unit_id: int, now: float | None = None) -> None:
        with self.transaction() as db:
            db.execute("UPDATE media_assets SET opened_at = ? WHERE unit_id = ?", (now or time.time(), unit_id))

    def delete_media_asset(self, unit_id: int) -> None:
        with self.transaction() as db:
            db.execute("DELETE FROM media_assets WHERE unit_id = ?", (unit_id,))
