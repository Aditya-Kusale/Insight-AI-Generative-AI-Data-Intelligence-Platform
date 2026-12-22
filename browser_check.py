"""Exercise a local copy of the Streamlit app without external models."""

import os
import re

from playwright.sync_api import expect, sync_playwright


def exercise(page):
    errors = []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    page.goto(os.getenv("INSIGHT_URL", "http://127.0.0.1:8501/"))

    def check_view(title):
        expect(page.get_by_role("heading", name=title, exact=True)).to_be_visible()
        expect(page.locator(".stException")).to_have_count(0)
        assert page.evaluate("document.querySelector('main').scrollWidth <= innerWidth")

    def click(label):
        page.get_by_role("button", name=label, exact=True).first.click()

    check_view("Sales by country")
    page.get_by_text("Line", exact=True).first.click()
    expect(page.locator(".js-line").first).to_be_visible()
    click("Visual Analyzer")
    check_view("Chart builder")
    click("BI Wizard")
    check_view("Business analysis")
    expect(page.locator(".field-row")).to_have_count(3)
    expect(page.locator(".field-row").first).to_contain_text("24 unique")
    click("Import CSV")
    expect(page.get_by_role("checkbox", name="Preserve codes and leading zeros")).to_be_checked()
    page.locator("input[type=file]").set_input_files(
        {"name": "duplicate.csv", "mimeType": "text/csv", "buffer": b"City, City \nA,10"}
    )
    click("Import data")
    header_error = page.get_by_text("Use unique column names and leave no header blank.")
    expect(header_error).to_be_visible()
    page.locator("input[type=file]").set_input_files(
        {
            "name": "city.csv",
            "mimeType": "text/csv",
            "buffer": b"City,Residents,Cost\n00014,10,20\nValley,22,44\nWood,3,4\nHill,12,\n",
        }
    )
    # Wait for Streamlit to receive the replacement before submitting again.
    expect(header_error).to_be_hidden()
    click("Import data")
    source = page.get_by_role("combobox").first
    expect(source).to_have_value(re.compile("city[.]csv"))
    expect(page.locator(".field-row").first).to_contain_text("75% filled")
    page.get_by_text("Review incomplete rows (1)", exact=True).click()
    expect(page.locator(".st-key-summary .stDataFrame").first).to_be_visible()
    check_view("Business analysis")
    source.click()
    page.get_by_role("option", name="Chinook").click()
    expect(source).to_have_value(re.compile("Chinook"))
    click("Visual Analyzer")
    check_view("Chart builder")
    expect(source).to_have_value(re.compile("Chinook"))
    source.click()
    page.get_by_role("option", name="CSV").click()
    expect(source).to_have_value(re.compile("city[.]csv"))
    with page.expect_download() as download:
        click("Export uploaded CSV")
    assert download.value.suggested_filename == "insightai-upload.csv"
    assert "00014,10,20" in download.value.path().read_text(encoding="utf-8")
    click("Remove CSV")
    expect(source).to_have_value(re.compile("Chinook"))
    assert not errors, errors


if __name__ == "__main__":
    expect.set_options(timeout=30000)
    with sync_playwright() as driver:
        browser = driver.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH"))
        for width in (1380, 390):
            page = browser.new_page(viewport={"width": width, "height": 910})
            exercise(page)
            page.close()
            print(f"Passed at {width}px")
        browser.close()
