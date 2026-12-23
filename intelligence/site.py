import ipaddress
import socket
import time

import httpx
from bs4 import BeautifulSoup


def public_host(url):
    u = httpx.URL(url)
    if (
        u.scheme not in ("http", "https")
        or u.query
        or u.fragment
        or "\\" in url
        or len(url) > 1000
        or u.port
        or u.userinfo
        or not u.host
        or "%" in u.host
    ):
        raise ValueError
    host = u.raw_host.decode()
    ips = [
        ipaddress.ip_address(info[4][0])
        for info in socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)
    ]
    if any(not i.is_global or i.is_reserved or i.is_multicast for i in ips):
        raise ValueError
    ips = [i for i in ips if i.version == 4]
    if not ips or any(
        not i.is_global or i.is_multicast or i in ipaddress.ip_network("192.0.0.0/24")
        for i in ips
    ):
        raise ValueError
    return u, host, ips


def request(url, feed=False, raw=False):
    u, host, ips = public_host(url)
    if feed and u.scheme != "https":
        raise ValueError
    start = time.monotonic()
    with (
        httpx.Client(trust_env=False, timeout=5, follow_redirects=False) as client,
        client.stream(
            "GET",
            u.copy_with(host=str(ips[0])),
            headers={
                "Host": host,
                "Accept-Encoding": "identity",
                "User-Agent": "KhodingPermittedAudit/1",
            },
            extensions={"sni_hostname": host},
        ) as response,
    ):
        result = dict(
            source=url,
            status=response.status_code,
            https=u.scheme == "https",
            redirect=response.is_redirect,
            confidence="Verified HTTP response",
        )
        if raw:
            result["type"] = (
                response.headers.get("content-type", "")
                .partition(";")[0]
                .lower()
                .strip()
            )
            result["location"] = response.headers.get("location", "")
            result["body"] = b""
            if response.status_code != 200:
                return result
            if response.headers.get("content-encoding", "identity") != "identity":
                raise ValueError
        elif feed:
            if (
                response.status_code != 200
                or response.headers.get("content-type", "")
                .split(";")[0]
                .strip()
                .lower()
                not in ("text/csv", "application/json")
                or response.headers.get("content-encoding", "identity") != "identity"
            ):
                raise ValueError
        elif (
            response.status_code != 200
            or "text/html" not in response.headers.get("content-type", "")
            or response.headers.get("content-encoding", "identity") != "identity"
        ):
            return result
        buf = bytearray()
        for chunk in response.iter_raw():
            buf.extend(chunk)
            if len(buf) > 512000 or time.monotonic() - start > 10:
                raise ValueError
        if raw:
            return dict(
                result,
                body=bytes(buf),
                load_ms=round((time.monotonic() - start) * 1000),
            )
        if feed:
            return buf.decode("utf-8-sig")
        result["load_ms"] = round((time.monotonic() - start) * 1000)
        page = BeautifulSoup(bytes(buf), "html.parser")
        result.update(
            title=bool(page.title and page.title.get_text(strip=True)),
            description=bool(page.select_one('meta[name="description"][content]')),
            viewport=bool(page.select_one('meta[name="viewport"][content]')),
            missing_alt=len(page.select("img:not([alt])")),
            contact_link=bool(page.select_one('a[href^="mailto:"],a[href^="tel:"]')),
        )
        return result


def fetch(url, feed=False):
    return request(url, feed)
