"""HTTP routes of the Style page: a series' style, genre presets, character cards, the trial of a style and an
episode's own style (docs/API.md). Pure routing, like ``library_api``: ``handle`` maps a request to a ``StyleService``
call and returns ``(status, payload)``, or ``None`` when the path is not one of these routes.
"""
from __future__ import annotations

import re
from typing import Any, Callable, Union

from fastapi import APIRouter

from ..domain.ports import GlossaryVersionConflict
from ..services.style_service import StyleService
from . import schemas
from .answers import style as ans
from .answers.common import StyleImpact
from .common import add_table_routes, query

Query = dict[str, list[str]]
Handler = Callable[[StyleService, re.Match[str], Query, dict[str, Any]], Any]


def _lang(query: Query, body: dict[str, Any]) -> str:
    return (query.get("lang") or [""])[0] or str(body.get("lang") or "") or "vi"


ROUTES: list[tuple[str, str, Handler]] = [
    ("GET", r"/api/series/(\d+)/style", lambda s, m, q, b: s.overview(int(m[1]), _lang(q, b))),
    ("PUT", r"/api/series/(\d+)/style", lambda s, m, q, b: s.save_style(int(m[1]), {**b, "lang": _lang(q, b)})),
    ("GET", r"/api/series/(\d+)/style/suggestions", lambda s, m, q, b: s.suggest(int(m[1]))),
    ("POST", r"/api/series/(\d+)/style/preview", lambda s, m, q, b: s.preview(int(m[1]), {**b, "lang": _lang(q, b)})),
    ("PUT", r"/api/series/(\d+)/cards", lambda s, m, q, b: s.save_card(int(m[1]), {**b, "lang": _lang(q, b)})),
    (
        "POST",
        r"/api/series/(\d+)/cards/delete",
        lambda s, m, q, b: s.delete_card(int(m[1]), str(b.get("name") or ""), _lang(q, b)),
    ),
    # One character, both halves in one transaction (P12b): the Name in the glossary and the Voice in a card.
    ("PUT", r"/api/series/(\d+)/characters", lambda s, m, q, b: s.save_character(int(m[1]), {**b, "lang": _lang(q, b)})),
    ("PUT", r"/api/movies/(\d+)/characters", lambda s, m, q, b: s.save_movie_character(int(m[1]), {**b, "lang": _lang(q, b)})),
    # The Glossary workspace's one Save (P20a, FR-10.6.1): the glossary, the cards written and the cards deleted together.
    ("PUT", r"/api/series/(\d+)/glossary/bulk", lambda s, m, q, b: s.save_bulk(int(m[1]), {**b, "lang": _lang(q, b)})),
    ("PUT", r"/api/movies/(\d+)/glossary/bulk", lambda s, m, q, b: s.save_movie_bulk(int(m[1]), {**b, "lang": _lang(q, b)})),
    ("GET", r"/api/series/(\d+)/glossary/scope", lambda s, m, q, b: s.glossary_scope(int(m[1]), _lang(q, b), (q.get("unit_id") or [""])[0])),
    # A movie has the same pages as a series, by the movie's unit id (P12b). No suggestions: they ask TMDB for a series.
    ("GET", r"/api/movies/(\d+)/style", lambda s, m, q, b: s.movie_overview(int(m[1]), _lang(q, b))),
    ("PUT", r"/api/movies/(\d+)/style", lambda s, m, q, b: s.save_movie_style(int(m[1]), {**b, "lang": _lang(q, b)})),
    ("POST", r"/api/movies/(\d+)/style/preview", lambda s, m, q, b: s.preview_movie(int(m[1]), {**b, "lang": _lang(q, b)})),
    ("PUT", r"/api/movies/(\d+)/cards", lambda s, m, q, b: s.save_movie_card(int(m[1]), {**b, "lang": _lang(q, b)})),
    (
        "POST",
        r"/api/movies/(\d+)/cards/delete",
        lambda s, m, q, b: s.delete_movie_card(int(m[1]), str(b.get("name") or ""), _lang(q, b)),
    ),
    ("GET", r"/api/style/presets",lambda s, m, q, b: s.presets()),
    ("PUT", r"/api/style/presets/([a-z0-9-]+)", lambda s, m, q, b: s.save_preset(m[1], b)),
    ("POST", r"/api/style/presets/([a-z0-9-]+)/clone", lambda s, m, q, b: s.clone_preset(m[1], b)),
    ("POST", r"/api/style/presets/([a-z0-9-]+)/delete", lambda s, m, q, b: s.delete_preset(m[1], b)),
    ("GET", r"/api/units/(\d+)/style", lambda s, m, q, b: s.unit_style(int(m[1]))),
    ("PUT", r"/api/units/(\d+)/style", lambda s, m, q, b: s.save_unit_style(int(m[1]), b)),
]

_COMPILED = [(method, re.compile(rf"^{pattern}/?$"), handler) for method, pattern, handler in ROUTES]


def handles(path: str) -> bool:
    return path.startswith("/api/style/") or path.endswith(("/style", "/style/suggestions", "/style/preview", "/cards", "/cards/delete", "/characters", "/glossary/bulk", "/glossary/scope"))


ANSWERS = {
    ("GET", r"/api/series/(\d+)/style"): ans.StyleOverview,
    ("PUT", r"/api/series/(\d+)/style"): StyleImpact,
    ("GET", r"/api/series/(\d+)/style/suggestions"): ans.StyleSuggestions,
    ("POST", r"/api/series/(\d+)/style/preview"): ans.StylePreview,
    ("PUT", r"/api/series/(\d+)/cards"): ans.CardSaved,
    ("POST", r"/api/series/(\d+)/cards/delete"): ans.CardDeleted,
    ("PUT", r"/api/series/(\d+)/characters"): ans.CharacterSaved,
    ("PUT", r"/api/movies/(\d+)/characters"): ans.CharacterSaved,
    ("PUT", r"/api/series/(\d+)/glossary/bulk"): ans.GlossaryBulkSaved,
    ("PUT", r"/api/movies/(\d+)/glossary/bulk"): ans.GlossaryBulkSaved,
    ("GET", r"/api/series/(\d+)/glossary/scope"): ans.GlossaryScope,
    ("GET", r"/api/movies/(\d+)/style"): ans.StyleOverview,
    ("PUT", r"/api/movies/(\d+)/style"): StyleImpact,
    ("POST", r"/api/movies/(\d+)/style/preview"): ans.StylePreview,
    ("PUT", r"/api/movies/(\d+)/cards"): ans.CardSaved,
    ("POST", r"/api/movies/(\d+)/cards/delete"): ans.CardDeleted,
    ("GET", r"/api/style/presets"): ans.PresetsAnswer,
    ("PUT", r"/api/style/presets/([a-z0-9-]+)"): Union[ans.PresetSaved, ans.PresetImpact],
    ("POST", r"/api/style/presets/([a-z0-9-]+)/clone"): ans.Preset,
    ("POST", r"/api/style/presets/([a-z0-9-]+)/delete"): ans.PresetImpact,
    ("GET", r"/api/units/(\d+)/style"): ans.UnitStyleAnswer,
    ("PUT", r"/api/units/(\d+)/style"): ans.UnitStyleSaved,
}


_LANG = [query("lang")]
QUERIES = {
    ("GET", r"/api/series/(\d+)/style"): _LANG,
    ("PUT", r"/api/series/(\d+)/style"): _LANG,
    ("POST", r"/api/series/(\d+)/style/preview"): _LANG,
    ("PUT", r"/api/series/(\d+)/cards"): _LANG,
    ("POST", r"/api/series/(\d+)/cards/delete"): _LANG,
    ("PUT", r"/api/series/(\d+)/characters"): _LANG,
    ("PUT", r"/api/movies/(\d+)/characters"): _LANG,
    ("PUT", r"/api/series/(\d+)/glossary/bulk"): _LANG,
    ("PUT", r"/api/movies/(\d+)/glossary/bulk"): _LANG,
    ("GET", r"/api/series/(\d+)/glossary/scope"): [query("lang"), query("unit_id", "integer", required=True)],
    ("GET", r"/api/movies/(\d+)/style"): _LANG,
    ("PUT", r"/api/movies/(\d+)/style"): _LANG,
    ("POST", r"/api/movies/(\d+)/style/preview"): _LANG,
    ("PUT", r"/api/movies/(\d+)/cards"): _LANG,
    ("POST", r"/api/movies/(\d+)/cards/delete"): _LANG,
}


BODIES = {
    ("PUT", r"/api/series/(\d+)/glossary/bulk"): schemas.GlossaryBulkBody,
    ("PUT", r"/api/movies/(\d+)/glossary/bulk"): schemas.GlossaryBulkBody,
}


def register(router: APIRouter) -> None:
    add_table_routes(
        router, ROUTES, "style", lambda ctx, service, method, path, query, body: handle(service, method, path, query, body),
        bodies=BODIES, answers=ANSWERS, queries=QUERIES,
    )


def handle(
    service: StyleService, method: str, path: str, query: Query, body: dict[str, Any] | None = None
) -> tuple[int, Any] | None:
    for route_method, pattern, handler in _COMPILED:
        match = pattern.match(path)
        if match and route_method == method:
            try:
                return 200, handler(service, match, query, body or {})
            except GlossaryVersionConflict as exc:  # FR-10.6.2: the draft was made on an older glossary; nothing was written
                return 409, {"error": str(exc), "version": exc.version}
            except LookupError as exc:
                return 404, {"error": str(exc.args[0]) if exc.args else "not found"}
            except ValueError as exc:
                return 400, {"error": str(exc)}
    return None
