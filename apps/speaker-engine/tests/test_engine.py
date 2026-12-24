"""The speaker engine without a model (NFR-8): the labelling arithmetic, the checks of a request, and the HTTP routes with a
fake diarizer. Standard library only, so it runs wherever the worker's tests run."""

import json
import os
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer

from engine.analysis import Cue, Segment, glue_layout, label_cues, speech_batches, to_episode_time
from engine.runner import MODEL_MISSING, READY, AnalysisError, Diarization, Engine
from engine.server import make_handler


class SpeechBatchTests(unittest.TestCase):
    def test_cues_close_together_are_one_batch_and_padded(self):
        cues = [Cue(1, 1.0, 2.0), Cue(2, 3.0, 4.0), Cue(3, 10.0, 11.0)]
        self.assertEqual(speech_batches(cues), [(0.5, 4.5), (9.5, 11.5)])

    def test_batches_that_touch_after_padding_are_one(self):
        self.assertEqual(speech_batches([Cue(1, 1.0, 2.0), Cue(2, 3.4, 4.0)], gap=1.0, pad=0.5), [(0.5, 2.5), (2.9, 4.5)])
        self.assertEqual(speech_batches([Cue(1, 1.0, 2.0), Cue(2, 3.4, 4.0)], gap=1.0, pad=1.0), [(0.0, 5.0)])

    def test_the_start_is_never_before_zero_and_an_unsorted_subtitle_is_sorted(self):
        self.assertEqual(speech_batches([Cue(2, 20.0, 21.0), Cue(1, 0.1, 1.0)]), [(0.0, 1.5), (19.5, 21.5)])

    def test_no_cues_no_batches(self):
        self.assertEqual(speech_batches([]), [])


class TimeMapTests(unittest.TestCase):
    def test_the_glued_signal_maps_back_to_the_episode(self):
        layout = glue_layout([(10.0, 14.0), (100.0, 103.0)], duration=200.0)
        self.assertEqual([(p.glued_start, p.glued_end, p.start) for p in layout], [(0.0, 4.0, 10.0), (4.0, 7.0, 100.0)])
        found = to_episode_time([Segment(1.0, 2.0, "a"), Segment(5.0, 6.0, "b")], layout)
        self.assertEqual(found, [Segment(11.0, 12.0, "a"), Segment(101.0, 102.0, "b")])

    def test_a_segment_across_a_join_is_split_there(self):
        layout = glue_layout([(10.0, 14.0), (100.0, 103.0)], duration=200.0)
        found = to_episode_time([Segment(3.0, 5.0, "a")], layout)
        self.assertEqual(found, [Segment(13.0, 14.0, "a"), Segment(100.0, 101.0, "a")])

    def test_a_batch_is_cut_at_the_end_of_the_media_and_one_past_it_is_left_out(self):
        layout = glue_layout([(10.0, 14.0), (95.0, 105.0), (150.0, 160.0)], duration=100.0)
        self.assertEqual([(p.glued_end - p.glued_start, p.start) for p in layout], [(4.0, 10.0), (5.0, 95.0)])


class LabelTests(unittest.TestCase):
    CUES = [Cue(1, 0.0, 2.0), Cue(2, 3.0, 5.0), Cue(3, 6.0, 8.0), Cue(4, 9.0, 10.0)]

    def test_the_voice_with_the_largest_overlap_wins_and_names_follow_first_appearance(self):
        segments = [
            Segment(0.0, 2.0, "SPEAKER_07"), Segment(3.0, 3.5, "SPEAKER_01"), Segment(3.5, 5.0, "SPEAKER_07"),
            Segment(6.0, 8.0, "SPEAKER_01"),
        ]
        out = label_cues(self.CUES, segments)
        self.assertEqual([c["label"] for c in out.cues], ["S1", "S1", "S2", ""])
        self.assertEqual(out.cues[1]["confidence"], 0.75)
        self.assertEqual(out.clusters, [
            {"label": "S1", "cues": 2, "seconds": 3.5},
            {"label": "S2", "cues": 1, "seconds": 2.0},
        ])

    def test_a_cue_no_voice_covers_has_no_label_and_counts_as_uncovered(self):
        out = label_cues(self.CUES, [Segment(0.0, 2.0, "x")])
        self.assertEqual([c["label"] for c in out.cues], ["S1", "", "", ""])
        self.assertEqual(out.uncovered, 0.75)
        self.assertEqual(out.cues[2], {"n": 3, "label": "", "confidence": 0.0})

    def test_no_cues_is_not_a_division_by_zero(self):
        out = label_cues([], [])
        self.assertEqual((out.cues, out.clusters, out.uncovered), ([], [], 0.0))


class FakeDiarizer:
    def __init__(self, state=READY, reason="", segments=None, duration=100.0):
        self.state, self.reason = state, reason
        self.segments = segments if segments is not None else [Segment(0.0, 2.0, "a"), Segment(3.0, 5.0, "b")]
        self.duration = duration
        self.runs = []

    def availability(self):
        return self.state, self.reason

    def pipeline_version(self):
        return "fake-1"

    def run(self, media_path, batches, spans=()):
        self.runs.append((media_path, list(batches)))
        return Diarization(self.segments, self.duration)


class Ticking:
    """A clock that moves by ``step`` seconds each time it is read."""

    def __init__(self, step):
        self.now, self.step = 0.0, step

    def __call__(self):
        self.now += self.step
        return self.now


class EngineTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.root = os.path.realpath(self.dir.name)
        self.video = os.path.join(self.root, "Show.S01E01.mkv")
        with open(self.video, "wb") as handle:
            handle.write(b"x")
        self.cues = [{"n": 1, "start": 0.0, "end": 2.0}, {"n": 2, "start": 3.0, "end": 5.0}]

    def engine(self, **kwargs):
        clock = kwargs.pop("clock", Ticking(3.0))
        return Engine(kwargs.pop("diarizer", None) or FakeDiarizer(**kwargs), media_root=self.root, clock=clock)

    def test_status_ready_names_the_pipeline_and_says_nothing_of_speed_before_a_run(self):
        self.assertEqual(self.engine().status(), {
            "state": "ready", "reason": "", "pipeline_version": "fake-1", "faces": False, "faces_reason": "No face reader in this engine.",
        })

    def test_status_without_a_model_says_why(self):
        status = self.engine(state=MODEL_MISSING, reason="Expected the pyannote pipeline at /models/pyannote/config.yaml.").status()
        self.assertEqual(status["state"], "model_missing")
        self.assertIn("/models/pyannote/config.yaml", status["reason"])
        self.assertNotIn("pipeline_version", status)

    def test_analyze_answers_labels_clusters_and_the_pipeline(self):
        diarizer = FakeDiarizer()
        answer = self.engine(diarizer=diarizer).analyze({"media_path": self.video, "cues": self.cues})
        self.assertEqual([c["label"] for c in answer["cues"]], ["S1", "S2"])
        self.assertEqual([(c["label"], c["cues"]) for c in answer["clusters"]], [("S1", 1), ("S2", 1)])
        self.assertEqual((answer["uncovered"], answer["duration"], answer["pipeline_version"]), (0.0, 100.0, "fake-1"))
        self.assertEqual(diarizer.runs, [(self.video, [(0.0, 5.5)])])  # one call, on the batches

    def test_the_measured_speed_is_reported_after_a_run(self):
        engine = self.engine(clock=Ticking(3.0))  # 3 s for 5.5 s of speech
        engine.analyze({"media_path": self.video, "cues": self.cues})
        self.assertEqual(engine.status()["seconds_per_speech_second"], round(3.0 / 5.5, 3))

    def test_a_media_path_outside_the_media_root_is_refused_without_naming_anything(self):
        for path in ("/etc/passwd", os.path.join(self.root, "..", "x.mkv"), os.path.dirname(self.root)):
            with self.subTest(path=path):
                with self.assertRaises(AnalysisError) as raised:
                    self.engine().analyze({"media_path": path, "cues": self.cues})
                self.assertIn("not under the media folder", str(raised.exception))
                self.assertNotIn(path, str(raised.exception))

    def test_a_file_the_engine_cannot_see_says_to_check_the_mount(self):
        with self.assertRaisesRegex(AnalysisError, "mounted at the same path"):
            self.engine().analyze({"media_path": os.path.join(self.root, "gone.mkv"), "cues": self.cues})

    def test_bad_cues_are_refused(self):
        bad = [
            None, [], "x", [{"n": 1}], [{"n": 1, "start": 5, "end": 4}], [{"n": 1, "start": -1, "end": 2}],
            [{"n": 1, "start": float("nan"), "end": 2}], [{"n": "a", "start": 0, "end": 1}],
        ]
        for cues in bad:
            with self.subTest(cues=cues), self.assertRaises(AnalysisError):
                self.engine().analyze({"media_path": self.video, "cues": cues})
        with self.assertRaises(AnalysisError):
            self.engine().analyze([1, 2])

    def test_an_engine_that_is_not_ready_does_not_run(self):
        diarizer = FakeDiarizer(state=MODEL_MISSING, reason="no model")
        with self.assertRaisesRegex(AnalysisError, "no model"):
            self.engine(diarizer=diarizer).analyze({"media_path": self.video, "cues": self.cues})
        self.assertEqual(diarizer.runs, [])


class HttpTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        root = os.path.realpath(self.dir.name)
        self.video = os.path.join(root, "a.mkv")
        with open(self.video, "wb") as handle:
            handle.write(b"x")
        self.diarizer = FakeDiarizer()
        server = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(Engine(self.diarizer, media_root=root)))
        self.url = f"http://127.0.0.1:{server.server_address[1]}"
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)

    def call(self, method, path, body=None, raw=None):
        data = raw if raw is not None else (json.dumps(body).encode() if body is not None else None)
        request = urllib.request.Request(self.url + path, data=data, method=method, headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(request, timeout=10) as response:
                return response.status, json.loads(response.read())
        except urllib.error.HTTPError as exc:
            return exc.code, json.loads(exc.read())

    def test_status_and_analyze(self):
        code, status = self.call("GET", "/status")
        self.assertEqual((code, status["state"]), (200, "ready"))
        code, answer = self.call("POST", "/analyze", {"media_path": self.video, "cues": [{"n": 1, "start": 0, "end": 2}]})
        self.assertEqual(code, 200)
        self.assertEqual(answer["cues"], [{"n": 1, "label": "S1", "confidence": 1.0}])

    def test_a_refused_request_is_a_400_with_the_sentence_the_worker_shows(self):
        code, answer = self.call("POST", "/analyze", {"media_path": "/etc/passwd", "cues": [{"n": 1, "start": 0, "end": 2}]})
        self.assertEqual(code, 400)
        self.assertIn("not under the media folder", answer["error"])
        self.assertEqual(self.call("POST", "/analyze", raw=b"{not json")[0], 400)

    def test_a_failure_inside_is_a_500_that_leaks_nothing(self):
        def boom(media_path, batches):
            raise RuntimeError("secret detail /models/x")

        self.diarizer.run = boom
        with self.assertLogs(level="ERROR"):
            code, answer = self.call("POST", "/analyze", {"media_path": self.video, "cues": [{"n": 1, "start": 0, "end": 2}]})
        self.assertEqual(code, 500)
        self.assertNotIn("secret", answer["error"])

    def test_unknown_routes_are_404(self):
        self.assertEqual(self.call("GET", "/nope")[0], 404)
        self.assertEqual(self.call("POST", "/status", {})[0], 404)


if __name__ == "__main__":
    unittest.main()
