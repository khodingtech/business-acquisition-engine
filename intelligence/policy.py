"""A single serial reader for authorised, same-host, read-only samples."""

import re
import time
from urllib.parse import urldefrag, urljoin, unquote
from urllib.robotparser import RobotFileParser

import httpx

from intelligence.site import request

AGENT = "KhodingPermittedAudit"
_last = {}


class Blocked(ValueError):
    pass


class Cancelled(Exception):
    pass


def safe_url(url, base):
    if any(ord(x) < 32 for x in url) or "\\" in url:
        raise Blocked
    u = httpx.URL(urldefrag(urljoin(base, url))[0])
    root = httpx.URL(base)
    if (
        u.scheme not in ("http", "https")
        or (root.scheme == "https" and u.scheme != "https")
        or not u.host
        or u.host != root.host
        or u.port
        or u.userinfo
        or u.query
        or "%" in u.host
        or len(str(u)) > 1000
    ):
        raise Blocked
    if re.search(
        r"(?:^|[/_.-])(logout|signout|delete|unsubscribe|activate|confirm|remove|admin|login|checkout|cart|reset|token)(?:$|[/_.-])",
        unquote(u.path),
        re.I,
    ):
        raise Blocked
    return str(u)


class Reader:
    def __init__(self, base, delay, progress, emit):
        self.base = safe_url(base, base)
        self.delay = delay
        self.progress = progress
        self.emit = emit
        self.start = time.monotonic()
        self.count = 0
        self.robots = {}
        self.cache = {}
        self.stopped = False

    def read(self, url):
        if self.stopped or self.count >= 12 or time.monotonic() - self.start > 60:
            raise Blocked
        host = httpx.URL(url).host
        while (remaining := _last.get(host, 0) + self.delay - time.monotonic()) > 0:
            self.progress(self.count)
            time.sleep(min(remaining, 0.25))
        self.progress(self.count)
        self.count += 1
        _last[host] = time.monotonic()
        r = request(url, raw=True)
        if r["status"] in (401, 403, 429, 503):
            self.stopped = True
        return r

    def allowed(self, url):
        origin = urljoin(url, "/robots.txt")
        if origin not in self.robots:
            self.robots[origin] = None
            r = self.read(origin)
            status = r["status"]
            if (
                status not in (200, 404, 410)
                or status == 200
                and r["type"] != "text/plain"
            ):
                self.emit(
                    "robots",
                    "Robots policy",
                    status,
                    origin,
                    state="Check failed",
                    detail="No usable policy response. Stopped.",
                )
                raise Blocked
            rules = r["body"].decode("utf-8-sig")
            parser = RobotFileParser()
            parser.parse(rules.splitlines())
            # Refuse patterns the standard library cannot safely interpret.
            if re.search(r"(?im)^\s*disallow\s*:[^#\n]*[*$]", rules):
                self.emit(
                    "robots",
                    "Robots policy",
                    status,
                    origin,
                    state="Unknown",
                    detail="Unsupported wildcard policy. Stopped.",
                )
                raise Blocked
            delays = [
                float(v)
                for v in re.findall(
                    r"(?im)^\s*crawl-delay\s*:\s*([0-9]+(?:\.[0-9]+)?)", rules
                )
            ]
            rate = parser.request_rate(AGENT)
            wait = max(
                max(delays, default=0),
                parser.crawl_delay(AGENT) or 0,
                rate.seconds / max(rate.requests, 1) if rate else 0,
            )
            if wait > 10:
                raise Blocked
            self.delay = max(self.delay, wait)
            self.robots[origin] = parser
            self.emit(
                "robots",
                "Robots policy",
                status,
                origin,
                detail="Policy checked before page request",
            )
        policy = self.robots[origin]
        if not policy or not policy.can_fetch(AGENT, url):
            self.emit(
                "restriction",
                "Robots exclusion",
                "Skipped",
                origin,
                state="Not applicable",
            )
            raise Blocked

    def get(self, url):
        url = safe_url(url, self.base)
        for hop in range(4):
            self.allowed(url)
            if url not in self.cache:
                self.cache[url] = self.read(url)
            r = self.cache[url]
            if not r["redirect"]:
                return r
            if not r["location"] or hop == 3:
                raise Blocked
            try:
                target = safe_url(r["location"], url)
            except (ValueError, httpx.InvalidURL):
                self.emit(
                    "redirect",
                    "Redirect blocked",
                    r["status"],
                    url,
                    state="Check failed",
                    detail="Destination outside permitted scope",
                )
                raise Blocked
            self.emit("redirect", "Redirect", r["status"], url, detail=target)
            url = target
        raise Blocked
