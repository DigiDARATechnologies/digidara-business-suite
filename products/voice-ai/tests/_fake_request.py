"""A genuine (but minimal) starlette Request for tests that call
slowapi-decorated route functions directly, bypassing FastAPI's own request
cycle. slowapi's @limiter.limit(...) does an isinstance check on its
`request` argument, so a plain object or MagicMock will not satisfy it --
this constructs a real Request from a synthetic ASGI scope instead."""

from starlette.requests import Request


def fake_request(client_host: str = "127.0.0.1", path: str = "/test") -> Request:
    return Request({
        "type": "http",
        "method": "POST",
        "path": path,
        "query_string": b"",
        "client": (client_host, 12345),
        "headers": [],
    })
