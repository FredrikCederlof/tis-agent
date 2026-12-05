"""Tests for portal login form parsing and TIS Times crawl failures."""

from datetime import datetime
from zoneinfo import ZoneInfo

import pytest

from tis_agent.portal_sync import (
    PortalFetchError,
    _is_login_page,
    build_login_payload,
    crawl_portal_section,
)

START = "https://portal.tokyois.com/tis-times/"
ARTICLE = "https://portal.tokyois.com/tis-times/bake-sale/"

SAMPLE_LOGIN_HTML = """
<form method="post" action="">
  <input name="username-38" id="username-38" value="" />
  <input name="user_password-38" id="user_password-38" value="" />
  <input type="hidden" name="form_id" value="38" />
  <input type="hidden" name="redirect_to" value="https://portal.tokyois.com/tis-times/" />
  <input type="hidden" name="_wpnonce" value="abc123" />
</form>
<div class="um um-login um-38"></div>
"""


def test_is_login_page() -> None:
    assert _is_login_page(SAMPLE_LOGIN_HTML)
    assert not _is_login_page("<html><body>TIS Times article</body></html>")


def test_build_login_payload() -> None:
    payload = build_login_payload(SAMPLE_LOGIN_HTML, "parent@example.com", "secret")
    assert payload["username-38"] == "parent@example.com"
    assert payload["user_password-38"] == "secret"
    assert payload["form_id"] == "38"
    assert payload["redirect_to"] == "https://portal.tokyois.com/tis-times/"
    assert payload["_wpnonce"] == "abc123"


class _Response:
    def __init__(self, text: str, *, url: str) -> None:
        self.text = text
        self.url = url
        self.status_code = 200

    def raise_for_status(self) -> None:
        return None


class _Client:
    def __init__(self, pages: dict[str, _Response | Exception]) -> None:
        self.pages = pages

    def get(self, url: str) -> _Response:
        item = self.pages[url]
        if isinstance(item, Exception):
            raise item
        return item


def _article_html() -> str:
    today = datetime.now(ZoneInfo("Asia/Tokyo")).replace(microsecond=0).isoformat()
    return (
        "<html><body>"
        f'<time datetime="{today}">today</time>'
        "<p>Bake sale is Friday in the gym.</p>"
        f'<a href="{ARTICLE}">bake sale</a>'
        "</body></html>"
    )


def test_crawl_raises_when_no_page_loads() -> None:
    client = _Client({START: TimeoutError("portal timed out")})
    with pytest.raises(PortalFetchError):
        crawl_portal_section(
            client,  # type: ignore[arg-type]
            START,
            path_prefix="https://portal.tokyois.com/tis-times",
        )


def test_crawl_keeps_loaded_pages_when_a_later_fetch_fails() -> None:
    client = _Client(
        {
            START: _Response(_article_html(), url=START),
            ARTICLE: TimeoutError("article timed out"),
        }
    )
    text, pages = crawl_portal_section(
        client,  # type: ignore[arg-type]
        START,
        path_prefix="https://portal.tokyois.com/tis-times",
    )
    assert "Bake sale is Friday" in text
    assert "No recent articles" not in text
    assert pages == 1


def test_crawl_reports_empty_window_after_a_successful_fetch() -> None:
    old = (
        "<html><body>"
        '<time datetime="2020-01-01T00:00:00+09:00">old</time>'
        "<p>Archived story from years ago.</p>"
        "</body></html>"
    )
    client = _Client({START: _Response(old, url=START)})
    text, pages = crawl_portal_section(
        client,  # type: ignore[arg-type]
        START,
        path_prefix="https://portal.tokyois.com/tis-times",
    )
    assert "No recent articles were found" in text
    assert pages == 1
