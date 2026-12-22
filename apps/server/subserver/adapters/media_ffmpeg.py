"""The ``MediaPrep`` port over the ffmpeg binary (FR-23.3, ADR-20). The source video is only read."""

from __future__ import annotations

import json
import logging
import os
import shutil
import subprocess
import tempfile
from collections.abc import Callable, Sequence
from pathlib import Path

from ..domain import media

CHUNK = 64 * 1024
THUMB_TIMEOUT = 60.0
THUMB_REPORT_EVERY = 25  # pictures between two heartbeats


class FfmpegMediaPrep:
    """Makes the review files of one video. ``binary`` is looked up once; without it nothing can be made."""

    def __init__(self, binary: str = "ffmpeg") -> None:
        self.binary = shutil.which(binary)

    def available(self) -> bool:
        return self.binary is not None

    def prepare(
        self, video_path: str, out_dir: Path, thumbs: Sequence[media.Thumb], on_progress: Callable[[str, float], None],
    ) -> float:
        """Write the video, the peaks and the pictures into ``out_dir`` (which exists and is empty). ``on_progress(stage,
        share)`` is also the heartbeat: when it raises (the admin stopped the job) ffmpeg is killed and the error goes on.
        Returns the length of the video in seconds, as far as the sound and the progress tell."""
        if self.binary is None:
            raise media.MediaPrepError(media.REASONS[media.UNAVAILABLE])
        expected = max((t.at for t in thumbs), default=0.0)
        duration = self._video(video_path, out_dir / media.VIDEO_FILE, expected, on_progress)
        peaks = self._peaks(video_path, on_progress)
        duration = max(duration, len(peaks) / media.PEAKS_PER_SECOND)
        (out_dir / media.PEAKS_FILE).write_text(
            json.dumps({"per_second": media.PEAKS_PER_SECOND, "peaks": peaks}, separators=(",", ":")), encoding="utf-8",
        )
        self._thumbs(video_path, out_dir / media.THUMBS_DIR, thumbs, on_progress)
        return duration

    # -- the three passes -------------------------------------------------------------------------------------------------------
    def _command(self, args: Sequence[str]) -> list[str]:
        # The transcode must not starve the console or a translation on a small machine. Not on Windows, where a ``nice`` found
        # on the path is a shell tool that rewrites the arguments.
        nice = shutil.which("nice") if os.name == "posix" else None
        return ([nice, "-n", "10"] if nice else []) + [str(self.binary), *args]

    def _run(self, args: Sequence[str], on_output: Callable[[bytes], None], *, lines: bool) -> None:
        """Run ffmpeg, handing over its standard output. Errors go to a file, so a chatty run cannot fill a pipe."""
        with tempfile.TemporaryFile() as errors:
            process = subprocess.Popen(  # noqa: S603 - a list, no shell
                self._command(args), stdout=subprocess.PIPE, stderr=errors, stdin=subprocess.DEVNULL,
            )
            try:
                assert process.stdout is not None
                if lines:
                    for line in process.stdout:
                        on_output(line)
                else:
                    while chunk := process.stdout.read(CHUNK):
                        on_output(chunk)
                code = process.wait()
            finally:
                if process.poll() is None:
                    process.kill()
                    process.wait()
                if process.stdout is not None:
                    process.stdout.close()
            if code != 0:
                errors.seek(max(0, errors.seek(0, os.SEEK_END) - 2000))
                logging.warning("ffmpeg failed (%s): %s", code, errors.read().decode("utf-8", "replace"))
                raise media.MediaPrepError(f"ffmpeg could not read or convert the video (exit code {code}); the log has its words.")

    def _video(self, source: str, target: Path, expected: float, on_progress: Callable[[str, float], None]) -> float:
        seconds = 0.0

        def read(line: bytes) -> None:
            nonlocal seconds
            key, _, value = line.decode("ascii", "replace").strip().partition("=")
            if key == "out_time_us" and value.isdigit():
                seconds = int(value) / 1_000_000
            elif key == "progress":  # one per report, about twice a second
                on_progress("video", min(0.99, seconds / expected) if expected > 0 else 0.0)

        self._run(media.video_args(source, str(target)), read, lines=True)
        return seconds

    def _peaks(self, source: str, on_progress: Callable[[str, float], None]) -> list[int]:
        peaks = media.Peaks()
        seen = 0

        def read(chunk: bytes) -> None:
            nonlocal seen
            peaks.feed(chunk)
            seen += len(chunk)
            if seen >= media.PCM_RATE * 2 * 60:  # a minute of sound
                seen = 0
                on_progress("sound", 0.0)

        try:
            self._run(media.pcm_args(source), read, lines=False)
        except media.MediaPrepError:
            logging.info("No sound could be read from the video; the waveform is empty")
            return []
        return peaks.done()

    def _thumbs(
        self, source: str, folder: Path, thumbs: Sequence[media.Thumb], on_progress: Callable[[str, float], None],
    ) -> None:
        folder.mkdir(exist_ok=True)
        for index, thumb in enumerate(thumbs):
            if index % THUMB_REPORT_EVERY == 0:
                on_progress("pictures", index / len(thumbs))
            target = folder / media.thumb_name(thumb.n)
            try:
                subprocess.run(  # noqa: S603
                    self._command(media.thumb_args(source, thumb.at, str(target))), check=True, timeout=THUMB_TIMEOUT,
                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL,
                )
            except (subprocess.SubprocessError, OSError):
                logging.debug("No picture of cue %s", thumb.n)  # a cue past the end of the video has no picture
