"""Check the public dashboard against the bundled Chinook reports."""

import csv
import os
import sys

from playwright.sync_api import expect, sync_playwright

with sync_playwright() as driver:
    browser = driver.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH"))
    page = browser.new_page()
    errors = []
    page.on("pageerror", lambda err: errors.append(str(err)))
    page.goto(sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000/")
    expect(page.locator("tbody tr")).to_have_count(24)
    for option in page.locator("#report option").all_text_contents():
        page.select_option("#report", label=option)
        expect(page.locator("#title")).to_have_text(option)
        with page.expect_download() as download:
            page.click("#export")
        with download.value.path().open(encoding="utf-8", newline="") as file:
            rows = list(csv.reader(file))
        assert len(rows) == page.locator("tbody tr").count() + 1
    page.select_option("#report", label="Top customers")
    expect(page.locator("tbody tr")).to_have_count(5)
    page.click("#visual")
    page.select_option("#measure", "Orders")
    expect(page.locator("#caption")).to_have_text("Orders by customer")
    page.click("#wizard")
    expect(page.get_by_text("100% filled")).to_have_count(3)
    for width in (1440, 390, 320):
        page.set_viewport_size({"width": width, "height": 900})
        for view in ("#agent", "#visual", "#wizard"):
            page.click(view)
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.set_input_files(
        "#file",
        {
            "name": "cities.csv",
            "mimeType": "text/csv",
            "buffer": b"Code,Sales\n001,10\n002,-25\n003,",
        },
    )
    expect(page.get_by_text("67% filled")).to_be_visible()
    page.click("#agent")
    expect(page.locator("tbody tr").first).to_contain_text("001")
    expect(page.locator("#chart .bar").first).to_contain_text("001")
    page.click("#remove")
    expect(page.locator("tbody tr")).to_have_count(24)
    assert not errors, errors
    browser.close()
