"""P22c2: lines named by their voice from the ones the admin confirmed (SPEC FR-23.8, criterion 31, ADR-21). The engine is a fake
with vectors a test chooses; no model, no pyannote, no network."""

from __future__ import annotations

import base64
import unittest
from array import array

from subserver.adapters.speaker_engine import FakeSpeakerEngine, parse_result
from starlette.testclient import TestClient

from subserver.adapters.http import MemoryCache
from subserver.adapters.tmdb import PORTRAIT_MAX_BYTES, TMDB_IMAGE_BASE, TmdbMetadata
from subserver.api import library_api
from subserver.api.web import create_app
from subserver.api.answers.library import FindVoicesAnswer, VoiceMatchAnswer
from subserver.domain.speakers import (
    DISABLED, CueSpeaker, SpeakerCluster, SpeakerResult, SpeakerStatus, SpeakerTrack, cue_labels, is_music, match_voices, pack_vector,
    plan_matches, spread, suggest_names, unpack_vector, CastRef,
)
from subserver.services.auth import ConsoleAuth
from subserver.services.speakers import SpeakerService
from subserver.services.versions import sha256_bytes

from tests.contract_kit import check_answer

from .test_corrections import Env as LibraryEnv

HAL, LOIS, NOBODY = (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)


class MatchingTests(unittest.TestCase):
    def test_a_vector_is_stored_at_unit_length_and_a_zero_one_is_dropped(self):
        self.assertEqual([round(v, 3) for v in unpack_vector(pack_vector((3.0, 4.0)))], [0.6, 0.8])
        self.assertEqual(pack_vector((0.0, 0.0)), b"")

    def test_a_line_takes_the_actor_it_clearly_sounds_like(self):
        samples = {"Hal": [pack_vector(HAL)], "Lois": [pack_vector(LOIS)]}
        found = match_voices({1: pack_vector((0.9, 0.1, 0)), 2: pack_vector((1, 1, 0)), 3: pack_vector(NOBODY)}, samples)
        self.assertEqual(found[1].name, "Hal")
        self.assertTrue(found[1].clear)
        self.assertFalse(found[2].clear)  # as close to both: no lead
        self.assertFalse(found[3].clear)  # like nobody

    def test_a_match_names_the_next_two_actors_closest_first(self):
        samples = {"Hal": [pack_vector(HAL)], "Lois": [pack_vector(LOIS)], "Joe": [pack_vector(NOBODY)],
                   "Ida": [pack_vector((-1, 0, 0))]}
        found = match_voices({1: pack_vector((3, 2, 1))}, samples)[1]
        self.assertEqual((found.name, found.others), ("Hal", ("Lois", "Joe")))

    def test_three_different_names_are_offered_the_best_group_first(self):
        self.assertEqual(suggest_names(("Hal", ""), ("Hal", "Lois"), ("Joe", "Ida")), ("Hal", "Lois", "Joe"))
        self.assertEqual(suggest_names(("Hal",), ()), ("Hal",))

    def test_the_admin_and_the_faces_are_not_overruled(self):
        result = SpeakerResult(cues=tuple(CueSpeaker(n, label) for n, label in ((1, "S1"), (2, "S2"), (3, "S3"), (4, "S3"))))
        vectors = {n: pack_vector(HAL) for n in (1, 2, 3, 4)}
        matches = match_voices(vectors, {"Hal": [pack_vector(HAL)]})
        plan = plan_matches(result, matches, {"S1": "", "S2": "Lois", "S3": ""}, {"S3": "Lois"}, {4: "Lois"})
        self.assertEqual(list(plan.named), [1])
        self.assertEqual(list(plan.differs), [2])  # the faces said Lois
        self.assertEqual(list(plan.doubts), [3])  # the admin said Lois: flagged, not changed
        self.assertNotIn(4, plan.doubts)  # its own name

    def test_the_name_of_a_cue_beats_the_admins_voice_name_then_the_match_then_the_faces(self):
        result = SpeakerResult(cues=tuple(CueSpeaker(n, label) for n, label in ((1, "S1"), (2, "S1"), (3, "S2"), (4, "S3"), (5, ""))))
        labels = cue_labels(
            result, {"S1": "Francis", "S2": "Faces", "S3": "S3"}, 5, unsure={"S3"}, cue_names={1: "Own"},
            matches={2: "Match", 3: "Match", 4: "Match", 5: "Match"}, manual={"S1": "Francis"},
        )
        # "Not sure" loses to a match: matching line by line is how such a voice gets told apart.
        self.assertEqual(labels, ["Own", "Francis", "Match", "Match", ""])

    def test_a_voice_with_a_named_line_leaves_its_other_lines_without_a_label(self):
        result = SpeakerResult(cues=tuple(CueSpeaker(n, label) for n, label in ((1, "S1"), (2, "S1"), (3, "S2"), (4, "S2"), (5, "S3"), (6, "S3"))))
        names = {"S1": "S1", "S2": "S2", "S3": "S3"}
        # S1 has a line named by hand, S2 one named by the match: "S1" beside "Hal" would claim two people. S3 keeps its label.
        self.assertEqual(cue_labels(result, names, 6, cue_names={1: "Hal"}, matches={3: "Lois"}), ["Hal", "", "Lois", "", "S3", "S3"])
        # A voice with a name of its own keeps it on every line.
        self.assertEqual(cue_labels(result, {**names, "S1": "Francis"}, 2, cue_names={1: "Hal"}, manual={"S1"}), ["Hal", "Francis"])
        # A match on a voice the admin made anonymous does not count.
        self.assertEqual(cue_labels(result, names, 2, matches={1: "Hal"}, manual={"S1"}), ["S1", "S1"])

    def test_a_cue_is_music_only_when_every_worded_line_is_sung(self):
        self.assertTrue(is_music("\u266a You don't need school \u266a"))
        self.assertTrue(is_music("\u266a La la\n\u266a la \u266a"))
        self.assertTrue(is_music("\u266a \u266a"))
        self.assertFalse(is_music("\u266a La la \u266a\nTurn it off!"))
        self.assertFalse(is_music("No."))

    def test_the_lines_to_ask_about_are_spread_over_the_episode(self):
        self.assertEqual(spread([1, 2], 3), [1, 2])
        self.assertEqual(spread(list(range(1, 10)), 3), [1, 5, 9])
        self.assertEqual(spread([4, 5, 6], 1), [4])

    def test_the_engine_answer_keeps_good_vectors_only(self):
        good = base64.b64encode(array("f", [3.0, 4.0]).tobytes()).decode()
        result = parse_result({"cues": [], "embedding": "m1", "vectors": {"1": good, "2": "!!", "x": good, "3": "AAA="}})
        self.assertEqual(result.embedding, "m1")
        self.assertEqual([n for n, _ in result.vectors], [1])


class EnrollmentTests(unittest.TestCase):
    """Criterion 31 at the worker. Two voices of twelve cues: the odd ones sound like Hal, the even ones like Lois."""

    def setUp(self):
        self.env = LibraryEnv(self)
        self.settings = {"speaker_enabled": True}
        self.queued = []
        self.service = SpeakerService(
            self.env.store, self.env.jobs.jobs, FakeSpeakerEngine(), settings_source=lambda: self.settings,
            enqueue=lambda payload: (self.queued.append(payload) or "speakers:1", True),
        )
        self.env.attempt.speakers = self.service
        self.env.service.speakers = self.service

    def track(self, episode, voices=None, votes=None, vectors=True, pipeline="p2", at=1.0):
        """``voices``: who each of the 12 cues sounds like."""
        self.env.translate(episode)
        unit_id = self.env.unit(episode)
        source = self.env.media / f"Show.S01E{episode:02d}.en.srt"
        voices = voices or [HAL, LOIS] * 6
        labels = ["S1", "S2"] * 6
        result = SpeakerResult(
            tuple(CueSpeaker(n, labels[n - 1], 0.9) for n in range(1, 13)),
            tuple(SpeakerCluster(label, 6, 9.0, tuple((votes or {}).get(label, {}).items())) for label in ("S1", "S2")),
            0.0, 100.0, vectors=tuple((n, pack_vector(v)) for n, v in enumerate(voices, 1)) if vectors else (),
            embedding="m1" if vectors else "",
        )
        self.env.store.save_speaker_track(
            SpeakerTrack(unit_id, sha256_bytes(source.read_bytes()), "1:1", pipeline, result, created_at=at))
        return unit_id

    def call(self, method, unit_id, path="", body=None, base="voice-match"):
        status, answer = library_api.handle(self.env.service, method, f"/api/units/{unit_id}/{base}{path}", {}, body)
        if status == 200 and base == "voice-match" and not path:
            check_answer(VoiceMatchAnswer, answer)
        return status, answer

    def confirm(self, unit_id, label, n, name):
        self.assertEqual(self.call("PUT", unit_id, f"/{label}/cues/{n}", {"name": name}, base="speakers")[0], 200)

    def labels(self, unit_id, episode=2):
        source = self.env.media / f"Show.S01E{episode:02d}.en.srt"
        return self.service.labels_for(unit_id, sha256_bytes(source.read_bytes()), 12)

    def test_confirmed_lines_name_the_others_and_undo_gives_the_old_bundle_back(self):
        unit_id = self.track(2)
        before = self.labels(unit_id)
        calls = len(self.env.fake.calls)
        self.assertEqual(self.call("POST", unit_id)[0], 400)  # nothing confirmed yet
        for n, name in ((1, "Hal"), (3, "Hal"), (2, "Lois"), (4, "Lois")):
            self.confirm(unit_id, "S1" if n % 2 else "S2", n, name)
        unapplied = self.labels(unit_id)
        status, view = self.call("GET", unit_id)
        self.assertEqual((view["named"], view["applied"], view["changed"]), (8, 0, True))
        self.assertEqual(self.labels(unit_id), unapplied)  # looking writes nothing
        status, view = self.call("POST", unit_id)
        self.assertEqual((status, view["applied"], view["changed"]), (200, 8, False))
        self.assertEqual(self.labels(unit_id), ["Hal", "Lois"] * 6)
        unit = self.env.store.get_unit(unit_id)
        self.assertEqual(self.env.library.unit_summary(unit)["status"], "current")  # applying makes nothing Stale
        status, view = self.call("DELETE", unit_id)
        self.assertEqual((status, view["applied"]), (200, 0))
        self.assertEqual(self.labels(unit_id), unapplied)
        for n in (1, 2, 3, 4):
            self.call("DELETE", unit_id, f"/{'S1' if n % 2 else 'S2'}/cues/{n}", base="speakers")
        self.assertEqual(self.labels(unit_id), before)
        self.assertEqual(len(self.env.fake.calls), calls)

    def test_a_name_of_a_whole_voice_is_no_sample_and_is_not_overwritten(self):
        unit_id = self.track(2)
        self.call("PUT", unit_id, "/S1", {"name": "Francis"}, base="speakers")
        status, view = self.call("GET", unit_id)
        self.assertEqual((view["available"], view["named"]), (False, 0))
        self.confirm(unit_id, "S2", 2, "Hal")
        self.call("POST", unit_id)
        self.assertEqual(self.labels(unit_id)[0], "Francis")

    def test_a_line_that_sounds_against_the_face_is_not_applied(self):
        unit_id = self.track(2, votes={"S2": {"Hal": 6}})  # the faces say S2 is Hal; its lines sound like Lois
        self.confirm(unit_id, "S1", 1, "Hal")
        self.confirm(unit_id, "S2", 2, "Lois")
        status, view = self.call("POST", unit_id)
        self.assertEqual((view["differs"], view["named"]), (5, 5))
        group = view["groups"][0]
        self.assertEqual((group["label"], group["picture"], group["voice"], group["count"]), ("S2", "Hal", "Lois", 5))
        self.assertEqual([line["n"] for line in group["lines"]], [4, 12])
        self.assertEqual(self.labels(unit_id)[3], "Hal")  # still what the faces said

    def test_one_answer_names_a_group_without_making_samples(self):
        unit_id = self.track(2, votes={"S2": {"Hal": 6}})
        self.confirm(unit_id, "S1", 1, "Hal")
        self.confirm(unit_id, "S2", 2, "Lois")
        status, view = self.call("POST", unit_id, "/group", {"label": "S2", "voice": "Lois", "name": "Lois"})
        self.assertEqual((status, view["groups"], view["confirmed"]), (200, [], 2))
        self.call("POST", unit_id)
        self.assertEqual(self.labels(unit_id), ["Hal", "Lois"] * 6)
        track = self.env.store.latest_speaker_track(unit_id)
        self.assertEqual(len(self.env.store.voice_samples(unit_id, track.result.embedding)), 2)  # no new sample
        self.assertEqual(self.call("POST", unit_id, "/group", {"label": "S2", "voice": "Lois", "name": "Hal"})[0], 404)
        self.call("DELETE", unit_id)  # undo matching takes the group answer back too
        self.assertEqual(len(self.call("GET", unit_id)[1]["groups"]), 1)

    def test_the_three_counts_make_up_the_episode(self):
        unit_id = self.track(2, votes={"S1": {"Hal": 6}})
        view = self.call("GET", unit_id)[1]
        self.assertEqual((view["total"], view["by_you"], view["by_picture"], view["unnamed"]), (12, 0, 6, 6))
        self.confirm(unit_id, "S2", 2, "Lois")
        view = self.call("GET", unit_id)[1]
        self.assertEqual(view["by_you"] + view["by_picture"] + view["unnamed"], 12)
        self.assertEqual((view["by_you"], view["by_picture"]), (6, 6))

    def test_a_voice_nobody_could_place_is_listed_until_half_its_lines_have_a_name(self):
        unit_id = self.track(2, voices=[HAL, NOBODY] * 6)
        view = self.call("GET", unit_id)[1]
        self.assertEqual([(u["label"], u["lines"], u["unnamed"]) for u in view["unplaced"]], [("S1", 6, 6), ("S2", 6, 6)])
        self.confirm(unit_id, "S1", 1, "Hal")  # one line does not settle the other voice, and the match settles this one
        view = self.call("GET", unit_id)[1]
        self.assertEqual([u["label"] for u in view["unplaced"]], ["S2"])
        self.assertEqual((view["unplaced"][0]["matched"], view["unplaced"][0]["likely"]), (0, ["Hal"]))

    def test_the_lines_that_would_change_speaker_are_counted_against_the_translation(self):
        unit_id = self.track(2)
        view = self.call("GET", unit_id)[1]
        self.assertEqual((view["version"], view["changed_lines"]), (1, None))  # translated without a job that kept labels
        self.env.service.retranslate(unit_id, {"lang": "vi"})
        self.env.run_pending_retranslation()
        view = self.call("GET", unit_id)[1]
        self.assertEqual((view["version"], view["changed_lines"]), (2, 0))
        self.confirm(unit_id, "S1", 1, "Hal")
        self.assertGreater(self.call("GET", unit_id)[1]["changed_lines"], 0)

    def test_a_sung_line_is_never_asked_about(self):
        self.env.job(2)  # writes the source subtitle
        source = self.env.media / "Show.S01E02.en.srt"
        text = source.read_text(encoding="utf-8")
        for n in (1, 3, 7, 9):
            text = text.replace(f"Line {n} of episode 2", f"\u266a Line {n} of episode 2 \u266a")
        source.write_text(text, encoding="utf-8")
        unit_id = self.track(2, votes={"S1": {"Hal": 6}})
        asked = [line["n"] for p in self.call("GET", unit_id)[1]["ask"] for line in p["lines"]]
        self.assertTrue(asked)
        self.assertFalse(set(asked) & {1, 3, 7, 9})

    def test_the_samples_serve_the_other_episodes_of_the_series(self):
        first = self.track(2)
        self.confirm(first, "S1", 1, "Hal")
        self.confirm(first, "S2", 2, "Lois")
        second = self.track(3)
        status, view = self.call("GET", second)
        self.assertEqual(([r["name"] for r in view["recognised"]], view["named"]), (["Hal", "Lois"], 12))
        sample = view["recognised"][0]["samples"][0]
        self.assertEqual((sample["unit_id"], sample["label"], sample["n"]), (first, "S1", 1))
        self.call("DELETE", first, "/S1/cues/1", base="speakers")  # a sample taken back stops being one everywhere
        self.assertEqual([r["name"] for r in self.call("GET", second)[1]["recognised"]], ["Lois"])

    def test_the_admin_is_asked_about_clean_lines_of_the_people_the_faces_saw(self):
        unit_id = self.track(2, votes={"S1": {"Hal": 6}, "S2": {"Lois": 6}})
        view = self.call("GET", unit_id)[1]
        asked = {p["name"]: [line["n"] for line in p["lines"]] for p in view["ask"]}
        self.assertEqual(set(asked), {"Hal", "Lois"})
        self.assertTrue(all(len(lines) == 3 for lines in asked.values()), asked)
        self.assertTrue(all(n % 2 for n in asked["Hal"]))
        for line in view["ask"][0]["lines"]:
            self.confirm(unit_id, line["label"], line["n"], "Hal")
        self.assertEqual([p["name"] for p in self.call("GET", unit_id)[1]["ask"]], ["Lois"])

    def test_a_card_keeps_its_lines_while_it_is_answered(self):
        unit_id = self.track(2, votes={"S1": {"Hal": 3, "Zed": 3}, "S2": {"Lois": 6}})

        def cards():
            return {p["name"]: [line["n"] for line in p["lines"]] for p in self.call("GET", unit_id)[1]["ask"]}

        before = cards()
        self.assertEqual(set(before), {"Hal", "Zed", "Lois"})
        first, second, third = before["Hal"]
        self.confirm(unit_id, "S1", first, "Hal")
        self.assertEqual(cards(), {**before, "Hal": [second, third]})  # nothing moves to another card, nothing new appears
        self.confirm(unit_id, "S1", second, "Hal")
        self.confirm(unit_id, "S1", third, "Zed")  # Hal has two samples: the card closes, Zed's stays as it was
        self.assertEqual(cards(), {"Zed": [n for n in before["Zed"] if n != third], "Lois": before["Lois"]})
        self.assertEqual(self.call("GET", unit_id)[1]["people"], ["Hal", "Zed", "Lois"])

    def test_a_person_whose_every_line_was_someone_else_is_asked_about_other_lines(self):
        unit_id = self.track(2, votes={"S1": {"Hal": 6}})
        shown = [line["n"] for line in self.call("GET", unit_id)[1]["ask"][0]["lines"]]
        for n in shown:
            self.confirm(unit_id, "S1", n, "Francis")
        again = [line["n"] for line in self.call("GET", unit_id)[1]["ask"][0]["lines"]]
        self.assertTrue(again)
        self.assertFalse(set(again) & set(shown))

    def test_a_new_track_keeps_what_the_admin_confirmed_and_cleanup_never_loses_samples(self):
        unit_id = self.track(2, vectors=False, pipeline="p1", at=1.0)
        self.assertEqual(self.call("GET", unit_id)[1]["vectors"], False)
        self.assertEqual(self.call("POST", unit_id)[0], 404)
        self.confirm(unit_id, "S1", 1, "Hal")
        self.call("PUT", unit_id, "/S2", {"name": "Lois"}, base="speakers")
        status, queued = self.call("POST", unit_id, "/detect")
        check_answer(FindVoicesAnswer, queued)
        self.assertEqual((status, queued["queued"], self.queued[0]["unit_id"]), (200, True, unit_id))
        self.track(2, at=2.0)
        status, view = self.call("GET", unit_id)
        self.assertEqual((view["vectors"], view["available"], view["confirmed"]), (True, True, 1))
        self.assertEqual(self.labels(unit_id)[1], "Lois")  # the same voice with the same cues
        self.assertEqual(self.env.store.delete_expired_speaker_tracks(1000.0), 1)  # the old one is carried: it may go
        self.assertEqual(self.call("GET", unit_id)[1]["confirmed"], 1)

    def test_the_pages_of_voices_say_which_lines_were_named_by_voice(self):
        unit_id = self.track(2)
        self.confirm(unit_id, "S1", 1, "Hal")
        self.call("POST", unit_id)
        voices = {v["label"]: v for v in self.call("GET", unit_id, base="speakers")[1]["voices"]}
        self.assertEqual((voices["S1"]["by_voice"], voices["S2"]["by_voice"]), (5, 0))  # its own name is not "by voice"
        lines = self.call("GET", unit_id, "/S1/cues", base="speakers")[1]["lines"]
        self.assertEqual([(x["name"], x["by_voice"]) for x in lines[:2]], [("Hal", None), (None, "Hal")])
        self.call("PUT", unit_id, "/S1", {"name": "Francis"}, base="speakers")  # the admin's voice name hides the match
        voices = {v["label"]: v for v in self.call("GET", unit_id, base="speakers")[1]["voices"]}
        self.assertEqual(voices["S1"]["by_voice"], 0)
        self.assertIsNone(self.call("GET", unit_id, "/S1/cues", base="speakers")[1]["lines"][1]["by_voice"])

    def test_a_voice_name_does_not_move_to_a_voice_with_other_cues(self):
        unit_id = self.track(2, pipeline="p1", at=1.0)
        self.call("PUT", unit_id, "/S2", {"name": "Lois"}, base="speakers")
        old = self.env.store.latest_speaker_track(unit_id)
        changed = tuple(CueSpeaker(c.n, "S2" if c.n == 1 else c.label, 0.9) for c in old.result.cues)
        self.env.store.save_speaker_track(SpeakerTrack(
            unit_id, old.source_sha256, "1:1", "p2", SpeakerResult(changed, old.result.clusters), created_at=2.0))
        self.assertEqual(self.env.store.speaker_names(self.env.store.latest_speaker_track(unit_id).track_id), {})

    def test_an_actor_who_is_not_in_the_cast_of_the_episode_is_not_offered(self):
        first = self.track(2)
        self.confirm(first, "S1", 1, "Hal")
        self.confirm(first, "S2", 2, "Lois")
        second = self.track(3)
        self.service._cast_names = lambda job: ("Lois",)
        unit = self.env.store.get_unit(second)
        view = self.service.voice_match(unit, {"media_type": "series"})
        self.assertEqual(([r.name for r in view.recognised], view.named, view.unclear), (["Lois"], 6, 6))  # Hal's lines stay unnamed

    def test_a_person_known_from_another_episode_is_not_asked_about(self):
        first = self.track(2)
        self.confirm(first, "S1", 1, "Hal")
        second = self.track(3, votes={"S1": {"Hal": 6}, "S2": {"Lois": 6}})
        self.assertEqual([p["name"] for p in self.call("GET", second)[1]["ask"]], ["Lois"])

    def test_finding_the_voices_again_says_why_it_cannot(self):
        unit_id = self.track(2, vectors=False)
        self.service.engine.set_status(SpeakerStatus(DISABLED, "The engine is away."))
        status, answer = self.call("POST", unit_id, "/detect")
        self.assertEqual((status, answer["error"], self.queued), (400, "The engine is away.", []))

    def test_a_worker_built_without_the_service_has_nothing_to_match(self):
        self.env.translate(2)
        self.env.service.speakers = None
        unit_id = self.env.unit(2)
        status, view = self.call("GET", unit_id)
        self.assertEqual((status, view["track"]), (200, False))
        for method, path in (("POST", ""), ("DELETE", ""), ("POST", "/detect")):
            self.assertEqual(self.call(method, unit_id, path)[0], 404, (method, path))

    def test_a_track_of_another_subtitle_keeps_its_samples(self):
        unit_id = self.track(2, at=1.0)
        self.confirm(unit_id, "S1", 1, "Hal")
        self.env.store.save_speaker_track(SpeakerTrack(unit_id, "new-subtitle", "1:1", "p2", SpeakerResult(), created_at=2.0))
        self.assertEqual(self.env.store.delete_expired_speaker_tracks(1000.0), 0)


JPEG = b"\xff\xd8picture"
GUEST, LEAD = TMDB_IMAGE_BASE + "/guest.jpg", TMDB_IMAGE_BASE + "/lead.jpg"


class PortraitTests(unittest.TestCase):
    """Who a name is: the suggestions under a line and the pictures of the picker (FR-23.8)."""

    setUp = EnrollmentTests.setUp
    track = EnrollmentTests.track
    call = EnrollmentTests.call
    confirm = EnrollmentTests.confirm

    def episode(self):
        unit_id = self.track(2, votes={"S1": {"Hal": 6, "Farmer": 1}, "S2": {"Lois": 4}})
        track = self.env.store.latest_speaker_track(unit_id)
        with self.env.store.transaction() as db:
            db.execute("INSERT INTO speaker_faces (track_id, label, name, position, jpeg) VALUES (?, 'S1', 'Farmer', 0, ?)",
                       (track.track_id, JPEG))
        self.asked = []
        # Most episodes first, as TMDB gives the main cast, then the guests.
        self.service._cast_refs = lambda job: (CastRef("Lois", "A", LEAD), CastRef("Sheriff #1", "B", GUEST))
        self.service._portrait_fetch = lambda url: self.asked.append(url) or JPEG + url[-9:].encode()
        return unit_id

    def test_a_line_offers_its_name_first_and_never_more_than_three(self):
        unit_id = self.episode()
        lines = [x for person in self.call("GET", unit_id)[1]["ask"] for x in person["lines"]]
        self.assertTrue(lines)
        for line in lines:
            self.assertEqual(line["suggestions"][0], line["name"])
            self.assertLessEqual(len(line["suggestions"]), 3)
            self.assertEqual(len(set(line["suggestions"])), len(line["suggestions"]))
        # The faces of the line's own voice come before the people seen elsewhere in the episode.
        farmer = next(x for x in lines if x["name"] == "Farmer")
        self.assertEqual(farmer["suggestions"], ["Farmer", "Hal", "Lois"])

    def test_the_picker_lists_who_was_seen_least_first_with_the_pictures_there_are(self):
        unit_id = self.episode()
        portraits = self.call("GET", unit_id)[1]["portraits"]
        self.assertEqual(portraits, [
            {"name": "Farmer", "episode": True, "cast": False},
            {"name": "Lois", "episode": False, "cast": True},
            {"name": "Hal", "episode": False, "cast": False},
            {"name": "Sheriff #1", "episode": False, "cast": True},
        ])
        self.assertEqual(self.asked, [])  # listing fetches no picture

    def test_a_picture_comes_from_the_episode_or_from_the_cast(self):
        unit_id = self.episode()
        client = TestClient(create_app({"static_dir": str(self.env.media), "units": self.env.service}, self.auth_off()),
                            raise_server_exceptions=False)
        base = f"/api/units/{unit_id}/media/portrait"
        seen = client.get(base, params={"name": "Farmer"})
        self.assertEqual((seen.status_code, seen.content, seen.headers["content-type"]), (200, JPEG, "image/jpeg"))
        guest = client.get(base, params={"name": "Sheriff #1", "source": "cast"})
        self.assertEqual((guest.status_code, self.asked), (200, [GUEST]))
        for params in ({"name": "Nobody"}, {"name": "Nobody", "source": "cast"}, {"name": "Farmer", "source": "disk"}, {}):
            with self.subTest(params=params):
                self.assertEqual(client.get(base, params=params).status_code, 404)
        self.assertEqual(client.get("/api/units/999/media/portrait", params={"name": "Farmer"}).status_code, 404)

    def test_without_tmdb_only_the_faces_of_the_episode_are_there(self):
        unit_id = self.episode()
        self.service._cast_refs = None
        portraits = self.call("GET", unit_id)[1]["portraits"]
        self.assertEqual([p["name"] for p in portraits if p["episode"] or p["cast"]], ["Farmer"])

    @staticmethod
    def auth_off():
        return ConsoleAuth.from_env({"CONSOLE_AUTH": "off"})


class TmdbPortraitTests(unittest.TestCase):
    def metadata(self, data):
        calls = []

        class Http:
            def get_bytes(self, url, limit):
                calls.append((url, limit))
                if isinstance(data, Exception):
                    raise data
                return data

        return TmdbMetadata(Http(), MemoryCache(), dict), calls

    def test_a_tmdb_picture_is_read_once(self):
        metadata, calls = self.metadata(JPEG)
        self.assertEqual((metadata.portrait(LEAD), metadata.portrait(LEAD)), (JPEG, JPEG))
        self.assertEqual(calls, [(LEAD, PORTRAIT_MAX_BYTES)])

    def test_no_other_address_is_fetched(self):
        metadata, calls = self.metadata(JPEG)
        for url in ("http://192.168.0.1/a.jpg", "https://image.tmdb.org.evil.test/t/p/w185/a.jpg", "file:///etc/passwd"):
            self.assertIsNone(metadata.portrait(url))
        self.assertEqual(calls, [])

    def test_a_failure_or_something_that_is_no_jpeg_is_no_picture(self):
        for data in (OSError("away"), ValueError("too large"), b"<html>"):
            self.assertIsNone(self.metadata(data)[0].portrait(LEAD))


if __name__ == "__main__":
    unittest.main()
