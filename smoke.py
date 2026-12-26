"""Exercise every view, local interactions and download bytes."""

from playwright.sync_api import sync_playwright
import os, sys, csv
from pipeline import SITE
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from threading import Thread
from functools import partial

server = ThreadingHTTPServer(
    ("127.0.0.1", 0), partial(SimpleHTTPRequestHandler, directory=str(SITE))
)
Thread(target=server.serve_forever, daemon=True).start()
url = f"http://127.0.0.1:{server.server_port}/"
with sync_playwright() as p:
    b = p.chromium.launch(executable_path=os.getenv("CHROME_BIN") or None)
    t = b.new_page()
    errors = []
    t.on("pageerror", lambda err: errors.append(str(err)))
    t.set_default_timeout(9000)
    for w in (1440, 390):
        t.set_viewport_size(dict(width=w, height=980))
        t.goto(url)
        assert not errors, errors
        assert "27,749" in t.inner_text("#content")
        if w == 1440 and "--capture" in sys.argv:
            t.screenshot(path="overview.png")
        for i in range(13):
            t.locator("nav button").nth(i).click()
            assert t.evaluate("document.body.scrollWidth<=innerWidth"), (w, i)
            assert not errors, errors
            if i == 0:
                t.locator(".bars button").last.click()
                assert "2,310" in t.inner_text("#content")
            if i == 1:
                assert t.locator("tbody tr").count() == 1
            if i == 2:
                t.select_option("#region", "CT")
                t.select_option("#service", "Pharmacy")
                with t.expect_download() as info:
                    t.click("#export")
                with info.value.path().open() as f:
                    rs = list(csv.DictReader(f))
                    assert (
                        len(rs) == 1
                        and rs[0]["region"] == "CT"
                        and rs[0]["period"] == "2025-12"
                        and rs[0]["service"] == "Pharmacy"
                    )
            if i == 3:
                t.select_option("#reason", "Unexpected text")
                assert t.locator("tbody tr").count() == 1
                t.click("#reset")
            if i == 4:
                assert "Interrupted before promotion" in t.inner_text("#table")
            if i == 5:
                assert "91.68%" in t.inner_text("#content")
                t.select_option("#months", "12")
                assert "0%" in t.inner_text(".dark")
            if i == 6:
                t.select_option("#source", "checks")
                assert t.locator("tbody tr").count() == 572
            if i == 7:
                t.select_option("#privacy", "Detection")
                assert t.locator("tbody tr").count() == 8
            if i == 8:
                t.select_option("#limit", "4.25")
                assert "6 of 12" in t.inner_text(".dark")
            if i == 9:
                assert "2,576,635.85" in t.inner_text(".dark")
                t.select_option("#snap", "2025-01")
                assert "$0.00" in t.inner_text(".dark")
            if i == 10:
                t.select_option("#scale", "States")
                assert t.locator("tbody tr").count() == 51
            if i == 11:
                t.select_option("#field", "Bronze.member")
                assert "Restricted review only" in t.inner_text("#table")
        assert t.locator("a[download]").count() == len(list(SITE.iterdir())) - 1
    for link in t.locator("a[download]").all():
        name = link.get_attribute("href")
        response = t.request.get(url + name)
        assert response.ok and response.body() == (SITE / name).read_bytes()
        if name not in (
            "lakehouse.xlsx",
            "Lakehouse.twbx",
            "Lakehouse-PowerBI.zip",
            "gold.csv",
            "release_manifest.json",
        ):
            continue
        with t.expect_download() as info:
            link.click()
        f = info.value
        assert f.path().read_bytes() == (SITE / f.suggested_filename).read_bytes()
    assert not errors, errors
    b.close()
