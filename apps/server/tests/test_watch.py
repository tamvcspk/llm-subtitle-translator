"""Watching and flags (SPEC FR-23.6, criterion 30g; P22e)."""
from __future__ import annotations

import unittest

from subcore import srt

from tests.test_corrections import Env


class FlagTests(unittest.TestCase):
    def setUp(self):
        self.env = Env(self)
        self.env.translate(1)
        self.unit = self.env.unit(1)
        self.service = self.env.service

    def test_30g_a_flag_changes_no_file_and_makes_no_job(self):
        out = self.service.output(self.service.unit(self.unit), "vi")
        with open(out.output_path, "rb") as handle:
            before = handle.read()
        jobs = len(self.env.jobs.jobs.by_state("queued", "running", "waiting"))
        self.service.set_flag(self.unit, 2, {"lang": "vi", "reason": "address"})
        self.service.set_flag(self.unit, 2, {"lang": "vi", "reason": "timing"})
        self.assertEqual(self.service.watch(self.unit, "vi")["flags"], [{"n": 2, "reason": "timing"}])
        with open(out.output_path, "rb") as handle:
            self.assertEqual(handle.read(), before)
        self.assertEqual(len(self.env.jobs.jobs.by_state("queued", "running", "waiting")), jobs)

    def test_a_flag_is_taken_back(self):
        self.service.set_flag(self.unit, 1, {"lang": "vi"})
        self.assertEqual(self.service.clear_flag(self.unit, 1, "vi")["flags"], [])

    def test_an_unknown_reason_or_cue_is_refused(self):
        for n, body in ((0, {"lang": "vi"}), (999, {"lang": "vi"}), (1, {"lang": "vi", "reason": "other"})):
            with self.assertRaises(ValueError):
                self.service.set_flag(self.unit, n, body)


class RetimeTests(unittest.TestCase):
    def setUp(self):
        self.env = Env(self)
        self.env.translate(1)
        self.unit = self.env.unit(1)
        self.service = self.env.service

    def _target(self):
        return srt.parse_file(self.service.output(self.service.unit(self.unit), "vi").output_path)

    def _save(self, **edit):
        cue = self._target()[1]
        return self.service.add_correction(
            self.unit, {"lang": "vi", "kind": "cue_edit", "payload": {"cue": 2, "text": cue.text, **edit}},
        )

    def test_new_times_are_written_and_shown(self):
        first = self._target()[1]
        self._save(start_ms=first.start_ms + 100, end_ms=first.end_ms - 100)
        now = self._target()[1]
        self.assertEqual((now.start_ms, now.end_ms), (first.start_ms + 100, first.end_ms - 100))
        row = self.service.cues(self.unit, "vi")["rows"][1]
        self.assertEqual((row["start_ms"], row["end_ms"], row["locked"]), (now.start_ms, now.end_ms, True))

    def test_new_times_survive_a_later_text_edit_and_a_retranslation(self):
        first = self._target()[1]
        self._save(start_ms=first.start_ms + 100, end_ms=first.end_ms)
        self._save(text="Changed again")
        self.service.retranslate(self.unit, {"lang": "vi", "range": {"cues": [1, 1]}})
        self.env.run_pending_retranslation()
        now = self._target()[1]
        self.assertEqual((now.text, now.start_ms), ("Changed again", first.start_ms + 100))
        self.service.retranslate(self.unit, {"lang": "vi"})
        self.env.run_pending_retranslation()
        self.assertEqual(self._target()[1].start_ms, first.start_ms + 100)

    def test_going_back_drops_the_new_times(self):
        first = self._target()[1]
        self._save(start_ms=first.start_ms + 100, end_ms=first.end_ms)
        self.service.revert(self.unit, 1, "vi")
        self.assertEqual(self._target()[1].start_ms, first.start_ms)
        self.assertEqual(self.service.list_corrections(self.unit, "vi"), [])

    def test_times_that_cannot_be_are_refused(self):
        for edit in ({"start_ms": 10}, {"start_ms": 500, "end_ms": 500}, {"start_ms": -1, "end_ms": 5},
                     {"start_ms": "0", "end_ms": 5}):
            with self.assertRaises(ValueError):
                self._save(**edit)

    def test_an_overlap_is_saved_with_a_warning(self):
        cues = self._target()
        answer = self._save(start_ms=cues[0].start_ms, end_ms=cues[1].end_ms)
        self.assertIn("cue 2: starts before cue 1 ends", answer["warnings"])


if __name__ == "__main__":
    unittest.main()
