"""P4: story memory (SPEC FR-5, criteria 1 and 2). Every provider is a fake; nothing touches the network.

The fake model answers extraction with canned facts that carry unique markers, so a test can assert on
exactly which episodes' facts reached which translation prompt.
"""

import hashlib
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from subcore import srt
from subcore.memory import EXTRACT_PROMPT_VERSION, FACTS_VERSIONS
from subcore.providers import FakeProvider, QuotaExhausted, ResilientProvider
from subcore.providers.fake import echo_items

from subserver.api import library_api
from subserver.jobs import queue as gst_queue
from subserver.adapters.bazarr import list_series_episodes
from subserver.services.glossaries import Glossaries
from subserver.jobs.queue import JobQueue
from subserver.services.library import Library
from subserver.services.memory import StoryMemory, parse_anchor, unit_label
from subserver.domain.ports import EpisodeListing, Series, Unit
from subserver.jobs.read_jobs import ExtractJob
from subserver.adapters.store import Store
from subserver.domain.translation import ContextGapError, DailyQuotaExceededError
from subserver.jobs.translation_attempt import TranslationAttempt
from subserver.services.units import UnitService
from subserver.services.versions import SKIPPED_EXISTING, TranslationVersions

CUES = 12
SETTINGS = {"gst_model": "m-1", "memory_enabled": True, "memory_gap_wait_seconds": 1800}


def source_text(episode):
    blocks = []
    for n in range(1, CUES + 1):
        start, end = (n - 1) * 2000, (n - 1) * 2000 + 1500
        stamp = lambda ms: f"00:00:{ms // 1000:02d},{ms % 1000:03d}"  # noqa: E731
        blocks.append(f"{n}\n{stamp(start)} --> {stamp(end)}\nLine {n} of episode {episode}\n")
    return "\n".join(blocks)


def facts_for(episode, filler=""):
    events = []
    if episode == 1:
        events.append({"a": "Alice", "b": "Bob", "relation": "romantic", "intimacy": 5, "hierarchy": "equal",
                       "cue": 2, "evidence": "EP1-LOVERS-MARK", "confidence": 0.9})
    if episode == 6:
        events.append({"a": "Alice", "b": "Bob", "relation": "enemy", "intimacy": 0, "hierarchy": "equal",
                       "cue": 4, "evidence": "EP6-ENEMIES-MARK", "confidence": 0.9})
    return {
        "characters": [{"name": "Alice", "gender": "f"}, {"name": "Bob", "gender": "m"}],
        "relationship_events": events,
        "terms": [{"source": "Kyber crystal", "kind": "object"}],
        "summary": f"EP{episode}-SUMMARY-MARK {filler}".strip(),
    }


class Env:
    def __init__(self, test, *, filler=""):
        temporary = tempfile.TemporaryDirectory()
        test.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.data = self.root / "data"
        self.media = self.root / "media" / "Show" / "Season 1"
        self.media.mkdir(parents=True)
        self.filler = filler
        self.now = 1_000_000.0
        self.available = set()  # episodes whose source subtitle exists
        self.store = Store(self.data / "app.db")
        test.addCleanup(self.store.close)
        self.versions = TranslationVersions(self.store, self.data / "backups" / "subtitles")
        self.glossaries = Glossaries(self.store)
        self.settings = dict(SETTINGS)
        self.memory = StoryMemory(
            self.store, self.store, settings_source=lambda: self.settings, media=self, clock=lambda: self.now
        )
        self.library = Library(self.store, self.glossaries, self.versions, memory=self.memory)
        self.fake = FakeProvider(handler=self.handler)
        self.attempt = TranslationAttempt(
            versions=self.versions, usage=self.store, library=self.library, memory=self.memory,
            provider_factory=lambda settings, model, **kw: self.fake,
        )
        self.service = UnitService(
            self.library, self.glossaries, self.versions, JobQueue(self.store), memory=self.memory,
            settings_source=lambda: self.settings,
        )
        # Calls go through the resilient wrapper so each one is recorded, as in the worker (the day's count reads it).
        self.read = ExtractJob(
            self.memory,
            lambda settings, model, *, deadline=None, on_call=None: ResilientProvider(
                self.fake, deadline=deadline, on_call=on_call, base_delay=0.0, max_attempts=1,
            ),
            settings_source=lambda: self.settings, usage=self.store,
        )
        self.handlers = {"extract": self.read}  # what runs a job of each kind, as the worker registers them
        self.episodes = range(1, 7)

    # -- the fake model ----------------------------------------------------------------
    def handler(self, req, call_no):
        if req.task == "extract":
            # The summary also depends on the subtitle text, so a changed source gives different facts.
            digest = hashlib.sha1(req.user.encode("utf-8")).hexdigest()[:6]
            return json.dumps(facts_for(req.meta["episode"], f"{self.filler} #{digest}"))
        if req.task == "summarize":
            return "ARC-SUMMARY-MARK " + ", ".join(req.meta["entries"])
        return echo_items(req, "[vi] ")

    def calls(self, task):
        return [c for c in self.fake.calls if c.task == task]

    def translate_prompts(self):
        return [c.system for c in self.calls("translate")]

    # -- the library as Bazarr lists it -------------------------------------------------------
    def source(self, episode):
        return self.media / f"Show.S01E{episode:02d}.en.srt"

    def add_source(self, episode):
        self.source(episode).write_text(source_text(episode), encoding="utf-8")
        self.available.add(episode)

    def remove_source(self, episode):
        self.source(episode).unlink(missing_ok=True)
        self.available.discard(episode)

    # the MediaLibrary port, as this fake Bazarr answers it
    def describe(self, media_type, series_id, media_id):
        return None

    def series_episodes(self, series_id, source_code):
        return [
            EpisodeListing(
                season=1, episode=n, title=f"Ep {n}", bazarr_id=str(100 + n),
                video_path=str(self.media / f"Show.S01E{n:02d}.mkv"),
                source_path=str(self.source(n)) if n in self.available else "",
            )
            for n in self.episodes
        ]

    # -- jobs ----------------------------------------------------------------------------
    def job(self, episode, **extra):
        return {
            "job_id": f"auto-{episode}", "provider": "gemini-console", "media_type": "series",
            "series_id": "7", "media_id": str(100 + episode),
            "video_path": str(self.media / f"Show.S01E{episode:02d}.mkv"), "subtitle_path": str(self.source(episode)),
            "output_path": str(self.media / f"Show.S01E{episode:02d}.vi.srt"),
            "source_code": "en", "target_code": "vi", "target_language": "Vietnamese", **extra,
        }

    def translate(self, episode, **extra):
        return self.attempt.run(self.job(episode, **extra), "", self.settings)

    def unit_id(self, episode):
        series = self.store.list_series()[0]
        return self.store.find_unit(series.id, 1, episode).id

    def run_jobs(self):
        """Run every job the queue holds, as the worker would (the translations of this env are not queued): the
        results as ``{label or job id: result}``, in the order they ran. A kind with no handler here fails its job."""
        queue = self.service.jobs
        queue.configure(self.settings, ("m-1",), "gemini")
        done: dict[str, str] = {}

        def execute(job, update_status):
            result = self.handlers[job.get("kind", "publish")](job, update_status)
            done[job.get("label") or job["job_id"]] = result
            return result

        while queue.process_once(execute):
            pass
        return done

    def status(self, episode):
        series = self.store.list_series()[0]
        rows = self.library.series_units(series.id)["units"]
        row = next(u for u in rows if u["episode"] == episode)
        return row["status"]


def all_sources(test, **kw):
    env = Env(test, **kw)
    for n in range(1, 7):
        env.add_source(n)
    return env


class Criterion1OutOfOrderTests(unittest.TestCase):
    """SPEC section 6, criterion 1: episode 6 first, then episode 1."""

    def test_episode_one_never_sees_later_facts_and_episode_six_sees_one_to_five(self):
        env = all_sources(self)
        env.translate(6)
        env.translate(1)
        prompt_six, prompt_one = env.translate_prompts()

        for n in range(1, 6):
            self.assertIn(f"EP{n}-SUMMARY-MARK", prompt_six, f"episode 6 should know episode {n}")
        self.assertIn("EP6-SUMMARY-MARK", prompt_six)  # its own facts
        self.assertIn("EP6-ENEMIES-MARK", prompt_six)

        self.assertIn("EP1-SUMMARY-MARK", prompt_one)  # its own facts
        for n in range(2, 7):
            self.assertNotIn(f"EP{n}-SUMMARY-MARK", prompt_one, f"episode 1 must not see episode {n}")
        self.assertNotIn("EP6-ENEMIES-MARK", prompt_one)

    def test_prerequisites_are_extracted_before_translating_and_only_once(self):
        env = all_sources(self)
        env.translate(6)
        order = [c.task for c in env.fake.calls]
        self.assertEqual(order, ["extract"] * 6 + ["translate"])  # 1..5 as prerequisites, then its own
        self.assertEqual([c.meta["episode"] for c in env.calls("extract")], [1, 2, 3, 4, 5, 6])

        env.translate(1)  # every fact it needs is stored: only the translation call is new
        self.assertEqual(len(env.calls("extract")), 6)
        self.assertEqual(len(env.calls("translate")), 2)

    def test_the_story_state_at_episode_six_is_the_state_after_five(self):
        env = all_sources(self)
        env.translate(6)
        prompt = env.translate_prompts()[0]
        self.assertIn("romantic", prompt)  # where Alice and Bob stood after episode 1..5
        self.assertIn("(as of S01E01)", prompt)
        self.assertIn("from item 4: Alice & Bob: enemy", prompt)  # the change inside episode 6, by item number

    def test_extraction_prompt_carries_neither_timecodes_nor_translations(self):
        env = all_sources(self)
        env.translate(2)
        extraction = env.calls("extract")[0]
        self.assertNotIn("-->", extraction.user)
        self.assertNotIn("00:00:", extraction.user)
        self.assertIn("Line 3 of episode 1", extraction.user)

    def test_memory_sections_come_after_the_glossary_and_before_metadata(self):
        env = all_sources(self)
        env.translate(2)
        prompt = env.translate_prompts()[0]
        story, relationship, episode = (prompt.index(t) for t in ("Story so far", "Relationship state", "This episode"))
        self.assertLess(prompt.index("Core rules"), story)
        self.assertLess(story, relationship)
        self.assertLess(relationship, episode)
        self.assertLess(episode, prompt.index("Metadata"))


class Criterion2GapTests(unittest.TestCase):
    """SPEC section 6, criterion 2: episode 3 has no source."""

    def setUp(self):
        self.env = Env(self)
        for n in (1, 2, 4, 5, 6):
            self.env.add_source(n)

    def test_the_job_waits_for_the_missing_episode_then_runs_incomplete(self):
        env = self.env
        env.translate(1)
        env.translate(2)
        with self.assertRaises(ContextGapError) as waiting:
            env.translate(4)
        self.assertEqual(waiting.exception.missing, ["S01E03"])
        self.assertEqual(waiting.exception.since, env.now)
        self.assertEqual(waiting.exception.retry_at, env.now + 300)  # look again soon, not only after 30 minutes
        self.assertFalse(Path(env.job(4)["output_path"]).exists())

        env.now += 1801
        self.assertEqual(env.translate(4, gap_since=waiting.exception.since), "translated")
        current = env.store.current_version(env.job(4)["output_path"])
        self.assertFalse(current.context_complete)
        self.assertEqual(current.missing_units, ("S01E03",))
        self.assertEqual(env.status(4), "incomplete")
        prompt = env.translate_prompts()[-1]
        self.assertIn("EP1-SUMMARY-MARK", prompt)
        self.assertIn("EP2-SUMMARY-MARK", prompt)
        self.assertNotIn("EP3-SUMMARY-MARK", prompt)

    def test_adding_the_missing_episode_makes_the_later_translations_stale(self):
        env = self.env
        env.translate(1)
        env.translate(2)
        for n in (4, 5, 6):
            env.translate(n, gap_since=env.now - 5000)  # the wait is over: translate without episode 3
        self.assertEqual([env.status(n) for n in (1, 2, 4, 5, 6)], ["current", "current"] + ["incomplete"] * 3)

        env.add_source(3)
        env.translate(3)  # its facts now exist

        self.assertEqual([env.status(n) for n in (1, 2, 3)], ["current"] * 3)  # earlier units are not affected
        self.assertEqual([env.status(n) for n in (4, 5, 6)], ["stale"] * 3)

    def test_a_source_that_appears_flags_the_incomplete_translation_before_any_extraction(self):
        env = self.env
        env.translate(1)
        env.translate(2)
        env.translate(4, gap_since=env.now - 5000)
        self.assertEqual(env.status(4), "incomplete")
        # Episode 3's subtitle arrives; the worker has registered it but not yet read it.
        env.add_source(3)
        env.store.upsert_unit(
            series_id=env.store.list_series()[0].id, season=1, episode=3, source_path=str(env.source(3))
        )
        self.assertEqual(env.calls("extract")[-1].meta["episode"], 4)  # still no facts for episode 3
        self.assertEqual(env.status(4), "stale")

    def test_retranslation_does_not_wait_for_a_gap(self):
        env = self.env
        env.translate(1)
        env.translate(2)
        env.translate(4, gap_since=env.now - 5000)
        # A manual retranslation runs at once with whatever exists.
        job = env.job(4, trigger="retranslate", retranslate={})
        self.assertEqual(env.attempt.run(job, "", env.settings), "translated")

    def test_gap_wait_zero_never_waits(self):
        env = self.env
        env.settings["memory_gap_wait_seconds"] = 0
        env.translate(1)
        self.assertEqual(env.translate(4), "translated")
        self.assertEqual(env.status(4), "incomplete")

    def test_a_deleted_source_keeps_its_stored_facts(self):
        env = Env(self)
        for n in range(1, 7):
            env.add_source(n)
        env.translate(3)  # extracts 1, 2 and 3
        env.remove_source(2)
        env.translate(4)  # episode 2 is gone from disk but its facts are still stored: nothing to wait for
        current = env.store.current_version(env.job(4)["output_path"])
        self.assertTrue(current.context_complete)
        self.assertIn("EP2-SUMMARY-MARK", env.translate_prompts()[-1])


class MemorySwitchTests(unittest.TestCase):
    def test_memory_is_off_by_default_and_changes_nothing(self):
        env = all_sources(self)
        env.settings["memory_enabled"] = False
        env.translate(3)
        self.assertEqual([c.task for c in env.fake.calls], ["translate"])
        self.assertNotIn("Story so far", env.translate_prompts()[0])
        row = env.store.current_version(env.job(3)["output_path"])
        self.assertEqual((row.memory_hash, row.context_complete), ("", True))
        self.assertEqual(env.status(3), "current")

    def test_a_series_can_turn_memory_on_or_off_against_the_global_setting(self):
        env = all_sources(self)
        env.settings["memory_enabled"] = False
        env.translate(1)
        series_id = env.store.list_series()[0].id

        env.service.set_series_memory(series_id, {"policy": "on"})
        env.translate(2)
        self.assertTrue(env.calls("extract"))

        env.settings["memory_enabled"] = True
        env.service.set_series_memory(series_id, {"policy": "off"})
        before = len(env.calls("extract"))
        env.translate(3)
        self.assertEqual(len(env.calls("extract")), before)

    def test_a_translation_made_without_memory_is_not_stale_when_memory_is_switched_on(self):
        env = all_sources(self)
        env.settings["memory_enabled"] = False
        env.translate(2)
        env.settings["memory_enabled"] = True
        self.assertEqual(env.status(2), "current")  # only flagged when it used memory and the facts moved

    def test_movies_have_no_story_memory(self):
        env = Env(self)
        env.add_source(1)
        job = env.job(1, media_type="movie", series_id="")
        job["video_path"] = str(env.media / "Heat (1995).mkv")
        self.assertEqual(env.attempt.run(job, "", env.settings), "translated")
        self.assertEqual(env.calls("extract"), [])


class FactsAreCachedTests(unittest.TestCase):
    def test_changed_source_is_extracted_again_and_marks_later_episodes_stale(self):
        env = all_sources(self)
        env.translate(1)
        env.translate(2)
        env.translate(3)
        self.assertEqual(env.status(3), "current")

        env.source(1).write_text(source_text(1).replace("Line 5", "A different line 5"), encoding="utf-8")
        env.translate(1, trigger="retranslate", retranslate={})  # re-reads the source, so its facts are new
        extractions = [c.meta["episode"] for c in env.calls("extract")]
        self.assertEqual(extractions.count(1), 2)  # the old facts are kept, the new ones were added
        self.assertEqual(env.status(2), "stale")
        self.assertEqual(env.status(3), "stale")

    def test_a_bad_extraction_answer_leaves_a_gap_instead_of_failing_the_job(self):
        env = all_sources(self)
        original = env.handler

        def handler(req, call_no):
            if req.task == "extract" and req.meta["episode"] == 1:
                return "this is not json"
            return original(req, call_no)

        env.fake.handler = handler
        env.settings["memory_gap_wait_seconds"] = 0
        self.assertEqual(env.translate(2), "translated")
        current = env.store.current_version(env.job(2)["output_path"])
        self.assertEqual(current.missing_units, ("S01E01",))
        self.assertFalse(current.context_complete)

    def test_quota_exhaustion_during_extraction_pauses_like_a_translation_would(self):
        env = all_sources(self)

        def handler(req, call_no):
            raise QuotaExhausted("daily quota")

        env.fake.handler = handler
        with self.assertRaises(DailyQuotaExceededError):
            env.translate(3)
        self.assertFalse(Path(env.job(3)["output_path"]).exists())


class CompressionTests(unittest.TestCase):
    def test_old_summaries_are_condensed_once_and_cached(self):
        env = Env(self, filler="word " * 400)  # each summary is long
        env.episodes = range(1, 9)
        for n in range(1, 9):
            env.add_source(n)
        env.settings.update(memory_budget_tokens=500, memory_recent_episodes=1)
        env.translate(8)
        self.assertEqual(len(env.calls("summarize")), 1)
        prompt = env.translate_prompts()[0]
        self.assertIn("ARC-SUMMARY-MARK", prompt)
        self.assertIn("EP7-SUMMARY-MARK", prompt)  # the newest episode before this one stays in full
        self.assertNotIn("EP3-SUMMARY-MARK", prompt)  # older ones are only in the arc

        # Same facts again: the condensed text comes from the cache, no second call.
        env.translate(8, trigger="retranslate", retranslate={})
        self.assertEqual(len(env.calls("summarize")), 1)

    def test_a_failed_compression_falls_back_to_a_first_sentence_digest(self):
        env = Env(self, filler="word " * 400)
        for n in range(1, 7):
            env.add_source(n)
        original = env.handler

        def handler(req, call_no):
            return "" if req.task == "summarize" else original(req, call_no)

        env.fake.handler = handler
        env.settings.update(memory_budget_tokens=500, memory_recent_episodes=1)
        env.translate(6)
        self.assertIn("first sentence of each", env.translate_prompts()[0])


class ContextEndpointTests(unittest.TestCase):
    def test_context_shows_what_a_translation_used_and_what_it_would_get_now(self):
        env = all_sources(self)
        env.translate(2)
        context = env.service.context(env.unit_id(2))

        self.assertTrue(context["applicable"] and context["enabled"])
        used = context["used"]
        self.assertEqual((used["version"], used["complete"], used["missing"], used["changed"]), (1, True, [], False))
        titles = [s["title"] for s in used["sections"]]
        self.assertEqual(titles, ["Story so far", "Relationship state", "This episode"])
        self.assertIn("EP1-SUMMARY-MARK", used["sections"][0]["body"])
        self.assertEqual([p["label"] for p in context["now"]["prior"]], ["S01E01"])

        # Episode 1's subtitle is replaced and its facts re-read: what episode 2 was built on has moved.
        env.source(1).write_text(source_text(1).replace("Line 5", "Another line 5"), encoding="utf-8")
        env.service.refresh_context(env.unit_id(2))
        env.run_jobs()
        self.assertTrue(env.service.context(env.unit_id(2))["used"]["changed"])
        self.assertEqual(env.status(2), "stale")

    def test_series_memory_settings_are_validated(self):
        env = all_sources(self)
        env.translate(1)
        series_id = env.store.list_series()[0].id
        result = env.service.set_series_memory(series_id, {"policy": "on", "specials_after": "s02e05"})
        self.assertEqual((result["policy"], result["specials_after"]), ("on", "S02E05"))
        with self.assertRaises(ValueError):
            env.service.set_series_memory(series_id, {"policy": "maybe"})
        with self.assertRaises(ValueError):
            env.service.set_series_memory(series_id, {"specials_after": "next week"})
        self.assertEqual(env.service.series_memory(series_id)["units"][0]["label"], "S01E01")
        self.assertTrue(env.service.series_memory(series_id)["extract_model"])  # the Estimate box of Extract facts names it

    def test_refresh_extracts_facts_for_the_episode_and_those_before_it(self):
        env = all_sources(self)
        env.translate(2)  # extracts episodes 1 and 2
        before = len(env.calls("extract"))
        result = env.service.refresh_context(env.unit_id(2))
        self.assertEqual((result["ok"], result["job_ids"]), (True, []))  # everything is already stored: no job
        self.assertEqual(result["skipped"], {"S01E01": "cached", "S01E02": "cached"})
        self.assertEqual(len(env.calls("extract")), before)

        env.source(1).write_text(source_text(1).replace("Line 5", "Another line 5"), encoding="utf-8")
        result = env.service.refresh_context(env.unit_id(2))
        self.assertEqual(len(result["job_ids"]), 1)  # only what changed
        self.assertEqual(env.run_jobs(), {"S01E01": "extracted"})

    def test_movies_report_that_memory_does_not_apply(self):
        env = Env(self)
        env.add_source(1)
        job = env.job(1, media_type="movie", series_id="")
        job["video_path"] = str(env.media / "Heat (1995).mkv")
        env.attempt.run(job, "", env.settings)
        movie = env.store.list_units(movies=True)[0]
        self.assertEqual(env.service.context(movie.id), {"applicable": False, "enabled": False})


class RoutesTests(unittest.TestCase):
    def test_memory_routes(self):
        env = all_sources(self)
        env.translate(2)
        unit, series = env.unit_id(2), env.store.list_series()[0].id
        handle = lambda method, path, body=None: library_api.handle(env.service, method, path, {}, body)  # noqa: E731

        status, payload = handle("GET", f"/api/units/{unit}/context")
        self.assertEqual((status, payload["applicable"], payload["label"]), (200, True, "S01E02"))
        status, payload = handle("GET", f"/api/series/{series}/memory")
        self.assertEqual((status, payload["policy"], payload["global_enabled"]), (200, "", True))
        self.assertEqual([u["label"] for u in payload["units"]][:2], ["S01E01", "S01E02"])
        status, payload = handle("PUT", f"/api/series/{series}/memory", {"policy": "off"})
        self.assertEqual((status, payload["policy"]), (200, "off"))
        self.assertEqual(handle("PUT", f"/api/series/{series}/memory", {"policy": "bogus"})[0], 400)
        self.assertEqual(handle("POST", f"/api/units/{unit}/context/extract")[0], 200)
        self.assertEqual(handle("GET", "/api/units/9999/context")[0], 404)
        self.assertEqual(handle("GET", "/api/series/9999/memory")[0], 404)

    def test_the_provider_failing_during_a_manual_read_makes_the_job_wait(self):
        env = all_sources(self)
        env.translate(2)
        env.source(1).write_text(source_text(1).replace("Line 5", "Other"), encoding="utf-8")

        def refuse(req, n):
            raise QuotaExhausted("daily quota")

        env.fake.handler = refuse
        (job_id,) = env.service.refresh_context(env.unit_id(2))["job_ids"]
        queue = env.service.jobs
        queue.configure(env.settings, ("m-1",), "gemini")
        queue.process_once(env.read)  # the queue turns it into a wait for the quota to come back, not a failure
        self.assertEqual((queue.jobs.state_of(job_id), queue.jobs.get(job_id)["wait_reason"]), ("waiting", "quota"))


class FactsOfAnEpisodeTests(unittest.TestCase):
    def test_what_the_facts_say_can_be_read_and_nothing_is_asked_of_the_model(self):
        env = all_sources(self)
        env.translate(1)
        calls = len(env.fake.calls)
        read = env.service.unit_facts(env.unit_id(1))
        self.assertEqual((read["label"], read["stored"], read["has_source"]), ("S01E01", True, True))
        self.assertEqual([c["name"] for c in read["facts"]["characters"]], ["Alice", "Bob"])
        self.assertIn("EP1-SUMMARY-MARK", read["facts"]["summary"])
        self.assertEqual(read["facts"]["relationship_events"][0]["evidence"], "EP1-LOVERS-MARK")
        none = env.service.unit_facts(env.unit_id(4))
        self.assertEqual((none["stored"], none["facts"]), (False, None))
        self.assertEqual(len(env.fake.calls), calls)

    def test_routes(self):
        env = all_sources(self)
        env.translate(1)
        handle = lambda method, path, body=None: library_api.handle(env.service, method, path, {}, body)  # noqa: E731
        status, payload = handle("GET", f"/api/units/{env.unit_id(1)}/facts")
        self.assertEqual((status, payload["stored"]), (200, True))
        self.assertEqual(handle("GET", "/api/units/999999/facts")[0], 404)
        status, payload = handle("POST", f"/api/units/{env.unit_id(1)}/context/extract", {"unit_ids": [env.unit_id(2)]})
        self.assertEqual((status, payload["queued"]), (200, 1))
        self.assertEqual(handle("POST", f"/api/units/{env.unit_id(1)}/context/extract", {"unit_ids": []})[0], 400)


class SeriesEventsTests(unittest.TestCase):
    """P20c, FR-10.6.7: the Timeline's pins come from the stored facts, with no model call and no disk for the series."""

    def series_id(self, env):
        return env.store.list_series()[0].id

    def test_the_pins_of_the_series_come_in_story_order_with_cues_and_no_time(self):
        env = all_sources(self)
        env.translate(6)  # reads the facts of 1 to 5 first, then 6
        calls = len(env.fake.calls)
        read = env.service.series_events(self.series_id(env))
        self.assertEqual(read["min_confidence"], 0.8)
        self.assertEqual([(e["label"], e["a"], e["b"], e["relation"], e["cue"]) for e in read["events"]],
                         [("S01E01", "Alice", "Bob", "romantic", 2), ("S01E06", "Alice", "Bob", "enemy", 4)])
        self.assertEqual({(e["timecode"], e["position"]) for e in read["events"]}, {(None, None)})  # time needs the one source
        self.assertEqual(len(env.fake.calls), calls)

    def test_only_events_the_facts_are_sure_of_become_pins(self):
        env = all_sources(self)
        plain = facts_for

        def mixed(episode, filler=""):
            facts = plain(episode, filler)
            if episode == 1:
                facts["relationship_events"] = [
                    {"a": "Alice", "b": "Bob", "relation": "friend", "cue": 1, "confidence": 0.79},
                    {"a": "Alice", "b": "Bob", "relation": "romantic", "cue": 3, "confidence": 0.8},
                ]
            return facts

        with mock.patch(f"{__name__}.facts_for", mixed):
            env.translate(1)
        events = env.service.series_events(self.series_id(env))["events"]
        self.assertEqual([(e["relation"], e["cue"]) for e in events], [("romantic", 3)])

    def test_opening_one_pin_reads_that_episode_once_and_gives_the_time(self):
        env = all_sources(self)
        env.translate(6)
        first, sixth = env.unit_id(1), env.unit_id(6)
        with mock.patch("subserver.services.memory.srt.parse_file", wraps=srt.parse_file) as parsed:
            one = env.service.series_events(self.series_id(env), sixth)
            again = env.service.series_events(self.series_id(env), sixth)
        self.assertEqual(parsed.call_count, 1)  # the second look is the cache's, by mtime
        (event,) = one["events"]
        self.assertEqual((event["label"], event["cue"], event["timecode"], event["position"]), ("S01E06", 4, "00:00:06", "S01E06 00:00:06"))
        self.assertEqual(again["events"], one["events"])
        self.assertEqual(env.service.series_events(self.series_id(env), first)["events"][0]["position"], "S01E01 00:00:02")

    def test_a_pin_whose_source_is_gone_has_no_time_but_is_still_there(self):
        env = all_sources(self)
        env.translate(1)
        env.remove_source(1)
        (event,) = env.service.series_events(self.series_id(env), env.unit_id(1))["events"]
        self.assertEqual((event["cue"], event["timecode"], event["position"]), (2, None, None))

    def test_a_replaced_source_gives_no_time_for_a_cue_number_read_from_the_old_one(self):
        env = all_sources(self)
        env.translate(1)
        env.source(1).write_text(source_text(1) + "\n99\n00:09:00,000 --> 00:09:01,000\nA line added later\n", encoding="utf-8")
        (event,) = env.service.series_events(self.series_id(env), env.unit_id(1))["events"]
        self.assertEqual((event["cue"], event["timecode"], event["position"]), (2, None, None))

    def test_a_cue_that_starts_between_two_seconds_keeps_its_milliseconds(self):
        env = all_sources(self)
        env.source(1).write_text(source_text(1).replace("00:00:02,000 --> 00:00:03,500", "00:00:02,250 --> 00:00:03,500"), encoding="utf-8")
        env.translate(1)
        (event,) = env.service.series_events(self.series_id(env), env.unit_id(1))["events"]
        self.assertEqual((event["timecode"], event["position"]), ("00:00:02.250", "S01E01 00:00:02.250"))

    def test_routes(self):
        env = all_sources(self)
        env.translate(1)
        sid = self.series_id(env)
        handle = lambda path: library_api.handle(env.service, "GET", path, {}, None)  # noqa: E731
        status, payload = handle(f"/api/series/{sid}/memory/events")
        self.assertEqual((status, len(payload["events"])), (200, 1))
        status, payload = library_api.handle(env.service, "GET", f"/api/series/{sid}/memory/events", {"unit_id": [str(env.unit_id(1))]}, None)
        self.assertEqual((status, payload["events"][0]["timecode"]), (200, "00:00:02"))
        self.assertEqual(handle("/api/series/999999/memory/events")[0], 404)
        # An episode without stored facts, or of nothing in this series, has no pins to open.
        self.assertEqual(library_api.handle(env.service, "GET", f"/api/series/{sid}/memory/events", {"unit_id": [str(env.unit_id(4))]}, None)[0], 404)
        self.assertEqual(library_api.handle(env.service, "GET", f"/api/series/{sid}/memory/events", {"unit_id": ["x"]}, None)[0], 400)


class StoryOrderTests(unittest.TestCase):
    def units(self):
        return [Unit(id=i, season=s, episode=e, series_id=1) for i, (s, e) in enumerate(
            [(0, 1), (1, 1), (1, 2), (2, 1), (2, 2)], start=1)]

    def prior(self, season, episode, anchor=""):
        store = Store(":memory:")
        memory = StoryMemory(store, store)
        self.addCleanup(store.close)
        units = self.units()
        unit = next(u for u in units if (u.season, u.episode) == (season, episode))
        return [unit_label(u) for u in memory.prior_units(unit, units, Series(id=1, key="s", specials_after=anchor))]

    def test_story_order_is_season_then_episode_and_never_includes_later_units(self):
        self.assertEqual(self.prior(1, 1), [])
        self.assertEqual(self.prior(2, 1), ["S01E01", "S01E02"])
        self.assertEqual(self.prior(2, 2), ["S01E01", "S01E02", "S02E01"])

    def test_specials_sit_outside_the_chain(self):
        # By default a special sees the state after the first season; its own facts never feed the chain.
        self.assertEqual(self.prior(0, 1), ["S01E01", "S01E02"])
        self.assertNotIn("S00E01", self.prior(2, 2))

    def test_a_configured_anchor_places_the_special(self):
        self.assertEqual(self.prior(0, 1, "S02E01"), ["S01E01", "S01E02", "S02E01"])
        self.assertEqual(self.prior(0, 1, "S01E01"), ["S01E01"])

    def test_anchor_parsing(self):
        self.assertEqual(parse_anchor(" s02e05 "), (2, 5))
        self.assertIsNone(parse_anchor("2x05"))


class CatalogTests(unittest.TestCase):
    def test_bazarr_episode_listing_gives_the_source_subtitle_of_each_episode(self):
        class Http:
            def get_json(self, url, params=None, headers=None):
                self.url, self.params, self.headers = url, params, headers
                return {"data": [
                    {"season": 1, "episode": 1, "title": "Pilot", "sonarrEpisodeId": 11, "path": "/m/S01E01.mkv",
                     "subtitles": [{"code2": "en", "path": "/m/S01E01.en.srt"}, {"code2": "vi", "path": "/m/S01E01.vi.srt"}]},
                    {"season": 1, "episode": 2, "title": "Two", "sonarrEpisodeId": 12, "path": "/m/S01E02.mkv", "subtitles": []},
                    {"season": None, "episode": 3},
                ]}

        http = Http()
        episodes = list_series_episodes(http, "http://bazarr", "key", "7", "en")
        self.assertEqual(http.params, {"seriesid[]": "7"})
        self.assertEqual([(e.season, e.episode, e.source_path) for e in episodes],
                         [(1, 1, "/m/S01E01.en.srt"), (1, 2, "")])
        self.assertEqual(episodes[0].bazarr_id, "11")

    def test_a_catalogue_failure_never_stops_a_translation(self):
        env = all_sources(self)

        class Down:
            def series_episodes(self, series_id, source_code):
                raise OSError("bazarr is down")

        env.memory.media = Down()
        self.assertEqual(env.translate(2), "translated")


class QueueDeferralTests(unittest.TestCase):
    def test_a_context_gap_defers_the_job_and_keeps_when_the_wait_began(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "Show.S01E04.en.srt"
            source.write_text("x", encoding="utf-8")
            os.utime(source, (100, 100))  # long settled, so the queue may start it at the fake clock
            store = Store(":memory:")
            self.addCleanup(store.close)
            jobs = JobQueue(store)
            [job_id] = jobs.enqueue(
                {"subtitle_path": str(source), "source_code": "en"},
                [{"code": "vi", "language": "Vietnamese", "enabled": True}],
            )

            def waiting(job, update_status):
                raise ContextGapError("Waiting for S01E03", retry_at=1300.0, since=1000.0, missing=["S01E03"])

            self.assertTrue(jobs.process_once(waiting, now=1000))
            snapshot = jobs.snapshot()
            self.assertEqual(snapshot["counts"]["deferred"], 1)
            deferred = snapshot["deferred"][0]
            self.assertEqual((deferred["wait_reason"], deferred["gap_since"], deferred["retry_at"], deferred["missing_units"]),
                             ("context", 1000.0, 1300.0, ["S01E03"]))
            self.assertIn("S01E03", deferred["error"])
            self.assertFalse(jobs.process_once(waiting, now=1299))  # not before its time

            seen = {}

            def finish(job, update_status):
                seen["gap_since"] = job.get("gap_since")  # the attempt reads it to know the wait is over
                return "translated"

            self.assertTrue(jobs.process_once(finish, now=1300))
            self.assertEqual(seen["gap_since"], 1000.0)
            done = jobs.snapshot()["done"][0]
            self.assertEqual(done["job_id"], job_id)
            self.assertNotIn("gap_since", done)  # cleared once the job finishes


class ExtractionVersionTests(unittest.TestCase):
    def test_facts_are_stored_per_source_hash_and_prompt_version(self):
        env = all_sources(self)
        env.translate(2)
        uid = env.unit_id(1)
        row = env.store.latest_facts([uid], EXTRACT_PROMPT_VERSION)[uid]
        self.assertEqual(row.prompt_version, EXTRACT_PROMPT_VERSION)
        self.assertEqual(len(row.source_sha256), 64)
        self.assertEqual(env.store.latest_facts([uid], "older-version"), {})

    def test_facts_stored_under_the_older_version_are_still_read_and_never_extracted_again(self):
        """P19b, FR-5.9.3: moving to ``x4`` must not pull every episode through extraction once more."""
        env = all_sources(self)
        env.translate(2)
        self.assertEqual(len(env.calls("extract")), 2)
        before = {n: env.store.latest_facts([env.unit_id(n)], FACTS_VERSIONS)[env.unit_id(n)].facts.hash for n in (1, 2)}
        with env.store._lock:  # what a database filled before the move holds
            env.store._db.execute("UPDATE facts SET prompt_version = 'x3'")
        for n in (1, 2):
            unit = env.store.find_unit(env.store.list_series()[0].id, 1, n)
            self.assertFalse(env.memory.needs_extract(unit), n)
            facts, how = env.memory.ensure_facts(unit, "Show", env.settings, None)
            self.assertEqual(how, "cached")
            self.assertEqual(facts.hash, before[n])  # same facts, so the same fingerprints: nothing turns stale
        env.translate(3)
        self.assertEqual([c.meta["episode"] for c in env.calls("extract")], [1, 2, 3])  # only episode 3 was new
        new = env.store.latest_facts([env.unit_id(3)], FACTS_VERSIONS)[env.unit_id(3)]
        self.assertEqual(new.prompt_version, EXTRACT_PROMPT_VERSION)


class CondensingTests(unittest.TestCase):
    """P19c, FR-5.8: the old summaries are condensed from the fourth old episode on, and the estimate says so."""

    def test_old_summaries_are_condensed_before_the_budget_runs_out_and_the_estimate_counts_the_call(self):
        env = all_sources(self)
        env.settings["memory_recent_episodes"] = 1
        env.translate(2)  # registers the series and reads the facts of episodes 1 and 2
        series = env.store.list_series()[0]
        units = env.store.list_units(series.id)
        by_episode = {u.episode: u for u in units}

        # episode 3 has two old summaries and keeps one recent: condensing needs more old ones than recent ones kept
        self.assertEqual(env.memory.summarize_needed([by_episode[3]], units, series, env.settings), 0)
        env.translate(6)  # four old summaries (E1-E4) and E5 recent: one call to condense them
        self.assertEqual(len(env.calls("summarize")), 1)
        prompt = env.translate_prompts()[-1]
        self.assertIn("ARC-SUMMARY-MARK", prompt)
        self.assertIn("EP5-SUMMARY-MARK", prompt)  # the recent one stays in full
        self.assertNotIn("EP2-SUMMARY-MARK", prompt)  # an old one is condensed away

        units = env.store.list_units(series.id)
        by_episode = {u.episode: u for u in units}
        self.assertEqual(env.memory.summarize_needed([by_episode[6]], units, series, env.settings), 0)  # cached now
        self.assertEqual(env.memory.summarize_needed([by_episode[5]], units, series, env.settings), 1)  # another set of old ones
        self.assertEqual(env.memory.summarize_needed([by_episode[5], by_episode[6]], units, series, env.settings), 1)
        env.settings["memory_enabled"] = False
        self.assertEqual(env.memory.summarize_needed([by_episode[5]], units, series, env.settings), 0)


    def test_retranslating_a_variant_and_a_retry_estimate_the_condensing_like_a_new_translation(self):  # R19-3
        env = all_sources(self)
        env.translate(6)  # recent = 3: E1-E5 are read, E6 is translated, nothing is condensed yet
        self.assertEqual(env.calls("summarize"), [])
        env.settings["memory_recent_episodes"] = 1  # now E1-E4 are four old summaries against one kept in full
        unit = env.store.find_unit(env.store.list_series()[0].id, 1, 6)
        again = env.service.retranslate(unit.id, {"lang": "vi", "estimate_only": True})["estimate"]
        variant = env.service.variant(unit.id, {"lang": "vi", "label": "dry", "style": {"tone": "dry"}, "estimate_only": True})["estimate"]
        self.assertEqual((again["extract_calls"], again["summarize_calls"]), (0, 1))
        self.assertEqual((variant["extract_calls"], variant["summarize_calls"]), (0, 1))

    def test_over_budget_old_summaries_are_counted_even_with_few_of_them(self):  # R19-3 2b/2c
        env = all_sources(self, filler="word " * 600)  # every summary is long: four of them are over a 500-token budget
        env.settings["memory_budget_tokens"] = 500
        env.translate(4)  # facts of E1-E3 and E4; E4 has three old ones against three kept: nothing to condense
        self.assertEqual(env.calls("summarize"), [])
        series = env.store.list_series()[0]
        units = env.store.list_units(series.id)
        five = next(u for u in units if u.episode == 5)
        self.assertEqual(env.memory.summarize_needed([five], units, series, env.settings), 1)  # one old, over budget
        env.translate(5)
        self.assertEqual(len(env.calls("summarize")), 1)  # and that is what the translation then does
        self.assertEqual(env.memory.summarize_needed([five], units, series, env.settings), 0)  # now stored

    def test_several_wanted_episodes_read_the_stored_facts_once(self):  # R19-3 2c
        env = all_sources(self)
        env.translate(6)
        series = env.store.list_series()[0]
        units = env.store.list_units(series.id)
        seen = []
        original = env.memory._stored
        env.memory._stored = lambda us: seen.append(len(us)) or original(us)
        env.memory.summarize_needed([u for u in units if u.episode in (4, 5, 6)], units, series, env.settings)
        self.assertEqual(len(seen), 1)


class LazyLookupsTests(unittest.TestCase):
    """R19-1 (D-08): the TMDB cast is asked for only when Story memory is on, and the description only when a job runs."""

    @staticmethod
    def forbidden(name):
        def lookup():
            raise AssertionError(f"{name} must not be looked up")

        return lookup

    def test_with_memory_off_the_cast_is_never_asked_for_and_every_rule_stays(self):
        env = all_sources(self)
        settings = {**env.settings, "memory_enabled": False}
        status = env.attempt.run(env.job(1), lambda: "", settings, cast=self.forbidden("the cast"))
        self.assertEqual(status, "translated")
        prompt = env.translate_prompts()[-1]
        self.assertNotIn("Story so far", prompt)

    def test_with_memory_on_the_cast_is_asked_for_once(self):
        from subserver.domain.ports import Cast

        env = all_sources(self)
        asked = []
        env.attempt.run(env.job(1), "", env.settings, cast=lambda: asked.append(1) or Cast(main=(("Alice", 9),)))
        self.assertEqual(asked, [1])

    def test_a_job_that_is_skipped_never_asks_for_the_description(self):
        env = all_sources(self)
        job = env.job(1)
        Path(job["output_path"]).write_text("1\n00:00:00,000 --> 00:00:01,000\nKept\n", encoding="utf-8")
        status = env.attempt.run(job, self.forbidden("the description"), env.settings, cast=self.forbidden("the cast"))
        self.assertEqual(status, SKIPPED_EXISTING)

    def test_a_job_that_runs_asks_for_the_description_once(self):
        env = all_sources(self)
        asked = []
        env.attempt.run(env.job(1), lambda: asked.append(1) or "A show about a family.", env.settings)
        self.assertEqual(asked, [1])
        self.assertIn("A show about a family.", env.translate_prompts()[-1])


class ContextHashCastTests(unittest.TestCase):
    """R19-10: the cast decides which rules reach the prompt, so it is part of what a translation was made from."""

    def test_a_cast_changes_the_hash_and_none_leaves_it_as_it_was(self):
        from subserver.jobs.translation_attempt import context_hash

        base = context_hash("m", "vi", "d", None, "rules", "memory")
        self.assertEqual(context_hash("m", "vi", "d", None, "rules", "memory", ()), base)
        with_cast = context_hash("m", "vi", "d", None, "rules", "memory", ["Lois", "Malcolm"])
        self.assertNotEqual(with_cast, base)
        self.assertEqual(context_hash("m", "vi", "d", None, "rules", "memory", ["Malcolm", "Lois", "Lois"]), with_cast)
        self.assertNotEqual(context_hash("m", "vi", "d", None, "rules", "memory", ["Lois"]), with_cast)


class CastScopeTests(unittest.TestCase):
    """P19b/P19c, FR-5.11: the episode's cast reaches the bundle, and forms of address outside it stay out of the prompt."""

    def plan(self, env, episode, cast=None, **kwargs):
        env.translate(episode - 1)  # facts of the episodes before it are read and stored
        unit = env.store.find_unit(env.store.list_series()[0].id, 1, episode)
        return env.memory.plan(unit, env.job(episode), env.settings, lambda task: env.fake, cast=cast, **kwargs)

    def test_a_name_the_facts_misspell_is_spelled_as_the_tmdb_list_has_it(self):  # FR-5.10a, 25d
        from subserver.domain.ports import Cast

        env = all_sources(self)
        cast = Cast(main=(("Alyce Smith", 12),))
        plan = self.plan(env, 5, cast)
        self.assertEqual(plan.cast, ["Alyce Smith", "Bob"])
        story = dict(plan.sections)["Relationship state"]
        self.assertIn("Alyce Smith & Bob", story)
        self.assertNotIn("Alice", story)
        # a name the glossary already has is the admin's spelling and stays
        kept = env.memory.plan(
            env.store.find_unit(env.store.list_series()[0].id, 1, 5), env.job(5), env.settings, lambda task: env.fake,
            cast=cast, keep=["Alice"],
        )
        self.assertIn("Alice", kept.cast)
        self.assertIn("Alice & Bob", dict(kept.sections)["Relationship state"])
        # no cast list: the facts as they are
        self.assertIn("Alice & Bob", dict(self.plan(env, 5, None).sections)["Relationship state"])

    def test_without_tmdb_the_cast_is_who_the_facts_show_often_and_the_episodes_own(self):
        env = all_sources(self)
        plan = self.plan(env, 5)
        self.assertEqual(sorted(plan.cast), ["Alice", "Bob"])

    def test_a_tmdb_list_replaces_the_recurring_ones_and_the_facts_of_the_episode_still_count(self):
        from subserver.domain.ports import Cast

        env = all_sources(self)
        plan = self.plan(env, 5, Cast(main=(("Zed", 12), ("Mom (voice)", 3), ("Self", 1)), guests=("Quinn",)))
        self.assertEqual(plan.cast, ["Zed", "Quinn", "Alice", "Bob"])  # no form of address, no "Self"

    def test_the_bundle_keeps_a_rule_only_for_people_in_the_cast(self):
        from subcore import glossary as g
        from subcore.translate.prompt import render_system
        from subserver.domain.gather import gather
        from subserver.domain.rules import build_rules

        glossary = g.loads(
            "address_rules:\n  - {a: Alice, b: Bob, a_to_b: 'tôi–anh'}\n  - {a: Carol, b: Dan, a_to_b: 'chị–em'}\n"
        )
        rules = build_rules(glossary, season=1, episode=2, corrections=[])
        cues = srt_cues()

        def prompt(cast):
            bundle = gather(
                cues=cues, rules=rules, unit=None, title="Show", overview="", target_code="vi", target_name="Vietnamese",
                source_code="en", model="m", max_output_tokens=0, temperature=None, only=None, keep=None, cast=cast,
            )
            self.assertEqual(bundle.cast, tuple(cast))
            return render_system(bundle)

        scoped = prompt(["Alice", "Bob", "Carol"])
        self.assertIn("Alice speaking to Bob", scoped)
        self.assertNotIn("Carol speaking to Dan", scoped)  # Dan is not in this episode
        unknown = prompt([])
        self.assertIn("Alice speaking to Bob", unknown)
        self.assertIn("Carol speaking to Dan", unknown)  # no cast known: every rule stays


def srt_cues():
    from subcore import srt

    return [srt.Cue(1, 0, 1500, "Hello", "00:00:00,000 --> 00:00:01,500")]


if __name__ == "__main__":
    unittest.main()
