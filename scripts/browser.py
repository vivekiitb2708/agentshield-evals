"""Check every dashboard export against the Python scorer in Chrome."""
import json
import shutil
from pathlib import Path

from playwright.sync_api import sync_playwright

from agentshield import PROFILES, simulate

with sync_playwright() as playwright:
    browser = playwright.chromium.launch(executable_path=shutil.which("google-chrome"))
    tab = browser.new_page(viewport={"width": 1350, "height": 1050})
    tab.goto(Path("site/index.html").resolve().as_uri())
    tab.wait_for_selector("summary")
    tab.screenshot(path="dashboard.png")
    for profile in PROFILES:
        tab.select_option("#policy", profile)
        with tab.expect_download() as download:
            tab.click("#download")
        result = json.loads(download.value.path().read_text(encoding="utf8"))
        assert result.pop("profile") == profile and result == simulate(profile)
    tab.select_option("#policy", "deny-all")
    tab.select_option("#filter", "false refusal")
    tab.click("#next")
    tab.locator("summary").first.click()
    assert tab.locator("details[open]").count() == 1
    tab.set_viewport_size({"width": 375, "height": 800})
    assert tab.evaluate("document.documentElement.scrollWidth") == 375
    tab.goto(Path("docs/AgentShield.html").resolve().as_uri())
    tab.wait_for_selector("summary")
    tab.select_option("#policy", "guarded")
    assert "100.0%" in tab.inner_text("#metrics")
    browser.close()
