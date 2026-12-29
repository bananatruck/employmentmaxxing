"""How the crawler behaves towards other people's servers."""

import httpx
import pytest

from scrapers.http import PoliteTransport, RobotsDisallowed


class Server:
    def __init__(self, robots="", answers=()):
        self.robots, self.answers, self.seen = robots, list(answers), []

    def __call__(self, request):
        self.seen.append(request)
        if request.url.path == "/robots.txt":
            return httpx.Response(200 if self.robots else 404, text=self.robots)
        return self.answers.pop(0) if self.answers else httpx.Response(200, json={})


def client(server, waits):
    clock = [0.0]

    def sleep(seconds):
        waits.append(round(seconds, 2))
        clock[0] += seconds

    transport = PoliteTransport(httpx.MockTransport(server), sleep=sleep, clock=lambda: clock[0])
    return httpx.Client(transport=transport)


def test_a_disallowed_path_is_never_requested():
    server = Server("User-agent: *\nDisallow: /")
    with pytest.raises(RobotsDisallowed):
        client(server, []).get("https://a.example/jobs")
    assert [r.url.path for r in server.seen] == ["/robots.txt"]


def test_no_robots_file_means_allowed_and_it_is_read_once():
    server = Server()
    c = client(server, [])
    c.get("https://a.example/1")
    c.get("https://a.example/2")
    assert [r.url.path for r in server.seen] == ["/robots.txt", "/1", "/2"]


def test_requests_to_one_host_are_a_second_apart():
    waits = []
    c = client(Server(), waits)
    for _ in range(3):
        c.get("https://a.example/jobs")
    assert [w for w in waits if w] == [1.0, 1.0]


def test_a_longer_crawl_delay_is_kept():
    waits = []
    c = client(Server("User-agent: *\nCrawl-delay: 5\nAllow: /"), waits)
    c.get("https://a.example/1")
    c.get("https://a.example/2")
    assert 5.0 in waits


def test_waits_as_long_as_a_busy_server_asks():
    waits = []
    server = Server(answers=[httpx.Response(429, headers={"Retry-After": "30"}), httpx.Response(200)])
    assert client(server, waits).get("https://a.example/jobs").status_code == 200
    assert 30.0 in waits


def test_says_who_it_is():
    server = Server()
    client(server, []).get("https://a.example/jobs")
    assert all("github.com/bananatruck/employmentmaxxing" in r.headers["user-agent"] for r in server.seen)
