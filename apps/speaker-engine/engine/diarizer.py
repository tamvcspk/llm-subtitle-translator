"""The real diarizer: pyannote on CPU, over the speech batches glued into one signal.

Needs torch, numpy and pyannote.audio and the user's own model (their licence and Hugging Face token; the engine never
downloads). Nothing here is imported until the first analysis, so ``status`` answers on a machine that lacks them.
This file is the one part the unit tests do not run: it is checked on the homeserver against a real episode.
"""

from __future__ import annotations

import os
import subprocess
import threading
from typing import Sequence

from .analysis import Segment, glue_layout, to_episode_time
from .runner import MODEL_MISSING, READY, UNSUPPORTED, Diarization

SAMPLE_RATE = 16000
SETTINGS_VERSION = 1  # bumped when batching or labelling changes what a track would say
FFMPEG_TIMEOUT = 1800


def _int_env(name: str) -> int | None:
    try:
        value = int(os.environ.get(name, ""))
    except ValueError:
        return None
    return value if value > 0 else None


class PyannoteDiarizer:
    def __init__(self, pipeline_dir: str) -> None:
        self.pipeline_dir = pipeline_dir
        self.config = os.path.join(pipeline_dir, "config.yaml")
        self.min_speakers = _int_env("SPEAKER_MIN_SPEAKERS")
        self.max_speakers = _int_env("SPEAKER_MAX_SPEAKERS")
        self._pipeline = None
        self._lock = threading.Lock()

    def availability(self) -> tuple[str, str]:
        if not os.path.isfile(self.config):
            return MODEL_MISSING, f"Expected the pyannote pipeline at {self.config}."
        try:
            import numpy  # noqa: F401
            import pyannote.audio  # noqa: F401
            import torch  # noqa: F401
        except ImportError as exc:
            return UNSUPPORTED, f"A required library is missing in the engine image: {exc.name}."
        return READY, ""

    def pipeline_version(self) -> str:
        try:
            from importlib.metadata import version

            library = version("pyannote.audio")
        except Exception:  # noqa: BLE001
            library = "unknown"
        name = os.path.basename(os.path.normpath(self.pipeline_dir))
        bounds = f"{self.min_speakers or ''}-{self.max_speakers or ''}"
        return f"pyannote-{library}+{name}+s{SETTINGS_VERSION}+n{bounds}"

    def _load(self):
        with self._lock:
            if self._pipeline is None:
                import torch
                from pyannote.audio import Pipeline

                threads = _int_env("SPEAKER_THREADS")
                if threads:
                    torch.set_num_threads(threads)
                pipeline = Pipeline.from_pretrained(self.config)
                pipeline.to(torch.device("cpu"))
                self._pipeline = pipeline
            return self._pipeline

    def run(self, media_path: str, batches: Sequence[tuple[float, float]]) -> Diarization:
        import numpy as np
        import torch

        audio = self._decode(media_path, np)
        duration = len(audio) / SAMPLE_RATE
        layout = glue_layout(batches, duration)
        if not layout:
            return Diarization([], duration)
        glued = np.concatenate([
            audio[int(place.start * SAMPLE_RATE):int((place.start + place.glued_end - place.glued_start) * SAMPLE_RATE)]
            for place in layout
        ])
        pipeline = self._load()
        kwargs = {}
        if self.min_speakers:
            kwargs["min_speakers"] = self.min_speakers
        if self.max_speakers:
            kwargs["max_speakers"] = self.max_speakers
        with torch.inference_mode():
            result = pipeline({"waveform": torch.from_numpy(glued)[None, :], "sample_rate": SAMPLE_RATE}, **kwargs)
        # pyannote 3.x answers an Annotation; 4.x answers an object that holds it.
        annotation = getattr(result, "speaker_diarization", result)
        found = [Segment(float(turn.start), float(turn.end), str(speaker)) for turn, _, speaker in annotation.itertracks(yield_label=True)]
        return Diarization(to_episode_time(found, layout), duration)

    @staticmethod
    def _decode(media_path: str, np):
        """The first audio track as 16 kHz mono floats, decoded by ffmpeg (no file is written)."""
        command = [
            "ffmpeg", "-nostdin", "-v", "error", "-i", media_path, "-map", "0:a:0", "-ac", "1", "-ar", str(SAMPLE_RATE),
            "-f", "f32le", "-",
        ]
        try:
            done = subprocess.run(command, capture_output=True, timeout=FFMPEG_TIMEOUT, check=False)
        except subprocess.TimeoutExpired:
            raise RuntimeError("Decoding the audio took too long.") from None
        if done.returncode != 0 or not done.stdout:
            raise RuntimeError("The media file has no audio track the engine can read.")
        return np.frombuffer(done.stdout, dtype=np.float32)
