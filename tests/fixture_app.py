"""Loopback browser test server only. Never imported by the production app."""

import httpx
from backend.app import app as app
from intelligence import site

original = site.public_host


def address(url):
    u = httpx.URL(url)
    if u.host == "fixture.invalid":
        return u, u.host, ["93.184.216.34"]
    return original(url)


def transport(self, request):
    assert request.headers["host"] == "fixture.invalid"
    if request.url.path != "/":
        return httpx.Response(404)
    return httpx.Response(
        200,
        headers={"content-type": "text/html"},
        stream=httpx.ByteStream(
            b'<html lang="en"><title>Offline fixture</title><h1>Sample</h1></html>'
        ),
    )


site.public_host = address
httpx.HTTPTransport.handle_request = transport
