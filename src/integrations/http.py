"""Outbound HTTP to addresses users type in (their website, their webhook endpoint).

The server must never be steered into its own network: only http(s) URLs whose host resolves
to public addresses are allowed, which blocks localhost, private ranges and cloud metadata
endpoints (server-side request forgery). Redirects are followed by hand, re-checking each hop.
"""

from __future__ import annotations

import ipaddress
import socket
from collections.abc import Callable
from urllib.parse import urljoin, urlsplit

import httpx

USER_AGENT = "BeyondTheSearchBar/1.0 (+site reader; respects robots.txt)"
MAX_REDIRECTS = 4

Resolver = Callable[[str], list[str]]


class UnsafeURLError(ValueError):
    """The URL is not allowed for outbound requests."""


def _resolve(host: str) -> list[str]:
    return [info[4][0] for info in socket.getaddrinfo(host, None)]


def check_url(url: str, resolve: Resolver = _resolve) -> str:
    """Return the URL if it is http(s) to a public host; raise UnsafeURLError otherwise."""
    parts = urlsplit(url.strip())
    if parts.scheme not in {"http", "https"} or not parts.hostname:
        raise UnsafeURLError("Only http:// and https:// addresses are allowed.")
    if parts.username or parts.password:
        raise UnsafeURLError("Addresses with a user name or password are not allowed.")
    try:
        addrs = resolve(parts.hostname)
    except OSError as exc:
        raise UnsafeURLError(f"Cannot find the host {parts.hostname}.") from exc
    if not addrs:
        raise UnsafeURLError(f"Cannot find the host {parts.hostname}.")
    for a in addrs:
        ip = ipaddress.ip_address(a.split("%")[0])
        if not ip.is_global or ip.is_multicast:
            raise UnsafeURLError(f"{parts.hostname} points to a private or reserved address.")
    return url.strip()


def safe_request(
    method: str,
    url: str,
    client: httpx.Client,
    resolve: Resolver = _resolve,
    max_bytes: int = 5_000_000,
    **kwargs,
) -> httpx.Response:
    """One request with every redirect hop checked, and the body capped at max_bytes."""
    for _ in range(MAX_REDIRECTS + 1):
        check_url(url, resolve)
        with client.stream(method, url, follow_redirects=False, **kwargs) as resp:
            if resp.is_redirect and "location" in resp.headers:
                url = urljoin(url, resp.headers["location"])
                method, kwargs = "GET", {k: v for k, v in kwargs.items() if k == "headers"}
                continue
            body = b""
            for chunk in resp.iter_bytes():
                body += chunk
                if len(body) > max_bytes:
                    raise ValueError(f"Response from {url} is larger than {max_bytes} bytes.")
            # iter_bytes already decoded gzip/br: drop the headers describing the wire form,
            # or the rebuilt response would try to decode the body a second time.
            headers = {k: v for k, v in resp.headers.items()
                       if k.lower() not in {"content-encoding", "content-length",
                                            "transfer-encoding"}}  # fmt: skip
            return httpx.Response(resp.status_code, headers=headers, content=body,
                                  request=resp.request)  # fmt: skip
    raise ValueError(f"Too many redirects from {url}.")
