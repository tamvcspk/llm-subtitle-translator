""""Where has it got to" (SPEC FR-24, criterion 34 a-e; P23a). The fixture of ``test_prepare``: no worker, no model."""
from __future__ import annotations

import unittest

from starlette.testclient import TestClient

from subserver.api.answers.progress import ProgressList, UnitProgress
from subserver.api.web import create_app
from subserver.jobs.jobs import CANCELLED, DONE, FAILED, MEDIA, PUBLISH, RUNNING, SPEAKERS, WAITING
from subserver.services.auth import ConsoleAuth
from subserver.services.job_requests import Selection
from subserver.services.progress import ProgressService

from tests.contract_kit import check_answer
from tests.test_catalog import CatalogCase
from tests.test_prepare import Fixture


def service(env) -> ProgressService:
    return ProgressService(env.store, env.queue, settings_source=lambda: env.settings, clock=env.clock.time)


def translate(env, bazarr_id):
    return env.requests.create(env.requests.plan(Selection(items=(env.item(bazarr_id).id,), languages=("vi",))))


def move(env, kind, state, **fields):
    for job in env.jobs_open():
        if job["kind"] == kind:
            env.queue.jobs.transition(job["job_id"], state, **fields)


def steps(row):
    return [(s["id"], s["state"]) for s in row["steps"]]


class ProgressTests(CatalogCase):
    def test_34a_a_review_with_many_jobs_is_one_line_even_with_an_earlier_episodes_extract(self):
        env = Fixture(self)
        env.ask("7102")  # reads the facts of episode 1 too
        answer = service(env).all()
        check_answer(ProgressList, answer)
        (row,) = answer["rows"]
        self.assertEqual((row["unit_id"], row["label"], row["lang"]), (env.unit_id("7102"), "S01E02", "vi"))
        self.assertEqual(steps(row), [
            ("get_ready", "waiting"), ("find_voices", "waiting"), ("review", "todo"), ("translate", "todo"), ("watch", "todo"),
        ])
        self.assertEqual((row["group"], row["stage"], len(row["job_ids"])), ("waiting", "get_ready", 5))
        move(env, SPEAKERS, RUNNING)
        (row,) = service(env).all()["rows"]
        self.assertEqual((row["group"], steps(row)[1]), ("working", ("find_voices", "active")))
        env.finish()
        answer = service(env).all()
        (row,) = answer["rows"]
        self.assertEqual((row["group"], row["stage"], answer["counts"]["needs_you"]), ("needs_you", "review", 1))

    def test_34b_translate_now_has_no_review_step(self):
        env = Fixture(self)
        translate(env, "7101")
        (row,) = service(env).all()["rows"]
        self.assertEqual(steps(row), [("translate", "waiting"), ("watch", "todo")])

    def test_34c_a_later_retranslation_does_not_carry_the_review_of_the_old_request(self):
        env = Fixture(self)
        env.ask("7101")
        env.finish()
        env.clock.advance(10)
        translate(env, "7101")
        (row,) = service(env).all()["rows"]
        self.assertEqual([s["id"] for s in row["steps"]], ["get_ready", "find_voices", "review", "translate", "watch"])
        self.assertEqual(steps(row)[2], ("review", "done"))
        move(env, PUBLISH, DONE, result="translated")
        env.clock.advance(10)
        translate(env, "7101")
        (row,) = service(env).all()["rows"]
        self.assertEqual([s["id"] for s in row["steps"]], ["translate", "watch"])

    def test_34d_reading_spends_nothing_and_reads_no_subtitle(self):
        env = Fixture(self)
        env.ask("7101")
        env.ask("7102")
        env.finish()
        for name in ("7101", "7102"):
            env.media_dir.joinpath("Show", f"Show.S01E0{name[-1]}.en.srt").unlink()
        self.assertEqual(len(service(env).all()["rows"]), 2)
        self.assertEqual(env.store.calls_since(0), 0)

    def test_34e_stopping_one_episode_keeps_what_another_review_still_needs(self):
        env = Fixture(self)
        env.ask("7101")
        env.ask("7102")  # shares the extract of episode 1 and the series' suggest job
        shared = set(env.store.preparation(env.unit_id("7101"), "vi").job_ids) & set(
            env.store.preparation(env.unit_id("7102"), "vi").job_ids)
        self.assertTrue(shared)
        progress = service(env)
        self.assertGreater(progress.stop(env.unit_id("7102"), "vi")["stopped"], 0)
        self.assertEqual({env.queue.jobs.state_of(i) for i in shared} & {CANCELLED}, set())
        (row,) = progress.all()["rows"]
        self.assertEqual(row["unit_id"], env.unit_id("7101"))
        progress.stop(env.unit_id("7101"), "vi")
        self.assertEqual((env.jobs_open(), progress.all()["rows"]), ([], []))

    def test_a_stop_of_a_running_job_shows_until_the_job_ends(self):
        env = Fixture(self)
        translate(env, "7101")
        move(env, PUBLISH, RUNNING)
        progress = service(env)
        self.assertFalse(progress.all()["rows"][0]["stopping"])
        progress.stop(env.unit_id("7101"), "vi")
        (row,) = progress.all()["rows"]
        check_answer(ProgressList, progress.all())
        self.assertEqual((row["group"], row["stopping"]), ("working", True))

    def test_a_running_translation_says_how_far_and_a_finished_one_waits_for_its_preview(self):
        env = Fixture(self)
        translate(env, "7101")
        (job,) = env.jobs_open()
        env.queue.jobs.transition(job["job_id"], RUNNING, payload={**job, "progress_done": 3, "progress_total": 6})
        (row,) = service(env).all()["rows"]
        self.assertEqual((row["group"], row["progress_done"], row["progress_total"]), ("working", 3, 6))
        env.queue.jobs.transition(job["job_id"], DONE, result="translated")
        env.media.request(env.store.get_unit(env.unit_id("7101")))
        (row,) = service(env).all()["rows"]
        self.assertEqual((row["group"], steps(row)[-1]), ("waiting", ("watch", "waiting")))
        move(env, MEDIA, DONE)
        (row,) = service(env).all()["rows"]
        self.assertEqual((row["group"], steps(row)[-1]), ("finished", ("watch", "done")))
        env.clock.advance(25 * 3600)
        self.assertEqual(service(env).all()["rows"], [])

    def test_a_failure_needs_the_admin_and_a_wait_says_why(self):
        env = Fixture(self)
        translate(env, "7101")
        move(env, PUBLISH, WAITING, wait_reason="quota", not_before=env.clock.time() + 60)
        (row,) = service(env).all()["rows"]
        self.assertEqual((row["group"], row["wait_reason"]), ("waiting", "quota"))
        self.assertIsNotNone(row["retry_at"])
        move(env, PUBLISH, FAILED, error="boom")
        (row,) = service(env).all()["rows"]
        self.assertEqual((row["group"], row["error"], steps(row)[0]), ("needs_you", "boom", ("translate", "failed")))
        self.assertEqual(len(row["job_ids"]), 1)

    def test_the_routes(self):
        env = Fixture(self)
        env.ask("7101")
        app = create_app({"progress": service(env), "static_dir": str(env.root)}, ConsoleAuth(user="admin", password="pw"))
        client = TestClient(app)
        client.auth = ("admin", "pw")
        unit_id = env.unit_id("7101")
        self.assertEqual(len(client.get("/api/progress").json()["rows"]), 1)
        one = client.get(f"/api/units/{unit_id}/progress", params={"lang": "vi"}).json()
        check_answer(UnitProgress, one)
        self.assertEqual(one["row"]["unit_id"], unit_id)
        self.assertEqual(client.get(f"/api/units/{unit_id}/progress").status_code, 400)
        self.assertEqual(client.get("/api/units/999/progress", params={"lang": "vi"}).status_code, 404)
        self.assertTrue(client.post(f"/api/units/{unit_id}/stop", json={"lang": "vi"}).json()["ok"])
        self.assertIsNone(client.get(f"/api/units/{unit_id}/progress", params={"lang": "vi"}).json()["row"])


if __name__ == "__main__":
    unittest.main()
