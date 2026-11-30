"""The preview seed must say things the store can read back: a relation word outside subcore's list is dropped on the way in
(the Timeline then showed no pins in the browser run of P20c)."""

from __future__ import annotations

import unittest

from subcore.memory import Facts

from tests import preview_seed


class PreviewSeedEventsTests(unittest.TestCase):
    def test_every_seeded_story_event_survives_the_store_round_trip(self):
        for episode, events in preview_seed.EVENTS.items():
            with self.subTest(episode=episode):
                back = Facts.from_dict(Facts(relationship_events=events).to_dict())
                self.assertEqual(back.relationship_events, events)


if __name__ == "__main__":
    unittest.main()
