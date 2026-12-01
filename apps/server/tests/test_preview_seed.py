"""The preview seed must say things the store can read back: a relation word outside subcore's list is dropped on the way in
(the Timeline then showed no pins in the browser run of P20c)."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from subcore.memory import Facts

from subserver.adapters.store import Store
from subserver.services.glossaries import Glossaries
from tests import preview_seed


class PreviewSeedEventsTests(unittest.TestCase):
    def test_every_seeded_story_event_survives_the_store_round_trip(self):
        for episode, events in preview_seed.EVENTS.items():
            with self.subTest(episode=episode):
                back = Facts.from_dict(Facts(relationship_events=events).to_dict())
                self.assertEqual(back.relationship_events, events)


class PreviewSeedPinsTests(unittest.TestCase):
    def test_every_seeded_story_event_is_a_pair_the_arcane_glossary_has_a_lane_for(self):
        """A pin shows in the lane of a pair the glossary has a rule for; an event of any other pair is never seen."""
        with tempfile.TemporaryDirectory() as tmp:
            state = Path(tmp) / "state"
            state.mkdir()
            preview_seed.seed(state, review=True)
            store = Store(state / "app.db")
            try:
                glossary = Glossaries(store).load("series", "bazarr-7", "vi")
                lanes = {frozenset((r.a, r.b)) for r in glossary.address_rules}
                pairs = {frozenset((e.a, e.b)) for events in preview_seed.EVENTS.values() for e in events}
                self.assertTrue(pairs)
                self.assertLessEqual(pairs, lanes)
            finally:
                store.close()


class PreviewSeedCatalogTests(unittest.TestCase):
    def test_forms_demo_lists_two_seasons_for_the_timeline_to_zoom_into(self):
        with tempfile.TemporaryDirectory() as tmp:
            state = Path(tmp) / "state"
            state.mkdir()
            preview_seed.seed(state, review=True)
            store = Store(state / "app.db")
            try:
                series = [e for e in store.catalog_entries("series") if e.title == "Forms Demo"]
                self.assertEqual(len(series), 1)
                parent = store.catalog_lookup("series", "13")
                episodes = store.catalog_entries("episode", parent_id=parent.id if parent else None)
                self.assertEqual(
                    sorted({e.season for e in episodes}), [season for season, _ in preview_seed.FORMS_SEASONS],
                )
                self.assertEqual(len(episodes), sum(count for _, count in preview_seed.FORMS_SEASONS))
            finally:
                store.close()


if __name__ == "__main__":
    unittest.main()
