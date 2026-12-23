import ipaddress, socket, time, httpx
from bs4 import BeautifulSoup


def fetch(url):
    u = httpx.URL(url)
    if (
        u.scheme not in ("http", "https")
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
    if not ips or any(i.version != 4 or not i.is_global or i.is_multicast for i in ips):
        ips = [i for i in ips if i.version == 4]
        if not ips or any(
            not i.is_global
            or i.is_multicast
            or i in ipaddress.ip_network("192.0.0.0/24")
            for i in ips
        ):
            raise ValueError
    start = time.monotonic()
    with httpx.stream(
        "GET",
        u.copy_with(host=str(ips[0])),
        headers={
            "Host": host,
            "Accept-Encoding": "identity",
            "User-Agent": "KhodingPermittedAudit/1",
        },
        extensions={"sni_hostname": host},
        timeout=5,
        trust_env=False,
    ) as response:
        result = dict(
            source=url,
            status=response.status_code,
            https=u.scheme == "https",
            redirect=response.is_redirect,
            confidence="Verified HTTP response",
        )
        if (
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
