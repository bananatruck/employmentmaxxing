"""The project's website in site/: what it promises has to stay true."""

import json
import re
import struct
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit

SITE = Path(__file__).resolve().parents[2] / "site"
BASE = "https://bananatruck.github.io/employmentmaxxing/"
PAGES = ["index.html", "privacy.html"]


class Tags(HTMLParser):
    def __init__(self, path: Path):
        super().__init__()
        self.tags: list[tuple[str, dict]] = []
        self.feed(path.read_text(encoding="utf-8"))

    def handle_starttag(self, tag, attrs):
        self.tags.append((tag, {key: value or "" for key, value in attrs}))


def tags(page: str) -> list[tuple[str, dict]]:
    return Tags(SITE / page).tags


def text(pattern: str) -> str:
    return "\n".join(path.read_text(encoding="utf-8") for path in SITE.glob(pattern))


def loaded() -> list[str]:
    """Every address the browser fetches on its own. Links a visitor clicks are not in it."""
    urls = []
    for page in PAGES:
        for tag, attrs in tags(page):
            if tag == "link" and attrs.get("rel") != "canonical":
                urls.append(attrs["href"])
            elif tag != "a":
                urls += [attrs[key] for key in ("src", "srcset", "poster", "data", "action") if key in attrs]
    urls += re.findall(r"url\(\s*['\"]?([^'\")]+)", text("*.css"))
    urls += re.findall(r"@import\s+['\"]([^'\"]+)", text("*.css"))
    urls += re.findall(r"fetch\(\s*['\"]([^'\"]+)", text("*.js"))
    return urls


def test_nothing_is_loaded_from_another_host():
    assert loaded()
    assert [url for url in loaded() if urlsplit(url).scheme or url.startswith("//")] == []
    assert not re.search(r"XMLHttpRequest|sendBeacon|WebSocket|EventSource|\bimport\(", text("*.js"))


def test_local_files_exist():
    links = [attrs["href"] for page in PAGES for tag, attrs in tags(page) if tag == "a" and "href" in attrs]
    local = [url for url in links + loaded() if not urlsplit(url).scheme and not url.startswith("#")]
    missing = [url for url in local if not (SITE / (url.split("#")[0].removeprefix("./") or "index.html")).is_file()]
    assert "jobs.json" in local
    assert missing == []


def test_anchors_point_at_something():
    for page in PAGES:
        ids = {attrs["id"] for _, attrs in tags(page) if "id" in attrs}
        wanted = {attrs["href"][1:] for _, attrs in tags(page) if attrs.get("href", "").startswith("#")}
        assert wanted <= ids, page


def test_social_card_is_1200_by_630():
    header = (SITE / "og.png").read_bytes()[:24]
    assert header.startswith(b"\x89PNG")
    assert struct.unpack(">II", header[16:24]) == (1200, 630)
    metas = {attrs.get("property") or attrs.get("name"): attrs.get("content") for t, attrs in tags("index.html") if t == "meta"}
    assert metas["og:image"] == BASE + "og.png"
    assert metas["og:url"] == BASE
    assert metas["twitter:card"] == "summary_large_image"
    assert metas["description"]


def test_sitemap_and_canonical_agree():
    canonical = [attrs["href"] for page in PAGES for tag, attrs in tags(page) if attrs.get("rel") == "canonical"]
    assert canonical == [BASE, BASE + "privacy.html"]
    assert re.findall(r"<loc>(.*?)</loc>", (SITE / "sitemap.xml").read_text()) == canonical


def test_structured_data_parses_and_invents_no_ratings():
    page = (SITE / "index.html").read_text(encoding="utf-8")
    data = json.loads(re.search(r'<script type="application/ld\+json">(.*?)</script>', page, re.S).group(1))
    assert data["@type"] == "SoftwareApplication" and data["url"] == BASE
    assert not {"aggregateRating", "review"} & set(data)


def test_every_job_links_to_a_web_page():
    data = json.loads((SITE / "jobs.json").read_text(encoding="utf-8"))
    assert data["generated_at"] and data["jobs"]
    assert [j["url"] for j in data["jobs"] if urlsplit(j["url"]).scheme not in ("http", "https")] == []


def test_no_cookies_or_browser_storage():
    code = text("*.js") + text("*.html").replace("cookies", "")
    assert not re.search(r"document\.cookie|localStorage|sessionStorage|indexedDB|\bcaches\.|serviceWorker|http-equiv=\"set-cookie", code, re.I)


def test_file_values_are_never_written_as_markup():
    assert not re.search(r"innerHTML|outerHTML|insertAdjacentHTML|document\.write|\beval\(", text("*.js"))


def test_no_listed_job_has_a_senior_title():
    from utils.intake import is_senior_role

    jobs = json.loads((SITE / "jobs.json").read_text(encoding="utf-8"))["jobs"]
    assert [job["title"] for job in jobs if is_senior_role(job["title"])] == []
