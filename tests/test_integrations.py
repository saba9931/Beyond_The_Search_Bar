"""Briefs, website onboarding, URL safety and signed webhooks. HTTP and DNS are mocked."""

from __future__ import annotations

import hashlib
import hmac
import json

import httpx
import pytest

from src.insights.briefs import BriefContext, QuestionStat, SitePage, SourceStat, build_brief
from src.integrations import webhooks
from src.integrations.http import UnsafeURLError, check_url, safe_request
from src.integrations.site import SiteReadInput, extract, read_site, sitemap_urls

PUBLIC = lambda host: ["93.184.216.34"]  # noqa: E731  a public address for every host
PRIVATE = lambda host: ["10.0.0.5"]  # noqa: E731


# ---------------------------------------------------------------- briefs


def ctx(**kw) -> BriefContext:
    base = dict(
        opportunity_id="o1", run_id="r1", target="Sephora India", gap_type="not_mentioned",
        category="sunscreen", competitor="Nykaa", title="Not named for sunscreen questions",
        questions=[QuestionStat(prompt_id="p1", text="Best sunscreen for oily skin in India",
                                intent="recommendation", answers=3, target_named=0)],
        sources_when_missing=[
            SourceStat(url="https://nykaa.com/s", domain="nykaa.com", owner_brand="Nykaa",
                       citations=4),
            SourceStat(url="https://reddit.com/x", domain="reddit.com", citations=2)],
        own_sources=[],
    )  # fmt: skip
    base.update(kw)
    return BriefContext(**base)


def test_brief_creates_a_page_when_the_site_has_none():
    b = build_brief(ctx())
    assert b.action == "create" and b.page is None
    assert b.sources_ai_trusts[0].domain == "nykaa.com"
    assert any("shortlist" in m for m in b.must_cover)  # recommendation coverage
    assert any("No site pages" in n for n in b.notes)
    assert "1 competitor page" in b.summary


def test_brief_strengthens_the_best_matching_approved_page():
    pages = [
        SitePage(url="https://sephora.in/sunscreen", title="Sunscreen for oily skin",
                 body_text="sunscreen oily skin spf", status="approved"),
        SitePage(url="https://sephora.in/sunscreen-old", title="Sunscreen oily skin",
                 body_text="sunscreen oily skin spf", status="pending"),
        SitePage(url="https://sephora.in/lipstick", title="Lipstick", body_text="lipstick",
                 status="approved"),
    ]  # fmt: skip
    b = build_brief(ctx(site_pages=pages))
    assert b.action == "strengthen" and b.page.url == "https://sephora.in/sunscreen"


def test_brief_ignores_rejected_pages_and_notes_missing_citations():
    pages = [SitePage(url="https://sephora.in/sunscreen", title="Sunscreen oily skin",
                      body_text="sunscreen oily skin", status="rejected")]  # fmt: skip
    b = build_brief(ctx(site_pages=pages, sources_when_missing=[]))
    assert b.action == "create" and any("no citations" in n for n in b.notes)


# ---------------------------------------------------------------- URL safety


@pytest.mark.parametrize("url", ["ftp://x.com", "file:///etc/passwd", "https://u:p@x.com",
                                 "javascript:alert(1)"])  # fmt: skip
def test_check_url_rejects_bad_schemes_and_credentials(url):
    with pytest.raises(UnsafeURLError):
        check_url(url, PUBLIC)


@pytest.mark.parametrize("ip", ["127.0.0.1", "10.1.2.3", "169.254.169.254", "192.168.1.1",
                                "::1", "fd00::1"])  # fmt: skip
def test_check_url_blocks_private_addresses(ip):
    with pytest.raises(UnsafeURLError):
        check_url("https://evil.example", lambda h: [ip])


def test_check_url_reports_unknown_hosts():
    def fail(host):
        raise OSError("no such host")

    with pytest.raises(UnsafeURLError, match="Cannot find"):
        check_url("https://nope.example", fail)


def test_redirect_to_private_address_is_refused():
    def handler(req: httpx.Request) -> httpx.Response:
        return httpx.Response(302, headers={"location": "http://internal.local/admin"})

    resolve = lambda h: ["10.0.0.1"] if h == "internal.local" else ["93.184.216.34"]  # noqa: E731
    with httpx.Client(transport=httpx.MockTransport(handler)) as c, pytest.raises(UnsafeURLError):
        safe_request("GET", "https://shop.example/", c, resolve)


def test_gzip_responses_are_decoded_once():
    import gzip

    zipped = gzip.compress(b"<p>hello</p>")
    gz = {"content-encoding": "gzip"}
    t = httpx.MockTransport(lambda r: httpx.Response(200, content=zipped, headers=gz))
    with httpx.Client(transport=t) as c:
        assert safe_request("GET", "https://shop.example/", c, PUBLIC).text == "<p>hello</p>"


def test_body_is_capped():
    big = httpx.MockTransport(lambda r: httpx.Response(200, content=b"x" * 2000))
    with httpx.Client(transport=big) as c, pytest.raises(ValueError, match="larger"):
        safe_request("GET", "https://shop.example/", c, PUBLIC, max_bytes=1000)


# ---------------------------------------------------------------- site reader

BODY = "<p>" + "Genuine products, delivered across India in 2-5 days. " * 10 + "</p>"
PAGES = {
    "/robots.txt": "User-agent: *\nDisallow: /private\nSitemap: https://shop.example/sm.xml",
    "/sm.xml": """<sitemapindex xmlns="x"><sitemap><loc>https://shop.example/pages.xml</loc>
                 </sitemap></sitemapindex>""",
    "/pages.xml": """<urlset xmlns="x">
        <url><loc>https://shop.example/faq</loc></url>
        <url><loc>https://shop.example/private/secret</loc></url>
        <url><loc>https://shop.example/cart</loc></url>
        <url><loc>https://other.example/faq</loc></url>
        <url><loc>https://shop.example/tiny</loc></url></urlset>""",
    "/faq": f"<html><title>FAQ</title><nav>menu</nav><script>x()</script>{BODY}</html>",
    "/tiny": "<html><p>hi</p></html>",
}


def site_client() -> httpx.Client:
    def handler(req: httpx.Request) -> httpx.Response:
        body = PAGES.get(req.url.path)
        if body is None:
            return httpx.Response(404, text="not found")
        return httpx.Response(200, text=body, headers={"content-type": "text/html"})

    return httpx.Client(transport=httpx.MockTransport(handler))


def test_extract_drops_scripts_and_navigation():
    title, text, links = extract('<title> Hi </title><nav>menu</nav><script>bad()</script>'
                                 '<p>Hello <a href="/x">there</a></p>')  # fmt: skip
    assert title == "Hi" and "bad" not in text and "menu" not in text and links == ["/x"]


def test_sitemap_index_and_bad_xml():
    assert sitemap_urls("<sitemapindex><sitemap><loc>a</loc></sitemap></sitemapindex>") == (
        [],
        ["a"],
    )
    assert sitemap_urls("not xml") == ([], [])


def test_read_site_follows_sitemaps_and_respects_robots():
    with site_client() as c:
        out = read_site(SiteReadInput(base_url="shop.example"), c, PUBLIC)
    assert [p.url for p in out.pages] == ["https://shop.example/faq"]
    page = out.pages[0]
    assert page.title == "FAQ" and "menu" not in page.body_text
    assert page.sha256 == hashlib.sha256(page.body_text.encode()).hexdigest()
    assert out.skipped["blocked by robots.txt"] == 1
    assert out.skipped["not a content page"] == 1
    assert out.skipped["too little text"] == 1


def test_read_site_falls_back_to_home_page_links():
    def handler(req):
        if req.url.path == "/":
            return httpx.Response(200, text='<a href="/help">h</a>',
                                  headers={"content-type": "text/html"})  # fmt: skip
        if req.url.path == "/help":
            return httpx.Response(200, text=BODY, headers={"content-type": "text/html"})
        return httpx.Response(404)

    with httpx.Client(transport=httpx.MockTransport(handler)) as c:
        out = read_site(SiteReadInput(base_url="https://shop.example/"), c, PUBLIC)
    assert [p.url for p in out.pages] == ["https://shop.example/help"]


def test_read_site_refuses_private_hosts():
    with pytest.raises(UnsafeURLError):
        read_site(SiteReadInput(base_url="https://intranet"), site_client(), PRIVATE)


# ---------------------------------------------------------------- webhooks


def test_signature_matches_hmac_sha256():
    sig = webhooks.sign("s3cret", b'{"a":1}')
    assert sig == "sha256=" + hmac.new(b"s3cret", b'{"a":1}', hashlib.sha256).hexdigest()


def test_deliver_posts_a_signed_body():
    seen = {}

    def handler(req: httpx.Request) -> httpx.Response:
        seen["body"], seen["sig"] = req.content, req.headers["x-btsb-signature"]
        seen["event"] = req.headers["x-btsb-event"]
        return httpx.Response(204)

    payload = webhooks.envelope("insights.ready", "ws-1", {"run_id": "r1"})
    with httpx.Client(transport=httpx.MockTransport(handler)) as c:
        status, err = webhooks.deliver("https://hooks.example/in", "k", "insights.ready",
                                       payload, c, PUBLIC)  # fmt: skip
    assert (status, err) == (204, None) and seen["event"] == "insights.ready"
    assert seen["sig"] == webhooks.sign("k", seen["body"])
    assert json.loads(seen["body"])["data"] == {"run_id": "r1"}


def test_deliver_never_raises():
    def handler(req):
        raise httpx.ConnectError("down")

    with httpx.Client(transport=httpx.MockTransport(handler)) as c:
        status, err = webhooks.deliver("https://hooks.example", "k", "e", {}, c, PUBLIC)
    assert status is None and "ConnectError" in err
    status, err = webhooks.deliver("https://localhost", "k", "e", {}, None, lambda h: ["127.0.0.1"])
    assert status is None and "UnsafeURLError" in err


def test_deliver_reports_http_errors():
    with httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(500))) as c:
        assert webhooks.deliver("https://h.example", "k", "e", {}, c, PUBLIC) == (500, "HTTP 500")


class FakeConn:
    def __init__(self, rows=None):
        self.rows, self.sql = rows or [], []

    def execute(self, sql, params=None):
        self.sql.append((sql, params))
        rows = self.rows

        class Cur:
            def fetchall(self):
                return rows

            def fetchone(self):
                return ("wh-1",)

        return Cur()

    def commit(self):
        pass


def test_create_requires_https_and_known_events():
    inp = webhooks.WebhookInput(name="crm", url="http://h.example/x", events=["insights.ready"])
    with pytest.raises(ValueError, match="https"):
        webhooks.create(FakeConn(), inp, "me", PUBLIC)
    bad = webhooks.WebhookInput(name="crm", url="https://h.example/x", events=["nope"])
    with pytest.raises(ValueError, match="Unknown"):
        webhooks.create(FakeConn(), bad, "me", PUBLIC)
    ok = webhooks.WebhookInput(name="crm", url="https://h.example/x", events=["gap.found"])
    out = webhooks.create(FakeConn(), ok, "me", PUBLIC)
    assert out["webhook_id"] == "wh-1" and len(out["secret"]) > 30


def test_dispatch_records_every_delivery():
    conn = FakeConn(rows=[("w1", "https://a.example", "k1"), ("w2", "https://b.example", "k2")])
    ok = httpx.MockTransport(lambda r: httpx.Response(200 if r.url.host == "a.example" else 500))
    with httpx.Client(transport=ok) as c:
        sent = webhooks.dispatch(conn, "gap.found", {"x": 1}, "ws", client=c, resolve=PUBLIC)
    assert sent == 1
    assert sum("INSERT INTO webhook_deliveries" in s for s, _ in conn.sql) == 2
