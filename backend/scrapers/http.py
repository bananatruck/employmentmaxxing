"""
The one way this project talks to other people's servers.

Before the first request to a host it reads robots.txt and keeps to it. Requests
to one host go one at a time, at least a second apart, or as far apart as the
host asks. A busy server is waited for, not hammered.
"""

import asyncio
import threading
import time
from urllib.robotparser import RobotFileParser

import httpx

USER_AGENT = "employmentmaxxing/3.0 (+https://github.com/bananatruck/employmentmaxxing)"
MIN_DELAY_SECONDS = 1.0
MAX_RETRIES = 3
MAX_WAIT_SECONDS = 120.0


class RobotsDisallowed(httpx.RequestError):
    """The host's robots.txt asks programs not to fetch this."""


class _Host:
    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.robots: RobotFileParser | None = None
        self.delay = MIN_DELAY_SECONDS
        self.next_at = 0.0


class PoliteTransport(httpx.BaseTransport):
    def __init__(self, inner: httpx.BaseTransport | None = None, sleep=time.sleep, clock=time.monotonic):
        self._inner = inner or httpx.HTTPTransport(retries=1)
        self._sleep, self._clock = sleep, clock
        self._hosts: dict[str, _Host] = {}
        self._hosts_lock = threading.Lock()

    def handle_request(self, request: httpx.Request) -> httpx.Response:
        with self._hosts_lock:
            host = self._hosts.setdefault(request.url.netloc.decode(), _Host())
        with host.lock:
            if host.robots is None:
                self._read_robots(host, request)
            if not host.robots.can_fetch(USER_AGENT, str(request.url)):
                raise RobotsDisallowed(f"robots.txt disallows {request.url}", request=request)
            return self._send(host, request)

    def _read_robots(self, host: _Host, request: httpx.Request) -> None:
        rules = RobotFileParser()
        ask = httpx.Request("GET", request.url.copy_with(raw_path=b"/robots.txt"), headers={"User-Agent": USER_AGENT})
        answer = self._inner.handle_request(ask)
        answer.read()
        if answer.status_code >= 500:
            rules.disallow_all = True  # RFC 9309: assume no while the file cannot be read
        elif answer.status_code != 200:
            rules.allow_all = True
        else:
            rules.parse(answer.text.splitlines())
        host.robots = rules
        host.delay = max(MIN_DELAY_SECONDS, float(rules.crawl_delay(USER_AGENT) or 0))

    def _send(self, host: _Host, request: httpx.Request) -> httpx.Response:
        request.headers["User-Agent"] = USER_AGENT
        for attempt in range(MAX_RETRIES + 1):
            self._sleep(max(0.0, host.next_at - self._clock()))
            response = self._inner.handle_request(request)
            host.next_at = self._clock() + host.delay
            if response.status_code != 429 and response.status_code < 500 or attempt == MAX_RETRIES:
                return response
            response.close()
            asked = response.headers.get("Retry-After", "")
            wait = float(asked) if asked.isdigit() else 2.0 ** (attempt + 1)
            if wait > MAX_WAIT_SECONDS:
                return response
            host.next_at = max(host.next_at, self._clock() + wait)
        raise AssertionError("unreachable")


class AsyncPoliteTransport(httpx.AsyncBaseTransport):
    """The same rules for async callers. The waiting happens in a thread."""

    def __init__(self, polite: PoliteTransport):
        self._polite = polite

    async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
        await request.aread()

        def fetch() -> httpx.Response:
            plain = httpx.Request(request.method, request.url, headers=request.headers, content=request.content)
            plain.extensions = request.extensions
            response = self._polite.handle_request(plain)
            body = b"".join(response.stream)
            response.close()
            return httpx.Response(response.status_code, headers=response.headers, stream=httpx.ByteStream(body))

        return await asyncio.to_thread(fetch)


# One set of per-host clocks for the whole process, whoever is asking.
_shared = PoliteTransport()
client = httpx.Client(transport=_shared, timeout=20.0, follow_redirects=True)


def async_client() -> httpx.AsyncClient:
    return httpx.AsyncClient(transport=AsyncPoliteTransport(_shared), timeout=20.0, follow_redirects=True)
