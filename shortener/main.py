"""shortener: POST /links makes a short code for a URL, GET /l/:code redirects to it. Codes live in state."""

import os
import secrets
import signal
import string
import threading
from datetime import datetime, timezone
from urllib.parse import urlsplit

from iii import register_worker

iii = register_worker(os.environ["III_URL"])
BASE_URL = os.environ.get("BASE_URL", "http://localhost:3111").rstrip("/")
ALPHABET = string.ascii_letters + string.digits
SCOPE = "links"


def reply(status_code, body, headers=None):
    response = {"status_code": status_code, "body": body}
    if headers:
        response["headers"] = headers
    return response


async def call(function_id, payload):
    return await iii.call_async({"function_id": function_id, "payload": payload})


def valid_url(value):
    if not isinstance(value, str) or len(value) > 2048:
        return False
    parts = urlsplit(value)
    return parts.scheme in ("http", "https") and bool(parts.netloc)


async def create(request):
    url = (request.get("body") or {}).get("url")
    if not valid_url(url):
        return reply(400, {"error": 'send {"url": "https://..."}'})
    for _ in range(5):
        code = "".join(secrets.choice(ALPHABET) for _ in range(7))
        if await call("state::get", {"scope": SCOPE, "key": code}) is None:
            break
    else:
        return reply(503, {"error": "no free code, try again"})
    link = {"code": code, "url": url, "hits": 0, "created_at": datetime.now(timezone.utc).isoformat()}
    await call("state::set", {"scope": SCOPE, "key": code, "value": link})
    return reply(201, {**link, "short_url": f"{BASE_URL}/l/{code}"})


async def follow(request):
    code = (request.get("path_params") or {}).get("code", "")
    link = await call("state::get", {"scope": SCOPE, "key": code})
    if not link:
        return reply(404, {"error": "no such link"})
    await call("state::update", {"scope": SCOPE, "key": code, "ops": [{"type": "increment", "path": "hits", "by": 1}]})
    return reply(302, "", {"Location": link["url"], "Cache-Control": "no-store"})


async def info(request):
    code = (request.get("path_params") or {}).get("code", "")
    link = await call("state::get", {"scope": SCOPE, "key": code})
    return reply(200, link) if link else reply(404, {"error": "no such link"})


iii.register_function("shortener::create", create)
iii.register_function("shortener::follow", follow)
iii.register_function("shortener::info", info)

for method, path, target in [
    ("POST", "/links", "shortener::create"),
    ("GET", "/links/:code", "shortener::info"),
    ("GET", "/l/:code", "shortener::follow"),
]:
    iii.observe({"function_id": "http::on-request", "args": {"method": method, "path": path}}, target)

stop = threading.Event()
signal.signal(signal.SIGTERM, lambda *_: stop.set())
signal.signal(signal.SIGINT, lambda *_: stop.set())
print(f"shortener ready, links under {BASE_URL}/l/", flush=True)
stop.wait()
iii.shutdown()
