"""HTTP routes of "Review first, then translate" (FR-23.5, docs/API.md). Pure routing, like ``catalog_api``."""
from __future__ import annotations

import re
from typing import Any, Callable, Union

from fastapi import APIRouter

from ..services.prepare import PrepareService
from . import schemas
from .answers import common as shared
from .answers import prepare as ans
from .common import add_table_routes, query

Query = dict[str, list[str]]
Handler = Callable[[PrepareService, re.Match[str], Query, dict[str, Any]], Any]


def _lang(query: Query, body: dict[str, Any]) -> str:
    lang = (query.get("lang") or [""])[0] or str(body.get("lang") or "")
    if not lang:
        raise ValueError("lang is required")
    return lang


ROUTES: list[tuple[str, str, Handler]] = [
    ("POST", r"/api/prepare", lambda s, m, q, b: s.request(b)),
    ("GET", r"/api/units/(\d+)/prepare", lambda s, m, q, b: s.view(int(m[1]), _lang(q, b))),
    ("PUT", r"/api/units/(\d+)/prepare", lambda s, m, q, b: s.set_step(int(m[1]), _lang(q, b), str(b.get("step") or ""))),
    ("DELETE", r"/api/units/(\d+)/prepare", lambda s, m, q, b: s.dismiss(int(m[1]), _lang(q, b))),
    ("POST", r"/api/units/(\d+)/prepare/address", lambda s, m, q, b: s.set_address(int(m[1]), b)),
]

_COMPILED = [(method, re.compile(rf"^{pattern}/?$"), handler) for method, pattern, handler in ROUTES]

BODIES = {("POST", r"/api/prepare"): schemas.SelectionBody}

ANSWERS = {
    ("POST", r"/api/prepare"): Union[ans.PrepareStarted, ans.PrepareEstimate],
    ("GET", r"/api/units/(\d+)/prepare"): ans.PrepareView,
    ("PUT", r"/api/units/(\d+)/prepare"): ans.PrepareView,
    ("DELETE", r"/api/units/(\d+)/prepare"): shared.OkAnswer,
    ("POST", r"/api/units/(\d+)/prepare/address"): ans.PrepareView,
}

QUERIES = {
    ("GET", r"/api/units/(\d+)/prepare"): [query("lang", required=True)],
    ("DELETE", r"/api/units/(\d+)/prepare"): [query("lang", required=True)],
}


def register(router: APIRouter) -> None:
    add_table_routes(
        router, ROUTES, "prepare", lambda ctx, service, method, path, query, body: handle(service, method, path, query, body),
        BODIES, ANSWERS, QUERIES,
    )


def handle(
    service: PrepareService, method: str, path: str, query: Query, body: dict[str, Any] | None = None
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
