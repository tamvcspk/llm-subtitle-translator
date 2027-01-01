"""HTTP routes of the progress of each episode (FR-24, docs/API.md). Pure routing, like ``prepare_api``."""
from __future__ import annotations

import re
from typing import Any, Callable

from fastapi import APIRouter

from ..services.progress import ProgressService
from . import schemas
from .answers import progress as ans
from .common import add_table_routes, query

Query = dict[str, list[str]]
Handler = Callable[[ProgressService, re.Match[str], Query, dict[str, Any]], Any]


def _lang(query: Query, body: dict[str, Any]) -> str:
    lang = (query.get("lang") or [""])[0] or str(body.get("lang") or "")
    if not lang:
        raise ValueError("lang is required")
    return lang


ROUTES: list[tuple[str, str, Handler]] = [
    ("GET", r"/api/progress", lambda s, m, q, b: s.all()),
    ("GET", r"/api/units/(\d+)/progress", lambda s, m, q, b: s.of_unit(int(m[1]), _lang(q, b))),
    ("POST", r"/api/units/(\d+)/stop", lambda s, m, q, b: s.stop(int(m[1]), _lang(q, b))),
]

_COMPILED = [(method, re.compile(rf"^{pattern}/?$"), handler) for method, pattern, handler in ROUTES]

BODIES = {("POST", r"/api/units/(\d+)/stop"): schemas.RequestObject}

ANSWERS = {
    ("GET", r"/api/progress"): ans.ProgressList,
    ("GET", r"/api/units/(\d+)/progress"): ans.UnitProgress,
    ("POST", r"/api/units/(\d+)/stop"): ans.StopRequestAnswer,
}

QUERIES = {("GET", r"/api/units/(\d+)/progress"): [query("lang", required=True)]}


def register(router: APIRouter) -> None:
    add_table_routes(
        router, ROUTES, "progress", lambda ctx, service, method, path, query, body: handle(service, method, path, query, body),
        BODIES, ANSWERS, QUERIES,
    )


def handle(
    service: ProgressService, method: str, path: str, query: Query, body: dict[str, Any] | None = None
) -> tuple[int, Any] | None:
    for route_method, pattern, handler in _COMPILED:
        match = pattern.match(path)
        if match and route_method == method:
            try:
                return 200, handler(service, match, query, body or {})
            except LookupError as exc:
                return 404, {"error": str(exc.args[0]) if exc.args else "not found"}
            except ValueError as exc:
                return 400, {"error": str(exc)}
    return None
