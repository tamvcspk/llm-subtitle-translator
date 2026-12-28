"""Speaker tracks: who speaks each cue of an episode (P21a, FR-22.5)."""

from __future__ import annotations

import json
import sqlite3
import time

from ...domain.ports import Reclaimed
from ...domain.speakers import CueSpeaker, SpeakerCluster, SpeakerResult, SpeakerTrack, VoiceSampleVector
from .base import Repo


def _carry_names(db: sqlite3.Connection, old: int, old_cues: list, new: int, result: SpeakerResult) -> None:
    """A new track of the same subtitle keeps what the admin said: a name of a line by its cue number, and a name of a voice
    only when the new voice has exactly the same cues (labels may move between runs)."""
    db.execute(
        "INSERT OR IGNORE INTO speaker_cue_names (track_id, n, name, updated_at, sample)"
        " SELECT ?, n, name, updated_at, sample FROM speaker_cue_names WHERE track_id = ?", (new, old),
    )
    before: dict[str, set[int]] = {}
    for n, label, _ in old_cues:
        before.setdefault(str(label), set()).add(int(n))
    after: dict[str, set[int]] = {}
    for cue in result.cues:
        after.setdefault(cue.label, set()).add(cue.n)
    for row in db.execute("SELECT label, name, unsure, updated_at FROM speaker_names WHERE track_id = ?", (old,)).fetchall():
        for label, cues in after.items():
            if label and cues == before.get(row["label"]):
                db.execute(
                    "INSERT OR IGNORE INTO speaker_names (track_id, label, name, unsure, updated_at) VALUES (?, ?, ?, ?, ?)",
                    (new, label, row["name"], row["unsure"], row["updated_at"]),
                )


def _cluster(item: list) -> SpeakerCluster:
    """``[label, cues, seconds]`` or, from P21b on, ``[label, cues, seconds, [[name, votes], ...]]``."""
    votes = tuple((str(n), int(c)) for n, c in item[3]) if len(item) > 3 else ()
    return SpeakerCluster(str(item[0]), int(item[1]), float(item[2]), votes)


def _track_from_row(row: sqlite3.Row) -> SpeakerTrack:
    return SpeakerTrack(
        unit_id=int(row["unit_id"]), source_sha256=row["source_sha256"], media_fingerprint=row["media_fingerprint"],
        pipeline_version=row["pipeline_version"], created_at=float(row["created_at"]), track_id=int(row["id"]),
        result=SpeakerResult(
            embedding=row["embedding"],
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
            previous = db.execute(
                "SELECT id, cues_json FROM speaker_tracks WHERE unit_id = ? AND source_sha256 = ?"
                " ORDER BY created_at DESC, id DESC LIMIT 1", (track.unit_id, track.source_sha256),
            ).fetchone()
            db.execute(
                "INSERT OR IGNORE INTO speaker_tracks (unit_id, source_sha256, media_fingerprint, pipeline_version, cues_json,"
                " clusters_json, uncovered, duration, created_at, embedding) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (track.unit_id, track.source_sha256, track.media_fingerprint, track.pipeline_version,
                 json.dumps([[c.n, c.label, round(c.confidence, 3)] for c in result.cues]),
                 json.dumps([[c.label, c.cues, round(c.seconds, 2), [[n, v] for n, v in c.votes]] for c in result.clusters]),
                 result.uncovered, result.duration, track.created_at or time.time(), result.embedding),
            )
            if db.execute("SELECT changes()").fetchone()[0] == 0:
                return  # the key was there: a track never changes, and neither do its pictures
            track_id = db.execute("SELECT last_insert_rowid()").fetchone()[0]
            db.executemany(
                "INSERT OR IGNORE INTO speaker_faces (track_id, label, name, position, jpeg) VALUES (?, ?, ?, ?, ?)",
                [(track_id, c.label, name, position, jpeg)
                 for c in result.clusters for name, pictures in c.faces for position, jpeg in enumerate(pictures)],
            )
            db.executemany(
                "INSERT OR IGNORE INTO speaker_vectors (track_id, n, vector) VALUES (?, ?, ?)",
                [(track_id, n, vector) for n, vector in result.vectors if vector],
            )
            if previous is not None:
                _carry_names(db, int(previous["id"]), json.loads(previous["cues_json"]), track_id, result)

    def speaker_face_labels(self, track_id: int) -> list[tuple[str, str]]:
        """``(voice label, name)`` for every pair the track has a picture of."""
        rows = self.query("SELECT DISTINCT label, name FROM speaker_faces WHERE track_id = ? ORDER BY label, name", (track_id,))
        return [(r["label"], r["name"]) for r in rows]

    def speaker_face(self, track_id: int, label: str, name: str, position: int = 0) -> bytes | None:
        """One picture of the person ``name`` as the engine saw them speaking with voice ``label``."""
        rows = self.query(
            "SELECT jpeg FROM speaker_faces WHERE track_id = ? AND label = ? AND name = ? AND position = ?",
            (track_id, label, name, position),
        )
        return bytes(rows[0]["jpeg"]) if rows else None

    # -- what an admin called the voices (P21b) -----------------------------------------------------------------------------------
    def speaker_names(self, track_id: int) -> dict[str, str]:
        """``{label: name}`` the admin set for a track; a name of ``""`` is a voice made anonymous."""
        rows = self.query("SELECT label, name FROM speaker_names WHERE track_id = ? AND unsure = 0", (track_id,))
        return {r["label"]: r["name"] for r in rows}

    def speaker_unsure(self, track_id: int) -> set[str]:
        """The voices the admin answered "Not sure" for."""
        rows = self.query("SELECT label FROM speaker_names WHERE track_id = ? AND unsure = 1", (track_id,))
        return {r["label"] for r in rows}

    def set_speaker_name(self, track_id: int, label: str, name: str, *, unsure: bool = False) -> None:
        with self.transaction() as db:
            db.execute(
                "INSERT INTO speaker_names (track_id, label, name, unsure, updated_at) VALUES (?, ?, ?, ?, ?)"
                " ON CONFLICT (track_id, label) DO UPDATE SET name = excluded.name, unsure = excluded.unsure,"
                " updated_at = excluded.updated_at",
                (track_id, label, name, int(unsure), time.time()),
            )

    def clear_speaker_name(self, track_id: int, label: str) -> bool:
        """Back to what the engine found. True when there was a correction to drop."""
        with self.transaction() as db:
            return db.execute("DELETE FROM speaker_names WHERE track_id = ? AND label = ?", (track_id, label)).rowcount > 0

    # -- single cues of a voice that is two people (P22c) --------------------------------------------------------------------------
    def speaker_cue_names(self, track_id: int) -> dict[int, str]:
        rows = self.query("SELECT n, name FROM speaker_cue_names WHERE track_id = ?", (track_id,))
        return {int(r["n"]): r["name"] for r in rows}

    def set_speaker_cue_name(self, track_id: int, n: int, name: str, *, sample: bool = True) -> None:
        with self.transaction() as db:
            db.execute(
                "INSERT INTO speaker_cue_names (track_id, n, name, updated_at, sample) VALUES (?, ?, ?, ?, ?)"
                " ON CONFLICT (track_id, n) DO UPDATE SET name = excluded.name, updated_at = excluded.updated_at,"
                " sample = excluded.sample",
                (track_id, n, name, time.time(), int(sample)),
            )

    def speaker_group_lines(self, track_id: int) -> set[int]:
        """The lines named as part of a group: no samples."""
        rows = self.query("SELECT n FROM speaker_cue_names WHERE track_id = ? AND sample = 0", (track_id,))
        return {int(r["n"]) for r in rows}

    def clear_speaker_group_names(self, track_id: int) -> None:
        with self.transaction() as db:
            db.execute("DELETE FROM speaker_cue_names WHERE track_id = ? AND sample = 0", (track_id,))

    def clear_speaker_cue_name(self, track_id: int, n: int) -> bool:
        with self.transaction() as db:
            return db.execute("DELETE FROM speaker_cue_names WHERE track_id = ? AND n = ?", (track_id, n)).rowcount > 0

    # -- the voices of single lines, and the match by voice (P22c2) -----------------------------------------------------------------
    def speaker_vectors(self, track_id: int) -> dict[int, bytes]:
        rows = self.query("SELECT n, vector FROM speaker_vectors WHERE track_id = ?", (track_id,))
        return {int(r["n"]): bytes(r["vector"]) for r in rows}

    def voice_samples(self, unit_id: int, embedding: str) -> list[VoiceSampleVector]:
        """The lines the admin confirmed one by one, of this episode and of every other of its series, that have a vector of
        this model. Only the newest track of each (episode, source subtitle) counts, so a name taken back stays taken back."""
        rows = self.query(
            "SELECT c.name, c.n, v.vector, t.unit_id FROM speaker_cue_names c"
            " JOIN speaker_vectors v ON v.track_id = c.track_id AND v.n = c.n"
            " JOIN speaker_tracks t ON t.id = c.track_id"
            " JOIN units u ON u.id = t.unit_id"
            " WHERE t.embedding = ? AND c.name <> '' AND c.sample = 1"
            " AND (t.unit_id = ? OR u.series_id = (SELECT series_id FROM units WHERE id = ?))"
            " AND NOT EXISTS (SELECT 1 FROM speaker_tracks n WHERE n.unit_id = t.unit_id AND"
            " n.source_sha256 = t.source_sha256 AND (n.created_at > t.created_at OR (n.created_at = t.created_at AND n.id > t.id)))"
            " ORDER BY t.unit_id, c.n", (embedding, unit_id, unit_id),
        )
        return [VoiceSampleVector(r["name"], bytes(r["vector"]), int(r["unit_id"]), int(r["n"])) for r in rows]

    def speaker_matches(self, track_id: int) -> dict[int, str]:
        rows = self.query("SELECT n, name FROM speaker_matches WHERE track_id = ?", (track_id,))
        return {int(r["n"]): r["name"] for r in rows}

    def set_speaker_matches(self, track_id: int, names: dict[int, str]) -> None:
        """Replace what the match by voice named; an empty dict takes it all back."""
        with self.transaction() as db:
            db.execute("DELETE FROM speaker_matches WHERE track_id = ?", (track_id,))
            db.executemany(
                "INSERT INTO speaker_matches (track_id, n, name, updated_at) VALUES (?, ?, ?, ?)",
                [(track_id, n, name, time.time()) for n, name in names.items()],
            )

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
            "SELECT COUNT(*) AS n, COALESCE(SUM(LENGTH(cues_json) + LENGTH(clusters_json) + COALESCE((SELECT SUM(LENGTH(jpeg))"
            " FROM speaker_faces f WHERE f.track_id = t.id), 0)), 0) AS size FROM speaker_tracks t"
            " WHERE created_at < ? AND EXISTS (SELECT 1 FROM speaker_tracks n WHERE n.unit_id = t.unit_id AND"
            " (n.created_at > t.created_at OR (n.created_at = t.created_at AND n.id > t.id)))"
            " AND (NOT EXISTS (SELECT 1 FROM speaker_cue_names c JOIN speaker_vectors v ON v.track_id = c.track_id AND v.n = c.n"
            " WHERE c.track_id = t.id) OR EXISTS (SELECT 1 FROM"
            " speaker_tracks s WHERE s.unit_id = t.unit_id AND s.source_sha256 = t.source_sha256 AND (s.created_at > t.created_at"
            " OR (s.created_at = t.created_at AND s.id > t.id))))", (created_before,),
        )[0]
        return Reclaimed(rows=int(row["n"]), bytes=int(row["size"]))

    def delete_expired_speaker_tracks(self, created_before: float) -> int:
        with self.transaction() as db:
            doomed = (
                "SELECT id FROM speaker_tracks WHERE created_at < ? AND EXISTS (SELECT 1 FROM speaker_tracks n WHERE"
                " n.unit_id = speaker_tracks.unit_id AND (n.created_at > speaker_tracks.created_at OR"
                " (n.created_at = speaker_tracks.created_at AND n.id > speaker_tracks.id)))"
                " AND (NOT EXISTS (SELECT 1 FROM speaker_cue_names c JOIN speaker_vectors v ON v.track_id = c.track_id AND v.n = c.n"
                " WHERE c.track_id = speaker_tracks.id) OR EXISTS (SELECT 1"
                " FROM speaker_tracks s WHERE s.unit_id = speaker_tracks.unit_id AND s.source_sha256 = speaker_tracks.source_sha256"
                " AND (s.created_at > speaker_tracks.created_at OR (s.created_at = speaker_tracks.created_at AND"
                " s.id > speaker_tracks.id))))"
            )
            # The list of the doomed is read once: it looks at ``speaker_cue_names``, which is emptied here.
            ids = [(int(row[0]),) for row in db.execute(doomed, (created_before,)).fetchall()]
            for table in ("speaker_names", "speaker_faces", "speaker_cue_names", "speaker_vectors", "speaker_matches"):
                db.executemany(f"DELETE FROM {table} WHERE track_id = ?", ids)  # nothing outlives its track
            db.executemany("DELETE FROM speaker_tracks WHERE id = ?", ids)
            return len(ids)
