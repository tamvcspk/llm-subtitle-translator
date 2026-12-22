"""Review media (FR-23.3, ADR-20): the pure rules, the service, the CPU lane, the clean-up and the routes.

No test runs ffmpeg: ``FakeMediaPrep`` writes small files where the real one would write a video.
"""
from __future__ import annotations

import base64
import os
import tempfile
import unittest
from array import array
from pathlib import Path
from unittest import mock

from fastapi.testclient import TestClient

from subserver.adapters.media_ffmpeg import FfmpegMediaPrep
from subserver.adapters.speaker_engine import parse_result
from subserver.adapters.store import Store
from subserver.api.web import create_app
from subserver.domain import media, queue_policy as policy
from subserver.domain.config import normalize_app_config
from subserver.domain.speakers import SpeakerCluster, SpeakerResult, SpeakerTrack
from subserver.jobs.jobs import CPU_LANE, DONE, FAILED, MEDIA, MODEL_LANE, QUEUED, RUNNING, SKIPPED
from subserver.jobs.queue import JobQueue
from subserver.services.auth import ConsoleAuth
from subserver.services.cleanup import Cleanup, MEDIA as MEDIA_GROUP
from subserver.services.estimates import Estimator
from subserver.services.media import GIGABYTE, MediaService, cache_root

SRT = "1\n00:00:01,000 --> 00:00:03,000\nHello there.\n\n2\n00:00:10,000 --> 00:00:14,000\nGood bye.\n"
DAY = 86400
JPEG = b"\xff\xd8\xff\xe0small-picture"


class FakeMediaPrep:
    """Writes what a job would, in a few bytes. ``fail`` is the sentence it raises; ``on_run`` is called in the middle."""

    def __init__(self, *, available: bool = True, fail: str = "") -> None:
        self.ok = available
        self.fail = fail
        self.on_run = None
        self.calls: list[tuple[str, tuple[media.Thumb, ...]]] = []

    def available(self) -> bool:
        return self.ok

    def prepare(self, video_path, out_dir, thumbs, on_progress):
        self.calls.append((video_path, tuple(thumbs)))
        (out_dir / media.VIDEO_FILE).write_bytes(bytes(range(256)) * 4)
        (out_dir / media.PEAKS_FILE).write_text('{"per_second":50,"peaks":[1,2]}', encoding="utf-8")
        (out_dir / media.THUMBS_DIR).mkdir()
        for thumb in thumbs:
            (out_dir / media.THUMBS_DIR / media.thumb_name(thumb.n)).write_bytes(JPEG)
        if self.on_run is not None:
            self.on_run()
        on_progress("video", 0.5)
        if self.fail:
            raise media.MediaPrepError(self.fail)
        return 1320.0


class Env:
    def __init__(self, case: unittest.TestCase, **settings) -> None:
        tmp = tempfile.TemporaryDirectory()
        case.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.video = self.root / "show.mkv"
        self.video.write_bytes(b"video")
        self.srt = self.root / "show.en.srt"
        self.srt.write_text(SRT, encoding="utf-8")
        self.settings = {"media_prep": "on_translate", "media_cache_days": 14, "media_cache_max_gb": 20, **settings}
        self.now = [1_000_000.0]
        self.store = Store(":memory:")
        case.addCleanup(self.store.close)
        self.queue = JobQueue(self.store, clock=lambda: self.now[0])
        self.prep = FakeMediaPrep()
        self.service = MediaService(
            self.store, self.queue.jobs, self.prep, self.root / "cache", settings_source=lambda: self.settings,
            enqueue=self.queue.enqueue_media, clock=lambda: self.now[0],
        )
        self.series = self.store.upsert_series("series-1", title="Show")
        self.unit = self.add_unit(1)

    def add_unit(self, episode: int):
        return self.store.get_unit(self.store.upsert_unit(
            series_id=self.series, season=1, episode=episode, title=f"E{episode}", media_type="series",
            video_path=str(self.video), source_path=str(self.srt),
        ))

    def run_cpu(self) -> bool:
        return self.queue.process_once(self.service.run, lane=CPU_LANE)

    def made(self, unit=None):
        unit = unit or self.unit
        self.service.request(unit)
        self.run_cpu()
        return self.store.media_asset(unit.id)

    def jobs(self, *states):
        return self.queue.jobs.by_state(*states)


class DomainTests(unittest.TestCase):
    def test_a_picture_is_taken_in_the_middle_of_each_cue(self):
        self.assertEqual(media.thumb_times([(1, 1.0, 3.0), (2, 10.0, 14.0)]), (media.Thumb(1, 2.0), media.Thumb(2, 12.0)))

    def test_the_peaks_are_the_loudest_sample_of_each_fiftieth_of_a_second_however_the_sound_is_cut(self):
        window = media.PCM_RATE // media.PEAKS_PER_SECOND
        data = array("h", [0] * window + [32767] + [0] * (window - 1) + [-16384] * 10).tobytes()
        whole = media.Peaks()
        whole.feed(data)
        pieces = media.Peaks()
        for i in range(0, len(data), 7):  # odd pieces split a sample in two
            pieces.feed(data[i:i + 7])
        self.assertEqual(whole.done(), [0, 100, 50])
        self.assertEqual(pieces.done(), [0, 100, 50])

    def test_another_file_or_another_recipe_is_another_folder(self):
        self.assertNotEqual(media.cache_key("1:1"), media.cache_key("1:2"))
        self.assertNotEqual(media.cache_key("1:1", "1"), media.cache_key("1:1", "2"))

    def test_the_video_can_be_played_and_sought_by_a_browser_and_no_path_is_read_as_an_option(self):
        args = media.video_args("-odd.mkv", "out.mp4")
        for wanted in ("libx264", "+faststart", "expr:gte(t,n_forced*2)", "file:-odd.mkv", "file:out.mp4"):
            self.assertIn(wanted, args)

    def test_settings_keep_a_known_mode(self):
        self.assertEqual(normalize_app_config({})["media_prep"], "on_translate")
        self.assertEqual(normalize_app_config({"media_prep": "Off"})["media_prep"], "off")
        self.assertEqual(normalize_app_config({"media_prep": "always"})["media_prep"], "on_translate")

    def test_the_cache_is_the_named_folder_or_one_in_the_state(self):
        self.assertEqual(cache_root({"CACHE_DIR": "/x"}, "/state"), Path("/x") / "media")
        if not os.path.isdir("/cache"):
            self.assertEqual(cache_root({}, "/state"), Path("/state") / "cache" / "media")

    def test_without_ffmpeg_nothing_is_made(self):
        prep = FfmpegMediaPrep("no-such-binary")
        self.assertFalse(prep.available())
        with self.assertRaises(media.MediaPrepError):
            prep.prepare("x", Path("."), (), lambda *a: None)


class ServiceTests(unittest.TestCase):
    def test_a_request_makes_the_files_once(self):
        env = Env(self)
        self.assertEqual(env.service.state(env.unit).state, media.ABSENT)
        self.assertEqual(env.service.request(env.unit).state, media.QUEUED)
        env.service.request(env.unit)
        self.assertEqual(len(env.jobs(QUEUED)), 1)
        self.assertTrue(env.run_cpu())
        self.assertEqual([j["result"] for j in env.jobs(DONE)], ["prepared"])
        state = env.service.state(env.unit)
        self.assertEqual((state.state, state.duration), (media.READY, 1320.0))
        self.assertGreater(state.bytes, 1000)
        self.assertEqual(env.prep.calls[0][1], (media.Thumb(1, 2.0), media.Thumb(2, 12.0)))
        self.assertEqual(env.service.file(env.unit, media.THUMBS_DIR, "1.jpg").read_bytes(), JPEG)
        self.assertEqual(env.service.request(env.unit).state, media.READY)
        self.assertEqual(env.jobs(QUEUED), [])

    def test_a_video_that_changed_is_made_again_and_the_old_folder_goes(self):
        env = Env(self)
        env.made()
        first = env.service.file(env.unit, media.VIDEO_FILE).parent
        env.video.write_bytes(b"another release")
        self.assertEqual(env.service.state(env.unit).state, media.ABSENT)
        self.assertIsNone(env.service.file(env.unit, media.VIDEO_FILE))
        env.made()
        self.assertFalse(first.exists())
        self.assertEqual(env.service.state(env.unit).state, media.READY)

    def test_why_there_can_be_no_files_is_said(self):
        env = Env(self)
        env.prep.ok = False
        self.assertEqual(env.service.state(env.unit).state, media.UNAVAILABLE)
        with self.assertRaisesRegex(ValueError, "ffmpeg"):
            env.service.request(env.unit)
        env.prep.ok = True
        env.settings["media_prep"] = "off"
        self.assertEqual(env.service.state(env.unit).state, media.DISABLED)
        env.settings["media_prep"] = "on_open"
        env.video.unlink()
        self.assertEqual(env.service.state(env.unit).state, media.NO_SOURCE)
        self.assertEqual(env.jobs(QUEUED), [])

    def test_a_job_that_fails_leaves_no_half_folder_and_says_why(self):
        env = Env(self)
        env.prep.fail = "the video has no picture"
        with self.assertLogs(level="ERROR"):
            env.service.request(env.unit)
            env.run_cpu()
        state = env.service.state(env.unit)
        self.assertEqual(state.state, media.FAILED)
        self.assertIn("no picture", state.reason)
        self.assertEqual([p for p in env.service.root.rglob("*") if p.is_file()], [])

    def test_a_stopped_job_leaves_nothing_behind(self):
        env = Env(self)
        env.service.request(env.unit)
        job_id = env.jobs(QUEUED)[0]["job_id"]
        env.prep.on_run = lambda: env.queue.stop(job_id)
        env.run_cpu()
        self.assertEqual(env.queue.jobs.state_of(job_id), "cancelled")
        self.assertEqual([p for p in env.service.root.rglob("*") if p.is_file()], [])

    def test_a_video_that_is_gone_when_the_job_runs_ends_it_without_a_fault(self):
        env = Env(self)
        env.service.request(env.unit)
        env.video.unlink()
        env.run_cpu()
        self.assertEqual([j["result"] for j in env.jobs(SKIPPED)], ["skipped-no-media"])

    def test_a_finished_translation_asks_for_the_files_only_on_translate(self):
        env = Env(self)
        job = {"job_id": "t", "unit_id": env.unit.id, "video_path": str(env.video), "subtitle_path": str(env.srt)}
        for mode in ("on_open", "off"):
            env.settings["media_prep"] = mode
            env.service.after_translation(job)
        self.assertEqual(env.jobs(QUEUED), [])
        env.settings["media_prep"] = "on_translate"
        env.service.after_translation(job)
        (queued,) = env.jobs(QUEUED)
        self.assertEqual((queued["kind"], queued["prio"], queued["origin"]), (MEDIA, policy.AUTO, "translation"))
        env.run_cpu()
        env.service.after_translation(job)
        self.assertEqual(env.jobs(QUEUED), [])

    def test_the_estimate_box_says_what_the_cpu_will_do(self):
        env = Env(self)
        item = (env.unit.id, str(env.srt), str(env.video))
        estimator = Estimator(env.store, env.queue, lambda: {}, clock=lambda: env.now[0])
        estimator.media = env.service
        estimate = estimator.of(1, 2, 1, speaker_items=[item])
        self.assertEqual(estimate.media_episodes, 1)
        self.assertEqual(estimate.media_minutes, round(14 * media.SECONDS_PER_MEDIA_SECOND / 60, 1))
        env.made()
        self.assertEqual(estimator.of(1, 2, 1, speaker_items=[item]).media_episodes, 0)
        env.settings["media_prep"] = "on_open"
        self.assertEqual(env.service.plan([(None, str(env.srt), str(env.video))]).episodes, 0)


class LaneTests(unittest.TestCase):
    """ADR-20: one queue, two lanes. A long transcode holds up no translation, and the other way round."""

    def translation(self, env):
        env.queue.jobs.add({"subtitle_path": ""}, key="translate-1")

    def test_each_lane_takes_only_its_own_kinds(self):
        env = Env(self)
        self.translation(env)
        env.service.request(env.unit)
        ran: list[str] = []

        def execute(job, update_status):
            ran.append(job["kind"])
            return "done"

        self.assertTrue(env.queue.process_once(execute, lane=MODEL_LANE))
        self.assertFalse(env.queue.process_once(execute, lane=MODEL_LANE))
        self.assertTrue(env.queue.process_once(execute, lane=CPU_LANE))
        self.assertFalse(env.queue.process_once(execute, lane=CPU_LANE))
        self.assertEqual(ran, ["publish", MEDIA])

    def test_a_translation_runs_while_a_media_job_is_running_and_the_other_way_round(self):
        for outer, inner in ((CPU_LANE, MODEL_LANE), (MODEL_LANE, CPU_LANE)):
            env = Env(self)
            self.translation(env)
            env.service.request(env.unit)
            beside: list[bool] = []

            def execute(job, update_status):
                beside.append(env.queue.process_once(lambda j, u: "done", lane=inner))
                self.assertEqual(env.queue.jobs.state_of(job["job_id"]), RUNNING)
                return "done"

            env.queue.process_once(execute, lane=outer)
            self.assertEqual(beside, [True])
            self.assertEqual(len(env.jobs(DONE)), 2)

    def test_one_media_job_at_a_time_in_the_cpu_lane(self):
        env = Env(self)
        env.service.request(env.unit)
        env.service.request(env.add_unit(2))
        env.prep.on_run = lambda: self.assertEqual(len(env.jobs(RUNNING)), 1)
        env.run_cpu()
        self.assertEqual((len(env.jobs(DONE)), len(env.jobs(QUEUED))), (1, 1))

    def test_a_spent_day_cap_does_not_stop_the_cpu(self):
        env = Env(self)
        env.queue.configure({"max_calls_per_day": 1}, ("model-a",))
        env.store.calls_since = lambda since: 99
        env.service.request(env.unit)
        env.queue.sweep(env.now[0])
        self.assertTrue(env.run_cpu())

    def test_a_crash_puts_a_media_job_back_and_the_third_one_fails_it(self):
        env = Env(self)
        env.service.request(env.unit)
        for expected in (QUEUED, QUEUED, FAILED):
            env.queue.jobs.claim(lambda *a: ({}, {}), lane=CPU_LANE)
            env.queue.recover()
            self.assertEqual(env.queue.jobs.by_state(QUEUED, FAILED)[0]["state"], expected)


class WorkerTests(unittest.TestCase):
    def test_the_worker_asks_after_a_published_translation_only(self):
        import worker

        env = Env(self)
        running = worker.QueueWorker(str(env.root / "queue"), {}, None, None, store=env.store)
        running.review_media = env.service
        job = {"job_id": "t", "unit_id": env.unit.id, "video_path": str(env.video), "subtitle_path": str(env.srt)}
        for status, trigger, expected in (("skipped-not-wanted", "auto", 0), ("translated", "variant", 0), ("translated", "auto", 1)):
            with self.subTest(status=status, trigger=trigger), mock.patch.object(worker, "process_job", return_value=status):
                running.translate_job({**job, "trigger": trigger}, lambda *a, **k: None)
                self.assertEqual(len(env.jobs(QUEUED)), expected)


class CleanupTests(unittest.TestCase):
    def env(self):
        env = Env(self)
        units = [env.unit, env.add_unit(2), env.add_unit(3)]
        for unit in units:
            env.made(unit)
            env.now[0] += DAY
        return env, units

    def states(self, env, units):
        return [env.service.state(u).state for u in units]

    def test_folders_nobody_opened_go_and_opening_one_keeps_it(self):
        env, units = self.env()
        env.now[0] += 12 * DAY  # made 15, 14 and 13 days ago
        env.service.file(units[0], media.VIDEO_FILE)  # opened today
        env.now[0] += 2 * DAY  # not opened for 2, 16 and 15 days
        dry = env.service.reclaim(14, 0, dry_run=True)
        self.assertEqual(dry.rows, 2)
        self.assertEqual(self.states(env, units), [media.READY] * 3)
        self.assertEqual(env.service.reclaim(14, 0).rows, 2)
        self.assertEqual(self.states(env, units), [media.READY, media.ABSENT, media.ABSENT])

    def test_the_oldest_go_until_the_rest_fits(self):
        env, units = self.env()
        for asset, unit in zip([env.store.media_asset(u.id) for u in units], units):
            env.store.save_media_asset(media.MediaAsset(
                unit.id, asset.media_fingerprint, asset.prep_version, bytes=GIGABYTE, opened_at=asset.opened_at,
            ))
        self.assertEqual(env.service.reclaim(0, 2).rows, 1)
        self.assertEqual(self.states(env, units), [media.ABSENT, media.READY, media.READY])
        self.assertEqual(env.service.reclaim(0, 0).rows, 0)

    def test_what_a_crash_left_goes_after_a_day_and_a_folder_being_written_stays(self):
        env = Env(self)
        stale = env.service.root / "77" / ".abc.part"
        fresh = env.service.root / "78" / ".abc.part"
        for folder in (stale, fresh):
            folder.mkdir(parents=True)
            (folder / "review.mp4").write_bytes(b"x")
        old, new = env.now[0] - 2 * DAY, env.now[0]
        os.utime(stale, (old, old))
        os.utime(stale.parent, (old, old))
        os.utime(fresh, (new, new))
        os.utime(fresh.parent, (new, new))
        env.service.reclaim(14, 20)
        self.assertEqual((stale.exists(), fresh.exists()), (False, True))

    def test_the_daily_clean_up_and_clean_up_now_count_the_cache(self):
        env, units = self.env()
        env.now[0] += 30 * DAY
        cleanup = Cleanup(
            env.queue.jobs, None, None, env.store, settings_source=lambda: env.settings, temp_roots=lambda: [],
            media_roots=lambda: [], clock=lambda: env.now[0],
        )
        self.assertFalse(cleanup._group(MEDIA_GROUP, env.now[0], True).enabled)
        cleanup.media_cache = env.service
        report = cleanup._group(MEDIA_GROUP, env.now[0], True)
        self.assertEqual((report.enabled, report.window, report.reclaimed.rows), (True, 14, 3))
        env.settings.update(media_cache_days=0, media_cache_max_gb=0)
        self.assertFalse(cleanup._group(MEDIA_GROUP, env.now[0], True).enabled)


class FaceTests(unittest.TestCase):
    def test_small_jpegs_are_taken_and_anything_else_is_left_out(self):
        good = base64.b64encode(JPEG).decode()
        big = base64.b64encode(JPEG + bytes(70_000)).decode()
        result = parse_result({"cues": [], "clusters": [{"label": "S1", "faces": {
            "Hal": [good, good, good], "Lois": [big, "not base64!", base64.b64encode(b"GIF89a").decode()],
        }}]})
        self.assertEqual(result.clusters[0].faces, (("Hal", (JPEG, JPEG)),))

    def test_the_pictures_are_kept_with_the_track_and_go_with_it(self):
        env = Env(self)
        for sha, at in (("old", 10.0), ("new", 20.0)):
            env.store.save_speaker_track(SpeakerTrack(
                env.unit.id, sha, "1:1", "p", SpeakerResult((), (SpeakerCluster("S1", faces=(("Hal", (JPEG,)),)),)), created_at=at,
            ))
        old = env.store.latest_speaker_track(env.unit.id, "old")
        self.assertEqual(env.store.speaker_face(old.track_id, "S1", "Hal"), JPEG)
        self.assertIsNone(env.store.speaker_face(old.track_id, "S1", "Hal", 1))
        self.assertEqual(env.store.delete_expired_speaker_tracks(100.0), 1)
        self.assertIsNone(env.store.speaker_face(old.track_id, "S1", "Hal"))


class RouteTests(unittest.TestCase):
    PASSWORD = "a-long-test-password"

    def setUp(self):
        self.env = Env(self)
        self.env.store.save_speaker_track(SpeakerTrack(
            self.env.unit.id, "s", "1:1", "p", SpeakerResult((), (SpeakerCluster("S1", faces=(("Hal Jr.", (JPEG,)),)),)),
        ))
        static = self.env.root / "static"
        static.mkdir()
        (static / "index.html").write_text("console", encoding="utf-8")
        self.ctx = {"static_dir": str(static), "media": self.env.service}
        self.base = f"/api/units/{self.env.unit.id}/media"

    def client(self, auth=None):
        app = create_app(self.ctx, auth or ConsoleAuth.from_env({"CONSOLE_AUTH": "off"}))
        return TestClient(app, raise_server_exceptions=False)

    def test_nothing_is_served_without_the_sign_in(self):
        self.env.made()
        client = self.client(ConsoleAuth.from_env({"CONSOLE_USER": "admin", "CONSOLE_PASSWORD": self.PASSWORD}))
        for path in ("", "/review.mp4", "/peaks", "/thumb/1", "/face/S1/Hal%20Jr."):
            with self.subTest(path=path):
                self.assertEqual(client.get(self.base + path).status_code, 401)

    def test_the_state_the_request_and_the_files(self):
        client = self.client()
        self.assertEqual(client.get(self.base).json()["state"], "absent")
        self.assertEqual(client.get(self.base + "/review.mp4").status_code, 404)
        self.assertEqual(client.post(self.base).json()["state"], "queued")
        self.env.run_cpu()
        self.assertEqual(client.get(self.base).json()["state"], "ready")
        whole = client.get(self.base + "/review.mp4")
        self.assertEqual((whole.status_code, len(whole.content), whole.headers["content-type"]), (200, 1024, "video/mp4"))
        self.assertEqual(whole.headers["cache-control"], "private, max-age=3600")
        part = client.get(self.base + "/review.mp4", headers={"Range": "bytes=10-19"})
        self.assertEqual((part.status_code, part.content), (206, bytes(range(10, 20))))
        self.assertEqual(part.headers["content-range"], "bytes 10-19/1024")
        self.assertEqual(client.get(self.base + "/peaks").json()["per_second"], 50)
        self.assertEqual(client.get(self.base + "/thumb/2").content, JPEG)
        self.assertEqual(client.get(self.base + "/face/S1/Hal%20Jr.").content, JPEG)

    def test_what_is_not_there_is_a_404_with_the_error_shape(self):
        self.env.made()
        client = self.client()
        for path in (self.base + "/thumb/99", self.base + "/face/S1/Lois", self.base + "/face/S2/Hal%20Jr.",
                     "/api/units/999/media", "/api/units/999/media/review.mp4"):
            with self.subTest(path=path):
                response = client.get(path)
                self.assertEqual((response.status_code, response.json()), (404, {"error": "not found"}))

    def test_a_request_that_cannot_be_met_is_a_400_that_says_why(self):
        self.env.prep.ok = False
        response = self.client().post(self.base)
        self.assertEqual(response.status_code, 400)
        self.assertIn("ffmpeg", response.json()["error"])


if __name__ == "__main__":
    unittest.main()
