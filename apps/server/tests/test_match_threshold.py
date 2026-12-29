"""The threshold of naming a line by its voice (SPEC FR-23.8, D-32)."""
from __future__ import annotations

import unittest

from subserver.domain.speakers import Match


class MatchThresholdTests(unittest.TestCase):
    def test_a_line_is_named_from_a_similarity_of_035_and_a_lead_of_005(self):
        self.assertTrue(Match("Vi", 0.35, 0.05).clear)
        self.assertFalse(Match("Vi", 0.34, 0.5).clear)
        self.assertFalse(Match("Vi", 0.9, 0.04).clear)


if __name__ == "__main__":
    unittest.main()
