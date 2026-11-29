"""P20a (FR-10.6, criterion 28 a-f, h): the server half of the Glossary workspace. The one Save of the glossary, the cards
written and the cards deleted (one transaction, one stale count, ``base_version`` and 409), who made each glossary change
(``source`` of the history) and the Scope X-ray (what of the saved glossary reaches the prompt of one episode, and why).
Every provider is a fake; nothing touches the network."""

import unittest

from subcore.memory import EXTRACT_PROMPT_VERSION, Facts
from subcore.memory.facts import Character as FactCharacter

from subserver.api import style_api, suggestion_api
from subserver.domain.ports import CachedCast, Cast, CatalogEntry, GlossaryVersionConflict

from .test_suggestions import Env as SuggestionEnv, rule as rule_proposal
from .test_style_profile import Env


def doc(*characters, terms=(), rules=()):
    return {"version": 1, "characters": [{"name": n, "target": n} for n in characters], "terms": list(terms), "address_rules": list(rules)}


class Bulk:
    """Helpers over an Env with two translated episodes."""

    def setUp(self):
        self.env = Env(self)
        self.env.translated(1, 2)
        self.series = self.env.series_id
        self.owner = ("series", "bazarr-7", "vi")

    def bulk(self, **body):
        return self.env.style.save_bulk(self.series, {"lang": "vi", **body})

    def version(self):
        stored = self.env.glossaries.stored(*self.owner)
        return stored.version if stored else 0

    def names(self):
        return [c["name"] for c in self.env.service.glossary(self.series, "vi")["doc"].get("characters", [])]

    def cards(self):
        return [c["name"] for c in self.env.style.overview(self.series, "vi")["cards"]]


class BulkSaveTests(Bulk, unittest.TestCase):
    def test_28a_the_glossary_and_the_cards_are_written_together_and_the_version_comes_back(self):
        saved = self.bulk(base_version=0, doc=doc("Vi", "Jinx"), cards=[{"name": "Vi", "speech": "blunt"}, {"name": "Jinx", "speech": "wild"}])
        self.assertEqual((saved["ok"], saved["saved"], saved["version"]), (True, True, 1))
        self.assertEqual((self.names(), self.cards()), (["Vi", "Jinx"], ["Jinx", "Vi"]))
        self.assertEqual(self.version(), 1)

    def test_28a_a_glossary_and_its_cards_flag_an_episode_once_not_twice(self):
        # Both the Name (a term in the dialogue) and the Voice reach both episodes: the count is of episodes, not of changes.
        body = dict(base_version=0, doc=doc("Kyber", terms=[{"source": "Kyber crystal", "target": "tinh thể Kyber"}]),
                    cards=[{"name": "Kyber", "speech": "hums"}])
        counted = self.bulk(**body, dry_run=True)
        self.assertEqual((counted["saved"], counted["version"], counted["would_stale"]), (False, None, 2))
        self.assertEqual((self.version(), self.cards()), (0, []))  # a dry run writes nothing
        saved = self.bulk(**body)
        self.assertEqual(saved["would_stale"], 2)
        self.assertEqual(self.env.statuses(), {1: "stale", 2: "stale"})
        again = self.bulk(**{**body, "base_version": 1}, dry_run=True)
        self.assertEqual(again["would_stale"], 0)  # already counted as stale: nothing new to flag

    def test_28b_a_base_that_is_not_the_stored_version_is_refused_and_nothing_is_written(self):
        self.bulk(base_version=0, doc=doc("Vi"))
        self.env.glossaries.save_doc(*self.owner[:2], "vi", doc("Vi", "Someone Else"), note="research")  # a background write: version 2
        for dry_run in (False, True):  # a dry run is refused too: the impact line never counts on an old base
            with self.subTest(dry_run=dry_run), self.assertRaises(GlossaryVersionConflict) as caught:
                self.bulk(base_version=1, doc=doc("Mine"), cards=[{"name": "Mine", "speech": "x"}], dry_run=dry_run)
            self.assertEqual(caught.exception.version, 2)
        self.assertEqual((self.names(), self.cards(), self.version()), (["Vi", "Someone Else"], [], 2))

    def test_28b_the_version_is_checked_inside_the_write_so_two_writers_cannot_both_pass(self):
        self.bulk(base_version=0, doc=doc("Vi"))
        service, writes = self.env.library.glossaries, []
        real = service.store.character_write

        def slip_in(*args, **kwargs):
            # the other writer lands after the service looked at the version and before its own transaction
            service.save_doc("series", "bazarr-7", "vi", doc("Vi", "Slipped In"), note="research")
            writes.append(1)
            return real(*args, **kwargs)

        service.store.character_write = slip_in
        self.addCleanup(setattr, service.store, "character_write", real)
        with self.assertRaises(GlossaryVersionConflict):
            self.bulk(base_version=1, doc=doc("Mine"), cards=[{"name": "Mine", "speech": "x"}])
        self.assertEqual((self.names(), self.cards()), (["Vi", "Slipped In"], []))  # the card was not written either

    def test_a_save_without_a_doc_keeps_the_glossary_and_its_version(self):
        self.bulk(base_version=0, doc=doc("Vi"))
        saved = self.bulk(base_version=1, cards=[{"name": "Vi", "speech": "blunt"}])
        self.assertEqual((saved["version"], self.version(), self.names(), self.cards()), (1, 1, ["Vi"], ["Vi"]))
        with self.assertRaises(GlossaryVersionConflict):  # the base is still checked without a doc
            self.bulk(base_version=0, cards=[{"name": "Vi", "speech": "x"}])

    def test_cards_can_be_deleted_and_renamed_and_one_already_gone_is_not_an_error(self):
        self.bulk(base_version=0, doc=doc("Vi", "Jinx"), cards=[{"name": "Vi", "speech": "blunt"}, {"name": "Jinx", "speech": "wild"}])
        saved = self.bulk(  # Jinx goes, Vi becomes Violet (delete the old, write the new), Ghost was never there
            base_version=1, doc=doc("Violet"), cards=[{"name": "Violet", "speech": "blunt"}], delete_cards=["Vi", "Jinx", "Ghost"],
        )
        self.assertEqual((saved["version"], self.names(), self.cards()), (2, ["Violet"], ["Violet"]))

    def test_a_name_to_delete_is_trimmed_so_the_delete_names_the_card_the_count_assumed_gone(self):
        self.bulk(base_version=0, doc=doc("Vi"), cards=[{"name": "Vi", "speech": "blunt"}])
        self.bulk(base_version=1, delete_cards=["  vi "])
        self.assertEqual(self.cards(), [])

    def test_one_wrong_item_writes_nothing_at_all(self):
        self.bulk(base_version=0, doc=doc("Vi"))
        cases = {
            "a bad card": dict(doc=doc("Vi", "New"), cards=[{"name": "Ok", "speech": "fine"}, {"name": "Bad", "nonsense": 1}]),
            "a bad glossary": dict(doc={"version": 1, "terms": [{"source": "x"}]}, cards=[{"name": "Ok", "speech": "fine"}]),
            "a card listed twice": dict(cards=[{"name": "Ok", "speech": "a"}, {"name": "ok", "speech": "b"}]),
            "a new form of address as an alias": dict(doc={"version": 1, "characters": [{"name": "Lois", "aliases": ["Dad"]}]}),
            "a new form of address on a card": dict(cards=[{"name": "Lois", "speech": "x", "aliases": ["Sir"]}]),
        }
        for label, body in cases.items():
            with self.subTest(label), self.assertRaises(ValueError):
                self.bulk(base_version=1, **body)
        self.assertEqual((self.names(), self.cards(), self.version()), (["Vi"], [], 1))

    def test_what_is_asked_must_make_sense(self):
        for label, body in {
            "no base_version": {"doc": doc("A")},
            "a base that is not a number": {"base_version": "1", "doc": doc("A")},
            "a negative base": {"base_version": -1, "doc": doc("A")},
            "a bool base": {"base_version": True, "doc": doc("A")},
            "nothing to save": {"base_version": 0},
            "doc is not a document": {"base_version": 0, "doc": "x"},
            "cards is not a list": {"base_version": 0, "cards": {"name": "A"}},
            "a delete that is not a name": {"base_version": 0, "delete_cards": [3]},
        }.items():
            with self.subTest(label), self.assertRaises(ValueError):
                self.bulk(**body)

    def test_an_alias_a_glossary_already_holds_is_still_saved_as_it_is(self):  # D-04: only what is NEW is refused
        self.env.glossaries.save_doc(*self.owner[:2], "vi", {"version": 1, "characters": [{"name": "Lois", "aliases": ["Mom"]}]})
        saved = self.bulk(base_version=1, doc={"version": 1, "characters": [{"name": "Lois", "aliases": ["Mom", "Lo"]}]})
        self.assertEqual(saved["version"], 2)

    def test_the_older_routes_still_work_and_a_bulk_save_builds_on_what_they_wrote(self):
        self.env.style.save_character(self.series, {"lang": "vi", "glossary": doc("Vi"), "card": {"card": {"name": "Vi", "speech": "blunt"}}})
        self.assertEqual(self.version(), 1)
        self.assertEqual(self.bulk(base_version=1, doc=doc("Vi", "Jinx"))["version"], 2)


class BulkRouteTests(Bulk, unittest.TestCase):
    def put(self, path, body, query=None):
        return style_api.handle(self.env.style, "PUT", path, query or {"lang": ["vi"]}, body)

    def test_28b_the_route_answers_200_400_404_and_a_409_that_says_the_version(self):
        path = f"/api/series/{self.series}/glossary/bulk"
        self.assertTrue(style_api.handles(path))
        status, answer = self.put(path, {"base_version": 0, "doc": doc("Vi"), "cards": [{"name": "Vi", "speech": "x"}]})
        self.assertEqual((status, answer["saved"], answer["version"]), (200, True, 1))
        status, answer = self.put(path, {"base_version": 0, "doc": doc("Other")})
        self.assertEqual((status, answer["version"]), (409, 1))
        self.assertIn("version 1", answer["error"])
        status, answer = self.put(path, {"base_version": 0, "doc": doc("Other")}, {"lang": ["vi"]})
        self.assertEqual(status, 409)
        self.assertEqual(self.put(path, {"doc": doc("Other")})[0], 400)  # no base_version
        self.assertEqual(self.put("/api/series/999/glossary/bulk", {"base_version": 0, "doc": doc("A")})[0], 404)
        self.assertEqual((self.names(), self.version()), (["Vi"], 1))

    def test_the_http_route_is_in_the_openapi_document_with_its_body_and_answer(self):
        from subserver.api import openapi

        paths = openapi.openapi_document()["paths"]
        bulk = paths["/api/series/{p1}/glossary/bulk"]["put"]
        self.assertIn("GlossaryBulkBody", str(bulk["requestBody"]))
        self.assertIn("GlossaryBulkSaved", str(bulk["responses"]["200"]))
        scope = paths["/api/series/{p1}/glossary/scope"]["get"]
        self.assertIn("GlossaryScope", str(scope["responses"]["200"]))
        self.assertIn("unit_id", [p["name"] for p in scope["parameters"]])


class MovieBulkTests(unittest.TestCase):
    def test_a_movie_has_the_same_one_save_under_its_own_rows_and_never_touches_a_series(self):
        from .test_movie_owner import MovieEnv

        env = MovieEnv(self)
        env.translate(1)
        movie = env.translate_movie()
        put = lambda body, lang=None: style_api.handle(env.style, "PUT", f"/api/movies/{movie}/glossary/bulk", {"lang": ["vi"]}, body)  # noqa: E731
        status, answer = put({"base_version": 0, "doc": doc("Neil"), "cards": [{"name": "Neil", "speech": "calm"}], "dry_run": True})
        self.assertEqual((status, answer["saved"], answer["would_stale"]), (200, False, 1))  # the movie's one unit, not the episode
        self.assertIsNone(env.store.glossary("movies", "bazarr-movie-5", "vi"))
        status, answer = put({"base_version": 0, "doc": doc("Neil"), "cards": [{"name": "Neil", "speech": "calm"}]})
        self.assertEqual((status, answer["version"]), (200, 1))
        self.assertEqual([c.name for c in env.styles.cards("movies", "bazarr-movie-5")], ["Neil"])
        self.assertIsNone(env.store.glossary("series", "bazarr-7", "vi"))
        status, answer = put({"base_version": 0, "doc": doc("Other")})
        self.assertEqual((status, answer["version"]), (409, 1))


class HistorySourceTests(unittest.TestCase):
    """FR-10.6.5: the history says who made a change; a line from before P20a keeps ``suggestion``."""

    def setUp(self):
        self.env = SuggestionEnv(self)

    def sources(self):
        return [i["source"] for i in self.env.service.glossary_history(self.env.series, "vi")["items"]]

    def test_28d_research_and_triage_and_the_console_are_told_apart(self):
        env = self.env
        report = env.suggestions.propose(env.series, "vi", [rule_proposal()], source="research", auto_accept=True)
        self.assertEqual(report.auto_accepted, 1)
        env.service.save_glossary(env.series, "vi", doc={"version": 1, "style": "plain"})  # the console
        env.suggestions.propose(env.series, "vi", [rule_proposal(a="Hal", b="Lois")], source="facts")
        (pending,) = env.pending()
        env.suggestions.accept(pending["id"])  # the admin, in Triage
        env.suggestions.propose(env.series, "vi", [rule_proposal(a="Ned", b="Ruth")], source="facts")
        env.suggestions.bulk(env.series, expect=1)  # Accept all
        items = env.service.glossary_history(env.series, "vi")["items"]
        self.assertEqual([i["source"] for i in items], ["triage", "triage", "console"])  # newest first: the first save has no earlier state to list
        self.assertEqual([i["note"] for i in items], ["triage", "triage", "console"])

    def test_old_and_other_notes_are_mapped_and_nothing_is_guessed(self):
        from subserver.services.unit_glossary import history_source

        mapping = {
            "research": "research", "triage": "triage", "console": "console", "import": "import", "restore": "restore",
            "copy": "copy", "correction": "console", "undo suggestion": "triage", "suggestion": "suggestion", "": "console",
        }
        self.assertEqual({note: history_source(note) for note in mapping}, mapping)

    def test_a_line_written_before_p20a_keeps_the_old_word(self):
        env = self.env
        # a history line is the state a save replaced, and its note is what made that save
        env.glossaries.save_doc("series", "bazarr-7", "vi", {"version": 1, "style": "a"})
        env.glossaries.save_doc("series", "bazarr-7", "vi", {"version": 1, "style": "b"}, note="suggestion")
        self.assertEqual(self.sources(), ["suggestion"])

    def test_the_answer_of_the_route_has_the_source(self):
        env = self.env
        env.glossaries.save_doc("series", "bazarr-7", "vi", {"version": 1, "style": "a"})
        env.glossaries.save_doc("series", "bazarr-7", "vi", {"version": 1, "style": "b"}, note="restore")
        self.assertEqual(env.service.glossary_history(env.series, "vi")["items"][0]["source"], "restore")
        self.assertTrue(suggestion_api.handles("/api/suggestions"))


# --- Scope X-ray ----------------------------------------------------------------------------------------------------------


class CastMetadata:
    """A Metadata that only remembers (never asks): the TMDB cast it was given, for the series key ``tvdb-555``."""

    def __init__(self, cast=Cast()):
        self.cast_given, self.asked, self.known = cast, [], ("555", "tt555")

    def cached_cast(self, tvdb_id, imdb_id, season, episode):
        self.asked.append((tvdb_id, imdb_id, season, episode))
        found = tvdb_id in self.known or imdb_id in self.known
        return CachedCast(self.cast_given, "cached") if found else CachedCast(Cast(), "not_cached")

    def cast(self, job):
        raise AssertionError("the Scope X-ray never asks for the cast, it reads what is remembered")

    def description(self, job):
        raise AssertionError("never asked")

    def genres(self, job):
        raise AssertionError("never asked")


def facts(*names):
    return Facts(characters=tuple(FactCharacter(n) for n in names), summary="x")


class ScopeTests(unittest.TestCase):
    def setUp(self):
        from subserver.services.memory import StoryMemory

        self.env = Env(self)
        env = self.env
        self.settings = {"memory_enabled": True}
        env.library.memory = StoryMemory(env.store, env.store, settings_source=lambda: self.settings)
        self.series = env.store.upsert_series("tvdb-555", title="Show", bazarr_id="7")
        self.units = {n: env.store.upsert_unit(series_id=self.series, season=1, episode=n, title=f"E{n}") for n in range(1, 5)}
        env.glossaries.save_doc("series", "tvdb-555", "vi", {"version": 1, "characters": [
            {"name": "Lois", "target": "Lois"}, {"name": "Hal", "target": "Hal"}, {"name": "Ned", "target": "Ned"},
        ], "terms": [
            {"source": "Kyber", "target": "Kyber"},
            {"source": "Later thing", "target": "x", "from": "S02E01"},
            {"source": "Earlier thing", "target": "y", "until": "S01E02"},
        ], "address_rules": [
            {"a": "Lois", "b": "Peter", "a_to_b": "mẹ", "b_to_a": "con"},
            {"a": "Hal", "b": "Lois", "a_to_b": "anh", "b_to_a": "em"},
            {"a": "Ned", "b": "Ruth", "a_to_b": "x", "b_to_a": "y"},
            {"a": "Lois", "b": "Peter", "a_to_b": "bà", "b_to_a": "cháu", "from": "S03E01"},
        ]})

    def facts(self, episode, *names):
        self.env.store.save_facts(self.units[episode], f"sha{episode}", EXTRACT_PROMPT_VERSION, model="m", facts=facts(*names))

    def read(self, episode=4, **kw):
        return self.env.style.glossary_scope(self.series, "vi", self.units[episode])

    def by(self, answer, key, **where):
        return next(i for i in answer[key] if all(i.get(k) == v for k, v in where.items()))

    def read_facts(self):
        self.facts_prompt = None
        for n in (1, 2, 3):
            self.facts(n, "Lois", "Peter", "Hal")  # three episodes with them: the main cast of the facts
        self.facts(4, "Lois", "Peter")

    def test_28f_the_cast_comes_from_the_stored_facts_and_the_rules_follow_it(self):
        self.read_facts()
        answer = self.read()
        self.assertEqual((answer["scope_known"], answer["unknown_reason"], answer["version"]), (True, "", 1))
        self.assertEqual({c["source"] for c in answer["cast"]}, {"facts"})
        self.assertEqual({c["name"] for c in answer["cast"]}, {"Lois", "Peter", "Hal"})
        lois = self.by(answer, "address_rules", a="Lois", start=None)
        self.assertEqual((lois["active"], lois["reason"], lois["missing"]), (True, "both_in_cast", []))
        ned = self.by(answer, "address_rules", a="Ned")
        self.assertEqual((ned["active"], ned["reason"], ned["missing"]), (False, "not_in_cast", ["Ned", "Ruth"]))
        # the window comes first: a rule that starts in S03E01 is not in the prompt of S01E04 whoever is in the cast
        later = self.by(answer, "address_rules", a="Lois", start="S03E01")
        self.assertEqual((later["active"], later["reason"]), (False, "outside_window"))
        self.assertEqual(self.env.store.get_series(self.series).key, "tvdb-555")

    def test_terms_are_in_or_out_by_their_window(self):
        self.read_facts()
        answer = self.read()
        self.assertEqual({t["source"]: (t["active"], t["reason"]) for t in answer["terms"]}, {
            "Kyber": (True, "in_window"), "Later thing": (False, "outside_window"), "Earlier thing": (False, "outside_window"),
        })
        self.assertEqual(self.by(self.read(1), "terms", source="Earlier thing")["reason"], "in_window")  # it runs until S01E02 starts

    def test_every_character_is_listed_and_the_reason_says_who_is_in_the_cast(self):
        self.read_facts()
        answer = self.read()
        self.assertEqual({c["name"]: (c["active"], c["reason"]) for c in answer["characters"]}, {
            "Lois": (True, "in_cast"), "Hal": (True, "in_cast"), "Ned": (True, "not_in_cast"),
        })

    def test_a_remembered_tmdb_cast_comes_first_and_is_named_as_the_source(self):
        self.read_facts()
        metadata = CastMetadata(Cast(main=(("Ned", 30), ("Ruth", 12)), guests=("Dr. Hartman",)))
        self.env.style.metadata = metadata
        answer = self.read()
        self.assertEqual(metadata.asked, [("555", "", 1, 4)])  # no catalog row for the series: the TVDB id its key carries
        self.assertEqual(answer["tmdb_cast"], "cached")
        self.assertEqual(self.by(answer, "cast", name="Ned")["source"], "tmdb")
        self.assertIn("Dr. Hartman", [c["name"] for c in answer["cast"]])
        ned = self.by(answer, "address_rules", a="Ned")  # Ned and Ruth are in the TMDB cast now
        self.assertEqual((ned["active"], ned["reason"]), (True, "both_in_cast"))

    def test_the_series_is_looked_up_by_the_ids_the_catalog_keeps_the_ones_a_job_uses(self):
        """The IMDb id Bazarr lists reaches the lookup, so a series found by it on TMDB has its cast here too (FR-10.6.4)."""
        self.read_facts()
        self.env.store.catalog_apply([CatalogEntry(kind="series", bazarr_id="7", title="Show", series_key="tvdb-555", tvdb_id="", imdb_id="tt555")], 1.0)
        metadata = CastMetadata(Cast(main=(("Ned", 30), ("Ruth", 12)), guests=()))
        self.env.style.metadata = metadata
        answer = self.read()
        self.assertEqual(metadata.asked, [("555", "tt555", 1, 4)])  # the catalog's IMDb id is asked with, next to the TVDB id
        self.assertEqual((answer["tmdb_cast"], self.by(answer, "cast", name="Ned")["source"]), ("cached", "tmdb"))

    def test_it_says_when_tmdb_s_cast_was_not_fetched_yet_so_a_job_may_see_more(self):
        self.read_facts()
        metadata = CastMetadata()
        metadata.known = ()
        self.env.style.metadata = metadata
        answer = self.read()
        self.assertEqual((answer["tmdb_cast"], answer["scope_known"]), ("not_cached", True))  # the cast comes from the facts alone
        self.settings["memory_enabled"] = False
        self.assertEqual(self.read()["tmdb_cast"], "")  # nothing was looked up

    def test_when_the_cast_is_unknown_every_rule_applies_and_it_says_why(self):
        answer = self.read()  # memory is on, nothing was read yet
        self.assertEqual((answer["scope_known"], answer["unknown_reason"], answer["cast"]), (False, "no_cast", []))
        self.assertTrue(all(r["active"] for r in answer["address_rules"] if r["reason"] != "outside_window"))
        self.assertEqual({r["reason"] for r in answer["address_rules"]}, {"no_cast_info", "outside_window"})
        self.read_facts()
        self.settings["memory_enabled"] = False  # D-08: without story memory a job has no cast either
        off = self.read()
        self.assertEqual((off["scope_known"], off["unknown_reason"]), (False, "memory_off"))
        self.assertEqual({r["reason"] for r in off["address_rules"]}, {"no_cast_info", "outside_window"})

    def test_28f_it_agrees_with_the_rules_and_terms_a_job_builds_for_the_episode(self):
        from subcore.translate.scope import scoped_rules

        self.read_facts()
        for episode in (1, 4):
            with self.subTest(episode=episode):
                answer = self.read(episode)
                built = self.env.library.unit_rules(self.env.store.get_unit(self.units[episode]), "vi")
                kept = scoped_rules(built.active_rules, [c["name"] for c in answer["cast"]], built.glossary)
                key = lambda r: (r.a, r.b, str(r.start) if r.start else None)  # noqa: E731
                self.assertEqual({key(a.rule) for a in kept}, {(r["a"], r["b"], r["start"]) for r in answer["address_rules"] if r["active"]})
                self.assertEqual({t.source for t in built.glossary.terms}, {t["source"] for t in answer["terms"] if t["active"]})

    def test_the_x_ray_asks_nothing_and_writes_nothing(self):
        self.read_facts()
        self.env.style.metadata = CastMetadata()
        before = (self.env.glossaries.stored("series", "tvdb-555", "vi").version, len(self.env.fake.calls))
        self.read()
        self.assertEqual((self.env.glossaries.stored("series", "tvdb-555", "vi").version, len(self.env.fake.calls)), before)

    def test_it_reads_the_saved_glossary_and_refuses_what_makes_no_sense(self):
        with self.assertRaises(ValueError):
            self.env.style.glossary_scope(self.series, "vi", None)
        with self.assertRaises(ValueError):
            self.env.style.glossary_scope(self.series, "vi", "x")
        with self.assertRaises(LookupError):
            self.env.style.glossary_scope(self.series, "vi", 99999)
        other = self.env.store.upsert_series("tvdb-9", title="Other", bazarr_id="9")
        stranger = self.env.store.upsert_unit(series_id=other, season=1, episode=1, title="x")
        with self.assertRaisesRegex(ValueError, "another series"):
            self.env.style.glossary_scope(self.series, "vi", stranger)
        empty = self.env.style.glossary_scope(self.series, "fr", self.units[1])  # no glossary in that language
        self.assertEqual((empty["version"], empty["terms"], empty["address_rules"]), (0, [], []))

    def test_the_route_needs_the_episode_and_answers_it(self):
        self.read_facts()
        get = lambda query: style_api.handle(self.env.style, "GET", f"/api/series/{self.series}/glossary/scope", query)  # noqa: E731
        status, answer = get({"lang": ["vi"], "unit_id": [str(self.units[4])]})
        self.assertEqual((status, answer["scope_known"]), (200, True))
        self.assertEqual(get({"lang": ["vi"]})[0], 400)
        self.assertEqual(get({"lang": ["vi"], "unit_id": ["99999"]})[0], 404)


if __name__ == "__main__":
    unittest.main()
