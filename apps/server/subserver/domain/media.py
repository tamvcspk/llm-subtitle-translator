"""Review media (FR-23.3, ADR-20): the pure part of the job that makes what the admin watches and listens to.

The ``media`` job turns one source video (read only) into a small copy a browser can play, the peaks of its sound and one
small picture per cue, all in a cache that can be thrown away. This module holds what needs no disk and no process: the
ffmpeg arguments, the key of the cache, the peaks from raw PCM, the moment of each picture and the arithmetic of the
Estimate box. ``adapters/media_ffmpeg.py`` runs the commands; ``services/media.py`` decides when.
"""

from __future__ import annotations

import hashlib
from array import array
from dataclasses import dataclass
from typing import Iterable, Sequence

# Bumped when the files a job makes change (size, codec, what is in the folder): an older folder is then made again.
MEDIA_PREP_VERSION = "1"

# The names inside one cache folder. Nothing else is ever served from it.
VIDEO_FILE = "review.mp4"
PEAKS_FILE = "peaks.json"
THUMBS_DIR = "thumbs"
MANIFEST_FILE = "manifest.json"

VIDEO_HEIGHT = 540
KEYFRAME_SECONDS = 2
AUDIO_BITRATE = "96k"
PCM_RATE = 8000  # samples per second the peaks are read from
PEAKS_PER_SECOND = 50
THUMB_WIDTH = 320

# Settings: when the files are made.
ON_TRANSLATE, ON_OPEN, OFF = "on_translate", "on_open", "off"
PREP_MODES = (ON_TRANSLATE, ON_OPEN, OFF)

# What the admin can be told about the review media of an episode.
READY, QUEUED, RUNNING, ABSENT, FAILED, UNAVAILABLE, NO_SOURCE, DISABLED = (
    "ready", "queued", "running", "absent", "failed", "media_unavailable", "no_source", "off",
)

REASONS = {
    UNAVAILABLE: "This image has no ffmpeg, so no review media can be made.",
    NO_SOURCE: "The media file of this episode is not there to be read.",
    DISABLED: "Review media is switched off in Settings.",
}

# Seconds of CPU one second of video takes. NOT MEASURED on the homeserver yet (P22b): a guess for the Estimate box.
SECONDS_PER_MEDIA_SECOND = 0.3


class MediaPrepError(RuntimeError):
    """ffmpeg could not make the files. The message is a sentence for the admin."""


@dataclass(frozen=True)
class Thumb:
    """One picture: of cue ``n``, taken ``at`` seconds into the video."""

    n: int
    at: float


@dataclass(frozen=True)
class MediaAsset:
    """One folder of the cache: what it was made from, how big it is and when it was last opened."""

    unit_id: int
    media_fingerprint: str
    prep_version: str
    bytes: int = 0
    duration: float = 0.0
    created_at: float = 0.0
    opened_at: float = 0.0


def cache_key(media_fingerprint: str, prep_version: str = MEDIA_PREP_VERSION) -> str:
    """The folder of one episode's files: another media file or another recipe gets another folder."""
    return hashlib.sha1(f"{media_fingerprint}|{prep_version}".encode("utf-8")).hexdigest()[:16]


def thumb_times(spans: Iterable[tuple[int, float, float]]) -> tuple[Thumb, ...]:
    """The middle of each cue ``(n, start, end)``, in seconds."""
    return tuple(Thumb(n, round(max(0.0, (start + end) / 2.0), 3)) for n, start, end in spans)


def video_args(source: str, target: str) -> list[str]:
    """The copy a browser plays: H.264 Main at 540p, AAC, a keyframe every two seconds (seeking), the index in front.

    A plain MP4 with ``+faststart`` and not a fragmented one: the two exclude each other, and range requests are what
    Safari needs to seek."""
    return [
        "-nostdin", "-y", "-i", f"file:{source}", "-map", "0:v:0", "-map", "0:a:0?", "-sn", "-dn",
        "-vf", f"scale=-2:min({VIDEO_HEIGHT}\\,ih)",  # never scaled up; the comma is escaped for the filter graph
        "-c:v", "libx264", "-preset", "veryfast", "-profile:v", "main", "-pix_fmt", "yuv420p",
        "-b:v", "900k", "-maxrate", "1200k", "-bufsize", "2400k",
        "-force_key_frames", f"expr:gte(t,n_forced*{KEYFRAME_SECONDS})",
        "-c:a", "aac", "-b:a", AUDIO_BITRATE, "-ac", "2",
        "-movflags", "+faststart", "-progress", "pipe:1", "-nostats", f"file:{target}",
    ]


def pcm_args(source: str) -> list[str]:
    """The sound as raw 16-bit mono on standard output, for the peaks."""
    return [
        "-nostdin", "-v", "error", "-i", f"file:{source}", "-map", "0:a:0", "-vn", "-ac", "1", "-ar", str(PCM_RATE),
        "-f", "s16le", "pipe:1",
    ]


def thumb_args(source: str, at: float, target: str) -> list[str]:
    """One picture at ``at`` seconds: the seek is before the input, so ffmpeg jumps instead of decoding up to there."""
    return [
        "-nostdin", "-v", "error", "-y", "-ss", f"{at:.3f}", "-i", f"file:{source}", "-frames:v", "1",
        "-vf", f"scale={THUMB_WIDTH}:-2", "-q:v", "5", f"file:{target}",
    ]


def thumb_name(n: int) -> str:
    return f"{int(n)}.jpg"


class Peaks:
    """The loudest sample of each fiftieth of a second, 0..100, fed with the PCM as it arrives."""

    def __init__(self, rate: int = PCM_RATE, per_second: int = PEAKS_PER_SECOND) -> None:
        self.window = rate // per_second  # samples per peak
        self.values: list[int] = []
        self._rest = b""
        self._samples = array("h")

    def feed(self, data: bytes) -> None:
        data = self._rest + data
        even = len(data) - len(data) % 2
        self._rest = data[even:]
        self._samples.frombytes(data[:even])
        full = len(self._samples) - len(self._samples) % self.window
        for start in range(0, full, self.window):
            self.values.append(_peak(self._samples[start:start + self.window]))
        del self._samples[:full]

    def done(self) -> list[int]:
        if self._samples:
            self.values.append(_peak(self._samples))
            self._samples = array("h")
        return self.values


def _peak(samples: Sequence[int]) -> int:
    return min(100, round(max(max(samples), -min(samples)) * 100 / 32767))


def estimated_seconds(duration: float) -> float:
    """About how long a job takes for a video of this length (see ``SECONDS_PER_MEDIA_SECOND``)."""
    return max(0.0, duration) * SECONDS_PER_MEDIA_SECOND
