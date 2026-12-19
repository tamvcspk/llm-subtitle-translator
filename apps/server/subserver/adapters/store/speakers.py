"""Speaker tracks: who speaks each cue of an episode (P21a, FR-22.5)."""

from __future__ import annotations

import json
import sqlite3
import time

from ...domain.ports import Reclaimed
from ...domain.speakers import CueSpeaker, SpeakerCluster, SpeakerResult, SpeakerTrack
from .base import Repo


def _cluster(item: list) -> SpeakerCluster:
    """``[label, cues, seconds]`` or, from P21b on, ``[label, cues, seconds, [[name, votes], ...]]``."""
    votes = tuple((str(n), int(c)) for n, c in item[3]) if len(item) > 3 else ()
    return SpeakerCluster(str(item[0]), int(item[1]), float(item[2]), votes)


def _track_from_row(row: sqlite3.Row) -> SpeakerTrack:
    return SpeakerTrack(
        unit_id=int(row["unit_id"]), source_sha256=row["source_sha256"], media_fingerprint=row["media_fingerprint"],
        pipeline_version=row["pipeline_version"], created_at=float(row["created_at"]), track_id=int(row["id"]),
        result=SpeakerResult(
            cues=tuple(CueSpeaker(int(n), str(label), float(conf)) for n, label, conf in json.loads(row["cues_json"])),
            clusters=tuple(_cluster(item) for item in json.loads(row["clusters_json"])),
            uncovered=float(row["uncovered"]), duration=float(row["duration"]),
        ),
    )


class SpeakerRepo(Repo):
    """Speaker tracks (P21a, FR-22.5): immutable, one per (episode, source subtitle, media file, pipeline)."""

    def get_speaker_track(
        self, unit_id: int, source_sha256: str, media_fingerprint: str, pipeline_version: str,
    ) -> SpeakerTrack | None:
        """The track made from exactly this subtitle, media file and pipeline, or None."""
        rows = self.query(
            "SELECT * FROM speaker_tracks WHERE unit_id = ? AND source_sha256 = ? AND media_fingerprint = ?"
            " AND pipeline_version = ?", (unit_id, source_sha256, media_fingerprint, pipeline_version),
        )
        return _track_from_row(rows[0]) if rows else None

    def latest_speaker_track(self, unit_id: int, source_sha256: str | None = None) -> SpeakerTrack | None:
        """The newest track of an episode (of this source subtitle, when given): what the prompt reads."""
        sql, args = "SELECT * FROM speaker_tracks WHERE unit_id = ?", [unit_id]
        if source_sha256 is not None:
            sql += " AND source_sha256 = ?"
            args.append(source_sha256)
        rows = self.query(sql + " ORDER BY created_at DESC, id DESC LIMIT 1", args)
        return _track_from_row(rows[0]) if rows else None

    def save_speaker_track(self, track: SpeakerTrack) -> None:
        """Keep a track. A key that is already there is left as it is: a track never changes (FR-22.5)."""
        result = track.result
        with self.transaction() as db:
            db.execute(
                "INSERT OR IGNORE INTO speaker_tracks (unit_id, source_sha256, media_fingerprint, pipeline_version, cues_json,"
                " clusters_json, uncovered, duration, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (track.unit_id, track.source_sha256, track.media_fingerprint, track.pipeline_version,
                 json.dumps([[c.n, c.label, round(c.confidence, 3)] for c in result.cues]),
                 json.dumps([[c.label, c.cues, round(c.seconds, 2), [[n, v] for n, v in c.votes]] for c in result.clusters]),
                 result.uncovered, result.duration, track.created_at or time.time()),
            )

    # -- what an admin called the voices (P21b) -----------------------------------------------------------------------------------
    def speaker_names(self, track_id: int) -> dict[str, str]:
        """``{label: name}`` the admin set for a track; a name of ``""`` is a voice made anonymous."""
        return {r["label"]: r["name"] for r in self.query("SELECT label, name FROM speaker_names WHERE track_id = ?", (track_id,))}

    def set_speaker_name(self, track_id: int, label: str, name: str) -> None:
        with self.transaction() as db:
            db.execute(
                "INSERT INTO speaker_names (track_id, label, name, updated_at) VALUES (?, ?, ?, ?)"
                " ON CONFLICT (track_id, label) DO UPDATE SET name = excluded.name, updated_at = excluded.updated_at",
                (track_id, label, name, time.time()),
            )

    def clear_speaker_name(self, track_id: int, label: str) -> bool:
        """Back to what the engine found. True when there was a correction to drop."""
        with self.transaction() as db:
            return db.execute("DELETE FROM speaker_names WHERE track_id = ? AND label = ?", (track_id, label)).rowcount > 0

    def speaker_track_by_id(self, track_id: int) -> SpeakerTrack | None:
        rows = self.query("SELECT * FROM speaker_tracks WHERE id = ?", (track_id,))
        return _track_from_row(rows[0]) if rows else None

    def episodes_with_speaker_track(self, unit_ids: list[int]) -> set[int]:
        """Which of these episodes have a track of any kind."""
        found: set[int] = set()
        for start in range(0, len(unit_ids), 400):
            chunk = unit_ids[start:start + 400]
            marks = ",".join("?" * len(chunk))
            found.update(int(r["unit_id"]) for r in self.query(
                f"SELECT DISTINCT unit_id FROM speaker_tracks WHERE unit_id IN ({marks})", chunk))
        return found

    def expired_speaker_tracks(self, created_before: float) -> Reclaimed:
        """How many tracks cleanup would drop and how much text they hold: every track older than ``created_before`` that is not
        the newest of its episode."""
        row = self.query(
            "SELECT COUNT(*) AS n, COALESCE(SUM(LENGTH(cues_json) + LENGTH(clusters_json)), 0) AS size FROM speaker_tracks t"
            " WHERE created_at < ? AND EXISTS (SELECT 1 FROM speaker_tracks n WHERE n.unit_id = t.unit_id AND"
            " (n.created_at > t.created_at OR (n.created_at = t.created_at AND n.id > t.id)))", (created_before,),
        )[0]
        return Reclaimed(rows=int(row["n"]), bytes=int(row["size"]))

    def delete_expired_speaker_tracks(self, created_before: float) -> int:
        with self.transaction() as db:
            doomed = (
                "SELECT id FROM speaker_tracks WHERE created_at < ? AND EXISTS (SELECT 1 FROM speaker_tracks n WHERE"
                " n.unit_id = speaker_tracks.unit_id AND (n.created_at > speaker_tracks.created_at OR"
                " (n.created_at = speaker_tracks.created_at AND n.id > speaker_tracks.id)))"
            )
            db.execute(f"DELETE FROM speaker_names WHERE track_id IN ({doomed})", (created_before,))  # a name outlives no track
            return db.execute(f"DELETE FROM speaker_tracks WHERE id IN ({doomed})", (created_before,)).rowcount
