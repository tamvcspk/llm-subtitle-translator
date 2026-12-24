"""P21b: who a voice is, from the faces that speak while it does. Pure: faces are made-up vectors, no image, no model."""

import math
import os
import tempfile
import unittest

from engine.analysis import Segment
from engine.naming import Track, group_faces, motion, name_groups, speaking_track, vote
from engine.runner import READY, Diarization, Engine, photo_allowed

TALKING = (0.02, 0.09, 0.03, 0.10, 0.02)  # a mouth that opens and closes
STILL = (0.05, 0.05, 0.05, 0.05, 0.05)


def unit(*values):
    norm = math.sqrt(sum(v * v for v in values))
    return tuple(v / norm for v in values)


# Three people as three directions; ``near`` gives a face of that person a little off its own direction.
HAL, LOIS, REESE = unit(1, 0, 0), unit(0, 1, 0), unit(0, 0, 1)


def near(base, wobble=0.0):
    a, b, c = base
    return unit(a + wobble * (1 - a), b + wobble * (1 - b), c + wobble * (1 - c))


PEOPLE = {"Hal": [HAL], "Lois": [LOIS], "Reese": [REESE]}


class MotionTests(unittest.TestCase):
    def test_a_mouth_that_moves_scores_high_and_a_still_one_or_too_few_frames_score_nothing(self):
        self.assertGreater(motion(TALKING), 0.25)
        self.assertEqual(motion(STILL), 0.0)
        self.assertEqual(motion((0.02, 0.09)), 0.0)  # two frames tell nothing
        self.assertEqual(motion(()), 0.0)

    def test_the_speaking_face_is_the_one_that_moves_clearly_more_than_the_rest(self):
        tracks = [Track(STILL, HAL), Track(TALKING, LOIS), Track((0.04, 0.05, 0.04, 0.05, 0.04), REESE)]
        self.assertEqual(speaking_track(tracks), 1)

    def test_no_speaker_when_nobody_moves_or_two_move_alike_or_the_face_cannot_be_told(self):
        self.assertIsNone(speaking_track([Track(STILL, HAL), Track(STILL, LOIS)]))
        self.assertIsNone(speaking_track([Track(TALKING, HAL), Track(TALKING, LOIS)]))  # which one? neither
        self.assertIsNone(speaking_track([Track(TALKING, None)]))  # too small to embed: its name is unknown
        self.assertIsNone(speaking_track([]))


class GroupingTests(unittest.TestCase):
    def test_faces_of_one_person_are_one_group_and_two_people_are_two(self):
        faces = [near(HAL, 0.05), near(LOIS, 0.05), near(HAL, 0.1), near(LOIS, 0.1), near(HAL)]
        labels = group_faces(faces)
        self.assertEqual(labels[0], labels[2])
        self.assertEqual(labels[0], labels[4])
        self.assertEqual(labels[1], labels[3])
        self.assertNotEqual(labels[0], labels[1])
        self.assertEqual(labels, [0, 1, 0, 1, 0])  # numbered in order of first appearance

    def test_nothing_in_nothing_out_and_one_face_is_its_own_group(self):
        self.assertEqual(group_faces([]), [])
        self.assertEqual(group_faces([HAL]), [0])

    def test_a_distance_limit_keeps_far_faces_apart(self):
        self.assertEqual(group_faces([HAL, LOIS, REESE]), [0, 1, 2])
        self.assertEqual(group_faces([HAL, LOIS], max_distance=1.5), [0, 0])  # unit vectors at right angles are 1.0 apart

    def test_many_faces_merge_the_way_average_linkage_says(self):
        # Two tight clusters far apart, 40 faces in all: nothing leaks between them.
        faces = [near(HAL, 0.02 * (i % 5)) for i in range(20)] + [near(LOIS, 0.02 * (i % 5)) for i in range(20)]
        labels = group_faces(faces)
        self.assertEqual(set(labels[:20]), {0})
        self.assertEqual(set(labels[20:]), {1})


class NamingGroupsTests(unittest.TestCase):
    def test_a_big_group_that_looks_like_one_person_clearly_takes_the_name(self):
        faces = [near(HAL, 0.05)] * 9
        self.assertEqual(name_groups(faces, [0] * 9, PEOPLE), {0: "Hal"})

    def test_a_small_group_a_stranger_and_a_toss_up_are_not_named(self):
        faces = [near(HAL, 0.05)] * 5
        self.assertEqual(name_groups(faces, [0] * 5, PEOPLE), {})  # fewer than 8 faces: too little
        self.assertEqual(name_groups(faces, [0] * 5, PEOPLE, min_tracks=3), {0: "Hal"})
        stranger = [unit(-1, -1, -1)] * 9  # looks like no one of the cast
        self.assertEqual(name_groups(stranger, [0] * 9, PEOPLE), {})
        between = [unit(1, 1, 0)] * 9  # as much Hal as Lois
        self.assertEqual(name_groups(between, [0] * 9, PEOPLE), {})

    def test_the_best_photo_of_a_person_counts_not_the_worst(self):
        people = {"Hal": [LOIS, HAL], "Lois": [LOIS]}  # one of Hal's photos looks like Lois: the other one decides
        self.assertEqual(name_groups([near(HAL)] * 9, [0] * 9, people), {0: "Hal"})

    def test_no_cast_no_names(self):
        self.assertEqual(name_groups([HAL] * 9, [0] * 9, {}), {})
        self.assertEqual(name_groups([HAL] * 9, [0] * 9, {"Hal": []}), {})


class VoteTests(unittest.TestCase):
    """Every cue with a voice, a speaking face and a named group of faces is one vote for the voice."""

    def episode(self):
        # 24 cues: voice S1 speaks cues 1-12 while Hal's face talks (Lois is on screen, still); voice S2 speaks cues 13-24, Lois's
        # face talks, but in cue 24 only a still face is seen. A person needs 8 faces in the episode to be named at all.
        tracks, labels = {}, {}
        for n in range(1, 13):
            labels[n] = "S1"
            tracks[n] = [Track(TALKING, near(HAL, 0.01 * n)), Track(STILL, near(LOIS, 0.01 * n))]
        for n in range(13, 25):
            labels[n] = "S2"
            tracks[n] = [Track(TALKING if n < 24 else STILL, near(LOIS, 0.01 * n))]
        return labels, tracks

    def test_the_faces_that_speak_name_the_voices(self):
        labels, tracks = self.episode()
        votes = vote(labels, tracks, PEOPLE)
        self.assertEqual(votes.get("S1"), {"Hal": 12})
        self.assertEqual(votes.get("S2"), {"Lois": 11})  # cue 24: nobody speaks, so no vote

    def test_a_voice_the_faces_never_spoke_for_is_not_in_the_answer_so_it_stays_anonymous(self):
        labels, tracks = self.episode()
        labels[20], tracks[20] = "S3", [Track(STILL, near(REESE))]
        self.assertNotIn("S3", vote(labels, tracks, PEOPLE))

    def test_a_cue_with_no_voice_or_no_faces_gives_no_vote_and_no_cast_gives_none_at_all(self):
        labels, tracks = self.episode()
        labels[1] = ""
        del tracks[2]
        self.assertEqual(vote(labels, tracks, PEOPLE)["S1"], {"Hal": 10})
        self.assertEqual(vote(labels, tracks, {}), {})
        self.assertEqual(vote(labels, {}, PEOPLE), {})


class PictureTests(unittest.TestCase):
    """P22b: the admin is shown the two clearest faces behind the votes of each name."""

    def test_the_tallest_two_faces_behind_the_votes_are_kept(self):
        tracks = {
            n: [Track(TALKING, near(HAL, 0.01 * n), picture=f"face{n}".encode(), height=float(n % 7))] for n in range(1, 13)
        }
        pictures = {}
        votes = vote({n: "S1" for n in tracks}, tracks, PEOPLE, pictures)
        self.assertEqual(votes, {"S1": {"Hal": 12}})
        self.assertEqual(pictures, {"S1": {"Hal": [b"face6", b"face5"]}})

    def test_a_face_without_a_picture_still_votes(self):
        tracks = {n: [Track(TALKING, near(HAL, 0.01 * n))] for n in range(1, 13)}
        pictures = {}
        self.assertEqual(vote({n: "S1" for n in tracks}, tracks, PEOPLE, pictures), {"S1": {"Hal": 12}})
        self.assertEqual(pictures, {})


class FakeFaces:
    def __init__(self, usable=True, reason="", people=None, tracks=None, fail=False):
        self.usable, self.reason, self.fail = usable, reason, fail
        self.known = {"Hal": [HAL], "Lois": [LOIS]} if people is None else people
        self.tracks = tracks if tracks is not None else {}
        self.asked = []

    def availability(self):
        return self.usable, self.reason

    def version(self):
        return "faces-test"

    def people(self, photos):
        self.asked.append(list(photos))
        if self.fail:
            raise RuntimeError("the model blew up")
        return self.known

    def watch(self, media_path, cues):
        return self.tracks


class Diarizer:
    def availability(self):
        return READY, ""

    def pipeline_version(self):
        return "fake-1"

    def run(self, media_path, batches, spans=()):
        # cues 1-24 at 10 s each: S1 for the first twelve, S2 for the rest
        return Diarization([Segment(0.0, 120.0, "a"), Segment(120.0, 240.0, "b")], 250.0)


PHOTO = "https://image.tmdb.org/t/p/w185/h.jpg"


class EngineFacesTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.root = os.path.realpath(self.dir.name)
        self.video = os.path.join(self.root, "a.mkv")
        with open(self.video, "wb") as handle:
            handle.write(b"x")
        self.cues = [{"n": n, "start": (n - 1) * 10.0, "end": (n - 1) * 10.0 + 8.0} for n in range(1, 25)]
        self.tracks = {n: [Track(TALKING, near(HAL if n <= 12 else LOIS, 0.01 * n))] for n in range(1, 25)}

    def engine(self, faces):
        return Engine(Diarizer(), media_root=self.root, faces=faces)

    def body(self, **extra):
        return {"media_path": self.video, "cues": self.cues, "cast": [
            {"name": "Hal", "actor": "A", "photo_url": PHOTO}, {"name": "Lois", "actor": "B", "photo_url": PHOTO.replace("h.jpg", "l.jpg")},
        ], **extra}

    def test_the_faces_that_speak_give_each_voice_its_votes(self):
        faces = FakeFaces(tracks=self.tracks)
        answer = self.engine(faces).analyze(self.body())
        votes = {c["label"]: c["votes"] for c in answer["clusters"]}
        self.assertEqual(votes, {"S1": {"Hal": 12}, "S2": {"Lois": 12}})
        self.assertNotIn("faces_note", answer)
        self.assertEqual(answer["pipeline_version"], "fake-1+faces-test")  # a track with faces is another pipeline than one without
        self.assertEqual([name for name, _ in faces.asked[0]], ["Hal", "Lois"])

    def test_the_answer_carries_a_picture_of_each_voted_person(self):
        tracks = {n: [Track(t.opening, t.embedding, b"jpeg", 90.0) for t in found] for n, found in self.tracks.items()}
        answer = self.engine(FakeFaces(tracks=tracks)).analyze(self.body())
        self.assertEqual([c["faces"] for c in answer["clusters"]], [{"Hal": ["anBlZw==", "anBlZw=="]}, {"Lois": ["anBlZw==", "anBlZw=="]}])

    def test_without_a_cast_the_voices_have_no_votes_and_the_faces_are_not_read(self):
        faces = FakeFaces(tracks=self.tracks)
        body = self.body()
        del body["cast"]
        answer = self.engine(faces).analyze(body)
        self.assertEqual([c["votes"] for c in answer["clusters"]], [{}, {}])
        self.assertEqual(answer["faces_note"], "no cast was sent")
        self.assertEqual(faces.asked, [])

    def test_without_face_models_the_voices_are_still_answered(self):
        for faces in (None, FakeFaces(usable=False, reason="no models")):
            answer = self.engine(faces).analyze(self.body())
            self.assertEqual([c["label"] for c in answer["clusters"]], ["S1", "S2"])
            self.assertEqual([c["votes"] for c in answer["clusters"]], [{}, {}])
            self.assertEqual(answer["pipeline_version"], "fake-1")

    def test_a_failure_in_the_faces_never_costs_the_voices(self):
        with self.assertLogs(level="ERROR"):
            answer = self.engine(FakeFaces(fail=True)).analyze(self.body())
        self.assertEqual([c["label"] for c in answer["clusters"]], ["S1", "S2"])
        self.assertEqual(answer["faces_note"], "reading the faces failed")

    def test_a_cast_whose_photos_show_no_face_gives_no_votes(self):
        answer = self.engine(FakeFaces(people={})).analyze(self.body())
        self.assertEqual(answer["faces_note"], "no picture of the cast showed a face")

    def test_only_pictures_from_the_image_server_of_tmdb_are_ever_fetched(self):
        for url in ("http://image.tmdb.org/t/p/w185/a.jpg", "https://evil.example/a.jpg", "https://image.tmdb.org.evil.example/a.jpg",
                    "https://user@image.tmdb.org/a.jpg", "https://image.tmdb.org:8443/a.jpg", "file:///etc/passwd", "", None, 5):
            self.assertFalse(photo_allowed(url), url)
        self.assertTrue(photo_allowed(PHOTO))
        faces = FakeFaces(tracks=self.tracks)
        body = self.body()
        body["cast"] = [{"name": "Hal", "photo_url": "https://evil.example/a.jpg"}, {"name": "", "photo_url": PHOTO}, "Lois",
                        {"name": "x" * 200, "photo_url": PHOTO}, {"name": "Lois", "photo_url": PHOTO}]
        self.engine(faces).analyze(body)
        self.assertEqual(faces.asked[0], [("Lois", PHOTO)])  # the rest never reached the face reader

    def test_status_says_whether_faces_can_be_read(self):
        self.assertTrue(self.engine(FakeFaces()).status()["faces"])
        status = self.engine(FakeFaces(usable=False, reason="no models")).status()
        self.assertEqual((status["faces"], status["faces_reason"]), (False, "no models"))


if __name__ == "__main__":
    unittest.main()
