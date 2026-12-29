"""Review media of an episode (FR-23.3, ADR-20): when the files are made, where they are and when they go.

``MediaService`` decides three things and does one:

* what can be said about an episode's files now (``state``: ready, queued, running, absent, or why there can be none);
* when to ask for them: the admin's ``request``, and ``after_translation`` when ``media_prep`` is ``on_translate``;
* what stays in the cache (``reclaim``: not opened for ``media_cache_days``, then the oldest until it fits
  ``media_cache_max_gb``);
* and, for the ``media`` job, makes the files (``run``) in a folder of their own that is renamed into place when whole.

The cache is disposable: it is outside the backup, and a folder that is gone is made again. Nothing here calls a model, and
the source video is only read.
"""

from __future__ import annotations

import json
import logging
import os
import shutil
import time
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from subcore import srt

from ..adapters.store import Store
from ..adapters.telemetry import NULL as NULL_TELEMETRY
from ..domain import media, queue_policy as policy
from ..domain.config import RETENTION_INT_CONFIG_KEYS
from ..domain.ports import MediaPrep, Reclaimed, Telemetry, Unit
from ..domain.speakers import media_fingerprint
from ..jobs.jobs import DONE, FAILED, MEDIA, RUNNING, SKIPPED, JobStore

SECONDS_PER_DAY = 86400
GIGABYTE = 1024 ** 3
PART_SUFFIX = ".part"  # a folder a job is still writing, or one a crash left
PART_MAX_AGE = SECONDS_PER_DAY
TOUCH_EVERY = 3600.0  # a video is read in many requests; "opened" is written at most once an hour
HEARTBEAT_EVERY = 2.0  # ffmpeg reports twice a second; the job row is written less often
DURATION_CACHE_LIMIT = 4096
STAGES = {"video": "Converting the video", "sound": "Reading the sound", "pictures": "Taking a picture of each cue"}


def cache_root(environ: Mapping[str, str], data_dir: str) -> Path:
    """``CACHE_DIR``, else the ``/cache`` mount when there is one, else a folder of the state."""
    named = str(environ.get("CACHE_DIR") or "").strip()
    if not named:
        named = "/cache" if os.name == "posix" and os.path.isdir("/cache") else os.path.join(data_dir, "cache")
    return Path(named) / "media"


@dataclass(frozen=True)
class MediaState:
    """What the console is told about the files of one episode."""

    state: str
    reason: str = ""
    bytes: int = 0
    duration: float = 0.0
    job_id: str = ""


@dataclass(frozen=True)
class MediaPlan:
    """What the episodes of a request would ask of the CPU lane: how many get review media, and about how long it takes."""

    episodes: int = 0
    seconds: float = 0.0


class MediaService:
    def __init__(
        self,
        store: Store,
        jobs: JobStore,
        prep: MediaPrep,
        root: Path,
        *,
        settings_source: Callable[[], dict[str, Any]],
        enqueue: Callable[..., tuple[str, bool]] | None = None,
        telemetry: Telemetry | None = None,
        clock: Callable[[], float] = time.time,
    ) -> None:
        self.store = store
        self.jobs = jobs
        self.prep = prep
        self.root = Path(root)
        self._settings = settings_source
        self.enqueue = enqueue  # ``JobQueue.enqueue_media``; set by the composition root
        self.telemetry: Telemetry = telemetry or NULL_TELEMETRY
        self._clock = clock
        self._durations: dict[tuple[str, float], float] = {}

    # -- settings and places ----------------------------------------------------------------------------------------------------
    def mode(self) -> str:
        value = str(self._settings().get("media_prep") or media.ON_TRANSLATE)
        return value if value in media.PREP_MODES else media.ON_TRANSLATE

    def _limit(self, key: str) -> int:
        default, minimum = RETENTION_INT_CONFIG_KEYS[key]
        try:
            return max(minimum, int(self._settings().get(key, default)))
        except (TypeError, ValueError):
            return default

    def _folder(self, unit_id: int, fingerprint: str, version: str = media.MEDIA_PREP_VERSION) -> Path:
        return self.root / str(int(unit_id)) / media.cache_key(fingerprint, version)

    @staticmethod
    def _video(video_path: str) -> tuple[Path, str] | None:
        """The media file and what identifies it, or None when it is not there to be read."""
        if not video_path:
            return None
        try:
            path = Path(video_path)
            stat = path.stat()
            if not path.is_file():
                return None
        except OSError:
            return None
        return path, media_fingerprint(stat.st_size, stat.st_mtime)

    def _current(self, unit_id: int, fingerprint: str) -> tuple[media.MediaAsset, Path] | None:
        """The files made from the video as it is now, by the recipe of now, that are still on disk."""
        asset = self.store.media_asset(unit_id)
        if asset is None or asset.media_fingerprint != fingerprint or asset.prep_version != media.MEDIA_PREP_VERSION:
            return None
        folder = self._folder(unit_id, fingerprint)
        return (asset, folder) if (folder / media.VIDEO_FILE).is_file() else None

    # -- what the console is told -------------------------------------------------------------------------------------------------
    def state(self, unit: Unit) -> MediaState:
        video = self._video(unit.video_path)
        if video is not None and (current := self._current(unit.id, video[1])) is not None:
            return MediaState(media.READY, bytes=current[0].bytes, duration=current[0].duration)
        open_job = self.jobs.open_for(f"media:{unit.id}", MEDIA)
        if open_job is not None:
            running = open_job["state"] == RUNNING
            return MediaState(media.RUNNING if running else media.QUEUED, str(open_job.get("stage") or "") if running else "",
                              job_id=str(open_job["job_id"]))
        if not self.prep.available():
            return MediaState(media.UNAVAILABLE, media.REASONS[media.UNAVAILABLE])
        if video is None:
            return MediaState(media.NO_SOURCE, media.REASONS[media.NO_SOURCE])
        if self.mode() == media.OFF:
            return MediaState(media.DISABLED, media.REASONS[media.DISABLED])
        last = self.jobs.latest_for(f"media:{unit.id}", FAILED, DONE, SKIPPED, kind=MEDIA)
        if last is not None and last["state"] == FAILED:
            return MediaState(media.FAILED, str(last.get("error") or ""), job_id=str(last["job_id"]))
        return MediaState(media.ABSENT)

    # -- asking ------------------------------------------------------------------------------------------------------------------
    def _payload(self, unit: Unit) -> dict[str, Any]:
        series = self.store.get_series(unit.series_id) if unit.series_id is not None else None
        label = (f"S{unit.season:02d}E{unit.episode:02d}" if unit.season is not None and unit.episode is not None else unit.title)
        return {
            "unit_id": unit.id, "video_path": unit.video_path, "source_path": unit.source_path, "label": label,
            "title": series.title if series else unit.title,
        }

    def request(self, unit: Unit) -> MediaState:
        """The admin asks for the files of an episode. Nothing to do when they are there; raises ``ValueError`` with the
        reason when they cannot be made."""
        now = self.state(unit)
        if now.state in (media.READY, media.QUEUED, media.RUNNING):
            return now
        if now.state in (media.UNAVAILABLE, media.NO_SOURCE, media.DISABLED) or self.enqueue is None:
            raise ValueError(now.reason or media.REASONS[media.UNAVAILABLE])
        self.enqueue(self._payload(unit), prio=policy.INTERACTIVE, origin="manual")
        return self.state(unit)

    def after_translation(self, job: Mapping[str, Any]) -> None:
        """A translation ended: have the episode ready to be watched (``media_prep`` = ``on_translate``). Never raises."""
        try:
            unit_id = int(job.get("unit_id") or 0)
            if not unit_id or self.enqueue is None or self.mode() != media.ON_TRANSLATE or not self.prep.available():
                return
            unit = self.store.get_unit(unit_id)
            if unit is None:
                return
            video_path = str(job.get("video_path") or "") or unit.video_path
            video = self._video(video_path)
            if video is None or self._current(unit_id, video[1]) is not None:
                return
            payload = self._payload(unit)
            payload.update(video_path=video_path, source_path=str(job.get("subtitle_path") or "") or unit.source_path)
            self.enqueue(payload, prio=policy.AUTO, origin="translation")
        except Exception:  # noqa: BLE001 - review media is an extra: it never fails a translation
            logging.exception("Could not queue the review media of job %s", job.get("job_id"))

    # -- the Estimate box --------------------------------------------------------------------------------------------------------
    def plan(self, items: Iterable[tuple[int | None, str, str]], *, asked: bool = False) -> MediaPlan:
        """What these translations would leave for the CPU lane: nothing unless ``media_prep`` is ``on_translate`` and ffmpeg
        is there, else the episodes with no files yet. An item is ``(unit id or None, source subtitle, media file)``; the
        length of an episode is read off its subtitle, so nothing runs."""
        # ``asked``: the admin asks for the files now ("Review first"), so only ``off`` stops them.
        wanted = self.mode() != media.OFF if asked else self.mode() == media.ON_TRANSLATE
        if not wanted or not self.prep.available():
            return MediaPlan()
        episodes, seconds = 0, 0.0
        for unit_id, source_path, video_path in dict.fromkeys(items):
            video = self._video(video_path)
            if video is None or (unit_id and self._current(unit_id, video[1]) is not None):
                continue
            episodes += 1
            seconds += media.estimated_seconds(self._length(source_path))
        return MediaPlan(episodes, seconds)

    def _length(self, source_path: str) -> float:
        try:
            key = (source_path, Path(source_path).stat().st_mtime)
            if key not in self._durations:
                if len(self._durations) > DURATION_CACHE_LIMIT:
                    self._durations.clear()
                self._durations[key] = max((c.end_ms for c in srt.parse_file(source_path)), default=0) / 1000.0
            return self._durations[key]
        except (OSError, srt.SrtError):
            return 0.0

    # -- the media job ----------------------------------------------------------------------------------------------------------
    def run(self, job: dict[str, Any], update_status: Callable[..., None]) -> str:
        unit_id = int(job.get("unit_id") or 0)
        label = str(job.get("label") or "the episode")
        unit = self.store.get_unit(unit_id)
        video_path = str(unit.video_path if unit and unit.video_path else job.get("video_path") or "")
        video = self._video(video_path)
        if unit is None or video is None:
            return "skipped-no-media"  # nothing to convert: the job ends without a fault
        path, fingerprint = video
        if self._current(unit_id, fingerprint) is not None:
            return "cached"
        if not self.prep.available():
            raise RuntimeError(f"Review media of {label} cannot be made: {media.REASONS[media.UNAVAILABLE]}")
        started = self._clock()
        final = self._folder(unit_id, fingerprint)
        part = final.with_name(f".{final.name}{PART_SUFFIX}")
        shutil.rmtree(part, ignore_errors=True)
        part.mkdir(parents=True)
        beat = [float("-inf")]

        def progress(stage: str, share: float) -> None:
            now = time.monotonic()
            if now - beat[0] < HEARTBEAT_EVERY:
                return
            beat[0] = now
            text = STAGES.get(stage, stage)
            update_status(f"{text} of {label}" + (f" · {int(share * 100)}%" if share > 0 else ""))

        try:
            thumbs = media.thumb_times(self._spans(str(job.get("source_path") or "") or unit.source_path))
            update_status(f"{STAGES['video']} of {label}")
            try:
                duration = self.prep.prepare(str(path), part, thumbs, progress)
            except media.MediaPrepError as exc:
                raise RuntimeError(f"Review media of {label} could not be made: {exc}") from None
            manifest = {
                "prep_version": media.MEDIA_PREP_VERSION, "media_fingerprint": fingerprint, "duration": round(duration, 3),
                "video": media.VIDEO_FILE, "peaks": media.PEAKS_FILE, "thumbs": len(thumbs),
            }
            (part / media.MANIFEST_FILE).write_text(json.dumps(manifest), encoding="utf-8")
            size = _size(part)
            shutil.rmtree(final.parent / final.name, ignore_errors=True)
            part.replace(final)
        except BaseException:
            shutil.rmtree(part, ignore_errors=True)
            raise
        for old in final.parent.iterdir():
            if old != final and old.is_dir():
                shutil.rmtree(old, ignore_errors=True)  # files of an older video or recipe
        now = self._clock()
        self.store.save_media_asset(media.MediaAsset(
            unit_id, fingerprint, media.MEDIA_PREP_VERSION, bytes=size, duration=duration, created_at=now, opened_at=now,
        ))
        self.telemetry.event(
            "media.prepared", job_id=str(job.get("job_id") or ""), unit_id=unit_id, reason=f"review media of {label} is ready",
            bytes=size, duration=round(duration, 1), seconds=round(now - started, 1),
        )
        self.reclaim(0, self._limit("media_cache_max_gb"), now=now, keep=unit_id)
        return "prepared"

    @staticmethod
    def _spans(source_path: str) -> list[tuple[int, float, float]]:
        try:
            cues = srt.parse_file(source_path) if source_path else []
        except (OSError, srt.SrtError):
            return []  # no subtitle to read: the video and the sound are still worth having
        return [(n, c.start_ms / 1000.0, c.end_ms / 1000.0) for n, c in enumerate(cues, start=1)]

    # -- serving -------------------------------------------------------------------------------------------------------------------
    def file(self, unit: Unit, *parts: str) -> Path | None:
        """A file of the episode's current folder, or None. The caller builds ``parts`` from constants and numbers only.
        Opening a file keeps the folder from the clean-up for another ``media_cache_days``."""
        video = self._video(unit.video_path)
        current = self._current(unit.id, video[1]) if video else None
        if current is None:
            return None
        asset, folder = current
        path = folder.joinpath(*parts)
        if not path.is_file():
            return None
        if self._clock() - asset.opened_at >= TOUCH_EVERY:
            self.store.touch_media_asset(unit.id, self._clock())
        return path

    # -- cleaning up -------------------------------------------------------------------------------------------------------------
    def reclaim(
        self, max_age_days: int, max_gb: int, *, dry_run: bool = False, now: float | None = None, keep: int = 0,
    ) -> Reclaimed:
        """Drop the folders nobody opened for ``max_age_days``, then the ones opened longest ago until the rest fits
        ``max_gb`` (0 switches either rule off). ``keep`` is never dropped. Also what a crash left half written, and folders
        no row knows."""
        now = self._clock() if now is None else now
        assets = self.store.media_assets()  # the one opened longest ago first
        doomed = [a for a in assets if max_age_days > 0 and a.unit_id != keep and a.opened_at < now - max_age_days * SECONDS_PER_DAY]
        if max_gb > 0:
            gone = {a.unit_id for a in doomed}
            total = sum(a.bytes for a in assets if a.unit_id not in gone)
            for asset in assets:
                if total <= max_gb * GIGABYTE:
                    break
                if asset.unit_id not in gone and asset.unit_id != keep:
                    doomed.append(asset)
                    total -= asset.bytes
        files = size = rows = 0
        for asset in doomed:
            folder = self.root / str(asset.unit_id)
            rows += 1
            size += asset.bytes
            files += _count(folder)
            if not dry_run:
                shutil.rmtree(folder, ignore_errors=True)
                self.store.delete_media_asset(asset.unit_id)
        known = {str(a.unit_id) for a in assets}
        for folder in self._stray(known, now):
            files += _count(folder)
            size += _size(folder)
            if not dry_run:
                shutil.rmtree(folder, ignore_errors=True)
        return Reclaimed(files=files, rows=rows, bytes=size)

    def _stray(self, known: set[str], now: float) -> list[Path]:
        """Folders in the cache that are nobody's: parts older than a day, and episodes without a row that nothing has written
        to for a day (a job puts its row in just after its folder, so a fresh folder is left alone)."""
        if not self.root.is_dir():
            return []
        found: list[Path] = []
        for unit_dir in self.root.iterdir():
            if not unit_dir.is_dir():
                continue
            try:
                parts = [p for p in unit_dir.iterdir() if p.name.endswith(PART_SUFFIX)]
                old = [p for p in parts if p.stat().st_mtime < now - PART_MAX_AGE]
                idle = unit_dir.stat().st_mtime < now - PART_MAX_AGE
                if unit_dir.name not in known and idle and len(old) == len(parts):
                    found.append(unit_dir)
                else:
                    found.extend(old)
            except OSError:
                continue
        return found


def _size(folder: Path) -> int:
    return sum(p.stat().st_size for p in folder.rglob("*") if p.is_file())


def _count(folder: Path) -> int:
    return sum(1 for p in folder.rglob("*") if p.is_file()) if folder.is_dir() else 0
