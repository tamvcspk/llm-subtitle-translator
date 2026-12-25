"""Contract of the Metadata port (SPEC criterion 10b): the same checks on the TMDB adapter and on a fake."""

import unittest

from subserver.adapters.http import MemoryCache
from subserver.domain.ports import CachedCast, Cast, Metadata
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

    def portrait(self, url):
        return None

    def cached_cast(self, tvdb_id, imdb_id, season, episode):
        return CachedCast()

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
        self.assertEqual(self.repo.cached_cast("121361", "", 2, 4).cast, Cast())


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
        got = repo.cached_cast("121361", "", 2, 4)
        self.assertEqual((got.cast.main, got.cast.guests, got.state), ((("Peter", 40), ("Lois", 9)), ("Dr. Hartman",), "cached"))  # "Mom" is a form of address, not a role
        other = repo.cached_cast("121361", "", 3, 1)  # another episode was never fetched: no guests, same main cast
        self.assertEqual((other.cast.guests, other.cast.main, other.state), ((), got.cast.main, "partial"))
        self.assertEqual(repo.cached_cast("999", "", 2, 4), CachedCast(Cast(), "not_cached"))  # another series was never looked up
        self.assertEqual(repo.cached_cast("", "", 2, 4), CachedCast(Cast(), "no_id"))  # the library lists no id to ask TMDB with
        self.assertEqual(self.http.calls, 0)
        self.settings["tmdb_api_key"] = ""
        self.assertEqual(repo.cached_cast("121361", "", 2, 4), CachedCast(Cast(), "no_key"))  # no key, no cast

    def test_the_cache_finds_a_series_by_the_same_ids_in_the_same_order_as_a_job_does(self):
        """FR-10.6.4: TVDB first and, only when TMDB does not know that, IMDb. A series found by its IMDb id has a cast."""
        from subserver.adapters.http import cache_key
        from subserver.adapters.tmdb import TMDB_BASE_URL, tmdb_find_tv_id_by

        cache, key = MemoryCache(), "tmdb-key"
        cache.set(cache_key(f"{TMDB_BASE_URL}/find/121361", {"api_key": key, "external_source": "tvdb_id"}), {"tv_results": []})  # TMDB does not know the TVDB id
        cache.set(cache_key(f"{TMDB_BASE_URL}/find/tt0182576", {"api_key": key, "external_source": "imdb_id"}), {"tv_results": [{"id": 77}]})
        cache.set(cache_key(f"{TMDB_BASE_URL}/tv/77/aggregate_credits", {"api_key": key, "language": "en-US"}), {"cast": [
            {"roles": [{"character": "Peter", "episode_count": 40}], "total_episode_count": 40},
        ]})
        repo = TmdbMetadata(self.http, cache, lambda: self.settings)
        for tvdb in ("121361", ""):  # TMDB says no to the TVDB id, or there is none: the IMDb id answers
            self.assertEqual(repo.cached_cast(tvdb, "tt0182576", 2, 4).cast.main, (("Peter", 40),))
        self.assertEqual(repo.cached_cast("121361", "tt0182576", 2, 4).state, "partial")  # the episode's guests were never fetched
        # the job's own lookup reads the same cache entries and picks the same series: no call is made
        self.assertEqual(tmdb_find_tv_id_by("121361", "tt0182576", self.http, key, cache), "77")
        self.assertEqual(self.http.calls, 0)

    def test_a_job_with_the_catalog_s_ids_never_asks_the_library_for_the_series(self):
        """FR-10.6.4: the ids the catalog keeps are the ones a job uses, so it makes no ``/api/series`` call."""
        from subserver.adapters.http import cache_key
        from subserver.adapters.tmdb import TMDB_BASE_URL, build_tmdb_cast

        class Library:
            calls = []

            def get_json(self, url, params=None, headers=None):
                self.calls.append(url)
                return {"data": [{}]}

        cache, key, library = MemoryCache(), "tmdb-key", Library()
        cache.set(cache_key(f"{TMDB_BASE_URL}/find/tt0182576", {"api_key": key, "external_source": "imdb_id"}), {"tv_results": [{"id": 77}]})
        cache.set(cache_key(f"{TMDB_BASE_URL}/tv/77/aggregate_credits", {"api_key": key, "language": "en-US"}), {"cast": [
            {"roles": [{"character": "Peter", "episode_count": 40}], "total_episode_count": 40},
        ]})
        job = {"media_type": "series", "series_id": "7", "media_id": ""}
        cast = build_tmdb_cast(job, library, self.http, "http://bazarr", "k", key, cache, ids=("", "tt0182576"))
        self.assertEqual(cast.main, (("Peter", 40),))
        self.assertEqual([u for u in library.calls if u.endswith("/api/series")], [])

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
