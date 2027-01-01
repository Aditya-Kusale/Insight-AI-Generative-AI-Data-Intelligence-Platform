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
    page.locator("#measure").focus()
    page.keyboard.press("Tab")
    expect(page.locator("#chart")).to_be_focused()
    page.keyboard.press("ArrowDown")
    page.wait_for_function("document.querySelector('#chart').scrollTop > 0", timeout=3000)
    page.locator("summary").press("Enter")
    page.keyboard.press("Tab")
    expect(page.locator("pre")).to_be_focused()
    page.keyboard.press("Tab")
    expect(page.locator(".scroll")).to_be_focused()
    page.locator("summary").press("Enter")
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
            "buffer": b'Code,Sales\n001,0\n002,-25\n003,\n004,"   "\n005,\t',
        },
    )
    expect(page.get_by_text("40% filled")).to_be_visible()
    expect(page.get_by_text("Sales · 2 unique")).to_be_visible()
    page.click("#agent")
    expect(page.locator("tbody tr").first).to_contain_text("001")
    expect(page.locator("#chart .bar")).to_have_count(2)
    assert page.locator("tbody tr").nth(3).locator("td").last.text_content() == "   "
    expect(page.locator("#chart .bar").first).to_contain_text("001")
    with page.expect_download() as download:
        page.click("#export")
    with download.value.path().open(encoding="utf-8", newline="") as file:
        assert [row[1] for row in csv.reader(file)] == ["Sales", "0", "-25", "", "   ", "\t"]
    # Compare rendered pixels, since equal percentages can use different track widths.
    page.set_input_files("#file", {
        "name": "scale.csv", "mimeType": "text/csv",
        "buffer": b"Label,Value\nA,1.00000000000000000000\nB,1\nC,0.99",
    })
    expect(page.locator("#question")).to_contain_text("scale.csv")
    for width in (1440, 390, 320):
        page.set_viewport_size({"width": width, "height": 900})
        for view in ("#visual", "#agent"):
            page.click(view)
            long_value, short_value, smaller = page.locator("#chart .fill").evaluate_all(
                "bars => bars.map(bar => bar.getBoundingClientRect().width)"
            )
            assert long_value == short_value > 0
            assert abs(smaller - 0.99 * short_value) < 0.1
            assert page.locator("#chart").evaluate("el => el.scrollWidth <= el.clientWidth")
    page.set_input_files("#file", {
        "name": "tiny.csv", "mimeType": "text/csv",
        "buffer": b"Code,Change\nA,1e-400\nB,-4e-400\nC,2e-400\nD,0",
    })
    expect(page.locator("#question")).to_contain_text("tiny.csv")
    expect(page.locator("#chart strong")).to_have_text(["2e-400", "1e-400", "0", "-4e-400"])
    assert page.locator("#chart .fill").evaluate_all(
        "bars => bars.map(bar => bar.style.width)"
    ) == ["50%", "25%", "0%", "100%"]
    page.set_input_files("#file", {
        "name": "precision.csv", "mimeType": "text/csv",
        "buffer": b"Code,Change\nA,0.00001\nB,-0.00001\nC,1e308\nD,9007199254740992\nE,9007199254740993",
    })
    expect(page.locator("#question")).to_contain_text("precision.csv")
    expect(page.locator("#chart strong")).to_have_text([
        "1e308", "9007199254740993", "9007199254740992", "0.00001", "-0.00001"
    ])
    assert page.locator("#chart .fill").first.evaluate("el => el.style.width") == "100%"
    page.set_input_files("#file", {
        "name": "invalid.csv", "mimeType": "text/csv", "buffer": b"Code,Code\n1,2",
    })
    expect(page.locator("#import-error")).to_contain_text("unique headers")
    page.set_input_files("#file", {
        "name": "binary.csv", "mimeType": "text/csv", "buffer": b"Code,Sales\nA\x00B,10",
    })
    expect(page.locator("#import-error")).to_contain_text("binary data")
    expect(page.locator("#question")).to_contain_text("precision.csv")
    expect(page.locator("tbody tr")).to_have_count(5)
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.set_input_files("#file", {
        "name": "codes.csv", "mimeType": "text/csv",
        "buffer": b"City,Code,Sales\nParis, 001 ,-2.5e-5\nLyon, 002,+1.2E3",
    })
    expect(page.locator("#measure option")).to_have_text(["Sales"])
    with page.expect_download() as download:
        page.click("#export")
    page.set_input_files("#file", download.value.path())
    expect(page.locator("#question")).to_contain_text(download.value.path().name)
    expect(page.locator("#measure option")).to_have_text(["Sales"])
    expect(page.locator("#chart strong")).to_have_text(["+1.2E3", "-2.5e-5"])
    assert page.locator("tbody tr").first.locator("td").nth(1).text_content() == " 001 "
    page.click("#wizard")
    expect(page.get_by_text("100% filled")).to_have_count(3)
    page.click("#visual")
    expect(page.locator("#caption")).to_have_text("Sales by city")
    page.click("#agent")
    page.click("#remove")
    expect(page.locator("#import-error")).to_be_empty()
    expect(page.locator("#report")).to_be_focused()
    expect(page.locator("tbody tr")).to_have_count(24)
    # Rank by value but keep blank labels tied to their original data rows.
    for width in (320, 1440):
        page.set_viewport_size({"width": width, "height": 850})
        page.set_input_files("#file", {
            "name": f"labels-{width}.csv", "mimeType": "text/csv",
            "buffer": b"Item,Sales\n,1\nSkipped,\nNamed,3\n  ,2",
        })
        expect(page.locator("#question")).to_contain_text(f"labels-{width}.csv")
        expect(page.locator("#chart .bar span")).to_have_text(["Named", "Data row 4", "Data row 1"])
        assert page.locator("tbody td:first-child").all_text_contents() == ["", "Skipped", "Named", "  "]
        with page.expect_download() as download:
            page.click("#export")
        with download.value.path().open(encoding="utf-8", newline="") as file:
            assert [row[0] for row in csv.reader(file)] == ["Item", "", "Skipped", "Named", "  "]
        page.click("#remove")

    # Removing a background upload must preserve the active sample and measure.
    page.set_input_files("#file", {
        "name": "orders.csv", "mimeType": "text/csv", "buffer": b"Item,Units\nA,1",
    })
    expect(page.locator("#report")).to_have_value("Upload")
    page.select_option("#report", label="Top customers")
    page.select_option("#measure", "Orders")
    page.click("#remove")
    expect(page.locator("#report")).to_have_value("Top customers")
    expect(page.locator("#caption")).to_have_text("Orders by customer")
    expect(page.locator("#remove")).to_be_hidden()

    # Finish a replacement read only after the user clears the existing file.
    page.set_input_files("#file", {
        "name": "existing.csv", "mimeType": "text/csv", "buffer": b"Item,Units\nB,2",
    })
    expect(page.locator("#report")).to_have_value("Upload")
    page.evaluate("""async () => {
        const file = new File([], 'pending.csv');
        let finish;
        file.arrayBuffer = () => new Promise(resolve => { finish = resolve; });
        const pending = document.querySelector('#file').onchange({target: {files: [file]}});
        document.querySelector('#remove').click();
        finish(new TextEncoder().encode('Item,Units\\nC,3').buffer);
        await pending;
    }""")
    expect(page.locator("#report")).to_have_value("Sales by country")
    expect(page.locator("#report option[value=Upload]")).to_have_count(0)
    expect(page.locator("#import")).to_be_enabled()
    expect(page.locator("#import-error")).to_be_empty()
    # More than one screen of rows and columns, even at desktop width.
    table = page.locator(".scroll")
    offsets = "el => [el.scrollTop, el.scrollLeft]"
    for width in (1440, 320):
        page.set_viewport_size({"width": width, "height": 850})
        for prefix in ("first", "replacement", "wizard", "visual"):
            if prefix in ("wizard", "visual"):
                page.click("#" + prefix)
            name = f"{prefix}-{width}.csv"
            data = "Item,Sales,Orders\n" + "".join(
                f"{prefix}{'x' * 120}{i},{i},1\n" for i in range(50)
            )
            page.set_input_files("#file", {
                "name": name, "mimeType": "text/csv", "buffer": data.encode(),
            })
            expect(page.locator("#question")).to_contain_text(name)
            if prefix in ("wizard", "visual"):
                page.click("#agent")
            assert table.evaluate(offsets) == [0, 0]
            table.evaluate("el => el.scrollTo(el.scrollWidth, el.scrollHeight)")
            position = table.evaluate(offsets)
            assert min(position) > 0
            page.select_option("#measure", "Orders")
            assert table.evaluate(offsets) == position
    page.click("#remove")

    # Hold the file read open so focus checks do not depend on disk speed.
    page.evaluate("""() => {
        const read = File.prototype.arrayBuffer;
        File.prototype.arrayBuffer = async function () {
            await new Promise(resolve => { window.releaseRead = resolve; });
            return read.call(this);
        };
    }""")
    pickers = []
    page.on("filechooser", lambda chooser: pickers.append(chooser))
    import_button = page.locator("#import")
    for width, contents in [(1440, b"Item,Units\nA,1"), (320, b"Item,Item\nB,2")]:
        page.set_viewport_size({"width": width, "height": 850})
        with page.expect_file_chooser() as picker:
            import_button.press("Enter")
        picker.value.set_files({"name": "slow.csv", "mimeType": "text/csv", "buffer": contents})
        expect(import_button).to_be_disabled()
        expect(import_button).to_be_focused(timeout=1500)
        page.keyboard.press("Enter")
        page.evaluate("window.releaseRead()")
        expect(import_button).to_be_enabled()
        expect(import_button).to_be_focused()
        expect(page.locator("#report")).to_have_value("Upload")
    expect(page.locator("#import-error")).to_contain_text("unique headers")
    assert len(pickers) == 2, "A pending import must ignore repeat activation"
    # A missing sample file should leave local analysis available.
    page.route("**/reports.json", lambda route: route.fulfill(status=503))
    for width in (1440, 320):
        page.set_viewport_size({"width": width, "height": 850})
        page.reload()
        expect(page.locator("#question")).to_contain_text("Sample reports unavailable")
        expect(page.locator("#export")).to_be_disabled()
        page.click("#visual")
        expect(page.locator("h1")).to_have_text("Visual Analyzer")
        with page.expect_file_chooser() as picker:
            page.locator("#import").press("Enter")
        picker.value.set_files({"name": "local.csv", "mimeType": "text/csv", "buffer": b"Item,Units\nApple,4"})
        expect(page.locator("#chart strong")).to_have_text("4")
        page.click("#agent")
        expect(page.locator("tbody")).to_contain_text("Apple")
        with page.expect_download() as download:
            page.click("#export")
        with download.value.path().open(encoding="utf-8", newline="") as file:
            assert list(csv.reader(file)) == [["Item", "Units"], ["Apple", "4"]]
        page.click("#wizard")
        expect(page.locator("#overview")).to_contain_text("Units")
        page.click("#remove")
        expect(page.locator("#import")).to_be_focused()
        expect(page.locator("#export")).to_be_disabled()
        expect(page.locator("#report")).to_be_disabled()
        expect(page.locator("#overview")).to_be_hidden()
        expect(page.locator("#results")).to_be_hidden()
        assert "Apple" not in page.locator("body").text_content()
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    assert not errors, errors
    browser.close()
