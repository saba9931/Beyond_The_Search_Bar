"""Onboarding: read the brand's own website into reviewable pages.

    read_site(SiteReadInput(base_url=...), client) -> SiteReadOutput   (fetch + extract)
    save_pages(conn, pages) -> int                                       (pending review)

Respects robots.txt, starts from the sitemap (or the home page's links), prefers pages that
answer shoppers' questions (FAQ, delivery, returns, authenticity, categories) and stores the
visible text exactly as fetched. Nothing is used until a person approves the page.
"""

from __future__ import annotations

import hashlib
import logging
import re
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit, urlunsplit
from urllib.robotparser import RobotFileParser

import httpx
import psycopg
from pydantic import BaseModel, Field

from src.integrations.http import USER_AGENT, Resolver, _resolve, check_url, safe_request

logger = logging.getLogger(__name__)

PRIORITY_WORDS = ("faq", "help", "deliver", "shipping", "return", "refund", "authentic",
                  "genuine", "about", "offer", "store", "loyalty", "beauty-pass", "skincare",
                  "makeup", "fragrance", "hair", "sunscreen", "serum", "moistur", "gift",
                  "brand", "category", "guide")  # fmt: skip
SKIP_WORDS = ("login", "signin", "account", "cart", "checkout", "wishlist", "search?", ".pdf",
              ".jpg", ".png", ".zip")  # fmt: skip
MAX_TEXT = 60_000
MIN_TEXT = 200


class SiteReadInput(BaseModel):
    base_url: str
    max_pages: int = Field(default=25, ge=1, le=100)


class FetchedPage(BaseModel):
    url: str
    title: str | None
    body_text: str
    sha256: str
    http_status: int


class SiteReadOutput(BaseModel):
    base_url: str
    candidates: int
    pages: list[FetchedPage]
    skipped: dict[str, int] = Field(default_factory=dict)


class _TextExtractor(HTMLParser):
    """Visible text and <title>; drops scripts, styles, navigation and footers."""

    HIDDEN = {"script", "style", "noscript", "svg", "nav", "footer", "header", "form", "iframe"}
    BLOCK = {"p", "div", "li", "h1", "h2", "h3", "h4", "h5", "h6", "tr", "br", "section",
             "article", "dt", "dd"}  # fmt: skip

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.depth = 0
        self.in_title = False
        self.title: list[str] = []
        self.parts: list[str] = []
        self.links: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in self.HIDDEN:
            self.depth += 1
        elif tag == "title":
            self.in_title = True
        elif tag == "a":
            href = dict(attrs).get("href")
            if href:
                self.links.append(href)
        if tag in self.BLOCK:
            self.parts.append("\n")

    def handle_endtag(self, tag: str) -> None:
        if tag in self.HIDDEN and self.depth:
            self.depth -= 1
        elif tag == "title":
            self.in_title = False

    def handle_data(self, data: str) -> None:
        if self.in_title:
            self.title.append(data)
        elif not self.depth:
            self.parts.append(data)


def extract(html: str) -> tuple[str | None, str, list[str]]:
    p = _TextExtractor()
    p.feed(html)
    text = re.sub(r"[ \t\r\f\v]+", " ", "".join(p.parts))
    text = re.sub(r"\n\s*\n+", "\n\n", text).strip()
    title = re.sub(r"\s+", " ", "".join(p.title)).strip() or None
    return title, text[:MAX_TEXT], p.links


def normalise(url: str) -> str:
    s = urlsplit(url)
    return urlunsplit((s.scheme, s.netloc.lower(), s.path or "/", s.query, ""))


def score(url: str) -> int:
    u = url.lower()
    return sum(w in u for w in PRIORITY_WORDS) * 10 - u.count("/")


def sitemap_urls(xml: str) -> tuple[list[str], list[str]]:
    """(page urls, nested sitemap urls) from a sitemap or sitemap index."""
    try:
        root = ET.fromstring(xml)
    except ET.ParseError:
        return [], []
    locs = [el.text.strip() for el in root.iter() if el.tag.endswith("loc") and el.text]
    if root.tag.endswith("sitemapindex"):
        return [], locs
    return locs, []


def read_site(
    inp: SiteReadInput, client: httpx.Client | None = None, resolve: Resolver = _resolve
) -> SiteReadOutput:
    base = check_url(inp.base_url if "://" in inp.base_url else f"https://{inp.base_url}", resolve)
    host = urlsplit(base).netloc.lower()
    http = client or httpx.Client(timeout=20, headers={"User-Agent": USER_AGENT})
    skipped: dict[str, int] = {}

    def get(url: str) -> httpx.Response | None:
        try:
            return safe_request("GET", url, http, resolve)
        except Exception as exc:  # one bad page must not stop the read; log and count it
            logger.warning("Site read: %s failed: %s", url, exc)
            skipped["fetch failed"] = skipped.get("fetch failed", 0) + 1
            return None

    try:
        root = f"{urlsplit(base).scheme}://{host}"
        robots = RobotFileParser()
        r = get(f"{root}/robots.txt")
        lines = r.text.splitlines() if r is not None and r.status_code == 200 else []
        robots.parse(lines)
        maps = [line.split(":", 1)[1].strip() for line in lines
                if line.lower().startswith("sitemap:")] or [f"{root}/sitemap.xml"]  # fmt: skip

        found: list[str] = []
        for _ in range(2):  # sitemap index -> sitemaps -> pages
            nested: list[str] = []
            for m in maps[:10]:
                resp = get(m)
                if resp is None or resp.status_code != 200:
                    continue
                pages, more = sitemap_urls(resp.text)
                found += pages
                nested += more
            maps = nested
            if not maps:
                break
        if not found:  # no sitemap: the home page's own links
            home = get(base)
            if home is not None and home.status_code == 200:
                found = [urljoin(base, h) for h in extract(home.text)[2]] + [base]

        seen: set[str] = set()
        candidates = []
        for u in found:
            n = normalise(u)
            if urlsplit(n).netloc != host or n in seen:
                continue
            seen.add(n)
            if any(w in n.lower() for w in SKIP_WORDS):
                skipped["not a content page"] = skipped.get("not a content page", 0) + 1
                continue
            if not robots.can_fetch(USER_AGENT, n):
                skipped["blocked by robots.txt"] = skipped.get("blocked by robots.txt", 0) + 1
                continue
            candidates.append(n)
        candidates.sort(key=score, reverse=True)

        out: list[FetchedPage] = []
        for u in candidates:
            if len(out) >= inp.max_pages:
                break
            resp = get(u)
            if resp is None or resp.status_code != 200:
                continue
            if "html" not in resp.headers.get("content-type", "html"):
                continue
            title, text, _ = extract(resp.text)
            if len(text) < MIN_TEXT:
                skipped["too little text"] = skipped.get("too little text", 0) + 1
                continue
            out.append(FetchedPage(url=u, title=title, body_text=text, http_status=200,
                                   sha256=hashlib.sha256(text.encode()).hexdigest()))  # fmt: skip
        return SiteReadOutput(base_url=base, candidates=len(candidates), pages=out,
                              skipped=skipped)  # fmt: skip
    finally:
        if client is None:
            http.close()


def save_pages(conn: psycopg.Connection, pages: list[FetchedPage]) -> int:
    """Upsert by URL. A page whose text changed goes back to pending review."""
    with conn.transaction(), conn.cursor() as cur:
        cur.executemany(
            """
            INSERT INTO site_pages (url, title, body_text, sha256, http_status)
            VALUES (%(url)s, %(title)s, %(body_text)s, %(sha256)s, %(http_status)s)
            ON CONFLICT (workspace_id, url) DO UPDATE
            SET title = EXCLUDED.title, body_text = EXCLUDED.body_text,
                http_status = EXCLUDED.http_status, fetched_at = now(),
                status = CASE WHEN site_pages.sha256 = EXCLUDED.sha256 THEN site_pages.status
                              ELSE 'pending' END,
                sha256 = EXCLUDED.sha256
            """,
            [p.model_dump() for p in pages],
        )
    return len(pages)


def list_pages(conn: psycopg.Connection) -> list[dict]:
    cur = conn.execute(
        """
        SELECT page_id::text, url, title, left(body_text, 400) AS preview,
               length(body_text) AS n_chars, status, reviewed_by, fetched_at, reviewed_at
        FROM site_pages ORDER BY status = 'pending' DESC, fetched_at DESC
        """
    )
    cols = [d.name for d in cur.description]
    return [dict(zip(cols, r, strict=True)) for r in cur.fetchall()]


def review_page(conn: psycopg.Connection, page_id: str, status: str, who: str) -> None:
    if status not in {"approved", "rejected", "pending"}:
        raise ValueError(f"Unknown status {status!r}")
    cur = conn.execute(
        "UPDATE site_pages SET status = %s, reviewed_by = %s, reviewed_at = now() "
        "WHERE page_id = %s",
        (status, who, page_id),
    )
    if not cur.rowcount:
        raise ValueError("No such page")
    conn.commit()
