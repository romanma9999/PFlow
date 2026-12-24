"""Check the detached file in real browser engines. Optional maintainer test."""
import os
from pathlib import Path
import shutil
import tempfile

from playwright.sync_api import expect, sync_playwright

MANUAL = Path(__file__).resolve().parents[2] / "RFlow-Documentation.html"


def check(browser, uri):
    # WebKit's network emulation disables file: navigation too. Intercept
    # requests in every engine and allow only the detached manual itself.
    context = browser.new_context(viewport={"width": 1440, "height": 900}, color_scheme="light")
    errors = []

    def intercept(route):
        if route.request.url.split("#")[0] == uri:
            route.continue_()
        else:
            errors.append(route.request.url)
            route.abort()

    context.route("**/*", intercept)
    page = context.new_page()
    page.set_default_timeout(5000)
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    page.on("console", lambda msg: errors.append(msg.text) if msg.type == "error" else None)
    page.add_init_script("""Object.defineProperty(navigator, 'clipboard', {value: undefined});
        document.execCommand = () => false;
        window.print = () => { window.requestedPrint = true; };""")
    page.goto(uri)
    find = page.locator
    expect(find("#home")).to_be_visible()
    find(".primary").click()
    expect(find('article[id="getting-started/quickstart"]')).to_be_visible()
    find("article:visible [data-copy]").first.click()
    assert page.evaluate("getSelection().toString()").startswith("rcreate ")
    page.keyboard.press("Control+k")
    find("#query").fill("xyznoresult1234")
    expect(find("#hits")).to_contain_text("No matches")
    find("#query").fill("rplan")
    expect(find("#hits a.active")).to_have_attribute("href", "#reference/skills~rplan")
    page.keyboard.press("ArrowDown")
    page.keyboard.press("ArrowUp")
    page.keyboard.press("Enter")
    expect(find('[id="reference/skills~rplan"]')).to_be_in_viewport()
    page.go_back()
    expect(find('article[id="getting-started/quickstart"]')).to_be_visible()
    page.go_forward()
    expect(find('[id="reference/skills~rplan"]')).to_be_in_viewport()
    page.reload()
    expect(find('[id="reference/skills~rplan"]')).to_be_in_viewport()

    find("#appearance").click()
    find('[data-theme="dark"]').click()
    expect(find("html")).to_have_class("dark")
    find('nav a[href="#reference/flags"]').click()
    box = find("article:visible .tablebox").first
    box.locator("input").fill("--route")
    expect(box.locator("tbody tr:visible")).to_have_count(1)
    box.locator("th button").first.click()
    expect(box.locator("th").first).to_have_attribute("aria-sort", "ascending")
    box.locator(".tablebar button").click()
    expect(box.locator("tbody tr[hidden]")).to_have_count(0)
    expect(box.locator("tbody tr").first).to_contain_text("--exec")
    page.reload()
    expect(find("article:visible h1").first).to_be_in_viewport()
    assert find("article:visible h1").first.bounding_box()["y"] >= find("header").bounding_box()["height"]
    find('nav a[href="#architecture/maintenance"]').click()
    find("article:visible .source").first.click()
    expect(find("#source code")).to_contain_text("rflow_flags.py")
    page.keyboard.press("Escape")

    page.set_viewport_size({"width": 390, "height": 844})
    find("#drawer").click()
    find('nav a[href="#architecture/workflows"]').click()
    expect(find("#sidebar")).to_be_hidden()
    drawing = find("article:visible .drawing svg").first
    expect(drawing).to_be_visible()
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    find("article:visible [data-zoom]").first.click()
    before = find("#canvas svg").bounding_box()["width"]
    find("#plus").click()
    assert find("#canvas svg").bounding_box()["width"] > before
    page.keyboard.press("Escape")
    expect(drawing).to_be_visible()
    page.set_viewport_size({"width": 1440, "height": 900})
    for mode in ("one", "all"):
        find("#printer").click()
        find("#" + mode).click()
        assert page.evaluate("window.requestedPrint")
        page.emulate_media(media="print")
        expect(find("header")).to_be_hidden()
        expected = 1 if mode == "one" else find("article").count()
        expect(find("article:visible")).to_have_count(expected)
        page.emulate_media(media="screen")
        page.evaluate("window.dispatchEvent(new Event('afterprint')); window.requestedPrint = false")
    expect(find("article:visible")).to_have_count(1)
    assert not errors, errors
    context.close()


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(prefix="RFlow manual ") as directory, sync_playwright() as p:
        copy = Path(directory) / "Standalone manual.html"
        shutil.copyfile(MANUAL, copy)
        for engine in (p.chromium, p.firefox, p.webkit):
            browser = engine.launch(executable_path=os.environ.get("RFLOW_TEST_" + engine.name.upper()))
            try:
                check(browser, copy.as_uri())
                print(f"OK: {engine.name} {browser.version}")
            finally:
                browser.close()
