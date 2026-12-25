from __future__ import annotations

import json
import logging
import socket
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any


class MemoryCache:
    def __init__(self) -> None:
        self.data: dict[str, Any] = {}

    def get(self, key: str) -> Any:
        return self.data.get(key)

    def set(self, key: str, value: Any) -> None:
        self.data[key] = value

    def save(self) -> None:
        return


class JsonFileCache(MemoryCache):
    def __init__(self, path: str) -> None:
        super().__init__()
        self.path = Path(path)
        if self.path.exists():
            try:
                self.data = json.loads(self.path.read_text(encoding="utf-8"))
            except Exception:
                logging.warning("Ignoring unreadable cache file: %s", self.path)
                self.data = {}

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(f"{self.path.suffix}.tmp")
        tmp.write_text(json.dumps(self.data, ensure_ascii=False, indent=2), encoding="utf-8")
        tmp.replace(self.path)


def describe_http_error(exc: BaseException, service: str = "the service") -> str:
    """A sentence for the console instead of the raw ``<urlopen error [Errno -3] ...>``.

    Never includes the request URL, which can carry an API key in its query string.
    """
    if isinstance(exc, urllib.error.HTTPError):
        if exc.code in (401, 403):
            return f"{service} rejected the API key (HTTP {exc.code})."
        if exc.code == 404:
            return f"{service} answered 404. Check the address in Settings: it should be the base URL, without /api."
        return f"{service} answered with HTTP {exc.code}."
    reason = exc.reason if isinstance(exc, urllib.error.URLError) else exc
    if isinstance(reason, socket.gaierror):
        return (f"Cannot find {service} on the network (name lookup failed). Check the address in Settings "
                "and that this container can reach it by that name.")
    if isinstance(reason, (TimeoutError, socket.timeout)):
        return f"{service} did not answer in time."
    if isinstance(reason, ConnectionRefusedError):
        return f"{service} refused the connection. Is it running, and is the port in the address right?"
    if isinstance(reason, OSError):
        return f"Cannot reach {service} ({reason.strerror or type(reason).__name__})."
    if isinstance(exc, ValueError):
        return f"The address of {service} is not valid."
    return f"Could not check {service} ({type(exc).__name__})."


class HTTPClient:
    def __init__(self, timeout: int = 20) -> None:
        self.timeout = timeout

    def get_json(self, url: str, params: dict[str, Any] | None = None, headers: dict[str, str] | None = None) -> Any:
        return self.request_json("GET", url, params=params, headers=headers)

    def get_bytes(self, url: str, limit: int) -> bytes:
        """The body of a GET, at most ``limit`` bytes; a longer one is a ``ValueError``."""
        with urllib.request.urlopen(urllib.request.Request(url), timeout=self.timeout) as response:
            payload = response.read(limit + 1)
        if len(payload) > limit:
            raise ValueError("the answer is too large")
        return payload

    def request_json(
        self,
        method: str,
        url: str,
        params: dict[str, Any] | None = None,
        headers: dict[str, str] | None = None,
        timeout: float | None = None,
        json_body: Any = None,
    ) -> Any:
        if params:
            url = f"{url}?{urllib.parse.urlencode(params)}"
        data, headers = None, dict(headers or {})
        if json_body is not None:
            data = json.dumps(json_body).encode("utf-8")
            headers.setdefault("Content-Type", "application/json")
        request = urllib.request.Request(url, data=data, headers=headers, method=method)
        with urllib.request.urlopen(request, timeout=timeout or self.timeout) as response:
            payload = response.read()
        if not payload:
            return {}
        return json.loads(payload.decode("utf-8"))


def cache_key(url: str, params: dict[str, Any]) -> str:
    """The key a GET is remembered under (the URL and its query, never the headers)."""
    return json.dumps([url, sorted(params.items())], ensure_ascii=True)


def cached_get_json(
    cache: MemoryCache,
    client: HTTPClient,
    url: str,
    params: dict[str, Any],
    headers: dict[str, str] | None = None,
) -> Any:
    key = cache_key(url, params)
    cached = cache.get(key)
    if cached is not None:
        return cached
    value = client.get_json(url, params=params, headers=headers)
    cache.set(key, value)
    cache.save()
    return value


def first_data(response: Any) -> dict[str, Any]:
    data = response.get("data") if isinstance(response, dict) else None
    if isinstance(data, list) and data:
        return data[0]
    return {}


class HTTPTransport:
    """Small transport interface consumed by integration adapters."""
    def __init__(self, client: HTTPClient) -> None:
        self.client = client
    def get_json(self, url: str, **kwargs: Any) -> Any:
        return self.client.get_json(url, **kwargs)
    def request_json(self, method: str, url: str, **kwargs: Any) -> Any:
        return self.client.request_json(method, url, **kwargs)
