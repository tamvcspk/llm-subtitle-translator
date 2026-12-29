""""Review first, then translate" (SPEC FR-23.5, criteria 30f and 32; P22d). Fake Bazarr, fake speaker engine, fake ffmpeg,
no worker running and no model."""
from __future__ import annotations

import unittest

from starlette.testclient import TestClient

from subserver.adapters.speaker_engine import FakeSpeakerEngine
from subserver.api.answers.prepare import PrepareEstimate, PrepareStarted, PrepareView
from subserver.api.web import create_app
from subserver.domain.speakers import DISABLED, CueSpeaker, SpeakerCluster, SpeakerResult, SpeakerStatus, SpeakerTrack
from subserver.jobs.jobs import DONE, EXTRACT, MEDIA, SPEAKERS, SUGGEST, PUBLISH
from subserver.services.auth import ConsoleAuth
from subserver.services.job_requests import Selection
from subserver.services.media import MediaService
from subserver.services.memory import StoryMemory
from subserver.services.prepare import PrepareService
from subserver.services.proposals import FactsProposer
from subserver.services.speakers import SpeakerService
from subserver.services.suggestions import Proposal, SuggestionService
from subserver.services.versions import sha256_file

from tests.contract_kit import check_answer
from tests.test_catalog import CatalogCase, Env
from tests.test_media import FakeMediaPrep

TALK = "".join(
    f"{n}\n00:00:{n * 2:02d},000 --> 00:00:{n * 2 + 1:02d},000\nLine {n}\n\n" for n in range(1, 7)
)


class Fixture(Env):
    """Two episodes of one series with memory on, a speaker engine and ffmpeg, as the worker wires them."""

    def __init__(self, case, *, engine=True, **settings):
        super().__init__(case, memory_enabled=True, speaker_enabled=True, **settings)
        for n in (1, 2):
            entry = self.episode(n)
            self.media_dir.joinpath("Show", f"Show.S01E{n:02d}.en.srt").write_text(TALK, encoding="utf-8")
            (self.media_dir / "Show" / f"Show.S01E{n:02d}.mkv").write_bytes(b"video")
        self.sync.run()
        get = lambda: self.settings
        self.memory = StoryMemory(self.store, self.store, settings_source=get)
        self.requests.memory = self.memory
        self.suggestions = SuggestionService(self.store, self.library, settings_source=get)
        self.proposer = FactsProposer(self.memory, self.suggestions, settings_source=get)
        self.proposer.jobs = self.queue
        self.engine = FakeSpeakerEngine() if engine else FakeSpeakerEngine(SpeakerStatus(DISABLED, "off"))
        self.speakers = SpeakerService(
            self.store, self.queue.jobs, self.engine, settings_source=get, enqueue=self.queue.enqueue_speakers,
        )
        self.media = MediaService(
            self.store, self.queue.jobs, FakeMediaPrep(), self.root / "cache", settings_source=get,
            enqueue=self.queue.enqueue_media,
        )
        self.requests.estimator.speakers = self.speakers
        self.requests.estimator.media = self.media
        self.prepare = PrepareService(
            self.store, self.library, self.queue, self.requests, self.speakers, self.media, self.suggestions, self.proposer,
            settings_source=get, clock=self.clock.time,
        )

    def ask(self, *bazarr_ids, **body):
        return self.prepare.request({"items": self.ids(*bazarr_ids), "languages": ["vi"], **body})

    def kinds(self):
        return sorted(job["kind"] for job in self.jobs_open())

    def finish(self):
        for job in self.jobs_open():
            self.queue.jobs.transition(job["job_id"], DONE)

    def unit_id(self, bazarr_id):
        return next(u.id for u in self.store.list_units(self.store.series_by_key(self.item(bazarr_id).series_key).id)
                    if u.bazarr_id == bazarr_id)

    def track(self, unit_id, names):
        """A track whose cue ``n`` is said by ``names[n - 1]``."""
        unit = self.store.get_unit(unit_id)
        labels = {name: f"S{i + 1}" for i, name in enumerate(dict.fromkeys(names))}
        result = SpeakerResult(
            cues=tuple(CueSpeaker(n, labels[name]) for n, name in enumerate(names, start=1)),
            clusters=tuple(SpeakerCluster(label, cues=names.count(name), seconds=1.0, votes=((name, 40),))
                           for name, label in labels.items()),
        )
        self.store.save_speaker_track(SpeakerTrack(
            unit_id, sha256_file(__import__("pathlib").Path(unit.source_path)), "fp", "fake-1", result, created_at=1.0,
        ))


class AskingTests(CatalogCase):
    def test_32a_an_estimate_says_what_it_would_ask_and_makes_nothing(self):
        env = Fixture(self)
        answer = env.ask("7102", estimate_only=True)
        check_answer(PrepareEstimate, answer)
        estimate = answer["estimate"]
        self.assertEqual((estimate["jobs"], estimate["calls"], estimate["extract_calls"]), (1, 0, 2))
        self.assertEqual((estimate["suggest_calls"], estimate["speaker_episodes"], estimate["media_episodes"]), (3, 1, 1))
        self.assertEqual(env.jobs_open(), [])
        self.assertIsNone(env.store.series_by_key(env.item("7102").series_key))

    def test_32b_review_first_makes_the_chain_and_no_translation(self):
        env = Fixture(self)
        answer = env.ask("7102")
        check_answer(PrepareStarted, answer)
        self.assertEqual(env.kinds(), sorted([MEDIA, SPEAKERS, EXTRACT, EXTRACT, SUGGEST]))
        self.assertEqual([j for j in env.jobs_open() if j["kind"] == PUBLISH], [])
        self.assertEqual(env.store.calls_since(0), 0)

    def test_32b_asking_twice_makes_nothing_more(self):
        env = Fixture(self)
        env.ask("7102")
        before = len(env.jobs_open())
        env.ask("7102")
        self.assertEqual(len(env.jobs_open()), before)

    def test_30d_without_an_engine_only_the_voices_are_missing(self):
        env = Fixture(self, engine=False)
        env.ask("7101")
        self.assertEqual(env.kinds(), sorted([MEDIA, EXTRACT, SUGGEST]))
        env.finish()
        view = env.prepare.view(env.unit_id("7101"), "vi")
        self.assertEqual((view["state"], view["voices"], view["step"]), ("ready", False, "address"))


class ViewTests(CatalogCase):
    def ready(self, names=("Hal", "Lois", "Hal", "Lois", "Hal", "S9")):
        env = Fixture(self)
        env.ask("7101")
        unit_id = env.unit_id("7101")
        env.finish()
        env.track(unit_id, list(names))
        return env, unit_id

    def test_preparing_while_a_job_is_open_then_ready_and_the_step_is_kept(self):
        env = Fixture(self)
        env.ask("7101")
        unit_id = env.unit_id("7101")
        view = env.prepare.view(unit_id, "vi")
        check_answer(PrepareView, view)
        self.assertEqual((view["state"], view["pairs"]), ("preparing", []))
        env.finish()
        self.assertEqual(env.prepare.view(unit_id, "vi")["state"], "ready")
        env.prepare.set_step(unit_id, "vi", "names")
        self.assertEqual(env.prepare.view(unit_id, "vi")["step"], "names")
        env.ask("7101")  # asking again keeps the page reached
        self.assertEqual(env.store.preparation(unit_id, "vi").step, "names")
        with self.assertRaises(ValueError):
            env.prepare.set_step(unit_id, "vi", "nonsense")

    def test_the_pairs_who_answer_each_other_and_an_address_written_there(self):
        env, unit_id = self.ready()
        view = env.prepare.view(unit_id, "vi")
        check_answer(PrepareView, view)
        (pair,) = view["pairs"]  # the anonymous voice is nobody to address
        self.assertEqual((pair["a"], pair["b"], pair["lines"], pair["rule"], pair["suggestion"]), ("Hal", "Lois", 4, None, None))
        self.assertEqual([(s["n"], s["name"]) for s in pair["samples"]], [(1, "Hal"), (2, "Lois")])
        after = env.prepare.set_address(unit_id, {"lang": "vi", "a": "Lois", "b": "Hal", "a_to_b": "em - anh", "b_to_a": ""})
        self.assertEqual(after["pairs"], [])  # a pair with a rule is not asked about
        series = env.store.series_by_key(env.item("7101").series_key)
        rule = env.library.glossaries.load("series", env.library.series_owner(series.id).key, "vi").address_rules[0]
        self.assertEqual((rule.a, rule.b, rule.a_to_b), ("Lois", "Hal", "em - anh"))

    def test_an_empty_address_is_refused(self):
        env, unit_id = self.ready()
        with self.assertRaises(ValueError):
            env.prepare.set_address(unit_id, {"lang": "vi", "a": "Lois", "b": "Hal", "a_to_b": " ", "b_to_a": ""})

    def test_a_waiting_change_is_shown_turned_to_the_pair(self):
        env, unit_id = self.ready()
        series = env.store.series_by_key(env.item("7101").series_key)
        env.suggestions.propose(series.id, "vi", [
            Proposal("address_rule", {"a": "Lois", "b": "Hal", "a_to_b": "em - anh", "b_to_a": "anh - em"}),
        ], source="facts", auto_accept=False)
        (pair,) = env.prepare.view(unit_id, "vi")["pairs"]
        self.assertEqual((pair["suggestion"]["a_to_b"], pair["suggestion"]["b_to_a"]), ("anh - em", "em - anh"))

    def test_only_the_names_this_episode_brought_are_listed(self):
        env, unit_id = self.ready()
        series = env.store.series_by_key(env.item("7101").series_key)
        env.suggestions.propose(series.id, "vi", [
            Proposal("term", {"source": "Krelboyne", "target": "Krelboyne"}, evidence=({"unit_id": unit_id},)),
            Proposal("term", {"source": "Otto", "target": "Otto"}, evidence=({"episode": "S01E02"},)),
        ], source="facts", auto_accept=False)
        self.assertEqual([n["title"] for n in env.prepare.view(unit_id, "vi")["names"]], ["Krelboyne"])

    def test_32b_the_translation_asked_for_after_the_review_ends_it_and_reads_nothing_again(self):
        env, unit_id = self.ready()
        plan = env.requests.plan(Selection(items=(env.item("7101").id,), languages=("vi",)))
        self.assertEqual(env.prepare.view(unit_id, "vi")["item_id"], env.item("7101").id)
        env.requests.create(plan)
        self.assertEqual(env.prepare.view(unit_id, "vi")["state"], "none")

    def test_dismissing_forgets_the_review(self):
        env, unit_id = self.ready()
        env.prepare.dismiss(unit_id, "vi")
        self.assertEqual(env.prepare.view(unit_id, "vi")["state"], "none")


class RouteTests(CatalogCase):
    def test_the_routes(self):
        env = Fixture(self)
        app = create_app({"prepare": env.prepare, "static_dir": str(env.root)}, ConsoleAuth(user="admin", password="pw"))
        client = TestClient(app)
        client.auth = ("admin", "pw")
        started = client.post("/api/prepare", json={"items": env.ids("7101"), "languages": ["vi"]})
        self.assertEqual(started.status_code, 200, started.text)
        unit_id = started.json()["unit_ids"][0]
        self.assertEqual(client.get(f"/api/units/{unit_id}/prepare", params={"lang": "vi"}).json()["state"], "preparing")
        self.assertEqual(client.get(f"/api/units/{unit_id}/prepare").status_code, 400)
        self.assertEqual(client.put(f"/api/units/{unit_id}/prepare", json={"lang": "vi", "step": "names"}).json()["step"], "names")
        self.assertEqual(client.delete(f"/api/units/{unit_id}/prepare", params={"lang": "vi"}).json(), {"ok": True})
        self.assertEqual(client.get("/api/units/999/prepare", params={"lang": "vi"}).status_code, 404)


if __name__ == "__main__":
    unittest.main()
