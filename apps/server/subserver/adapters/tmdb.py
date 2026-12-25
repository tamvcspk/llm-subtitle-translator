from __future__ import annotations

import json
import logging
import re
from typing import Any, Callable

from subcore.memory import clean_cast_name

from ..domain.ports import CachedCast, Cast
from ..domain.speakers import CastRef
from .http import HTTPClient, MemoryCache, cache_key, cached_get_json, first_data


TMDB_BASE_URL = "https://api.themoviedb.org/3"
# Where TMDB serves the picture of a person (``profile_path`` of a credit); the speaker engine fetches it itself (ADR-19 point 4).
TMDB_IMAGE_BASE = "https://image.tmdb.org/t/p/w185"
PORTRAIT_MAX_BYTES = 512 * 1024  # a w185 picture is a few tens of KB
PORTRAITS_KEPT = 200


def extract_tmdb_movie_id(path: str) -> str:
    match = re.search(r"\{tmdb-(\d+)\}", path)
    return match.group(1) if match else ""


def tmdb_find_movie_id(imdb_id: str, tmdb: HTTPClient, tmdb_api_key: str, cache: MemoryCache) -> str:
    if not imdb_id:
        return ""
    response = cached_get_json(
        cache,
        tmdb,
        f"{TMDB_BASE_URL}/find/{imdb_id}",
        {"api_key": tmdb_api_key, "external_source": "imdb_id"},
    )
    results = response.get("movie_results", []) if isinstance(response, dict) else []
    return str(results[0].get("id", "")) if results else ""


def _find_tv_id(tvdb_id: str, imdb_id: str, tmdb_api_key: str, fetch: Callable[[str, dict[str, Any]], Any]) -> str:
    """The TMDB id of a series: by its TVDB id, and only when TMDB does not know that, by its IMDb id. The ONE place that says
    in which order and by which request, whether ``fetch`` asks TMDB (a job) or only reads what was asked before (the Scope
    X-ray, FR-10.6.4), so the two cannot find different series."""
    for source, value in (("tvdb_id", tvdb_id), ("imdb_id", imdb_id)):
        if not value:
            continue
        response = fetch(f"{TMDB_BASE_URL}/find/{value}", {"api_key": tmdb_api_key, "external_source": source})
        results = response.get("tv_results", []) if isinstance(response, dict) else []
        if results and isinstance(results[0], dict):
            return str(results[0].get("id", ""))
    return ""


def tmdb_find_tv_id_by(tvdb_id: str, imdb_id: str, tmdb: HTTPClient, tmdb_api_key: str, cache: MemoryCache) -> str:
    return _find_tv_id(tvdb_id, imdb_id, tmdb_api_key, lambda url, params: cached_get_json(cache, tmdb, url, params))


def tmdb_find_tv_id(series: dict[str, Any], tmdb: HTTPClient, tmdb_api_key: str, cache: MemoryCache) -> str:
    return tmdb_find_tv_id_by(str(series.get("tvdbId") or ""), str(series.get("imdbId") or ""), tmdb, tmdb_api_key, cache)


class _OncePerJob:
    """An HTTP client that asks Bazarr once per job: ``description``, ``cast`` and ``genres`` all read the same series and
    episode rows, and a repeat GET inside one job is answered from memory (R19-9). TMDB is cached by ``cached_get_json``
    already. The memory is dropped when the job changes, and a job with no id is never remembered. The key is the URL and
    the query, never the headers, so no API key sits in it."""

    def __init__(self, http: HTTPClient) -> None:
        self.http = http
        self._job = ""
        self._seen: dict[str, Any] = {}

    def bind(self, job: dict[str, Any]) -> None:
        job_id = str(job.get("job_id") or "")
        if job_id != self._job:
            self._job, self._seen = job_id, {}

    def get_json(self, url: str, params: dict[str, Any] | None = None, headers: dict[str, str] | None = None) -> Any:
        if not self._job:
            return self.http.get_json(url, params=params, headers=headers)
        key = json.dumps([url, sorted((params or {}).items())], ensure_ascii=True)
        if key not in self._seen:  # a failed read raises before anything is stored
            self._seen[key] = self.http.get_json(url, params=params, headers=headers)
        return self._seen[key]

    def __getattr__(self, name: str) -> Any:
        return getattr(self.http, name)


class TmdbMetadata:
    """The :class:`~subserver.domain.ports.Metadata` port over TMDB and Bazarr. Reads the live settings on every call,
    so a key saved in the console takes effect without a restart."""

    def __init__(
        self, http: HTTPClient, cache: MemoryCache, settings_source: Callable[[], dict[str, Any]],
        series_ids: Callable[[str], tuple[str, str]] | None = None,
    ) -> None:
        self.http = http
        self.cache = cache
        self._settings = settings_source
        # The (TVDB id, IMDb id) the catalog keeps for a library series id: the same ids the Scope X-ray looks the series up by.
        # Without it (or when it knows nothing) a job reads them from the library's own series row.
        self._series_ids = series_ids
        self._once = _OncePerJob(http)
        self._portraits: dict[str, bytes] = {}  # in memory only: the JSON cache on disk is not for pictures

    def portrait(self, url: str) -> bytes | None:
        """The JPEG at ``url`` when it is a TMDB picture (no other address is ever fetched); ``None`` when it cannot be read."""
        if not url.startswith(TMDB_IMAGE_BASE + "/"):
            return None
        kept = self._portraits.get(url)
        if kept is not None:
            return kept
        try:
            data = self.http.get_bytes(url, PORTRAIT_MAX_BYTES)
        except Exception:  # noqa: BLE001 - a picture is an extra: initials stand in for it
            logging.warning("Could not read a cast picture from TMDB")
            return None
        if not data.startswith(b"\xff\xd8"):
            return None
        if len(self._portraits) >= PORTRAITS_KEPT:
            self._portraits.pop(next(iter(self._portraits)), None)
        self._portraits[url] = data
        return data

    def description(self, job: dict[str, Any]) -> str:
        settings = self._settings()
        self._once.bind(job)
        return build_tmdb_description(
            job,
            bazarr=self._once,
            tmdb=self._once,
            bazarr_url=str(settings.get("bazarr_url") or ""),
            bazarr_api_key=str(settings.get("bazarr_api_key") or ""),
            tmdb_api_key=str(settings.get("tmdb_api_key") or ""),
            cache=self.cache,
        )


    def cast(self, job: dict[str, Any]) -> Cast:
        settings = self._settings()
        self._once.bind(job)
        ids = None
        if self._series_ids is not None and job.get("series_id"):
            try:
                ids = self._series_ids(str(job["series_id"]))
            except Exception:  # noqa: BLE001 - the ids are a shortcut; Bazarr's own row answers when they are not there
                logging.exception("Could not read the series ids of the catalog")
        return build_tmdb_cast(
            job, bazarr=self._once, tmdb=self._once, bazarr_url=str(settings.get("bazarr_url") or ""),
            bazarr_api_key=str(settings.get("bazarr_api_key") or ""), tmdb_api_key=str(settings.get("tmdb_api_key") or ""),
            cache=self.cache, ids=ids,
        )

    def cast_refs(self, job: dict[str, Any]) -> tuple[CastRef, ...]:
        """The people of the episode with a picture each, for the speaker engine to recognise faces by (P21b)."""
        settings = self._settings()
        self._once.bind(job)
        ids = None
        if self._series_ids is not None and job.get("series_id"):
            try:
                ids = self._series_ids(str(job["series_id"]))
            except Exception:  # noqa: BLE001
                logging.exception("Could not read the series ids of the catalog")
        return build_tmdb_cast_refs(
            job, bazarr=self._once, tmdb=self._once, bazarr_url=str(settings.get("bazarr_url") or ""),
            bazarr_api_key=str(settings.get("bazarr_api_key") or ""), tmdb_api_key=str(settings.get("tmdb_api_key") or ""),
            cache=self.cache, ids=ids,
        )

    def cached_cast(self, tvdb_id: str, imdb_id: str, season: int | None, episode: int | None) -> CachedCast:
        return build_cached_tmdb_cast(
            tvdb_id, imdb_id, season, episode, str(self._settings().get("tmdb_api_key") or ""), self.cache,
        )

    def genres(self, job: dict[str, Any]) -> tuple[str, ...]:
        settings = self._settings()
        self._once.bind(job)
        return build_tmdb_genres(
            job, bazarr=self._once, tmdb=self._once, bazarr_url=str(settings.get("bazarr_url") or ""),
            bazarr_api_key=str(settings.get("bazarr_api_key") or ""), tmdb_api_key=str(settings.get("tmdb_api_key") or ""),
            cache=self.cache,
        )


def _characters(entry: dict[str, Any]) -> list[str]:
    """The character names of one cast entry: an aggregate credit has ``roles``, an episode's guest star ``character``."""
    names = [str(r.get("character") or "") for r in entry.get("roles") or [] if isinstance(r, dict)]
    names.append(str(entry.get("character") or ""))
    out: list[str] = []
    for raw in names:
        for part in raw.split("/"):  # "Mom / Lois" is two roles in one string
            name = clean_cast_name(part)
            if name and name not in out:
                out.append(name)
    return out


def _main_cast(credits: Any) -> list[tuple[str, int]]:
    """``(character, episodes)`` of ``/tv/{id}/aggregate_credits``, most episodes first, each character once."""
    ranked: list[tuple[int, int, str]] = []
    for order, entry in enumerate(credits.get("cast", []) if isinstance(credits, dict) else []):
        if not isinstance(entry, dict):
            continue
        episodes = int(entry.get("total_episode_count") or max((int(r.get("episode_count") or 0) for r in entry.get("roles") or [] if isinstance(r, dict)), default=0))
        for name in _characters(entry):
            ranked.append((-episodes, order, name))
    seen: set[str] = set()
    main: list[tuple[str, int]] = []
    for neg, _, name in sorted(ranked):
        if name.casefold() not in seen:
            seen.add(name.casefold())
            main.append((name, -neg))
    return main


def _guest_cast(detail: Any) -> list[str]:
    """The guest roles of ``/tv/{id}/season/{n}/episode/{m}``."""
    guests: list[str] = []
    for entry in detail.get("guest_stars", []) if isinstance(detail, dict) else []:
        if isinstance(entry, dict):
            guests.extend(n for n in _characters(entry) if n not in guests)
    return guests


def build_cached_tmdb_cast(
    tvdb_id: str, imdb_id: str, season: int | None, episode: int | None, tmdb_api_key: str, cache: MemoryCache,
    main_limit: int = 20,
) -> CachedCast:
    """The cast :func:`build_tmdb_cast` got for a series and an episode, read from the cache alone: no Bazarr, no TMDB, no
    network. The series is found by the same two ids in the same order (``_find_tv_id``). It never asks: what a job has not
    fetched yet is missing, and ``state`` says which part (see :class:`CachedCast`). The console's Scope X-ray (FR-10.6.4)
    uses it so opening a page costs no call."""
    if not tmdb_api_key:
        return CachedCast(Cast(), "no_key")
    if not tvdb_id and not imdb_id:
        return CachedCast(Cast(), "no_id")
    tv_id = _find_tv_id(tvdb_id, imdb_id, tmdb_api_key, lambda url, params: cache.get(cache_key(url, params)))
    if not tv_id:
        return CachedCast(Cast(), "not_cached")
    credits = cache.get(cache_key(f"{TMDB_BASE_URL}/tv/{tv_id}/aggregate_credits", {"api_key": tmdb_api_key, "language": "en-US"}))
    if not isinstance(credits, dict):
        return CachedCast(Cast(), "not_cached")
    guests: list[str] = []
    state = "cached"
    if season and episode:
        detail = cache.get(cache_key(
            f"{TMDB_BASE_URL}/tv/{tv_id}/season/{season}/episode/{episode}", {"api_key": tmdb_api_key, "language": "en-US"},
        ))
        guests = _guest_cast(detail)
        if not isinstance(detail, dict):
            state = "partial"
    return CachedCast(Cast(tuple(_main_cast(credits)[:main_limit]), tuple(guests)), state)


def build_tmdb_cast(
    job: dict[str, Any], bazarr: HTTPClient, tmdb: HTTPClient, bazarr_url: str, bazarr_api_key: str, tmdb_api_key: str,
    cache: MemoryCache, main_limit: int = 20, ids: tuple[str, str] | None = None,
) -> Cast:
    """The character names TMDB lists for a series and one of its episodes (P19b, FR-5.9.4): the main cast with the
    number of episodes each is in (``/tv/{id}/aggregate_credits``) and the episode's guest stars. Empty when there is no
    key, no match, or the lookup failed: a cast list only narrows the prompt and is never an error. A movie has none.
    ``ids`` is the ``(TVDB id, IMDb id)`` the catalog keeps for the series (the Scope X-ray looks it up by the same two);
    without a non-empty one, Bazarr's own row of the series is read."""
    if not tmdb_api_key or job.get("media_type") != "series":
        return Cast()
    try:
        headers = {"X-API-KEY": bazarr_api_key}
        if ids is not None and any(ids):
            tv_id = tmdb_find_tv_id_by(ids[0], ids[1], tmdb, tmdb_api_key, cache)
        else:
            series = first_data(bazarr.get_json(
                f"{bazarr_url}/api/series", params={"seriesid[]": str(job.get("series_id", ""))}, headers=headers,
            ))
            tv_id = tmdb_find_tv_id(series, tmdb, tmdb_api_key, cache)
        if not tv_id:
            return Cast()
        credits = cached_get_json(
            cache, tmdb, f"{TMDB_BASE_URL}/tv/{tv_id}/aggregate_credits", {"api_key": tmdb_api_key, "language": "en-US"},
        )
        main = _main_cast(credits)
        episode = first_data(bazarr.get_json(
            f"{bazarr_url}/api/episodes", params={"episodeid[]": str(job.get("media_id", ""))}, headers=headers,
        ))
        guests: list[str] = []
        season, number = int(episode.get("season") or 0), int(episode.get("episode") or 0)
        if season and number:
            detail = cached_get_json(
                cache, tmdb, f"{TMDB_BASE_URL}/tv/{tv_id}/season/{season}/episode/{number}",
                {"api_key": tmdb_api_key, "language": "en-US"},
            )
            guests = _guest_cast(detail)
        return Cast(tuple(main[:main_limit]), tuple(guests))
    except Exception:  # noqa: BLE001
        logging.exception("Could not read the TMDB cast for %s", job.get("series_id") or job.get("video_path"))
        return Cast()


def _refs_of(entries: Any, limit: int | None) -> list[CastRef]:
    """``CastRef`` of the credits of ``entries`` that have a picture: one per character of an actor, the actor with the most
    episodes first, at most ``limit`` actors (None: all)."""
    ranked = []
    for order, entry in enumerate(entries if isinstance(entries, list) else []):
        if not isinstance(entry, dict) or not str(entry.get("profile_path") or "").startswith("/"):
            continue
        episodes = int(entry.get("total_episode_count") or 0)
        ranked.append((-episodes, order, entry))
    refs: list[CastRef] = []
    for _, _, entry in sorted(ranked, key=lambda r: (r[0], r[1]))[:limit]:
        for name in _characters(entry):
            refs.append(CastRef(name, str(entry.get("name") or ""), TMDB_IMAGE_BASE + str(entry["profile_path"])))
    return refs


def build_tmdb_cast_refs(
    job: dict[str, Any], bazarr: HTTPClient, tmdb: HTTPClient, bazarr_url: str, bazarr_api_key: str, tmdb_api_key: str,
    cache: MemoryCache, main_limit: int = 15, ids: tuple[str, str] | None = None,
) -> tuple[CastRef, ...]:
    """The characters of a series' episode with the picture of the actor who plays each (P21b, FR-22.2): the main cast
    (``aggregate_credits``, ``main_limit`` actors with the most episodes) and the guest stars of the episode. The names are the
    ones :func:`build_tmdb_cast` gives. Empty when there is no key, no match or the lookup failed, and for a movie: the speaker
    engine then names no voice and they stay anonymous."""
    if not tmdb_api_key or job.get("media_type") != "series":
        return ()
    try:
        headers = {"X-API-KEY": bazarr_api_key}
        if ids is not None and any(ids):
            tv_id = tmdb_find_tv_id_by(ids[0], ids[1], tmdb, tmdb_api_key, cache)
        else:
            series = first_data(bazarr.get_json(
                f"{bazarr_url}/api/series", params={"seriesid[]": str(job.get("series_id", ""))}, headers=headers,
            ))
            tv_id = tmdb_find_tv_id(series, tmdb, tmdb_api_key, cache)
        if not tv_id:
            return ()
        credits = cached_get_json(
            cache, tmdb, f"{TMDB_BASE_URL}/tv/{tv_id}/aggregate_credits", {"api_key": tmdb_api_key, "language": "en-US"},
        )
        refs = _refs_of(credits.get("cast") if isinstance(credits, dict) else None, main_limit)
        episode = first_data(bazarr.get_json(
            f"{bazarr_url}/api/episodes", params={"episodeid[]": str(job.get("media_id", ""))}, headers=headers,
        ))
        season, number = int(episode.get("season") or 0), int(episode.get("episode") or 0)
        if season and number:
            detail = cached_get_json(
                cache, tmdb, f"{TMDB_BASE_URL}/tv/{tv_id}/season/{season}/episode/{number}",
                {"api_key": tmdb_api_key, "language": "en-US"},
            )
            seen = {(r.name, r.photo_url) for r in refs}
            refs.extend(r for r in _refs_of(detail.get("guest_stars") if isinstance(detail, dict) else None, None) if (r.name, r.photo_url) not in seen)
        return tuple(refs)
    except Exception:  # noqa: BLE001
        logging.exception("Could not read the TMDB cast pictures for %s", job.get("series_id") or job.get("video_path"))
        return ()


def build_tmdb_genres(
    job: dict[str, Any], bazarr: HTTPClient, tmdb: HTTPClient, bazarr_url: str, bazarr_api_key: str, tmdb_api_key: str,
    cache: MemoryCache,
) -> tuple[str, ...]:
    """TMDB's genre names of a series or a movie, to suggest a style preset (FR-18.4). Empty when there is no key, no
    match or the lookup failed: a suggestion is a convenience and never an error."""
    if not tmdb_api_key:
        return ()
    try:
        if job.get("media_type") == "series":
            series = first_data(bazarr.get_json(
                f"{bazarr_url}/api/series", params={"seriesid[]": str(job.get("series_id", ""))},
                headers={"X-API-KEY": bazarr_api_key},
            ))
            tv_id = tmdb_find_tv_id(series, tmdb, tmdb_api_key, cache)
            path = f"/tv/{tv_id}" if tv_id else ""
        else:
            movie_id = extract_tmdb_movie_id(str(job.get("video_path", "")))
            path = f"/movie/{movie_id}" if movie_id else ""
        if not path:
            return ()
        show = cached_get_json(cache, tmdb, f"{TMDB_BASE_URL}{path}", {"api_key": tmdb_api_key, "language": "en-US"})
        return tuple(str(g["name"]) for g in show.get("genres", []) if g.get("name"))
    except Exception:  # noqa: BLE001
        logging.exception("Could not read TMDB genres for %s", job.get("series_id") or job.get("video_path"))
        return ()


def build_tmdb_description(
    job: dict[str, Any],
    bazarr: HTTPClient,
    tmdb: HTTPClient,
    bazarr_url: str,
    bazarr_api_key: str,
    tmdb_api_key: str,
    cache: MemoryCache,
) -> str:
    if not tmdb_api_key:
        return ""
    try:
        if job.get("media_type") == "series":
            return build_series_description(job, bazarr, tmdb, bazarr_url, bazarr_api_key, tmdb_api_key, cache)
        return build_movie_description(job, bazarr, tmdb, bazarr_url, bazarr_api_key, tmdb_api_key, cache)
    except Exception:
        logging.exception("Failed to build TMDB description for %s", job.get("subtitle_path"))
        return ""


def build_movie_description(
    job: dict[str, Any],
    bazarr: HTTPClient,
    tmdb: HTTPClient,
    bazarr_url: str,
    bazarr_api_key: str,
    tmdb_api_key: str,
    cache: MemoryCache,
) -> str:
    movie_id = extract_tmdb_movie_id(str(job.get("video_path", "")))
    if not movie_id and job.get("media_id"):
        movie = first_data(
            bazarr.get_json(
                f"{bazarr_url}/api/movies",
                params={"radarrid[]": str(job["media_id"])},
                headers={"X-API-KEY": bazarr_api_key},
            )
        )
        movie_id = tmdb_find_movie_id(str(movie.get("imdbId") or ""), tmdb, tmdb_api_key, cache)
    if not movie_id:
        return ""

    movie = cached_get_json(
        cache,
        tmdb,
        f"{TMDB_BASE_URL}/movie/{movie_id}",
        {"api_key": tmdb_api_key, "language": "en-US"},
    )
    title = movie.get("title") or movie.get("name") or ""
    year = str(movie.get("release_date") or "")[:4]
    genres = ", ".join(g.get("name", "") for g in movie.get("genres", []) if g.get("name"))
    overview = movie.get("overview") or ""
    return f"Overview: {overview}\n\n{title} - {year}\nGenre(s): {genres}".strip()


def build_series_description(
    job: dict[str, Any],
    bazarr: HTTPClient,
    tmdb: HTTPClient,
    bazarr_url: str,
    bazarr_api_key: str,
    tmdb_api_key: str,
    cache: MemoryCache,
) -> str:
    headers = {"X-API-KEY": bazarr_api_key}
    series = first_data(
        bazarr.get_json(
            f"{bazarr_url}/api/series",
            params={"seriesid[]": str(job.get("series_id", ""))},
            headers=headers,
        )
    )
    episode = first_data(
        bazarr.get_json(
            f"{bazarr_url}/api/episodes",
            params={"episodeid[]": str(job.get("media_id", ""))},
            headers=headers,
        )
    )
    tv_id = tmdb_find_tv_id(series, tmdb, tmdb_api_key, cache)
    if not tv_id:
        return ""

    show = cached_get_json(cache, tmdb, f"{TMDB_BASE_URL}/tv/{tv_id}", {"api_key": tmdb_api_key, "language": "en-US"})
    season = int(episode.get("season") or 0)
    episode_number = int(episode.get("episode") or 0)
    tmdb_episode = cached_get_json(
        cache,
        tmdb,
        f"{TMDB_BASE_URL}/tv/{tv_id}/season/{season}/episode/{episode_number}",
        {"api_key": tmdb_api_key, "language": "en-US"},
    )
    show_title = show.get("name") or series.get("title") or ""
    episode_title = tmdb_episode.get("name") or episode.get("title") or ""
    episode_overview = tmdb_episode.get("overview") or ""
    show_overview = show.get("overview") or series.get("overview") or ""
    return (
        f"Episode Overview: {episode_overview}\n\n"
        f"{show_title} S{season:02d}E{episode_number:02d} - {episode_title}\n"
        f"Show Overview: {show_overview}"
    ).strip()
