"""Contract of the Metadata port (SPEC criterion 10b): the same checks on the TMDB adapter and on a fake."""

import unittest

from subserver.adapters.http import MemoryCache
from subserver.domain.ports import Cast, Metadata
from subserver.adapters.tmdb import TmdbMetadata

MOVIE_JOB = {"media_type": "movie", "video_path": "/media/The.Matrix.(1999).{tmdb-603}.mkv", "subtitle_path": "x"}
MOVIE = {"title": "The Matrix", "release_date": "1999-03-31", "genres": [{"name": "Sci-Fi"}], "overview": "A hacker."}
EXPECTED = "Overview: A hacker.\n\nThe Matrix - 1999\nGenre(s): Sci-Fi"


class InMemoryMetadata:
    """Fake Metadata: knows one movie by its TMDB id and nothing else."""

    def description(self, job):
        if job.get("media_type") == "movie" and "{tmdb-603}" in job.get("video_path", ""):
            return EXPECTED
        return ""

    def cast(self, job):
        return Cast()

    def cached_cast(self, tvdb_id, season, episode):
        return Cast()

    def genres(self, job):
        if job.get("media_type") == "movie" and "{tmdb-603}" in job.get("video_path", ""):
            return ("Sci-Fi",)
        return ()


class FakeTmdbHttp:
    """Answers the TMDB movie endpoint and counts the calls it gets."""

    def __init__(self, fail=False):
        self.calls = 0
        self.fail = fail

    def get_json(self, url, params=None, headers=None):
        self.calls += 1
        if self.fail:
            raise OSError("tmdb unreachable")
        if url.endswith("/movie/603"):
            return MOVIE
        return {}


class MetadataContract:
    repo: Metadata

    def test_satisfies_the_port(self):
        self.assertIsInstance(self.repo, Metadata)

    def test_a_known_movie_gets_its_title_year_genres_and_overview(self):
        self.assertEqual(self.repo.description(MOVIE_JOB), EXPECTED)

    def test_an_item_it_cannot_match_gets_an_empty_text(self):
        self.assertEqual(self.repo.description({"media_type": "movie", "video_path": "/media/Unknown.mkv"}), "")

    def test_a_known_item_names_its_genres_and_an_unknown_one_has_none(self):
        """FR-18.4: the genres a style preset is suggested from."""
        self.assertEqual(self.repo.genres(MOVIE_JOB), ("Sci-Fi",))
        self.assertEqual(self.repo.genres({"media_type": "movie", "video_path": "/media/Unknown.mkv"}), ())


    def test_a_movie_or_an_unknown_item_has_no_cast_and_it_is_never_an_error(self):
        self.assertEqual(self.repo.cast(MOVIE_JOB), Cast())
        self.assertEqual(self.repo.cast({"media_type": "movie", "video_path": "/media/Unknown.mkv"}), Cast())

    def test_a_cast_that_was_never_remembered_is_empty_and_asks_nothing(self):
        """FR-10.6.4: the Scope X-ray reads what is remembered and never makes a call."""
        self.assertEqual(self.repo.cached_cast("121361", 2, 4), Cast())


class InMemoryMetadataTests(MetadataContract, unittest.TestCase):
    def setUp(self):
        self.repo = InMemoryMetadata()


class TmdbMetadataTests(MetadataContract, unittest.TestCase):
    def setUp(self):
        self.http = FakeTmdbHttp()
        self.settings = {"bazarr_url": "", "bazarr_api_key": "", "tmdb_api_key": "tmdb-key"}
        self.repo = TmdbMetadata(self.http, MemoryCache(), lambda: self.settings)

    def test_a_cast_a_job_already_fetched_is_read_back_from_the_cache_with_no_call(self):
        from subserver.adapters.http import cache_key
        from subserver.adapters.tmdb import TMDB_BASE_URL

        cache, key = MemoryCache(), "tmdb-key"
        cache.set(cache_key(f"{TMDB_BASE_URL}/find/121361", {"api_key": key, "external_source": "tvdb_id"}), {"tv_results": [{"id": 77}]})
        cache.set(cache_key(f"{TMDB_BASE_URL}/tv/77/aggregate_credits", {"api_key": key, "language": "en-US"}), {"cast": [
            {"roles": [{"character": "Lois (voice)", "episode_count": 9}], "total_episode_count": 9},
            {"roles": [{"character": "Peter / Mom", "episode_count": 40}], "total_episode_count": 40},
        ]})
        cache.set(cache_key(f"{TMDB_BASE_URL}/tv/77/season/2/episode/4", {"api_key": key, "language": "en-US"}), {
            "guest_stars": [{"character": "Dr. Hartman"}],
        })
        repo = TmdbMetadata(self.http, cache, lambda: self.settings)
        got = repo.cached_cast("121361", 2, 4)
        self.assertEqual((got.main, got.guests), ((("Peter", 40), ("Lois", 9)), ("Dr. Hartman",)))  # "Mom" is a form of address, not a role
        self.assertEqual(repo.cached_cast("121361", 3, 1).guests, ())  # another episode was never fetched: no guests, same main cast
        self.assertEqual(repo.cached_cast("999", 2, 4), Cast())  # another series was never looked up
        self.assertEqual(self.http.calls, 0)
        self.settings["tmdb_api_key"] = ""
        self.assertEqual(repo.cached_cast("121361", 2, 4), Cast())  # no key, no cast

    def test_without_a_tmdb_key_it_does_not_ask_and_returns_empty(self):
        self.settings["tmdb_api_key"] = ""
        self.assertEqual(self.repo.description(MOVIE_JOB), "")
        self.assertEqual(self.http.calls, 0)

    def test_a_failed_lookup_is_empty_text_not_an_error(self):
        repo = TmdbMetadata(FakeTmdbHttp(fail=True), MemoryCache(), lambda: self.settings)
        self.assertEqual(repo.description(MOVIE_JOB), "")
        with self.assertLogs(level="ERROR"):
            self.assertEqual(repo.genres(MOVIE_JOB), ())

    def test_genres_need_a_key_and_ask_nothing_without_one(self):
        self.settings["tmdb_api_key"] = ""
        self.assertEqual(self.repo.genres(MOVIE_JOB), ())
        self.assertEqual(self.http.calls, 0)

    def test_a_key_saved_later_takes_effect_without_a_new_adapter(self):
        self.settings["tmdb_api_key"] = ""
        self.assertEqual(self.repo.description(MOVIE_JOB), "")
        self.settings["tmdb_api_key"] = "tmdb-key"
        self.assertEqual(self.repo.description(MOVIE_JOB), EXPECTED)

    def test_a_repeated_lookup_is_served_from_the_cache(self):
        self.repo.description(MOVIE_JOB)
        calls = self.http.calls
        self.assertEqual(self.repo.description(MOVIE_JOB), EXPECTED)
        self.assertEqual(self.http.calls, calls)


if __name__ == "__main__":
    unittest.main()
