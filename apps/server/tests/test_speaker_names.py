"""P21b and P21c: what the voices of an episode are called, and the labels the prompt carries (SPEC FR-22.6, FR-22.7, criterion 29 f-h).

The engine is a fake (``FakeSpeakerEngine``, with votes a test chooses); the provider is a fake; no model, no pyannote, no network."""

import tempfile
import unittest
from pathlib import Path

from subcore import srt

from subserver.adapters.http import MemoryCache
from subserver.adapters.speaker_engine import FakeSpeakerEngine, HttpSpeakerEngine, parse_result
from subserver.adapters.tmdb import TMDB_IMAGE_BASE, TmdbMetadata
from subserver.api import library_api
from subserver.api.answers.library import UnitSpeakers, VoiceLines
from subserver.domain.config import normalize_app_config
from subserver.domain.speakers import (
    CastRef, CueSpeaker, SpeakerCluster, SpeakerResult, SpeakerTrack, auto_name, clean_voice_name, cue_labels,
    labels_fingerprint, voice_names,
)
from subserver.jobs.translation_attempt import context_hash
from subserver.services.speakers import SpeakerService
from subserver.services.versions import sha256_bytes

from tests.contract_kit import check_answer

from .test_corrections import SETTINGS, Env as LibraryEnv, source_text
from .test_speakers import Env as SpeakerEnv, FakeHttp, spans


def cluster(label, *votes, cues=3, seconds=6.0):
    return SpeakerCluster(label, cues, seconds, tuple(votes))


class NamingRulesTests(unittest.TestCase):
    """Criterion 29 f: a voice carries the name the faces gave it only above the thresholds."""

    def test_a_name_needs_enough_votes_and_enough_of_all_the_votes(self):
        self.assertEqual(auto_name(cluster("S1", ("Hal", 5), ("Lois", 1))), "Hal")
        self.assertEqual(auto_name(cluster("S1", ("Hal", 1))), "")  # one vote is below min_votes 2
        self.assertEqual(auto_name(cluster("S1", ("Hal", 3), ("Lois", 3))), "")  # a tie names nobody
        self.assertEqual(auto_name(cluster("S1", ("Hal", 3), ("Lois", 2), ("Reese", 2))), "")  # 3 of 7 is below half
        self.assertEqual(auto_name(cluster("S1", ("Hal", 3), ("Lois", 2), ("Reese", 2)), min_share=0.4), "Hal")
        self.assertEqual(auto_name(cluster("S1", ("Hal", 3)), min_votes=4), "")
        self.assertEqual(auto_name(cluster("S1")), "")  # a cartoon: no faces, no votes

    def test_the_admin_beats_the_faces_and_an_empty_name_is_anonymous_on_purpose(self):
        voices = [cluster("S1", ("Hal", 5)), cluster("S2", ("Lois", 4)), cluster("S3")]
        names = voice_names(voices, {"S1": "Francis", "S2": ""})
        self.assertEqual(names, {"S1": "Francis", "S2": "S2", "S3": "S3"})
        self.assertEqual(voice_names(voices), {"S1": "Hal", "S2": "Lois", "S3": "S3"})
        self.assertEqual(voice_names(voices, {"S1": "  "}), {"S1": "S1", "S2": "Lois", "S3": "S3"})  # blank: anonymous

    def test_one_label_per_cue_and_nothing_where_no_voice_covered_it(self):
        result = SpeakerResult((CueSpeaker(1, "S1", 0.9), CueSpeaker(2, "", 0.0), CueSpeaker(4, "S2", 0.5)), (), 0.0, 0.0)
        self.assertEqual(cue_labels(result, {"S1": "Hal", "S2": "S2"}, 5), ["Hal", "", "", "S2", ""])

    def test_a_typed_name_is_one_short_clean_line(self):
        self.assertEqual(clean_voice_name("  Hal \n  Wilkerson "), "Hal Wilkerson")
        self.assertEqual(clean_voice_name("Ha\x00l\x07"), "Hal")
        self.assertEqual(len(clean_voice_name("x" * 500)), 60)
        self.assertEqual(clean_voice_name(None), "")

    def test_the_fingerprint_of_no_labels_is_empty_so_old_hashes_stay(self):
        self.assertEqual(labels_fingerprint([]), "")
        self.assertEqual(labels_fingerprint(["", ""]), "")
        self.assertNotEqual(labels_fingerprint(["Hal", "S2"]), labels_fingerprint(["Hal", "S1"]))
        base = context_hash("m", "vi", "", None, "rules")
        self.assertEqual(context_hash("m", "vi", "", None, "rules", speakers=""), base)
        self.assertNotEqual(context_hash("m", "vi", "", None, "rules", speakers=labels_fingerprint(["Hal"])), base)

    def test_the_settings_have_defaults_and_stay_in_range(self):
        norm = normalize_app_config({})
        self.assertEqual((norm["speaker_min_votes"], norm["speaker_min_share"]), (2, 0.5))
        bad = normalize_app_config({"speaker_min_votes": 0, "speaker_min_share": "nope"})
        self.assertEqual((bad["speaker_min_votes"], bad["speaker_min_share"]), (1, 0.5))
        self.assertEqual(normalize_app_config({"speaker_min_share": 3})["speaker_min_share"], 1.0)
        self.assertEqual(normalize_app_config({"speaker_min_share": float("nan")})["speaker_min_share"], 0.5)


class EngineWireTests(unittest.TestCase):
    """The cast goes to the engine as names and picture addresses; the votes come back as counts."""

    def engine(self, answer):
        self.http = FakeHttp({("POST", "http://speakers:8000/analyze"): answer})
        return HttpSpeakerEngine(self.http, lambda: "http://speakers:8000")

    ANSWER = {"cues": [{"n": 1, "label": "S1", "confidence": 0.9}],
              "clusters": [{"label": "S1", "cues": 1, "seconds": 2.0, "votes": {"Lois": 1, "Hal": 5, "": 3, "Bad": "x", "Zero": 0}}]}

    def test_the_cast_is_sent_without_a_person_that_has_no_picture(self):
        engine = self.engine(self.ANSWER)
        cast = [CastRef("Hal", "Bryan C", "https://image.tmdb.org/t/p/w185/a.jpg"), CastRef("Nobody", "X", "")]
        engine.analyze("/media/a.mkv", spans((1.0, 3.0)), cast)
        body = self.http.asked[0][2]["json_body"]
        self.assertEqual(body["cast"], [{"name": "Hal", "actor": "Bryan C", "photo_url": "https://image.tmdb.org/t/p/w185/a.jpg"}])
        self.assertTrue(all("text" not in cue for cue in body["cues"]))

    def test_without_a_cast_the_body_has_none_so_the_engine_only_listens(self):
        engine = self.engine(self.ANSWER)
        engine.analyze("/media/a.mkv", spans((1.0, 3.0)))
        self.assertNotIn("cast", self.http.asked[0][2]["json_body"])

    def test_votes_are_read_most_first_and_a_strange_shape_is_no_votes(self):
        result = parse_result(self.ANSWER)
        self.assertEqual(result.clusters[0].votes, (("Hal", 5), ("Lois", 1)))
        for odd in ([], "x", 5, None, {"Hal": "many"}):
            answer = {"cues": [], "clusters": [{"label": "S1", "cues": 1, "seconds": 1.0, "votes": odd}]}
            self.assertEqual(parse_result(answer).clusters[0].votes, ())


class StoredVotesTests(unittest.TestCase):
    def test_the_votes_survive_the_table_and_an_older_row_reads_as_no_votes(self):
        env = SpeakerEnv(self)
        votes = (("Hal", 5), ("Lois", 1))
        track = SpeakerTrack(env.unit.id, "a", "1:1", "p1", SpeakerResult((CueSpeaker(1, "S1", 0.9),), (SpeakerCluster("S1", 1, 2.0, votes),), 0.0, 10.0), created_at=5.0)
        env.store.save_speaker_track(track)
        found = env.store.get_speaker_track(env.unit.id, "a", "1:1", "p1")
        self.assertEqual(found.result.clusters[0].votes, votes)
        self.assertGreater(found.track_id, 0)
        with env.store.transaction() as db:  # a row of P21a: three numbers a voice and no votes
            db.execute("UPDATE speaker_tracks SET clusters_json = ?", ('[["S1", 1, 2.0]]',))
        self.assertEqual(env.store.get_speaker_track(env.unit.id, "a", "1:1", "p1").result.clusters[0].votes, ())

    def test_what_the_admin_called_a_voice_is_kept_against_the_track_and_goes_with_it(self):
        env = SpeakerEnv(self)
        for sha, at in (("a", 100.0), ("b", 200.0)):
            env.store.save_speaker_track(SpeakerTrack(env.unit.id, sha, "1:1", "p1", SpeakerResult((), (SpeakerCluster("S1", 1, 1.0),), 0.0, 1.0), created_at=at))
        old = env.store.get_speaker_track(env.unit.id, "a", "1:1", "p1").track_id
        new = env.store.get_speaker_track(env.unit.id, "b", "1:1", "p1").track_id
        env.store.set_speaker_name(old, "S1", "Hal")
        env.store.set_speaker_name(old, "S1", "Francis")  # the same voice again: the last word
        env.store.set_speaker_name(new, "S1", "")
        self.assertEqual((env.store.speaker_names(old), env.store.speaker_names(new)), ({"S1": "Francis"}, {"S1": ""}))
        self.assertTrue(env.store.clear_speaker_name(old, "S1"))
        self.assertFalse(env.store.clear_speaker_name(old, "S1"))
        env.store.set_speaker_name(old, "S1", "Hal")
        env.store.set_speaker_cue_name(old, 1, "Hal")
        self.assertEqual(env.store.delete_expired_speaker_tracks(150.0 + 1000), 1)  # the older track goes: its names go too
        self.assertEqual((env.store.speaker_names(old), env.store.speaker_cue_names(old)), ({}, {}))
        self.assertEqual(env.store.speaker_names(new), {"S1": ""})


class VoicesOfAnEpisodeTests(unittest.TestCase):
    """Criterion 29 f: the page of the episode lists the voices; a correction is kept against the track and changes the whole episode."""

    def setUp(self):
        # Three cues, two voices: the fake engine gives S1 to cues 1 and 3, S2 to cue 2. The faces named S1 Hal (5 votes) and S2 not at all.
        self.env = SpeakerEnv(self, speaker_wait_minutes=0)  # the gate queues the job and goes on: the test then runs it
        self.env.engine.votes = {"S1": {"Hal": 5, "Lois": 1}, "S2": {"Lois": 1}}
        self.refs = [CastRef("Hal", "Bryan C", "https://image.tmdb.org/t/p/w185/h.jpg"), CastRef("Lois", "Jane K", "https://image.tmdb.org/t/p/w185/l.jpg")]
        self.asked = []
        self.env.service._cast_refs = lambda job: self.asked.append(job) or self.refs
        self.env.service._cast_names = lambda job: ["Lois", "Hal", "Hal", "Reese"]
        self.env.service.gate(self.env.job)
        self.env.run_job()

    def voices(self):
        return {v.label: v for v in self.env.service.voices(self.env.unit, {"media_type": "series"}).voices}

    def test_the_job_sends_the_cast_and_keeps_the_votes(self):
        self.assertEqual(self.env.engine.casts, [tuple(self.refs)])
        self.assertEqual(self.asked[0]["unit_id"], self.env.unit.id)
        self.assertIn("media_type", self.asked[0])  # what the TMDB lookup needs to find the episode
        event = next(d for k, d in self.env.telemetry.events if k == "speakers.detected")
        self.assertEqual((event["voted"], event["cast"]), (2, 2))  # two voices got a vote, two people were sent

    def test_a_voice_over_the_thresholds_has_the_name_and_one_under_them_stays_anonymous(self):
        voices = self.voices()
        self.assertEqual((voices["S1"].name, voices["S1"].auto_name, voices["S1"].manual, voices["S1"].named), ("Hal", "Hal", None, True))
        self.assertEqual((voices["S2"].name, voices["S2"].auto_name, voices["S2"].named), ("S2", "", False))

    def test_the_thresholds_are_settings_and_need_no_new_detection(self):
        self.env.settings["speaker_min_votes"] = 9
        self.assertEqual(self.voices()["S1"].name, "S1")
        self.env.settings.update(speaker_min_votes=1, speaker_min_share=0.1)
        self.assertEqual(self.voices()["S2"].name, "Lois")
        self.assertEqual(len(self.env.engine.analyzed), 1)

    def test_the_page_shows_votes_samples_with_a_timecode_and_the_cast_to_choose_from(self):
        view = self.env.service.voices(self.env.unit, {"media_type": "series"})
        self.assertTrue(view.track)
        self.assertEqual(view.cast, ("Lois", "Hal", "Reese"))
        s1 = next(v for v in view.voices if v.label == "S1")
        self.assertEqual(s1.votes, (("Hal", 5), ("Lois", 1)))
        self.assertEqual([(s.n, s.text) for s in s1.samples], [(1, "Hello."), (3, "Later.")])
        self.assertEqual(s1.samples[1].timecode, "0:00:20")

    def test_an_episode_without_a_track_says_so(self):
        other = SpeakerEnv(self)
        view = other.service.voices(other.unit)
        self.assertFalse(view.track)
        self.assertEqual(view.voices, ())

    def test_the_admin_names_a_voice_and_it_is_one_name_for_the_whole_episode(self):
        self.env.service.name_voice(self.env.unit, "S2", "  Reese ")
        self.assertEqual(self.voices()["S2"].name, "Reese")
        self.assertEqual(self.voices()["S2"].manual, "Reese")
        sha = sha256_bytes(self.env.srt.read_bytes())
        self.assertEqual(self.env.service.labels_for(self.env.unit.id, sha, 3), ["Hal", "Reese", "Hal"])

    def test_an_empty_name_makes_a_voice_anonymous_even_when_the_faces_named_it_and_reset_gives_it_back(self):
        sha = sha256_bytes(self.env.srt.read_bytes())
        self.env.service.name_voice(self.env.unit, "S1", "")
        self.assertEqual((self.voices()["S1"].name, self.voices()["S1"].manual), ("S1", ""))
        self.assertEqual(self.env.service.labels_for(self.env.unit.id, sha, 3), ["S1", "S2", "S1"])
        self.env.service.reset_voice(self.env.unit, "S1")
        self.assertEqual((self.voices()["S1"].name, self.voices()["S1"].manual), ("Hal", None))

    def test_a_name_for_a_voice_that_is_not_there_or_an_episode_with_no_track_is_not_found(self):
        with self.assertRaises(LookupError):
            self.env.service.name_voice(self.env.unit, "S9", "Hal")
        other = SpeakerEnv(self)
        with self.assertRaises(LookupError):
            other.service.name_voice(other.unit, "S1", "Hal")

    def test_naming_makes_no_suggestion_and_writes_no_glossary(self):
        """Criterion 29 f: nothing reaches Review, Triage, the glossary or a character card."""
        self.env.service.name_voice(self.env.unit, "S2", "Reese")
        with self.env.store.transaction() as db:
            for table in ("suggestions", "glossaries", "story_characters"):
                try:
                    count = db.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
                except Exception:  # noqa: BLE001 - a table this build does not have holds nothing either
                    continue
                self.assertEqual(count, 0, table)

    def test_not_sure_leaves_the_cues_of_the_voice_without_a_label_until_reset(self):
        """FR-23.4: "Not sure" does not claim the lines are one person's, unlike an anonymous voice."""
        sha = sha256_bytes(self.env.srt.read_bytes())
        self.env.service.unsure_voice(self.env.unit, "S1")
        s1 = self.voices()["S1"]
        self.assertEqual((s1.unsure, s1.name, s1.named, s1.manual), (True, "S1", False, None))
        self.assertEqual(self.env.service.labels_for(self.env.unit.id, sha, 3), ["", "S2", ""])
        self.env.service.name_voice(self.env.unit, "S1", "Hal")  # one answer replaces the other
        self.assertEqual((self.voices()["S1"].unsure, self.voices()["S1"].manual), (False, "Hal"))
        self.env.service.unsure_voice(self.env.unit, "S1")
        self.env.service.reset_voice(self.env.unit, "S1")
        self.assertEqual(self.env.service.labels_for(self.env.unit.id, sha, 3), ["Hal", "S2", "Hal"])

    def test_a_name_of_one_cue_beats_the_name_of_its_voice_and_changes_the_fingerprint(self):
        sha = sha256_bytes(self.env.srt.read_bytes())
        before = labels_fingerprint(self.env.service.labels_for(self.env.unit.id, sha, 3))
        self.env.service.name_line(self.env.unit, "S1", 3, "  Reese ")
        labels = self.env.service.labels_for(self.env.unit.id, sha, 3)
        self.assertEqual(labels, ["Hal", "S2", "Reese"])
        self.assertNotEqual(labels_fingerprint(labels), before)
        self.assertEqual(self.voices()["S1"].split, 1)
        self.assertEqual([(line.n, line.name) for line in self.env.service.lines(self.env.unit, "S1")], [(1, None), (3, "Reese")])
        self.env.service.unsure_voice(self.env.unit, "S1")  # the line that was told apart keeps its name
        self.assertEqual(self.env.service.labels_for(self.env.unit.id, sha, 3), ["", "S2", "Reese"])
        self.env.service.name_line(self.env.unit, "S1", 3, None)
        self.assertEqual(self.env.service.labels_for(self.env.unit.id, sha, 3), ["", "S2", ""])

    def test_a_cue_can_only_be_named_under_the_voice_that_speaks_it(self):
        with self.assertRaises(LookupError):
            self.env.service.name_line(self.env.unit, "S1", 2, "Reese")  # cue 2 is S2's
        with self.assertRaises(LookupError):
            self.env.service.lines(self.env.unit, "S9")
        with self.assertRaises(ValueError):
            self.env.service.name_line(self.env.unit, "S1", 1, "  ")

    def test_a_sample_says_when_the_line_ends_so_it_can_be_played(self):
        sample = self.voices()["S1"].samples[0]
        self.assertGreater(sample.end, sample.start)

    def test_no_engine_cast_means_no_faces_and_the_voices_stay_anonymous(self):
        env = SpeakerEnv(self, speaker_wait_minutes=0)
        env.engine.votes = {"S1": {"Hal": 9}}
        env.service.gate(env.job)
        env.run_job()  # no cast source at all (a movie, no TMDB key): the fake engine, like the real one, sees no faces
        self.assertEqual(env.engine.casts, [()])
        self.assertEqual({v.name for v in env.service.voices(env.unit).voices}, {"S1", "S2"})


class LabelsForTheBundleTests(unittest.TestCase):
    """Criterion 29 g and 29 h at the worker: the cues carry who speaks them, and a track that comes late changes nothing."""

    def setUp(self):
        self.env = LibraryEnv(self)
        self.service = SpeakerService(
            self.env.store, self.env.jobs.jobs, FakeSpeakerEngine(), settings_source=lambda: self.settings,
        )
        self.settings = {"speaker_enabled": True}
        self.env.attempt.speakers = self.service
        self.env.service.speakers = self.service

    def save_track(self, episode, labels=("S1", "S2"), votes=None, sha_of=None):
        source = self.env.media / f"Show.S01E{episode:02d}.en.srt"
        unit_id = self.env.unit(episode)
        cues = tuple(CueSpeaker(n, labels[(n - 1) % len(labels)], 0.9) for n in range(1, 13))
        clusters = tuple(SpeakerCluster(label, 6, 9.0, tuple((votes or {}).get(label, {}).items())) for label in labels)
        self.env.store.save_speaker_track(SpeakerTrack(
            unit_id, sha256_bytes(source.read_bytes()), "1:1", "p1", SpeakerResult(cues, clusters, 0.0, 100.0), created_at=1.0,
        ))
        return unit_id

    def sent(self):
        return self.env.fake.calls[-1].user

    def test_an_episode_without_a_track_is_translated_exactly_as_before(self):
        self.env.translate(1)
        self.assertNotIn('"speaker"', self.sent())
        self.assertNotIn("Speaker labels", self.env.fake.calls[-1].system)

    def test_with_a_track_every_cue_names_who_speaks_it_beside_i_and_the_text_is_unchanged(self):
        self.env.translate(2)  # the unit exists now
        self.save_track(2, votes={"S1": {"Hal": 6}})
        (self.env.media / "Show.S01E02.vi.srt").unlink()
        self.env.translate(2)
        user = self.sent()
        self.assertIn('{"i": 1, "speaker": "Hal", "text": "Line 1 of episode 2"}', user)
        self.assertIn('{"i": 2, "speaker": "S2", "text": "Line 2 of episode 2"}', user)
        self.assertIn("Speaker labels", self.env.fake.calls[-1].system)
        result = [c.text for c in srt.parse_file(self.env.output(2))]
        self.assertTrue(all(text.startswith("[vi] ") and "speaker" not in text for text in result))  # the answer holds no speaker

    def test_the_admins_name_beats_the_faces_in_the_prompt(self):
        self.env.translate(2)
        unit_id = self.save_track(2, votes={"S1": {"Hal": 6}})
        self.service.name_voice(self.env.store.get_unit(unit_id), "S1", "Francis")
        (self.env.media / "Show.S01E02.vi.srt").unlink()
        self.env.translate(2)
        self.assertIn('"speaker": "Francis"', self.sent())
        self.assertNotIn('"speaker": "Hal"', self.sent())

    def test_a_track_made_from_another_subtitle_is_not_used(self):
        self.env.translate(2)
        unit_id = self.save_track(2)
        with self.env.store.transaction() as db:
            db.execute("UPDATE speaker_tracks SET source_sha256 = 'someone-elses'")
        (self.env.media / "Show.S01E02.vi.srt").unlink()
        self.env.translate(2)
        self.assertNotIn('"speaker"', self.sent())
        self.assertIsNone(self.service.labels_for(unit_id, "someone-elses-not", 12))

    def test_switching_detect_speakers_off_brings_back_the_old_prompt(self):
        self.env.translate(2)
        self.save_track(2)
        self.settings["speaker_enabled"] = False
        (self.env.media / "Show.S01E02.vi.srt").unlink()
        self.env.translate(2)
        self.assertNotIn('"speaker"', self.sent())

    def test_a_fault_in_the_labels_never_stops_a_translation(self):
        class Broken:
            def labels_for(self, *args):
                raise RuntimeError("the table is gone")

        self.env.attempt.speakers = Broken()
        with self.assertLogs(level="ERROR"):
            self.assertEqual(self.env.translate(1), "translated")
        self.assertNotIn('"speaker"', self.sent())

    def test_a_translation_made_with_labels_is_not_the_cached_answer_of_one_made_without(self):
        self.env.translate(2)
        calls = len(self.env.fake.calls)
        self.save_track(2)
        (self.env.media / "Show.S01E02.vi.srt").unlink()
        self.env.translate(2)  # the same source and rules, but the cues now carry labels: asked again
        self.assertEqual(len(self.env.fake.calls), calls + 1)
        (self.env.media / "Show.S01E02.vi.srt").unlink()
        self.env.translate(2)  # the same labels: the stored answer is reused
        self.assertEqual(len(self.env.fake.calls), calls + 1)

    def test_split_by_line_and_not_sure_reach_the_prompt(self):
        """The case P22c exists for: one voice that is two people, told apart line by line."""
        self.env.translate(2)
        unit_id = self.save_track(2, votes={"S1": {"Malcolm": 3, "Reese": 3}})
        unit = self.env.store.get_unit(unit_id)
        self.service.name_line(unit, "S1", 1, "Malcolm")
        self.service.name_line(unit, "S1", 3, "Reese")
        self.service.unsure_voice(unit, "S2")
        (self.env.media / "Show.S01E02.vi.srt").unlink()
        self.env.translate(2)
        user = self.sent()
        self.assertIn('{"i": 1, "speaker": "Malcolm", "text": "Line 1 of episode 2"}', user)
        self.assertIn('{"i": 3, "speaker": "Reese", "text": "Line 3 of episode 2"}', user)
        self.assertIn('{"i": 2, "text": "Line 2 of episode 2"}', user)

    def test_a_track_that_comes_after_the_translation_does_not_make_it_stale(self):
        """Criterion 29 h."""
        self.env.translate(2)
        unit_id = self.env.unit(2)
        before = self.env.library.unit_summary(self.env.store.get_unit(unit_id))["status"]
        self.save_track(2, votes={"S1": {"Hal": 6}})
        self.service.name_voice(self.env.store.get_unit(unit_id), "S2", "Lois")
        after = self.env.library.unit_summary(self.env.store.get_unit(unit_id))["status"]
        self.assertEqual((before, after), ("current", "current"))
        current = self.env.store.versions(self.env.output(2))[0]
        self.assertEqual(current.status, "current")

    def test_the_page_routes_name_and_reset_a_voice(self):
        self.env.translate(2)
        unit_id = self.save_track(2, votes={"S1": {"Hal": 6}})

        def call(method, path, body=None):
            return library_api.handle(self.env.service, method, f"/api/units/{unit_id}/speakers{path}", {}, body)

        status, page = call("GET", "")
        self.assertEqual(status, 200)
        check_answer(UnitSpeakers, page)  # the answer is what the route's model says (the console's types come from it)
        self.assertEqual([(v["label"], v["name"]) for v in page["voices"]], [("S1", "Hal"), ("S2", "S2")])
        status, page = call("PUT", "/S2", {"name": "Lois"})
        check_answer(UnitSpeakers, page)
        self.assertEqual((status, {v["label"]: v["name"] for v in page["voices"]}["S2"]), (200, "Lois"))
        self.assertEqual(call("PUT", "/S2", {})[0], 400)  # no name: a refusal, not a guess
        self.assertEqual(call("PUT", "/S2", {"name": 3})[0], 400)
        self.assertEqual(call("PUT", "/S9", {"name": "Lois"})[0], 404)
        status, page = call("DELETE", "/S2")
        self.assertEqual((status, {v["label"]: v["name"] for v in page["voices"]}["S2"]), (200, "S2"))
        self.assertEqual(library_api.handle(self.env.service, "GET", "/api/units/999/speakers", {}, None)[0], 404)

    def test_the_routes_of_not_sure_and_of_split_by_line(self):
        self.env.translate(2)
        unit_id = self.save_track(2)

        def call(method, path, body=None):
            return library_api.handle(self.env.service, method, f"/api/units/{unit_id}/speakers{path}", {}, body)

        status, page = call("PUT", "/S2", {"unsure": True})
        check_answer(UnitSpeakers, page)
        self.assertEqual((status, {v["label"]: v["unsure"] for v in page["voices"]}), (200, {"S1": False, "S2": True}))
        status, lines = call("GET", "/S1/cues")
        check_answer(VoiceLines, lines)
        self.assertEqual((status, [line["n"] for line in lines["lines"]]), (200, [1, 3, 5, 7, 9, 11]))
        status, lines = call("PUT", "/S1/cues/3", {"name": "Reese"})
        check_answer(VoiceLines, lines)
        self.assertEqual((status, lines["lines"][1]["name"]), (200, "Reese"))
        self.assertEqual(call("PUT", "/S1/cues/3", {})[0], 400)
        self.assertEqual(call("PUT", "/S1/cues/2", {"name": "Reese"})[0], 404)
        status, lines = call("DELETE", "/S1/cues/3")
        self.assertEqual((status, lines["lines"][1]["name"]), (200, None))
        self.assertEqual(call("GET", "/S9/cues")[0], 404)

    def test_a_worker_built_without_the_service_has_a_page_that_says_there_is_no_track(self):
        self.env.service.speakers = None
        self.env.translate(2)
        status, page = library_api.handle(self.env.service, "GET", f"/api/units/{self.env.unit(2)}/speakers", {}, None)
        self.assertEqual((status, page["track"], page["voices"]), (200, False, []))


class TmdbCastPicturesTests(unittest.TestCase):
    """The worker reads the cast of an episode with a picture of each actor and hands them to the engine (ADR-19 point 4)."""

    JOB = {"media_type": "series", "series_id": "7", "media_id": "101"}
    CREDITS = {"cast": [
        {"name": "Jane K", "profile_path": "/jane.jpg", "total_episode_count": 151, "roles": [{"character": "Lois"}]},
        {"name": "No Face", "profile_path": None, "total_episode_count": 100, "roles": [{"character": "Ghost"}]},
        {"name": "Frankie M", "profile_path": "/frankie.jpg", "total_episode_count": 150, "roles": [{"character": "Malcolm"}]},
        {"name": "Few", "profile_path": "/few.jpg", "total_episode_count": 1, "roles": [{"character": "Self"}]},
    ]}
    EPISODE = {"guest_stars": [{"name": "Gina", "profile_path": "/gina.jpg", "character": "Caroline Miller"},
                               {"name": "Dup", "profile_path": "/jane.jpg", "character": "Lois"}]}

    class Http:
        def __init__(self, credits, episode):
            self.credits, self.episode, self.calls = credits, episode, []

        def get_json(self, url, params=None, headers=None):
            self.calls.append(url)
            if url.endswith("/api/series"):
                return {"data": [{"tvdbId": "99"}]}
            if url.endswith("/api/episodes"):
                return {"data": [{"season": 2, "episode": 4}]}
            if "/find/" in url:
                return {"tv_results": [{"id": 55}]}
            if url.endswith("/tv/55/aggregate_credits"):
                return self.credits
            if url.endswith("/tv/55/season/2/episode/4"):
                return self.episode
            return {}

    def metadata(self, key="tmdb-key", credits=None, episode=None):
        self.http = self.Http(self.CREDITS if credits is None else credits, self.EPISODE if episode is None else episode)
        settings = {"bazarr_url": "http://bazarr", "bazarr_api_key": "k", "tmdb_api_key": key}
        return TmdbMetadata(self.http, MemoryCache(), lambda: settings)

    def test_each_character_has_the_picture_of_the_actor_and_guests_come_after_the_main_cast(self):
        refs = self.metadata().cast_refs(self.JOB)
        self.assertEqual(
            [(r.name, r.actor, r.photo_url) for r in refs],
            [("Lois", "Jane K", TMDB_IMAGE_BASE + "/jane.jpg"), ("Malcolm", "Frankie M", TMDB_IMAGE_BASE + "/frankie.jpg"),
             ("Caroline Miller", "Gina", TMDB_IMAGE_BASE + "/gina.jpg")],
        )  # no picture, no ref; "Self" is no character; a guest who is already there is not listed twice

    def test_only_the_main_actors_with_the_most_episodes_are_taken(self):
        many = {"cast": [{"name": f"A{n}", "profile_path": f"/{n}.jpg", "total_episode_count": 100 - n, "roles": [{"character": f"C{n}"}]} for n in range(30)]}
        refs = self.metadata(credits=many, episode={}).cast_refs(self.JOB)
        self.assertEqual([r.name for r in refs], [f"C{n}" for n in range(15)])

    def test_a_movie_a_missing_key_or_a_failed_lookup_gives_none_and_never_an_error(self):
        self.assertEqual(self.metadata().cast_refs({"media_type": "movie", "media_id": "5"}), ())
        meta = self.metadata(key="")
        self.assertEqual(meta.cast_refs(self.JOB), ())
        self.assertEqual(self.http.calls, [])

        class Down:
            def get_json(self, *args, **kwargs):
                raise OSError("unreachable")

        broken = TmdbMetadata(Down(), MemoryCache(), lambda: {"bazarr_url": "http://b", "tmdb_api_key": "k"})
        with self.assertLogs(level="ERROR"):
            self.assertEqual(broken.cast_refs(self.JOB), ())


if __name__ == "__main__":
    unittest.main()
