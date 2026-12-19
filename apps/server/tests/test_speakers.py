"""P21a: who speaks each cue (SPEC FR-22, ADR-19, criterion 29 a-e). The engine is a fake (``FakeSpeakerEngine``): no pyannote, no
model, no network, no media decoded. A "video" is any file; a subtitle is a small SRT on disk."""

import json
import tempfile
import unittest
import unittest.mock
import urllib.error
from io import BytesIO
from pathlib import Path

from subserver.adapters.speaker_engine import FakeSpeakerEngine, HttpSpeakerEngine, parse_result
from subserver.adapters.store import Store
from subserver.domain import queue_policy as policy
from subserver.domain.config import DEFAULT_APP_CONFIG, normalize_app_config
from subserver.domain.speakers import (
    DISABLED, MODEL_MISSING, NO_ENGINE, READY, UNHEALTHY, UNSUPPORTED, CueSpan, CueSpeaker, SpeakerCluster,
    SpeakerEngineError, SpeakerResult, SpeakerStatus, SpeakerTrack, estimated_seconds, media_fingerprint, speech_batches,
    speech_seconds,
)
from subserver.domain.translation import SpeakersPendingError
from subserver.jobs.jobs import DONE, FAILED, PUBLISH, READING_KINDS, SPEAKERS, SPEAKERS_WAIT, WAITING, job_name, speakers_key
from subserver.services.cleanup import SPEAKERS as SPEAKERS_GROUP
from subserver.services.estimates import Estimator
from subserver.services.speakers import POLL_SECONDS, SpeakerService

from .queue_harness import SchedulerCase

SRT = (
    "1\n00:00:01,000 --> 00:00:03,000\nHello.\n\n"
    "2\n00:00:03,500 --> 00:00:05,000\nHi.\n\n"
    "3\n00:00:20,000 --> 00:00:22,000\nLater.\n"
)


def spans(*pairs):
    return [CueSpan(n, a, b) for n, (a, b) in enumerate(pairs, start=1)]


class Recorder:
    def __init__(self):
        self.events = []

    def event(self, kind, **data):
        self.events.append((kind, data))

    def signal(self, *a, **k):
        return None

    def llm_call(self, *a, **k):
        raise AssertionError("a speakers job makes no model call")

    def kinds(self):
        return [kind for kind, _ in self.events]


class PureRulesTests(unittest.TestCase):
    def test_cues_close_together_are_one_batch_padded_on_both_sides(self):
        batches = speech_batches(spans((1.0, 3.0), (3.5, 5.0), (20.0, 22.0)))
        self.assertEqual(batches, [(0.5, 5.5), (19.5, 22.5)])

    def test_batches_that_touch_after_padding_are_one(self):
        self.assertEqual(speech_batches(spans((1.0, 2.0), (3.4, 4.0)), gap=1.0, pad=0.5), [(0.5, 2.5), (2.9, 4.5)])  # apart
        self.assertEqual(speech_batches(spans((1.0, 2.0), (3.4, 4.0)), gap=1.0, pad=1.0), [(0.0, 5.0)])  # padding makes them touch

    def test_padding_never_goes_before_zero_and_nothing_gives_nothing(self):
        self.assertEqual(speech_batches(spans((0.2, 1.0)))[0][0], 0.0)
        self.assertEqual(speech_batches([]), [])

    def test_seconds_of_speech_and_the_time_the_engine_needs(self):
        cues = spans((1.0, 3.0), (3.5, 5.0), (20.0, 22.0))
        self.assertAlmostEqual(speech_seconds(cues), 5.0 + 3.0)
        slow = SpeakerStatus(READY, seconds_per_speech_second=2.0)
        self.assertAlmostEqual(estimated_seconds(cues, slow), 16.0)
        self.assertGreater(estimated_seconds(cues, SpeakerStatus(READY)), 0)  # no measure: a default rate

    def test_a_replaced_media_file_has_another_fingerprint(self):
        self.assertNotEqual(media_fingerprint(100, 1_700_000_000.0), media_fingerprint(101, 1_700_000_000.0))
        self.assertNotEqual(media_fingerprint(100, 1_700_000_000.0), media_fingerprint(100, 1_700_000_001.0))


class SettingsTests(unittest.TestCase):
    def test_detect_speakers_is_on_by_default_and_has_no_engine(self):
        self.assertIs(DEFAULT_APP_CONFIG["speaker_enabled"], True)
        self.assertEqual(DEFAULT_APP_CONFIG["speaker_engine_url"], "")
        self.assertEqual(normalize_app_config({})["speaker_wait_minutes"], 30)

    def test_the_setting_is_read_as_a_switch_and_the_address_is_trimmed(self):
        norm = normalize_app_config({"speaker_enabled": "off", "speaker_engine_url": " http://speakers:8000/ ", "speaker_wait_minutes": "-3"})
        self.assertIs(norm["speaker_enabled"], False)
        self.assertEqual(norm["speaker_engine_url"], "http://speakers:8000")
        self.assertEqual(norm["speaker_wait_minutes"], 0)  # a negative wait is no wait
        self.assertIs(normalize_app_config({"speaker_enabled": True})["speaker_enabled"], True)


class StoreTests(unittest.TestCase):
    def setUp(self):
        self.store = Store(":memory:")
        self.addCleanup(self.store.close)
        series_id = self.store.upsert_series("series-1", title="Series")
        self.unit = self.store.get_unit(self.store.upsert_unit(series_id=series_id, season=1, episode=1, title="One", media_type="series"))

    def track(self, sha="a", fingerprint="1:1", pipeline="p1", at=100.0, label="S1"):
        return SpeakerTrack(
            self.unit.id, sha, fingerprint, pipeline,
            SpeakerResult((CueSpeaker(1, label, 0.8), CueSpeaker(2, "", 0.0)), (SpeakerCluster(label, 1, 2.5),), 0.5, 1320.0), created_at=at,
        )

    def test_a_track_is_kept_and_read_back_by_its_key(self):
        self.store.save_speaker_track(self.track())
        found = self.store.get_speaker_track(self.unit.id, "a", "1:1", "p1")
        self.assertEqual(found.result.cues[0], CueSpeaker(1, "S1", 0.8))
        self.assertEqual(found.result.clusters, (SpeakerCluster("S1", 1, 2.5),))
        self.assertEqual((found.result.uncovered, found.result.duration), (0.5, 1320.0))
        for other in (("b", "1:1", "p1"), ("a", "2:1", "p1"), ("a", "1:1", "p2")):  # a changed source, file or pipeline is a new key
            self.assertIsNone(self.store.get_speaker_track(self.unit.id, *other))

    def test_a_track_never_changes(self):
        self.store.save_speaker_track(self.track(label="S1"))
        self.store.save_speaker_track(self.track(label="S9", at=200.0))  # the same key again: ignored
        self.assertEqual(self.store.get_speaker_track(self.unit.id, "a", "1:1", "p1").result.cues[0].label, "S1")

    def test_the_newest_track_of_an_episode_and_of_a_source(self):
        self.store.save_speaker_track(self.track(sha="a", at=100.0, label="S1"))
        self.store.save_speaker_track(self.track(sha="b", at=200.0, label="S2"))
        self.assertEqual(self.store.latest_speaker_track(self.unit.id).result.cues[0].label, "S2")
        self.assertEqual(self.store.latest_speaker_track(self.unit.id, "a").result.cues[0].label, "S1")
        self.assertIsNone(self.store.latest_speaker_track(self.unit.id + 1))
        self.assertEqual(self.store.episodes_with_speaker_track([self.unit.id, 999]), {self.unit.id})

    def test_cleanup_drops_old_tracks_but_never_the_newest_of_an_episode(self):
        self.store.save_speaker_track(self.track(sha="a", at=100.0))
        self.store.save_speaker_track(self.track(sha="b", at=200.0))
        self.store.save_speaker_track(self.track(sha="c", at=300.0))
        self.assertEqual(self.store.expired_speaker_tracks(250.0).rows, 2)
        self.assertEqual(self.store.delete_expired_speaker_tracks(250.0), 2)
        self.assertEqual(self.store.expired_speaker_tracks(10_000.0).rows, 0)  # only the newest is left: it is never expired
        self.assertIsNotNone(self.store.get_speaker_track(self.unit.id, "c", "1:1", "p1"))
        self.assertEqual(self.store.delete_expired_speaker_tracks(10_000.0), 0)


class FakeHttp:
    """What ``HTTPClient`` is to the adapter: ``request_json`` answers from a table and remembers what it was asked."""

    def __init__(self, answers):
        self.answers = answers
        self.asked = []

    def request_json(self, method, url, **kwargs):
        self.asked.append((method, url, kwargs))
        answer = self.answers[(method, url)]
        if isinstance(answer, Exception):
            raise answer
        return answer


class HttpEngineTests(unittest.TestCase):
    def engine(self, answers, url="http://speakers:8000/"):
        self.http = FakeHttp(answers)
        return HttpSpeakerEngine(self.http, lambda: url)

    def test_no_address_is_no_engine_and_nothing_is_asked(self):
        engine = self.engine({}, url="")
        self.assertEqual(engine.status().state, NO_ENGINE)
        with self.assertRaises(SpeakerEngineError):
            engine.analyze("/media/a.mkv", spans((1, 2)))
        self.assertEqual(self.http.asked, [])

    def test_the_status_the_engine_gives(self):
        engine = self.engine({("GET", "http://speakers:8000/status"): {
            "state": "ready", "pipeline_version": "av-1", "seconds_per_speech_second": 0.33}})
        status = engine.status()
        self.assertEqual((status.state, status.reason, status.pipeline_version, status.seconds_per_speech_second), (READY, "", "av-1", 0.33))

    def test_each_state_that_is_not_ready_comes_with_a_sentence(self):
        for state in (MODEL_MISSING, UNSUPPORTED):
            status = self.engine({("GET", "http://speakers:8000/status"): {"state": state, "reason": "no GPU needed"}}).status()
            self.assertEqual(status.state, state)
            self.assertTrue(status.reason)

    def test_an_engine_that_cannot_be_reached_is_unhealthy_and_the_address_is_not_in_the_reason(self):
        status = self.engine({("GET", "http://speakers:8000/status"): ConnectionRefusedError()}).status()
        self.assertEqual(status.state, UNHEALTHY)
        self.assertNotIn("speakers:8000", status.reason)

    def test_a_status_that_is_not_one_is_unhealthy(self):
        for answer in ("nonsense", {"state": "disabled"}, {"state": "who-knows"}):
            self.assertEqual(self.engine({("GET", "http://speakers:8000/status"): answer}).status().state, UNHEALTHY)

    def test_analyze_sends_the_path_and_the_spans_and_no_text(self):
        engine = self.engine({("POST", "http://speakers:8000/analyze"): {
            "cues": [{"n": 1, "label": "S1", "confidence": 0.9}, {"n": 2, "label": "", "confidence": 0}],
            "clusters": [{"label": "S1", "cues": 1, "seconds": 2.0}], "uncovered": 0.5, "duration": 1300}})
        result = engine.analyze("/media/a.mkv", spans((1.0, 3.0), (3.5, 5.0)))
        body = self.http.asked[0][2]["json_body"]
        self.assertEqual(body, {"media_path": "/media/a.mkv", "cues": [{"n": 1, "start": 1.0, "end": 3.0}, {"n": 2, "start": 3.5, "end": 5.0}]})
        self.assertEqual(result.cues[0], CueSpeaker(1, "S1", 0.9))
        self.assertEqual(result.cues[1].label, "")
        self.assertEqual((result.uncovered, result.duration), (0.5, 1300.0))

    def test_the_engine_s_own_reason_reaches_the_admin(self):
        body = json.dumps({"error": "the file has no audio"}).encode()
        error = urllib.error.HTTPError("http://speakers:8000/analyze", 422, "bad", {}, BytesIO(body))
        engine = self.engine({("POST", "http://speakers:8000/analyze"): error})
        with self.assertRaises(SpeakerEngineError) as raised:
            engine.analyze("/media/a.mkv", spans((1, 2)))
        self.assertIn("the file has no audio", str(raised.exception))

    def test_an_answer_that_is_not_a_track_is_an_error(self):
        for answer in ({}, {"cues": "x"}, {"cues": [{"label": "S1"}]}, [], "x"):
            with self.assertRaises(SpeakerEngineError):
                parse_result(answer)

    def test_confidence_and_share_stay_between_zero_and_one(self):
        result = parse_result({"cues": [{"n": 1, "label": "S1", "confidence": 7}], "uncovered": -1})
        self.assertEqual((result.cues[0].confidence, result.uncovered), (1.0, 0.0))


class Env:
    """A subtitle and a media file on disk, a store, a fake engine and the service over them."""

    def __init__(self, test, *, status=None, **settings):
        self.test = test
        self.dir = Path(tempfile.mkdtemp())
        test.addCleanup(lambda: __import__("shutil").rmtree(self.dir, ignore_errors=True))
        self.srt = self.dir / "Show.S01E01.en.srt"
        self.srt.write_text(SRT, encoding="utf-8")
        self.video = self.dir / "Show.S01E01.mkv"
        self.video.write_bytes(b"not really a video")
        self.store = Store(":memory:")
        test.addCleanup(self.store.close)
        self.now = [1_800_000_000.0]
        self.settings = {"speaker_enabled": True, "speaker_wait_minutes": 30, **settings}
        self.engine = FakeSpeakerEngine(status)
        self.telemetry = Recorder()
        from subserver.jobs.queue import JobQueue

        self.queue = JobQueue(self.store, clock=lambda: self.now[0])
        self.service = SpeakerService(
            self.store, self.queue.jobs, self.engine, settings_source=lambda: self.settings, enqueue=self.queue.enqueue_speakers,
            telemetry=self.telemetry, clock=lambda: self.now[0],
        )
        series_id = self.store.upsert_series("series-1", title="Show")
        self.unit = self.store.get_unit(self.store.upsert_unit(
            series_id=series_id, season=1, episode=1, title="One", media_type="series", video_path=str(self.video), source_path=str(self.srt),
        ))
        self.job = {
            "job_id": "t1", "kind": PUBLISH, "unit_id": self.unit.id, "subtitle_path": str(self.srt), "video_path": str(self.video),
            "target_code": "vi", "label": "S01E01", "title": "Show", "prio": policy.INTERACTIVE, "created_at": self.now[0],
        }

    def open_speakers(self):
        return self.queue.jobs.open_for(speakers_key(self.unit.id), SPEAKERS)

    def run_job(self):
        job = self.open_speakers()
        self.test.assertIsNotNone(job)
        return self.service.run(job, lambda *a, **k: None)


class StatusTests(unittest.TestCase):
    """Criterion 29a: every state that is not ``ready`` says why, and the translation of an episode queues no ``speakers`` job."""

    def test_ready_when_the_setting_is_on_and_the_engine_is_ready(self):
        env = Env(self)
        self.assertEqual(env.service.status().state, READY)

    def test_the_switch_off_is_disabled_and_the_engine_is_not_asked(self):
        env = Env(self, speaker_enabled=False)
        status = env.service.status()
        self.assertEqual(status.state, DISABLED)
        self.assertTrue(status.reason)
        self.assertEqual(env.engine.status_calls, 0)
        self.assertEqual(env.service.engine_status().state, READY)  # the engine is still ready: Settings can tell the two apart

    def test_every_other_state_is_a_reason_and_queues_nothing(self):
        for state in (NO_ENGINE, MODEL_MISSING, UNSUPPORTED, UNHEALTHY):
            env = Env(self, status=SpeakerStatus(state, f"why {state}"))
            self.assertEqual(env.service.status().state, state)
            env.service.gate(env.job)  # returns at once: no wait, no job
            self.assertIsNone(env.open_speakers(), state)
            self.assertEqual(env.engine.analyzed, [])

    def test_the_status_is_remembered_for_a_moment_and_asked_again_after_it(self):
        env = Env(self)
        env.service.status()
        env.service.status()
        self.assertEqual(env.engine.status_calls, 1)
        env.now[0] += 60
        env.service.status()
        self.assertEqual(env.engine.status_calls, 2)
        env.service.status(fresh=True)
        self.assertEqual(env.engine.status_calls, 3)


class GateTests(unittest.TestCase):
    """Criterion 29b and 29e: a translation of an episode with no track queues one ``speakers`` job and waits for it."""

    def test_an_episode_with_no_track_queues_one_job_and_the_translation_waits(self):
        env = Env(self)
        with self.assertRaises(SpeakersPendingError) as waiting:
            env.service.gate(env.job)
        self.assertEqual(waiting.exception.retry_at, env.now[0] + POLL_SECONDS)
        job = env.open_speakers()
        self.assertEqual((job["kind"], job["prio"]), (SPEAKERS, policy.INTERACTIVE + 1))  # ahead of the translation that asked
        self.assertEqual(job["video_path"], str(env.video))
        self.assertNotIn("subtitle_path", job)  # no settle window for a job that reads no subtitle
        with self.assertRaises(SpeakersPendingError):
            env.service.gate({**env.job, "speakers_since": waiting.exception.since})
        self.assertEqual(len([j for j in env.queue.jobs.by_state("queued") if j["kind"] == SPEAKERS]), 1)  # not stacked

    def test_the_setting_off_queues_nothing_and_the_translation_goes_on(self):
        env = Env(self, speaker_enabled=False)
        env.service.gate(env.job)
        self.assertIsNone(env.open_speakers())

    def test_an_episode_that_has_its_track_does_not_wait(self):
        env = Env(self)
        with self.assertRaises(SpeakersPendingError):
            env.service.gate(env.job)
        env.run_job()
        env.service.gate({**env.job, "speakers_since": env.now[0]})  # returns: the track is there
        self.assertEqual(len(env.engine.analyzed), 1)

    def test_the_wait_ends_after_speaker_wait_minutes_and_says_why(self):
        env = Env(self, speaker_wait_minutes=10)
        with self.assertRaises(SpeakersPendingError) as waiting:
            env.service.gate(env.job)
        env.now[0] += 11 * 60
        env.service.gate({**env.job, "speakers_since": waiting.exception.since})  # returns: the translation goes on without labels
        self.assertIn("speakers.timeout", env.telemetry.kinds())
        self.assertIsNone(env.service.store.latest_speaker_track(env.unit.id))

    def test_a_wait_of_zero_queues_the_job_for_next_time_and_does_not_wait(self):
        env = Env(self, speaker_wait_minutes=0)
        env.service.gate(env.job)
        self.assertIsNotNone(env.open_speakers())

    def test_a_job_that_ended_without_a_track_is_not_asked_again(self):
        env = Env(self)
        with self.assertRaises(SpeakersPendingError) as waiting:
            env.service.gate(env.job)
        env.queue.jobs.request_stop(env.open_speakers()["job_id"])  # the admin stopped it
        env.service.gate({**env.job, "speakers_since": waiting.exception.since})
        self.assertIn("speakers.skipped", env.telemetry.kinds())
        self.assertIsNone(env.open_speakers())

    def test_no_media_file_means_no_labels_and_no_job(self):
        env = Env(self)
        env.video.unlink()
        env.service.gate(env.job)
        self.assertIsNone(env.open_speakers())
        self.assertIn("speakers.skipped", env.telemetry.kinds())

    def test_a_job_that_is_not_a_translation_is_left_alone(self):
        env = Env(self)
        env.service.gate({**env.job, "kind": "extract"})
        self.assertIsNone(env.open_speakers())

    def test_a_fault_in_the_gate_never_fails_the_translation(self):
        env = Env(self)
        env.service.engine = None  # whatever goes wrong inside
        env.service._status = None
        with self.assertLogs(level="ERROR"):
            env.service.gate(env.job)  # does not raise
        self.assertIsNone(env.open_speakers())


class RunTests(unittest.TestCase):
    """Criterion 29c and 29d: the job makes no model call and never computes a key twice."""

    def test_the_job_keeps_a_track_and_makes_no_model_call(self):
        env = Env(self, speaker_wait_minutes=0)
        env.service.gate(env.job)
        self.assertEqual(env.run_job(), "detected")
        track = env.store.latest_speaker_track(env.unit.id)
        self.assertEqual([c.label for c in track.result.cues], ["S1", "S2", "S1"])
        self.assertEqual(track.pipeline_version, "fake-1")
        self.assertEqual(env.engine.analyzed[0][0], str(env.video))
        self.assertEqual([(c.n, c.start, c.end) for c in env.engine.analyzed[0][1]], [(1, 1.0, 3.0), (2, 3.5, 5.0), (3, 20.0, 22.0)])
        self.assertEqual(env.store.query("SELECT COUNT(*) AS n FROM llm_calls")[0]["n"], 0)  # the recorder would have raised too
        self.assertIn("speakers.detected", env.telemetry.kinds())

    def test_the_same_key_is_not_computed_twice(self):
        env = Env(self, speaker_wait_minutes=0)
        env.service.gate(env.job)
        env.run_job()
        again = {"job_id": "x", "unit_id": env.unit.id, "source_path": str(env.srt), "video_path": str(env.video), "label": "S01E01"}
        self.assertEqual(env.service.run(again, lambda *a, **k: None), "cached")
        self.assertEqual(len(env.engine.analyzed), 1)

    def test_a_changed_subtitle_a_changed_file_or_a_new_pipeline_is_computed_again(self):
        env = Env(self, speaker_wait_minutes=0)
        again = {"job_id": "x", "unit_id": env.unit.id, "source_path": str(env.srt), "video_path": str(env.video), "label": "S01E01"}
        env.service.run(again, lambda *a, **k: None)
        env.srt.write_text(SRT.replace("Later.", "Later, then."), encoding="utf-8")
        self.assertEqual(env.service.run(again, lambda *a, **k: None), "detected")
        env.video.write_bytes(b"a different cut of the video")
        self.assertEqual(env.service.run(again, lambda *a, **k: None), "detected")
        env.engine.set_status(SpeakerStatus(READY, pipeline_version="fake-2"))
        env.service.status(fresh=True)
        self.assertEqual(env.service.run(again, lambda *a, **k: None), "detected")
        self.assertEqual(len(env.engine.analyzed), 4)

    def test_a_job_with_no_media_ends_without_a_fault(self):
        env = Env(self, speaker_wait_minutes=0)
        env.service.gate(env.job)
        env.video.unlink()
        self.assertEqual(env.run_job(), "skipped-no-media")

    def test_an_engine_that_fails_fails_the_job_with_its_reason_and_still_wakes_the_translation(self):
        env = Env(self)
        env.engine.fail = "the file has no audio"
        with self.assertRaises(SpeakersPendingError):
            env.service.gate(env.job)
        # a translation job that waits for the track
        env.queue.jobs.add({**env.job, "kind": PUBLISH}, key="k", job_id="t1", kind=PUBLISH)
        env.queue.jobs.transition("t1", WAITING, wait_reason=SPEAKERS_WAIT, not_before=env.now[0] + 9999)
        with self.assertRaises(RuntimeError) as failed:
            env.run_job()
        self.assertIn("the file has no audio", str(failed.exception))
        self.assertEqual(env.queue.jobs.state_of("t1"), "queued")  # woken at once, not at its not_before

    def test_an_engine_that_is_not_ready_fails_the_job_with_the_reason(self):
        env = Env(self, speaker_wait_minutes=0)
        env.service.gate(env.job)
        env.engine.set_status(SpeakerStatus(MODEL_MISSING, "put the model in /models"))
        with self.assertRaises(RuntimeError) as failed:
            env.run_job()
        self.assertIn("/models", str(failed.exception))


class QueueTests(SchedulerCase):
    """The queue gives a ``speakers`` job no model and no wait for the provider; a translation that waits is woken by it."""

    def speakers(self, unit_id=7, **extra):
        added, new = self.queue.enqueue_speakers({"unit_id": unit_id, "label": "S01E01", "title": "Show", **extra})
        self.assertTrue(new)
        return added

    def test_it_is_a_reading_kind_with_a_name_and_a_key(self):
        self.assertIn(SPEAKERS, READING_KINDS)
        self.assertEqual(job_name({"kind": SPEAKERS, "title": "Show", "label": "S01E01"}), "Detect speakers · Show · S01E01")
        self.assertEqual(speakers_key(7), "speakers:7")

    def test_one_job_per_episode_and_a_second_request_lifts_it(self):
        first = self.speakers()
        again, new = self.queue.enqueue_speakers({"unit_id": 7, "label": "S01E01"}, prio=policy.INTERACTIVE + 1)
        self.assertFalse(new)
        self.assertEqual(again, first)
        self.assertEqual(self.job(first)["prio"], policy.INTERACTIVE + 1)  # lifted to the higher class
        self.queue.enqueue_speakers({"unit_id": 7, "label": "S01E01"}, prio=policy.AUTO)
        self.assertEqual(self.job(first)["prio"], policy.INTERACTIVE + 1)  # and never lowered

    def test_it_runs_with_no_model_even_when_the_quota_is_spent_and_the_breaker_is_open(self):
        self.configure(models=("light",))
        job_id = self.speakers()
        health = policy.Health(policy.EXHAUSTED, 0, 0, self.clock.time() + 9999, "spent")
        self.queue.jobs.set_health("gemini", "light", health)
        self.queue.jobs.set_health("gemini", policy.ALL_MODELS, policy.Health(policy.INVALID, 0, 0, 0.0, "auth"))
        seen = []
        ran = self.queue.process_once(lambda job, update: (seen.append(job.get("gst_model")), "detected")[1])
        self.assertTrue(ran)
        self.assertEqual(seen, [None])  # no model was picked for it
        self.assertEqual(self.state(job_id), DONE)

    def test_a_translation_that_waits_for_the_track_is_parked_and_woken(self):
        translation = self.add("t1")
        self.queue.configure({}, ("light",), "gemini")

        def wait(job, update):
            raise SpeakersPendingError("no track yet", retry_at=self.clock.time() + 600, since=self.clock.time())

        self.assertEqual(self.tick(wait), "t1")
        job = self.job(translation)
        self.assertEqual((job["state"], job["wait_reason"]), (WAITING, SPEAKERS_WAIT))
        self.assertEqual(job["speakers_since"], self.clock.time())
        self.assertIsNone(self.tick())  # it is not in line before its time

    def test_waking_only_touches_the_waiting_jobs_of_that_episode_and_that_reason(self):
        for name, unit, reason in (("a", 7, SPEAKERS_WAIT), ("b", 8, SPEAKERS_WAIT), ("c", 7, "context")):
            self.add(name, unit_id=unit)
            self.queue.jobs.transition(name, WAITING, wait_reason=reason, not_before=self.clock.time() + 9999)
        self.assertEqual(self.queue.jobs.wake_waiting(7, SPEAKERS_WAIT), 1)
        self.assertEqual([self.state(n) for n in "abc"], ["queued", "waiting", "waiting"])

    def test_a_waiting_translation_goes_back_in_line_when_its_time_comes(self):
        translation = self.add("t1")
        self.queue.jobs.transition(translation, WAITING, wait_reason=SPEAKERS_WAIT, not_before=self.clock.time() + 100)
        self.assertIsNone(self.tick())
        self.assertEqual(self.tick(advance=101), "t1")


class EstimateTests(unittest.TestCase):
    """Criterion 29b: the box says how long the engine takes, and that it costs no call."""

    def estimator(self, env):
        est = Estimator(env.store, env.queue, lambda: env.settings, clock=lambda: env.now[0])
        est.speakers = env.service
        return est

    def item(self, env):
        return (env.unit.id, str(env.srt), str(env.video))

    def test_an_episode_with_no_track_is_counted_with_its_minutes(self):
        env = Env(self)
        estimate = self.estimator(env).of(1, 3, 1, speaker_items=[self.item(env)])
        self.assertEqual(estimate.speaker_episodes, 1)
        self.assertEqual(estimate.calls, 1)  # the engine adds no model call
        self.assertGreaterEqual(estimate.speaker_minutes, 0.0)

    def test_the_same_episode_asked_twice_counts_once(self):
        env = Env(self)
        item = self.item(env)
        self.assertEqual(self.estimator(env).of(2, 6, 2, speaker_items=[item, item]).speaker_episodes, 1)

    def test_an_episode_that_has_its_track_is_not_counted(self):
        env = Env(self, speaker_wait_minutes=0)
        env.service.gate(env.job)
        env.run_job()
        estimate = self.estimator(env).of(1, 3, 1, speaker_items=[self.item(env)])
        self.assertEqual((estimate.speaker_episodes, estimate.speaker_minutes), (0, None))

    def test_an_episode_the_worker_has_not_met_has_no_track_by_definition(self):
        env = Env(self)
        estimate = self.estimator(env).of(1, 3, 1, speaker_items=[(None, str(env.srt), str(env.video))])
        self.assertEqual(estimate.speaker_episodes, 1)

    def test_off_or_not_ready_or_not_asked_the_box_has_no_speaker_line(self):
        for env in (Env(self, speaker_enabled=False), Env(self, status=SpeakerStatus(NO_ENGINE))):
            estimate = self.estimator(env).of(1, 3, 1, speaker_items=[self.item(env)])
            self.assertEqual((estimate.speaker_episodes, estimate.speaker_minutes), (0, None))
        env = Env(self)
        self.assertEqual(self.estimator(env).of(1, 3, 1).speaker_episodes, 0)  # a caller that gave no items
        self.assertEqual(Estimator(env.store, env.queue, lambda: env.settings).of(1, 3, 1, speaker_items=[self.item(env)]).speaker_episodes, 0)

    def test_the_engine_s_own_measure_sets_the_minutes(self):
        slow = Env(self, status=SpeakerStatus(READY, pipeline_version="p", seconds_per_speech_second=6.0))
        fast = Env(self, status=SpeakerStatus(READY, pipeline_version="p", seconds_per_speech_second=0.6))
        a = self.estimator(slow).of(1, 3, 1, speaker_items=[self.item(slow)]).speaker_minutes
        b = self.estimator(fast).of(1, 3, 1, speaker_items=[self.item(fast)]).speaker_minutes
        self.assertGreater(a, b)


class FakeMedia:
    def target_still_missing(self, job):
        return None

    def refresh(self, job):
        return None


class NoMetadata:
    def description(self, job):
        return ""


class ProcessJobTests(unittest.TestCase):
    """Criterion 29b, 29e at the worker's door: the gate runs past every reason to skip, before the translation."""

    def process(self, env, job, attempt):
        import worker

        return worker.process_job(job, {}, None, None, None, attempt, media=FakeMedia(), metadata=NoMetadata(), speakers=env.service)

    def test_a_translation_waits_for_the_track_before_it_asks_the_model_anything(self):
        env = Env(self)
        attempt = unittest.mock.Mock()
        job = {**env.job, "source_code": "en", "provider": "gemini-console"}
        with self.assertRaises(SpeakersPendingError):
            self.process(env, job, attempt)
        attempt.run.assert_not_called()
        self.assertIsNotNone(env.open_speakers())

    def test_once_the_track_is_there_the_translation_runs(self):
        env = Env(self)
        attempt = unittest.mock.Mock()
        attempt.run.return_value = "translated"
        job = {**env.job, "source_code": "en", "provider": "gemini-console"}
        with self.assertRaises(SpeakersPendingError):
            self.process(env, job, attempt)
        env.run_job()
        self.assertEqual(self.process(env, job, attempt), "translated")
        attempt.run.assert_called_once()

    def test_a_job_that_is_skipped_never_asks_the_engine(self):
        env = Env(self)
        (env.dir / "Show.S01E01.vi.srt").write_text("already there", encoding="utf-8")
        attempt = unittest.mock.Mock()
        job = {**env.job, "source_code": "en", "provider": "gemini-console", "output_path": str(env.dir / "Show.S01E01.vi.srt")}
        self.assertEqual(self.process(env, job, attempt), "skipped")
        self.assertIsNone(env.open_speakers())
        self.assertEqual(env.engine.analyzed, [])

    def test_a_retranslation_of_an_episode_with_a_track_does_not_wait(self):
        env = Env(self, speaker_wait_minutes=0)
        env.service.gate(env.job)
        env.run_job()
        attempt = unittest.mock.Mock()
        attempt.run.return_value = "translated"
        job = {**env.job, "source_code": "en", "provider": "gemini-console", "trigger": "retranslate"}
        self.assertEqual(self.process(env, job, attempt), "translated")


class CleanupGroupTests(unittest.TestCase):
    def test_the_retention_setting_and_the_group_exist(self):
        self.assertEqual(DEFAULT_APP_CONFIG["retention_speakers_days"], 90)
        self.assertEqual(SPEAKERS_GROUP, "speakers")


if __name__ == "__main__":
    unittest.main()
