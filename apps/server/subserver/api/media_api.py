"""HTTP routes for the review media of an episode (FR-23.3, ADR-20, docs/API.md).

The files are served from the cache with ``Range`` (a browser's player asks for pieces of the video), behind the same sign-in
as every ``/api`` route, and a ``<video>`` element sends the session cookie by itself. No path of the request reaches the
disk: a route names one of the files of the episode's folder, or a number.
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Request
from starlette.responses import FileResponse, Response

from ..domain import media
from .answers import library as ans
from .common import blocking, ctx_of, error_response, file_answer, json_response, parameters_of, query, query_of
from .schemas import RequestObject

CACHE = {"Cache-Control": "private, max-age=3600"}
BASE = "/api/units/{unit_id:int}/media"


def _unit(ctx: dict[str, Any], unit_id: int) -> tuple[Any, Any]:
    """The service and the episode, or ``(None, None)`` when either is not there."""
    service = ctx.get("media")
    unit = None if service is None else service.store.get_unit(unit_id)
    return (service, unit) if unit is not None else (None, None)


def _answer(state: Any) -> dict[str, Any]:
    return {"state": state.state, "reason": state.reason, "bytes": state.bytes, "duration": round(state.duration, 1),
            "job_id": state.job_id}


def _state(ctx: dict[str, Any], unit_id: int, ask: bool) -> dict[str, Any] | None:
    service, unit = _unit(ctx, unit_id)
    if service is None:
        return None
    return _answer(service.request(unit) if ask else service.state(unit))


def _path(ctx: dict[str, Any], unit_id: int, *parts: str) -> Any:
    service, unit = _unit(ctx, unit_id)
    return None if service is None else service.file(unit, *parts)


def _face(ctx: dict[str, Any], unit_id: int, label: str, name: str, position: int) -> bytes | None:
    service, unit = _unit(ctx, unit_id)
    if service is None:
        return None
    track = service.store.latest_speaker_track(unit.id)
    return None if track is None else service.store.speaker_face(track.track_id, label, name, position)


def _portrait(ctx: dict[str, Any], unit_id: int, name: str, source: str) -> bytes | None:
    units = ctx.get("units")
    return None if units is None else units.portrait(unit_id, name, source)


def register(router: APIRouter) -> None:
    async def state(request: Request) -> Response:
        answer = await blocking(_state, ctx_of(request), request.path_params["unit_id"], request.method == "POST")
        return error_response("not found", status=404) if answer is None else json_response(answer)

    router.add_api_route(BASE, state, methods=["GET"], response_model=ans.MediaAnswer, openapi_extra=parameters_of(BASE))

    async def ask(request: Request, body: RequestObject | None = None) -> Response:  # no field is read
        return await state(request)

    router.add_api_route(BASE, ask, methods=["POST"], response_model=ans.MediaAnswer, openapi_extra=parameters_of(BASE))

    async def send(request: Request, content_type: str, *parts: str) -> Response:
        path = await blocking(_path, ctx_of(request), request.path_params["unit_id"], *parts)
        if path is None:
            return error_response("not found", status=404)
        return FileResponse(path, media_type=content_type, headers=CACHE)

    async def video(request: Request) -> Response:
        return await send(request, "video/mp4", media.VIDEO_FILE)

    async def peaks(request: Request) -> Response:
        return await send(request, "application/json", media.PEAKS_FILE)

    async def thumb(request: Request) -> Response:
        return await send(request, "image/jpeg", media.THUMBS_DIR, media.thumb_name(request.path_params["n"]))

    for suffix, endpoint, content_type in (
        (f"/{media.VIDEO_FILE}", video, "video/mp4"),
        ("/peaks", peaks, "application/octet-stream"),
        ("/thumb/{n:int}", thumb, "image/jpeg"),
    ):
        router.add_api_route(
            BASE + suffix, endpoint, methods=["GET"], response_class=Response, responses=file_answer(content_type),
            openapi_extra=parameters_of(BASE + suffix),
        )

    async def face(request: Request) -> Response:
        position = (query_of(request).get("n") or ["0"])[0]
        data = await blocking(
            _face, ctx_of(request), request.path_params["unit_id"], request.path_params["label"], request.path_params["name"],
            int(position) if position.isdigit() and len(position) < 3 else 0,
        )
        if data is None:
            return error_response("not found", status=404)
        return Response(data, media_type="image/jpeg", headers=CACHE)

    async def portrait(request: Request) -> Response:
        asked = query_of(request)
        source = (asked.get("source") or ["episode"])[0]
        data = None
        if source in ("episode", "cast"):
            data = await blocking(
                _portrait, ctx_of(request), request.path_params["unit_id"], (asked.get("name") or [""])[0], source,
            )
        if data is None:
            return error_response("not found", status=404)
        return Response(data, media_type="image/jpeg", headers=CACHE)

    # The name is a query parameter: a typed name may hold a "/".
    router.add_api_route(
        BASE + "/portrait", portrait, methods=["GET"], response_class=Response, responses=file_answer("image/jpeg"),
        openapi_extra=parameters_of(BASE + "/portrait", [query("name", "string"), query("source", "string")]),
    )

    template = BASE + "/face/{label}/{name}"
    router.add_api_route(
        template, face, methods=["GET"], response_class=Response, responses=file_answer("image/jpeg"),
        openapi_extra=parameters_of(template, [query("n", "integer")]),
    )
