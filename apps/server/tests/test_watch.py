"""Watching and flags (SPEC FR-23.6, criterion 30g; P22e)."""
from __future__ import annotations

import unittest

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


if __name__ == "__main__":
    unittest.main()
