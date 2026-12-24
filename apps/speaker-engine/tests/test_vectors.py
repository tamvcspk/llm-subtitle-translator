"""P22c2: the voice of single cues. The arithmetic around the embedding model, with stand-ins for numpy, torch and the model
(the engine's tests use the standard library only); the real model is checked on a real episode."""

import base64
import contextlib
import math
import os
import struct
import tempfile
import unittest

from engine.analysis import Segment
from engine.diarizer import SAMPLE_RATE, PyannoteDiarizer
from engine.runner import Diarization, Engine

from .test_engine import FakeDiarizer


class Vector(list):
    """What the few numpy calls of ``_embed`` need of an array."""

    def __truediv__(self, by):
        return Vector(v / by for v in self)

    def astype(self, kind):
        assert kind == "<f4"
        return self

    def tobytes(self):
        return struct.pack(f"<{len(self)}f", *self)


class Numpy:
    class linalg:
        @staticmethod
        def norm(vector):
            return math.sqrt(sum(v * v for v in vector))

    @staticmethod
    def asarray(value):
        return value

    @staticmethod
    def isfinite(vector):
        class All:
            def all(self):
                return all(math.isfinite(v) for v in vector)

        return All()


class Audio(list):
    def __getitem__(self, key):
        found = super().__getitem__(key)
        return Audio(found) if isinstance(key, slice) else found

    def copy(self):
        return self


class Torch:
    inference_mode = staticmethod(contextlib.nullcontext)

    class Clip:
        def __init__(self, data):
            self.data = data

        def __getitem__(self, key):
            return self

    @classmethod
    def from_numpy(cls, data):
        return cls.Clip(data)


class Model:
    """Answers the vectors it was given, one per cue asked, and keeps the length of each clip."""

    def __init__(self, *answers):
        self.answers, self.lengths = list(answers), []

    def _embedding(self, clip):
        self.lengths.append(len(clip.data))
        return [Vector(self.answers.pop(0))]


class EmbedTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = folder.name
        self.diarizer = PyannoteDiarizer(self.folder)
        self.audio = Audio([0.0] * (20 * SAMPLE_RATE))

    def embed(self, model, spans):
        return self.diarizer._embed(model, self.audio, spans, Numpy, Torch)

    def test_each_cue_long_enough_gets_a_unit_vector_of_its_own_sound(self):
        model = Model((3.0, 4.0))
        name, vectors = self.embed(model, [(1, 0.0, 0.4), (2, 1.0, 3.0), (3, 25.0, 27.0)])  # short, good, past the end
        self.assertEqual(model.lengths, [2 * SAMPLE_RATE])
        self.assertEqual(list(vectors), [2])
        self.assertEqual([round(v, 3) for v in struct.unpack("<2f", vectors[2])], [0.6, 0.8])
        self.assertTrue(name.startswith("embedding-of-"))

    def test_a_silent_or_broken_answer_is_left_out(self):
        _, vectors = self.embed(Model((0.0, 0.0), (float("nan"), 1.0)), [(1, 0.0, 1.0), (2, 1.0, 2.0)])
        self.assertEqual(vectors, {})

    def test_the_name_of_the_model_follows_the_content_of_its_file(self):
        os.mkdir(os.path.join(self.folder, "embedding"))
        path = os.path.join(self.folder, "embedding", "pytorch_model.bin")
        names = []
        for content in (b"one", b"two", b"one"):
            with open(path, "wb") as handle:
                handle.write(content)
            names.append(self.embed(Model(), [])[0])
        self.assertNotEqual(names[0], names[1])
        self.assertEqual(names[0], names[2])

    def test_a_model_that_fails_leaves_the_voices_without_vectors(self):
        with self.assertLogs(level="ERROR"):
            self.assertEqual(self.embed(object(), [(1, 0.0, 1.0)]), ("", {}))


class VectorDiarizer(FakeDiarizer):
    def __init__(self, vectors):
        super().__init__(segments=[Segment(0.0, 2.0, "a")])
        self.vectors = vectors

    def run(self, media_path, batches, spans=()):
        self.spans = list(spans)
        return Diarization(self.segments, self.duration, self.vectors, "model-1" if self.vectors else "")


class AnswerTests(unittest.TestCase):
    def analyze(self, vectors):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        video = os.path.join(os.path.realpath(folder.name), "a.mkv")
        with open(video, "wb") as handle:
            handle.write(b"x")
        self.diarizer = VectorDiarizer(vectors)
        engine = Engine(self.diarizer, media_root=os.path.dirname(video))
        return engine.analyze({"media_path": video, "cues": [{"n": 1, "start": 0.0, "end": 2.0}]})

    def test_the_diarizer_is_given_the_cues_and_its_vectors_are_answered(self):
        answer = self.analyze({1: b"\x00\x00\x80?"})
        self.assertEqual(self.diarizer.spans, [(1, 0.0, 2.0)])
        self.assertEqual((answer["embedding"], base64.b64decode(answer["vectors"]["1"])), ("model-1", b"\x00\x00\x80?"))

    def test_with_no_vectors_the_answer_is_as_before(self):
        answer = self.analyze({})
        self.assertNotIn("vectors", answer)
        self.assertNotIn("embedding", answer)


if __name__ == "__main__":
    unittest.main()
