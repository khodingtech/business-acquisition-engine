"""Render an inert HTML subset. No JavaScript, browsing or remote assets."""

import shutil
import subprocess
import sys
import time
from contextlib import suppress

import psutil
from bs4 import BeautifulSoup
from playwright.sync_api import sync_playwright


def _render(body):
    if len(body) > 180000:
        raise ValueError
    soup = BeautifulSoup(body, "html.parser")
    if len(soup.find_all(True, limit=2001)) > 2000:
        raise ValueError
    for tag in soup.select(
        "script,iframe,frame,object,embed,base,link,meta,svg,video,audio,canvas,template,noscript"
    ):
        tag.decompose()
    for tag in soup.find_all(True):
        tag.attrs = {
            k: v
            for k, v in tag.attrs.items()
            if k in ("class", "id", "style", "width", "height")
        }
    html = (
        """<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'"><meta name="viewport" content="width=device-width">"""
        + str(soup)
    )
    with sync_playwright() as pw:
        browser = pw.chromium.launch(
            executable_path=shutil.which("chromium"),
            timeout=10000,
            chromium_sandbox=True,
            args=["--disable-background-networking", "--disable-gpu"],
        )
        try:
            context = browser.new_context(
                java_script_enabled=False,
                offline=True,
                service_workers="block",
                viewport={"width": 390, "height": 844},
            )
            try:
                context.route("**/*", lambda route: route.abort())
                page = context.new_page()
                page.set_default_timeout(5000)
                page.set_content(html, wait_until="domcontentloaded")
                return page.evaluate(
                    "Math.max(0, document.documentElement.scrollWidth - 390)"
                )
            finally:
                context.close()
        finally:
            browser.close()


def measure(body):
    if len(body) > 180000:
        raise ValueError
    start = time.monotonic()
    with subprocess.Popen(
        [sys.executable, "-m", "intelligence.mobile"],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
    ) as proc:
        family = {psutil.Process(proc.pid)}
        try:
            proc.stdin.write(body)
            proc.stdin.close()
            while proc.poll() is None:
                if time.monotonic() - start > 20:
                    raise TimeoutError
                with suppress(psutil.NoSuchProcess):
                    family.update(psutil.Process(proc.pid).children(recursive=True))
                rss = 0
                for child in family:
                    with suppress(psutil.NoSuchProcess):
                        rss += child.memory_info().rss
                if rss > 768 * 2**20:
                    raise MemoryError
                time.sleep(0.08)
            if proc.returncode:
                raise ValueError
            return int(proc.stdout.read(32))
        finally:
            for child in family:
                with suppress(psutil.Error):
                    if child.is_running():
                        child.kill()


if __name__ == "__main__":
    print(_render(sys.stdin.buffer.read(180001)))
